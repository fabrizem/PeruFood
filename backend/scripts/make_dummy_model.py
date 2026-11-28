"""Crea un modelo ONNX FALSO (pesos aleatorios) SOLO para probar que la web funciona
antes de tener tu best.onnx. Sus predicciones NO significan nada.
Uso:  python scripts/make_dummy_model.py [ruta_salida.onnx]"""
import sys
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper

out = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent.parent / "models" / "dummy.onnx"
rng = np.random.default_rng(0)
W = numpy_helper.from_array(rng.normal(0, 6, (3, 40)).astype(np.float32), "W")
B = numpy_helper.from_array(np.zeros(40, dtype=np.float32), "B")
x = helper.make_tensor_value_info("input", TensorProto.FLOAT, ["batch", 3, 224, 224])
y = helper.make_tensor_value_info("logits", TensorProto.FLOAT, ["batch", 40])
nodes = [
    helper.make_node("ReduceMean", ["input"], ["pooled"], axes=[2, 3], keepdims=0),
    helper.make_node("MatMul", ["pooled", "W"], ["mm"]),
    helper.make_node("Add", ["mm", "B"], ["logits"]),
]
g = helper.make_graph(nodes, "dummy", [x], [y], [W, B])
m = helper.make_model(g, opset_imports=[helper.make_opsetid("", 13)])
m.ir_version = 8
onnx.checker.check_model(m)
out.parent.mkdir(parents=True, exist_ok=True)
onnx.save(m, str(out))
print("modelo de prueba guardado en", out)
