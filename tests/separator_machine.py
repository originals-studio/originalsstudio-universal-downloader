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
print("ways", separate.ways(), f"{separate.memory() / separate.GB:.1f} GB", separate.about())
x = np.clip(np.concatenate([separate.trial(), separate.trial()[:, :300000]], 1).T * 0.7, -1, 1)
song = HOME / "song.wav"
with wave.open(str(song), "wb") as w:
    w.setnchannels(2), w.setsampwidth(2), w.setframerate(44100)
    w.writeframes((x * 32767).astype("<i2").tobytes())

t = time.time()
req = {"do": "make", "srcs": [{"path": str(song)}], "spec": {"format": "wav", "stem": "music+voice", "depth": 32}, "folder": str(HOME / "out"), "tmp": str(HOME / "work"), "cfg": {}}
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


# several parts: first one network goes over all the pieces, then the other, so that they never lie in memory together
t = time.time()
req = {**req, "spec": {"format": "wav", "stem": "voice+bass+drums+other", "depth": 32}, "folder": str(HOME / "parts")}
p = subprocess.run([sys.executable, "-m", "loader.engine", "--light"], input=json.dumps(req) + "\n", capture_output=True, encoding="utf-8", errors="replace", timeout=1500)
said = [json.loads(x) for x in p.stdout.splitlines()]
print(p.stderr[-1500:], f"{time.time() - t:.0f} s")
check("the four parts", bool(said) and said[-1]["ev"] == "result", "" if said and said[-1]["ev"] == "result" else said[-1:])
if said and said[-1]["ev"] == "result":
    got = [read(f["path"]) for f in said[-1]["value"]["files"]]
    check("the three that play are heard, and no voice where nobody sings", len(got) == 4 and all(g.shape == x.shape and (np.abs(g).max() > 0.01) == (k > 0) for k, g in enumerate(got)), [(g.shape, float(np.abs(g).max())) for g in got])
    check("together the song again", np.abs(sum(got) - read(song)).max() < 1e-4)
    check("one network after the other", " pieces at a time" in p.stderr and "no pieces at a time" not in p.stderr.split("small on")[-1])



def tried(net, way, name, part="voice"):
    for f in separate.files(net, [part]):
        separate.fetch(f, lambda p: None)
    r = subprocess.run([sys.executable, "-m", "loader.separate", "check", net, way, str(separate.fetch(name, lambda p: None)), part], capture_output=True, encoding="utf-8", errors="replace", timeout=1500)
    print("way", net, way, part, r.returncode, r.stdout.strip(), r.stderr.strip()[-700:])
    return r.returncode == 0


# every way, one by one, whatever was chosen
for way, name in separate.ways():
    ok = tried("polar", way, name)
    if way != "card":
        check(f"PolarFormer by {way}", ok)
        check(f"the small one by {way}", tried("small", way, name, "drums"))
    if way == "mlx":
        check("the big one by mlx", all([tried("large", way, name, p) for p in ("voice", "bass")]))
# a part only Meta's network knows, through the program itself
if "bass" in sys.argv[1:]:
    t = time.time()
    req["spec"]["stem"], req["folder"] = "bass+drums", str(HOME / "out2")
    p = subprocess.run([sys.executable, "-m", "loader.engine", "--light"], input=json.dumps(req) + "\n", capture_output=True, encoding="utf-8", errors="replace", timeout=1800)
    said = [json.loads(x) for x in p.stdout.splitlines()]
    print(p.stderr[-1500:], f"{time.time() - t:.0f} s", separate.state())
    check("bass and drums", said[-1]["ev"] == "result" and len(said[-1]["value"]["files"]) == 2, said[-1:])
print("##[notice]all good" if not bad else f"##[error]{bad}")
sys.exit(bool(bad))
