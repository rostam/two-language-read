"""Which Persian words are known? Shared by alternatives_fa.py and spell_fa.py.

private/lexicon/ holds words.dat and verbs.dat from hazm and freq.txt, the Persian list
from hermitdave/FrequencyWords. Subtitles contain typos, so rare entries there do not count.
"""
import pathlib, re

Z = "\u200c"
DIR = pathlib.Path(__file__).resolve().parent.parent / "private/lexicon"
TOKEN = re.compile(r"[^\W\d_][\w\u200c\u064b-\u0652]*")
SUFFIX = sorted("ی ای ها های هایی هایش هایشان هایم هایت هاشان هامان ش م ت شان مان تان اش ام ات اند یم ید ند تر ترین تری ان انی ه‌ی یی یش یم ون".split(), key=len, reverse=True)
PREFIX = ["نمی", "می", "ن", "ب", "نا", "بی", "پر", "هم"]


def norm(w):
    w = re.sub("[\u064b-\u0652\u0670]", "", w)
    return w.translate(str.maketrans("يكۀأؤ", "یکهاو")).strip(Z)


D, F = set(), {}
for l in open(DIR / "words.dat"):
    D.add(norm(l.split("\t")[0]))
for l in open(DIR / "verbs.dat"):
    past, _, pres = l.strip().partition("#")
    for s in (past, pres):
        if len(s) > 1:
            D.update({s} | {s + e for e in ("م", "ی", "د", "یم", "ید", "ند", "ه")})
            D.update({p + s + e for p in ("ن", "ب") for e in ("م", "ی", "د", "یم", "ید", "ند", "ه", "")})
for l in open(DIR / "freq.txt"):
    w, n = l.rsplit(" ", 1)
    F[norm(w)] = F.get(norm(w), 0) + int(n)


def part(p):
    if not p or p in D or F.get(p, 0) >= 150 or p in SUFFIX or p in PREFIX:
        return True
    for s in SUFFIX:
        if p.endswith(s) and len(p) - len(s) >= 3 and (p[:-len(s)] in D or F.get(p[:-len(s)], 0) >= 300):
            return True
    return False


def known(w):
    w = norm(w)
    return w.replace(Z, "") in D or all(part(p) for p in w.split(Z))
