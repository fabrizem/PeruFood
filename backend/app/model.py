"""Clasificador ONNX. El preprocesamiento replica EXACTAMENTE el eval_tf del notebook:
Resize(256) -> CenterCrop(224) -> ToTensor -> Normalize(ImageNet).
Si cambias el notebook, cambia esto igual (y vuelve a correr la prueba de paridad)."""
import io
import json
from pathlib import Path

import numpy as np
from PIL import Image, ImageOps

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(3, 1, 1)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(3, 1, 1)
RESIZE, CROP = 256, 224


class ImageError(ValueError):
    """La imagen no se pudo leer o es inválida."""


def preprocess(data: bytes, max_pixels: int = 50_000_000) -> np.ndarray:
    try:
        img = Image.open(io.BytesIO(data))
        if img.width * img.height > max_pixels:
            raise ImageError("La imagen es demasiado grande (píxeles).")
        img.load()
    except ImageError:
        raise
    except Exception as exc:  # formato inválido, archivo corrupto, etc.
        raise ImageError("No se pudo leer la imagen. Usa un archivo JPG, PNG o WEBP válido.") from exc

    # Los celulares guardan la rotación en EXIF: sin esto, una foto vertical llega de lado.
    img = ImageOps.exif_transpose(img).convert("RGB")

    w, h = img.size  # Resize(256): el lado MENOR pasa a 256, igual que torchvision
    if w <= h:
        nw, nh = RESIZE, int(RESIZE * h / w)
    else:
        nh, nw = RESIZE, int(RESIZE * w / h)
    img = img.resize((nw, nh), Image.BILINEAR)

    left = int(round((nw - CROP) / 2.0))  # CenterCrop(224)
    top = int(round((nh - CROP) / 2.0))
    img = img.crop((left, top, left + CROP, top + CROP))

    arr = np.asarray(img, dtype=np.float32).transpose(2, 0, 1) / 255.0  # ToTensor
    arr = (arr - MEAN) / STD  # Normalize
    return arr[None, ...].astype(np.float32)


def softmax(logits: np.ndarray) -> np.ndarray:
    z = logits - logits.max(axis=-1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=-1, keepdims=True)


class FoodClassifier:
    def __init__(self, onnx_path: Path, classes_path: Path):
        import onnxruntime as ort

        if not Path(onnx_path).exists():
            raise FileNotFoundError(
                f"No existe el modelo en {onnx_path}. Exporta best.onnx desde Colab y cópialo ahí "
                "(o usa scripts/make_dummy_model.py solo para probar la web)."
            )
        if not Path(classes_path).exists():
            raise FileNotFoundError(f"No existe {classes_path}. Cópialo desde la exportación de Colab.")
        self.classes: list[str] = json.loads(Path(classes_path).read_text(encoding="utf-8"))
        self.session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
        self.input_name = self.session.get_inputs()[0].name
        out_dim = self.session.get_outputs()[0].shape[-1]
        if isinstance(out_dim, int) and out_dim != len(self.classes):
            raise ValueError(f"El modelo tiene {out_dim} salidas pero classes.json tiene {len(self.classes)} clases.")

    def predict(self, x: np.ndarray, k: int = 3) -> list[tuple[str, float]]:
        logits = self.session.run(None, {self.input_name: x})[0]
        probs = softmax(logits)[0]
        idx = np.argsort(probs)[::-1][:k]
        return [(self.classes[i], float(probs[i])) for i in idx]
