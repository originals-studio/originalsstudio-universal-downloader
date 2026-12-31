"""The program replacing itself, for real: an installed copy, a place with a newer one, and processes that take over from each other."""
import functools
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
NOW = re.search(r'"(.+)"', (ROOT / "app/loader/__init__.py").read_text())[1]


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class Box:
    """One computer with the program on it, and the place it looks for newer ones."""

    def __init__(self, tmp):
        self.home, self.place, self.pids = tmp / "home", tmp / "place", set()
        self.place.mkdir()
        shutil.copytree(ROOT / "app", self.home / "app", ignore=shutil.ignore_patterns("__pycache__"))
        self.srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(self.place)))
        threading.Thread(target=self.srv.serve_forever, daemon=True).start()
        self.env = {**os.environ, "OL_HOME": str(self.home), "PYTHONPATH": str(self.home / "app"), "OL_HEADLESS": "1", "OL_PORT": "0", "OL_UPDATE_WAIT": "0",
                    "OL_UPDATE_URL": f"http://127.0.0.1:{self.srv.server_port}/latest.json", "no_proxy": "127.0.0.1", "PYTHONDONTWRITEBYTECODE": "1"}
        self.at = self.home / "data/instance.json"

    def offer(self, v, change=None, sha=None, extra=None):
        src = self.place / "src"
        shutil.rmtree(src, ignore_errors=True)
        shutil.copytree(ROOT / "app", src, ignore=shutil.ignore_patterns("__pycache__", "engine-backup"))
        f = src / "loader/__init__.py"
        f.write_text(f.read_text().replace(NOW, v))
        if change:
            change(src)
        with zipfile.ZipFile(self.place / f"app-{v}.zip", "w") as z:
            for p in src.rglob("*"):
                z.write(p, p.relative_to(src).as_posix())
            for n in extra or []:
                z.writestr(n, "x")
        h = sha or hashlib.sha256((self.place / f"app-{v}.zip").read_bytes()).hexdigest()
        (self.place / "latest.json").write_text(json.dumps({"version": v, "file": f"app-{v}.zip", "sha256": h, "notes": ["เร็วขึ้น", "ข้อสอง"]}))

    def open(self):
        self.at.unlink(missing_ok=True)
        p = subprocess.Popen([sys.executable, "-m", "loader"], cwd=self.home / "app", env=self.env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
        threading.Thread(target=p.wait, daemon=True).start()  # once it is over it is gone, as it would be on a desk
        self.wait_open()

    def wait_open(self, not_token=None):
        for _ in range(300):
            try:
                i = json.loads(self.at.read_text())
                if i["token"] != not_token:
                    self.i = i
                    self.pids |= {int(p) for p in subprocess.run(["pgrep", "-f", "^" + re.escape(sys.executable) + " -m loader$"], capture_output=True, text=True).stdout.split()
                                  if os.path.exists(f"/proc/{p}") and str(self.home).encode() in Path(f"/proc/{p}/environ").read_bytes()}
                    return
            except (OSError, ValueError, KeyError):
                pass
            time.sleep(0.1)
        raise AssertionError("did not open: " + self.log())

    def call(self, what):
        r = urllib.request.Request(f"http://127.0.0.1:{self.i['port']}/api/{what}", b"{}", {"X-Token": self.i["token"]})
        return json.load(urllib.request.build_opener(urllib.request.ProxyHandler({})).open(r, timeout=100))

    def until(self, ok):
        for _ in range(300):
            s = self.call("state")
            if ok(s["self"]):
                return s
            time.sleep(0.1)
        raise AssertionError((s["self"], self.log()))

    def log(self):
        f = self.home / "data/log.txt"
        return f.read_text()[-3000:] if f.exists() else ""

    def kill(self):
        for p in self.pids:
            try:
                os.kill(p, signal.SIGKILL)
            except OSError:
                pass
        time.sleep(0.3)


@pytest.fixture
def box(tmp_path):
    b = Box(tmp_path)
    yield b
    b.kill()
    b.srv.shutdown()


def test_opens_again_as_the_new_version(box):
    box.offer("9.0.0")
    box.open()
    s = box.until(lambda x: x["ready"])
    assert s["version"] == NOW and s["self"]["ready"] == "9.0.0" and s["self"]["notes"] == ["เร็วขึ้น", "ข้อสอง"]
    settings = box.home / "data/settings.json"
    settings.write_text(json.dumps({"project": "คงอยู่"}))
    last = box.i["token"]
    assert box.call("update_restart") == {"ok": True}
    box.wait_open(last)
    s = box.call("state")
    assert s["version"] == "9.0.0" and s["self"]["fresh"] and s["self"]["notes"][0] == "เร็วขึ้น" and not s["self"]["ready"]
    assert s["settings"]["project"] == "คงอยู่"
    assert not box.call("state")["self"]["fresh"]  # said once
    time.sleep(1)
    assert not (box.home / "app.old").exists() and not (box.home / "update").exists()


def test_next_opening_takes_it_too(box):
    box.offer("9.0.0")
    box.open()
    box.until(lambda x: x["ready"])
    box.kill()
    box.open()
    assert box.call("state")["version"] == "9.0.0"


def test_one_that_does_not_start_is_never_used(box):
    box.offer("9.0.0", lambda d: (d / "loader/server.py").write_text("def broken(:\n"))
    box.open()
    s = box.until(lambda x: x["error"])
    assert not s["self"]["ready"] and "9.0.0" in s["self"]["error"] and not (box.home / "update/new").exists()
    box.kill()
    box.open()
    assert box.call("state")["version"] == NOW
    box.offer("9.0.1")  # and the next good one is taken
    assert box.call("update_check")["state"]["ready"] == "9.0.1"


def test_one_that_never_shows_its_window_goes_back(box):
    box.offer("9.0.0")
    box.open()
    box.until(lambda x: x["ready"])
    box.kill()
    box.env["OL_UPDATE_URL"] = "http://127.0.0.1:9/latest.json"
    for _ in range(3):
        box.open()  # nobody asks for the state: the page never came
        assert "9.0.0" in (box.home / "app/loader/__init__.py").read_text()
        box.kill()
    box.open()
    s = box.call("state")
    assert s["version"] == NOW and s["self"]["back"] == "9.0.0"


def test_wrong_fingerprint_and_older_ones_are_left(box, monkeypatch):
    box.offer("9.0.0", sha="0" * 64)
    box.open()
    s = box.until(lambda x: x["error"])
    assert not s["self"]["ready"]
    box.offer("0.9.0")
    assert box.call("update_check")["state"] == {**box.call("state")["self"], "ready": "", "error": ""}
    box.offer("9.0.2", extra=["../../outside.txt"])
    assert not box.call("update_check")["state"]["ready"] and not list(box.home.parent.rglob("outside.txt"))


@pytest.mark.parametrize("works", [True, False])
def test_other_libraries_come_first(box, works):
    uv = box.home / "bin/uv"
    uv.parent.mkdir()
    uv.write_text(f"#!/bin/sh\necho \"$@\" >> '{box.home}/uv.txt'\nexit {0 if works else 1}\n")
    uv.chmod(0o755)
    for n in ("ffmpeg", "ffprobe"):
        os.symlink(shutil.which(n), box.home / "bin" / n)
    (box.home / "data").mkdir(exist_ok=True)
    (box.home / "data/engine.json").write_text(json.dumps({"version": "x", "checked": time.time()}))
    box.offer("9.0.0", lambda d: (d / "requirements.txt").write_text("yt-dlp\nother==2\n"))
    box.open()
    box.until(lambda x: x["ready"])
    assert not (box.home / "uv.txt").exists()  # not while the program is in use
    box.kill()
    box.open()
    assert "requirements.txt" in (box.home / "uv.txt").read_text()
    assert box.call("state")["version"] == ("9.0.0" if works else NOW)


def install(box, before=None):
    """What an installer does last. before: the version it found on this computer."""
    uv = box.home / "bin/uv"
    uv.parent.mkdir(exist_ok=True)
    uv.write_text(f"#!/bin/sh\necho \"$@\" >> '{box.home}/uv.txt'\n")
    uv.chmod(0o755)
    if before:
        shutil.copytree(box.home / "app", box.home / "app.before")
        f = box.home / "app.before/loader/__init__.py"
        f.write_text(f.read_text().replace(NOW, before))
    r = subprocess.run([sys.executable, "-m", "loader", "--newest"], cwd=box.home, env=box.env, capture_output=True, text=True, timeout=100)
    assert r.returncode == 0 and not (box.home / "app.before").exists() and not box.at.exists(), r.stderr
    return re.search(r"installed (\S+)", r.stdout)[1]


def test_an_old_installer_installs_the_newest(box):
    box.offer("9.0.0")
    (box.home / "data").mkdir()
    (box.home / "data/update.json").write_text(json.dumps({"fails": {"9.0.0": 3}, "back": "9.0.0"}))  # whatever was before does not count
    assert install(box, before="8.0.0") == "9.0.0"
    assert "--upgrade yt-dlp" in (box.home / "uv.txt").read_text()  # the engine as well
    box.open()
    s = box.call("state")
    assert s["version"] == "9.0.0" and not s["self"]["fresh"] and not s["self"]["ready"] and not s["self"]["back"]


def test_the_newest_installer_changes_nothing(box):
    box.offer(NOW)
    assert install(box) == NOW


@pytest.mark.parametrize("before,after", [("8.0.0", "8.0.0"), ("0.9.0", NOW), (None, NOW)])
def test_installing_without_internet(box, before, after):
    box.env["OL_UPDATE_URL"] = "http://127.0.0.1:9/latest.json"
    assert install(box, before) == after and not (box.home / "uv.txt").exists()
    box.open()
    assert box.call("state")["version"] == after


def test_installing_when_the_newest_is_broken(box):
    box.offer("9.0.0", lambda d: (d / "loader/server.py").write_text("def broken(:\n"))
    assert install(box) == NOW


def test_no_place_no_updates(box):
    box.env["OL_UPDATE_URL"] = ""
    box.open()
    assert box.call("state")["self"]["on"] is False


def test_publish(tmp_path):
    run = lambda *a: subprocess.run([sys.executable, str(ROOT / "build/publish.py"), str(tmp_path), *a], capture_output=True, text=True, timeout=100)
    assert run().returncode and run("ใหม่").returncode == 0
    x = json.loads((tmp_path / "latest.json").read_text())
    assert x["version"] == NOW and hashlib.sha256((tmp_path / x["file"]).read_bytes()).hexdigest() == x["sha256"]
    assert run("ซ้ำ").returncode  # the same version twice
