"""Halve the built-in Persian voice to 16-bit weights and put it in docs/voice.

usage: voice_fa.py TINY_AVA_DIR   (a clone of github.com/mallahyari/tiny-ava; needs: pip install onnx)
"""
import json, pathlib, sys
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper


def half(src, dst):
    m = onnx.load(src); casts = []
    for t in list(m.graph.initializer):
        a = numpy_helper.to_array(t)
        if t.data_type == TensorProto.FLOAT and a.size > 256:
            name = t.name; m.graph.initializer.remove(t)
            m.graph.initializer.append(numpy_helper.from_array(a.astype(np.float16), name + "_h"))
            casts.append(helper.make_node("Cast", [name + "_h"], [name], to=TensorProto.FLOAT))
    for n in reversed(casts):
        m.graph.node.insert(0, n)
    onnx.save(m, dst)


src, dst = pathlib.Path(sys.argv[1]) / "models/v2", pathlib.Path(__file__).resolve().parent.parent / "docs/voice"
half(str(src / "tiny-ava-v2.onnx"), str(dst / "tiny-ava-v2.onnx"))
c = json.loads((src / "tiny-ava-v2.json").read_text())
(dst / "tiny-ava-v2.json").write_text(json.dumps({k: c[k] for k in ("sample_rate", "voices", "symbols")}, ensure_ascii=False))
