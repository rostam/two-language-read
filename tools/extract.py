"""Parse the two source editions into chapters of clean blocks.

usage: extract.py EN_HTML DE_HTML OUT_JSON
Block: {k: "p"|"verse", h: inline html, t: plain text, brk?: scene break before}
"""
import html, json, re, sys, warnings
from bs4 import BeautifulSoup, NavigableString, Comment, Tag

warnings.filterwarnings("ignore")
WS = re.compile(r"[ \t\r\n]+")  # keep no-break / hair spaces


def inline(node):
    """Whitelist inline markup: em, i[lang], br. Everything else is unwrapped."""
    out = []
    for c in node.children:
        if isinstance(c, Comment):
            continue
        if isinstance(c, NavigableString):
            out.append(html.escape(WS.sub(" ", str(c)), quote=False))
            continue
        cls = c.get("class") or []
        if "pagenum" in cls or c.name == "img":
            continue
        if c.name == "br":
            out.append("<br>")
            continue
        body = inline(c)
        lang = c.get("lang") or c.get("xml:lang")
        if lang and re.fullmatch(r"[a-z]{2}", lang):
            out.append(f'<i lang="{lang}">{body}</i>')
        elif c.name in ("em", "strong") or "gesperrt" in cls:
            out.append(f"<em>{body}</em>")
        elif c.name == "i" or "antiqua" in cls:
            out.append(f"<i>{body}</i>")
        else:
            out.append(body)
    return "".join(out)


def block(node, kind):
    h = WS.sub(" ", inline(node))
    h = re.sub(r"\s*(<br>\s*)+", "<br>", h).strip()
    h = re.sub(r"^(<br>)+|(<br>)+$", "", h).strip()
    t = html.unescape(re.sub(r"<[^>]+>", " ", h.replace("<em>", "").replace("</em>", "")))
    return {"k": kind, "h": h, "t": re.sub(r"\s+", " ", t.replace("\u2060", "")).strip()}


def add(ch, b, state):
    if not re.search(r"\w", b["t"]):
        state["brk"] = True  # "*" or rule: scene break
        return
    if state.pop("brk", False) and ch["blocks"]:
        b["brk"] = True
    ch["blocks"].append(b)


def english(path):
    soup = BeautifulSoup(open(path, encoding="utf-8"), "lxml")
    out = []
    for sec in soup.select("section"):
        if "chapter" not in (sec.get("epub:type") or "").split():
            continue
        part, num = map(int, re.fullmatch(r"chapter-(\d+)-(\d+)", sec["id"]).groups())
        ch, st = {"part": part, "ch": num, "blocks": []}, {}
        for n in sec.find_all(["p", "hr"]):
            if n.name == "hr":
                st["brk"] = True
                continue
            verse = n.find_parent("blockquote", attrs={"epub:type": re.compile("verse|song|poem")})
            add(ch, block(n, "verse" if verse else "p"), st)
        out.append(ch)
    return out


def german(path):
    soup = BeautifulSoup(open(path, encoding="utf-8"), "lxml")
    for x in soup.select("#pg-header, #pg-footer, .pagenum"):
        x.decompose()
    out, part, ch, st = [], 0, None, {}
    for n in soup.body.find_all(["h2", "h3", "p", "hr", "div"]):
        if n.name == "h2":
            if n.get_text().strip().endswith("Teil"):
                part, ch = part + 1, None
            else:
                ch = None
        elif n.name == "h3":
            num = 1 if not out or out[-1]["part"] != part else out[-1]["ch"] + 1
            ch, st = {"part": part, "ch": num, "blocks": []}, {}
            out.append(ch)
        elif ch is None:
            continue
        elif n.name == "hr":
            st["brk"] = True
        elif n.name == "div":
            if "stanza" in (n.get("class") or []):
                add(ch, block(n, "verse"), st)
        elif not n.find_parent(class_="stanza"):
            b = block(n, "p")
            if b["t"] == "Ende":  # publisher's back matter follows
                break
            add(ch, b, st)
    return out


if __name__ == "__main__":
    en, de = english(sys.argv[1]), german(sys.argv[2])
    ids = lambda b: [(c["part"], c["ch"]) for c in b]
    assert ids(en) == ids(de) and len(en) == 97, "chapter structure differs"
    json.dump({"en": en, "de": de}, open(sys.argv[3], "w"), ensure_ascii=False)
    print("blocks en/de:", *(sum(len(c["blocks"]) for c in b) for b in (en, de)))
