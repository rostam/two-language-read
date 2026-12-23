"""OCR the scanned Persian edition, line by line.

usage: ocr_fa.py PDF TESSDATA_DIR OUT_DIR FIRST LAST [STEP]
(needs: pip install tesserocr opencv-python-headless, pdftoppm, tessdata_best fas.traineddata)

Lines are found from connected components, because Tesseract's own layout analysis is
unreliable on this book. Writes OUT_DIR/NNN.json with ornaments (chapter heads) and
lines {x0,x1,y,h,t,c}: y is the baseline row, h the typical glyph height, c confidence.
Raised footnote markers are erased and lines are cut at commas, which this font shows
clearly but Tesseract confuses with other marks. Each piece is read at several scales
and the reading closest to all others wins.
Finished pages are skipped.
"""
import difflib, json, pathlib, subprocess, sys
import cv2
import numpy as np
from PIL import Image
from tesserocr import PyTessBaseAPI, PSM

cv2.setNumThreads(1)


def rows_of(bw):
    n, lab, st, _ = cv2.connectedComponentsWithStats(bw, connectivity=8)
    comps = [(i, *map(int, st[i])) for i in range(1, n) if st[i][4] >= 12]
    orn = [c for c in comps if c[4] > 105 and c[3] > 350 or c[4] > 300]
    out = [dict(x0=x, y0=y, x1=x + w, y1=y + h) for _, x, y, w, h, _ in orn]
    keep = [c for c in comps if c not in orn and not any(
        o["x0"] - 5 <= c[1] and c[1] + c[3] <= o["x1"] + 5 and o["y0"] - 5 <= c[2] and c[2] + c[4] <= o["y1"] + 5 for o in out)]
    keep = [c for c in keep if not (c[3] > 300 and c[4] < 12)]  # footnote rules
    ink = np.isin(lab, [c[0] for c in keep])
    prof = np.convolve(ink.sum(1).astype(float), np.hanning(27) / np.hanning(27).sum(), "same")
    # baselines: local maxima, at least 45 px apart
    peaks = []
    for y in np.argsort(-prof):
        if prof[y] < 6:
            break
        if all(abs(y - q) >= 45 for q in peaks):
            lo, hi = max(0, y - 22), y + 23
            if prof[y] >= prof[lo:hi].max():
                peaks.append(int(y))
    peaks.sort()
    if not peaks:
        return out, [], lab
    rows = [[] for _ in peaks]
    P = np.array(peaks)
    for c in keep:
        y0, y1 = c[2], c[2] + c[4]
        hit = [k for k, p in enumerate(peaks) if y0 <= p < y1]
        # touching the baseline, else nearest (dots above and below)
        k = min(hit, key=lambda k: abs(peaks[k] - (y0 + y1) / 2)) if hit else int(np.argmin(np.abs(P - 8 - (y0 + y1) / 2)))
        rows[k].append(c)
    return out, [(p, r) for p, r in zip(peaks, rows) if r], lab


PASSES = [(.4, 1.0), (.75, 1.0), (1, 1.0), (.5, 0), (.6, 0)]  # scale, blur


def read(api, lab, cs):
    if not cs:
        return "", 0
    x0, y0 = min(c[1] for c in cs), min(c[2] for c in cs)
    x1, y1 = max(c[1] + c[3] for c in cs), max(c[2] + c[4] for c in cs)
    ink = np.full(lab.max() + 1, 255, np.uint8) if len(cs) > 8 else None
    box = lab[y0:y1, x0:x1]
    if ink is None:
        crop = np.where(np.isin(box, [c[0] for c in cs]), 0, 255).astype(np.uint8)
    else:
        ink[[c[0] for c in cs]] = 0
        crop = ink[box]
    got = []
    for s, blur in PASSES:
        im = cv2.GaussianBlur(cv2.copyMakeBorder(crop, 4, 4, 4, 4, cv2.BORDER_CONSTANT, value=255), (0, 0), blur) if blur else crop
        im = cv2.copyMakeBorder(cv2.resize(im, None, fx=s, fy=s, interpolation=cv2.INTER_AREA), 8, 8, 8, 8, cv2.BORDER_CONSTANT, value=255)
        api.SetImage(Image.fromarray(im)); api.SetSourceResolution(int(300 * s))
        got.append((" ".join(api.GetUTF8Text().split()), api.MeanTextConf()))
        if sum(g[0] == got[-1][0] for g in got) == 3:
            return got[-1]  # a majority: the remaining passes cannot change the result
    sim = lambda a, b: difflib.SequenceMatcher(None, a, b, autojunk=False).ratio()
    return max(got, key=lambda g: (sum(sim(g[0], o[0]) for o in got), g[1]))


def pieces(y, cs):
    """The line cut at its commas, right to left, without raised footnote markers."""
    alone = lambda c: not any(d is not c and d[1] < c[1] + c[3] - 2 and c[1] + 2 < d[1] + d[3] for d in cs)
    marker = lambda c: 4 <= c[3] <= 40 and 16 <= c[4] <= 30 and c[2] + c[4] - y <= -12 and alone(c)
    cs = [c for c in cs if not marker(c)]
    commas = [c for c in cs if 8 <= c[3] <= 14 and 17 <= c[4] <= 24 and c[5] <= 115 and 3 <= c[2] + c[4] - y <= 10 and alone(c)]
    out, right = [], 10 ** 6
    for cut in sorted(commas, key=lambda c: -c[1]) + [None]:
        left = cut[1] if cut else -1
        out.append([k for k in cs if k not in commas and left < k[1] + k[3] / 2 < right]); right = left
    return out


def line_text(api, lab, y, cs):
    got = [read(api, lab, p) for p in pieces(y, cs)]
    return "، ".join(t for t, _ in got).strip(), int(min(c for _, c in got))


def main():
    pdf, tess, out, a, b = sys.argv[1], sys.argv[2], pathlib.Path(sys.argv[3]), int(sys.argv[4]), int(sys.argv[5])
    step = int(sys.argv[6]) if len(sys.argv) > 6 else 1
    out.mkdir(parents=True, exist_ok=True)
    with PyTessBaseAPI(path=tess, lang="fas", psm=PSM.RAW_LINE) as api:
        for p in range(a, b + 1, step):
            f = out / f"{p:03}.json"
            if f.exists():
                continue
            png = subprocess.run(["pdftoppm", "-f", str(p), "-l", str(p), "-r", "300", "-gray", "-png", pdf],
                                 capture_output=True, check=True).stdout
            g = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_GRAYSCALE)
            orn, rows, lab = rows_of((g < 128).astype(np.uint8))
            lines = []
            for y, cs in rows:
                big = sorted(c[4] for c in cs)[-max(1, len(cs) // 4):]
                t, c = line_text(api, lab, y, cs)
                lines.append(dict(x0=min(c[1] for c in cs), x1=max(c[1] + c[3] for c in cs), y=y, h=int(np.median(big)), t=t, c=c))
            tmp = f.with_suffix(".tmp")
            tmp.write_text(json.dumps({"p": p, "orn": orn, "lines": lines}, ensure_ascii=False))
            tmp.rename(f)


if __name__ == "__main__":
    main()
