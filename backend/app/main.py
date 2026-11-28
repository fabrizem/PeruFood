"""API del Sistema de Clasificación de Platos Peruanos y Balance Calórico.
Ejecutar:  uvicorn app.main:app --reload --port 8000     (docs en http://localhost:8000/docs)"""
import json
import time
from contextlib import asynccontextmanager
from datetime import datetime, timedelta, timezone

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.orm import Session

from . import schemas
from .config import settings
from .db import Analysis, Dish, MealEntry, SessionLocal, init_db
from .model import FoodClassifier, ImageError, preprocess
from .nutrition import seed_dishes

PERU_TZ = timezone(timedelta(hours=-5))  # Perú no tiene horario de verano
ALLOWED_TYPES = {"image/jpeg", "image/png", "image/webp"}


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    app.state.clf = FoodClassifier(settings.model_path, settings.classes_path)
    with SessionLocal() as db:
        n = seed_dishes(db, settings.nutrition_csv, app.state.clf.classes)
    print(f"[ok] modelo cargado ({len(app.state.clf.classes)} clases) y {n} platos en la base de datos")
    yield


app = FastAPI(title="PeruFoodNet API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=list(settings.cors_origins),
    allow_methods=["GET", "POST", "DELETE"],
    allow_headers=["*"],
)


def get_db():
    with SessionLocal() as db:
        yield db


def scaled(d: Dish | MealEntry, factor: float = 1.0) -> schemas.Nutrition:
    return schemas.Nutrition(
        kcal=round(d.kcal * factor, 1),
        proteinas_g=round(d.proteinas_g * factor, 1),
        carbohidratos_g=round(d.carbohidratos_g * factor, 1),
        grasas_g=round(d.grasas_g * factor, 1),
        sodio_mg=round(d.sodio_mg * factor),
    )


def dish_out(d: Dish) -> schemas.DishOut:
    return schemas.DishOut(
        slug=d.slug, nombre=d.nombre, categoria=d.categoria, descripcion=d.descripcion,
        porcion_desc=d.porcion_desc, nutricion=scaled(d), verificado=d.verificado, fuente=d.fuente,
    )


def describe(d: Dish, conf: float, nivel: str) -> str:
    """Descripción por plantilla (informe 4.2.5): rápida y sin modelos de lenguaje."""
    n = scaled(d)
    prefijo = "Se identificó" if nivel == "alta" else "Posiblemente sea"
    return (
        f"{prefijo} {d.nombre} ({conf * 100:.0f}% de confianza). "
        f"Porción estándar: {d.porcion_desc}. "
        f"Aporte estimado: {n.kcal:.0f} kcal (proteínas: {n.proteinas_g:.0f} g, "
        f"carbohidratos: {n.carbohidratos_g:.0f} g, grasas: {n.grasas_g:.0f} g, sodio: {n.sodio_mg:.0f} mg)."
    )


def dish_by_clase(db: Session, clase: str) -> Dish:
    d = db.scalar(select(Dish).where(Dish.clase == clase))
    if d is None:
        raise HTTPException(500, f"La clase '{clase}' no está en la base de datos.")
    return d


@app.get("/api/health")
def health(request: Request):
    return {"status": "ok", "clases": len(request.app.state.clf.classes)}


@app.get("/api/model-info")
def model_info():
    """Métricas del informe (se editan en data/metrics.json)."""
    if settings.metrics_json.exists():
        return json.loads(settings.metrics_json.read_text(encoding="utf-8"))
    return {}


@app.get("/api/dishes", response_model=list[schemas.DishOut])
def list_dishes(db: Session = Depends(get_db)):
    return [dish_out(d) for d in db.scalars(select(Dish).order_by(Dish.nombre))]


@app.get("/api/dishes/{slug}", response_model=schemas.DishOut)
def get_dish(slug: str, db: Session = Depends(get_db)):
    d = db.get(Dish, slug)
    if d is None:
        raise HTTPException(404, "Plato no encontrado.")
    return dish_out(d)


@app.post("/api/analyze", response_model=schemas.AnalyzeOut)
def analyze(
    request: Request,
    file: UploadFile = File(...),
    session_id: str = Form("anon"),
    db: Session = Depends(get_db),
):
    if file.content_type not in ALLOWED_TYPES:
        raise HTTPException(415, "Formato no admitido. Sube una imagen JPG, PNG o WEBP.")
    limit = settings.max_upload_mb * 1024 * 1024
    data = file.file.read(limit + 1)
    if len(data) > limit:
        raise HTTPException(413, f"La imagen supera {settings.max_upload_mb} MB.")
    if not data:
        raise HTTPException(400, "Archivo vacío.")

    t0 = time.perf_counter()
    try:
        x = preprocess(data, settings.max_pixels)
    except ImageError as e:
        raise HTTPException(422, str(e))
    top = request.app.state.clf.predict(x, k=3)
    latency = (time.perf_counter() - t0) * 1000

    dishes = {c: dish_by_clase(db, c) for c, _ in top}
    best_clase, best_conf = top[0]
    if best_conf < settings.conf_min:
        nivel = "baja"
    elif best_conf < settings.conf_high:
        nivel = "media"
    else:
        nivel = "alta"

    top3 = [schemas.Candidate(slug=dishes[c].slug, nombre=dishes[c].nombre, confianza=round(p, 4)) for c, p in top]
    rec = Analysis(
        session_id=session_id[:64], predicted_slug=dishes[best_clase].slug, confidence=best_conf,
        level=nivel, top3=json.dumps([t.model_dump() for t in top3], ensure_ascii=False), latency_ms=latency,
    )
    db.add(rec)
    db.commit()

    if nivel == "baja":
        return schemas.AnalyzeOut(
            analysis_id=rec.id, es_comida=False, nivel=nivel,
            mensaje="No parece un plato de nuestro catálogo. Prueba con otra foto (plato completo, buena luz) "
                    "o elige el plato manualmente.",
            top3=top3, plato=None, descripcion="", latencia_ms=round(latency, 1),
        )
    mensaje = (
        "Reconocimos tu plato." if nivel == "alta"
        else "No estamos totalmente seguros. Confirma el plato o elige otro de las opciones."
    )
    return schemas.AnalyzeOut(
        analysis_id=rec.id, es_comida=True, nivel=nivel, mensaje=mensaje, top3=top3,
        plato=dish_out(dishes[best_clase]), descripcion=describe(dishes[best_clase], best_conf, nivel),
        latencia_ms=round(latency, 1),
    )


@app.post("/api/analyses/{analysis_id}/correct", status_code=204)
def correct(analysis_id: int, body: schemas.CorrectIn, db: Session = Depends(get_db)):
    """RF-09: el usuario corrige la clase. Se guarda para mejorar el modelo en el futuro."""
    rec = db.get(Analysis, analysis_id)
    if rec is None:
        raise HTTPException(404, "Análisis no encontrado.")
    if db.get(Dish, body.slug) is None:
        raise HTTPException(404, "Plato no encontrado.")
    rec.corrected_slug = body.slug
    db.commit()


def _meal_out(e: MealEntry, nombre: str) -> schemas.MealOut:
    return schemas.MealOut(id=e.id, fecha=e.fecha, dish_slug=e.dish_slug, nombre=nombre, factor=e.factor, nutricion=scaled(e))


def _summary(db: Session, session_id: str, fecha: str) -> schemas.DaySummary:
    rows = db.execute(
        select(MealEntry, Dish.nombre).join(Dish, Dish.slug == MealEntry.dish_slug)
        .where(MealEntry.session_id == session_id, MealEntry.fecha == fecha).order_by(MealEntry.id)
    ).all()
    entradas = [_meal_out(e, n) for e, n in rows]
    total = schemas.Nutrition(
        kcal=round(sum(e.nutricion.kcal for e in entradas), 1),
        proteinas_g=round(sum(e.nutricion.proteinas_g for e in entradas), 1),
        carbohidratos_g=round(sum(e.nutricion.carbohidratos_g for e in entradas), 1),
        grasas_g=round(sum(e.nutricion.grasas_g for e in entradas), 1),
        sodio_mg=round(sum(e.nutricion.sodio_mg for e in entradas)),
    )
    return schemas.DaySummary(fecha=fecha, entradas=entradas, total=total)


@app.post("/api/meals", response_model=schemas.DaySummary, status_code=201)
def add_meal(body: schemas.MealIn, db: Session = Depends(get_db)):
    """RF-11: suma el plato (con su porción) a la comida del día."""
    d = db.get(Dish, body.dish_slug)
    if d is None:
        raise HTTPException(404, "Plato no encontrado.")
    fecha = body.fecha or datetime.now(PERU_TZ).strftime("%Y-%m-%d")
    n = scaled(d, body.factor)
    db.add(MealEntry(
        session_id=body.session_id, fecha=fecha, dish_slug=d.slug, factor=body.factor, kcal=n.kcal,
        proteinas_g=n.proteinas_g, carbohidratos_g=n.carbohidratos_g, grasas_g=n.grasas_g,
        sodio_mg=n.sodio_mg, analysis_id=body.analysis_id,
    ))
    db.commit()
    return _summary(db, body.session_id, fecha)


@app.get("/api/meals", response_model=schemas.DaySummary)
def get_meals(session_id: str, fecha: str | None = None, db: Session = Depends(get_db)):
    fecha = fecha or datetime.now(PERU_TZ).strftime("%Y-%m-%d")
    return _summary(db, session_id, fecha)


@app.delete("/api/meals/{meal_id}", response_model=schemas.DaySummary)
def delete_meal(meal_id: int, session_id: str, db: Session = Depends(get_db)):
    e = db.get(MealEntry, meal_id)
    if e is None or e.session_id != session_id:
        raise HTTPException(404, "Entrada no encontrada.")
    fecha = e.fecha
    db.delete(e)
    db.commit()
    return _summary(db, session_id, fecha)
