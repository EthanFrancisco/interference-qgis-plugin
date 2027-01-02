"""Runs inside QGIS (tests/run.sh light long_session): the same actions hundreds of times, as in a QGIS that stays open for days.
Widgets, timers and memory may not grow with each time."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))
from collections import Counter

from qgis.PyQt.QtCore import QObject

R = random.Random(7)
TIMES = int(os.environ.get("T_TIMES") or 150)


def memory():
    """In MB, 0 where it is not known."""
    try:
        return int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) / 1024
    except OSError:
        return 0


def turn(seconds=.02):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()


KINDS = []       # what the objects were at each count, to name the ones that pile up


def objects(T):
    """QGIS keeps two small objects for each layer it ever had in the Layers panel (QgsLayerTreeViewIndicator): not ours."""
    flush()
    gc.unfreeze()
    gc.collect()
    from qgis.PyQt.QtCore import QCoreApplication, QEvent
    found = [o for o in iface.mainWindow().findChildren(QObject) if o.metaObject().className() != "QgsLayerTreeViewIndicator"]
    KINDS.append(Counter((o.metaObject().className(), getattr(QObject.parent(o), "objectName", str)()) for o in found))
    return (len(QApplication.allWidgets()), len(found), len(QgsProject.instance().mapLayers()), len(gc.get_objects()))


def main():
    T, s, r = start()
    from interference_toolkit.tools.site_circles import site_circles as M
    c, P = T.tool("site_circles").panel, QgsProject.instance()
    c.refresh_targets()
    c.combo.setCurrentIndex(c.combo.findData("l:" + s.id()))
    c.src_combo.setCurrentIndex(c.src_combo.findData("l:" + r.id()))
    feats = list(s.getFeatures())
    for i in range(6):
        c.do_add(s, feats[i])
    import datetime
    def dates(*monday):
        return [(datetime.date(*monday) + datetime.timedelta(x)).strftime("%m/%d/%Y") for x in range(7)]
    files = [weekly_file("w50.csv", dates(2026, 12, 7), lambda i, k: 6 if i % 3 else 0), weekly_file("w51.csv", dates(2026, 12, 14), lambda i, k: 6 if i % 4 else 0)]
    wm = T.tool("week_memory")
    from interference_toolkit.layer_cache import heavy

    def wait():
        t = time.time()
        while (heavy() or wm.task is not None) and time.time() - t < 60:
            turn()
    wm.import_files(files, OUT + "/master.csv")
    wait()
    cw, board, search = T.tool("cells_interfered_wedge"), T.tool("week_plan").board, T.tool("search_group")
    cw.show()
    w = cw.window
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    T.tool("week_plan").open()
    pages = ("site_circles", "search_group", "cells_interfered_wedge", "source_finder", "week_memory")
    CODES = ["T1", "T2", ""]

    def run(n):
        w.btn_run.click()
        wait()
        w.remove_layers()

    def run_again(n):
        """The run updates the layer that is there, while the map draws it."""
        iface.mapCanvas().refreshAllLayers()
        turn(R.choice([0, .005, .03]))
        w.btn_run.click()
        wait()
        layer = w.wedge_layer
        if [x.name() for x in P.mapLayers().values()].count(layer.name()) != 1 or not layer.featureCount() or not layer.isValid():
            L("FAIL wedges after run", n, layer.name(), layer.featureCount(), layer.isValid())

    def moved(n):
        c.date_edit.setDate(QDate.currentDate().addDays(n % 7))
        c.do_add(s, feats[n % 6])

    actions = [
        ("pages", lambda n: T.panel.open(pages[n % 5]), 1),
        ("select inside", lambda n: c.do_select(s, feats[n % 6]), 1),
        ("site card", lambda n: T.show_site("BCF%03d" % (n % 30)), 1),
        ("circle moved", moved, 1),
        ("schedule", lambda n: c.refresh_schedule(), 1),
        ("search", lambda n: search.find(["SITE00%d" % (n % 9), "Booster"], s), 1),
        ("board", lambda n: (board.turn(7 if n % 2 else -7), board.fill_week(), board.clear()), 1),
        ("weeks slider", lambda n: (T.panel.open("week_memory"), wm.page.slider.setValue(n % 2), turn(.12)), 2),
        ("proof", lambda n: wm.page.tabs.setCurrentIndex(n % 2), 1),
        ("territory", lambda n: T.choose_territory(CODES[n % 3]), 1),
        ("weeks added", lambda n: (wm.import_files(files[:1], OUT + "/master.csv"), wait()), 5),
        ("run", run, 10),
        ("run that updates the layer", run_again, 5),
        ("project opened", lambda n: (P.write(OUT + "/proj.qgz"), P.read(OUT + "/proj.qgz"), turn(.2)), 10),
        ("plugin reloaded", lambda n: (qgis.utils.reloadPlugin("interference_toolkit"), turn(.3)), 15),
    ]
    only = os.environ.get("T_ONLY")
    actions = [a for a in actions if only in (None, "", a[0])]
    for name, job, less in actions:
        times = max(6, TIMES // less)
        for n in range(times // 3):           # what is made once is there now
            job(n)
            turn()
        # What piles up grows every time. QGIS also has groups of objects that come and go by themselves, and a count can
        # fall just in one of those, so a growth has to show twice in a row.
        for again in (False, True):
            before, used, t = objects(T), memory(), time.time()
            for n in range(times):
                job(n)
                turn()
            took = (time.time() - t) / times
            if name == "plugin reloaded":    # the docks are looked at every 3 seconds
                flush()
                turn(3.5)
            after, more = objects(T), memory() - used
            grown = [b - a for a, b in zip(before, after)]
            # one old copy of the plugin, about 1800 objects, may still wait to be cleaned up. QGIS 4 also keeps about 235
            # for each reload, the same over 10 and 40 of them. A copy that stays each time would be 18,000 for 10
            each, waiting = (300, 2000) if name == "plugin reloaded" else (60, 0)
            fine = grown[0] < 10 and grown[1] < 12 and grown[2] <= 1 and grown[3] < each * times + waiting and more < 150
            text = "%d times, %.0f ms each. widgets %+d, Qt objects %+d, layers %+d, Python objects %+d, memory %+.0f MB" % (
                times, took * 1000, *grown, more)
            if fine:
                break
            L("grew", name, text, dict(KINDS[-1] - KINDS[-2]))
        ok("nothing piles up: " + name, fine, text)
        if name == "plugin reloaded":
            break
        if name == "project opened":
            s = P.mapLayersByName("sites")[0] if P.mapLayersByName("sites") else s


exec(compile(source[source.index("def go():"):], "end", "exec"))
