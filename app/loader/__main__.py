import json
import os
import shutil
import subprocess
import sys
import threading
import time
import urllib.request
import webbrowser
from pathlib import Path

from . import APP_NAME, frame
from .paths import ASSETS, DATA, LOG, MAC, WIN
from .store import JsonFile

INSTANCE = DATA / "instance.json"

if sys.stdout is None:  # pythonw has no console
    sys.stdout = sys.stderr = open(LOG, "a", encoding="utf-8", buffering=1)


def already_open():
    """A second launch brings the first window forward instead of starting another queue."""
    try:
        i = json.loads(INSTANCE.read_text("utf-8"))
        req = urllib.request.Request(f"http://127.0.0.1:{i['port']}/api/focus", b"{}", {"X-Token": i["token"]})
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(req, timeout=2) as r:
            if not json.load(r).get("window"):
                open_browser(f"http://127.0.0.1:{i['port']}/#{i['token']}")
        return True
    except Exception:
        return False


def open_browser(url):
    """No native window available: use Edge or Chrome without the browser chrome."""
    if WIN:
        roots = [os.environ.get(k, "") for k in ("ProgramFiles(x86)", "ProgramFiles", "LOCALAPPDATA")]
        cands = [os.path.join(r, s) for r in roots if r for s in (r"Microsoft\Edge\Application\msedge.exe", r"Google\Chrome\Application\chrome.exe")]
    elif MAC:
        cands = ["/Applications/Google Chrome.app/Contents/MacOS/Google Chrome", "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"]
    else:
        cands = [shutil.which(n) or "" for n in ("google-chrome", "chromium")]
    for c in cands:
        if c and os.path.exists(c):
            try:
                subprocess.Popen([c, f"--app={url}", "--window-size=1240,860"])
                return
            except OSError:
                continue
    webbrowser.open(url)


def has_webview2():
    if not WIN:
        return True
    import winreg
    key = r"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}"
    for root, base in ((winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\WOW6432Node"), (winreg.HKEY_LOCAL_MACHINE, "SOFTWARE"),
                       (winreg.HKEY_CURRENT_USER, "Software")):
        try:
            with winreg.OpenKey(root, rf"{base}\{key}") as k:
                if winreg.QueryValueEx(k, "pv")[0] not in ("", "0.0.0.0"):
                    return True
        except OSError:
            pass
    return False


def window_size(saved):
    """The size it was left at, as long as it still fits the screen it opens on."""
    import webview
    w, h = saved.get("w", 1240), saved.get("h", 860)
    try:
        s = webview.screens[0]
        w, h = min(w, s.width), min(h, s.height)
    except Exception:
        w, h = 1240, 860
    return max(860, int(w)), max(620, int(h))


def native_window(app, url):
    import webview
    if WIN:
        import ctypes
        if Path(sys.executable).stem.lower().startswith("python"):  # its own exe is identity enough
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("OriginalsStudio.UniversalDownloader")
    if MAC:
        from Foundation import NSBundle
        d = NSBundle.mainBundle().localizedInfoDictionary() or NSBundle.mainBundle().infoDictionary()
        d["CFBundleName"] = d["CFBundleDisplayName"] = APP_NAME
    memory = JsonFile("window.json", {})
    if not isinstance(memory.value, dict):
        memory.value = {}
    width, height = window_size(memory.value)
    dark = frame.is_dark(app.settings["theme"])
    w = webview.create_window(APP_NAME, url, width=width, height=height, maximized=bool(memory.value.get("max")), min_size=(860, 620), background_color=frame.BACK[dark],
                              text_select=True, localization={
                                  "global.quitConfirmation": "ยังทำไม่เสร็จ ปิดโปรแกรมเลยไหม? เปิดใหม่แล้วกดทำต่อได้",
                                  "global.quit": "ปิดโปรแกรม", "global.cancel": "ทำต่อ", "global.ok": "ตกลง"})
    app.window = w

    def own_bar(renderer):  # the moment between choosing the system's window kit and making the window
        try:
            from webview.platforms import winforms
            if winforms.is_chromium:
                frame.take_over(w, winforms.Chromium.EdgeChrome)
        except Exception as e:
            print(f"the system's title bar stays: {e!r}", file=sys.stderr)
    if WIN:
        w.events.initialized += own_bar

    def first_bar():  # before the page is there to say, so the window opens in one colour
        try:
            frame.paint(w, frame.BACK[dark], dark, app.settings["theme"])
        except Exception as e:
            print(f"the title bar keeps its own colour: {e!r}", file=sys.stderr)
    w.events.shown += first_bar

    def dropped(e):  # only the window itself learns where dropped files are; the page is told once they are read
        files = (e.get("dataTransfer") or {}).get("files") or []
        paths = [f["pywebviewFullPath"] for f in files if f.get("pywebviewFullPath")]
        if paths:
            threading.Thread(target=app.dropped, args=(paths,), daemon=True).start()

    def take_drops():
        try:
            w.dom.document.events.drop += dropped
        except Exception as e:
            print(f"dropping files is not available: {e!r}", file=sys.stderr)
    w.events.loaded += take_drops

    size, big = [None], [bool(memory.value.get("max"))]
    w.events.resized += lambda a, b: size.__setitem__(0, (a, b))
    w.events.maximized += lambda: big.__setitem__(0, True)
    w.events.restored += lambda: big.__setitem__(0, False)
    w.events.resized += lambda a, b: app.framed()
    if WIN:
        w.events.minimized += lambda: frame.rest(w, True)
        w.events.maximized += lambda: frame.rest(w, False)
        w.events.restored += lambda: frame.rest(w, False)

    def watch():
        before = None
        while True:
            w.confirm_close = app.jobs.active()  # ask before closing only while something is being made
            now = (size[0], big[0])
            if now == before and size[0]:  # settled
                new = {**memory.value, "max": big[0]}
                if not big[0] and size[0][0] >= 860 and size[0][1] >= 620:  # not the full screen, not the taskbar
                    new.update(w=int(size[0][0]), h=int(size[0][1]))
                if new != memory.value:
                    memory.value = new
                    try:
                        memory.save()
                    except OSError:
                        pass
            before = now
            time.sleep(0.5)

    threading.Thread(target=watch, daemon=True).start()
    icon = ASSETS / ("icon.ico" if WIN else "icon.png")
    webview.start(icon=str(icon), gui="edgechromium" if WIN else None, private_mode=False, storage_path=str(DATA / "webview"))


def check():
    """Everything there is gets loaded and the page answers. For a version that is about to take this one's place."""
    from . import __version__, apple, drag, engine, local, server, song  # noqa: F401
    if WIN or MAC:
        import webview  # noqa: F401
    app = server.App()
    srv = server.make_server(app)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    ask = urllib.request.build_opener(urllib.request.ProxyHandler({})).open
    base = f"http://127.0.0.1:{srv.server_port}"
    for name in ("", "app.js", "app.css"):
        with ask(f"{base}/{name}", timeout=20) as r:
            assert len(r.read()) > 500
    with ask(urllib.request.Request(f"{base}/api/state", b"{}", {"X-Token": app.token}), timeout=20) as r:
        assert json.load(r)["version"] == __version__
    app.pool.drain()
    print(f"starts {__version__}", flush=True)
    os._exit(0)


def main():
    if os.environ.get("OL_CHECK"):
        return check()
    from . import selfupdate
    if "--newest" in sys.argv:
        return selfupdate.newest()
    selfupdate.wait_for_the_last()
    from .osutil import alone
    for _ in range(100):  # the icon pressed twice: the first one may still be opening
        if only := alone():
            break
        if already_open():
            return
        time.sleep(0.2)
    if only and already_open():  # one from before there was a lock
        return
    if selfupdate.at_start():
        return selfupdate.start_again()
    from .server import App, make_server
    app = App()
    srv = make_server(app, int(os.environ.get("OL_PORT", 0)))
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}/#{app.token}"
    INSTANCE.write_text(json.dumps({"port": srv.server_port, "token": app.token}), "utf-8")
    try:
        os.chmod(INSTANCE, 0o600)
    except OSError:
        pass
    try:
        if os.environ.get("OL_HEADLESS"):
            print(url, flush=True)
            app.over.wait()
            return
        try:
            if not has_webview2():
                raise RuntimeError("WebView2 is not installed")
            native_window(app, url)
        except Exception as e:
            app.window = None
            print(f"native window unavailable: {e!r}", file=sys.stderr)
            open_browser(url)
            app.last_seen = time.time() + 30
            while not app.over.is_set() and (app.jobs.active() or time.time() - app.last_seen < 45):
                time.sleep(2)
    except KeyboardInterrupt:
        pass
    finally:
        app.jobs.shutdown()
        INSTANCE.unlink(missing_ok=True)
        os._exit(0)


if __name__ == "__main__":
    main()
