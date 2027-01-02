"""Matching and wedge logic for the RFI wedge tool.

Pure Python, no QGIS imports, so it can be tested outside QGIS.
"""
import codecs
import csv
import datetime
import functools
import itertools
import json
import math
import os
import re
import statistics
from collections import Counter

from ... import site_names
from ...history import code, pack
from ...rows import Rows
from ...territory import Area, parse, split_place
from ...turns import empty, in_turns
from ...workbook import Kept, Workbook, is_workbook

DEFAULT_COLS = {
    "w_cell": "CellName_NORFS",
    "w_days": "Days >-105",
    "w_bcf": "BCF Name",
    "w_town": "Town",
    "w_territory": "TERR.PROV.TOWN",
    "w_area": "Territory",                  # says T1 to T5
    "w_remarks": "Remarks",
    "m_key1": "Transceiver Name",
    "m_key2": "Cell Name",
    "m_key3": "Valid Cell Name",
    "m_key4": "U2000 Cell Name w/o 4RFS",
    "m_band": "LTE Band",
    "m_azimuth": "Azimuth",
    "m_coverage": "Coverage Type",
    "m_lat": "Latitude",
    "m_lon": "Longitude",
}

# Everything below is fixed on purpose: it is exactly what the Model Designer model does.
DEFAULT_SETTINGS = {"min_days": 4}          # the model's only parameter besides the two files
RADIUS_DEG = 0.00065                        # wedge_buffer(..., 0.00065, 0) in EPSG:4326 (about 72 m)
OUTDOOR = "outdoor"                         # lower(trim("Coverage Type")) = 'outdoor'
WIDTH_STD, WIDTH_TWIN, WIDTH_QUAD = 60.0, 35.0, 20.0     # Beam width step of the model

ATTR_HEADERS = [
    "BCF Name", "Town", "Territory", "Cell Name", "Cell name w/out 4RFS",
    "Band", "Days >-105", "Remarks", "Coverage Type", "Azimuth",
    "Latitude", "Longitude", "Vendor",
]

BEAM_STD = "Standard"
BEAM_TWIN = "Twin (L/R)"
BEAM_QUAD = "Quad (LC/RC)"

TAG_RE = re.compile(r"-[LR]C?(\d+)$")
NON_ALNUM_RE = re.compile(r"[^A-Z0-9]")
QUAD_RE = re.compile(r"-[LR]C\d+$")
TWIN_RE = re.compile(r"-[LR]\d+$")


PLAID = {"column": ""}                      # the masterlist column that someone chose for it
MASTER = [DEFAULT_COLS["m_lat"], DEFAULT_COLS["m_lon"], DEFAULT_COLS["m_coverage"]]     # every masterlist has these


def set_plaid(name):
    """The masterlist column with the PLAID, when it is not the one that has PLAID in its name."""
    PLAID["column"] = name or ""


def master_columns(headers):
    """keep= of read_table() for a masterlist: what the tools use, the PLAID and the names of the sites."""
    return list(DEFAULT_COLS.values()) + [site_names.plaid_column(headers, PLAID["column"])] + site_names.name_columns(headers)


def file_sign(path):
    """Tells if the masterlist is still the same file, '' when it is not there."""
    try:
        at = os.stat(path)
    except OSError:
        return ""
    return json.dumps([path, at.st_size, int(at.st_mtime), PLAID["column"]])


def read_sites(master):
    """The names and the PLAID of each site of a masterlist, see site_names.read()."""
    return site_names.read(master.rows, site_names.plaid_column(master.headers, PLAID["column"]),
                           site_names.name_columns(master.headers, master.col(DEFAULT_COLS["w_bcf"])))


def _norm_header(h):
    return re.sub(r"\s+", " ", str(h).strip()).lower()


def _loose(h):
    """The same without spaces and signs, so "Days > -105" is "Days >-105" and "Cell_Name" is "Cell Name"."""
    return re.sub(r"[^a-z0-9<>=]", "", re.sub(r"(?<=[<>=])\s*-\s*(?=\d)", "minus", str(h).lower()))


class Table:
    def __init__(self, headers, rows):
        self.headers = headers
        self.rows = rows
        self.above = []                       # the line above the headers, if there is one
        self.sheet = ""                       # the sheet of a workbook
        self._map = {}
        for h in headers:
            self._map.setdefault(_norm_header(h), h)
        self._loose = {}
        for h in headers:
            self._loose.setdefault(_loose(h), h)

    def col(self, wanted):
        """Return the real header matching `wanted` (ignores case, spaces and signs)."""
        if not wanted:
            return None
        return self._map.get(_norm_header(wanted)) or self._loose.get(_loose(wanted))


def look_at(path):
    """(encoding, number of lines) of a text file, read in pieces so that a big file does not fill the memory."""
    decoder, lines, first = codecs.getincrementaldecoder("utf-8")(), 0, True
    encoding = "utf-8-sig"
    with open(path, "rb") as f:
        while True:
            part = f.read(1 << 20)
            if first:
                if part.startswith((b"\xff\xfe", b"\xfe\xff")):
                    encoding = "utf-16"           # "Unicode Text" of Excel
                first = False
            lines += part.count(b"\n")
            if encoding == "utf-8-sig":
                try:
                    decoder.decode(part, not part)
                except UnicodeDecodeError:
                    encoding = "cp1252"           # what Excel for Windows writes
            if not part:
                return encoding, lines


def _split_line(line, delim):
    try:
        return next(csv.reader([line], delimiter=delim))
    except (StopIteration, csv.Error):
        return []


def find_header(lines, wanted, scan=25):
    """Index of the header line. With `wanted` it is the first line that holds all those names, so extra
    lines above the header (the 'header lines to discard' of the delimited text dialog) are skipped."""
    want = {_loose(w) for w in (wanted or []) if w}
    if want:
        for idx, line in enumerate(lines[:scan]):
            for delim in (",", ";", "\t"):
                if want <= {_loose(c) for c in _split_line(line, delim)}:
                    return idx
    for idx, line in enumerate(lines[:scan]):      # no match: first line that looks like a table row
        if line.strip() and max(line.count(d) for d in ",;\t") >= 2:
            return idx
    return 0


def _different(headers):
    """When a header is there twice, the first column keeps the name and the next one is "name (2)"."""
    headers = [(h or "").strip() or "field_%d" % (i + 1) for i, h in enumerate(headers)]
    seen = set()
    for i, h in enumerate(headers):
        n, name = 2, h
        while name in seen:
            n, name = n + 1, "%s (%d)" % (h, n)
        seen.add(name)
        headers[i] = name
    return headers


# ---- Excel workbooks ----

KEPT_VERSION = 1                              # one more when a cell is read in another way than before

def _head_of(book, sheet, want, tick=None):
    """(first rows of a sheet, position of the row with these column names or None)"""
    head = book.head(sheet, tick)
    return head, next((i for i, (_, row) in enumerate(head) if want <= {_loose(c) for c in row}), None)


def sheets_that_fit(path, wanted, tick=None):
    """{name: column names} of the sheets that have these columns. Hidden sheets only count when no other sheet fits.
    None for a CSV file, which has no sheets."""
    if not is_workbook(path):
        return None
    want, fits = {_loose(w) for w in wanted}, {}
    with Workbook(path) as book:
        for name in book.sheets:
            head, at = _head_of(book, name, want, tick)
            if at is not None:
                fits[name] = head[at][1]
        shown = {n: h for n, h in fits.items() if n not in book.hidden}
    return shown or fits


def newest_day(headers):
    """The last day of the first full week in these column names, or None. Tells two weekly sheets apart."""
    dated = [h for h in _different(headers) if DATE_RE.search(h)]
    for n in range(len(dated) - 6):
        days = header_dates(dated[n:n + 7])
        if days:
            return max(days)
    return None


def looked_at(table):
    """The columns of a weekly file that are asked for in each row. A file can hold all KPIs of a week, and nobody asks for those."""
    levels = level_columns(table, table.col(DEFAULT_COLS["w_days"]))
    return {table.col(name) for name in DEFAULT_COLS.values()} | set(levels) | set(health_columns(table, levels))


def _read_sheet(path, wanted, tick, keep, sheet, kept=None):
    file, want = os.path.basename(path), {_loose(w) for w in (wanted or []) if w}
    if sheet is None:
        fits = list(sheets_that_fit(path, wanted or [], tick))
        if len(fits) > 1:
            raise ValueError("%s has %d sheets with these columns: %s. Run it in the block diagram of Wedges once and choose the sheet there."
                             % (file, len(fits), ", ".join(fits)))
        sheet = fits[0] if fits else None
    with Workbook(path) as book:
        if sheet is None:
            if len(book.sheets) > 1:
                raise ValueError("No sheet of %s has the columns %s. Is it the right file, or was a column renamed? Its sheets are: %s"
                                 % (file, " and ".join("'%s'" % w for w in wanted or []), ", ".join(list(book.sheets)[:15])))
            sheet = next(iter(book.sheets))
        elif sheet not in book.sheets:
            raise ValueError("%s has no sheet '%s' any more. Choose the file again." % (file, sheet))
        store = Kept(kept, [KEPT_VERSION, book.sign(), sheet, sorted(want), "%s %s" % (keep.__name__, PLAID["column"]) if callable(keep) else sorted(keep) if keep is not None else None]) if kept else None
        known = store.read(tick) if store else None
        if known:
            facts, columns = known
            t = Table(facts["headers"], [])
            t.skipped, t.sheet, t.above = facts["skipped"], sheet, facts["above"]
            rows = Rows(facts["names"], t.rows, (lambda: looked_at(t)) if want else None)
            try:
                for part in columns:
                    for values in zip(*part):
                        rows.add(values)
            except (OSError, ValueError, TypeError):   # damaged
                del t.rows[:]
            if len(t.rows) == facts["count"]:
                return t
        head, at = _head_of(book, sheet, want, tick)
        if not head:
            raise ValueError("%s is empty." % file)
        if at is None:                        # the first row that looks like a table: the checks then say what is missing
            at = next((i for i, (_, row) in enumerate(head) if sum(map(bool, row)) >= 3), 0)
        line, names = head[at]
        headers, out, blank = _different(names), [], set()
        t = Table(headers, out)
        t.above = head[at - 1][1] if at and head[at - 1][0] == line - 1 else []
        keep = keep(headers) if callable(keep) else keep
        columns = {t.col(k) for k in keep} if keep is not None else set(headers)
        names = {i: h for i, h in enumerate(headers) if h in columns}
        rows, order = Rows(names.values(), out, (lambda: looked_at(t)) if want else None), list(names.values())
        for row, empties in book.rows(sheet, line, names, tick):
            if empties:
                blank.update(empties)
            if row:
                rows.add(list(map(row.get, order)))
        for h in filter(None, map(t.col, wanted or [])):
            if h in blank and not any(r.get(h) for r in out):
                raise ValueError("The column '%s' of %s has formulas without results. Open the file in Excel, save it, and try again." % (h, file))
    t.skipped, t.sheet = line - 1, sheet
    if store:
        store.write({"headers": headers, "skipped": t.skipped, "above": t.above}, list(names.values()), out, tick)
    return t


def read_table(path, skip=None, wanted=None, tick=None, keep=None, sheet=None, kept=None):
    """Reads a CSV or an Excel workbook. Of a workbook it is the sheet with the `wanted` columns, or the one called `sheet`.
    kept = a file that remembers the rows of the last workbook, for the next time.
    skip = lines to discard before the header (None = find the header automatically).
    If the header is not where `skip` says, the header is searched for instead.
    With `wanted`, the columns that no tool looks at are packed: an empty value there is "", not None (see rows.py).
    keep = names of the only columns to remember, or what gives them for the headers. A masterlist can have 60 columns, which would take gigabytes."""
    if is_workbook(path):
        return _read_sheet(path, wanted, tick, keep, sheet, kept)
    encoding, total = look_at(path)
    with open(path, newline="", encoding=encoding, errors="replace") as f:
        lines = [line.rstrip("\r\n") for line in itertools.islice(f, max(25, int(skip or 0) + 1))]
    if not any(line.strip() for line in lines):
        raise ValueError("%s is empty." % os.path.basename(path))
    want = {_loose(w) for w in (wanted or []) if w}
    start = find_header(lines, wanted) if skip is None else max(0, int(skip))
    if skip is not None and want:
        d0 = max(",;\t", key=lines[start].count) if start < len(lines) else ","
        if start >= len(lines) or not want <= {_loose(c) for c in _split_line(lines[start], d0)}:
            start = find_header(lines, wanted)
    delim = max(",;\t", key=lines[start].count)
    out = []
    with open(path, newline="", encoding=encoding, errors="replace") as f:
        for _ in range(start):
            next(f)
        reader = csv.reader((line.replace("\0", "") for line in f), delimiter=delim)
        headers = _different(next(reader, []))
        t = Table(headers, out)
        places = range(len(headers))
        if keep is not None:
            keep = keep(headers) if callable(keep) else keep
            kept = {t.col(k) for k in keep}
            places = [i for i, h in enumerate(headers) if h in kept]
        t.above = [(c or "").strip() for c in _split_line(lines[start - 1], delim)] if start else []    # titles of column groups
        rows = Rows([headers[i] for i in places], out, (lambda: looked_at(t)) if want else None)
        try:
            for n, r in enumerate(in_turns(reader)):
                if tick is not None and n % 1500 == 0:
                    tick(n, max(total - start, n + 1))
                if len(r) < len(headers):
                    r += [None] * (len(headers) - len(r))      # a short row has no value there
                values = [v and v.strip() for v in [r[i] for i in places]]
                if any(values) or any(v and v.strip() for v in r):
                    rows.add(values)
        except csv.Error as e:
            raise ValueError("%s cannot be read near line %d: %s" % (os.path.basename(path), start + reader.line_num, e))
    t.skipped = start
    return t


def to_float(v):
    if v is None:
        return None
    s = str(v).strip()
    if not s:
        return None
    if "," in s and "." not in s:
        s = s.replace(",", ".")
    try:
        f = float(s)
    except ValueError:
        return None
    if math.isnan(f) or math.isinf(f):
        return None
    return f


def on_earth(lat, lon):
    """False when a place is missing, is 0,0 or can't be: swapped latitude and longitude, or meters."""
    return lat is not None and lon is not None and abs(lat) <= 90 and abs(lon) <= 180 and bool(lat or lon)


def to_int(v):
    f = to_float(v)
    return int(f) if f is not None else None


@functools.lru_cache(maxsize=4096)      # the lookup columns of one row mostly hold the same name
def make_key(value):
    """Same rule as the model: drop the L/R/LC/RC tag, keep only A-Z and 0-9."""
    if value is None:
        return None
    v = str(value).strip()
    if not v:
        return None
    v = v.upper()
    if "-L" in v or "-R" in v:                # most names have no tag, and looking for one takes longer than this
        v = TAG_RE.sub(r"-\1", v)
    v = NON_ALNUM_RE.sub("", v)
    return v or None


def beam_type(names):
    up = [(n or "").upper().strip() for n in names]
    if any(QUAD_RE.search(n) for n in up):
        return BEAM_QUAD
    if any(TWIN_RE.search(n) for n in up):
        return BEAM_TWIN
    return BEAM_STD


def wedge_points(cx, cy, azimuth, width, radius, step=4.0):
    """Closed ring for a wedge (azimuth = centre, degrees clockwise from north)."""
    start = azimuth - width / 2.0
    n = max(2, int(math.ceil(width / step)))
    pts = [(cx, cy)]
    for i in range(n + 1):
        a = math.radians(start + width * i / n)
        pts.append((cx + radius * math.sin(a), cy + radius * math.cos(a)))
    pts.append((cx, cy))
    return pts


class NullCB:
    """Do-nothing progress callback, so the pipeline also runs without a window."""

    def begin(self, key):
        pass

    def tick(self, done, total):
        pass

    def end(self, key, detail="", data=None):
        pass

    def skip(self, key, detail=""):
        pass

    def log(self, msg):
        pass


# (key, title, what the step does)
STEP_DEFS = [
    ("read_w", "Read weekly file", "Load the weekly interference file"),
    ("read_m", "Read masterlist", "Load the masterlist"),
    ("days", "Filter by days", "Keep cells interfered for the minimum days"),
    ("keys", "Build lookup keys", "Drop L/R/LC/RC tags, keep letters and digits"),
    ("l1", "Lookup 1", "Match remaining cells on this column"),
    ("l2", "Lookup 2", "Match remaining cells on this column"),
    ("l3", "Lookup 3", "Match remaining cells on this column"),
    ("l4", "Lookup 4", "Match remaining cells on this column"),
    ("merge", "Merge matches", "One row per matched cell or beam"),
    ("outdoor", "Outdoor filter", "Keep Outdoor cells that have azimuth, latitude and longitude"),
    ("beams", "Detect beam types", "Standard, twin (L/R) or quad (LC/RC)"),
    ("wedges", "Build wedge shapes", "Draw each sector as a polygon"),
    ("save", "Save files", "CSV tables and GeoPackage"),
    ("layers", "Add to map", "Group and style"),
]


def rows_by_name(rows, headers, wanted):
    """[{name: [masterlist rows]}] for each of these columns, only with names in `wanted`. A name that one column has is not
    looked for in the next. Holding all names of four columns took more memory than the rows."""
    index, wanted = [], set(wanted)
    for h in headers:
        ix = {}
        if wanted:
            for m in rows(len(index)):
                k = make_key(m.get(h))
                if k in wanted:
                    ix.setdefault(k, []).append(m)
            wanted.difference_update(ix)
        index.append(ix)
    return index


class Remembered(dict):
    """read(text) for each different text only once: a large file has the same levels hundreds of times."""

    def __init__(self, read):
        super().__init__()
        self.read = read

    def __missing__(self, text):
        value = self[text] = self.read(text)
        return value


def territory_reader(weekly, master, cols):
    """A function that gives (Area, text of the Territory column, TERR.PROV.TOWN) for a weekly row and its masterlist row."""
    columns = [(weekly.col(cols[k]), master.col(cols[k])) for k in ("w_area", "w_territory", "w_town")]
    known = Remembered(lambda texts: (Area(parse(texts[0], texts[1]), *split_place(texts[1], texts[2])), texts[0], texts[1]))

    def read(w, m):
        return known[tuple([(w.get(wh, "") if wh else "") or (m.get(mh, "") if mh else "") for wh, mh in columns])]
    return read


def check_files(weekly, master, cols):
    """Stops with a clear message when a file is not what it should be, before anything is saved. Gives the headers of
    the cell, the days, the azimuth, the coverage type, the latitude and the longitude."""
    def need(table, key, label):
        h = table.col(cols[key])
        if h is None:
            if weekly.col(cols["w_days"]) is None and master.col(cols["w_days"]) is not None:
                raise ValueError("The two files are swapped: the masterlist was chosen as the weekly file.")
            raise ValueError("The %s has no column '%s'. Is it the right file, or was the column renamed? Its columns are: %s"
                             % (label, cols[key], ", ".join(table.headers[:30])))
        return h

    found = [need(weekly, k, "weekly file") for k in ("w_cell", "w_days")]
    found += [need(master, k, "masterlist") for k in ("m_azimuth", "m_coverage", "m_lat", "m_lon")]
    if not any(master.col(cols["m_key%d" % pos]) for pos in (1, 2, 3, 4)):
        raise ValueError("None of the masterlist lookup columns were found: %s."
                         % ", ".join(cols["m_key%d" % pos] for pos in (1, 2, 3, 4)))
    for table, label in ((weekly, "weekly file"), (master, "masterlist")):
        if not table.rows:
            raise ValueError("The %s has column names but no rows below them." % label)
    return found


def run_pipeline(weekly, master, cols, settings, cb=None):
    cb = cb or NullCB()
    w_cell, w_days, m_az, m_cov, m_lat, m_lon = check_files(weekly, master, cols)

    w_bcf, w_town, w_terr, w_rem = [weekly.col(cols[k]) for k in
                                    ("w_bcf", "w_town", "w_territory", "w_remarks")]
    area_of = territory_reader(weekly, master, cols)
    m_bcf, m_town, m_terr, m_rem = [master.col(cols[k]) for k in
                                    ("w_bcf", "w_town", "w_territory", "w_remarks")]
    m_band = master.col(cols["m_band"])
    m_u2000 = master.col(cols["m_key4"])
    m_first = master.col(cols["m_key1"])
    key_hdr = {pos: master.col(cols["m_key%d" % pos]) for pos in (1, 2, 3, 4)}

    # 1) days filter
    cb.begin("days")
    kept = []
    n = len(weekly.rows)
    for i, r in enumerate(weekly.rows):
        d = to_int(r.get(w_days))
        if d is not None and d >= settings["min_days"]:
            kept.append((r, d))
        if i % 150 == 0:
            cb.tick(i, n)
    cb.end("days", "%d of %d rows kept (days >= %d)" % (len(kept), n, settings["min_days"]),
           {"total": n, "kept": len(kept)})

    # 2) lookup keys
    cb.begin("keys")
    remaining = [(w, d, make_key(w.get(w_cell))) for w, d in kept]
    total_m = len(master.rows)

    def rows(turn):
        for i, m in enumerate(master.rows):
            if i % 150 == 0:                  # the first column mostly has them all
                cb.tick(total_m if turn else i, total_m)
            yield m
    there = [pos for pos in (1, 2, 3, 4) if key_hdr[pos]]
    index = dict(zip(there, rows_by_name(rows, [key_hdr[pos] for pos in there], {k for _, _, k in remaining if k})))
    cb.end("keys", "%d weekly keys, %d masterlist rows indexed" % (len(remaining), total_m),
           {"weekly_keys": len(remaining), "master_rows": total_m})

    # 3) one pass per lookup column, each only sees what the last pass could not match
    hits, lookups = [], []
    for pos in (1, 2, 3, 4):
        key = "l%d" % pos
        h = key_hdr[pos]
        if h is None:
            cb.skip(key, "column '%s' not found" % cols["m_key%d" % pos])
            lookups.append({"pos": pos, "name": cols["m_key%d" % pos],
                            "found": False, "matched": 0})
            continue
        cb.begin(key)
        ix, still, matched = index[pos], [], 0
        total = len(remaining)
        for i, (w, d, k) in enumerate(remaining):
            rows = ix.get(k) if k else None
            if rows:
                hits.append((w, d, rows, pos - 1))
                matched += 1
            else:
                still.append((w, d, k))
            if i % 60 == 0:
                cb.tick(i, total)
        remaining = still
        lookups.append({"pos": pos, "name": h, "found": True, "matched": matched})
        cb.end(key, "%d matched, %d still waiting" % (matched, len(still)),
               {"pos": pos, "name": h, "matched": matched, "left": len(still)})
    unmatched = [w for w, _, _ in remaining]

    # 4) merge into one row per matched beam
    cb.begin("merge")
    pairs = [(w, d, m, pi) for w, d, rows, pi in hits for m in rows]
    matched_cells = len({w.get(w_cell, "") for w, _, _, _ in pairs})
    cb.end("merge", "%d rows from %d cells" % (len(pairs), matched_cells),
           {"rows": len(pairs), "cells": matched_cells})

    # 5) outdoor filter + coordinate check
    cb.begin("outdoor")
    labels = {OUTDOOR}

    def pick(w, m, wh, mh):
        v = w.get(wh, "") if wh else ""
        if not v and mh:
            v = m.get(mh, "")
        return v

    table_areas = []                          # the area of each table row
    table_rows, candidates, other, bad_coords = [], [], 0, 0
    total = len(pairs)
    for i, (w, d, m, pi) in enumerate(pairs):
        cov = (m.get(m_cov) or "").strip()
        table_areas.append(area_of(w, m)[0])
        table_rows.append([
            pick(w, m, w_bcf, m_bcf), pick(w, m, w_town, m_town),
            pick(w, m, w_terr, m_terr), m.get(key_hdr[2], "") if key_hdr[2] else "",
            w.get(w_cell, ""),
            m.get(m_band, "") if m_band else "",
            d, pick(w, m, w_rem, m_rem), cov,
            m.get(m_az, ""), m.get(m_lat, ""), m.get(m_lon, ""), table_areas[-1].vendor,
        ])
        if cov.lower() not in labels:
            other += 1
        else:
            az, lat, lon = to_float(m.get(m_az)), to_float(m.get(m_lat)), to_float(m.get(m_lon))
            if az is None or not on_earth(lat, lon):
                bad_coords += 1
            else:
                candidates.append((w, d, m, pi, cov, az, lat, lon))
        if i % 60 == 0:
            cb.tick(i, total)
    cb.end("outdoor", "%d outdoor, %d indoor/other%s" % (
        len(candidates), other,
        (", %d bad coordinates" % bad_coords) if bad_coords else ""),
        {"outdoor": len(candidates), "other": other, "bad": bad_coords})

    # 6) beam types and widths
    cb.begin("beams")
    key_cols = [h for h in (key_hdr[1], key_hdr[2], key_hdr[3], key_hdr[4]) if h]
    widths = {BEAM_STD: WIDTH_STD, BEAM_TWIN: WIDTH_TWIN, BEAM_QUAD: WIDTH_QUAD}
    wedges = []
    beam_counts, band_counts = Counter(), Counter()
    total = len(candidates)
    for i, (w, d, m, pi, cov, az, lat, lon) in enumerate(candidates):
        bt = beam_type([m.get(h) for h in key_cols])
        beam_counts[bt] += 1
        band = m.get(m_band, "") if m_band else ""
        band_counts[band or "(blank)"] += 1
        wedges.append({
            "cell": w.get(w_cell, ""), "bcf": pick(w, m, w_bcf, m_bcf),
            "transceiver": m.get(m_first, "") if m_first else "",
            "cell_name": m.get(key_hdr[2], "") if key_hdr[2] else "",
            "valid_name": m.get(key_hdr[3], "") if key_hdr[3] else "",
            "u2000_name": m.get(m_u2000, "") if m_u2000 else "",
            "coverage_type": cov,
            "band": band, "days": d, "azimuth": az % 360, "lat": lat, "lon": lon,
            "beam_type": bt, "beam_width": widths[bt],
            "matched_by": pi + 1, "coverage": cov, "area": area_of(w, m)[0],
        })
        if i % 60 == 0:
            cb.tick(i, total)
    cb.end("beams", "%d standard, %d twin, %d quad" % (
        beam_counts.get(BEAM_STD, 0), beam_counts.get(BEAM_TWIN, 0),
        beam_counts.get(BEAM_QUAD, 0)), dict(beam_counts))

    stats = {
        "weekly_total": len(weekly.rows), "weekly_kept": len(kept),
        "matched_cells": matched_cells,
        "unmatched_cells": len({w.get(w_cell, "") for w in unmatched}),
        "unmatched_rows": len(unmatched),
        "table_rows": len(table_rows), "wedges": len(wedges),
        "indoor_other": other, "bad_coords": bad_coords,
    }
    return {
        "stats": stats,
        "lookups": lookups,
        "beam_counts": dict(beam_counts),
        "band_counts": dict(band_counts),
        "table_rows": table_rows, "table_areas": table_areas,
        "unmatched": unmatched, "unmatched_areas": [area_of(w, {})[0] for w in unmatched],
        "unmatched_cell_col": w_cell, "unmatched_bcf_col": w_bcf, "unmatched_days_col": w_days,
        "weekly_headers": weekly.headers,
        "wedges": wedges,
    }


def write_csv(path, headers, rows):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(headers)
        for r in rows:
            w.writerow(r)


# ---- the daily levels of the weekly file, for the source finder and the history ----

DATE_RE = re.compile(r"(?<!\d)20\d{6}(?!\d)|\d{1,4}[-/. ]\w{1,9}(?:[-/. ,]+\d{1,4})?|[A-Za-z]{3,9}[-/. ]\d{1,2}(?:[-/. ,]+\d{2,4})?")
DATE_FORMATS = ("%Y%m%d", "%Y-%m-%d", "%m-%d-%Y", "%d-%m-%Y", "%m-%d-%y", "%d-%m-%y", "%d-%b-%Y", "%d-%b-%y", "%d-%B-%Y",
                "%b-%d-%Y", "%b-%d-%y", "%B-%d-%Y", "%m-%d", "%d-%m", "%d-%b", "%b-%d", "%d-%B", "%B-%d")


HEALTH_RE = re.compile(r"health|\bHI\b", re.I)


def level_columns(table, days_col=None):
    """Headers of the daily UL interference columns, oldest first as in the file, or [] when there are none.

    Found by what is in them, not by position: a date in the header and levels in dBm below it. The Health
    Index columns also have dates, but no dBm values.
    With days_col the columns are also checked against the number of days: a file can hold other dBm values
    with dates. If they don't fit, any seven columns in a row that do fit are used.
    """
    sample = table.rows[::max(1, len(table.rows) // 1000)]
    likely = []
    for h in dict.fromkeys(table.headers):
        seen = [v for v in (to_float(r.get(h)) for r in sample) if v is not None]
        if seen and sum(1 for v in seen if -140 <= v <= -40) >= 0.8 * len(seen):
            likely.append(h)
    dated = [h for h in likely if DATE_RE.search(h)]
    checks = [r for r in in_turns(table.rows) if (to_int(r.get(days_col)) or 0) > 0] if days_col else []
    checks = checks[::max(1, len(checks) // 1000)]
    if len(checks) < 5:
        return dated                          # too few interfered cells to check with

    def fit(columns, slack):
        good = total = 0
        for r in checks:
            values = [v for v in (to_float(r.get(h)) for h in columns) if v is not None]
            if values:
                total += 1
                good += abs(sum(1 for v in values if v > -105) - to_int(r.get(days_col))) <= slack
        return good / total if total else 0.0

    if dated and fit(dated, 1) >= 0.7:
        return dated
    best = max((likely[n:n + 7] for n in range(len(likely) - 6)), key=lambda w: fit(w, 0), default=[])
    return best if best and fit(best, 0) >= 0.8 else []


def header_dates(headers, today=None):
    """The dates in these headers, or [] when they can't be read for sure."""
    if not headers:
        return []                             # a file with only the number of days
    today = today or datetime.date.today()
    texts = []
    for h in headers:
        m = DATE_RE.search(h)
        if not m:
            return []
        texts.append(re.sub(r"[-/. ,]+", "-", m.group(0).strip()))
    for fmt in DATE_FORMATS:
        try:
            if "%Y" in fmt or "%y" in fmt:
                days = [datetime.datetime.strptime(t, fmt).date() for t in texts]
            else:                             # no year in the file: the newest one that is not in the future
                days = []
                for t in texts:
                    for year in (today.year + 1, today.year, today.year - 1):
                        d = datetime.datetime.strptime("%s-%d" % (t, year), fmt + "-%Y").date()
                        if d <= today + datetime.timedelta(days=1):
                            break
                    days.append(d)
        except ValueError:
            continue
        # day and month could be swapped, so the days must also follow each other
        if len(days) == 1 or (max(days) - min(days)).days == len(set(days)) - 1 == len(days) - 1:
            return days
    return []


def week_name(day):
    year, week, _ = day.isocalendar()
    return "%dWK%02d" % (year, week)


def week_of_file(weekly):
    """The week of a weekly file, by the dates in its headers. Without them it is the week of today."""
    dates = header_dates(level_columns(weekly, weekly.col(DEFAULT_COLS["w_days"])))
    return week_name(max(dates) if dates else datetime.date.today())


def to_index(v):
    """A Health Index value, with or without a percent sign."""
    return to_float(v.strip().rstrip("%") if isinstance(v, str) else v)


def health_columns(table, levels):
    """[Health Index column of the same day, or None] for each of these level columns, or [] when there are none.

    Taken by name: "Health" in the header, or in the title above a group of columns. Without such a name it is the
    group of dated columns with other values than dBm that has as many days as the levels."""
    if not levels:
        return []
    sample = table.rows[::max(1, len(table.rows) // 500)]

    def usable(h):
        seen = [v for v in (to_index(r.get(h)) for r in sample) if v is not None]
        return bool(seen) and sum(1 for v in seen if v >= 0) >= 0.8 * len(seen)

    groups, title = [], ""
    named = []
    for i, h in enumerate(table.headers):
        title = (table.above[i] if i < len(table.above) else "") or title
        dated = DATE_RE.search(h) and h not in levels
        if dated and HEALTH_RE.search(h) or dated and HEALTH_RE.search(title):
            named.append(h)
        if not dated:
            groups.append([])
        elif not groups or len(groups[-1]) == len(levels):
            groups.append([h])
        else:
            groups[-1].append(h)
    found = [h for h in named if usable(h)]
    if not found:
        fit = [g for g in groups if len(g) == len(levels) and all(usable(h) for h in g)]
        if len(fit) > 1:                      # other KPIs have dates too: the team's file has it in columns 17 to 23
            fit = [g for g in fit if table.headers.index(g[0]) == 17]
        if not fit:
            return []
        found = fit[0]
    days, own = header_dates(levels), header_dates(found)
    if days and own:
        by_day = dict(zip(own, found))
        out = [by_day.get(d) for d in days]
        return out if any(out) else []
    return found if len(found) == len(levels) else []


def add_drops(cells, values):
    """How much worse the Health Index of each interfered cell is on its bad days: c["drop"], in points of the index.

    values = {position of the cell: (mean on bad days or None, mean on good days or None)}. A cell without a good day
    is compared with the middle of the clean cells on its band. Whether a high index is good is read from the file
    itself: on bad days it gets worse. Without a clear answer a high index is taken as good. Returns False when a
    high index is bad."""
    clean, moves = {}, []
    for n, (bad, good) in values.items():
        if bad is None and good is not None:
            clean.setdefault(cells[n]["band"], []).append(good)
        elif bad is not None and good is not None and bad != good:
            moves.append(bad < good)
    usual = {b: statistics.median(v) for b, v in clean.items() if len(v) >= 20}
    alls = [v for part in clean.values() for v in part]
    middle = statistics.median(alls) if alls else None
    high_is_good = len(moves) < 50 or sum(moves) >= 0.4 * len(moves)
    for n, (bad, good) in values.items():
        c = cells[n]
        base = good if good is not None else usual.get(c["band"], middle)
        if bad is not None and base is not None and c["days"] >= DEFAULT_SETTINGS["min_days"]:
            c["drop"] = base - bad if high_is_good else bad - base
    return high_is_good


def what_was_read(info):
    """One line on the columns that were used, so that a wrong guess can be seen."""
    def span(headers):
        used = [h for h in headers if h]
        return "%d days (%s to %s)" % (len(used), used[0], used[-1]) if len(used) > 1 else "1 day (%s)" % used[0]
    levels, health = info["levels"], info["health"]
    text = "Columns used: dBm levels of %s" % span(levels) if levels else "No daily dBm levels were found in the weekly file"
    if health:
        return text + ", Health Index of %s." % span(health)
    return text + (". No Health Index was found for the same days, so there is no impact." if levels else ", so there is no impact.")


def coverage_of(found, header):
    """'outdoor', 'indoor', or whatever else the masterlist rows of a cell say. '' when they say nothing."""
    texts = [(m.get(header) or "").strip() for m in found]
    for kind in (OUTDOOR, "indoor"):
        if any(kind in t.lower() for t in texts):
            return kind
    return next((t for t in texts if t), "")


def dbm(v):
    """A level, or None when it can't be one."""
    v = to_float(v)
    return v if v is not None and -140 <= v <= -40 else None


def cell_levels(weekly, master, cols=None):
    """Every cell of the weekly file, clean ones too, with its level and place.

    Returns (cells, info). Cells without a masterlist match or coordinates have lat None.
    level is the middle of the daily levels, or None when the file has only the number of days.
    daily holds the levels day by day, see pack(). Interfered cells have drop when the file has a Health Index.
    """
    cols = cols or DEFAULT_COLS
    w_cell, w_days, w_bcf = (weekly.col(cols[k]) for k in ("w_cell", "w_days", "w_bcf"))
    m_az, m_cov, m_lat, m_lon, m_band, m_bcf = (
        master.col(cols[k]) for k in ("m_azimuth", "m_coverage", "m_lat", "m_lon", "m_band", "w_bcf"))
    read_area = territory_reader(weekly, master, cols)
    keys = [h for h in (master.col(cols["m_key%d" % n]) for n in (1, 2, 3, 4)) if h]
    names = [make_key(r.get(w_cell)) for r in in_turns(weekly.rows)]
    index = rows_by_name(lambda turn: in_turns(master.rows), keys, set(names) - {None})
    levels = level_columns(weekly, w_days)
    health, values = health_columns(weekly, levels), {}
    cells, unknown, example = [], 0, ""       # cells that don't say T1 to T5, and one of their texts
    no_province, sample = 0, ""               # the same for the province
    level_of, index_of, number_of = Remembered(dbm), Remembered(to_index), Remembered(to_float)
    codes = Remembered(code)
    for r, k in zip(in_turns(weekly.rows), names):
        days = to_int(r.get(w_days))
        if k is None or days is None:
            continue
        found = next((ix[k] for ix in index if k in ix), [])
        beams = []
        for m in found:
            az, lat, lon = number_of[m.get(m_az)], number_of[m.get(m_lat)], number_of[m.get(m_lon)]
            if az is not None and on_earth(lat, lon):
                beams.append((az, lat, lon, (m.get(m_cov) or "").strip().lower() == OUTDOOR, m))
        each = [level_of[r.get(h)] for h in levels]
        day = sorted([v for v in each if v is not None])
        if health:
            bad, good = [], []
            for v, h in zip(each, health):
                score = index_of[r.get(h)] if v is not None and h else None
                if score is not None:
                    (bad if v > -105 else good).append(score)
            if bad or good:
                values[len(cells)] = (sum(bad) / len(bad) if bad else None, sum(good) / len(good) if good else None)
        first = beams[0] if beams else (None, None, None, False, found[0] if found else {})
        area, text, place = read_area(r, first[4])
        if not area.province:
            no_province += 1
            sample = sample or place
        if not area.code:
            unknown += 1
            example = example or text
        cells.append({
            "cell": r.get(w_cell, ""), "bcf": (r.get(w_bcf, "") if w_bcf else "") or (first[4].get(m_bcf, "") if m_bcf else ""),
            "days": days, "level": (day[len(day) // 2] + day[(len(day) - 1) // 2]) / 2.0 if day else None,
            "lat": first[1], "lon": first[2], "azimuths": [b[0] for b in beams if b[1:3] == first[1:3]],
            "daily": pack(each, codes), "territory": area.code, "area": area, "outdoor": first[3], "coverage": coverage_of(found, m_cov), "band": first[4].get(m_band, "") if m_band else "",
        })
    if values:
        add_drops(cells, values)
    for ix in index:                          # leaving this to Python stops the window for a moment
        empty(ix)
    dates = header_dates(levels)
    return cells, {"levels": levels, "health": health if values else [], "no_territory": "%d|%s" % (unknown, example) if unknown else "",
                   "no_province": "%d|%s" % (no_province, sample) if no_province else "", "dates": dates, "week": week_name(max(dates)) if dates else ""}
