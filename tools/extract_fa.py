"""Turn OCR pages of the Persian edition into chapters of paragraphs.

usage: extract_fa.py PAGES_DIR STOPS_DIR HEADS_JSON BLOCKS_JSON OUT_JSON
Chapter heads come from heads_fa.py (the last one is the afterword, left out); paragraphs by the first-line indent.
"""
import collections, html, json, pathlib, re, sys
from lexicon_fa import F, known, norm

W = r"\w\u200c\u064b-\u0652"
DOTS = str.maketrans("پتثنیئچحخذژزشضظغقگآأ", "ببببببجججدررسصطعفکاا")
HAMZA = set("جزء سوء شیء املاء انشاء اشیاء اجزاء اعضاء ماوراء علماء اولیاء ابتداء انتهاء رجاء سماء ضیاء".split())
NAMES = {"پوهان": "یوهان"}
KEEP = {"می\u200cکوبد", "می\u200cپزد", "بنشانی", "می\u200cگردند"}  # real words, not misreadings


def skeleton(w):
    return w[:-1].translate(DOTS) + w[-1:]  # endings carry grammar, so they must match


def tidy(t):
    t = t.replace("ي", "ی").replace("ك", "ک").replace("\u200e", "").replace("\u200f", "")
    t = re.sub(r"[.؛»]،", "،", t)                       # stray mark read next to a true comma
    t = re.sub(r"^\s*،\s*", "", t)
    t = re.sub(r"(?<=[\w])ٍ(?=\w)", "ِ", t)               # kasra misread as tanwin inside a phrase
    t = re.sub(r"ٍ(?=\s\w)", "ِ", t)
    t = re.sub(r"\s*\*+\s*(?=[،.:؛!؟»])", "", t)          # footnote asterisks
    t = re.sub(r"\s*\*+\s*", " ", t)
    t = re.sub(r"(\w+)ء(?=[\s»]|$)", lambda m: m[0] if m[0] in HAMZA else m[1] + "،", t)  # comma misread
    t = re.sub(r"\s*[|\[\]{}<>]+", "", t)
    t = re.sub(r"(?<=\w)اا(?=[\s»]|$)", "ا!", t)
    t = re.sub(r"\.{2,}", "…", t).replace(",", "،")
    t = re.sub(r"\s+([،.:؛!؟»…])", r"\1", t)
    t = re.sub(r"([«(])\s+", r"\1", t)
    t = re.sub(r"([،:؛!؟»])(?=[\w«])", r"\1 ", t)
    t = re.sub(r"،(\s*،)+", "،", t)
    t = re.sub(r"(?<=[»؟!])\s*[۷۸](?=\s|$)", "", t)       # a closing quote read twice
    t = re.sub(r"(?<=[^\W\d_])۱(?=[»\s]|$)", "!", t)
    t = re.sub(r"…۱(?=[»\s]|$)", "…!", t)               # raised markers are erased, so this is "!"
    out, depth = [], 0                                    # a closing quote never opened is a comma
    for i, ch in enumerate(t):
        if ch == "«":
            depth += 1
        elif ch == "»":
            if depth == 0 and re.match(r"\s*\w", t[i + 1:]) and out and re.match(r"\w", out[-1]):
                ch = "،"
            depth = max(0, depth - 1)
        out.append(ch)
    return re.sub(r"\s+", " ", "".join(out)).strip()


def rejoin(t, log):
    """A small ه or د inside a word is sometimes read as a comma: خانواد، ی is خانواده‌ی, and ، ر is در."""
    def tail(m):
        x, end = m[1], m[2]
        rare = 20 * F.get(norm(x), 0) < F.get(norm(x + "ه"), 0)
        if known(x + "ه") and F.get(norm(x + "ه"), 0) > 20 and (end == "ی" or not known(x) or rare):
            log[f"{m[0]} > {x}ه\u200c{end}"] += 1
            return f"{x}ه\u200c{end}"
        return m[0]
    t = re.sub(f"([{W}]{{2,}})، (ی|ای|ها|های|هایی|هایش|اش|ام|ات|اند)(?![{W}])", tail, t)
    t, n = re.subn(f"، ر(?![{W}])", " در", t)
    t, k = re.subn(f"(?<![{W}])خو، ش(?![{W}])", "خودش", t)
    log["در"] += n + k
    return t


def halves(t, log):
    """The same slip in the middle of a word: پرمانه\u200cبو، نبروک, می\u200cز، ند."""
    def whole(m):
        x, y = m[1], m[2]
        if len(y) > 1 and F.get(norm(y), 0) > 1500 and y != "ند" or y == "و":
            return m[0]
        best = max((x + d + y for d in ("د", "ه", "ه\u200c", "")[:4 if len(y) == 1 else 3]), key=lambda v: F.get(norm(v), 0))
        if F.get(norm(best), 0) > 40 and F.get(norm(best), 0) > (F.get(norm(x), 0) / 20 if len(y) > 1 else F.get(norm(x), 0) / 2) or re.fullmatch("بودنبروک(\u200cها|\u200cهای)?", best):
            log[f"{m[0]} > {best}"] += 1
            return best
        return m[0]
    return re.sub(f"(?<![{W}])([{W}]{{2,}})، ([{W}]+)", whole, t)


def inset(lines, right):
    """Letters and verse are set on a tighter pitch (88 px, not 98): {y: (style, starts a block)}."""
    out, run = {}, []

    def close():
        gaps = sorted(b["y"] - a["y"] for a, b in zip(run, run[1:]))
        if len(run) < 2 or gaps[len(gaps) // 2] > 92:
            return
        edge = sorted(l["x1"] for l in run)[-1 - len(run) // 4]
        if right - edge < 30 and len(run) < 4:
            return
        left = min(l["x0"] for l in run)
        prose = sorted(l["x1"] - l["x0"] for l in run)[len(run) // 2] > 1300
        for i, l in enumerate(run):
            if prose:  # new paragraph after a short line or at an indent
                new = l["x1"] < edge - 30 or i > 0 and run[i - 1]["x0"] > left + 150
                out[l["y"]] = ("letter", new or (i == 0 and "top"))
            else:
                out[l["y"]] = ("verse", i == 0)
    for l in lines:
        if run and l["y"] - run[-1]["y"] > 93:
            close(); run = []
        run.append(l)
    close()
    return out


def main():
    pages = [json.loads(f.read_text()) for f in sorted(pathlib.Path(sys.argv[1]).glob("*.json"))]
    want = [(c["part"], c["ch"]) for c in json.load(open(sys.argv[4]))["de"]]
    heads = collections.defaultdict(list)
    *story, end = json.load(open(sys.argv[3]))
    for p, y0, y1 in story:
        heads[p].append((y0, y1))
    pages = [p for p in pages if p["p"] < end[0]]
    chapters, para, stats = [], None, collections.Counter()
    for pg in pages:
        lines = pg["lines"]
        stops = json.loads((pathlib.Path(sys.argv[2]) / f"{pg['p']:03}.json").read_text())
        for l in lines:
            if stops.get(str(l["y"])) is False:
                l["t"] = l["t"][:-1].rstrip(); stats["false stops"] += 1
        merged = heads[pg["p"]]
        body = [l for l in lines if 300 < l["y"]]
        if body and body[0]["y"] < 360 and re.match(r"فصل .{2,12}\(\s*.خش", body[0]["t"]):
            body = body[1:]  # running head on a page scanned lower
        if body and body[-1]["y"] > 2850 and (
                body[-1]["c"] < 45 and re.search(r"[۰-۹0-9]", body[-1]["t"]) or re.search(r"[0-9]{2}", body[-1]["t"])):
            body = body[:-1]  # Latin footnote read as Persian
        # footnotes: set smaller, after a wider gap, at the bottom, on a tighter pitch
        cut = len(body)
        for i in range(len(body) - 1, max(-1, len(body) - 12), -1):
            gap = body[i]["y"] - body[i - 1]["y"] if i else 999
            pitch = body[i + 1]["y"] - body[i]["y"] if i + 1 < len(body) else 60
            if pitch > 80:
                break
            if gap > 104 and body[i]["y"] > 2300 or gap > 104 and body[i]["h"] < 32 and body[i]["c"] < 60:
                cut = i
                break
        stats["footnote lines"] += len(body) - cut
        items = [(o[0], "head", None) for o in merged] + [(l["y"], "line", l) for l in body[:cut]
                 if not any(a - 10 <= l["y"] <= b + 10 for a, b in merged)]
        # right margin: the outermost edge that at least three lines share
        xs = sorted((l["x1"] for l in body[:cut]), reverse=True)
        right = next((x for i, x in enumerate(xs) if i + 2 < len(xs) and x - xs[i + 2] <= 15), xs[0] if xs else 0)
        sets = inset([l for _, kind, l in items if kind == "line"], right)
        for _, kind, l in sorted(items, key=lambda i: i[0]):
            if kind == "head":
                chapters.append(dict(page=pg["p"], paras=[])); para = None
                continue
            if not chapters:
                continue
            style, new = sets.get(l["y"], ("p", right - l["x1"] > 55))
            if style == "letter" and new == "top":           # may continue from the previous page
                new = para is None or para["style"] != "letter" or para["p"] == pg["p"]
            if new or para is None:
                para = dict(p=pg["p"], style=style, lines=[]); chapters[-1]["paras"].append(para)
            para["lines"].append(l["t"]); stats["lines"] += 1; stats["weak lines"] += l["c"] < 55
    print("chapter heads", len(chapters), "expected", len(want), dict(stats))
    if len(chapters) != len(want):
        if "--partial" not in sys.argv:
            sys.exit(1)
        want = want[:len(chapters)]

    for c in chapters:
        for p in c["paras"]:
            p["t"] = ("\n" if p["style"] == "verse" else " ").join([tidy(x) for x in p["lines"]] if p["style"] == "verse" else [tidy(" ".join(p["lines"]))])
    # A rare word that differs only by dots from a very common one is a misreading
    freq = collections.Counter(w for c in chapters for p in c["paras"] for w in re.findall(f"[{W}]+", p["t"]))
    common = {}
    for w, n in freq.most_common():
        common.setdefault(skeleton(w), (w, n))
    fixed = collections.Counter()
    cast = {n.translate(DOTS): n for n in "بودنبروک بودنبروک\u200cها گرونلیش پرمانه\u200cدر کنسولین کریستیان آنتونی".split()}
    f = pathlib.Path(sys.argv[5]).with_name("fixes-fa.json")  # hand corrections: [[wrong, right], ...]
    hand = json.loads(f.read_text()) if f.exists() else []

    def fix(m):
        w = m[0]; b, n = common.get(skeleton(w), (w, 0))
        name = cast.get(w.translate(DOTS))
        if name and name != w:
            fixed[w, name] += 1
            return name
        if w in NAMES:
            return NAMES[w]
        if w not in KEEP and len(w) >= 6 and b != w and freq[w] <= 3 and n >= 40 * freq[w]:
            fixed[w, b] += 1
            return b
        return w
    f = f.with_name("spell-fa.json")
    spell = json.loads(f.read_text()) if f.exists() and "--raw" not in sys.argv else {}
    f = f.with_name("fixes-late-fa.json")  # like fixes-fa.json, but after the spelling corrections
    late = json.loads(f.read_text()) if f.exists() and "--raw" not in sys.argv else []
    out, joined = [], collections.Counter()
    for (part, ch), c in zip(want, chapters):
        bl = []
        for p in c["paras"]:
            t = re.sub(f"[{W}]+", fix, p["t"])
            for wrong, right in hand:
                t = t.replace(wrong, right)
            t = rejoin(t, joined)
            for e in sorted(spell.get(f"{part}-{ch}-{len(bl)}", []), reverse=True):  # from choose_fa.py
                at, wrong, right = e
                if t[at:at + len(wrong)] == wrong:
                    t = t[:at] + right + t[at + len(wrong):]; stats["spelling"] += 1
                else:
                    stats["spelling out of date"] += 1
            t = halves(t, joined)
            for wrong, right in late:
                t = t.replace(wrong, right)
            if re.search(r"\w", t):
                verse = p["style"] == "verse"
                if p["style"] == "letter" and len(t) < 25 and t.endswith("ا"):
                    t = t[:-1] + "!"  # salutation
                bl.append(dict(k="verse" if verse else "p", h=html.escape(t, quote=False).replace("\n", "<br>"), t=t.replace("\n", " "), page=p["p"]))
        out.append(dict(part=part, ch=ch, blocks=bl))
    print("words corrected", sum(fixed.values()), fixed.most_common(25))
    print("rejoined", sum(joined.values()), joined.most_common(40))
    print("spelling", stats["spelling"], "out of date", stats["spelling out of date"])
    print("blocks", sum(len(c["blocks"]) for c in out))
    json.dump({"de": json.load(open(sys.argv[4]))["de"], "fa": out}, open(sys.argv[5], "w"), ensure_ascii=False)


if __name__ == "__main__":
    main()
