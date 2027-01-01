#!/bin/bash
DEST="$HOME/Library/Application Support/UniversalDownloader"
echo "จะลบโปรแกรม Universal Downloader และประวัติการโหลด ไฟล์วิดีโอและเสียงที่โหลดไว้ยังอยู่ครบ"
read -r -p "พิมพ์ y แล้วกด Enter เพื่อลบ: " a
[ "$a" = y ] || exit 0
pkill -f "$DEST/venv/bin/python" 2>/dev/null
MOVED="$(iconv -f UTF-16 -t UTF-8 "$DEST/data/separator-place.txt" 2>/dev/null)"  # the separator, if it was moved to another drive
case "$MOVED" in */"Universal Downloader - Separator") rm -rf "$MOVED" ;; esac
rm -rf "$DEST" "/Applications/Universal Downloader.app" "$HOME/Applications/Universal Downloader.app"
echo "ลบเรียบร้อย"
