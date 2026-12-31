"""Reads the sheets of an Excel workbook (.xlsx, .xlsm) as text, like the CSV that Excel would save.

Plain Python, without QGIS or a library: colleagues have nothing to install. A workbook is a ZIP with one XML file for each
sheet and one with the texts of all sheets. A sheet can unpack to hundreds of megabytes, so it is read in pieces, and only the
columns that are asked for are taken apart.
"""
import array
import codecs
import datetime
import html
import os
import re
import zipfile
import zlib

from .turns import give_way

PIECE = 1 << 18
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
                for plain, other in items.findall(rest[:cut]):
                    if other:
                        plain = html.escape(_pieces_of_text(other.decode("utf-8", "replace")), False).encode("utf-8", "replace")
                    self.data += plain
                    self.ends.append(len(self.data))
                rest = rest[cut:]
                give_way()
                if not piece:
                    return
                yield f.tell() / whole

    def upto(self, last, tick=None):
        """Read on until text number `last` is there. None reads all."""
        while last is None or len(self.ends) - 1 <= last:
            done = next(self.reader, None)
            if done is None:
                return
            if tick is not None:
                tick(done, 1)

    def __getitem__(self, n):
        text = self.known.get(n)
        if text is None:
            if not 0 <= n < len(self.ends) - 1:
                return ""
            text = _plain(self.data[self.ends[n]:self.ends[n + 1]].decode("utf-8", "replace")).strip()
            if len(self.known) > 300000:
                self.known.clear()
            self.known[n] = text
        return text


class Workbook:
    """with Workbook(path) as book: book.sheets, book.head(name), book.rows(name)"""

    def __init__(self, path):
        self.path, self.name = path, os.path.basename(path)
        self.file = open(path, "rb")          # opened here, so that a locked file gives the usual error
        try:
            self._open()
        except (zipfile.BadZipFile, KeyError) as e:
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
        if isinstance(error, (zipfile.BadZipFile, zlib.error, EOFError, KeyError)):
            raise self.damaged(error) from error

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
            return self.texts[int(value)]
        if kind in (TEXT, ISO):
            value = _plain(value).strip()
            return re.sub(r"T00:00(:00)?(\.0+)?Z?$", "", value) if kind == ISO else value
        if kind == TRUTH:
            return "TRUE" if value.strip() == "1" else "FALSE"
        try:
            if kind == NUMBER:                # 0.10000000000000001 is 0.1, as Excel shows it
                return "%.15g" % float(value) if len(value) > 14 or "E" in value else value.strip()
            if kind == PERCENT:
                return "%.12g%%" % (float(value) * 100)
            day = datetime.datetime(1899, 12, 30) + datetime.timedelta(days=self.shift, seconds=round(float(value) * 86400) if kind == DATE else 0)
            return day.strftime("%Y-%m-%d" if day.time() == datetime.time() else "%Y-%m-%d %H:%M")
        except (ValueError, OverflowError):
            return value.strip()

    def _rows(self, sheet, columns=None, raw=False, tick=None, after=0):
        """(row number, {column: value}, columns with a formula that has no result) for each row with a value below row
        `after`. raw gives (kind, text) as the value, for a look at the first rows before the texts are read. Only
        there the row number is sure."""
        part = self.sheets[sheet]
        whole = self.zip.getinfo(part).file_size or 1
        kinds, places = {}, {}
        rest, cells, line, number_it = "", None, 0, True
        decode = codecs.getincrementaldecoder("utf-8")("replace").decode
        value_of, texts = self._value, self.texts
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
                    body = r"([^>]*?)(?:/>|>(?:<%sv>([^<]*)</%sv></%sc>|(.*?)</%sc>))" % (p, p, p, p)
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
                for n, xml in enumerate(parts):
                    if not n % 100:
                        give_way()
                    line += 1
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
                            value = texts[int(value)] if kind == SHARED else value_of(kind, value)
                            if value:
                                row[place] = value
                    if row or empty:
                        yield line, row, empty
                if not piece:
                    return

    def head(self, sheet, tick=None):
        """[(row number, [values])] of the first rows, without reading the rest."""
        found = []
        for line, row, _ in self._rows(sheet, raw=True):
            if row:
                found.append((line, row))
            if len(found) >= HEAD:
                break
        numbers = [int(v) for _, row in found for kind, v in row.values() if kind == SHARED]
        if numbers:
            self.texts.upto(max(numbers), tick)
        return [(line, [self._value(*row[c]) if c in row else "" for c in range(max(row) + 1)]) for line, row in found]

    def rows(self, sheet, after, columns=None, tick=None):
        """({column: value}, columns with a formula that has no result) for each row below row number `after`."""
        # the texts are a part of the work too
        self.texts.upto(None, tick and (lambda done, total: tick(0.3 * done, total)))
        for _, row, empty in self._rows(sheet, columns, False, tick and (lambda done, total: tick(0.3 * total + 0.7 * done, total)), after):
            yield row, empty
