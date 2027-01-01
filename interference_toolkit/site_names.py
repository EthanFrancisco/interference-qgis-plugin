"""The names of the sites in the masterlist and the PLAID of each, to find the PLAID of a site that someone wrote down.

People write a name in more than one way: first it is compared as it is, then without spaces and signs, then as a part of
a longer text. Two sites that fit as well as each other give no answer but a remark: a wrong PLAID is worse than none."""
import difflib
import re
from collections import namedtuple

from .turns import in_turns

Found = namedtuple("Found", "plaid site remark")
NOTHING = Found("", "", "")
SPLIT = re.compile(r"[,;/|&+\n]+")
PIECES = re.compile(r"[:()\[\]_]+|\s-+\s|-")
WORDS = re.compile(r"[^\W_]+")
EMPTY = {"", "0", "na", "ref", "value", "name", "none", "null", "nan", "nil", "tbd", "tba", "tbc", "nodata", "unknown"}      # cells that say there is no PLAID
MOST_WORDS = 8                                # of a name inside a longer text


def exact(text):
    return " ".join(str(text or "").replace("_", " ").split()).lower()


def loose(text):
    return "".join(WORDS.findall(str(text or ""))).lower()


def parts(text):
    """The sites in a cell: the whole text first, a name can have a comma."""
    text = str(text or "").strip()
    return list(dict.fromkeys(w.strip() for w in [text] + SPLIT.split(text) if w.strip()))


def letters(header):
    return re.sub(r"[^a-z]", "", str(header or "").lower())


def plaid_column(headers, chosen=""):
    """The header with the PLAID, also in "PLA ID (new)" or "Site PLAID". The shortest one says it best."""
    if chosen in headers:
        return chosen
    fits = [h for h in headers if "plaid" in letters(h)]
    return min(fits, key=lambda h: (len(letters(h)), headers.index(h))) if fits else None


def name_columns(headers, bcf=None):
    """The headers with a name of the site."""
    def fits(h):
        text = letters(h)
        return text in ("site", "sitename", "bcf", "bcfname") or "site" in text and "name" in text and "plaid" not in text
    return list(dict.fromkeys([bcf] * bool(bcf) + [h for h in headers if fits(h)]))[:4]


def read(rows, plaid, names):
    """[(name, PLAID, site)] of the rows of a masterlist. names = its columns with a name, the site's own name is the last."""
    out = {}
    if plaid is None:
        return []
    for r in in_turns(rows):
        value = " ".join(str(r.get(plaid) or "").split())
        if loose(value) not in EMPTY:
            found = [" ".join(str(r.get(n) or "").split()) for n in names]
            site = next((x for x in reversed(found) if x), "")
            for name in found:
                if name:
                    out.setdefault((name, value, site))
    return list(out)


class SiteNames:
    def __init__(self, rows):
        """rows = what read() gives."""
        self.exact, self.loose, self.plaids, written = {}, {}, {}, {}
        for name, plaid, site in in_turns(rows):
            plaid = written.setdefault(plaid.lower(), plaid)       # "ab12" and "AB12" are one PLAID
            self.exact.setdefault(exact(name), {}).setdefault(plaid, site)
            self.loose.setdefault(loose(name), {}).setdefault(plaid, site)
            self.plaids.setdefault(loose(plaid), {}).setdefault(plaid, site)
        for kept in (self.exact, self.loose, self.plaids):
            kept.pop("", None)

    def same(self, text):
        """{PLAID: site} of the sites with exactly this name, else with the same letters and digits."""
        return self.exact.get(exact(text)) or self.loose.get(loose(text)) or {}

    def inside(self, text):
        """{PLAID: site} of the longest name in a longer text, such as "T1 - NAME (old)"."""
        words = [w.lower() for w in WORDS.findall(str(text or ""))]
        for long in range(min(MOST_WORDS, len(words)), 0, -1):
            found = {}
            for at in range(len(words) - long + 1):
                name = "".join(words[at:at + long])
                if len(name) >= 4 and not name.isdigit():
                    found.update(self.loose.get(name) or self.plaids.get(name) or {})
            if found:
                return found
        return {}

    def piece(self, text):
        """{PLAID: site} of the pieces between signs, as in "T1 - NAME" or "BCF: NAME". Any other piece may be the rest of a
        name, like "NAME - 2" or "NAME - NORTH", so then this gives nothing."""
        found, pieces = {}, [x for x in PIECES.split(str(text or "")) if loose(x)]
        for piece in pieces:
            word = loose(piece)
            fits = (self.same(piece) or self.plaids.get(word) or {}) if len(word) >= 4 else {}
            if not fits and (found or len(word) > 3 or word.isdigit()):
                return {}
            found.update(fits)
        return found if len(pieces) > 1 else {}

    def knows(self, text):
        return bool(self.same(text) or self.plaids.get(loose(text)) or self.inside(text))

    def find(self, text):
        found = self.same(text) or self.plaids.get(loose(text)) or self.piece(text)
        if len(found) == 1:
            (plaid, site), = found.items()
            return Found(plaid, site, "")
        if found:
            return Found("", "", "%s has more than one PLAID in the masterlist: %s" % (text, ", ".join(sorted(found)[:4])))
        found = self.inside(text)             # "NAME NORTH" can be another site than "NAME", so only a remark
        if found:
            return Found("", "", "%s is not in the masterlist. Is it %s?" % (text, " or ".join(sorted(set(found.values()))[:3])))
        return NOTHING

    def like(self, text):
        """The name that looks most like this one, for a remark. Never use its PLAID without asking."""
        word = loose(text)
        some = [n for n in self.loose if n[:2] == word[:2]] if len(word) > 3 else []
        near = difflib.get_close_matches(word, some[:5000], 1, 0.8)
        return next(iter(self.loose[near[0]].values())) if near else ""
