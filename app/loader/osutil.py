"""The few things that differ between Windows, macOS and Linux."""
import os
import signal
import subprocess
import threading

from .paths import MAC, WIN

POPEN = {"creationflags": 0x08000000} if WIN else {"start_new_session": True}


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
