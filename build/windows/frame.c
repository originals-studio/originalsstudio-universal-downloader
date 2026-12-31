/* The window without the system's title bar, so the page reaches its top edge. Everything else stays the system's own: the shadow, the
   edges to pull, snapping, the taskbar. Part of Universal Downloader.exe; called from loader/frame.py. In C, because it runs for every message. */
#include <windows.h>
#include <shellapi.h>
static WNDPROC before;
static int was, back;  /* how the window stood (0 its own size, 1 all of the screen, 2 put away), and whether it is coming back from that */
#define ACT (WM_APP + 0x3d1)
enum { MOVE = 1, TOP, TOPLEFT, TOPRIGHT, MINI, MAXI, SHUT };

static int edge(HWND w) {  /* what a maximised window hangs over the screen's edge */
  UINT dpi = GetDpiForWindow(w);
  return GetSystemMetricsForDpi(SM_CYSIZEFRAME, dpi) + GetSystemMetricsForDpi(SM_CXPADDEDBORDER, dpi);
}
static LRESULT CALLBACK proc(HWND w, UINT m, WPARAM a, LPARAM b) {
  if (m == WM_NCCALCSIZE && a) {
    RECT *r = &((NCCALCSIZE_PARAMS *)b)->rgrc[0]; LONG top = r->top;
    LRESULT v = CallWindowProcW(before, w, m, a, b);
    if (v) return v;
    r->top = top;
    if (IsZoomed(w)) {
      r->top += edge(w);
      MONITORINFO on = {sizeof on}; GetMonitorInfoW(MonitorFromWindow(w, MONITOR_DEFAULTTONEAREST), &on);
      for (UINT side = 0; side < 4; side++) {  /* leave a line for a taskbar that hides itself, or it could not be called back */
        APPBARDATA bar = {sizeof bar}; bar.uEdge = side; bar.rc = on.rcMonitor;
        if (!SHAppBarMessage(ABM_GETAUTOHIDEBAREX, &bar)) continue;
        if (side == ABE_LEFT) r->left += 2; else if (side == ABE_TOP) r->top += 2; else if (side == ABE_RIGHT) r->right -= 2; else r->bottom -= 2;
      }
    }
    return 0;
  }
  /* Coming back, WinForms sets the size once more and adds the height of the bar that is gone: the window would grow each time. */
  if (m == WM_WINDOWPOSCHANGING && back) ((WINDOWPOS *)b)->flags |= SWP_NOSIZE | SWP_NOMOVE;
  if (m == WM_WINDOWPOSCHANGED) {
    int now = IsIconic(w) ? 2 : IsZoomed(w) ? 1 : 0, held = back;
    back = held || (was && !now); was = now;
    LRESULT v = CallWindowProcW(before, w, m, a, b);
    back = held;
    return v;
  }
  if (m == ACT) {
    POINT p; GetCursorPos(&p); LPARAM at = MAKELPARAM(p.x, p.y);
    static const WPARAM hit[] = {0, HTCAPTION, HTTOP, HTTOPLEFT, HTTOPRIGHT};
    if (a >= MOVE && a <= TOPRIGHT) {
      if (GetAsyncKeyState(GetSystemMetrics(SM_SWAPBUTTON) ? VK_RBUTTON : VK_LBUTTON) >= 0) return 0;  /* let go before we were told */
      if (a != MOVE && IsZoomed(w)) return 0;
      ReleaseCapture(); SendMessageW(w, WM_NCLBUTTONDOWN, hit[a], at);
    } else if (a == MINI) SendMessageW(w, WM_SYSCOMMAND, SC_MINIMIZE, 0);
    else if (a == MAXI) SendMessageW(w, WM_SYSCOMMAND, IsZoomed(w) ? SC_RESTORE : SC_MAXIMIZE, 0);
    else if (a == SHUT) SendMessageW(w, WM_CLOSE, 0, 0);
    return 0;
  }
  return CallWindowProcW(before, w, m, a, b);
}
__declspec(dllexport) int FrameTake(HWND w) {
  if (before || !IsWindow(w)) return 0;
  before = (WNDPROC)GetWindowLongPtrW(w, GWLP_WNDPROC);
  if (!before) return 0;
  was = IsIconic(w) ? 2 : IsZoomed(w) ? 1 : 0;
  SetWindowLongPtrW(w, GWLP_WNDPROC, (LONG_PTR)proc);
  SetWindowPos(w, NULL, 0, 0, 0, 0, SWP_FRAMECHANGED | SWP_NOMOVE | SWP_NOSIZE | SWP_NOZORDER | SWP_NOACTIVATE);
  return 1;
}
__declspec(dllexport) int FrameDo(HWND w, int what) { return before && PostMessageW(w, ACT, (WPARAM)what, 0); }
__declspec(dllexport) int FrameBig(HWND w) { return IsZoomed(w); }
