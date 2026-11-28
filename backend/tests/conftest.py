import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TMP = Path(tempfile.mkdtemp())
subprocess.run([sys.executable, str(ROOT / "scripts" / "make_dummy_model.py"), str(TMP / "m.onnx")], check=True)
os.environ["MODEL_PATH"] = str(TMP / "m.onnx")
os.environ["DATABASE_URL"] = f"sqlite:///{TMP / 'test.db'}"
os.environ["CONF_MIN"] = "0.0"   # el modelo falso casi nunca da confianza alta; se prueban los niveles aparte
os.environ["CONF_HIGH"] = "0.99"
sys.path.insert(0, str(ROOT))
