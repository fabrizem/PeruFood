"""Configuración del backend (variables de entorno o archivo .env)."""
import os
from dataclasses import dataclass
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _load_dotenv() -> None:
    env = BASE_DIR / ".env"
    if not env.exists():
        return
    for line in env.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#") and "=" in line:
            k, v = line.split("=", 1)
            os.environ.setdefault(k.strip(), v.strip())


_load_dotenv()


def _path(name: str, default: str) -> Path:
    p = Path(os.getenv(name, default))
    return p if p.is_absolute() else BASE_DIR / p


@dataclass(frozen=True)
class Settings:
    model_path: Path = _path("MODEL_PATH", "models/best.onnx")
    classes_path: Path = _path("CLASSES_PATH", "models/classes.json")
    nutrition_csv: Path = _path("NUTRITION_CSV", "data/nutricion.csv")
    metrics_json: Path = _path("METRICS_JSON", "data/metrics.json")
    database_url: str = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR / 'peru_food.db'}")
    conf_min: float = float(os.getenv("CONF_MIN", "0.35"))
    conf_high: float = float(os.getenv("CONF_HIGH", "0.70"))
    max_upload_mb: int = int(os.getenv("MAX_UPLOAD_MB", "10"))
    max_pixels: int = int(os.getenv("MAX_PIXELS", str(50_000_000)))
    cors_origins: tuple = tuple(
        o.strip()
        for o in os.getenv("CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",")
        if o.strip()
    )


settings = Settings()
