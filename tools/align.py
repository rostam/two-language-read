"""Align paragraphs of both editions, chapter by chapter.

usage: align.py BLOCKS_JSON OUT_JSON   (needs: pip install fastembed numpy)

Sentences are embedded with a multilingual model; a monotone dynamic programme
then picks the best sequence of beads (1:1, 1:n, n:1, 2:2, 1:0, 0:1). Text order
is never changed and no paragraph is dropped.
"""
import json, re, sys
import numpy as np

MODEL = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
TAU = 0.30     # similarity below which leaving paragraphs unpaired is better
MERGE = 0.10   # cost per extra paragraph in a bead
BEADS = [(1, 0), (0, 1), (2, 2), (2, 3), (3, 2)] + [(1, n) for n in range(1, 7)] + [(n, 1) for n in range(2, 7)]
SPLIT = re.compile(r"(?<=[.!?…:;])[»«“”’\"›‹)]*\s+")


def sentences(t):
    out = []
    for s in (s.strip() for s in SPLIT.split(t)):
        if out and (len(s) < 25 or len(out[-1]) < 25):
            out[-1] += " " + s
        elif s:
            out.append(s)
    return out or [t]


def align(E, D, le, ld):
    """E, D: summed (length weighted) paragraph vectors; le, ld: lengths."""
    n, m = len(le), len(ld)
    ce, cd = np.vstack([0 * E[:1], E.cumsum(0)]), np.vstack([0 * D[:1], D.cumsum(0)])
    sle, sld = np.r_[0, np.cumsum(le)], np.r_[0, np.cumsum(ld)]
    ratio = sld[-1] / sle[-1]
    best = np.full((n + 1, m + 1), -1e9); best[0, 0] = 0
    back = {}
    for i in range(n + 1):
        for j in range(m + 1):
            for a, b in BEADS:
                if a > i or b > j or best[i - a, j - b] < -1e8:
                    continue
                sim = None
                if a and b:
                    u, v = ce[i] - ce[i - a], cd[j] - cd[j - b]
                    sim = float(u @ v / (np.linalg.norm(u) * np.linalg.norm(v) + 1e-9))
                    x, y = (sle[i] - sle[i - a]) * ratio, sld[j] - sld[j - b]
                    mis = abs(np.log((x + 25) / (y + 25)))
                    # square-root weight: long paragraphs matter more, but not linearly
                    s = (sim - TAU - 0.15 * mis) * np.sqrt((x + y) / 200) * 1.0 - MERGE * (a + b - 2)
                else:
                    s = -0.05
                s += best[i - a, j - b]
                if s > best[i, j]:
                    best[i, j], back[i, j] = s, (a, b, sim)
    rows, i, j = [], n, m
    while i or j:
        a, b, sim = back[i, j]
        rows.append([list(range(i - a, i)), list(range(j - b, j)), sim and round(sim, 3)])
        i, j = i - a, j - b
    return rows[::-1]


def main():
    from fastembed import TextEmbedding
    data = json.load(open(sys.argv[1]))
    sents, owner = [], []
    for l in ("en", "de"):
        for c, ch in enumerate(data[l]):
            for p, b in enumerate(ch["blocks"]):
                for s in sentences(b["t"]):
                    sents.append(s); owner.append((l, c, p))
    order = sorted(range(len(sents)), key=lambda k: len(sents[k]))  # less padding
    vec = np.zeros((len(sents), 384), np.float32)
    for k, v in zip(order, TextEmbedding(MODEL).embed([sents[k] for k in order], batch_size=64)):
        vec[k] = v / np.linalg.norm(v)
    print("sentences", len(sents))
    P = {l: [np.zeros((len(c["blocks"]), 384)) for c in data[l]] for l in ("en", "de")}
    for k, (l, c, p) in enumerate(owner):
        P[l][c][p] += vec[k] * len(sents[k])
    out = []
    for c in range(len(data["en"])):
        L = [np.array([len(b["t"]) for b in data[l][c]["blocks"]], float) for l in ("en", "de")]
        out.append(align(P["en"][c], P["de"][c], *L))
    json.dump(out, open(sys.argv[2], "w"))


if __name__ == "__main__":
    main()
