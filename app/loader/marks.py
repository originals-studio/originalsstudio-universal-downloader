"""The beats of a song, or the cuts of a clip, as files an editing program opens.

DaVinci Resolve takes markers from an EDL onto a timeline that is there already. Premiere Pro reads no markers by themselves: it gets a sequence
(Final Cut Pro 7 XML) that carries them, with the song already laid under. Resolve opens that same kind of file as a timeline with the cuts in it.
"""
import re
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

RATES = {"23.976": (24, 1), "24": (24, 0), "25": (25, 0), "29.97": (30, 1), "30": (30, 0), "50": (50, 0), "59.94": (60, 1), "60": (60, 0)}
PROGRAM = {"premiere": "Premiere", "resolve": "DaVinci"}
HEARS = {".wav", ".aiff", ".aif", ".mp3", ".m4a", ".aac", ".flac", ".mp4", ".mov", ".m4v"}  # sound Premiere plays
EVERY = ("beat", "bar", "bars4", "chord")  # which of the beats get a marker
RED, BLUE, GREEN = 0xFF362CD2, 0xFFFC8D42, 0xFF378671  # its own colours of markers, as it writes them: alpha, blue, green, red
MOST = 990  # an EDL counts to 999


def rate(fps):
    base, ntsc = RATES[str(fps)]
    return base, ntsc, base * (1000 / 1001 if ntsc else 1)


def nearest(fps):
    """The rate on the list that a clip's own is."""
    got = min(RATES, key=lambda k: abs(rate(k)[2] - (fps or 24)))
    return got if abs(rate(got)[2] - (fps or 24)) < 0.2 else "60" if fps > 60 else got


def timecode(frame, base):
    """Resolve's timelines start at one hour."""
    s, f = divmod(frame + 3600 * base, base)
    return f"{s // 3600:02d}:{s // 60 % 60:02d}:{s % 60:02d}:{f:02d}"


def edl(title, marks, fps):
    """marks: [(seconds, name, note, colour)]. One file, or several when there are more than an EDL can count."""
    base, _, real = rate(fps)
    plain = lambda s: re.sub(r"[|\r\n]+", " ", str(s)).strip()
    seen, rows = set(), []
    for t, name, note, colour in marks:
        f = round(t * real)
        if f not in seen:  # Resolve keeps one marker to a frame
            seen.add(f)
            rows.append((f, plain(name + (f" {note}" if note else "")), {RED: "Red", BLUE: "Blue", GREEN: "Green"}[colour]))
    out = []
    for i in range(0, len(rows), MOST):
        lines = [f"TITLE: {plain(title)}", "FCM: NON-DROP FRAME", ""]
        for n, (f, name, colour) in enumerate(rows[i:i + MOST], 1):
            a, b = timecode(f, base), timecode(f + 1, base)
            lines += [f"{n:03d}  001      V     C        {a} {b} {a} {b}  ", f" |C:ResolveColor{colour} |M:{name} |D:1", ""]
        out.append("\r\n".join(lines))
    return out


class Made(str):
    """Text that is markup already."""


def _tag(name, *inside, **at):
    a = "".join(f' {k}="{escape(str(v), {chr(34): "&quot;"})}"' for k, v in at.items())
    return Made(f"<{name}{a}>" + "".join(x if isinstance(x, Made) else escape(str(x)) for x in inside) + f"</{name}>")


def address(path):
    p = Path(path).absolute().as_posix()
    return "file://localhost" + quote(p if p.startswith("/") else "/" + p, safe="/")


def xml(title, fps, marks=(), songs=(), clip=None, cuts=(), size=(1920, 1080), total=0):
    """songs: [{path, dur, rate, ch, from}] one under the other from the first frame on. clip with cuts [(start, end)]: those parts of it, one after the other."""
    base, ntsc, real = rate(fps)
    F = lambda t: round(t * real)
    pace = _tag("rate", _tag("timebase", base), _tag("ntsc", "TRUE" if ntsc else "FALSE"))
    sound = lambda x: _tag("audio", _tag("samplecharacteristics", _tag("depth", 16), _tag("samplerate", x["rate"])), _tag("channelcount", x["ch"]))
    seen = set()

    def file(x, i):
        if i in seen:  # said in full once, then by its number
            return Made(f'<file id="file-{i}"/>')
        seen.add(i)
        picture = _tag("video", _tag("samplecharacteristics", pace, _tag("width", x["w"]), _tag("height", x["h"]), _tag("anamorphic", "FALSE"), _tag("pixelaspectratio", "square"), _tag("fielddominance", "none"))) if x.get("w") else ""
        return _tag("file", _tag("name", Path(x["path"]).name), _tag("pathurl", address(x["path"])), pace, _tag("duration", F(x["dur"])),
                    _tag("media", *filter(None, [picture, sound(x) if x.get("ch") else ""])), id=f"file-{i}")

    video, audio, end = [], [], F(total)
    if clip:
        both = min(2, clip.get("ch") or 0)
        spots, at = [], 0
        for a, b in cuts:
            a, b = F(a), max(F(a) + 1, F(b))
            spots.append((at, at + b - a, a, b))
            at += b - a
        end, n = at, len(spots)
        links = lambda j: Made("".join(_tag("link", _tag("linkclipref", f"clip-{t * n + j + 1}"), _tag("mediatype", "audio" if t else "video"), _tag("trackindex", t or 1), _tag("clipindex", j + 1)) for t in range(1 + both)))
        for t in range(1 + both):
            items = []
            for j, (s, e, a, b) in enumerate(spots):
                items.append(_tag("clipitem", _tag("name", f"{title} {j + 1:03d}"), _tag("enabled", "TRUE"), _tag("duration", F(clip["dur"])), pace, _tag("start", s), _tag("end", e), _tag("in", a), _tag("out", b), file(clip, 1),
                                  _tag("sourcetrack", _tag("mediatype", "audio"), _tag("trackindex", t)) if t else _tag("compositemode", "normal"), links(j), id=f"clip-{t * n + j + 1}", **({"premiereChannelType": "stereo" if both == 2 else "mono"} if t else {})))
            (audio if t else video).append((items, t - 1, both))
        size = clip["w"], clip["h"]
    k = 0
    for i, x in enumerate(songs, 1):
        both, a = min(2, x["ch"]), F(x.get("from") or 0)
        for t in range(both):
            k += 1
            audio.append(([_tag("clipitem", _tag("name", Path(x["path"]).stem), _tag("enabled", "TRUE"), _tag("duration", F(x["dur"])), pace, _tag("start", 0), _tag("end", F(total)), _tag("in", a), _tag("out", a + F(total)), file(x, i),
                               _tag("sourcetrack", _tag("mediatype", "audio"), _tag("trackindex", t + 1)), id=f"clip-{k}", premiereChannelType="stereo" if both == 2 else "mono")], t, both))
    tracks = [_tag("track", *items, _tag("enabled", "TRUE"), _tag("locked", "FALSE"), _tag("outputchannelindex", t + 1), currentExplodedTrackIndex=t, totalExplodedTrackCount=n, premiereTrackType="Stereo" if n == 2 else "Mono") for items, t, n in audio]
    dots, last = [], -1
    for t, name, note, colour in marks:
        f = F(t)
        if f > last:
            last = f
            dots.append(_tag("marker", _tag("comment", note), _tag("name", name), _tag("in", f), _tag("out", -1), _tag("pproColor", colour)))
    seq = _tag("sequence", _tag("name", title), _tag("duration", max(end, last + 1)), pace,
               _tag("media", _tag("video", _tag("format", _tag("samplecharacteristics", pace, _tag("width", size[0]), _tag("height", size[1]), _tag("anamorphic", "FALSE"), _tag("pixelaspectratio", "square"), _tag("fielddominance", "none"))),
                                  *[_tag("track", *items, _tag("enabled", "TRUE"), _tag("locked", "FALSE")) for items, _, _ in video] or [_tag("track")]),
                    _tag("audio", _tag("numOutputChannels", 2), _tag("format", _tag("samplecharacteristics", _tag("depth", 16), _tag("samplerate", 48000))), *tracks)),
               _tag("timecode", pace, _tag("string", "00:00:00:00"), _tag("frame", 0), _tag("displayformat", "NDF")), *dots, id="sequence-1", explodedTracks="true")
    return '<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE xmeml>\n' + _tag("xmeml", seq, version="5") + "\n"


def beats(want, start, speed, pad, total):
    """The chosen beats of the song as moments of the file made from it, bars counted from its first whole one."""
    out, bar, every, now, told = [], 0, want.get("every", "beat"), "", None
    for t, place, *chord in want["at"]:  # every beat is here; a chord is written where it begins
        now = chord[0] if chord and chord[0] else now
        x = (float(t) - start + pad) / speed
        if not -0.02 <= x < total - 0.01:
            continue
        bar += place == 1
        four, new = place == 1 and (bar - 1) % 4 == 0, now and now != told
        if every == "beat" or (every == "bar" and place == 1) or (every == "bars4" and four) or (every == "chord" and new):
            out.append((max(0, x), f"{bar}.{place}", now if new or every != "beat" else "", RED if four else BLUE if place == 1 else GREEN))
        if new and bar:  # the first whole bar says its chord, also when that began before
            told = now
    return out


def write(folder, stem, want, marks, total, songs=()):
    """Files beside the song; gives back what the list shows of them."""
    from .engine import clean_name, place
    to, fps = want["to"], str(want["fps"])
    name = clean_name(f"{stem} Markers {PROGRAM[to]} {fps}fps")
    if to == "premiere":
        made = [(xml(stem, fps, marks, [x for x in songs if Path(x["path"]).suffix.lower() in HEARS], total=total), "xml")]
    else:
        made = [(x, "edl") for x in edl(stem, marks, fps)]
    out, folder = [], Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    for i, (text, ext) in enumerate(made, 1):
        part = folder / f".{abs(hash((stem, i))):x}.part"
        part.write_text(text, "utf-8", newline="")
        p = place(part, folder, name + (f" {i}" if len(made) > 1 else ""), ext)
        out.append({"path": str(p), "size": p.stat().st_size, "duration": 0, "spec": [f"{len(marks):,} มาร์กเกอร์", f"{PROGRAM[to]} {fps} fps"], "marks": to})
    return out


def check(want):
    """What the page sent, or None when it makes no sense."""
    if not isinstance(want, dict) or want.get("to") not in PROGRAM or str(want.get("fps")) not in RATES or not isinstance(want.get("at"), list):
        return None
    at = [m for m in want["at"][:6000] if isinstance(m, list) and 2 <= len(m) <= 3 and isinstance(m[0], (int, float)) and m[1] in (1, 2, 3, 4)]
    return {"to": want["to"], "fps": str(want["fps"]), "at": at, "every": want["every"] if want.get("every") in EVERY else "beat"} if at else None


def about(path):
    """What a sequence has to know of a sound file."""
    from . import engine as E
    i = E.ffprobe(path)
    a = E.stream(i, "audio")
    return {"path": str(path), "dur": float(i["format"].get("duration") or 0), "rate": int(a.get("sample_rate") or 48000), "ch": int(a.get("channels") or 2)} if a else None


def beside(files, folder, stem, want, start, speed, pad):
    """After a song is made: its markers next to it. files: what was made of it."""
    want = check(want)
    songs = [s for s in (about(f["path"]) for f in files) if s] if want else []
    if not songs:
        return []
    total = min(s["dur"] for s in songs)
    dots = beats(want, start, speed, pad, total)
    return write(folder, stem, want, dots, total, songs) if dots else []
