"""Known answers: python3 tests/known_answers.py compares everything that the calculations give for a made-up network with
tests/known_answers.json. No QGIS needed. A difference means that results changed. When that is meant to be, write the new answers with
python3 tests/known_answers.py new, and say in CHANGELOG.md what is counted in another way."""
import datetime
import hashlib
import importlib
import json
import os
import random
import sqlite3
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from same_answer import C, F, H, LEVELS, M_HEADS, M_WANTED, OUT, P, W, W_HEADS, W_WANTED, network, to_csv, to_excel, openpyxl

FILE = os.path.join(HERE, "known_answers.json")
answers = {}


def plain(x):
    """Without what differs from computer to computer: the order of a set, the last digits of a number."""
    if isinstance(x, dict):
        return {str(k): plain(v) for k, v in sorted(x.items(), key=lambda i: str(i[0]))}
    if isinstance(x, (set, frozenset)):
        return sorted((plain(v) for v in x), key=str)
    if isinstance(x, (bytes, bytearray)):
        return bytes(x).hex()
    if isinstance(x, (datetime.date, datetime.datetime)):
        return x.isoformat()
    if isinstance(x, bool) or x is None or isinstance(x, (str, int)):
        return x
    if isinstance(x, (list, tuple)) or hasattr(x, "__iter__"):
        return [plain(v) for v in x]
    return round(float(x), 5) + 0.0


def note(name, x):
    """x, or what asking for it gives. A mistake is an answer too."""
    if callable(x):
        try:
            x = x()
        except Exception as e:
            x = "%s: %s" % (type(e).__name__, str(e).replace(OUT, ""))
    text = json.dumps(plain(x), sort_keys=True)
    answers[name] = [hashlib.sha256(text.encode()).hexdigest()[:12], text[:100].encode("ascii", "replace").decode()]
    return x


def words():
    for name, f, values in (
            ("to_float", C.to_float, [None, "", " 1,5 ", "1.5", "1,000.5", "x", "nan", "inf", "-105", 7]), ("to_int", C.to_int, ["3.9", "", "x", "4"]),
            ("make_key", C.make_key, [None, "", "ab 1-L2", "ab_1-RC3", "AB1-2", "-", "x-l1y", "Cell-R12"]), ("dbm", C.dbm, ["-140", "-140.1", "-40", "-39.9", "", "-105"]),
            ("to_index", C.to_index, ["97%", "97.5", 5, "", None]), ("beam_type", C.beam_type, [["A-L1"], ["A-LC1"], ["A-RC1", "A-L1"], ["A-1"], [None, ""]]),
            ("on_earth", lambda p: C.on_earth(*p), [(0, 0), (0, 1), (90, 180), (90.1, 0), (0, 180.1), (None, 1), (-90, -180), (1, None)]),
            ("code", H.code, [None, -140, -150, -40, -30, -105, -104.9, -104.7]), ("key", H.key, [" A_b  C ", None, "", "a"]),
            ("first_day", W.first_day, ["2027WK01", "2027WK02", "2026WK52", "2028WK10", "x", ""]), ("week_number", W.week_number, ["2026WK51", "2027WK01", "2027WK02", "x"]),
            ("from_calendar", W.from_calendar, ["2026WK53", "2026WK52", "2027WK01", "2020WK53", "x"]),
            ("wedge", lambda a: C.wedge_points(120.5, 16, *a), [(0, 30, .01), (350, 65, .02), (90, 3, 1)]), ("distance", lambda a: F.distance_m(*a), [(15, 120, 15, 121), (15, 120, 16, 120), (15, 120, 15, 120)]),
            ("rating", lambda a: F.rating(*a), [(s, n) for s in (0, 1, 2, 4, 6, 8, 12, 20, 40, 80) for n in range(1, 8)])):
        note("word " + name, [note_one(f, v) for v in values])
    today = datetime.date(2027, 1, 20)
    for k, heads in enumerate((LEVELS, ["21-Dec", "22-Dec", "23-Dec"], ["01/05", "01/06"], ["20261221", "20261222"], ["Level 2026-12-21", "Level 2026-12-22"], ["21.12.26", "22.12.26"], ["12/21/2026", "12/23/2026"],
                               ["a", "b"], [], ["Dec 31", "Jan 1"], ["30-January", "31-January"], ["05/06/2026", "06/06/2026"], ["12/21/2026"])):
        note("dates %d" % k, lambda: C.header_dates(heads, today))
    note("newest day", lambda: [C.newest_day(h) for h in (LEVELS, LEVELS[:6], ["x"] + LEVELS + ["12/28/2026"], [])])
    for shares in (None, [None] * 7, [1] * 7, [0, .2, .3, .5, 1, None, 1], [.71] * 7, [.7] * 7):
        note("weekday text %s" % shares, [H.weekday_text(shares, n) for n in (1, 3)])
    note("states", [H.History.state([{"bad": b} for b in row]) for row in ([], [0], [2], [0, 1], [1, 1], [1, 0], [0, 0], [1, 0, 1], [1, 0, 0], [0, 0, 1])])
    note("header lines", [C.find_header(x, W_WANTED) for x in (["a,b", ",".join(W_HEADS)], ["", "x;y;z", "1;2;3"], ["a"], [], [";".join(W_HEADS[::-1])])])


def note_one(f, v):
    try:
        return f(v)
    except Exception as e:
        return type(e).__name__


def tables(R):
    """Files with daily levels, a Health Index, its title in the line above, and columns that only look like it."""
    weekly, master = network(R)
    health = ["HI " + d for d in LEVELS]
    for r in weekly:
        for d, h in zip(LEVELS, health):
            r[h] = round((60 if r[d] > -105 else 92) + R.uniform(-3, 3), 1) if R.random() > .04 else ""
    for name, heads, above in (("none", W_HEADS, []), ("named", W_HEADS + health, []), ("with an average", W_HEADS + ["Avg"] + health, ["Report"]), ("levels missing", W_HEADS[:6], [])):
        path = to_csv("k", weekly, heads, above=above)
        w, m = C.read_table(path, None, W_WANTED), C.read_table(to_csv("km", master, M_HEADS), None, M_WANTED, keep=C.master_columns)
        cells, info = note("cells, " + name, lambda: C.cell_levels(w, m))
        note("what was read, " + name, C.what_was_read(info))
        note("columns, " + name, [C.level_columns(w), C.level_columns(w, w.col("Days >-105")), C.health_columns(w, LEVELS), w.above, w.skipped, C.week_of_file(w) if info["week"] else ""])
    w = C.read_table(path, None, W_WANTED)
    for days, width in ((1, 30), (4, 65), (7, 65)):
        res = C.run_pipeline(w, m, C.DEFAULT_COLS, {"min_days": days, "table": True})
        note("wedges, %d days" % days, {k: [dict(x) if isinstance(x, dict) else x.all() if hasattr(x, "all") else x for x in v] if isinstance(v, list) else str(type(v)) for k, v in res.items() if k != "cells"})
    for wrong in ("no such column", "swapped"):
        a, b = (C.Table(["x"], [{"x": 1}]), m) if wrong != "swapped" else (m, w)
        note("files that are " + wrong, lambda: C.check_files(a, b, C.DEFAULT_COLS))
    note("look at", [C.look_at(path), C.look_at(to_csv("k16", weekly[:5], W_HEADS, "\t", "utf-16"))])
    if openpyxl:
        x = to_excel("k", weekly, W_HEADS + health)
        t = C.read_table(x, None, W_WANTED, kept=os.path.join(OUT, "kept.bin"))
        again = C.read_table(x, None, W_WANTED, kept=os.path.join(OUT, "kept.bin"))
        # no note of openpyxl, as it is not everywhere: it has to be the same as the CSV file
        same = [[r.get(h) or "" for h in W_HEADS[:5]] for r in t.rows] == [[r.get(h) or "" for h in W_HEADS[:5]] for r in again.rows] and len(t.rows) == len(w.rows)
        if not same:
            answers["the kept workbook"] = ["differs", ""]
    return C.cell_levels(w, m)[0], m


def saved_weeks(R):
    """Sixteen weeks with everything that changes what is kept: a gap, indoor cells that are learned late, moved sites, territories,
    a week that is replaced by a file with other sites, an older week that comes last, a week taken out."""
    Area = type(C.code and __import__("toolkit.territory", fromlist=["Area"]).Area("T1", "", "", ""))
    h = H.History(os.path.join(OUT, "known.sqlite"))
    note("news without weeks", h.news("2026WK40", []))

    def week_of(n, sites, daily=True, learn=False):
        cells = []
        for s in sites:
            for k in range(1 + s % 4):
                turn = random.Random("%d %d %d" % (n, s, k))
                days = turn.choice([0, 0, 2, 4, 6, 7]) if s % 5 else 0
                inside = (s + k) % 7 == 0
                cells.append({"cell": "C%03d-%d" % (s, k), "bcf": "Site_%03d" % s, "days": days, "level": None if s % 11 == 0 else -112. + 2 * days + k,
                              "lat": None if s % 13 == 0 else 15 + s * .01 + (.01 if n > 46 and s == 8 else 0), "lon": 120.5 + s * .01, "territory": "T%d" % (1 + s % 5) if s % 6 else "",
                              "area": Area("T%d" % (1 + s % 5), "NORTH %d" % (s % 3), "TOWN %d" % (s % 9), "V%d" % (s % 2)) if s % 4 else None,
                              "coverage": ("indoor" if learn else "") if inside else "both" if s % 17 == 0 else "outdoor", "drop": (days * 3.5 - 4) if days >= 4 and s % 2 else None,
                              "daily": H.pack([(-100. if (d + s) % 7 < days else -112.) if (d + k) % 6 else None for d in range(7)]) if daily else None})
        return cells
    monday = datetime.date(2026, 9, 28)
    everyone = list(range(1, 41))
    for n in range(40, 56):
        if n == 44:
            continue
        day = monday + datetime.timedelta(7 * (n - 40))
        dates = [day + datetime.timedelta(d) for d in range(7)]
        sites = everyone if n % 3 else [s for s in everyone if s % 6 != 1]
        cells = week_of(n, sites, daily=n != 50, learn=n >= 48)
        note("news %d" % n, h.news(W.week_name(day), cells))
        h.save(W.week_name(day), cells, dates if n != 47 else ())
        if n in (41, 48, 55):
            everything(h, "after %d" % n, sites)
    h.save("2027WK01", week_of(99, [1, 2, 50, 51], learn=True))
    h.save("2026WK30", week_of(30, [3, 4, 60], learn=True))
    note("news of an older week", h.news("2026WK30", week_of(30, [3, 4, 61])))
    note("removed", h.remove("2026WK49"))
    note("removed what is not there", h.remove("2020WK01"))
    everything(h, "at the end", everyone)
    h.save_names([("Alpha", "P1", "Site_001"), ("Beta", "P2", "Site_002"), ("Beta", "P2", "Site_002")], "sign 1")
    note("the sign of the names", h.names_of()[0])
    db = sqlite3.connect(h.path)
    for table, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table' ORDER BY name").fetchall():
        if table != "daily":                  # packed by zlib, which differs by version. daily() reads it
            note("table " + table, sorted(db.execute("SELECT * FROM " + table).fetchall(), key=str))
    db.close()
    old = H.OUTDOOR_ONLY
    H.OUTDOOR_ONLY = False
    try:
        h.save("2027WK06", week_of(56, everyone, learn=True))
        everything(h, "with indoor cells again", everyone)
    finally:
        H.OUTDOOR_ONLY = old


def everything(h, when, sites):
    names = ["Site_%03d" % s for s in sites]
    line = note("timeline " + when, lambda: [dict(w, rows=w["rows"]) for w in h.timeline()])
    newest = line[-1]["week"]
    for name, ask in (("areas", h.areas), ("places", h.all_places), ("coverage", h.coverage), ("places of some", lambda: h.places(names[:9] + ["nobody"])), ("area of one", lambda: [h.area(n) for n in names[:12] + ["nobody"]]),
                      ("weekdays", lambda: [h.weekdays(names, n) for n in (1, 2, 4)]), ("daily", lambda: [h.daily(newest, n) for n in (1, 3, 5)]), ("impact", lambda: h.impact(newest)),
                      ("impact of one", lambda: [h.site_impact(newest, n) for n in names[:15] + ["nobody"]]), ("one site", lambda: [h.site(n, k) for n in names[:12] + ["nobody"] for k in (3, 8)]),
                      ("weeks of", lambda: h.weeks_of(names[:20] + ["nobody"])),
                      ("proof", lambda: [H.proof(h.weeks_of([n]), v, u) for n in names for v, u in (("2026WK42", ""), ("2026WK45", "2026WK46"), ("2026WK52", ""), ("2026WK01", ""), (newest, ""))])):
        note("%s %s" % (name, when), ask)
    fresh = H.History(h.path)
    while fresh.prepare(10):
        pass
    note("prepared " + when, [fresh.ready(x) for x in ("areas", "timeline", "all_places")] + [fresh.timeline() == line])


def found_sources(R, cells, master):
    note("sites of the masterlist", lambda: sorted(C.read_sites(master), key=str))
    for turn in range(3):
        near, lat0, lon0 = [], 15.5, 120.9
        src = [(lat0 + R.uniform(-.015, .015), lon0 + R.uniform(-.015, .015)) for _ in range(1 + turn)]
        for i in range(64):
            la, lo = lat0 + (i // 8 - 4) * .0072, lon0 + (i % 8 - 4) * .0075
            for k in range(3):
                az = (i * 37 + k * 120) % 360
                power = 10 ** -11.4
                for s in src:
                    dy, dx = (s[0] - la) * 111320, (s[1] - lo) * 107270
                    r, off = max(80, (dx * dx + dy * dy) ** .5), abs((__import__("math").degrees(__import__("math").atan2(dx, dy)) - az + 180) % 360 - 180)
                    power += 10 ** ((-98 - 35 * __import__("math").log10(r / 1000) - min(23, 12 * (off / 65) ** 2)) / 10)
                near.append({"cell": "S%02d-%d" % (i, k), "bcf": "S%02d" % i, "lat": la, "lon": lo, "azimuths": [az], "band": "L%d" % (k % 2), "level": 10 * __import__("math").log10(power)})
        note("sources %d" % turn, lambda: [[round(s["lat"], 3), round(s["lon"], 3), s["rating"], sorted(s["cells"])] for s in F.find_sources(near)])


def plans(R):
    for n in range(12):
        cands = [{"site": "S%d" % i, "score": round(R.random(), 3), "at": (15 + R.random(), 120 + R.random()), "weekdays": R.choice([None, [R.choice([None, 0., .5, 1.]) for _ in range(7)]])} for i in range(3 * n)]
        days = {"2026-12-%d" % d: [{"at": (15, 120)}] * R.randrange(7) for d in range(28, 32)}
        note("plan %d" % n, lambda: {d: [c["site"] for c in v] for d, v in P.spread(cands, days, lambda stops: len(stops) <= 5).items()})


def names_and_places(R):
    N, T = (importlib.import_module("toolkit." + x) for x in ("site_names", "territory"))
    note("columns with a name", [N.plaid_column(h, c) for h, c in ((["Site PLAID", "PLA ID (new)", "x"], ""), (["a", "b"], "b"), (["a"], "b"))] + [N.name_columns(h, b) for h, b in ((["Site Name", "x", "BCF", "Site PLAID Name", "My Site Name", "SITE"], None), (["SITE", "a"], "a"))])
    rows = [dict(zip(("PLAID", "BCF Name", "Site Name"), x)) for x in (("P1", "ALPHA", "ALPHA NORTH"), ("p1", "ALPHA", "ALPHA NORTH"), ("P2", "BETA_2", "BETA TOWN"), ("n/a", "GAMMA", "GAMMA"), ("P4", "", "DELTA (OLD)"), ("P5", "ALPHA", "ALPHA SOUTH"), ("P6", "EPSILON", ""), (None, "ZETA", "ZETA"))]
    got = note("names of sites", N.read(rows, "PLAID", ["BCF Name", "Site Name"]))
    note("names without a PLAID column", N.read(rows, None, ["BCF Name"]))
    s = N.SiteNames(got)
    texts = ["ALPHA", "alpha north", "ALPHA_NORTH", "Beta2", "T1 - BETA TOWN", "BETA TOWN (old)", "P4", "DELTA", "GAMMA", "", None, "EPSILON - 2", "EPSILOM", "BCF: EPSILON", "12", "alphanorth south", "zz - EPSILON - NORTH"]
    note("sites that are found", [[list(s.find(t)), s.knows(t), s.like(t), N.parts(t), s.same(t), s.inside(t), s.piece(t)] for t in texts])
    places = ["T1.ABC.NORTH.TOWN", "T2_XY_SOUTH PROVINCE_ST. TOWN", "NORTH.TOWN", "TERRITORY 3", "3.NORTH.TOWN", "T4", "", None, "T5/ABC/EAST/TOWN A/B", "T1.ABC.N. EAST.TOWN", "REGION 1.NORTH.TOWN", "t 2.north . town", "T6.X.Y", "N/A", "T1;AB;WEST"]
    note("places", [[T.parse(a, b), T.split_place(a), T.split_place(a, "ST TOWN"), T.split_place(a, "TOWN")] for a in places for b in ("", "T3.X.Y.Z")])
    areas = [T.Area(c, p, t, "") for c in ("T1", "T2", "") for p, t in (("NORTH", "TOWN A"), ("NORTH", "TOWN B"), ("", ""), ("SOUTH", "O'TOWN"))]
    for chosen in (("", "", ""), ("T1", "", ""), ("T1", "NORTH", ""), ("", "NORTH", "TOWN B"), ("T9", "WEST", ""), ("", "SOUTH", "O'TOWN")):
        note("chosen %s" % (chosen,), [[a for a in some if T.picker(chosen, some)(a)] for some in (areas, [T.NOWHERE, T.Area("T2", "", "", "")])] + [T.subset(chosen, known, p) for known in ([], ["T1"]) for p in (False, True)])
    note("what a layer holds", [T.area_values(areas), T.area_values([]), T.field_value([])])
    ground = P.Ground([{"at": (15 + R.random() * .1, 120 + R.random() * .1), "score": R.randrange(1, 9), "radius": R.choice([500, 1500]), "name": n} for n in range(150)])
    for taken, count in (([], 5), ([], 200), ([(15.05, 120.05, 3.)], 10), ([(15, 120, .5), (15.1, 120.1, 2)], 7)):
        note("best circles %d %d" % (len(taken), count), ground.shortlist(taken, count))
    note("sites in a circle", [[sorted(ground.inside((15.05, 120.05), r)), ground.limit((15.05, 120.05), r)] for r in (.3, 1, 4)])
    note("good days", [P.good_day({"weekdays": w}, "2026-12-29", ["2026-12-29", "2026-12-30", "2027-01-02"]) for w in (None, [None] * 7, [0, .5, 1, 0, 0, .2, 0], [0] * 7, [1, None, 1, 1, 1, 1, 1])])


if __name__ == "__main__":
    R = random.Random(2027)
    words()
    cells, master = tables(R)
    saved_weeks(R)
    found_sources(R, cells, master)
    plans(R)
    names_and_places(R)
    if sys.argv[1:] == ["new"]:
        with open(FILE, "w", encoding="utf-8") as f:
            f.write("{\n" + ",\n".join("%s: %s" % (json.dumps(k), json.dumps(v)) for k, v in sorted(answers.items())) + "\n}\n")
        print("%d answers written" % len(answers))
        sys.exit()
    known = json.load(open(FILE, encoding="utf-8"))
    bad = [k for k in sorted(set(known) | set(answers)) if known.get(k, [0])[0] != answers.get(k, [1])[0]]
    for k in bad:
        print("FAIL %s: was %s, now %s" % (k, known.get(k), answers.get(k)))
    print("%s %d known answers, %d are different" % ("FAIL" if bad else "PASS", len(known), len(bad)))
    sys.exit(bool(bad))
