"""The queue: runs workers, retries, survives restarts."""
import copy
import json
import os
import queue
import shutil
import subprocess
import threading
import time
import uuid
from pathlib import Path

from . import local, separate
from .engine import clean_name
from .formats import FORMATS
from .osutil import POPEN, KeepAwake, hide, jot, kill_tree, notify, online, tie
from .paths import APP_DIR, LOG, TMP, python
from .store import JsonFile

BLANK = {"url": "", "title": "", "channel": "", "thumb": "", "duration": 0, "index": None, "project": "", "folder": "", "status": "paused", "stage": "", "pct": 0, "apple": None,
         "speed": 0, "eta": 0, "tries": 0, "files": [], "warnings": [], "error": None, "created": 0}
RETRY = {"network": 3, "blocked": 2, "engine": 2, "unknown": 1}


class Bus:
    """Pushes changes to every open window."""

    def __init__(self):
        self.subs, self.lock = set(), threading.Lock()

    def open(self):
        q = queue.Queue(3000)
        with self.lock:
            self.subs.add(q)
        return q

    def close(self, q):
        with self.lock:
            self.subs.discard(q)

    def send(self, kind, value):
        msg = json.dumps({"kind": kind, "value": value}, ensure_ascii=False)
        with self.lock:
            for q in list(self.subs):
                try:
                    q.put_nowait(msg)
                except queue.Full:  # a page that sleeps must not fill the memory
                    q.late = True
                    self.subs.discard(q)


class Pool:
    """Starting Python and yt-dlp takes a second or three, so one worker always waits ready."""

    def __init__(self):
        self.lock, self.spare = threading.Lock(), None

    def spawn(self, *flags):
        if LOG.exists() and LOG.stat().st_size > 3_000_000:
            try:
                os.replace(LOG, f"{LOG}.old")
            except OSError:
                pass
        env = {**os.environ, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8", "PYTHONPATH": str(APP_DIR), "PYTHONUNBUFFERED": "1"}
        with open(LOG, "ab") as log:
            return tie(subprocess.Popen([python(), "-m", "loader.engine", *flags], stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=log,
                                        encoding="utf-8", errors="replace", env=env, cwd=str(APP_DIR), **POPEN))

    def take(self):
        with self.lock:
            p, self.spare = self.spare, None
        if p is None or p.poll() is not None:
            p = self.spawn()
        threading.Timer(0.3, self.warm).start()
        return p

    def warm(self):
        with self.lock:
            if self.spare is None or self.spare.poll() is not None:
                self.spare = self.spawn()

    def drain(self):
        with self.lock:
            if self.spare:
                kill_tree(self.spare)
                self.spare = None


def talk(p, req):
    """Send the request, yield messages until the worker is done."""
    try:
        p.stdin.write(json.dumps(req, ensure_ascii=False) + "\n")
        p.stdin.close()
    except OSError:
        pass
    for line in p.stdout:
        try:
            yield json.loads(line)
        except ValueError:
            continue


def sound(j):
    """Is this row of the saved list one the program can show? One bad row must not keep the rest, or the window, from opening."""
    return (isinstance(j, dict) and isinstance(j.get("id"), str) and isinstance(j.get("spec"), dict) and j["spec"].get("format") in (local.FORMATS if j.get("srcs") else FORMATS)
            and all(j.get(k) is None or isinstance(j[k], (int, float) if isinstance(v, int) else type(v)) for k, v in BLANK.items() if v is not None)
            and all(isinstance(f, dict) and "path" in f for f in j.get("files") or []) and (j.get("status") != "error" or isinstance(j.get("error"), dict)) and (j.get("status") != "done" or j.get("files")))


class Manager:
    def __init__(self, settings, pool, bus):
        self.settings, self.pool, self.bus = settings, pool, bus
        self.updater = None
        self.recall = lambda j: None  # what is already known about the clip
        self.asked = lambda url, err: None  # a site would not show it: a login may help
        self.lock = threading.RLock()
        self.file = JsonFile("jobs.json", [])
        self.jobs = [{**copy.deepcopy(BLANK), **{k: v for k, v in j.items() if v is not None}} for j in (self.file.value if isinstance(self.file.value, list) else []) if sound(j)]
        for j in self.jobs:  # the app closed in the middle of these
            if j["status"] in ("running", "queued"):
                j.update(status="paused", stage="")
        self.procs, self.stop = {}, {}
        self.wake = threading.Event()
        self.awake = KeepAwake()
        self.bin = []  # what was taken off the list last, for undo
        self.batch_ok = self.batch_bad = 0
        self.batch_did = set()
        self.last_heal = 0
        threading.Thread(target=self._dispatch, daemon=True).start()

    # ---- state

    def get(self, jid):
        return next((j for j in self.jobs if j["id"] == jid), None)

    def active(self):
        return any(j["status"] in ("running", "queued") for j in self.jobs)

    def running(self):
        return sum(j["status"] == "running" for j in self.jobs)

    def save(self):
        with self.lock:
            done = [j for j in self.jobs if j["status"] in ("done", "canceled")]
            for j in done[:-2000]:
                self.jobs.remove(j)
            self.file.value = self.jobs
            try:
                self.file.save()
            except OSError as e:  # a full disk does not stop the queue: it is all in memory, and written the next time
                jot(f"[queue] not saved: {e!r}")

    def push(self, j):
        self.bus.send("job", j)

    # ---- actions

    def add(self, items, spec):
        if spec.get("format") not in FORMATS:
            raise ValueError("format")
        s = self.settings
        folder = Path(s["outdir"])
        if s["project"]:
            folder /= clean_name(s["project"], 100)
        made = []
        if any(not str(it.get("url") or "").lower().startswith(("http://", "https://")) for it in items):
            raise ValueError("url")
        with self.lock:
            for it in items:
                sub = clean_name(it["folder"], 120) if it.get("folder") else None
                j = {"id": uuid.uuid4().hex[:12], "url": it["url"], "title": it.get("title") or it["url"],
                     "channel": it.get("channel") or "", "thumb": it.get("thumb") or "", "duration": it.get("duration") or 0,
                     "index": it.get("index"), "spec": spec, "project": s["project"],
                     "folder": str(folder / sub if sub else folder), "status": "queued", "stage": "", "pct": 0,
                     "apple": it["apple"] if isinstance(it.get("apple"), dict) else None, "speed": 0, "eta": 0, "tries": 0, "files": [], "warnings": [], "error": None, "created": time.time()}
                self.jobs.append(j)
                made.append(j)
            self.save()
        return self._queue(made)

    def _queue(self, made):
        for j in made:
            self.push(j)
        self.wake.set()
        return made

    def convert(self, items, spec, join=False):
        """Other versions of files on this computer: one job for each, or one for all of them together."""
        fmt = local.FORMATS[spec["format"]]
        s, made = self.settings, []
        with self.lock:
            for part in [items] if join else [[x] for x in items]:
                d = part[0]["info"]
                folder = Path(d["folder"]) if s["beside"] else Path(s["outdir"]) / clean_name(s["project"], 100) if s["project"] else Path(s["outdir"])
                made.append({"id": uuid.uuid4().hex[:12], "url": d["url"], "title": d["title"] + (f" และอีก {len(part) - 1} ไฟล์" if join else ""), "channel": "", "thumb": d["thumb"], "duration": d["duration"], "index": None,
                             "srcs": [{"path": x["path"], **{k: x[k] for k in ("section", "at", "tags", "song") if x.get(k)}} for x in part], "spec": {**spec, **({"section": part[0]["section"]} if part[0].get("section") and not join else {})},
                             "heavy": fmt["kind"] == "video" or bool(spec.get("shots")), "project": "" if s["beside"] else s["project"], "folder": str(folder), "status": "queued", "stage": "", "pct": 0, "apple": None, "speed": 0, "eta": 0, "tries": 0,
                             "files": [], "warnings": [], "error": None, "created": time.time()})
            self.jobs += made
            self.save()
        return self._queue(made)

    def act(self, jid, what):
        with self.lock:
            j = self.get(jid)
            if not j:
                return
            st = j["status"]
            if what == "whole" and st == "error":  # the song as it is, not taken apart
                j["spec"], what = {k: v for k, v in j["spec"].items() if k not in ("stem", "best")}, "retry"
            if what == "retry" and st == "done":  # keep the finished one in the history, queue a fresh copy
                n = {**j, "id": uuid.uuid4().hex[:12], "status": "queued", "stage": "", "pct": 0, "tries": 0, "plain": False, "again": False, "files": [],
                     "warnings": [], "error": None, "created": time.time()}
                n.pop("finished", None)
                self.jobs.append(n)
                self.push(n)
                self.save()
                return self.wake.set()
            if what in ("pause", "cancel", "remove") and st in ("running", "queued", "paused", "error"):
                self.stop[jid] = True
                j.update(status={"pause": "paused"}.get(what, "canceled"), speed=0, eta=0)
                p = self.procs.get(jid)
            elif what == "retry" and st in ("paused", "error", "canceled"):
                j.update(status="queued", error=None, tries=0, after=0, plain=False, again=False, stage="", pct=0, files=[], warnings=[], created=time.time())
                self.jobs.remove(j)
                self.jobs.append(j)
                p = None
            else:
                p = None
        if p:
            kill_tree(p)
        if what in ("cancel", "remove"):
            self._clean(j)
        if what in ("remove", "cancel"):
            with self.lock:
                if j in self.jobs:
                    self.bin = [(self.jobs.index(j), j)]
                    self.jobs.remove(j)
            self.bus.send("gone", jid)
        else:
            self.push(j)
        self.save()
        self.wake.set()

    def clear_done(self):
        with self.lock:
            gone = [j for j in self.jobs if j["status"] in ("done", "canceled")]
            self.bin = [(i, j) for i, j in enumerate(self.jobs) if j in gone]
            self.jobs = [j for j in self.jobs if j not in gone]
        for j in gone:
            self.bus.send("gone", j["id"])
        self.save()

    def undo(self):
        """Put back what was removed last. A canceled download comes back paused."""
        with self.lock:
            back, self.bin = self.bin, []
            for i, j in back:
                if j["status"] != "done":
                    j.update(status="paused", stage="", pct=0, speed=0, eta=0)
                self.jobs.insert(i, j)
        for _, j in back:
            self.push(j)
        self.save()
        return len(back)

    def shutdown(self):
        with self.lock:
            for j in self.jobs:
                if j["status"] in ("running", "queued"):
                    self.stop[j["id"]] = True
                    j.update(status="paused", stage="", speed=0, eta=0)
            procs = list(self.procs.values())
        for p in procs:
            kill_tree(p)
        self.pool.drain()
        self.save()

    # ---- running

    def _tmp(self, j):
        return Path(j["folder"]) / TMP / j["id"]

    def _clean(self, j):
        d = self._tmp(j)
        for _ in range(5):  # Windows may need a moment to let go of the files
            shutil.rmtree(d, ignore_errors=True)
            if not d.exists():
                break
            time.sleep(0.3)
        for p in (d.parent, Path(j["folder"])):  # remove only when empty
            try:
                p.rmdir()
            except OSError:
                break

    def _dispatch(self):
        while True:
            self.wake.wait(2)
            self.wake.clear()
            try:
                self._next()
            except Exception as e:  # without this thread nothing would ever start again
                jot(f"[queue] {e!r}")

    def _next(self):
        with self.lock:
            now = time.time()
            # downloads wait for the network, conversions for the processor: neither holds up the other. A video keeps every core busy
            # by itself, sound and stills use one each
            cores = os.cpu_count() or 2
            free = {"web": self.settings["concurrency"], "video": 2 if cores >= 12 else 1, "light": max(2, min(8, cores - 1))}
            lane = lambda j: "web" if not j.get("srcs") else "video" if j.get("heavy") else "light"
            for j in self.jobs:
                if j["id"] in self.procs:
                    free[lane(j)] -= 1
            for j in self.jobs:
                if j["status"] == "queued" and j["id"] not in self.procs and j.get("after", 0) <= now and free[lane(j)] > 0:
                    j.update(status="running", stage="prepare", pct=0)
                    self.stop.pop(j["id"], None)
                    self.procs[j["id"]] = None
                    free[lane(j)] -= 1
                    threading.Thread(target=self._run, args=(j,), daemon=True).start()
            self.awake.set(self.active())

    def _cfg(self):
        s = self.settings
        return {k: s[k] for k in ("cookies", "cookieFile", "template", "encoder", "threads")}

    def _run(self, j):
        jid, result, err = j["id"], None, None
        self.push(j)
        try:
            if j.get("srcs"):
                p = self.pool.spawn("--light")
            else:
                with self.updater.lock:  # never start while the engine is being replaced
                    p = self.pool.take()
            with self.lock:
                self.procs[jid] = p
            if self.stop.get(jid):  # paused or canceled while it was starting
                return kill_tree(p)
            tmp = self._tmp(j)
            tmp.mkdir(parents=True, exist_ok=True)
            hide(tmp.parent)
            last = 0
            for m in talk(p, {"do": "make", "srcs": j["srcs"], "spec": j["spec"], "folder": j["folder"], "tmp": str(tmp), "cfg": self._cfg()} if j.get("srcs") else {"do": "download", "info": self.recall(j) if not j["tries"] and not j.get("again") else None, "url": j["url"], "spec": j["spec"], "folder": j["folder"], "tmp": str(tmp),
                              "index": j.get("index"), "apple": j.get("apple"), "cfg": {**self._cfg(), "plain": bool(j.get("plain"))}}):
                ev = m.pop("ev")
                if self.stop.get(jid):
                    continue
                if ev == "result":
                    result = m["value"]
                elif ev == "error":
                    err = m
                elif ev == "stage":
                    j.update(stage=m["stage"], pct=0, speed=0, eta=0, rate="")
                    self.push(j)
                elif ev == "meta":
                    j.update({k: v for k, v in m.items() if v})
                    self.push(j)
                else:
                    j.update(m)
                    if time.time() - last > 0.2:
                        last = time.time()
                        self.push(j)
            p.wait()
        except OSError as e:
            err = {"code": "perm", "msg": "เขียนไฟล์ลงโฟลเดอร์ปลายทางไม่ได้ เลือกโฟลเดอร์อื่น แล้วกดลองใหม่", "detail": str(e)}
        except Exception as e:
            err = {"code": "local" if j.get("srcs") else "unknown", "msg": "ทำไม่สำเร็จ กดลองใหม่", "detail": repr(e)}
        finally:
            try:
                if not self.stop.get(jid):
                    self._finish(j, result, err)
                elif j["status"] == "canceled":
                    self._clean(j)
            except Exception as e:  # its place in the queue is given back whatever happens
                jot(f"[queue] {e!r}")
                if j["status"] == "running":
                    j.update(status="error", stage="", speed=0, eta=0, error={"code": "unknown", "msg": "ทำไม่สำเร็จ กดลองใหม่", "detail": repr(e)})
            with self.lock:
                self.procs.pop(jid, None)
            self.save()
            self.push(j) if self.get(jid) else None
            self.wake.set()

    def _finish(self, j, result, err):
        if j["spec"].get("stem"):
            self.bus.send("separator", separate.about())  # it is here now, and how fast it is
        if result:
            j.update(status="done", stage="", pct=100, files=result["files"], warnings=result["warnings"], error=None,
                     finished=time.time(), speed=0, eta=0)
            self.batch_ok += 1
            try:
                self._tmp(j).parent.rmdir()
            except OSError:
                pass
        else:
            err = err or {"code": "local" if j.get("srcs") else "unknown", "msg": "หยุดกลางคัน กดลองใหม่", "detail": ""}
            if err["code"] == "network" and not online():  # nothing is wrong with the clip: wait for the internet and go on from there
                j.update(status="queued", stage="offline", speed=0, eta=0, again=True)
                self.push(j)
                while not self.stop.get(j["id"]) and not online():
                    time.sleep(3)
                if not self.stop.get(j["id"]):
                    j.update(stage="", after=0)
                return
            j["tries"] += 1
            j["plain"] = err["code"] != "network" or j["tries"] > 1  # a cut line says nothing against many pieces side by side
            if j["tries"] <= RETRY.get(err["code"], 0):
                healed = False
                others = any(x is not j and x["status"] == "running" and not x.get("srcs") for x in self.jobs)  # they are using the engine: do not take it away
                if err["code"] in ("blocked", "engine", "unknown") and not others and time.time() - self.last_heal > 1800:
                    self.last_heal = time.time()
                    j.update(stage="heal", pct=0)
                    self.push(j)
                    healed = self.updater.run()
                if not self.stop.get(j["id"]):
                    j.update(status="queued", stage="retry", pct=0, after=time.time() + (0 if healed else 4 * j["tries"] ** 2))
                return
            j.update(status="error", stage="", error=err, speed=0, eta=0)
            self.batch_bad += 1
            self.asked(j["url"], err)
        self.batch_did.add("แปลง" if j.get("srcs") else "โหลด")
        if not any(x["status"] in ("running", "queued") and x is not j for x in self.jobs):
            ok, bad, self.batch_ok, self.batch_bad = self.batch_ok, self.batch_bad, 0, 0
            did, self.batch_did = self.batch_did.pop() if len(self.batch_did) == 1 else "ทำ", set()
            self.bus.send("drained", {"ok": ok, "bad": bad})
            if self.settings["notify"]:
                body = j["title"] if ok + bad == 1 else f"สำเร็จ {ok} ไฟล์" + (f" · ไม่สำเร็จ {bad}" if bad else "")
                notify(f"{did}เสร็จแล้ว" if ok else f"{did}ไม่สำเร็จ", body)
            if ok and self.settings["openWhenDone"]:
                from .osutil import open_path
                try:
                    open_path(j["folder"])
                except OSError as e:
                    jot(f"[open] {e!r}")
