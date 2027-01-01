"""The top of the window. On Windows the page takes the place of the system's bar and draws the buttons itself; elsewhere, or if that
cannot be done, the system's bar stays and takes the colour of what lies under it."""
import re

from .paths import MAC, WIN

BACK = {True: "#0b0b0d", False: "#f1f1f3"}  # the window's own ground, as in app.css


def is_dark(theme):
    """What "same as this computer" comes to, before there is a page to ask."""
    if theme != "system":
        return theme != "light"
    try:
        if WIN:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
                return not winreg.QueryValueEx(k, "AppsUseLightTheme")[0]
        if MAC:
            from Foundation import NSUserDefaults
            return NSUserDefaults.standardUserDefaults().stringForKey_("AppleInterfaceStyle") == "Dark"
    except Exception:
        pass
    return True


def rgb(colour):
    if not re.fullmatch(r"#[0-9a-f]{6}", colour):
        raise ValueError("colour")
    return tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))


def win_values(colour, dark):
    """What to tell Windows, by attribute number. Its colours are written blue first."""
    r, g, b = rgb(colour)
    ref = b << 16 | g << 8 | r
    return {20: int(dark), 35: ref, 34: ref, 36: 0xFFFFFF if dark else 0x0E0C0C}  # buttons, bar, edge, words


def paint(window, colour, dark, theme):
    """Colour the bar. False where the system keeps its own: Windows 10 knows only black and white, Linux nothing at all."""
    native = getattr(window, "native", None)
    if native is None:
        return False
    if WIN:
        import ctypes
        from ctypes import wintypes
        put = ctypes.WinDLL("dwmapi").DwmSetWindowAttribute
        put.argtypes, put.restype = [wintypes.HWND, wintypes.DWORD, ctypes.c_void_p, wintypes.DWORD], ctypes.c_long
        hwnd = getattr(window, "hwnd", None)  # asked for once: only the window's own thread may
        if hwnd is None:
            hwnd = window.hwnd = int(native.Handle.ToInt64())
        said = {}
        for what, value in win_values(colour, dark).items():
            said[what] = put(hwnd, what, ctypes.byref(ctypes.c_uint32(value)), 4)
        if said[20]:  # the first Windows 10 to have dark bars called it 19
            put(hwnd, 19, ctypes.byref(ctypes.c_uint32(int(dark))), 4)
        return said[35] == 0 or bool(getattr(window, "exe", None))
    if MAC:
        import AppKit
        from PyObjCTools import AppHelper
        r, g, b = (v / 255 for v in rgb(colour))

        def do():
            c = AppKit.NSColor.colorWithSRGBRed_green_blue_alpha_(r, g, b, 1)
            native.setTitlebarAppearsTransparent_(True)
            native.setBackgroundColor_(c)
            if native.respondsToSelector_("setTitlebarSeparatorStyle:"):
                native.setTitlebarSeparatorStyle_(1)  # no line under it
            # the words follow the page; left alone when the page follows the computer, or it could no longer see what that is
            native.setAppearance_(None if theme == "system" else AppKit.NSAppearance.appearanceNamed_("NSAppearanceNameDarkAqua" if dark else "NSAppearanceNameAqua"))
            strip = native.contentView().superview().subviews().lastObject()  # pywebview gives the bar a ground of its own
            if strip.respondsToSelector_("setBackgroundColor:"):
                strip.setBackgroundColor_(c)
        AppHelper.callAfter(do)
        return True
    return False


DOES = {"move": 1, "top": 2, "topleft": 3, "topright": 4, "min": 5, "max": 6, "close": 7}  # the numbers in build/windows/frame.c


def _own():
    """The part of Universal Downloader.exe that takes the system's bar away. None when run by any other Python."""
    import ctypes
    from ctypes import wintypes
    try:
        k = ctypes.WinDLL("kernel32")
        k.GetModuleHandleW.restype, k.GetModuleHandleW.argtypes = wintypes.HMODULE, [wintypes.LPCWSTR]
        exe = ctypes.WinDLL("this program", handle=k.GetModuleHandleW(None))
        exe.FrameTake.argtypes, exe.FrameBig.argtypes, exe.FrameDo.argtypes = [wintypes.HWND], [wintypes.HWND], [wintypes.HWND, ctypes.c_int]
        return exe
    except (AttributeError, OSError):
        return None


def take_over(window, chrome):
    """Windows: let the page reach the top of the window and draw the bar itself. It has to happen between the window being made and
    being shown, and pywebview has no place for that, so its browser class is stepped into. Anything missing: the system's bar stays."""
    exe = _own()
    if exe is None:
        return
    make, ready = chrome.__init__, chrome.on_webview_ready

    def __init__(self, form, *a, **k):
        make(self, form, *a, **k)
        try:
            hwnd = int(form.Handle.ToInt64())
            if exe.FrameTake(hwnd):
                window.hwnd, window.exe = hwnd, exe
        except Exception as e:
            print(f"the system's title bar stays: {e!r}")

    def on_webview_ready(self, sender, args):
        try:  # dragging, double click and the window's menu, done by the browser itself; an old one leaves the first two to the page
            if args.IsSuccess:
                sender.CoreWebView2.Settings.IsNonClientRegionSupportEnabled = True
        except Exception as e:
            print(f"the page moves the window: {e!r}")
        window.core = getattr(sender, "CoreWebView2", None)
        ready(self, sender, args)

    chrome.__init__, chrome.on_webview_ready = __init__, on_webview_ready


def rest(window, yes):
    """Windows: while the window is down in the taskbar the page gives its memory back. It goes on working, and is whole again when it comes up."""
    core = getattr(window, "core", None)
    if core is None:
        return
    from Microsoft.Web.WebView2.Core import CoreWebView2MemoryUsageTargetLevel as Level
    from System import Action

    def do():
        try:
            core.MemoryUsageTargetLevel = Level.Low if yes else Level.Normal
        except Exception as e:  # an older WebView2
            print(f"the page keeps its memory: {e!r}")
    window.native.BeginInvoke(Action(do))


def state(window):
    """None when the system draws the bar; otherwise whether the window fills the screen."""
    exe = getattr(window, "exe", None)
    return {"big": bool(exe.FrameBig(window.hwnd))} if exe else None


def do(window, what):
    exe = getattr(window, "exe", None)
    return bool(exe and exe.FrameDo(window.hwnd, DOES[what]))
