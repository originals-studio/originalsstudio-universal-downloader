#!/bin/bash
# Installs Universal Downloader for the current user on macOS (and Linux). No admin password, nothing system-wide.
set -euo pipefail
export LC_ALL=en_US.UTF-8 2>/dev/null || true
SRC="$(cd "$(dirname "$0")/.." && pwd)"
# One line that fills up as the work goes on. What the tools themselves say goes to a log, shown only if something fails.
BAR=0
step() { BAR=$1; shift; NOW="$*"; [ -t 3 ] || { printf '  %s\n' "$NOW" >&3; return; }
  local full=$((BAR * 28 / 100)) a="" b="" i; for ((i = 0; i < 28; i++)); do [ $i -lt $full ] && a="$a━" || b="$b━"; done
  printf '\r\033[2K  \033[38;5;105m%s\033[38;5;238m%s\033[0m %3d%%  %s' "$a" "$b" "$BAR" "$NOW" >&3; }
fail() { trap - ERR; printf '\n\n  \033[31mติดตั้งไม่สำเร็จ: %s\033[0m\n  เช็กอินเทอร์เน็ต แล้วเปิดตัวติดตั้งนี้อีกครั้ง\n\n' "$*" >&3; tail -n 6 "$LOG" | sed 's/^/  /' >&3; exit 1; }
trap 'fail "หยุดตอน ${NOW:-เริ่ม}"' ERR

OS="$(uname -s)"; ARCH="$(uname -m)"
if [ "$OS" = Darwin ]; then
  # A Terminal running under Rosetta reports the wrong chip
  [ "$(sysctl -n hw.optional.arm64 2>/dev/null || echo 0)" = 1 ] && ARCH=arm64
  DEST="${OL_HOME:-$HOME/Library/Application Support/UniversalDownloader}"
  UV="uv-$([ "$ARCH" = arm64 ] && echo aarch64 || echo x86_64)-apple-darwin"
else
  DEST="${OL_HOME:-$HOME/.local/share/universal-downloader}"
  UV="uv-$ARCH-unknown-linux-gnu"
fi
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$SRC/loader/__init__.py")"
UVBASE="https://github.com/astral-sh/uv/releases/latest/download"
export OL_HOME="$DEST" UV_PYTHON_INSTALL_DIR="$DEST/python" UV_CACHE_DIR="$DEST/data/uv-cache" UV_NO_CONFIG=1 UV_PYTHON_PREFERENCE=only-managed UV_LINK_MODE=copy
mkdir -p "$DEST/bin" "$DEST/data"
LOG="$DEST/data/install.log"; exec 3>&1 >"$LOG" 2>&1

[ -t 3 ] && printf '\033[H\033[2J' >&3
printf '\n  \033[1mUniversal Downloader\033[0m  \033[38;5;245mOriginals Studio\033[0m\n  \033[38;5;245mใช้เวลาราว 2-5 นาที ขึ้นกับความเร็วเน็ต ปล่อยหน้าต่างนี้ไว้ได้เลย\033[0m\n\n' >&3

step 3 "ปิดโปรแกรมเดิม"
pkill -f "$DEST/venv/bin/python" 2>/dev/null || true

step 8 "เตรียมโปรแกรม"
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
curl -fL --retry 4 -sS -o "$T/uv.tgz" "$UVBASE/$UV.tar.gz"
curl -fsL --retry 4 -o "$T/uv.sha" "$UVBASE/$UV.tar.gz.sha256"
WANT="$(cut -d' ' -f1 "$T/uv.sha")"
GOT="$( (shasum -a 256 "$T/uv.tgz" 2>/dev/null || sha256sum "$T/uv.tgz") | cut -d' ' -f1)"
[ "$WANT" = "$GOT" ] || fail "ไฟล์ที่โหลดมาไม่สมบูรณ์"
tar -xzf "$T/uv.tgz" -C "$T"; mv -f "$T/$UV/uv" "$DEST/bin/uv"
step 18 "เตรียมโปรแกรม"
"$DEST/bin/uv" python install 3.12
"$DEST/bin/uv" venv --clear --python 3.12 "$DEST/venv"

step 35 "ติดตั้ง Engine"
"$DEST/bin/uv" pip install --python "$DEST/venv/bin/python" -r "$SRC/requirements.txt"
rm -rf "$DEST/app.before"; [ -d "$DEST/app" ] && mv "$DEST/app" "$DEST/app.before"; rm -rf "$DEST/app.old" "$DEST/update"; cp -R "$SRC" "$DEST/app"

step 55 "โหลด FFmpeg"
(cd "$DEST/app" && "$DEST/venv/bin/python" -u -m loader.ffmpeg_setup) | while read -r l; do echo "$l"; case "$l" in *%) n="${l//[!0-9]/}"; step $((55 + ${n:-0} * 38 / 100)) "โหลด FFmpeg";; esac; done || fail "โหลด FFmpeg ไม่ได้"

step 94 "เช็กเวอร์ชันล่าสุด"
(cd "$DEST/app" && PYTHONPATH="$DEST/app" "$DEST/venv/bin/python" -m loader --newest) || true
VERSION="$(sed -n 's/^__version__ = "\(.*\)"/\1/p' "$DEST/app/loader/__init__.py")"

step 98 "สร้างไอคอนโปรแกรม"
if [ "$OS" = Darwin ]; then
  xattr -dr com.apple.quarantine "$DEST" 2>/dev/null || true
  APPS=/Applications; [ -w "$APPS" ] || APPS="$HOME/Applications"; mkdir -p "$APPS"
  APP="$APPS/Universal Downloader.app"; rm -rf "$APP"; mkdir -p "$APP/Contents/MacOS" "$APP/Contents/Resources"
  cp "$SRC/assets/icon.icns" "$APP/Contents/Resources/icon.icns"
  cat > "$APP/Contents/MacOS/UniversalDownloader" <<X
#!/bin/bash
export OL_HOME="$DEST" LANG=en_US.UTF-8
cd "$DEST/app" && exec "$DEST/venv/bin/python" -m loader >> "$DEST/data/log.txt" 2>&1
X
  chmod +x "$APP/Contents/MacOS/UniversalDownloader"
  cat > "$APP/Contents/Info.plist" <<X
<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE plist PUBLIC "-//Apple//DTD PLIST 1.0//EN" "http://www.apple.com/DTDs/PropertyList-1.0.dtd">
<plist version="1.0"><dict>
<key>CFBundleName</key><string>Universal Downloader</string>
<key>CFBundleDisplayName</key><string>Universal Downloader</string>
<key>CFBundleIdentifier</key><string>studio.originals.universaldownloader</string>
<key>CFBundleVersion</key><string>$VERSION</string>
<key>CFBundleShortVersionString</key><string>$VERSION</string>
<key>CFBundlePackageType</key><string>APPL</string>
<key>CFBundleExecutable</key><string>UniversalDownloader</string>
<key>CFBundleIconFile</key><string>icon</string>
<key>LSMinimumSystemVersion</key><string>12.0</string>
<key>LSArchitecturePriority</key><array><string>$ARCH</string></array>
<key>NSHighResolutionCapable</key><true/>
<key>NSAppTransportSecurity</key><dict><key>NSAllowsLocalNetworking</key><true/></dict>
</dict></plist>
X
  touch "$APP"
  step 100 "เสร็จแล้ว"; printf '\n\n  %s\n\n' "เปิด Universal Downloader ได้จาก Applications หรือ Spotlight" >&3
  [ -n "${OL_NO_LAUNCH:-}" ] || open "$APP"
else
  mkdir -p "$HOME/.local/share/applications"
  cat > "$HOME/.local/share/applications/universal-downloader.desktop" <<X
[Desktop Entry]
Type=Application
Name=Universal Downloader
Exec=env OL_HOME="$DEST" PYTHONPATH="$DEST/app" "$DEST/venv/bin/python" -m loader
Icon=$DEST/app/assets/icon.png
Categories=AudioVideo;
X
  step 100 "เสร็จแล้ว"; printf '\n\n  %s\n\n' "เปิด Universal Downloader ได้จากเมนูโปรแกรม" >&3
fi
