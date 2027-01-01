"""Compares the graph for graphics cards, run by DirectML on Windows' software card, with the processor's answer.  python tests/dml_stand_in.py make | probe NODES | steps | compare | fission small|large"""
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "app"))
from loader import separate as P  # noqa: E402

FRAMES, D = 151, Path("standin")
if sys.argv[1] == "make":
    D.mkdir(exist_ok=True)
    if not (D / "weights.ckpt").exists():
        urllib.request.urlretrieve(P.ZF, D / "weights.ckpt")
    subprocess.check_call([sys.executable, str(ROOT / "build/separator/make.py"), str(D / "weights.ckpt"), str(D), str(FRAMES), *sys.argv[2:3]])
    P.spectrum(P.trial())[1][:FRAMES].astype("<f4").tofile(D / "in.sound")
    lib = P.fetch("win", lambda p: None)
    for f in lib.rglob("DirectML.dll"):
        (D / "DirectML.dll").write_bytes(f.read_bytes())
elif sys.argv[1] == "fission":  # Meta's networks, whole: the program's own steps, with every graph run by DirectML
    import json
    import time
    from loader import fission as F
    net, parts = sys.argv[2], ["voice"] if sys.argv[2] == "large" else list(P.PACKS)
    for f in P.files(net, parts):
        P.fetch(f, lambda p: None)
    lib = P.fetch("win", lambda p: None)
    for f in lib.rglob("DirectML.dll"):
        (D / "DirectML.dll").write_bytes(f.read_bytes())

    def on_card(graph):
        def run(d):
            for k, x in d.items():
                np.ascontiguousarray(x).astype("<f4").tofile(D / f"in.{k}")
            t = time.time()
            subprocess.check_call([str(D.absolute() / "run.exe"), str(graph), str(D / "in"), str(D / "out")])
            print(graph.name, f"{time.time() - t:.0f} s", flush=True)
            return np.fromfile(D / "out.0", "<f4")
        return run
    y = F.Net(P.HERE, net == "large", "card", on_card).sing(P.trial()[:, :F.N], parts)
    known = json.loads((P.NET / "trial-fission.json").read_text())[net]
    got, known = np.concatenate([P.loud(x) for x in y]), np.array(sum((known[p] for p in parts), []))
    like, off = np.corrcoef(got, known)[0, 1], np.abs(got - known).max() / known.max()
    print("like", like, "off by", off)
    sys.exit(not (like > 0.999 and off < 0.02))
elif sys.argv[1] == "memory":  # how much the first steps of a graph need:  memory small-s.onnx 400 800 ...
    import json
    import os
    import onnx
    from loader import fission as F
    for f in P.files(sys.argv[2].split("-")[0], ["voice"]):
        P.fetch(f, lambda p: None)
    lib = P.fetch("win", lambda p: None)
    for f in lib.rglob("DirectML.dll"):
        (D / "DirectML.dll").write_bytes(f.read_bytes())
    F.Net(P.HERE, sys.argv[2].startswith("large"), "card", lambda g: lambda d: np.zeros(1)).net(sys.argv[2][6], P.files(sys.argv[2].split("-")[0], ["voice"])[-1])
    for n in map(int, sys.argv[3:]):
        m = onnx.load(P.HERE / sys.argv[2], load_external_data=False)
        print("first", n, "of", len(m.graph.node), m.graph.node[min(n, len(m.graph.node)) - 1].op_type, flush=True)
        del m.graph.node[n:]
        if n < 1e5:
            del m.graph.output[:]
            m.graph.output.append(onnx.helper.make_empty_tensor_value_info(m.graph.node[-1].output[0]))
        used = {x for k in m.graph.node for x in k.input}
        for i in [i for i in m.graph.initializer if i.name not in used]:
            m.graph.initializer.remove(i)
        for i in [i for i in m.graph.input if i.name not in used]:
            m.graph.input.remove(i)
        for i in m.graph.input:
            np.random.default_rng(0).normal(size=[x.dim_value for x in i.type.tensor_type.shape.dim]).astype("<f4").tofile(D / f"in.{i.name}")
        onnx.save(m, P.HERE / "part.onnx")
        for old in D.glob("steps*"):
            old.unlink()
        try:
            subprocess.call([str(D.absolute() / "run.exe"), str(P.HERE / "part.onnx"), str(D / "in"), str(D / "out")], timeout=420, env={**os.environ, "WATCH": "1"})
        except subprocess.TimeoutExpired:
            print("too slow")
        mem = [tuple(map(int, x.split())) for x in (D / "memory.txt").read_text().splitlines() if x.count(" ") == 1]
        steps = [(e["ts"], e["ts"] + e["dur"], e["name"], e["args"].get("op_name"), e["args"].get("output_type_shape")) for f in D.glob("steps*") for e in json.loads(f.read_text()) if e.get("cat") == "Node" and e["name"].endswith("_kernel_time")]
        print(len(steps), "steps seen,", len(mem), "looks")
        kinds, low = {}, mem[0][1] if mem else 0
        for (t0, a), (t1, b) in zip(mem, mem[1:]):
            if b > a + 15:
                there = [s for s in steps if s[1] >= t0 and s[0] <= t1]
                for s in there:
                    kinds[s[3]] = kinds.get(s[3], 0) + (b - a) / len(there)
                print(f"{t0 / 1e6:.2f} s {a} -> {b} MB", *(f"{s[2][:-12]} {json.dumps(s[4])}" for s in there[:3]), len(there))
        print({k: round(v) for k, v in sorted(kinds.items(), key=lambda x: -x[1])}, flush=True)
elif sys.argv[1] == "probe":  # the graph with more of its steps as answers: the first NODES, or where the blocks end
    import onnx
    m = onnx.load(D / sys.argv[3], load_external_data=False)
    n = int(sys.argv[2])
    if n:
        del m.graph.node[n:]
    del m.graph.output[:]
    fixed, used = {i.name for i in m.graph.initializer}, {x for n in m.graph.node for x in n.input}
    last = max(i for i, x in enumerate(m.graph.node) if x.op_type == "Split" and len(x.output) == 62)
    for i, x in enumerate(m.graph.node):
        if all(y in fixed for y in x.input):
            fixed.update(x.output)
        elif n or i >= last or (x.op_type == "Add" and not set(x.input) & fixed):
            m.graph.output.extend(onnx.helper.make_empty_tensor_value_info(y) for y in x.output)
    for i in [i for i in m.graph.initializer if i.name not in used]:
        m.graph.initializer.remove(i)
    onnx.save(m, D / "probe.onnx")
    print(len(m.graph.output), "answers")
elif sys.argv[1] == "steps":  # where the two part
    sys.path.insert(0, str(P.HERE / "win-1"))
    import onnx
    import onnxruntime as ort
    m = onnx.load(D / "probe.onnx", load_external_data=False)
    made = {x: n for n in m.graph.node for x in n.output}
    s = ort.InferenceSession(str(D / "probe.onnx"), providers=["CPUExecutionProvider"])
    said = 0
    for k, a in enumerate(s.run(None, {"sound": np.fromfile(D / "in.sound", "<f4").reshape(FRAMES, -1)})):
        name = s.get_outputs()[k].name
        a, b = a.astype("f8"), np.fromfile(D / f"probe.{k}", a.dtype).reshape(a.shape).astype("f8")
        off = np.abs(a - b).max() / max(np.abs(a).max(), 1e-9)
        if not off < 0.02 and said < 40:
            said += 1
            print(k, name, made[name].op_type, list(made[name].input), a.shape, "off by", off, "largest", np.abs(a).max(), np.abs(b).max(), "nan", np.isnan(b).sum())
    print("looked at", k + 1)
else:
    sys.path.insert(0, str(P.HERE / "win-1"))
    import onnxruntime as ort
    x = np.fromfile(D / "in.sound", "<f4").reshape(FRAMES, -1)
    s = ort.InferenceSession(str(D / (sys.argv + ["cpu.onnx"])[2]), providers=["CPUExecutionProvider"])
    a, b = s.run(None, {"sound": x})[0], np.fromfile(D / "out.0", "<f4").reshape(FRAMES, -1)
    like = np.corrcoef(a.ravel(), b.ravel())[0, 1]
    wrong = np.abs(a - b).max(0) > 0.05 * np.abs(a).max()
    print("wrong columns", wrong.sum(), "of", wrong.size, np.flatnonzero(np.diff(wrong.astype(int), prepend=0, append=0))[:24].tolist())
    print("like", like, "off by", np.abs(a - b).max(), "of", np.abs(a).max())
    sys.exit(not like > 0.999)
