"""Local web server behind the window. Listens on this computer only, and every call needs the session token."""
import csv
import hashlib
import json
import mimetypes
import os
import queue
import re
import secrets
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from socketserver import TCPServer
from urllib.parse import parse_qs, urlsplit

from . import __version__, frame, local, marks, osutil, separate, shots, sounds
from .engine import clean_name
from .jobs import Bus, Manager, Pool, talk
from .login import ASKS, Login, site
from .osutil import kill_tree
from .paths import LOG, MAC, WEB_DIR, WIN
from .selfupdate import SelfUpdate
from .store import Settings
from .tint import tint
from .updater import Updater

mimetypes.add_type("text/javascript", ".js")
mimetypes.add_type("font/woff2", ".woff2"); mimetypes.add_type("image/webp", ".webp")


# The page runs only its own code and talks only to this server; pictures may come from the sites themselves.
# (unsafe-eval is for the window library, which passes its own messages that way)
CSP = ("default-src 'none'; script-src 'self' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; font-src 'self'; connect-src 'self'; "
       "img-src 'self' http: https: data: blob:; media-src 'self'; frame-src https://www.youtube-nocookie.com; base-uri 'none'; form-action 'none'; frame-ancestors 'none'")


class App:
    def __init__(self):
        self.token = secrets.token_urlsafe(24)
        self.settings, self.bus, self.pool = Settings(), Bus(), Pool()
        self.jobs = Manager(self.settings, self.pool, self.bus)
        self.infos = {}
        self.files, self.looks, self.sheets = {}, threading.Semaphore(4), {}  # files of this computer the person has picked: id -> (path, what is in it)
        self.jobs.recall = self.recall
        self.updater = self.jobs.updater = Updater(self.pool, self.bus)
        self.login = Login(self.bus, self.signed_in)
        self.jobs.asked = self.login.needed
        self.window, self.luts, self._framed = None, set(), None
        self.hearing, self.cache, self.waves, self.sounds, self.songs, self.pics, self.tints, self.gate = {}, {}, {}, {}, {}, set(), {}, threading.Semaphore(4)
        self.shown = set()  # files made without a job
        self.views, self.cuts, self.seeing = {}, {}, {}  # of clips: their lightest stream, the shots found, the search going on
        self.last_seen = time.time()
        self._tidy()
        self.pool.warm()
        self.program, self.leaving, self.over = SelfUpdate(self.bus, self.settings), False, threading.Event()  # over: close, another one is starting
        if os.environ.get("OL_CHECK"):  # started only to see that it starts
            return
        threading.Thread(target=self.program.watch, daemon=True).start()
        threading.Thread(target=self.updater.daily, args=(lambda: not self.jobs.active(),), daemon=True).start()

    # ---- api: each public method is one endpoint, taking the JSON body as keywords

    def api_state(self):
        self.program.opened()
        return {"version": __version__, "platform": "win" if WIN else "mac" if MAC else "linux", "settings": self.settings.value,
                "jobs": self.jobs.jobs, "engine": self.updater.state, "self": self.program.state, "separator": separate.about(), "login": self.login.state, "native": bool(self.window), "frame": frame.state(self.window)}

    def api_oops(self, what=""):
        osutil.jot(f"[page] {str(what)[:900]}")

    def _ask(self, req, limit, light=False, on=None, hold=None):
        """One question to a fresh worker. on() gets every line of the answer as it comes, hold() the worker itself."""
        with self.gate:
            with self.updater.lock:
                p = self.pool.spawn("--light") if light else self.pool.take()
            if hold:
                hold(p)
            timer = threading.Timer(limit, kill_tree, [p])
            timer.start()
            out = None
            try:
                for m in talk(p, req):
                    out = m
                    if on:
                        on(m)
                p.wait()
            finally:
                timer.cancel()
        return out

    # ---- files of this computer. The page knows them by number only, once the person has picked or dropped them

    def _tidy(self):
        """Pictures of files that are on no list any more."""
        keep = {j["url"][5:] for j in self.jobs.jobs if j.get("srcs")}
        for p in local.THUMBS.glob("*.jpg"):
            if p.stem.split(".")[0] not in keep:
                p.unlink(missing_ok=True)
        separate.Kept.tidy()
        sounds.tidy()

    def local(self, paths):
        """What is in these files, in the order given. Those that cannot be read say why."""
        def one(p):
            try:
                d = local.look(p)
                self.files[d["id"]] = (str(p), d)
                return d
            except OSError:
                return {"name": p.name, "title": p.name, "error": {"code": "gone", "msg": "เปิดไฟล์นี้ไม่ได้ อาจถูกย้ายหรือไม่มีสิทธิ์อ่าน"}}
            except Exception as e:
                return {"name": p.name, "title": p.name, "error": {"code": getattr(e, "code", "unread"), "msg": getattr(e, "msg", local.NOT_READ)}}
        with ThreadPoolExecutor(max(2, min(8, os.cpu_count() or 2))) as pool:
            return {"files": list(pool.map(one, local.gather(paths)))}

    def dropped(self, paths):
        """The window saw files land on it; the page is told what they are."""
        self.bus.send("reading", len(paths))
        try:
            files = self.local(paths)["files"]
        except Exception as e:  # the page is waiting: it must always hear back
            print(f"dropped files could not be read: {e!r}")
            files = []
        self.bus.send("files", files)

    def api_local(self, paths=None, job=None, made=False):
        """Read files again: the ones a job started from, or made. In a browser, where nothing gives real paths, one that was typed in."""
        if job:
            j = next((j for j in self.jobs.jobs if j["id"] == job), None)
            paths = [f["path"] for f in j["files"]] if j and made else [s["path"] for s in j.get("srcs") or []] if j else []
            paths = [p for p in paths if Path(p).suffix.lower() in local.KNOWN]
        elif self.window:
            paths = []  # the window has its own ways, below
        paths = [os.path.expanduser(str(p).strip().strip('"')) for p in paths or []]
        if not any(os.path.exists(p) for p in paths):
            return {"error": {"code": "gone", "msg": "ไม่พบไฟล์นี้แล้ว อาจถูกย้ายหรือลบ"}}
        return self.local(paths)

    def api_frames(self, id, exact=False):
        """Frames along a clip, for the strip under it and for looking through it: near enough at once, then exact ones."""
        path, d = self.files[id]
        have, whole = self.sheets.get(id, (None, False))
        if d["duration"] and (not have or exact and not whole):
            q = d["qualities"][0]
            exact = exact or q["w"] * q["h"] * (q["fps"] or 30) * d["duration"] < 2e9  # small enough to go through in a second
            whole = exact or q["codec"] in local.EVERY  # there each picture stands by itself, so the nearest one is the right one
            with self.looks:
                have = local.sheet(path, local.THUMBS / f"{id}.sheet.jpg", d["duration"], q["w"] / max(1, q["h"]), exact) or have
            self.sheets[id] = (have, whole)
        return {"sheet": have, "more": bool(have) and not whole and d["duration"] <= 180}

    def api_convert(self, items, spec, join=False):
        if spec.get("format") not in local.FORMATS:
            raise ValueError("format")
        if spec.get("shots"):
            shots.check(spec["shots"])
        lut = spec.get("lut")
        if lut and lut not in self.luts:
            raise ValueError("lut")
        todo = [{**{k: x.get(k) for k in ("section", "at", "tags", "song")}, "path": self.files[x["id"]][0], "info": self.files[x["id"]][1]} for x in items]
        for x in todo:  # the list shows the picture long after the file has left the page
            self.media(x["info"]["id"], "thumb.jpg")
        self.settings.update({"convLast": {k: v for k, v in spec.items() if k not in ("lut", "lutName", "stem", "shots")}})
        return {"added": [j["id"] for j in self.jobs.convert(todo, spec, bool(join))]}

    def media(self, id, what):
        """The file behind an address the page may ask for."""
        if not re.fullmatch(r"[0-9a-f]{16}", id):
            return None
        if what == "file":
            return Path(self.files[id][0]) if id in self.files else None
        if what in ("sheet.jpg", "shots.jpg"):
            return local.THUMBS / f"{id}.{what}"
        p = local.THUMBS / f"{id}.jpg"
        if what == "thumb.jpg":
            if not p.exists() and id in self.files:
                with self.looks:
                    if not p.exists():
                        local.thumb(self.files[id][0], p)
            return p
        return None

    def api_wave(self, url):
        """The clip's sound for the trim bar. When it cannot be had, there is simply none."""
        if url.startswith("file:"):
            path, d = self.files[url[5:]]
            if url not in self.waves:
                out = self._ask({"do": "wave", "path": path, "duration": d["duration"]}, 240, light=True)
                self.waves[url] = out["value"] if out and out["ev"] == "result" else []
            return {"peaks": self.waves[url]}
        coming = self.hearing.get(url)
        if coming:  # tempo and key are being worked out from the same sound: one download is enough
            coming.wait(75)
        src = self.waves.get(url)
        if isinstance(src, dict):
            out = self._ask({"do": "wave", "src": src}, 75)
            src = self.waves[url] = out["value"] if out and out["ev"] == "result" else []
        return {"peaks": src or []}

    def api_song(self, url):
        """Tempo and key, before anything is downloaded. Without an answer here, the download works them out from the file itself."""
        if url not in self.songs and url.startswith("file:"):
            path, d = self.files[url[5:]]
            out = self._ask({"do": "hear", "path": path, "told": d["told"]}, 90, light=True)
            if out and out["ev"] == "result":
                self.songs[url] = out["value"]
        if url not in self.songs and url in self.sounds and self.sounds[url][0]["duration"] <= 1800:
            src, told = self.sounds[url]
            drawn = self.hearing[url] = threading.Event()

            def on(m):
                if m["ev"] == "wave":
                    self.waves[url] = m["value"]
                    drawn.set()
            try:
                out = self._ask({"do": "song", "src": src, "told": told}, 75, on=on)
            finally:
                self.hearing.pop(url, None)
                drawn.set()
            if out and out["ev"] == "result":
                self.songs[url] = out["value"]
        return self.songs.get(url) or {"none": True}

    def api_shots(self, url, stop=False):
        """Where the shots of a clip begin, with one small picture of each."""
        p = self.seeing.get(url)
        if stop:
            if p and p is not True:
                kill_tree(p)
            return
        if url in self.cuts:
            return self.cuts[url]
        file, src = self.files.get(url[5:]) if url.startswith("file:") else None, self.views.get(url)
        if not file and not src:
            return {"none": True}
        if p:
            return {"busy": True}
        self.seeing[url] = True
        name = hashlib.sha256(url.encode()).hexdigest()[:16]
        local.THUMBS.mkdir(parents=True, exist_ok=True)
        what = {"path": file[0]} if file else {"src": src}
        try:
            out = self._ask({"do": "shots", "dest": str(local.THUMBS / f"{name}.shots.jpg"), **what}, 1800, light=bool(file),
                            on=lambda m: m["ev"] == "progress" and self.bus.send("looking", {"url": url, "pct": m["pct"]}), hold=lambda p: self.seeing.update({url: p}))
        finally:
            self.seeing.pop(url, None)
        if not out or out["ev"] != "result":
            return {"error": out if out and out["ev"] == "error" else {"code": "stopped", "msg": "หาช็อตไม่สำเร็จ ลองอีกครั้ง"}}
        self.cuts[url] = {**out["value"], "pics": f"/media/{name}/shots.jpg" if out["value"]["sheet"] else None}
        return self.cuts[url]

    def api_marks(self, url, title, want, duration=0):
        """Only the markers of a song, without downloading or making anything else. A file of this computer comes along in the sequence."""
        want, s = marks.check(want), self.settings
        if not want:
            raise ValueError("marks")
        file = self.files.get(url[5:]) if url.startswith("file:") else None
        folder = Path(file[1]["folder"]) if file and s["beside"] else Path(s["outdir"]) / clean_name(s["project"], 100) if s["project"] else Path(s["outdir"])
        song = marks.about(file[0]) if file else None
        total = song["dur"] if song else float(duration) or max(m[0] for m in want["at"]) + 1
        made = marks.write(folder, clean_name(title), want, marks.beats(want, 0, 1, 0, total), total, [song] if song else [])
        self.shown.update(f["path"] for f in made)
        return {"files": made}

    def api_tint(self, url):
        """Colours of a cover this app has shown; never an address of the page's own choosing."""
        url = str(url)
        m = re.fullmatch(r"/media/([0-9a-f]{16})/thumb\.jpg", url)
        if m and url not in self.tints:
            p = self.media(m[1], "thumb.jpg")
            self.tints[url] = tint(p) if p and p.exists() else {"colours": [], "paints": []}
        if url not in self.tints and url.startswith(("http://", "https://")) and (url in self.pics or any(j.get("thumb") == url for j in self.jobs.jobs)):
            self.tints[url] = tint(url)
        return self.tints.get(url) or {"colours": [], "paints": []}

    def api_search(self, q):
        """Clips by name, for when there is no link."""
        q = " ".join(str(q).split())[:150]
        if not q:
            return {"error": {"code": "url", "msg": "พิมพ์ชื่อคลิปหรือเพลงก่อน"}}
        r = self.api_probe(f"ytsearch15:{q}")
        return {"error": {"code": "empty", "msg": f"ไม่พบ “{q}” ใน YouTube ลองพิมพ์คำอื่น"}} if (r.get("error") or {}).get("code") == "empty" else r

    def recall(self, j):
        """The full reading behind a clip just shown, so its download can start at once. Addresses of files go stale: half an hour at most."""
        at, info = self.infos.get((j["url"], (j.get("apple") or {}).get("id"), self.settings["cookies"]), (0, None))
        return info if time.time() - at < 1800 else None

    def api_probe(self, url, playlist=False, fresh=False, apple=None):
        url = str(url).strip()
        if not url.lower().startswith(("http://", "https://", "ytsearch15:")):
            return {"error": {"code": "url", "msg": "ลิงก์นี้ไม่ถูกต้อง ต้องขึ้นต้นด้วย https://"}}
        key = (url, bool(playlist), self.settings["cookies"], (apple or {}).get("id"))
        hit = self.cache.get(key)
        if hit and not fresh and time.time() - hit[0] < 900:
            return hit[1]
        out = self._ask({"do": "probe", "url": url, "playlist": playlist, "apple": apple, "cfg": self.jobs._cfg()}, 120)
        if out and out["ev"] == "result":
            info = out["value"].pop("_info", None)  # may hold a session of the site: kept in memory only
            if info:
                now, who = time.time(), (out["value"].get("apple") or {}).get("id")
                for k in [k for k, v in self.infos.items() if now - v[0] > 1800] + list(self.infos)[:-30]:
                    self.infos.pop(k, None)
                for u in {url, out["value"]["url"]}:
                    self.infos[u, who, self.settings["cookies"]] = (now, info)
            look = out["value"].pop("_look", None)
            if look:
                self.views[out["value"]["url"]] = look
                out["value"]["look"] = True
            src = out["value"].pop("_src", None)  # holds the site's own headers, so it stays here
            if src:
                self.sounds[out["value"]["url"]] = (src, out["value"]["told"])
                if not isinstance(self.waves.get(out["value"]["url"]), list):
                    self.waves[out["value"]["url"]] = src
                out["value"]["wave"] = True
            self.pics.update(x.get("thumb") for x in [out["value"], *out["value"].get("items", [])])
            self.cache[key] = (time.time(), out["value"])
            return out["value"]
        self.login.needed(url, out)
        return {"error": out or {"code": "network", "msg": "ใช้เวลานานเกินไป เช็กอินเทอร์เน็ตแล้วลองใหม่"}}

    def api_add(self, items, spec):
        if spec.get("shots"):
            shots.check(spec["shots"])
        self.settings.update({"last": {k: v for k, v in spec.items() if k not in ("section", "tags", "vid", "aid", "song", "stem", "shots")}})
        return {"added": [j["id"] for j in self.jobs.add(items, spec)]}

    def api_job(self, id, do):
        self.jobs.act(id, do)

    def api_clear(self):
        self.jobs.clear_done()

    def api_undo(self):
        return {"count": self.jobs.undo()}

    def api_settings(self, **patch):
        self.settings.update(patch)
        self.jobs.wake.set()
        self.bus.send("settings", self.settings.value)
        return self.settings.value

    def api_login(self, site, out=False):
        """Opens the window to sign in to a site, or forgets that login."""
        self.login.out(site) if out else self.login.start(site)
        return self.login.state

    def signed_in(self, key):
        """What had stopped for want of a login goes on. The page asks again for the link it shows."""
        self.cache = {k: v for k, v in self.cache.items() if site(k[0]) != key}
        self.api_focus()
        for j in list(self.jobs.jobs):
            if j["status"] == "error" and (j.get("error") or {}).get("code") in ASKS and site(j["url"]) == key:
                self.jobs.act(j["id"], "retry")

    def api_separator(self, move=False):
        """What it needs and where it is; or takes it to a drive chosen here."""
        if move:
            if not self.window:
                return {"native": False}
            import webview
            r = self.window.create_file_dialog(webview.FileDialog.FOLDER)
            if not r:
                return {"kept": True}
            try:
                separate.move(r if isinstance(r, str) else r[0])
            except local.E.UserError as e:
                return {"error": {"code": e.code, "msg": e.msg}}
            for j in list(self.jobs.jobs):  # those that waited for the space
                if j["status"] == "error" and (j.get("error") or {}).get("code") == "room":
                    self.jobs.act(j["id"], "retry")
        return separate.about()

    def api_pick(self, what="folder"):
        if not self.window:
            return {"path": None, "native": False}
        import webview
        if what in ("files", "media-folder"):
            r = self.window.create_file_dialog(webview.FileDialog.FOLDER) if what == "media-folder" else self.window.create_file_dialog(
                webview.FileDialog.OPEN, allow_multiple=True, file_types=("Media (" + ";".join(f"*.{x}" for x in local.VIDEO + local.AUDIO + local.IMAGE) + ")", "All files (*.*)"))
            return {"native": True, **self.local([r] if isinstance(r, str) else r)} if r else {"native": True, "files": []}
        if what == "lut":
            r = self.window.create_file_dialog(webview.FileDialog.OPEN, file_types=("LUT (*.cube)", "All files (*.*)"))
            path = (r if isinstance(r, str) else r[0]) if r else None
            if path and Path(path).suffix.lower() != ".cube":
                return {"error": {"code": "lut", "msg": "ใช้ได้เฉพาะไฟล์ .cube"}}
            self.luts.add(path)
            return {"path": path, "native": True}
        if what == "folder":
            r = self.window.create_file_dialog(webview.FileDialog.FOLDER, directory=self.settings["outdir"])
        else:
            r = self.window.create_file_dialog(webview.FileDialog.OPEN, file_types=("Text files (*.txt)", "All files (*.*)"))
        return {"path": (r if isinstance(r, str) else r[0]) if r else None, "native": True}

    def _own(self, path):
        """Only files this app made may be opened from the page."""
        known = {f["path"] for j in self.jobs.jobs for f in j["files"]} | {j["folder"] for j in self.jobs.jobs}
        return path in known or path in self.shown

    def api_open(self, path):
        if self._own(path) and os.path.exists(path):
            osutil.open_path(path)
            return {"ok": True}
        return {"error": {"code": "missing", "msg": "ไม่พบไฟล์นี้แล้ว อาจถูกย้ายหรือลบ"}}

    def api_drag(self, id):
        """The page noticed a drag on a finished row; the system takes it from there."""
        job = next((j for j in self.jobs.jobs if j["id"] == id), None)
        paths = [f["path"] for f in job["files"] if os.path.exists(f["path"])] if job else []
        if not self.window or not paths:
            return {"ok": False}
        try:
            from . import drag
            drag.start(self.window, paths)
        except Exception as e:
            osutil.jot(f"[drag] {e!r}")
            return {"ok": False}
        return {"ok": True}

    def api_reveal(self, path=None):
        if not path:
            s = self.settings
            d = Path(s["outdir"]) / clean_name(s["project"], 100) if s["project"] else Path(s["outdir"])
            d.mkdir(parents=True, exist_ok=True)
            osutil.open_path(str(d))
        elif self._own(path):
            if not os.path.exists(path):
                return {"error": {"code": "missing", "msg": "ไม่พบไฟล์นี้แล้ว อาจถูกย้ายหรือลบ"}}
            osutil.reveal(path)
        return {"ok": True}

    def api_clipboard(self):
        return {"text": osutil.clipboard_text()}

    def api_update_engine(self):
        if any(j["status"] == "running" and not j.get("srcs") for j in self.jobs.jobs):
            return {"error": {"code": "busy", "msg": "รอให้คิวโหลดเสร็จก่อน แล้วค่อยอัปเดต"}}
        changed = self.updater.run()
        self.cache.clear()
        self.infos.clear()
        return {"changed": changed, **self.updater.state}

    def api_update_check(self):
        return {"state": self.program.check(asked=True)}

    def api_update_restart(self):
        """Close, and open again as the version that is waiting."""
        if self.jobs.active():
            return {"error": {"code": "busy", "msg": "รอให้ไฟล์ที่กำลังทำเสร็จก่อน แล้วค่อยเปิดใหม่"}}
        if self.leaving:
            return {"ok": True}
        from .selfupdate import start_again
        self.leaving = True

        def go():
            time.sleep(0.4)  # the answer reaches the page first
            self.jobs.shutdown()
            try:
                start_again(from_window=True)
            except OSError as e:  # stay open; the next opening takes it
                self.leaving = False
                print(f"could not open again: {e!r}")
                return
            self.over.set()
            if self.window:
                threading.Timer(6, os._exit, (0,)).start()  # a window that will not close does not hold it up
                self.window.destroy()
        threading.Thread(target=go).start()
        return {"ok": True}

    def api_export(self):
        """Source list for clearance and credits."""
        out = Path(self.settings["outdir"])
        out.mkdir(parents=True, exist_ok=True)
        p = out / f"sources-{time.strftime('%Y%m%d-%H%M%S')}.csv"
        with open(p, "w", encoding="utf-8-sig", newline="") as f:
            w = csv.writer(f)
            w.writerow(["วันที่โหลด", "โปรเจกต์", "ชื่อคลิป", "ช่อง", "ลิงก์", "สัญญาอนุญาต", "ช่วงเวลา (วินาที)", "ไฟล์"])
            for j in self.jobs.jobs:
                if j["status"] != "done" or j.get("srcs"):
                    continue
                sec = j["spec"].get("section")
                row = [time.strftime("%Y-%m-%d %H:%M", time.localtime(j.get("finished", j["created"]))), j["project"], j["title"],
                       j["channel"], j["url"], j.get("license", ""), f"{sec[0]:g}-{sec[1]:g}" if sec else "",
                       " | ".join(x["path"] for x in j["files"])]
                # a title starting with = + - @ must stay text when Excel opens the file
                w.writerow([("'" + c) if c[:1] in "=+-@" and c else c for c in map(str, row)])
        osutil.reveal(str(p))
        return {"path": str(p)}

    def api_log(self):
        osutil.open_path(str(LOG)) if LOG.exists() else None

    def api_focus(self):
        if self.window:
            self.window.restore()
            self.window.show()
        return {"window": bool(self.window)}

    def api_frame(self, colour, dark):
        """The page says what colour its top edge is, and the system's bar above it takes the same."""
        try:
            return {"taken": bool(self.window) and frame.paint(self.window, colour, bool(dark), self.settings["theme"])}
        except ValueError:
            raise
        except Exception as e:
            print(f"the title bar keeps its own colour: {e!r}")
            return {"taken": False}

    def api_frame_do(self, what):
        """The page's own window buttons, and the top edge to pull."""
        if what not in frame.DOES:
            raise ValueError("what")
        return {"done": frame.do(self.window, what)}

    def framed(self):
        """The window changed size: the page's middle button shows what it does next."""
        now = frame.state(self.window)
        if now and now != self._framed:
            self._framed = now
            self.bus.send("frame", now)

    def api_ping(self):
        return {"ok": True, "pages": len(self.bus.subs)}


def make_server(app, port=0):
    class H(BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def log_message(self, form, *a):
            if os.environ.get("OL_TRACE"):
                print(f"{time.time() % 1000:.2f} {self.client_address[1]}", re.sub(r"\bk=[^& ]+", "k=…", form % a), file=sys.stderr)

        def _host_ok(self):  # stops other websites from reaching us through DNS tricks
            return self.headers.get("Host", "") in (f"127.0.0.1:{self.server.server_port}", f"localhost:{self.server.server_port}")

        def _send(self, code, body, ctype="application/json; charset=utf-8", **h):
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            if ctype.startswith("text/html"):
                self.send_header("Content-Security-Policy", CSP)
                self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
            for k, v in h.items():
                self.send_header(k.replace("_", "-"), v)
            self.end_headers()
            self.wfile.write(body)

        def do_GET(self):
            if not self._host_ok():
                return self._send(403, b"{}")
            u = urlsplit(self.path)
            k = parse_qs(u.query).get("k", [""])[0]
            if u.path == "/events":
                return self._events(k)
            if u.path.startswith("/media/"):
                return self._media(u.path.split("/")[2:], k)
            f = (WEB_DIR / (u.path.lstrip("/") or "index.html")).resolve()
            if WEB_DIR not in f.parents or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            self._send(200, f.read_bytes(), (mimetypes.guess_type(f.name)[0] or "application/octet-stream") +
                       ("; charset=utf-8" if f.suffix in (".html", ".js", ".css") else ""))

        def _media(self, at, k):
            """A picked file, or a picture of it. Players ask for parts."""
            f = app.media(*at) if len(at) == 2 and secrets.compare_digest(k, app.token) else None
            if not f or not f.is_file():
                return self._send(404, b"not found", "text/plain")
            size, m = f.stat().st_size, re.fullmatch(r"bytes=(\d+)-(\d*)", self.headers.get("Range") or "")
            a, b = (int(m[1]), min(int(m[2] or size - 1), size - 1)) if m else (0, size - 1)
            if a > b:
                return self._send(416, b"", "text/plain", Content_Range=f"bytes */{size}")
            kind = mimetypes.guess_type(f.name)[0] or ""
            self.send_response(206 if m else 200)
            self.send_header("Content-Type", kind if kind.startswith(("video/", "audio/", "image/")) and "svg" not in kind else "application/octet-stream")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Cache-Control", "private, max-age=3600" if at[1] != "file" else "no-store")
            self.send_header("Content-Length", str(b - a + 1))
            if m:
                self.send_header("Content-Range", f"bytes {a}-{b}/{size}")
            self.end_headers()
            try:
                with open(f, "rb") as x:
                    x.seek(a)
                    left = b - a + 1
                    while left > 0 and (data := x.read(min(left, 1 << 18))):
                        self.wfile.write(data)
                        left -= len(data)
            except OSError:
                self.close_connection = True  # the player has seen enough

        def _events(self, k):
            if not secrets.compare_digest(k, app.token):
                return self._send(403, b"{}")
            self.send_response(200)
            self.send_header("Content-Type", "text/event-stream; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Connection", "close")
            self.end_headers()
            self.close_connection = True
            q = app.bus.open()
            try:
                self.wfile.write(b"retry: 1000\n\n")
                self.wfile.flush()
                while not getattr(q, "late", False):  # a page that fell far behind comes back and reads everything anew
                    try:
                        msg = "data: " + q.get(timeout=10) + "\n\n"
                    except queue.Empty:
                        msg = ": keep-alive\n\n"
                    self.wfile.write(msg.encode())
                    self.wfile.flush()
                    app.last_seen = time.time()
            except OSError:
                pass
            finally:
                app.bus.close(q)

        def do_POST(self):
            n = int(self.headers.get("Content-Length") or 0)
            raw = self.rfile.read(min(n, 4_000_000))
            if not self._host_ok() or not secrets.compare_digest(self.headers.get("X-Token", ""), app.token):
                return self._send(403, b"{}")
            fn = getattr(app, "api_" + self.path.removeprefix("/api/").replace("-", "_"), None)
            if not self.path.startswith("/api/") or not fn:
                return self._send(404, b"{}")
            try:
                out = fn(**(json.loads(raw) if raw else {}))
                self._send(200, json.dumps(out if out is not None else {"ok": True}, ensure_ascii=False).encode())
            except OSError as e:
                self._send(200, json.dumps({"error": {"code": "os", "msg": "ทำรายการไม่สำเร็จ ตรวจสิทธิ์และโฟลเดอร์ปลายทาง", "detail": str(e)}},
                                           ensure_ascii=False).encode())
            except Exception as e:
                osutil.jot(f"[api] {self.path}: {e!r}")
                self._send(200, json.dumps({"error": {"code": "app", "msg": "ทำรายการไม่สำเร็จ ลองอีกครั้ง", "detail": repr(e)}},
                                           ensure_ascii=False).encode())

    class S(ThreadingHTTPServer):
        daemon_threads = True
        request_queue_size = 64  # a page asks for many things at once

        def server_bind(self):  # the usual way also looks this computer's name up, which on a Mac can take long or ask for the local network
            TCPServer.server_bind(self)
            self.server_name, self.server_port = self.server_address[:2]

        def handle_error(self, request, client_address):
            pass  # a closed window drops its connections, that is normal

    return S(("127.0.0.1", port), H)
