"""Compares the graph for graphics cards, run by DirectML on Windows' software card, with the processor's answer.  python tests/dml_stand_in.py make | probe NODES | steps | compare | fission small|large [PART] | fission small few"""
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
    fewer = sys.argv[3:] == ["few"]
    net, parts = sys.argv[2], sys.argv[3 + fewer:] or (["voice"] if sys.argv[2] == "large" else list(P.PACKS))
    for f in ["large-e.bin"] if parts == ["heard"] else P.files(net, parts):
        P.fetch(f, lambda p: None)
    lib = P.fetch("win", lambda p: None)
    for f in lib.rglob("DirectML.dll"):
        (D / "DirectML.dll").write_bytes(f.read_bytes())

    card, cpu = {}, {}

    def on_card(graph):
        def run(d):
            for k, x in d.items():
                np.ascontiguousarray(x).astype("<f4").tofile(D / f"in.{k}")
            t = time.time()
            subprocess.check_call([str(D.absolute() / "run.exe"), str(graph), str(D / "in"), str(D / "out")])
            print(graph.name, f"{time.time() - t:.0f} s", flush=True)
            card[graph.name] = np.fromfile(D / "out.0", "<f4")
            return card[graph.name]
        return run

    def on_cpu(graph):  # the very same steps
        def run(d):
            import onnxruntime as ort
            o = ort.SessionOptions()
            o.enable_mem_reuse, o.log_severity_level = False, 3
            cpu[graph.name] = ort.InferenceSession(str(graph), o, providers=["CPUExecutionProvider"]).run(None, d)[0]
            return cpu[graph.name]
        return run
    db = lambda a, b: round(float(10 * np.log10((a.astype("f8") ** 2).sum() / ((a.astype("f8") - b) ** 2).sum())), 1)

    def side_by_side():
        for name, a in cpu.items():
            b = card[name].reshape(a.shape)
            print(name, "dB", db(a, b), "most", float(np.abs(a - b).max()), "of", float(np.abs(a).max()), "each", [db(u, v) for u, v in zip(a, b)])
    x = F.trial()
    if parts == ["heard"]:  # the encoder alone
        F.Net(P.HERE, True, "card", on_card).net("e", "large-e.bin")({"mel": F.mel(x)})
        sys.path.insert(0, str(lib))
        F.Net(P.HERE, True, "card", on_cpu).net("e", "large-e.bin")({"mel": F.mel(x)})
        sys.exit(side_by_side())
    y = F.Net(P.HERE, net == "large", "card", on_card).sing(x, parts)
    if fewer:  # the graphs of fewer steps, held against the plain ones as each computer does it once
        plain, y = y, F.Net(P.HERE, net == "large", "card", on_card, few=True).sing(x, parts)
        print("fewer steps, dB above the difference:", db(plain, y), "asked for:", P.SAME, flush=True)
    all_ = json.loads((P.NET / "trial-fission.json").read_text())[net]
    got, known = np.concatenate([P.loud(a) for a in y]), np.array(sum((all_[p] for p in parts), []))
    like, off = np.corrcoef(got, known)[0, 1], np.abs(got - known).max() / known.max()
    print("like", like, "off by", off, "or, of the whole song's loudest,", np.abs(got - known).max() / P.loud(x).max(), flush=True)
    if net == "large":
        k = np.argsort(-np.abs(got - known))[:12]
        print("worst (twentieth of 801 frames, band of 64, here, known, in the song):", [(int(i) // 16, int(i) % 16, round(float(got[i]), 4), round(float(known[i]), 4), round(float(P.loud(x)[i]), 4)) for i in k], flush=True)
        sys.path.insert(0, str(lib))
        z = F.Net(P.HERE, True, "card", on_cpu).sing(x, parts)
        print("card against processor, dB: the part", db(z, y), "the song over the difference", round(float(10 * np.log10((x.astype("f8") ** 2).sum() / ((z.astype("f8") - y) ** 2).sum())), 1))
        side_by_side()
    sys.exit(not (like > 0.999 and off < 0.02))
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
