"""Work out how every word of private/fa.json is spoken, sentence by sentence.

usage: pronounce_fa.py MODELS_DIR small|large|merge     (needs: pip install ctranslate2 transformers torch)
MODELS_DIR holds: persian-g2p-tiny, persian-g2p-0.6b and persian-ezafe-albert, and the first two
converted with ct2-transformers-converter --quantization int8 as ct-tiny and ct-big.

Persian does not write short vowels or the ezafe, so the sentence decides. Two small models read
the whole book (persian-g2p-tiny, persian-ezafe-albert); where they disagree about an ezafe the
large one (persian-g2p-0.6b) has the casting vote. Result: private/spoken-fa.json,
{"part-chapter-paragraph": ["ketAb-e", "man", ...]}, one entry per whitespace-separated token.
Notation: A = ا, a e o = short vowels, S = ش, C = چ, j = ج, Z = ژ, x = خ, q = ق/غ, ? = ع, -e/-ye = ezafe.
"""
import collections, json, pathlib, re, sys
from lexicon_fa import D, F, norm

ROOT = pathlib.Path(__file__).resolve().parent.parent
OUT = ROOT / "private/spoken"
Z = "\u200c"
NEVER = set("از به با که و تا را هر یا اما ولی اگر چون نه هم این آن من تو او ما شما چه است بود شد".split())
ONES = " یک دو سه چهار پنج شش هفت هشت نه ده یازده دوازده سیزده چهارده پانزده شانزده هفده هجده نوزده".split(" ")
TENS = "  بیست سی چهل پنجاه شصت هفتاد هشتاد نود".split(" ")
HUND = " صد دویست سیصد چهارصد پانصد ششصد هفتصد هشتصد نهصد".split(" ")
NAMES = json.loads((ROOT / "private/names-fa.json").read_text()) if (ROOT / "private/names-fa.json").exists() else {}


def number(n):
    if n == 0:
        return "صفر"
    out = []
    for size, name in ((10 ** 6, "میلیون"), (1000, "هزار")):
        if n >= size:
            out.append(name if n // size == 1 and size == 1000 else number(n // size) + " " + name); n %= size
    if n >= 100:
        out.append(HUND[n // 100]); n %= 100
    if n >= 20:
        out.append(TENS[n // 10]); n %= 10
    if n:
        out.append(ONES[n])
    return " و ".join(out)


def bare(tok):
    """A token as the models should see it: no punctuation; digits as words."""
    t = re.sub(r"^[^\w\u064b-\u0652]+|[^\w\u064b-\u0652]+$", "", tok).replace("_", "")
    d = t.translate(str.maketrans("۰۱۲۳۴۵۶۷۸۹", "0123456789"))
    if re.fullmatch(r"\d{1,9}", d):
        return number(int(d))
    t = re.sub(r"(?<=[^\W\d])\d+$", "", t)  # footnote number
    return re.sub(r"[^\w\u200c\u064b-\u0652]+", Z, t)


def sentences():
    """[(block key, index of first token, [bare tokens], [ends a phrase?])]"""
    out = []
    for c in json.loads((ROOT / "private/fa.json").read_text())["fa"]:
        for i, b in enumerate(c["blocks"]):
            toks = b["t"].split(); start = 0; size = 0
            for k, t in enumerate(toks):
                size += len(t) + 1
                stop = re.search(r"[.؟!…:][»)]*$", t)
                if stop or size > 90 and re.search(r"[،؛][»)]*$", t) or size > 170 or k == len(toks) - 1:
                    ts = toks[start:k + 1]
                    out.append((f"{c['part']}-{c['ch']}-{i}", start, [bare(x) for x in ts], [bool(re.search(r"[.؟!…:،؛»)]$", x)) for x in ts]))
                    start, size = k + 1, 0
    return out


def fit(tokens, said):
    """Share the spoken words out among the tokens; None where that is unclear."""
    said = said.split(); need = [len(t.split()) for t in tokens]
    res, i = [None] * len(tokens), 0
    if sum(need) == len(said):
        for k, n in enumerate(need):
            res[k] = "_".join(said[i:i + n]); i += n
        return res
    key = lambda w: re.sub("[aeoiuA?-]", "", w)
    rough = lambda t: re.sub("[aeoiuA?]", "", "".join(dict(zip("بپتثجچحخدذرزژسشصضطظغفقکگلمنهی", "bptsjChxdzrzZsSsztzqfqkglmnhy")).get(c, "") for c in t))
    A, B = [rough(t) for t in tokens], [key(w).replace("y", "") for w in said]
    A = [a.replace("y", "") for a in A]
    import difflib
    for a, b, n in difflib.SequenceMatcher(None, A, B, autojunk=False).get_matching_blocks():
        for k in range(n):
            res[a + k] = said[b + k]
    return res


def split_ezafe(word, w):
    """(stem, ezafe?) of one spoken word"""
    if w is None:
        return None, None
    w = w.replace("$", "S")                     # the models sometimes write sh for S and so on
    for two, one, letters in (("sh", "S", "ش"), ("zh", "Z", "ژ"), ("kh", "x", "خ"), ("ch", "C", "چ"), ("gh", "q", "غق")):
        for _ in range(sum(map(word.count, letters)) - w.count(one)):
            w = w.replace(two, one, 1)
    m = re.match(r"(.+?)-y?e$", w)
    if m:
        stem = m[1].replace("-", "")
        if len(stem) > 3 and (word[-1:] not in "هیعةۀِ" and re.search(r"[^aeoiuA]e$", stem)):
            stem = stem[:-1]                    # kenAre-ye
        return re.sub("iye$", "i", stem), True
    w = w.replace("-", "")
    if word[-1:] not in "هیعةۀِ" and re.search(r"[^aeoiuA]e$", w) and len(w) > 3:
        return w[:-1], True                     # ezafe written into the word: durAne
    return w, False


def main():
    models, mode = pathlib.Path(sys.argv[1]), sys.argv[2]
    OUT.mkdir(exist_ok=True)
    S = sentences()
    if len(sys.argv) > 3:
        S = S[::int(sys.argv[3])]
    text = [" ".join(t for t in s[2] if t) for s in S]
    if mode == "small":
        old = OUT / "small.json"; known = {}                 # only read sentences that are new or changed
        if old.exists():
            known = {t: (a, e) for t, a, e in zip(*json.loads(old.read_text()))}
        every, text = text, sorted(set(text) - set(known))
        print("to read:", len(text), flush=True)
        import ctranslate2, torch
        from transformers import AlbertForTokenClassification, AutoTokenizer
        tok = AutoTokenizer.from_pretrained(models / "persian-g2p-tiny")
        tr = ctranslate2.Translator(str(models / "ct-tiny"), compute_type="int8", inter_threads=3, intra_threads=4)
        res = tr.translate_batch([tok.convert_ids_to_tokens(tok(t).input_ids) for t in text], max_batch_size=2048, batch_type="tokens", beam_size=3, max_decoding_length=420)
        said = [tok.decode(tok.convert_tokens_to_ids(r.hypotheses[0]), skip_special_tokens=True) for r in res]
        tk = AutoTokenizer.from_pretrained(models / "persian-ezafe-albert")
        al = AlbertForTokenClassification.from_pretrained(models / "persian-ezafe-albert").eval()
        order = sorted(range(len(text)), key=lambda i: len(text[i])); ez = [None] * len(text)
        with torch.inference_mode():
            for i in range(0, len(order), 64):
                ids = order[i:i + 64]
                e = tk([text[j] or "." for j in ids], padding=True, return_offsets_mapping=True, return_tensors="pt")
                off = e.pop("offset_mapping"); p = al(**e).logits.softmax(-1)[..., 1]
                for j, o, q, a in zip(ids, off.tolist(), p.tolist(), e.attention_mask.tolist()):
                    ends = {}; pos = 0
                    for w, t in enumerate(text[j].split()):
                        pos = text[j].index(t, pos); ends[w] = (pos, pos + len(t)); pos += len(t)
                    ez[j] = [round(max([q[k] for k, (x, y) in enumerate(o) if a[k] and y > x and x < hi and y > lo] or [0]), 2) for lo, hi in ends.values()]
        known.update(zip(text, zip(said, ez)))
        old.write_text(json.dumps([every, [known[t][0] for t in every], [known[t][1] for t in every]], ensure_ascii=False))
        print("sentences", len(S)); return

    text0, said, ez = json.loads((OUT / "small.json").read_text())
    assert text0 == text, "run small again: the text has changed"
    votes = []
    for (key, at, toks, ends), t, sa, e in zip(S, text, said, ez):
        live = [k for k, x in enumerate(toks) if x]
        f = fit([toks[k] for k in live], sa); w = 0; row = {}
        for k, r in zip(live, f):
            n = len(toks[k].split()); a = e[w + n - 1]; w += n
            stem, z = split_ezafe(toks[k], r)
            row[k] = [stem, z, a]
        votes.append(row)

    def open_question(tok, end, v):
        return not end and tok not in NEVER and not re.search("\u200cی$|ِ$|[اوه]ی$", tok) and v[1] != (v[2] > .5)
    ask = [i for i, s in enumerate(S) if any(open_question(s[2][k], s[3][k] or k == len(s[2]) - 1, v) or v[0] is None for k, v in votes[i].items())]
    if mode == "large":
        import ctranslate2, time
        from transformers import AutoTokenizer
        print("sentences for the large model:", len(ask), "of", len(S), flush=True)
        f = OUT / "large.json"; done = json.loads(f.read_text()) if f.exists() else {}
        todo = sorted({text[i] for i in ask} - set(done), key=len)
        tok = AutoTokenizer.from_pretrained(models / "persian-g2p-0.6b")
        g = ctranslate2.Generator(str(models / "ct-big"), compute_type="int8", inter_threads=2, intra_threads=4)
        for i in range(0, len(todo), 48):
            part = todo[i:i + 48]
            pr = [tok.convert_ids_to_tokens(tok(f"Convert this Persian sentence to phonemes (Repr. 1 with -e/-ye ezafe):\n{t}\nPhonemes:").input_ids) for t in part]
            for t, r in zip(part, g.generate_batch(pr, max_batch_size=12, sampling_topk=1, max_length=160, include_prompt_in_result=False, end_token=["<|endoftext|>", "<|im_end|>"])):
                done[t] = tok.decode(r.sequences_ids[0], skip_special_tokens=True).strip().split("\n")[0]
            f.write_text(json.dumps(done, ensure_ascii=False)); print(i + len(part), "/", len(todo), time.strftime("%X"), flush=True)
        return

    f = OUT / "large.json"; big = json.loads(f.read_text()) if f.exists() else {}
    seen = collections.defaultdict(collections.Counter); rows = []; stat = collections.Counter()
    for (key, at, toks, ends), t, row in zip(S, text, votes):
        live = [k for k, x in enumerate(toks) if x]
        b = dict(zip(live, fit([toks[k] for k in live], big[t]))) if t in big else {}
        for k, v in row.items():
            tok, last = toks[k], ends[k] or k == len(toks) - 1
            stem, z = split_ezafe(tok, b.get(k))
            if stem and (v[0] is None or norm(tok) in D):
                v[0] = stem if v[0] is None or F.get(norm(tok), 0) > 500 else v[0]
            if re.search("\u200cی$|ِ$", tok):
                yes = True
            elif tok in NEVER or last:
                yes = False
            elif v[1] is None:
                yes = v[2] > .5 if z is None else z
            else:
                yes = v[1] if v[1] == (v[2] > .5) else z if z is not None else v[2] > .5
                stat["settled by the large model" if v[1] != (v[2] > .5) and z is not None else "agreed"] += v[1] or v[2] > .5 or bool(z)
            stat["ezafe"] += yes
            if v[0]:
                seen[tok][v[0]] += 1
            rows.append((key, at + k, tok, v[0], yes))
    alone = sorted({r[2] for r in rows if r[3] is None and not seen[r[2]]})   # skipped in the sentence
    if alone:
        import ctranslate2
        from transformers import AutoTokenizer
        tk = AutoTokenizer.from_pretrained(models / "persian-g2p-tiny")
        got = ctranslate2.Translator(str(models / "ct-tiny"), compute_type="int8").translate_batch([tk.convert_ids_to_tokens(tk(t).input_ids) for t in alone], beam_size=3)
        for t, x in zip(alone, got):
            w = tk.decode(tk.convert_tokens_to_ids(x.hypotheses[0]), skip_special_tokens=True).split()
            if w:
                seen[t]["_".join(split_ezafe(t, y)[0] for y in w)] += 1
        print("read alone:", [(t, *seen[t]) for t in alone])
    out = collections.defaultdict(dict)
    for key, at, tok, stem, yes in rows:
        root, _, tail = tok.partition(Z)
        if tok not in seen and stem is None:
            stat["unread"] += 1
        if tok in NAMES or root in NAMES and tail in ("ها", "های", "ی"):
            stem = NAMES.get(tok) or NAMES[root] + {"ها": "hA", "های": "hAye", "ی": ""}[tail]
        elif stem is None or norm(tok).replace(Z, "") not in D and F.get(norm(tok), 0) < 300 and sum(seen[tok].values()) > 2:
            stem = seen[tok].most_common(1)[0][0] if seen[tok] else ""   # names: always the same way
        if yes and stem and not (tok[-1] == "ی" and tok[-2:] != Z + "ی" and re.search("[Aueo]ye$", stem)):
            if Z + "ی" == tok[-2:]:
                stem = re.sub("y?e?$", "", stem) if re.search("eye$", stem) else stem
            stem += "-ye" if stem[-1] in "aeoiuA" else "-e"
        out[key][at] = stem
    res = {}
    for c in json.loads((ROOT / "private/fa.json").read_text())["fa"]:
        for i, b in enumerate(c["blocks"]):
            k = f"{c['part']}-{c['ch']}-{i}"; res[k] = [out[k].get(j, "") for j in range(len(b["t"].split()))]
    (ROOT / "private/spoken-fa.json").write_text(json.dumps(res, ensure_ascii=False))
    if len(sys.argv) > 3:
        for s in S[:40]:
            print(" ".join(x for x in s[2]), "\n   ", " ".join(res[s[0]][s[1]:s[1] + len(s[2])]))
    print(dict(stat), "words", sum(map(len, res.values())))
    names = [(w, sum(c.values()), c.most_common(3)) for w, c in seen.items() if norm(w).replace(Z, "") not in D and F.get(norm(w), 0) < 300]
    (OUT / "names.json").write_text(json.dumps(sorted(names, key=lambda x: -x[1]), ensure_ascii=False))


main()
