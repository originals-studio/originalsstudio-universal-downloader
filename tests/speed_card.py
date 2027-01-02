"""Which way of writing the networks' steps DirectML runs right, and how fast: on Windows' software card, against the processor's answer."""
import os
import shutil
import subprocess
import sys
import time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from loader import fission as F, separate as P  # noqa: E402
D = Path("standin").absolute()
for f in P.files("small", list(P.PACKS)):
    P.fetch(f, lambda p: None)
lib = P.fetch("win", lambda p: None)
for f in lib.rglob("DirectML.dll"):
    (D / "DirectML.dll").write_bytes(f.read_bytes())
packs = D / "packs"
packs.mkdir(exist_ok=True)
shutil.move(P.HERE / "small.bin", packs / "small.bin")
(packs / "fission.json").write_bytes((P.NET / "fission.json").read_bytes())
sys.path.insert(0, str(lib))
import onnxruntime as ort  # noqa: E402


def cpu(g, d):
    o = ort.SessionOptions()
    o.enable_mem_reuse, o.log_severity_level = False, 3
    return ort.InferenceSession(str(g), o, providers=["CPUExecutionProvider"]).run(None, d)[0]


x = F.trial()
asks = {}
for q in sys.argv[1:]:
    subprocess.check_call([sys.executable, str(ROOT / "build/separator/fission.py"), "x", "x", str(packs), str(packs)], env={**os.environ, "Q": "" if q == "none" else q, "ONLY": "small"}, stdout=subprocess.DEVNULL)
    if not asks:
        heard = cpu(packs / "small-e-cpu.onnx", {"mel": F.mel(x)})
        asks["e"] = {"mel": F.mel(x)}, heard
        d = {"spectrum": F.given(F.spectrum(x)[None]), "heard": heard}
        asks["s"] = d, cpu(packs / "small-s-cpu.onnx", d)
    for part, (d, right) in asks.items():
        for k, a in d.items():
            np.ascontiguousarray(a).astype("<f4").tofile(D / f"in.{k}")
        for how in ("alone", "fused"):
            t = time.time()
            try:
                r = subprocess.run([str(D / "run.exe"), str(packs / f"small-{part}.onnx"), str(D / "in"), str(D / "out")], env={**os.environ, "HOW": how}, capture_output=True, text=True, timeout=1500)
                said = [w for w in r.stdout.splitlines() if w.startswith("run") or r.returncode]
                y = np.fromfile(D / "out.0", "<f4").reshape(right.shape).astype("f8") if r.returncode == 0 else right * np.nan
            except subprocess.TimeoutExpired:
                said, y = ["no answer"], right * np.nan
            print(q, part, how, f"{time.time() - t:.0f} s", said, "dB", round(float(10 * np.log10((right.astype("f8") ** 2).sum() / ((y - right) ** 2).sum())), 1), flush=True)
