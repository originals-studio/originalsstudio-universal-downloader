"""Ways to run Meta's small network faster on Apple's chips: time, memory, and how like today's answer."""
import functools
import sys
import time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from loader import fission as F, separate as P  # noqa: E402
P.fetch("small.bin", lambda p: None)
sys.path.insert(0, str(P.fetch("mlx", lambda p: None)))
import mlx.core as mx  # noqa: E402
from loader import fission_mlx as M  # noqa: E402
s, index, file = F.told()["shapes"]["small"], F.told()["files"]["small.bin"], P.HERE / "small.bin"
x = F.trial()
few, block, spectral, evals = M.few, M.Separator.block, M.Separator.spectral, mx.eval


def compiled(x, size, do, seen={}):  # one compiled function for each place it is called from
    raise NotImplementedError


class Quick(M.Separator):
    """The same block, each of its halves made into one program the first time."""
    size, lazy = 1, False

    def made(self, key, do):
        self.__dict__.setdefault("seen", {})
        if key not in self.seen:
            self.seen[key] = mx.compile(do)
        return self.seen[key]


def patched(comp, mult, lazy):
    def few_(x, size, do):
        size *= mult
        if comp:
            key = (do.__qualname__, *(c.cell_contents if isinstance(c.cell_contents, (str, int)) else "" for c in do.__closure__ or ()))
            do = seen.setdefault(key, mx.compile(do))
        out = []
        for i in range(0, x.shape[0], size):
            out.append(do(x[i:i + size]))
            if not lazy:
                mx.eval(out[-1])
            else:
                mx.async_eval(out[-1])
        return mx.concatenate(out) if len(out) > 1 else out[0]
    seen = {}
    return few_


heard = None
ref = None
for k in range(2):
    e = M.Encoder(file, index, s)
    for name, comp, mult, lazy in (("now", 0, 1, 0), ("bigger", 0, 4, 0), ("whole", 0, 99, 0), ("async", 0, 1, 1), ("async bigger", 0, 4, 1), ("compiled", 1, 1, 0), ("compiled bigger async", 1, 4, 1)):
        M.few = few if name == "now" else patched(comp, mult, lazy)
        net = M.Separator(file, index, s)
        if heard is None:
            heard = e({"mel": F.mel(x)})
        d = {"spectrum": F.given(F.spectrum(x)[None]), "heard": heard}
        try:
            net(d)
            mx.reset_peak_memory()
            took = []
            for _ in range(3):
                t = time.time()
                y = net(d)
                took.append(round(time.time() - t, 2))
            ref = y if ref is None else ref
            print(name, took, "dB", round(float(10 * np.log10((ref.astype("f8") ** 2).sum() / max(1e-30, ((y.astype("f8") - ref) ** 2).sum()))), 1), f"peak {mx.get_peak_memory() / 1e9:.1f} GB", flush=True)
        except Exception as err:
            print(name, repr(err)[:300], flush=True)
        del net
        mx.clear_cache()
    took = []
    for _ in range(3):
        t = time.time()
        e({"mel": F.mel(x)})
        took.append(round(time.time() - t, 2))
    print("encoder", took, flush=True)
