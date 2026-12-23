"""Correct misread words in private/fa.json, using context and the scan.

usage: spell_fa.py MODEL_DIR ALTERNATIVES_DIR words|real SHARD/SHARDS   -> private/spell/MODE-SHARD.json
"words" looks at unknown words, "real" at known words that do not fit (برد for بود).
choose_fa.py then decides which suggestions to accept.

The method follows github.com/NajmeHabibi/Context-aware-Persian-Spell-Checker-for-OCR-post-processing:
find words missing from the dictionary, mask them, and let ParsBERT weigh similar words in context.
Added here, since most unknown words in a novel are names and rare forms rather than errors:
candidates must be OCR look-alikes or lost spaces, names repeated in the book are protected, and a
change needs support from the context and from other readings of the scan, or very strong context.
"""
import collections, json, math, pathlib, re, sys
import torch
from transformers import BertForMaskedLM, BertTokenizer
from lexicon_fa import D, F, TOKEN, Z, known, norm

ROOT = pathlib.Path(__file__).resolve().parent.parent
LOOSE = set("ادذرزژوآأ")  # letters that never join the next one: only here can a space get lost
SAME = ["بپتثنیئ", "جچحخ", "دذ", "رزژو", "سشص", "صض", "طظ", "عغفقمه", "کگل", "اآأل", "وفق", "هةۀد", "یىن", "تکث"]
ALPHA = "ابپتثجچحخدذرزژسشصضطظعغفقکگلمنوهیآئ"
alike = lambda a, b: any(a in s and b in s for s in SAME)


def odd_words(blocks, tok, model, slips, C):
    """Known words where, reading the whole sentence, the model leans to a look-alike."""
    near, jobs, rows = {}, [], []
    for key, b in blocks:
        cur, where = [], []
        for m in re.finditer(r"[\w\u200c\u064b-\u0652]+|[^\w\s]", b["t"]):
            p = tok.convert_tokens_to_ids(tok.tokenize(m[0]))
            if len(cur) + len(p) > 100:
                rows.append((key, b["t"], cur, where)); cur, where = [], []
            if len(p) == 1 and len(m[0]) >= 3 and known(m[0]) and C[m[0]] < 1500:
                w = m[0]
                if w not in near:
                    near[w] = [(v, q[0]) for v in set(slips(w)) if len(q := tok.convert_tokens_to_ids(tok.tokenize(v))) == 1 and q != p and F.get(norm(v), 0) + 200 * C[v] > .5 * (F.get(norm(w), 0) + 200 * C[w])]
                if near[w]:
                    where.append((len(cur) + 1, m.start(), w, p[0]))
            cur += p
        if where:
            rows.append((key, b["t"], cur, where))
    rows.sort(key=lambda r: len(r[2]))
    with torch.inference_mode():
        for i in range(0, len(rows), 32):
            part = rows[i:i + 32]; n = max(len(r[2]) for r in part) + 2
            ids = torch.tensor([[tok.cls_token_id] + r[2] + [tok.sep_token_id] + [tok.pad_token_id] * (n - 2 - len(r[2])) for r in part])
            hid = model.bert(ids, attention_mask=(ids != tok.pad_token_id).long()).last_hidden_state
            for (key, t, _, where), h in zip(part, hid):
                if where:
                    lp = model.cls(h[[x[0] for x in where]]).log_softmax(-1)
                    for (_, at, w, q), l in zip(where, lp):
                        cs = {v: "alike" for v, x in near[w] if l[x] > l[q] - 7}
                        if cs:
                            jobs.append((key, t, at, w, cs, set()))
    return jobs


def main():
    book = json.loads((ROOT / "private/fa.json").read_text())["fa"]
    alts = {}
    for f in pathlib.Path(sys.argv[2]).glob("*.json"):
        alts[int(f.stem)] = " | ".join(t for v in json.loads(f.read_text()).values() for t in v)
    blocks = [(f"{c['part']}-{c['ch']}-{i}", b) for c in book for i, b in enumerate(c["blocks"])]
    C = collections.Counter(w for _, b in blocks for w in TOKEN.findall(b["t"]))
    freq = lambda w: F.get(norm(w), 0) + 200 * C[w]
    good = lambda w: known(w) or C[w] >= 12
    names = [w for w, n in C.items() if n >= 12 and not known(w)]

    def slips(w):
        return [v for i, ch in enumerate(w) for r in ALPHA if r != ch and alike(ch, r) and good(v := w[:i] + r + w[i + 1:]) and freq(v) > 1000]

    def candidates(w, after):
        out = {}
        if len(w) == 1:
            return {c: "alike" for c in "به در از ما هم که را با تا هر بر سر من او یک".split() if w in c}
        for e in "هد":  # a final ه or د read as a comma
            if after == "،" and good(w + e) and freq(w + e) > max(300, 0 if not good(w) else 20 * freq(w)):
                out[w + e] = "heh"
        if good(w):
            return out
        if w[0] == "و" and len(w) > 3 and good(w[1:]) and freq(w[1:]) > 400:
            out["و " + w[1:]] = "space"
        for a in ("را", "در", "از", "بر", "هر"):  # lost space and a misread letter
            if w.startswith(a) and len(w) - len(a) >= 4 and not good(w[len(a):]):
                out.update({a + " " + v: "space" for v in slips(w[len(a):])[:3]})
        for i in range(2, len(w) - 1):  # lost space
            a, b = w[:i], w[i:]
            if a[-1] in LOOSE and b[0] != Z and good(a) and good(b) and freq(a) > 3000 and (freq(b) > 400 or C[b] > 1) and (len(b) > 2 or b in ("به", "از", "در", "با", "و", "تا", "را", "که")):
                out[a + " " + b] = "space"
        if len(w) >= 3:
            for i, ch in enumerate(w):
                for r in ALPHA:
                    if r != ch and ch != Z:
                        v = w[:i] + r + w[i + 1:]
                        if good(v) and freq(v) > 100:
                            out[v] = "alike" if alike(ch, r) else "other"
                if len(w) > 4 and good(v := w[:i] + w[i + 1:]) and freq(v) > 300:
                    out.setdefault(v, "other")
            for i in range(len(w) + 1):
                for r in ALPHA + Z:
                    v = w[:i] + r + w[i:]
                    if good(v) and freq(v) > 300 and not v.startswith(Z) and not v.endswith(Z):
                        out.setdefault(v, "other")
            for n in names:  # two slips in a long name
                if len(w) >= 6 and len(n) == len(w) and C[n] >= 20 * C[w] and sum(a != b for a, b in zip(w, n)) == 2 and all(a == b or alike(a, b) for a, b in zip(w, n)):
                    out[n] = "alike"
        rank = {"heh": 30, "alike": 30, "space": 30, "other": 1}
        return dict(sorted(out.items(), key=lambda kv: -rank[kv[1]] * math.log(2 + freq(kv[0])))[:14])

    mode, (shard, shards) = sys.argv[3], map(int, sys.argv[4].split("/"))
    tok, model = BertTokenizer.from_pretrained(sys.argv[1]), BertForMaskedLM.from_pretrained(sys.argv[1]).eval()
    jobs = []
    if mode == "real":
        jobs = odd_words(blocks[shard::shards], tok, model, slips, C)
    for key, b in blocks if mode == "words" else []:
        alt = " ".join(alts.get(p, "") for p in (b["page"], b["page"] + 1, b["page"] + 2))
        seen = set(re.findall(r"[\w\u200c]+", alt)); alt = " " + " ".join(re.findall(r"[\w\u200c]+", alt)) + " "
        for m in TOKEN.finditer(b["t"]):
            w = m[0]
            lone = len(w) == 1 and w not in "وا" and b["t"][m.start() - 1:m.start()] in ("", " ") and b["t"][m.end():m.end() + 1] in ("", " ")
            if (lone or len(w) > 1 and (b["t"][m.end():m.end() + 1] == "،" or C[w] < 12 and not known(w))) and (cs := candidates(w, b["t"][m.end():m.end() + 1])):
                jobs.append((key, b["t"], m.start(), w, cs, {c for c in cs if f" {c} " in alt}))
    if mode == "words":
        jobs = jobs[shard::shards]
    print("doubtful words", len(jobs), flush=True)

    rows = []  # one masked sentence per number of word pieces
    for j, (key, t, at, w, cs, _) in enumerate(jobs):
        left, right = t[max(0, at - 120):at], t[at + len(w):at + len(w) + 120]
        L, R = tok.tokenize(left)[-26:], tok.tokenize(right)[:26]
        by = collections.defaultdict(list)
        for c in [w, *cs]:
            by[(len(p := tok.tokenize(c)), cs.get(c) == "heh")].append((c, tok.convert_tokens_to_ids(p)))
        for (n, heh), items in by.items():
            if 0 < n <= 5:
                rows.append((j, n, len(L) + 1, tok.convert_tokens_to_ids(["[CLS]"] + L + ["[MASK]"] * n + R[heh:] + ["[SEP]"]), items))
    rows.sort(key=lambda r: len(r[3]))
    score = collections.defaultdict(dict)
    with torch.inference_mode():
        for i in range(0, len(rows), 48):
            part = rows[i:i + 48]; n = max(len(r[3]) for r in part)
            ids = torch.tensor([r[3] + [tok.pad_token_id] * (n - len(r[3])) for r in part])
            hid = model.bert(ids, attention_mask=(ids != tok.pad_token_id).long()).last_hidden_state
            for r, h in zip(part, hid):
                lp = model.cls(h[r[2]:r[2] + r[1]]).log_softmax(-1)
                for c, p in r[4]:
                    score[r[0]][c] = float(sum(lp[k, q] for k, q in enumerate(p)))
    res = []
    for j, (key, t, at, w, cs, seen) in enumerate(jobs):
        s = score[j]; own = s.get(w, -30)
        def total(c):
            return s.get(c, -30) + (6 if c in seen else 0) + {"heh": 3, "alike": 2, "space": 3, "other": -2}[cs[c]] + .3 * math.log(1 + freq(c))
        order = sorted(cs, key=total, reverse=True); best = order[0]
        res.append(dict(key=key, at=at, w=w, best=best, kind=cs[best], scan=best in seen, gain=round(s.get(best, -30) - own, 1), p=round(s.get(best, -30), 1),
                        lead=round(total(best) - (total(order[1]) if len(order) > 1 else -40), 1), n=C[w], ctx=t[max(0, at - 45):at + len(w) + 35]))
    (ROOT / "private/spell").mkdir(exist_ok=True)
    (ROOT / f"private/spell/{mode}-{shard}.json").write_text(json.dumps(res, ensure_ascii=False))
    print("scored", len(res))


if __name__ == "__main__":
    main()
