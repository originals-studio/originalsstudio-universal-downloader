"""Stem Fission by Meta (MIT licence): the voice, the bass and the drums out of 8 seconds of a song.

An encoder listens to the whole as a musician would; a second network, told what it heard, says where each part lies in the
spectrum. The steps around the two networks are Meta's own (stem_fission/pipeline.py), written for numpy: no PyTorch to install.
The small model gives every part at once. The big one has a network for each, and can look at its own answer again.
"""
import gc
import hashlib
import io
import json
import pickle
import shutil
import struct
import time
import zipfile
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from functools import lru_cache
from pathlib import Path

import numpy as np

from .separate import PACKS

NET = Path(__file__).with_name("separator")
RATE, N, FFT, STEP, FRAMES, BINS = 44100, 352800, 2048, 441, 801, 1025
HEARD = 200 * 1024 * 4  # bytes of what the encoder says, for each of its layers
SMALL = {"drums": 0, "bass": 1, "voice": 3}  # where the small model's answer holds them
ORDER = ("voice", "bass", "drums")
AHEAD = 3  # pieces under way at a time
QUIET = 10 ** (-60 / 20)  # so far under the song nobody hears it, and looking again does not bring it back


@lru_cache
def told():
    return json.loads((NET / "fission.json").read_text("utf-8"))


# ---------------------------------------------------------------- the weights

def _safetensors(raw):
    """name -> (kind, shape, place)"""
    n = struct.unpack("<Q", raw[:8].tobytes())[0]
    return {k: (d["dtype"], d["shape"], 8 + n + d["data_offsets"][0]) for k, d in json.loads(raw[8:8 + n].tobytes()).items() if k != "__metadata__"}


def _torch(raw, path):
    """The same from PyTorch's file, which is a zip with nothing squeezed."""
    at = {}
    with zipfile.ZipFile(path) as z:
        for i in z.infolist():
            name, extra = struct.unpack("<HH", raw[i.header_offset + 26:i.header_offset + 30].tobytes())
            at[i.filename.split("/", 1)[1]] = i.header_offset + 30 + name + extra
        data = z.read(next(n for n in z.namelist() if n.endswith("data.pkl")))

    class Names(dict):
        """Python's OrderedDict, which can also hold a note about the versions."""

    class Reader(pickle.Unpickler):  # takes nothing from the file but names, places and shapes
        def persistent_load(self, pid):
            return pid[2], pid[1]

        def find_class(self, module, name):
            if name == "_rebuild_tensor_v2":
                return lambda store, offset, size, *_: (store, offset, size)
            if name == "OrderedDict":
                return Names
            if name.endswith("Storage"):
                return {"FloatStorage": "F32", "HalfStorage": "F16"}[name]
            raise ValueError(f"{module}.{name}")
    wide = {"F32": 4, "F16": 2}
    return {k: (kind, list(size), at[f"data/{store}"] + wide[kind] * offset) for k, ((store, kind), offset, size) in Reader(io.BytesIO(data)).load().items()}


def assemble(name, pieces, dest):
    """One of our files out of Meta's (or the same in half precision): every weight at its round place, and the questions and keys
    of each head sorted, so that the pairs which turn together stand in two halves. Gives the file's sha256."""
    where, s = told()["files"][name], told()["shapes"][name[:5]]
    came = {}
    for path in pieces:
        raw = np.memmap(path, np.uint8, "r")
        new = _torch(raw, path) if raw[:2].tobytes() == b"PK" else _safetensors(raw)
        came["e." if "patch_embedding.weight" in new else "s."] = raw, new
    h, at = hashlib.sha256(), 0
    with open(dest, "wb") as f:
        for k, (place, size) in where.items():
            raw, new = came[k[:2]]
            kind, shape, start = new[k[2:]]
            t = np.float32 if kind == "F32" else np.float16
            a = np.frombuffer(raw[start:start + int(np.prod(shape)) * t().nbytes], t).reshape(shape)
            if shape != size:  # the channels stand last there
                a = np.moveaxis(a, -1, 1)
            if k.endswith(("qkv.weight", "qkv.bias")):
                a = a.reshape(3, -1, s["width"] // s["heads"] if k[0] == "e" else 64, int(np.prod(size[1:]))).copy()
                a[:2] = np.concatenate([a[:2, :, 0::2], a[:2, :, 1::2]], 2)
            b = b"\0" * (place - at) + a.astype(np.float16).tobytes()
            f.write(b)
            h.update(b)
            at += len(b)
    return h.hexdigest()


# ---------------------------------------------------------------- sound

@lru_cache
def hann(n):
    return (0.5 - 0.5 * np.cos(2 * np.pi * np.arange(n) / n)).astype(np.float32)


def spectrum(x):
    """[..., N] -> [..., FRAMES, BINS]"""
    p = np.pad(x, [(0, 0)] * (x.ndim - 1) + [(FFT // 2, FFT // 2)], "reflect")
    return np.fft.rfft(np.lib.stride_tricks.sliding_window_view(p, FFT, -1)[..., ::STEP, :] * hann(FFT), axis=-1).astype(np.complex64)


@lru_cache
def _even():
    s = np.zeros(N + FFT, np.float32)
    for t in range(FRAMES):
        s[t * STEP:t * STEP + FFT] += hann(FFT) ** 2
    return np.maximum(s[FFT // 2:-FFT // 2], 1e-8)


def sound(z):
    f = np.fft.irfft(z, FFT, axis=-1).astype(np.float32) * hann(FFT)
    out = np.zeros((*z.shape[:-2], N + FFT), np.float32)
    for t in range(FRAMES):
        out[..., t * STEP:t * STEP + FFT] += f[..., t, :]
    return out[..., FFT // 2:-FFT // 2] / _even()


@lru_cache
def _slower():
    """44.1 kHz to 24, as torchaudio does it: every 147 numbers become 80."""
    base, wide = 80 * 0.99, 12
    t = np.clip((-np.arange(80)[:, None] / 80 + np.arange(-wide, 147 + wide) / 147) * base, -6, 6)
    return (np.sinc(t) * np.cos(t * np.pi / 12) ** 2 * base / 147).astype(np.float32)


@lru_cache
def _filters():
    """128 pitches from 0 to 12 kHz, spaced as the ear hears them (Slaney's scale)."""
    edge = np.linspace(0, 15 + np.log(12) * 27 / np.log(6.4), 130)
    hz = np.where(edge < 15, edge * 200 / 3, 1000 * np.exp(np.log(6.4) / 27 * (edge - 15)))
    f = np.linspace(0, 12000, 513)[:, None]
    up, down = (f - hz[:-2]) / (hz[1:-1] - hz[:-2]), (hz[2:] - f) / (hz[2:] - hz[1:-1])
    return (np.maximum(0, np.minimum(up, down)) * 2 / (hz[2:] - hz[:-2])).astype(np.float32)


def mel(x):
    """[2, N] -> the picture the encoder looks at, [800, 128]"""
    k = _slower()
    y = np.pad(x.mean(0), (12, 12 + 147))
    y = (np.lib.stride_tricks.sliding_window_view(y, k.shape[1])[::147] @ k.T).reshape(-1)[:192000]
    y = np.pad(y, (392, 392), "reflect")
    z = np.fft.rfft(np.lib.stride_tricks.sliding_window_view(y, 1024)[::240] * hann(1024), axis=-1)
    m = np.sqrt(z.real ** 2 + z.imag ** 2 + 1e-9).astype(np.float32) @ _filters()
    return (np.log(np.maximum(m, 1e-5)) + 4.089994845986366) / 2.0242277159094813


def given(z):
    """[sources, 2, FRAMES, BINS] -> as the network wants it: each side's real part, then its other part."""
    return np.stack([z.real, z.imag], 2).reshape(-1, FRAMES, BINS).astype(np.float32)


def _soft(x, sec):
    """Every sudden change takes about so many seconds."""
    return np.fft.irfft(np.fft.rfft(x) * np.exp(-(np.fft.rfftfreq(N, 1 / RATE) * sec * 2) ** 2), N)


@lru_cache
def trial():
    """A made-up song that is the same on every computer. Somebody sings in it as people do: words, breath, a voice that trembles.
    The networks take that out as a voice; of plainer singing the big one hears nothing, and silence proves nothing."""
    t, r = np.arange(N) / RATE, np.random.RandomState(3)
    on = np.array([0, .34, .62, 1, 1.9, 2.2, 2.5, 2.9, 3.9, 4.2, 4.5, 4.8, 5.3, 6.1, 6.4, 6.7, 7.1])
    off = np.array([.3, .58, .94, 1.7, 2.15, 2.45, 2.82, 3.7, 4.15, 4.45, 4.75, 5.2, 5.9, 6.35, 6.65, 7, 7.85])
    k = np.searchsorted(on, t, "right") - 1
    note = 220 * 2 ** (np.array([0, 2, 3, 7, 5, 3, 2, 0, 3, 5, 7, 8, 7, 5, 3, 2, 0]) / 12)
    vowel = {"a": (800, 1150, 2900, 3900, 4950), "e": (400, 2000, 2800, 3600, 4950), "i": (300, 2400, 3000, 3700, 4950), "o": (450, 800, 2830, 3800, 4950), "u": (325, 700, 2700, 3800, 4950)}
    mouth = np.array([vowel[x] for x in "aieoaueioaeiaoeia"], float)
    pitch = _soft(note[k], 0.03) * (1 + 0.012 * np.sin(2 * np.pi * 5.6 * t + 0.5) * np.clip((t - on[k] - 0.2) * 4, 0, 1) + 0.24 * _soft(r.randn(N), 0.01))
    at, angle, y = [_soft(mouth[k, i], 0.03) for i in range(5)], 2 * np.pi * np.cumsum(pitch) / RATE, 0
    for h in range(1, 45):
        y = y + np.sin(h * angle) * sum(g / (1 + ((h * pitch - a) / wide) ** 2) for g, wide, a in zip((1, 0.5, 0.25, 0.18, 0.1), (80, 95, 120, 140, 160), at)) / h ** 0.35 * (h * pitch < 12000)
    air = r.randn(N)
    hiss = air - _soft(air, 0.00006)
    open_ = _soft(((t > on[k] + 0.05) & (t < off[k])).astype(float), 0.02).clip(0)
    s = _soft(((t < on[k] + 0.07) & np.isin(k, [0, 2, 4, 7, 9, 12, 14])).astype(float), 0.01).clip(0)
    breath = _soft((abs(t % 4 - 3.81) < 0.09).astype(float), 0.03).clip(0)
    y = y * open_ * (1 + 4.5 * _soft(r.randn(N), 0.02)) + 0.015 * open_ * (air - _soft(air, 0.0003)) + (0.35 * s + 0.05 * breath) * hiss
    sung = y.copy()
    for late, g in ((0.031, 0.25), (0.047, 0.2), (0.071, 0.16), (0.113, 0.1), (0.171, 0.07)):  # a small room
        sung[int(late * RATE):] += g * y[:-int(late * RATE)]
    drum = np.random.RandomState(7).randn(2, N) * 0.3 * np.exp(-(t * 2.5 % 1) * 18)
    return (sung * 0.125 / np.sqrt((sung ** 2).mean()) + drum + 0.15 * np.sin(2 * np.pi * 55 * t)).astype(np.float32)


def _graph(here, name, pack):
    """The steps lie beside the weights they read. The big model's three networks share theirs."""
    to = here / (name if pack in ("small.bin", "large-e.bin", "large-v.bin") else name.replace("-s", "-" + pack[6]))
    raw = (NET / name).read_bytes().replace(b"large-v.bin", pack.encode()) if pack in PACKS.values() else (NET / name).read_bytes()
    if not to.exists() or to.read_bytes() != raw:
        to.with_suffix(".new").write_bytes(raw)
        shutil.move(to.with_suffix(".new"), to)
    return to


class Net:
    """open_(path) -> a network that answers run({name: numbers}); for Apple's chips fission_mlx does both."""

    def __init__(self, here, big, way, open_, turns=1, few=False):
        self.big, self.turns, self.way, self.open, self.few = big, turns, way, open_, few  # few: the graphs in fewer steps
        self.here, self.nets, self.turn = here, {}, None
        self.s = told()["shapes"]["large" if big else "small"]
        if big:
            at, size = told()["files"]["large-v.bin"]["s.pass_embedding"]
            self.turn = {k: np.array(np.memmap(here / f, np.float16, "r", at, tuple(size)), np.float32)[:, None, None] for k, f in PACKS.items() if (here / f).exists()}

    def net(self, part, pack):
        if (part, pack) not in self.nets:
            if self.way == "mlx":
                from . import fission_mlx as M
                self.nets[part, pack] = (M.Encoder if part == "e" else M.Separator)(self.here / pack, told()["files"][pack], self.s)
            else:
                name = ("large" if self.big else "small") + f"-{part}" + ("-cpu" if self.way == "cpu" else "-few" if self.few else "") + ".onnx"
                self.nets[part, pack] = self.open(_graph(self.here, name, pack))
        return self.nets[part, pack]

    def ready(self, parts):
        """Opens what these parts need, before the clock of a song starts."""
        self.net("e", "large-e.bin" if self.big else "small.bin")
        for p in parts if self.big else ["voice"]:
            self.net("s", PACKS[p] if self.big else "small.bin")

    def leave(self):
        """Every network goes, and the memory it had."""
        self.nets.clear()
        gc.collect()
        if self.way == "mlx":
            import mlx.core as mx
            mx.clear_cache()

    def hear(self, x):
        return self.net("e", "large-e.bin" if self.big else "small.bin")({"mel": mel(x)})

    def masks(self, x, parts, heard=None):
        """The small model's answer for these parts: [parts, 2, FRAMES, BINS], and the spectrum it is for."""
        z = spectrum(x)
        m = self.net("s", "small.bin")({"spectrum": given(z[None]), "heard": self.hear(x) if heard is None else heard})
        m = m.reshape(2, 4, 2, FRAMES, BINS)[:, [SMALL[p] for p in parts]]
        return m[0] + 1j * m[1], z

    def asked(self, z, part, k, heard):
        """What the big model's network is given for its look number k at these two sounds: the part and the rest."""
        return {"spectrum": given(z), "turn": self.turn[part][k], "heard": heard}

    def first(self, x):
        return np.repeat(spectrum(x)[None] / 2, 2, 0)  # the part and the rest: at first each is half of the whole

    def answer(self, m, z, x, part, k):
        """What one look found: (the two sounds, whether that was the last look)"""
        m = m.reshape(2, 2, 2, 2, FRAMES, BINS)
        y = sound(((m[0] + 1j * m[1]) * z[None]).sum(1))
        y += (x - y.sum(0)) / 2
        return y, k == self.turns - 1 or part != "voice" and np.sqrt((y[0] ** 2).mean()) < QUIET * np.sqrt((x ** 2).mean())

    def one(self, x, part, heard=None):
        """The big model's network for one part, out of x."""
        heard = self.hear(x) if heard is None else heard
        net, z = self.net("s", PACKS[part]), self.first(x)
        for k in range(self.turns):
            y, last = self.answer(net(self.asked(z, part, k, heard)), z, x, part, k)
            if last:
                return y[0]
            z = spectrum(y)

    def sing(self, x, parts):
        """x [2, N] -> [parts, 2, N]"""
        if not self.big:
            m, z = self.masks(x, parts)
            return sound(m * z)
        heard = self.hear(x)
        return np.stack([self.one(x, p, heard) for p in parts])

    def work(self, parts):
        """What sing_all does for every piece: how often it listens and how often it looks for parts, and how much longer the second takes."""
        return (1, len(parts), 10 * self.turns) if self.big else (1, 1, 4)

    def sing_all(self, shelf, n, parts, told):
        """The same answers for many pieces, with one network in memory at a time: it goes over all of them before the next one comes.
        shelf["x", i] holds the pieces, None a silent one; the parts are laid there as [part, i]. told(kind, seconds) after every step."""
        todo = [i for i in range(n) if shelf["x", i] is not None]

        def over(kind, net, before, after):
            """The card never waits: while it is at work on one piece, the processor puts others away and readies the next.
            before(i) and after(i, what before or after gave beside the question, the answer) give (i, question, more), or nothing when a piece is done."""
            more, gaps, t = iter(todo), [], time.time()
            with ThreadPoolExecutor(2) as hands:
                under = {hands.submit(before, i) for _, i in zip(range(AHEAD), more)}
                while under:
                    for x in wait(under, return_when=FIRST_COMPLETED)[0]:
                        under.discard(x)
                        if (ready := x.result()) is None:  # as long as all its looks take
                            told(kind, float(np.mean(gaps[-3 * self.turns:])) * (self.turns if kind else 1))
                            if (i := next(more, None)) is not None:
                                under.add(hands.submit(before, i))
                            continue
                        i, question, *rest = ready
                        y = net(question)
                        gaps.append(time.time() - t)
                        t = time.time()
                        under.add(hands.submit(after, i, rest, y))

        def keep(i, _, y):
            shelf["heard", i] = y
        self.leave()
        over(0, self.net("e", "large-e.bin" if self.big else "small.bin"), lambda i: (i, {"mel": mel(shelf["x", i])}), keep)
        for group in [[p] for p in parts] if self.big else [parts]:
            self.leave()
            if self.big:
                part = group[0]

                def begin(i, part=part):
                    x, heard = shelf["x", i], shelf["heard", i]
                    z = self.first(x)
                    return i, self.asked(z, part, 0, heard), z, x, heard, 0

                def look(i, rest, m, part=part):
                    z, x, heard, k = rest
                    y, last = self.answer(m, z, x, part, k)
                    if last:
                        shelf[part, i] = y[0]
                        return None
                    z = spectrum(y)
                    return i, self.asked(z, part, k + 1, heard), z, x, heard, k + 1
                over(1, self.net("s", PACKS[part]), begin, look)
                continue

            def before(i):
                z = spectrum(shelf["x", i])
                return i, {"spectrum": given(z[None]), "heard": shelf["heard", i]}, z

            def after(i, rest, m):
                m = m.reshape(2, 4, 2, FRAMES, BINS)[:, [SMALL[p] for p in parts]]
                for p, y in zip(parts, sound((m[0] + 1j * m[1]) * rest[0])):
                    shelf[p, i] = y
            over(1, self.net("s", "small.bin"), before, after)
        for i in todo:
            shelf.take("heard", i)


class Shelf:
    """Arrays on the drive instead of in memory, for the moment."""

    def __init__(self, folder):
        self.folder, self.has = Path(folder), {}
        self.folder.mkdir(parents=True, exist_ok=True)

    def _at(self, k):
        return self.folder / f"{k[0]}-{k[1]}"

    def __setitem__(self, k, a):
        self.has[k] = None if a is None else (a.dtype, a.shape)
        if a is not None:
            np.ascontiguousarray(a).tofile(self._at(k))

    def __getitem__(self, k):
        return None if self.has[k] is None else np.fromfile(self._at(k), self.has[k][0]).reshape(self.has[k][1])

    def take(self, *k):
        a = self[k]
        if self.has.pop(k) is not None:
            self._at(k).unlink()
        return a

    def clear(self):
        shutil.rmtree(self.folder, ignore_errors=True)
