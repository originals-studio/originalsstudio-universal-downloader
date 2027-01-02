"""The bars of a track and the chord in each one, worked out on this computer with numpy alone.

Two small networks do the judging. They were trained for this program on 300 pieces of music whose chords and bars are known,
made for the purpose from the POP909 songs (MIT) and the Groove drum patterns (CC-BY 4.0), and on real guitar out of GuitarSet (CC-BY 4.0).
Both see the music in a way that does not depend on the key: a chord is judged by its distance from each of the twelve roots.
"""
import functools
from pathlib import Path

RATE, N, HOP = 22050, 8192, 2048
LO, HI, FINE = 28, 100, 3  # notes looked at, and steps to a semitone
KINDS = ["", "m", "7", "maj7", "m7", "dim", "sus4", "aug"]
NONE = -1


@functools.lru_cache(1)
def _ears():
    import numpy as np
    with np.load(Path(__file__).with_name("ears.npz"), allow_pickle=False) as z:
        return {k: z[k].astype("f4") for k in z.files}


def _net(np, x, name, n):
    w = _ears()
    for i in range(n):
        x = x @ w[f"{name}{i}w"] + w[f"{name}{i}b"]
        if i < n - 1:
            x = np.maximum(0, x)
    return x


# ---------------------------------------------------------------- what sounds in each beat

def spectrum(np, x):
    """Strength of every third of a semitone over time."""
    fr = np.lib.stride_tricks.sliding_window_view(np.pad(x, (N // 2, N // 2)), N)[::HOP]
    f = 440 * 2 ** ((LO + (np.arange((HI - LO) * FINE) - 1) / FINE - 69) / 12)
    k = np.fft.rfftfreq(N, 1 / RATE)
    wide = np.maximum(f * (2 ** (1 / 36) - 2 ** (-1 / 36)), RATE / N)
    W = np.maximum(0, 1 - np.abs(k[:, None] - f) / wide)
    W = (W / (W.sum(0) + 1e-9)).astype("f4")
    win = np.hanning(N).astype("f4")
    return _tuned(np, np.concatenate([np.abs(np.fft.rfft(fr[s:s + 256] * win, axis=1)).astype("f4") @ W for s in range(0, len(fr), 256)]))


def _tuned(np, S):
    """A track is not always at A=440: the spectrum moved so that its notes fall in the middle step."""
    m = S.mean(0).reshape(-1, FINE).sum(0)
    a = np.angle((m * np.exp(2j * np.pi * np.arange(3) / 3)).sum())
    d = ((a - 2 * np.pi / 3 + np.pi) % (2 * np.pi) - np.pi) / (2 * np.pi) * FINE
    if abs(d) <= 0.15:
        return S
    g = np.arange(S.shape[1]) + d
    i = np.clip(np.floor(g).astype(int), 0, S.shape[1] - 2)
    r = np.clip(g - i, 0, 1).astype("f4")
    return S[:, i] * (1 - r) + S[:, i + 1] * r


def _level(np, S):
    """Each pitch against those around it, so that a loud bass or a dull recording does not decide."""
    L = np.log1p(S)
    def mean(v):
        c = np.cumsum(np.concatenate([np.zeros((len(v), 1)), np.pad(v, ((0, 0), (18, 18)), "reflect")], 1), 1)
        return (c[:, 37:] - c[:, :-37]) / 37
    m = mean(L)
    return np.maximum(0, (L - m) / (np.sqrt(np.maximum(1e-6, mean(L ** 2) - m ** 2)) + 0.08)).astype("f4")


def _notes(np, S):
    """Which notes make up each sound, the overtones of a note being counted as that note."""
    K, n = HI - LO, S.shape[1]
    D, x = np.zeros((K, n), "f4"), np.arange(n)
    for k in range(K):
        for h in range(1, 9):
            p = (k + 12 * np.log2(h)) * FINE + 1
            if p < n:
                D[k] += 0.7 ** (h - 1) * np.exp(-0.5 * ((x - p) / 0.6) ** 2)
    D /= np.linalg.norm(D, axis=1, keepdims=True)
    Y, G = S @ D.T, D @ D.T
    A = Y + 1e-6
    for _ in range(30):
        A *= Y / (A @ G + 1e-6)
    return A


def sounds(np, S, beats):
    """For each beat: strength of the twelve notes in the chords, and in the bass. S: from spectrum()."""
    t, out = np.asarray(beats) * RATE / HOP, []
    for a, b in zip(t, t[1:]):
        i = min(int(np.ceil(a + 0.5)), len(S) - 1)
        part = S[i:max(i + 1, min(int(b + 0.2), len(S)))]
        out.append(np.median(part, 0) * 0.5 + part.mean(0) * 0.5)
    A = _notes(np, _level(np, np.stack(out)))
    m = np.arange(LO, HI)
    high = np.clip((m - 45) / 8, 0, 1) * np.clip((99 - m) / 16, 0, 1)
    low = np.clip((54 - m) / 8, 0, 1)
    fold = lambda w: np.stack([(A * w)[:, m % 12 == p].sum(1) for p in range(12)], 1)
    return fold(high), fold(low)


def _even(np, v, k):
    n = np.linalg.norm(v, axis=1, keepdims=True)
    return v / (n + k * n.mean() + 1e-9)


# ---------------------------------------------------------------- where the bars begin

def hits(np, x, hop=256):
    from . import song
    n = 1024
    win, f = np.hanning(n).astype("f4"), np.fft.rfftfreq(n, 1 / RATE)
    edges = [30, 110, 250, 800, 2500, 10000]
    fr, out = song._frames(np, x, n, hop), []
    for i in range(0, len(fr), 4096):
        m = np.log1p(60 * np.abs(np.fft.rfft(fr[i:i + 4096] * win, axis=1)).astype("f4"))
        out.append(np.stack([m[:, (f >= a) & (f < b)].mean(1) for a, b in zip(edges, edges[1:])], 1))
    out = np.concatenate(out)
    return np.concatenate([np.zeros((2, 5), "f4"), np.maximum(0, out[2:] - out[:-2])])


def places(np, d, beats, high, low):
    """The place of every beat in its bar, 1 to 4, and how well that count fits the music (0 is perfectly). d: from hits()."""
    fps = RATE / 256
    n, beats = len(high), np.asarray(beats)
    gap = np.diff(beats)
    hit = np.zeros((n, 4, 5))
    for s in range(4):
        c = (beats[:n] + s * gap[:n] / 4) * fps - 2
        hit[:, s] = np.stack([d[np.clip(np.round(c + k).astype(int), 0, len(d) - 1)] for k in range(-3, 4)]).max(0)
    hit /= hit.mean((0, 1), keepdims=True) + 0.02
    h, b = _even(np, high, 0.1), _even(np, low, 0.1)
    new = lambda v, k: np.concatenate([np.zeros(min(k, n)), 1 - (v[k:] * v[:-k]).sum(1)])
    F = np.concatenate([hit.reshape(n, -1), np.stack([new(h, 1), new(b, 1), new(h, 2), new(b, 2)], 1)], 1)
    P = np.pad(F, ((4, 4), (0, 0)))
    s = _net(np, np.concatenate([P[i:n + i] for i in range(9)], 1).astype("f4"), "bar", 3)[:, 0]
    # the count goes 1 2 3 4 all through; a slip (a bar cut short) has to be worth a lot
    V, back = np.array([s[0], 0, 0, 0], float), []
    for i in range(1, n):
        a, m = np.roll(V, 1), int(V.argmax())
        back.append(np.where(a >= V[m] - 15, (np.arange(4) - 1) % 4, m))
        V = np.maximum(a, V[m] - 15)
        V[0] += s[i]
    p = [int(V.argmax())]
    for b in back[::-1]:
        p.append(int(b[p[-1]]))
    p = np.array(p[::-1])
    fit = float(-np.mean(np.logaddexp(0, np.where(p == 0, -s, s))))
    return [int(v) + 1 for v in p], fit


# ---------------------------------------------------------------- which chord

def name(np, high, low, place):
    """(chord number for each beat, how sure). A chord number is root * 8 + kind."""
    h, b = _even(np, high, 0.15), _even(np, low, 0.15)
    pad = lambda v: np.pad(v, ((1, 1), (0, 0)), "edge")
    whole = lambda v: np.repeat((v.mean(0) / (np.linalg.norm(v.mean(0)) + 1e-9))[None], len(v), 0)
    X = np.stack([h, b, pad(h)[:-2], pad(h)[2:], pad(b)[:-2], pad(b)[2:], whole(h), whole(b)], 1).astype("f4")
    turn = (np.arange(12) + np.arange(12)[:, None]) % 12
    q = _net(np, X[:, :, turn].transpose(0, 2, 1, 3).reshape(len(X), 12, -1), "chord", 3).reshape(len(X), -1)
    q = q - q.max(1, keepdims=True)
    L = q - np.log(np.exp(q).sum(1, keepdims=True))
    V, back, every = L[0].astype(float), [], np.arange(96)
    for i in range(1, len(L)):  # chords change on the one, sometimes on the three, seldom between
        m = int(V.argmax())
        j = V[m] - 1.5 * {1: 1, 3: 0.675}.get(place[i], 2)
        back.append(np.where(V >= j, every, m))
        V = np.maximum(V, j) + L[i]
    p = [int(V.argmax())]
    for b in back[::-1]:
        p.append(int(b[p[-1]]))
    p = np.array(p[::-1])
    P = np.exp(L).reshape(len(L), 12, 8).sum(2)
    sure = float(np.mean(P[np.arange(len(p)), p // 8]))
    loud = np.linalg.norm(high, axis=1)
    p[loud < 0.12 * np.median(loud)] = NONE
    return p, sure


# ---------------------------------------------------------------- all of it

def listen(np, x, beats, bpm=None, told=None):
    """{beats, place, chords: [[from beat, root, kind]], clear, times}: times is what the tempo has to be multiplied by.

    What was taken for the beat may be every other one, or twice as many. Counting the bars of each reading tells them apart,
    unless the uploader wrote the tempo, which then decides. bpm: the tempo the beats were found at, when it is steady.
    """
    S, d = spectrum(np, x), hits(np, x)
    b = np.asarray(beats)
    mid = (b[1:] + b[:-1]) / 2
    both = np.sort(np.concatenate([b, mid]))
    best = None
    for times, off, t in ((1, 0, b), (1, 0.08, mid), (0.5, 0.1, b[::2]), (0.5, 0.1, b[1::2]), (2, 0.1, both)):
        now = (bpm or 60 / np.median(np.diff(b))) * times
        if len(t) < 9 or not (abs(now / told - 1) < 0.2 if told and any(abs(now / told / m - 1) < 0.02 for m in (0.5, 1, 2)) else 55 < now < 180):
            continue
        h, low = sounds(np, S, t)
        place, fit = places(np, d, t, h, low)
        if best is None or fit - off > best[0]:
            best = fit - off, times, t, place, h, low
    if not best:
        return None
    _, times, t, place, h, low = best
    p, sure = name(np, h, low, place)
    out = []
    for i, c in enumerate(p):
        if not i or c != p[i - 1]:
            out.append([i, int(c) // 8, KINDS[int(c) % 8]] if c != NONE else [i, -1, ""])
    return {"beats": [round(float(v), 4) for v in t], "place": place, "chords": out, "clear": sure > 0.72, "times": times}
