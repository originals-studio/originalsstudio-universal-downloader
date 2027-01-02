"""On a real Mac or Windows, with the program already installed: opens it the way a person does, makes files, lets it update
itself from a place on the same computer, and takes pictures.   python tests/real_machine.py PICTURES
The pictures also go to the log, small, as text."""
import base64
import functools
import hashlib
import json
import os
import platform
import re
import subprocess
import sys
import threading
import time
import urllib.request
import zipfile
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

print = functools.partial(print, flush=True)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
WIN = sys.platform == "win32"
HOME = Path(os.environ["LOCALAPPDATA"]) / "UniversalDownloader" if WIN else Path.home() / "Library/Application Support/UniversalDownloader"
DATA, INIT, SHOTS = HOME / "data", HOME / "app/loader/__init__.py", Path(sys.argv[1])
CLIP = "https://raw.githubusercontent.com/mdn/learning-area/main/html/multimedia-and-embedding/video-and-audio-content/rabbit320.mp4"
ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
bad = []


def check(name, ok, more=""):
    print("ok  " if ok else "FAIL", name, more)
    if not ok:
        bad.append(name)
        print(f"::error::{name} {more}")


def shot(name):
    SHOTS.mkdir(exist_ok=True)
    to = str((SHOTS / f"{name}.png").resolve())
    small = SHOTS / f"{name}.jpg"
    if WIN:
        subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -A System.Windows.Forms,System.Drawing; $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                        f"$i=New-Object Drawing.Bitmap $b.Width,$b.Height; [Drawing.Graphics]::FromImage($i).CopyFromScreen(0,0,0,0,$i.Size); $i.Save('{to}'); $s=New-Object Drawing.Bitmap $i,960,([int](960*$i.Height/$i.Width)); $s.Save('{small.resolve()}',[Drawing.Imaging.ImageFormat]::Jpeg)"])
    else:
        subprocess.run(["screencapture", "-x", to])
        subprocess.run(["sips", "-Z", "960", "-s", "format", "jpeg", "-s", "formatOptions", "50", to, "--out", str(small)], capture_output=True)
    if small.exists():
        print(f"PICTURE {name} {base64.b64encode(small.read_bytes()).decode()}")


def instance():
    try:
        return json.loads((DATA / "instance.json").read_text("utf-8"))
    except (OSError, ValueError):
        return {}


def api(name, body=None, limit=150):
    i = instance()
    r = urllib.request.Request(f"http://127.0.0.1:{i['port']}/api/{name}", json.dumps(body or {}).encode(), {"X-Token": i["token"]})
    return json.load(ask(r, timeout=limit))


def until(what, ok, limit):
    end, last = time.time() + limit, None
    while time.time() < end:
        try:
            if x := ok():
                return x
            last = x
        except (OSError, KeyError, ValueError) as e:
            last = repr(e)
        time.sleep(0.5)
    check(what, False, f"not within {limit} s, last: {last}")
    tail()
    shot("failed")
    if not WIN:  # who asked for the local network
        subprocess.run("log show --last 6m --style compact --predicate 'eventMessage CONTAINS[c] \"local network\" OR process == \"nehelper\"' | tail -15; ps ax -o pid,ppid,etime,command | grep -i '[p]ython\\|[W]ebKit'; defaults read /Applications/Safari.app/Contents/Info CFBundleShortVersionString", shell=True)
    sys.exit(1)


def tail():
    log = DATA / "log.txt"
    text = log.read_text("utf-8", "replace") if log.exists() else "none"
    print("---- log\n" + "\n".join(x for x in text.splitlines() if not re.search(r"POST /api/(ping|state) .* 200", x))[-9000:])


def running(what):
    """Programs of ours that are open now: the window ("main"), a worker, FFmpeg."""
    if WIN:
        out = subprocess.run(["powershell", "-NoProfile", "-Command", "Get-CimInstance Win32_Process | % { \"$($_.ProcessId) $($_.ExecutablePath) :: $($_.CommandLine)\" }"], capture_output=True, encoding="utf-8", errors="replace").stdout
        rows = [x for x in out.splitlines() if "UniversalDownloader" in x]
        return [x[:160] for x in rows if ("Universal Downloader.exe ::" in x if what == "main" else what in x)]
    out = subprocess.run(["ps", "ax", "-o", "pid,command"], capture_output=True, encoding="utf-8", errors="replace").stdout
    rows = [x for x in out.splitlines() if "UniversalDownloader" in x and "real_machine" not in x]
    return [x[:160] for x in rows if (x.rstrip().endswith("-m loader") if what == "main" else what in x)]


def launch():
    if WIN:
        os.startfile(HOME / "python/Universal Downloader.exe")
    else:
        app = next(p for p in (Path("/Applications/Universal Downloader.app"), Path.home() / "Applications/Universal Downloader.app") if p.exists())
        subprocess.run(["open", "-n", "--env", "OL_TRACE=1", "--env", "OL_UPDATE_URL=" + os.environ["OL_UPDATE_URL"], str(app)], check=True)


def start():
    (DATA / "instance.json").unlink(missing_ok=True)
    t = time.time()
    launch()
    # asked in a way that does not touch what the page itself does
    until("it opens", lambda: api("ping")["pages"], 120)
    print(f"open after {time.time() - t:.1f} s")


def stop(alone=False):
    """alone: only the window's own process, the way a crash ends it."""
    if WIN:
        subprocess.run(["taskkill", "/F", *([] if alone else ["/T"]), "/IM", "Universal Downloader.exe"], capture_output=True)
    else:
        subprocess.run(["pkill", *(["-9"] if alone else []), "-f", f"{HOME}/venv/bin/python -m loader$" if alone else f"{HOME}/venv/bin/python -m loader"])
    time.sleep(2)


def made(ids):
    jobs = until("files are made", lambda: (lambda js: js if all(j["status"] in ("done", "error") for j in js) else None)([j for j in api("state")["jobs"] if j["id"] in ids]), 240)
    for j in jobs:
        files = [Path(f["path"]) for f in j["files"]]
        check(f"{j['spec']['format']} is made", j["status"] == "done" and all(f.stat().st_size > 1000 for f in files), f"{[f.name for f in files]} {j['error'] or ''}")
    return jobs


class Quiet(SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


print(platform.platform(), platform.machine())
place = SHOTS.resolve().parent / "place"
place.mkdir(exist_ok=True)
subprocess.run([sys.executable, "build/publish.py", str(place), "ลองอัปเดต"], check=True,
               env={**os.environ, "PYTHONUTF8": "1", "PY": str(HOME / ("python/python.exe" if WIN else "venv/bin/python"))})
srv = ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=str(place)))
threading.Thread(target=srv.serve_forever, daemon=True).start()
os.environ["OL_UPDATE_URL"] = f"http://127.0.0.1:{srv.server_port}/latest.json"
ask(os.environ["OL_UPDATE_URL"], timeout=20).read()
time.sleep(5)
shot("0-before")  # what this test alone brings up
start()
time.sleep(8)
s = api("state")
print("version", s["version"], "engine", s["engine"], "frame", s["frame"])
check("its own window", s["native"])
if WIN:
    check("the page draws the top of the window", s["frame"] is not None)
shot("1-open")

v = api("probe", {"url": CLIP})
check("reads a link", not v.get("error"), v.get("error") or v.get("title"))
if not v.get("error"):
    item = {k: v.get(k) for k in ("url", "title", "channel", "thumb", "duration")}
    got = made([api("add", {"items": [item], "spec": {"format": f, "quality": 1080}})["added"][0] for f in ("mp4", "mp3", "wav")])
    src = next(j["id"] for j in got if j["spec"]["format"] == "mp4")
    f = api("local", {"job": src, "made": True})["files"][0]
    check("reads a file", not f.get("error"), f.get("error") or f["title"])
    for spec in ({"format": "mp4", "quality": 1080, "shape": "9:16", "fit": "blur", "loud": -14}, {"format": "prores"}):
        made(api("convert", {"items": [{"id": f["id"]}], "spec": spec})["added"])
shot("2-files")

# a beat with known answers, and a clip with three cuts
own = HOME / ("python/python.exe" if WIN else "venv/bin/python")
beat, film = place / "beat.wav", place / "film.mp4"
subprocess.run([str(own), "tests/make_beat.py", str(beat)], check=True)
subprocess.run([str(HOME / ("bin/ffmpeg.exe" if WIN else "bin/ffmpeg")), "-v", "error", "-y", *(x for n in ("testsrc2", "smptehdbars", "mandelbrot", "rgbtestsrc") for x in ("-f", "lavfi", "-t", "2", "-i", f"{n}=s=640x360:r=25")),
                "-filter_complex", "[0][1][2][3]concat=n=4,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", str(film)], check=True)
inside = []  # its own window takes no paths from the page, so they come in as downloads
for x, form in ((beat, "wav"), (film, "mp4")):
    u = f"http://127.0.0.1:{srv.server_port}/{x.name}"
    i = api("probe", {"url": u})
    j = made(api("add", {"items": [{"url": u, "title": "ทดสอบ " + x.stem, "duration": i.get("duration")}], "spec": {"format": form, "quality": 2160}})["added"])[0]
    inside.append(api("local", {"job": j["id"], "made": True})["files"][0])
b, c = inside
t = time.time()
k = api("song", {"url": b["url"]})
check("hears tempo, key and chords", round(k.get("bpm") or 0) == 128 and k.get("key") == "F#m" and len(k.get("chords") or []) > 10, f"{k.get('bpm')} {k.get('key')} {len(k.get('chords') or [])} chords in {time.time() - t:.1f} s")
t = time.time()
cuts = [x[0] for x in api("shots", {"url": c["url"]}).get("cuts", [])]
check("finds the cuts", cuts == [50, 100, 150], f"{cuts} in {time.time() - t:.1f} s")
one = next(t for t, n in zip(k["beats"], k["place"]) if n == 1)
at = [[t, n] for t, n in zip(k["beats"], k["place"])]
for to, end in (("premiere", ".xml"), ("resolve", ".edl")):
    j = made(api("convert", {"items": [{"id": b["id"], "section": [one, one + 7.5], "song": {"on": True, "loop": 4, "shift": 2, "know": {"bpm": 128, "key": "F#m", "steady": True, "first": k["first"], "start": 0}, "marks": {"to": to, "fps": "24", "at": at}}}], "spec": {"format": "wav"}})["added"])[0]
    names = [Path(f["path"]).name for f in j["files"]]
    check(f"a loop with markers for {to}", len(names) == 2 and all(x in names[0] for x in ("loop 4 bars", "128 BPM", "G#m")) and names[1].endswith(end) and abs(j["files"][0]["duration"] - 7.5) < 1e-3, names)
j = made(api("convert", {"items": [{"id": c["id"]}], "spec": {"format": "mp4", "shots": {"cut": [[0, 50], [50, 100], [100, 150], [150, 200]], "fps": "25/1", "out": ["clips", "stills", "board", "list"]}}})["added"])[0]
check("shots, stills, moodboard and timeline", len(j["files"]) >= 10, len(j["files"]))
y = api("probe", {"url": "https://www.youtube.com/watch?v=jNQXAC9IVRw"})  # YouTube often turns such computers away, so this only tells
print("::notice::YouTube from here:", (y.get("error") or {}).get("msg") or y.get("title"))

# killed in the middle of work, and the icon pressed again and again
if not v.get("error"):
    api("convert", {"items": [{"id": f["id"]}] * 60, "spec": {"format": "mp4", "quality": 2160, "shape": "9:16", "fit": "blur"}, "join": True})
    until("FFmpeg is at work", lambda: running("ffmpeg"), 60)
    stop(alone=True)
    time.sleep(3)
    check("nothing goes on working when the program is killed", not running("ffmpeg") and not running("loader.engine"), running("ffmpeg") + running("loader.engine"))
    (DATA / "instance.json").unlink(missing_ok=True)
    for _ in range(4):
        launch()
    until("it opens", lambda: api("ping")["pages"], 120)
    time.sleep(12)
    check("pressed four times, open once", len(running("main")) == 1, running("main"))
    check("what was being made waits to go on", any(j["status"] == "paused" for j in api("state")["jobs"]))

# an older version, updating itself
stop()
now = re.search(r'"(.+)"', INIT.read_text("utf-8"))[1]
INIT.write_text(INIT.read_text("utf-8").replace(now, "2.4.9"), "utf-8")
start()
check("it is the older one", api("state")["version"] == "2.4.9")
until("the new version is ready", lambda: api("state")["self"]["ready"] == now, 180)
time.sleep(2)
shot("3-ready")
old, t = instance()["token"], time.time()
check("asks to open again", api("update_restart") == {"ok": True})
until("opens again", lambda: instance().get("token", old) != old and api("ping")["pages"], 120)
print(f"open again after {time.time() - t:.1f} s")
# "now" is written only when the new version's own page has asked for its state
until("the new version shows its page", lambda: json.loads((DATA / "update.json").read_text("utf-8")).get("now") == now, 90)
time.sleep(6)
s = api("state")
check("it is the new one", s["version"] == now and s["native"], s["version"])
check("the old one is gone", not (HOME / "app.old").exists() and not (HOME / "update").exists())
check("the list is still there", len(s["jobs"]) >= 5 if not v.get("error") else True, len(s["jobs"]))
shot("4-updated")
stop()
start()
check("and opens as usual after that", api("state")["version"] == now)
stop()

# the installer from before a newer version came out: what it leaves behind is the newer one
if os.environ.get("INSTALLER"):
    x = json.loads((place / "latest.json").read_text("utf-8"))
    with zipfile.ZipFile(place / x["file"]) as a, zipfile.ZipFile(place / "app-99.0.0.zip", "w", zipfile.ZIP_DEFLATED) as z:
        for i in a.infolist():
            z.writestr(i, a.read(i).replace(now.encode(), b"99.0.0") if i.filename == "loader/__init__.py" else a.read(i))
    (place / "latest.json").write_text(json.dumps({**x, "version": "99.0.0", "file": "app-99.0.0.zip", "sha256": hashlib.sha256((place / "app-99.0.0.zip").read_bytes()).hexdigest()}), "utf-8")
    t = time.time()
    r = subprocess.run([os.environ["INSTALLER"], "/S"] if WIN else ["bash", os.environ["INSTALLER"]], env={**os.environ, "OL_NO_LAUNCH": "1"}, input=b"\n", timeout=600)
    print(f"installed again in {time.time() - t:.1f} s")
    check("an older installer installs the newest", r.returncode == 0 and "99.0.0" in INIT.read_text("utf-8"), INIT.read_text("utf-8")[:40])
    check("nothing is left over", not (HOME / "app.before").exists())
    if WIN:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Uninstall\UniversalDownloader") as k:
            check("Windows lists the newest", winreg.QueryValueEx(k, "DisplayVersion")[0] == "99.0.0")
    start()
    s = api("state")
    check("and it opens", s["version"] == "99.0.0" and s["native"], s["version"])
    shot("5-installed")
    stop()
tail()
print("::notice::" + (f"{len(bad)} wrong: {', '.join(bad)}" if bad else f"all right on {platform.platform()} {platform.machine()}"))
sys.exit(bool(bad))
