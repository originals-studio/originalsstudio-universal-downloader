"""On a real Mac or Windows with the program installed: its sign-in window, in the browser that is there.   python tests/login_machine.py PICTURES
First a site of our own that lets the browser in by itself, then YouTube's real sign-in page, which is only looked at."""
import os
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

WIN = sys.platform == "win32"
os.environ["OL_HOME"] = tempfile.mkdtemp()
if WIN:
    sys.path.insert(0, os.path.join(os.environ["LOCALAPPDATA"], "UniversalDownloader", "app"))
from loader import login as L  # noqa: E402

shots, bad, told = Path(sys.argv[1]).resolve(), [], []
shots.mkdir(exist_ok=True)


def check(name, ok, more=""):
    print("ok  " if ok else "FAIL", name, more, flush=True)
    if not ok:
        bad.append(name)
        print(f"::error::{name} {more}")


def shot(name):
    to = shots / f"{name}.png"
    if WIN:
        subprocess.run(["powershell", "-NoProfile", "-Command", "Add-Type -A System.Windows.Forms,System.Drawing; $b=[Windows.Forms.Screen]::PrimaryScreen.Bounds; "
                        f"$i=New-Object Drawing.Bitmap $b.Width,$b.Height; [Drawing.Graphics]::FromImage($i).CopyFromScreen(0,0,0,0,$i.Size); $i.Save('{to}')"])
    else:
        subprocess.run(["screencapture", "-x", str(to)])


class Door(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def do_GET(self):
        self.send_response(200)
        if self.path == "/in":
            self.send_header("Set-Cookie", "sid=new; HttpOnly; Path=/")
        self.send_header("Content-Type", "text/html")
        self.end_headers()
        if self.path.startswith("/told"):
            told.append(self.path)
        self.wfile.write(b"<h1>door</h1><script>fetch('/told?'+navigator.webdriver);" + {"/door": b"setTimeout(()=>location='/in',4000)", "/shut": b"setTimeout(()=>close(),3000)"}.get(self.path, b"") + b"</script>")


s = ThreadingHTTPServer(("127.0.0.1", 0), Door)
threading.Thread(target=s.serve_forever, daemon=True).start()
for k in ("door", "shut"):
    L.SITES[k] = (k, (k,), f"http://127.0.0.1:{s.server_port}/{k}", "127.0.0.1", (("sid",),))
print("browser:", L.browser())
t = time.time()
threading.Timer(3, shot, ["login-door"]).start()
check("signed in by itself", L.sign_in("door", 60), f"{time.time() - t:.1f} s")
check("the login is kept", "sid\tnew" in (L.text("door") or ""))
check("and not readable as it lies there" if WIN else "for this user only", b"new" not in (L.KEPT / "door").read_bytes() if WIN else (L.KEPT / "door").stat().st_mode & 0o77 == 0)
check("an ordinary browser to the site", told and all(x.endswith("?false") for x in told), told)
check("closed without signing in", L.sign_in("shut", 60) is False)
check("nothing of the browser is left", not list(L.KEPT.glob("browser-*")))

where = []
real = L.Talk.__call__


def listen(self, what, **kw):
    r = real(self, what, **kw)
    if what == "Target.getTargets":
        where[:] = [(x["url"].split("?")[0], x["title"]) for x in r.get("targetInfos", []) if x["type"] == "page"]
    return r


L.Talk.__call__ = listen
threading.Timer(12, shot, ["login-youtube"]).start()
check("no login, no cookies kept", L.sign_in("youtube", 20) is False and "youtube" not in L.have())
check("YouTube's own sign-in page", any("accounts.google.com" in u and "rejected" not in u for u, _ in where), where)
sys.exit(bool(bad))
