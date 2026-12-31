"""Compares the graph for graphics cards, run by DirectML on Windows' software card, with the processor's answer.  python tests/dml_stand_in.py make | compare"""
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from loader import separate as P  # noqa: E402

FRAMES, D = 151, Path("standin")
if sys.argv[1] == "make":
    D.mkdir(exist_ok=True)
    if not (D / "weights.ckpt").exists():
        urllib.request.urlretrieve(P.WEIGHTS[0], D / "weights.ckpt")
    subprocess.check_call([sys.executable, str(ROOT / "build/separator/make.py"), str(D / "weights.ckpt"), str(D), str(FRAMES)])
    P.spectrum(P.trial())[1][:FRAMES].astype("<f4").tofile(D / "in.f32")
    lib = P.fetch("win", lambda p: None)
    for f in lib.rglob("DirectML.dll"):
        (D / "DirectML.dll").write_bytes(f.read_bytes())
else:
    sys.path.insert(0, str(P.HERE / "win-1"))
    import onnxruntime as ort
    x = np.fromfile(D / "in.f32", "<f4").reshape(FRAMES, -1)
    s = ort.InferenceSession(str(D / "cpu.onnx"), providers=["CPUExecutionProvider"])
    a, b = s.run(None, {"sound": x})[0], np.fromfile(D / "out.f32", "<f4").reshape(FRAMES, -1)
    like = np.corrcoef(a.ravel(), b.ravel())[0, 1]
    print("like", like, "off by", np.abs(a - b).max(), "of", np.abs(a).max())
    sys.exit(not like > 0.999)
