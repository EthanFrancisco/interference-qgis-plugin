"""Reads the sheets of an Excel workbook (.xlsx, .xlsm) as text, like the CSV that Excel would save.

Plain Python, without QGIS or a library: colleagues have nothing to install. A workbook is a ZIP with one XML file for each
sheet and one with the texts of all sheets. A sheet can unpack to hundreds of megabytes, so it is read in pieces, and only the
columns that are asked for are taken apart.
"""
import array
import codecs
import datetime
import html
import itertools
import json
import lzma
import os
import re
import struct
import threading
import zipfile
import zlib

from .turns import give_way

PIECE = 1 << 18
LONG = 16                                     # a number of 15 digits has a point too
HEAD = 25                                     # rows in which the column names are searched
KINDS = "Excel or CSV files (*.xlsx *.xlsm *.xlsb *.xls *.csv *.txt);;All files (*)"      # for a file dialog
BUILT_IN = {9: "0%", 10: "0.00%", **{n: "yyyy-mm-dd" for n in (14, 15, 16, 17, 22, *range(27, 37), *range(50, 59))}}
NUMBER, SHARED, TEXT, DATE, PERCENT, TRUTH, ISO = range(7)


def is_workbook(path):
    """True for a ZIP or an old Office file. Any other file is read as text."""
    with open(path, "rb") as f:
        return f.read(4) in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0")


def _attributes(text):
    return {k.rpartition(":")[2]: html.unescape(a or b) for k, a, b in re.findall(r"([\w:.-]+)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", text)}


def _tags(xml, name):
    """The attributes of each <name ...> in a small XML file, whatever its prefix is."""
    return [_attributes(a) for a in re.findall(r"<(?:\w+:)?%s\b([^>]*)>" % name, xml)]


def _plain(text):
    """The text of an XML value."""
    if "&" in text:
        text = html.unescape(text)
    if "_x" in text:
        text = re.sub(r"_x([0-9A-Fa-f]{4})_", lambda m: chr(int(m.group(1), 16)), text)
    return text


def _pieces_of_text(xml):
    """The text of an item with several parts, such as one with a bold word. Hints on how to say it (rPh) are left out."""
    xml = re.sub(r"<(\w+:)?rPh\b.*?</(\w+:)?rPh>", "", xml, flags=re.S)
    parts = re.findall(r"<(?:\w+:)?t(?:\s[^>]*)?(?<!/)>(.*?)</(?:\w+:)?t>", xml, flags=re.S)
    return "".join(p[9:-3] if p.startswith("<![CDATA[") else _plain(p) for p in parts)


def _kind_of_format(code):
    """DATE, PERCENT or NUMBER for a number format such as 'dd-mmm' or '0.0%'."""
    code = re.sub(r'"[^"]*"|\[[^\]]*\]|\\.|_.|\*.', "", code).split(";")[0].lower()
    if code.strip() == "general":
        return NUMBER
    return PERCENT if "%" in code else DATE if "d" in code or "y" in code else NUMBER


def _column(letters):
    n = 0
    for c in letters:
        n = n * 26 + ord(c) - 64
    return n - 1


def _letters(n):
    text, n = "", n + 1
    while n:
        n, rest = divmod(n - 1, 26)
        text = chr(65 + rest) + text
    return text


class Texts:
    """The texts that all sheets share. There can be millions, so they stay packed until one is asked for."""

    def __init__(self, book, part):
        self.data, self.ends, self.known = bytearray(), array.array("Q", [0]), {}
        self.all = None                       # the same as data, once everything is read
        self.reader = self.read(book, part) if part else iter(())

    def read(self, book, part):
        rest, items, whole = b"", None, book.zip.getinfo(part).file_size or 1
        with book.zip.open(part) as f:
            while True:
                piece = f.read(PIECE)
                if items is None:
                    found = re.search(rb"<(\w+:)?sst\b", piece)
                    p = (found and found.group(1)) or b""
                    end = b"</" + p + b"si>"
                    # a plain text, or anything else that an item can hold
                    items = re.compile(rb"<%ssi(?:/>|>(?:<%st(?: [^>]*)?>([^<]*)</%st>|(.*?))</%ssi>)" % (p, p, p, p), re.S)
                rest += piece
                cut = rest.rfind(end) + len(end) if end in rest else 0
                plain = [html.escape(_pieces_of_text(other.decode("utf-8", "replace")), False).encode("utf-8", "replace") if other else text
                         for text, other in items.findall(rest[:cut])]
                self.ends.extend(itertools.islice(itertools.accumulate(map(len, plain), initial=len(self.data)), 1, None))
                self.data += b"".join(plain)
                rest = rest[cut:]
                give_way()
                if not piece:
                    return
                yield f.tell() / whole

    def upto(self, last, tick=None):
        """Read on until text number `last` is there. None reads all."""
        while self.all is None and (last is None or len(self.ends) - 1 <= last):
            done = next(self.reader, None)
            if done is None:
                # one letter for each byte: a piece of it is taken much quicker than from bytes
                self.all, self.data = self.data.decode("latin-1"), bytearray()
                return
            if tick is not None:
                tick(done, 1)

    def __getitem__(self, key):
        """The text for a number as it is written in the cell."""
        text = self.known.get(key)
        if text is None:
            n = int(key)
            if not 0 <= n < len(self.ends) - 1:
                return ""
            if self.all is None:
                text = self.data[self.ends[n]:self.ends[n + 1]].decode("utf-8", "replace")
            else:
                text = self.all[self.ends[n]:self.ends[n + 1]]
                if not text.isascii():
                    text = text.encode("latin-1").decode("utf-8", "replace")
            text = _plain(text).strip() if "&" in text or "_x" in text else text.strip()
            if len(self.known) > 300000:
                self.known.clear()
            self.known[key] = text
        return text


# what Python says about a broken ZIP. NotImplementedError and RuntimeError: a damaged line claims a newer ZIP version or a password
DAMAGE = (zipfile.BadZipFile, zlib.error, lzma.LZMAError, EOFError, KeyError, NotImplementedError, RuntimeError, UnicodeDecodeError, struct.error)


class Workbook:
    """with Workbook(path) as book: book.sheets, book.head(name), book.rows(name)"""

    def __init__(self, path):
        self.path, self.name = path, os.path.basename(path)
        self.file = open(path, "rb")          # opened here, so that a locked file gives the usual error
        try:
            self._open()
        except DAMAGE as e:
            self.file.close()
            raise self.damaged(e)
        except Exception:
            self.file.close()
            raise

    def __enter__(self):
        return self

    def __exit__(self, kind, error, trace):
        self.zip.close()
        self.file.close()
        if isinstance(error, DAMAGE):
            raise self.damaged(error) from error

    def sign(self):
        """The checksum and size of every part, without unpacking anything."""
        return sorted([i.filename, i.CRC, i.file_size] for i in self.zip.infolist())

    def damaged(self, error):
        return ValueError("%s is damaged or was not copied completely. Copy or download it again, or open it in Excel and save it again."
                          % self.name)

    def _open(self):
        if self.file.read(4) == b"\xd0\xcf\x11\xe0":
            self.file.seek(0)
            while True:
                piece = self.file.read(1 << 20)
                if not piece:
                    raise ValueError("%s is in the old Excel format (.xls). Open it in Excel, choose Save As, and save it as "
                                     "Excel Workbook (.xlsx)." % self.name)
                if "EncryptedPackage".encode("utf-16-le") in piece:
                    raise ValueError("%s is protected with a password or a label. Open it in Excel and save a copy without "
                                     "protection." % self.name)
        self.zip = zipfile.ZipFile(self.file)
        names = {n.lower().replace("\\", "/"): n for n in self.zip.namelist()}
        if "xl/workbook.bin" in names:
            raise ValueError("%s is an Excel Binary Workbook (.xlsb). Open it in Excel, choose Save As, and save it as "
                             "Excel Workbook (.xlsx)." % self.name)
        start = next((n for n in names if re.fullmatch(r"xl/workbook\d*\.xml", n)), None)
        if start is None:
            raise ValueError("%s is not an Excel workbook. Choose an Excel (.xlsx) or CSV file." % self.name)

        def text(part):
            return self.zip.read(names[part]).decode("utf-8-sig", "replace") if part in names else ""
        links, shared, styles = {}, None, None
        for link in _tags(text("xl/_rels/%s.rels" % start[3:]), "Relationship"):
            target = link.get("Target", "").replace("\\", "/")
            part = names.get(os.path.normpath(target[1:] if target.startswith("/") else "xl/" + target).replace("\\", "/").lower())
            links[link.get("Id")] = part
            kind = link.get("Type", "").rpartition("/")[2]
            if kind == "sharedStrings":
                shared = part
            elif kind == "styles" and part:
                styles = part
        xml = text(start)
        self.shift = 1462 if any(p.get("date1904") in ("1", "true") for p in _tags(xml, "workbookPr")) else 0
        self.sheets, self.hidden = {}, set()  # name: part of the ZIP
        for s in _tags(xml, "sheet"):
            part = links.get(s.get("id"))
            if part and "/worksheets/" in "/" + part.lower():       # not a sheet that is only a chart
                self.sheets[s.get("name", "")] = part
                if s.get("state", "visible") != "visible":
                    self.hidden.add(s.get("name", ""))
        if not self.sheets:
            raise ValueError("%s has no sheet with cells." % self.name)
        xml = self.zip.read(styles).decode("utf-8", "replace") if styles else ""
        codes = dict(BUILT_IN)
        codes.update((int(f["numFmtId"]), f.get("formatCode", "")) for f in _tags(xml, "numFmt") if f.get("numFmtId", "").isdigit())
        used = re.search(r"<(?:\w+:)?cellXfs\b.*?</(?:\w+:)?cellXfs>", xml, re.S)
        self.styles = [_kind_of_format(codes.get(int(x.get("numFmtId") or 0), "")) for x in _tags(used.group(0), "xf")] if used else []
        self.texts = Texts(self, shared)

    # ---------- cells ----------
    def _kind(self, attributes):
        """How a cell is written, from its attributes without the place."""
        a = _attributes(attributes)
        kind = {"s": SHARED, "str": TEXT, "inlineStr": TEXT, "e": TEXT, "b": TRUTH, "d": ISO}.get(a.get("t"), NUMBER)
        style = int(a["s"]) if a.get("s", "").isdigit() else 0
        return self.styles[style] if kind == NUMBER and style < len(self.styles) else kind

    def _value(self, kind, value):
        if kind == SHARED:
            return self.texts[value]
        if kind in (TEXT, ISO):
            value = _plain(value).strip()
            return re.sub(r"T00:00(:00)?(\.0+)?Z?$", "", value) if kind == ISO else value
        if kind == TRUTH:
            return "TRUE" if value.strip() == "1" else "FALSE"
        try:
            if kind == NUMBER:                # 0.10000000000000001 is 0.1, as Excel shows it
                return "%.15g" % float(value) if len(value) > LONG or "E" in value else value.strip()
            if kind == PERCENT:
                return "%.12g%%" % (float(value) * 100)
            day = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=self.shift, seconds=round(float(value) * 86400) if kind == DATE else 0)
            return day.strftime("%Y-%m-%d" if day.time() == datetime.time() else "%Y-%m-%d %H:%M")
        except (ValueError, OverflowError):
            return value.strip()

    def _quick(self, p, parts, names):
        """(match, names, kinds): a pattern for a whole row like most of these, with a group for each column to read.
        Going through the cells one by one in Python takes several times longer. A row with anything else in it, such as a
        text in a column of numbers, does not match and is read cell by cell."""
        seen = {}                             # column: {attributes: how often}
        for xml in parts[::max(1, len(parts) // 200)]:
            for letters, attributes in re.findall(r'<%sc r="([A-Z]+)\d+"([^>]*?)/?>' % p, xml):
                times = seen.setdefault(letters, {})
                times[attributes] = times.get(attributes, 0) + 1
        pattern, titles, kinds = [r"\s*<%srow\b[^>]*>" % p], [], []
        last = max((c for c in map(_column, seen) if c in names), default=-1)
        for letters in map(_letters, range(last + 1)):
            if letters not in seen:
                continue
            head = r'(?:<%sc r="%s\d+"' % (p, letters)
            formula = "(?:<%sf[^>]*/>|<%sf[^>]*>[^<]*</%sf>)?" % (p, p, p)
            name = names.get(_column(letters))
            if name is None:
                pattern.append(head + r"[^>]*>(?:%s<%sv>[^<]*</%sv></%sc>)?)?" % (formula, p, p, p))
                continue
            by_kind = {}
            for attributes, times in seen[letters].items():
                by_kind.setdefault(self._kind(attributes), []).append((times, attributes))
            kind = max(by_kind, key=lambda k: sum(t for t, _ in by_kind[k]))
            styles = "|".join(re.escape(a) for _, a in sorted(by_kind[kind], reverse=True)[:12])
            pattern.append(head + r"(?:%s)(?:/>|>%s<%sv>([^<]*)</%sv></%sc>))?" % (styles, formula, p, p, p))
            titles.append(name)
            kinds.append(kind)
        # what comes after the last column to read does not matter, but none of the columns before it may be left over
        rest = r'(?!\s*<%sc r="(?:%s)\d)' % (p, "|".join(map(_letters, range(last + 1))) or "-")
        return re.compile("".join(pattern) + rest).match, titles, kinds

    def _together(self, matches, titles, kinds, same):
        """The rows of these matches as {name: value}, worked out column by column."""
        columns = list(zip(*[m.groups("") for m in matches if m is not None]))
        known, texts = self.texts.known, self.texts
        for i, kind in enumerate(kinds if columns else ()):
            values = columns[i]
            if kind == SHARED:
                columns[i] = [v and (known.get(v) or texts[v]) for v in values]
            elif kind != NUMBER:
                columns[i] = [v and self._value(kind, v) for v in values]
            else:
                longest = max(map(len, values))
                if longest > LONG or "E" in "".join(values):
                    try:
                        values = ["%.15g" % float(v) if len(v) > LONG or "E" in v else v for v in values]
                    except ValueError:
                        values = [self._value(kind, v) for v in values]
                # one copy of each short number. Longer ones are hardly ever there twice, and looking takes time
                columns[i] = map(same.setdefault, values, values) if longest < 8 else values
        if not titles:
            return [{} for m in matches if m is not None]
        rows = []
        for values in zip(*columns):
            row = dict(zip(titles, values))
            rows.append({k: v for k, v in row.items() if v} if "" in values else row)
        return rows

    def _rows(self, sheet, names=None, tick=None, after=0):
        """(row number, {name: value}, names of columns with a formula that has no result) for each row with a value below
        row `after`. names = {column: name} of the columns to read. Without them it is a raw look at the first rows, before
        the texts are read: {column: (kind, text)}. Only there the row number is sure."""
        raw, columns = names is None, names
        part = self.sheets[sheet]
        whole = self.zip.getinfo(part).file_size or 1
        kinds, places, same = {}, {}, {}      # same: one copy of each number, many are there more than once
        quick = None
        rest, cells, line, number_it = "", None, 0, True
        decode = codecs.getincrementaldecoder("utf-8")("replace").decode
        value_of = self._value
        with self.zip.open(part) as f:
            while True:
                piece = f.read(PIECE)
                rest += decode(piece, not piece)
                if cells is None:
                    found = re.search(r"<(\w+:)?worksheet\b", rest)
                    if not found and piece:
                        continue
                    p = (found and found.group(1)) or ""
                    end = "</%srow>" % p
                    if end not in rest and piece:
                        continue
                    row_tag = re.compile(r"<%srow\b([^>]*)>" % p)
                    body = r"([^>]*?)(?:/>|>(?:(?:<%sf[^>]*/>|<%sf[^>]*>[^<]*</%sf>)?<%sv>([^<]*)</%sv></%sc>|(.*?)</%sc>))" % ((p,) * 7)
                    # some programs leave out the place of a cell, or write it after the style: slower, cell by cell
                    first = rest[:rest.rfind(end)]
                    every = len(re.findall(r"<%sc[\s>/]" % p, first))
                    exact = every == len(re.findall(r'<%sc r="[A-Z]+\d+"' % p, first))
                    if exact:
                        want = "[A-Z]+" if columns is None else "|".join(_letters(c) for c in sorted(columns)) or "-"
                        cells = re.compile(r'<%sc r="(%s)\d+"' % (p, want) + body, re.S)
                    else:
                        cells = re.compile(r"<%sc()(?=[\s>/])" % p + body, re.S)
                    other = re.compile(r"<%sv(?:\s[^>]*)?>(.*?)</%sv>" % (p, p), re.S)
                parts = rest.split(end)
                rest = parts.pop()            # the start of a row that is not complete yet
                if tick is not None:
                    tick(f.tell(), whole)
                usual = []                    # the rows that look like most rows, taken apart together
                if exact and not raw and not number_it and parts:
                    if quick is None:
                        quick = self._quick(p, parts, names)
                    matches = [quick[0](xml) for xml in parts]
                    usual = self._together(matches, *quick[1:], same)
                    if len(usual) < 0.7 * len(parts):       # other rows from here on
                        quick = None
                    usual = iter(usual)
                else:
                    matches = itertools.repeat(None)
                for n, (xml, match) in enumerate(zip(parts, matches)):
                    if not n % 100:
                        give_way()
                    line += 1
                    if match is not None:
                        row = next(usual)
                        if row:
                            yield line, row, None
                        continue
                    if number_it:             # takes time, so only until the names are found
                        tags = row_tag.findall(xml)
                        number = _attributes(tags[-1]).get("r", "") if tags else ""
                        line = int(number) if number.isdigit() else line
                        if line <= after:
                            continue
                        number_it = raw
                    row, empty, place = {}, None, -1
                    for letters, attributes, value, more in cells.findall(xml):
                        if exact:
                            place = places.get(letters)
                            if place is None:
                                place = places[letters] = _column(letters)
                        else:
                            at = re.search(r"""\br=["']([A-Z]+)\d+["']""", attributes)
                            place = _column(at.group(1)) if at else place + 1
                            attributes = attributes.replace(at.group(0), "") if at else attributes
                            if columns is not None and place not in columns:
                                continue
                        kind = kinds.get(attributes)
                        if kind is None:
                            kind = kinds[attributes] = self._kind(attributes)
                        if more:
                            v = other.search(more)
                            if v:
                                value = v.group(1)
                            elif "is>" in more:
                                value = html.escape(_pieces_of_text(more), False)
                            elif "<%sf" % p in more:
                                empty = (empty or []) + [place]
                        if value:
                            if raw:
                                row[place] = kind, value
                                continue
                            value = value_of(kind, value)
                            if value:
                                row[place] = value
                    if row or empty:
                        if not raw:
                            row, empty = {names[c]: v for c, v in row.items()}, [names[c] for c in empty or ()]
                        yield line, row, empty
                if not piece:
                    return

    def head(self, sheet, tick=None):
        """[(row number, [values])] of the first rows, without reading the rest."""
        found = []
        for line, row, _ in self._rows(sheet):
            if row:
                found.append((line, row))
            if len(found) >= HEAD:
                break
        numbers = [int(v) for _, row in found for kind, v in row.values() if kind == SHARED]
        if numbers:
            self.texts.upto(max(numbers), tick)
        return [(line, [self._value(*row[c]) if c in row else "" for c in range(max(row) + 1)]) for line, row in found]

    def rows(self, sheet, after, names, tick=None):
        """({name: value}, names of columns with a formula that has no result) for each row below row number `after`."""
        # the texts are a part of the work too
        self.texts.upto(None, tick and (lambda done, total: tick(0.3 * done, total)))
        for _, row, empty in self._rows(sheet, names, tick and (lambda done, total: tick(0.3 * total + 0.7 * done, total)), after):
            yield row, empty


class Kept:
    """The rows of the last workbook of a kind, kept in a file, so that the same workbook opens quicker the next time.

    `sign` says exactly what was read. It holds the checksums of everything in the workbook, so a workbook that was changed is
    always read again, also when its name, size and date stayed the same."""
    ROWS = 2000

    def __init__(self, path, sign):
        self.path, self.sign = path, json.dumps(sign)

    def read(self, tick=None):
        """(facts, parts of the rows), or None when this workbook was not the last one. A part is a list of values for each
        column. When something is wrong with the file, parts are missing."""
        try:
            whole = os.path.getsize(self.path)
            f = open(self.path, encoding="ascii")
        except OSError:
            return None                       # not there yet
        try:
            facts = json.loads(f.readline()) if f.readline().rstrip("\n") == self.sign else None
            if not {"headers", "names", "count", "skipped", "above"} <= set(facts or ()):
                f.close()
                return None
        except (OSError, ValueError, TypeError):
            f.close()
            return None

        def parts():
            done = 0
            with f:
                for line in f:
                    yield json.loads(line)
                    done += len(line)
                    give_way()
                    if tick is not None:
                        tick(done, whole)
        return facts, parts()

    def write(self, facts, names, rows, tick=None):
        new = "%s.%d.%d.new" % (self.path, os.getpid(), threading.get_ident())
        try:
            os.makedirs(os.path.dirname(self.path), exist_ok=True)
            with open(new, "w", encoding="ascii") as f:
                f.write(self.sign + "\n" + json.dumps(dict(facts, names=names, count=len(rows))) + "\n")
                for n in range(0, len(rows), self.ROWS):
                    part = rows[n:n + self.ROWS]
                    f.write(json.dumps(list(zip(*[r.all() for r in part]))) + "\n")
                    give_way()
                    if tick is not None:
                        tick(n, len(rows))
            os.replace(new, self.path)
        except OSError:                       # a full disk, or a second QGIS that has it open: it only saves time
            pass
        finally:
            if os.path.exists(new):
                try:
                    os.remove(new)
                except OSError:
                    pass
