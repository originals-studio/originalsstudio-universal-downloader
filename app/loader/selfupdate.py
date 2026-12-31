"""Keeps the program itself current.

A newer version is fetched quietly, checked against its fingerprint and started once out of sight. Only when that went well
does it wait in HOME/update, and it takes the old one's place the next time the program opens, before anything is in use.
The old one stays until the new one has shown its window; if that does not happen in three starts, the old one comes back.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
import zipfile
from pathlib import Path
from urllib.parse import urljoin

from . import __version__
from .osutil import POPEN
from .paths import APP_DIR, DATA, HOME, LOG, MAC, WIN, python, tool
from .store import JsonFile

SOURCE = "https://raw.githubusercontent.com/originals-studio/originalsstudio-universal-downloader/main/updates/latest.json"
SPOT, OLD, BEFORE = HOME / "update", HOME / "app.old", HOME / "app.before"  # BEFORE: what an installer found
NEW, READY = SPOT / "new", SPOT / "ready.json"
AFTER = DATA / "restart"  # the number of the process a new one has to wait for
STARTS, FAILS, MOST = 3, 3, 300_000_000


def note(text):
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(f"\n[program] {text}\n")


def source():
    return os.environ.get("OL_UPDATE_URL", SOURCE)  # set to nothing: the program stays as it is


def installed():
    """Only the installed copy may be replaced, never a working copy of the code."""
    return APP_DIR == (HOME / "app").resolve()


def number(v):
    if not re.fullmatch(r"\d{1,4}\.\d{1,4}\.\d{1,4}", v or ""):
        raise ValueError("version")
    return tuple(map(int, v.split(".")))


def read(path):
    try:
        x = json.loads(path.read_text("utf-8"))
        return x if isinstance(x, dict) else {}
    except (OSError, ValueError):
        return {}


def latest():
    """What the newest version is, from the one address we trust."""
    from .ffmpeg_setup import _context
    url = source()
    if not re.match(r"https://|http://127\.0\.0\.1[:/]", url):
        raise ValueError("address")
    with urllib.request.urlopen(urllib.request.Request(url, headers={"Cache-Control": "no-cache"}), timeout=25, context=_context() if url.startswith("https") else None) as r:
        x = json.loads(r.read(100_000))
    number(x["version"])
    if not re.fullmatch(r"[\w.-]+\.zip", x["file"]) or not re.fullmatch(r"[0-9a-f]{64}", x["sha256"]):
        raise ValueError("latest.json")
    return {"version": x["version"], "url": urljoin(url, x["file"]), "sha256": x["sha256"], "notes": [str(n)[:200] for n in x.get("notes", [])][:8]}


def unpack(pack, to):
    shutil.rmtree(to, ignore_errors=True)
    with zipfile.ZipFile(pack) as z:
        if sum(i.file_size for i in z.infolist()) > MOST:
            raise ValueError("too large")
        for i in z.infolist():
            if (to / i.filename).resolve() != to.resolve() and to.resolve() not in (to / i.filename).resolve().parents:
                raise ValueError("a file outside its folder")
        z.extractall(to)


def says(folder):
    m = re.search(r'__version__ = "([^"]+)"', (folder / "loader/__init__.py").read_text("utf-8"))
    return m and m[1]


def needs(folder):
    try:
        return (folder / "requirements.txt").read_text("utf-8").split()
    except OSError:
        return []


def starts(folder):
    """Start that copy out of sight, with its own empty data, and see that it answers."""
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        env = {**os.environ, "OL_CHECK": "1", "OL_HOME": t, "PYTHONPATH": str(folder), "PYTHONUTF8": "1"}
        r = subprocess.run([python(), "-m", "loader"], cwd=folder, env=env, capture_output=True, encoding="utf-8", errors="replace", timeout=150, **POPEN)
    if r.returncode == 0 and f"starts {says(folder)}" in r.stdout:
        return True
    note(f"{says(folder)} did not start ({r.returncode})\n{r.stderr[-2000:]}")
    return False


def libraries(folder):
    r = subprocess.run([tool("uv"), "pip", "install", "--python", python(), "-r", str(folder / "requirements.txt")], capture_output=True, encoding="utf-8", errors="replace", timeout=600, **POPEN)
    if r.returncode:
        note(f"libraries: {r.stderr[-2000:]}")
    return r.returncode == 0


# ---- when the program opens, before anything of it is in use

def _move(a, b, seconds=12):
    """Windows keeps a folder in place while anything looks into it, antivirus for one."""
    end = time.time() + seconds
    while True:
        try:
            return os.rename(a, b)
        except OSError:
            if time.time() > end:
                raise
            time.sleep(0.25)


def swap(new, old):
    """new takes the program's place, what was there goes to old. Either both happen or neither."""
    app = HOME / "app"
    os.chdir(HOME)
    shutil.rmtree(old, ignore_errors=True)
    _move(app, old)
    try:
        _move(new, app)
    except OSError:
        _move(old, app)
        raise


def wait_for_the_last():
    """After "open again now": the one before has to be gone first."""
    try:
        pid, fresh = int(AFTER.read_text()), time.time() - AFTER.stat().st_mtime < 60
        AFTER.unlink()
    except (OSError, ValueError):
        return
    if not fresh or pid == os.getpid():
        return
    if WIN:
        import ctypes
        k = ctypes.windll.kernel32
        k.OpenProcess.restype = ctypes.c_void_p
        k.WaitForSingleObject.argtypes, k.CloseHandle.argtypes = [ctypes.c_void_p, ctypes.c_uint32], [ctypes.c_void_p]
        if h := k.OpenProcess(0x100000, False, pid):
            k.WaitForSingleObject(h, 20000)
            k.CloseHandle(h)
        return
    for _ in range(100):
        try:
            os.kill(pid, 0)
        except OSError:
            return
        time.sleep(0.2)


def _windows_list(version):
    if WIN:
        import winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\UniversalDownloader", 0, winreg.KEY_SET_VALUE) as k:
                winreg.SetValueEx(k, "DisplayVersion", 0, winreg.REG_SZ, version)
        except OSError:
            pass


def at_start():
    """Put a waiting version in place, or take one that never opened back out. True: start again from the new files."""
    if not installed():
        return False
    memory, ready = JsonFile("update.json", {}), read(READY)
    m = memory.value if isinstance(memory.value, dict) else {}
    memory.value = m
    try:
        if ready:
            READY.unlink()  # one try: whatever goes wrong, the next start is an ordinary one
            if says(NEW) == ready.get("version") and number(ready["version"]) > number(__version__):
                fresh = needs(NEW) != needs(APP_DIR)
                if fresh and not (libraries(NEW) and starts(NEW)):
                    m.setdefault("fails", {})[ready["version"]] = m.get("fails", {}).get(ready["version"], 0) + 1
                    memory.save()
                    libraries(APP_DIR)
                    return False
                m.update(trying=ready["version"], before=__version__, starts=0, notes=ready.get("notes", []))
                memory.save()
                try:
                    swap(NEW, OLD)
                except OSError:
                    m.pop("trying")
                    memory.save()
                    raise
                _windows_list(ready["version"])
                note(f"{__version__} -> {ready['version']}")
                return True
        elif m.get("trying"):
            if m["trying"] != __version__:  # installed over by hand meanwhile
                m.pop("trying")
            else:
                m["starts"] = m.get("starts", 0) + 1
            memory.save()
            if m.get("trying") and m["starts"] > STARTS and OLD.exists():
                m.setdefault("fails", {})[m.pop("trying")] = FAILS
                m.update(back=__version__, notes=[])
                memory.save()
                swap(OLD, SPOT / "bad")
                _windows_list(m["before"])
                note(f"{__version__} never opened, back to {m['before']}")
                return True
    except Exception as e:
        note(f"not replaced: {e!r}")
    return False


def bundle():
    for p in (Path("/Applications"), Path.home() / "Applications"):
        if (p / "Universal Downloader.app").exists():
            return p / "Universal Downloader.app"


def start_again(from_window=False):
    """The same program, from the files that are there now."""
    app = HOME / "app"
    os.chdir(app)
    if from_window:
        AFTER.write_text(str(os.getpid()))
        if MAC and (b := bundle()):
            subprocess.Popen(["open", "-n", str(b)], **POPEN)
            return
    own = not Path(sys.executable).stem.lower().startswith("python")  # our exe knows what to start
    cmd, env = [sys.executable] if own else [sys.executable, "-m", "loader"], {**os.environ, "PYTHONPATH": str(app), "OL_HOME": str(HOME)}
    if WIN or from_window:
        subprocess.Popen(cmd, cwd=app, env=env, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, close_fds=True, **({} if WIN else {"start_new_session": True}))
    else:
        os.execve(cmd[0], cmd, env)  # the same process, so macOS keeps it as the same program


# ---- while the program is open

class SelfUpdate:
    def __init__(self, bus, settings):
        self.bus, self.settings, self.lock = bus, settings, threading.Lock()
        self.memory = JsonFile("update.json", {})
        if not isinstance(self.memory.value, dict):
            self.memory.value = {}
        m, ready = self.memory.value, read(READY)
        self.state = {"on": bool(source()) and installed(), "ready": ready.get("version", ""), "coming": "", "pct": 0, "busy": False, "checked": m.get("checked", 0), "error": "",
                      "notes": ready.get("notes", []) if ready else m.get("notes", []) if m.get("now") == __version__ else [], "fresh": False, "back": m.get("back", "")}

    def push(self, **k):
        self.state.update(k)
        self.bus.send("self", self.state)

    def opened(self):
        """The page is there: this version works, and the one before can go."""
        m = self.memory.value
        if m.get("trying") == __version__:
            m.pop("trying")
            m["now"] = __version__
            m.pop("back", None)
            quiet = m.pop("quiet", False)  # just installed: nothing was there before that is different now
            self.memory.save()
            self.state.update(fresh=not quiet, notes=m.get("notes", []), back="")
            threading.Thread(target=lambda: [shutil.rmtree(p, ignore_errors=True) for p in (OLD, SPOT)], daemon=True).start()
        elif self.state["fresh"]:
            self.state["fresh"] = False  # said once
        elif m.pop("back", None):
            self.memory.save()

    def check(self, asked=False):
        """Look for a newer version and make it ready. Returns the state."""
        if not self.state["on"]:
            return self.state
        with self.lock:
            m = self.memory.value
            try:
                self.push(busy=True, error="")
                x = latest()
                m["checked"] = time.time()
                v, fails = x["version"], m.setdefault("fails", {})
                if asked:
                    fails.pop(v, None)
                if number(v) > number(__version__) and v != self.state["ready"] and fails.get(v, 0) < FAILS:
                    self.push(coming=v, pct=0)
                    self._get(x, fails)
                self.memory.save()
            except Exception as e:
                note(f"check: {e!r}")
                self.state["error"] = "เช็กเวอร์ชันใหม่ไม่ได้ ตรวจอินเทอร์เน็ต แล้วโปรแกรมจะลองใหม่เอง"
            finally:
                self.push(busy=False, coming="", checked=m.get("checked", 0))
        return self.state

    def _get(self, x, fails):
        from .ffmpeg_setup import _fetch
        SPOT.mkdir(parents=True, exist_ok=True)
        READY.unlink(missing_ok=True)
        self.state["ready"] = ""

        def on(p):
            if p - self.state["pct"] >= 5:
                self.push(pct=round(p))
        pack = SPOT / "pack.zip"
        try:
            _fetch(x["url"], x["sha256"], pack, on)
            unpack(pack, NEW)
            if says(NEW) != x["version"]:
                raise ValueError("not the version it says")
            if needs(NEW) == needs(APP_DIR) and not starts(NEW):  # with other libraries this is tried once they are there
                fails[x["version"]] = fails.get(x["version"], 0) + 1
                shutil.rmtree(NEW, ignore_errors=True)
                self.state["error"] = f"เวอร์ชัน {x['version']} เปิดบนเครื่องนี้ไม่ได้ ใช้เวอร์ชันเดิมต่อไป"
                return
            t = READY.with_suffix(".tmp")
            t.write_text(json.dumps({"version": x["version"], "notes": x["notes"]}, ensure_ascii=False), "utf-8")
            os.replace(t, READY)
            self.push(ready=x["version"], notes=x["notes"])
        finally:
            pack.unlink(missing_ok=True)

    def watch(self):
        """A little after opening, then four times a day."""
        time.sleep(float(os.environ.get("OL_UPDATE_WAIT") or 20))
        while self.state["on"]:
            if self.settings["selfUpdate"]:
                self.check()
            time.sleep(1800 if self.state["error"] else 21600)


# ---- at the end of an installation

def newest():
    """An installer brings what was there on the day it was made. This makes the newest out of it, program and engine, before the
    first opening. Without internet what came with the installer stays, or what was on this computer already, if that is newer."""
    from .updater import Updater

    class Alone:
        def send(self, *a):
            pass
        drain = warm = send
    if not installed():
        return
    os.chdir(HOME)
    try:
        s = SelfUpdate(Alone(), {})
        for k in ("trying", "back", "starts", "quiet"):
            s.memory.value.pop(k, None)
        s.memory.save()
        there = not s.check(asked=True)["error"] and s.state["on"]
        if at_start():
            m = JsonFile("update.json", {})
            m.value["quiet"] = True
            m.save()
        elif BEFORE.exists() and number(says(BEFORE)) > number(__version__) and needs(BEFORE) == needs(APP_DIR) and starts(BEFORE):
            swap(BEFORE, OLD)
            _windows_list(says(HOME / "app"))
            note(f"{says(HOME / 'app')} was here already and stays")
        if there:
            u = Updater(Alone(), Alone())
            u._install = lambda *p, f=u._install: f(*p, limit=120)
            u.run()
    except Exception as e:
        note(f"newest: {e!r}")
    finally:
        shutil.rmtree(BEFORE, ignore_errors=True)
    print(f"installed {says(HOME / 'app')}", flush=True)
