"""Remembers every weekly run, so weeks can be compared. One small SQLite file in the QGIS user profile."""
import collections
import contextlib
import datetime
import functools
import os
import sqlite3
import time
import zlib

from .site_names import SiteNames
from .territory import CHOICES, Area
from .turns import in_turns
from .weeks import from_calendar, week_number

LIMIT_DAYS = 4            # interfered = 4 days or more, as in every tool
KEEP_WEEKS = 26           # how far back the weeks are compared
OUTDOOR, INDOOR = "outdoor", "indoor"
OUTDOOR_ONLY = True       # False counts indoor cells again. The next run then brings back what was set aside
KEEP_DAILY = 5            # weeks of which the daily levels of every cell are kept, for the day pattern
MISSING = 255             # in the daily levels: 0 = -140 dBm, 200 = -40 dBm
OVER = 70                 # over -105 dBm in the daily levels
QUIET = 0.3               # a weekday with a smaller share of bad cells than this is a quiet one
WAIT = 15                 # seconds to wait for another QGIS that saves a week, only in the background
DAYS = ("Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun")
MOVED = 0.002             # degrees, about 200 m: a site that is this far from its old place was moved in the masterlist
PART = 3000               # sites to read at a time
STATES = ("New", "Came back", "Still", "Cleared", "First week")
FIRST = STATES[-1]


@functools.lru_cache(maxsize=65536)           # the same names come back in every list
def key(bcf):
    return " ".join(str(bcf or "").replace("_", " ").split()).lower()


def state_text(state, week):
    """What people read for a state. A site that no earlier week has gets the week itself, there is nothing to compare."""
    return week if state == FIRST else state


def code(level):
    return MISSING if level is None else max(0, min(200, int(round((level + 140) * 2))))


def pack(levels, codes=None):
    """Daily levels as bytes, half a dB each. None = no level that day. codes = levels that are worked out already."""
    return bytes([code(v) for v in levels] if codes is None else [codes[v] for v in levels])


def weekday_text(shares, weeks):
    """In words on which weekdays a site was bad, "" when it is not known."""
    known = [i for i in range(7) if shares and shares[i] is not None]
    if not known:
        return ""
    quiet = [DAYS[i] for i in known if shares[i] < QUIET]
    text = "Quiet on " + ", ".join(quiet) if quiet else "Bad on every day" if min(shares[i] for i in known) > 1 - QUIET \
        else "No day was really quiet"
    return "%s (%d week%s)" % (text, weeks, "" if weeks == 1 else "s")


class Week(dict):
    """A saved week. Its rows are made when someone looks at it: with 26 weeks most are never opened."""

    def __init__(self, found, **values):
        super().__init__(values)
        self.found = found

    def __missing__(self, name):
        if name != "rows":
            raise KeyError(name)
        rows = [{"site": site, "name": label, "state": state, "cells": cells, "bad": bad, "before": before, "run": run,
                 "days": days, "level": level, "lat": lat, "lon": lon}
                for (site, label, cells, bad, days, level, lat, lon), before, state, run in self.found]
        rows.sort(key=lambda r: (-r["bad"], -(r["before"] or 0), r["name"]))
        self[name] = rows
        self.found = None
        return rows


COUNTED = 1                       # the user_version of files with the week names of weeks.py
WITH_WEEKS = ("sites", "cells", "impact", "daily", "weekdays")
TABLES = (
    "CREATE TABLE IF NOT EXISTS sites (week TEXT, site TEXT, name TEXT, cells INTEGER, bad INTEGER,"
    " days INTEGER, level REAL, lat REAL, lon REAL, PRIMARY KEY (week, site)) WITHOUT ROWID;"
    "CREATE INDEX IF NOT EXISTS by_site ON sites (site, week);"
    "CREATE TABLE IF NOT EXISTS cells (week TEXT, cell TEXT, site TEXT, days INTEGER, level REAL,"
    " PRIMARY KEY (week, cell)) WITHOUT ROWID;"
    "CREATE TABLE IF NOT EXISTS impact (week TEXT, site TEXT, points REAL, PRIMARY KEY (week, site)) WITHOUT ROWID;"
    "CREATE TABLE IF NOT EXISTS daily (week TEXT PRIMARY KEY, days INTEGER, cells BLOB, levels BLOB);"
    "CREATE TABLE IF NOT EXISTS territories (site TEXT PRIMARY KEY, code TEXT) WITHOUT ROWID;"
    "CREATE TABLE IF NOT EXISTS areas (site TEXT PRIMARY KEY, province TEXT, town TEXT, vendor TEXT) WITHOUT ROWID;"
    "CREATE TABLE IF NOT EXISTS site_names (name TEXT, plaid TEXT, site TEXT, PRIMARY KEY (name, plaid, site)) WITHOUT ROWID;"
    # shares: for Monday to Sunday the part of the interfered cells that was bad, 0 to 100, MISSING = not known
    "CREATE TABLE IF NOT EXISTS weekdays (site TEXT, week TEXT, shares BLOB, PRIMARY KEY (site, week)) WITHOUT ROWID;")


def in_use(error):
    """Says it in plain words when another program holds the file."""
    if isinstance(error, sqlite3.OperationalError) and ("locked" in str(error) or "busy" in str(error)):
        raise sqlite3.OperationalError("the saved weeks are in use by another QGIS. Try again when it has finished") from error


class History:
    def __init__(self, path):
        self.path = path
        self.names = None                     # see names_of()
        self.kept = {}                        # name -> (stamp, answer), good until the file changes
        self.begun = {}                       # name -> (stamp, builder), the answers that prepare() works on
        self.pause = 0.0                      # prepare() does nothing until then
        self.read = (None, {})                # (stamp, sites), what weeks_of() has read
        self.known = {}                       # answers of site(), for the moments that a week is being saved
        self.counted = False                  # the names of the weeks are as the team counts them, see _count_again()
        self.damaged = ""                     # the name of a damaged file that was put aside, until someone was told

    def _look_into(self, error):
        """After an error: a damaged file, for example after a power cut, is put aside so that a new one can begin."""
        if type(error) is not sqlite3.DatabaseError:      # its subclasses are for a busy file and mistakes in a question
            return
        db = sqlite3.connect(self.path, timeout=5)
        try:
            fine = db.execute("PRAGMA quick_check(1)").fetchone()[0] == "ok"
        except sqlite3.OperationalError:
            fine = True                       # busy, so it is not known
        except sqlite3.DatabaseError:
            fine = False
        finally:
            db.close()
        if not fine:
            aside = "%s_damaged_%s.sqlite" % (os.path.splitext(self.path)[0], datetime.datetime.now().strftime("%Y%m%d_%H%M%S"))
            try:
                os.replace(self.path, aside)
                self.damaged = aside
            except OSError:                   # another QGIS has it open, try again later
                self.pause = time.monotonic() + 60
        raise sqlite3.OperationalError("the file with the saved weeks could not be read") from error

    def _stamp(self):
        """Changes when the file changes. None when there is no file yet."""
        try:
            info = os.stat(self.path)
        except OSError:
            return None
        return info.st_mtime_ns, info.st_size

    def _steps(self, name, stamp):
        """The builder of this answer: the one that prepare() has begun, or a new one."""
        begun = self.begun.pop(name, None)
        return begun[1] if begun is not None and begun[0] == stamp else getattr(self, "_" + name)()

    def work(self, name):
        """Builds this answer step by step, for who does not want to wait for all of it at once."""
        stamp = self._stamp()
        if stamp is not None and self.kept.get(name, (None,))[0] != stamp:
            self.kept[name] = (stamp, (yield from self._steps(name, stamp)))

    def keep(self, name):
        if self._stamp() is None:
            return []
        if not self.ready(name):
            try:
                for _ in self.work(name):
                    pass
            except sqlite3.OperationalError:  # a week is being saved right now, the older answer has to do
                pass
        return self.kept.get(name, (None, []))[1]

    def ready(self, name):
        """Is this answer there already, or is there nothing to read?"""
        stamp = self._stamp()
        return stamp is None or self.kept.get(name, (None,))[0] == stamp

    def prepare(self, seconds):
        """Work on the big answers for this long, so they are there before someone asks. False when all are ready."""
        end, stamp = time.monotonic() + seconds, self._stamp()
        if stamp is None:
            return False
        if time.monotonic() < self.pause:
            return True
        for name in ("areas", "timeline", "all_places"):
            if self.kept.get(name, (None,))[0] == stamp:
                continue
            steps = self._steps(name, stamp)
            try:
                while time.monotonic() < end:
                    next(steps)
                self.begun[name] = (stamp, steps)
            except StopIteration as done:
                self.kept[name] = (stamp, done.value)
            except sqlite3.OperationalError:
                self.pause = max(self.pause, time.monotonic() + 0.3)    # a week is being saved, begin again later
            return True
        return False

    def _count_again(self, db):
        """Files of 1.16.1 and older have calendar weeks. Once, they get the names of weeks.py, all in one go."""
        if db.execute("PRAGMA user_version").fetchone()[0] < COUNTED:
            tables = [t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'") if t in WITH_WEEKS]
            there, week = [], db.execute("SELECT MAX(week) FROM sites").fetchone()[0]      # by the index, like _weeks()
            while week is not None:
                there.append(week)
                week, = db.execute("SELECT MAX(week) FROM sites WHERE week < ?", (week,)).fetchone()
            other = {w: from_calendar(w) for w in there if from_calendar(w) != w}
            for table in tables if other else ():
                db.executemany("UPDATE %s SET week = ? WHERE week = ?" % table, [("-" + new, old) for old, new in other.items()])
                db.execute("UPDATE %s SET week = substr(week, 2) WHERE week LIKE '-%%'" % table)      # one name can be the old one of another week
            db.execute("PRAGMA user_version = %d" % COUNTED)
            db.commit()
        self.counted = True

    @contextlib.contextmanager
    def _open(self):
        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        db = sqlite3.connect(self.path, timeout=WAIT)
        try:
            db.executescript(TABLES)
            self._count_again(db)
        except sqlite3.DatabaseError as e:
            db.close()
            in_use(e)
            try:
                self._look_into(e)
            except sqlite3.OperationalError:
                if os.path.exists(self.path):
                    raise
            else:
                raise
            db = sqlite3.connect(self.path, timeout=5)    # the damaged one is gone, begin a new one
            db.executescript(TABLES)
            self._count_again(db)
        try:
            yield db
            db.commit()                       # not reached after an error, so a week is saved whole or not at all
        except sqlite3.DatabaseError as e:
            db.close()
            in_use(e)
            self._look_into(e)
            raise
        finally:
            db.close()

    @contextlib.contextmanager
    def _look(self):
        """For reading on a click: raises sqlite3.OperationalError at once when a week is being saved."""
        db = sqlite3.connect(self.path, timeout=0.02)
        try:
            if not self.counted:
                try:
                    self._count_again(db)
                except sqlite3.OperationalError:      # a week is being saved, or the file can't be changed. Reading goes on
                    db.rollback()
            yield db
        except sqlite3.DatabaseError as e:
            db.close()
            self._look_into(e)
            raise
        finally:
            db.close()

    def save(self, week, cells, dates=()):
        """Keep one week: a row for each site, clean ones too, and a row for each cell with a bad day.
        Running the same week again replaces its sites, and leaves sites that only another file had.
        Indoor cells are left out: the team does not track them. Cells without a known coverage type count.
        dates: of the daily levels, in their order."""
        cells = [c for c in in_turns(cells) if key(c["bcf"])]
        every, inside, outside = cells, {}, set()
        if OUTDOOR_ONLY:
            known = self._indoor()
            outside = {c["cell"] for c in in_turns(cells) if c.get("coverage") == OUTDOOR}
            inside = {c["cell"]: key(c["bcf"]) for c in in_turns(cells)
                      if c.get("coverage") == INDOOR or c["cell"] in known and c["cell"] not in outside}
            cells = [c for c in in_turns(cells) if c["cell"] not in inside]
        unclear = [c["coverage"] for c in in_turns(cells) if c["days"] >= LIMIT_DAYS and c.get("coverage") not in (None, OUTDOOR, INDOOR)]
        codes, places, drops = {}, {}, {}
        for c in in_turns(every):                       # a site with indoor cells only has a territory too
            if c.get("territory"):
                codes.setdefault(key(c["bcf"]), c["territory"])
            if c.get("area") and any(c["area"][1:]):
                old = places.get(key(c["bcf"]))
                if old is None or c["area"][1] and not old[0]:
                    places[key(c["bcf"])] = c["area"][1:]
        for c in in_turns(cells):
            if c.get("drop") is not None:
                drops[key(c["bcf"])] = drops.get(key(c["bcf"]), 0) + c["drop"]
        sites = self._sum_up(cells)
        mixed = set(inside.values())
        aside = self._sum_up([c for c in in_turns(every) if key(c["bcf"]) in mixed])
        daily = self._pack_daily(week, cells, sites)
        shares = self._weekdays(cells, dates)
        with self._open() as db:
            db.execute("CREATE TABLE IF NOT EXISTS indoor (cell TEXT PRIMARY KEY) WITHOUT ROWID")
            db.execute("CREATE TABLE IF NOT EXISTS indoor_sites (week TEXT, site TEXT, name TEXT, cells INTEGER, bad INTEGER,"
                       " days INTEGER, level REAL, lat REAL, lon REAL, PRIMARY KEY (week, site)) WITHOUT ROWID")
            db.execute("CREATE TABLE IF NOT EXISTS indoor_cells (week TEXT, cell TEXT, site TEXT, days INTEGER, level REAL,"
                       " PRIMARY KEY (week, cell)) WITHOUT ROWID")
            if not OUTDOOR_ONLY:
                self._bring_back(db)
            db.execute("CREATE TABLE IF NOT EXISTS facts (name TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID")
            newest, = db.execute("SELECT MAX(week) FROM sites").fetchone()
            how = "IGNORE" if newest is not None and week < newest else "REPLACE"      # an older week only fills the gaps
            db.executemany("INSERT OR %s INTO territories VALUES (?,?)" % how, codes.items())
            db.executemany("INSERT OR %s INTO areas VALUES (?,?,?,?)" % how, [(k,) + tuple(v) for k, v in places.items()])
            db.execute("CREATE INDEX IF NOT EXISTS cells_by_site ON cells (week, site)")
            # also sites with indoor cells only. All sites in one go: one by one, SQLite reads the whole week each time
            db.execute("CREATE TEMP TABLE again (site TEXT PRIMARY KEY) WITHOUT ROWID")
            db.executemany("INSERT INTO again VALUES (?)", [(k,) for k in {key(c["bcf"]) for c in in_turns(every)}])
            for table in ("sites", "cells", "impact", "weekdays", "indoor_sites", "indoor_cells"):
                db.execute("DELETE FROM %s WHERE week = ? AND site IN (SELECT site FROM again)" % table, (week,))
            db.executemany("INSERT INTO sites VALUES (?,?,?,?,?,?,?,?,?)", [[week, k] + v for k, v in sites.items()])
            db.executemany("INSERT OR REPLACE INTO cells VALUES (?,?,?,?,?)",
                           [(week, c["cell"], key(c["bcf"]), c["days"], c["level"]) for c in in_turns(cells) if c["days"] > 0])
            db.executemany("INSERT INTO impact VALUES (?,?,?)", [(week, k, max(0.0, v)) for k, v in drops.items()])
            if OUTDOOR_ONLY:
                db.executemany("DELETE FROM indoor WHERE cell = ?", [(c,) for c in outside & known])
                new = {c: site for c, site in inside.items() if c not in known}
                if new:
                    self._learn_indoor(db, week, new)
                db.executemany("INSERT INTO indoor_sites VALUES (?,?,?,?,?,?,?,?,?)", [[week, k] + v for k, v in aside.items()])
                db.executemany("INSERT OR REPLACE INTO indoor_cells VALUES (?,?,?,?,?)",
                               [(week, c["cell"], key(c["bcf"]), c["days"], c["level"]) for c in in_turns(every)
                                if c["days"] > 0 and c["cell"] in inside])
            if newest is None or week >= newest:       # an older week that is added says nothing about the last run
                db.execute("INSERT OR REPLACE INTO facts VALUES ('unclear_coverage', ?)",
                           ("%d|%s" % (len(unclear), max(unclear)) if unclear else "",))
            db.executemany("INSERT INTO weekdays VALUES (?,?,?)", [(k, week, v) for k, v in shares.items()])
            db.execute("DELETE FROM weekdays WHERE week NOT IN (SELECT week FROM (SELECT DISTINCT week FROM weekdays)"
                       " ORDER BY week DESC LIMIT ?)", (KEEP_DAILY,))
            if daily is not None:
                db.execute("INSERT OR REPLACE INTO daily VALUES (?,?,?,?)", (week,) + daily)
                db.execute("DELETE FROM daily WHERE week NOT IN (SELECT week FROM daily ORDER BY week DESC LIMIT ?)", (KEEP_DAILY,))

    def news(self, week, cells):
        """In words what these files bring, compared with the newest saved week: before they are saved."""
        old = self._read(lambda db: (db.execute("SELECT MAX(week) FROM sites").fetchone()[0],
                                     db.execute("SELECT COUNT(*) FROM (SELECT DISTINCT week FROM sites)").fetchone()[0],
                                     db.execute("SELECT 1 FROM sites WHERE week = ? LIMIT 1", (week,)).fetchone(),
                                     db.execute("SELECT site, lat, lon FROM sites WHERE week = (SELECT MAX(week) FROM sites)").fetchall()))
        if not old or not old[0]:
            return ""
        newest, count, again, rows = old
        text = " This replaces the %s that was saved before." % week if again else " Added as %s, beside %d saved week%s." % (
            week, count, "" if count == 1 else "s")
        if week < newest:
            return text + " It is an older week, so the lists still follow %s." % newest
        was, now, names = {site: (lat, lon) for site, lat, lon in rows}, {}, {}
        for c in in_turns(cells):
            if c["lat"] is not None:
                k = key(c["bcf"])
                now.setdefault(k, (c["lat"], c["lon"]))
                names.setdefault(k, str(c["bcf"]).strip())
        moved = sorted(names[k] for k, (lat, lon) in now.items() if was.get(k, (None,))[0] is not None
                       and (abs(was[k][0] - lat) > MOVED or abs(was[k][1] - lon) > MOVED))
        fresh = sum(1 for k in now if k not in was)
        if fresh:
            text += " %s site%s that %s did not have." % (format(fresh, ","), "" if fresh == 1 else "s", newest)
        if moved:
            text += " The masterlist has another place for %s site%s now: %s%s." % (
                format(len(moved), ","), "" if len(moved) == 1 else "s", ", ".join(moved[:5]), " ..." if len(moved) > 5 else "")
        return text

    @staticmethod
    def _sum_up(cells):
        """{site key: [name, cells, interfered cells, days of the worst, level of the worst, lat, lon]}"""
        sites = {}
        for c in in_turns(cells):
            s = sites.setdefault(key(c["bcf"]), [str(c["bcf"]).strip(), 0, 0, 0, None, None, None])
            s[1] += 1
            s[2] += c["days"] >= LIMIT_DAYS
            s[3] = max(s[3], c["days"])
            if c["level"] is not None:
                s[4] = c["level"] if s[4] is None else max(s[4], c["level"])
            if s[5] is None and c["lat"] is not None:
                s[5], s[6] = c["lat"], c["lon"]
        return sites

    def _indoor(self):
        """The cells that a run called indoor. Empty before the first run that looked at this."""
        return {c for c, in self._read(lambda db: db.execute("SELECT cell FROM indoor").fetchall()) or []}

    def _learn_indoor(self, db, saving, new):
        """Take cells that turn out to be indoor out of the weeks that were saved before. new = {cell: site}.

        The indoor cells, and the rows of their sites as they were, are set aside and not lost: see _bring_back()."""
        count = collections.Counter(new.values())
        db.executemany("INSERT OR REPLACE INTO indoor VALUES (?)", [(c,) for c in new])
        db.execute("CREATE TEMP TABLE fresh (cell TEXT PRIMARY KEY) WITHOUT ROWID")
        db.execute("CREATE TEMP TABLE touched (site TEXT PRIMARY KEY) WITHOUT ROWID")
        db.executemany("INSERT INTO fresh VALUES (?)", [(c,) for c in new])
        db.executemany("INSERT INTO touched VALUES (?)", [(site,) for site in count])
        for week, in db.execute("SELECT DISTINCT week FROM sites WHERE week != ?", (saving,)).fetchall():
            hit = {site for site, in db.execute(
                "SELECT DISTINCT site FROM cells WHERE week = ? AND cell IN (SELECT cell FROM fresh)", (week,))}
            db.execute("INSERT OR IGNORE INTO indoor_sites SELECT * FROM sites WHERE week = ? AND site IN (SELECT site FROM touched)", (week,))
            db.execute("INSERT OR REPLACE INTO indoor_cells SELECT * FROM cells WHERE week = ? AND cell IN (SELECT cell FROM fresh)", (week,))
            db.execute("DELETE FROM cells WHERE week = ? AND cell IN (SELECT cell FROM fresh)", (week,))
            # the cells that are left say how bad each site was
            left = {r[0]: r[1:] for r in db.execute(
                "SELECT site, SUM(days >= ?), MAX(days), MAX(level) FROM cells WHERE week = ? GROUP BY site", (LIMIT_DAYS, week))
                if r[0] in count}
            gone, change = [], []
            for site, cells, bad, days, level in db.execute(
                    "SELECT site, cells, bad, days, level FROM sites WHERE week = ? AND site IN (SELECT site FROM touched)", (week,)):
                if site in hit:
                    bad, days, level = left.get(site, (0, 0, None))
                if cells <= count[site] and site not in left:
                    gone.append((week, site))         # it had indoor cells only
                else:
                    change.append((max(1, bad, cells - count[site]), bad, days, level, week, site))
            db.executemany("DELETE FROM sites WHERE week = ? AND site = ?", gone)
            db.executemany("UPDATE sites SET cells = ?, bad = ?, days = ?, level = ? WHERE week = ? AND site = ?", change)
            db.executemany("DELETE FROM impact WHERE week = ? AND site = ?", gone + [(week, k) for k in hit])  # can't be split
        db.execute("DROP TABLE fresh")
        db.execute("DROP TABLE touched")

    @staticmethod
    def _bring_back(db):
        """With OUTDOOR_ONLY switched off, the next run puts everything that was set aside back in its week."""
        db.execute("INSERT OR REPLACE INTO sites SELECT * FROM indoor_sites")
        db.execute("INSERT OR REPLACE INTO cells SELECT * FROM indoor_cells")
        for table in ("indoor_sites", "indoor_cells", "indoor"):
            db.execute("DELETE FROM " + table)

    def coverage(self):
        """What the pages have to say about indoor cells, or ''."""
        if self._stamp() is None or not OUTDOOR_ONLY:
            return ""
        found = self._read(lambda db: (
            db.execute("SELECT 1 FROM sqlite_master WHERE name = 'facts'").fetchone()
            and db.execute("SELECT value FROM facts WHERE name = 'unclear_coverage'").fetchone() or ("old",)))
        if found is None:                     # a week is being saved right now
            return ""
        if found[0] == "old":
            return "These weeks still count indoor cells. Run the wedges once, and they are taken out of every saved week."
        number, _, example = found[0].partition("|")
        if not number:
            return ""
        return ("%s interfered cells of the last run are neither Outdoor nor Indoor in the masterlist (%s). They are counted."
                % (format(int(number), ","), 'for example "%s"' % example[:40] if example else "no match or an empty field"))

    @staticmethod
    def _weekdays(cells, dates):
        """{site key: 7 bytes}: on which weekdays the interfered cells of each site were bad."""
        found = {}
        if not dates:
            return found
        on = [d.weekday() for d in dates]
        for c in in_turns(cells):
            levels = c.get("daily") or b""
            if c["days"] >= LIMIT_DAYS and len(levels) == len(on):
                s = found.setdefault(key(c["bcf"]), [0] * 14)
                for day, v in zip(on, levels):
                    if v != MISSING:
                        s[day] += 1
                        s[7 + day] += v > OVER
        return {k: bytes([round(100 * s[7 + i] / s[i]) if s[i] else MISSING for i in range(7)]) for k, s in found.items()}

    def weekdays(self, names, weeks=4):
        """{site key: (shares, weeks)} for these sites: how often each weekday from Monday to Sunday was bad, 0 to 1 or
        None, over the newest saved weeks. Sites that are not known are left out."""
        keys = sorted({key(n) for n in names})

        def ask(db):
            newest, = db.execute("SELECT MAX(week) FROM weekdays").fetchone()
            rows = []
            for i in range(0, len(keys) if newest else 0, 500):     # as one text, see impact()
                some = keys[i:i + 500]
                text, = db.execute("SELECT group_concat(site || char(31) || week || char(31) || hex(shares), char(10))"
                                   " FROM weekdays WHERE site IN (%s)" % ",".join("?" * len(some)), some).fetchone()
                rows += [r.split("\x1f") for r in text.split("\n")] if text else []
            return newest, rows
        newest, rows = self._read(ask) or (None, [])
        last, found = week_number(newest or ""), {}
        for site, week, shares in rows:
            number = week_number(week)
            if week == newest or None not in (last, number) and 0 <= last - number < weeks:
                found.setdefault(site, []).append(bytes.fromhex(shares))
        out = {}
        for site, each in found.items():
            days = [[b / 100 for b in day if b != MISSING] for day in zip(*each)]
            out[site] = [sum(d) / len(d) if d else None for d in days], len(each)
        return out

    def _pack_daily(self, week, cells, sites):
        """(days, cells, levels) for the table, with the cells of sites that only another file of this week had."""
        days = max((len(c.get("daily") or b"") for c in cells), default=0)
        if not days:
            return None
        rows = {"%s\t%s" % (key(c["bcf"]), c["cell"]): c["daily"] for c in in_turns(cells) if c.get("daily") and key(c["bcf"])}
        for name, levels in self._daily_rows(week, days).items():
            if name.partition("\t")[0] not in sites:
                rows[name] = levels
        return days, zlib.compress("\n".join(rows).encode("utf-8"), 1), zlib.compress(b"".join(rows.values()), 1)

    def _daily_rows(self, week, days):
        found = self._read(lambda db: db.execute("SELECT days, cells, levels FROM daily WHERE week = ?", (week,)).fetchone())
        if found is None or found[0] != days:
            return {}
        levels = zlib.decompress(found[2])
        return {n: levels[i * days:(i + 1) * days] for i, n in enumerate(zlib.decompress(found[1]).decode("utf-8").split("\n"))}

    def daily(self, week, weeks=4):
        """The daily levels of every cell in this week and the ones just before it: [(cells, days, levels)], oldest first.
        Weeks that are missing in between are left out."""
        last = week_number(week)
        found = self._read(lambda db: db.execute("SELECT week, days, cells, levels FROM daily WHERE week <= ? ORDER BY week",
                                                 (week,)).fetchall()) or []
        out = []
        for name, days, cells, levels in found:
            if last is not None and week_number(name) is not None and last - week_number(name) < weeks:
                names = zlib.decompress(cells).decode("utf-8").split("\n")
                out.append(([n.partition("\t")[2] for n in names], days, zlib.decompress(levels)))
        return out

    def impact(self, week):
        """{site key: points}: how much worse the Health Index is on bad days, added over the interfered cells."""
        # as one text: with a row for each site, a background task gets its turn between any two of them, which takes seconds
        found = self._read(lambda db: db.execute("SELECT group_concat(site || char(31) || points, char(10)) FROM impact"
                                                 " WHERE week = ?", (week,)).fetchone())
        rows = (r.partition("\x1f") for r in found[0].split("\n")) if found and found[0] else ()
        return {site: float(points) for site, _, points in rows}

    def site_impact(self, week, bcf):
        """The same for one site, or None when it is not known."""
        found = self._read(lambda db: db.execute("SELECT points FROM impact WHERE week = ? AND site = ?", (week, key(bcf))).fetchone())
        return found[0] if found else None

    def remove(self, week):
        """Forget one week: all its sites and cells. Returns how many sites it had."""
        with self._open() as db:
            count = db.execute("DELETE FROM sites WHERE week = ?", (week,)).rowcount
            here = {t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            for table in {"cells", "impact", "daily", "weekdays", "indoor_sites", "indoor_cells"} & here:
                db.execute("DELETE FROM %s WHERE week = ?" % table, (week,))
        self.known = {}
        return count

    def _read(self, ask):
        """The answer of ask(db), or None when there is no file yet or a week is being saved right now.
        A click must never wait for that: the site card is read again when the search is done."""
        if not os.path.isfile(self.path):
            return None
        try:
            with self._look() as db:
                return ask(db)
        except sqlite3.OperationalError:
            return None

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
        has it. missing = keys of sites that were interfered then and are not in the file of this week, so nobody knows.
        """
        return self.keep("timeline")

    def _weeks(self):
        """The saved weeks, newest first. One step in the index for each, instead of reading every row."""
        out = []
        with self._look() as db:
            week, = db.execute("SELECT MAX(week) FROM sites").fetchone()
            while week is not None:
                out.append(week)
                week, = db.execute("SELECT MAX(week) FROM sites WHERE week < ?", (week,)).fetchone()
        return out

    def _parts(self, week, columns):
        """The sites of a week, some thousands at a time. The file is closed in between, so saving never waits."""
        after = ""
        while True:
            with self._look() as db:
                rows = db.execute("SELECT site, %s FROM sites WHERE week = ? AND site > ? ORDER BY site LIMIT %d"
                                  % (columns, PART), (week, after)).fetchall()
            if rows:
                yield rows
                after = rows[-1][0]
            if len(rows) < PART:
                return

    def _timeline(self):
        # last: site -> interfered cells the last time it was seen, run: in how many saved weeks in a row it was
        out, last, ever, run = [], {}, set(), collections.Counter()
        for week in self._weeks()[:KEEP_WEEKS][::-1]:
            found, seen = [], set()
            for part in self._parts(week, "name, cells, bad, days, level, lat, lon"):
                for r in part:
                    bad, before = r[3], last.get(r[0])
                    if bad:
                        found.append((r, before, FIRST if before is None else "Still" if before
                                      else "Came back" if r[0] in ever else "New", run[r[0]] + 1))
                    elif before:
                        found.append((r, before, "Cleared", 0))
                now = {r[0]: r[3] for r in part}
                ever.update([k for k, bad in now.items() if bad])
                last.update(now)
                run.update([k for k, bad in now.items() if bad])
                for k in [k for k, bad in now.items() if not bad]:
                    run.pop(k, None)
                seen.update(now)
                yield
            out.append(Week(found, week=week, sites=len(seen),
                            missing=[k for k, bad in last.items() if bad and k not in seen]))
            yield
        return out

    def weeks_of(self, sites):
        """{week: {"sites": sites in the file, "cells": {cell: (site, days, level)}}} for these sites. Cells without
        a bad day are left out. What was read of a site is kept, so ask for many sites at once first."""
        keys, stamp = {key(s) for s in sites}, self._stamp()
        if stamp is None:
            return {}
        if self.read[0] != stamp:
            self.read = (stamp, {})
        known = self.read[1]                  # site -> {week: {cell: (site, days, level)}}
        new = sorted(keys - known.keys())
        if new:
            fresh = {k: {} for k in new}
            with self._look() as db:
                for n in range(0, len(new), 500):
                    part = new[n:n + 500]
                    marks = ",".join("?" * len(part))
                    weeks = set()
                    for week, site in db.execute("SELECT week, site FROM sites WHERE site IN (%s)" % marks, part):
                        fresh[site][week] = {}
                        weeks.add(week)
                    for week in weeks:
                        for r in db.execute("SELECT cell, site, days, level FROM cells WHERE week = ? AND site IN (%s)"
                                            % marks, [week] + part):
                            fresh[r[1]].setdefault(week, {})[r[0]] = r[1:]
            known.update(fresh)               # only when all was read
        out = {}
        for site in keys:
            for week, cells in known[site].items():
                w = out.get(week)
                if w is None:
                    w = out[week] = {"sites": set(), "cells": {}}
                w["sites"].add(site)
                w["cells"].update(cells)
        return dict(sorted(out.items()))

    def areas(self):
        """{site key: Area}, for the sites of which a run said the territory, the province, the town or the vendor."""
        return self.keep("areas") or {}

    def area(self, bcf):
        """The Area of one site, read by itself, or None."""
        def ask(db):
            here = {t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
            code, place = (db.execute("SELECT * FROM %s WHERE site = ?" % t, (key(bcf),)).fetchone() if t in here else None
                           for t in ("territories", "areas"))
            return Area(code[1] if code and code[1] in CHOICES else "", *(v or "" for v in (place or [""] * 4)[1:]))
        return self._read(ask)

    def save_names(self, rows, sign):
        """What site_names.read() gives for the masterlist with this sign. A newer masterlist takes the place of the old one."""
        with self._open() as db:
            db.execute("CREATE TABLE IF NOT EXISTS facts (name TEXT PRIMARY KEY, value TEXT) WITHOUT ROWID")
            db.execute("DELETE FROM site_names")
            db.executemany("INSERT OR IGNORE INTO site_names VALUES (?,?,?)", in_turns(rows))
            db.execute("INSERT OR REPLACE INTO facts VALUES ('site_names', ?)", (sign,))
        self.names = None

    def names_of(self):
        """(the sign of the masterlist, its SiteNames). The names stay in the memory, they are looked up often."""
        if self.names is None:
            def ask(db):
                here = {t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
                if not {"site_names", "facts"} <= here:
                    return "", []
                sign = db.execute("SELECT value FROM facts WHERE name = 'site_names'").fetchone()
                return sign[0] if sign else "", db.execute("SELECT name, plaid, site FROM site_names").fetchall()
            found = self._read(ask)
            if found is None:                 # no file, or a week is being saved: ask again the next time
                return "", SiteNames([])
            self.names = found[0], SiteNames(found[1])
        return self.names

    def _areas(self):
        with self._look() as db:              # a file of an older version does not have these tables yet
            here = {t for t, in db.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
        codes, out, same = {}, {}, {}
        for table, columns in (("territories", "code"), ("areas", "province, town, vendor")):
            after = "" if table in here else None
            while after is not None:
                with self._look() as db:
                    rows = db.execute("SELECT site, %s FROM %s WHERE site > ? ORDER BY site LIMIT %d" % (columns, table, PART),
                                      (after,)).fetchall()
                if table == "territories":
                    codes.update((site, code) for site, code in rows if code in CHOICES)
                else:
                    for site, province, town, vendor in rows:
                        area = Area(codes.pop(site, ""), province or "", town or "", vendor or "")
                        out[site] = same.setdefault(area, area)       # one copy of each, many sites share a town
                after = rows[-1][0] if len(rows) == PART else None
                yield
        for site, code in codes.items():
            area = Area(code, "", "", "")
            out[site] = same.setdefault(area, area)
        return out

    def all_places(self):
        """(name, lat, lon) of every site, from the newest week that has its place. From south to north."""
        return self.keep("all_places")

    def _all_places(self):
        found = {}
        for week in self._weeks():
            for part in self._parts(week, "name, lat, lon"):
                for site, name, lat, lon in part:
                    if lat is not None and site not in found:
                        found[site] = (name, lat, lon)
                yield
        return sorted(found.values(), key=lambda p: p[1])


def _compare(was, now, limit):
    """(recovered, not in the file, verdict) for the cells that were interfered, in one later week."""
    unknown = sum(1 for c, v in was.items() if v[0] not in now["sites"])
    cleared = sum(1 for c, v in was.items() if v[0] in now["sites"] and now["cells"].get(c, (v[0], 0, None))[1] < limit)
    known = len(was) - unknown
    share = cleared / known if known else 0
    verdict = "Not in the file" if not known else "Cleared" if share == 1 else "Better" if share >= 0.5 else "Not yet"
    if verdict == "Cleared" and unknown:
        verdict = "Better"                    # some of its cells can't be checked, so don't claim all
    return cleared, unknown, verdict


def proof(weeks, visit_week, last_week=""):
    """Did the cells recover after a visit? weeks is what weeks_of() returns.

    Compares the last saved week before the week of the visit with the newest one after it. The week of the visit
    has days from both sides, so it does not count. last_week: when it isn't sure on which of two days the visit was,
    the week of the later one. Returns a dict with verdict, before, after, cells, trend and results, the verdict of
    each week after the visit.
    """
    limit = LIMIT_DAYS
    before = max((w for w in weeks if w < visit_week), default="")
    later = sorted(w for w in weeks if w > max(visit_week, last_week))
    after = later[-1] if later else ""
    trend = [(w, sum(1 for c in v["cells"].values() if c[1] >= limit)) for w, v in weeks.items()]
    out = {"before": before, "after": after, "cells": [], "trend": trend, "unknown": 0, "new": 0, "bad": 0, "cleared": 0,
           "results": []}
    if not before:
        return dict(out, verdict="No week before")
    was = {c: v for c, v in weeks[before]["cells"].items() if v[1] >= limit}
    out["bad"] = len(was)
    now = weeks[after] if after else {"sites": set(), "cells": {}}
    for cell, (site, days, level) in sorted(was.items(), key=lambda i: (-i[1][1], i[0])):
        then = now["cells"].get(cell, (site, 0, None)) if site in now["sites"] else (site, None, None)
        out["cells"].append({"cell": cell, "site": site, "days": days, "level": level, "after": then[1], "after_level": then[2]})
    if not was:
        return dict(out, verdict="Was clean")
    if not after:
        return dict(out, verdict="Waiting")
    out["results"] = [(w, _compare(was, weeks[w], limit)[2]) for w in later]
    out["cleared"], out["unknown"], verdict = _compare(was, now, limit)
    out["new"] = sum(1 for c, v in now["cells"].items() if v[1] >= limit and c not in was)
    if verdict == "Not yet" and any(v == "Cleared" for _, v in out["results"]):
        verdict = "Came back"
    return dict(out, verdict=verdict)
