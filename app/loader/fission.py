"""Stem Fission by Meta (MIT licence): the voice, the bass and the drums out of 8 seconds of a song.

An encoder listens to the whole as a musician would; a second network, told what it heard, says where each part lies in the
spectrum. The steps around the two networks are Meta's own (stem_fission/pipeline.py), written for numpy: no PyTorch to install.
The small model gives every part at once. The big one has a network for each, and can look at its own answer again.
"""
import hashlib
import io
import json
import pickle
import shutil
import struct
import zipfile
from functools import lru_cache
from pathlib import Path

import numpy as np

from .separate import PACKS

NET = Path(__file__).with_name("separator")
RATE, N, FFT, STEP, FRAMES, BINS = 44100, 352800, 2048, 441, 801, 1025
SMALL = {"drums": 0, "bass": 1, "voice": 3}  # where the small model's answer holds them
ORDER = ("voice", "bass", "drums")  # the big one: each out of what the one before left, so that nothing is taken twice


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

    def __init__(self, here, big, way, open_, turns=1):
        self.big, self.turns, self.way, self.open = big, turns, way, open_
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
                name = ("large" if self.big else "small") + f"-{part}" + ("-cpu" if self.way == "cpu" else "") + ".onnx"
                self.nets[part, pack] = self.open(_graph(self.here, name, pack))
        return self.nets[part, pack]

    def ready(self, parts):
        """Opens what these parts need, before the clock of a song starts."""
        self.net("e", "large-e.bin" if self.big else "small.bin")
        for p in parts if self.big else ["voice"]:
            self.net("s", PACKS[p] if self.big else "small.bin")

    def masks(self, x, parts):
        """The small model's answer for these parts: [parts, 2, FRAMES, BINS], and the spectrum it is for."""
        z = spectrum(x)
        m = self.net("s", "small.bin")({"spectrum": given(z[None]), "heard": self.net("e", "small.bin")({"mel": mel(x)})})
        m = m.reshape(2, 4, 2, FRAMES, BINS)[:, [SMALL[p] for p in parts]]
        return m[0] + 1j * m[1], z

    def one(self, x, part):
        """The big model's network for one part, out of x."""
        net, heard = self.net("s", PACKS[part]), self.net("e", "large-e.bin")({"mel": mel(x)})
        z = np.repeat(spectrum(x)[None] / 2, 2, 0)  # the part and the rest: at first each is half of the whole
        for k in range(self.turns):
            m = net({"spectrum": given(z), "turn": self.turn[part][k], "heard": heard}).reshape(2, 2, 2, 2, FRAMES, BINS)
            y = sound(((m[0] + 1j * m[1]) * z[None]).sum(1))
            y += (x - y.sum(0)) / 2
            if k < self.turns - 1:
                z = spectrum(y)
        return y[0]

    def sing(self, x, parts):
        """x [2, N] -> [parts, 2, N]"""
        if not self.big:
            m, z = self.masks(x, parts)
            return sound(m * z)
        out = {}
        for p in sorted(parts, key=ORDER.index):
            out[p] = self.one(x, p)
            x = x - out[p]
        return np.stack([out[p] for p in parts])
