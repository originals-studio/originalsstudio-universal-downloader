"""Help for making music with a track: its tempo, its key and where the beat falls, worked out on this computer.

Only numpy is needed. What the uploader wrote ("140 BPM F#m") counts for more than what is heard, since producers know their own beat.
"""
import re

SHARP = ["C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"]
MAJOR = ["C", "Db", "D", "Eb", "E", "F", "F#", "G", "Ab", "A", "Bb", "B"]  # the spelling musicians use for each key
MINOR = ["C", "C#", "D", "Eb", "E", "F", "F#", "G", "G#", "A", "Bb", "B"]
RATE = 22050
MAX = 600  # seconds listened to


def key_name(pc, minor):
    """F#m, Bb: short enough for a file name and understood by every DJ and music program."""
    return (MINOR if minor else MAJOR)[pc % 12] + ("m" if minor else "")


def parse_key(s):
    m = re.fullmatch(r"([A-G])([#b♯♭]?)(m?)", s or "")
    if not m:
        return None
    pc = "C D EF G A B".index(m[1]) + {"#": 1, "♯": 1, "b": -1, "♭": -1}.get(m[2], 0)
    return pc % 12, bool(m[3])


def shift_key(name, steps):
    k = parse_key(name)
    return key_name(k[0] + steps, k[1]) if k else name


# ---------------------------------------------------------------- what the uploader says

BEAT = re.compile(r"\binstrumentals?\b|\b(type|rap|trap|drill|boom ?bap|lo-?fi|r&b|rnb|hip ?hop|afro|reggaeton|dancehall|jersey|pop|sad|free|hard|dark|chill|guitar|piano) beats?\b"
                  r"|\bbeats? (prod|instrumental|tape)\b|\bprod\.? ?(by)?\b|\bbacking tracks?\b|\bkaraoke\b|\bminus one\b|\bno vocals?\b|\btype beat\b|\bfree beat\b|\[beat\]|\(beat\)|\bbeat$"
                  r"|บีท|บีต|ดนตรีเปล่า|คาราโอเกะ|แบ็คกิ้งแทร็ค|แบคกิ้งแทร็ค|ทำนองเปล่า|ไม่มีเสียงร้อง", re.I)


def is_beat(title):
    return bool(BEAT.search(title or ""))


def said(title, text=""):
    """{bpm, key} as written in the title, else in the description. Missing when unclear."""
    out = {}
    for src in (title or "", text or ""):
        if "bpm" not in out:
            hits = {float(a or b) for a, b in re.findall(r"(?<![\d.])(\d{2,3}(?:\.\d{1,2})?)\s*-?bpm\b|\b(?:bpm|tempo)\s*[:=\-–|]?\s*(\d{2,3}(?:\.\d{1,2})?)(?![\d])", src, re.I)}
            hits = {h for h in hits if 40 <= h <= 220}
            if len(hits) == 1:  # a list of other beats in the description names many
                out["bpm"] = hits.pop()
        if "key" not in out:
            note, mode = r"([A-Ga-g])\s?(#|♯|b(?![a-z])|♭|[ -]?sharp|[ -]?flat)?", r"(major|minor|maj|min)"
            hits = {_key(*m) for m in re.findall(rf"\b{note}\s*-?\s*{mode}\b", src, re.I)}
            hits |= {_key(a, b, c) for a, b, c in re.findall(rf"\b(?:key|scale|คีย์)\s*(?:of|is)?\s*[:=\-–|]?\s*{note}\s*(m(?:aj|in)?(?:or)?)?(?![A-Za-z#])", src, re.I)}
            hits |= {_key(a, b, "m") for a, b in re.findall(r"(?<![A-Za-z'’])(?!Am (?:I|the|a|not|so|in)\b)([A-G])(#|♯|b|♭)?m(?![A-Za-z'’])", src)}
            hits.discard(None)
            if len(hits) == 1:
                out["key"] = hits.pop()
    return out


def _key(n, acc, mode):
    acc = (acc or "").strip(" -").lower()
    pc = "C D EF G A B".index(n.upper()) + {"#": 1, "♯": 1, "sharp": 1, "b": -1, "♭": -1, "flat": -1}.get(acc, 0)
    return key_name(pc, (mode or "").lower() in ("m", "min", "minor") or mode == "m")


# ---------------------------------------------------------------- listening

def _frames(np, x, n, hop):
    k = 1 + (len(x) - n) // hop
    return np.lib.stride_tricks.sliding_window_view(x, n)[::hop][:k]


def _onsets(np, x, hop):
    """How much new sound starts at each moment, over all pitches and in the low end alone."""
    n = 1024
    win = np.hanning(n).astype("f4")
    f = np.fft.rfftfreq(n, 1 / RATE)
    edges = np.geomspace(40, 10000, 41)
    band = np.stack([((f >= a) & (f < max(b, a + 22))).astype("f4") for a, b in zip(edges, edges[1:])], 1)
    band /= np.maximum(band.sum(0), 1)
    fr, mel = _frames(np, x, n, hop), []
    for i in range(0, len(fr), 4096):
        mel.append(np.log1p(200 * np.abs(np.fft.rfft(fr[i:i + 4096] * win, axis=1)).astype("f4") @ band))
    mel = np.concatenate(mel)
    d = np.maximum(0, mel[2:] - mel[:-2])
    d = np.concatenate([np.zeros((2, d.shape[1]), "f4"), d])
    return d.mean(1), d[:, :10].mean(1)


def _flat(np, e, w):
    c = np.cumsum(np.concatenate([[0], e]))
    i = np.arange(len(e))
    a, b = np.maximum(0, i - w), np.minimum(len(e), i + w + 1)
    return np.maximum(0, e - (c[b] - c[a]) / (b - a))


def tempo(np, x):
    """{bpm, steady, first}: first is a moment (seconds) where a beat falls."""
    hop = 256
    fps = RATE / hop
    full, low = _onsets(np, x, hop)
    env = _flat(np, full, int(fps * 0.5))
    if len(env) < fps * 8 or env.max() < 1e-3:
        return None
    env /= env.std() + 1e-9
    env = np.minimum(env, 6)
    # how well the track repeats itself after each delay, averaged over stretches of twelve seconds
    w = min(len(env), int(fps * 12))
    ac = 0
    for s in range(0, len(env) - w + 1, max(1, w // 2)):
        p = env[s:s + w] - env[s:s + w].mean()
        F = np.fft.rfft(p, 2 * w)
        a = np.fft.irfft(F * F.conj())[:w] / np.arange(w, 0, -1)
        ac = ac + a / (a[0] + 1e-9)
    bpms = np.geomspace(55, 210, 700)
    lag = np.arange(w)
    at = lambda b, m: np.interp(60 * fps * m / b, lag, ac)
    score = sum(k * at(bpms, m) for m, k in ((1, 1), (2, 0.9), (4, 0.9), (0.5, 0.35), (8, 0.3)))
    score = score - score.min() * 0.2
    score = score * np.exp(-0.5 * (np.log2(bpms / 118) / 0.75) ** 2)
    b = bpms[int(np.argmax(score))]
    # a machine keeps time over the whole track, which pins the number down to a hundredth
    t = np.arange(len(env)) / fps
    fine = np.arange(b * 0.975, b * 1.025, max(0.01, 1.2 / len(env) * fps))
    pull = lambda bs, sig: np.abs(np.exp(-2j * np.pi * np.outer(bs / 60, t)) @ sig)
    e0 = env - env.mean()
    strength = sum(k * pull(fine * m, e0) for m, k in ((1, 1), (2, 1), (4, 1)))
    i = int(np.argmax(strength))
    best = float(fine[i])
    if 0 < i < len(fine) - 1:
        y0, y1, y2 = strength[i - 1:i + 2]
        best += float((y0 - y2) / (2 * (y0 - 2 * y1 + y2) + 1e-12)) * (fine[1] - fine[0])
    exact = best
    # steady: eight-second stretches agree with one unbroken grid
    q = int(fps * 8)
    parts = [np.abs(np.exp(-2j * np.pi * best * 2 / 60 * t[s:s + q]) @ e0[s:s + q]) for s in range(0, len(e0) - q + 1, q)]
    steady = float(np.abs(np.exp(-2j * np.pi * best * 2 / 60 * t) @ e0) / (sum(parts) + 1e-9))
    near = round(best)
    if steady > 0.6 and abs(best - near) < 0.12:
        best = float(near)
    bpm = round(best, 1) if steady > 0.6 else float(round(b if steady < 0.3 else best))
    # which of the four sixteenth positions carries the beat: the one where the low end and the strongest hits land
    T, lo = 60 / best, _flat(np, low, int(fps * 0.5))
    lo = np.minimum(lo / (lo.std() + 1e-9), 6)
    ph = -np.angle(np.exp(-2j * np.pi * best * 4 / 60 * t) @ e0) / (2 * np.pi) * T / 4 % (T / 4)
    k = np.arange(int(t[-1] / T) - 1)
    hits = [float(np.interp(ph + j * T / 4 + k * T, t, lo).sum() + 0.6 * np.interp(ph + j * T / 4 + k * T, t, env).sum()) for j in range(4)]
    loud = np.nonzero(np.abs(x) > 0.03)[0]
    if len(loud):  # tracks nearly always open on a beat
        j = ((loud[0] / RATE - ph - LAG) / (T / 4)) % 4
        if abs(j - round(j)) < 0.25:
            hits[round(j) % 4] *= 1.35
    first = ph + int(np.argmax(hits)) * T / 4 + LAG
    return {"bpm": float(bpm), "steady": steady > 0.75, "first": round(float(first % T), 4), "_env": env, "_pace": float(fine[i] if not 0 < i < len(fine) - 1 else exact)}


def beats(np, x, t):
    """The moment of every beat, from what tempo() found.

    A track made on a grid gets a grid, laid over the sounds themselves to within a few thousandths of a second. One played by hand is followed as it goes.
    """
    end, hop = len(x) / RATE, 64
    if not t["steady"]:
        return _follow(np, t["_env"], 60 / t["_pace"], end)
    # how sharply the level climbs, every three thousandths of a second
    p = np.cumsum(np.concatenate([[0], np.diff(x, prepend=x[0]).astype("f8") ** 2 + 0.02 * x.astype("f8") ** 2]))
    at = np.arange(0, len(x) - 256, hop)
    e = np.log(p[at + 256] - p[at] + 1e-4 * p[-1] / len(at))
    d = np.maximum(0, e[4:] - e[:-4])
    d = np.minimum(d, 4)
    mid = (at[2:len(d) + 2] + 128) / RATE  # the moment each climb belongs to
    step, T, first = hop / RATE, 60 / t["_pace"], t["first"]
    near = np.arange(-int(0.06 / step), int(0.06 / step) + 1)
    for _ in range(3):
        k = np.arange(0, int((end - first - 0.1) / T))
        c = np.round((first + k * T - mid[0]) / step).astype(int)
        ok = (c + near[0] >= 0) & (c + near[-1] < len(d))
        k, c = k[ok], c[ok]
        if len(k) < 16:
            break
        M = d[c[:, None] + near]
        # the same moment in each quarter of the track, then a straight line through the four
        q = np.array_split(np.arange(len(k)), 4)
        got = []
        for g in q:
            s = np.convolve(M[g].mean(0), [0.25, 0.5, 0.25], "same")
            j = int(np.argmax(s))
            got.append((k[g].mean(), near[j] * step, s[j] / (s.mean() + 1e-9)))
        a, b, w = np.array(got).T
        line = np.polyfit(a, b, 1, w=w)
        if np.abs(np.polyval(line, a) - b).max() > 0.012:  # the quarters do not agree on a line: only the middle one is believed
            line = [0, float(np.median(b))]
        first, T = first + line[1], T + line[0]
    bpm = 60 / T
    if abs(bpm - round(bpm)) / bpm * end < 0.03:  # a whole number, as nearly every beat is made with
        n = (end / 2 - first) / T
        first, T = first + n * T - n * 60 / round(bpm), 60 / round(bpm)
    first -= 0.003  # the cut comes just before the sound, never into it
    first -= np.floor(first / T) * T
    return [round(float(v), 4) for v in np.arange(first, end, T)]


def _follow(np, env, T, end):
    """Beats of a track that breathes: each one where the music pushes, and about as far from the last as that one was."""
    fps = RATE / 256
    P, n = T * fps, len(env)
    lag = np.arange(int(P * 0.55), int(P * 1.8))
    cost = -120 * np.log(lag / P) ** 2
    C, back = env.astype(float).copy(), np.full(n, -1)
    for i in range(lag[-1], n):
        v = C[i - lag] + cost
        j = int(v.argmax())
        if v[j] > 0:
            C[i] += v[j]
            back[i] = i - lag[j]
    i = int(n - P * 1.5 + np.argmax(C[int(n - P * 1.5):])) if n > P * 1.5 else n - 1
    out = []
    while i >= 0:
        out.append(round(i / fps + LAG, 4))
        i = back[i]
    return [t for t in out[::-1] if 0 <= t < end]


LAG = 0.020  # an onset shows this much before its true moment, measured on tracks of known timing

# how much each step of the scale belongs, from the key's own note up (Temperley 1999, with the flat seventh that beats in minor lean on)
P_MAJOR = [5.0, 2.0, 3.5, 2.0, 4.5, 4.0, 2.0, 4.5, 2.0, 3.5, 1.5, 4.0]
P_MINOR = [5.0, 2.0, 3.5, 4.5, 2.0, 4.0, 2.0, 4.5, 3.5, 2.0, 3.2, 2.6]
BASS, LEAN = 0.05, 0.05  # weight of the bass line, and of minor being the more common choice


def chroma(np, x):
    """Strength of the twelve notes over the track: (all pitches, bass alone)."""
    n, hop = 8192, 4096
    fr = _frames(np, x, n, hop)
    win = np.hanning(n).astype("f4")
    lo, hi = int(50 * n / RATE), int(2200 * n / RATE)
    pitch, mag, row = [], [], []
    for s in range(0, len(fr), 512):
        m = np.abs(np.fft.rfft(fr[s:s + 512] * win, axis=1)[:, :hi + 2]).astype("f4")
        L = np.log(m + 1e-7)
        c = L[:, lo:hi]
        up = (c > L[:, lo - 1:hi - 1]) & (c >= L[:, lo + 1:hi + 1]) & (m[:, lo:hi] > 0.01 * m[:, lo:hi].max(1, keepdims=True)) & (m[:, lo:hi] > 1e-2)
        r, k = np.nonzero(up)
        k = k + lo
        a, b, g = L[r, k - 1], L[r, k], L[r, k + 1]
        off = 0.5 * (a - g) / (a - 2 * b + g - 1e-9)
        pitch.append(69 + 12 * np.log2((k + off) * RATE / n / 440))
        mag.append(m[r, k])
        row.append(r + s)
    pitch, mag, row = map(np.concatenate, (pitch, mag, row))
    if not len(pitch):
        return None
    w = np.sqrt(mag)
    mid = pitch > 48
    tune = np.angle(np.sum(w[mid] * np.exp(2j * np.pi * pitch[mid]))) / (2 * np.pi)  # tracks are not always at A=440
    pitch = pitch - tune
    near = np.round(pitch)
    w = w * np.maximum(0, 1 - np.abs(pitch - near) / 0.45)
    pc = near.astype(int) % 12
    out = []
    for sel in (pitch >= 45, pitch < 52):
        C = np.zeros((row.max() + 1, 12))
        np.add.at(C, (row[sel], pc[sel]), w[sel])
        t = C.sum(1, keepdims=True)
        out.append((C / np.maximum(t, 1e-9) * np.sqrt(t)).sum(0))
    return out[0], out[1], float(tune)


def key(np, x):
    r = chroma(np, x)
    if not r:
        return None
    full, bass, _ = r
    if full.sum() <= 0:
        return None
    norm = lambda v: (np.asarray(v, float) - np.mean(v)) / (np.std(v) + 1e-9)
    c, b = norm(full), norm(bass) if bass.sum() > 0 else np.zeros(12)
    got = []
    for minor, prof in ((False, P_MAJOR), (True, P_MINOR)):
        p = norm(prof)
        for k in range(12):
            got.append((float(np.dot(np.roll(p, k), c) / 12 + BASS * (b[k] + 0.4 * b[(k + 7) % 12]) + LEAN * minor), k, minor))
    return got


def best_key(got, heard=None):
    """The likeliest key. The chords, where they are known, say more than the notes alone: a key is one that holds them, and that they come home to."""
    c = [(n[0] - b[0], b[1], b[2]) for b, n in zip(heard["chords"], heard["chords"][1:] + [[len(heard["place"])]]) if b[1] >= 0] if heard else []
    if c:
        n = sum(w for w, _, _ in c)
        home = lambda k, m: sum(w for w, r, q in c if r == k and (q in ("m", "m7")) == m) / n
        got = [(s + FITS * sum(w * _fits(r, q, k, m) for w, r, q in c) / n + HOME * home(k, m) + OPEN * (c[0][1] == k) + OPEN * (c[-1][1] == k), k, m) for s, k, m in got]
    got = sorted(got, reverse=True)
    top = got[0]
    return {"key": key_name(top[1], top[2]), "sure": top[0] - got[1][0] > (0.12 if c else 0.06), "next": key_name(got[1][1], got[1][2])}


FITS, HOME, OPEN = 2.5, 0.4, 0.2  # found on 250 pieces, tried on 230 others: the key is right in 95 of 100, its notes in 97


def _fits(root, kind, k, minor):
    """How many of a chord's three notes belong to the key. The raised seventh that minor songs borrow for their fifth chord counts."""
    scale = {(k + s) % 12 for s in ((0, 2, 3, 5, 7, 8, 10) if minor else (0, 2, 4, 5, 7, 9, 11))}
    if minor and (root - k) % 12 == 7:
        scale.add((k + 11) % 12)
    third, fifth = (3, 6) if kind == "dim" else (3, 7) if kind in ("m", "m7") else (5, 7) if kind == "sus4" else (4, 8) if kind == "aug" else (4, 7)
    return sum((root + s) % 12 in scale for s in (0, third, fifth)) / 3



def facts(pcm, told):
    """What was heard and what the uploader wrote, as one answer. A written number wins; what was heard stays visible beside it."""
    a = analyse(pcm, told.get("bpm"))
    out = {"bpm": told.get("bpm") or a.get("bpm"), "key": told.get("key") or a.get("key"), "steady": bool(a.get("steady")), "first": a.get("first", 0), "start": a.get("start", 0),
           "told": told, **{k: a[k] for k in ("beats", "place", "chords", "clear") if k in a}, "heard": {k: a[k] for k in ("bpm", "key", "next") if k in a}, "sure": bool(a.get("sure"))}
    if told.get("bpm") and a.get("bpm"):
        r = told["bpm"] / a["bpm"]
        if min(abs(r / m - 1) for m in (0.5, 1, 2)) > 0.015:
            out["steady"] = False  # the written tempo does not fit the beats found, so nothing is lined up by them
    return out


def analyse(pcm, told=None):
    """pcm: mono 16-bit samples at RATE, as bytes."""
    import numpy as np
    x = np.frombuffer(pcm[:len(pcm) // 2 * 2], "<i2").astype("f4") / 32768
    if len(x) < RATE * 8 or np.abs(x).max() < 0.003:
        return {}
    x = x / np.abs(x).max()
    out = tempo(np, x) or {}
    notes, got = key(np, x), None
    if "bpm" in out:
        from . import chords
        got = chords.listen(np, x, beats(np, x, out), out["bpm"] if out["steady"] else None, told)
        if got:
            bpm = out["bpm"] * got.pop("times")
            out.update(got, bpm=round(bpm, 1), first=got["beats"][0] % (60 / bpm))
    if notes:
        out.update(best_key(notes, got))
    out.pop("_env", 0)
    out.pop("_pace", 0)
    loud = np.nonzero(np.abs(x) > 0.01)[0]
    out["start"] = round(float(loud[0]) / RATE, 4) if len(loud) else 0
    return out
