"""A number of bars cut out so that they go round without a seam, exactly as long as the tempo says.

The last hundredth of a second turns into the sound that led up to the first beat, so the end runs into the start the way the song itself did.
"""
import re
import struct
import subprocess
from pathlib import Path

LEAD, JOIN = 0.5, 0.010  # seconds taken in front, so a change of speed has settled by the first beat; length of the join


def plan(want, section, speed=1.0):
    """(bars, tempo of the file) of the stretch that was chosen, or None."""
    bars = int(want.get("loop") or 0)
    if bars not in (1, 2, 4, 8, 16, 32) or not section:
        return None
    bpm = bars * 240 / (section[1] - section[0])
    if not 20 < bpm < 400:
        return None
    if abs(bpm - round(bpm)) < 0.04:
        bpm = float(round(bpm))
    out = bpm * speed
    return bars, float(round(out)) if abs(out - round(out)) < 0.02 else round(out, 2)


def around(section, dur):
    """What has to be read for it: the stretch with a little on both sides."""
    return [max(0, section[0] - LEAD), min(dur, section[1] + LEAD) if dur else section[1] + LEAD]


_late = {}


def late(change):
    """Rubber Band sets every beat down some thousandths early or late, by how much it stretches and by which FFmpeg holds it. So that one is asked: clicks go in, and it shows where they come out."""
    m = re.match(r"rubberband=pitch=[\d.]+:tempo=([\d.]+)", change[0] if change else "")
    if not m:
        return 0
    import numpy as np
    from . import engine as E
    key = ",".join(change)
    if key not in _late:
        rate = 48000
        speed = float(m[1])
        x, t = np.zeros(rate * 11, "f4"), 0.5 + np.arange(24) * 0.4137
        ring = 0.8 * np.exp(-np.arange(2400) / 200) * np.sin(2 * np.pi * 1400 * np.arange(2400) / rate)
        for i in (t * rate).round().astype(int):
            x[i:i + len(ring)] += ring
        r = subprocess.run([E.tool("ffmpeg"), "-v", "error", "-f", "f32le", "-ar", str(rate), "-ac", "1", "-i", "-", "-af", f"{key},aresample={rate}", "-f", "f32le", "-"],
                           input=x.tobytes(), capture_output=True, timeout=60, **E.NO_WINDOW)
        y = np.frombuffer(r.stdout[:len(r.stdout) // 4 * 4], "<f4").astype("f8")
        off, ref, k = [], np.zeros(5200), 2600
        ref[k:] = np.exp(-np.arange(k) / 100)  # a click starts at once and dies away: its power looks like this
        for c in (t / speed * rate).round().astype(int):
            if c + k + 32 <= len(y):
                power = np.convolve(y[c - k - 32:c + k + 32] ** 2, np.ones(64) / 64, "same")[32:-32]
                off.append((np.argmax(np.correlate(power, ref, "full")) - (2 * k - 1)) / rate)
        _late[key] = float(np.median(off)) if len(off) > 9 and abs(np.median(off)) < 0.053 else 0
    return _late[key]


def near(x, at, src, beat, rate):
    """FFmpeg's own way of stretching moves each piece of sound by what suits it. Where the first beat really went: what is heard around it in the song is looked for around there. In samples, 0 when unsure."""
    import numpy as np

    def rises(y, mid, reach):
        """How much louder it gets, a thousandth at a time."""
        hop, n = rate // 1000, reach + 8
        got = np.zeros((2 * n * hop, y.shape[1]), "f4")
        a = mid - n * hop
        part = y[max(0, a):max(0, mid + n * hop)]
        got[max(0, -a):max(0, -a) + len(part)] = part
        e = np.convolve((got ** 2).sum(1).reshape(-1, hop).sum(1), np.ones(4), "same")
        e = np.log10(e + e.max() * 1e-3 + 1e-9)
        return np.maximum(0, e[3:] - e[:-3])[5:-5][:2 * reach]

    a, b = rises(src, beat, 90), rises(x, at, 130)
    fit = np.array([(a * b[i:i + 180]).sum() / (np.sqrt((a ** 2).sum() * (b[i:i + 180] ** 2).sum()) + 1e-9) for i in range(81)])
    i = int(np.argmax(fit - np.abs(np.arange(81) - 40) * 0.001))
    return (i - 40) * (rate // 1000) if fit[i] > 0.5 else 0


def cut(src, a, start, bars, bpm, change, speed, dest):
    """start: seconds into src where the first beat is. Writes a WAV of exactly that many bars."""
    import numpy as np
    from . import engine as E
    rate, ch = int(a.get("sample_rate") or 48000), int(a.get("channels") or 2)
    n, k = round(bars * 240 / bpm * rate), int(JOIN * rate)
    lead = min(LEAD, start)
    take = (n / rate) * speed + lead + LEAD

    def sound(take, change):
        r = subprocess.run([E.tool("ffmpeg"), "-v", "error", "-nostdin", "-ss", f"{start - lead:.6f}", "-t", f"{take:.6f}", "-i", str(src), "-map", f"0:{a['index']}", "-af", ",".join([*change, f"aresample={rate}"]), "-f", "f32le", "-"],
                           capture_output=True, stdin=subprocess.DEVNULL, timeout=900, **E.NO_WINDOW)
        x = np.frombuffer(r.stdout[:len(r.stdout) // (4 * ch) * 4 * ch], "<f4").reshape(-1, ch)
        if len(x) < rate // 10:
            raise RuntimeError("ffmpeg: no sound for the loop " + r.stderr.decode("utf-8", "replace")[-300:])
        return x
    x = sound(take, change)
    at = round((lead / speed + late(change)) * rate)
    if change and not change[0].startswith("rubberband"):
        at = max(0, at + near(x, at, sound(lead + LEAD, []), round(lead * rate), rate))
    y = np.zeros((n, ch), "f4")
    got = x[at:at + n]
    y[:len(got)] = got
    before = np.zeros((k, ch), "f4")
    head = x[max(0, at - k):at]
    before[k - len(head):] = head
    tail, w = y[-k:].copy(), ((np.arange(k) + 0.5) / k)[:, None]
    same = float((tail * before).sum() / (np.sqrt((tail ** 2).sum() * (before ** 2).sum()) + 1e-12))  # alike sounds add up, strangers do not
    y[-k:] = (tail * (1 - w) + before * w) / np.sqrt(np.maximum((1 - w) ** 2 + w ** 2 + 2 * max(0, same) * w * (1 - w), 0.25))
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    data = y.tobytes()
    with open(dest, "wb") as f:
        f.write(b"RIFF" + struct.pack("<I", 50 + len(data)) + b"WAVEfmt " + struct.pack("<IHHIIHHH", 18, 3, ch, rate, rate * ch * 4, ch * 4, 32, 0)
                + b"fact" + struct.pack("<II", 4, n) + b"data" + struct.pack("<I", len(data)) + data)
    f = dest.stat().st_size - 8
    with open(dest, "r+b") as g:
        g.seek(4)
        g.write(struct.pack("<I", f))
    return dest


def sign(path, bars, bpm, key):
    """Says inside a WAV that it is a loop, of how many beats and in which key: FL Studio, Cubase, Studio One and ACID stretch it to the project by that."""
    from .song import parse_key
    b = bytearray(Path(path).read_bytes())
    if b[:4] != b"RIFF" or b[8:12] != b"WAVE" or len(b) > 2 ** 31:
        return
    at, size, rate, frame, out = 12, 0, 0, 0, bytearray(b[:12])
    while at + 8 <= len(b):
        name, n = bytes(b[at:at + 4]), struct.unpack("<I", b[at + 4:at + 8])[0]
        if name == b"fmt ":
            rate, frame = struct.unpack("<I", b[at + 12:at + 16])[0], struct.unpack("<H", b[at + 20:at + 22])[0]
        if name == b"data":
            size = n
        if name not in (b"smpl", b"acid"):
            out += b[at:at + 8 + n + n % 2]
        at += 8 + n + n % 2
    if not size or not frame:
        return
    k = parse_key(key) if key else None
    last = size // frame - 1
    out += b"smpl" + struct.pack("<I15I", 60, 0, 0, round(1e9 / rate), 60 + (k[0] if k else 0), 0, 0, 0, 1, 0, 0, 0, 0, last, 0, 0)
    out += b"acid" + struct.pack("<IIHHfIHHf", 24, 4 | (2 if k else 0), 60 + (k[0] if k else 0), 0x8000, 0.0, bars * 4, 4, 4, bpm)
    out[4:8] = struct.pack("<I", len(out) - 8)
    Path(path).write_bytes(out)
