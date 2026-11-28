"""Base de datos (SQLite por defecto). Guarda el catálogo, los análisis y la comida del día.
NO se guardan las fotos de los usuarios."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

from .config import settings


def utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Dish(Base):
    __tablename__ = "dishes"
    slug: Mapped[str] = mapped_column(String(80), primary_key=True)
    clase: Mapped[str] = mapped_column(String(80), unique=True)  # nombre EXACTO de la clase del modelo
    nombre: Mapped[str] = mapped_column(String(80))
    categoria: Mapped[str] = mapped_column(String(30))
    descripcion: Mapped[str] = mapped_column(Text)
    porcion_desc: Mapped[str] = mapped_column(String(160))
    kcal: Mapped[float] = mapped_column(Float)
    proteinas_g: Mapped[float] = mapped_column(Float)
    carbohidratos_g: Mapped[float] = mapped_column(Float)
    grasas_g: Mapped[float] = mapped_column(Float)
    sodio_mg: Mapped[float] = mapped_column(Float)
    verificado: Mapped[bool] = mapped_column(Boolean, default=False)
    fuente: Mapped[str] = mapped_column(String(200), default="")


class Analysis(Base):
    __tablename__ = "analyses"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    predicted_slug: Mapped[str] = mapped_column(String(80))
    confidence: Mapped[float] = mapped_column(Float)
    level: Mapped[str] = mapped_column(String(12))  # alta | media | baja
    top3: Mapped[str] = mapped_column(Text)  # JSON
    corrected_slug: Mapped[str | None] = mapped_column(String(80), nullable=True)  # corrección del usuario (RF-09)
    latency_ms: Mapped[float] = mapped_column(Float, default=0.0)


class MealEntry(Base):
    __tablename__ = "meal_entries"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    session_id: Mapped[str] = mapped_column(String(64), index=True)
    fecha: Mapped[str] = mapped_column(String(10), index=True)  # YYYY-MM-DD (hora de Perú)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow)
    dish_slug: Mapped[str] = mapped_column(ForeignKey("dishes.slug"))
    factor: Mapped[float] = mapped_column(Float, default=1.0)  # múltiplo de la porción estándar
    kcal: Mapped[float] = mapped_column(Float)
    proteinas_g: Mapped[float] = mapped_column(Float)
    carbohidratos_g: Mapped[float] = mapped_column(Float)
    grasas_g: Mapped[float] = mapped_column(Float)
    sodio_mg: Mapped[float] = mapped_column(Float)
    analysis_id: Mapped[int | None] = mapped_column(ForeignKey("analyses.id"), nullable=True)


_connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_url, connect_args=_connect_args)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


def init_db() -> None:
    Base.metadata.create_all(engine)
