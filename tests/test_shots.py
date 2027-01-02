"""Where one shot becomes the next, and everything that is made from the shots."""
import io
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).parent.parent / "app"))
from loader import engine as E  # noqa: E402
from loader import local as L  # noqa: E402
from loader import shots  # noqa: E402

E._out = io.StringIO()
SIZE = "640x360"
LOOKS = [f"testsrc2=s={SIZE}", f"mandelbrot=s={SIZE}:maxiter=60", f"smptehdbars=s={SIZE}", f"gradients=s={SIZE}:speed=0.006:seed=3:c0=red:c1=blue", f"rgbtestsrc=s={SIZE}", f"testsrc=s={SIZE}",
         f"gradients=s={SIZE}:speed=0.006:seed=9:c0=green:c1=yellow", f"color=c=0x503010:s={SIZE},noise=alls=20:allf=t", f"yuvtestsrc=s={SIZE}"]
LONG = [40, 31, 75, 52, 24, 90, 47, 33, 61]  # frames of each


def joined(where, rate, lengths=LONG, more=()):
    args = []
    for look in LOOKS[:len(lengths)]:
        args += ["-f", "lavfi", "-i", f"{look},fps={rate}"]
    f = ";".join(f"[{i}:v]settb=AVTB,setpts=N/({rate})/TB,trim=end_frame={n},format=yuv420p[v{i}]" for i, n in enumerate(lengths))
    f += ";" + "".join(f"[v{i}]" for i in range(len(lengths))) + f"concat=n={len(lengths)}:v=1[v]"
    subprocess.run([E.tool("ffmpeg"), "-v", "error", "-y", *args, "-f", "lavfi", "-i", "sine=440:r=48000", "-filter_complex", f, "-map", "[v]", "-map", f"{len(lengths)}:a", "-shortest", "-r", rate,
                    "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-g", "250", "-c:a", "aac", *more, str(where)], check=True)
    return where


def frames(path):
    r = subprocess.run([E.tool("ffmpeg"), "-v", "error", "-i", str(path), "-vf", "scale=64:36:flags=area,format=gray", "-fps_mode", "passthrough", "-f", "rawvideo", "-"], capture_output=True, check=True).stdout
    return np.frombuffer(r, "u1").reshape(-1, 36, 64).astype(int)


@pytest.fixture(scope="module")
def film(tmp_path_factory):
    return joined(tmp_path_factory.mktemp("shots") / "หนัง ตัวอย่าง.mp4", "24000/1001")


@pytest.fixture(scope="module")
def found(film):
    return shots.find(film, film.parent / "sheet.jpg", lambda p: None)


def truth(lengths=LONG):
    return [int(x) for x in np.cumsum(lengths)[:-1]]


def test_every_cut_on_its_frame(found):
    assert [f for f, s, slow in found["cuts"] if s >= 0.5] == truth()
    assert found["frames"] == sum(LONG) and found["fps"] == "24000/1001" and found["rate"] == "23.976"


@pytest.mark.parametrize("rate", ["25", "30000/1001", "60"])
def test_other_speeds(tmp_path, rate):
    n = [x * 2 if rate == "60" else x for x in LONG]
    got = shots.find(joined(tmp_path / "a.mp4", rate, n), tmp_path / "s.jpg", lambda p: None)
    assert [f for f, s, slow in got["cuts"] if s >= 0.5] == truth(n)


def test_a_sheet_with_a_picture_for_each_piece(found, film):
    s = found["sheet"]
    i = E.stream(E.ffprobe(film.parent / "sheet.jpg"), "video")
    assert s["count"] == len(found["cuts"]) + 1 and (i["width"], i["height"]) == (s["cols"] * s["w"], s["rows"] * s["h"])
    assert not list(film.parent.glob("*.part")) and not list(film.parent.glob("*.log"))


def test_dissolve_is_found_once_in_its_middle(tmp_path):
    p = tmp_path / "d.mp4"
    subprocess.run([E.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={SIZE}:r=25:d=4", "-f", "lavfi", "-i", f"smptehdbars=s={SIZE}:r=25:d=4", "-filter_complex", "[0][1]xfade=transition=fade:duration=1:offset=3,format=yuv420p", "-c:v", "libx264", "-preset", "ultrafast", str(p)], check=True)
    got = [x for x in shots.find(p, tmp_path / "s.jpg", lambda p: None)["cuts"] if x[1] >= 0.5]
    assert len(got) == 1 and abs(got[0][0] - 87) <= 8 and got[0][2] > 5


def test_one_still_picture_of_a_clip_has_no_cuts(tmp_path):
    p = tmp_path / "s.mp4"
    subprocess.run([E.tool("ffmpeg"), "-v", "error", "-f", "lavfi", "-i", f"testsrc2=s={SIZE}:r=30:d=8", "-c:v", "libx264", "-preset", "ultrafast", str(p)], check=True)
    assert not [x for x in shots.find(p, tmp_path / "s.jpg", lambda p: None)["cuts"] if x[1] >= 0.5]


def order(film, tmp, out, fmt="mp4", pick=None, **more):
    edges = [0, *truth(), sum(LONG)]
    cut = [[int(a), int(b)] for a, b in zip(edges, edges[1:])]
    spec = {"format": fmt, **more, "shots": {"cut": [cut[i] for i in pick] if pick else cut, "fps": "24000/1001", "out": out}}
    return L.make({"spec": spec, "cfg": {"encoder": "cpu"}, "folder": str(tmp / "out"), "tmp": str(tmp / "t"), "srcs": [{"path": str(film)}]}), spec["shots"]["cut"]


@pytest.mark.parametrize("fmt", ["mp4", "mov", "prores", "mkv"])
def test_each_clip_holds_exactly_its_frames(film, tmp_path, fmt):
    (files, warnings), cut = order(film, tmp_path, ["clips"], fmt)
    whole = frames(film)
    assert len(files) == len(cut) and not warnings
    for f, (a, b) in zip(files, cut):
        p = Path(f["path"])
        assert p.parent.name == "หนัง ตัวอย่าง ช็อต"
        got = frames(p)
        assert len(got) == b - a, (p.name, len(got), b - a)
        assert np.abs(got - whole[a:b]).mean((1, 2)).max() < 2.5
        r = subprocess.run([E.tool("ffmpeg"), "-v", "error", "-i", str(p), "-ac", "1", "-ar", "48000", "-f", "f32le", "-"], capture_output=True, check=True).stdout
        assert abs(len(r) / 4 / 48000 - (b - a) * 1001 / 24000) < 0.06


def test_stills_board_and_list(film, tmp_path):
    (files, _), cut = order(film, tmp_path, ["stills", "board", "list"])
    names = [Path(f["path"]).name for f in files]
    assert sum(n.startswith("หนัง ตัวอย่าง 0") and n.endswith(".jpg") for n in names) == len(cut)
    board = next(f for f in files if "moodboard" in f["path"])
    assert E.stream(E.ffprobe(board["path"]), "video")["width"] > 1200
    whole = frames(film)
    for i, (a, b) in enumerate(cut):
        got = frames(next(f["path"] for f in files if f["path"].endswith(f"{i + 1:02d}.jpg")))[0]
        assert min(np.abs(got - whole[k]).mean() for k in range(a, b)) < 4  # from its own shot
    x = ET.parse(next(f["path"] for f in files if f["path"].endswith(".xml"))).getroot()
    clips = x.findall(".//video/track/clipitem")
    assert [(int(c.find("in").text), int(c.find("out").text)) for c in clips] == [tuple(c) for c in cut]
    assert [int(c.find("start").text) for c in clips] == [0, *truth()]


def test_only_the_chosen_ones(film, tmp_path):
    (files, _), cut = order(film, tmp_path, ["clips"], pick=[2, 5])
    assert [len(frames(f["path"])) for f in files] == [75, 90]


@pytest.mark.parametrize("bad", [{}, {"cut": [], "out": ["clips"], "fps": "25/1"}, {"cut": [[3, 2]], "out": ["clips"], "fps": "25/1"}, {"cut": [[0, 9]], "out": ["x"], "fps": "25/1"}, {"cut": [[0, 9]], "out": ["clips"], "fps": "25;rm"}])
def test_nonsense_is_refused(bad):
    with pytest.raises((ValueError, KeyError)):
        shots.check(bad)


def test_through_the_window(film, tmp_path, monkeypatch):
    """What the page asks: found once, kept, stopped on demand, and never for an address it was not shown."""
    from loader import server
    monkeypatch.setenv("OL_CHECK", "1")
    app, sent = server.App(), []
    app.files["0123456789abcdef"] = (str(film), L.look(film))
    monkeypatch.setattr(app.bus, "send", lambda k, v: sent.append((k, v)))
    monkeypatch.setattr(server.local, "THUMBS", tmp_path / "t")
    got = app.api_shots("file:0123456789abcdef")
    assert [c[0] for c in got["cuts"] if c[1] >= 0.5] == truth() and (tmp_path / "t" / got["pics"].split("/")[2]).with_suffix(".shots.jpg").exists()
    assert sent and all(k == "looking" and 0 <= v["pct"] < 100 for k, v in sent) and not app.seeing
    assert app.api_shots("file:0123456789abcdef") is got
    assert app.api_shots("https://elsewhere.test/x") == {"none": True}
    app.cuts.clear()
    app.seeing["file:0123456789abcdef"] = True
    assert app.api_shots("file:0123456789abcdef") == {"busy": True}
