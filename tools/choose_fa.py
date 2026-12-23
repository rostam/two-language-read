"""Decide which suggestions from spell_fa.py to accept -> private/spell-fa.json {block: [[at, wrong, right], ...]}

gain: how much better the word fits its context than what was read (natural log); scan: another
reading of the same lines gave this word; lead: distance to the second-best suggestion.
private/spell-no.json may hold hand-made exceptions: [[wrong, right], ...] never to apply.
"""
import collections, json, pathlib, re
from lexicon_fa import D, F, known, norm
P = pathlib.Path(__file__).resolve().parent.parent / "private"
Z = "\u200c"
WORD = r"[\w\u200c\u064b-\u0652]+"


def around(x):
    """Text before and after the word."""
    i = min(x["at"], 45)
    return x["ctx"][:i], x["ctx"][i + len(x["w"]):]


def edit(x):
    """[offset, old text, new text], repairing the neighbours when a letter belongs to them."""
    w, b, at = x["w"], x["best"], x["at"]
    pre, post = around(x)
    if x["kind"] == "heh":
        return [at, w + "،", b]
    if x["kind"] == "other":
        prev = re.search(f"({WORD}) $", pre)
        if b == w[1:]:
            if w[0] == "و":
                return [at, w, "و " + b]
            if prev and known(prev[1] + w[0]) and F.get(norm(prev[1] + w[0]), 0) > F.get(norm(prev[1]), 0):  # دکت رگیسکه
                return [at - 1, " " + w, w[0] + " " + b]
        if b == w[:-1] and w[-1] == "ا" and re.match("»|$", post):
            return [at, w, b + "!"]
        if b == w[:-1] and w[-1] == "و":
            return [at, w, b + " و"]
        if b == "د" + w and pre.endswith("، "):
            return [at - 2, "، " + w, " " + b]
        if b[:-1] == w and re.match(f" {b[-1]}(?=[\\w ])", post):  # سناتو ر گفت
            return [at, w + " " + b[-1] + (" " if post[2:3] == " " else ""), b + " "]
    return [at, w, b]


def accept(x):
    w, b, k, g, n = x["w"], x["best"], x["kind"], x["gain"], x["n"]
    if x["mode"] == "real":
        return g >= 8 and x["p"] > -9
    if w[:-1] == b and w[-1] in "یِ" or " \u064b" in b:
        return False
    if w.replace(Z, "") == b.replace(Z, "") or x["p"] < -26:
        return False
    if len(w) == 1:
        return g >= 5 and x["p"] > -3 and x["lead"] > 1.5
    if k == "heh":
        nxt = re.match(f"، ({WORD})", around(x)[1])
        if nxt and not (known(nxt[1]) and len(nxt[1]) > 1 and nxt[1] not in ("ند", "ام", "ات", "اش")) or around(x)[0].endswith("ما "):
            return False  # half a word follows: joined later by extract_fa.py
        return g >= 3 or x["scan"] and g > -1
    if k == "space":
        l, _, r = b.partition(" ")
        if l == "را" and g > 0 or r in ("که", "را") and g > -3:
            return True
        return x["scan"] and g > 1.8 and x["lead"] > 3 or g >= 6 and x["lead"] > 8
    if k == "alike":
        return x["scan"] and (g > 3 and x["lead"] > 1 or g > -10 and x["lead"] > 15) or g >= 8 and x["lead"] > 5
    return x["scan"] and (g > 5 and x["lead"] > 3 or g > -9 and x["lead"] > 18) or g >= 10 and x["lead"] > 9 and x["p"] > -10 or n == 1 and g >= 14 and x["lead"] > 5


def main():
    xs = [dict(x, mode=f.name.split("-")[0]) for f in sorted((P / "spell").glob("*.json")) for x in json.loads(f.read_text())]
    f = P / "spell-no.json"
    no = {tuple(x) for x in json.loads(f.read_text())} if f.exists() else set()
    out, used, count = collections.defaultdict(list), set(), collections.Counter()
    sure = {(x["w"], x["best"]) for x in xs if x["mode"] == "words" and x["kind"] != "heh" and accept(x) and (x["scan"] or x["gain"] > 8)}
    for x in sorted(xs, key=lambda x: -x["gain"]):  # a misreading settled once is settled everywhere
        x["ok"] = (accept(x) or x["mode"] == "words" and x["kind"] != "heh" and (x["w"], x["best"]) in sure) and (x["w"], x["best"]) not in no and (x["key"], x["at"]) not in used
        count[x["mode"], x["kind"], x["ok"]] += 1
        if x["ok"]:
            used.add((x["key"], x["at"]))
            out[x["key"]].append(edit(x))
    (P / "spell-fa.json").write_text(json.dumps(out, ensure_ascii=False))
    (P / "spell-review.json").write_text(json.dumps(xs, ensure_ascii=False))
    print("accepted", len(used), "of", len(xs)); print(dict(count))


main()
