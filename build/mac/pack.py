"""Packs what goes to other computers, one folder for each system: python3 build/mac/pack.py

"Universal Downloader - Windows + Mac.zip" holds both, "Universal Downloader - Mac.zip" the Mac part alone.
"""
import os
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SKIP = {"__pycache__", ".ruff_cache", ".pytest_cache", "install.ps1", "icon.ico"}
GUIDE, SETUP = ROOT / "อ่านก่อนติดตั้ง.txt", ROOT / "Universal Downloader Setup.exe"
MAC = [ROOT / "Install - Mac.command", ROOT / "Uninstall - Mac.command"] + sorted(p for p in (ROOT / "app").rglob("*") if p.is_file() and not SKIP & set(p.parts))


def pack(name, files):
    out = ROOT / name
    with zipfile.ZipFile(f"{out}.new", "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p, at in files:
            i = zipfile.ZipInfo.from_file(p, "Universal Downloader/" + at)
            i.compress_type = zipfile.ZIP_STORED if p.suffix == ".exe" else zipfile.ZIP_DEFLATED
            i.create_system = 3  # the Mac keeps what may be started from here
            i.external_attr = (0o100755 if p.suffix in (".command", ".sh") else 0o100644) << 16
            z.writestr(i, p.read_bytes())
    os.replace(f"{out}.new", out)
    print(name, len(files), out.stat().st_size)


mac = [(p, "Mac/" + p.relative_to(ROOT).as_posix()) for p in MAC]
pack("Universal Downloader - Mac.zip", [(GUIDE, GUIDE.name)] + mac)
if SETUP.exists():
    pack("Universal Downloader - Windows + Mac.zip", [(GUIDE, GUIDE.name), (SETUP, "Windows/" + SETUP.name)] + mac)
