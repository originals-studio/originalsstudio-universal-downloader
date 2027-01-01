"""Installs FFmpeg and FFprobe by itself: right build for the machine, verified, nothing touched system-wide.

Used by the installers (python -m loader.ffmpeg_setup) and by the app when the files go missing.
"""
import gzip
import hashlib
import os
import platform
import shutil
import ssl
import subprocess
import sys
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

from .osutil import POPEN
from .paths import BIN, EXE, MAC, WIN

GYAN = "https://github.com/GyanD/codexffmpeg/releases/download/7.1.1/ffmpeg-7.1.1-essentials_build.zip"
STATIC = "https://github.com/eugeneware/ffmpeg-static/releases/download/b6.1.1/"
# (address, sha256, {file inside: name on disk})   the first source that works wins
SOURCES = {
    "win": [
        [(GYAN, "04861d3339c5ebe38b56c19a15cf2c0cc97f5de4fa8910e4d47e5e6404e4a2d4", ("ffmpeg", "ffprobe"))],
        [(STATIC + "ffmpeg-win32-x64.gz", "8883a3dffbd0a16cf4ef95206ea05283f78908dbfb118f73c83f4951dcc06d77", ("ffmpeg",)),
         (STATIC + "ffprobe-win32-x64.gz", "f309e6223ad89d2fe54bccd420a7709b66fd27540674e92309578ed491a43c8d", ("ffprobe",))]],
    "mac-arm64": [
        [(STATIC + "ffmpeg-darwin-arm64.gz", "8923876afa8db5585022d7860ec7e589af192f441c56793971276d450ed3bbfa", ("ffmpeg",)),
         (STATIC + "ffprobe-darwin-arm64.gz", "d986a8ec7b030899fe66a8a288ed809a3543338705a3ce178cfb85869c5d80be", ("ffprobe",))]],
    "mac-x64": [
        [(STATIC + "ffmpeg-darwin-x64.gz", "929b375c1182d956c51f7ac25e0b2b0411fb01f6f407aa15c9758efeb4242106", ("ffmpeg",)),
         (STATIC + "ffprobe-darwin-x64.gz", "d4da574d6e2e197bd259b47d69cf262df9e312af24ad960444f6d806d3d4c186", ("ffprobe",))]],
    "linux-x64": [
        [(STATIC + "ffmpeg-linux-x64.gz", "bfe8a8fc511530457b528c48d77b5737527b504a3797a9bc4866aeca69c2dffa", ("ffmpeg",)), (STATIC + "ffprobe-linux-x64.gz", "25d9b6ccb05e3d9de9e04e31e2506d8dd7f9f0418981965ac6df12e8d3afd067", ("ffprobe",))]],
}


def machine():
    if WIN:
        return "win"
    arm = platform.machine() in ("arm64", "aarch64")
    return ("mac-arm64" if arm else "mac-x64") if MAC else "linux-x64"


def works(name, folder=BIN):
    p = folder / f"{name}{EXE}"
    if not p.exists():
        return False
    try:
        return subprocess.run([str(p), "-version"], capture_output=True, timeout=60, **POPEN).returncode == 0
    except Exception:
        return False


def ready():
    return works("ffmpeg") and works("ffprobe")


def _context():
    try:
        import certifi
        ctx = ssl.create_default_context(cafile=certifi.where())
        ctx.load_default_certs()
        return ctx
    except Exception:
        return ssl.create_default_context()


def _fetch(url, sha, dest, on_pct, resume=False):
    """resume: goes on from what an earlier try left in dest."""
    dest, left = Path(dest), 3
    if not resume:
        dest.unlink(missing_ok=True)
    while True:
        h, got = hashlib.sha256(), 0
        if dest.exists():
            with open(dest, "rb") as f:
                while chunk := f.read(1 << 20):
                    h.update(chunk)
                    got += len(chunk)
        start = got
        try:
            if not got or h.hexdigest() != sha:
                ask = urllib.request.Request(url, headers={"Range": f"bytes={got}-"} if got else {})
                with urllib.request.urlopen(ask, timeout=40, context=_context()) as r:
                    if got and r.status != 206:  # from the beginning after all
                        h, got, start = hashlib.sha256(), 0, 0
                    total = got + int(r.headers.get("Content-Length") or 0)
                    with open(dest, "ab" if got else "wb") as f:
                        while chunk := r.read(1 << 18):
                            f.write(chunk)
                            h.update(chunk)
                            got += len(chunk)
                            if total:
                                on_pct(got / total * 100)
                if got < total:
                    raise OSError("cut off")
            if h.hexdigest() != sha:
                dest.unlink()
                raise ValueError("checksum mismatch")
            return
        except Exception as e:
            if getattr(e, "code", 0) == 416:  # more than there is: not ours
                dest.unlink(missing_ok=True)
            if not resume:
                dest.unlink(missing_ok=True)
            left = 2 if resume and got - start > 1 << 24 else left - 1  # as long as it moves, it goes on
            if not left or getattr(e, "errno", 0) == 28:
                raise
            time.sleep(2 * (3 - left))


def install(on_pct=lambda p: None):
    BIN.mkdir(parents=True, exist_ok=True)
    last = None
    for source in SOURCES[machine()]:
        try:
            with tempfile.TemporaryDirectory(dir=BIN, ignore_cleanup_errors=True) as t:
                t = Path(t)
                for n, (url, sha, names) in enumerate(source):
                    pack = t / "pack"
                    _fetch(url, sha, pack, lambda p: on_pct((n * 100 + p) / len(source)))
                    if url.endswith(".zip"):
                        with zipfile.ZipFile(pack) as z:
                            for name in names:
                                inner = next(i for i in z.namelist() if i.endswith(f"/bin/{name}{EXE}"))
                                with z.open(inner) as a, open(t / f"{name}{EXE}", "wb") as b:
                                    shutil.copyfileobj(a, b)
                    else:
                        with gzip.open(pack) as a, open(t / f"{names[0]}{EXE}", "wb") as b:
                            shutil.copyfileobj(a, b)
                for name in ("ffmpeg", "ffprobe"):
                    f = t / f"{name}{EXE}"
                    f.chmod(0o755)
                    if MAC and not works(name, t):
                        subprocess.run(["codesign", "--force", "--sign", "-", str(f)], capture_output=True)
                    if not works(name, t):
                        raise RuntimeError(f"{name} does not start on this computer")
                    os.replace(f, BIN / f.name)
            return
        except Exception as e:
            last = e
            print(f"ffmpeg source failed: {e}", file=sys.stderr)
    raise last


if __name__ == "__main__":
    if ready():
        print("FFmpeg OK")
        sys.exit()
    shown = [-10]

    def show(p):
        if p - shown[0] >= 10:
            shown[0] = p
            print(f"  FFmpeg {p:.0f}%", flush=True)

    try:
        install(show)
        print("FFmpeg OK")
    except Exception as e:
        print(f"FFmpeg: {e}", file=sys.stderr)
        sys.exit(1)
