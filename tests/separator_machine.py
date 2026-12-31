"""The voice separator on a real computer, as the program uses it: fetches what it needs, tries this computer's ways, takes a song apart.

    python tests/separator_machine.py
"""
import json
import os
import platform
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
HOME = Path(tempfile.mkdtemp())
os.environ.update(OL_HOME=str(HOME), PYTHONPATH=str(ROOT / "app"), PYTHONUTF8="1")
sys.path.insert(0, str(ROOT / "app"))
sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)

import numpy as np  # noqa: E402

from loader import ffmpeg_setup, separate  # noqa: E402

bad = []


def check(name, ok, more=""):
    print("ok  " if ok else "FAIL", name, more)
    if not ok:
        bad.append(name)


def read(p):
    from loader.paths import tool
    raw = subprocess.check_output([tool("ffmpeg"), "-v", "error", "-i", str(p), "-f", "f32le", "-ac", "2", "-"])
    return np.frombuffer(raw, "<f4").reshape(-1, 2)


print(platform.platform(), platform.machine(), sys.version.split()[0], os.cpu_count(), "cores")
ffmpeg_setup.install()
print("ways", separate.ways(), separate.about())
x = np.clip(np.concatenate([separate.trial(), separate.trial()[:, :300000]], 1).T * 0.7, -1, 1)
song = HOME / "song.wav"
with wave.open(str(song), "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(44100)
    w.writeframes((x * 32767).astype("<i2").tobytes())

t = time.time()
req = {"do": "make", "srcs": [{"path": str(song)}], "spec": {"format": "wav", "stem": "both", "depth": 32}, "folder": str(HOME / "out"), "tmp": str(HOME / "work"), "cfg": {}}
p = subprocess.run([sys.executable, "-m", "loader.engine", "--light"], input=json.dumps(req) + "\n", capture_output=True, encoding="utf-8", errors="replace", timeout=900)
said = [json.loads(x) for x in p.stdout.splitlines()]
print(p.stderr[-3500:])
print("stages", [m["stage"] for m in said if m["ev"] == "stage"], f"{time.time() - t:.0f} s")
check("taken apart", bool(said) and said[-1]["ev"] == "result", "" if said and said[-1]["ev"] == "result" else said[-1:])
print("now", separate.about())
if not bad:
    music, voice = (read(f["path"]) for f in said[-1]["value"]["files"])
    whole = read(song)
    check("as long as the song", music.shape == voice.shape == whole.shape, f"{music.shape} {whole.shape}")
    check("together the song again", np.abs(music + voice - whole).max() < 1e-4)

# the other ways, one by one, whatever was chosen
for way, name in separate.ways():
    lib = separate.fetch(name, lambda p: None)
    r = subprocess.run([sys.executable, "-m", "loader.separate", "check", way, str(lib)], capture_output=True, encoding="utf-8", errors="replace", timeout=900)
    print("way", way, r.returncode, r.stdout.strip(), r.stderr.strip()[-700:])
    if way == "cpu":
        check("the processor can always do it", r.returncode == 0)
if platform.system() == "Windows":  # no graphics card in this computer, but Windows' own stand-in runs the same steps
    r = subprocess.run([sys.executable, "-c", """
import sys, json, time, numpy as np
sys.path.insert(0, sys.argv[1])
import onnxruntime as ort
from loader import separate as P
print(ort.get_available_providers())
for kw in ({"device_filter": "any", "performance_preference": "default"}, {"device_id": "0"}, {"device_id": "1"}):
    o = ort.SessionOptions(); o.enable_mem_pattern = False
    try:
        s = ort.InferenceSession(str(P.HERE / "gpu.onnx") if (P.HERE / "gpu.onnx").exists() else "", o, providers=[("DmlExecutionProvider", kw)])
        t = time.time(); got = P.blocks(s.run(None, {"sound": P.spectrum(P.trial())[1]})[0]); known = np.array(json.loads((P.NET / "trial.json").read_text()))
        print(kw, s.get_providers(), "like", np.corrcoef(got, known)[0, 1], round(time.time() - t, 1), "s"); break
    except Exception as e:
        print(kw, repr(e)[:400])
""", str(separate.HERE / "win-1")], capture_output=True, encoding="utf-8", errors="replace", timeout=900)
    print("stand-in:", r.stdout, r.stderr[-1500:])
print("##[notice]all good" if not bad else f"##[error]{bad}")
sys.exit(bool(bad))
