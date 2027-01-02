"""Packs Meta's Stem Fission for the program: its weights in half precision, and the steps of its networks as ONNX graphs.

    python fission.py STEM_FISSION_SOURCE WEIGHTS PACKS ../../app/loader/separator

Stem Fission by Dunn, Polisi, Qian, Cheng and Yang (Meta), MIT licence; its encoder comes from PupuM2D, MIT licence:
https://github.com/facebookresearch/stem-fission

PACKS  small.bin: the small model. large-e.bin: the big one's encoder. large-v.bin, large-b.bin, large-d.bin: the big one's
       network for the voice, the bass and the drums, all laid out the same, so one graph serves the three.
graphs NAME-e.onnx: mel [800, 128] -> what the encoder heard [layers, 200, 1024]
       NAME-s.onnx: spectrum [channels, 801, 1025], turn [1, 1, width], heard -> mask [channels out, 801, 1025]
       in half precision for graphics cards; the small ones also in full for the processor (-cpu).
fission.json  where each weight stands, and the shapes of the networks
"""
import json
import math
import sys
from pathlib import Path

import numpy as np
from make import Graph, TP
from onnx import helper as H
import os
Q=set(filter(None,os.environ.get("Q","").split(",")))

T, F, STEPS, PATCHES, HEARD, HD = 801, 1025, 200, 8, 1024, 64
FILES = {"small.bin": ("v1-Small", ["encoder", "separator"]), "large-e.bin": ("v1-Large", ["encoder"]),
         "large-v.bin": ("v1-Large", ["vocals"]), "large-b.bin": ("v1-Large", ["bass"]), "large-d.bin": ("v1-Large", ["drums"])}


def pack(src, weights, out):
    """The weights, each at a round place of its file. In the questions and keys of every head the pairs that turn together stand in two halves."""
    import torch
    sys.path.insert(0, str(src))
    from stem_fission.models import MODELS
    index, shapes = {}, {}
    for file, (model, parts) in FILES.items():
        m, at, where = MODELS[model], 0, {}
        names = {"encoder": m.encoder_weights, "separator": next(iter(m.separator_weights.values())), **{k[0]: v for k, v in m.separator_weights.items()}}
        with open(out / file, "wb") as f:
            for part in parts:
                enc = part == "encoder"
                heads = m.encoder.heads if enc else m.separator.heads
                hd = m.encoder.dim // heads if enc else HD
                for k, t in torch.load(Path(weights) / names[part], map_location="cpu", weights_only=True, mmap=True).items():
                    a = t.float().numpy()
                    if k.endswith("qkv.weight") or k.endswith("qkv.bias"):
                        a = a.reshape(3, heads, hd, -1).copy()
                        a[:2] = np.concatenate([a[:2, :, 0::2], a[:2, :, 1::2]], 2)
                        a = a.reshape(t.shape)
                    a = a.astype(np.float16)
                    assert np.isfinite(a).all(), k
                    f.write(b"\0" * (-at % 4096 if a.nbytes >= 1 << 20 else -at % 64))
                    at = f.tell()
                    where[("e." if enc else "s.") + k] = [at, list(a.shape)]
                    f.write(a.tobytes())
                    at = f.tell()
        index[file] = where
        c = m.separator
        shapes[model[3:].lower()] = {"width": m.encoder.dim, "depth": m.encoder.depth, "heads": m.encoder.heads, "dim": c.dim, "h": c.heads, "bands": c.bands, "sdim": c.spectral_dim, "sh": c.spectral_heads,
                                     "layers": c.feature_layers, "strides": list(c.strides), "conv": c.conv_kernel, "gain": c.value_gain, "turns": c.refinement_passes, "stems": c.stems}
    assert index["large-v.bin"] == index["large-b.bin"] == index["large-d.bin"]
    return index, shapes


class Net(Graph):
    """What the two networks share. `file` is where the weights lie, `s` the shape of the model."""

    def __init__(self, w, where, half, file, s):
        super().__init__(w, where, half)
        self.file, self.s = file, s

    def weight(self, name, turn=False):
        new = name not in self.seen
        x = super().weight(name, turn)
        if new:
            t = next(i for i in reversed(self.inits) if i.name == name)
            next(e for e in t.external_data if e.key == "location").value = self.file
        return x

    def shape(self, x, *size):
        return self.op("Reshape", x, self.const(list(size)))

    def turn(self, x, *perm):
        return self.op("Transpose", x, perm=list(perm))

    def rms(self, x, name, eps):
        y = self.cast(x, TP.FLOAT)  # the squares do not fit in half precision
        if "norm" in Q:
            w = self.weight(name + ".weight"); n = self.w[name + ".weight"].shape[0]
            y = self.op("SimplifiedLayerNormalization", y, self.const(np.ones(n), np.float32), axis=-1, epsilon=max(eps, 1e-24), stash_type=1)
            return self.op("Mul", self.cast(y, self.t), w)
        size = self.op("Sqrt", self.op("Add", self.op("ReduceMean", self.op("Mul", y, y), axes=[-1], keepdims=1), self.const(max(eps, 1e-24), np.float32)))
        return self.op("Mul", self.cast(self.op("Div", y, size), self.t), self.weight(name + ".weight"))

    def layer(self, x, name=None):
        y = self.cast(x, TP.FLOAT)
        if "norm" in Q and name:
            n = self.w[name + ".weight"].shape[0]
            y = self.cast(self.op("LayerNormalization", y, self.const(np.ones(n), np.float32), self.const(np.zeros(n), np.float32), axis=-1, epsilon=1e-5), self.t)
            return self.op("Add", self.op("Mul", y, self.weight(name + ".weight")), self.weight(name + ".bias"))
        y = self.op("Sub", y, self.op("ReduceMean", y, axes=[-1], keepdims=1))
        size = self.op("Sqrt", self.op("Add", self.op("ReduceMean", self.op("Mul", y, y), axes=[-1], keepdims=1), self.const(1e-5, np.float32)))
        y = self.cast(self.op("Div", y, size), self.t)
        return self.op("Add", self.op("Mul", y, self.weight(name + ".weight")), self.weight(name + ".bias")) if name else y

    def gelu(self, x):
        return self.op("Gelu", x, domain="com.microsoft") if "gelu" in Q else super().gelu(x)

    def mha(self, qkv, n, h, hd, angles):
        """qkv [rows, n, 3 h hd] -> [rows, n, h hd], and v"""
        q, k, v = self.op("Split", qkv, self.const([h * hd] * 3), out=3, axis=-1)
        cos, sin = self.const(np.cos(angles).astype(np.float32)), self.const(np.sin(angles).astype(np.float32))
        q, k = (self.op("RotaryEmbedding", x, self.const([0]), cos, sin, domain="com.microsoft", interleaved=0) for x in (q, k))
        return self.op("MultiHeadAttention", q, k, v, domain="com.microsoft", num_heads=h), v

    def silu(self, x):
        return self.op("Mul", x, self.op("Sigmoid", x))

    def parts(self, xs, n, parts, do):
        """The same sums for a few rows at a time, so that they never want much memory at once. xs are cut, n rows long."""
        if parts == 1:
            return do(*xs)
        size = self.const([len(a) for a in np.array_split(np.arange(n), parts)])
        cut = [self.op("Split", x, size, out=parts, axis=0) for x in xs]
        return self.op("Concat", *(do(*a) for a in zip(*cut)), axis=0)

    def rotate(self, x, cos, sin):
        a, b = self.op("Split", x, self.const([cos.shape[-1]] * 2), out=2, axis=-1)
        c, s = self.const(cos), self.const(sin)
        return self.op("Concat", self.op("Sub", self.op("Mul", a, c), self.op("Mul", b, s)), self.op("Add", self.op("Mul", a, s), self.op("Mul", b, c)), axis=-1)

    def heads(self, qkv, n, h, hd, angles):
        """qkv [rows, n, 3 h hd] -> q, k turned by their place, v: [rows, h, n, hd]"""
        y = self.turn(self.shape(qkv, -1, n, 3 * h, hd), 0, 2, 1, 3)
        q, k, v = self.op("Split", y, self.const([h] * 3), out=3, axis=1)
        cos, sin = np.cos(angles).astype(np.float32), np.sin(angles).astype(np.float32)
        return self.op("Mul", self.rotate(q, cos, sin), self.const(hd ** -.5)), self.rotate(k, cos, sin), v

    def look(self, q, k, v, bias=None):
        y = self.op("MatMul", q, self.turn(k, 0, 1, 3, 2))
        if bias:
            y = self.op("Add", y, bias)
        return self.op("MatMul", self.op("Softmax", y, axis=-1), v)

    def save(self, path, ins, out, name):
        y = self.cast(out, TP.FLOAT)
        if y == out:
            y = self.op("Identity", y)
        self.nodes[-1].output[0] = name
        g = H.make_graph(self.nodes, "separator", ins, [H.make_empty_tensor_value_info(name)], self.inits)
        g.output[0].type.tensor_type.elem_type = TP.FLOAT
        m = H.make_model(g, opset_imports=[H.make_opsetid("", 17), H.make_opsetid("com.microsoft", 1)], producer_name="Originals Studio")
        m.ir_version = 8
        Path(path).write_bytes(m.SerializeToString())


def encoder(g, path):
    s = g.s
    w, heads, hd = s["width"], s["heads"], s["width"] // s["heads"]
    x = g.cast("mel", g.t)
    x = g.shape(g.turn(g.shape(x, STEPS, 4, PATCHES, 16), 0, 2, 1, 3), STEPS * PATCHES, 64)
    if "e.patch" not in g.seen:  # one patch is 64 numbers: the convolution is a product
        g.seen["e.patch"] = g.turn(g.shape(g.weight("e.patch_embedding.weight"), w, 64), 1, 0)
    x = g.op("Add", g.op("MatMul", x, g.seen["e.patch"]), g.weight("e.patch_embedding.bias"))
    x = g.shape(g.layer(x, "e.patch_norm"), 1, STEPS * PATCHES, w)
    turns = math.pi * 2 ** np.linspace(0, math.log2(112), hd // 4)
    a = np.linspace(-1, 1, STEPS)[:, None, None] * turns
    b = np.linspace(-1, 1, PATCHES)[None, :, None] * turns
    angles = np.concatenate(np.broadcast_arrays(a, b), -1).reshape(-1, hd // 2)
    heard = []

    def hear(x):  # 1024 numbers for each step
        y = g.op("ReduceMean", g.cast(g.shape(x, STEPS, HEARD, w // 128), TP.FLOAT), axes=[-1], keepdims=0)
        heard.append(g.op("Unsqueeze", y, g.const([0])))
    hear(x)
    for i in range(s["depth"]):
        p = f"e.blocks.{i}."
        if "mha" in Q:
            y = g.mha(g.linear(g.layer(x, p + "attention_norm"), p + "qkv"), STEPS * PATCHES, heads, hd, angles)[0]
        else:
            q, k, v = g.heads(g.linear(g.layer(x, p + "attention_norm"), p + "qkv"), STEPS * PATCHES, heads, hd, angles)
            y = g.shape(g.turn(g.look(q, k, v), 0, 2, 1, 3), 1, STEPS * PATCHES, w)
        x = g.op("Add", x, g.linear(y, p + "attention_out"))
        a, b = g.op("Split", g.linear(g.layer(x, p + "feed_forward_norm"), p + "feed_forward_in"), g.const([4 * w] * 2), out=2, axis=-1)
        x = g.op("Add", x, g.linear(g.op("Mul", g.silu(a), b), p + "feed_forward_out"))
        hear(g.layer(x, "e.norm") if i == s["depth"] - 1 else x)
    y = g.op("Concat", *heard, axis=0)
    g.half = False  # the numbers are in full already
    g.save(path, [H.make_tensor_value_info("mel", TP.FLOAT, [800, 128])], y, "heard")


def between():
    """From the encoder's 200 steps to the 800 frames of the spectrum."""
    at = np.clip((np.arange(800) * 441 / 44100 * 24000 - 959 / 2) / 960, 0, STEPS - 1)
    left = at.astype(int)
    m = np.zeros((800, STEPS), np.float32)
    m[np.arange(800), left] += 1 - (at - left)
    m[np.arange(800), np.minimum(left + 1, STEPS - 1)] += at - left
    return m


def upward(short, long):
    """Each frame twice, the second halfway to the next."""
    m = np.zeros((2 * short, short), np.float32)
    for i in range(short):
        m[2 * i, i] = 1
        m[2 * i + 1, i] += .5
        m[2 * i + 1, min(i + 1, short - 1)] += .5
    return m[:long]


def separator(g, path, few):
    s, B = g.s, g.s["bands"]
    D, sd, sh = s["dim"], s["sdim"], s["sh"]
    half = np.float16 if g.half else np.float32
    stems = s["stems"] + 1 if s["turns"] else s["stems"]
    came = stems if s["turns"] else 1
    lens = {1: T}
    for k in (2, 4, 8):
        lens[k] = (lens[k // 2] + 1) // 2

    # what the encoder heard, as a little addition to every band of a frame, one for each layer
    heard = g.layer(g.op("MatMul", g.const(between()), g.cast("heard", g.t)))

    def hint(i, stride):
        x = heard if stride == 1 else g.op("Slice", heard, g.const([0]), g.const([800]), g.const([1]), g.const([stride]))
        p = f"s.adapters.{i}."
        x = g.op("ReduceSum", g.op("Mul", x, g.op("Unsqueeze", g.weight(p + "layer_weight"), g.const([1]))), g.const([0]), keepdims=0)
        x = g.linear(g.gelu(g.linear(g.op("Add", x, g.weight(p + "layer_bias")), p + "proj_in")), p + "proj_out")
        x = g.op("Conv", g.op("Unsqueeze", g.turn(x, 1, 0), g.const([0])), g.weight(p + "conv.weight"), g.weight(p + "conv.bias"), group=D, pads=[1, 1], kernel_shape=[3])
        x = g.op("Concat", x, g.const(np.zeros((1, D, 1), half), half), axis=2)
        return g.turn(x, 2, 0, 1)  # frames, 1, D
    steps = [1, *s["strides"]]
    hints = [hint(i, k) for i, k in enumerate(steps)]

    def conv(x, p, top=1, bottom=1):  # frames, places, width
        x = g.op("Unsqueeze", g.turn(x, 2, 0, 1), g.const([0]))
        return g.op("Squeeze", g.op("Conv", x, g.weight(p + ".weight"), g.weight(p + ".bias"), pads=[top, 1, bottom, 1], kernel_shape=[3, 3]), g.const([0]))

    def spectral(x, p, n, m):
        """n places ask m others, in each frame."""
        q = g.op("Mul", g.weight(p + ".queries"), g.const((sd // sh) ** -.5))
        y = g.linear(g.rms(x, p + ".norm", 1e-6), p + ".key_value")
        y = g.turn(g.shape(y, -1, m, 2 * sh, sd // sh), 0, 2, 1, 3)
        y = g.shape(y, -1, sh, 2, m, sd // sh)
        k, v = (g.op("Squeeze", a, g.const([2])) for a in g.op("Split", y, g.const([1, 1]), out=2, axis=2))
        y = g.turn(g.look(q, k, v, g.weight(p + ".bias")), 0, 2, 1, 3)
        y = g.linear(g.shape(y, -1, n, sd), p + ".out")
        a, b = g.op("Split", g.linear(g.rms(y, p + ".feed_forward_norm", 1e-6), p + ".feed_forward_in"), g.const([2 * sd] * 2), out=2, axis=-1)
        return g.op("Add", y, g.linear(g.op("Mul", a, g.silu(b)), p + ".feed_forward_out"))

    def framed(x, axis, to, do):
        """With every pitch open a song is wide: a few frames at a time, each with its neighbours, since the convolutions look one frame to either side."""
        out = []
        for part in np.array_split(np.arange(T), few * 4):
            a, b = int(part[0]), int(part[-1]) + 1
            y = g.op("Slice", x, g.const([max(a - 1, 0)]), g.const([min(b + 1, T)]), g.const([axis]))
            out.append(do(y, int(a == 0), int(b == T)))
        return g.op("Concat", *out, axis=to)

    def level(x, p):
        return g.parts([x], T, few, lambda x: g.rms(x, p, 1e-6))

    def block(x, p, n, many, parts):
        angles = np.outer(np.arange(n), 10000. ** -(np.arange(0, HD, 2) / HD))
        h = s["h"]

        def attend(x):
            x = g.rms(x, p + "attention.norm", 0)
            if "mha" in Q:
                y, v = g.mha(g.linear(x, p + "attention.qkv"), n, h, HD, angles)
                y = g.shape(y, -1, n, h, HD)
                if s["gain"]:
                    y = g.op("Add", y, g.op("Mul", g.shape(v, -1, n, h, HD), g.turn(g.weight(p + "attention.value_gain"), 1, 0, 2)))
                gate = g.op("Unsqueeze", g.op("Sigmoid", g.linear(x, p + "attention.gate")), g.const([3]))
                return g.linear(g.shape(g.op("Mul", y, gate), -1, n, h * HD), p + "attention.out")
            q, k, v = g.heads(g.linear(x, p + "attention.qkv"), n, h, HD, angles)
            y = g.look(q, k, v)
            if s["gain"]:
                y = g.op("Add", y, g.op("Mul", v, g.weight(p + "attention.value_gain")))
            gate = g.op("Unsqueeze", g.op("Sigmoid", g.linear(x, p + "attention.gate")), g.const([3]))
            return g.linear(g.shape(g.op("Mul", g.turn(y, 0, 2, 1, 3), gate), -1, n, h * HD), p + "attention.out")

        def feed(x):
            if s["conv"] and p.endswith("time."):
                a, b = g.op("Split", g.linear(g.rms(x, p + "conv.norm_in", 0), p + "conv.proj_in"), g.const([D, D]), out=2, axis=-1)
                y = g.turn(g.op("Mul", a, g.op("Sigmoid", b)), 0, 2, 1)
                y = g.op("Conv", y, g.weight(p + "conv.conv.weight"), g.weight(p + "conv.conv.bias"), group=D, pads=[s["conv"] // 2] * 2, kernel_shape=[s["conv"]])
                x = g.op("Add", x, g.linear(g.silu(g.rms(g.turn(y, 0, 2, 1), p + "conv.norm_out", 0)), p + "conv.proj_out"))
            y = g.gelu(g.linear(g.rms(x, p + "feed_forward.0", 0), p + "feed_forward.1"))
            return g.rms(g.op("Add", x, g.linear(y, p + "feed_forward.3")), p + "norm", 0)
        x = g.op("Add", x, g.parts([x], many, parts, attend))
        return g.parts([x], many, parts, feed)

    def opening(x, top, bottom):
        x = g.op("Conv", g.op("Unsqueeze", x, g.const([0])), g.weight("s.encoder.conv_in.weight"), g.weight("s.encoder.conv_in.bias"), pads=[top, 1, bottom, 1], kernel_shape=[3, 3])
        return spectral(g.rms(g.turn(g.op("Squeeze", x, g.const([0])), 1, 2, 0), "s.encoder.norm_in", 1e-6), "s.encoder.attention", B, F)
    x = framed(g.cast("spectrum", g.t), 1, 0, opening)
    x = level(g.turn(conv(x, "s.encoder.conv_out"), 1, 2, 0), "s.encoder.norm_out")
    if s["turns"]:
        x = g.op("Add", x, g.cast("turn", g.t))
    x = g.op("Add", x, hints[0])
    kept, now = [], 1
    for i, k in enumerate(s["strides"]):
        if k > now:
            p = f"s.downsample.{len(kept)}."
            kept.append(x)
            y = g.op("Conv", g.turn(x, 1, 2, 0), g.weight(p + "conv.weight"), g.weight(p + "conv.bias"), group=D, pads=[2, 2], strides=[2], kernel_shape=[5])
            x = g.turn(g.silu(g.rms(g.linear(g.turn(y, 0, 2, 1), p + "proj"), p + "norm", 0)), 1, 0, 2)
        elif k < now:
            skip = kept.pop()
            y = g.op("MatMul", g.const(upward(lens[now], lens[k])), g.turn(x, 1, 0, 2))
            x = g.op("Add", g.turn(y, 1, 0, 2), g.linear(skip, f"s.upsample.{len(kept)}.proj"))
        now, n = k, lens[k]
        x = g.turn(block(g.turn(x, 1, 0, 2), f"s.layers.{i}.time.", n, B, max(2, few * n // T * 2)), 1, 0, 2)
        x = g.op("Add", block(x, f"s.layers.{i}.band.", B, n, max(1, few * n // T)), hints[i + 1])
    x = g.turn(conv(x, "s.decoder.conv_in"), 1, 2, 0)
    x = framed(x, 0, 1, lambda x, top, bottom: conv(spectral(x, "s.decoder.attention", F, B), "s.decoder.conv_out", top, bottom))
    g.save(path, [H.make_tensor_value_info("spectrum", TP.FLOAT, [4 * came, T, F]), *([H.make_tensor_value_info("turn", TP.FLOAT, [1, 1, D])] if s["turns"] else []),
                  H.make_tensor_value_info("heard", TP.FLOAT, [s["layers"], STEPS, HEARD])], x, "mask")


def main(src, weights, packs, out):
    packs, out = Path(packs), Path(out)
    packs.mkdir(parents=True, exist_ok=True)
    if not (packs / "fission.json").exists():
        index, shapes = pack(Path(src), weights, packs)
        (packs / "fission.json").write_text(json.dumps({"files": index, "shapes": shapes}, separators=(",", ":")))
    told = json.loads((packs / "fission.json").read_text())
    (out / "fission.json").write_bytes((packs / "fission.json").read_bytes())

    def graph(file, half):
        raw, where = np.memmap(packs / file, np.uint8, "r"), told["files"][file]
        w = {k: np.frombuffer(raw, np.float16, int(np.prod(size)), at).reshape(size) for k, (at, size) in where.items()}
        return Net(w, {k: (at, w[k].nbytes) for k, (at, _) in where.items()}, half, file, told["shapes"][file[:5]])
    encoder(graph("small.bin", True), out / "small-e.onnx")
    separator(graph("small.bin", True), out / "small-s.onnx", 4)
    encoder(graph("small.bin", False), out / "small-e-cpu.onnx")
    separator(graph("small.bin", False), out / "small-s-cpu.onnx", int(os.environ.get("FEW","8")))
    if os.environ.get("ONLY"):
        return
    encoder(graph("large-e.bin", True), out / "large-e.onnx")
    separator(graph("large-v.bin", True), out / "large-s.onnx", 8)
    for p in sorted([*packs.iterdir(), *out.iterdir()]):
        print(p.name, p.stat().st_size)


if __name__ == "__main__":
    main(*sys.argv[1:5])
