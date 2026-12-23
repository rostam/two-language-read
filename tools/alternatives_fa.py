"""Read lines with unknown words again at many sizes and keep every reading.

usage: alternatives_fa.py PDF TESSDATA PAGES_DIR OUT_DIR FIRST LAST STEP
"""
import json, pathlib, subprocess, sys
import cv2
import numpy as np
from tesserocr import PyTessBaseAPI, PSM
import ocr_fa as O
from lexicon_fa import TOKEN, known

pdf, tess, src, out = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), pathlib.Path(sys.argv[4])
out.mkdir(parents=True, exist_ok=True)
SCALES = [(.35, 0), (.45, 1), (.5, 0), (.65, 1.3), (.9, 1.5), (1.2, 1)]
odd = lambda t: any(not known(w) for w in TOKEN.findall(t))
with PyTessBaseAPI(path=tess, lang="fas", psm=PSM.RAW_LINE) as api:
    for p in range(*map(int, (sys.argv[5], int(sys.argv[6]) + 1, sys.argv[7]))):
        f, o = src / f"{p:03}.json", out / f"{p:03}.json"
        if o.exists() or not f.exists():
            continue
        want = {l["y"]: l["t"] for l in json.loads(f.read_text())["lines"] if odd(l["t"])}
        res = {}
        if want:
            png = subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "300", "-gray", "-png", pdf], capture_output=True, check=True).stdout
            _, rows, lab = O.rows_of((cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE) < 128).astype(np.uint8))
            for y, cs in rows:
                if y in want:
                    ps, texts = O.pieces(y, cs), want[y].split("، ")
                    pick = [p for p, t in zip(ps, texts) if odd(t)] if len(ps) == len(texts) else ps
                    res[y] = []
                    for O.PASSES in [[pair] for pair in SCALES]:
                        res[y] += [O.read(api, lab, p)[0] for p in pick]
        o.write_text(json.dumps({k: sorted(set(v)) for k, v in res.items()}, ensure_ascii=False))
