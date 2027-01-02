"""Files that are already on this computer: what is in them, a look at them, and other versions of them.

`look`, `thumb` and `sheet` run inside the app and only start FFmpeg. `make` runs in a worker, like a download.
"""
import hashlib
import math
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import engine as E
from . import formats as F
from . import loop, marks
from . import song as M
from .paths import DATA, TMP, tool

VIDEO = "mp4 mov m4v mkv webm avi mxf mts m2ts ts mpg mpeg wmv flv 3gp ogv vob insv lrv dv m2v gif".split()
AUDIO = "mp3 wav flac aiff aif m4a aac ogg oga opus wma alac caf ac3 amr mka wv ape".split()
IMAGE = "jpg jpeg png webp tif tiff bmp heic heif avif exr dpx tga".split()
EVERY = {"prores", "dnxhd", "mjpeg", "cfhd", "ffv1", "huffyuv", "utvideo", "rawvideo", "v210", "jpeg2000", "hap", "qtrle", "png"}  # no picture leans on another
KNOWN = {f".{x}" for x in VIDEO + AUDIO + IMAGE}
THUMBS = DATA / "thumbs"

# v, a: as in formats.py. The three last kinds are stills.
FORMATS = {
    "mp4":    dict(kind="video", ext="mp4",  v="h264",   a="aac"),
    "hevc":   dict(kind="video", ext="mp4",  v="hevc",   a="aac"),
    "mov":    dict(kind="video", ext="mov",  v="h264",   a="pcm"),
    "prores": dict(kind="video", ext="mov",  v="prores", a="pcm"),
    "proxy":  dict(kind="video", ext="mov",  v="proxy",  a="pcm"),
    "mkv":    dict(kind="video", ext="mkv",  v="copy",   a="copy"),
    "webm":   dict(kind="video", ext="webm", v="vp9",    a="opus"),
    "gif":    dict(kind="still", ext="gif",  v="gif"),
    "jpg":    dict(kind="still", ext="jpg",  v="jpg"),
    "png":    dict(kind="still", ext="png",  v="png"),
    "webp":   dict(kind="still", ext="webp", v="webp"),
    **{k: v for k, v in F.FORMATS.items() if v["kind"] == "audio"},
}
NAME = {"mp4": "H.264", "hevc": "HEVC", "mov": "MOV", "prores": "ProRes", "mkv": "MKV", "webm": "WebM"}
SHAPES = {"16:9": (16, 9), "9:16": (9, 16), "1:1": (1, 1), "4:5": (4, 5)}
NOT_READ = "อ่านไฟล์นี้ไม่ได้ ไฟล์อาจเสีย หรือเป็นแบบที่โปรแกรมยังไม่รู้จัก"
quiet = {"stdin": subprocess.DEVNULL, "capture_output": True, **E.NO_WINDOW}
WAS = re.compile(r" \d{2,3}(\.\d+)? BPM [A-G]#?m?(?= |$)")


def natural(p):
    return [int(x) if x.isdigit() else x.lower() for x in re.split(r"(\d+)", str(p))]


def gather(paths, most=500):
    """Files as given; a folder stands for the media in it."""
    out = []
    for p in map(Path, paths):
        if p.is_dir():
            inside = [Path(r) / f for r, ds, fs in os.walk(p) if not ds.sort() for f in fs if not f.startswith(".") and Path(f).suffix.lower() in KNOWN]
            out += sorted((f for f in inside if TMP not in f.parts), key=natural)
        elif p.is_file():
            out.append(p)
    return list(dict.fromkeys(out))[:most]


def key(path):
    st = os.stat(path)
    return hashlib.sha256(f"{os.path.normcase(os.path.abspath(path))}|{st.st_size}|{st.st_mtime_ns}".encode()).hexdigest()[:16]


# ---------------------------------------------------------------- what is in a file

def turned(v):
    """Phones store upright clips lying down and note the turn."""
    for x in v.get("side_data_list") or []:
        if "rotation" in x:
            return int(round(float(x["rotation"]))) % 180 != 0
    return False


def shown_size(v):
    """Width and height as they appear on screen: turned, and with square pixels."""
    w, h = v.get("width") or 0, v.get("height") or 0
    try:
        n, d = map(int, (v.get("sample_aspect_ratio") or "1:1").split(":"))
        if n > 0 and d > 0 and n != d:
            w = round(w * n / d)
    except ValueError:
        pass
    return (h, w) if turned(v) else (w, h)


def is_hdr(v):
    return v.get("color_transfer") in ("smpte2084", "arib-std-b67")


def has_alpha(v):
    return bool(re.match(r"(yuva|gbrap|rgba|bgra|argb|abgr|ya\d|pal8)", v.get("pix_fmt") or "")) or (v.get("tags") or {}).get("alpha_mode") == "1"


def frame_rate(v):
    r = E.true_rate(v)
    if r:
        return r
    try:
        n, d = map(int, (v.get("avg_frame_rate") or "0/0").split("/"))
        fps = n / d
    except (ValueError, ZeroDivisionError):
        return None
    # phones and screen recorders drift: the nearest steady rate that loses nothing
    n, d = next((r for r in E.RATES if r[0] / r[1] >= fps * 0.97), (60, 1))
    return f"{n}/{d}" if fps > 0 else None


def bits(a):
    """Bits per sample of an uncompressed or lossless sound, 0 for the others. 32 means floating point."""
    c = a.get("codec_name") or ""
    if c.startswith("pcm_f"):
        return 32
    if c.startswith("pcm_") or c in ("flac", "alac", "wavpack", "ape", "tta", "truehd"):
        return int(a.get("bits_per_raw_sample") or 0) or int(a.get("bits_per_sample") or 0) or (16 if (a.get("sample_fmt") or "").startswith("s16") else 24)
    return 0


def is_image(info, v):
    names = info["format"].get("format_name") or ""
    return bool(v) and (names.endswith("_pipe") or names in ("image2", "gif_pipe") or Path(info["format"].get("filename") or "").suffix.lower()[1:] in IMAGE)


def look(path):
    """The same shape as a clip read from the web, so the window treats both alike."""
    path = Path(path)
    title = path.stem
    out = {"type": "video", "local": True, "id": key(path), "url": f"file:{key(path)}", "site": "local", "title": title, "name": path.name, "folder": str(path.parent),
           "channel": "", "bytes": path.stat().st_size}
    try:
        i = E.ffprobe(path)
    except (RuntimeError, ValueError) as e:
        raise E.UserError("unread", NOT_READ) from e
    v, a = E.stream(i, "video"), E.stream(i, "audio")
    if not v and not a:
        raise E.UserError("unread", "ไฟล์นี้ไม่มีภาพหรือเสียง")
    still = is_image(i, v)
    dur = 0 if still else float(i["format"].get("duration") or (v or a).get("duration") or 0)
    tags = {k.lower(): x for k, x in {**((a or {}).get("tags") or {}), **(i["format"].get("tags") or {})}.items()}
    brate = lambda s: int(s.get("bit_rate") or 0)
    asize = brate(a) / 8 * dur if a else 0
    out.update(kind="image" if still else "video" if v else "audio", duration=dur, hasAudio=bool(a), boards=[], posters=[], streams=[], subs=[], autoSubs=[], license="", date="", qualities=[], audio=None,
               chapters=[], thumb=f"/media/{out['id']}/thumb.jpg" if v or cover(i) else "", beat=bool(a) and not v and M.is_beat(title), told=M.said(title) if a else {},
               track=str(tags.get("title") or ""), artist=str(tags.get("artist") or ""), album=str(tags.get("album") or ""), wave=bool(a) and dur > 0)
    if v:
        w, h = shown_size(v)
        rate = frame_rate(v)
        c = v["codec_name"]
        size = max(0, out["bytes"] - asize)
        plain = c == "h264" and v.get("pix_fmt") in ("yuv420p", "yuvj420p")
        out["qualities"] = [{"q": F.tier({"width": w, "height": h}), "w": w, "h": h, "fps": round(E.eval_rate(rate)) if rate else 0, "hdr": is_hdr(v), "h264": plain, "codecs": [c], "codec": c,
                             "size": out["bytes"], "sizeH264": out["bytes"] if plain else 0}]
        out.update(alpha=has_alpha(v), rate=E.eval_rate(rate) if rate else 0, vbr=round(size * 8 / dur) if dur else 0)
    if a:
        out["audio"] = {"codec": a["codec_name"], "lossless": bool(bits(a)), "abr": round(brate(a) / 1000), "size": round(asize), "depth": bits(a), "rate": int(a.get("sample_rate") or 0),
                        "ch": int(a.get("channels") or 0)}
    return out


def cover(info):
    return next((s for s in info.get("streams", []) if (s.get("disposition") or {}).get("attached_pic")), None)


# ---------------------------------------------------------------- a look at it

def sdr(v):
    """HDR pictures look washed out on a normal screen unless their light is brought down first."""
    if not is_hdr(v):
        return []
    tin = "smpte2084" if v["color_transfer"] == "smpte2084" else "arib-std-b67"
    return [f"zscale=tin={tin}:min=bt2020nc:pin=bt2020:rin=tv:t=linear:npl=200", "format=gbrpf32le", "zscale=p=bt709", "tonemap=tonemap=mobius:param=0.3:desat=0",
            "zscale=t=bt709:m=bt709:r=tv", "format=yuv420p"]


def thumb(path, dest, dur=None):
    """One telling picture of the file."""
    dest.parent.mkdir(parents=True, exist_ok=True)
    try:
        i = E.ffprobe(path)
    except (RuntimeError, ValueError):
        return False
    v = E.stream(i, "video") or cover(i)
    if not v:
        return False
    dur = float(i["format"].get("duration") or 0) if dur is None else dur
    at = moment(dur) if E.stream(i, "video") and not is_image(i, v) else 0
    part = dest.with_name(f"{dest.stem}.{os.getpid()}.part.jpg")
    for ss in dict.fromkeys((at, 0)):
        subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-y", *(["-ss", f"{ss:.3f}"] if ss else []), "-i", str(path), "-map", f"0:{v['index']}", "-frames:v", "1",
                        "-vf", ",".join(["scale='min(1280,iw)':-2:flags=bicubic", "setsar=1", *sdr(v)]), "-pix_fmt", "yuvj420p", "-q:v", "3", str(part)], timeout=60, **quiet)
        if part.exists() and part.stat().st_size > 200:
            os.replace(part, dest)
            return True
    return False


def moment(dur):
    """Where a clip usually shows what it is about: past the black at the start."""
    return min(dur * 0.12, 20) if dur > 1 else 0


def sheet(path, dest, dur, ratio, exact=False):
    """Up to sixty frames along the clip on one sheet: for the strip under it, and for looking through it.

    The nearest whole pictures come at once, however long the clip is. `exact` takes the time to find each moment itself.
    """
    n = max(12, min(60, round(dur * 3)))
    h = 270 if ratio >= 1 else 360
    w = max(2, round(h * ratio / 2) * 2)
    size = w * h * 3 // 2

    def one(i):
        try:
            r = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-ss", f"{(i + 0.4) / n * dur:.3f}", *([] if exact else ["-noaccurate_seek"]), "-i", str(path), "-map", "0:v:0",
                                "-frames:v", "1", *([] if exact else ["-fps_mode", "passthrough"]), "-vf", f"scale={w}:{h}:flags=fast_bilinear,setsar=1,format=yuv420p", "-f", "rawvideo", "-"], timeout=40, **quiet)
            return r.stdout if len(r.stdout) == size else None
        except subprocess.TimeoutExpired:
            return None

    shots = []
    if exact and dur <= 40:  # going through a short clip once is far less work than looking for each moment in it
        try:
            r = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-i", str(path), "-map", "0:v:0", "-vf", f"fps={n / dur:.6f}:start_time=0,scale={w}:{h}:flags=fast_bilinear,setsar=1,format=yuv420p",
                                "-frames:v", str(n), "-f", "rawvideo", "-"], timeout=60, **quiet)
            shots = [r.stdout[i:i + size] for i in range(0, len(r.stdout) - size + 1, size)]
        except subprocess.TimeoutExpired:
            pass
        shots = shots + [None] * (n - len(shots)) if len(shots) > n * 0.8 else []
    if not shots:
        with ThreadPoolExecutor(max(2, min(6, (os.cpu_count() or 2) - 1))) as pool:
            shots = list(pool.map(one, range(n)))
    if not any(shots):
        return None
    last = next(filter(None, shots))
    for i, s in enumerate(shots):  # a frame that could not be read shows its neighbour
        last = shots[i] = s or last
    cols = 10
    rows = -(-n // cols)
    dest.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "yuv420p", "-s", f"{w}x{h}", "-i", "pipe:0", "-vf", f"tile={cols}x{rows}", "-frames:v", "1",
                        "-pix_fmt", "yuvj420p", "-q:v", "4", str(dest)], input=b"".join(shots), capture_output=True, timeout=60, **E.NO_WINDOW)
    return {"cols": cols, "rows": rows, "count": n, "fps": n / dur, "w": w, "h": h} if r.returncode == 0 else None


# ---------------------------------------------------------------- another version of it

def even(x):
    return max(2, int(round(x / 2)) * 2)


def canvas(w, h, spec):
    """The size of the new picture. Never larger than the original asks for."""
    q, shape = int(spec.get("quality") or 0), SHAPES.get(spec.get("shape"))
    tier = F.tier({"width": w, "height": h})
    if shape:
        a, b = shape
        short = min(min(w, h), q or 99999)
        return (even(short * a / b), even(short)) if a >= b else (even(short), even(short * b / a))
    if q and q < tier:
        k = q / (tier if max(w, h) * 9 >= min(w, h) * 16 else min(w, h))  # squarer than 16:9: the number is its short side
        return even(w * k), even(h * k)
    return even(w), even(h)


def picture(v, spec, size, at=None, keep_hdr=False):
    """The filters between the old picture and the new one. Empty when nothing changes."""
    w, h = shown_size(v)
    W, H = size
    f = []
    if v.get("field_order") in ("tt", "bb", "tb", "bt"):
        f.append("bwdif=mode=send_frame")
    if not keep_hdr:
        f += sdr(v)
    if spec.get("lut"):
        f.append("lut3d=look.cube")  # copied beside the work, so its path needs no escaping
    shape = SHAPES.get(spec.get("shape"))
    square = (v.get("sample_aspect_ratio") or "1:1") in ("1:1", "0:1", "N/A")
    if shape and abs(w / h - W / H) > 0.01:
        fit = spec.get("fit") or "crop"
        fill = f"scale={W}:{H}:force_original_aspect_ratio=increase:flags=lanczos"
        whole = f"scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos"
        if not square:
            f.append(f"scale={even(w)}:{even(h)}:flags=lanczos,setsar=1")
        if fit == "crop":
            x, y = (min(1, max(0, float(n))) for n in (at or (0.5, 0.5)))
            f.append(f"{fill},crop={W}:{H}:(iw-ow)*{x:.4f}:(ih-oh)*{y:.4f}")
        elif fit == "blur":
            sw, sh = even(W / 6), even(H / 6)
            f.append(f"split[a][b];[a]scale={sw}:{sh}:force_original_aspect_ratio=increase,crop={sw}:{sh},gblur=sigma={max(4, sh // 22)},eq=brightness=-0.06,scale={W}:{H}:flags=bilinear[c];"
                     f"[b]{whole}[d];[c][d]overlay=(W-w)/2:(H-h)/2")
        else:
            f.append(f"{whole},pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black")
        f.append("setsar=1")
    elif (W, H) != (w, h) or not square:
        f.append(f"scale={W}:{H}:flags=lanczos,setsar=1")
    return f


def loudness(srcs, pre, goal, lead=()):
    """Bring a sound to a loudness in LUFS without squeezing it: measure all of it first, then turn it by one amount."""
    r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-nostdin", *pre, "-i", str(srcs), "-map", "0:a:0", "-af", ",".join([*lead, f"loudnorm=I={goal}:TP=-1:LRA=11:print_format=json"]), "-f", "null", "-"],
                       encoding="utf-8", errors="replace", **{**quiet})
    m = re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr or "")
    got = dict(re.findall(r'"(\w+)"\s*:\s*"([^"]+)"', m[0])) if m else {}
    try:
        vals = {k: float(got[k]) for k in ("input_i", "input_tp", "input_lra", "input_thresh", "target_offset")}
    except (KeyError, ValueError):
        return []
    if not all(map(math.isfinite, vals.values())) or vals["input_i"] < -65:  # silence stays silent
        return []
    return [f"loudnorm=I={goal}:TP=-1:LRA=11:measured_I={vals['input_i']}:measured_TP={vals['input_tp']}:measured_LRA={vals['input_lra']}:measured_thresh={vals['input_thresh']}:offset={vals['target_offset']}:linear=true"]


def later(tc, seconds, rate):
    """A timecode moved on, so a trimmed copy still lines up with the camera original."""
    m = re.fullmatch(r"(\d\d):(\d\d):(\d\d)([:;.])(\d\d)", tc or "")
    if not m or not rate:
        return None
    fps = round(E.eval_rate(rate))
    h, mi, s, f = int(m[1]), int(m[2]), int(m[3]), int(m[5])
    drop = 0 if m[4] == ":" else fps // 15
    mins = h * 60 + mi
    n = (mins * 60 + s) * fps + f - drop * (mins - mins // 10) + round(seconds * E.eval_rate(rate))
    if drop:
        ten, one = 600 * fps - 9 * drop, 60 * fps - drop
        d, r = divmod(n, ten)
        n += drop * (9 * d + (max(0, (r - drop) // one) if r >= drop else 0))
    return f"{n // (3600 * fps) % 24:02d}:{n // (60 * fps) % 60:02d}:{n // fps % 60:02d}{m[4]}{n % fps:02d}"


VP9 = ["-c:v", "libvpx-vp9", "-deadline", "good", "-cpu-used", "4", "-row-mt", "1", "-tile-columns", "2", "-b:v", "0"]


def coder(mode, v, spec, size, gpu, kbps=0):
    """How the new picture is written: the best there is, a small one, or one of a given size."""
    v = {**v, "width": size[0], "height": size[1]}
    small = spec.get("size") == "small"
    if mode in ("prores", "proxy"):
        alpha = mode == "prores" and has_alpha(v)
        return ["-c:v", "prores_ks", "-profile:v", "4" if alpha else "3" if mode == "prores" else "0", *(["-qscale:v", "2"] if mode == "prores" else ["-qscale:v", "11"]), "-vendor", "apl0",
                *(["-alpha_bits", "16"] if alpha else []), "-pix_fmt", "yuva444p10le" if alpha else "yuv422p10le"]
    if mode == "vp9":
        return [*VP9, "-crf", "32" if small else "23", *(["-pix_fmt", "yuva420p", "-auto-alt-ref", "0"] if has_alpha(v) else ["-pix_fmt", "yuv420p"])]
    if kbps:
        lim = ["-b:v", f"{kbps}k", "-maxrate", f"{round(kbps * 1.6)}k", "-bufsize", f"{kbps * 2}k"]
        enc = ["-c:v", "libx264", "-preset", "fast", "-profile:v", "high"] if mode == "h264" else ["-c:v", "libx265", "-preset", "fast"]
        return [*enc, *lim, "-pix_fmt", "yuv420p"]
    a = E.video_encoder(mode, v, gpu, int(spec.get("vbit") or 0))
    if small and not spec.get("vbit"):  # still clean to the eye, at a third of the size or less
        softer = {"libx264": ("-crf", "23"), "libx265": ("-crf", "25")}.get(a[1])
        if softer:
            a[a.index(softer[0]) + 1] = softer[1]
            a[a.index("-preset") + 1] = "fast"
        elif "-cq" in a:
            a[a.index("-cq") + 1] = "27"
        elif "-global_quality" in a:
            a[a.index("-global_quality") + 1] = "27"
        elif "-qp_i" in a:
            a[a.index("-qp_i") + 1] = a[a.index("-qp_p") + 1] = "26"
        else:
            rate = max(2, round(size[0] * size[1] / 1e6 * (3 if mode == "h264" else 1.8)))
            for k, x in (("-b:v", rate), ("-maxrate", rate * 2), ("-bufsize", rate * 2)):
                a[a.index(k) + 1] = f"{x}M"
    return a


def split_budget(mb, secs, w, h, fps, sound, mode, spec):
    """Shares a file size between picture and sound, and picks the largest picture that still looks right at it: (kbps, sound kbps, spec)."""
    whole = mb * 8000 * 0.97 / secs
    ak = 0 if not sound else 160 if whole > 3000 else 128 if whole > 1200 else 96 if whole > 500 else 64
    vk = whole - ak
    if vk < 90:
        raise E.UserError("toosmall", f"คลิปนี้ยาวเกินกว่าจะย่อให้เหลือ {mb:g} MB เพิ่มขนาด หรือตัดให้สั้นลง")
    need = 0.045 if mode == "h264" else 0.028  # bits for each pixel, below which it falls apart
    if not spec.get("quality"):
        top = min(F.tier({"width": w, "height": h}), F.tier({"width": w, "height": h}))
        for q in [0, *[t for t in (1440, 1080, 720, 540, 480, 360) if t < top]]:
            W, H = canvas(w, h, {**spec, "quality": q})
            if vk * 1000 / (W * H * min(fps or 30, 60)) >= need:
                break
        spec = {**spec, "quality": q}
    W, H = canvas(w, h, spec)
    vk = min(vk, W * H / 1e6 * (12000 if mode == "h264" else 7000) * max(1, (fps or 30) / 40))  # no use for more
    return int(vk), ak, spec


def same_kind(infos, ext):
    """Clips from one camera can be joined as they are, without touching the picture."""
    if ext not in ("mp4", "mov", "mkv"):
        return False
    mark = lambda i: [[s.get(k) for k in ("codec_name", "profile", "width", "height", "pix_fmt", "r_frame_rate", "sample_rate", "channels", "time_base", "extradata_hash", "sample_aspect_ratio")]
                      for s in i["streams"] if s.get("codec_type") in ("video", "audio")]
    return all(mark(i) == mark(infos[0]) for i in infos) and not any(turned(E.stream(i, "video") or {}) for i in infos)


def probe_full(path):
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-of", "json", "-show_streams", "-show_format", "-show_data_hash", "md5", str(path)], encoding="utf-8", errors="replace", **quiet)
    if r.returncode:
        raise E.UserError("unread", NOT_READ)
    return E.json.loads(r.stdout)


def clip(sec, dur):
    if not sec:
        return None
    s, e = max(0, float(sec[0])), float(sec[1])
    if dur:
        e = min(e, dur)
    return [s, e] if e - s >= 0.05 and not (s < 0.02 and dur and e >= dur - 0.02) else None


def make(req):
    """One file, or several joined into one, in the form that was asked for."""
    spec, cfg, folder, tmp = dict(req["spec"]), req["cfg"], Path(req["folder"]), Path(req["tmp"])
    fmt, warnings = FORMATS[spec["format"]], []
    tmp.mkdir(parents=True, exist_ok=True)
    srcs = [Path(s["path"]) for s in req["srcs"]]
    if not all(s.is_file() for s in srcs):
        raise E.UserError("gone", "ไม่พบไฟล์ต้นฉบับ อาจถูกย้ายหรือลบ ใส่ไฟล์ใหม่แล้วลองอีกครั้ง")
    if spec.get("shots"):
        from . import shots
        return shots.make(srcs[0], spec, folder, srcs[0].stem, tmp, cfg, req["srcs"][0], warnings=warnings), warnings
    if shutil.disk_usage(tmp).free < 300 * 1024 * 1024:
        raise E.UserError("disk", "พื้นที่ดิสก์เหลือไม่ถึง 300 MB ลบไฟล์หรือเปลี่ยนโฟลเดอร์ปลายทาง แล้วกดลองใหม่")
    from . import separate as S
    S.early(S.wanted(spec) if fmt["kind"] == "audio" else [], spec.get("best"))
    S.warm(S.wanted(spec) if fmt["kind"] == "audio" else [], spec.get("best"))
    E.emit(ev="stage", stage="prepare")
    infos = [probe_full(s) for s in srcs]
    if spec.get("lut"):
        shutil.copyfile(spec["lut"], tmp / "look.cube")
    gpu = {"gpu": True, "auto": "auto"}.get(cfg.get("encoder"), False)
    E.emit(ev="stage", stage="convert")
    on, stem, tail, outs = E.pace(), srcs[0].stem, "", []
    if len(srcs) > 1:
        out, ext = join(req["srcs"], infos, spec, fmt, tmp, gpu, on, warnings), fmt["ext"]
        stem += " รวม"
    elif fmt["kind"] == "still":
        out, ext = still(srcs[0], infos[0], req["srcs"][0], spec, fmt, tmp, on), fmt["ext"]
    else:
        outs, ext, extra = single(srcs[0], infos[0], req["srcs"][0], spec, fmt, tmp, gpu, on, warnings)
        out, tail, stem = outs[0][0], extra, spec.get("_stem") or stem
    if spec.get("shape") and fmt["kind"] != "audio":
        tail += " " + spec["shape"].replace(":", "x")
    if spec["format"] == "proxy":
        tail += "_Proxy"  # the name editing programs look for
    sec = clip(req["srcs"][0].get("section"), float(infos[0]["format"].get("duration") or 0)) if len(srcs) == 1 else None
    if sec and spec["format"] not in ("jpg", "png", "webp") and not spec.get("_loop"):
        mark = lambda t: f"{int(t) // 3600:02d}.{int(t) // 60 % 60:02d}.{int(t) % 60:02d}"
        tail += f" [{mark(sec[0])}-{mark(sec[1])}]"
    if (folder / f"{stem}{tail}.{ext}").exists() and spec["format"] in NAME and NAME[spec["format"]].lower() != ext:
        tail += " " + NAME[spec["format"]]  # beside "clip.mov", "clip ProRes.mov" says more than "clip (2).mov"
    E.emit(ev="stage", stage="finish")
    files = []
    for out, word in outs or [(out, None)]:
        p = E.place(out, folder, E.clean_name(stem + (f" ({word})" if word else "") + tail), ext)
        d = E.describe(p)
        if fmt["kind"] == "still" and spec["format"] != "gif":
            d["spec"], d["duration"] = [d["spec"][1]] if len(d["spec"]) > 1 else [], 0
        files.append({"path": str(p), **d, **{k: v for k, v in (spec.get("_know") or {}).items() if v}})
    want = (req["srcs"][0].get("song") or {}) if len(srcs) == 1 and fmt["kind"] == "audio" else {}
    if want.get("on") and want.get("marks"):
        made = marks.beside(files, folder, E.clean_name(stem + tail), want["marks"], *spec["_goes"])
        files += made
        if not made:
            warnings.append("ทำมาร์กเกอร์ไม่ได้ เพราะช่วงนี้ไม่มีจังหวะที่จับได้")
    return files, warnings


def single(src, info, item, spec, fmt, tmp, gpu, on, warnings, exact=0):
    """exact: how many frames the picture has to have, when a shot is cut out."""
    v, a = E.stream(info, "video"), E.stream(info, "audio")
    if fmt["kind"] == "audio" and not a:
        raise E.UserError("noaudio", "ไฟล์นี้ไม่มีเสียง")
    if fmt["kind"] == "video" and (not v or is_image(info, v)):
        raise E.UserError("novideo", "ไฟล์นี้ไม่มีวิดีโอ เลือกแบบเสียงหรือภาพแทน")
    dur = float(info["format"].get("duration") or 0)
    sec, extra, change, pad = clip(item.get("section"), dur), "", [], 0
    if spec.get("mute") and fmt["kind"] == "video":
        a = None
    ext = fmt["ext"]
    if not ext:
        ext = "wav" if spec.get("stem") or a["codec_name"].startswith("pcm") else E.ORIG_EXT.get(a["codec_name"], "mka")

    # the music helper: tempo and key, another key or speed
    want = item.get("song") or {}
    if fmt["kind"] == "audio" and want.get("on"):
        know = want.get("know") or E.hear(src, M.said(src.stem))
        round_ = loop.plan(want, item.get("section"))
        if round_:
            sec = [float(x) for x in item["section"]]
            if spec["format"] == "orig":  # the join is new sound
                spec["format"] = ext = "wav"
        elif spec["format"] == "orig":
            want = {"name": want.get("name", True)}
        steps, sec, pad, speed, bpm, k = E.song_plan(want, know, sec, dur)
        change = E.stretch(steps, speed, int(a.get("sample_rate") or 48000)) + ([f"adelay={pad * 1000 / speed:.3f}:all=1"] if pad else [])
        spec.update(_know={"bpm": bpm, "key": k}, _goes=(sec[0] if sec else 0, speed, pad), _loop=bool(round_))
        if want.get("name", True):
            said = M.said(src.stem)
            if steps or speed != 1 or round_:  # a name we gave ends in what the song was: now it says what it is
                said = {}
                spec["_stem"] = WAS.sub("", src.stem)
            extra = "".join(f" {x}" for x in [f"{bpm:g} BPM" if bpm and said.get("bpm") != bpm else "", k if k and said.get("key") != k else ""] if x)
        if round_:
            extra = f" loop {round_[0]} bars" + extra
    else:
        speed, round_ = 1, None
    pre = ["-ss", f"{sec[0]:.6f}", "-t", f"{sec[1] - sec[0]:.6f}"] if sec else []
    total = (sec[1] - sec[0] if sec else dur) / speed + pad
    goal = spec.get("loud")

    def even_out(file, pre, a):
        """The one turn that brings this sound to the loudness asked for."""
        turn = loudness(file, pre, int(goal), change) if goal and a else []
        if goal and a and not turn:
            warnings.append("ไฟล์นี้เงียบ จึงไม่ได้ปรับความดัง")
        return [*turn, f"aresample={a.get('sample_rate') or 48000}"] if turn else []

    out, mb = tmp / f"out.{ext}", float(spec.get("mb") or 0) if spec.get("size") == "mb" else 0
    if fmt["kind"] == "audio":
        takes = [(None, src, pre, a)]
        from . import separate as S
        if parts := S.wanted(spec):
            made = S.separate(src, a, dur, parts, tmp, lambda p, left: E.emit(ev="progress", pct=round(p, 1), eta=round(left), rate=""), lambda s: E.emit(ev="stage", stage=s), loop.around(sec, dur) if round_ else sec, spec.get("best"), warnings)
            takes, at, sec = [(S.NAMES[k], p, [], E.stream(E.ffprobe(p), "audio")) for k, p in made.items()], sec and sec[0] - (loop.around(sec, dur)[0] if round_ else 0), None
            E.emit(ev="stage", stage="convert")
        else:
            at = sec and sec[0]
        if round_:
            total = round_[0] * 240 / bpm
            cuts = [(w, loop.cut(f, x, at, round_[0], bpm, change, speed, tmp / (w or "") / "loop.wav")) for w, f, _, x in takes]
            takes, sec = [(w, p, [], E.stream(E.ffprobe(p), "audio")) for w, p in cuts], None
            change.clear()
        pic = cover(info)

        def one(_, take, on):
            word, file, pre, a = take
            all_ = change + even_out(file, pre, a)
            aspec = {**spec, "depth": spec.get("depth") or (24 if word or round_ else natural_depth(a, spec, all_))}
            if mb and spec["format"] in ("mp3", "m4a", "opus"):
                aspec["abit"] = max(32, min(320, int(mb * 8000 * 0.97 / max(1, total)) // 8 * 8))
            args, also = ["-map", f"0:{a['index']}"], ["-i", src, "-map_metadata", "1"] if word or round_ else []  # what the file says about itself stands in the original
            if pic and ext in ("mp3", "m4a", "flac"):
                args += ["-map", f"{int(bool(word or round_))}:{pic['index']}", "-c:v", "copy", "-disposition:v:0", "attached_pic"]
            args += sound(F.amode(spec), a, aspec, ext, sec, all_)
            out, tags = tmp / (word or "") / f"out.{ext}", meta(spec, item)
            out.parent.mkdir(exist_ok=True)
            if word:
                name = (item.get("tags") or {}).get("title") or (info["format"].get("tags") or {}).get("title") or src.stem
                tags += ["-metadata", f"title={name} ({word})"]
            run(file, pre, [*also[:2], *args], [*also[2:], *tags], ext, total, None, a, out, on)
            if spec.get("_know"):
                try:
                    E.song_tags(out, *(spec["_know"][k] for k in ("bpm", "key")))
                except Exception as e:
                    sys.stderr.write(f"song tags: {e!r}\n")
            if round_ and ext == "wav":
                loop.sign(out, round_[0], bpm, k)
            return out, word
        return E.beside(one, takes, on), ext, extra
    change += even_out(src, pre, a)

    w, h = shown_size(v)
    rate, name = frame_rate(v), v["codec_name"]
    fps = E.eval_rate(rate) if rate else 30
    mode, ask = fmt["v"], spec.get("vcodec")
    if ask and spec["format"] in ("mp4", "mkv", "mov"):
        mode = ask
    if mb and mode not in ("h264", "hevc"):
        mb = 0
    if mb and info["format"].get("size") and int(info["format"]["size"]) <= mb * 1e6 and not sec and not spec.get("shape") and not spec.get("quality") and name == mode:
        mb = 0  # it already fits
        spec["size"] = ""
    kbps = 0
    if mb:
        kbps, ak, spec = split_budget(mb, total, w, h, fps, a, mode, spec)
        spec["abit"] = ak
    if spec["format"] == "proxy" and not spec.get("quality"):
        spec["quality"] = 720
    size = canvas(w, h, spec)
    keep_hdr = is_hdr(v) and (mode in ("prores", "proxy", "copy", "vp9") or mode == "hevc" and spec.get("hdr", True))
    filters = picture(v, spec, size, item.get("at"), keep_hdr)
    if size == (w, h) and filters == [f"scale={w}:{h}:flags=lanczos,setsar=1"] and not turned(v):
        filters = []
    cap = int(spec.get("fps") or 0)
    slower = cap and rate and fps > cap + 1
    if slower:
        rate = f"{cap}000/1001" if rate.endswith("/1001") else f"{cap}/1"
    small = spec.get("size") == "small"
    touched = bool(filters or slower or spec.get("vbit") or small or mb)
    fits = name == mode and (mode != "h264" or v.get("pix_fmt") in ("yuv420p", "yuvj420p")) or mode == "vp9" and name in ("vp8", "vp9", "av1")
    if mode == "copy" and touched:
        mode = "h264"  # a changed picture has to be made anew
        keep_hdr = False
        filters = picture(v, spec, size, item.get("at"))
    copy = mode == "copy" or fits and not touched and not sec
    maps = ["-map", f"0:{v['index']}"]
    if a:
        every = ext in ("mov", "mkv") and not change
        maps += ["-map", "0:a" if every else f"0:{a['index']}"]
    tail, hw = [], gpu
    if copy:
        pics = ["-c:v", "copy"]
        if ext in ("mp4", "mov") and name == "hevc":
            pics += ["-tag:v", "hvc1"]
        if sec:
            warnings.append("ตัดโดยไม่แปลงภาพ จุดเริ่มอาจเร็วขึ้นเล็กน้อย")
    else:
        color = [] if is_hdr(v) and not keep_hdr else E.color_args(v)
        if is_hdr(v) and not keep_hdr:
            color = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
        pics = None
        if exact:  # the section begins half a frame early: each frame then lies within its own place, and the sound waits for the first
            early = sec and sec[0] > 0
            filters = [f"fps={frame_rate(v) or 25}:start_time=0:round={'down' if early else 'near'}", *filters]
            change += [f"atrim=start={0.5 / fps:.6f}", "asetpts=PTS-STARTPTS"] if early else []
        tail = [*(["-vf", ",".join(filters)] if filters else []), *(["-fps_mode", "cfr", "-r", rate] if rate else []), *(["-frames:v", str(exact)] if exact and not slower else []), *color, *(["-tag:v", "hvc1"] if mode == "hevc" else [])]
    aspec = {**spec, "abit": spec.get("abit") or (160 if small else 0), "depth": spec.get("depth") or (natural_depth(a, spec, change) if a else 24)}
    snd = sound(("copy" if copy and spec["format"] == "mkv" else F_amode(spec, fmt)), a, aspec, ext, sec, change) if a else []
    tags = meta(spec, item)
    tc = (v.get("tags") or {}).get("timecode") or (info["format"].get("tags") or {}).get("timecode") or next((x["tags"]["timecode"] for x in info["streams"] if (x.get("tags") or {}).get("timecode")), None)
    if tc and ext == "mov":
        moved = later(tc, sec[0], frame_rate(v)) if sec else tc
        if moved and not slower:
            tags += ["-timecode", moved]

    def go(hw, k=0):
        c = pics or [*coder(mode, v, spec, size, hw, k), *tail]
        if keep_hdr and mode == "hevc" and "libx265" in c:
            c[c.index("-pix_fmt") + 1] = "yuv420p10le"
        if k:  # two rounds: the first finds where the bits are needed
            logs, x265 = tmp / "pass", "libx265" in c
            two = lambda n: ["-x265-params", f"log-level=error:pass={n}:stats={'stats.log'}"] if x265 else ["-pass", str(n), "-passlogfile", "pass"]
            run(src, pre, ["-map", f"0:{v['index']}", *c, *two(1), "-an"], [], None, total, v, None, None, lambda p, s="": on(p * 0.4, s), cwd=tmp)
            run(src, pre, [*maps, *c, *two(2), *snd], tags, ext, total, v, a, out, lambda p, s="": on(40 + p * 0.6, s), cwd=tmp)
            return logs
        run(src, pre, [*maps, *c, *(["-x265-params", "log-level=error"] if "libx265" in c and "-x265-params" not in c else []), *snd], tags, ext, total, v, a, out, on, cwd=tmp)

    if mb:
        for _ in range(3):
            go(False, kbps)
            got = out.stat().st_size / 1e6
            if got <= mb:
                break
            kbps = int(kbps * mb / got * 0.96)
        return [(out, None)], ext, extra
    if copy and a and "-aac_coder" in snd and total >= E.LONG and not change and not sec and spec["format"] in ("mp4", "hevc"):  # long: the sound goes on every core
        E.convert([str(src)], {"format": "mp4", "vcodec": "copy", "acodec": "aac", **({"abit": aspec["abit"]} if aspec["abit"] else {})}, out, duration=dur, on_pct=on, keep=True,
                  meta=dict(x.split("=", 1) for x in tags[1::2]))
        return [(out, None)], ext, extra
    try:
        go(hw)
    except RuntimeError:
        if copy or not hw or mode not in ("h264", "hevc"):
            raise
        go(False)  # some graphics cards accept the test clip but not the real one
    return [(out, None)], ext, extra


def F_amode(spec, fmt):
    want = spec.get("acodec")
    return want if want and want != "auto" and fmt["ext"] != "webm" else fmt["a"]


def natural_depth(a, spec, change):
    """As deep as the original, unless the sound is worked on."""
    b = bits(a)
    if b == 32 and spec["format"] in ("wav", "mov", "prores", "proxy"):
        return 32
    return 16 if b and b <= 16 and not change and not spec.get("rate") else 24


def sound(mode, a, spec, ext, sec, change):
    args = E.audio_args(mode, a, spec, ext, sec, change)
    if mode == "pcm" and a["codec_name"] == {16: "pcm_s16le", 24: "pcm_s24le", 32: "pcm_f32le"}.get(int(spec.get("depth") or 24)) and not change and not spec.get("rate"):
        return ["-c:a", "copy"]
    return args


def meta(spec, item):
    out = []
    for k, x in (item.get("tags") or {}).items():
        if k in ("title", "artist", "album") and str(x or "").strip():
            out += ["-metadata", f"{k}={str(x).strip()[:300]}"]
    return out


def run(src, pre, args, tags, ext, total, v, a, dest, on, cwd=None):
    """One turn of FFmpeg. What the original says about itself (camera, date, place, tags) goes along."""
    front = E.index_first(ext, total, v, a) if ext else []
    tail = [*(["-id3v2_version", "3"] if ext == "mp3" else []), *(["-write_id3v2", "1"] if ext == "aiff" else [])]
    end = [dest] if dest else ["-f", "null", "-"]
    try:
        E.run_ffmpeg([*pre, "-i", src, *args, "-map_metadata", "0", *tags, *tail, *front, *end], total, on, cwd=cwd)
    except RuntimeError as e:
        if "moov_size" not in str(e):
            raise
        E.run_ffmpeg([*pre, "-i", src, *args, "-map_metadata", "0", *tags, *tail, "-movflags", "+faststart", *end], total, on, cwd=cwd)


def still(src, info, item, spec, fmt, tmp, on):
    """A picture from a clip, a picture in another form, or a short loop."""
    v = E.stream(info, "video") or cover(info)
    if not v:
        raise E.UserError("novideo", "ไฟล์นี้ไม่มีภาพ")
    out, kind, image = tmp / f"out.{fmt['ext']}", spec["format"], is_image(info, v)
    dur = 0 if image else float(info["format"].get("duration") or 0)
    sec = item.get("section")
    w, h = shown_size(v)
    if kind == "gif":
        q = int(spec.get("quality") or 0) or 480
        size = canvas(w, h, {**spec, "quality": q})
        f = picture(v, spec, size, item.get("at"))
        sec = clip(sec, dur)
        pre, total = (["-ss", f"{sec[0]:.3f}", "-t", f"{sec[1] - sec[0]:.3f}"], sec[1] - sec[0]) if sec else ([], dur)
        fps = min(int(spec.get("fps") or 15), 30)
        E.run_ffmpeg([*pre, "-i", src, "-map", f"0:{v['index']}", "-vf", ",".join([f"fps={fps}", *f, "split[x][y];[x]palettegen=stats_mode=diff[p];[y][p]paletteuse=dither=sierra2_4a:diff_mode=rectangle"]),
                      "-loop", "0", out], total, on, cwd=tmp)
        return out
    at = (float(sec[0]) if sec else moment(dur)) if dur else 0
    size = canvas(w, h, spec)
    f = picture(v, spec, size, item.get("at"))
    alpha = has_alpha(v) and kind != "jpg"
    code = {"jpg": ["-c:v", "mjpeg", "-pix_fmt", "yuvj444p", "-q:v", "1", "-qmin", "1"], "png": ["-c:v", "png", "-pix_fmt", "rgba" if alpha else "rgb24"],
            "webp": ["-c:v", "libwebp", "-quality", "92", "-pix_fmt", "yuva420p" if alpha else "yuv420p"]}[kind]
    if kind == "jpg" and has_alpha(v):  # see-through parts turn white, not black
        f = [*f, "format=rgba", "split[i][j];[i]drawbox=c=white:t=fill:replace=1[k];[k][j]overlay=format=auto"]
    for ss in dict.fromkeys((min(at, max(0, dur - 0.05)), max(0, at - 1), 0)):
        E.run_ffmpeg([*(["-ss", f"{ss:.3f}"] if ss else []), "-i", src, "-map", f"0:{v['index']}", *(["-vf", ",".join(f)] if f else []), *code, "-frames:v", "1", "-update", "1", out], 1, on, cwd=tmp)
        if out.exists() and out.stat().st_size:
            return out
    raise RuntimeError("no picture there")


AT_ONCE = 16  # files held open together


def join(items, infos, spec, fmt, tmp, gpu, on, warnings):
    """Several files, one after the other, as one."""
    kind = fmt["kind"]
    if kind == "still":
        raise E.UserError("join", "รวมเป็นไฟล์เดียวได้เฉพาะวิดีโอและเสียง")
    vs, sounds = [E.stream(i, "video") for i in infos], [E.stream(i, "audio") for i in infos]
    if kind == "video" and not all(v and not is_image(i, v) for v, i in zip(vs, infos)):
        raise E.UserError("join", "มีไฟล์ที่ไม่ใช่วิดีโออยู่ด้วย เอาออก หรือเลือกแบบเสียงแทน")
    if kind == "audio" and not all(sounds):
        raise E.UserError("join", "มีไฟล์ที่ไม่มีเสียงอยู่ด้วย เอาออกก่อน")
    ext = fmt["ext"] or "wav"
    out = tmp / f"out.{ext}"
    durs = [float(i["format"].get("duration") or 0) for i in infos]
    secs = [clip(x.get("section"), d) for x, d in zip(items, durs)]
    lens = [s[1] - s[0] if s else d for s, d in zip(secs, durs)]
    total = sum(lens)
    mode = fmt["v"] if kind == "video" else ""
    if spec["format"] in ("mp4", "mkv", "mov") and spec.get("vcodec"):
        mode = spec["vcodec"]
    plain = not any(spec.get(k) for k in ("shape", "quality", "fps", "lut", "loud", "mute", "vbit", "size", "abit", "acodec")) and not any(secs)
    if kind == "video" and plain and (mode == "copy" or mode == vs[0]["codec_name"]) and same_kind(infos, ext):
        q = lambda p: "'" + str(p).replace("'", "'\\''") + "'"
        (tmp / "list.txt").write_text("".join(f"file {q(Path(x['path']).as_posix())}\n" for x in items), "utf-8")
        try:
            E.run_ffmpeg(["-f", "concat", "-safe", "0", "-i", "list.txt", "-map", "0:v:0", "-map", "0:a:0?", "-c", "copy", *(["-tag:v", "hvc1"] if mode == "hevc" and ext != "mkv" else []),
                          *E.index_first(ext, total, vs[0], sounds[0]), out], total, on, cwd=tmp)
            return out
        except RuntimeError as e:
            sys.stderr.write(f"not as they are: {e}\n")
    if mode == "copy":
        mode = "h264"
    first = vs[0]
    if kind == "video":
        w, h = shown_size(first)
        kbps = 0
        rate = frame_rate(first) or "30/1"
        cap = int(spec.get("fps") or 0)
        if cap and E.eval_rate(rate) > cap + 1:
            rate = f"{cap}/1"
        if spec.get("size") == "mb" and spec.get("mb") and mode in ("h264", "hevc"):
            kbps, ak, spec = split_budget(float(spec["mb"]), total, w, h, E.eval_rate(rate), any(sounds), mode, spec)
            spec["abit"] = ak
        if spec["format"] == "proxy" and not spec.get("quality"):
            spec["quality"] = 720
        W, H = canvas(w, h, spec)
    heard = any(sounds) and not spec.get("mute")
    has = heard or kind == "audio"
    bt = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709", *(["-tag:v", "hvc1"] if mode == "hevc" else [])]
    see = {**first, "pix_fmt": "yuv420p", "tags": {}} if first else None

    def put(at, snd, end, on, gpu):
        """The files from at[0] up to at[1], one after the other. Picture and sound are made once, here."""
        args, graph, tied = [], [], ""
        for n, k in enumerate(range(*at)):
            x, v, a, sec, ln = items[k], vs[k], sounds[k], secs[k], lens[k]
            pre = ["-ss", f"{sec[0]:.3f}", "-t", f"{sec[1] - sec[0]:.3f}"] if sec else []
            args += [*pre, "-i", x["path"]]
            if kind == "video":
                f = picture(v, {"shape": "own", **spec} if spec.get("shape") else spec, (W, H), x.get("at"), False)
                vw, vh = shown_size(v)
                if abs(vw / vh - W / H) > 0.01 and not spec.get("shape"):  # another shape among them: shown whole, on black
                    f = [*(y for y in f if not y.startswith("scale=")), f"scale={W}:{H}:force_original_aspect_ratio=decrease:force_divisible_by=2:flags=lanczos,pad={W}:{H}:(ow-iw)/2:(oh-ih)/2:black,setsar=1"]
                graph.append(f"[{n}:{v['index']}]{','.join([*f, f'fps={rate}', 'format=' + ('yuv422p10le' if mode in ('prores', 'proxy') else 'yuv420p'), 'setpts=PTS-STARTPTS'])}[v{n}]")
                tied += f"[v{n}]"
            if has:
                turn = loudness(x["path"], pre, int(spec["loud"])) if spec.get("loud") and a else []
                same = "aresample=48000:async=1:first_pts=0,aformat=sample_fmts=fltp:channel_layouts=stereo"
                graph.append((f"[{n}:{a['index']}]{','.join([*turn, same])},apad,atrim=0:{ln:.4f}" if a else f"anullsrc=r=48000:cl=stereo,atrim=0:{ln:.4f}") + f",asetpts=PTS-STARTPTS[a{n}]")
                tied += f"[a{n}]"
        graph.append(f"{tied}concat=n={at[1] - at[0]}:v={int(kind == 'video')}:a={int(has)}{'[v]' if kind == 'video' else ''}{'[a]' if has else ''}")
        args += ["-filter_complex", ";".join(graph)]
        see_ = ["-map", "[v]", *coder(mode, see, spec, (W, H), gpu, kbps), *bt] if kind == "video" else []
        E.run_ffmpeg([*args, *see_, *(["-map", "[a]", *snd] if has else []), *end], sum(lens[slice(*at)]), on, cwd=tmp)

    pcm = {"codec_name": "joined", "sample_rate": "48000", "sample_fmt": "fltp", "channels": 2}
    amode = F_amode(spec, fmt) if kind == "video" else fmt["a"]
    amode = {"copy": "aac" if ext == "mkv" else "pcm"}.get(amode, amode)
    snd = E.audio_args(amode, pcm, spec, ext, None) if has else []
    end = [*(["-id3v2_version", "3"] if ext == "mp3" else []), *E.index_first(ext, total, first if kind == "video" else None, pcm), out]

    def all_(gpu):
        if len(items) <= AT_ONCE:
            return put((0, len(items)), snd, end, on, gpu)
        # too many to hold open together (and Windows takes no command longer than 32,767 letters): a few at a time, then side by side as they are
        step, parts, gone = AT_ONCE, [], 0.0
        box = "mov" if kind == "audio" or mode in ("h264", "hevc", "prores", "proxy") else "mkv"
        for k in range(0, len(items), step):
            at, name = (k, min(len(items), k + step)), f"part-{k}.{box}"
            share = sum(lens[slice(*at)])
            put(at, ["-c:a", "pcm_f32le"], [tmp / name], lambda p, s="": on((gone + share * p / 100) / total * 96, s), gpu)
            parts.append(name)
            gone += share
        made = [probe_full(tmp / x) for x in parts]
        if kind == "video" and len({E.stream(i, "video").get("extradata_hash") for i in made}) > 1:
            raise RuntimeError("the parts do not fit together")
        (tmp / "parts.txt").write_text("".join(f"file {x}\n" for x in parts), "utf-8")
        E.run_ffmpeg(["-f", "concat", "-i", "parts.txt", *(["-map", "0:v:0", "-c:v", "copy", *(["-tag:v", "hvc1"] if mode == "hevc" and ext != "mkv" else [])] if kind == "video" else []),
                      *(["-map", "0:a:0", *snd] if has else []), *end], total, lambda p, s="": on(96 + p * 0.04, s), cwd=tmp)
        for x in parts:
            (tmp / x).unlink(missing_ok=True)
    try:
        all_(gpu)
    except RuntimeError:
        if not gpu or kind != "video" or mode not in ("h264", "hevc"):
            raise
        all_(False)
    return out
