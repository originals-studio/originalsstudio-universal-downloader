"""Signing in once for clips with an age limit: a real browser on a site of our own, and real workers.   python -m pytest tests/test_login.py"""
import json
import os
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest
from test_engine import call, env, get  # noqa: F401

from loader import login as L

ONE = {"fake": ["Fake", ["fake.test"], "", "fake.test", [["sid"]]]}


@pytest.fixture
def home(env, tmp_path, monkeypatch):  # noqa: F811
    monkeypatch.setenv("OL_HOME", str(tmp_path / "home"))
    monkeypatch.setenv("OL_SITE", json.dumps(ONE))
    monkeypatch.setitem(L.SITES, "fake", ONE["fake"])
    monkeypatch.setattr(L, "KEPT", tmp_path / "home/data/login")
    return tmp_path


def know(value="new"):
    L.keep("fake", [{"name": "sid", "value": value, "domain": ".fake.test", "path": "/", "secure": True, "expires": -1}])


def test_whose_link():
    assert [L.site(u) for u in ("https://www.youtube.com/watch?v=1", "https://youtu.be/1", "ytsearch15:song", "https://music.apple.com/th/album/1", "https://notyoutube.com/1",
                                "https://youtube.com.evil.test/1", "https://twitter.com/a", "nonsense")] == ["youtube", "youtube", "youtube", "youtube", None, None, "x", None]


def test_kept_for_this_person_only(home):
    know()
    f = L.KEPT / "fake"
    assert "sid\tnew" in L.text("fake") and list(L.have()) == ["fake"]
    if L.WIN:
        assert b"new" not in f.read_bytes()
    else:
        assert f.stat().st_mode & 0o77 == 0
    f.write_bytes(b"\xff\xfe broken")
    assert L.text("fake") is None
    L.forget("fake")
    assert L.text("fake") is None and not L.have()


def test_age_limit(home):
    for clip in ("adult", "adult-quiet"):
        assert call("probe", f"https://fake.test/{clip}")[-1]["code"] == "age"
    know()
    for clip in ("adult", "adult-quiet"):
        v = call("probe", f"https://fake.test/{clip}", cfg={"cookies": "file", "cookieFile": ""})[-1]["value"]
        assert v["qualities"] and v["_info"]["_login"]
    assert get(home, "https://fake.test/adult", format="mp3", quality=0)[0]["path"].endswith(".mp3")
    m = call("download", "https://fake.test/adult", info=v["_info"], spec={"format": "mp3"}, folder=str(home / "b"), tmp=str(home / "u"))[-1]  # as the page does it: read a moment ago
    assert m["ev"] == "result", m
    assert "_login" not in call("probe", "https://fake.test/clip")[-1]["value"]["_info"]  # others are still asked for as anyone


def test_login_that_does_not_help(home):
    know()
    m = call("probe", "https://fake.test/adult-never")[-1]
    assert m["code"] == "age" and m["msg"].startswith("บัญชีที่ล็อกอินไว้") and L.have()
    know("old")
    m = call("probe", "https://fake.test/adult")[-1]
    assert m["code"] == "age" and m["msg"].startswith("การล็อกอินหมดอายุ") and not L.have()


class Door(BaseHTTPRequestHandler):
    """The site's sign-in page: lets the browser in after a moment, without anyone pressing anything."""
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        if self.path == "/in":
            self.send_header("Set-Cookie", "sid=new; HttpOnly; Path=/")
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        Door.seen.append((self.path, self.headers.get("User-Agent")))
        self.wfile.write(b"<script>document.title=String(navigator.webdriver);" + {"/door": b"setTimeout(()=>location='/in',1500)", "/shut": b"setTimeout(()=>close(),1500)"}.get(self.path, b"") + b"</script>")


@pytest.fixture
def door(home, monkeypatch):
    real = os.environ.get("OL_BROWSER") or L.browser()
    if not real:
        pytest.skip("no browser here")
    if sys.platform.startswith("linux"):
        sh = home / "browser.sh"
        sh.write_text(f'#!/bin/sh\nexec "{real}" --no-sandbox --headless=new "$@"\n')
        sh.chmod(0o755)
        monkeypatch.setenv("OL_BROWSER", str(sh))
    s = ThreadingHTTPServer(("127.0.0.1", 0), Door)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    Door.seen = []
    for k, page in (("lets", "door"), ("shut", "shut"), ("waits", "wait")):
        monkeypatch.setitem(L.SITES, k, [k, [f"{k}.test"], f"http://127.0.0.1:{s.server_port}/{page}", "127.0.0.1", [["sid"]]])
    yield s
    s.shutdown()


class Ear:
    def __init__(self):
        self.said = []

    def send(self, kind, value):
        self.said.append(value)


def settle(one, limit=40):
    end = time.time() + limit
    while one.busy and time.time() < end:
        time.sleep(0.1)
    assert not one.busy


def test_window_comes_once_and_keeps_the_login(door):
    went, ear = [], Ear()
    one = L.Login(ear, went.append)
    one.needed("https://lets.test/1", {"code": "gone"})
    one.needed("https://other.test/1", {"code": "age"})
    assert not one.busy
    one.needed("https://lets.test/1", {"code": "age"})
    one.needed("https://shut.test/1", {"code": "age"})  # one window at a time
    assert one.busy == "lets"
    settle(one)
    assert went == ["lets"] and "sid\tnew" in L.text("lets") and ear.said[-1]["have"]["lets"] and not ear.said[-1]["busy"]
    assert not list(L.KEPT.glob("browser-*"))  # nothing of the browser stays
    one.needed("https://lets.test/1", {"code": "age"})
    assert not one.busy  # there is a login: a window would change nothing


def test_closed_without_signing_in(door):
    went = []
    one = L.Login(Ear(), went.append)
    one.needed("https://shut.test/1", {"code": "age"})
    assert one.busy == "shut"
    settle(one)
    assert not went and not one.wrong and not L.have() and not list(L.KEPT.glob("browser-*"))
    one.needed("https://shut.test/2", {"code": "age"})
    assert not one.busy  # not again by itself
    one.start("shut")
    assert one.busy  # but when asked
    settle(one)


def test_browser_that_does_not_open(door, monkeypatch, tmp_path):
    bad = shutil.which("true") or sys.executable
    monkeypatch.setenv("OL_BROWSER", bad)
    one = L.Login(Ear(), None)
    one.start("lets")
    settle(one)
    assert one.wrong and not L.have()
