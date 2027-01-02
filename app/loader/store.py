"""Small JSON files, written atomically so a crash never leaves half a file."""
import json
import os
import threading
import time

from .paths import DATA, default_outdir

DEFAULTS = {
    "outdir": default_outdir(),
    "project": "",
    "projects": [],
    "theme": "dark",
    "concurrency": 3,
    "template": "title",
    "watchClipboard": True,
    "instant": False,
    "cookies": "none",
    "cookieFile": "",
    "encoder": "auto",
    "threads": 8,
    "notify": True,
    "openWhenDone": False,
    "presets": [],
    "tuned": 1,
    "beside": True,
    "selfUpdate": True,
    "marks": {"to": "premiere", "fps": "24", "every": "beat"},
    "convPresets": [],
    "convLast": {"format": "mp4"},
    "last": {"kind": "video", "format": "mp4", "quality": 0},
}


class JsonFile:
    def __init__(self, name, default):
        self.path = DATA / name
        self.lock = threading.RLock()
        try:
            self.value = json.loads(self.path.read_text("utf-8"))
        except FileNotFoundError:
            self.value = default
        except Exception:
            # Unreadable: keep the broken file for inspection, start clean.
            try:
                os.replace(self.path, f"{self.path}.broken-{int(time.time())}")
            except OSError:
                pass
            self.value = default

    def save(self):
        with self.lock:
            tmp = f"{self.path}.tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(self.value, ensure_ascii=False))  # one call: other threads may be editing
                f.flush()
                os.fsync(f.fileno())
            for i in range(6):  # antivirus on Windows can hold the file for a moment
                try:
                    os.replace(tmp, self.path)
                    return
                except PermissionError:
                    time.sleep(0.05 * (i + 1))


class Settings(JsonFile):
    def __init__(self):
        super().__init__("settings.json", {})
        if not isinstance(self.value, dict):
            self.value = {}
        if "tuned" not in self.value and self.value.get("encoder") == "cpu":  # that was the default before "auto" existed
            del self.value["encoder"]
        self.value = {**DEFAULTS, **{k: v for k, v in self.value.items() if k in DEFAULTS and isinstance(v, type(DEFAULTS[k]))}}

    def __getitem__(self, k):
        return self.value[k]

    def update(self, patch: dict):
        with self.lock:
            for k, v in patch.items():
                if k in DEFAULTS and isinstance(v, type(DEFAULTS[k])):
                    self.value[k] = v
            self.value["concurrency"] = max(1, min(5, self.value["concurrency"]))
            name = self.value["project"].strip()
            self.value["project"] = name
            if name:
                rest = [p for p in self.value["projects"] if p != name]
                self.value["projects"] = [name, *rest][:12]
            self.save()
