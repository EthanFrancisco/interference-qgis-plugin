"""Suggests names from the layers for search terms that were not found. No QGIS imports.

Two kinds of slips are looked for: another dash, space or underscore (SITE 12 A for SITE-12A), and one wrong, missing,
extra or swapped letter in a whole name. A different number is a different site, so numbers have to be the same. Only
zeros in front of a number, and O typed for 0, may differ.
"""
import re

MAX_TERMS = 50            # terms to look up in one go, a longer list is more likely the wrong list
MAX_EACH = 3              # suggestions for one term
SHORTEST = 4              # letters and digits a term needs, shorter ones are close to everything
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"
NEWLINES = "\n\x1f"       # between rows, and between the columns of a row


class Squash(dict):
    """For str.translate: keeps letters and digits, in capitals, and what separates the values."""

    def __missing__(self, code):
        c = chr(code)
        self[code] = out = c if c in NEWLINES else c.upper() if c.isalnum() else None
        return out


SQUASH = Squash()


def squash(text):
    return text.translate(SQUASH)


def numbers(text):
    return [n.lstrip("0") for n in re.findall(r"\d+", text)]


def slips(name):
    """Every way to write this squashed name with one slip."""
    out = set()
    for n, c in enumerate(name):
        left, right = name[:n], name[n + 1:]
        if c == "0":
            out |= {left + "O" + right}
            if not left[-1:].isdigit():       # a zero in front
                out.add(left + right)
            continue
        if c.isdigit():
            if not left[-1:].isdigit():
                out |= {left + "0" * k + c + right for k in (1, 2, 3)}
            continue
        out.add(left + right)
        out |= {left + x + right for x in LETTERS}
        out |= {left + x + c + right for x in LETTERS}
        if c == "O":
            out.add(left + "0" + right)
        if right and not right[0].isdigit():
            out.add(left + right[0] + c + right[1:])
    if name and not name[-1].isdigit():
        out |= {name + x for x in LETTERS}
    out |= {name.replace("O", "0"), name.replace("0", "O")}
    out.discard(name)
    return out


def loose(name):
    """A pattern for this squashed name with anything that is not a letter or digit in between."""
    gap = r"[^\w\n\x1f]*_*[^\w\n\x1f]*"
    before = r"(?<!\d)" if name[0].isdigit() else ""
    after = r"(?!\d)" if name[-1].isdigit() else ""
    return re.compile(before + gap.join(re.escape(c) for c in name) + after, re.I)


def suggest(terms, blocks, column=None, whole=False):
    """Builder (it yields between the steps): returns {term: [names to try]}, only terms with an answer.

    blocks = [(ids, rows)] as the search reads them, column = position of the only column to look in, or None.
    whole: the name has to be the whole value, as in an exact search."""
    names, wanted, out = {}, {}, {}
    for t in terms[:MAX_TERMS]:
        s = squash(t.replace("\n", " "))
        if len(s) >= SHORTEST:
            names[t] = s
            for v in slips(s):
                wanted.setdefault(v, []).append(t)
            yield
    exact, close = {}, {}                     # term -> {name: how often}
    patterns = {t: loose(s) for t, s in names.items()}
    same = {}
    for t, s in names.items():
        same.setdefault(s, []).append(t)
    if not names:
        return out
    for ids, rows in blocks:
        text = "\n".join(rows if column is None else [r.split("\x1f")[column] for r in rows])
        flat = squash(text)
        values = set(re.split("[\n\x1f]", flat))
        hits = wanted.keys() & values
        full = same.keys() & values
        if hits or full:
            for raw, v in zip(re.split("[\n\x1f]", text), re.split("[\n\x1f]", flat)):
                if v in hits or v in full:
                    for kept, found in ((close, wanted.get(v, ())), (exact, same.get(v, ()))):
                        for t in found:
                            if kept is exact or numbers(v.replace("O", "0")) == numbers(names[t].replace("O", "0")):
                                n = kept.setdefault(t, {})
                                n[raw.strip()] = n.get(raw.strip(), 0) + 1
        if not whole:
            for t, s in names.items():
                if t not in exact and s in flat:
                    m = patterns[t].search(text)
                    if m:                     # part of a longer value
                        exact[t] = {m.group(0).strip(): 1}
        yield
    for t in names:
        found = exact.get(t) or close.get(t) or {}
        found = {n: k for n, k in found.items() if n.lower() != t.lower()}
        if found:
            out[t] = sorted(found, key=lambda n: (-found[n], n))[:MAX_EACH]
    return out
