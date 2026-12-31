"""Apple Music links. Apple's own files are locked (DRM) and stay that way: the link tells which song it is,
the sound comes from the same recording on YouTube, and the names, numbers and cover come from Apple's public catalogue."""
import json
import re
import sys
import time
from difflib import SequenceMatcher
from itertools import islice
from urllib.parse import parse_qs, quote, urlsplit

API = "https://itunes.apple.com"
WEB = "https://music.apple.com"
HOSTS = ("music.apple.com", "itunes.apple.com", "geo.music.apple.com", "embed.music.apple.com", "beta.music.apple.com", "classical.music.apple.com")


def is_link(url):
    return (urlsplit(str(url)).hostname or "").lower() in HOSTS


def read_link(url):
    """(country, kind, id): kind is song, album or playlist, or None for anything else."""
    u = urlsplit(url)
    parts = [p for p in u.path.split("/") if p]
    cc = parts[0].lower() if parts and re.fullmatch(r"[A-Za-z]{2}", parts[0]) else "us"
    one = parse_qs(u.query).get("i", [""])[0]
    if one.isdigit():
        return cc, "song", one
    last = parts[-1] if parts else ""
    if m := re.fullmatch(r"(?:id)?(\d+)", last):
        return cc, "song" if "song" in parts else "album" if "album" in parts else None, m[1]
    if re.fullmatch(r"pl\.[\w.-]+", last):
        return cc, "playlist", last
    return cc, None, last


def art(url, size):
    return re.sub(r"/\d+x\d+[a-z]*(-\d+)?\.(jpg|png|webp)$", f"/{size}x{size}bb.jpg", url or "")


def track(r, cc):
    return {"id": str(r["trackId"]), "url": f"{WEB}/{cc}/song/{r['trackId']}", "name": r["trackName"], "artist": r.get("artistName") or "",
            "album": r.get("collectionName") or "", "albumArtist": r.get("collectionArtistName") or r.get("artistName") or "",
            "no": r.get("trackNumber") or 0, "of": r.get("trackCount") or 0, "disc": r.get("discNumber") or 0, "discs": r.get("discCount") or 0,
            "date": (r.get("releaseDate") or "")[:10], "genre": r.get("primaryGenreName") or "", "secs": round((r.get("trackTimeMillis") or 0) / 1000, 1),
            "art": art(r.get("artworkUrl100"), 1400)}


def _json(y, url):
    for wait in (1, 3, 0):  # the catalogue now and then turns a request away
        try:
            return json.loads(y.urlopen(url).read().decode("utf-8"))
        except Exception:
            if not wait:
                raise
            time.sleep(wait)


def lookup(y, ids, cc, songs=False):
    out = []
    for i in range(0, len(ids), 150):
        q = f"{API}/lookup?id={','.join(ids[i:i + 150])}&country={quote(cc)}" + ("&entity=song&limit=200" if songs else "")
        out += _json(y, q).get("results") or []
    return out


def listed(html):
    """Song ids of a playlist page, in order. The page carries its data as JSON."""
    ids, title = [], ""
    for m in re.finditer(r'<script[^>]+id="?(?:serialized-server-data|schema:music-playlist)"?[^>]*>(.*?)</script>', html, re.S):
        try:
            data = json.loads(m[1])
        except ValueError:
            continue

        def walk(x):
            nonlocal title
            if isinstance(x, dict):
                c = x.get("contentDescriptor")
                if isinstance(c, dict) and c.get("kind") == "song" and (n := (c.get("identifiers") or {}).get("storeAdamID")):
                    ids.append(str(n))
                if x.get("@type") == "MusicPlaylist" and x.get("name"):
                    title = title or x["name"]
                if x.get("@type") == "MusicRecording" and (n := re.search(r"/(\d+)$", str(x.get("url") or ""))):
                    ids.append(n[1])
                for v in x.values():
                    walk(v)
            elif isinstance(x, list):
                for v in x:
                    walk(v)
        walk(data)
    if not title and (m := re.search(r'<meta property="og:title" content="([^"]+)"', html)):
        import html as H
        title = re.sub(r"\s+(?:on Apple Music|by .+ on Apple Music|บน Apple Music)$", "", H.unescape(m[1]))
    return list(dict.fromkeys(ids)), title


def read(y, url):
    """{"song": track} or {"title", "artist", "tracks"}."""
    cc, kind, key = read_link(url)
    if kind == "song":
        r = [x for x in lookup(y, [key], cc) if x.get("trackId") and x.get("kind") == "song"]
        if r:
            return {"song": track(r[0], cc)}
    elif kind == "album":
        r = lookup(y, [key], cc, songs=True)
        t = [track(x, cc) for x in r if x.get("wrapperType") == "track" and x.get("kind") == "song"]
        if t:
            t.sort(key=lambda x: (x["disc"], x["no"]))
            return {"title": t[0]["album"], "artist": t[0]["albumArtist"], "tracks": t}
    elif kind == "playlist":
        ids, title = listed(y.urlopen(WEB + urlsplit(url).path).read().decode("utf-8", "replace"))
        by = {str(x["trackId"]): track(x, cc) for x in lookup(y, ids, cc) if x.get("trackId") and x.get("kind") == "song"} if ids else {}
        t = [by[i] for i in ids if i in by]
        if t:
            return {"title": title or "Apple Music", "artist": "", "tracks": t}
    return None


# ---------------------------------------------------------------- the same recording on YouTube

OTHER = re.compile(r"\b(live|remix|cover|karaoke|instrumental|sped[ -]?up|slowed|reverb|nightcore|8d|acoustic|demo|reaction|tutorial|loop|1 hour|mashup|clean|edit|remaster(?:ed)?|piano|guitar)\b"
                   r"|แสดงสด|คัฟเวอร์|คาราโอเกะ|ดนตรีเปล่า|รีมิกซ์|อะคูสติก", re.I)
FEAT = re.compile(r"[\(\[]\s*(?:feat|ft|with)\b[^)\]]*[\)\]]|\s(?:feat|ft)\.?\s.*$", re.I)


def plain(s):
    return re.sub(r"[^\w\u0e00-\u0e7f]+", " ", FEAT.sub(" ", str(s or "")).lower()).strip()


def kinds(s):
    return {m[0].lower().replace("-", " ") for m in OTHER.finditer(str(s or ""))} - {"remaster", "remastered", "clean", "edit"}


def alike(name, title):
    a, b = plain(name), plain(title)
    return 1.0 if a and re.search(rf"(?<!\w){re.escape(a)}(?!\w)", b) else SequenceMatcher(None, a, b).ratio()


def score(t, title, by, secs):
    """How likely this upload is the very recording, about 0 to 1. Length is the best witness: covers and videos differ by seconds."""
    full, who, a = plain(title), plain(by), alike(t["name"], title)
    names = [n for n in (plain(x) for x in re.split(r",|&| x | feat\.? |、", t["artist"])) if n]
    b = 1.0 if any(n in who or n in full or n.replace(" ", "") in who.replace(" ", "") for n in names) else 0.35
    gap = abs(secs - t["secs"]) if secs and t["secs"] else 6
    c = 1.0 if gap <= 2.5 else 0.8 if gap <= 5 else 0.45 if gap <= 12 else 0.15 if gap <= 40 else 0
    s = 0.35 * a + 0.25 * b + 0.4 * c
    if kinds(t["name"]) ^ kinds(title):
        s -= 0.35
    if who.endswith(" topic") or who == "topic":  # the label's own upload of the album track: sound only, no film around it
        s += 0.06
    return s


def _who(e):
    return " ".join(str(x) for x in (e.get("channel") or e.get("uploader"), e.get("artist"), " ".join(e.get("artists") or [])) if x)


def match(y, t):
    """(info of the best upload, sure). None when nothing close is found."""
    q = f"{t['artist']} {t['name']}"
    best, seen = None, set()

    def look(e):
        nonlocal best
        url = e.get("url") or e.get("webpage_url")
        if not url or e.get("id") in seen:
            return 0
        seen.add(e.get("id"))
        try:
            i = y.extract_info(url, download=False)
        except Exception as x:
            sys.stderr.write(f"apple match {url}: {x!r}\n")
            if "not a bot" in str(x):  # the next one would hear the same; say what is really wrong
                raise
            return 0
        s = score(t, i.get("title"), _who(i), i.get("duration"))
        if best is None or s > best[0]:
            best = (s, i)
        return s

    def entries(where, n):
        try:
            return [e for e in islice((y.extract_info(where, download=False, process=False) or {}).get("entries") or [], n) if e]  # no further than needed: each page is a request
        except Exception as x:
            sys.stderr.write(f"apple search: {x!r}\n")
            return []

    near = [e for e in entries(f"https://music.youtube.com/search?q={quote(q)}#songs", 6) if alike(t["name"], e.get("title")) > 0.6]
    for e in near[:3]:
        if look(e) >= 0.9:
            return best[1], True
    found = entries(f"ytsearch10:{q}", 10)
    ranked = sorted(found, key=lambda e: -score(t, e.get("title"), _who(e), e.get("duration")))
    for e in ranked[:3]:
        if score(t, e.get("title"), _who(e), e.get("duration")) < 0.5:
            break
        if look(e) >= 0.9:
            break
    return (best[1], best[0] >= 0.8) if best and best[0] >= 0.5 else (None, False)


def dress(info, t):
    """The upload, under the song's own name, numbers and cover."""
    d = (t.get("date") or "").replace("-", "")
    pics = [{"url": art(t["art"], n), "width": n, "height": n} for n in (300, 600, 1400)] if t.get("art") else info.get("thumbnails")
    return {**info, "title": " - ".join(x for x in (t["artist"], t["name"]) if x), "track": t["name"], "artist": t["artist"], "album": t["album"],
            "genre": t["genre"], "channel": t["artist"], "uploader": t["artist"], "upload_date": d if len(d) == 8 else "", "thumbnails": pics,
            "thumbnail": pics[-1]["url"] if pics else info.get("thumbnail"), "description": "", "license": "", "chapters": None}


def extra_tags(t):
    pair = lambda a, b: f"{a}/{b}" if a and b else str(a) if a else ""
    return {k: v for k, v in {"album_artist": t.get("albumArtist"), "track": pair(t.get("no"), t.get("of")),
                              "disc": pair(t.get("disc"), t.get("discs")) if (t.get("discs") or 0) > 1 else "", "date": (t.get("date") or "")[:4]}.items() if v}
