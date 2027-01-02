"""The same facts must give the same answer, however the files are written. No QGIS needed: python3 tests/same_answer.py FIRST RUNS [FILE]

Each run makes two files with a made-up network and works them out. Then it changes what must not matter (the order of rows
and columns, the kind of file, capital letters, sites that nobody asked for, the order in which weeks are saved) and compares.
FILE gets a short sum of every answer. full.yml compares these sums of each Python and each system."""
import csv
import datetime
import hashlib
import importlib
import json
import os
import random
import sys
import tempfile
import types

ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "interference_toolkit")
for name, folder in (("toolkit", ""), ("toolkit.tools", "tools"), ("toolkit.tools.cells_interfered_wedge", "tools/cells_interfered_wedge"),
                     ("toolkit.tools.source_finder", "tools/source_finder"), ("toolkit.tools.week_plan", "tools/week_plan")):
    package = types.ModuleType(name)          # without the __init__.py of the tools, as those need QGIS
    package.__path__ = [os.path.join(ROOT, folder)]
    sys.modules[name] = package
C = importlib.import_module("toolkit.tools.cells_interfered_wedge.core")
F = importlib.import_module("toolkit.tools.source_finder.core")
P = importlib.import_module("toolkit.tools.week_plan.planner")
H = importlib.import_module("toolkit.history")
W = importlib.import_module("toolkit.weeks")
try:
    import openpyxl                           # writes workbooks in another way than our own tests do
except ImportError:
    openpyxl = None
OUT = tempfile.mkdtemp()
LEVELS = ["12/%d/2026" % d for d in range(21, 28)]
W_HEADS = ["BCF Name", "Town", "TERR.PROV.TOWN", "CellName_NORFS", "Days >-105", "Remarks"] + LEVELS
M_HEADS = ["Transceiver Name", "Cell Name", "Valid Cell Name", "U2000 Cell Name w/o 4RFS", "LTE Band", "Azimuth", "Coverage Type", "Latitude", "Longitude"]
W_WANTED = [C.DEFAULT_COLS[k] for k in ("w_cell", "w_days", "w_bcf")]
M_WANTED = [C.DEFAULT_COLS[k] for k in ("m_key1", "m_key2", "m_azimuth", "m_coverage", "m_lat", "m_lon")]
bad = []


def check(name, good, *more):
    if not good:
        bad.append(name)
        print("FAIL", name, *[str(x)[:600] for x in more])


def network(R):
    """Two tables as lists of dictionaries, with what real lists have: names in another column, two beams, indoor cells,
    places that can't be, cells that are only in one of the files."""
    weekly, master = [], []
    for i in range(R.choice([4, 12, 40])):
        lat, lon, terr = 14.5 + R.random(), 120.5 + R.random(), "T%d.AB.V%d.NORTH %d.TOWN %d" % (R.randint(1, 5), R.randint(1, 2), R.randint(1, 3), R.randint(1, 5))
        for k in range(R.randint(1, 4)):
            plain = "NET %03d-%d" % (i, k + 1)
            days = R.choice([0, 0, 1, 3, 4, 5, 7])
            daily = [round(R.uniform(-104, -85) if x < days else R.uniform(-118, -106), 1) for x in range(7)]
            R.shuffle(daily)
            weekly.append(dict(zip(W_HEADS, ["NET %03d" % i, "TOWN", terr, plain, days, R.choice(["", "check", "a, b; c", "\u00f1"])] + daily)))
            if R.random() < .07:
                continue                      # not in the masterlist
            column, band = R.randrange(4), R.choice(["L700", "L1800", "L2600"])
            for tag in R.choice([[""], [""], ["L", "R"], ["LC", "RC"]]):
                names = ["OTHER %03d-%d%s" % (i, k, x) for x in "abcd"]
                names[column] = plain.replace("-", "-" + tag)
                master.append(dict(zip(M_HEADS, names + [band, R.randrange(0, 360, 5), R.choice(["Outdoor"] * 6 + ["Indoor", " outdoor ", ""]),
                                                        *R.choice([(round(lat, 6), round(lon, 6))] * 12 + [(0, 0), ("", ""), (lon, lat)])])))
    master += [dict(zip(M_HEADS, ["ALONE %d" % n] * 4 + ["L1800", 10, "Outdoor", 15, 121])) for n in range(R.randrange(5))]
    return weekly, master


def to_csv(name, rows, heads, delim=",", enc="utf-8", above=()):
    path = os.path.join(OUT, name + ".csv")
    with open(path, "w", newline="", encoding=enc) as f:
        w = csv.writer(f, delimiter=delim)
        for line in above:
            w.writerow([line] + [""] * (len(heads) - 1))
        w.writerow(heads)
        w.writerows([[r.get(h, "") for h in heads] for r in rows])
    return path


def to_excel(name, rows, heads):
    path = os.path.join(OUT, name + ".xlsx")
    book = openpyxl.Workbook()
    for row in [heads] + [[r.get(h, "") for h in heads] for r in rows]:
        book.active.append([None if v == "" else v for v in row])
    book.save(path)
    return path


number = lambda v: None if v is None else round(float(v), 5)


def answer(weekly, master, days=4):
    """What a run gives, in an order of its own: the wedges, the rows that were not found, and every cell."""
    w, m = C.read_table(weekly, None, W_WANTED), C.read_table(master, None, M_WANTED, keep=C.master_columns)
    res = C.run_pipeline(w, m, C.DEFAULT_COLS, {"min_days": days, "table": True})
    cells, info = C.cell_levels(w, m)
    same = lambda text: "".join(str(text).split()).upper()
    return {"wedges": sorted(([same(x["cell"]), number(x["azimuth"]), number(x["lat"]), number(x["lon"]), x["beam_type"], x["days"], x["matched_by"], x["area"].code] for x in res["wedges"]), key=str),
            "unmatched": sorted(same(x.get("CellName_NORFS")) for x in res["unmatched"]),
            "cells": sorted(([same(c["cell"]), c["days"], number(c["level"]), same(c["coverage"]), c["territory"], [int(v) for v in c["daily"]]] for c in cells), key=str),
            "week": info["week"]}, cells


def files(R):
    """Two files, then the same facts in many other ways."""
    weekly, master = network(R)
    first, cells = answer(to_csv("w", weekly, W_HEADS), to_csv("m", master, M_HEADS))
    check("the week of the file", first["week"] == "2026WK52" == C.week_of_file(C.read_table(OUT + "/w.csv", None, W_WANTED)), first["week"])

    def same(name, w, m, but=()):
        now = answer(w, m)[0]
        for part in first:
            if part not in but:
                check("%s: %s" % (name, part), now[part] == first[part], [x for x in first[part] if x not in now[part]][:3], [x for x in now[part] if x not in first[part]][:3])

    def mixed(rows):
        rows = list(rows)
        R.shuffle(rows)
        return rows
    same("other order of the rows", to_csv("w1", mixed(weekly), W_HEADS), to_csv("m", master, M_HEADS))
    more = [dict(r, **{"Column %d" % n: R.random() for n in range(4)}) for r in master]
    same("more columns in another order", to_csv("w1", weekly, mixed(W_HEADS[:6]) + LEVELS), to_csv("m1", more, mixed(M_HEADS + ["Column %d" % n for n in range(4)])))
    same("other letters and spaces", to_csv("w1", [dict(r, CellName_NORFS=" " + str(r["CellName_NORFS"]).lower().replace(" ", "")) for r in weekly], W_HEADS), to_csv("m", master, M_HEADS))
    for delim, enc, above in ((";", "utf-8-sig", ["Weekly report"]), ("\t", "utf-16", []), (",", "cp1252", ["Report", "", "Made on Monday"])):
        same("CSV with %r in %s" % (delim, enc), to_csv("w1", weekly, W_HEADS, delim, enc, above), to_csv("m1", master, M_HEADS, delim, enc))
    if openpyxl:
        same("Excel", to_excel("w1", weekly, W_HEADS), to_excel("m1", master, M_HEADS))
    alone = [dict(zip(M_HEADS, ["NOBODY %d-1" % n] * 4 + ["L1800", 10, "Outdoor", 15, 121])) for n in range(30)]
    same("cells that the weekly file has not", to_csv("w", weekly, W_HEADS), to_csv("m1", alone + master, M_HEADS))
    # the parts make the whole, and a higher limit only takes away
    half = len(weekly) // 2
    a, b = (answer(to_csv("w1", part, W_HEADS), to_csv("m", master, M_HEADS))[0] for part in (weekly[:half], weekly[half:]))
    check("two halves make the whole", sorted(a["wedges"] + b["wedges"], key=str) == first["wedges"] and sorted(a["cells"] + b["cells"], key=str) == first["cells"])
    for days in (1, 5, 7):
        now = answer(to_csv("w", weekly, W_HEADS), to_csv("m", master, M_HEADS), days)[0]["wedges"]
        check("at least %d days" % days, now == [x for x in answer(OUT + "/w.csv", OUT + "/m.csv", 1)[0]["wedges"] if x[5] >= days])
    check("every outdoor wedge is a cell of the file", {x[0] for x in first["wedges"]} <= {x[0] for x in first["cells"]})
    return first, cells


def weeks(R, cells):
    """The saved weeks: any order, a week twice, a week taken out and put back."""
    def other(n):
        turn = random.Random(n)
        return [dict(c, days=turn.choice([0, 2, 5, 7]), bcf=c["bcf"]) for c in cells]
    names = ["2026WK%d" % n for n in range(47, 53)]
    saved = {w: other(n) for n, w in enumerate(names)}

    def told(order, again=()):
        h = H.History(os.path.join(OUT, "h%d.sqlite" % R.randrange(10 ** 12)))
        for w in order:
            h.save(w, saved[w])
        for w in again:
            h.remove(w)
            h.save(w, saved[w])
        out = [[w["week"], w["sites"], sorted(w["missing"]), sorted([r["name"], r["state"], r["bad"], r["days"]] for r in w["rows"])] for w in h.timeline()]
        check("no open file is left behind", not [f for f in os.listdir(OUT) if f.endswith(("-journal", "-wal", ".part"))])
        return out
    first, mixed = told(names), list(names)
    R.shuffle(mixed)
    check("weeks saved in another order", told(mixed) == first, mixed)
    check("a week saved twice", told(names + [names[2]]) == first)
    check("a week out and back", told(names, [names[3], names[0]]) == first)
    # worked out here in a simpler way
    sites = sorted({H.key(c["bcf"]) for c in cells if c.get("coverage") != "indoor"})
    for n, (week, _sites, _missing, rows) in enumerate(first):
        was = [{H.key(c["bcf"]) for c in saved[w] if c["days"] >= 4 and c.get("coverage") != "indoor"} for w in names[:n + 1]]
        want = {s for s in sites if s in was[-1]}
        check("who is interfered in a week", {H.key(r[0]) for r in rows if r[2]} == want, week, {H.key(r[0]) for r in rows if r[2]} ^ want)
    return first


def sources(R):
    """Likely sources: the order of the cells means nothing, and a network moved to the east has its sources there too."""
    import math
    lat0, lon0, cells = 15.5, 120.9, []
    src = lat0 + R.uniform(-.01, .01), lon0 + R.uniform(-.01, .01)
    for i in range(49):
        la, lo = lat0 + (i // 7 - 3) * .0072, lon0 + (i % 7 - 3) * .0075
        for k in range(3):
            az = (i * 37 + k * 120) % 360
            dy, dx = (src[0] - la) * 111320, (src[1] - lo) * 107270
            r, off = max(80, math.hypot(dx, dy)), abs((math.degrees(math.atan2(dx, dy)) - az + 180) % 360 - 180)
            level = 10 * math.log10(10 ** -11.4 + 10 ** ((-98 - 35 * math.log10(r / 1000) - min(23, 12 * (off / 65) ** 2)) / 10)) + R.gauss(0, 1)
            cells.append({"cell": "S%02d-%d" % (i, k), "bcf": "S%02d" % i, "lat": la, "lon": lo, "azimuths": [az], "band": "L1800", "level": level})
    def find(cells):
        return [[round(s["lat"], 4), round(s["lon"], 4), s["rating"], sorted(s["cells"])] for s in F.find_sources(cells)]
    first, mixed = find(cells), list(cells)
    R.shuffle(mixed)
    near = lambda a, b: len(a) == len(b) and all(abs(x[0] - y[0]) < .0006 and abs(x[1] - y[1]) < .0006 and x[3] == y[3] for x, y in zip(a, b))
    check("a source is found near the place", bool(first) and F.distance_m(first[0][0], first[0][1], *src) < 900, first[:1], src)
    check("sources with the cells in another order", near(first, find(mixed)), first, find(mixed))
    # the grid of the search lies elsewhere there, so a cell at the edge may come or go. The strongest source stays the same one
    east, a = find([dict(c, lon=c["lon"] + 1) for c in cells]), first[0] if first else None
    b = east[0] if east else None
    check("sources of a network further east", a and b and a[2] == b[2] and F.distance_m(a[0], a[1] + 1, b[0], b[1]) < 260
          and len(set(a[3]) & set(b[3])) >= .75 * len(set(a[3]) | set(b[3])), first, east)
    return [[x[0], x[1], x[2]] for x in first]


def names():
    """The week rule of the team, counted here day by day: WK01 begins on January 1, WK02 on the next Monday. Only the days
    before New Year that share a week with it belong to WK01 already."""
    day, before = datetime.date(2015, 1, 1), ""
    while day.year < 2045:
        name, last = W.week_name(day), day + datetime.timedelta(6 - day.weekday())
        if last.year == day.year:
            n, x = 1, datetime.date(day.year, 1, 1)
            while x < day:
                x += datetime.timedelta(1)
                n += x.weekday() == 0
            check("the number of a week", name == "%dWK%02d" % (day.year, n), day, name, n)
        check("weeks sort by their name", before <= name and W.week_name(last) == name, day, name)
        check("the Monday of a week", W.first_day(name) == day - datetime.timedelta(day.weekday()), day, name)
        check("calendar weeks get the new name", W.from_calendar("%dWK%02d" % day.isocalendar()[:2]) == name, day, name)
        before, day = name, day + datetime.timedelta(1)


def older_file(R):
    """The saved weeks of 1.16.1, with calendar weeks, over New Year of 2027: each gets its new name once."""
    import sqlite3
    path, cells = os.path.join(OUT, "old%d.sqlite" % R.randrange(10 ** 12)), [
        {"cell": "C%d" % i, "bcf": "B%d" % i, "days": R.randrange(8), "level": -90., "lat": 1., "lon": 2., "daily": H.pack([-90.] * 7), "coverage": "outdoor"} for i in range(5)]
    mondays = [datetime.date(2026, 12, 14) + datetime.timedelta(7 * n) for n in range(6)]
    h = H.History(path)
    for m in mondays:
        h.save("%dWK%02d" % m.isocalendar()[:2], [dict(c, days=(c["days"] + m.day) % 8) for c in cells])
    was = [(w["sites"], w["rows"]) for w in h.timeline()]
    db = sqlite3.connect(path)
    db.execute("PRAGMA user_version = 0")
    db.commit()
    db.close()
    for turn in range(2):
        now = H.History(path).timeline()
        check("weeks of an older version", [w["week"] for w in now] == ["2026WK51", "2026WK52", "2027WK01", "2027WK02", "2027WK03", "2027WK04"], [w["week"] for w in now])
        check("the same sites under the new names", [(w["sites"], w["rows"]) for w in now] == was)


def plan(R):
    """The days of a plan: each site once, no day over its limit."""
    cands = [{"site": "S%d" % n, "score": round(R.random(), 3), "at": (15 + R.random(), 120 + R.random()),
              "weekdays": R.choice([None, [R.choice([None, 0., .5, 1.]) for _ in range(7)]])} for n in range(R.randrange(40))]
    days = {"2026-12-%d" % d: [{"at": (15, 120)}] * R.randrange(7) for d in range(28, 32)}
    out = P.spread(cands, days, lambda stops: len(stops) <= 5)
    every = [c["site"] for v in out.values() for c in v]
    check("nobody is planned twice", len(every) == len(set(every)))
    check("no day is over its limit", all(len(days[d]) + len(v) <= 5 or not v or not days[d] and len(v) == 1 for d, v in out.items()), {d: (len(days[d]), len(v)) for d, v in out.items()})
    room = sum(max(0, 5 - len(v)) for v in days.values())
    check("no room is left while sites wait", len(every) == min(len(cands), room), len(every), len(cands), room)
    return {d: [c["site"] for c in v] for d, v in out.items()}


if __name__ == "__main__":
    sums, first, runs = {}, int(sys.argv[1]), int(sys.argv[2])
    names()
    for seed in range(first, first + runs):
        R, before = random.Random(seed), len(bad)
        facts, cells = files(R)
        older_file(R)
        got = {"files": facts, "weeks": weeks(R, cells), "sources": sources(R) if seed % 5 == 0 else None, "plan": plan(R)}
        sums[seed] = {k: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()[:16] for k, v in got.items()}
        if len(bad) > before:
            print("   with seed", seed)
    if len(sys.argv) > 3:
        json.dump(sums, open(sys.argv[3], "w"), indent=0)
    print("%s: %d networks, %d problems" % ("FAIL" if bad else "PASS", runs, len(bad)))
    sys.exit(bool(bad))
