# =====================================================================================
# CELDAS ADICIONALES PARA TU NOTEBOOK  (PeruFoodNet_Colab_Completo)
# Pégalas AL FINAL, después de entrenar y evaluar (necesitan: model, class_names, ds_test,
# DEVICE, eval_tf, torch, Image, shutil, os, json, pd ya definidos arriba).
# Cada bloque "# %%" es una celda de Colab.
# =====================================================================================

# %% 1. Exportar a ONNX (lo que usa el backend)
import torch, numpy as np, os
model.eval().cpu()
dummy = torch.randn(1, 3, 224, 224)
try:
    torch.onnx.export(model, dummy, "export/best.onnx", input_names=["input"], output_names=["logits"],
                      dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}},
                      opset_version=17, dynamo=False)          # torch >= 2.5
except TypeError:
    torch.onnx.export(model, dummy, "export/best.onnx", input_names=["input"], output_names=["logits"],
                      dynamic_axes={"input": {0: "batch"}, "logits": {0: "batch"}}, opset_version=17)
print("best.onnx: %.1f MB" % (os.path.getsize("export/best.onnx") / 1e6))
model.to(DEVICE)

# %% 2. PRUEBA DE PARIDAD: el preprocesamiento del backend debe dar lo mismo que eval_tf del notebook
# (si esto falla, la web daría predicciones distintas a las del informe)
# En Colab, antes:  !pip -q install onnxruntime
import onnxruntime as ort
from PIL import Image, ImageOps

MEAN = np.array([0.485, 0.456, 0.406], dtype=np.float32).reshape(3, 1, 1)
STD = np.array([0.229, 0.224, 0.225], dtype=np.float32).reshape(3, 1, 1)


def preprocess_backend(path):  # copia de backend/app/model.py
    img = ImageOps.exif_transpose(Image.open(path)).convert("RGB")
    w, h = img.size
    nw, nh = (256, int(256 * h / w)) if w <= h else (int(256 * w / h), 256)
    img = img.resize((nw, nh), Image.BILINEAR)
    l, t = int(round((nw - 224) / 2.0)), int(round((nh - 224) / 2.0))
    img = img.crop((l, t, l + 224, t + 224))
    a = np.asarray(img, dtype=np.float32).transpose(2, 0, 1) / 255.0
    return ((a - MEAN) / STD)[None].astype(np.float32)


sess = ort.InferenceSession("export/best.onnx", providers=["CPUExecutionProvider"])
cpu_model = model.cpu().eval()
muestras = [p for p, _ in ds_test.samples][::20][:30]  # 30 imágenes de prueba
dif_pix, dif_logit, coinciden = [], [], 0
for p in muestras:
    x_nb = eval_tf(Image.open(p).convert("RGB")).unsqueeze(0).numpy()  # lo que usó el notebook
    x_be = preprocess_backend(p)  # lo que usará la web
    dif_pix.append(np.abs(x_nb - x_be).max())
    with torch.no_grad():
        lt = cpu_model(torch.from_numpy(x_nb)).numpy()
    lo = sess.run(None, {"input": x_be})[0]
    dif_logit.append(np.abs(lt - lo).max())
    coinciden += int(lt.argmax() == lo.argmax())
print(f"dif. máx. de píxeles: {max(dif_pix):.4f} | dif. máx. de logits: {max(dif_logit):.4f} | "
      f"misma predicción: {coinciden}/{len(muestras)}")
# Esperado: misma predicción en (casi) todas. Si hay muchas diferencias, avísame antes de seguir.
model.to(DEVICE)

# %% 3. Calibrar el umbral "no es comida" con tus fotos externas (RF-03 / RNF-05)
# Sube 30-50 fotos propias de platos y 10-20 de objetos que NO sean comida.
# Verás qué confianza dan los objetos y podrás elegir CONF_MIN y CONF_HIGH para el .env del backend.
import pandas as pd
from google.colab import files

subidas = files.upload()
filas = []
for nombre in subidas:
    with torch.no_grad():
        p = torch.softmax(model(eval_tf(Image.open(nombre).convert("RGB")).unsqueeze(0).to(DEVICE)), 1)[0].cpu()
    filas.append((nombre, class_names[int(p.argmax())], float(p.max())))
df_ext = pd.DataFrame(filas, columns=["archivo", "prediccion", "confianza"]).sort_values("confianza")
print(df_ext.to_string(index=False))
# Anota a mano cuáles son comida y cuáles no. Un buen CONF_MIN queda por encima de la confianza de
# los objetos no comestibles y por debajo de la de los platos bien reconocidos.

# %% 4. Descargar lo que necesita el backend
import shutil
for f in ["export/best.onnx", "export/classes.json"]:
    print(f, os.path.exists(f))
shutil.make_archive("export_modelo", "zip", "export")
files.download("export_modelo.zip")
# En tu PC: copia best.onnx y classes.json dentro de  backend/models/
