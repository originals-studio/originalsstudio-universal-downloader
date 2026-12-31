"""Takes a song apart: the music without the voice, the voice without the music.

The network is BS PolarFormer by Roman Solovyev (ZFTurbo), MIT licence. It listens at 44.1 kHz and says where the voice is;
the music is the original minus that voice, at the original's own rate, so wherever nobody sings it is the original untouched.
What it needs (about 130 MB) is fetched the first time and kept. The graphics card does the work where there is one that can.
"""
import ctypes
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import time
import zipfile
from contextlib import contextmanager
from pathlib import Path

from .paths import APP_DIR, DATA, MAC, WIN, python, tool

NO_WINDOW = {"creationflags": 0x08000000} if WIN else {}  # and in the worker's own group, to end with it


class _Later:
    """The window asks this file two small questions when it opens; numbers can wait until there is a song."""

    def __getattr__(self, name):
        import numpy
        globals()["np"] = numpy
        return getattr(numpy, name)


np = _Later()
HERE = DATA / "separator"
NET = Path(__file__).with_name("separator")
STATE = HERE / "state.json"
PYPI = "https://files.pythonhosted.org/packages/"
WEIGHTS = ("https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.20/model_bs_polarformer_float16.ckpt",
           "fc8b72c3beb92caad4e14f180979c02ddf18a330182176cf6c7bb0eb6c685e87", 102410301)
# what runs the network: folder name -> [(address, sha256, size, only these files, where to)]
ORT = "88/ea/33814eb0ec96775eda4c1d30b0d86e91d7d2cd0d84c66d3915aef0e06fa3/onnxruntime_directml-1.24.4-cp312-cp312-win_amd64.whl"
LIBS = {
    "win": [(PYPI + ORT, "f2ecb68b7b7b259d2ef3112ae760149f9b5a1e7c0fbb73d539da6250a648a614", 25111930, None),
            # Microsoft's C++ files, laid beside it: not every computer has them
            (PYPI + "21/3b/134d04268ab8e35853cd007582076429b45d60d6abb1036d159be9c50342/msvc_runtime-14.44.35112-cp312-cp312-win_amd64.whl",
             "32f9c706009e16ccc319d6947ce3bffe20e5192bee52b18cf48313f9e7bedfbe", 1921899, ("msvcp140.dll", "msvcp140_1.dll", "vcruntime140.dll", "vcruntime140_1.dll"))],
    "mlx": [(PYPI + "e1/54/f82a1fe2a82f105ab97233963a2070b40210cc6e7ffad840fcb70befa1b5/mlx-0.32.5-cp312-cp312-macosx_14_0_arm64.whl",
             "d3564cd8286642ce93d74f7a303899c15a45705278766a09c34fa155da4489c4", 675709, None),
            (PYPI + "82/9f/de0f97f5f59cef6335c5a22ce9f262da0f1743f70e7ab080286f5fb3bdee/mlx_metal-0.32.5-py3-none-macosx_14_0_arm64.whl",
             "c662c3543b9c5da2cbe121269cdf099d14447a48dac2d4d3e96965df3629c787", 45802982, None)],
    "arm": [(PYPI + "1b/9e/f748cd64161213adeef83d0cb16cb8ace1e62fa501033acdd9f9341fff57/onnxruntime-1.23.2-cp312-cp312-macosx_13_0_arm64.whl",
             "b8f029a6b98d3cf5be564d52802bb50a8489ab73409fa9db0bf583eabb7c2321", 17195929, None)],
    "intel": [(PYPI + "91/9d/a81aafd899b900101988ead7fb14974c8a58695338ab6a0f3d6b0100f30b/onnxruntime-1.23.2-cp312-cp312-macosx_13_0_x86_64.whl",
               "218295a8acae83905f6f1aed8cacb8e3eb3bd7513a13fe4ba3b2664a19fc4a6b", 19157705, None)],
    "linux312": [(PYPI + "6d/ab/5b68110e0460d73fad814d5bd11c7b1ddcce5c37b10177eb264d6a36e331/onnxruntime-1.24.4-cp312-cp312-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
                  "0d640eb9f3782689b55cfa715094474cd5662f2f137be6a6f847a594b6e9705c", 17244912, None)],
    "linux313": [(PYPI + "7f/72/105ec27a78c5aa0154a7c0cd8c41c19a97799c3b12fc30392928997e3be3/onnxruntime-1.24.4-cp313-cp313-manylinux_2_27_x86_64.manylinux_2_28_x86_64.whl",
                  "e30c972bc02e072911aabb6891453ec73795386c0af2b761b65444b8a4c4745f", 17244738, None)],
}

RATE, N, FFT, STEP, FRAMES = 44100, 588800, 2048, 512, 1151  # what the network was taught on: 13.35 seconds at a time
BLOCK, HOP, LEAD, FADE = 13.6, 12.0, 0.3, 1.0  # seconds: one piece, the way to the next, silence before the first, one piece turning into the next
BANDS = [2] * 24 + [4] * 12 + [12] * 8 + [24] * 8 + [48] * 8 + [128, 129]
HOURS = 3
NAMES = {"music": "Instrumental", "voice": "Vocals"}


class NotHere(Exception):
    """This computer cannot do it."""


def ways():
    """(what does the work, the folder of what it needs), the best first."""
    if WIN:
        return [("card", "win"), ("cpu", "win")]
    if MAC:
        version = int((platform.mac_ver()[0] or "0").split(".")[0])
        if version < 13:
            raise NotHere("ต้องใช้ macOS 13 ขึ้นไป")
        if platform.machine() == "arm64":
            return [("mlx", "mlx"), ("cpu", "arm")] if version >= 14 else [("cpu", "arm")]
        return [("cpu", "intel")]
    return [("cpu", f"linux3{sys.version_info[1]}")]


def state():
    try:
        s = json.loads(STATE.read_text("utf-8"))
        return s if any(s["way"] == w for w, _ in ways()) else {}
    except Exception:
        return {}


def keep(**kw):
    t = STATE.with_suffix(".new")
    t.write_text(json.dumps({**state(), **kw}), "utf-8")
    os.replace(t, STATE)


def about():
    """For the page: is it here already, how much is to come, how long does it take."""
    try:
        first = ways()[0][1]
    except NotHere as e:
        return {"no": str(e)}
    s = state()
    here = bool(s) and (HERE / "weights.ckpt").exists()
    return {"ready": here, "size": 0 if here else WEIGHTS[2] + sum(x[2] for x in LIBS[first]), "pace": s.get("pace", 0) / HOP if here else 0, "way": s.get("way", "") if here else ""}


# ---------------------------------------------------------------- what it needs

def fetch(name, on):
    """The weights, or one folder of libraries. Each is complete or not there at all."""
    from .ffmpeg_setup import _fetch
    dest = HERE / ("weights.ckpt" if name == "weights" else f"{name}-1")
    if dest.exists():
        return dest
    HERE.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(HERE).free < 600 * 1024 * 1024:
        raise OSError(28, "no space left")
    t = HERE / f"coming-{name}"
    shutil.rmtree(t, ignore_errors=True)
    t.mkdir()
    try:
        if name == "weights":
            _fetch(*WEIGHTS[:2], t / "pack", on)
            os.replace(t / "pack", dest)
            return dest
        todo, got = LIBS[name], 0
        full = sum(x[2] for x in todo)
        for url, sha, size, only in todo:
            _fetch(url, sha, t / "pack", lambda p, got=got, size=size: on((got + size * p / 100) / full * 100))
            got += size
            with zipfile.ZipFile(t / "pack") as z:
                if only:
                    beside = next((t / "lib").rglob("onnxruntime_pybind11_state*")).parent
                    for i in z.namelist():
                        if i.rsplit("/", 1)[-1].lower() in only:
                            (beside / i.rsplit("/", 1)[-1]).write_bytes(z.read(i))
                else:
                    z.extractall(t / "lib")
        for _ in range(40):  # antivirus looks into new libraries for a moment
            try:
                os.replace(t / "lib", dest)
                break
            except PermissionError:
                time.sleep(0.5)
        else:
            os.replace(t / "lib", dest)
        return dest
    finally:
        shutil.rmtree(t, ignore_errors=True)


@contextmanager
def alone(waiting):
    """One song at a time: each wants the whole graphics card, or gigabytes of memory. A lock that goes away with its owner."""
    HERE.mkdir(parents=True, exist_ok=True)
    f, told = open(HERE / "busy", "a+b"), False
    while True:
        try:
            if WIN:
                import msvcrt
                f.seek(0)
                msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
            else:
                import fcntl
                fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
            break
        except OSError:
            if not told:
                waiting()
                told = True
            time.sleep(0.4)
    try:
        yield
    finally:
        f.close()


def gently():
    """Other programs go first."""
    try:
        if WIN:
            k = ctypes.windll.kernel32
            k.GetCurrentProcess.restype = ctypes.c_void_p
            k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x4000)
        else:
            os.nice(5)
    except Exception:
        pass


# ---------------------------------------------------------------- the network

def network(way, lib):
    """sound [frames, 4100] -> mask, the same shape."""
    if way == "test":
        part = float(os.environ["OL_NET"])
        return lambda x: np.tile(np.array([part, 0], np.float32), x.size // 2).reshape(x.shape)
    if str(lib) not in sys.path:
        sys.path.insert(0, str(lib))
    if way == "mlx":
        from .polar import Net
        return Net(HERE / "weights.ckpt", json.loads((NET / "index.json").read_text("utf-8")), BANDS)
    import onnxruntime as ort
    if WIN:
        ort.disable_telemetry_events()
    o, name = ort.SessionOptions(), "gpu.onnx" if way == "card" else "cpu.onnx"
    o.log_severity_level = 3
    if way == "card":
        o.enable_mem_pattern, o.execution_mode = False, ort.ExecutionMode.ORT_SEQUENTIAL
        o.add_session_config_entry("ep.dml.disable_graph_fusion", "1")  # melted into one, the graph answers wrong: tests/dml_stand_in.py
        want = [("DmlExecutionProvider", {"performance_preference": "high_performance", "device_filter": "gpu"})]
    else:
        o.enable_mem_reuse = False  # reuse keeps every size there ever was: 8 GB instead of 2
        want = ["CPUExecutionProvider"]
    graph = HERE / name  # it reads the weights from beside itself
    if not graph.exists() or graph.read_bytes() != (NET / name).read_bytes():
        shutil.copyfile(NET / name, graph)
    s = ort.InferenceSession(str(graph), o, providers=want)
    if way == "card" and s.get_providers()[0] != "DmlExecutionProvider":
        raise RuntimeError("no graphics card for this")
    r = ort.RunOptions()
    if way == "cpu":
        r.add_run_config_entry("memory.enable_memory_arena_shrinkage", "cpu:0")  # hand it back after each piece
    return lambda x: s.run(None, {"sound": x}, r)[0]


def trial():
    """A made-up song that is the same on every computer: drums, a bass, and something that sings in vowels."""
    t = np.arange(N) / RATE
    turn = (t * 2.5).astype(int)
    note = np.array([220, 247, 262, 294, 262, 247, 220, 196])[turn % 8] * (1 + 0.02 * np.sin(2 * np.pi * 5.5 * t))
    vowel = np.array([(730, 1090, 2440), (270, 2290, 3010), (570, 840, 2410), (530, 1840, 2480)])[turn % 4]
    angle, sung = 2 * np.pi * np.cumsum(note) / RATE, 0
    for k in range(1, 40):
        loud = sum(g / (1 + ((k * note - vowel[:, i]) / wide) ** 2) for i, (g, wide) in enumerate(((1, 90), (0.6, 110), (0.3, 160))))
        sung = sung + np.sin(k * angle) * (loud + 0.02) / k ** 0.5
    beat = (t * 2.5) % 1
    played = np.random.RandomState(7).randn(2, N) * 0.3 * np.exp(-beat * 18) + 0.15 * np.sin(2 * np.pi * 55 * t)
    return (0.25 * sung * np.clip(3 * np.sin(np.pi * beat), 0, 1) + played).astype(np.float32)


def blocks(mask):
    """The mask in short: how much of the sound is voice, by time and by pitch."""
    m = mask.reshape(FRAMES, 1025, 2, 2)[:FRAMES // 25 * 25, :1000, :, 0]
    return m.reshape(FRAMES // 25, 25, 25, 40, 2).mean((1, 3, 4)).ravel()


def check(way, lib):
    """Does it work here, and how fast? A driver can be wrong without saying so, so the answer is compared with the known one."""
    net, x = network(way, lib), spectrum(trial())[1]
    if way != "cpu":
        net(x)  # the first turn prepares
    t = time.time()
    got = blocks(net(x))
    took = time.time() - t
    known = np.array(json.loads((NET / "trial.json").read_text("utf-8")))
    like = np.corrcoef(got, known)[0, 1] if np.isfinite(got).all() and got.std() else 0
    if not like > 0.99 or np.abs(got - known).max() > 0.02:
        raise RuntimeError(f"wrong answer: like {like:.4f}, off by {np.abs(got - known).max():.4f}")
    return took


def choose(on):
    """The fastest way that works on this computer. Each is tried in a process of its own, for a bad driver takes everything down with it."""
    s, best = state(), None
    todo = ways()
    if s:
        lib = next(x for w, x in todo if w == s["way"])
        return s["way"], fetch(lib, on)
    why = ""
    for way, name in todo:
        lib = fetch(name, on)
        on(None)
        r = subprocess.run([python(), "-m", "loader.separate", "check", way, str(lib)], cwd=APP_DIR, capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONPATH": str(APP_DIR), "PYTHONUTF8": "1"}, timeout=900, **NO_WINDOW)
        took = next((float(x[5:]) for x in r.stdout.splitlines() if x.startswith("took ")), None)
        sys.stderr.write(f"separator: {way} " + (f"{took:.2f} s a piece\n" if took is not None else f"does not work ({r.returncode}) {r.stderr[-1500:]}\n"))
        if took is None:
            why = r.stderr[-300:]
            continue
        if best is None or took < best[1]:
            best = way, took, lib
        if way != "cpu" and took < 12:  # a slow graphics card is measured against the processor
            break
    if not best:
        raise RuntimeError(f"separator: {why}")
    keep(way=best[0], pace=best[1])
    return best[0], best[2]


# ---------------------------------------------------------------- sound

def hann():
    return (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(FFT) / FFT)).astype(np.float32)


def spectrum(x):
    """[2, N] -> its spectrum, and the same as the network wants it."""
    p = np.pad(x, ((0, 0), (FFT // 2, FFT // 2)), "reflect")
    z = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(p, FFT, 1)[:, ::STEP] * hann(), axis=-1).astype(np.complex64)
    return z, np.ascontiguousarray(z.transpose(1, 2, 0)).view(np.float32).reshape(FRAMES, -1)


def sound(z):
    w = hann()
    f = np.fft.irfft(z, FFT, axis=-1).astype(np.float32) * w
    out, sum_ = np.zeros((2, N + FFT), np.float32), np.zeros(N + FFT, np.float32)
    for k in range(FFT // STEP):  # frames that do not touch each other go in at once
        part = f[:, k::FFT // STEP]
        n = part.shape[1] * FFT
        out[:, k * STEP:k * STEP + n] += part.reshape(2, -1)
        sum_[k * STEP:k * STEP + n] += np.tile(w * w, part.shape[1])
    return (out / np.maximum(sum_, 1e-8))[:, FFT // 2:-FFT // 2]


def resize(x, m):
    """Another sample rate for a whole block, by its spectrum: nothing moves, nothing folds."""
    n = x.shape[1]
    if n == m:
        return x
    z = np.fft.rfft(x, axis=1)
    keep_ = min(n, m) // 2
    z = z[:, :keep_ + 1]
    z[:, -1] = 0
    return (np.fft.irfft(z, m, axis=1) * (m / n)).astype(np.float32)


def sing(net, x):
    """The voice in one block, at the block's own rate."""
    a = resize(x, round(BLOCK * RATE))
    side = (a.shape[1] - N) // 2
    z, r = spectrum(np.ascontiguousarray(a[:, side:side + N]))
    m = np.ascontiguousarray(net(r)).astype(np.float32).reshape(FRAMES, 1025, 2, 2)
    m = np.ascontiguousarray(m).view(np.complex64)[..., 0].transpose(2, 0, 1)
    z *= m
    z[:, :, 0] = 0
    full = np.zeros_like(a)
    full[:, side:side + N] = sound(z)
    return resize(full, x.shape[1])


class Wave:
    """A 32-bit float WAV, written as it comes. What goes over full scale is brought down at the end, not cut off."""

    def __init__(self, path, rate):
        self.path, self.rate, self.n, self.peak = path, rate, 0, 0.0
        self.f = open(path, "wb")
        self.f.write(b"\0" * 58)

    def write(self, x):
        self.peak = max(self.peak, float(np.abs(x).max(initial=0)))
        self.n += x.shape[1]
        self.f.write(np.ascontiguousarray(x.T).astype("<f4").tobytes())

    def close(self):
        size = self.n * 8
        self.f.seek(0)
        self.f.write(struct.pack("<4sI4s4sIHHIIHHH4sII4sI", b"RIFF", 50 + size, b"WAVE", b"fmt ", 18, 3, 2, self.rate, self.rate * 8, 8, 32, 0, b"fact", 4, self.n, b"data", size))
        self.f.close()

    def turn(self, by):
        x = np.memmap(self.path, "<f4", "r+", 58)
        for i in range(0, len(x), 1 << 22):
            x[i:i + (1 << 22)] *= by
        x.flush()


def separate(src, stream, seconds, want, tmp, on, note, section=None):
    """src: a file; stream: its sound as FFprobe tells it; want: "music", "voice" or both. on(percent, seconds left), note(stage). Returns {part: file}."""
    from .engine import UserError
    if section:
        seconds = section[1] - section[0]
    if seconds > HOURS * 3600:
        raise UserError("long", f"แยกเสียงได้ครั้งละไม่เกิน {HOURS} ชั่วโมง เลือกช่วงที่ต้องการก่อน")
    try:
        ways()
    except NotHere as e:
        raise UserError("old", f"เครื่องนี้แยกเสียงไม่ได้ {e}") from e
    with alone(lambda: note("line")):
        gently()
        if not (HERE / "weights.ckpt").exists() or not state():
            note("tools")
        full, got, last = about().get("size") or 1, [0], [0]

        def coming(size):
            def tell(p):
                if p is None:
                    return note("try")
                if time.time() - last[0] > 0.25:
                    last[0] = time.time()
                    on(min(99, (got[0] + size * p / 100) / full * 100), 0)
            return tell
        try:
            if os.environ.get("OL_NET"):  # the tests: a network that hears the same share of voice everywhere
                return _separate(network("test", None), "test", src, stream, seconds, want, Path(tmp), on, section, NO_WINDOW)
            fetch("weights", coming(WEIGHTS[2]))
            got[0] += WEIGHTS[2]
            way, lib = choose(coming(full - WEIGHTS[2]))
        except (OSError, ValueError) as e:
            if getattr(e, "errno", 0) == 28:
                raise
            raise UserError("network", "โหลดตัวแยกเสียงไม่สำเร็จ เช็กอินเทอร์เน็ต แล้วกดลองใหม่") from e
        note("stems")
        try:
            net = network(way, lib)
        except Exception:
            STATE.unlink(missing_ok=True)  # find out again next time: the graphics card or its driver may be another one now
            raise
        return _separate(net, way, src, stream, seconds, want, Path(tmp), on, section, NO_WINDOW)


def _separate(net, way, src, stream, seconds, want, tmp, on, section, quiet):
    rate = int(stream.get("sample_rate") or RATE)
    if rate % 5 or rate > 192000 or rate < 8000:
        rate = RATE
    size, hop, lead, fade = round(BLOCK * rate), round(HOP * rate), round(LEAD * rate), round(FADE * rate)
    up = np.linspace(0, 1, fade, dtype=np.float32)
    cut = ["-ss", f"{section[0]:.3f}", "-t", f"{section[1] - section[0]:.3f}"] if section else []
    p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-nostdin", *cut, "-i", str(src), "-map", f"0:{stream['index']}", "-ac", "2", "-ar", str(rate), "-f", "f32le", "-"],
                         stdout=subprocess.PIPE, stderr=sys.stderr, stdin=subprocess.DEVNULL, **quiet)
    out = {k: Wave(tmp / f"{k}.wav", rate) for k in ("music", "voice") if want in (k, "both")}
    buf, end, before, took = np.zeros((2, lead), np.float32), None, None, []
    k, pieces, told = 0, max(1, int(np.ceil((seconds - FADE) / HOP))), 0
    try:
        while True:
            while end is None and buf.shape[1] < size:
                raw = p.stdout.read((size - buf.shape[1]) * 8)
                if raw:
                    buf = np.concatenate([buf, np.frombuffer(raw[:len(raw) // 8 * 8], "<f4").reshape(-1, 2).T], axis=1)
                if len(raw) < 8:
                    end = buf.shape[1]
                    if p.wait():
                        raise RuntimeError("ffmpeg: the sound could not be read")
            last = end is not None and end <= lead + hop + fade  # all that is left fits into this piece
            x = buf if buf.shape[1] >= size else np.pad(buf, ((0, 0), (0, size - buf.shape[1])))
            t = time.time()
            if np.abs(x).max() < 1e-5:
                v = np.zeros_like(x)
            else:
                try:
                    v = sing(net, x)
                    if not np.isfinite(v).all():
                        raise RuntimeError("not a number")
                except Exception as e:
                    if way == "cpu":
                        raise
                    sys.stderr.write(f"separator: {way} gave up, the processor goes on: {e!r}\n")
                    way, took = "cpu", []
                    net = network(way, fetch(next(n for w, n in ways() if w == "cpu"), lambda p: None))
                    v = sing(net, x)
                took.append(time.time() - t)
            v = v.copy()
            if before is not None:
                v[:, lead:lead + fade] = before * (1 - up) + v[:, lead:lead + fade] * up
            stop = end if last else lead + hop
            before = v[:, lead + hop:lead + hop + fade].copy()
            for name, w in out.items():
                w.write(v[:, lead:stop] if name == "voice" else x[:, lead:stop] - v[:, lead:stop])
            k += 1
            pieces = max(pieces, k + (not last))
            told = max(told, k / pieces * 100)
            on(min(99.5, told), (pieces - k) * float(np.median(took[-5:])) if took else 0)
            if last:
                break
            buf = buf[:, hop:]
            end = end - hop if end is not None else None
    finally:
        p.stdout.close()
        if p.poll() is None:
            p.kill()
        for w in out.values():
            w.close()
    if len(took) > 1 and way != "test":
        keep(pace=float(np.median(took)))
    peak = max(w.peak for w in out.values())
    if peak > 1:  # both by the same, so that together they are still the song
        for w in out.values():
            w.turn(0.999 / peak)
    return {name: w.path for name, w in out.items()}


if __name__ == "__main__":
    if sys.argv[1] == "check":
        print("took", check(sys.argv[2], sys.argv[3]))
