"""Stem Fission's two networks on Apple silicon, by MLX: the same steps as the ONNX graphs (build/separator/fission.py)."""
import math

import mlx.core as mx
import numpy as np

mx.set_cache_limit(1 << 30)  # what it keeps for the next step; other programs want memory too
T, F, STEPS, PATCHES, HEARD, HD = 801, 1025, 200, 8, 1024, 64


class Base:
    def __init__(self, file, index, s, part, t=mx.float16):
        raw = np.memmap(file, np.uint8, "r")
        self.s, self.t, self.w, self.table = s, t, {}, {}
        for k, (at, size) in index.items():
            if k.startswith(part):
                a = np.frombuffer(raw[at:at + 2 * int(np.prod(size))], np.float16).reshape(size)
                if len(size) == 4 and "conv" in k:  # here the channels come last
                    a = a.transpose(0, 2, 3, 1)
                elif len(size) == 3 and ".conv." in k:
                    a = a.transpose(0, 2, 1)
                self.w[k] = mx.array(a).astype(t)
        mx.eval(self.w)

    def linear(self, x, name):
        y = x @ self.w[name + ".weight"].T
        return y + self.w[name + ".bias"] if name + ".bias" in self.w else y

    def rms(self, x, name, eps=0):
        y = x.astype(mx.float32)  # the squares do not fit in half precision
        return (y * mx.rsqrt((y * y).mean(-1, keepdims=True) + max(eps, 1e-24))).astype(self.t) * self.w[name + ".weight"]

    def layer(self, x, name=None):
        y = x.astype(mx.float32)
        y = y - y.mean(-1, keepdims=True)
        y = (y * mx.rsqrt((y * y).mean(-1, keepdims=True) + 1e-5)).astype(self.t)
        return y * self.w[name + ".weight"] + self.w[name + ".bias"] if name else y

    def heads(self, qkv, h, hd, key, angles):
        """Questions and keys turned by their place, and the values: [rows, h, n, hd]"""
        b, n, _ = qkv.shape
        q, k, v = mx.split(qkv.reshape(b, n, 3 * h, hd).transpose(0, 2, 1, 3), 3, axis=1)
        if key not in self.table:
            a = angles()
            self.table[key] = [mx.array(f(a).astype(np.float32)).astype(self.t) for f in (np.cos, np.sin)]
        c, s = self.table[key]

        def turn(x):
            a, b = mx.split(x, 2, axis=-1)
            return mx.concatenate([a * c - b * s, a * s + b * c], -1)
        return turn(q), turn(k), v


def gelu(x):
    return x * (mx.erf(x * 2 ** -.5) + 1) * .5


def silu(x):
    return x * mx.sigmoid(x)


def look(q, k, v, bias=None):
    return mx.fast.scaled_dot_product_attention(q, k, v, scale=q.shape[-1] ** -.5, mask=bias)


def few(x, size, do):
    """A few rows at a time, so that it never wants much memory at once."""
    out = []
    for i in range(0, x.shape[0], size):
        out.append(do(x[i:i + size]))
        mx.eval(out[-1])
    return mx.concatenate(out) if len(out) > 1 else out[0]


class Encoder(Base):
    def __init__(self, file, index, s, t=mx.float16):
        super().__init__(file, index, s, "e.", t)
        self.w["patch"] = self.w.pop("e.patch_embedding.weight").reshape(s["width"], 64).T

    def angles(self):
        turns = math.pi * 2 ** np.linspace(0, math.log2(112), self.s["width"] // self.s["heads"] // 4)
        a = np.linspace(-1, 1, STEPS)[:, None, None] * turns
        b = np.linspace(-1, 1, PATCHES)[None, :, None] * turns
        return np.concatenate(np.broadcast_arrays(a, b), -1).reshape(STEPS * PATCHES, -1)

    def __call__(self, d):
        w, h = self.s["width"], self.s["heads"]
        x = mx.array(d["mel"]).astype(self.t).reshape(STEPS, 4, PATCHES, 16).transpose(0, 2, 1, 3).reshape(-1, 64) @ self.w["patch"] + self.w["e.patch_embedding.bias"]
        x = self.layer(x, "e.patch_norm")[None]
        heard = []

        def hear(x):
            heard.append(x.astype(mx.float32).reshape(STEPS, HEARD, -1).mean(-1))
        hear(x)
        for i in range(self.s["depth"]):
            p = f"e.blocks.{i}."
            q, k, v = self.heads(self.linear(self.layer(x, p + "attention_norm"), p + "qkv"), h, w // h, 0, self.angles)
            x = x + self.linear(look(q, k, v).transpose(0, 2, 1, 3).reshape(1, -1, w), p + "attention_out")
            a, b = mx.split(self.linear(self.layer(x, p + "feed_forward_norm"), p + "feed_forward_in"), 2, axis=-1)
            x = x + self.linear(silu(a) * b, p + "feed_forward_out")
            hear(self.layer(x, "e.norm") if i == self.s["depth"] - 1 else x)
            mx.eval(x, heard[-1])
        return np.array(mx.stack(heard))


class Separator(Base):
    def __init__(self, file, index, s, t=mx.float16):
        super().__init__(file, index, s, "s.", t)
        at = np.clip((np.arange(800) * 441 / 44100 * 24000 - 959 / 2) / 960, 0, STEPS - 1)
        self.left = mx.array(at.astype(int))
        self.right = mx.minimum(self.left + 1, STEPS - 1)
        self.share = mx.array((at - at.astype(int)).astype(np.float32))[None, :, None]

    def hints(self, heard):
        x = mx.array(heard)
        x = self.layer(x[:, self.left] * (1 - self.share) + x[:, self.right] * self.share)
        out = []
        for i, k in enumerate([1, *self.s["strides"]]):
            p = f"s.adapters.{i}."
            y = (x[:, ::k] * self.w[p + "layer_weight"][:, None]).sum(0) + self.w[p + "layer_bias"]
            y = self.linear(gelu(self.linear(y, p + "proj_in")), p + "proj_out")
            y = self.conv(y[None], p + "conv", padding=1, groups=self.s["dim"])[0]
            out.append(mx.concatenate([y, mx.zeros((1, y.shape[1]), y.dtype)])[:, None])
            mx.eval(out[-1])
        return out

    def conv(self, x, p, **kw):
        return mx.conv1d(x, self.w[p + ".weight"], **kw) + self.w[p + ".bias"]

    def flat(self, x, p):
        return (mx.conv2d(x[None], self.w[p + ".weight"], padding=1) + self.w[p + ".bias"])[0]

    def spectral(self, x, p):
        h, d = self.s["sh"], self.s["sdim"]

        def one(x):
            b, m, _ = x.shape
            y = self.linear(self.rms(x, p + ".norm", 1e-6), p + ".key_value").reshape(b, m, h, 2, d // h)
            k, v = y[:, :, :, 0].transpose(0, 2, 1, 3), y[:, :, :, 1].transpose(0, 2, 1, 3)
            q = self.w[p + ".queries"]
            y = look(mx.broadcast_to(q[None], (b, *q.shape)), k, v, self.w[p + ".bias"])
            y = self.linear(y.transpose(0, 2, 1, 3).reshape(b, -1, d), p + ".out")
            a, b = mx.split(self.linear(self.rms(y, p + ".feed_forward_norm", 1e-6), p + ".feed_forward_in"), 2, axis=-1)
            return y + self.linear(a * silu(b), p + ".feed_forward_out")
        return few(x, 101, one)

    def block(self, x, p, size):
        s, h, n = self.s, self.s["h"], x.shape[1]

        def one(x):
            y = self.rms(x, p + "attention.norm")
            q, k, v = self.heads(self.linear(y, p + "attention.qkv"), h, HD, n, lambda: np.outer(np.arange(n), 10000. ** -(np.arange(0, HD, 2) / HD)))
            a = look(q, k, v)
            if s["gain"]:
                a = a + v * self.w[p + "attention.value_gain"]
            a = a.transpose(0, 2, 1, 3) * mx.sigmoid(self.linear(y, p + "attention.gate"))[..., None]
            x = x + self.linear(a.reshape(*a.shape[:2], h * HD), p + "attention.out")
            if s["conv"] and p.endswith("time."):
                a, b = mx.split(self.linear(self.rms(x, p + "conv.norm_in"), p + "conv.proj_in"), 2, axis=-1)
                y = self.conv(a * mx.sigmoid(b), p + "conv.conv", padding=s["conv"] // 2, groups=s["dim"])
                x = x + self.linear(silu(self.rms(y, p + "conv.norm_out")), p + "conv.proj_out")
            x = x + self.linear(gelu(self.linear(self.rms(x, p + "feed_forward.0"), p + "feed_forward.1")), p + "feed_forward.3")
            return self.rms(x, p + "norm")
        return few(x, size, one)

    def __call__(self, d):
        s = self.s
        hints = self.hints(d["heard"])
        x = self.flat(mx.array(d["spectrum"]).astype(self.t).transpose(1, 2, 0), "s.encoder.conv_in")
        x = few(x, 201, lambda x: self.rms(x, "s.encoder.norm_in", 1e-6))
        x = self.rms(self.flat(self.spectral(x, "s.encoder.attention"), "s.encoder.conv_out"), "s.encoder.norm_out", 1e-6)
        if "turn" in d:
            x = x + mx.array(d["turn"]).astype(self.t)
        x = x + hints[0]
        kept, now = [], 1
        for i, k in enumerate(s["strides"]):
            if k > now:
                p = f"s.downsample.{len(kept)}."
                kept.append(x)
                y = self.conv(x.transpose(1, 0, 2), p + "conv", stride=2, padding=2, groups=s["dim"])
                x = silu(self.rms(self.linear(y, p + "proj"), p + "norm")).transpose(1, 0, 2)
            elif k < now:
                skip = kept.pop()
                y = mx.stack([x, (x + mx.concatenate([x[1:], x[-1:]])) * .5], 1).reshape(-1, *x.shape[1:])
                x = y[:skip.shape[0]] + self.linear(skip, f"s.upsample.{len(kept)}.proj")
            now = k
            x = self.block(x.transpose(1, 0, 2), f"s.layers.{i}.time.", 32).transpose(1, 0, 2)
            x = self.block(x, f"s.layers.{i}.band.", 101) + hints[i + 1]
            mx.eval(x)
        x = self.spectral(self.flat(x, "s.decoder.conv_in"), "s.decoder.attention")
        return np.array(self.flat(x, "s.decoder.conv_out").transpose(2, 0, 1).astype(mx.float32))
