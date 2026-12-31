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


def tint(url):
    """An address, or a picture on this computer."""
    try:
        return colours(pixels(fetch(url) if isinstance(url, str) else url.read_bytes()))
    except Exception:
        return []  # decoration: without it the window simply stays neutral
