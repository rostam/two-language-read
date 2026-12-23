"""Find the chapter ornaments in the scanned Persian edition.

usage: heads_fa.py PDF OUT_JSON   -> [[page, top, bottom], ...] in 300 dpi pixels
"""
import json, subprocess, sys
from concurrent.futures import ThreadPoolExecutor
import cv2
import numpy as np


def scan(p):
    png = subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "150", "-gray", "-png", sys.argv[1]], capture_output=True).stdout
    g = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
    st = cv2.connectedComponentsWithStats((g < 128).astype(np.uint8), connectivity=8)[2][1:]
    return [[p, int(y) * 2, int(y + h) * 2] for x, y, w, h, _ in st if 500 < w < 600 and 60 < h < 80 or 260 < w < 310 and 270 < h < 320]


with ThreadPoolExecutor(4) as x:
    heads = [h for hs in x.map(scan, range(9, 777)) for h in hs]
json.dump(heads, open(sys.argv[2], "w"))
print(len(heads), "heads")
