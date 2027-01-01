"""Puts a new version where every installed copy looks for it:

    python3 build/publish.py updates "what is new" "and this too"

The version is the one in app/loader/__init__.py.
The files are written there; nothing is sent. Commit and push to let everyone have it.
"""
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SKIP = {"__pycache__", ".ruff_cache", ".DS_Store"}
KEEP = 3  # older ones go


def number(v):
    return tuple(map(int, v.split(".")))


def main(folder, *notes):
    folder = Path(folder)
    v = re.search(r'"(\d+\.\d+\.\d+)"', (ROOT / "app/loader/__init__.py").read_text("utf-8"))[1]
    now = folder / "latest.json"
    if now.exists() and number(json.loads(now.read_text("utf-8"))["version"]) >= number(v):
        sys.exit(f"{v} is not newer than what is there; raise __version__ first")
    if not notes:
        sys.exit("say what is new")
    pack = folder / f"app-{v}.zip"
    with zipfile.ZipFile(pack, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted((ROOT / "app").rglob("*")):
            if p.is_file() and not SKIP & set(p.parts):
                z.write(p, p.relative_to(ROOT / "app").as_posix())
    # it has to start from the very files that go out
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as t:
        with zipfile.ZipFile(pack) as z:
            z.extractall(f"{t}/app")
        r = subprocess.run([os.environ.get("PY", sys.executable), "-m", "loader"], cwd=f"{t}/app", capture_output=True, encoding="utf-8", errors="replace", timeout=120,
                           env={**os.environ, "OL_CHECK": "1", "OL_HOME": f"{t}/home", "PYTHONPATH": f"{t}/app"})
    if f"starts {v}" not in r.stdout:
        pack.unlink()
        sys.exit(f"it does not start:\n{r.stderr}")
    data = pack.read_bytes()
    now.write_text(json.dumps({"version": v, "file": pack.name, "sha256": hashlib.sha256(data).hexdigest(), "notes": list(notes)}, ensure_ascii=False, indent=1) + "\n", "utf-8")
    for old in sorted(folder.glob("app-*.zip"), key=lambda p: number(p.stem[4:]))[:-KEEP]:
        old.unlink()
    print(f"{v}: {pack.name}, {len(data) / 1e6:.1f} MB")


if __name__ == "__main__":
    main(*sys.argv[1:])
