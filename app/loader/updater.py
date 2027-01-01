"""Keeps the download engine current. YouTube changes often; this is what keeps the app working."""
import json
import subprocess
import threading
import time

from .osutil import POPEN, jot
from .paths import DATA, HOME, python, tool

STAMP = DATA / "engine.json"
PKG = "yt-dlp[default,deno,curl-cffi]"


class Updater:
    def __init__(self, pool, bus):
        self.pool, self.bus = pool, bus
        self.lock = threading.Lock()  # held while files are being replaced
        self.state = {"version": "", "checked": 0, "busy": False, "error": "", "ffmpeg": True, "ffmpegPct": 0}
        try:
            self.state.update(json.loads(STAMP.read_text("utf-8")), busy=False)
        except Exception:
            pass

    def _version(self):
        r = subprocess.run([python(), "-c", "import yt_dlp,yt_dlp.version as v,yt_dlp.extractor.youtube;print(v.__version__)"],
                           capture_output=True, text=True, timeout=120, **POPEN)
        return r.stdout.strip() if r.returncode == 0 else ""

    def _install(self, *pkgs, limit=600):
        uv = tool("uv")
        r = subprocess.run([uv, "pip", "install", "--python", python(), "--upgrade", *pkgs], capture_output=True,
                           encoding="utf-8", errors="replace", timeout=limit, **POPEN)
        jot(f"[update] {' '.join(pkgs)} -> {r.returncode}\n{r.stderr[-2000:]}")
        return r.returncode == 0

    def _publish(self):
        try:
            STAMP.write_text(json.dumps({k: self.state[k] for k in ("version", "checked")}), "utf-8")
        except OSError as e:  # only means it is looked up again next time
            jot(f"[update] {e!r}")
        self.bus.send("engine", self.state)

    def run(self):
        """Returns True when a different engine version is now installed."""
        if not self.lock.acquire(blocking=False):
            with self.lock:  # someone else is updating: wait for them
                return False
        try:
            self.state.update(busy=True, error="")
            self.bus.send("engine", self.state)
            self.pool.drain()
            before = self._version()
            ok = self._install(PKG)
            after = self._version()
            if not after and before:  # the new one does not start: go back
                self._install(f"yt-dlp=={before}")
                after, ok = self._version(), False
            self.state["version"] = after or "สำรอง"
            if ok:
                self.state["checked"] = time.time()
            else:
                self.state["error"] = "อัปเดตไม่สำเร็จ ใช้เวอร์ชันเดิมต่อไป"
            return bool(after) and after != before
        except Exception as e:
            self.state["error"] = f"อัปเดตไม่สำเร็จ ({type(e).__name__})"
            return False
        finally:
            self.state["busy"] = False
            self.lock.release()  # first of all: downloads wait for it
            self._publish()
            self.pool.warm()

    def ensure_ffmpeg(self):
        """FFmpeg missing or damaged (antivirus does this): fetch it again."""
        from . import ffmpeg_setup as ff
        if tool("ffmpeg") != "ffmpeg" and tool("ffprobe") != "ffprobe" and (ff.ready() or not (HOME / "bin").exists()):
            if not self.state["ffmpeg"]:  # it came back by itself
                self.state.update(ffmpeg=True, error="")
                self.bus.send("engine", self.state)
            return
        with self.lock:
            self.state.update(ffmpeg=False, ffmpegPct=0, error="")
            self.bus.send("engine", self.state)

            def on(p):
                if p - self.state["ffmpegPct"] >= 2:
                    self.state["ffmpegPct"] = round(p)
                    self.bus.send("engine", self.state)
            try:
                ff.install(on)
                self.state["ffmpeg"] = True
            except Exception as e:
                self.state["error"] = "ติดตั้ง FFmpeg ไม่สำเร็จ เช็กอินเทอร์เน็ต แล้วโปรแกรมจะลองใหม่เอง"
                jot(f"[ffmpeg] {e!r}")
            self.bus.send("engine", self.state)

    def daily(self, idle):
        """Check once a day, only while nothing is downloading."""
        while True:
            try:
                self.ensure_ffmpeg()
                if not self.state["version"]:
                    self.state["version"] = self._version()
                    self._publish()
                if (HOME / "bin").exists() and time.time() - self.state["checked"] > 86400 and idle():
                    self.run()
            except Exception as e:  # tried again later: this thread must never end
                print(f"engine check: {e!r}")
            time.sleep(1800 if self.state["checked"] and self.state["ffmpeg"] else 300)
