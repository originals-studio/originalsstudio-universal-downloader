"""What must keep working when something around it breaks.   python -m pytest tests/test_steady.py -q"""
import json
import os
import signal
import subprocess
import sys
import threading
import time
import urllib.request
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from loader import jobs, osutil, server, store, updater  # noqa: E402

MP3 = {"kind": "audio", "format": "mp3"}
GOOD = ['{"ev":"result","value":{"files":[{"path":"/x/a.mp3","size":1,"spec":[]}],"warnings":[]}}\n']
CUT = ['{"ev":"error","code":"network","msg":"x","detail":""}\n']


class Worker:
    """Answers at once."""
    pid = returncode = 0
    stdin = type("In", (), {"write": lambda s, x: 0, "close": lambda s: 0})()

    def __init__(self, lines):
        self.stdout = iter(lines)

    def poll(self):
        return 0

    def wait(self, limit=None):
        return 0


@pytest.fixture
def app(tmp_path, monkeypatch):
    monkeypatch.setenv("OL_CHECK", "1")
    monkeypatch.setattr(store, "DATA", tmp_path)
    monkeypatch.setattr(updater, "STAMP", tmp_path / "engine.json")
    monkeypatch.setattr(jobs, "notify", lambda *a: None)
    monkeypatch.setattr(jobs.Pool, "warm", lambda s: None)

    def make(answers=(GOOD,)):
        a, left = server.App(), list(answers)
        a.pool.take = lambda: Worker(list(left.pop(0) if len(left) > 1 else left[0]))
        a.settings.value.update(outdir=str(tmp_path / "out"), concurrency=1)
        return a
    return make


def add(a, n=0):
    return a.jobs.add([{"url": f"https://x/{n}"}], MP3)[0]


def until(ok, limit=6):
    end = time.time() + limit
    while time.time() < end:
        if ok():
            return True
        time.sleep(0.02)
    return False


def test_queue_goes_on_when_the_folder_will_not_open(app, monkeypatch):
    a = app()
    a.settings.value["openWhenDone"] = True
    monkeypatch.setattr(osutil, "open_path", lambda p: (_ for _ in ()).throw(OSError("nothing opens this")))
    for n in range(3):
        j = add(a, n)
        assert until(lambda: j["status"] == "done" and not a.jobs.procs), (n, j["status"])


def test_queue_goes_on_after_any_surprise(app, monkeypatch):
    a = app()
    monkeypatch.setattr(a.jobs, "_finish", lambda *x: 1 / 0)
    j = add(a)
    assert until(lambda: j["status"] == "error" and not a.jobs.procs) and j["error"]["msg"]
    monkeypatch.undo()
    a.jobs.awake.set = lambda on: 1 / 0
    add(a, 1)
    time.sleep(0.3)
    a.jobs.awake.set = lambda on: None
    j = add(a, 2)
    assert until(lambda: j["status"] == "done")


def test_full_disk_does_not_stop_the_queue(app, monkeypatch):
    a = app()
    real = store.JsonFile.save
    monkeypatch.setattr(store.JsonFile, "save", lambda s: (_ for _ in ()).throw(OSError(28, "No space left on device")))
    j = add(a)
    assert until(lambda: j["status"] == "done" and not a.jobs.procs)
    monkeypatch.setattr(store.JsonFile, "save", real)
    a.jobs.save()
    assert json.loads(a.jobs.file.path.read_text("utf-8"))[0]["status"] == "done"


def test_engine_lock_is_always_given_back(app, monkeypatch, tmp_path):
    u = app().updater
    monkeypatch.setattr(updater, "STAMP", tmp_path / "no" / "such" / "engine.json")
    monkeypatch.setattr(u, "_version", lambda: "1")
    monkeypatch.setattr(u, "_install", lambda *x, **k: True)
    u.run()
    assert u.lock.acquire(blocking=False)


def test_waits_for_the_internet_and_goes_on(app, monkeypatch):
    there = [False]
    monkeypatch.setattr(jobs, "online", lambda: there[0])
    real = time.sleep
    monkeypatch.setattr(jobs.time, "sleep", lambda s: real(min(s, 0.05)))
    a = app((CUT, GOOD))
    j = add(a)
    assert until(lambda: j["stage"] == "offline") and j["status"] == "queued" and j["tries"] == 0
    real(0.3)
    assert j["stage"] == "offline"
    there[0] = True
    assert until(lambda: j["status"] == "done") and not j.get("plain")
    there[0] = False  # and it can be stopped while it waits
    b = app((CUT, GOOD))
    j = add(b)
    assert until(lambda: j["stage"] == "offline")
    b.jobs.act(j["id"], "pause")
    assert until(lambda: not b.jobs.procs) and j["status"] == "paused"


def test_online_needs_only_one_answer(monkeypatch):
    monkeypatch.setattr(osutil.urllib.request, "getproxies", dict)
    tried = []

    def connect(where, timeout):
        tried.append(where)
        if len(tried) < 2:
            raise OSError
        return type("C", (), {"close": lambda s: None})()
    monkeypatch.setattr(osutil.socket, "create_connection", connect)
    assert osutil.online() and len(tried) == 2
    monkeypatch.setattr(osutil.socket, "create_connection", lambda *a, **k: (_ for _ in ()).throw(OSError()))
    assert not osutil.online()


@pytest.mark.parametrize("queue", ['{"a": 1}', "[1, null, {}]", "{broken", "", '[{"id": "a", "spec": 5}]', '[{"id": "a", "spec": {"format": "mp3"}, "files": 3, "status": "done"}]'])
def test_opens_whatever_is_in_the_saved_files(app, tmp_path, queue):
    tmp_path.joinpath("jobs.json").write_text(queue, "utf-8")
    tmp_path.joinpath("settings.json").write_text('{"concurrency": "many", "projects": 3, "theme": null, "last": []}', "utf-8")
    a = app()
    assert a.jobs.jobs == [] and a.api_state()["settings"]["projects"] == [] and a.settings["theme"] == "dark"


def test_good_rows_are_kept_next_to_a_bad_one(app, tmp_path):
    good = {"id": "a", "url": "https://x/1", "spec": MP3, "status": "done", "files": [{"path": "/x/a.mp3", "size": 1, "spec": []}], "speed": None, "eta": None, "duration": 12.5}
    half = {"id": "b", "url": "https://x/2", "spec": MP3, "status": "running"}
    tmp_path.joinpath("jobs.json").write_text(json.dumps([good, {"id": 7}, half]), "utf-8")
    a = app()
    assert [(j["id"], j["status"]) for j in a.jobs.jobs] == [("a", "done"), ("b", "paused")]
    assert all(k in j for j in a.jobs.jobs for k in jobs.BLANK)


def test_sleeping_page_does_not_fill_the_memory():
    bus = jobs.Bus()
    q, awake = bus.open(), bus.open()
    for n in range(4000):
        bus.send("job", n)
        awake.get_nowait()
    assert q.late and q.qsize() == 3000 and bus.subs == {awake}


@pytest.mark.skipif(os.name == "nt", reason="the system does it there, see osutil.tie")
@pytest.mark.parametrize("busy", [False, True])
def test_work_ends_with_the_program(tmp_path, busy):
    """Killed without a word: neither the worker nor FFmpeg stays behind."""
    code = ("import os,sys,time;sys.path.insert(0,sys.argv[1]);from loader import jobs,engine;"
            "w=\"import subprocess,sys,threading,time;sys.path.insert(0,%r);from loader import engine;threading.Thread(target=engine.follow,daemon=True).start();"
            "p=subprocess.Popen(['sleep','60']);print(p.pid,flush=True);" + ("engine._out=sys.stdout\nwhile 1: engine.emit(ev='progress');time.sleep(.01)" if busy else "time.sleep(60)").replace("\n", "\\n") + "\" % sys.argv[1];"
            "import subprocess;p=subprocess.Popen([sys.executable,'-c',w],stdout=subprocess.PIPE,text=True,**jobs.POPEN);print(p.pid,p.stdout.readline(),flush=True);time.sleep(60)")
    p = subprocess.Popen([sys.executable, "-c", code, str(ROOT / "app")], stdout=subprocess.PIPE, text=True, env={**os.environ, "OL_HOME": str(tmp_path)})
    worker, ffmpeg = map(int, p.stdout.readline().split())
    p.kill()
    p.wait()

    def gone(pid):
        try:
            return Path(f"/proc/{pid}/stat").read_text().split()[2] == "Z" if Path("/proc").exists() else os.kill(pid, 0)
        except OSError:
            return True
    try:
        assert until(lambda: gone(worker) and gone(ffmpeg))
    finally:
        for pid in (worker, ffmpeg):
            try:
                os.kill(pid, signal.SIGKILL)
            except OSError:
                pass


def test_opened_many_times_at_once_there_is_one(tmp_path):
    env = {**os.environ, "OL_HOME": str(tmp_path), "OL_HEADLESS": "1", "OL_UPDATE_URL": "", "PYTHONPATH": str(ROOT / "app"), "PATH": str(Path(sys.executable).parent)}
    ps = [subprocess.Popen([sys.executable, "-m", "loader"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env) for _ in range(4)]
    try:
        assert until(lambda: sum(p.poll() is None for p in ps) == 1, 30)
        time.sleep(1)
        open_ = [p for p in ps if p.poll() is None]
        assert len(open_) == 1
        open_[0].kill()  # killed, not closed: the next one opens all the same
        open_[0].wait()
        again = subprocess.Popen([sys.executable, "-m", "loader"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env)
        ps.append(again)
        url = again.stdout.readline().strip()
        base, token = url.split("/#")
        ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
        assert json.load(ask(urllib.request.Request(base + "/api/ping", b"{}", {"X-Token": token}), timeout=10))["ok"]
    finally:
        for p in ps:
            p.kill()
            p.wait()


def test_many_pages_and_calls_at_once(app):
    a = app()
    srv = server.make_server(a)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    bad, done = [], []

    def one(n):
        try:
            r = json.load(ask(urllib.request.Request(f"http://127.0.0.1:{srv.server_port}/api/" + ("state" if n % 2 else "settings"), json.dumps({} if n % 2 else {"project": f"p{n}"}).encode(), {"X-Token": a.token}), timeout=20))
            (bad if "error" in r else done).append(r)
        except Exception as e:
            bad.append(e)
    ts = [threading.Thread(target=one, args=(n,)) for n in range(60)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    srv.shutdown()
    assert not bad and len(done) == 60


@pytest.mark.skipif(os.name == "nt", reason="stands in with a shell script")
def test_converter_that_hangs_is_stopped(tmp_path, monkeypatch):
    from loader import engine
    fake = tmp_path / "ffmpeg"
    fake.write_text("#!/bin/sh\necho speed=1x\nexec sleep 60\n")
    fake.chmod(0o755)
    monkeypatch.setattr(engine, "tool", lambda n: str(fake))
    monkeypatch.setattr(engine, "STALL", 1)
    t = time.time()
    with pytest.raises(RuntimeError, match="stopped"):
        engine.run_ffmpeg(["-i", "x", tmp_path / "out.mp4"], 10, lambda *a: None)
    assert time.time() - t < 6


def test_says_what_is_missing_on_the_disk_before_it_starts(tmp_path, monkeypatch):
    from loader import engine, formats
    assert all("\n" not in m or len(m.split("\n")) == 2 for _, _, m in engine.ERRORS + engine.LOCAL_ERRORS)

    class Y:
        def __init__(self, o):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass
    monkeypatch.setattr(engine, "base_opts", lambda c: {})
    monkeypatch.setattr(engine, "_out", open(os.devnull, "w"))
    monkeypatch.setattr(engine.shutil, "disk_usage", lambda p: type("U", (), {"free": 5e9})())
    monkeypatch.setattr(formats, "pick", lambda f, s: f)
    info = {"title": "x", "duration": 9, "formats": [{"filesize": 4e9}, {"filesize": 1e8}]}
    with pytest.raises(engine.UserError, match="8.2 GB") as e:
        engine.download(type("L", (), {"YoutubeDL": Y}), {"spec": {"format": "mkv"}, "cfg": {}, "folder": str(tmp_path), "tmp": str(tmp_path / "t"), "url": "u", "info": info})
    assert e.value.code == "disk"


# ---------------------------------------------------------------- a full drive, and the separator

GB = 1e9


@pytest.fixture
def parted(tmp_path, monkeypatch):
    """A computer with a graphics card of 12 GB, and a drive with as much space as the test says."""
    from loader import separate as P
    free = {"is": 0}
    monkeypatch.delenv("OL_NET", raising=False)
    monkeypatch.setattr(P, "DATA", tmp_path / "data")
    (tmp_path / "data").mkdir()
    monkeypatch.setattr(P, "PLACE", tmp_path / "data/separator-place.txt")
    monkeypatch.setattr(P, "STATE", tmp_path / "data/separator/state.json")
    monkeypatch.setattr(P, "HERE", P.HERE)
    monkeypatch.setattr(P, "ways", lambda: [("card", "win"), ("cpu", "win")])
    monkeypatch.setattr(P, "memory", lambda: 12 * P.GB)
    monkeypatch.setattr(P.shutil, "disk_usage", lambda p: type("U", (), {"free": free["is"]})())
    P.settle()
    return P, free


@pytest.mark.parametrize("free, best, nets", [(9, True, ["large", "small", "polar", "polar"]), (3, True, ["small", "polar", "polar"]), (3, False, ["small", "polar", "polar"]), (1.2, True, ["polar", "polar"]), (0.4, True, [])])
def test_a_drive_with_less_space_gets_a_smaller_network(parted, free, best, nets):
    P, disk = parted
    disk["is"] = free * GB
    assert [x[0] for x in P.fitting(P.plan(["voice", "music"], best), ["voice", "music"])[0]] == nets
    p = P.about()["plans"][("best:" if best else "") + "voice"]
    assert bool(p["need"]) is not bool(nets) and p["less"] is (bool(nets) and nets[0] != ("large" if best else "small"))


def test_no_space_is_told_before_the_song_is_fetched(parted, tmp_path, monkeypatch):
    from loader import engine, local
    P, disk = parted
    disk["is"] = 0.4 * GB
    monkeypatch.setattr(engine, "_out", open(os.devnull, "w"))
    (tmp_path / "a.wav").write_bytes(b"x")
    ask = {"spec": {"format": "wav", "stem": "music+voice"}, "cfg": {}, "folder": str(tmp_path), "tmp": str(tmp_path / "t"), "url": "u", "srcs": [{"path": str(tmp_path / "a.wav")}]}
    for go in (lambda: engine.download(None, ask), lambda: local.make(ask)):  # None: nothing of yt-dlp may be touched
        with pytest.raises(engine.UserError, match=r"ต้องว่าง \d{3}\sMB ตอนนี้ว่าง 400\sMB") as e:
            go()
        assert e.value.code == "room" and len(e.value.msg.split("\n")) == 2


def test_separator_moves_to_another_drive_and_back(parted, tmp_path, monkeypatch):
    P, disk = parted
    disk["is"], home = 9 * GB, tmp_path / "data/separator"
    home.mkdir()
    (home / "small.bin").write_bytes(b"weights")
    (home / "win-1/onnx").mkdir(parents=True)
    (home / "win-1/onnx/a.dll").write_bytes(b"lib")
    P.keep(**{"small/card": 0.1})
    other, real = tmp_path / "ไดรฟ์ D", os.stat
    other.mkdir()
    monkeypatch.setattr(P.os, "stat", lambda p, *a, **k: type("T", (), {"st_dev": 2})() if str(p) == str(other) else real(p, *a, **k))
    P.move(other)
    there = other / P.FOLDER
    assert P.HERE == there and (there / "small.bin").read_bytes() == b"weights" and (there / "win-1/onnx/a.dll").is_file()
    assert not (home / "small.bin").exists() and not (home / "win-1").exists() and P.state() == {"small/card": 0.1}
    assert P.about()["place"] == str(there) and P.room(["small.bin", "win"]) == (0, 0)
    there.rename(other / "gone")  # the drive is not there today
    assert P.about()["place"] == ""
    (other / "gone").rename(there)
    P.move(tmp_path)  # the program's own drive
    assert P.HERE == home and (home / "small.bin").is_file() and not there.exists() and not P.PLACE.exists()
    with P.alone(lambda: None), pytest.raises(Exception, match="รอให้แยกเสียง"):
        P.move(other)


def test_song_as_it_is_after_all(app):
    a = app()
    j = add(a)
    assert until(lambda: j["status"] == "done" and not a.jobs.procs)
    was = {**j["spec"], "stem": "music", "best": True}
    j.update(status="error", error={"code": "room", "msg": "x"}, spec=was)
    a.jobs.act(j["id"], "whole")
    assert "stem" not in j["spec"] and "best" not in j["spec"] and "stem" in was and until(lambda: j["status"] == "done")


def test_nothing_is_asked_for_before_the_site_hands_it_out(monkeypatch, tmp_path):
    from loader import engine
    slept, asked = [], []
    monkeypatch.setattr(engine.time, "sleep", slept.append)
    monkeypatch.setattr(engine.time, "time", lambda: 1000)

    class Y:
        def urlopen(self, r):
            asked.append(list(slept))
            raise OSError("enough")
    f = {"url": "https://a.test/x", "protocol": "https", "available_at": 1005}
    assert engine.ranges(Y(), f, 8) is None and asked == [[5]]
    engine.until({"available_at": 900}, {})
    engine.until({"available_at": 9999})
    assert slept == [5, 0, 60]


@pytest.mark.parametrize("do", ["make", "download"])
def test_the_worker_says_the_reason_itself(tmp_path, do):
    """Run as the program runs it: a second copy of engine.py would have another UserError, and the reason would be lost."""
    site = tmp_path / "site"
    site.mkdir()
    (site / "sitecustomize.py").write_text("import shutil\nshutil.disk_usage = lambda p: type('U', (), {'free': 4e8})()")
    (tmp_path / "a.wav").write_bytes(b"x")
    ask = {"do": do, "spec": {"format": "wav", "stem": "music"}, "cfg": {}, "folder": str(tmp_path), "tmp": str(tmp_path / "t"), "url": "u", "srcs": [{"path": str(tmp_path / "a.wav")}]}
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(site), str(ROOT / "app")]), "OL_HOME": str(tmp_path / "home")}
    env.pop("OL_NET", None)
    r = subprocess.run([sys.executable, "-m", "loader.engine", "--light"], input=json.dumps(ask), capture_output=True, encoding="utf-8", env=env, timeout=60)
    assert json.loads(r.stdout.splitlines()[-1])["code"] == "room", r.stderr[-800:]
