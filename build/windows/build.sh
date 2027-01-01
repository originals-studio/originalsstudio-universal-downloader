#!/bin/bash
# Builds "Universal Downloader Setup.exe" on Linux:  build.sh WORKDIR [URL-OF-A-RUNNING-APP, to redraw the pictures]
# Needs: nsis, gcc-mingw-w64-x86-64, uv (with a Linux Python 3.12), node with playwright, python3 with Pillow (PY=...)
set -euo pipefail; HERE=$(cd "$(dirname "$0")" && pwd); ROOT=$(cd "$HERE/../.." && pwd); PY=${PY:-python3}; mkdir -p "$1"; cd "$1"; W=$PWD
VERSION=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$ROOT/app/loader/__init__.py")
export UV_CACHE_DIR=$W/uvc UV_LINK_MODE=copy
[ -d py ] || UV_PYTHON_INSTALL_DIR=$W/py uv python install cpython-3.12-windows-x86_64-none
[ -d sp ] || uv pip install -q --python-platform x86_64-pc-windows-msvc --python-version 3.12 --target sp -r "$ROOT/app/requirements.txt"
get() { [ -f "$1" ] || curl -fsSL -o "$1" "$2"; }
get ff.zip "${FFMPEG_URL:-}"; get uv.zip https://github.com/astral-sh/uv/releases/latest/download/uv-x86_64-pc-windows-msvc.zip
cp "$ROOT/app/assets/icon.ico" "$HERE/launcher.rc" .; sed -i "s/2,0,0,0/${VERSION//./,},0/; s/2\.0\.0/$VERSION/" launcher.rc
x86_64-w64-mingw32-windres --codepage=65001 launcher.rc -O coff l.res
x86_64-w64-mingw32-gcc -municode -mwindows -O2 -s -finput-charset=UTF-8 "$HERE/launcher.c" "$HERE/frame.c" l.res -o launcher.exe
# a fresh folder each time, holding only what the program uses
STAGE=$(mktemp -d "$W/stage.XXXX"); P=$STAGE/python; SP=$P/Lib/site-packages; mkdir -p "$P" "$STAGE/bin" "$STAGE/app"; chmod 755 "$STAGE"
(cd py/cpython-3.12*-windows-x86_64-none; tar c --exclude=__pycache__ --exclude=./python --exclude=./include --exclude=./libs --exclude=./tcl --exclude='./Lib/site-packages/*' --exclude=./Lib/{test,idlelib,tkinter,turtledemo,ensurepip,EXTERNALLY-MANAGED} \
  --exclude=./DLLs/{_tkinter.pyd,tcl86t.dll,tk86t.dll} --exclude='./DLLs/_test*.pyd' .) | tar x -C "$P"
mkdir -p "$SP" "$P/Scripts"; (cd sp; tar c --exclude=__pycache__ --exclude=./bin --exclude=./share --exclude=./.lock --exclude='./numpy/tests' --exclude='./numpy/*/tests' --exclude=./numpy/f2py .) | tar x -C "$SP"
cp sp/bin/deno.exe "$P/Scripts/"; cp launcher.exe "$P/Universal Downloader.exe"
sed -i -E 's#^"?(\.\./)*bin/deno\.exe"?,#../../Scripts/deno.exe,#; /^"?(\.\.\/)*bin\//d; /^"?(\.\.\/)*share\//d' "$SP"/*.dist-info/RECORD   # so an update can replace it
unzip -q -o -j ff.zip '*/bin/ffmpeg.exe' '*/bin/ffprobe.exe' -d "$STAGE/bin"; unzip -q -o -j uv.zip uv.exe -d "$STAGE/bin"
(cd "$ROOT/app"; tar c --exclude=__pycache__ --exclude=.ruff_cache --exclude=./install --exclude=icon.icns .) | tar x -C "$STAGE/app"
"$(uv python find 3.12)" -S -m compileall -q -j 4 "$P/Lib" "$STAGE/app" > /dev/null || true   # first start without a wait
mkdir -p art; if [ -n "${2:-}" ]; then node "$HERE/art.js" "$W/art" "$2"; "$PY" -c "
import glob
from PIL import Image
for f in glob.glob('art/*.png'): Image.open(f).convert('RGB').save(f[:-3] + 'bmp')"; fi
makensis ${FAST:+-DFAST} -V2 -INPUTCHARSET UTF8 -DROOT="$ROOT" -DSTAGE="$STAGE" -DART="$W/art" -DVERSION="$VERSION" -DKB=$(du -sk "$STAGE" | cut -f1) "-DOUT=$W/Universal Downloader Setup.exe" "$HERE/setup.nsi"
echo "stage: $STAGE"; ls -la "$W/Universal Downloader Setup.exe"
