"""Carga data/nutricion.csv (fuente de verdad del catálogo) hacia la base de datos."""
import csv
import re
import unicodedata
from pathlib import Path

from sqlalchemy.orm import Session

from .db import Dish

NUM_FIELDS = ("kcal", "proteinas_g", "carbohidratos_g", "grasas_g", "sodio_mg")


def slugify(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-z0-9]+", "-", t.lower()).strip("-")


def read_csv(path: Path) -> list[dict]:
    with open(path, encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def seed_dishes(db: Session, csv_path: Path, classes: list[str]) -> int:
    """Inserta o actualiza los platos. Falla si una clase del modelo no tiene fila en el CSV."""
    rows = read_csv(csv_path)
    by_clase = {r["clase"].strip(): r for r in rows}
    missing = [c for c in classes if c not in by_clase]
    if missing:
        raise ValueError(f"Clases del modelo sin datos nutricionales en {csv_path.name}: {missing}")
    for clase in classes:
        r = by_clase[clase]
        values = {k: float(r[k]) for k in NUM_FIELDS}
        slug = slugify(r.get("nombre") or clase)
        dish = db.get(Dish, slug) or Dish(slug=slug)
        dish.clase = clase
        dish.nombre = r["nombre"].strip()
        dish.categoria = r["categoria"].strip()
        dish.descripcion = r["descripcion"].strip()
        dish.porcion_desc = r["porcion"].strip()
        dish.verificado = r.get("verificado", "no").strip().lower() in ("si", "sí", "yes", "1", "true")
        dish.fuente = r.get("fuente", "").strip()
        for k, v in values.items():
            setattr(dish, k, v)
        db.add(dish)
    db.commit()
    return len(classes)
