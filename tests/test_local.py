"""The converter, end to end: files as cameras, phones and editors leave them, through real workers."""
import json
import os
import re
import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
MEDIA = Path(os.environ.get("OL_MEDIA", "/tmp/ol-media"))
C = MEDIA / "conv"
sys.path.insert(0, str(ROOT / "app"))


@pytest.fixture(autouse=True)
def home(tmp_path, monkeypatch):
    monkeypatch.setenv("OL_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("PYTHONPATH", str(ROOT / "app"))


def make(tmp, srcs, spec, ok=True, **item):
    srcs = srcs if isinstance(srcs, list) else [srcs]
    req = {"do": "make", "srcs": [{"path": str(C / s), **item} for s in srcs], "spec": spec, "folder": str(tmp / "out"), "tmp": str(tmp / "work"), "cfg": {"encoder": "auto"}}
    p = subprocess.run([sys.executable, "-m", "loader.engine", "--light"], input=json.dumps(req) + "\n", capture_output=True, text=True, timeout=110)
    m = [json.loads(x) for x in p.stdout.splitlines()]
    assert m, p.stderr[-2000:]
    assert m[-1]["ev"] == ("result" if ok else "error"), (m[-1], p.stderr[-2000:])
    if not ok:
        return m[-1]
    assert not (tmp / "work").exists()
    f = m[-1]["value"]["files"][0]
    f["log"], f["warnings"] = p.stderr, m[-1]["value"]["warnings"]
    return f


def streams(path):
    i = json.loads(subprocess.check_output(["ffprobe", "-v", "error", "-of", "json", "-show_streams", "-show_format", str(path)]))
    v = next((s for s in i["streams"] if s["codec_type"] == "video" and not s["disposition"]["attached_pic"]), None)
    return v, [s for s in i["streams"] if s["codec_type"] == "audio"], i


def pixel(path, x, y, t=0):
    out = subprocess.check_output(["ffmpeg", "-v", "error", *(["-ss", str(t)] if t else []), "-i", str(path), "-frames:v", "1", "-vf", f"format=rgba,crop=1:1:{x}:{y}", "-f", "rawvideo", "-pix_fmt", "rgba", "-"])
    return tuple(out[:4])


def lufs(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(path), "-map", "0:a:0", "-af", "ebur128", "-f", "null", "-"], capture_output=True, text=True).stderr
    return float(r.rsplit("I:", 1)[1].split("LUFS")[0])


def frames(path):
    return int(subprocess.check_output(["ffprobe", "-v", "error", "-select_streams", "v:0", "-count_frames", "-show_entries", "stream=nb_read_frames", "-of", "csv=p=0", str(path)]).decode().strip().strip(","))


def test_look():
    from loader import local as L
    d = L.look(C / "cam.mov")
    assert (d["kind"], d["duration"], d["hasAudio"], d["title"]) == ("video", 6, True, "cam") and d["qualities"][0]["q"] == 1080 and d["qualities"][0]["fps"] == 25
    d = L.look(C / "phone.mp4")
    assert (d["qualities"][0]["w"], d["qualities"][0]["h"], d["qualities"][0]["q"]) == (720, 1280, 720)
    assert L.look(C / "hdr.mov")["qualities"][0]["hdr"] and L.look(C / "alpha.mov")["alpha"]
    d = L.look(C / "song.mp3")
    assert (d["kind"], d["track"], d["artist"]) == ("audio", "เพลงทดสอบ", "Tester") and d["thumb"] and not d["audio"]["lossless"]
    d = L.look(C / "deep.wav")
    assert (d["audio"]["depth"], d["audio"]["rate"], d["thumb"]) == (24, 96000, "")
    assert L.look(C / "photo.jpg")["kind"] == "image" and L.look(C / "logo.png")["alpha"]
    with pytest.raises(L.E.UserError):
        L.look(C / "broken.mp4")


def test_gather_takes_folders_in_order(tmp_path):
    from loader import local as L
    got = [p.name for p in L.gather([C / "card", C / "clip.mp4", C / "clip.mp4", C / "missing.mp4"])]
    assert got == ["A002.mp4", "A10.mp4", "C1.mp4", "clip.mp4"]


def test_pictures_of_a_clip(tmp_path):
    from loader import local as L
    assert L.thumb(C / "phone.mp4", tmp_path / "t.jpg") and streams(tmp_path / "t.jpg")[0]["height"] == 1280
    assert L.thumb(C / "song.mp3", tmp_path / "s.jpg") and L.thumb(C / "hdr.mov", tmp_path / "h.jpg") and not L.thumb(C / "deep.wav", tmp_path / "n.jpg")
    s = L.sheet(C / "phone.mp4", tmp_path / "sheet.jpg", 4, 720 / 1280)
    v = streams(tmp_path / "sheet.jpg")[0]
    assert s["count"] == 12 and v["width"] == s["cols"] * s["w"] and v["height"] == s["rows"] * s["h"] and s["h"] > s["w"]
    from loader import engine as E
    w = E.shape(C / "clip.mp4", 6)
    assert [len(x) for x in w] == [E.WAVE] * 3 and max(w[0] + w[1]) == 250


def test_nothing_is_made_anew_when_it_fits(tmp_path):
    f = make(tmp_path, "cam.mov", {"format": "mp4"})
    v, a, i = streams(f["path"])
    assert "-c:v copy" in f["log"] and v["codec_name"] == "h264" and len(a) == 1 and a[0]["codec_name"] == "aac" and i["format"]["tags"]["title"] == "Take 1" and Path(f["path"]).name == "cam.mp4"
    f = make(tmp_path, "clip.mp4", {"format": "mkv"})
    assert "-c:v copy" in f["log"] and streams(f["path"])[1][0]["codec_name"] == "aac"
    f = make(tmp_path, "cam.mov", {"format": "wav"})
    assert "-c:a copy" in f["log"] and streams(f["path"])[1][0]["codec_name"] == "pcm_s16le"
    f = make(tmp_path, "clip.mp4", {"format": "orig"})
    assert f["path"].endswith("clip.m4a") and "-c:a copy" in f["log"]


def test_for_editing(tmp_path):
    f = make(tmp_path, "cam.mov", {"format": "prores"})
    v, a, i = streams(f["path"])
    assert (v["codec_name"], v["profile"], len(a), a[0]["codec_name"], frames(f["path"])) == ("prores", "HQ", 2, "pcm_s16le", 150)
    assert "10:00:00:00" in json.dumps(i)
    f = make(tmp_path, "cam.mov", {"format": "proxy"})
    v, a, i = streams(f["path"])
    assert Path(f["path"]).name == "cam_Proxy.mov" and (v["profile"], v["height"], len(a)) == ("Proxy", 720, 2) and "10:00:00:00" in json.dumps(i)
    f = make(tmp_path, "cam.mov", {"format": "prores"}, section=[2, 4])
    v, a, i = streams(f["path"])
    assert "10:00:02:00" in json.dumps(i) and frames(f["path"]) == 50 and "[00.00.02-00.00.04]" in f["path"]


def test_see_through_stays_see_through(tmp_path):
    f = make(tmp_path, "alpha.mov", {"format": "prores"})
    assert streams(f["path"])[0]["pix_fmt"].startswith("yuva444p") and Path(f["path"]).name == "alpha ProRes.mov" or Path(f["path"]).name == "alpha.mov"
    assert pixel(f["path"], 10, 10)[3] < 5 and pixel(f["path"], 150, 120)[3] > 250
    f = make(tmp_path, "alpha.mov", {"format": "webm"})
    assert streams(f["path"])[0]["tags"].get("alpha_mode", streams(f["path"])[0]["tags"].get("ALPHA_MODE")) == "1"
    f = make(tmp_path, "logo.png", {"format": "webp"})
    assert pixel(f["path"], 10, 10)[3] == 0
    f = make(tmp_path, "logo.png", {"format": "jpg"})
    assert min(pixel(f["path"], 10, 10)[:3]) > 245 and pixel(f["path"], 150, 120)[1] > 200


def test_upright_phone_clip(tmp_path):
    f = make(tmp_path, "phone.mp4", {"format": "mp4", "quality": 480})
    v = streams(f["path"])[0]
    assert (v["width"], v["height"]) == (480, 854) and not v.get("side_data_list") and v["r_frame_rate"] == "30000/1001"
    f = make(tmp_path, "phone.mp4", {"format": "prores"})
    v = streams(f["path"])[0]
    assert (v["width"], v["height"]) == (720, 1280)


def test_hdr(tmp_path):
    v = streams(make(tmp_path, "hdr.mov", {"format": "mp4"})["path"])[0]
    assert (v["codec_name"], v["color_transfer"], v["pix_fmt"]) == ("h264", "bt709", "yuv420p")
    v = streams(make(tmp_path, "hdr.mov", {"format": "hevc", "quality": 480})["path"])[0]
    assert (v["codec_name"], v["color_transfer"], v["pix_fmt"], v["codec_tag_string"]) == ("hevc", "smpte2084", "yuv420p10le", "hvc1")


@pytest.mark.parametrize("fit,at,left,top", [("crop", [0, 0.5], None, None), ("blur", None, None, None), ("bars", None, None, 0)])
def test_shapes(tmp_path, fit, at, left, top):
    f = make(tmp_path, "clip.mp4", {"format": "mp4", "shape": "9:16", "fit": fit, "quality": 720}, **({"at": at} if at else {}))
    v = streams(f["path"])[0]
    assert (v["width"], v["height"]) == (720, 1280) and "9x16" in f["path"]
    p = pixel(f["path"], 360, 20, 1)
    assert (max(p[:3]) < 24) == (fit == "bars")


def test_drag_moves_the_crop(tmp_path):
    a = make(tmp_path, "photo.jpg", {"format": "png", "shape": "1:1"}, at=[0, 0.5])["path"]
    b = make(tmp_path, "photo.jpg", {"format": "png", "shape": "1:1"}, at=[1, 0.5])["path"]
    near = lambda p, q: all(abs(x - y) < 12 for x, y in zip(p[:3], q[:3]))
    assert near(pixel(a, 30, 800), pixel(C / "photo.jpg", 30, 800)) and near(pixel(b, 1570, 800), pixel(C / "photo.jpg", 2370, 800))


def test_a_given_size_is_kept(tmp_path):
    f = make(tmp_path, "clip.mp4", {"format": "mp4", "size": "mb", "mb": 1})
    v, a, i = streams(f["path"])
    assert 0.5e6 < f["size"] <= 1e6 and a and abs(float(i["format"]["duration"]) - 6) < 0.2
    f = make(tmp_path, "clip.mp4", {"format": "mp4", "size": "mb", "mb": 500})
    assert "-c:v copy" in f["log"]  # it fits already
    e = make(tmp_path, "clip.mp4", {"format": "mp4", "size": "mb", "mb": 0.05}, ok=False)
    assert e["code"] == "toosmall"
    f = make(tmp_path, "clip.mp4", {"format": "hevc", "size": "mb", "mb": 1})
    assert f["size"] <= 1e6 and streams(f["path"])[0]["codec_name"] == "hevc"


def test_smaller(tmp_path):
    f = make(tmp_path, "clip.mp4", {"format": "mp4", "size": "small"})
    assert "-crf 23" in f["log"] and streams(f["path"])[0]["height"] == 1080


def test_exact_cut_and_rate(tmp_path):
    f = make(tmp_path, "clip.mp4", {"format": "mp4"}, section=[1.4, 3.4])
    assert frames(f["path"]) == 50
    f = make(tmp_path, "phone.mp4", {"format": "mp4", "fps": 24})
    assert streams(f["path"])[0]["r_frame_rate"] == "24000/1001"


def test_sound(tmp_path):
    v, a, i = streams(make(tmp_path, "song.mp3", {"format": "wav"})["path"])
    assert (a[0]["codec_name"], a[0]["sample_rate"]) == ("pcm_s24le", "44100") and i["format"]["tags"]["title"] == "เพลงทดสอบ"
    f = make(tmp_path, "song.mp3", {"format": "m4a"})
    i = streams(f["path"])[2]
    assert any(s["disposition"]["attached_pic"] for s in i["streams"]) and i["format"]["tags"]["artist"] == "Tester"
    f = make(tmp_path, "deep.wav", {"format": "flac"})
    a = streams(f["path"])[1][0]
    assert (a["sample_rate"], a["bits_per_raw_sample"]) == ("96000", "24")
    f = make(tmp_path, "deep.wav", {"format": "mp3"}, tags={"title": "ใหม่"})
    assert streams(f["path"])[2]["format"]["tags"]["title"] == "ใหม่"
    assert make(tmp_path, "quiet.mp4", {"format": "mp3"}, ok=False)["code"] == "noaudio"


def test_loudness(tmp_path):
    f = make(tmp_path, "clip.mp4", {"format": "mp4", "loud": -14})
    assert abs(lufs(f["path"]) + 14) < 1 and "-c:v copy" in f["log"]
    f = make(tmp_path, "song.mp3", {"format": "wav", "loud": -16})
    assert abs(lufs(f["path"]) + 16) < 1 and streams(f["path"])[1][0]["sample_rate"] == "44100"
    f = make(tmp_path, "clip.mp4", {"format": "mp4", "mute": True})
    assert not streams(f["path"])[1]


def test_stills(tmp_path):
    v = streams(make(tmp_path, "clip.mp4", {"format": "gif", "fps": 12}, section=[1, 3])["path"])[0]
    assert v["codec_name"] == "gif" and v["height"] == 480 and int(v["nb_frames"]) == 24
    f = make(tmp_path, "clip.mp4", {"format": "jpg"}, section=[2, 6])
    assert streams(f["path"])[0]["width"] == 1920 and f["path"].endswith("clip.jpg")
    f = make(tmp_path, "photo.jpg", {"format": "webp", "quality": 720})
    assert streams(f["path"])[0]["height"] == 720


def test_join(tmp_path):
    f = make(tmp_path, ["clip.mp4", "clip.mp4"], {"format": "mp4"})
    assert "-f concat" in f["log"] and "libx264" not in f["log"] and frames(f["path"]) == 300 and Path(f["path"]).name == "clip รวม.mp4"
    f = make(tmp_path, ["clip.mp4", "phone.mp4", "quiet.mp4"], {"format": "mp4", "quality": 720})
    v, a, i = streams(f["path"])
    assert (v["width"], v["height"]) == (1280, 720) and abs(float(v["duration"]) - 13) < 0.2 and abs(float(a[0]["duration"]) - 13) < 0.2
    f = make(tmp_path, ["song.mp3", "deep.wav"], {"format": "mp3"})
    assert abs(f["duration"] - 13) < 0.2


@pytest.mark.parametrize("spec", [{"format": "wav"}, {"format": "mp4", "quality": 720, "shape": "9:16"}, {"format": "prores", "quality": 720}])
def test_join_of_many(tmp_path, monkeypatch, spec):
    """More files than are held open together: nothing at the seams, and no second encoding."""
    import numpy as np
    from loader import engine, local
    monkeypatch.setattr(engine, "_out", open(os.devnull, "w"))
    kind, runs, real = local.FORMATS[spec["format"]], [], engine.run_ffmpeg
    monkeypatch.setattr(engine, "run_ffmpeg", lambda args, *a, **k: (runs.append(list(map(str, args))), real(args, *a, **k)))
    names = ["deep.wav", "song.mp3", "deep.wav", "song.mp3", "deep.wav"] if spec["format"] == "wav" else ["clip.mp4", "quiet.mp4", "clip.mp4", "phone.mp4", "clip.mp4"]
    items = [{"path": str(C / n), "section": [0.5, 2]} for n in names]
    infos = [local.probe_full(x["path"]) for x in items]
    got = []
    for most in (99, 2):
        monkeypatch.setattr(local, "AT_ONCE", most)
        (tmp_path / str(most)).mkdir()
        seen = []
        out = local.join(items, infos, dict(spec), kind, tmp_path / str(most), False, lambda p, s="": seen.append(p), [])
        assert seen == sorted(seen) and not list(out.parent.glob("part-*"))
        pcm = np.frombuffer(subprocess.run(["ffmpeg", "-v", "error", "-i", str(out), "-map", "0:a", "-f", "f32le", "-ac", "2", "-ar", "48000", "-"], capture_output=True).stdout, "<f4")
        got.append((out, pcm))
    assert len(runs) == 1 + 3 + 1 and ("-c:v" not in runs[-1] or runs[-1][runs[-1].index("-c:v") + 1] == "copy")
    (one, a), (many, b) = got
    n = min(len(a), len(b))
    assert abs(len(a) - len(b)) < 48000 * 0.05 * 2 and n > 48000 * 7 * 2
    if spec["format"] == "wav":
        assert len(a) == len(b) and np.abs(a - b).max() < 1e-4
    else:
        assert frames(one) == frames(many)
        see = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(one), "-i", str(many), "-lavfi", "psnr", "-f", "null", "-"], capture_output=True, text=True).stderr
        m = re.search(r"min:(\S+)", see)[1]
        assert m == "inf" or float(m) > 38, m


def test_lut(tmp_path):
    cube = tmp_path / "it's a [look], ok.cube"
    cube.write_text("LUT_3D_SIZE 2\n" + "\n".join(f"{1 - r} {1 - g} {1 - b}" for b in (0, 1) for g in (0, 1) for r in (0, 1)) + "\n")
    f = make(tmp_path, "photo.jpg", {"format": "png", "lut": str(cube)})
    a, b = pixel(C / "photo.jpg", 1200, 200), pixel(f["path"], 1200, 200)
    assert all(abs(255 - x - y) < 12 for x, y in zip(a[:3], b[:3]))


def test_timecode():
    from loader.local import later
    assert later("10:00:00:00", 2.5, "25/1") == "10:00:02:12" and later("00:00:59;28", 0.1, "30000/1001") == "00:01:00;03" and later("bad", 1, "25/1") is None
    assert later("00:09:59;29", 0.034, "30000/1001") == "00:10:00;00"


def test_never_overwrites(tmp_path):
    (tmp_path / "out").mkdir()
    (tmp_path / "out/cam.mov").write_text("mine")
    f = make(tmp_path, "cam.mov", {"format": "prores"})
    assert Path(f["path"]).name == "cam ProRes.mov" and (tmp_path / "out/cam.mov").read_text() == "mine"
    f = make(tmp_path, "cam.mov", {"format": "prores"})
    assert Path(f["path"]).name == "cam ProRes (2).mov"


def test_errors(tmp_path):
    assert make(tmp_path, "nowhere.mp4", {"format": "mp4"}, ok=False)["code"] == "gone"
    assert make(tmp_path, "broken.mp4", {"format": "mp4"}, ok=False)["code"] == "unread"
    assert make(tmp_path, "song.mp3", {"format": "mp4"}, ok=False)["code"] == "novideo"


def test_app_reads_converts_and_serves(tmp_path, monkeypatch):
    """The window's side of it: read, look, convert, list."""
    import urllib.error
    import urllib.request
    port = 18000 + os.getpid() % 2000
    p = subprocess.Popen([sys.executable, "-m", "loader"], env={**os.environ, "OL_HEADLESS": "1", "OL_PORT": str(port), "no_proxy": "127.0.0.1"}, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, cwd=ROOT / "app")
    try:
        inst = tmp_path / "home"
        for _ in range(100):
            if hits := list(inst.rglob("instance.json")):
                break
            time.sleep(0.1)
        time.sleep(0.3)
        i = json.loads(hits[0].read_text("utf-8"))
        base = f"http://127.0.0.1:{i['port']}"
        call = lambda ep, **k: json.load(urllib.request.urlopen(urllib.request.Request(f"{base}/api/{ep}", json.dumps(k).encode(), {"X-Token": i["token"]}), timeout=60))
        work = tmp_path / "in"
        work.mkdir()
        for n in ("clip.mp4", "song.mp3", "broken.mp4"):
            (work / n).write_bytes((C / n).read_bytes())
        got = call("local", paths=[str(work)])["files"]
        by = {f["name"]: f for f in got}
        assert by["broken.mp4"]["error"]["code"] == "unread" and by["clip.mp4"]["kind"] == "video"
        clip = by["clip.mp4"]
        sheet = call("frames", id=clip["id"])["sheet"]
        assert sheet["count"] == 18
        get = lambda what, key=i["token"], **h: urllib.request.urlopen(urllib.request.Request(f"{base}/media/{clip['id']}/{what}?k={key}", headers=h), timeout=30)
        assert get("thumb.jpg").headers["Content-Type"] == "image/jpeg" and get("sheet.jpg").status == 200
        r = get("file", Range="bytes=100-199")
        assert r.status == 206 and len(r.read()) == 100
        for bad in (("file", "wrong"), ("other", i["token"])):
            with pytest.raises(urllib.error.HTTPError):
                get(*bad)
        for n in ("song.mp3", "clip.mp4"):  # a video has a sound to show as well
            assert by[n]["wave"] and [len(x) for x in call("wave", url=by[n]["url"])["peaks"]] == [2400] * 3
        ids = call("convert", items=[{"id": clip["id"]}, {"id": by["song.mp3"]["id"]}], spec={"format": "wav"})["added"]
        for _ in range(150):
            jobs = [j for j in call("state")["jobs"] if j["id"] in ids]
            if all(j["status"] in ("done", "error") for j in jobs):
                break
            time.sleep(0.2)
        assert [j["status"] for j in jobs] == ["done", "done"], jobs
        assert sorted(x.name for x in work.iterdir()) == ["broken.mp4", "clip.mp4", "clip.wav", "song.mp3", "song.wav"]
        assert [f["name"] for f in call("local", job=ids[0])["files"]] == ["clip.mp4"] and [f["name"] for f in call("local", job=ids[0], made=True)["files"]] == ["clip.wav"]
    finally:
        p.terminate()
        p.wait(10)


def test_strip_of_frames(tmp_path):
    """The pictures under a clip: near enough at once, exact when asked, from a file whose only whole picture is its first."""
    from loader import local
    src = tmp_path / "one-key.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=black:s=320x180:r=25:d=6[a];color=white:s=320x180:r=25:d=6[b];[a][b]overlay=x='-320+t*50'", "-c:v", "libx264", "-g", "999", "-pix_fmt", "yuv420p", str(src)], check=True)
    for exact in (False, True):
        s = local.sheet(src, tmp_path / f"{exact}.jpg", 6.0, 320 / 180, exact)
        assert (s["count"], s["cols"], s["rows"]) == (18, 10, 2) and (tmp_path / f"{exact}.jpg").exists()
    x, y = 6 * s["w"], s["h"] + s["h"] // 2  # the 17th, at about 5.5 s: white well past the middle
    if pixel(tmp_path / "True.jpg", x + s["w"] // 2, y)[0] < 200:
        raise AssertionError("the exact sheet does not show the moment")


def test_long_clip_keeps_what_it_says_about_itself(tmp_path):
    """Three minutes and more take another road for the sound: date, place and names must come along on it too."""
    src = tmp_path / "long.mov"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=128x72:r=5", "-f", "lavfi", "-i", "sine=r=48000", "-t", "184", "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", "-c:a", "pcm_s16le",
                    "-metadata", "creation_time=2025-03-04T05:06:07Z", "-metadata", "title=Old", "-metadata", "artist=Someone", str(src)], check=True)
    f = make(tmp_path, str(src), {"format": "mp4"}, tags={"title": "New = name"})
    v, a, i = streams(f["path"])
    t = i["format"]["tags"]
    assert v["codec_name"] == "h264" and a[0]["codec_name"] == "aac" and abs(float(i["format"]["duration"]) - 184) < 0.2
    assert t["title"] == "New = name" and t["artist"] == "Someone" and t["creation_time"].startswith("2025-03-04")


def test_window_button_follows_the_window(monkeypatch):
    from loader import frame, server
    app, sent, big = server.App(), [], [False]
    monkeypatch.setattr(app.bus, "send", lambda k, v: sent.append((k, v)))
    monkeypatch.setattr(frame, "state", lambda w: {"big": big[0]})
    app.framed(), app.framed()
    big[0] = True
    app.framed()
    assert [x for x in sent if x[0] == "frame"] == [("frame", {"big": False}), ("frame", {"big": True})]


def test_page_always_hears_about_dropped_files(monkeypatch):
    from loader import server
    app, sent = server.App(), []
    monkeypatch.setattr(app.bus, "send", lambda k, v: sent.append((k, v)))
    monkeypatch.setattr(app, "local", lambda paths: 1 / 0)
    app.dropped(["x"])
    assert ("files", []) in sent


def test_engine_is_not_replaced_under_another_download(monkeypatch):
    from loader import server
    app, ran = server.App(), []
    monkeypatch.setattr(app.jobs.updater, "run", lambda: ran.append(1) or True)
    job = lambda n, **k: {"id": n, "url": "u", "title": n, "folder": "", "files": [], "status": "running", "stage": "", "pct": 0, "tries": 0, "spec": {"format": "mp4"}, **k}
    a, b = job("a"), job("b")
    app.jobs.jobs[:] = [a, b]
    bad = {"code": "blocked", "msg": "x", "detail": ""}
    app.jobs._finish(a, None, bad)
    assert not ran and a["status"] == "queued"
    b.update(srcs=[1])  # a local conversion does not use it
    a.update(status="running", tries=0)
    app.jobs._finish(a, None, bad)
    assert ran and a["status"] == "queued"


def test_daily_check_outlives_a_failure(monkeypatch):
    from loader import server, updater
    up, naps = server.App().updater, []

    def nap(s):
        naps.append(s)
        if len(naps) == 3:
            raise SystemExit
    monkeypatch.setattr(updater.time, "sleep", nap)
    monkeypatch.setattr(up, "ensure_ffmpeg", lambda: 1 / 0)
    with pytest.raises(SystemExit):
        up.daily(lambda: True)
    assert len(naps) == 3


def test_title_bar_colour():
    from loader import frame
    v = frame.win_values("#0f2c4a", True)
    assert v[35] == v[34] == 0x4A2C0F and v[20] == 1 and v[36] == 0xFFFFFF  # blue first
    assert frame.win_values("#f1f1f3", False)[20] == 0
    for bad in ("red", "#12345", "#12345g", "#1234567"):
        with pytest.raises(ValueError):
            frame.rgb(bad)
    assert frame.is_dark("dark") and not frame.is_dark("light") and frame.is_dark("system") in (True, False)


def test_window_frame(tmp_path):
    from loader import frame
    seen = []

    class Exe:
        FrameTake = staticmethod(lambda h: seen.append(("take", h)) or 1)
        FrameBig = staticmethod(lambda h: 1)
        FrameDo = staticmethod(lambda h, n: seen.append((h, n)) or 1)

    class Chrome:
        def __init__(self, form):
            self.form = form

        def on_webview_ready(self, sender, args):
            seen.append(sender.CoreWebView2.Settings.IsNonClientRegionSupportEnabled)

    class Any:
        def __init__(self, **k):
            self.__dict__.update(k)
    w = Any()
    assert frame.state(w) is None and frame.do(w, "min") is False  # the system's own bar
    old, frame._own = frame._own, lambda: Exe
    try:
        frame.take_over(w, Chrome)
    finally:
        frame._own = old
    c = Chrome(Any(Handle=Any(ToInt64=lambda: 7)))
    c.on_webview_ready(Any(CoreWebView2=Any(Settings=Any())), Any(IsSuccess=True))
    assert seen == [("take", 7), True] and frame.state(w) == {"big": True}  # asked for before the page is
    assert frame.do(w, "close") and seen[-1] == (7, 7)
    c_numbers = (Path(__file__).parent.parent / "build/windows/frame.c")
    if c_numbers.exists():
        names = re.search(r"enum { MOVE = 1, (.*?) }", c_numbers.read_text()).group(1).split(", ")
        assert len(names) + 1 == len(frame.DOES) == max(frame.DOES.values())


def numbers(path, start=0.0, seconds=None):
    import numpy as np
    cut = ["-ss", str(start), *(["-t", str(seconds)] if seconds else [])]
    return np.frombuffer(subprocess.check_output(["ffmpeg", "-v", "error", *cut, "-i", str(path), "-ac", "2", "-f", "f32le", "-"]), "<f4").reshape(-1, 2)


def song(tmp, rate, seconds, loud=0.3, tags=()):
    f = tmp / f"song{rate}.wav"
    subprocess.check_call(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", f"aevalsrc={loud}*sin(2*PI*(200+40*t)*t)+{loud}*sin(2*PI*3000*t)*sin(PI*t)|{loud}*sin(2*PI*330*t):s={rate}:d={seconds}", *tags, "-c:a", "pcm_f32le", str(f)])
    return f


@pytest.mark.parametrize("rate,seconds", [(48000, 40.3), (44100, 25), (96000, 13.7), (22050, 5)])
def test_stems_fit_the_song(tmp_path, monkeypatch, rate, seconds):
    """Each part to the sample: as long as the song, in its place, no seam between the pieces, together the song again."""
    import numpy as np
    monkeypatch.setenv("OL_NET", "0.25")
    src = song(tmp_path, rate, seconds)
    a = make(tmp_path, src, {"format": "wav", "stem": "both", "depth": 32})
    files = sorted((tmp_path / "out").iterdir())
    assert [f.name for f in files] == [f"song{rate} (Instrumental).wav", f"song{rate} (Vocals).wav"], a
    x, music, voice = numbers(src), numbers(files[0]), numbers(files[1])
    assert x.shape == music.shape == voice.shape
    assert streams(files[0])[1][0]["sample_rate"] == str(rate)
    assert np.abs(music + voice - x).max() < 1e-5
    assert np.abs(voice - x / 4)[50:-50].max() < 0.004


def test_stem_of_a_part_with_tags(tmp_path, monkeypatch):
    import numpy as np
    monkeypatch.setenv("OL_NET", "0.5")
    src = song(tmp_path, 44100, 30, tags=("-metadata", "title=Rain", "-metadata", "artist=Fon"))
    flac = tmp_path / "rain.flac"
    subprocess.check_call(["ffmpeg", "-v", "error", "-i", str(src), "-c:a", "flac", "-sample_fmt", "s32", str(flac)])
    r = make(tmp_path, flac, {"format": "flac", "stem": "music"}, section=[10, 24])
    assert Path(r["path"]).name == "rain (Instrumental) [00.00.10-00.00.24].flac"
    tags = {k.lower(): v for k, v in streams(r["path"])[2]["format"]["tags"].items()}
    assert tags["title"] == "Rain (Instrumental)" and tags["artist"] == "Fon"
    x, y = numbers(flac, 10, 14), numbers(r["path"])
    assert x.shape == y.shape and np.abs(y - x / 2)[50:-50].max() < 0.004


def test_stem_too_loud_is_turned_down_not_cut(tmp_path, monkeypatch):
    import numpy as np
    monkeypatch.setenv("OL_NET", "0")
    src = song(tmp_path, 44100, 15, loud=0.9)
    x = numbers(src)
    assert np.abs(x).max() > 1.2
    y = numbers(make(tmp_path, src, {"format": "wav", "stem": "music"})["path"])
    by = np.abs(x).max() / 0.999
    assert np.abs(y).max() <= 1 and np.abs(y * by - x).max() < 1e-4


def test_stem_for_every_sound_format(tmp_path, monkeypatch):
    monkeypatch.setenv("OL_NET", "0.5")
    src = song(tmp_path, 48000, 6)
    for f, codec in {"mp3": "mp3", "m4a": "aac", "opus": "opus", "ogg": "vorbis", "alac": "alac", "aiff": "pcm_s24be", "orig": "pcm_f32le"}.items():
        r = make(tmp_path, src, {"format": f, "stem": "voice"})
        assert streams(r["path"])[1][0]["codec_name"] == codec and abs(r["duration"] - 6) < 0.1 and "(Vocals)" in r["path"]


@pytest.mark.parametrize("best", [False, True])
def test_every_part_of_a_song(tmp_path, monkeypatch, best):
    """Five files, each in its place, in the pieces Meta's networks want; voice, bass, drums and the others are the song again."""
    import numpy as np
    monkeypatch.setenv("OL_NET", "0.2")
    src = song(tmp_path, 48000, 31)
    make(tmp_path, src, {"format": "wav", "stem": "drums+music+other+bass+voice", "depth": 32, "best": best})
    files = sorted((tmp_path / "out").iterdir())
    assert [f.name for f in files] == [f"song48000 ({n}).wav" for n in ("Bass", "Drums", "Instrumental", "Other", "Vocals")]
    x = numbers(src)
    for f, part in zip(files, (0.2, 0.2, 0.8, 0.4, 0.2)):
        y = numbers(f)
        assert y.shape == x.shape and np.abs(y - x * part)[50:-50].max() < 0.004


def test_parts_found_once_are_not_looked_for_again(tmp_path, monkeypatch):
    """Other parts, another kind of file, another loudness: the same sound to the bit, and only what is new costs time."""
    monkeypatch.setenv("OL_NET", "0.3")
    src, files = song(tmp_path, 48000, 31), {}
    for home, asks in (("a", ["drums+music", "bass+other+voice"]), ("b", ["bass+other+voice"])):
        monkeypatch.setenv("OL_HOME", str(tmp_path / home))
        for k, stem in enumerate(asks):
            r = make(tmp_path / f"{home}{k}", src, {"format": "wav", "stem": stem, "depth": 32})
            files[home + str(k)], said = {f.name: f.read_bytes() for f in (tmp_path / f"{home}{k}/out").iterdir()}, r["log"]
            assert ("voice+drums known already" in said) is (home + str(k) == "a1"), said
    assert files["a1"] == files["b0"] and len(files["a1"]) == 3
    kept = sorted(x.name.split("-")[1] for x in (tmp_path / "a/data/kept").iterdir())
    assert kept == ["bass", "drums", "voice"]
    monkeypatch.setenv("OL_NET", "0.4")  # another network answers for itself
    assert "known already" not in make(tmp_path / "c", src, {"format": "wav", "stem": "voice"})["log"]
    monkeypatch.setenv("OL_NET", "0.3")
    assert "known already" not in make(tmp_path / "d", src, {"format": "wav", "stem": "voice"}, section=[2, 20])["log"]


def test_what_is_kept_has_a_limit(tmp_path, monkeypatch):
    from loader import separate, sounds
    for what, limit in ((separate.Kept, "MOST"), (sounds, "MOST")):
        d = tmp_path / what.__name__
        d.mkdir()
        monkeypatch.setattr(what, "PLACE", d)
        monkeypatch.setattr(what, limit, 250)
        for i, age in enumerate((0, 100, 200, 90000)):
            (d / str(i)).write_bytes(b"x" * 100)
            os.utime(d / str(i), (time.time() - age,) * 2)
        what.tidy()
        assert sorted(x.name for x in d.iterdir()) == ["0", "1"]
        monkeypatch.setattr(what, limit, 1e9)
        os.utime(d / "1", (1, 1))
        what.tidy()
        assert [x.name for x in d.iterdir()] == ["0"]


def test_separator_answers_without_its_engine():
    from loader import separate as P
    said = P.about()
    assert said["best"] and set(said["plans"]) == {"voice", "bass", "drums", "voice+bass", "voice+drums", "bass+drums", "voice+bass+drums"}
    assert said["plans"]["voice"]["net"] == "polar" and said["plans"]["bass"]["net"] == "small" and all(not p["ready"] and p["size"] > 1e8 for p in said["plans"].values())
    assert len(json.loads((P.NET / "trial.json").read_text())) == 1150
    x = P.trial()
    import numpy as np
    z, _ = P.spectrum(x)
    assert np.abs(P.sound(z) - x)[:, 100:-100].max() < 1e-4
    from loader import fission as F
    assert np.abs(F.sound(F.spectrum(x[:, :F.N])) - x[:, :F.N]).max() < 1e-4


def test_the_trial_is_a_song_with_a_voice_in_it():
    """What is compared has to be heard: next to silence any card would look wrong, and a dead one right."""
    import numpy as np
    from loader import fission as F
    from loader import separate as P
    x, known = F.trial(), json.loads((P.NET / "trial-fission.json").read_text())
    assert x.shape == (2, F.N) and np.abs(x).max() < 1.5
    for net in ("small", "large"):
        assert all(max(known[net][p]) > 0.3 * P.loud(x).max() for p in ("voice", "bass", "drums"))


def test_what_each_computer_uses(tmp_path, monkeypatch):
    from loader import separate as P
    monkeypatch.setattr(P, "STATE", tmp_path / "state.json")

    def has(ways, gb):
        monkeypatch.setattr(P, "ways", lambda: ways)
        monkeypatch.setattr(P, "memory", lambda: gb * P.GB)
        return [[x[:2] for x in P.plan(parts, best)] for parts, best in ((["music"], False), (["voice"], True), (["bass"], False), (["drums"], True))]
    win, mac = [("card", "win"), ("cpu", "win")], [("mlx", "mlx"), ("cpu", "arm")]
    polar = [("polar", "card"), ("polar", "cpu")]
    assert has(win, 0.1) == [polar, polar, [("small", "cpu")], [("small", "cpu")]]
    small = [("small", "card"), ("small", "cpu")]
    assert has(win, 6) == [[small[0], *polar]] * 2 + [small] * 2
    assert has(win, 24) == [[small[0], *polar], [("large", "card"), small[0], *polar], small, [("large", "card"), *small]]
    assert has(mac, 8)[1][0] == ("small", "mlx") and has(mac, 16)[1][0] == ("large", "mlx") and has([("cpu", "intel")], 64)[1] == [("polar", "cpu")]
    (tmp_path / "state.json").write_text('{"way": "card", "pace": 6.0}')  # from version 2.6
    assert P.state() == {"polar/card": 0.5}
    P.keep(**{"bad small/card": time.time()})  # 2.7.1 turned good cards away: they are tried again
    assert has(win, 24)[0] == [small[0], *polar]
    P.keep(**{"failed small/card": time.time()})
    assert has(win, 24)[0] == polar
    P.keep(**{"failed small/card": time.time() - 15 * 86400, "large/card": 0.1})
    assert has(win, 24)[0][0] == ("small", "card") and P.turns(0.1) == 3 and P.turns(1) == P.turns(None) == 1
    plan = P.about()["plans"]["best:voice+bass"]
    assert plan["net"] == "large" and abs(plan["pace"] - 0.6) < 1e-9 and not plan["ready"] and plan["size"] > 1.9e9


def test_a_big_download_goes_on_where_it_stopped(tmp_path):
    import hashlib
    from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
    from loader.ffmpeg_setup import _fetch
    data, asked = os.urandom(300_000), []

    class Site(BaseHTTPRequestHandler):
        def do_GET(self):
            at = int((self.headers.get("Range") or "bytes=0-")[6:-1])
            asked.append(at)
            if at >= len(data):
                return self.send_error(416)
            self.send_response(206 if at else 200)
            self.send_header("Content-Length", str(len(data) - at))
            self.end_headers()
            self.wfile.write(data[at:at + 100_000] if len(asked) == 1 else data[at:])

        def log_message(self, *a):
            pass
    site = ThreadingHTTPServer(("127.0.0.1", 0), Site)
    threading.Thread(target=site.serve_forever, daemon=True).start()
    url, sha, to = f"http://127.0.0.1:{site.server_port}/x", hashlib.sha256(data).hexdigest(), tmp_path / "x"
    to.write_bytes(data[:50_000])
    told = []
    _fetch(url, sha, to, told.append, resume=True)
    assert to.read_bytes() == data and asked[0] == 50_000 and told[-1] == 100
    n = len(asked)
    _fetch(url, sha, to, told.append, resume=True)
    assert n > 1 and len(asked) == n  # whole already: nothing is asked
    to.write_bytes(b"?" * 50_000)  # somebody else's beginning
    _fetch(url, sha, to, told.append, resume=True)
    assert to.read_bytes() == data
    site.shutdown()


@pytest.mark.parametrize("best", [False, True])
def test_another_way_takes_over(tmp_path, monkeypatch, best):
    """The graphics card gives up in the middle: the song still comes out whole, and the page hears of it."""
    import numpy as np
    from loader import separate as P
    said, warn = [], []

    def singer(net, way, lib, parts):
        said.append((net, way))
        left = [2]

        def run(x):
            left[0] -= 1
            if way == "card" and left[0] < 0:
                raise RuntimeError("device removed")
            return np.stack([x * 0.25] * len(parts))
        return run
    monkeypatch.delenv("OL_NET", raising=False)
    monkeypatch.setattr(P, "HERE", tmp_path / "sep")
    monkeypatch.setattr(P.Kept, "PLACE", tmp_path / "kept")
    monkeypatch.setattr(P, "STATE", tmp_path / "sep/state.json")
    monkeypatch.setattr(P, "memory", lambda: 24 * P.GB)
    monkeypatch.setattr(P, "ways", lambda: [("card", "win"), ("cpu", "win")])
    monkeypatch.setattr(P, "singer", singer)
    monkeypatch.setattr(P, "fetch", lambda *a: "lib")
    monkeypatch.setattr(P, "measure", lambda *a: 0.5)
    monkeypatch.setattr(P, "fitting", lambda todo, parts: (todo, 0))  # whatever this drive has left
    src = song(tmp_path, 44100, 45)
    r = P.separate(src, {"index": 0, "sample_rate": "44100"}, 45, ["voice"], tmp_path, lambda *a: None, lambda s: None, best=best, warn=warn)
    x, v = numbers(src), numbers(r["voice"])
    assert P.state() == {"polar/cpu": P.state()["polar/cpu"], "few small/card": False, **({"few large/card": False} if best else {})}
    assert said == [("large", "card")] * best + [("small", "card"), ("polar", "card"), ("polar", "cpu")] and len(warn) == best
    assert x.shape == v.shape and np.abs(v - x / 4)[50:-50].max() < 0.004


def test_each_card_is_asked_once_about_fewer_steps(tmp_path, monkeypatch):
    """Quicker graphs are used only where they gave the same sound and really were quicker; a card that gives up on them goes on as before."""
    from loader import separate as P
    monkeypatch.setattr(P, "STATE", tmp_path / "state.json")
    monkeypatch.setattr(P, "HERE", tmp_path)
    monkeypatch.setattr(P.Kept, "PLACE", tmp_path / "kept")
    monkeypatch.setattr(P, "fetch", lambda *a: "lib")
    asked = []

    def choose(plain, quick, was=None):
        P.STATE.unlink(missing_ok=True)
        if was:
            P.keep(**{"small/card": was})
        asked.clear()
        monkeypatch.setattr(P, "measure", lambda net, way, lib, part, *fewer: (asked.append(bool(fewer)), quick if fewer else 1 if net == "polar" else plain)[1])
        got = P.choose([("small", "card", "win"), ("polar", "cpu", "win")], ["voice"], lambda f: None, lambda s: None)
        return got[:2], P.few("small", "card"), P.state().get("small/card") and round(P.state()["small/card"], 6), list(asked)
    assert choose(0.2, 0.1) == (("small", "card"), True, 0.1, [False, True])
    assert choose(0.2, 0.1, was=0.3) == (("small", "card"), True, 0.15, [False, True])  # one who had the program already
    assert choose(0.2, 0.199)[1:3] == (False, 0.2) and choose(0.2, None)[:3] == (("small", "card"), False, 0.2)
    P.choose([("small", "card", "win")], ["voice"], lambda f: None, lambda s: None)
    assert asked == [False, True]  # once is enough
    assert choose(None, 0.1) == (("polar", "cpu"), False, None, [False, False])

    # gives up in the middle of a song: the same network starts again with the graphs it always had
    monkeypatch.setattr(P, "ways", lambda: [("card", "win"), ("cpu", "win")])
    monkeypatch.setattr(P, "memory", lambda: 6 * P.GB)
    monkeypatch.setattr(P, "fitting", lambda todo, parts: (todo, 0))
    monkeypatch.delenv("OL_NET", raising=False)
    P.STATE.unlink()
    P.keep(**{"small/card": 0.1, "few small/card": True})
    said = []

    def singer(net, way, lib, parts):
        said.append((net, way, P.few(net, way)))

        def run(x):
            if said[-1][2]:
                raise RuntimeError("device removed")
            return x[None] * 0.5
        return run
    monkeypatch.setattr(P, "singer", singer)
    P.separate(song(tmp_path, 44100, 15), {"index": 0, "sample_rate": "44100"}, 15, ["voice"], tmp_path, lambda *a: None, lambda s: None)
    assert said == [("small", "card", True), ("small", "card", False)] and not P.few("small", "card")


def test_fewer_steps_have_to_sound_the_same(tmp_path, monkeypatch):
    import numpy as np
    from loader import separate as P
    from loader import fission as F
    sung, off = np.stack([F.trial() * k for k in (0.5, 0.3, 0.2)]), [0]
    (tmp_path / "trial-fission.json").write_text(json.dumps({"small": {p: P.loud(y).tolist() for p, y in zip(P.PACKS, sung)}}))
    monkeypatch.setattr(P, "NET", tmp_path)
    monkeypatch.setattr(P, "HERE", tmp_path)

    def singer(*a):
        do = lambda x: (sung + off[0] * np.random.RandomState(1).randn(*sung.shape) * sung.std()).astype(np.float32)
        do.net = type("N", (), {"ready": lambda self, parts: None})()
        return do
    monkeypatch.setattr(P, "singer", singer)
    P.check("small", "card", "lib")
    off[0] = 0.002
    P.check("small", "card", "lib", "voice", "few")
    off[0] = 0.02  # too little for the trial itself to mind
    P.check("small", "cpu", "lib")
    with pytest.raises(RuntimeError, match="another sound"):
        P.check("small", "card", "lib", "voice", "few")


@pytest.mark.parametrize("net, rate", [("small", 44100), ("large", 48000)])
def test_one_network_in_memory_at_a_time(tmp_path, monkeypatch, net, rate):
    """Many pieces wait on the drive while one network after the other goes over them: the very same song, and nothing left behind."""
    import numpy as np
    from loader import fission as F
    from loader import separate as P
    here, most, opened = set(), [0], []

    class Graph:  # answers by what it is given, as quickly as can be
        def __init__(self, graph):
            self.name = graph
            here.add(graph)
            opened.append(graph.split("-")[1][0])
            most[0] = max(most[0], len(here))

        def __call__(self, d):
            if "mel" in d:
                return np.full((3, 4), d["mel"].std(), np.float32)
            share = np.float32(0.2 + 0.1 * np.tanh(d["heard"].mean()) + 0.01 * np.tanh(np.abs(d["spectrum"]).mean()))
            shape = (2, 2, 2, 2, F.FRAMES, F.BINS) if net == "large" else (2, 4, 2, F.FRAMES, F.BINS)
            m = np.zeros(shape, np.float32)
            m[0] = share if net == "large" else share * np.arange(1, 5, dtype=np.float32)[:, None, None, None] / 4
            return m.ravel()

        def __del__(self):
            here.discard(self.name)
    monkeypatch.setattr(F, "_graph", lambda here, name, pack: f"{name}-{pack}" if net == "small" else name.replace("large", pack[6]))
    monkeypatch.setattr(P, "STATE", tmp_path / "state.json")
    src, parts, said = song(tmp_path, rate, 31), ["music", "voice", "bass"], []
    x = numbers(src).copy()
    x[rate * 9:rate * 20] = 0  # a piece with nothing in it
    w = P.Wave(src, rate)
    w.write(x.T)
    w.close()

    def run(k):
        monkeypatch.setattr(P, "bundle", lambda *a: k)
        to = tmp_path / f"{k}"
        to.mkdir()
        n = F.Net.__new__(F.Net)
        n.big, n.turns, n.way, n.open, n.nets, n.here = net == "large", 2 if net == "large" else 1, "cpu", Graph, {}, None
        n.turn = {p: np.zeros((2, 1, 1, 1), np.float32) for p in P.PACKS}
        do = lambda x: n.sing(x, ["voice", "bass"])
        do.net = n
        said.clear(), opened.clear()
        most[0] = 0
        r = P._separate(do, net, "cpu", src, {"index": 0, "sample_rate": str(rate)}, 31, parts, to, lambda p, left: said.append((p, left)), None)
        n.nets.clear()
        assert sorted(x.name for x in to.iterdir()) == ["bass.wav", "music.wav", "voice.wav"]
        assert said == sorted(said, key=lambda x: x[0]) and said[-1] == (99.5, 0)
        return {k: Path(v).read_bytes() for k, v in r.items()}, most[0], "".join(opened)
    was, all_at_once, _ = run(0)
    for k, order in ((40, {"small": "es", "large": "ess"}), (2, {"small": "es" * 3, "large": "ess" * 3})):
        now, held, came = run(k)
        assert now == was and held == 1 < all_at_once and came == order[net]
