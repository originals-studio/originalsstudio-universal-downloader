"""Where one shot becomes the next: straight cuts, and the middle of fades, dissolves and wipes.

Each frame is made very small and compared with those around it: as it was a moment ago once everything may have moved a little (so a pan is no cut),
and as colours alone. A small network, taught on labelled clips, reads those numbers over the second around each frame.
"""
import os
import re
import shutil
import subprocess
import threading
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from . import marks

W, H = 48, 27
LAGS = (1, 3, 7, 15, 25)
SEEN = 32  # frames that have to be known on both sides of one
NAMES = len(LAGS) * 2 + 4


def _moved(np, a, b):
    """How unlike two rows of pictures are, each of 24 blocks free to have moved a little. 0 to 255."""
    best = None
    a = a.astype("i2")
    b = np.pad(b.astype("i2"), ((0, 0), (1, 1), (3, 3)), "edge")
    for dy in (0, 1, 2):
        for dx in (0, 1, 2, 3, 4, 5, 6):
            if dy != 1 and dx % 2 == 0 and dx != 3:
                continue
            d = np.abs(a - b[:, dy:dy + H, dx:dx + W])
            d = d.reshape(-1, 3, 9, 8, 6).sum((2, 4), dtype="i4")
            best = d if best is None else np.minimum(best, d)
    return best.mean((1, 2)).astype("f4") / 54


def _colours(np, x):
    """Share of each colour in the picture, coarsely."""
    n = len(x)
    y, u, v = (x[:, i, ::1, ::1].reshape(n, -1).astype("i4") for i in range(3))
    c = (y >> 5) * 1 + (np.clip((u - 64) >> 5, 0, 3)) * 8 + (np.clip((v - 64) >> 5, 0, 3)) * 32
    h = np.bincount((np.arange(n)[:, None] * 128 + c).ravel(), minlength=n * 128).reshape(n, 128).astype("f4") / (W * H)
    return np.sqrt(h)


def features(np, x):
    """x: frames (n, 3, H, W) of bytes, with the neighbours of the first and last wanted frame. One row for each place between frame i-1 and i."""
    n, y = len(x), x[:, 0]
    h, i, out = _colours(np, x), np.arange(n), []
    for lag in LAGS:
        a, b = np.clip(i - (lag + 1) // 2, 0, n - 1), np.clip(i + lag // 2, 0, n - 1)
        out += [np.log1p(_moved(np, y[a], y[b])), 1 - (h[a] * h[b]).sum(1)]
    s = x[:, 0].reshape(n, 9, 3, 16, 3).mean((2, 4), dtype="f4").reshape(n, -1)
    for w in (5, 11):  # half of what was and half of what comes: a dissolve
        a, b = s[np.clip(i - w, 0, n - 1)], s[np.clip(i + w - 1, 0, n - 1)]
        d, m = b - a, s - a
        k = np.clip((d * m).sum(1) / ((d * d).sum(1) + 1), 0, 1)[:, None]
        far = np.abs(d).mean(1)
        out.append(np.log1p(far) * (1 - np.minimum(1, np.abs(m - k * d).mean(1) / (far * 0.5 + 1))) * 4 * (k * (1 - k))[:, 0])
    out += [s.mean(1) / 255, s.std(1) / 64]
    return np.stack(out, 1).astype("f4")


_w = {}


def _net(np, X):
    """(a cut here?, in the middle of a slow change?) for each row, 0 to 1."""
    if not _w:
        with np.load(Path(__file__).with_name("eyes.npz"), allow_pickle=False) as z:
            _w.update({k: z[k].astype("f4") for k in z.files})
    x = (X - _w["mean"]) / _w["spread"]
    for k in ("0", "1"):
        w = _w["w" + k]  # out, in, 9
        x = np.pad(x, ((4, 4), (0, 0)))
        v = np.lib.stride_tricks.sliding_window_view(x, 9, axis=0)  # n, in, 9
        x = np.maximum(0, v.reshape(len(v), -1) @ w.reshape(len(w), -1).T + _w["b" + k])
    x = x @ _w["w2"].T + _w["b2"]
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def read(np, frames):
    """frames: blocks of (n, 3, H, W) in order. Gives the two answers for every frame, and how bright and how flat it is."""
    edge, wait, out, first = SEEN + 8, None, [], True
    blocks = iter(frames)
    block = next(blocks, None)
    while block is not None:
        after = next(blocks, None)
        x = block if wait is None else np.concatenate([wait, block])
        skip = 0 if first else edge
        keep = 0 if after is None else edge
        if len(x) - skip - keep <= 0 and after is not None:
            wait, block = x, after
            continue
        F = features(np, x)
        P = _net(np, F)
        out.append(np.concatenate([P, F[:, -2:]], 1)[skip:len(x) - keep])
        wait, first, block = x[-2 * edge:] if len(x) > 2 * edge else x, first and len(x) <= 2 * edge, after
        if first:  # too little has passed to let go of the start
            out.clear()
    return np.concatenate(out) if out else np.zeros((0, 4), "f4")


def judge(np, R):
    """[(frame, how sure 0 to 1, slow change or 0 frames long)] in order, the doubtful ones included."""
    n, c, t = len(R), R[:, 0].copy(), R[:, 1]
    out = []
    for i in np.nonzero(c > 0.08)[0]:
        if 1 < i < n - 1 and c[i] >= c[max(0, i - 2):i + 3].max() and not (out and i - out[-1][0] <= 2):
            out.append((int(i), float(c[i]), 0))
    hard = np.array([i for i, s, _ in out if s > 0.5])
    at = 0
    while at < n:  # a slow change lasts: one frame says nothing
        if t[at] < 0.35:
            at += 1
            continue
        end = at
        while end < n and t[end] >= 0.35:
            end += 1
        sure = float(np.sort(t[at:end])[-min(5, end - at):].mean()) * min(1, (end - at) / 5)
        w = t[at:end]
        mid = int(round(float((np.arange(at, end) * w).sum() / w.sum())))
        if sure > 0.3 and 3 < mid < n - 3 and not (len(hard) and np.abs(hard - mid).min() < 12):
            out = [x for x in out if x[1] > 0.5 or not at <= x[0] <= end]
            out.append((mid, sure * 0.97, end - at))
        at = end
    return sorted(out)


# ---------------------------------------------------------------- a whole clip

BLOCK, LONGEST = 1024, 3 * 3600  # frames read at a time; seconds of clip at most


def find(path, dest, on):
    """{fps, frames, cuts: [[frame, how sure, slow]], dark: [[first, last]], sheet} of a clip. dest: where the small pictures go, one sheet of them."""
    import numpy as np
    from . import engine as E
    from . import local as LO
    info = E.ffprobe(path)
    v = E.stream(info, "video")
    if not v or LO.is_image(info, v):
        raise E.UserError("novideo", "ไฟล์นี้ไม่มีภาพ")
    dur, rate = float(info["format"].get("duration") or v.get("duration") or 0), LO.frame_rate(v) or "25/1"
    if dur > LONGEST:
        raise E.UserError("long", "คลิปยาวเกิน 3 ชั่วโมง เลือกเฉพาะช่วงก่อน แล้วค่อยแบ่งช็อต")
    fps, (w, h) = E.eval_rate(rate), LO.shown_size(v)
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    small, pace = dest.with_suffix(".part"), (6 if dur < 600 else 3 if dur < 2400 else 1.5)
    tw, th = (240, max(2, round(240 * h / w / 2) * 2)) if w >= h else (max(2, round(240 * w / h / 2) * 2), 240)
    err = open(dest.with_suffix(".log"), "w+b")
    p = subprocess.Popen([E.tool("ffmpeg"), "-v", "error", "-nostdin", "-y", "-skip_loop_filter", "all", "-i", str(path), "-filter_complex",
                          f"[0:{v['index']}]fps=fps={rate}:start_time=0,split=2[a][b];[a]scale={W}:{H}:flags=area,format=yuv444p[x];[b]fps={pace},scale={tw}:{th}:flags=fast_bilinear,setsar=1,format=yuvj420p[y]",
                          "-map", "[x]", "-f", "rawvideo", "pipe:1", "-map", "[y]", "-c:v", "mjpeg", "-q:v", "4", "-f", "image2pipe", str(small)],
                         stdout=subprocess.PIPE, stdin=subprocess.DEVNULL, stderr=err, **E.NO_WINDOW)
    size, got = W * H * 3, [0]

    def blocks():
        while raw := p.stdout.read(size * BLOCK):
            n = len(raw) // size
            got[0] += n
            on(min(99, got[0] / max(1, dur * fps) * 100))
            yield np.frombuffer(raw[:n * size], "u1").reshape(n, 3, H, W)
    try:
        R = read(np, blocks())
        p.wait()
        err.seek(0)
        if len(R) < 2:
            raise RuntimeError("ffmpeg: no frames " + err.read()[-400:].decode("utf-8", "replace"))
        cuts = judge(np, R)
        # black between two pictures belongs to neither
        black = np.nonzero(np.diff(np.concatenate([[0], (R[:, 2] < 0.075) & (R[:, 3] < 0.09), [0]]).astype(int)))[0].reshape(-1, 2)
        edges = [0, *[f for f, _, _ in cuts], len(R)]
        sheet = _sheet(small, dest, [(a + b) / 2 / fps * pace for a, b in zip(edges, edges[1:])], tw, th)
    finally:
        p.kill()
        p.wait()
        err.close()
        for x in (small, dest.with_suffix(".log")):
            x.unlink(missing_ok=True)
    return {"fps": rate, "frames": len(R), "cuts": [[f, round(s, 3), n] for f, s, n in cuts], "dark": [[int(a), int(b)] for a, b in black if b - a >= 3], "sheet": sheet, "rate": marks.nearest(fps)}


def _sheet(small, dest, at, w, h):
    """One picture for each piece, all on one sheet."""
    from . import engine as E
    raw = small.read_bytes()
    where, i = [], raw.find(b"\xff\xd8\xff")
    while i >= 0:
        where.append(i)
        i = raw.find(b"\xff\xd8\xff", i + 3)
    if not where:
        return None
    pick = [min(len(where) - 1, max(0, round(x))) for x in at]
    cols, rows = 10, -(-len(pick) // 10)
    while rows * h > 30000:  # a picture cannot be taller than that everywhere
        cols += 10
        rows = -(-len(pick) // cols)
    data = b"".join(raw[where[k]:where[k + 1] if k + 1 < len(where) else None] for k in pick)
    r = subprocess.run([E.tool("ffmpeg"), "-v", "error", "-y", "-f", "image2pipe", "-c:v", "mjpeg", "-i", "pipe:0", "-vf", f"tile={cols}x{rows}", "-frames:v", "1", "-q:v", "4", str(dest)], input=data, capture_output=True, timeout=120, **E.NO_WINDOW)
    return {"cols": cols, "rows": rows, "count": len(pick), "w": w, "h": h} if r.returncode == 0 else None


def check(want):
    """What the page sent: {cut: [[first, end]] in frames, fps, out: [clips, stills, board, list]}. auto instead of cut: they are still to be found."""
    from .engine import eval_rate
    if want.get("auto"):
        out = [k for k in ("clips", "stills", "board", "list") if k in want["out"]]
        if not out:
            raise ValueError("shots")
        return {"cut": None, "out": out, "fps": None}
    cut = [[int(a), int(b)] for a, b in want["cut"]][:3000]
    out = [k for k in ("clips", "stills", "board", "list") if k in want["out"]]
    fps = str(want["fps"])
    if not cut or not out or not re.fullmatch(r"\d+/\d+", fps) or not 0 < eval_rate(fps) < 1000 or any(a < 0 or b <= a for a, b in cut):
        raise ValueError("shots")
    return {"cut": sorted(cut), "out": out, "fps": fps}


def settle(src, want, tmp, fps):
    """The shots in frames of this very file. They may have been found in a lighter copy that shows fewer pictures a second."""
    from . import engine as E
    if want["cut"] and abs(E.eval_rate(want["fps"]) - fps) < 0.01:
        return want["cut"]
    got = find(src, Path(tmp) / "find.jpg", lambda p: None)
    edges = [0, *[f for f, s, _ in got["cuts"] if s >= 0.5], got["frames"]]
    if not want["cut"]:
        dark = [sum(max(0, min(b, y) - max(a, x)) for x, y in got["dark"]) / (b - a) for a, b in zip(edges, edges[1:])]
        return [[a, b] for a, b, d in zip(edges, edges[1:], dark) if d < 0.8] or [[0, got["frames"]]]
    times, every = fps / E.eval_rate(want["fps"]), [0, *[f for f, _, _ in got["cuts"]], got["frames"]]

    def near(f):
        x = f * times
        best = min(every, key=lambda e: abs(e - x))
        return best if abs(best - x) <= max(2, times * 1.5) else round(x)
    return [[a, b] for a, b in ([near(a), near(b)] for a, b in want["cut"]) if b > a]


def make(src, spec, folder, stem, tmp, cfg, item=None, whole=None, warnings=None):
    """Everything that was asked for from the chosen shots. whole: the file the cut list points at, when it is not src. Gives back the files."""
    from . import engine as E
    from . import local as LO
    warnings = [] if warnings is None else warnings
    want, item, tmp = check(spec["shots"]), dict(item or {}), Path(tmp)
    info, files = LO.probe_full(src), []
    v, a = E.stream(info, "video"), E.stream(info, "audio")
    if not v or LO.is_image(info, v):
        raise E.UserError("novideo", "ไฟล์นี้ไม่มีภาพ")
    E.emit(ev="stage", stage="shots")
    fps = E.eval_rate(LO.frame_rate(v) or "25/1")
    want["cut"] = settle(src, want, tmp, fps)
    cut, many = want["cut"], len(str(max(99, len(want["cut"]))))
    sub, name = Path(folder) / E.clean_name(f"{stem} ช็อต", 150), lambda i: E.clean_name(f"{stem} {i + 1:0{many}d}", 150)
    steps = len(cut) * (("clips" in want["out"]) * 10 + ("stills" in want["out"] or "board" in want["out"]) * 2) or 1
    part, lock, on = {}, threading.Lock(), E.pace()

    def tell(key, x):
        with lock:
            part[key] = x
            on(min(99, sum(part.values()) / steps * 100))
    spec = {k: x for k, x in spec.items() if k not in ("shots", "section")}
    if "clips" in want["out"]:
        if spec["format"] not in LO.FORMATS or LO.FORMATS[spec["format"]]["kind"] != "video":
            spec["format"] = "mp4"
        if LO.FORMATS[spec["format"]]["v"] == "copy" and not spec.get("vcodec"):
            spec["vcodec"] = "h264"  # whole frames have to be made anew to begin anywhere
        fmt, gpu = LO.FORMATS[spec["format"]], {"gpu": True, "auto": "auto"}.get(cfg.get("encoder"), False)
        if spec.get("lut"):
            shutil.copyfile(spec["lut"], tmp / "look.cube")

        def clip(i):
            f, b = cut[i]
            d = tmp / f"shot-{i}"
            d.mkdir(exist_ok=True)
            if spec.get("lut"):
                shutil.copyfile(spec["lut"], d / "look.cube")
            # half a frame early, so that rounding never lets in a frame of the shot before
            sec = [max(0, (f - 0.5) / fps), (b - 0.5) / fps]
            outs, ext, _ = LO.single(Path(src), info, {**item, "section": sec, "song": None}, dict(spec), fmt, d, gpu, lambda p, s="": tell(("c", i), p / 10), warnings, exact=b - f)
            tell(("c", i), 10)
            return outs[0][0], ext
        heavy = gpu or spec["format"] in ("prores", "proxy")
        with ThreadPoolExecutor(3 if heavy else max(1, min(4, (os.cpu_count() or 2) // 3))) as pool:
            for i, (p, ext) in enumerate(pool.map(clip, range(len(cut)))):
                p = E.place(p, sub, name(i), ext)
                files.append({"path": str(p), **E.describe(p)})
                shutil.rmtree(tmp / f"shot-{i}", ignore_errors=True)
    if "stills" in want["out"] or "board" in want["out"]:
        pics, light = tmp / "stills", LO.sdr(v)
        pics.mkdir(exist_ok=True)

        def pic(i):
            f, b = cut[i]
            p = pics / f"{i:05d}.jpg"
            for at in ((f + b - 1) / 2, f + 0.5, max(0, f - 1)):  # the end of a file may not hold what its length says
                E.run_ffmpeg(["-ss", f"{max(0, at / fps - 0.2 / fps):.4f}", "-i", src, "-map", f"0:{v['index']}", "-vf", ",".join(["scale=iw*sar:ih", "setsar=1", *light]), "-frames:v", "1", "-pix_fmt", "yuvj444p", "-q:v", "1", "-qmin", "1", "-update", "1", p], 1, lambda *x: None)
                if p.exists() and p.stat().st_size:
                    break
            tell(("p", i), 2)
            return p if p.exists() else None
        with ThreadPoolExecutor(max(2, min(6, (os.cpu_count() or 2) - 1))) as pool:
            got = [(i, p) for i, p in enumerate(pool.map(pic, range(len(cut)))) if p]
        if "board" in want["out"]:
            for n, p in enumerate(_board([p for _, p in got], LO.shown_size(v), tmp)):
                p = E.place(p, Path(folder), E.clean_name(f"{stem} moodboard" + (f" {n + 1}" if n or len(got) > PAGE else "")), "jpg")
                files.insert(n, {"path": str(p), **E.describe(p), "duration": 0, "spec": [f"{len(got)} ช็อต"]})
        if "stills" in want["out"]:
            for i, p in got:
                p = E.place(p, sub, name(i), "jpg")
                files.append({"path": str(p), "size": p.stat().st_size, "duration": 0, "spec": []})
        if not got:
            warnings.append("เก็บภาพนิ่งจากคลิปนี้ไม่ได้")
    if "list" in want["out"]:
        w, h = LO.shown_size(v)
        target, near = Path(whole or src), marks.nearest(fps)
        text = marks.xml(stem, near, clip={"path": str(target), "dur": float(info["format"].get("duration") or 0), "w": w, "h": h, "rate": int((a or {}).get("sample_rate") or 48000), "ch": int((a or {}).get("channels") or 0)},
                         cuts=[(f / fps, b / fps) for f, b in cut])
        p = tmp / "cuts.xml"
        p.write_text(text, "utf-8", newline="")
        p = E.place(p, Path(folder), E.clean_name(f"{stem} ช็อต Premiere + DaVinci"), "xml")
        files.insert(0, {"path": str(p), "size": p.stat().st_size, "duration": 0, "spec": [f"{len(cut)} ช็อต", f"{near} fps"], "marks": "cuts"})
    return files


PAGE, GAP = 60, 10  # shots on one board; pixels between them


def _board(pics, size, tmp):
    """All shots on a page to look at together."""
    from . import engine as E
    w, h = size
    for n in range(0, len(pics), PAGE):
        few = pics[n:n + PAGE]
        cols = max(2, min(len(few), round((len(few) * 1.5 * h / w) ** 0.5))) if len(few) > 1 else 1
        tw = min(w, max(320, min(960, 4800 // cols))) // 2 * 2
        th = round(tw * h / w / 2) * 2
        rows = -(-len(few) // cols)
        lines = tmp / f"board-{n}.txt"
        lines.write_text("ffconcat version 1.0\n" + "".join(f"file 'stills/{p.name}'\nduration 1\n" for p in few), "utf-8")
        out = tmp / f"board-{n}.jpg"
        E.run_ffmpeg(["-f", "concat", "-safe", "0", "-i", lines, "-vf", f"scale={tw}:{th}:flags=lanczos,setsar=1,tile={cols}x{rows}:padding={GAP}:margin={GAP * 2}:color=0x0c0c0e", "-frames:v", "1", "-pix_fmt", "yuvj444p", "-q:v", "1", "-qmin", "1", out], 1, lambda *x: None)
        yield out
