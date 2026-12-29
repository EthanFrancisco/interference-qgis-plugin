"""Remembers every weekly run, so weeks can be compared. One small SQLite file in the QGIS user profile."""
import contextlib
import os
import sqlite3

LIMIT_DAYS = 4            # interfered = 4 days or more, as in every tool
KEEP_WEEKS = 26           # how far back the weeks are compared
STATES = ("New", "Came back", "Still", "Cleared", "First week")


def key(bcf):
    return " ".join(str(bcf or "").replace("_", " ").split()).lower()


class History:
    def __init__(self, path):
        self.path = path
        self.kept = {}                        # answers that stay the same until the file changes
        self.known = {}                       # answers of site(), for the moments that a week is being saved

    def keep(self, name, work):
        try:
            info = os.stat(self.path)
        except OSError:
            return []
        stamp = (info.st_mtime_ns, info.st_size)
        if self.kept.get(name, (None,))[0] != stamp:
            try:
                self.kept[name] = (stamp, work())
            except sqlite3.OperationalError:  # a week is being saved right now, the older answer has to do
                return self.kept.get(name, (None, []))[1]
        return self.kept[name][1]

    @contextlib.contextmanager
    def _open(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        db = sqlite3.connect(self.path, timeout=5)
        try:
            db.executescript(
                "CREATE TABLE IF NOT EXISTS sites (week TEXT, site TEXT, name TEXT, cells INTEGER, bad INTEGER,"
                " days INTEGER, level REAL, lat REAL, lon REAL, PRIMARY KEY (week, site)) WITHOUT ROWID;"
                "CREATE INDEX IF NOT EXISTS by_site ON sites (site, week);"
                "CREATE TABLE IF NOT EXISTS cells (week TEXT, cell TEXT, site TEXT, days INTEGER, level REAL,"
                " PRIMARY KEY (week, cell)) WITHOUT ROWID;")
            yield db
            db.commit()                       # not reached after an error, so a week is saved whole or not at all
        finally:
            db.close()

    @contextlib.contextmanager
    def _look(self):
        """For reading on a click: raises sqlite3.OperationalError at once when a week is being saved."""
        db = sqlite3.connect(self.path, timeout=0.02)
        try:
            yield db
        finally:
            db.close()

    def save(self, week, cells):
        """Keep one week: a row for each site, clean ones too, and a row for each cell with a bad day.
        Running the same week again replaces its sites, and leaves sites that only another file had."""
        sites = {}
        for c in cells:
            if not key(c["bcf"]):
                continue
            s = sites.setdefault(key(c["bcf"]), [str(c["bcf"]).strip(), 0, 0, 0, None, None, None])
            s[1] += 1
            s[2] += c["days"] >= LIMIT_DAYS
            s[3] = max(s[3], c["days"])
            if c["level"] is not None:
                s[4] = c["level"] if s[4] is None else max(s[4], c["level"])
            if s[5] is None and c["lat"] is not None:
                s[5], s[6] = c["lat"], c["lon"]
        with self._open() as db:
            gone = [(week, k) for k in sites]
            db.executemany("DELETE FROM sites WHERE week = ? AND site = ?", gone)
            db.execute("CREATE INDEX IF NOT EXISTS cells_by_site ON cells (week, site)")
            db.executemany("DELETE FROM cells WHERE week = ? AND site = ?", gone)
            db.executemany("INSERT INTO sites VALUES (?,?,?,?,?,?,?,?,?)", [[week, k] + v for k, v in sites.items()])
            db.executemany("INSERT OR REPLACE INTO cells VALUES (?,?,?,?,?)",
                           [(week, c["cell"], key(c["bcf"]), c["days"], c["level"]) for c in cells if c["days"] > 0])

    def _read(self, ask):
        """The answer of ask(db), or None when there is no file yet or a week is being saved right now.
        A click must never wait for that: the site card is read again when the search is done."""
        if not os.path.isfile(self.path):
            return None
        db = sqlite3.connect(self.path, timeout=0.02)
        try:
            return ask(db)
        except sqlite3.OperationalError:
            return None
        finally:
            db.close()

    def places(self, names):
        """[(lat, lon)] of these sites in their last saved week. Sites without a place are left out."""
        rows = self._read(lambda db: [
            db.execute("SELECT lat, lon FROM sites WHERE site = ? ORDER BY week DESC LIMIT 1", (key(n),)).fetchone()
            for n in names]) or []
        return [r for r in rows if r is not None and r[0] is not None]

    def site(self, bcf, weeks=8):
        """The last saved weeks of one site, oldest first."""
        rows = self._read(lambda db: db.execute(
            "SELECT week, name, cells, bad, days, level, lat, lon FROM sites WHERE site = ?"
            " ORDER BY week DESC LIMIT ?", (key(bcf), weeks)).fetchall())
        if rows is None:
            return self.known.get((key(bcf), weeks), [])
        names = ("week", "name", "cells", "bad", "days", "level", "lat", "lon")
        out = self.known[key(bcf), weeks] = [dict(zip(names, r)) for r in reversed(rows)]
        return out

    @staticmethod
    def state(weeks):
        """New, Still, Cleared, Came back or Clean for the last of these weeks of one site."""
        bad = [w["bad"] > 0 for w in weeks]
        if len(bad) < 2:
            return "Interfered" if bad and bad[0] else "Clean"
        if bad[-1]:
            return "Still" if bad[-2] else "Came back" if any(bad[:-1]) else "New"
        return "Cleared" if bad[-2] else "Clean"

    def timeline(self):
        """Every site that is interfered or has just cleared, for each of the last saved weeks.

        Returns [{week, sites, missing, rows}], oldest first. A site is compared with the last earlier week that
        has it. missing = sites that were interfered then and are not in the file of this week, so nobody knows.
        """
        return self.keep("timeline", self._timeline)

    def _timeline(self):
        with self._look() as db:
            weeks = [w for w, in db.execute("SELECT DISTINCT week FROM sites ORDER BY week DESC LIMIT ?", (KEEP_WEEKS,))][::-1]
            out, last, ever = [], {}, set()   # last: site -> interfered cells the last time it was seen
            for week in weeks:
                rows, seen = [], set()
                for site, name, cells, bad, days, level, lat, lon in db.execute(
                        "SELECT site, name, cells, bad, days, level, lat, lon FROM sites WHERE week = ?", (week,)):
                    seen.add(site)
                    before = last.get(site)
                    last[site] = bad
                    if bad:
                        state = ("First week" if before is None else "Still" if before
                                 else "Came back" if site in ever else "New")
                        ever.add(site)
                    elif before:
                        state = "Cleared"
                    else:
                        continue
                    rows.append({"site": site, "name": name, "state": state, "cells": cells, "bad": bad, "before": before,
                                 "days": days, "level": level, "lat": lat, "lon": lon})
                rows.sort(key=lambda r: (-r["bad"], -(r["before"] or 0), r["name"]))
                out.append({"week": week, "sites": len(seen), "rows": rows,
                            "missing": sum(1 for k, bad in last.items() if bad and k not in seen)})
        return out

    def weeks_of(self, sites):
        """{week: {"sites": sites in the file, "cells": {cell: (site, days, level)}}} for these sites. Cells without
        a bad day are left out."""
        keys = [key(s) for s in sites]
        if not keys or not os.path.isfile(self.path):
            return {}
        out = {}
        with self._open() as db:
            for n in range(0, len(keys), 500):
                part = keys[n:n + 500]
                marks = ",".join("?" * len(part))
                for week, site in db.execute("SELECT week, site FROM sites WHERE site IN (%s)" % marks, part):
                    out.setdefault(week, {"sites": set(), "cells": {}})["sites"].add(site)
                for week in list(out):
                    for cell, site, days, level in db.execute(
                            "SELECT cell, site, days, level FROM cells WHERE week = ? AND site IN (%s)" % marks, [week] + part):
                        out[week]["cells"][cell] = (site, days, level)
        return dict(sorted(out.items()))

    def all_places(self):
        """(name, lat, lon) of every site, from the newest week that has it."""
        return self.keep("places", self._all_places)

    def _all_places(self):
        with self._look() as db:
            return db.execute("SELECT name, lat, lon, MAX(week) FROM sites WHERE lat IS NOT NULL GROUP BY site").fetchall()


def proof(weeks, visit_week):
    """Did the cells recover after a visit? weeks is what weeks_of() returns.

    Compares the last saved week before the week of the visit with the newest one after it. The week of the visit
    has days from both sides, so it does not count. Returns a dict with verdict, before, after, cells and trend.
    """
    limit = LIMIT_DAYS
    before = max((w for w in weeks if w < visit_week), default="")
    after = max((w for w in weeks if w > visit_week), default="")
    trend = [(w, sum(1 for c in v["cells"].values() if c[1] >= limit)) for w, v in weeks.items()]
    out = {"before": before, "after": after, "cells": [], "trend": trend, "unknown": 0, "new": 0, "bad": 0, "cleared": 0}
    if not before:
        return dict(out, verdict="No week before")
    was = {c: v for c, v in weeks[before]["cells"].items() if v[1] >= limit}
    out["bad"] = len(was)
    now = weeks[after] if after else {"sites": set(), "cells": {}}
    for cell, (site, days, level) in sorted(was.items(), key=lambda i: (-i[1][1], i[0])):
        known = site in now["sites"]
        then = now["cells"].get(cell, (site, 0, None)) if known else (site, None, None)
        out["cells"].append({"cell": cell, "site": site, "days": days, "level": level, "after": then[1], "after_level": then[2]})
        out["unknown"] += after != "" and not known
        out["cleared"] += known and then[1] < limit
    if not was:
        return dict(out, verdict="Was clean")
    if not after:
        return dict(out, verdict="Waiting")
    out["new"] = sum(1 for c, v in now["cells"].items() if v[1] >= limit and c not in was)
    known = out["bad"] - out["unknown"]
    share = out["cleared"] / known if known else 0
    verdict = "Not in the file" if not known else "Cleared" if share == 1 else "Better" if share >= 0.5 else "Not yet"
    if verdict == "Cleared" and out["unknown"]:
        verdict = "Better"                    # some of its cells can't be checked, so don't claim all
    return dict(out, verdict=verdict)
