"""Where everything lives. The installer creates HOME; user data stays in HOME/data."""
import os
import shutil
import sys
from pathlib import Path

WIN = sys.platform == "win32"
MAC = sys.platform == "darwin"
EXE = ".exe" if WIN else ""

APP_DIR = Path(__file__).resolve().parent.parent
WEB_DIR = APP_DIR / "web"
ASSETS = APP_DIR / "assets"
BACKUP_ENGINE = APP_DIR / "engine-backup" / "yt-dlp.zip"


def _home() -> Path:
    if os.environ.get("OL_HOME"):
        return Path(os.environ["OL_HOME"])
    if WIN:
        return Path(os.environ.get("LOCALAPPDATA", Path.home() / "AppData/Local")) / "UniversalDownloader"
    if MAC:
        return Path.home() / "Library/Application Support/UniversalDownloader"
    return Path.home() / ".local/share/universal-downloader"


HOME = _home()
BIN = HOME / "bin"
DATA = HOME / "data"
CACHE = DATA / "cache"
LOG = DATA / "log.txt"
TMP = ".originals-tmp"  # work in progress, inside the folder it will end up in
for _d in (DATA, CACHE):
    _d.mkdir(parents=True, exist_ok=True)


def tool(name: str) -> str:
    """Bundled binary first, then the Python environment, then PATH."""
    here = Path(sys.executable).parent
    for d in (BIN, here, here / "Scripts"):
        p = d / f"{name}{EXE}"
        if p.exists():
            return str(p)
    return shutil.which(name) or name


def python() -> str:
    """python.exe, never pythonw.exe: workers talk over pipes."""
    p = Path(sys.executable)
    if WIN and p.name.lower() != "python.exe":
        return str(p.with_name("python.exe"))
    return str(p)


def default_outdir() -> str:
    base = {True: "Videos", False: "Movies"}[WIN] if (WIN or MAC) else "Videos"
    return str(Path.home() / base / "Universal Downloader")
