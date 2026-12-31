/* Universal Downloader.exe: starts the program with its own name and icon in the taskbar, Task Manager and firewall.
   It sits next to python312.dll and runs "-m loader" unless it is given something else to do. */
#include <windows.h>
#include <wchar.h>
typedef int (*Main)(int, wchar_t **);
int WINAPI wWinMain(HINSTANCE a, HINSTANCE b, PWSTR c, int d) {
  static wchar_t dir[4096], path[4200], app[4200];
  GetModuleFileNameW(NULL, dir, 4096);
  wchar_t *s = wcsrchr(dir, L'\\'); if (s) *s = 0;            /* ...\python */
  wcscpy(path, dir); wcscat(path, L"\\python312.dll");
  wcscpy(app, dir); s = wcsrchr(app, L'\\'); if (s) *s = 0;
  SetEnvironmentVariableW(L"OL_HOME", app);
  SetEnvironmentVariableW(L"PYTHONUTF8", L"1");
  SetEnvironmentVariableW(L"PYTHONHOME", NULL); SetEnvironmentVariableW(L"PYTHONPATH", NULL);
  wcscat(app, L"\\app"); SetCurrentDirectoryW(app);
  SetEnvironmentVariableW(L"PYTHONPATH", app);
  HMODULE m = LoadLibraryExW(path, NULL, LOAD_WITH_ALTERED_SEARCH_PATH);
  Main run = m ? (Main)(void *)GetProcAddress(m, "Py_Main") : NULL;
  if (!run) {
    MessageBoxW(NULL, L"ไฟล์โปรแกรมไม่ครบ เปิดตัวติดตั้งอีกครั้งเพื่อซ่อม", L"Universal Downloader", MB_ICONERROR);
    return 1;
  }
  wchar_t *start[] = {__wargv[0], L"-m", L"loader", NULL};
  return __argc > 1 ? run(__argc, __wargv) : run(3, start);
}
