"""Takes a song apart: the music without the voice, the voice, the bass, the drums, and the other instruments.

Two kinds of networks, all at 44.1 kHz, all under the MIT licence:
  small, large  Stem Fission by Meta (fission.py), for graphics cards and Apple's chips: the best there is
  polar         BS PolarFormer by Roman Solovyev (ZFTurbo), for computers without them; it knows the voice only
The music is the original minus the voice, at the original's own rate, so wherever nobody sings it is the original untouched.
The other instruments are what all three leave, so voice, bass, drums and others laid together are the song again.
What a computer needs is fetched the first time and kept. Each way is tried against a known answer before it gets a song.
"""
import ctypes
import hashlib
import json
import os
import platform
import shutil
import struct
import subprocess
import sys
import threading
import time
import zipfile
from contextlib import contextmanager
from functools import lru_cache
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
PLACE, FOLDER = DATA / "separator-place.txt", "Universal Downloader - Separator"  # where somebody moved it, and what it is called there
NET = Path(__file__).with_name("separator")
STATE = DATA / "separator" / "state.json"
SPARE = 500 * 1024 ** 2  # left free on the drive
PYPI = "https://files.pythonhosted.org/packages/"
# Meta's weights: the same numbers in half precision, and from Meta itself, twice as long, should those ever be gone
HALF = "https://huggingface.co/arraypress/stems-fission/resolve/259647a2626b0cb7b11578d64ca9b676a3cdb8e0/stems-fission-"
META = "https://huggingface.co/facebook/stem-fission/resolve/42d524af9997186360cc6a5dcc227c6100ac178a/"
ZF = "https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/download/v1.0.20/model_bs_polarformer_float16.ckpt"
# the networks' weights: our file -> (its sha256, its size, [where its parts come from: (address, sha256, size)], the first that works).
# From parts it is put together here (fission.assemble), and has to come out exactly as build/separator/fission.py made it.
WEIGHTS = {
    "weights.ckpt": ("fc8b72c3beb92caad4e14f180979c02ddf18a330182176cf6c7bb0eb6c685e87", 102410301, [[(ZF, "fc8b72c3beb92caad4e14f180979c02ddf18a330182176cf6c7bb0eb6c685e87", 102410301)]]),
    "small.bin": ("d2974577e9151e14c935d91853ba137b0c687b6baf6f3e178a5a29be5de494aa", 887280896,
        [[(HALF + "small/encoder.safetensors", "1bab026dcf5abc35a0bb276cf3735232df1bcb6f6343c3c7a410a3562daba22b", 806313000), (HALF + "small/separator.safetensors", "b43a412b75bd45732b7858b5a1edbe10edc27e17c06d8763ba1e8473df4ec780", 80852200)],
         [(META + "stem-fission-v1-Small-encoder-da2aaa09.pt", "da2aaa09c546e89a4cb7329797e0dc8c7430befb42652e62fe184f6b71b3ceee", 1612655987), (META + "stem-fission-v1-Small-separator-967e9642.pt", "967e9642af28005e741453542be00846cccb0dbd58bff67c0164514f60ebcef3", 161745483)]]),
    "large-e.bin": ("427e21456c7d2ddde352dae2c04f3a243ac14f997a9b6a70d7f30f0bd6edce3b", 1679343104,
        [[(HALF + "large/encoder.safetensors", "68d784fc79655099680c9b4969778912a608ec35eaef2ce945430ae2d46ac50f", 1679330784)],
         [(META + "stem-fission-v1-Large-encoder-8045edcd.pt", "8045edcdb23bb2c459b9a8ffc6d4654a3938d0bc255d7e64f1b551ba56318269", 3358700595)]]),
    "large-v.bin": ("eda5b4e85b3dc91dd62df974d27171d3bc5495000f380e3b6c1f72cf55df4ce2", 129705984,
        [[(HALF + "large/vocals.safetensors", "16eb47dc739312b3d493a51713d2744a53c684d19983a8a9dd8409b6dca25d3c", 129640928)],
         [(META + "stem-fission-v1-Large-vocals-9b7b98a7.pt", "9b7b98a72ad7f755ece33f4487fbeaedb1675a5706ea5548097a0d4332ce6331", 259305076)]]),
    "large-b.bin": ("ef919a7966259978361d2672a0fbbc12a2cfe5599ef23d100e0cc4c24fb8a2ef", 129705984,
        [[(HALF + "large/bass.safetensors", "9e8b85e048982cd2e91679329226ed604ab74b19b3be8bf1153b442e6cb9ffc0", 129640928)],
         [(META + "stem-fission-v1-Large-bass-ebeedc44.pt", "ebeedc44bbda1b64a4640c20b218326ae4bb34ce2ac99e070b604f1d72b54f5d", 259293690)]]),
    "large-d.bin": ("475cd25d907e5079ca2cfd96c26d93ec6e3c72ae1fc7e9139a1fa8294bfc343e", 129705984,
        [[(HALF + "large/drums.safetensors", "ecd8b6c2d46a625b61ec474185731fbf6aed3648bcd0168af3062c630475f8c6", 129640928)],
         [(META + "stem-fission-v1-Large-drums-d6cba0a7.pt", "d6cba0a7d0a549e09a0ade99a0e9678b76b4d3e05b6840b868324fe23a35fac2", 259293975)]]),
}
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
# seconds: one piece, the way to the next, silence before the first, one piece turning into the next
PIECES = {"polar": (13.6, 12.0, 0.3, 1.0), "small": (8.0, 6.75, 0.25, 0.75), "large": (8.0, 6.75, 0.25, 0.75)}
BLOCK, HOP = PIECES["polar"][:2]
BANDS = [2] * 24 + [4] * 12 + [12] * 8 + [24] * 8 + [48] * 8 + [128, 129]
HOURS = 3
NAMES = {"music": "Instrumental", "voice": "Vocals", "bass": "Bass", "drums": "Drums", "other": "Other"}
PACKS = {"voice": "large-v.bin", "bass": "large-b.bin", "drums": "large-d.bin"}  # the big model has a network for each
GB = 1024 ** 3


class NotHere(Exception):
    """This computer cannot do it."""


def settle():
    """Where the big files are: with the program, or on the drive they were moved to because the program's own is full."""
    global HERE
    try:
        to = Path(PLACE.read_text("utf-16").strip())
    except (OSError, UnicodeError):
        to = None
    HERE = to if to and to.name == FOLDER and to.is_dir() else DATA / "separator"


settle()


def wanted(spec):
    """The parts somebody asked for, in the order of NAMES. ("both": how earlier versions wrote music+voice)"""
    said = str(spec.get("stem") or "").replace("both", "music+voice").split("+")
    return [k for k in NAMES if k in said]


def heard(parts):
    """What the networks have to find for these: the music is what the voice leaves, the other instruments what all leave."""
    return [k for k in ("voice", "bass", "drums") if k in parts or "other" in parts or (k == "voice" and "music" in parts)]


@lru_cache
def memory():
    """Bytes the networks can have: the best graphics card's own memory; on Apple silicon the computer's."""
    try:
        if MAC:
            return int(subprocess.check_output(["/usr/sbin/sysctl", "-n", "hw.memsize"]))
        if not WIN:
            return 0

        class Card(ctypes.Structure):
            _fields_ = [("name", ctypes.c_wchar * 128), ("ids", ctypes.c_uint * 4), ("own", ctypes.c_size_t), ("system", ctypes.c_size_t), ("shared", ctypes.c_size_t), ("luid", ctypes.c_longlong), ("flags", ctypes.c_uint)]

        def call(what, k, *kinds):  # the k-th thing a COM object can do
            return ctypes.WINFUNCTYPE(ctypes.c_long, ctypes.c_void_p, *kinds)(ctypes.cast(ctypes.cast(what, ctypes.POINTER(ctypes.c_void_p))[0], ctypes.POINTER(ctypes.c_void_p))[k])
        iid = (ctypes.c_ubyte * 16).from_buffer_copy(bytes.fromhex("78ae0a776ff2ba4da829253c83d1b387"))  # IDXGIFactory1
        factory, most = ctypes.c_void_p(), 0
        if ctypes.WinDLL("dxgi").CreateDXGIFactory1(ctypes.byref(iid), ctypes.byref(factory)) < 0:
            return 0
        for i in range(16):
            card, d = ctypes.c_void_p(), Card()
            if call(factory, 12, ctypes.c_uint, ctypes.c_void_p)(factory, i, ctypes.byref(card)) < 0:
                break
            if call(card, 10, ctypes.c_void_p)(card, ctypes.byref(d)) >= 0 and not d.flags & 2:  # 2: made of software
                most = max(most, d.own)
            call(card, 2)(card)
        call(factory, 2)(factory)
        return most
    except Exception as e:
        sys.stderr.write(f"separator: no word on the graphics card: {e!r}\n")
        return 0


def ways():
    """What this computer has for the work: (way, the folder of what it needs), the best first."""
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


def no_best():
    """Why the big network is not for this computer, or nothing."""
    way = ways()[0][0]
    if way == "card":
        return "" if memory() > 7.4 * GB else "ต้องมีการ์ดจอแรม 8 GB ขึ้นไป"
    if way == "mlx":
        return "" if memory() > 15 * GB else "ต้องเป็น Mac แรม 16 GB ขึ้นไป"
    return "ต้องเป็น Mac ชิป Apple macOS 14 ขึ้นไป แรม 16 GB" if MAC else "ต้องมีการ์ดจอแรม 8 GB ขึ้นไป"


def plan(parts, best=False):
    """(network, way, folder) to try for these parts, one after another."""
    have, out = ways(), []
    strong = have[0][0] != "cpu" and memory() > (3.4 if have[0][0] == "card" else 7) * GB
    if best and not no_best():
        out.append(("large", *have[0]))
    if strong:
        out.append(("small", *have[0]))
    if heard(parts) == ["voice"]:
        out += [("polar", *w) for w in have]
    else:
        out.append(("small", *have[-1]))
    s = state()
    return [x for x in out if time.time() - s.get(f"failed {x[0]}/{x[1]}", 0) > 14 * 86400] or out[-1:]


def state():
    """network/way -> how many seconds of work a second of song took, for one part; "failed network/way" -> when it did ("bad", as 2.7.1 wrote it, no longer counts: its trial turned good cards away)"""
    try:
        s = json.loads(STATE.read_text("utf-8"))
        return {f"polar/{s['way']}": s["pace"] / HOP} if "way" in s else s  # as 2.6 wrote it
    except Exception:
        return {}


def keep(**kw):
    STATE.parent.mkdir(parents=True, exist_ok=True)
    t = STATE.with_suffix(".new")
    t.write_text(json.dumps({k: v for k, v in {**state(), **kw}.items() if v is not None}), "utf-8")
    os.replace(t, STATE)


def files(net, parts):
    return {"polar": ["weights.ckpt"], "small": ["small.bin"], "large": ["large-e.bin", *(PACKS[p] for p in heard(parts))]}[net]


def turns(pace):
    """A quick card looks at its answer two more times: a third of a decibel better."""
    return 3 if pace and pace < 0.35 else 1


def weight(name):
    """Bytes on the way for one thing to fetch."""
    return sum(x[2] for x in (WEIGHTS[name][2][0] if name in WEIGHTS else LIBS[name]))


def rest(net, lib, parts):
    """Bytes still to come."""
    return sum(weight(f) for f in files(net, parts) if not (HERE / f).exists()) + (0 if (HERE / f"{lib}-1").exists() else weight(lib))


def room(names):
    """(how much has to be free to fetch these, how much of that is missing)"""
    most = kept = 0
    for name in names:
        if (HERE / (name if name in WEIGHTS else f"{name}-1")).exists():
            continue
        here = sum(f.stat().st_size for f in HERE.glob(f"{name}.part*"))
        if name in WEIGHTS:
            sha, size, sources = WEIGHTS[name]
            most = max(most, kept + weight(name) - here + (0 if sources[0][0][1] == sha else size))  # put together beside its parts
        else:
            size = 4 * weight(name)  # unpacked
            most = max(most, kept + weight(name) + size)
        kept += size - here
    if not most:
        return 0, 0
    return most + SPARE, max(0, most + SPARE - shutil.disk_usage(HERE if HERE.exists() else HERE.parent).free)


def drive():
    return f"ไดรฟ์ {HERE.drive} " if WIN and HERE.drive[1:] == ":" else "ดิสก์"  # as it stands before the next word


def much(n):
    """As the page writes it."""
    return f"{n / 1e9:.1f}\u00a0GB" if n >= 1e9 else f"{n / 1e6:.0f}\u00a0MB"


def full(need=0):
    from .engine import UserError
    free = shutil.disk_usage(HERE if HERE.exists() else HERE.parent).free
    return UserError("room", f"{drive()}เหลือที่ไม่พอแยกเสียง" + (f"\nต้องว่าง {much(need)} ตอนนี้ว่าง {much(free)}" if need else "\nลบไฟล์ในไดรฟ์นี้ หรือย้ายตัวแยกเสียงไปไดรฟ์อื่น"))


def fitting(todo, parts):
    """What of a plan there is space for. A full drive still gets the small network for the voice."""
    asks = [room([*files(net, parts), lib]) for net, _, lib in todo]
    return [x for x, (_, short) in zip(todo, asks) if not short], min(need for need, _ in asks)


def early(parts, best=False):
    """Says that there is no space before the song is fetched, not after."""
    if not parts or os.environ.get("OL_NET"):
        return
    settle()
    try:
        fit, need = fitting(plan(parts, best), parts)
    except NotHere:
        return
    if not fit:
        raise full(need)


def move(to):
    """Takes the big files to another drive. What is there already is not fetched again."""
    global HERE
    from .engine import UserError
    settle()

    def taken():
        raise UserError("busy", "รอให้แยกเสียงเพลงที่ทำอยู่เสร็จก่อน แล้วค่อยย้าย")
    with alone(taken):
        was, home = HERE, DATA / "separator"
        new = home if os.stat(to).st_dev == os.stat(DATA).st_dev else Path(to) if Path(to).name == FOLDER else Path(to) / FOLDER
        if new == was:
            return
        mine = [*WEIGHTS, *(f"{x}-1" for x in LIBS)]
        have = [was / n for n in mine if (was / n).exists() and not (new / n).exists()]
        size = sum(f.stat().st_size for x in have for f in ([x] if x.is_file() else x.rglob("*")) if f.is_file())
        if shutil.disk_usage(to).free < size + SPARE:
            raise UserError("room", f"ไดรฟ์นั้นเหลือที่ไม่พอ ต้องว่าง {much(size + SPARE)}")
        new.mkdir(parents=True, exist_ok=True)
        for x in have:  # each is complete there or not there at all
            t = new / f"coming-{x.name}"
            shutil.rmtree(t) if t.is_dir() else t.unlink(missing_ok=True)
            shutil.copytree(x, t, copy_function=shutil.copyfile) if x.is_dir() else shutil.copyfile(x, t)
            os.replace(t, new / x.name)
        if new == home:
            PLACE.unlink(missing_ok=True)
        else:
            PLACE.write_text(str(new), "utf-16")  # the uninstaller reads it too
        for x in [*(was / n for n in mine), *was.glob("*.part*")]:
            shutil.rmtree(x, ignore_errors=True) if x.is_dir() else x.unlink(missing_ok=True)
        if was != home:
            try:
                was.rmdir()
            except OSError:
                pass
        HERE = new


def about():
    """For the page: for every choice of parts at either level, how much is to come and how long it takes."""
    settle()
    try:
        ways()
    except NotHere as e:
        return {"no": str(e)}
    out, s = {"best": no_best(), "plans": {}, "drive": drive(), "free": shutil.disk_usage(HERE if HERE.exists() else HERE.parent).free, "place": "" if HERE == DATA / "separator" else str(HERE)}, state()
    for k in range(1, 8):
        parts = [p for i, p in enumerate(("voice", "bass", "drums")) if k >> i & 1]
        for best in (False, True):
            if best and out["best"]:
                continue
            todo = plan(parts, best)
            fit, need = fitting(todo, parts)
            less = bool(fit) and fit[0][0] != todo[0][0]
            todo = fit or todo
            net, way, lib = todo[0]
            pace = s.get(f"{net}/{way}", 0)
            if net == "polar" and len(todo) > 1:  # where the card is slower than the processor
                net, way, lib = min((x for x in todo if f"{x[0]}/{x[1]}" in s), key=lambda x: s[f"{x[0]}/{x[1]}"], default=todo[0])
                pace = s.get(f"{net}/{way}", 0)
            if net == "large":
                pace *= turns(pace) * len(parts)
            size = rest(net, lib, parts)
            out["plans"][("best:" if best else "") + "+".join(parts)] = {"size": size, "ready": not size and pace > 0, "pace": pace, "net": net, "way": way, "less": less, "need": 0 if fit else need}
    return out


# ---------------------------------------------------------------- what it needs

def fetch(name, on):
    """One file of weights, or one folder of libraries. Each is complete or not there at all."""
    from .ffmpeg_setup import _fetch
    dest = HERE / (name if name in WEIGHTS else f"{name}-1")
    if dest.exists():
        return dest
    HERE.mkdir(parents=True, exist_ok=True)
    if room([name])[1]:
        raise OSError(28, "no space left")
    if name in WEIGHTS:
        return _weights(name, dest, on)
    t = HERE / f"coming-{name}"
    shutil.rmtree(t, ignore_errors=True)
    t.mkdir()
    try:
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


def _weights(name, dest, on):
    """Large files: what came before somebody stopped is not lost."""
    from .ffmpeg_setup import _fetch
    sha, _, sources = WEIGHTS[name]
    for k, parts in enumerate(sources):
        pieces, got, full = [HERE / f"{name}.part{k}{i}" for i in range(len(parts))], 0, sum(x[2] for x in parts)
        try:
            for to, (url, its, size) in zip(pieces, parts):
                _fetch(url, its, to, lambda p, got=got, size=size: on((got + size * p / 100) / full * 100), resume=True)
                got += size
            break
        except (OSError, ValueError) as e:
            if getattr(e, "errno", 0) == 28 or k == len(sources) - 1:
                raise
            sys.stderr.write(f"separator: {name} from the next place: {e!r}\n")
    if parts[0][1] == sha:
        os.replace(pieces[0], dest)
    else:
        from .fission import assemble
        whole = HERE / f"{name}.new"
        if assemble(name, pieces, whole) != sha:
            whole.unlink()
            raise ValueError(f"{name} came out wrong")
        os.replace(whole, dest)
    for f in HERE.glob(f"{name}.part*"):
        f.unlink()
    return dest


@contextmanager
def alone(waiting):
    """One song at a time: each wants the whole graphics card, or gigabytes of memory. A lock that goes away with its owner."""
    STATE.parent.mkdir(parents=True, exist_ok=True)
    f, told = open(STATE.with_name("busy"), "a+b"), False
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


def warm(parts, best=False):
    """Reads the weights through while the song is still on its way: out of the drive's own memory the networks open in a moment."""
    def read():
        try:
            net = plan(parts, best)[0][0]
            for name in files(net, parts):
                with open(HERE / name, "rb", 0) as f:
                    while f.read(1 << 24):
                        pass
        except Exception:  # not fetched yet, or not for this computer
            pass
    if parts and not os.environ.get("OL_NET"):
        threading.Thread(target=read, daemon=True).start()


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

def opened(graph, way):
    """A graph, ready to be asked."""
    import onnxruntime as ort
    if WIN:
        ort.disable_telemetry_events()
    o, r = ort.SessionOptions(), ort.RunOptions()
    o.log_severity_level = 3
    o.enable_mem_reuse = False  # reuse keeps every size there ever was: 8 GB instead of 2
    if way == "card":
        o.enable_mem_pattern, o.execution_mode = False, ort.ExecutionMode.ORT_SEQUENTIAL
        o.add_session_config_entry("ep.dml.disable_graph_fusion", "1")  # melted into one, the graph answers wrong: tests/dml_stand_in.py
        want = [("DmlExecutionProvider", {"performance_preference": "high_performance", "device_filter": "gpu"})]
    else:
        r.add_run_config_entry("memory.enable_memory_arena_shrinkage", "cpu:0")  # hand it back after each piece
        o.add_session_config_entry("session.dynamic_block_base", "4")  # the cores share the work in small bites: where some are slower, none waits for them
        want = ["CPUExecutionProvider"]
    s = ort.InferenceSession(str(graph), o, providers=want)
    if way == "card" and s.get_providers()[0] != "DmlExecutionProvider":
        raise RuntimeError("no graphics card for this")
    return lambda x: s.run(None, x, r)[0]


def looks(net, way):
    """How often this network looks at each piece here."""
    return turns(state().get(f"{net}/{way}")) if net == "large" else 1


def few(net, way):
    """Does this card run the graphs of fewer steps, with the same sound and quicker?"""
    return bool(state().get(f"few {net}/{way}"))


def singer(net, way, lib, parts=("voice",), fewer=None):
    """A network that takes one piece of a song, [2, n] at 44.1 kHz, and gives its parts, [parts, 2, n]."""
    if way == "test":
        part = float(os.environ["OL_NET"])
        return lambda x: np.stack([x * part] * len(parts))
    if net == "polar":
        n = network(way, lib)
        return lambda x: sing(n, x)[None]
    from . import fission
    if str(lib) not in sys.path:
        sys.path.insert(0, str(lib))
    n = fission.Net(HERE, net == "large", way, lambda g: opened(g, way), looks(net, way), few(net, way) if fewer is None else fewer)

    def do(x):
        return n.sing(x, list(parts))
    do.net = n
    return do


def network(way, lib):
    """PolarFormer. sound [frames, 4100] -> mask, the same shape."""
    if str(lib) not in sys.path:
        sys.path.insert(0, str(lib))
    if way == "mlx":
        from .polar import Net
        return Net(HERE / "weights.ckpt", json.loads((NET / "index.json").read_text("utf-8")), BANDS)
    name = "gpu.onnx" if way == "card" else "cpu.onnx"
    graph = HERE / name  # it reads the weights from beside itself
    if not graph.exists() or graph.read_bytes() != (NET / name).read_bytes():
        shutil.copyfile(NET / name, graph)
    ask = opened(graph, way)
    return lambda x: ask({"sound": x})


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


def loud(y):
    """A sound in short: how strong it is, by time and by pitch."""
    from .fission import BINS, FRAMES, spectrum
    z = np.abs(spectrum(y)).mean(0)[:FRAMES // 20 * 20, :BINS // 64 * 64]
    return np.sqrt(z.reshape(FRAMES // 20, 20, BINS // 64, 64).mean((1, 3))).ravel()


def check(net, way, lib, part="voice", fewer=""):
    """Does it work here, and how fast? A driver can be wrong without saying so, so the answer is compared with the known one,
    and that of the graphs of fewer steps, sample by sample, with what this same card gave before."""
    was = HERE / "trial.npy"
    given = []
    if net == "polar":
        n, x = network(way, lib), spectrum(trial())[1]

        def ask():
            return blocks(n(x))
        known, off = json.loads((NET / "trial.json").read_text("utf-8")), 0.02
    else:
        from .fission import trial as song
        parts = [part] if net == "large" else list(PACKS)  # the small one finds all of them in one go
        do, x = singer(net, way, lib, parts, bool(fewer)), song()
        do.net.ready(parts)

        def ask():
            given[:] = do(x)
            return np.concatenate([loud(y) for y in given])
        known, off = json.loads((NET / "trial-fission.json").read_text("utf-8"))[net], 0.08
        known = sum((known[p] for p in parts), [])
    if way != "cpu":
        ask()  # the first turn prepares
    t = time.time()
    got, known = ask(), np.array(known)
    took = time.time() - t
    like = np.corrcoef(got, known)[0, 1] if np.isfinite(got).all() and got.std() else 0
    if not like > 0.99 or np.abs(got - known).max() > off * (known.max() if net != "polar" else 1):
        raise RuntimeError(f"wrong answer: like {like:.4f}, off by {np.abs(got - known).max():.4f} of {known.max():.4f}")
    sys.stderr.write(f"like {like:.5f}, off by {np.abs(got - known).max() / known.max():.5f}\n")
    if fewer:
        a = np.load(was)
        same = 10 * np.log10((a ** 2).sum() / max(1e-12, ((a - np.stack(given)) ** 2).sum()))
        sys.stderr.write(f"fewer steps: {same:.1f} dB above the difference\n")
        if not same > SAME:
            raise RuntimeError("fewer steps, another sound")
    elif way == "card" and given:
        np.save(was, np.stack(given))
    return took / PIECES[net][1]


SAME = 40  # dB: a hundredth, where the best network is off by a tenth


def measure(net, way, lib, part, *fewer):
    """Tried in a process of its own, for a bad driver takes everything down with it."""
    try:
        r = subprocess.run([python(), "-m", "loader.separate", "check", net, way, str(lib), part, *fewer], cwd=APP_DIR, capture_output=True, stdin=subprocess.DEVNULL, encoding="utf-8", errors="replace",
                           env={**os.environ, "PYTHONPATH": str(APP_DIR), "PYTHONUTF8": "1"}, timeout=240 if fewer else 900, **NO_WINDOW)
        pace, why = next((float(x[5:]) for x in r.stdout.splitlines() if x.startswith("took ")), None), f"({r.returncode}) {r.stderr[-1500:]}"
    except subprocess.TimeoutExpired:
        pace, why = None, "(no answer)"
    sys.stderr.write(f"separator: {net} on {way}{' in fewer steps' if fewer else ''} " + (f"{pace:.3f} s a second of song\n" if pace is not None else f"does not work {why}\n"))
    return pace


def choose(todo, parts, coming, note):
    """Goes through the plan to the first that works here, fetching what it needs: (network, way, lib)."""
    slow = None
    for net, way, name in todo:
        lib = [fetch(f, coming(f)) for f in [*files(net, parts), name]][-1]
        pace, new = state().get(f"{net}/{way}"), None
        if pace is None:
            note("try")
            pace = new = measure(net, way, lib, heard(parts)[0])
            keep(**({f"{net}/{way}": pace} if pace is not None else {f"failed {net}/{way}": time.time()}))
        if way == "card" and net != "polar" and f"few {net}/{way}" not in state() and pace is not None:
            note("try")  # once on each computer
            plain = new or measure(net, way, lib, heard(parts)[0])
            quick = plain and measure(net, way, lib, heard(parts)[0], "few")
            good = bool(quick and quick < plain * 0.97)
            pace = pace * quick / plain if good else pace
            keep(**{f"few {net}/{way}": good, f"{net}/{way}": pace})
            (HERE / "trial.npy").unlink(missing_ok=True)
        if pace is None:
            continue
        if slow and slow[0] <= pace:
            break
        if net == "polar" and way != "cpu" and pace > 1:  # a slow graphics card is measured against the processor
            slow = pace, net, way, lib
            continue
        return net, way, lib
    if not slow:
        raise RuntimeError("separator: nothing works here")
    return slow[1:]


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
    """PolarFormer: the voice in one piece."""
    a = x
    side = (a.shape[1] - N) // 2
    z, r = spectrum(np.ascontiguousarray(a[:, side:side + N]))
    m = np.ascontiguousarray(net(r)).astype(np.float32).reshape(FRAMES, 1025, 2, 2)
    m = np.ascontiguousarray(m).view(np.complex64)[..., 0].transpose(2, 0, 1)
    z *= m
    z[:, :, 0] = 0
    full = np.zeros_like(a)
    full[:, side:side + N] = sound(z)
    return full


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


def separate(src, stream, seconds, parts, tmp, on, note, section=None, best=False, warn=None):
    """src: a file; stream: its sound as FFprobe tells it; parts: names from NAMES. on(percent, seconds left), note(stage). Returns {part: file}."""
    from .engine import UserError
    if section:
        seconds = section[1] - section[0]
    if seconds > HOURS * 3600:
        raise UserError("long", f"แยกเสียงได้ครั้งละไม่เกิน {HOURS} ชั่วโมง เลือกช่วงที่ต้องการก่อน")
    try:
        ways()
    except NotHere as e:
        raise UserError("old", f"เครื่องนี้แยกเสียงไม่ได้ {e}") from e
    need, tmp = heard(parts), Path(tmp)

    def again(net, way, lib):
        """Only what is not known of this song yet is looked for."""
        try:
            kept = Kept(src, stream, section, [net, looks(net, way), few(net, way)], seconds, need)
        except OSError as e:  # a convenience, never a reason to stop
            sys.stderr.write(f"separator: nothing is kept: {e!r}\n")
            kept = None
        todo = [p for p in need if not (kept and kept.has(p))]
        return _separate(singer(net, way, lib, todo) if todo else None, net, way, src, stream, seconds, parts, tmp, on, section, kept)
    with alone(lambda: note("line")):
        gently()
        settle()
        if os.environ.get("OL_NET"):  # the tests: a network that hears the same share of everything everywhere
            net = "large" if best else "polar" if need == ["voice"] else "small"
            return again(net, "test", None)
        todo = plan(parts, best)
        while True:
            fit, need_free = fitting(todo, parts)
            if not fit:
                raise full(need_free)
            if fit[0][0] != todo[0][0] and warn is not None:
                warn.append(f"{drive()}เหลือที่น้อย จึงใช้ตัวแยกเสียงขนาดเล็กลง")
                best = False
            todo = fit
            size_all, done, since, told = max(1, rest(*todo[0][::2], parts)), {}, time.time(), [0]
            if size_all > 1:
                note("tools")

            def coming(name):
                size = weight(name)

                def tell(p):
                    done[name] = size * p / 100
                    if time.time() - told[0] > 0.25:
                        told[0], got = time.time(), sum(done.values())
                        on(min(99, got / size_all * 100), max(0, (size_all - got) / got * (time.time() - since)) if time.time() - since > 3 and got else 0)
                return tell
            try:
                net, way, lib = choose(todo, parts, coming, note)
            except (OSError, ValueError) as e:
                if getattr(e, "errno", 0) == 28:
                    raise full() from e
                raise UserError("network", "โหลดตัวแยกเสียงไม่สำเร็จ เช็กอินเทอร์เน็ต แล้วกดลองใหม่") from e
            if best and net != "large" and warn is not None:
                warn.append("เครื่องนี้ใช้คุณภาพสูงสุดไม่สำเร็จ จึงแยกด้วยคุณภาพปกติ")
                best = False
            note("stems")
            try:
                return again(net, way, lib)
            except Exception as e:
                if isinstance(e, OSError) and e.errno == 28 or way == "cpu":
                    raise
                sys.stderr.write(f"separator: {net} on {way} gave up, the next one starts again: {e!r}\n")
                if few(net, way):  # first as it always was
                    keep(**{f"few {net}/{way}": False})
                    continue
                keep(**{f"{net}/{way}": None})  # tried anew before the next song: the card or its driver may be another one now
                todo = [x for x in todo if x[:2] != (net, way)]
                if net == "large" or not todo:
                    todo = [x for x in plan(parts) if x[:2] != (net, way)]


def weighs():
    """What this process holds in memory now and held at most, in GB, for the log."""
    try:
        if WIN:
            class Told(ctypes.Structure):  # PROCESS_MEMORY_COUNTERS_EX
                _fields_ = [("size", ctypes.c_uint), ("faults", ctypes.c_uint), *((k, ctypes.c_size_t) for k in ("most", "now", "a", "b", "c", "d", "paged", "most_paged", "own"))]
            k, t = ctypes.WinDLL("kernel32"), Told()
            k.GetCurrentProcess.restype, k.K32GetProcessMemoryInfo.argtypes = ctypes.c_void_p, [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
            t.size = ctypes.sizeof(t)
            k.K32GetProcessMemoryInfo(k.GetCurrentProcess(), ctypes.byref(t), t.size)
            return f"{t.now / GB:.2f} GB, most {t.most / GB:.2f}, its own {t.own / GB:.2f}"
        import resource
        return f"most {resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (GB if MAC else GB / 1024):.2f} GB"
    except Exception as e:
        return repr(e)


class Kept:
    """What the networks found in the last songs, for a day: the same song for another part, or as another kind of file, is there at once."""
    PLACE, MOST, LAST = DATA / "kept", 1.5 * GB, 86400

    def __init__(self, src, stream, section, net, seconds, parts):
        size, mark = os.path.getsize(src), hashlib.sha256()
        with open(src, "rb") as f:
            while chunk := f.read(1 << 22):
                mark.update(chunk)
                if f.tell() > 1 << 28:  # a whole film: its beginning, its size and its hour say enough
                    mark.update(f"{src} {size} {os.stat(src).st_mtime_ns}".encode())
                    break
        ffmpeg = os.stat(shutil.which(tool("ffmpeg")) or tool("ffmpeg"))
        mark.update(json.dumps([stream["index"], stream.get("sample_rate"), section, net, PIECES[net[0]], [WEIGHTS[f][0] for f in files(net[0], ["voice", "bass", "drums"])],
                                ffmpeg.st_size, os.environ.get("OL_NET")]).encode())
        self.key, self.new = mark.hexdigest()[:32], {}
        self.tidy()
        each = seconds * max(RATE, int(stream.get("sample_rate") or RATE)) * 8
        self.room = each * len(parts) < self.MOST and shutil.disk_usage(DATA).free > 5 * GB

    def at(self, part):
        return self.PLACE / f"{self.key}-{part}"

    def has(self, part):
        return self.at(part).exists()

    def write(self, part, x):
        if not self.room:
            return
        try:
            if part not in self.new:
                self.PLACE.mkdir(parents=True, exist_ok=True)
                self.new[part] = open(f"{self.at(part)}.new", "wb")
            self.new[part].write(np.ascontiguousarray(x.T).astype("<f4").tobytes())
        except OSError:  # no room: the song itself matters more
            self.room = False

    def close(self, good):
        for part, f in self.new.items():
            try:
                f.close()
                if good and self.room:
                    os.replace(f.name, self.at(part))
                else:
                    os.unlink(f.name)
            except OSError:
                pass
        self.new = {}
        self.tidy()

    @classmethod
    def tidy(cls):
        try:
            have = sorted(((f.stat(), f) for f in cls.PLACE.iterdir()), key=lambda x: -x[0].st_mtime)
        except OSError:
            return
        size = 0
        for st, f in have:
            size += st.st_size
            if size > cls.MOST or time.time() - st.st_mtime > cls.LAST:
                try:
                    f.unlink()
                except OSError:
                    pass


BUNDLE = 40  # so many pieces are on the drive at a time: four and a half minutes of a song


def bundle(net, size, parts, tmp):
    """How many pieces can wait on the drive while one network after the other goes over them. 0: no room for that, both stay in memory."""
    from .fission import HEARD, N as n, told
    layers = told()["shapes"][net]["depth"] + 1
    each = 8 * (size + n * (1 + len(parts))) + layers * HEARD
    k = min(BUNDLE, int((shutil.disk_usage(tmp).free - GB) / 3 / each))
    return k if k >= 8 else 0


class Clock:
    """How far the work is, with two kinds of steps that take unlike long: listening, and finding the parts."""

    def __init__(self, each, ratio, known, on):
        self.each, self.ratio, self.known, self.on, self.took, self.done, self.most = each, ratio, known, on, ([], []), [0, 0], 0

    def paces(self):
        a = float(np.median(self.took[0])) if self.took[0] else 0
        # until the first of the second kind is done: what the last song took, or a guess
        return a, float(np.median(self.took[1])) if self.took[1] else max(a, (self.known - self.each[0] * a) / self.each[1]) if self.known else a * self.ratio

    def tell(self, kind, sec, pieces):
        self.took[kind].append(sec)
        self.step(kind, 1, pieces)

    def step(self, kind, n, pieces):
        self.done[kind] += n
        p = self.paces()
        past, left = sum(d * x for d, x in zip(self.done, p)), sum(max(0, pieces * e - d) * x for e, d, x in zip(self.each, self.done, p))
        if past:
            self.most = max(self.most, past / (past + left) * 100)
            self.on(min(99.5, self.most), left)


def _separate(do, net, way, src, stream, seconds, parts, tmp, on, section, kept=None):
    block, step, lead, fade = PIECES[net]  # closer together is slower and no better: tried on songs whose parts are known
    rate = int(stream.get("sample_rate") or RATE)
    if rate % 5 or rate > 192000 or rate < 8000:
        rate = RATE
    pieces = max(1, int(np.ceil((seconds - fade) / step)))
    size, hop, lead, fade = round(block * rate), round(step * rate), round(lead * rate), round(fade * rate)
    up, all_need = np.linspace(0, 1, fade, dtype=np.float32), heard(parts)
    old = {p: open(kept.at(p), "rb") for p in all_need if kept and kept.has(p)}
    need = [p for p in all_need if p not in old]  # for the networks
    nets = getattr(do, "net", None)
    many, shelf = bundle(net, size, need, tmp) if nets else 0, None
    of_part = max(1, len(need)) * nets.turns if nets and net == "large" else 1  # the pace is kept for one part and one look
    cut = ["-ss", f"{section[0]:.3f}", "-t", f"{section[1] - section[0]:.3f}"] if section else []
    p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-nostdin", *cut, "-i", str(src), "-map", f"0:{stream['index']}", "-ac", "2", "-ar", str(rate), "-f", "f32le", "-"],
                         stdout=subprocess.PIPE, stderr=sys.stderr, stdin=subprocess.DEVNULL, **NO_WINDOW)
    out = {k: Wave(tmp / f"{k}.wav", rate) for k in parts}
    took = []

    def windows():
        """The song in pieces: (sound, where it ends if it is the last)"""
        buf, end = np.zeros((2, lead), np.float32), None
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
            yield buf if buf.shape[1] >= size else np.pad(buf, ((0, 0), (0, size - buf.shape[1]))), end if last else None
            if last:
                return
            buf = buf[:, hop:]
            end = end - hop if end is not None else None

    def silent(x):
        return np.abs(x).max() < 1e-5

    def nothing(x):
        return np.zeros((len(need), *x.shape), np.float32)

    def whole(v):
        if not np.isfinite(v).all():
            raise RuntimeError("not a number")
        return np.stack([resize(y, size) for y in v])

    def one_by_one():
        nonlocal pieces
        if nets:
            nets.ready(need)
        most = 0
        for k, (x, end) in enumerate(windows(), 1):
            t = time.time()
            if not need or silent(x):
                v = nothing(x)
            else:
                v = whole(do(resize(x, round(block * RATE))))
                took.append(time.time() - t)
            yield x, v, end
            pieces = max(pieces, k + (end is None))
            most = max(most, k / pieces * 100)
            on(min(99.5, most), (pieces - k) * float(np.median(took[-5:])) if took else 0)

    def in_bundles():
        """Listens to many pieces first, then finds the parts in them: the networks never lie in memory together."""
        nonlocal pieces, shelf
        from .fission import Shelf
        *each, ratio = nets.work(need)
        clock, seen, all_, ended = Clock(each, ratio, state().get(f"{net}/{way}", 0) * step * of_part, on), 0, windows(), False
        while not ended:
            shelf, ends = Shelf(tmp / "pieces"), []
            for x, end in all_:
                i = len(ends)
                ends.append(end)
                shelf["whole", i], shelf["x", i] = x, None if silent(x) else resize(x, round(block * RATE))
                ended = end is not None
                if ended or len(ends) == many:
                    break
            seen += len(ends)
            pieces = max(pieces, seen + (not ended))
            for kind in (0, 1):
                clock.step(kind, each[kind] * sum(shelf["x", i] is None for i in range(len(ends))), pieces)
            nets.sing_all(shelf, len(ends), need, lambda kind, sec: clock.tell(kind, sec, pieces))
            for i, end in enumerate(ends):
                x = shelf.take("whole", i)
                yield x, nothing(x) if shelf["x", i] is None else whole(np.stack([shelf.take(k, i) for k in need])), end
            shelf.clear()
        took.extend([sum(e * s for e, s in zip(each, clock.paces()))] * len(clock.took[1]))

    before, good = None, False
    try:
        for x, v, end in in_bundles() if many else one_by_one():
            if before is not None:
                v[..., lead:lead + fade] = before * (1 - up) + v[..., lead:lead + fade] * up
            stop = lead + hop if end is None else end
            before = v[..., lead + hop:lead + hop + fade].copy()
            x, found = x[:, lead:stop], dict(zip(need, v[..., lead:stop]))
            for part, y in found.items():
                if kept:
                    kept.write(part, y)
            for part, f in old.items():
                found[part] = np.frombuffer(f.read(8 * x.shape[1]), "<f4").reshape(-1, 2).T
            for name, w in out.items():
                w.write(x - found["voice"] if name == "music" else x - sum(found[p] for p in all_need) if name == "other" else found[name])
        good = True
    finally:
        for f in old.values():
            f.close()
        if kept:
            kept.close(good)
        p.stdout.close()
        if p.poll() is None:
            p.kill()
        for w in out.values():
            w.close()
        if shelf:
            shelf.clear()
    sys.stderr.write(f"separator: {net} on {way}, {many or 'no'} pieces at a time, {'+'.join(old) + ' known already, ' if old else ''}memory {weighs()}\n")
    if len(took) > 1 and way != "test":
        keep(**{f"{net}/{way}": float(np.median(took)) / step / of_part})
    peak = max(w.peak for w in out.values())
    if peak > 1:  # all by the same, so that together they are still the song
        for w in out.values():
            w.turn(0.999 / peak)
    return {name: w.path for name, w in out.items()}


if __name__ == "__main__":
    if sys.argv[1] == "check":
        print("took", check(*sys.argv[2:]))
