"""Worker process: one instance handles one probe or one download, then exits.

Runs separately from the window so a crash, a cancel or an engine update never
takes the app down. Reads one JSON request on stdin, writes JSON lines on stdout.
"""
import copy
import io
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
import threading
import time
import traceback
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from . import apple as A
from . import formats as F
from . import login as L
from . import loop, marks, sounds
from . import song as M
from .osutil import full_speed
from .paths import BACKUP_ENGINE, CACHE, DATA, WIN, tool

_out = None
NO_WINDOW = {"creationflags": 0x08000000} if WIN else {}


def emit(**kw):
    try:
        _out.write(json.dumps(kw, ensure_ascii=False) + "\n")
        _out.flush()
    except OSError:  # nobody is listening any more: the program is gone
        leave()


def leave():
    """The end of this worker and of everything it started, FFmpeg too."""
    try:
        if os.name != "nt" and os.getpgrp() == os.getpid():
            os.killpg(0, signal.SIGKILL)
    finally:
        os._exit(1)


class UserError(Exception):
    """Already phrased for the person using the app."""

    def __init__(self, code, msg):
        super().__init__(msg)
        self.code, self.msg = code, msg


# ---------------------------------------------------------------- errors

# what is wrong, and after the line break what to do about it
ERRORS = [
    (r"not a bot|confirm you.re not", "bot", "YouTube ขอให้ยืนยันว่าไม่ใช่บอท\nล็อกอิน YouTube ครั้งเดียว แล้วใช้ต่อได้เลย"),
    (r"confirm your age|age.restricted|inappropriate for some", "age", "คลิปนี้จำกัดอายุ\nล็อกอินครั้งเดียว แล้วคลิปแบบนี้จะไม่ติดอีก"),
    (r"members.only|join this channel|available to this channel's members", "members", "คลิปนี้เฉพาะสมาชิกช่อง\nล็อกอินด้วยบัญชีที่เป็นสมาชิก"),
    (r"private video|video is private", "private", "คลิปนี้ตั้งเป็นส่วนตัว\nถ้าบัญชีของคุณเปิดดูได้ ให้ล็อกอินบัญชีนั้น"),
    (r"could not copy .*cookie|failed to decrypt|unable to get key for cookie|could not find .*cookies|database is locked|cookies? database", "cookies", "อ่านข้อมูลล็อกอินจากเบราว์เซอร์นี้ไม่ได้\nปิดเบราว์เซอร์แล้วลองใหม่ หรือเปลี่ยนเป็น Firefox ในตั้งค่า"),
    (r"available in your country|geo.?restrict|not made this video available", "geo", "เจ้าของคลิปไม่เปิดให้ดูในประเทศนี้"),
    (r"live event will begin|premieres in|is_upcoming|has not started", "upcoming", "คลิปยังไม่เริ่มฉาย\nกลับมาโหลดหลังฉายแล้ว"),
    (r"video unavailable|has been removed|no longer available|account .*terminated|does not exist|http error 4(04|10)|not found", "gone", "ไม่พบคลิปนี้\nอาจถูกลบไปแล้ว ลองเปิดลิงก์ในเบราว์เซอร์เพื่อเช็ก"),
    (r"drm", "drm", "ไฟล์นี้มีการป้องกันลิขสิทธิ์ (DRM) โหลดไม่ได้"),
    (r"no space left|errno 28|not enough space|disk full", "disk", "พื้นที่ดิสก์ไม่พอ\nลบไฟล์หรือเปลี่ยนโฟลเดอร์ปลายทาง แล้วกดลองใหม่"),
    (r"permission denied|errno 13|access is denied|read-only file system|operation not permitted", "perm", "เขียนไฟล์ลงโฟลเดอร์ปลายทางไม่ได้\nเลือกโฟลเดอร์อื่น แล้วกดลองใหม่"),
    (r"login required|log.?in to (view|see|watch|access)|registered users|requires? (a )?(login|authentication)", "login", "เว็บนี้ให้ดูเฉพาะคนที่ล็อกอิน\nล็อกอินครั้งเดียว แล้วใช้ต่อได้เลย"),
    (r"unsupported url|is not a valid url", "url", "ลิงก์นี้ไม่มีวิดีโอที่โหลดได้"),
    (r"http error 429|too many requests|rate.?limit", "rate", "โหลดถี่เกินไป\nเว็บนี้พักการเชื่อมต่อชั่วคราว รอสัก 10-30 นาทีแล้วลองใหม่"),
    (r"http error 403|forbidden", "blocked", "เว็บนี้ปฏิเสธการเชื่อมต่อ\nกด “อัปเดต Engine” ในตั้งค่า แล้วลองใหม่"),
    (r"getaddrinfo|name resolution|timed out|timeout|connection (reset|refused|aborted)|network is unreachable|remote end closed|incompleteread|ssl|tunnel|http error 5\d\d|unable to download (webpage|api page)", "network", "เน็ตหลุดหรือช้าเกินไป\nเช็กอินเทอร์เน็ตแล้วกดลองใหม่ จะโหลดต่อจากเดิม"),
    (r"unable to extract|failed to extract|nsig|signature|player|requested format is not available|no video formats", "engine", "อ่านข้อมูลจากเว็บนี้ไม่ได้\nเว็บอาจเปลี่ยนระบบ กด “อัปเดต Engine” ในตั้งค่า แล้วลองใหม่"),
]


LOCAL_ERRORS = [
    *(x for x in ERRORS if x[1] in ("disk", "perm")),
    (r"invalid data|moov atom not found|could not find codec|error (while )?decoding|no such file|invalid argument", "unread", "อ่านไฟล์นี้ไม่ได้\nไฟล์อาจเสีย หรือเป็นแบบที่โปรแกรมยังไม่รู้จัก"),
    (r"", "local", "แปลงไม่สำเร็จ\nกดลองใหม่ ถ้ายังไม่ได้ให้เปิดบันทึกปัญหาในตั้งค่า"),
]


def explain(e: BaseException, known=ERRORS):
    if isinstance(e, UserError):
        return e.code, e.msg
    text = f"{type(e).__name__}: {e}"
    for rx, code, msg in known:
        if re.search(rx, text, re.I):
            return code, msg
    return "unknown", "โหลดไม่สำเร็จ\nกดลองใหม่ ถ้ายังไม่ได้ให้เปิดบันทึกปัญหาในตั้งค่า"


# ---------------------------------------------------------------- yt-dlp setup

def load_engine():
    try:
        import yt_dlp
    except Exception as e:  # broken update: fall back to the copy shipped with the app
        sys.stderr.write(f"engine import failed ({e}); using backup\n")
        for m in [m for m in sys.modules if m.split(".")[0] == "yt_dlp"]:
            del sys.modules[m]
        sys.path.insert(0, str(BACKUP_ENGINE))
        import yt_dlp
    return yt_dlp


class Log:
    said = []  # what the site was warned about: often the real reason there is nothing to download

    def debug(self, m):
        if not m.startswith("[debug]"):
            sys.stderr.write(m + "\n")

    def info(self, m):
        sys.stderr.write(m + "\n")

    def warning(self, m):
        self.said.append(m)
        sys.stderr.write("WARNING " + m + "\n")

    def error(self, m):
        sys.stderr.write("ERROR " + m + "\n")


def base_opts(cfg):
    o = {
        "logger": Log(), "quiet": True, "noprogress": True, "color": "never",
        "cachedir": str(CACHE), "ffmpeg_location": str(Path(tool("ffmpeg")).parent),
        "retries": 10, "fragment_retries": 10, "extractor_retries": 3, "file_access_retries": 6,
        "socket_timeout": 25, "concurrent_fragment_downloads": max(1, min(16, int(cfg.get("threads") or 8))), "continuedl": True,
        "js_runtimes": {"deno": {"path": tool("deno")}}, "overwrites": False, "updatetime": False,
    }
    if o["concurrent_fragment_downloads"] > 1 and not cfg.get("plain"):
        # YouTube slows down single long connections: fetch many small pieces side by side instead
        o["extractor_args"] = {"youtube": {"formats": ["dashy"]}}
    c = cfg.get("cookies", "none")
    if cfg.get("login"):
        o["cookiefile"] = io.StringIO(L.text(cfg["login"]) or "")
    elif c == "file":
        if cfg.get("cookieFile"):
            o["cookiefile"] = cfg["cookieFile"]
    elif c != "none":
        o["cookiesfrombrowser"] = (c, None, None, None)
    return o


# what is still wrong when the site knows who is asking
STILL = {
    "age": "บัญชีที่ล็อกอินไว้ยังดูคลิปจำกัดอายุไม่ได้\nยืนยันอายุกับเว็บก่อน หรือล็อกอินด้วยบัญชีอื่น",
    "members": "บัญชีที่ล็อกอินไว้ไม่ใช่สมาชิกของช่องนี้\nล็อกอินด้วยบัญชีที่เป็นสมาชิก",
    "bot": "เว็บยังขอให้ยืนยันว่าไม่ใช่บอท\nรอสักพักแล้วลองใหม่ หรือล็อกอินด้วยบัญชีอื่น",
    "private": "บัญชีที่ล็อกอินไว้ไม่มีสิทธิ์ดูคลิปนี้\nล็อกอินด้วยบัญชีอื่น",
}


def signed(work, req):
    """Everything is asked for as anyone would. Only when the site wants to know who it is, and there is a login for it, once more with that."""
    key = L.site(req["url"])
    use = lambda: req.update(cfg={**req["cfg"], "login": key})
    if (req.get("info") or {}).pop("_login", None) and L.text(key):
        use()
    try:
        return work()
    except Exception as e:
        if req["cfg"].get("login") or explain(e)[0] not in L.ASKS or not L.text(key):
            raise
        sys.stderr.write(f"signed in, because: {e}\n")
    Log.said.clear()
    use()
    try:
        return work()
    except Exception as e:
        code = explain(e)[0]
        if code not in L.ASKS:
            raise
        if any("no longer valid" in m for m in Log.said):
            L.forget(key)
            raise UserError(code, "การล็อกอินหมดอายุ\nล็อกอินใหม่อีกครั้ง") from e
        raise UserError(code, STILL.get(code) or "บัญชีที่ล็อกอินไว้ดูคลิปนี้ไม่ได้\nล็อกอินด้วยบัญชีอื่น") from e


# ---------------------------------------------------------------- probe

def best_thumb(info):
    ts = [t for t in info.get("thumbnails") or [] if t.get("url")]
    jpg = [t for t in ts if ".jpg" in t["url"] and (t.get("width") or 0) >= 300]
    if jpg:
        return min(jpg, key=lambda t: abs((t.get("width") or 0) - 640))["url"]
    return info.get("thumbnail") or (ts[-1]["url"] if ts else "")


def posters(info):
    """Large stills for the main picture, best first. The page falls back when one is missing."""
    if info.get("extractor_key") == "Youtube" and info.get("id") and not info.get("_apple"):
        return [f"https://i.ytimg.com/vi/{info['id']}/{n}.jpg" for n in ("maxresdefault", "hq720")]
    ts = [t for t in info.get("thumbnails") or [] if t.get("url") and (t.get("width") or 0) > 640]
    return [t["url"] for t in sorted(ts, key=lambda t: abs(t["width"] - 1280))[:2]]


def boards(info):
    """Preview sheets (a grid of small frames per picture), smallest frames first."""
    out = []
    for f in info.get("formats") or []:
        urls = [x["url"] for x in f.get("fragments") or [] if x.get("url")]
        if f.get("format_note") == "storyboard" and urls and all(f.get(k) for k in ("rows", "columns", "width", "height", "fps")):
            dur = info.get("duration") or 0
            out.append({"w": f["width"], "h": f["height"], "cols": f["columns"], "rows": f["rows"], "fps": f["fps"],
                        "count": max(1, min(round(dur * f["fps"]), len(urls) * f["columns"] * f["rows"])), "urls": urls[:400]})
    return sorted(out, key=lambda b: b["w"])


def summarize(info):
    fs = F.usable(info.get("formats") or [])
    dur = info.get("duration") or 0

    def size(f):
        if not f:
            return 0
        return f.get("filesize") or f.get("filesize_approx") or int((f.get("tbr") or 0) * 125 * dur)

    aud = F.pick_audio(fs)
    tiers = {}
    for f in fs:
        if F.has_v(f) and F.tier(f):
            tiers.setdefault(F.tier(f), []).append(f)
    qs = []
    for t in sorted(tiers, reverse=True):
        best = F.pick_video(tiers[t])
        edit = F.pick_video(tiers[t], mode="h264")
        qs.append({
            "q": t, "w": best.get("width"), "h": best.get("height"), "fps": round(best.get("fps") or 0),
            "hdr": any(F.is_hdr(f) for f in tiers[t]), "h264": F.codec(edit.get("vcodec")) == "h264",
            "codecs": sorted({F.codec(f.get("vcodec")) for f in tiers[t]}),
            "codec": F.codec(best.get("vcodec")),
            "size": size(best) + (0 if F.has_a(best) else size(aud)),
            "sizeH264": size(edit) + (0 if F.has_a(edit) else size(aud)),
        })
    manual = [k for k in (info.get("subtitles") or {}) if k != "live_chat"]
    auto = info.get("automatic_captions") or {}
    orig = [k[:-5] for k in auto if k.endswith("-orig")]
    want = [k for k in dict.fromkeys(["th", "en", *orig]) if k in auto or f"{k}-orig" in auto]
    return {
        "type": "video", "id": info.get("id"), "url": info.get("webpage_url") or info.get("original_url"),
        "site": info.get("extractor_key"), "title": info.get("title") or "ไม่มีชื่อ",
        "channel": info.get("channel") or info.get("uploader") or "", "duration": dur,
        "date": info.get("upload_date") or "", "license": info.get("license") or "",
        "thumb": best_thumb(info), "posters": posters(info), "boards": boards(info), "qualities": qs, "hasAudio": any(F.has_a(f) for f in fs),
        "audio": {"codec": F.codec(aud.get("acodec")), "lossless": F.lossless(aud), "abr": round(aud.get("abr") or aud.get("tbr") or 0),
                  "size": size(aud)} if aud else None,
        "chapters": [{"start": c["start_time"], "end": c["end_time"], "title": c.get("title") or ""}
                     for c in info.get("chapters") or [] if c.get("end_time")],
        "subs": manual, "autoSubs": want,
        "beat": M.is_beat(info.get("title")), "told": M.said(info.get("title"), (info.get("description") or "")[:3000]),
        "track": info.get("track") or "", "artist": info.get("artist") or "", "album": info.get("album") or "",
        "streams": [{"id": str(f["format_id"]), "v": F.has_v(f), "a": F.has_a(f), "q": F.tier(f) if F.has_v(f) else 0,
                     "w": f.get("width"), "h": f.get("height"), "fps": round(f.get("fps") or 0), "hdr": F.is_hdr(f) if F.has_v(f) else False,
                     "vc": F.codec(f.get("vcodec")) if F.has_v(f) else "", "ac": F.codec(f.get("acodec")) if F.has_a(f) else "",
                     "br": round(f.get("tbr") or f.get("abr") or f.get("vbr") or 0), "size": size(f), "lang": f.get("language") or "",
                     "note": f.get("format_note") or ""} for f in reversed(fs)][:80],
    }


def check_live(info):
    s = info.get("live_status")
    if s == "is_live" or (s is None and info.get("is_live")):
        raise UserError("live", "ไลฟ์ยังไม่จบ\nโหลดได้หลังไลฟ์จบแล้ว")
    if s == "is_upcoming":
        raise UserError("upcoming", "คลิปยังไม่เริ่มฉาย\nกลับมาโหลดหลังฉายแล้ว")


def find_song(y, t):
    """The recording an Apple Music song points at, dressed in the song's own names and cover."""
    info, sure = A.match(y, t)
    if not info:
        raise UserError("nomatch", f"หาเพลง {t['name']} ของ {t['artist']} บน YouTube ไม่เจอ\nลองพิมพ์ชื่อเพลงในช่องด้านบนเพื่อค้นหาเอง")
    check_live(info)
    return {**A.dress(info, t), "_apple": {**t, "sure": sure, "found": info.get("title") or "", "by": info.get("channel") or info.get("uploader") or ""}}


def learn(y, info):
    """Many sites hand over plain files without saying what is in them. Read that from the files themselves, one of each size."""
    if info.get("_type") in ("playlist", "multi_video"):
        return info
    fs = info.get("formats")
    if not fs and info.get("url"):
        fs = [{k: info[k] for k in ("url", "ext", "protocol", "http_headers", "width", "height", "fps", "tbr", "filesize", "filesize_approx") if info.get(k)} | {"format_id": info.get("format_id") or "0"}]
    fs = [f for f in fs or [] if f.get("url") and not f.get("has_drm") and f.get("ext") != "mhtml"]
    if not fs or any(F.has_v(f) or F.has_a(f) for f in fs):
        return info
    each = {}
    for f in fs:  # the last one of a size is the best one of it
        each[f.get("height") or f.get("format_id")] = f

    def look(f):
        try:
            i = ffprobe_url(f["url"], headers_for(y, f))
        except Exception as e:
            sys.stderr.write(f"cannot tell what {f.get('format_id')} is: {e}\n")
            return None
        v, a = stream(i, "video"), stream(i, "audio")
        if not v and not a:
            return None
        whole = i.get("format") or {}
        info["duration"] = info.get("duration") or float(whole.get("duration") or 0) or None
        size, rate = int(whole.get("size") or 0), int(whole.get("bit_rate") or 0) / 1000
        f = {**f, "vcodec": v["codec_name"] if v else "none", "acodec": a["codec_name"] if a else "none", "tbr": f.get("tbr") or rate or None}
        if size and F.direct(f):
            f["filesize"] = f.get("filesize") or size
        if v:
            f.update(width=v.get("width"), height=v.get("height"), fps=f.get("fps") or rate_of(v))
        elif a:
            f["abr"] = f.get("abr") or rate or None
        return f

    with ThreadPoolExecutor(4) as pool:
        known = [f for f in pool.map(look, list(each.values())[-8:]) if f]
    if known:
        info["formats"] = known
    return info


def rate_of(v):
    try:
        n, d = map(int, v["avg_frame_rate"].split("/"))
        return round(n / d, 3)
    except (KeyError, ValueError, ZeroDivisionError):
        return None


def opened(y, url, t):
    """One clip, whatever kind of link led to it."""
    if A.is_link(url):
        got = t or (A.read(y, url) or {}).get("song")
        if not got:
            raise UserError("apple", "อ่านลิงก์ Apple Music นี้ไม่ได้\nใช้ลิงก์ของเพลง อัลบั้ม หรือเพลย์ลิสต์")
        return find_song(y, got)
    info = learn(y, y.extract_info(url, download=False))
    if t:
        info = {**A.dress(info, t), "_apple": {**t, "sure": True, "found": info.get("title") or "", "by": info.get("channel") or info.get("uploader") or ""}}
    return info


def apple_list(ytdlp, req):
    """An album or playlist from Apple Music as rows; each finds its recording when its turn comes. None for one song."""
    with ytdlp.YoutubeDL(base_opts(req["cfg"])) as y:
        r = A.read(y, req["url"])
    if not r:
        raise UserError("apple", "อ่านลิงก์ Apple Music นี้ไม่ได้\nใช้ลิงก์ของเพลง อัลบั้ม หรือเพลย์ลิสต์")
    if "song" in r:
        req["apple"] = r["song"]
        return None
    return {"type": "playlist", "title": r["title"], "url": req["url"], "channel": r["artist"], "apple": True, "items": [
        {"id": t["id"], "url": t["url"], "title": t["name"], "channel": t["artist"], "duration": t["secs"], "thumb": A.art(t["art"], 300),
         "beat": M.is_beat(t["name"]), "apple": t} for t in r["tracks"]]}


def probe(ytdlp, req):
    if A.is_link(req["url"]) and not req.get("apple"):
        rows = apple_list(ytdlp, req)
        if rows:
            return rows
    o = base_opts(req["cfg"])
    o.update(noplaylist=not req.get("playlist"), extract_flat="in_playlist", skip_download=True,
             ignore_no_formats_error=True, playlistend=1000)
    with ytdlp.YoutubeDL(o) as y:
        info = opened(y, req["url"], req.get("apple"))
        apple = info.get("_apple")
        info = {**y.sanitize_info(info), "_apple": apple}
        src, look = (None, None) if info.get("_type") in ("playlist", "multi_video") else (wave_source(y, info), look_source(y, info))
    if info.get("_type") in ("playlist", "multi_video"):
        items = []
        for e in info.get("entries") or []:
            if not e or not (e.get("url") or e.get("webpage_url")):
                continue
            if e.get("title") in ("[Private video]", "[Deleted video]"):
                continue
            items.append({"id": e.get("id"), "url": e.get("webpage_url") or e["url"], "title": e.get("title") or e.get("id"),
                          "channel": e.get("channel") or e.get("uploader") or "", "duration": e.get("duration") or 0,
                          "thumb": best_thumb(e), "beat": M.is_beat(e.get("title"))})
        if not items:
            raise UserError("empty", "เพลย์ลิสต์นี้ไม่มีคลิปที่โหลดได้")
        return {"type": "playlist", "title": info.get("title") or "เพลย์ลิสต์", "url": req["url"],
                "channel": info.get("channel") or info.get("uploader") or "", "items": items}
    check_live(info)
    r = summarize(info)
    r["apple"] = apple
    r["_info"] = {k: v for k, v in info.items() if k not in ("heatmap", "comments", "requested_formats", "requested_downloads")}
    if req["cfg"].get("login"):
        r["_info"]["_login"] = True
    if not r["qualities"] and not r["hasAudio"]:
        code, msg = explain(RuntimeError(" ".join(Log.said)))
        raise UserError(*((code, msg) if code != "unknown" else ("engine", ERRORS[-1][2])))
    if src:
        r["_src"] = src
    if look:
        r["_look"] = look
    return r


# ---------------------------------------------------------------- the clip's sound, drawn on the trim bar

WAVE = 2400  # points across the bar


def headers_for(y, f):
    ck = y.cookiejar.get_cookie_header(f["url"])
    return {**(f.get("http_headers") or {}), **({"Cookie": ck} if ck else {})}


def wave_source(y, info):
    """The stream a download of the sound would take, when it is small: it is kept for that. Otherwise the lightest with sound, and None when that too is a real download."""
    dur = info.get("duration") or 0
    fs = [f for f in F.usable(info.get("formats") or []) if F.has_a(f) and F.direct(f)]
    if not fs or not 0 < dur <= 10800:
        return None
    main = max(f.get("language_preference") or -1 for f in fs)
    best = F.pick(info.get("formats") or [], {"format": "wav"})[0]  # what a download of the sound takes
    if F.direct(best) and not F.has_v(best) and sounds.at(info, best):
        return {"url": best["url"], "duration": dur, "headers": headers_for(y, best), "from": best.get("available_at") or 0, "size": best["filesize"], "keep": str(sounds.at(info, best))}
    f = min((f for f in fs if (f.get("language_preference") or -1) == main), key=lambda f: (F.has_v(f), f.get("tbr") or f.get("abr") or 9e9))
    size = f.get("filesize") or f.get("filesize_approx") or (f.get("tbr") or f.get("abr") or 0) * 125 * dur
    return {"url": f["url"], "duration": dur, "headers": headers_for(y, f), "from": f.get("available_at") or 0} if size <= 45e6 else None


def look_source(y, info):
    """The lightest stream whose pictures come as often as in the best one: enough to see where a shot ends. None when that would be a real download."""
    dur = info.get("duration") or 0
    fs = [f for f in F.usable(info.get("formats") or []) if F.has_v(f) and F.direct(f)]
    if not fs or not 1 < dur <= 10800:
        return None
    size = lambda f: f.get("filesize") or f.get("filesize_approx") or (f.get("tbr") or f.get("vbr") or 9e9) * 125 * dur
    fps = max(fs, key=F.tier).get("fps") or 0
    same = [f for f in fs if abs((f.get("fps") or 0) - fps) < 1]
    f = min(same, key=size)
    if size(f) > 60e6:
        f = min(fs, key=size)
    return {"url": f["url"], "duration": dur, "headers": headers_for(y, f), "from": f.get("available_at") or 0, "most": 150e6} if size(f) <= 120e6 else None


def shape(path, dur):
    """The sound as an editor draws it: for each point how far it swings down and up, and how loud it is, 0 to 250. Nothing for silence."""
    import numpy as np
    rate = 22050 if dur <= 900 else 8000
    edges = np.arange(WAVE + 1) * max(WAVE, int(dur * rate)) // WAVE
    p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-ac", "1", "-ar", str(rate), "-f", "s16le", "-"],
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NO_WINDOW)
    rows, got = [], 0
    with p:
        for k in range(0, WAVE, 100):  # a part at a time, so hours of sound need little memory
            at = edges[k:k + 100] - edges[k]
            raw = p.stdout.read(int(edges[k + 100] - edges[k]) * 2)
            got += len(raw) // 2
            a = np.zeros(int(edges[k + 100] - edges[k]), "f4")
            a[:len(raw) // 2] = np.frombuffer(raw[:len(raw) // 2 * 2], "<i2")
            n = np.diff(np.append(at, len(a)))
            rows.append([-np.minimum.reduceat(a, at), np.maximum.reduceat(a, at), np.sqrt(np.add.reduceat(a * a, at) / n)])
        p.kill()  # whatever is left after the length the site gave
    if got < rate * min(dur, 1) * 0.5:
        raise RuntimeError("no sound could be read")
    low, high, loud = (np.concatenate(x) for x in zip(*rows))
    top = float(max(low.max(), high.max()))
    return [np.clip(np.rint(x * 250 / top), 0, 250).astype(int).tolist() for x in (low, high, loud)] if top > 30 else []


def wave(ytdlp, src):
    with tempfile.TemporaryDirectory(prefix="ud-") as d:
        p = Path(d) / "sound"
        fetch(ytdlp, src, p)
        return shape(p, src["duration"])


# ---------------------------------------------------------------- tempo and key

def until(*fs):
    """YouTube hands a stream out only some seconds after it was asked for. Earlier it says 403."""
    time.sleep(max(0, min(60, max(f.get("available_at") or 0 for f in fs) - time.time())))


def fetch(ytdlp, src, dest, on=lambda p: None):
    """A small stream in pieces, a few side by side: sites slow down one long request."""
    from yt_dlp.networking import Request
    step, most, dest = 2_000_000, int(src.get("most") or 45_000_000), Path(dest)
    if src.get("keep") and os.path.exists(src["keep"]):
        return shutil.copyfile(src["keep"], dest)
    until({"available_at": src.get("from")})
    with ytdlp.YoutubeDL({"logger": Log(), "quiet": True, "socket_timeout": 20}) as y, open(dest, "wb") as f:
        def piece(at):
            r = y.urlopen(Request(src["url"], headers={**src["headers"], "Range": f"bytes={at}-{at + step - 1}"}))
            return r.read(most), r
        data, r = piece(0)
        f.write(data)
        m = re.search(r"/(\d+)$", r.headers.get("Content-Range") or "")
        total, at = int(m[1]) if m and r.status == 206 else len(data), len(data)
        on(at / max(1, total) * 100)
        with ThreadPoolExecutor(4) as pool:
            for data, _ in pool.map(piece, range(at, min(total, most), step)) if at == step else ():
                f.write(data)
                at += len(data)
                on(at / max(1, total) * 100)
    if at < min(total, most):
        raise OSError("the sound did not come whole")
    if src.get("keep"):
        sounds.keep(dest, Path(src["keep"]), src["size"])


def look_through(ytdlp, req):
    """Where the shots of a clip begin: a file of this computer, or the light stream of a link."""
    from . import shots
    last = [0]

    def on(p):
        if time.time() - last[0] > 0.2:
            last[0] = time.time()
            emit(ev="progress", pct=round(p, 1))
    if req.get("path"):
        return shots.find(req["path"], req["dest"], on)
    with tempfile.TemporaryDirectory(prefix="ud-") as d:
        p = Path(d) / "picture"
        fetch(ytdlp, req["src"], p, lambda x: on(x * 0.4))
        return shots.find(p, req["dest"], lambda x: on(40 + x * 0.6))


def hear(path, told):
    r = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-i", str(path), "-map", "0:a:0", "-t", str(M.MAX), "-ac", "1", "-ar", str(M.RATE), "-f", "s16le", "-"],
                       capture_output=True, stdin=subprocess.DEVNULL, timeout=90, **NO_WINDOW)
    return M.facts(r.stdout, told)


def song(ytdlp, req):
    with tempfile.TemporaryDirectory(prefix="ud-") as d:
        p = Path(d) / "sound"
        fetch(ytdlp, req["src"], p)
        try:  # the same sound, drawn: there long before tempo and key are
            emit(ev="wave", value=shape(p, req["src"]["duration"]))
        except (OSError, RuntimeError, ValueError):
            pass
        return hear(p, req.get("told") or {})


def song_plan(want, know, section, dur):
    """How this copy differs from the original: (filters, section, silence in front, speed, bpm, key)."""
    steps, speed = max(-12, min(12, int(want.get("shift") or 0))), max(0.5, min(2.0, float(want.get("speed") or 1)))
    if abs(speed - 1) < 0.0005:
        speed = 1.0
    bpm, k, pad = know.get("bpm"), know.get("key"), 0
    round_ = loop.plan(want, section, speed)
    if round_:
        return steps, section, 0, speed, round_[1], M.shift_key(k, steps) if k else None
    if want.get("align") and know.get("steady") and bpm:
        beat, first = 60 / bpm, know.get("first") or 0
        base = max(section[0] if section else 0, know.get("start") or 0) + 0.03
        at = first + (base - first) // beat * beat
        pad = max(0, -at)
        section = [max(0, at), section[1] if section else dur]
    out = round(bpm * speed, 1) if bpm else None
    return steps, section, pad, speed, out, M.shift_key(k, steps) if k else None


_rb = []


def stretch(steps, speed, rate):
    """Another key at the same speed, another speed in the same key, or both."""
    if not steps and speed == 1:
        return []
    if not _rb:
        r = subprocess.run([tool("ffmpeg"), "-hide_banner", "-filters"], capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, **NO_WINDOW)
        _rb.append(" rubberband " in r.stdout)
    p = 2 ** (steps / 12)
    if _rb[0]:
        return [f"rubberband=pitch={p:.8f}:tempo={speed:.8f}:pitchq=quality:channels=together"]
    return [f"aresample={rate}", f"asetrate={round(rate * p)}", f"aresample={rate}", f"atempo={speed / p:.8f}"]  # the FFmpeg for Apple silicon comes without rubberband


def song_tags(path, bpm, k):
    """Tempo and key where DJ and music programs look for them."""
    import mutagen
    from mutagen import id3
    f = mutagen.File(path)
    if f is None:
        return
    whole = str(round(bpm)) if bpm else ""
    if type(f).__name__ == "MP4":
        if bpm:
            f["tmpo"] = [round(bpm)]
        if k:
            f["----:com.apple.iTunes:initialkey"] = [k.encode()]
    elif type(f).__name__ in ("MP3", "WAVE", "AIFF"):
        if f.tags is None:
            f.add_tags()
        for frame, x in ((id3.TBPM, whole), (id3.TKEY, k)):
            if x:
                f.tags.add(frame(encoding=0, text=x))
        return f.save(v2_version=3)
    else:
        if bpm:
            f["BPM"] = whole
        if k:
            f["INITIALKEY"] = k
    f.save()


# ---------------------------------------------------------------- ffmpeg

def ffprobe(path):
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-of", "json", "-show_streams", "-show_format", str(path)],
                       capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, **NO_WINDOW)
    if r.returncode:
        raise RuntimeError("ffprobe: " + r.stderr[-400:])
    return json.loads(r.stdout)


def stream(info, kind):
    for s in info.get("streams", []):
        if s.get("codec_type") == kind and not (s.get("disposition") or {}).get("attached_pic"):
            return s
    return None


STALL = 180  # seconds


def run_ffmpeg(args, total, on_pct, cwd=None):
    cmd = [tool("ffmpeg"), "-hide_banner", "-nostdin", "-y", "-v", "error", "-progress", "pipe:1", "-nostats", *map(str, args)]
    shown = ["(headers)" if i and args[i - 1] == "-headers" else str(x) for i, x in enumerate(args)]  # a login never goes into the log
    sys.stderr.write("ffmpeg " + " ".join(shown) + "\n")
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, stdin=subprocess.DEVNULL,
                         encoding="utf-8", errors="replace", cwd=cwd, **NO_WINDOW)
    full_speed(p)
    tail, last, speed, beat, over = [], 0, "", [time.time()], threading.Event()

    def watch():  # a graphics driver that hangs would otherwise hold its place in the queue for ever
        grown = None
        while not over.wait(min(5, STALL / 4)):
            try:
                x = os.stat(args[-1])
                now = (x.st_size, x.st_mtime)
            except (OSError, ValueError):
                now = None
            if now != grown:  # moving the index to the front of a large file says nothing for minutes, but it writes
                grown, beat[0] = now, time.time()
            if time.time() - beat[0] > STALL:
                tail.append("stopped: nothing happened any more")
                return p.kill()
    threading.Thread(target=watch, daemon=True).start()
    for line in p.stdout:
        beat[0] = time.time()
        k, _, v = line.strip().partition("=")
        if k in ("out_time_us", "out_time_ms"):
            if v.lstrip("-").isdigit() and total and time.time() - last > 0.25:
                last = time.time()
                on_pct(min(99.5, max(0, int(v) / 1e6 / total * 100)), speed)
        elif k == "speed":
            speed = v.strip()
        elif not re.fullmatch(r"[a-z_0-9]+", k):
            tail.append(line.rstrip())
            sys.stderr.write(line)
    bad = p.wait()
    over.set()
    if bad:
        raise RuntimeError("ffmpeg: " + " | ".join(tail[-6:]))


def beside(make, todo, on_pct):
    """Files of sound made at the same time, as each of them uses one core: make(i, x, on) for every x. What they gave, in their order."""
    part = [0] * len(todo)

    def one(i, x):
        def on(p, s=""):
            part[i] = p
            on_pct(sum(part) / len(part), s)
        made = make(i, x, on)
        part[i] = 100
        return made
    with ThreadPoolExecutor(max(1, min(6, (os.cpu_count() or 2) - 1))) as pool:
        return list(pool.map(one, range(len(part)), todo))


def pace():
    """Tells the window how far a conversion is and how long it still takes."""
    start = [0.0, 101.0]

    def on(p, speed=""):
        if p < start[1]:  # a new round
            start[:] = [time.time(), p]
        gone, part = time.time() - start[0], p - start[1]
        emit(ev="progress", pct=round(p, 1), rate=speed, eta=round(gone / part * (100 - p)) if part > 1 and gone > 1 else 0)
    return on


RATES = [(24000, 1001), (24, 1), (25, 1), (30000, 1001), (30, 1), (48, 1), (50, 1), (60000, 1001), (60, 1)]


def true_rate(v):
    """Snap to a broadcast rate so editors see constant frame rate."""
    for key in ("r_frame_rate", "avg_frame_rate"):
        try:
            n, d = map(int, v.get(key, "0/0").split("/"))
            fps = n / d
        except (ValueError, ZeroDivisionError):
            continue
        n, d = min(RATES, key=lambda r: abs(r[0] / r[1] - fps))
        if abs(n / d - fps) < 0.012:
            return f"{n}/{d}"
    return None


_hw = {}
HW = DATA / "gpu.json"


def hw_encoder(codec):
    """First GPU encoder that really works on this machine, or an empty string. Remembered for a day: trying takes a second."""
    if codec not in _hw:
        try:
            known = json.loads(HW.read_text("utf-8"))
            if not 0 <= time.time() - known["at"] < 86400:
                known = {}
        except (OSError, ValueError, KeyError, TypeError):
            known = {}
        if codec in known:
            _hw[codec] = known[codec]
            return _hw[codec]
        _hw[codec] = ""
        for maker in (["videotoolbox"] if sys.platform == "darwin" else ["nvenc", "qsv", "amf"]):
            enc = f"{codec}_{maker}"
            try:
                works = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-f", "lavfi", "-i", "color=s=640x360:d=0.2",
                                        "-pix_fmt", "yuv420p", "-c:v", enc, "-f", "null", "-"], capture_output=True, timeout=30, **NO_WINDOW).returncode == 0
            except subprocess.TimeoutExpired:  # a driver that hangs is as good as none
                works = False
            if works:
                _hw[codec] = enc
                break
        try:
            HW.write_text(json.dumps({"at": time.time(), **known, codec: _hw[codec]}), "utf-8")
        except OSError:
            pass
    return _hw[codec]


def video_encoder(codec, v, gpu, mbps=0):
    w, h = v.get("width") or 1920, v.get("height") or 1080
    if gpu == "auto":  # H.264 up to 1080p is quick on the processor and keeps more; anything heavier saves minutes on the graphics card
        gpu = w * h > 2.2e6 or codec == "hevc"
    enc = hw_encoder(codec) if gpu else ""
    rate = ["-b:v", f"{mbps}M", "-maxrate", f"{mbps * 1.5:g}M", "-bufsize", f"{mbps * 2}M"] if mbps else None
    good = max(10, round(w * h / 1e6 * (7.5 if codec == "h264" else 4.5)))  # 1080p ~16, 4K ~62 Mbps for H.264
    if enc.endswith("videotoolbox"):
        a = ["-c:v", enc, *(rate or ["-b:v", f"{good}M", "-maxrate", f"{good * 2}M", "-bufsize", f"{good * 2}M"])]
    elif enc.endswith("nvenc"):
        a = ["-c:v", enc, "-preset", "p5", "-tune", "hq", "-rc", "vbr", *(rate or ["-cq", "18", "-b:v", "0"])]
    elif enc.endswith("qsv"):
        a = ["-c:v", enc, "-preset", "medium", *(rate or ["-global_quality", "18"])]
    elif enc.endswith("amf"):
        a = ["-c:v", enc, "-quality", "balanced", *(rate or ["-rc", "cqp", "-qp_i", "18", "-qp_p", "18"])]
    elif codec == "h264":
        # as close to the source as medium at 16 (measured), in half the time; the file is about a fifth larger
        a = ["-c:v", "libx264", *(["-preset", "fast" if w * h > 2.2e6 else "medium", *rate] if rate else ["-preset", "veryfast", "-crf", "14"])]
    else:
        a = ["-c:v", "libx265", "-preset", "fast", *(rate or ["-crf", "18"]), "-x265-params", "log-level=error"]
    if codec == "h264":
        return a + ["-pix_fmt", "yuv420p", "-profile:v", "high"]
    ten = "10" in (v.get("pix_fmt") or "")
    if ten and enc.endswith("videotoolbox"):
        a += ["-profile:v", "main10"]  # left to itself, a Mac makes eight bits of it
    return a + ["-pix_fmt", ("yuv420p10le" if enc == "" else "p010le") if ten else "yuv420p"]


EVEN = ["-vf", "scale=trunc(iw/2)*2:trunc(ih/2)*2"]  # encoders need even dimensions


COLOR = {"color_primaries": "-color_primaries", "color_transfer": "-color_trc", "color_space": "-colorspace"}


def color_args(v):
    a = []
    for k, flag in COLOR.items():
        if v.get(k) and v[k] not in ("unknown", "reserved"):
            a += [flag, v[k]]
    if not a and (v.get("height") or 0) >= 720:
        a = ["-color_primaries", "bt709", "-color_trc", "bt709", "-colorspace", "bt709"]
    return a


# "fast" is misnamed: at 128 to 320k it stays closer to the source than the default at every pitch measured, and takes a quarter of the time
AAC = ["-c:a", "aac", "-aac_coder", "fast"]
ORIG_EXT = {"opus": "opus", "aac": "m4a", "alac": "m4a", "mp3": "mp3", "flac": "flac", "vorbis": "ogg"}


def layout(a):
    """Said out loud, because the FFmpeg for Apple silicon cannot always tell it by itself after a filter."""
    name = a.get("channel_layout") or {1: "mono", 2: "stereo"}.get(a.get("channels"), "")
    return [f"aformat=channel_layouts={name}"] if re.fullmatch(r"[\w.()]+", name) else []


def audio_args(mode, a, spec, ext, section, change=()):
    """Arguments for the sound, copying the original whenever the target can hold it."""
    ac, kbps, depth, rate = a["codec_name"], int(spec.get("abit") or 0), int(spec.get("depth") or 24), int(spec.get("rate") or 0)
    if change:  # a changed sound has to be made anew
        mode = {"copy": {"aac": "aac", "mp3": "mp3", "opus": "opus", "vorbis": "vorbis", "flac": "flac", "alac": "alac"}.get(ac, "flac")}.get(mode, mode)
        out = audio_args(mode, {**a, "codec_name": "changed", "sample_fmt": "flt"}, spec, ext, section)
        if out[0] == "-af":
            return ["-af", ",".join([*change, out[1], *layout(a)]), *out[2:]]
        return ["-af", ",".join([*change, *layout(a)]), *out]
    if mode == "copy":
        fits = {"webm": ("opus", "vorbis"), "mov": ("aac", "mp3", "alac"), "mp4": ("aac", "mp3", "opus", "flac", "alac", "ac3", "eac3")}
        if ext not in fits or ac in fits[ext]:
            return ["-c:a", "copy"]
        mode = {"webm": "opus", "mov": "pcm", "mp4": "aac"}[ext]
    if mode == "aac":
        return ["-c:a", "copy"] if ac == "aac" and not kbps else [*AAC, "-b:a", f"{kbps or 320}k"]
    if mode == "opus":
        return ["-c:a", "copy"] if ac == "opus" and not kbps else ["-c:a", "libopus", "-b:a", f"{kbps or 192}k", "-ar", "48000"]
    if mode == "vorbis":
        return ["-c:a", "copy"] if ac == "vorbis" else ["-c:a", "libvorbis", "-q:a", "8"]
    if mode == "mp3":
        return ["-c:a", "copy"] if ac == "mp3" and not section and not kbps else ["-c:a", "libmp3lame", "-b:a", f"{kbps or 320}k"]
    # uncompressed and lossless
    af = []
    if rate and rate != int(a.get("sample_rate") or 0):
        af += [f"osr={rate}", "filter_size=64", "cutoff=0.97"]
    if depth == 16 and a.get("sample_fmt") not in ("s16", "s16p"):
        af += ["osf=s16", "dither_method=triangular"]
    out = ["-af", ",".join(["aresample=" + ":".join(af), *layout(a)])] if af else []
    if mode == "flac":
        return [*out, "-c:a", "flac", "-compression_level", "8", *(["-sample_fmt", "s16"] if depth == 16 else ["-sample_fmt", "s32", "-bits_per_raw_sample", "24"])]
    if mode == "alac":
        return [*out, "-c:a", "alac", "-sample_fmt", "s16p" if depth == 16 else "s32p"]
    be = mode == "pcm_be"
    return [*out, "-c:a", {16: "pcm_s16", 24: "pcm_s24", 32: "pcm_s32" if be else "pcm_f32"}[depth] + ("be" if be else "le")]


FRAME, RUNUP, PART, LONG = 1024, 16, 60, 180  # samples in an AAC frame; frames of run-up before each part; seconds in a part; what is worth it


def adts(data):
    """The frames of a raw AAC file."""
    out, i = [], 0
    while i + 7 <= len(data):
        n = (data[i + 3] & 3) << 11 | data[i + 4] << 3 | data[i + 5] >> 5
        if data[i] != 0xff or n < 7:
            raise RuntimeError("aac: lost the frames")
        out.append(data[i:i + n])
        i += n
    return out


def aac_side_by_side(src, a, dest, kbps, filters, pre, total, on_pct):
    """A long sound as AAC on every core at once. FFmpeg uses one, and an hour takes it over a minute.

    Each part starts a few frames early so the encoder has settled where the parts meet; those frames are then dropped,
    and what is left is the same run of frames one encoder would have made.
    """
    rate, ch = int(a["sample_rate"]), int(a["channels"])
    size, per = 4 * ch, -(-PART * rate // FRAME) * FRAME
    run_up, workers = RUNUP * FRAME * size, max(2, os.cpu_count() or 2)
    raw = ["-f", "f32le", "-ar", str(rate), "-ac", str(ch)]
    room = threading.Semaphore(workers + 1)  # parts held in memory

    def encode(data, first, last):
        try:
            r = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", *raw, "-i", "pipe:0", *AAC, "-b:a", f"{kbps}k", "-threads", "1", "-f", "adts", "pipe:1"],
                               input=data, capture_output=True, **NO_WINDOW)
            if r.returncode:
                raise RuntimeError("ffmpeg: " + r.stderr.decode("utf-8", "replace")[-300:])
            f = adts(r.stdout)[0 if first else RUNUP:]
            return b"".join(f if last else f[:per // FRAME])
        finally:
            room.release()

    p = subprocess.Popen([tool("ffmpeg"), "-v", "error", "-nostdin", *pre, "-i", str(src), "-map", f"0:{a['index']}",
                          "-af", ",".join([*filters, "aresample=async=1:first_pts=0"]), *raw, "pipe:1"],
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NO_WINDOW)
    parts, held, n = [], b"", 0
    try:
        with ThreadPoolExecutor(workers) as pool:
            while True:
                room.acquire()
                want = per * size if n else (per + 2 * FRAME) * size  # two frames more than the part itself: the encoder looks ahead
                new = p.stdout.read(want)
                data, last = held + new, len(new) < want
                parts.append(pool.submit(encode, data, not n, last))
                held = data[-(run_up + 2 * FRAME * size):]
                n += 1
                on_pct(min(99, n * PART / total * 100) if total else 0)
                if last:
                    break
            with open(dest, "wb") as f:
                for x in parts:
                    f.write(x.result())
    finally:
        p.stdout.close()
        bad = p.wait()
    if bad:
        raise RuntimeError("ffmpeg: the sound could not be read")
    return FRAME / rate


def index_first(ext, total, v, a):
    """Put the index at the front, so the file plays at once from a web page. For a long clip room is set aside for it:
    moving it there afterwards means writing the whole file twice."""
    if ext not in ("mp4", "mov", "m4a"):
        return []
    if total < 180 or not v:
        return ["-movflags", "+faststart"]
    fps = min(240, eval_rate(true_rate(v) or "60/1"))
    return ["-moov_size", str(int(total * (fps * 60 + int((a or {}).get("sample_rate") or 48000) / 1024 * 50)) + 400_000)]


def convert(srcs, spec, dest, *, section=None, meta=None, cover=None, chapters=None, gpu=False, duration=0, on_pct, headers=None, warn=None, song=None, keep=False):
    """srcs: one or two inputs (picture, sound) as local files, or stream URLs with headers. keep: what the first says about itself goes along."""
    fmt, warn = F.FORMATS[spec["format"]], warn if warn is not None else []
    ext = Path(dest).suffix[1:]
    infos = [ffprobe(s) for s in srcs] if not headers else [ffprobe_url(s, h) for s, h in zip(srcs, headers)]
    vi = next((i for i, x in enumerate(infos) if stream(x, "video")), None)
    ai = next((i for i in reversed(range(len(infos))) if stream(infos[i], "audio")), None)
    v = stream(infos[vi], "video") if vi is not None else None
    a = stream(infos[ai], "audio") if ai is not None else None
    total = duration or float(infos[0]["format"].get("duration") or 0)
    pre = []
    if section:
        s, e = section
        pre = ["-ss", f"{s:.3f}", "-t", f"{e - s:.3f}"]
        total = e - s
    args, maps = [], []  # what goes in; what of it is taken
    for i, s in enumerate(srcs):
        if headers:
            args += ["-reconnect", "1", "-reconnect_streamed", "1", "-reconnect_delay_max", "10", "-rw_timeout", "25000000",
                     "-headers", "".join(f"{k}: {x}\r\n" for k, x in headers[i].items())]
        args += [*pre, "-i", s]
    n = len(srcs)
    want_cover = cover and ext in ("mp3", "m4a", "flac") and a
    if want_cover:
        args += ["-i", cover]
    chap = None
    if chapters and not section and ext in ("mp4", "mov", "mkv", "m4a", "mp3"):
        chap = Path(dest).with_name("chapters.txt")
        esc = lambda t: re.sub(r"([=;#\\\n])", r"\\\1", t)
        chap.write_text(";FFMETADATA1\n" + "".join(
            f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={int(c['start'] * 1000)}\nEND={int(c['end'] * 1000)}\ntitle={esc(c['title'])}\n"
            for c in chapters), "utf-8")
        args += ["-f", "ffmetadata", "-i", chap]

    codec, encoding = [], False
    if fmt["kind"] == "video":
        if not v:
            raise UserError("novideo", "ลิงก์นี้มีแต่เสียง เลือกฟอร์แมตเสียงแทน")
        maps += ["-map", f"{vi}:{v['index']}"]
        if a:
            maps += ["-map", f"{ai}:{a['index']}"]
        mode, name = F.vmode(spec), v["codec_name"]
        if ext == "webm" and name not in ("vp8", "vp9", "av1"):
            raise UserError("webm", "คลิปนี้ไม่มีต้นฉบับแบบ WebM เลือก MKV หรือ MP4 แทน")
        rate, cap = true_rate(v), int(spec.get("fps") or 0)
        too_fast = cap and rate and eval_rate(rate) > cap + 1
        if too_fast:
            rate = f"{cap}000/1001" if rate.endswith("/1001") else f"{cap}/1"
        cfr = ["-fps_mode", "cfr", "-r", rate] if rate else []
        mbps = int(spec.get("vbit") or 0)
        if mode == "prores":
            encoding = True  # a fixed quality: closer to the source than aiming at a bitrate, and over three times as fast
            codec += ["-c:v", "prores_ks", "-profile:v", "3", "-qscale:v", "2", "-vendor", "apl0", "-pix_fmt", "yuv422p10le", *EVEN, *cfr, *color_args(v)]
        elif mode in ("h264", "hevc") and (name != mode or section or mbps or too_fast
                                           or (mode == "h264" and v.get("pix_fmt") not in ("yuv420p", "yuvj420p", None))):
            encoding = True
            codec += [*video_encoder(mode, v, gpu, mbps), *EVEN, *cfr, *color_args(v)]
        else:
            codec += ["-c:v", "copy"]
            if mode in ("vp9", "av1") and name != mode:
                warn.append(f"ความชัดนี้ไม่มี {NAMES[mode]} ใช้ต้นฉบับ {NAMES.get(name, name)} แทน")
            if too_fast:
                warn.append("เก็บต้นฉบับโดยไม่แปลง จึงคงเฟรมเรตเดิม")
        if (mode == "hevc" or name == "hevc" and not encoding) and ext in ("mp4", "mov"):
            codec += ["-tag:v", "hvc1"]  # without this QuickTime and Final Cut show no picture
    else:
        if not a:
            raise UserError("noaudio", "ลิงก์นี้ไม่มีเสียง")
        maps += ["-map", f"{ai}:{a['index']}"]

    if a:
        change = []
        if song:
            steps, speed, pad = song
            change = stretch(steps, speed, int(a.get("sample_rate") or 48000)) + ([f"adelay={pad * 1000 / speed:.3f}:all=1"] if pad else [])
            total = total / speed + pad
        sound = audio_args(F.amode(spec), a, spec, ext, section, change)
        if "-aac_coder" in sound and total >= LONG and not encoding and not headers and int(a.get("channels") or 9) <= 2 and int(a.get("sample_rate") or 0) in (32000, 44100, 48000):
            made, whole = Path(dest).with_name("sound.aac"), on_pct  # the picture is only copied, so all the time would go here
            late = aac_side_by_side(srcs[ai], a, made, int(spec.get("abit") or 320), [sound[1]] if sound[0] == "-af" else [], pre, total, lambda p: whole(p * 0.95))
            on_pct = lambda p, s="": whole(95 + p * 0.05, s)
            args += ["-itsoffset", f"-{late:.9f}", "-i", made]
            maps[-1] = f"{n + bool(want_cover) + bool(chap)}:a:0"
            sound = ["-c:a", "copy"]
        codec += sound
    if want_cover:
        maps += ["-map", f"{n}:v:0"]
        codec += ["-c:v", "mjpeg", "-q:v", "2", "-disposition:v:0", "attached_pic",
                  "-metadata:s:v", "title=Album cover", "-metadata:s:v", "comment=Cover (front)"]
    args += [*maps, "-map_metadata", "0" if keep else "-1", "-map_chapters", str(n + (1 if want_cover else 0)) if chap else "0" if keep else "-1", *codec]
    for k, x in (meta or {}).items():
        if x:
            args += ["-metadata", f"{k}={x}"]
    front = [] if spec["format"] == "prores" else index_first(ext, total, v, a)  # ProRes goes to an editor, not a web page
    if ext == "mp3":
        args += ["-id3v2_version", "3"]
    if ext == "aiff":
        args += ["-write_id3v2", "1"]
    try:
        try:
            run_ffmpeg([*args, *front, dest], total, on_pct)
        except RuntimeError as e:
            if "moov_size" not in str(e):
                raise
            run_ffmpeg([*args, "-movflags", "+faststart", dest], total, on_pct)
    except RuntimeError:
        if gpu and encoding:  # some GPUs accept the test clip but not the real one
            return convert(srcs, spec, dest, section=section, meta=meta, cover=cover, chapters=chapters, gpu=False,
                           duration=duration, on_pct=on_pct, headers=headers, warn=warn, song=song, keep=keep)
        raise


def eval_rate(r):
    n, d = map(int, r.split("/"))
    return n / d


def ffprobe_url(url, headers):
    r = subprocess.run([tool("ffprobe"), "-v", "error", "-rw_timeout", "25000000", "-headers",
                        "".join(f"{k}: {x}\r\n" for k, x in headers.items()), "-of", "json", "-show_streams", "-show_format", url],
                       capture_output=True, encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=60, **NO_WINDOW)
    if r.returncode:
        raise RuntimeError("ffprobe: " + r.stderr[-300:])
    return json.loads(r.stdout)


NAMES = {"h264": "H.264", "hevc": "HEVC", "vp9": "VP9", "vp8": "VP8", "av1": "AV1", "prores": "ProRes 422 HQ",
         "aac": "AAC", "opus": "Opus", "mp3": "MP3", "flac": "FLAC", "vorbis": "Vorbis",
         "alac": "ALAC", "pcm_s16le": "PCM 16-bit", "pcm_s16be": "PCM 16-bit", "pcm_s24le": "PCM 24-bit", "pcm_s24be": "PCM 24-bit",
         "pcm_f32le": "PCM 32-bit float", "pcm_s32be": "PCM 32-bit"}


def describe(path):
    """Read the finished file back, so the app reports what was really made."""
    i = ffprobe(path)
    v, a = stream(i, "video"), stream(i, "audio")
    d = {"size": os.path.getsize(path), "duration": float(i["format"].get("duration") or 0), "spec": []}
    if v:
        try:
            n, m = map(int, v["avg_frame_rate"].split("/"))
            fps = f"{n / m:.2f}".rstrip("0").rstrip(".")
        except (ValueError, ZeroDivisionError, KeyError):
            fps = ""
        d["spec"] += [NAMES.get(v["codec_name"], v["codec_name"]), f"{v['width']}×{v['height']}"] + ([f"{fps} fps"] if fps else [])
    if a:
        s = NAMES.get(a["codec_name"], a["codec_name"])
        if a["codec_name"] in ("flac", "alac"):
            s += f" {a.get('bits_per_raw_sample') or 24}-bit"
        br = int(a.get("bit_rate") or 0)
        if br and a["codec_name"] in ("aac", "mp3", "opus"):
            s += f" {round(br / 1000)}k"
        d["spec"].append(s)
        if not v:
            d["spec"].append(f"{int(a['sample_rate']) / 1000:g} kHz")
    return d


# ---------------------------------------------------------------- names

BAD = re.compile(r'[\x00-\x1f\x7f<>:"/\\|?*\u200b-\u200f\u202a-\u202e\ufeff]')
RESERVED = re.compile(r"^(con|prn|aux|nul|com\d|lpt\d)(\..*)?$", re.I)


def clean_name(s, limit=170):
    """Safe on Windows, macOS and network drives, keeping Thai intact."""
    swaps = {"/": "-", "\\": "-", ":": " -", "|": "-", '"': "'"}
    s = "".join(swaps.get(c, c) for c in s)
    s = re.sub(r"\s+", " ", BAD.sub("", s)).strip(" .")
    while len(s.encode("utf-8")) > limit:
        s = s[:-1]
    # do not end on a stranded Thai vowel/tone cut from its consonant, or a space
    s = s.strip(" .")
    return f"_{s}" if RESERVED.match(s) else s or "clip"


def file_stem(tpl, info, index=None):
    title, ch = info.get("title") or "clip", info.get("channel") or info.get("uploader") or ""
    d = info.get("upload_date") or ""
    d = f"{d[:4]}-{d[4:6]}-{d[6:]}" if len(d) == 8 else ""
    s = {"channel-title": f"{ch} - {title}" if ch else title,
         "date-title": f"{d} {title}" if d else title}.get(tpl, title)
    return clean_name((f"{index:02d} - " if index else "") + s)


def place(src, folder, stem, ext):
    """Move into the output folder without ever overwriting an existing file."""
    folder.mkdir(parents=True, exist_ok=True)
    n = 1
    while True:
        dest = folder / (f"{stem}.{ext}" if n == 1 else f"{stem} ({n}).{ext}")
        try:
            os.close(os.open(dest, os.O_CREAT | os.O_EXCL))  # reserve the name against parallel jobs
            break
        except FileExistsError:
            n += 1
    try:
        os.replace(src, dest)
    except OSError:
        try:
            shutil.move(str(src), str(dest))
        except BaseException:
            dest.unlink(missing_ok=True)
            raise
    return dest


# ---------------------------------------------------------------- subtitles and cover

def ts(sec):
    ms = max(0, round(sec * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


def cues_json3(text):
    cues = []
    for ev in json.loads(text).get("events", []):
        t = "".join(s.get("utf8", "") for s in ev.get("segs") or []).strip("\n ")
        if t and "tStartMs" in ev:
            s = ev["tStartMs"] / 1000
            cues.append([s, s + ev.get("dDurationMs", 2000) / 1000, t])
    for a, b in zip(cues, cues[1:]):  # automatic captions overlap; editors want one line at a time
        a[1] = min(a[1], b[0]) if b[0] > a[0] else a[1]
    return cues


def cues_srt(text):
    cues = []
    t = r"(?:(\d+):)?(\d+):(\d+)[,.](\d{1,3})"
    sec = lambda h, m, s, f: int(h or 0) * 3600 + int(m) * 60 + int(s) + int(f.ljust(3, "0")) / 1000
    for block in re.split(r"\n\s*\n", text.replace("\r\n", "\n")):
        m = re.search(t + r"\s*-->\s*" + t + r"[^\n]*\n(.+)", block, re.S)
        if m:
            g = m.groups()
            body = re.sub(r"<[^>]+>", "", g[8]).strip()
            if body:
                cues.append([sec(*g[:4]), sec(*g[4:8]), body])
    return cues


def get_subs(ydl, info, langs, section):
    """[(lang, cues)] — manual captions first, automatic ones as a fallback."""
    out = []
    man, auto = info.get("subtitles") or {}, info.get("automatic_captions") or {}
    for lang in langs:
        hit = next((d[k] for d, k in [(man, lang), *[(man, k) for k in man if k.split("-")[0] == lang.split("-")[0]],
                                      (auto, f"{lang}-orig"), (auto, lang)] if d.get(k)), None)
        if not hit:
            continue
        for ext in ("json3", "srt", "vtt"):
            f = next((x for x in hit if x.get("ext") == ext), None)
            if not f:
                continue
            try:
                text = f.get("data") or ydl.urlopen(f["url"]).read().decode("utf-8", "replace")
                cues = cues_json3(text) if ext == "json3" else cues_srt(text)
            except Exception as e:
                sys.stderr.write(f"subtitle {lang}/{ext}: {e}\n")
                continue
            if section:
                s, e = section
                cues = [[max(0, a - s), min(e, b) - s, t] for a, b, t in cues if b > s and a < e]
            if cues:
                out.append((lang, cues))
                break
    return out


def get_cover(ydl, info, tmp, square):
    urls = [t["url"] for t in reversed(info.get("thumbnails") or []) if t.get("url")][:8]
    if info.get("thumbnail"):
        urls.append(info["thumbnail"])
    for u in dict.fromkeys(urls):
        try:
            raw = tmp / "cover.raw"
            raw.write_bytes(ydl.urlopen(u).read())
            out = tmp / ("cover-sq.jpg" if square else "cover.jpg")
            vf = "crop='min(iw,ih)':'min(iw,ih)'" if square else "null"
            r = subprocess.run([tool("ffmpeg"), "-v", "error", "-nostdin", "-y", "-i", str(raw), "-vf", vf, "-frames:v", "1",
                                "-pix_fmt", "yuvj420p", "-q:v", "1", str(out)], capture_output=True, **NO_WINDOW)
            if r.returncode == 0 and out.stat().st_size > 500:
                return str(out)
        except Exception as e:
            sys.stderr.write(f"cover {u}: {e}\n")
    return None


# ---------------------------------------------------------------- download

PIECE, WORTH = 8 << 20, 16 << 20


def ranges(y, f, threads):
    """A plain file on a server that hands out parts: fetch the parts side by side. Returns the format to use instead, or None."""
    if threads < 2 or f.get("protocol") not in ("http", "https") or f.get("fragments") or f.get("is_live"):
        return None
    try:
        until(f)
        from yt_dlp.downloader import PROTOCOL_MAP
        from yt_dlp.downloader.fragment import FragmentFD
        from yt_dlp.networking import Request
        with y.urlopen(Request(f["url"], headers={**(f.get("http_headers") or {}), "Range": "bytes=0-0"})) as a:
            m = re.fullmatch(r"bytes 0-0/(\d+)", (a.headers.get("Content-Range") or "").strip())
            size = int(m[1]) if m and a.status == 206 else 0
        if size < WORTH:
            return None

        class RangesFD(FragmentFD):
            FD_NAME = "ranges"

            def real_download(self, filename, info):
                size, n = info["_size"], -(-info["_size"] // PIECE)
                ctx = {"filename": filename, "total_frags": n}
                self._prepare_and_start_frag_download(ctx, info)
                return self.download_and_append_fragments(ctx, [
                    {"frag_index": i + 1, "fragment_count": n, "index": i, "url": info["url"],
                     "byte_range": {"start": i * PIECE, "end": min(size, (i + 1) * PIECE)}}
                    for i in range(ctx["fragment_index"], n)], info)

        PROTOCOL_MAP["http_ranges"] = RangesFD
        return {**f, "protocol": "http_ranges", "_size": size}
    except Exception as e:
        sys.stderr.write(f"ranges: {e!r}\n")
        return None


def begin(y, info, picks, cfg):
    """Picture and sound at the same time, each in many pieces: [(name, size when known, the wait for it)]."""
    base = {k: v for k, v in info.items() if k not in ("formats", "requested_formats", "requested_downloads", "url", "fragments", "protocol")}
    todo = []
    for f in picks:
        f = {**f, "http_headers": y._calc_headers({**base, **f}, load_cookies=True)}
        name = y.prepare_filename({**base, **f})
        todo.append((name, {**base, **f} if sounds.has(info, f) else {**base, **(ranges(y, f, int(cfg.get("threads") or 8)) or f)}))

    def one(name, d):
        here = sounds.has(info, d)
        if here:  # came in while the clip was looked at
            shutil.copyfile(here, name)
            for hook in y.params.get("progress_hooks") or []:
                hook({"status": "finished", "info_dict": d})
            return name
        ok = y.dl(name, d)
        if not (ok[0] if isinstance(ok, tuple) else ok) or not os.path.exists(name):
            raise RuntimeError(f"{d.get('format_id')} did not arrive")
        if d.get("_size") and os.path.getsize(name) != d["_size"]:
            os.remove(name)
            raise RuntimeError(f"{d.get('format_id')} came in the wrong size")
        return name

    pool = ThreadPoolExecutor(len(todo))
    out = [(name, d.get("_size"), pool.submit(one, name, d)) for name, d in todo]
    pool.shutdown(wait=False)
    return out


class Arriving:
    """Lets FFmpeg read files that are still coming in: it is given what is there, and waits for the rest."""

    def __init__(self):
        self.files, self.broken, self.key = [], threading.Event(), os.urandom(12).hex()
        me = self

        class H(BaseHTTPRequestHandler):
            protocol_version = "HTTP/1.1"

            def log_message(self, *x):
                pass

            def do_GET(self):
                self.close_connection = True
                try:
                    key, i = self.path.strip("/").split("/")
                    if key != me.key:
                        return self.send_error(404)
                    name, size = me.files[int(i)]
                    m = re.match(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
                    at, end = (int(m[1]), int(m[2] or size - 1) + 1) if m else (0, size)
                    end = min(end, size)
                    if at >= size:
                        return self.send_error(416)
                    self.send_response(206 if m else 200)
                    self.send_header("Accept-Ranges", "bytes")
                    if m:
                        self.send_header("Content-Range", f"bytes {at}-{end - 1}/{size}")
                    self.send_header("Content-Length", str(end - at))
                    self.send_header("Connection", "close")
                    self.end_headers()
                    while at < end and not me.broken.is_set():
                        data = me.read(name, at, min(end - at, 1 << 20))
                        if data:
                            self.wfile.write(data)
                            at += len(data)
                        else:
                            time.sleep(0.05)
                except ConnectionError:
                    pass  # FFmpeg has read what it wanted
                except Exception as e:
                    sys.stderr.write(f"arriving: {e!r}\n")
                    me.broken.set()

        class S(ThreadingHTTPServer):
            daemon_threads = True

            def handle_error(self, *x):
                pass

        self.server = S(("127.0.0.1", 0), H)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        os.environ["no_proxy"] = ",".join(x for x in (os.environ.get("no_proxy"), "127.0.0.1") if x)

    @staticmethod
    def read(name, at, n):
        """What has arrived from this place on. Opened anew each time: the file changes its name when complete, and Windows minds an open one."""
        for p in (name, name + ".part"):
            try:
                with open(p, "rb") as f:
                    f.seek(at)
                    return f.read(n)
            except (FileNotFoundError, PermissionError):
                continue
        return b""

    def add(self, name, size):
        self.files.append((name, size))
        return f"http://127.0.0.1:{self.server.server_port}/{self.key}/{len(self.files) - 1}"

    def close(self):
        self.broken.set()
        self.server.shutdown()
        self.server.server_close()


def meet(coming, make, out, dur, state):
    """Convert while the download is still running. Raises when the result cannot be trusted; the files are then converted once they are in."""
    here, srcs = Arriving(), []
    try:
        for name, size, x in coming:
            if size:
                x.add_done_callback(lambda x: x.exception() and here.broken.set())
                srcs.append(here.add(name, size))
            else:
                srcs.append(x.result())  # small enough to be in already
        state["both"] = True
        emit(ev="stage", stage="both")
        make(srcs)
        for _, _, x in coming:
            x.result()
        if here.broken.is_set() or float(stream(ffprobe(out), "video").get("duration") or 0) < dur - max(1.5, dur * 0.01):
            raise RuntimeError("the end is missing")
        return True
    finally:
        state["both"] = False
        here.close()


def download(ytdlp, req):
    spec, cfg, asked = req["spec"], req["cfg"], None
    if spec.get("shots"):  # the best there is comes in whole, and the shots are cut from that
        from . import shots
        shots.check(spec["shots"])
        asked, spec = spec, {"format": "mkv", **{k: spec[k] for k in ("quality", "hdr", "vid", "aid", "fps") if spec.get(k)}}
    fmt = F.FORMATS[spec["format"]]
    folder, tmp = Path(req["folder"]), Path(req["tmp"])
    tmp.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(tmp).free < 300 * 1024 * 1024:
        raise UserError("disk", "พื้นที่ดิสก์เหลือไม่ถึง 300 MB\nลบไฟล์หรือเปลี่ยนโฟลเดอร์ปลายทาง แล้วกดลองใหม่")
    from . import separate as S
    S.early(S.wanted(spec) if fmt["kind"] == "audio" else [], spec.get("best"))
    S.warm(S.wanted(spec) if fmt["kind"] == "audio" else [], spec.get("best"))
    files, warnings = [], []
    emit(ev="stage", stage="prepare")

    chosen = []

    def selector(ctx):
        chosen[:] = F.pick(ctx["formats"], spec)
        yield from (copy.copy(f) for f in chosen)

    state = {"last": 0}
    live = {}  # format id -> (share done, speed, seconds left); the streams arrive side by side

    def hook(d):
        if d["status"] not in ("downloading", "finished"):
            return
        ids = [str(f["format_id"]) for f in chosen]
        sizes = [f.get("filesize") or f.get("filesize_approx") or 0 for f in chosen]
        if not all(sizes):
            sizes = [9, 1] if len(ids) == 2 else [1] * len(ids)
        fid = str(d["info_dict"].get("format_id"))
        total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
        end = d["status"] == "finished"
        live[fid] = (1, 0, 0) if end else (min(1, (d.get("downloaded_bytes") or 0) / total) if total else 0, d.get("speed") or 0, d.get("eta") or 0)
        now = time.time()
        if end or now - state["last"] > 0.25:
            state["last"] = now
            got = [live.get(i, (0, 0, 0)) for i in ids] or [live[fid]]
            if state.get("both"):  # how far along is told by the conversion
                return emit(ev="progress", speed=sum(g[1] for g in got) or 0)
            emit(ev="progress", pct=round(min(99.9, sum(n * g[0] for n, g in zip(sizes or [1], got)) / sum(sizes or [1]) * 100), 1),
                 speed=sum(g[1] for g in got) or None, eta=max(g[2] for g in got) or None)

    o = base_opts(cfg)
    o.update(noplaylist=True, format=selector, outtmpl={"default": str(tmp).replace("%", "%%") + os.sep + "src-%(format_id)s.%(ext)s"},
             progress_hooks=[hook], fixup="never", nopart=False)
    if fmt["kind"] == "extra":
        o.update(skip_download=True, ignore_no_formats_error=True, format=None)

    with ytdlp.YoutubeDL(o) as y:
        known = req.get("info")  # read moments ago to show the clip: no need to ask the site twice
        info = known or opened(y, req["url"], req.get("apple"))
        apple = info.get("_apple")
        if info.get("_type") in ("playlist", "multi_video"):
            info = next((e for e in info.get("entries") or [] if e), None) or {}
        check_live(info)
        dur = info.get("duration") or 0
        section = spec.get("section")
        if section:
            s, e = max(0, float(section[0])), float(section[1])
            if dur:
                e = min(e, dur)
            section = [s, e] if e - s >= 0.1 and not (s == 0 and dur and e >= dur) else None
        emit(ev="meta", title=info.get("title"), channel=info.get("channel") or info.get("uploader") or "",
             duration=dur, thumb=best_thumb(info), license=info.get("license") or "", date=info.get("upload_date") or "",
             url=info.get("webpage_url") or req["url"])
        tags = {k: str(x).strip()[:300] for k, x in (spec.get("tags") or {}).items() if str(x or "").strip()}
        stem = file_stem(cfg.get("template"), {**info, "title": tags.get("title") or info.get("title")}, req.get("index"))
        if section:
            mmss = lambda t: f"{int(t) // 3600:02d}.{int(t) // 60 % 60:02d}.{int(t) % 60:02d}"
            stem += f" [{mmss(section[0])}-{mmss(section[1])}]"

        def finish(path, name=None, sub=None, ext=None, info_=True):
            p = place(path, folder / sub if sub else folder, name or stem, ext or fmt["ext"])
            files.append({"path": str(p), **(describe(p) if info_ else {"size": p.stat().st_size, "spec": []})})

        def write_subs(langs, as_txt=False):
            got = get_subs(y, info, langs, section)
            for lang, cues in got:
                t = tmp / f"sub-{lang}"
                if as_txt:
                    lines = []
                    for _, _, x in cues:
                        x = " ".join(x.split())
                        if not lines or lines[-1] != x:
                            lines.append(x)
                    t.write_text("\n".join(lines) + "\n", "utf-8")
                else:
                    t.write_text("".join(f"{i}\n{ts(a)} --> {ts(b)}\n{x}\n\n" for i, (a, b, x) in enumerate(cues, 1)), "utf-8")
                finish(t, f"{stem}.{lang}", ext="txt" if as_txt else "srt", info_=False)
            return got

        langs = spec.get("subs") or []
        if fmt["kind"] == "extra":
            if fmt["ext"] == "jpg":
                c = get_cover(y, info, tmp, False)
                if not c:
                    raise UserError("nocover", "คลิปนี้ไม่มีภาพปก")
                finish(c, info_=False)
            elif not write_subs(langs or ["th", "en"], fmt["ext"] == "txt"):
                raise UserError("nosubs", "คลิปนี้ไม่มีซับภาษาที่เลือก")
            return files, warnings

        meta = {"title": info.get("track") or info.get("title"),
                "artist": info.get("artist") or re.sub(r" - Topic$", "", info.get("channel") or info.get("uploader") or ""),
                "album": info.get("album"), "date": (info.get("upload_date") or "")[:4],
                "comment": info.get("webpage_url"), "genre": info.get("genre")}
        if apple:
            meta.update(A.extra_tags(apple))
            if not apple["sure"]:
                warnings.append("อาจไม่ใช่เวอร์ชันเดียวกับใน Apple Music ลองฟังเช็กก่อนใช้")
        meta.update({k: tags[k] for k in ("title", "artist", "album", "genre") if k in tags})
        chapters = [{"start": c["start_time"], "end": c["end_time"], "title": c.get("title") or f"Chapter {i}"}
                    for i, c in enumerate(info.get("chapters") or [], 1) if c.get("end_time")]
        split = bool(spec.get("split")) and len(chapters) > 1 and not section
        gpu = {"gpu": True, "auto": "auto"}.get(cfg.get("encoder"), False)
        ext = fmt["ext"]

        def room(share=None):
            """Enough space for what comes in and the file made of it? share: only this much of the clip is fetched."""
            sizes = [(f.get("filesize") or 0, f.get("filesize_approx") or 0) for f in F.pick(info.get("formats") or [], spec)]
            need = sum(x * (1 if section else 2) or guess for x, guess in sizes) * (1 if share is None else share)  # a guess is no reason to refuse what may fit
            free, kept = shutil.disk_usage(tmp).free, sum(p.stat().st_size for p in tmp.iterdir() if p.is_file())
            if need > free + kept:
                raise UserError("disk", f"พื้นที่ดิสก์ไม่พอ\nต้องใช้ราว {need / 1e9:.1f} GB เหลืออยู่ {free / 1e9:.1f} GB ลบไฟล์หรือเปลี่ยนโฟลเดอร์ปลายทาง แล้วกดลองใหม่")
        aside = ThreadPoolExecutor(1)
        cover = aside.submit(get_cover, y, info, tmp, True) if spec["format"] in ("mp3", "m4a", "alac", "flac", "orig") else None
        out = tmp / f"out.{ext}"

        on_pct = pace()
        if asked:  # the way from here is the first half
            whole_way, on_pct = on_pct, lambda p, s="": whole_way(p / 2, s)

        # A short section of a long video: encode straight from the stream instead of fetching hours of footage.
        done = False
        if section and dur > 1200 and (section[1] - section[0]) < dur * 0.35 and fmt["kind"] == "video" and F.vmode(spec) in ("h264", "hevc", "prores"):
            picks = F.pick(info.get("formats") or [], spec)
            if picks and all(F.direct(f) for f in picks):
                room((section[1] - section[0]) / dur)
                emit(ev="stage", stage="section")
                try:
                    heads = [headers_for(y, f) for f in picks]
                    until(*picks)
                    convert([f["url"] for f in picks], spec, out, section=section, meta=meta, gpu=gpu, warn=warnings,
                            on_pct=on_pct, headers=heads)
                    done = True
                except UserError:
                    raise
                except Exception as e:
                    sys.stderr.write(f"direct section failed, fetching whole file: {e}\n")
        if not done:
            room()
            emit(ev="stage", stage="download")
            srcs, chosen[:] = [], F.pick(info.get("formats") or [], spec)
            if chosen and not cfg.get("plain"):
                try:
                    coming = begin(y, info, chosen, cfg)
                    vm = F.vmode(spec) if fmt["kind"] == "video" else None
                    if vm in ("h264", "hevc", "prores") and F.codec(chosen[0].get("vcodec")) != vm and coming[0][1] and dur and not section and not split:
                        try:  # the picture has to be made anew: start on it now, not when the last piece is in
                            done = meet(coming, lambda s: convert(s, spec, out, meta=meta, chapters=chapters, duration=dur, gpu=gpu, on_pct=on_pct, warn=warnings), out, dur, state)
                        except UserError:
                            raise
                        except Exception as e:
                            sys.stderr.write(f"not while it comes in, then: {e!r}\n")
                            emit(ev="stage", stage="download")
                    srcs = [x.result() for _, _, x in coming]
                except UserError:
                    raise
                except Exception as e:
                    sys.stderr.write(f"side by side failed, one at a time: {e!r}\n")
                    done, srcs = False, []
        if not done:
            if not srcs:
                live.clear()
                res = y.process_ie_result(opened(y, req["url"], req.get("apple")) if known else info, download=True)
                srcs = [d["filepath"] for d in res.get("requested_downloads") or [] if d.get("filepath") and os.path.exists(d["filepath"])]
            if not srcs:
                raise RuntimeError("no video formats: nothing was downloaded")
            if not ext:
                a = stream(ffprobe(srcs[-1]), "audio")
                if not a:
                    raise UserError("noaudio", "ลิงก์นี้ไม่มีเสียง")
                ext = "wav" if a["codec_name"].startswith("pcm") else ORIG_EXT.get(a["codec_name"], "mka")
                out = tmp / f"out.{ext}"
            apart = S.wanted(spec) if fmt["kind"] == "audio" else []
            if apart and spec["format"] == "orig":  # made anew, so kept whole
                ext, out = "wav", tmp / "out.wav"
            first = stem if not section else stem[:-len(f" [{mmss(section[0])}-{mmss(section[1])}]")]
            want, know, change = spec.get("song") or {}, {}, None
            goes = (0, 1, 0)  # where the file begins in the song, how fast it runs, silence in front
            if fmt["kind"] == "audio" and want.get("on", M.is_beat(info.get("title"))):
                know = want.get("know") or {}
                if not know:
                    emit(ev="stage", stage="song")
                    try:
                        know = hear(srcs[-1], M.said(info.get("title"), (info.get("description") or "")[:3000]))
                    except Exception as e:
                        sys.stderr.write(f"song: {e!r}\n")
                        warnings.append("หา BPM และคีย์ไม่ได้")
                round_ = loop.plan(want, spec.get("section")) if want.get("loop") else None
                if round_:
                    first, section = stem if not section else first, [float(x) for x in spec["section"]]
                    if spec["format"] == "orig":  # the join is new sound
                        ext, out, spec = "wav", tmp / "out.wav", {**spec, "format": "wav"}
                elif spec["format"] == "orig" or split:  # kept as it came
                    want = {"name": want.get("name", True), "marks": want.get("marks")}
                cut = stem[len(first):]
                if round_:
                    stem, cut = f"{first} loop {round_[0]} bars", ""
                steps, section, pad, speed, bpm, k = song_plan(want, know, section, dur)
                goes = (section[0] if section else 0, speed, pad)
                change = (steps, speed, pad) if steps or speed != 1 or pad else None
                know = {"bpm": bpm, "key": k}
                if want.get("name", True):
                    same = {} if change and (steps or speed != 1) else M.said(info.get("title"))
                    extra = [f"{bpm:g} BPM" if bpm and same.get("bpm") != bpm else "", k if k and same.get("key") != k else ""]
                    base = stem[:len(stem) - len(cut)] if cut else stem
                    stem = " ".join(x for x in [base, *extra] if x) + cut
            takes = [(None, srcs, section)]
            round_ = loop.plan(want, section) and want.get("on", True)
            if apart:
                made = S.separate(srcs[-1], stream(ffprobe(srcs[-1]), "audio"), dur, apart, tmp, lambda p, left: emit(ev="progress", pct=round(p, 1), eta=round(left), rate="", speed=0),
                                  lambda s: emit(ev="stage", stage=s), loop.around(section, dur) if round_ else section, spec.get("best"), warnings)
                takes = [(S.NAMES[k], [str(p)], None) for k, p in made.items()]
            if round_:
                at = section[0] - (loop.around(section, dur)[0] if apart else 0)
                takes = [(w, [str(loop.cut(x[-1], a := stream(ffprobe(x[-1]), "audio"), at, int(want["loop"]), know["bpm"], stretch(*(change or (0, 1))[:2], int(a.get("sample_rate") or 48000)), goes[1], tmp / (w or "") / "loop.wav"))], None) for w, x, _ in takes]
                change, chapters, dur = None, [], int(want["loop"]) * 240 / know["bpm"]
            emit(ev="stage", stage="convert")
            cover = cover.result() if cover else None
        whole = stem
        if done:
            takes = []
        if fmt["kind"] == "audio" and split:
            for word, srcs, section in takes:
                here, title = tmp / (word or ""), f"{first} ({word}){whole[len(first):]}" if word else whole

                def one(i, c, on):
                    p = here / f"part-{i}" / out.name
                    p.parent.mkdir(parents=True, exist_ok=True)
                    convert(srcs, spec, p, section=[c["start"], c["end"]], cover=cover, on_pct=on,
                            meta={**meta, "title": c["title"], "album": info.get("title"), "track": f"{i + 1}/{len(chapters)}"})
                    return p
                for i, (p, c) in enumerate(zip(beside(one, chapters, on_pct), chapters), 1):
                    finish(p, clean_name(f"{i:02d} - {c['title']}"), sub=title, ext=ext)
        elif fmt["kind"] == "audio":
            def one(_, take, on):
                word, srcs, section = take
                to, said = tmp / (word or "") / out.name, []
                to.parent.mkdir(exist_ok=True)
                convert(srcs, spec, to, section=section, meta={**meta, "title": f"{meta['title']} ({word})"} if word else meta, cover=cover, chapters=chapters,
                        duration=dur, gpu=gpu, on_pct=on, warn=said, song=change)
                if know.get("bpm") or know.get("key"):
                    try:
                        song_tags(to, know.get("bpm"), know.get("key"))
                    except Exception as e:
                        sys.stderr.write(f"song tags: {e!r}\n")
                if round_ and ext == "wav":
                    loop.sign(to, int(want["loop"]), know["bpm"], know.get("key"))
                return to, said
            for (word, _, _), (to, said) in zip(takes, beside(one, takes, on_pct)):
                warnings += [x for x in said if x not in warnings]
                finish(to, f"{first} ({word}){whole[len(first):]}" if word else whole, ext=ext)
                files[-1].update({k: v for k, v in know.items() if v})
        for _, srcs, section in takes if fmt["kind"] != "audio" else ():
            if split:
                for i, c in enumerate(chapters, 1):
                    base = (i - 1) / len(chapters) * 100
                    convert(srcs, spec, out, section=[c["start"], c["end"]], cover=cover, gpu=gpu,
                            meta={**meta, "title": c["title"], "album": info.get("title"), "track": f"{i}/{len(chapters)}"},
                            on_pct=lambda p, s="": on_pct(base + p / len(chapters), s))
                    finish(out, clean_name(f"{i:02d} - {c['title']}"), sub=stem, ext=ext)
            else:
                convert(srcs, spec, out, section=section, meta=meta, cover=cover, chapters=chapters,
                        duration=dur, gpu=gpu, on_pct=on_pct, warn=warnings, song=change)
        if asked:
            kept = None
            if "list" in asked["shots"]["out"]:  # the list points at the clip, so the clip stays
                kind = asked["format"] if F.FORMATS[asked["format"]]["kind"] == "video" else "mp4"
                ext, keep = F.FORMATS[kind]["ext"], tmp / f"keep.{F.FORMATS[kind]['ext']}"
                convert([str(out)], {**asked, "format": kind}, keep, duration=dur, gpu=gpu, on_pct=lambda p, s="": whole_way(50 + p / 2, s), meta=meta, chapters=chapters, warn=warnings)
                finish(keep, ext=ext)
                kept = files[0]["path"]
            made = shots.make(out, asked, folder, stem, tmp, cfg, {"tags": {k: meta.get(k) for k in ("title", "artist")}}, kept, warnings)
            return [*files, *made], warnings
        emit(ev="stage", stage="finish")
        if not split and not files:
            finish(out, ext=ext)
        if fmt["kind"] == "audio" and not split and want.get("marks"):
            made = marks.beside(files, folder, stem, want["marks"], *goes)
            files += made
            if not made:
                warnings.append("ทำมาร์กเกอร์ไม่ได้ เพราะช่วงนี้ไม่มีจังหวะที่จับได้")
        if langs and not write_subs(langs):
            warnings.append("ไม่มีซับภาษาที่เลือก")
        if spec.get("cover"):
            c = get_cover(y, info, tmp, False)
            finish(c, ext="jpg", info_=False) if c else warnings.append("โหลดภาพปกไม่ได้")
    return files, warnings


# ---------------------------------------------------------------- main

def follow():
    """The program is gone without a word, killed or crashed: its work goes with it. (Windows does this by itself, see osutil.tie.)"""
    parent = os.getppid()
    while os.getppid() == parent:
        time.sleep(1)
    leave()


def main():
    global _out
    sys.modules["loader.engine"] = sys.modules[__name__]  # this very module for the others, not a second copy with a UserError of its own
    if os.name != "nt":
        threading.Thread(target=follow, daemon=True).start()
    _out = os.fdopen(os.dup(1), "w", encoding="utf-8")
    os.dup2(2, 1)  # stray prints must not corrupt the message stream
    sys.stdout = sys.stderr
    try:
        ytdlp = None if "--light" in sys.argv else load_engine()
    except Exception as e:
        traceback.print_exc()
        emit(ev="error", code="engine", msg="Engine เสียหาย รันตัวติดตั้งอีกครั้งเพื่อซ่อม", detail=str(e))
        return
    line = sys.stdin.readline()  # may wait here: the app keeps one worker warm
    if not line.strip():
        return
    req = json.loads(line)
    try:
        if req["do"] == "version":
            emit(ev="result", value=ytdlp.version.__version__)
        elif req["do"] == "probe":
            emit(ev="result", value=signed(lambda: probe(ytdlp, req), req))
        elif req["do"] == "wave":
            emit(ev="result", value=wave(ytdlp, req["src"]) if "src" in req else shape(req["path"], req["duration"]))
        elif req["do"] == "song":
            emit(ev="result", value=song(ytdlp, req))
        elif req["do"] == "hear":
            emit(ev="result", value=hear(req["path"], req.get("told") or {}))
        elif req["do"] == "shots":
            emit(ev="result", value=look_through(ytdlp, req))
        elif req["do"] == "make":
            from . import local
            files, warnings = local.make(req)
            shutil.rmtree(req["tmp"], ignore_errors=True)
            emit(ev="result", value={"files": files, "warnings": warnings})
        else:
            files, warnings = signed(lambda: download(ytdlp, req), req)
            shutil.rmtree(req["tmp"], ignore_errors=True)
            emit(ev="result", value={"files": files, "warnings": warnings})
    except Exception as e:
        traceback.print_exc()
        code, msg = explain(e, LOCAL_ERRORS if req["do"] == "make" or req["do"] == "shots" and req.get("path") else ERRORS)
        emit(ev="error", code=code, msg=msg, detail=re.sub(r"\s+", " ", str(e))[:600])


if __name__ == "__main__":
    main()
