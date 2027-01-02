"""The colours of a cover picture, so the window can take its light from the clip."""
import colorsys
import subprocess
import urllib.request

from .ffmpeg_setup import _context
from .osutil import POPEN
from .paths import tool

SIDE, BINS = 40, 18


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0", "Accept": "image/*"})
    with urllib.request.urlopen(req, timeout=8, context=_context() if url.startswith("https:") else None) as r:
        return r.read(6_000_000)


def pixels(data):
    """A small raw picture, read by the FFmpeg that is already here."""
    out = subprocess.run([tool("ffmpeg"), "-v", "error", "-i", "pipe:0", "-frames:v", "1", "-vf", f"scale={SIDE}:{SIDE}:flags=area",
                          "-f", "rawvideo", "-pix_fmt", "rgb24", "pipe:1"], input=data, capture_output=True, timeout=15, **POPEN).stdout
    return [out[i:i + 3] for i in range(0, len(out) - 2, 3)]


def colours(px):
    """Up to three [hue 0-360, saturation 0-1], strongest first. A grey picture has none."""
    bins = [[0.0, 0.0, 0.0, 0.0] for _ in range(BINS)]
    for r, g, b in px:
        h, s, v = colorsys.rgb_to_hsv(r / 255, g / 255, b / 255)
        w = s * s * v if v > 0.12 else 0  # what the eye remembers: vivid and lit
        n = bins[int(h * BINS) % BINS]
        n[0] += w
        n[1] += w * r
        n[2] += w * g
        n[3] += w * b
    top = sorted((n for n in bins if n[0] > len(px) * 0.012), key=lambda n: -n[0])
    out = []
    for w, r, g, b in top:
        h, s, _ = colorsys.rgb_to_hsv(r / w / 255, g / w / 255, b / w / 255)
        if w > top[0][0] * 0.12 and all(min(abs(h * 360 - o[0]), 360 - abs(h * 360 - o[0])) > 25 for o in out):
            out.append([round(h * 360), round(s, 2)])
        if len(out) == 3:
            break
    return out


def lab(px):
    """A colour as the eye sees it (OKLab): how light, and how far to red or green, yellow or blue."""
    r, g, b = (v / 3294.6 if v <= 10 else ((v / 255 + 0.055) / 1.055) ** 2.4 for v in px)
    x, y, z = ((m[0] * r + m[1] * g + m[2] * b) ** (1 / 3) for m in ((0.41222, 0.53633, 0.05145), (0.2119, 0.6807, 0.1074), (0.0883, 0.28172, 0.62998)))
    return 0.21045 * x + 0.79362 * y - 0.00407 * z, 1.978 * x - 2.42859 * y + 0.45059 * z, 0.0259 * x + 0.78277 * y - 0.80868 * z


def paints(px, most=12):
    """The colours the picture is really painted with, [lightness, a, b, part of the picture], largest first. Each is the heart of its group, so
    no two are stirred into a mud that is nowhere in the picture."""
    left = [lab(p) for p in px]
    out = []
    while left and len(out) < most:
        bins = {}
        for q in left:
            bins.setdefault((round(q[0] * 9), round(q[1] * 22), round(q[2] * 22)), []).append(q)
        big = max(bins.values(), key=len)
        c = [sum(v) / len(big) for v in zip(*big)]
        near = [(q[0] - c[0]) ** 2 * 0.35 + (q[1] - c[1]) ** 2 * 2 + (q[2] - c[2]) ** 2 * 2 for q in left]
        n = sum(d < 0.0035 for d in near)
        if n < len(px) * 0.006:
            break
        out.append([round(v, 3) for v in c] + [round(n / len(px), 3)])
        left = [q for q, d in zip(left, near) if d >= 0.0035]
    return sorted(out, key=lambda c: -c[3])


def tint(url):
    """An address, or a picture on this computer: its hues, for the light behind the window, and its paints, for the controls."""
    try:
        px = pixels(fetch(url) if isinstance(url, str) else url.read_bytes())
        return {"colours": colours(px), "paints": paints(px)}
    except Exception:
        return {"colours": [], "paints": []}  # decoration: without it the window simply stays neutral
