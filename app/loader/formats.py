"""What each output format means, and which YouTube streams feed it."""

TIERS = [144, 240, 360, 480, 720, 1080, 1440, 2160, 4320]

# v: how the picture is produced   a: how the sound is produced
#   copy        keep the original stream untouched
#   h264, hevc  keep it if it already is, otherwise encode
FORMATS = {
    "mp4":    dict(kind="video", ext="mp4",  v="h264",   a="aac"),
    "mov":    dict(kind="video", ext="mov",  v="h264",   a="pcm"),
    "prores": dict(kind="video", ext="mov",  v="prores", a="pcm"),
    "mkv":    dict(kind="video", ext="mkv",  v="copy",   a="copy"),
    "webm":   dict(kind="video", ext="webm", v="copy",   a="copy"),
    "wav":    dict(kind="audio", ext="wav",  a="pcm"),
    "mp3":    dict(kind="audio", ext="mp3",  a="mp3"),
    "flac":   dict(kind="audio", ext="flac", a="flac"),
    "aiff":   dict(kind="audio", ext="aiff", a="pcm_be"),
    "alac":   dict(kind="audio", ext="m4a",  a="alac"),
    "m4a":    dict(kind="audio", ext="m4a",  a="aac"),
    "opus":   dict(kind="audio", ext="opus", a="opus"),
    "ogg":    dict(kind="audio", ext="ogg",  a="vorbis"),
    "orig":   dict(kind="audio", ext="",     a="copy"),  # extension follows whatever the site sent
    "srt":    dict(kind="extra", ext="srt"),
    "txt":    dict(kind="extra", ext="txt"),
    "jpg":    dict(kind="extra", ext="jpg"),
}


def tier(f: dict) -> int:
    """The number people know (1080 for 1920x800, 1080 for vertical 1080x1920)."""
    w, h = f.get("width") or 0, f.get("height") or 0
    if not (w and h):
        n = w or h
        if not n:
            return 0
    else:
        n = max(min(w, h), round(max(w, h) * 9 / 16))
    return min(TIERS, key=lambda t: abs(t / n - 1))


def has_v(f):
    return (f.get("vcodec") or "none") != "none"


def has_a(f):
    return (f.get("acodec") or "none") != "none"


def is_hdr(f):
    return (f.get("dynamic_range") or "SDR") != "SDR"


def codec(name):
    """vp09.00.51.08 -> vp9, av01.0.12M.10 -> av1, avc1.640028 -> h264 ..."""
    c = (name or "").lower().split(".")[0]
    for pre, out in (("avc", "h264"), ("h264", "h264"), ("hvc", "hevc"), ("hev", "hevc"), ("h265", "hevc"), ("vp09", "vp9"), ("vp9", "vp9"),
                     ("vp08", "vp8"), ("vp8", "vp8"), ("av01", "av1"), ("av1", "av1"), ("mp4a", "aac"), ("aac", "aac")):
        if c.startswith(pre):
            return out
    return c


def direct(f):
    """Can ffmpeg seek inside this address by itself?"""
    u, p = f.get("url") or "", f.get("protocol") or ""
    return u.startswith("http") and (p in ("http", "https") or (p == "http_dash_segments" and "/videoplayback" in u))


def lossless(f):
    return codec(f.get("acodec")).startswith(("flac", "alac", "pcm", "wav"))


def vmode(spec):
    """How the picture will be made for this job."""
    base, want = FORMATS[spec["format"]].get("v"), spec.get("vcodec") or "auto"
    if base in (None, "prores") or want == "auto" or spec["format"] == "webm":
        return base
    if spec["format"] == "mov" and want not in ("h264", "hevc"):  # QuickTime files cannot hold VP9 or AV1
        return "h264"
    return want


def amode(spec):
    base, want = FORMATS[spec["format"]]["a"], spec.get("acodec") or "auto"
    if FORMATS[spec["format"]]["kind"] == "audio" or spec["format"] == "webm":
        return base
    if want == "auto":
        return "copy" if vmode(spec) == "copy" else base
    return want


def usable(formats):
    return [f for f in formats if not f.get("has_drm") and (has_v(f) or has_a(f) or f.get("url")) and f.get("format_note") != "storyboard"
            and f.get("ext") != "mhtml"]


def pick_audio(formats, webm_only=False):
    c = [(i, f) for i, f in enumerate(formats) if has_a(f) and not has_v(f)]
    if webm_only:
        c = [x for x in c if (x[1].get("acodec") or "").startswith(("opus", "vorbis"))]
    if not c:
        return None
    # original language, no loudness-compressed copies, true lossless, then bitrate
    return max(c, key=lambda x: (
        x[1].get("language_preference") if x[1].get("language_preference") is not None else -1,
        "drc" not in str(x[1].get("format_id")),
        lossless(x[1]),
        x[1].get("abr") or x[1].get("tbr") or 0,
        x[0]))[1]


def pick_video(formats, cap=0, mode="copy", hdr=False, fps=0, webm_only=False):
    c = [(i, f) for i, f in enumerate(formats) if has_v(f)]
    if webm_only:
        c = [x for x in c if codec(x[1].get("vcodec")) in ("vp8", "vp9", "av1")] or c
    if mode in ("vp9", "av1"):  # never encoded to, only taken when the site has it
        c = [x for x in c if codec(x[1].get("vcodec")) == mode] or c
    if not c:
        return None
    if cap:
        c = [x for x in c if tier(x[1]) <= cap] or [min(c, key=lambda x: tier(x[1]))]
    if not hdr:
        c = [x for x in c if not is_hdr(x[1])] or c
    top = max(tier(f) for _, f in c)
    c = [x for x in c if tier(x[1]) == top]
    if fps:
        c = [x for x in c if (x[1].get("fps") or 0) <= fps + 1] or c
    return max(c, key=lambda x: (
        round(x[1].get("fps") or 0),
        is_hdr(x[1]) if hdr else 0,
        codec(x[1].get("vcodec")) == mode,
        codec(x[1].get("vcodec")) != "av1" if mode in ("h264", "hevc", "prores") else 0,  # slowest to decode
        not has_a(x[1]),
        "m3u8" not in (x[1].get("protocol") or ""),
        x[0]))[1]


def pick(formats, spec):
    """The one or two streams to fetch for this job, picture first."""
    formats = usable(formats)
    by_id = lambda i: next((f for f in formats if i and str(f.get("format_id")) == str(i)), None)
    webm = spec["format"] == "webm"
    if FORMATS[spec["format"]]["kind"] == "audio":
        a = by_id(spec.get("aid")) or pick_audio(formats)
        if a:
            return [a]
        both = [f for f in formats if has_a(f)] or formats  # no separate audio: best sound, then smallest picture
        return [max(both, key=lambda f: (f.get("abr") or 0, -(tier(f) or 99999)))] if both else []
    v = by_id(spec.get("vid")) or pick_video(formats, spec.get("quality") or 0, vmode(spec), bool(spec.get("hdr")), spec.get("fps") or 0, webm)
    if not v:
        return formats[-1:]
    a = by_id(spec.get("aid"))
    if has_a(v) and not a:
        return [v]
    a = a or pick_audio(formats, webm) or pick_audio(formats)
    if a:
        return [v, a]
    both = [f for f in formats if has_v(f) and has_a(f)]
    return [v, both[-1]] if both else [v]
