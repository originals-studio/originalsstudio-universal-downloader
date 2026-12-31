"""The separator's network on Apple silicon, by MLX: the same steps as the ONNX graph (build/separator/make.py)."""
import mlx.core as mx
import numpy as np

D, HEADS, HD, DEPTH = 256, 8, 64, 12


class Net:
    def __init__(self, weights, index, bands, half=True):
        self.t = mx.float16 if half else mx.float32
        raw = np.memmap(weights, np.uint8, "r")
        self.w = {k: mx.array(np.frombuffer(raw[at:at + 2 * int(np.prod(shape))], np.float16).reshape(shape)).astype(self.t) for k, (at, shape) in index.items()}
        self.bands = bands
        self.cuts = np.cumsum([4 * b for b in bands])[:-1].tolist()
        self.table = {}

    def linear(self, x, name):
        y = x @ self.w[name + ".weight"].T
        return y + self.w[name + ".bias"] if name + ".bias" in self.w else y

    def norm(self, x, name, dim):
        y = x.astype(mx.float32)  # the squares do not fit in half precision
        y = y / mx.maximum(mx.sqrt((y * y).sum(-1, keepdims=True)), 1e-12)
        return (y * (self.w[name].astype(mx.float32) * dim ** .5)).astype(self.t)

    def turns(self, name, n):
        if name not in self.table:
            f = (np.arange(n)[:, None] * 10000. ** -(np.arange(HD) / HD)).astype(np.float32)
            b = np.clip(np.array(self.w[name].astype(mx.float32)), -2 * np.pi, 0)[:, None]
            self.table[name] = [mx.array(a).astype(self.t) for a in (np.cos(f), np.sin(f), np.cos(f + b), np.sin(f + b))]
        return self.table[name]

    def attend(self, x, p):
        batch, n, _ = x.shape
        x = self.norm(x, p + ".0.norm.gamma", D)
        q, k, v = mx.split(self.linear(x, p + ".0.to_qkv").reshape(batch, n, 3 * HEADS, HD).transpose(0, 2, 1, 3), 3, axis=1)
        qc, qs, kc, ks = self.turns(p + ".0.pope_embed.bias", n)
        q, k = mx.logaddexp(q, mx.array(0, q.dtype)), mx.logaddexp(k, mx.array(0, k.dtype))
        q, k = mx.concatenate([q * qc, q * qs], -1), mx.concatenate([k * kc, k * ks], -1)
        y = mx.fast.scaled_dot_product_attention(q, k, v, scale=HD ** -.5)
        gate = mx.sigmoid(self.linear(x, p + ".0.to_gates")).transpose(0, 2, 1)[..., None]
        return self.linear((y * gate).transpose(0, 2, 1, 3).reshape(batch, n, HEADS * HD), p + ".0.to_out.0")

    def block(self, x, p):
        x = x + self.attend(x, p + ".layers.0")
        y = self.linear(self.norm(x, p + ".layers.0.1.net.0.gamma", D), p + ".layers.0.1.net.1")
        y = y * (mx.erf(y * 2 ** -.5) + 1) * .5
        x = x + self.linear(y, p + ".layers.0.1.net.4")
        return self.norm(x, p + ".norm.gamma", D) if p + ".norm.gamma" in self.w else x

    def __call__(self, sound):
        x = []
        for i, y in enumerate(mx.split(mx.array(sound), self.cuts, axis=1)):
            x.append(self.linear(self.norm(y, f"band_split.to_features.{i}.0.gamma", 4 * self.bands[i]), f"band_split.to_features.{i}.1"))
        x = mx.stack(x)  # band, time, feature
        for i in range(DEPTH):
            x = self.block(x, f"layers.{i}.0")
            x = self.block(x.transpose(1, 0, 2), f"layers.{i}.1").transpose(1, 0, 2)
            mx.eval(x)
        if "final_norm.gamma" in self.w:
            x = self.norm(x, "final_norm.gamma", D)
        out = []
        for i, b in enumerate(self.bands):
            m = f"mask_estimators.0.to_freqs.{i}.0"
            y = self.linear(mx.tanh(self.linear(x[i], m + ".0")), m + ".2")
            out.append(y[:, :4 * b] * mx.sigmoid(y[:, 4 * b:]))
        return np.array(mx.concatenate(out, 1).astype(mx.float32))
