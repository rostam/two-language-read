"""Check in the scan whether each line really ends in a full stop.

usage: stops_fa.py PDF PAGES_DIR OUT_DIR FIRST LAST STEP
Writes OUT_DIR/NNN.json: {baseline: true|false} for lines read as ending in ".".
"""
import json, pathlib, subprocess, sys
import cv2
import numpy as np
from ocr_fa import rows_of

pdf, src, out = sys.argv[1], pathlib.Path(sys.argv[2]), pathlib.Path(sys.argv[3])
out.mkdir(parents=True, exist_ok=True)
for p in range(*map(int, (sys.argv[4], int(sys.argv[5]) + 1, sys.argv[6]))):
    f, o = src / f"{p:03}.json", out / f"{p:03}.json"
    if o.exists() or not f.exists():
        continue
    ends = {l["y"] for l in json.loads(f.read_text())["lines"] if l["t"].endswith(".") and not l["t"].endswith("..")}
    res = {}
    if ends:
        png = subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "300", "-gray", "-png", pdf], capture_output=True, check=True).stdout
        _, rows, _ = rows_of((cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE) < 128).astype(np.uint8))
        for y, cs in rows:
            if y in ends:
                left = min(cs, key=lambda c: c[1])
                res[y] = bool(left[3] <= 10 and left[4] <= 10 and 2 <= left[2] + left[4] - y <= 12)
    o.write_text(json.dumps(res))
