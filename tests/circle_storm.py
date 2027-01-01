"""Runs inside QGIS (tests/run.sh light circle_storm): circles are saved, moved, removed and read in a random order, while the
map draws, another program uses the file and projects open and close. After each step every circle must have the day it was given.

T_SEED=n picks another order, T_STEPS=n the number of steps."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))

import collections
import shutil
import sqlite3

from qgis.PyQt.QtCore import QDate

R = random.Random(int(os.environ.get("T_SEED") or 1))
STEPS = int(os.environ.get("T_STEPS") or 400)


def quick(seconds):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(.002)


def main():
    T, s, r = start()
    P, canvas = QgsProject.instance(), iface.mapCanvas()
    from interference_toolkit.tools.site_circles import site_circles as M
    P.write(OUT + "/storm.qgz")
    sc = T.tool("site_circles")
    c = sc.panel
    done, bad, blind, last = collections.Counter(), [], collections.Counter(), collections.deque(maxlen=6)
    qgis_old = Qgis.QGIS_VERSION_INT < 32800        # its GDAL opens files in another way
    want = {}                       # site -> its day
    longest = collections.Counter()
    others = []                     # connections of "another program"
    day = lambda: QDate(2027, 1, 1).addDays(R.randrange(20))
    by_site = lambda: {x.customProperty("circle_site"): x for x in M.circle_layers()}

    def file_rows():
        """(key of the circle, day) of each row in the file, read without QGIS."""
        db = sqlite3.connect(M.circles_file(), timeout=5)
        try:
            return db.execute("SELECT circle_id, date FROM circles").fetchall()
        finally:
            db.close()

    def look(what):
        M.READ.clear()
        layers = by_site()
        for site, layer in layers.items():
            if not list(layer.getFeatures()):
                blind[what] += 1        # QGIS can't read it now, the plugin has to
        have = {site: M.circle_info(layer)[1] for site, layer in layers.items()}
        if have != want:
            wrong = {k: (want.get(k), have.get(k)) for k in set(want) | set(have) if want.get(k) != have.get(k)}
            bad.append((what, wrong, list(last)))
            L("FAIL after", what, wrong, "steps before:", list(last), "said:", A.said[-2:])
            want.clear()
            want.update(have)
        keys = [M.CIRCLE_ID.search(x.subsetString()).group(1) for x in layers.values()]
        rows = file_rows() if os.path.exists(M.circles_file()) else []
        twice = [k for k, n in collections.Counter(k for k, _d in rows).items() if n > 1 and k in keys]
        if twice:
            bad.append((what, "two rows", len(twice)))
            L("FAIL two rows for one circle after", what, len(twice), list(last))

    def save_one():
        site, on = "S%02d" % R.randrange(25), day()
        said = len(A.said)
        if c.make_circle(site, QgsPointXY(120 + R.random() / 5, 16 + R.random() / 5), on):
            want[site] = on.toString(M.DATE_FORMAT)
        elif len(A.said) == said:
            bad.append("not saved, and nothing said")
            L("FAIL not saved, and nothing said")

    def move_some():
        layers = by_site()
        if layers:
            on, some = day(), R.sample(sorted(layers), min(len(layers), R.randrange(1, 6)))
            stay = [x.customProperty("circle_site") for x in c.move_circles([layers[x] for x in some], on)]
            want.update({x: on.toString(M.DATE_FORMAT) for x in some if x not in stay})
            if stay:
                bad.append("not moved without a reason")
                L("FAIL not moved without a reason", stay, list(last))

    def move_locked():
        """Another program writes to the file for a long time: the circle stays on its day, and that is said."""
        layers = by_site()
        if not layers or others:
            return
        db = sqlite3.connect(M.circles_file(), timeout=2, isolation_level=None)
        try:
            db.execute("BEGIN IMMEDIATE")
        except sqlite3.OperationalError:
            return db.close()
        site, on, t, said = R.choice(sorted(layers)), day(), time.time(), iface.messageBar().items()
        stay = c.move_circles([layers[site]], on)
        longest["locked"] = max(longest["locked"], time.time() - t)
        db.execute("ROLLBACK")
        db.close()
        if stay:
            done["stayed, file locked"] += 1
            if len(iface.messageBar().items()) <= len(said):
                bad.append("stayed, and nothing said")
                L("FAIL stayed, and nothing said")
            iface.messageBar().clearWidgets()
        else:
            want[site] = on.toString(M.DATE_FORMAT)

    def remove_one():
        layers = by_site()
        if layers:
            site = R.choice(sorted(layers))
            P.removeMapLayer(layers[site].id())
            want.pop(site)

    def draw():
        canvas.refresh()
        quick(R.choice([0, .01, .05]))

    def other_program():
        """Someone looks into the file with another program, or stops doing so."""
        if others:
            others.pop().close()
        elif os.path.exists(M.circles_file()):
            db = sqlite3.connect(M.circles_file(), timeout=0)
            others.append(db)
            try:
                db.execute("PRAGMA journal_mode=" + R.choice(["WAL", "DELETE"])).fetchall()
            except sqlite3.OperationalError:
                pass
            db.execute("SELECT count(*) FROM circles").fetchall()

    def edit_mode():
        """Someone uses the pencil of QGIS on a circle."""
        layers = by_site()
        if layers:
            layer = layers[R.choice(sorted(layers))]
            layer.startEditing()
            quick(.01)
            layer.rollBack()

    def schedule():
        c.refresh_schedule()

    def open_project():
        P.write()
        P.read(OUT + "/storm.qgz")
        quick(R.choice([0, .05]))

    steps = [save_one] * 6 + [move_some] * 6 + [remove_one, draw, draw, draw, other_program, other_program, edit_mode, schedule, schedule, move_locked]
    t0 = time.time()
    for n in range(STEPS):
        step = R.choice(steps) if n % 60 != 59 else open_project
        last.append(step.__name__)
        done[step.__name__] += 1
        step()
        look(step.__name__)
        if len(bad) > 5:
            break
    while others:
        others.pop().close()
    ok("every circle keeps its day", not bad, (len(bad), dict(done)))
    L("LOG longest wait for a locked file: %.1f s" % longest["locked"])
    L("LOG read as empty by QGIS, after:", dict(blind), "%d circles, %d s" % (len(want), time.time() - t0))
    # A layer that has the file open reads nothing once another program turns on WAL mode. Each time with a copy of the
    # project in a new folder, because QGIS keeps a file open for a minute.
    turned = 0
    for n in range(16):
        P.write()
        files = [P.fileName(), M.circles_file()]
        P.clear()
        db = sqlite3.connect(files[1], timeout=5)
        os.makedirs(OUT + "/blind%d" % n)
        P_new, copy = [OUT + "/blind%d/%s" % (n, os.path.basename(f)) for f in files]
        shutil.copy(files[0], P_new)
        other = sqlite3.connect(copy)
        db.backup(other)                # also what waits in the -wal file
        db.close()
        other.execute("PRAGMA journal_mode=DELETE").fetchall()
        P.read(P_new)
        for layer in M.circle_layers():
            list(layer.getFeatures())
        other.execute("PRAGMA journal_mode=WAL").fetchall()
        other.execute("CREATE TABLE other_row%d(a)" % n)
        other.commit()
        M.READ.clear()
        turned += any(not list(x.getFeatures()) for x in M.circle_layers())
        step = [move_some, save_one, schedule, move_some][n % 4]
        last.append("blind " + step.__name__)
        step()
        look("blind " + step.__name__)
        other.close()
    ok("circles are right while QGIS can't read them", not bad, (len(bad), "unreadable in %d of 16" % turned))
    ok("they were unreadable", turned or qgis_old or os.environ.get("T_SHARE"))       # no WAL mode in a shared folder
    # closing the project at once after saving and moving: the file has the last days
    for n in range(6):
        save_one()
        move_some()
        P.write()
        name = P.fileName()
        expect = sorted(want.values())
        P.clear()
        quick(R.choice([0, .02, .1]))
        P.read(name)
        M.READ.clear()
        have = sorted(M.circle_info(x)[1] for x in M.circle_layers())
        ok("closed right after a change %d" % n, have == expect, '' if have == expect else (have, expect))
    # QGIS was killed between the new row of a circle and the end of the old one
    layer = M.circle_layers()[0]
    key, site, day_now = M.CIRCLE_ID.search(layer.subsetString()).group(1), layer.customProperty("circle_site"), M.circle_info(layer)[1]
    P.write()
    name, path = P.fileName(), M.circles_file()
    P.clear()
    f = QgsVectorLayer(path + "|layername=circles", "x", "ogr")
    first = next(x for x in f.getFeatures() if x["circle_id"] == key)
    g = QgsFeature(f.fields())
    g.setGeometry(first.geometry())
    g["circle_id"], g["site"], g["date"] = key, site, "05-05-2027"
    ok("a second row for the test", f.dataProvider().addFeatures([g])[0], path)
    del f
    P.read(name)
    pump(.5)
    M.READ.clear()
    mine = by_site()[site]
    ok("a circle that was saved half has one row, the new one", mine.featureCount() == 1 and M.circle_info(mine)[1] == "05-05-2027", (day_now, mine.featureCount(), M.circle_info(mine)))
    db = sqlite3.connect(M.circles_file())
    ok("the file is whole", db.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    db.close()
    P.clear()
    pump(1)


def hook(t, v, tb, messagebar=False):
    L("FAIL uncaught", "".join(traceback.format_exception(t, v, tb)))


def go():
    try:
        main()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc())
    L("END")
    log.flush()
    os._exit(0)


sys.excepthook = hook
qgis.utils.showException = lambda t, v, tb, *a, **k: hook(t, v, tb)
QTimer.singleShot(3000, go)
