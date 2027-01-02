"""The few things that differ between Windows, macOS and Linux."""
import os
import signal
import socket
import subprocess
import threading
import urllib.request

from .paths import DATA, LOG, MAC, WIN

POPEN = {"creationflags": 0x08000000} if WIN else {"start_new_session": True}


def jot(text):
    """A line in the log. Never in the way: the disk may be full."""
    try:
        with open(LOG, "a", encoding="utf-8") as f:
            f.write(f"\n{text}\n")
    except OSError:
        pass


def alone():
    """Holds this person's only running copy. The system lets go of it when the program ends, however it ends. None: another one has it."""
    f = open(DATA / "lock", "a+b")
    try:
        if WIN:
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return f
    except OSError:
        f.close()


_job = None


def full_speed(p):
    """Windows 11 saves power on what has no window of its own, by giving it the slow cores. Not on this process: somebody waits for it."""
    if WIN:
        import ctypes
        try:
            k, how = ctypes.WinDLL("kernel32"), (ctypes.c_uint32 * 3)(1, 1, 0)  # PROCESS_POWER_THROTTLING_STATE: version, execution speed, off
            k.SetProcessInformation.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_uint32]
            k.SetProcessInformation(int(p._handle), 4, how, 12)
        except Exception:  # Windows 10 of before 2017
            pass


def tie(p):
    """Workers, and what they start, end with this program even when it is killed. (Windows; elsewhere the worker looks after that itself.)"""
    global _job
    if not WIN:
        return p
    full_speed(p)
    import ctypes
    from ctypes import wintypes as w
    k = ctypes.WinDLL("kernel32")
    k.CreateJobObjectW.restype = w.HANDLE
    k.CreateJobObjectW.argtypes = [ctypes.c_void_p, w.LPCWSTR]
    k.SetInformationJobObject.argtypes = [w.HANDLE, ctypes.c_int, ctypes.c_void_p, w.DWORD]
    k.AssignProcessToJobObject.argtypes = [w.HANDLE, w.HANDLE]
    if _job is None:
        class Limits(ctypes.Structure):  # JOBOBJECT_EXTENDED_LIMIT_INFORMATION
            _fields_ = [("times", ctypes.c_int64 * 2), ("flags", w.DWORD), ("sets", ctypes.c_size_t * 2), ("count", w.DWORD), ("affinity", ctypes.c_size_t),
                        ("classes", w.DWORD * 2), ("io", ctypes.c_uint64 * 6), ("memory", ctypes.c_size_t * 4)]
        _job = k.CreateJobObjectW(None, None) or 0
        limits = Limits(flags=0x2000)  # kill on close
        if _job and not k.SetInformationJobObject(_job, 9, ctypes.byref(limits), ctypes.sizeof(limits)):
            _job = 0
    if _job:
        k.AssignProcessToJobObject(_job, int(p._handle))
    return p


def online():
    """Is there any internet at all? Only a plain no counts: behind a proxy, or when unsure, it is yes."""
    if urllib.request.getproxies():
        return True
    for where in (("1.1.1.1", 443), ("8.8.8.8", 443), ("www.youtube.com", 443)):
        try:
            socket.create_connection(where, timeout=3).close()
            return True
        except OSError:
            continue
    return False


def kill_tree(p):
    if p.poll() is not None:
        return
    try:
        if WIN:
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, **POPEN)
        else:
            os.killpg(p.pid, signal.SIGKILL)
    except Exception:
        pass
    try:
        p.kill()
    except Exception:
        pass
    try:
        p.wait(5)
    except Exception:
        pass


def open_path(path):
    if WIN:
        os.startfile(path)
    else:
        subprocess.Popen(["open" if MAC else "xdg-open", path], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **POPEN)


def reveal(path):
    if not os.path.exists(path):
        path = os.path.dirname(path)
        return open_path(path)
    if WIN:
        # explorer needs this exact quoting, a list argument breaks on commas and spaces
        subprocess.Popen(f'explorer /select,"{os.path.normpath(path)}"')
    elif MAC:
        subprocess.Popen(["open", "-R", path])
    else:
        open_path(os.path.dirname(path))


def clipboard_text():
    try:
        if WIN:
            import ctypes
            from ctypes import wintypes as w
            u, k = ctypes.windll.user32, ctypes.windll.kernel32
            u.GetClipboardData.restype = w.HANDLE
            k.GlobalLock.argtypes, k.GlobalLock.restype = [w.HGLOBAL], w.LPVOID
            k.GlobalUnlock.argtypes = [w.HGLOBAL]
            if not u.OpenClipboard(None):
                return ""
            try:
                h = u.GetClipboardData(13)  # CF_UNICODETEXT
                if not h:
                    return ""
                p = k.GlobalLock(h)
                try:
                    return ctypes.wstring_at(p)[:20000] if p else ""
                finally:
                    k.GlobalUnlock(h)
            finally:
                u.CloseClipboard()
        if MAC:
            return subprocess.run(["pbpaste"], capture_output=True, timeout=3, env={**os.environ, "LANG": "en_US.UTF-8"}
                                  ).stdout.decode("utf-8", "replace")[:20000]
        r = subprocess.run(["xclip", "-selection", "clipboard", "-o"], capture_output=True, timeout=3)
        return r.stdout.decode("utf-8", "replace")[:20000]
    except Exception:
        return ""


def notify(title, body):
    """Text travels as arguments or variables, so a video title can never be run as code."""
    env = {**os.environ, "OL_T": title, "OL_B": body}
    try:
        if MAC:
            s = 'on run a\ndisplay notification (item 2 of a) with title (item 1 of a) sound name "Glass"\nend run'
            subprocess.Popen(["osascript", "-e", s, title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **POPEN)
        elif WIN:
            ps = (
                  "[void][Windows.UI.Notifications.ToastNotificationManager,Windows.UI.Notifications,ContentType=WindowsRuntime];"
                  "$x=[Windows.UI.Notifications.ToastNotificationManager]::GetTemplateContent(5);"
                  "$t=$x.GetElementsByTagName('text');"
                  "[void]$t.Item(0).AppendChild($x.CreateTextNode($env:OL_T));"
                  "[void]$t.Item(1).AppendChild($x.CreateTextNode($env:OL_B));"
                  "$id='OriginalsStudio.UniversalDownloader';"  # the installer gives this name and icon to Windows
                  "if(-not(Test-Path \"HKCU:\\Software\\Classes\\AppUserModelId\\$id\")){"
                  "$id='{1AC14E77-02E7-4E5D-B744-2EB1AE5198B7}\\WindowsPowerShell\\v1.0\\powershell.exe'};"
                  "[Windows.UI.Notifications.ToastNotificationManager]::CreateToastNotifier($id).Show("
                  "[Windows.UI.Notifications.ToastNotification]::new($x))")
            subprocess.Popen(["powershell", "-NoProfile", "-NonInteractive", "-Command", ps], env=env,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **POPEN)
        else:
            subprocess.Popen(["notify-send", title, body], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


class KeepAwake:
    """Stop the computer from sleeping while the queue is running."""

    def __init__(self):
        self.on = False
        self.proc = None
        self.evt = threading.Event()
        if WIN:
            threading.Thread(target=self._win, daemon=True).start()

    def _win(self):  # the flag belongs to the thread that sets it
        import ctypes
        while True:
            self.evt.wait()
            self.evt.clear()
            ctypes.windll.kernel32.SetThreadExecutionState(0x80000001 if self.on else 0x80000000)

    def set(self, on):
        if on == self.on:
            return
        self.on = on
        if WIN:
            self.evt.set()
        elif MAC:
            if on:
                try:
                    self.proc = subprocess.Popen(["caffeinate", "-i", "-w", str(os.getpid())])
                except OSError:
                    pass
            elif self.proc:
                self.proc.terminate()
                self.proc = None


def hide(path):
    if WIN:
        try:
            import ctypes
            ctypes.windll.kernel32.SetFileAttributesW(str(path), 2)
        except Exception:
            pass
