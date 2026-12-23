"""Prepare the built-in Persian voice.

usage: voice_fa.py PIPER_ONNX PIPER_JSON   (needs: pip install piper-tts onnx)
Writes private/phonemes.json (pronunciation of every word in private/fa.json) and
docs/voice/fa.onnx + fa.json (the voice, with weights halved to 16 bits).
"""
import collections, json, pathlib, sys, unicodedata
import numpy as np
import onnx
from onnx import TensorProto, helper, numpy_helper
from piper import PiperVoice

ROOT = pathlib.Path(__file__).resolve().parent.parent
Z = "\u200c"
# Foreign names the speech rules cannot know
NAMES = {
    "بودنبروک": "bˈudenbruːk", "گرونلیش": "ɡrˈuːnliʃ", f"پرمانه{Z}در": "permanˈeder", "توماس": "tomˈɑs", "توم": "tˈom",
    "تونی": "tˈoni", "آنتونی": "ɑntˈoni", "کریستیان": "kristiˈɑn", "هانو": "hˈɑno", "گردا": "ɡˈerdɑ", "یوهان": "johˈɑn",
    "کلارا": "klˈɑrɑ", "کلوتیلده": "klotˈilde", "کروگر": "krˈoɡer", "کنسول": "konsˈul", "کنسولین": "konsulˈin",
    "ایدا": "ˈidɑ", "یونگمن": "jˈunɡman", "اریکا": "ˈerikɑ", "مورتن": "mˈorten", "لوبک": "lˈubek", "مونیخ": "munˈix",
    "گوتهولد": "ɡˈothold", "لبرشت": "lˈebreʃt", "یوستوس": "jˈustus", "سناتور": "senɑtˈor", "هامبورگ": "hɑmbˈurɡ",
}


def core(w):
    ok = [unicodedata.category(c)[0] in "LMN" for c in w]
    return w[ok.index(True):len(ok) - ok[::-1].index(True)] if any(ok) else ""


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


def main():
    v = PiperVoice.load(sys.argv[1], sys.argv[2])
    votes = collections.defaultdict(collections.Counter)
    say = lambda t: "".join("".join(s) + " " for s in v.phonemize(t)).split()
    paras = [b["h"].replace("<br>", "\n").replace("&amp;", "&") for c in json.loads((ROOT / "private/fa.json").read_text())["fa"] for b in c["blocks"]]
    for t in paras:  # pronounced in context, so small words stay unstressed
        words = [w for w in map(core, t.split()) if w]
        got = say(" ".join(words))
        if len(got) == len(words):
            for w, g in zip(words, got):
                votes[w][g] += 1
        else:
            for w in words:
                votes[w]
    out = {w: c.most_common(1)[0][0] if c else " ".join(say(w)) for w, c in votes.items()}
    for w in out:
        base, _, tail = w.partition(Z + "ها")
        if base in NAMES and (w == base or Z + "ها" in w):
            out[w] = NAMES[base] + ("hˈɑ" + (" ".join(say(tail)) if tail.strip(Z) else "") if w != base else "")
    (ROOT / "private/phonemes.json").write_text(json.dumps(out, ensure_ascii=False))
    dst = ROOT / "docs/voice"; dst.mkdir(exist_ok=True)
    half(sys.argv[1], str(dst / "fa.onnx"))
    c = json.load(open(sys.argv[2]))
    (dst / "fa.json").write_text(json.dumps({"rate": c["audio"]["sample_rate"], "ids": c["phoneme_id_map"], "noise": c["inference"]["noise_scale"],
                                            "length": c["inference"]["length_scale"], "noiseW": c["inference"]["noise_w"]}, ensure_ascii=False))
    miss = {ch for p in out.values() for ch in p if ch != " " and ch not in c["phoneme_id_map"]}
    print(len(out), "words; in context", sum(bool(c) for c in votes.values()), "unknown symbols", miss)


main()
