"""Compares the graph for graphics cards, run by DirectML on Windows' software card, with the processor's answer.  python tests/dml_stand_in.py make | probe NODES | steps | compare"""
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
        urllib.request.urlretrieve(P.WEIGHTS[0], D / "weights.ckpt")
    subprocess.check_call([sys.executable, str(ROOT / "build/separator/make.py"), str(D / "weights.ckpt"), str(D), str(FRAMES)])
    P.spectrum(P.trial())[1][:FRAMES].astype("<f4").tofile(D / "in.f32")
    lib = P.fetch("win", lambda p: None)
    for f in lib.rglob("DirectML.dll"):
        (D / "DirectML.dll").write_bytes(f.read_bytes())
elif sys.argv[1] == "probe":  # the first steps of the graph, each one's answer an output
    import onnx
    m = onnx.load(D / "gpu.onnx", load_external_data=False)
    del m.graph.node[int(sys.argv[2]):], m.graph.output[:]
    fixed, used = {i.name for i in m.graph.initializer}, {x for n in m.graph.node for x in n.input}
    for n in m.graph.node:
        if all(x in fixed for x in n.input):
            fixed.update(n.output)
        else:
            m.graph.output.extend(onnx.helper.make_empty_tensor_value_info(x) for x in n.output)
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
    for k, a in enumerate(s.run(None, {"sound": np.fromfile(D / "in.f32", "<f4").reshape(FRAMES, -1)})):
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
    x = np.fromfile(D / "in.f32", "<f4").reshape(FRAMES, -1)
    s = ort.InferenceSession(str(D / "cpu.onnx"), providers=["CPUExecutionProvider"])
    a, b = s.run(None, {"sound": x})[0], np.fromfile(D / "out.0", "<f4").reshape(FRAMES, -1)
    like = np.corrcoef(a.ravel(), b.ravel())[0, 1]
    print("like", like, "off by", np.abs(a - b).max(), "of", np.abs(a).max())
    sys.exit(not like > 0.999)
