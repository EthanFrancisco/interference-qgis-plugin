"""Remembers every weekly run, so weeks can be compared. One small SQLite file in the QGIS user profile."""
import contextlib
import os
import sqlite3

LIMIT_DAYS = 4            # interfered = 4 days or more, as in every tool


def key(bcf):
    return " ".join(str(bcf or "").replace("_", " ").split()).lower()


class History:
    def __init__(self, path):
        self.path = path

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

    def site(self, bcf, weeks=8):
        """The last saved weeks of one site, oldest first."""
        if not os.path.isfile(self.path):
            return []
        with self._open() as db:
            rows = db.execute("SELECT week, name, cells, bad, days, level, lat, lon FROM sites WHERE site = ?"
                              " ORDER BY week DESC LIMIT ?", (key(bcf), weeks)).fetchall()
        names = ("week", "name", "cells", "bad", "days", "level", "lat", "lon")
        return [dict(zip(names, r)) for r in reversed(rows)]
