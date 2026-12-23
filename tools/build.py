"""Render the site. Standard library only.

docs/          public, German only, from data/german.json
private/site/  with the translations found in private/ (never committed):
               English from blocks.json, Persian from fa.json and align-fa.json
"""
import html, json, pathlib, shutil, unicodedata

ROOT = pathlib.Path(__file__).resolve().parent.parent
DOCS = ROOT / "docs"
DE_ORD = "Erster Zweiter Dritter Vierter Fünfter Sechster Siebenter Achter Neunter Zehnter Elfter".split()
DE_CH = ("Erstes Zweites Drittes Viertes Fünftes Sechstes Siebentes Achtes Neuntes Zehntes Elftes "
         "Zwölftes Dreizehntes Vierzehntes Fünfzehntes").split()
EN_NUM = "One Two Three Four Five Six Seven Eight Nine Ten Eleven Twelve Thirteen Fourteen Fifteen".split()

# Hand corrections: chapter index -> replacement rows [english paragraphs, german paragraphs].
FIXES = {
    13: [[[13], [15, 16, 17, 18, 19, 20, 21]]],  # deathbed farewells, one paragraph in English
    73: [[[], [23]], [[24, 25, 26], [24]]],      # Hanno's verses; Ida's question is not translated
}


HEAD = """<!doctype html>
<html lang="en" data-edition="{edition}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>{title}</title>
<meta name="description" content="{about}">
<link rel="icon" href="icon.svg" type="image/svg+xml">
<link rel="preload" href="fonts/literata.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="style.css">
<script src="prefs.js"></script>
<script src="reader.js" defer></script>
<script src="speech.js" defer></script>
</head>
"""


FA_ORD = "اول دوم سوم چهارم پنجم ششم هفتم هشتم نهم دهم یازدهم دوازدهم سیزدهم چهاردهم پانزدهم".split()
LANGS = {"de": "German", "en": "English", "fa": "Persian"}
SOURCES = {
    "de": 'German text from <a href="https://www.gutenberg.org/ebooks/34811">Project Gutenberg</a>.',
    "en": 'English translation by H. T. Lowe-Porter from <a href="https://standardebooks.org/ebooks/thomas-mann/buddenbrooks/h-t-lowe-porter">Standard Ebooks</a>.',
    "fa": "Persian translation by Ali-Asghar Haddad, read from a scan by software, so some words are misread and footnotes are left out.",
}


def rows(c, rs):
    rs = [r[:2] for r in rs]
    if c in FIXES:
        en, de = ({i for f in FIXES[c] for i in f[k]} for k in (0, 1))
        hit = [k for k, r in enumerate(rs) if en & set(r[0]) or de & set(r[1])]
        old = rs[hit[0]:hit[-1] + 1]
        assert all(sorted(sum((r[k] for r in old), [])) == sum((f[k] for f in FIXES[c]), []) for k in (0, 1))
        rs[hit[0]:hit[-1] + 1] = FIXES[c]
    return rs


def join(en_rows, fa_rows, n):
    """Combine two alignments to the same n German paragraphs into {de, en, fa} rows."""
    group = list(range(n))  # first German paragraph of the row each one belongs to
    for r in en_rows + fa_rows:
        if r[1]:
            lo = min(group[d] for d in r[1])
            touched = {group[d] for d in r[1]}
            group = [lo if g in touched else g for g in group]
    out = {g: {"de": [d for d in range(n) if group[d] == g], "en": [], "fa": []} for g in set(group)}
    for lang, rs in (("en", en_rows), ("fa", fa_rows)):
        last = -1
        for ids, de in rs:
            if de:
                out[group[de[0]]][lang] += ids
                last = de[-1]
            elif 0 <= last < n - 1 and group[last] == group[last + 1]:
                out[group[last]][lang] += ids  # inside a merged row
            else:
                out.setdefault(last + (.5 if lang == "en" else .6), {"de": [], "en": [], "fa": []})[lang] += ids
    return [out[k] for k in sorted(out)]


def cell(lang, blocks, ids):
    ps = "".join(f'<p{" class=verse" if blocks[i]["k"] == "verse" else ""}>{blocks[i]["h"]}</p>' for i in ids)
    return f'<div class="{lang}" lang="{lang}"{" dir=rtl" if lang == "fa" else ""}>{ps}</div>'


def core(w):
    """A word without the punctuation around it, as in speech.js."""
    ok = [unicodedata.category(c)[0] in "LMN" for c in w]
    return w[ok.index(True):len(ok) - ok[::-1].index(True)] if any(ok) else ""


def build(data, out_dir, align_fa=None, phonemes=None):
    langs = [l for l in LANGS if l in data]
    many = len(langs) > 1
    names = " and ".join(filter(None, [", ".join(LANGS[l] for l in langs[:-1]), LANGS[langs[-1]]]))
    head = lambda title: HEAD.format(title=title, edition=" ".join(langs), about=(
        f"Thomas Mann's Buddenbrooks in {names}, side by side, paragraph by paragraph." if many
        else "Thomas Mann's Buddenbrooks in German, with read-aloud."))
    cells = lambda c, row: "".join(cell(l, data[l][c]["blocks"], row[l]) for l in langs)
    intro = (f"Thomas Mann’s novel in {names}, side by side, paragraph by paragraph." if many
             else "Thomas Mann’s novel in German, chapter by chapter, to read or to listen to.")
    sources = " ".join(SOURCES[l] for l in langs) + (
        " Paragraphs were matched by software, so a few pairs may be off. Where one side is empty, no counterpart was found." if many else "")
    choose = "".join(f'<button data-lang="{l}">{LANGS[l]}</button>' for l in langs)
    view = (f'<div class="seg" role="group" aria-label="Languages shown">{choose}</div>\n'
            '<button data-act="swap" class="swap">Swap sides</button>\n') if many else ""
    al = json.loads((ROOT / "data/align.json").read_text())
    chs = [(c["part"], c["ch"]) for c in data["de"]]
    name = lambda p, n: f"{p}-{n}.html"
    first = None
    for c, (p, n) in enumerate(chs):
        joined = [dict(de=r[1], en=r[0], fa=[]) for r in rows(c, al[c])]
        if align_fa:
            joined = join([r[:2] for r in rows(c, al[c])], [r[:2] for r in align_fa[c]], len(data["de"][c]["blocks"]))
        first = first or joined
        out = []
        for k, row in enumerate(joined, 1):
            blank = [l for l in langs if not row[l]]
            if len(blank) == len(langs):
                continue  # numbering stays the same in every edition without Persian
            brk = k > 1 and any(data[l][c]["blocks"][row[l][0]].get("brk") for l in langs if row[l])
            cls = " ".join(["row"] + ["brk"] * brk + [f"no-{l}" for l in blank])
            out.append(f'<div class="{cls}" id="p{k}">{cells(c, row)}</div>')
        heads = {"de": f'<span class="de" lang="de"><span class="fr">{DE_ORD[p-1]} Teil</span><span class="fr big">{DE_CH[n-1]} Kapitel</span></span>',
                 "en": f'<span class="en" lang="en"><span>Part {EN_NUM[p-1]}</span><span class="big">Chapter {EN_NUM[n-1]}</span></span>',
                 "fa": f'<span class="fa" lang="fa" dir="rtl"><span>فصل {FA_ORD[p-1]}</span><span class="big">بخش {FA_ORD[n-1]}</span></span>'}
        sounds = ""
        if phonemes and "fa" in data:
            used = {w: phonemes[w] for b in data["fa"][c]["blocks"] for w in map(core, html.unescape(b["h"].replace("<br>", " ")).split()) if w in phonemes}
            sounds = f'<script type="application/json" id="phonemes">{json.dumps(used, ensure_ascii=False)}</script>\n'
        link = lambda j, rel, de_, en_: (
            f'<a rel="{rel}" href="{name(*chs[j])}"><span lang="de">{de_}</span><span>{en_}</span></a>'
            if 0 <= j < len(chs) else "<span></span>")
        last = c == len(chs) - 1
        page = head(f"Part {EN_NUM[p-1]}, Chapter {EN_NUM[n-1]} – Buddenbrooks") + f"""<body class="chapter" data-chapter="{p}-{n}" data-label="Part {EN_NUM[p-1]}, Chapter {EN_NUM[n-1]}">
<header class="bar">
<a class="home" href="index.html">Buddenbrooks</a>
<div class="tools" hidden>
{view}<div class="seg" role="group" aria-label="Text size"><button data-act="smaller" aria-label="Smaller text">A−</button><button data-act="larger" aria-label="Larger text">A+</button></div>
<button data-act="theme">Dark</button>
</div>
</header>
<main>
<h1 class="row heads">{"".join(heads[l] for l in langs)}</h1>
{'<p class="hint">Select a paragraph to see its translation.</p>' if many else ""}
{chr(10).join(out)}
</main>
{sounds}<nav class="turn{' last' if last else ''}" aria-label="Chapters">{link(c-1, "prev", "Voriges Kapitel", "Previous chapter")}{link(c+1, "next", "Nächstes Kapitel", "Next chapter")}</nav>
</body>
</html>
"""
        (out_dir / name(p, n)).write_text(page)

    parts = []
    for p in range(1, 12):
        nums = "".join(
            f'<li><a href="{name(p, n)}" data-ch="{p}-{n}" aria-label="Part {EN_NUM[p-1]}, Chapter {n}" '
            f'title="{html.escape(data["de"][c]["blocks"][0]["t"][:90], quote=True)}">{n}</a></li>'
            for c, (q, n) in enumerate(chs) if q == p)
        parts.append(f'<section><h2><span class="fr" lang="de">{DE_ORD[p-1]} Teil</span><span>Part {EN_NUM[p-1]}</span></h2><ol>{nums}</ol></section>')
    sample = "".join(f'<div class="row">{cells(0, r)}</div>' for r in first[:3])
    (out_dir / "index.html").write_text(head(f"Buddenbrooks in {names}") + f"""<body class="index">
<main>
<header class="title">
<h1 class="fr" lang="de">Buddenbrooks</h1>
<p>{intro}</p>
</header>
<div class="sample">{sample}</div>
<p class="start"><a id="start" href="1-1.html">Start reading</a></p>
<div class="contents">{"".join(parts)}</div>
<footer>
<p>{sources}</p>
</footer>
</main>
</body>
</html>
""")
    print("wrote", len(chs) + 1, "pages to", out_dir.relative_to(ROOT))


def main():
    build(json.loads((ROOT / "data/german.json").read_text()), DOCS)
    full = ROOT / "private/blocks.json"
    if full.exists():
        site = ROOT / "private/site"
        shutil.copytree(DOCS, site, dirs_exist_ok=True, ignore=shutil.ignore_patterns("private", "voice"))  # styles, scripts, fonts
        data, fa, align_fa = json.loads(full.read_text()), ROOT / "private/fa.json", None
        if fa.exists():
            data["fa"] = json.loads(fa.read_text())["fa"]
            align_fa = json.loads((ROOT / "private/align-fa.json").read_text())
            shutil.copy(ROOT / "private/fonts/naskh.woff2", site / "fonts")
        sounds = ROOT / "private/phonemes.json"
        build(data, site, align_fa, json.loads(sounds.read_text()) if sounds.exists() else None)


if __name__ == "__main__":
    main()
