# PeruFoodNet Web — Clasificación de platos peruanos y balance calórico

Proyecto de Inteligencia Artificial (UPAO). Clasificador ResNet-18 (40 platos) + API + web.

```
proyecto-ia-peru/
  notebooks/celdas_adicionales_colab.py   <- celdas para exportar tu modelo a ONNX y probar la paridad
  backend/                                <- API (FastAPI + SQLite + ONNX Runtime)
  frontend/                               <- web React + Vite
```

## 1. Obtener el modelo (una sola vez, en Colab)
1. Abre tu notebook y entrena/evalúa como siempre.
2. Pega las celdas de `notebooks/celdas_adicionales_colab.py` al final y ejecútalas.
3. Descarga `export_modelo.zip` y copia **`best.onnx`** y **`classes.json`** a `backend/models/`
   (reemplaza el `classes.json` de ejemplo: debe ser el de TU entrenamiento).

## 2. Levantar el backend (VS Code, terminal dentro de la carpeta `backend`)
Windows (PowerShell):
```
py -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
```
Mac/Linux: `python3 -m venv .venv && source .venv/bin/activate` y el resto igual.
Documentación interactiva: http://localhost:8000/docs

Si aún no tienes el modelo, para probar SOLO el flujo de la web:
`python scripts/make_dummy_model.py models/best.onnx` (modelo falso: sus predicciones no significan nada).

## 2b. Levantar la web (segunda terminal, carpeta `frontend`; requiere Node.js 18+)
```
npm install
npm run dev
```
Abre http://localhost:5173 (el backend debe estar encendido en el puerto 8000; Vite reenvía `/api` solo).
Para probar desde el celular en la misma red Wi-Fi: `npm run dev -- --host` y abre la IP que muestre.

## 3. Pruebas automáticas
`python -m pytest -q`  (usan un modelo falso, no necesitan tu best.onnx)

## 4. Cosas que el equipo debe completar
- `backend/data/nutricion.csv`: valores **estimados** por porción. Verifícalos con una fuente (CENAN/INS o USDA),
  anota la fuente en la columna `fuente` y cambia `verificado` a `si`.
- `backend/.env` (copia de `.env.example`): ajusta `CONF_MIN` / `CONF_HIGH` tras la prueba con fotos externas.
- `backend/data/metrics.json`: se muestra en la página "Sobre el modelo"; actualízalo si reentrenas.

## Endpoints
| Método | Ruta | Para qué |
|---|---|---|
| POST | `/api/analyze` | Foto -> top-3, confianza, nutrición por porción, descripción (RF-01..06, 08, 10) |
| POST | `/api/analyses/{id}/correct` | El usuario corrige el plato (RF-09) |
| GET | `/api/dishes`, `/api/dishes/{slug}` | Catálogo de los 40 platos |
| POST/GET/DELETE | `/api/meals` | Comida del día con totales (RF-11) |
| GET | `/api/model-info` | Métricas del informe |
| GET | `/api/health` | Estado |

## Notas de diseño
- El preprocesamiento (`app/model.py`) replica el `eval_tf` del notebook; la celda 2 de Colab lo comprueba.
- No se guardan las fotos de los usuarios. Se guardan análisis (clase, confianza) y correcciones.
- Las calorías son aproximadas y referenciales; la web no sustituye consejo nutricional profesional.
