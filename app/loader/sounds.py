"""The sound of the clips just looked at. It is fetched to draw the wave and to hear tempo and key, so it is fetched once, in its
best form, and a download or a separation of it starts with a file that is already here."""
import hashlib
import os
import time

from .paths import DATA

PLACE, MOST, ONE, LAST = DATA / "sounds", 300e6, 15e6, 86400  # bytes in all, bytes of one, seconds


def at(info, f):
    """Where this stream of this clip lies, or nothing for one whose size the site does not say: that size is how it is known to be whole."""
    size = f.get("filesize")
    if not size or size > ONE or not info.get("id"):
        return None
    mark = hashlib.sha256(repr((info.get("extractor_key") or info.get("extractor"), info["id"], f.get("format_id"), size)).encode()).hexdigest()[:32]
    return PLACE / f"{mark}.{f.get('ext') or 'bin'}"


def has(info, f):
    """The whole stream, if it is here."""
    p = at(info, f)
    try:
        return p if p and p.stat().st_size == f["filesize"] else None
    except OSError:
        return None


def keep(path, to, size):
    """Takes a stream in, when it is as long as the site said."""
    try:
        if path.stat().st_size == size:
            PLACE.mkdir(parents=True, exist_ok=True)
            t = to.with_name(f"{to.name}.{os.getpid()}")
            t.write_bytes(path.read_bytes())
            os.replace(t, to)
            tidy()
    except OSError:  # only a convenience
        pass


def tidy():
    try:
        have = sorted(((f.stat(), f) for f in PLACE.iterdir()), key=lambda x: -x[0].st_mtime)
    except OSError:
        return
    size = 0
    for st, f in have:
        size += st.st_size
        if size > MOST or time.time() - st.st_mtime > LAST:
            try:
                f.unlink()
            except OSError:
                pass
