"""Render the site. Standard library only.

docs/          public, German only, from data/german.json
private/site/  both languages, only if private/blocks.json exists (never committed)
"""
import html, json, pathlib, shutil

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


INTRO = {
    True: "Thomas Mann’s novel in German, with H. T. Lowe-Porter’s English beside it, paragraph by paragraph.",
    False: "Thomas Mann’s novel in German, chapter by chapter, to read or to listen to.",
}
PG = 'German text from <a href="https://www.gutenberg.org/ebooks/34811">Project Gutenberg</a>'
SOURCES = {
    True: PG + ', English from <a href="https://standardebooks.org/ebooks/thomas-mann/buddenbrooks/h-t-lowe-porter">Standard Ebooks</a>. '
          "Paragraphs were matched by software, so a few pairs may be off. Where one side is empty, no counterpart was found in the other edition.",
    False: PG + ".",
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


EN_HEAD = '<span class="en"><span>Part {}</span><span class="big">Chapter {}</span></span>'
HINT = '<p class="hint">Select a paragraph to see it in the other language.</p>'
VIEW = '''<div class="seg" role="group" aria-label="Languages shown">
<button data-view="de">German</button><button data-view="both">Both</button><button data-view="en">English</button>
</div>
<button data-act="swap" class="swap">Swap sides</button>
'''


def cell(lang, blocks, ids):
    ps = "".join(f'<p{" class=verse" if blocks[i]["k"] == "verse" else ""}>{blocks[i]["h"]}</p>' for i in ids)
    return f'<div class="{lang}" lang="{lang}">{ps}</div>'


def build(data, out_dir):
    both = "en" in data
    data = {"en": [{"blocks": []} for _ in data["de"]], **data}
    head = lambda title: HEAD.format(title=title, edition="both" if both else "de", about=(
        "Thomas Mann's Buddenbrooks in German and English, side by side, paragraph by paragraph." if both
        else "Thomas Mann's Buddenbrooks in German, with read-aloud."))
    pair = lambda de, en, d, e: cell("de", de, d) + (cell("en", en, e) if both else "")
    al = json.loads((ROOT / "data/align.json").read_text())
    chs = [(c["part"], c["ch"]) for c in data["de"]]
    name = lambda p, n: f"{p}-{n}.html"
    for c, (p, n) in enumerate(chs):
        de, en = data["de"][c]["blocks"], data["en"][c]["blocks"]
        out = []
        for k, (ei, di) in enumerate(rows(c, al[c]), 1):
            if not both:
                if not di:
                    continue
                ei = []  # numbering stays the same as in the two-language edition
            brk = any(de[i].get("brk") for i in di[:1]) or any(en[i].get("brk") for i in ei[:1])
            cls = "row" + (" brk" if brk and k > 1 else "") + (" no-en" if not ei else "") + (" no-de" if not di else "")
            out.append(f'<div class="{cls}" id="p{k}">{pair(de, en, di, ei)}</div>')
        link = lambda j, rel, de_, en_: (
            f'<a rel="{rel}" href="{name(*chs[j])}"><span lang="de">{de_}</span><span>{en_}</span></a>'
            if 0 <= j < len(chs) else "<span></span>")
        last = c == len(chs) - 1
        page = head(f"Part {EN_NUM[p-1]}, Chapter {EN_NUM[n-1]} – Buddenbrooks") + f"""<body class="chapter" data-chapter="{p}-{n}" data-label="Part {EN_NUM[p-1]}, Chapter {EN_NUM[n-1]}">
<header class="bar">
<a class="home" href="index.html">Buddenbrooks</a>
<div class="tools" hidden>
{VIEW if both else ""}<div class="seg" role="group" aria-label="Text size"><button data-act="smaller" aria-label="Smaller text">A−</button><button data-act="larger" aria-label="Larger text">A+</button></div>
<button data-act="theme">Dark</button>
</div>
</header>
<main>
<h1 class="row heads"><span class="de" lang="de"><span class="fr">{DE_ORD[p-1]} Teil</span><span class="fr big">{DE_CH[n-1]} Kapitel</span></span>{EN_HEAD.format(EN_NUM[p-1], EN_NUM[n-1]) if both else ""}</h1>
{HINT if both else ""}
{chr(10).join(out)}
</main>
<nav class="turn{' last' if last else ''}" aria-label="Chapters">{link(c-1, "prev", "Voriges Kapitel", "Previous chapter")}{link(c+1, "next", "Nächstes Kapitel", "Next chapter")}</nav>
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
    d0, e0 = data["de"][0]["blocks"], data["en"][0]["blocks"]
    sample = "".join(f'<div class="row">{pair(d0, e0, r[1], r[0])}</div>' for r in al[0][:3])
    (out_dir / "index.html").write_text(head("Buddenbrooks in German and English" if both else "Buddenbrooks in German") + f"""<body class="index">
<main>
<header class="title">
<h1 class="fr" lang="de">Buddenbrooks</h1>
<p>{INTRO[both]}</p>
</header>
<div class="sample">{sample}</div>
<p class="start"><a id="start" href="1-1.html">Start reading</a></p>
<div class="contents">{"".join(parts)}</div>
<footer>
<p>{SOURCES[both]}</p>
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
        shutil.copytree(DOCS, site, dirs_exist_ok=True)  # styles, scripts, fonts
        build(json.loads(full.read_text()), site)


if __name__ == "__main__":
    main()
