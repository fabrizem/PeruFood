from pydantic import BaseModel, Field


class Nutrition(BaseModel):
    kcal: float
    proteinas_g: float
    carbohidratos_g: float
    grasas_g: float
    sodio_mg: float


class DishOut(BaseModel):
    slug: str
    nombre: str
    categoria: str
    descripcion: str
    porcion_desc: str
    nutricion: Nutrition  # por UNA porción estándar
    verificado: bool
    fuente: str


class Candidate(BaseModel):
    slug: str
    nombre: str
    confianza: float  # 0-1


class AnalyzeOut(BaseModel):
    analysis_id: int
    es_comida: bool  # False => no parece un plato del catálogo
    nivel: str  # alta | media | baja
    mensaje: str  # texto para mostrar al usuario
    top3: list[Candidate]
    plato: DishOut | None  # None cuando nivel == "baja"
    descripcion: str  # descripción generada por plantilla (RF-10)
    latencia_ms: float


class CorrectIn(BaseModel):
    slug: str


class MealIn(BaseModel):
    session_id: str = Field(min_length=8, max_length=64)
    dish_slug: str
    factor: float = Field(default=1.0, ge=0.25, le=4.0)
    analysis_id: int | None = None
    fecha: str | None = Field(default=None, pattern=r"^\d{4}-\d{2}-\d{2}$")


class MealOut(BaseModel):
    id: int
    fecha: str
    dish_slug: str
    nombre: str
    factor: float
    nutricion: Nutrition


class DaySummary(BaseModel):
    fecha: str
    entradas: list[MealOut]
    total: Nutrition
