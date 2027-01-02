"""Loops, markers and chords, checked against music whose every beat is known."""
import io
import struct
import subprocess
import sys
import xml.etree.ElementTree as ET
from pathlib import Path

import numpy as np
import pytest

sys.path[:0] = [str(Path(__file__).resolve().parent.parent / "app"), str(Path(__file__).resolve().parent)]
from loader import engine as E  # noqa: E402
from loader import local, loop, marks  # noqa: E402
from loader import song as M  # noqa: E402

BPM, FIRST = 128, 0.3


@pytest.fixture(scope="module")
def beat(tmp_path_factory):
    d = tmp_path_factory.mktemp("beat")
    p = d / "My Song.wav"
    subprocess.run([sys.executable, str(Path(__file__).with_name("make_beat.py")), str(p)], check=True)
    return p


@pytest.fixture(scope="module")
def heard(beat):
    return E.hear(beat, {})


@pytest.fixture(autouse=True)
def _messages(monkeypatch):
    monkeypatch.setattr(E, "_out", io.StringIO())


def bars(heard):
    return [t for t, p in zip(heard["beats"], heard["place"]) if p == 1]


def make(tmp_path, src, fmt="wav", section=None, **song):
    req = {"do": "make", "srcs": [{"path": str(src), "section": section, "song": {"on": True, **song}}], "spec": {"format": fmt, **song.pop("spec", {})}, "cfg": {}, "folder": str(tmp_path / "out"), "tmp": str(tmp_path / "tmp")}
    return local.make(req)


def samples(p, rate=44100):
    r = subprocess.run([E.tool("ffmpeg"), "-v", "error", "-i", str(p), "-map", "0:a:0", "-ac", "1", "-ar", str(rate), "-f", "f32le", "-"], capture_output=True, check=True)
    return np.frombuffer(r.stdout, "<f4")


def test_every_beat_and_bar_is_where_it_was_played(heard):
    assert heard["bpm"] == BPM and heard["steady"]
    true = FIRST + np.arange(0, 84) * 60 / BPM
    got = np.array(heard["beats"])
    near = np.abs(got[:, None] - true).min(1)[1:80]
    assert near.max() < 0.012, near.max()
    at = (np.array(bars(heard))[1:10] - FIRST) / (240 / BPM)
    assert np.abs(at - at.round()).max() < 0.01


def test_chords_bar_by_bar_and_the_key(heard):
    assert heard["key"] == "F#m"
    said = [(heard["beats"][i], M.SHARP[r] + k[:1].replace("s", "")) for i, r, k in heard["chords"] if r >= 0]
    at = lambda t: next((c for b, c in reversed(said) if b <= t), None)
    right = ["F#m", "D", "A", "E"]
    hits = [at(FIRST + (n + 0.5) * 240 / BPM) == right[n % 4] for n in range(1, 18)]
    assert sum(hits) >= 16, said


@pytest.mark.parametrize("n", [4, 8])
def test_a_loop_is_as_long_as_its_bars_and_has_no_seam(beat, heard, tmp_path, n):
    b = bars(heard)
    files, warn = make(tmp_path, beat, section=[b[1], b[1 + n]], loop=n, know={k: heard[k] for k in ("bpm", "key", "steady", "first")})
    p = Path(files[0]["path"])
    assert p.name == f"My Song loop {n} bars 128 BPM F#m.wav" and not warn
    a = E.stream(E.ffprobe(p), "audio")
    rate = int(a["sample_rate"])
    x = samples(p, rate)
    assert len(x) == round(n * 240 / BPM * rate)
    twice = np.concatenate([x, x])
    step = np.abs(np.diff(twice))
    assert step[len(x) - 1] <= np.percentile(step, 99.5) + 1e-3  # where it turns round is as smooth as anywhere else
    raw = p.read_bytes()
    i, j = raw.index(b"acid"), raw.index(b"smpl")
    kind, root, _, _, beats, den, num, tempo = struct.unpack("<IHHfIHHf", raw[i + 8:i + 32])
    assert (beats, num, den, tempo) == (n * 4, 4, 4, 128.0) and root % 12 == 6 and kind & 2
    assert struct.unpack("<II", raw[j + 8 + 36 + 8:j + 8 + 36 + 16]) == (0, len(x) - 1)
    assert struct.unpack("<I", raw[4:8])[0] == len(raw) - 8


def test_a_loop_runs_into_its_start_as_the_song_did(beat, heard, tmp_path):
    """The last hundredth becomes what stood before the first beat."""
    b = bars(heard)
    files, _ = make(tmp_path, beat, section=[b[2], b[6]], loop=4)
    x, song = samples(files[0]["path"]), samples(beat)
    at = round(b[2] * 44100)
    off = min(range(-3, 4), key=lambda o: np.abs(x[:4000] - song[at + o:at + o + 4000]).sum())
    assert np.abs(x[:4000] - song[at + off:at + off + 4000]).max() < 0.01
    assert np.abs(x[-40:] - song[at + off - 40:at + off]).max() < 0.06


@pytest.mark.parametrize("plain", [False, True])
@pytest.mark.parametrize("fmt,shift,speed", [("wav", 3, 1), ("flac", 0, 140 / 128), ("mp3", -2, 120 / 128)])
def test_a_loop_in_another_key_and_speed(beat, heard, tmp_path, fmt, shift, speed, plain, monkeypatch):
    if plain:  # the FFmpeg of Apple silicon
        monkeypatch.setattr(E, "_rb", [False])
    b = bars(heard)
    files, _ = make(tmp_path, beat, fmt, section=[b[1], b[5]], loop=4, shift=shift, speed=speed, know={"bpm": 128, "key": "F#m", "steady": True})
    f = files[0]
    assert f["bpm"] == round(128 * speed) and f["key"] == M.shift_key("F#m", shift)
    assert abs(f["duration"] - 16 * 60 / f["bpm"]) < (0.06 if fmt == "mp3" else 0.001)
    got = E.hear(Path(f["path"]), {})
    assert not got.get("bpm") or min(abs(got["bpm"] / f["bpm"] - m) for m in (0.5, 1, 2)) < 0.02
    # the first beat stands at the very start
    x = np.abs(samples(f["path"]))
    assert x[:int(0.03 * 44100)].max() > 0.25 * x.max()


def frames(p):
    if p.suffix == ".xml":
        t = ET.fromstring(p.read_text("utf-8").split("<!DOCTYPE xmeml>\n", 1)[1])
        return t, [int(m.find("in").text) for m in t.iter("marker")], [m.find("name").text for m in t.iter("marker")]
    rows = [x for x in p.read_text("utf-8").splitlines() if x[:3].isdigit()]
    tc = [list(map(int, r.split()[4].split(":"))) for r in rows]
    return p.read_text("utf-8"), tc, rows


@pytest.mark.parametrize("fps", ["23.976", "25", "29.97", "59.94"])
@pytest.mark.parametrize("to", ["premiere", "resolve"])
def test_markers_fall_on_the_beat(beat, heard, tmp_path, to, fps):
    at = [[t, p, "D"] for t, p in zip(heard["beats"], heard["place"])]
    files, warn = make(tmp_path, beat, section=[5.0, 20.0], marks={"to": to, "fps": fps, "at": at})
    song, m = (Path(f["path"]) for f in files)
    assert m.name.startswith(song.stem + " Markers ") and not warn
    base, ntsc, real = marks.rate(fps)
    want = [round((t - 5) * real) for t in heard["beats"] if 5 <= t < 19.98]
    t, got, names = frames(m)
    if to == "premiere":
        assert got == want
        assert t.find("sequence/media/audio/track/clipitem/file/pathurl").text.endswith("My%20Song%20128%20BPM%20F%23m%20%5B00.00.05-00.00.20%5D.wav")
        assert t.find("sequence/rate/timebase").text == str(base) and t.find("sequence/rate/ntsc").text == ("TRUE" if ntsc else "FALSE")
        assert "1.1" in names
        ids = [c.get("id") for c in t.iter("clipitem")]
        assert len(ids) == len(set(ids)) >= 1
    else:
        assert [((h - 1) * 3600 + a * 60 + s) * base + f for h, a, s, f in got] == want
        assert "FCM: NON-DROP FRAME" in t and "|C:ResolveColorRed |M:1.1 D |D:1" in t


def test_many_markers_make_more_than_one_list():
    dots = [(i * 0.5, f"{i // 4 + 1}.{i % 4 + 1}", "", marks.GREEN) for i in range(2100)]
    lists = marks.edl("x|y", dots, "24")
    assert len(lists) == 3 and all(max(int(r[:3]) for r in x.splitlines() if r[:3].isdigit()) <= 999 for x in lists)
    assert sum(x.count("|D:1") for x in lists) == 2100 and "x y" in lists[0]


def test_marks_from_the_page_are_looked_at():
    assert marks.check({"to": "premiere", "fps": "24", "at": [[1, 1]]})
    for bad in (None, {}, {"to": "vegas", "fps": "24", "at": [[1, 1]]}, {"to": "premiere", "fps": "12", "at": [[1, 1]]}, {"to": "premiere", "fps": "24", "at": ["x", [1, 9]]}):
        assert marks.check(bad) is None


def test_names_with_odd_signs_stay_well_formed():
    t = marks.xml("<a> & \"b\" ร้อง", "24", [(1, "<1.1>", "F#m & D", marks.RED)], [{"path": "/x/<a> & b.wav", "dur": 10, "rate": 44100, "ch": 2}], total=10)
    r = ET.fromstring(t.split("<!DOCTYPE xmeml>\n", 1)[1])
    assert r.find("sequence/name").text == "<a> & \"b\" ร้อง" and r.find("sequence/marker/name").text == "<1.1>"
    assert r.find(".//pathurl").text.startswith("file://localhost/") and r.find(".//pathurl").text.endswith("/x/%3Ca%3E%20%26%20b.wav")


@pytest.mark.parametrize("plain", [False, True])
@pytest.mark.parametrize("steps,speed", [(0, 1), (3, 1), (-4, 1), (0, 1.1), (0, 0.85), (2, 0.9)])
def test_beats_stay_on_time_when_stretched(tmp_path, steps, speed, plain, monkeypatch):
    """Clicks at 120 BPM, cut and stretched: none may move by more than a few thousandths. plain: the FFmpeg that comes without Rubber Band."""
    monkeypatch.setattr(E, "_rb", [False] if plain else [])
    import wave
    p, x = tmp_path / "c.wav", np.zeros(48000 * 12)
    for i in range(24):
        at = round((0.3 + i * 0.5) * 48000)
        n = min(2400, len(x) - at)
        x[at:at + n] += 0.8 * np.exp(-np.arange(n) / 200) * np.sin(2 * np.pi * (1000 + 900 * (i % 2)) * np.arange(n) / 48000)
    with wave.open(str(p), "wb") as w:
        w.setparams((1, 2, 48000, 0, "NONE", ""))
        w.writeframes((x * 32767).astype("<i2").tobytes())
    out = loop.cut(p, E.stream(E.ffprobe(p), "audio"), 2.3, 2, 120 * speed, E.stretch(steps, speed, 48000), speed, tmp_path / "l.wav")
    y = np.frombuffer(subprocess.run([E.tool("ffmpeg"), "-v", "error", "-i", str(out), "-ac", "1", "-f", "f32le", "-"], capture_output=True, check=True).stdout, "<f4")
    step = 0.5 / speed * 48000
    off = []
    for i in range(1, 8):
        c = int(i * step)
        ref = np.zeros(2600)
        ref[1300:] = np.exp(-np.arange(1300) / 150)
        power = np.convolve(y[c - 1364:c + 1364] ** 2, np.ones(64) / 64, "same")[64:-64]
        off.append((np.argmax(np.correlate(power, ref, "full")) - 2599) / 48)
    assert abs(np.median(off)) < (2 if "atempo" not in ",".join(E.stretch(steps, speed, 48000)) else 10), off


def test_only_the_markers(beat, heard, tmp_path, monkeypatch):
    """Nothing is made but the markers, and the song of this computer stands in the sequence."""
    from loader import server
    monkeypatch.setenv("OL_CHECK", "1")
    app = server.App()
    app.settings.value.update(outdir=str(tmp_path), project="", beside=False)
    d = local.look(beat)
    app.files[d["id"]] = (str(beat), d)
    want = {"to": "premiere", "fps": "24", "at": [[t, p] for t, p in zip(heard["beats"], heard["place"])]}
    f = app.api_marks(d["url"], d["title"], want)["files"]
    assert len(f) == 1 and Path(f[0]["path"]).name == "My Song Markers Premiere 24fps.xml" and app._own(f[0]["path"])
    assert "My%20Song.wav" in Path(f[0]["path"]).read_text("utf-8")
    f = app.api_marks("https://fake.test/beat", "a/b", {**want, "to": "resolve"}, 40)["files"]
    assert Path(f[0]["path"]).suffix == ".edl"
    with pytest.raises(ValueError):
        app.api_marks(d["url"], "x", {**want, "fps": "7"})


def test_a_name_says_only_what_the_file_is(beat, heard, tmp_path):
    """Made once more in another key, from a file whose name we gave."""
    src = tmp_path / "Beat 128 BPM F#m (2).wav"
    src.write_bytes(Path(beat).read_bytes())
    b, know = bars(heard), {k: heard[k] for k in ("bpm", "key", "steady", "first")}
    name = lambda **s: Path(make(tmp_path, src, know=know, **s)[0][0]["path"]).name
    assert name(section=[b[1], b[5]], loop=4, shift=2) == "Beat (2) loop 4 bars 128 BPM G#m.wav"
    assert name(shift=-1) == "Beat (2) 128 BPM Fm.wav"


@pytest.mark.parametrize("every, names", [("beat", 32), ("bar", ["1.1 C", "2.1 C", "3.1 F", "4.1 F", "5.1 G", "6.1 G", "7.1 G", "8.1 G"]), ("bars4", ["1.1 C", "5.1 G"]), ("chord", ["1.1 C", "2.3 F", "5.1 G"])])
def test_which_beats_get_a_marker(every, names):
    """Bars keep their own numbers however few of them are marked, and a bar says the chord that sounds in it."""
    at = [[i * 0.5, i % 4 + 1] + ([{0: "C", 6: "F", 16: "G"}[i]] if i in (0, 6, 16) else []) for i in range(32)]
    got = [f"{n} {c}".strip() for _, n, c, _ in marks.beats(marks.check({"to": "premiere", "fps": "24", "at": at, "every": every}), 0, 1, 0, 16)]
    assert len(got) == names if isinstance(names, int) else got == names
