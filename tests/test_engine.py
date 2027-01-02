"""End to end: real workers, real ffmpeg, a local stand-in for YouTube.   python -m pytest tests -q"""
import functools
import json
import os
import re
import subprocess
import sys
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MEDIA = Path(os.environ.get("OL_MEDIA", "/tmp/ol-media"))
sys.path.insert(0, str(ROOT / "app"))


SONGS = {"1001": ("Rainy Night", 40), "1002": ("Second Song", 40), "1003": ("nothing like it", 40)}


def apple_row(i, port):
    n, secs = SONGS[i]
    return {"wrapperType": "track", "kind": "song", "trackId": int(i), "trackName": n, "artistName": "Test Singer", "collectionName": "Night Album", "trackNumber": int(i) - 1000,
            "trackCount": 3, "discNumber": 1, "discCount": 1, "releaseDate": "2024-05-06T07:00:00Z", "primaryGenreName": "Pop", "trackTimeMillis": secs * 1000 + 300,
            "artworkUrl100": f"http://127.0.0.1:{port}/apple/art/100x100bb.jpg"}


class Ranged(SimpleHTTPRequestHandler):
    mended, seen = False, []

    def apple(self):
        """Stands in for Apple's public catalogue: lookup, a playlist page and covers."""
        kind, port = "application/json", self.server.server_port
        if "/lookup" in self.path:
            ids = re.search(r"id=([\d,]+)", self.path)[1].split(",")
            rows = [{"wrapperType": "collection", "collectionId": 111}] + [apple_row(i, port) for i in SONGS] if ids == ["111"] else [apple_row(i, port) for i in ids if i in SONGS]
            data = json.dumps({"resultCount": len(rows), "results": rows}).encode()
        elif "/playlist/" in self.path:
            kind = "text/html"
            items = [{"contentDescriptor": {"kind": "song", "identifiers": {"storeAdamID": i}}} for i in ("1002", "1001", "1002")]
            data = ('<meta property="og:title" content="Rain &amp; Night on Apple Music"><script type="application/json" id="serialized-server-data">'
                    + json.dumps([{"data": {"sections": [{"items": items}]}}]) + "</script>").encode()
        else:
            kind, data = "image/jpeg", (MEDIA / "thumb-one.jpg").read_bytes()
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def log_message(self, *a):
        pass

    def do_GET(self):
        Ranged.seen.append(self.path)
        if self.path.startswith("/apple/"):
            return self.apple()
        p = Path(self.translate_path(re.sub(r"/(big|reel)-\w+", r"/\1", self.path)))
        if not p.is_file():
            return self.send_error(404)
        data, r = p.read_bytes(), None if "big-whole" in self.path else self.headers.get("Range")
        a, b = 0, len(data) - 1
        if r:
            m = re.match(r"bytes=(\d+)-(\d*)", r)
            a, b = int(m[1]), min(int(m[2] or b), b)
        self.send_response(206 if r else 200)
        self.send_header("Accept-Ranges", "bytes")
        if r:
            self.send_header("Content-Range", f"bytes {a}-{b}/{len(data)}")
        self.send_header("Content-Length", str(b - a + 1))
        self.end_headers()
        if "reel-breaks" in self.path and a > 12 << 20 and not Ranged.mended:
            return self.wfile.write(data[a:a + 1000])
        if "-slow" not in self.path:
            return self.wfile.write(data[a:b + 1])
        for i in range(a, b + 1, 1 << 18):  # 5 MB a second for each connection, like many sites
            self.wfile.write(data[i:min(b + 1, i + (1 << 18))])
            time.sleep(0.05)


@pytest.fixture(scope="session")
def env(tmp_path_factory):
    if sys.platform != "win32":  # on Windows, point OL_MEDIA at media made elsewhere
        subprocess.run(["bash", str(ROOT / "tests/make_media.sh"), str(MEDIA)], check=True, env={**os.environ, "PY": sys.executable})
    s = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Ranged, directory=str(MEDIA)))
    threading.Thread(target=s.serve_forever, daemon=True).start()
    os.environ.update(FAKE_BASE=f"http://127.0.0.1:{s.server_port}", XDG_CONFIG_HOME=str(ROOT / "tests/cfg"),
                      OL_HOME=str(tmp_path_factory.mktemp("home")), PYTHONPATH=str(ROOT / "app"), no_proxy="127.0.0.1")
    return s


def call(do, url, **kw):
    r = subprocess.run([sys.executable, "-m", "loader.engine"], input=json.dumps({"do": do, "url": url, "cfg": kw.pop("cfg", {}), **kw}) + "\n",
                       capture_output=True, encoding="utf-8", cwd=ROOT / "app")
    msgs = [json.loads(x) for x in r.stdout.splitlines()]
    assert msgs, r.stderr
    if msgs[-1]["ev"] == "error":
        msgs[-1]["log"] = r.stderr
    return msgs


def get(tmp, url="https://fake.test/clip", ok=True, **spec):
    m = call("download", url, spec=spec, folder=str(tmp / "out"), tmp=str(tmp / "t"), cfg=spec.pop("cfg", {}))
    if ok:
        assert m[-1]["ev"] == "result", m[-1]
        return m[-1]["value"]["files"]
    return m[-1]


def streams(p):
    r = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_format", "-show_chapters", p]))
    return {s["codec_type"]: s for s in r["streams"] if not s["disposition"]["attached_pic"]}, r


def test_probe(env):
    v = call("probe", "https://fake.test/clip")[-1]["value"]
    assert [q["q"] for q in v["qualities"]] == [2160, 1080, 720]
    assert v["qualities"][0]["hdr"] and not v["qualities"][0]["h264"] and v["qualities"][1]["h264"]
    assert v["audio"]["abr"] == 160 and v["subs"] == ["th"] and v["autoSubs"] == ["th", "en"] and len(v["chapters"]) == 2


def test_wave_follows_the_sound(env, tmp_path):
    p = MEDIA / "wave.wav"  # quiet, silent, loud: four seconds each. The upper half of the swing is cut to a half, as a real wave is never even
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "aevalsrc='(if(lt(t,4),0.2,if(lt(t,8),0,1)))*(max(0,sin(2764.6*t))*0.4+min(0,sin(2764.6*t))*0.8)':s=44100:d=12", str(p)], check=True)
    low, high, loud = call("wave", "", src={"url": f"{os.environ['FAKE_BASE']}/wave.wav", "duration": 12, "headers": {"X-Test": "1"}})[-1]["value"]
    assert len(low) == len(high) == len(loud) == 2400
    quiet, silent, full = slice(10, 790), slice(810, 1590), slice(1610, 2390)
    assert all(45 <= v <= 55 for v in low[quiet]) and max(low[silent] + high[silent] + loud[silent]) == 0 and min(low[full]) >= 240
    assert all(118 <= v <= 132 for v in high[full]), high[full][:9]
    assert all(128 <= v <= 152 for v in loud[full]), (min(loud[full]), max(loud[full]))  # the two halves together: 140
    v = call("probe", "https://fake.test/clip")[-1]["value"]
    assert v["_src"]["url"].endswith("/a.webm") and call("wave", "", src=v["_src"])[-1]["ev"] == "result"
    assert "_src" not in call("probe", "https://fake.test/long")[-1]["value"]  # two hours, and too large to read for a picture
    assert call("wave", "", src={**v["_src"], "url": v["_src"]["url"] + "x"})[-1]["ev"] == "error"


def test_tempo_and_wave_from_one_download(env):
    v = call("probe", "https://fake.test/beat")[-1]["value"]
    m = call("song", "", src=v["_src"], told=v["told"])
    assert [x["ev"] for x in m if x["ev"] in ("wave", "result")] == ["wave", "result"]
    drawn = next(x for x in m if x["ev"] == "wave")["value"]
    assert drawn == call("wave", "", src=v["_src"])[-1]["value"] and max(drawn[0] + drawn[1]) == 250


def test_the_sound_just_heard_is_not_fetched_again(env, tmp_path):
    """What came in to draw the wave is the very stream a download takes: it starts with a whole file, and the file is the same."""
    url, place = "https://fake.test/beat-sized", Path(os.environ["OL_HOME"]) / "data/sounds"
    v, md5 = call("probe", url)[-1]["value"], lambda f: subprocess.check_output(["ffmpeg", "-v", "error", "-i", f[0]["path"], "-map", "0:a:0", "-c", "copy", "-f", "md5", "-"])
    fresh = md5(get(tmp_path / "1", url, format="orig"))
    assert v["_src"]["url"].endswith("/beat.webm") and not place.exists()
    assert call("song", "", src=v["_src"], told=v["told"])[-1]["value"]["bpm"] == 128
    kept = list(place.iterdir())
    assert len(kept) == 1 and kept[0].read_bytes() == (MEDIA / "beat.webm").read_bytes()
    Ranged.seen.clear()
    assert call("wave", "", src=v["_src"])[-1]["ev"] == "result"
    assert md5(get(tmp_path / "2", url, format="orig")) == fresh and not [x for x in Ranged.seen if "beat" in x]
    kept[0].write_bytes(b"half")  # not whole: fetched as ever
    assert md5(get(tmp_path / "3", url, format="orig")) == fresh and [x for x in Ranged.seen if "beat.webm" in x]


def test_probe_playlist(env):
    v = call("probe", "https://fake.test/list", playlist=True)[-1]["value"]
    assert v["type"] == "playlist" and len(v["items"]) == 4 and v["items"][0]["title"] == "ตอนที่ 1"


def test_mp4_1080_is_untouched_h264(env, tmp_path):
    f = get(tmp_path, format="mp4", quality=1080)[0]
    s, r = streams(f["path"])
    assert s["video"]["codec_name"] == "h264" and s["video"]["height"] == 1080 and s["video"]["r_frame_rate"] == "30000/1001"
    assert s["video"]["avg_frame_rate"] == "30000/1001"
    assert s["audio"]["codec_name"] == "aac" and len(r["chapters"]) == 2
    md5 = lambda p: subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-map", "0:v:0", "-f", "md5", "-"])
    assert md5(f["path"]) == md5(str(MEDIA / "v1080.mp4"))
    assert Path(f["path"]).name == "ทดสอบ - เสียง-ภาพ '4K' 50% - ตอน.mp4"


def test_mp4_best_is_4k_h264_sdr_cfr(env, tmp_path):
    s, _ = streams(get(tmp_path, format="mp4", quality=0)[0]["path"])
    assert (s["video"]["codec_name"], s["video"]["height"], s["video"]["pix_fmt"]) == ("h264", 2160, "yuv420p")
    assert s["video"]["avg_frame_rate"] == "30000/1001"


@pytest.mark.parametrize("fmt,vc,ac", [("mov", "h264", "pcm_s24le"), ("prores", "prores", "pcm_s24le"), ("mkv", "vp9", "opus"), ("webm", "vp9", "opus")])
def test_video(env, tmp_path, fmt, vc, ac):
    f = get(tmp_path, format=fmt, quality=1080 if fmt in ("mov", "prores") else 0)[0]
    s, r = streams(f["path"])
    assert (s["video"]["codec_name"], s["audio"]["codec_name"]) == (vc, ac)
    assert abs(float(r["format"]["duration"]) - 12) < 0.2 and f["spec"]


@pytest.mark.parametrize("fmt,ac", [("wav", "pcm_s24le"), ("mp3", "mp3"), ("flac", "flac"), ("aiff", "pcm_s24be"), ("m4a", "aac"), ("opus", "opus")])
def test_audio(env, tmp_path, fmt, ac):
    f = get(tmp_path, format=fmt)[0]
    s, r = streams(f["path"])
    assert s["audio"]["codec_name"] == ac and "video" not in s and s["audio"]["sample_rate"] == "48000"
    assert abs(float(r["format"]["duration"]) - 12) < 0.1
    pics = [x for x in r["streams"] if x["disposition"]["attached_pic"]]
    if fmt in ("mp3", "m4a", "flac"):
        assert pics and pics[0]["width"] == pics[0]["height"]
        assert r["format"]["tags"].get("title") or r["format"]["tags"].get("TITLE")
    if fmt == "mp3":
        assert abs(int(s["audio"]["bit_rate"]) - 320000) < 1000


@pytest.mark.parametrize("fmt", ["mp4", "prores", "wav", "mp3", "opus"])
def test_section_is_exact(env, tmp_path, fmt):
    f = get(tmp_path, format=fmt, quality=1080, section=[2.5, 6.0])[0]
    _, r = streams(f["path"])
    assert abs(float(r["format"]["duration"]) - 3.5) < 0.08 and "[00.00.02-00.00.06]" in f["path"]


def test_codec_choices(env, tmp_path):
    vc = lambda **k: streams(get(tmp_path, quality=k.pop("quality", 1080), **k)[0]["path"])[0]
    s = vc(format="mp4", vcodec="hevc")
    assert s["video"]["codec_name"] == "hevc" and s["video"]["codec_tag_string"] == "hvc1"
    s = vc(format="mp4", vcodec="copy", quality=0)  # lossless merge
    assert (s["video"]["codec_name"], s["video"]["height"], s["audio"]["codec_name"]) == ("vp9", 2160, "opus")
    s = vc(format="mkv", vcodec="h264", acodec="flac", quality=720, fps=24)
    assert (s["video"]["codec_name"], s["audio"]["codec_name"], s["video"]["avg_frame_rate"]) == ("h264", "flac", "24000/1001")
    s = vc(format="mp4", vcodec="h264", vbit=3, quality=720, abit=192)
    assert s["audio"]["codec_name"] == "aac" and int(s["video"]["bit_rate"]) < 4_500_000
    s = vc(format="mkv", vid="136", aid="140")
    assert (s["video"]["height"], s["audio"]["codec_name"]) == (720, "aac")
    m = call("download", "https://fake.test/clip", spec=dict(format="mkv", vcodec="av1", quality=720), folder=str(tmp_path / "w"), tmp=str(tmp_path / "t"))
    assert "AV1" in m[-1]["value"]["warnings"][0]


def test_audio_choices(env, tmp_path):
    au = lambda **k: streams(get(tmp_path, **k)[0]["path"])
    s = au(format="wav", depth=16, rate=44100)[0]["audio"]
    assert (s["codec_name"], s["sample_rate"]) == ("pcm_s16le", "44100")
    assert au(format="wav", depth=32)[0]["audio"]["codec_name"] == "pcm_f32le"
    assert au(format="flac")[0]["audio"]["bits_per_raw_sample"] == "24"
    assert au(format="alac")[0]["audio"]["codec_name"] == "alac"
    assert au(format="ogg")[0]["audio"]["codec_name"] == "vorbis"
    f = get(tmp_path, format="orig")[0]
    assert f["path"].endswith(".opus")
    s, r = au(format="m4a", aid="140", tags={"title": "เพลง", "artist": "วง", "album": "อัลบั้ม"})
    assert r["format"]["tags"]["artist"] == "วง" and r["format"]["filename"].endswith("เพลง.m4a")


def test_other_sites_dash_and_hls(env, tmp_path):
    """Anything yt-dlp can read works, here through its generic reader."""
    b = os.environ["FAKE_BASE"]
    v = call("probe", f"{b}/dash/x.mpd")[-1]["value"]
    assert v["site"] == "Generic" and v["qualities"][0]["q"] == 720 and v["audio"]
    s, _ = streams(get(tmp_path, f"{b}/dash/x.mpd", format="mp4")[0]["path"])
    assert (s["video"]["codec_name"], s["audio"]["codec_name"]) == ("h264", "aac")
    s, _ = streams(get(tmp_path, f"{b}/hls/x.m3u8", format="mp3")[0]["path"])
    assert s["audio"]["codec_name"] == "mp3"
    s, _ = streams(get(tmp_path, f"{b}/true.flac", format="orig")[0]["path"])
    assert s["audio"]["codec_name"] == "flac"


def test_section_subs_shift(env, tmp_path):
    fs = get(tmp_path, format="wav", section=[2, 12], subs=["th"], cover=True)
    srt = next(Path(f["path"]) for f in fs if f["path"].endswith(".srt")).read_text("utf-8")
    assert srt.startswith("1\n00:00:00,000 --> 00:00:02,000\nสวัสดีครับ\n\n2\n00:00:02,000") and any(f["path"].endswith(".jpg") for f in fs)


def test_long_video_section_streams_directly(env, tmp_path):
    m = call("download", "https://fake.test/long", spec=dict(format="mp4", quality=1080, section=[3, 7]), folder=str(tmp_path / "o"), tmp=str(tmp_path / "t"))
    assert m[-1]["ev"] == "result", m[-1]
    assert not any(x.get("stage") == "download" for x in m)
    s, r = streams(m[-1]["value"]["files"][0]["path"])
    assert abs(float(r["format"]["duration"]) - 4) < 0.08 and s["audio"]


def test_full_disk_is_told_before_it_starts_and_only_then(env, tmp_path, monkeypatch):
    """What is asked for has to fit, not the hours of film around it."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text("import shutil\nfrom collections import namedtuple\nshutil.disk_usage = lambda p: namedtuple('U', 'total used free')(1, 1, 400 * 1024 * 1024)\n")
    monkeypatch.setenv("PYTHONPATH", f"{site}{os.pathsep}{os.environ.get('PYTHONPATH', '')}")
    ask = lambda **spec: call("download", "https://fake.test/long", spec=dict(format="mp4", quality=1080, **spec), folder=str(tmp_path / "o"), tmp=str(tmp_path / "t"))[-1]
    full = ask()
    assert (full["ev"], full["code"]) == ("error", "disk") and "GB" in full["msg"] and "\n" in full["msg"]
    assert ask(section=[3, 7])["ev"] == "result"


def test_split_chapters(env, tmp_path):
    fs = get(tmp_path, format="mp3", split=True)
    assert [Path(f["path"]).name for f in fs] == ["01 - เปิดเรื่อง.mp3", "02 - เนื้อหา.mp3"]
    assert abs(fs[1]["duration"] - 7) < 0.1


def test_extras(env, tmp_path):
    assert get(tmp_path, format="txt", subs=["th"])[0]["path"].endswith(".th.txt")
    assert get(tmp_path, format="srt", subs=["en"])[0]["path"].endswith(".en.srt")
    assert get(tmp_path, format="jpg")[0]["size"] > 500
    assert get(tmp_path, ok=False, format="srt", subs=["ja"])["code"] == "nosubs"


def test_never_overwrites(env, tmp_path):
    a = get(tmp_path, format="opus")[0]["path"]
    b = get(tmp_path, format="opus")[0]["path"]
    assert a != b and b.endswith(" (2).opus") and Path(a).exists()


def test_errors(env, tmp_path):
    assert call("probe", "https://fake.test/bot")[-1]["code"] == "bot"
    assert get(tmp_path, "https://fake.test/dead", ok=False, format="mp4")["code"] == "gone"


def test_no_leftovers(env, tmp_path):
    get(tmp_path, format="mp4", quality=720)
    assert not (tmp_path / "t").exists()


def test_backup_engine_works(env):
    """With yt-dlp broken, the copy shipped with the app takes over."""
    code = ("import sys;import loader.engine as e\n"
            "class B:\n def find_spec(s,n,p=None,t=None):\n  if n=='yt_dlp' and str(e.BACKUP_ENGINE) not in sys.path: raise ImportError('broken')\n"
            "sys.meta_path.insert(0,B());y=e.load_engine();print(y.version.__version__, y.__file__)")
    r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, cwd=ROOT / "app")
    assert "engine-backup" in r.stdout, r.stderr


def test_names():
    from loader.engine import clean_name
    assert clean_name("CON") == "_CON" and clean_name("a/b:c?") == "a-b -c" and clean_name("...") == "clip"
    assert len(clean_name("ก" * 300).encode()) <= 170


def test_colours_of_a_cover():
    from loader.tint import colours, paints, pixels, tint
    red = [(200, 30, 30)] * 900 + [(20, 60, 200)] * 500 + [(128, 128, 128)] * 200
    got = colours(red)
    assert [h // 60 for h, _ in got] == [0, 3], got  # the red first, then the blue
    assert colours([(90, 90, 90)] * 1600) == []  # a grey picture stays grey
    assert pixels(b"not a picture") == []
    got = paints(red)
    assert [round(c[3], 2) for c in got] == [0.56, 0.31, 0.12] and got[0][1] > 0.15 and got[1][2] < -0.15 and abs(got[2][1]) < 0.01  # each as it is, never mixed
    assert tint("http://127.0.0.1:9/none.jpg") == {"colours": [], "paints": []}  # no picture is no problem


def test_tint_only_for_known_covers(monkeypatch):
    from loader import server
    seen = []
    monkeypatch.setattr(server, "tint", lambda u: seen.append(u) or {"colours": [[10, 0.5]], "paints": []})
    app = server.App()
    assert app.api_tint("http://192.168.1.1/admin") == {"colours": [], "paints": []} and not seen
    app.pics.add("https://i.example/a.jpg")
    assert app.api_tint("https://i.example/a.jpg")["colours"] and app.api_tint("https://i.example/a.jpg")["colours"] and len(seen) == 1


def test_drag_only_hands_over_finished_files(monkeypatch, tmp_path):
    from loader import drag, server
    seen = []
    monkeypatch.setattr(drag, "start", lambda w, paths: seen.append(paths))
    app = server.App()
    here, gone = tmp_path / "a b.mp4", tmp_path / "gone.mp4"
    here.write_bytes(b"x")
    app.jobs.jobs.append({"id": "d1", "files": [{"path": str(here)}, {"path": str(gone)}], "folder": str(tmp_path), "status": "done"})
    assert app.api_drag("d1") == {"ok": False}  # no window of our own, nothing to drag from
    app.window = object()
    assert app.api_drag("d1") == {"ok": True} and seen == [[str(here)]]
    assert app.api_drag("nope") == {"ok": False}


# ---------------------------------------------------------------- making music

def sound(p):
    from loader import song
    return song.analyse(subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(song.RATE), "-f", "s16le", "-"]))


def notes(p):
    """How strongly each of the twelve notes sounds."""
    import numpy as np
    from loader import song
    x = np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", str(song.RATE), "-f", "s16le", "-"]), "<i2").astype("f4") / 32768
    return song.chroma(np, x)[0]


def first_hit(p):
    """When the first loud moment comes, in seconds."""
    import numpy as np
    x = np.abs(np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", p, "-ac", "1", "-ar", "8000", "-f", "s16le", "-"]), "<i2").astype(float))
    return float(np.nonzero(x > x.max() * 0.2)[0][0]) / 8000


def test_beat_is_heard_before_download(env):
    v = call("probe", "https://fake.test/beat")[-1]["value"]
    assert v["beat"] and v["told"] == {}
    k = call("song", "", src=v["_src"], told={})[-1]["value"]
    assert (k["bpm"], k["key"], k["steady"]) == (128, "F#m", True)
    beat = 60 / 128
    assert abs((k["first"] - 0.3 + beat / 2) % beat - beat / 2) < 0.012
    v = call("probe", "https://fake.test/beat-told")[-1]["value"]
    assert v["told"] == {"bpm": 128, "key": "F#m"}
    assert [x["beat"] for x in call("probe", "https://fake.test/beats", playlist=True)[-1]["value"]["items"]] == [True, True]
    assert not call("probe", "https://fake.test/clip")[-1]["value"]["beat"]


@pytest.mark.parametrize("fmt", ["wav", "mp3", "flac", "m4a", "aiff", "alac", "opus", "ogg", "orig"])
def test_beat_name_and_tags(env, tmp_path, fmt):
    import mutagen
    f = get(tmp_path, "https://fake.test/beat", format=fmt)[0]
    assert (f["bpm"], f["key"]) == (128, "F#m") and Path(f["path"]).stem.endswith("128 BPM F#m")
    t = mutagen.File(f["path"]).tags
    flat = {str(k).lower(): str(getattr(v, "text", v)) for k, v in dict(t).items()}
    assert any("128" in v for k, v in flat.items() if k in ("tbpm", "tmpo", "bpm")), flat
    assert any("F#m" in v for k, v in flat.items() if "key" in k), flat
    assert abs(float(streams(f["path"])[1]["format"]["duration"]) - 40) < 0.1


def test_beat_already_named_or_not_wanted(env, tmp_path):
    f = get(tmp_path, "https://fake.test/beat-told", format="mp3")[0]
    assert Path(f["path"]).stem == "Dark Trap Type Beat 128 BPM F# Minor"
    f = get(tmp_path, "https://fake.test/beat", format="mp3", song={"on": False})[0]
    assert "BPM" not in f["path"] and "bpm" not in f
    f = get(tmp_path, "https://fake.test/clip", format="mp3")[0]
    assert "BPM" not in f["path"] and "bpm" not in f


@pytest.mark.parametrize("plain", [False, True])
def test_beat_in_another_key_and_speed(env, tmp_path, plain, monkeypatch):
    from loader import engine
    monkeypatch.setattr(engine, "_rb", [False] if plain else [])
    monkeypatch.setattr(engine, "emit", lambda **k: None)
    src = str(MEDIA / "beat.webm")
    was = notes(src)
    for fmt, steps, speed, bpm in (("wav", 2, 1, 128), ("mp3", -3, 1, 128), ("m4a", 0, 0.75, 96), ("flac", 1, 1.25, 160), ("opus", 5, 1, 128)):
        out = tmp_path / f"o.{engine.F.FORMATS[fmt]['ext']}"
        engine.convert([src], {"format": fmt}, out, on_pct=lambda *a: None, song=(steps, speed, 0))
        got, now = sound(out), notes(out)
        assert max(range(12), key=lambda k: float((now[[(i + k) % 12 for i in range(12)]] * was).sum())) == steps % 12, fmt
        assert any(abs(got["bpm"] / bpm / m - 1) < 0.01 for m in (0.5, 1, 2)), (fmt, got)
        assert abs(engine.describe(out)["duration"] - 40 / speed) < 0.15
        out.unlink()


@pytest.mark.parametrize("fmt,extra,length", [("wav", {}, 39.7), ("mp3", {"shift": 2}, 39.7), ("wav", {"speed": 1.25}, 31.76)])
def test_beat_starts_on_the_beat(env, tmp_path, fmt, extra, length):
    f = get(tmp_path, "https://fake.test/beat", format=fmt, song={"align": True, **extra})[0]
    assert first_hit(f["path"]) < 0.03
    assert abs(f["duration"] - length) < 0.1
    if extra.get("shift"):
        assert f["key"] == "G#m" and "128 BPM G#m" in f["path"]
    if extra.get("speed"):
        assert f["bpm"] == 160


def test_beat_part_from_a_beat(env, tmp_path):
    """A part begins at the nearest beat before the chosen moment."""
    f = get(tmp_path, "https://fake.test/beat", format="wav", section=[10, 20], song={"align": True})[0]
    beat = 60 / 128
    start = 0.3 + (10.03 - 0.3) // beat * beat
    assert abs(f["duration"] - (20 - start)) < 0.03


def test_voice_and_music_apart(env, tmp_path, monkeypatch):
    """Named, tagged and tuned like the song itself, from the original sound."""
    monkeypatch.setenv("OL_NET", "0.5")
    f = get(tmp_path, "https://fake.test/beat", format="flac", stem="both", section=[10, 20])
    assert [Path(x["path"]).name for x in f] == [f"[FREE] Lo-fi Type Beat 'ฝนตก' ({n}) 128 BPM F#m [00.00.10-00.00.20].flac" for n in ("Instrumental", "Vocals")]
    assert all(x["bpm"] == 128 and x["key"] == "F#m" and abs(x["duration"] - 10) < 0.05 for x in f)
    tags = {k.lower(): v for k, v in streams(f[0]["path"])[1]["format"]["tags"].items()}
    assert tags["title"].endswith("(Instrumental)")


def test_music_alone_in_another_key(env, tmp_path, monkeypatch):
    monkeypatch.setenv("OL_NET", "0.5")
    f = get(tmp_path, "https://fake.test/beat", format="orig", stem="music")
    assert len(f) == 1 and f[0]["path"].endswith(".wav") and streams(f[0]["path"])[0]["audio"]["codec_name"] == "pcm_f32le"
    f = get(tmp_path / "2", "https://fake.test/beat", format="wav", stem="music", song={"shift": 2, "speed": 1.25})
    assert "(Instrumental) 160 BPM G#m" in f[0]["path"] and abs(f[0]["duration"] - 32) < 0.1


def test_parts_of_a_clip_without_the_voice(env, tmp_path, monkeypatch):
    monkeypatch.setenv("OL_NET", "0.5")
    f = get(tmp_path, "https://fake.test/beat", format="mp3", stem="both", split=True)
    assert len(f) == 4 and {re.search(r"\((\w+)\) 128", x["path"])[1] for x in f} == {"Instrumental", "Vocals"}


# ---------------------------------------------------------------- Apple Music links and search by name

APPLE = "https://music.apple.com/th/album/rainy-night/111?i=1001"


def test_apple_links():
    from loader import apple as A
    assert A.read_link(APPLE) == ("th", "song", "1001")
    assert A.read_link("https://music.apple.com/us/album/night/111") == ("us", "album", "111")
    assert A.read_link("https://music.apple.com/us/song/rainy-night/1001") == ("us", "song", "1001")
    assert A.read_link("https://itunes.apple.com/us/album/night/id111?i=1001") == ("us", "song", "1001")
    assert A.read_link("https://music.apple.com/th/playlist/x/pl.u-aZb0Nd") == ("th", "playlist", "pl.u-aZb0Nd")
    assert A.read_link("https://music.apple.com/th/artist/x/99")[1] is None
    assert A.is_link(APPLE) and not A.is_link("https://www.youtube.com/watch?v=music.apple.com")


def test_apple_score():
    from loader import apple as A
    t = {"name": "ฝนตก (feat. ใครสักคน)", "artist": "วงทดสอบ", "secs": 200}
    right = A.score(t, "ฝนตก - วงทดสอบ [Official Audio]", "วงทดสอบ", 201)
    assert right > 0.9
    assert A.score(t, "ฝนตก - วงทดสอบ (แสดงสด)", "วงทดสอบ", 201) < 0.7  # another version
    assert A.score(t, "ฝนตก - วงทดสอบ", "วงทดสอบ", 260) < 0.75  # a film around the song
    assert A.score(t, "คนละเพลง", "คนอื่น", 200) < 0.6


def test_apple_song(env, tmp_path):
    v = call("probe", APPLE)[-1]["value"]
    assert v["track"] == "Rainy Night" and v["artist"] == "Test Singer" and v["apple"]["sure"] and v["apple"]["found"] == "Rainy Night"
    f, = get(tmp_path, APPLE, format="mp3")
    assert Path(f["path"]).name == "Test Singer - Rainy Night.mp3"
    t = {k.lower(): x for k, x in json.loads(subprocess.run(["ffprobe", "-v", "error", "-of", "json", "-show_format", f["path"]], capture_output=True).stdout)["format"]["tags"].items()}
    assert t["title"] == "Rainy Night" and t["artist"] == "Test Singer" and t["album"] == "Night Album" and t["track"] == "1/3" and t["date"] == "2024" and t["genre"] == "Pop"


def test_apple_album_and_playlist(env, tmp_path):
    v = call("probe", "https://music.apple.com/us/album/night/111")[-1]["value"]
    assert v["type"] == "playlist" and v["title"] == "Night Album" and [i["title"] for i in v["items"]] == ["Rainy Night", "Second Song", "nothing like it"]
    p = call("probe", "https://embed.music.apple.com/us/playlist/rain/pl.u-abc")[-1]["value"]
    assert p["title"] == "Rain & Night" and [i["title"] for i in p["items"]] == ["Second Song", "Rainy Night"]
    m = call("download", v["items"][2]["url"], apple=v["items"][2]["apple"], spec={"format": "mp3"}, folder=str(tmp_path / "o"), tmp=str(tmp_path / "t"))[-1]
    assert m["ev"] == "error" and m["code"] == "nomatch"
    # the person picks the upload: the song's own names stay
    m = call("download", "https://fake.test/song-long", apple=v["items"][1]["apple"], spec={"format": "m4a"}, folder=str(tmp_path / "o"), tmp=str(tmp_path / "t"))[-1]
    assert Path(m["value"]["files"][0]["path"]).name == "Test Singer - Second Song.m4a"


def test_search(env):
    v = call("probe", "ytsearch15:rainy night")[-1]["value"]
    assert v["type"] == "playlist" and [i["url"] for i in v["items"]][-1] == "https://fake.test/song" and v["items"][0]["title"]


# ---------------------------------------------------------------- speed

def test_large_file_in_parts(env, tmp_path):
    md5 = lambda p: subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-f", "md5", "-"])
    took = {}
    for i, threads in (("big-slow", 8), ("big-slow", 1), ("big-whole", 8)):
        t = time.time()
        f = call("download", f"https://fake.test/{i}", spec={"format": "orig"}, folder=str(tmp_path / f"{i}{threads}"), tmp=str(tmp_path / "t"), cfg={"threads": threads})[-1]["value"]["files"][0]
        took[i, threads] = time.time() - t
        assert md5(f["path"]) == md5(MEDIA / "big.wav")
    assert took["big-slow", 8] < took["big-slow", 1] - 3, took


def test_download_uses_what_was_read(env, tmp_path):
    info = call("probe", "https://fake.test/clip")[-1]["value"]["_info"]
    go = lambda url, info, n: call("download", url, info=info, spec={"format": "mp4", "quality": 1080}, folder=str(tmp_path / n), tmp=str(tmp_path / f"t{n}"))[-1]
    assert go("https://fake.test/bot", info, "a")["ev"] == "result"  # that address alone would fail: the site is not asked again
    gone = json.loads(json.dumps(info).replace("/v1080.mp4", "/missing.mp4"))
    assert go("https://fake.test/clip", gone, "b")["ev"] == "result"  # addresses gone stale: read afresh


def test_reading_is_kept_in_memory_for_the_same_clip(monkeypatch):
    from loader import server
    app = server.App.__new__(server.App)
    app.settings, app.infos = {"cookies": "none"}, {("https://a/1", None, "none"): (time.time(), {"id": 1}), ("https://a/2", None, "none"): (time.time() - 1900, {"id": 2})}
    assert app.recall({"url": "https://a/1"}) == {"id": 1}
    assert app.recall({"url": "https://a/2"}) is None and app.recall({"url": "https://a/1", "apple": {"id": "9"}}) is None


def test_old_default_encoder_moves_to_automatic(monkeypatch, tmp_path):
    from loader import store
    monkeypatch.setattr(store, "DATA", tmp_path)
    p = tmp_path / "settings.json"
    p.write_text('{"encoder": "cpu", "threads": 4}')
    s = store.Settings()
    assert s["encoder"] == "auto" and s["threads"] == 4
    s.update({"encoder": "cpu"})
    assert store.Settings()["encoder"] == "cpu"  # chosen by hand: stays


def snr(a, b, rate=48000):
    """How far two sounds are apart, second by second: the worst one, in dB."""
    import numpy as np
    x, y = (np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-ac", "2", "-ar", str(rate), "-f", "f32le", "-"]), np.float32) for p in (a, b))
    n = min(len(x), len(y)) // (rate * 2) * rate * 2
    x, y = x[:n].reshape(-1, rate * 2), y[:n].reshape(-1, rate * 2)
    return float(min(10 * np.log10((x ** 2).sum(1) / ((x - y) ** 2).sum(1))))


def test_long_sound_side_by_side_has_no_seams(env, tmp_path):
    from loader import engine as E
    src = MEDIA / "talk200.webm"
    a = E.stream(E.ffprobe(src), "audio")
    E.aac_side_by_side(src, a, tmp_path / "s.aac", 320, [], [], 200, lambda p: None)
    one = tmp_path / "one.m4a"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(src), "-c:a", "aac", "-aac_coder", "fast", "-b:a", "320k", str(one)], check=True)
    E.convert([str(src)], {"format": "m4a"}, tmp_path / "all.m4a", on_pct=lambda *a: None)
    n = [sum(1 for _ in E.adts((tmp_path / f).read_bytes())) for f in ("s.aac", "sound.aac")]
    assert n[0] == n[1] and abs(n[0] - 200 * 48000 / 1024) < 3
    # as close to the source as one encoder gets, in every second, the seams at 60, 120 and 180 included, and starting on the same sample
    assert snr(src, tmp_path / "all.m4a") > snr(src, one) - 1.5


def test_picture_is_made_while_it_comes_in(env, tmp_path):
    m = call("download", "https://fake.test/reel-slow", spec={"format": "mp4"}, folder=str(tmp_path / "out"), tmp=str(tmp_path / "t"), cfg={"threads": 2})
    assert m[-1]["ev"] == "result", m[-1]
    assert [x["stage"] for x in m if x["ev"] == "stage"] == ["prepare", "download", "both", "finish"]
    s, r = streams(m[-1]["value"]["files"][0]["path"])
    assert s["video"]["codec_name"] == "h264" and s["video"]["nb_frames"] == "120" and s["audio"]["codec_name"] == "aac" and len(r["chapters"]) == 2


def test_break_while_it_comes_in(env, tmp_path):
    from threading import Timer
    Ranged.mended = False
    Timer(9, setattr, (Ranged, "mended", True)).start()
    m = call("download", "https://fake.test/reel-breaks", spec={"format": "mp4"}, folder=str(tmp_path / "out"), tmp=str(tmp_path / "t"))
    out = list((tmp_path / "out").iterdir()) if (tmp_path / "out").exists() else []
    if m[-1]["ev"] == "result":  # tried again until the rest came
        assert streams(m[-1]["value"]["files"][0]["path"])[0]["video"]["nb_frames"] == "120"
    else:  # or said so: never half a clip
        assert not out


def test_plain_file_is_read_to_know_it(env, tmp_path):
    v = call("probe", "https://fake.test/plain")[-1]["value"]
    assert [q["q"] for q in v["qualities"]] == [720] and v["qualities"][0]["h264"] and v["hasAudio"] and v["duration"] > 5
    s, _ = streams(get(tmp_path, "https://fake.test/plain", format="mp4")[0]["path"])
    assert s["video"]["codec_name"] == "h264" and s["audio"]["codec_name"] == "aac"
    assert streams(get(tmp_path, "https://fake.test/plain", format="mp3")[0]["path"])[0]["audio"]["codec_name"] == "mp3"


def test_plain_sound(env, tmp_path):
    v = call("probe", "https://fake.test/plain-song")[-1]["value"]
    assert not v["qualities"] and v["hasAudio"] and v["audio"]["codec"] == "aac"
    assert streams(get(tmp_path, "https://fake.test/plain-song", format="wav")[0]["path"])[0]["audio"]["codec_name"].startswith("pcm")


def test_heights_without_codecs(env, tmp_path):
    v = call("probe", "https://fake.test/untold")[-1]["value"]
    assert [q["q"] for q in v["qualities"]] == [1080, 720]  # the one that cannot be read is not offered
    assert streams(get(tmp_path, "https://fake.test/untold", format="mp4", quality=720)[0]["path"])[0]["video"]["height"] == 720


def test_says_why_there_is_nothing(env):
    assert call("probe", "https://fake.test/asks")[-1]["code"] == "bot"


# ---------------------------------------------------------------- loops, markers and shots of a link

def heard(url="https://fake.test/beat"):
    v = call("probe", url)[-1]["value"]
    return call("song", "", src=v["_src"], told=v["told"])[-1]["value"]


@pytest.mark.parametrize("fmt,more,bpm,key", [("wav", {}, 128, "F#m"), ("orig", {}, 128, "F#m"), ("flac", {"shift": 2, "speed": 0.75}, 96, "G#m")])
def test_loop_of_a_link(env, tmp_path, fmt, more, bpm, key):
    k = heard()
    ones = [t for t, p in zip(k["beats"], k["place"]) if p == 1]
    at = {"to": "resolve", "fps": "24", "at": [[t, p] for t, p in zip(k["beats"], k["place"])]}
    f = get(tmp_path, "https://fake.test/beat", format=fmt, section=[ones[2], ones[2] + 8 * 240 / 128], song={"on": True, "loop": 8, "know": k, "marks": at, **more})
    assert Path(f[0]["path"]).stem.endswith(f"loop 8 bars {bpm} BPM {key}") and Path(f[0]["path"]).suffix == (".flac" if fmt == "flac" else ".wav")
    assert abs(f[0]["duration"] - 8 * 240 / bpm) < 1e-4
    assert f[0]["bpm"] == bpm and f[0]["key"] == key
    edl = Path(f[1]["path"]).read_text("utf-8")
    assert f[1]["path"].endswith(".edl") and edl.count("|M:") == 32 and "01:00:00:00" in edl
    assert first_hit(f[0]["path"]) < 0.03


def test_loop_of_the_music_alone(env, tmp_path, monkeypatch):
    monkeypatch.setenv("OL_NET", "0.5")
    k = heard()
    one = [t for t, p in zip(k["beats"], k["place"]) if p == 1][4]
    f = get(tmp_path, "https://fake.test/beat", format="wav", stem="both", section=[one, one + 4 * 240 / 128], song={"on": True, "loop": 4, "know": k})
    assert [Path(x["path"]).name for x in f] == [f"[FREE] Lo-fi Type Beat 'ฝนตก' ({n}) loop 4 bars 128 BPM F#m.wav" for n in ("Instrumental", "Vocals")]
    assert all(abs(x["duration"] - 7.5) < 1e-4 for x in f)


def test_markers_beside_a_whole_song(env, tmp_path):
    k = heard()
    f = get(tmp_path, "https://fake.test/beat", format="mp3", song={"on": True, "know": k, "marks": {"to": "premiere", "fps": "25", "at": [[t, p, "F#m"] for t, p in zip(k["beats"], k["place"]) if p == 1]}})
    x = Path(f[1]["path"]).read_text("utf-8")
    assert x.startswith("<?xml") and x.count("<marker>") == sum(p == 1 for p in k["place"]) and Path(f[0]["path"]).name.split(" ")[0] in x.replace("%5B", "[").replace("%5D", "]")


CUTS = [97, 217, 278, 421, 509, 600]


def test_shots_are_seen_before_download(env, tmp_path):
    v = call("probe", "https://fake.test/cuts")[-1]["value"]
    assert v["_look"]["url"].endswith("cuts25.mp4")
    assert call("probe", "https://fake.test/cuts-same")[-1]["value"]["_look"]["url"].endswith("cuts50.mp4")
    m = call("shots", "", src=v["_look"], dest=str(tmp_path / "x.shots.jpg"))[-1]["value"]
    got = [f for f, s, _ in m["cuts"] if s >= 0.5]
    assert m["fps"] == "25/1" and len(got) == 5 and all(abs(a * 2 - b) <= 2 for a, b in zip(got, CUTS))
    assert (tmp_path / "x.shots.jpg").exists() and m["sheet"]["count"] == len(m["cuts"]) + 1


def long_is(p):
    return int(subprocess.check_output(["ffprobe", "-v", "error", "-count_frames", "-select_streams", "v", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", p]).split(b",")[0])


@pytest.mark.parametrize("auto", [False, True])
def test_shots_of_a_link(env, tmp_path, auto):
    """Chosen in the light copy, cut on the very frame of the best one."""
    edges = [0, *(round(x / 2) for x in CUTS)]
    shots = {"auto": True} if auto else {"cut": [[a, b] for a, b in zip(edges, edges[1:])], "fps": "25/1"}
    f = get(tmp_path, "https://fake.test/cuts", format="mp4", shots={**shots, "out": ["clips", "board", "list"]})
    clips = [x["path"] for x in f if " ช็อต/" in x["path"].replace("\\", "/")]
    assert [long_is(p) for p in clips] == [b - a for a, b in zip([0, *CUTS], CUTS)]
    names = [Path(x["path"]).name for x in f]
    assert names[:3] == ["คลิป cuts.mp4", "คลิป cuts ช็อต Premiere + DaVinci.xml", "คลิป cuts moodboard.jpg"]
    assert "%E0%B8%84%E0%B8%A5%E0%B8%B4%E0%B8%9B%20cuts.mp4" in Path(f[1]["path"]).read_text("utf-8")
