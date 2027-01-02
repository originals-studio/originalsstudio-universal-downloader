"""Writes the network of the vocal separator down as ONNX graphs that read the published weights where they lie.

    python make.py model_bs_polarformer_float16.ckpt ../../app/loader/separator

BS PolarFormer by Roman Solovyev (ZFTurbo), MIT licence:
https://github.com/ZFTurbo/Music-Source-Separation-Training/releases/tag/v1.0.20

The checkpoint is a zip whose files are stored as they are, so a weight is just a place in it: the program downloads
the author's own file and nothing has to be published again.

cpu.onnx    the network in full precision, gpu.onnx in half
index.json  where each weight stands (for Apple's MLX)
"""
import json
import pickle
import struct
import sys
import zipfile
from pathlib import Path

import numpy as np
import onnx
from onnx import TensorProto as TP
from onnx import helper as H

BANDS = [2] * 24 + [4] * 12 + [12] * 8 + [24] * 8 + [48] * 8 + [128, 129]
T, D, HEADS, HD, DEPTH = 1151, 256, 8, 64, 12
SPLIT = 8                                   # the attention over time runs in parts, or it wants gigabytes
AT_ONCE = 1, 24                             # a processor takes each block a few rows at a time, over time and over the bands: what it works on then stays close at hand


class Names(dict):
    """Python's OrderedDict, which can also hold a note about the versions."""


def read(ckpt):
    """name -> (place in the file, the weight itself)"""
    raw, at = Path(ckpt).read_bytes(), {}
    with zipfile.ZipFile(ckpt) as z:
        for i in z.infolist():
            name, extra = struct.unpack("<HH", raw[i.header_offset + 26:i.header_offset + 30])
            assert i.compress_type == zipfile.ZIP_STORED
            at[i.filename.split("/", 1)[1]] = i.header_offset + 30 + name + extra

        class Reader(pickle.Unpickler):  # takes nothing from the file but names, places and shapes
            def persistent_load(self, pid):
                return pid[2], pid[1]

            def find_class(self, module, name):
                if name == "_rebuild_tensor_v2":
                    return lambda store, offset, size, stride, *_: (store, offset, size, stride)
                if name == "OrderedDict":
                    return Names
                if name.endswith("Storage"):
                    return name
                raise ValueError(f"{module}.{name}")
        with z.open(next(n for n in z.namelist() if n.endswith("data.pkl"))) as f:
            d = Reader(f).load()
    out = {}
    for k, ((store, kind), offset, size, stride) in d.items():
        if "inv_freqs" in k:
            continue
        n, want = int(np.prod(size)), tuple(int(np.prod(size[i + 1:])) for i in range(len(size)))
        assert kind == "HalfStorage" and tuple(stride) == want, (k, kind, stride)
        place = at[f"data/{store}"] + 2 * offset
        assert place % 64 == 0, k
        out[k] = place, np.frombuffer(raw, np.float16, n, place).reshape(size)
    return out


class Graph:
    def __init__(self, weights, where, half):
        self.w, self.where, self.half = weights, where, half
        self.nodes, self.inits, self.n = [], [], 0
        self.top = self.nodes
        self.t = TP.FLOAT16 if half else TP.FLOAT
        self.seen = {}

    def op(self, kind, *ins, out=1, **attrs):
        self.n += 1
        outs = [f"v{self.n}_{i}" for i in range(out)]
        self.nodes.append(H.make_node(kind, list(ins), outs, name=f"{kind}{self.n}", **attrs))
        return outs[0] if out == 1 else outs

    def above(self, do):
        """Worked out once, outside of the block that is gone through again and again."""
        here, self.nodes = self.nodes, self.top
        try:
            return do()
        finally:
            self.nodes = here

    def const(self, a, dtype=None):
        a = np.asarray(a)
        if dtype is None:
            dtype = np.int64 if a.dtype.kind == "i" else (np.float16 if self.half else np.float32)
        a = a.astype(dtype)
        key = (a.dtype.str, a.shape, a.tobytes())
        if key not in self.seen:
            self.seen[key] = f"c{len(self.seen)}"
            self.inits.append(onnx.numpy_helper.from_array(a, self.seen[key]))
        return self.seen[key]

    def weight(self, name, turn=False):
        """A weight in the checkpoint; full precision turns it on opening, once."""
        if name not in self.seen:
            a, (at, size) = self.w[name], self.where[name]
            t = TP(); t.name, t.data_type = name, TP.FLOAT16
            t.dims.extend(a.shape)
            t.data_location = TP.EXTERNAL
            for k, v in (("location", "weights.ckpt"), ("offset", at), ("length", size)):
                e = t.external_data.add(); e.key, e.value = k, str(v)
            self.inits.append(t)
            self.seen[name] = name if self.half else self.above(lambda: self.op("Cast", name, to=TP.FLOAT))
        x = self.seen[name]
        if turn:
            if (name, "t") not in self.seen:
                self.seen[(name, "t")] = self.above(lambda: self.op("Transpose", x, perm=[1, 0]))
            x = self.seen[(name, "t")]
        return x

    def cast(self, x, to):
        return self.op("Cast", x, to=to) if self.half else x

    def linear(self, x, name):
        y = self.op("MatMul", x, self.weight(name + ".weight", turn=True))
        return self.op("Add", y, self.weight(name + ".bias")) if name + ".bias" in self.w else y

    def norm(self, x, name, dim):
        # the squares do not fit in half precision
        y = self.cast(x, TP.FLOAT)
        size = self.op("Sqrt", self.op("ReduceSum", self.op("Mul", y, y), self.const([-1]), keepdims=1))
        y = self.op("Div", y, self.op("Max", size, self.const(1e-12, np.float32)))
        g = self.weight(name)
        g = self.op("Mul", self.cast(g, TP.FLOAT), self.const(dim ** .5, np.float32))
        return self.cast(self.op("Mul", y, g), self.t)

    def turns(self, name, n):
        """PoPE's angles: a table for the questions and one per head for the keys."""
        inv = 10000. ** -(np.arange(HD, dtype=np.float64) / HD)
        f = (np.arange(n)[:, None] * inv[None]).astype(np.float32)
        b = np.clip(self.w[name].astype(np.float32), -2 * np.pi, 0)
        c, s = self.const(np.cos(f), np.float32), self.const(np.sin(f), np.float32)
        cb, sb = self.const(np.cos(b)[:, None], np.float32), self.const(np.sin(b)[:, None], np.float32)
        kc = self.op("Sub", self.op("Mul", c, cb), self.op("Mul", s, sb))
        ks = self.op("Add", self.op("Mul", s, cb), self.op("Mul", c, sb))
        return [self.cast(x, self.t) for x in (c, s, kc, ks)]

    def polar(self, x, c, s):
        if self.half:
            x = self.op("Softplus", x)
        else:  # the same said in steps of which the processor does many numbers at a time
            x = self.op("Add", self.op("Relu", x), self.op("Log", self.op("Add", self.op("Exp", self.op("Neg", self.op("Abs", x))), self.const(1.))))
        return self.op("Concat", self.op("Mul", x, c), self.op("Mul", x, s), axis=-1)

    def attend(self, x, p, batch, n, parts):
        x = self.norm(x, p + ".0.norm.gamma", D)
        qkv = self.op("Reshape", self.linear(x, p + ".0.to_qkv"), self.const([batch, n, 3 * HEADS, HD]))
        qkv = self.op("Transpose", qkv, perm=[0, 2, 1, 3])
        q, k, v = self.op("Split", qkv, self.const([HEADS] * 3), out=3, axis=1)
        qc, qs, kc, ks = self.above(lambda: self.turns(p + ".0.pope_embed.bias", n))
        q = self.op("Mul", self.polar(q, qc, qs), self.const(HD ** -.5))
        k = self.op("Transpose", self.polar(k, kc, ks), perm=[0, 1, 3, 2])

        def one(q, k, v):
            return self.op("MatMul", self.op("Softmax", self.op("MatMul", q, k), axis=-1), v)
        if parts == 1:
            y = one(q, k, v)
        else:
            size = self.const([len(a) for a in np.array_split(np.arange(batch), parts)])
            y = [self.op("Split", a, size, out=parts, axis=0) for a in (q, k, v)]
            y = self.op("Concat", *(one(*a) for a in zip(*y)), axis=0)
        gate = self.op("Sigmoid", self.linear(x, p + ".0.to_gates"))
        gate = self.op("Unsqueeze", self.op("Transpose", gate, perm=[0, 2, 1]), self.const([3]))
        y = self.op("Transpose", self.op("Mul", y, gate), perm=[0, 2, 1, 3])
        return self.linear(self.op("Reshape", y, self.const([batch, n, HEADS * HD])), p + ".0.to_out.0")

    def gelu(self, x):
        y = self.op("Erf", self.op("Mul", x, self.const(2 ** -.5)))
        return self.op("Mul", self.op("Mul", x, self.op("Add", y, self.const(1.))), self.const(.5))

    def block(self, x, p, batch, n, parts=1):
        if self.half:
            return self.whole(x, p, batch, n, parts)
        few = AT_ONCE[batch != len(BANDS)]
        more = -batch % few  # rows of nothing, to make it come out even
        if more:
            x = self.op("Concat", x, self.const(np.zeros((more, n, D), np.float32)), axis=0)
        y = self.op("Reshape", x, self.const([-1, few, n, D]))
        self.nodes, self.n = [], self.n + 1
        some = f"some{self.n}"
        out = self.whole(some, p, few, n)
        body = H.make_graph(self.nodes, "block", [H.make_tensor_value_info(some, self.t, [few, n, D])], [H.make_tensor_value_info(out, self.t, [few, n, D])])
        self.nodes = self.top
        y = self.op("Reshape", self.op("Scan", y, body=body, num_scan_inputs=1), self.const([-1, n, D]))
        return self.op("Slice", y, self.const([0]), self.const([batch]), self.const([0])) if more else y

    def whole(self, x, p, batch, n, parts=1):
        x = self.op("Add", x, self.attend(x, p + ".layers.0", batch, n, parts))
        y = self.gelu(self.linear(self.norm(x, p + ".layers.0.1.net.0.gamma", D), p + ".layers.0.1.net.1"))
        x = self.op("Add", x, self.linear(y, p + ".layers.0.1.net.4"))
        return self.norm(x, p + ".norm.gamma", D) if p + ".norm.gamma" in self.w else x

    def make(self, path):
        cuts = self.const([4 * b for b in BANDS])
        parts = self.op("Split", "sound", cuts, out=len(BANDS), axis=1)
        x = []
        for i, b in enumerate(BANDS):
            y = parts[i]
            size = self.op("Sqrt", self.op("ReduceSum", self.op("Mul", y, y), self.const([-1]), keepdims=1))
            y = self.op("Div", y, self.op("Max", size, self.const(1e-12, np.float32)))
            g = self.op("Mul", self.cast(self.weight(f"band_split.to_features.{i}.0.gamma"), TP.FLOAT), self.const((4 * b) ** .5, np.float32))
            y = self.linear(self.cast(self.op("Mul", y, g), self.t), f"band_split.to_features.{i}.1")
            x.append(self.op("Unsqueeze", y, self.const([0])))
        x = self.op("Concat", *x, axis=0)                                     # band, time, feature
        for i in range(DEPTH):
            x = self.block(x, f"layers.{i}.0", len(BANDS), T, SPLIT)
            x = self.block(self.op("Transpose", x, perm=[1, 0, 2]), f"layers.{i}.1", T, len(BANDS))
            x = self.op("Transpose", x, perm=[1, 0, 2])
        if "final_norm.gamma" in self.w:
            x = self.norm(x, "final_norm.gamma", D)
        out = []
        for i, y in enumerate(self.op("Split", x, self.const([1] * len(BANDS)), out=len(BANDS), axis=0)):
            m = f"mask_estimators.0.to_freqs.{i}.0"
            y = self.op("Squeeze", y, self.const([0]))
            y = self.linear(self.op("Tanh", self.linear(y, m + ".0")), m + ".2")
            a, b = self.op("Split", y, self.const([4 * BANDS[i]] * 2), out=2, axis=1)
            out.append(self.op("Mul", a, self.op("Sigmoid", b)))
        y = self.cast(self.op("Concat", *out, axis=1), TP.FLOAT)
        self.nodes[-1].output[0] = "mask"
        dim = 4 * sum(BANDS)
        g = H.make_graph(self.nodes, "separator", [H.make_tensor_value_info("sound", TP.FLOAT, [T, dim])],
                         [H.make_tensor_value_info("mask", TP.FLOAT, [T, dim])], self.inits)
        m = H.make_model(g, opset_imports=[H.make_opsetid("", 17)], producer_name="Originals Studio")
        m.ir_version = 8
        Path(path).write_bytes(m.SerializeToString())


def main(ckpt, out, frames=T, depth=DEPTH):
    globals().update(T=int(frames), DEPTH=int(depth))  # smaller ones are for trials
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    found = read(ckpt)
    w, where = {k: a for k, (_, a) in found.items()}, {k: (at, a.nbytes) for k, (at, a) in found.items()}
    (out / "index.json").write_text(json.dumps({k: [at, list(a.shape)] for k, (at, a) in found.items()}, separators=(",", ":")))
    for half, name in ((False, "cpu.onnx"), (True, "gpu.onnx")):
        Graph(w, where, half).make(out / name)
    for p in sorted(out.iterdir()):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main(*sys.argv[1:5])
