import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.main import app
from app.model import preprocess


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def jpeg(size=(800, 600), color=(200, 120, 40), exif_orientation=None) -> bytes:
    im = Image.new("RGB", size, color)
    buf = io.BytesIO()
    if exif_orientation:
        ex = Image.Exif(); ex[274] = exif_orientation
        im.save(buf, "JPEG", exif=ex)
    else:
        im.save(buf, "JPEG")
    return buf.getvalue()


def test_health_and_catalog(client):
    assert client.get("/api/health").json() == {"status": "ok", "clases": 40}
    dishes = client.get("/api/dishes").json()
    assert len(dishes) == 40 and all(d["nutricion"]["kcal"] > 0 for d in dishes)
    assert client.get("/api/dishes/lomo-saltado").json()["nombre"] == "Lomo saltado"
    assert client.get("/api/dishes/no-existe").status_code == 404


def test_preprocess_shape_and_exif():
    x = preprocess(jpeg((1600, 1200)))
    assert x.shape == (1, 3, 224, 224) and x.dtype.name == "float32"
    # una foto 1600x1200 marcada con rotación EXIF 6 debe tratarse como vertical (1200x1600)
    from PIL import ImageOps
    rotated = ImageOps.exif_transpose(Image.open(io.BytesIO(jpeg((1600, 1200), exif_orientation=6))))
    assert rotated.size == (1200, 1600)
    assert preprocess(jpeg((1600, 1200), exif_orientation=6)).shape == (1, 3, 224, 224)


def test_analyze_flow(client):
    r = client.post("/api/analyze", files={"file": ("p.jpg", jpeg(), "image/jpeg")}, data={"session_id": "sesion-test-1"})
    assert r.status_code == 200, r.text
    j = r.json()
    assert len(j["top3"]) == 3 and j["top3"][0]["confianza"] >= j["top3"][1]["confianza"]
    assert j["nivel"] in ("alta", "media") and j["plato"] and "kcal" in j["descripcion"]
    # corrección del usuario (RF-09)
    assert client.post(f"/api/analyses/{j['analysis_id']}/correct", json={"slug": "ceviche"}).status_code == 204
    assert client.post("/api/analyses/999999/correct", json={"slug": "ceviche"}).status_code == 404
    assert client.post(f"/api/analyses/{j['analysis_id']}/correct", json={"slug": "nada"}).status_code == 404


def test_analyze_rejections(client):
    assert client.post("/api/analyze", files={"file": ("a.txt", b"hola", "text/plain")}).status_code == 415
    assert client.post("/api/analyze", files={"file": ("a.jpg", b"no es imagen", "image/jpeg")}).status_code == 422
    assert client.post("/api/analyze", files={"file": ("a.jpg", b"", "image/jpeg")}).status_code == 400
    big = b"0" * (10 * 1024 * 1024 + 5)
    assert client.post("/api/analyze", files={"file": ("a.jpg", big, "image/jpeg")}).status_code == 413


def test_low_confidence_level(client, monkeypatch):
    from app import main
    monkeypatch.setattr(main, "settings", type("S", (), {**{k: getattr(main.settings, k) for k in ("max_upload_mb", "max_pixels")}, "conf_min": 0.999, "conf_high": 0.9999})())
    r = client.post("/api/analyze", files={"file": ("p.jpg", jpeg(), "image/jpeg")}).json()
    assert r["nivel"] == "baja" and r["es_comida"] is False and r["plato"] is None


def test_meals_totals(client):
    sid = "sesion-test-2"
    client.post("/api/meals", json={"session_id": sid, "dish_slug": "ceviche", "factor": 1})
    r = client.post("/api/meals", json={"session_id": sid, "dish_slug": "lomo-saltado", "factor": 0.5})
    assert r.status_code == 201
    j = r.json()
    assert len(j["entradas"]) == 2
    assert j["total"]["kcal"] == pytest.approx(320 + 450, abs=0.2)
    # otra sesión no ve estos datos
    assert client.get("/api/meals", params={"session_id": "otra-sesion-xx"}).json()["entradas"] == []
    # borrar
    mid = j["entradas"][0]["id"]
    assert client.delete(f"/api/meals/{mid}", params={"session_id": "otra-sesion-xx"}).status_code == 404
    after = client.delete(f"/api/meals/{mid}", params={"session_id": sid}).json()
    assert len(after["entradas"]) == 1
    assert client.post("/api/meals", json={"session_id": sid, "dish_slug": "ceviche", "factor": 9}).status_code == 422
