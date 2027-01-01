"""Signing in to a site once, for clips it shows only to people it knows.

The person signs in with the computer's own browser, in a window and a profile of its own. Once the site knows them, that site's
cookies are kept here, the window closes and the profile is thrown away. They are used only for a clip that asks for them.
"""
import json
import os
import shutil
import socket
import subprocess
import tempfile
import threading
import time
import urllib.request
from pathlib import Path
from urllib.parse import urlsplit

from .osutil import POPEN, jot, kill_tree, tie
from .paths import DATA, MAC, WIN

KEPT = DATA / "login"
# name, addresses that belong to it, where to sign in, whose cookies to keep, and the cookies that are there once signed in (one of each group)
SITES = {
    "youtube": ("YouTube", ("youtube.com", "youtu.be", "youtube-nocookie.com", "music.apple.com"),  # songs from Apple's lists are found on YouTube
                "https://accounts.google.com/ServiceLogin?service=youtube&continue=https%3A%2F%2Fwww.youtube.com%2Fsignin%3Faction_handle_signin%3Dtrue%26app%3Ddesktop%26next%3D%252F",
                "youtube.com", (("LOGIN_INFO",), ("SAPISID", "__Secure-1PAPISID", "__Secure-3PAPISID"))),
    "instagram": ("Instagram", ("instagram.com",), "https://www.instagram.com/accounts/login/", "instagram.com", (("sessionid",),)),
    "facebook": ("Facebook", ("facebook.com", "fb.watch"), "https://www.facebook.com/login", "facebook.com", (("c_user",), ("xs",))),
    "x": ("X", ("x.com", "twitter.com"), "https://x.com/login", "x.com", (("auth_token",),)),
    "tiktok": ("TikTok", ("tiktok.com",), "https://www.tiktok.com/login", "tiktok.com", (("sessionid",),)),
}
if os.environ.get("OL_SITE"):  # the tests' own site
    SITES.update(json.loads(os.environ["OL_SITE"]))
ASKS = ("bot", "age", "members", "private", "login", "cookies")  # what a site says when a login would help


def under(host, tops):
    return any(host == t or host.endswith("." + t) for t in tops)


def site(url):
    """Which of these sites a link belongs to, or None."""
    if str(url).startswith("ytsearch"):
        return "youtube"
    host = (urlsplit(str(url)).hostname or "").lower()
    return next((k for k, s in SITES.items() if under(host, s[1])), None)


# ---- what is kept: one file a site. On Windows only this Windows account can read it, elsewhere only this user

def _sealed(raw, back=False):
    if not WIN:
        return raw
    import ctypes
    from ctypes import wintypes as w

    class Blob(ctypes.Structure):
        _fields_ = [("n", w.DWORD), ("p", ctypes.POINTER(ctypes.c_char))]
    k, c = ctypes.WinDLL("kernel32"), ctypes.WinDLL("crypt32")
    k.LocalFree.argtypes = [ctypes.c_void_p]
    buf, out = ctypes.create_string_buffer(raw, len(raw)), Blob()
    given = Blob(len(raw), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    if not (c.CryptUnprotectData if back else c.CryptProtectData)(ctypes.byref(given), None, None, None, None, 1, ctypes.byref(out)):
        raise OSError("DPAPI")
    try:
        return ctypes.string_at(out.p, out.n)
    finally:
        k.LocalFree(out.p)


def keep(key, cookies):
    KEPT.mkdir(parents=True, exist_ok=True)
    rows = ["\t".join((c["domain"], "TRUE" if c["domain"].startswith(".") else "FALSE", c.get("path") or "/", "TRUE" if c.get("secure") else "FALSE",
                       str(int(c["expires"]) if c.get("expires", -1) > 0 else int(time.time()) + 180 * 86400), c["name"], c["value"]))
            for c in cookies if not set("\t\r\n") & set(c["name"] + c["value"])]
    tmp = KEPT / f"{key}.tmp"
    with open(os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC | getattr(os, "O_BINARY", 0), 0o600), "wb") as f:
        f.write(_sealed(("# Netscape HTTP Cookie File\n\n" + "\n".join(rows) + "\n").encode()))
    os.replace(tmp, KEPT / key)


def text(key):
    """The cookies as yt-dlp reads them, or None."""
    try:
        return _sealed((KEPT / key).read_bytes(), True).decode() if key in SITES else None
    except FileNotFoundError:
        return None
    except (OSError, ValueError) as e:
        jot(f"[login] {key} cannot be read: {e!r}")
        return None


def forget(key):
    if key in SITES:
        (KEPT / key).unlink(missing_ok=True)


def have():
    """When each site was signed in to."""
    return {k: (KEPT / k).stat().st_mtime for k in SITES if (KEPT / k).is_file()}


# ---- the browser

def browser():
    """Edge, Chrome or Brave, whichever is here. A real one: sites turn sign-ins inside other programs away."""
    if os.environ.get("OL_BROWSER"):
        return os.environ["OL_BROWSER"]
    if WIN:
        roots = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        found = [os.path.join(r, n) for n in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe", r"BraveSoftware\Brave-Browser\Application\brave.exe") for r in roots if r]
    elif MAC:
        found = [f"{r}/{n}.app/Contents/MacOS/{n}" for n in ("Google Chrome", "Microsoft Edge", "Brave Browser") for r in ("/Applications", str(Path.home() / "Applications"))]
    else:
        found = [shutil.which(n) or "" for n in ("google-chrome", "chromium", "microsoft-edge", "brave-browser")]
    return next((p for p in found if p and os.path.isfile(p)), None)


class Talk:
    """A line to the browser itself. It is asked for cookies and open windows, and never looks into a page."""

    def __init__(self, port, p, limit=25):
        from websockets.sync.client import connect
        ask, end = urllib.request.build_opener(urllib.request.ProxyHandler({})).open, time.time() + limit
        while True:
            try:
                with ask(f"http://127.0.0.1:{port}/json/version", timeout=3) as r:
                    at = json.load(r)["webSocketDebuggerUrl"]
                break
            except (OSError, ValueError, KeyError):
                if time.time() > end or p.poll() is not None:
                    raise OSError("the browser does not answer") from None
                time.sleep(0.2)
        self.n, self.ws = 0, connect(at, sock=socket.create_connection(("127.0.0.1", port), 5), max_size=None, open_timeout=10).__enter__()

    def __call__(self, what, **kw):
        self.n += 1
        self.ws.send(json.dumps({"id": self.n, "method": what, "params": kw}))
        while True:
            m = json.loads(self.ws.recv(timeout=10))
            if m.get("id") == self.n:
                return m.get("result") or {}


def signed(cookies, groups):
    names = {c["name"] for c in cookies if c["value"]}
    return all(names & set(g) for g in groups)


def sign_in(key, limit=900):
    """Opens the window and waits. True: signed in and kept. False: the person closed it."""
    _, _, start, top, groups = SITES[key]
    KEPT.mkdir(parents=True, exist_ok=True)
    for d in KEPT.glob("browser-*"):  # from a time the program was ended meanwhile
        shutil.rmtree(d, ignore_errors=True)
    home, p, talk = tempfile.mkdtemp(prefix="browser-", dir=KEPT), None, None
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        port = s.getsockname()[1]
    try:
        p = tie(subprocess.Popen([browser(), f"--app={start}", f"--user-data-dir={home}", f"--remote-debugging-port={port}", "--no-first-run", "--no-default-browser-check", "--window-size=520,760"],
                                 stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **POPEN))
        talk, end = Talk(port, p), time.time() + limit
        mine = lambda: [c for c in talk("Storage.getCookies").get("cookies") or [] if under(c["domain"].lstrip("."), (top,))]
        seen = False
        while time.time() < end:
            if signed(mine(), groups):
                time.sleep(1.5)  # the rest of them come right after
                keep(key, mine())
                return True
            pages = any(t["type"] == "page" for t in talk("Target.getTargets").get("targetInfos") or [])
            if seen and not pages:  # on a Mac the browser lives on without a window
                return False
            seen = seen or pages
            time.sleep(0.7)
        return False
    except Exception as e:
        if talk:  # it was there, and is gone: the window was closed
            return False
        raise OSError(f"{type(e).__name__}: {e}") from e
    finally:
        try:
            if talk:
                talk("Browser.close")
        except Exception:
            pass
        if p:
            try:
                p.wait(6)
            except subprocess.TimeoutExpired:
                kill_tree(p)
        for _ in range(12):  # Windows lets go of the files a moment later
            shutil.rmtree(home, ignore_errors=True)
            if not os.path.exists(home):
                break
            time.sleep(0.5)


class Login:
    """What the page sees of it, and the one window there is at a time."""

    def __init__(self, bus, then):
        self.bus, self.then, self.lock, self.busy, self.wrong, self.shown = bus, then, threading.Lock(), "", "", set()

    @property
    def state(self):
        return {"can": bool(browser()), "busy": self.busy, "wrong": self.wrong, "have": have(), "sites": {k: {"name": s[0], "hosts": s[1]} for k, s in SITES.items()}}

    def tell(self):
        self.bus.send("login", self.state)

    def start(self, key):
        if key not in SITES:
            raise ValueError("site")
        with self.lock:
            if self.busy or not browser():
                return
            self.busy, self.wrong = key, ""
        self.shown.add(key)
        threading.Thread(target=self._run, args=(key,), daemon=True).start()
        self.tell()

    def needed(self, url, error):
        """A clip with an age limit: the window comes by itself, the first time. Closed without signing in, it stays away until asked for."""
        key = site(url)
        if not key or (error or {}).get("code") not in ASKS:
            return
        if error["code"] == "age" and key not in self.shown and key not in have():
            self.start(key)
        else:
            self.tell()  # one that ran out is no longer there

    def _run(self, key):
        ok = False
        try:
            ok = sign_in(key)
        except Exception as e:
            jot(f"[login] {key}: {e!r}")
            self.wrong = "เปิดหน้าต่างล็อกอินไม่ได้ ลองอีกครั้ง"
        self.busy = ""
        if ok:
            self.shown.discard(key)  # when it runs out some day, the window may come by itself again
        self.tell()
        if ok:
            self.then(key)

    def out(self, key):
        forget(key)
        self.shown.add(key)  # signed out on purpose
        self.tell()
