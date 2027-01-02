"""Runs inside QGIS, twice for each kind of work (see killed.sh): first QGIS is killed or closed in the middle of the work,
then it starts again with the same profile. Nothing that was saved may be lost, and everything must work again."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
part = source[:source.index("def sites_page(")]
exec(compile(part.replace("OUT + \"/crash.txt\", \"w\"", "OUT + \"/crash.txt\", \"a\""), "helpers", "exec"))
import datetime
import json
import sqlite3
import subprocess

WORK, AFTER, HOW = os.environ["T_WORK"], float(os.environ["T_AFTER"]), os.environ["T_HOW"]
STEP = os.environ["T_STEP"]
ANSWER = QMessageBox.StandardButton.Save if AFTER > .3 else QMessageBox.StandardButton.Discard


def dates(*monday):
    return [(datetime.date(*monday) + datetime.timedelta(x)).strftime("%m/%d/%Y") for x in range(7)]


def stop():
    """In AFTER seconds: gone at once like after a power cut, or closed by the person."""
    L("work begins")
    log.flush()
    if HOW == "kill":
        subprocess.Popen(["sh", "-c", "sleep %f; kill -9 %d" % (AFTER, os.getpid())])
    else:
        global answer
        answer = QTimer()                     # "Save the project?" gets its answer from here

        def reply():
            box = QApplication.activeModalWidget()
            if isinstance(box, QMessageBox):
                L("asked:", box.windowTitle(), box.text()[:80])
                (box.button(ANSWER) or box.button(Yes) or box.buttons()[0]).click()
            elif box is not None:
                L("dialog:", type(box).__name__, box.windowTitle())
                box.close()
        answer.timeout.connect(reply)
        answer.start(300)

        def close():
            ok("no layer of the plugin makes QGIS ask about temporary layers", not [l.name() for l in QgsProject.instance().mapLayers().values() if l.providerType() == "memory" and not l.customProperty("skipMemoryLayersCheck")],
               [l.name() for l in QgsProject.instance().mapLayers().values() if l.providerType() == "memory"])
            L("closing")
            log.flush()
            iface.mainWindow().close()
            if here():                        # QGIS only stopped the background work, so the person closes it again
                pump(1.5)
                L("closing again")
                iface.mainWindow().close()
            L("closed", iface.mainWindow().isVisible())
            log.flush()
        QTimer.singleShot(int(AFTER * 1000), close)


def here():
    """False from the moment that the project is closed."""
    return bool(QgsProject.instance().mapLayersByName("sites"))


def settle(T, seconds=60):
    from interference_toolkit.layer_cache import heavy
    t = time.time()
    while (heavy() or T.tool("week_memory").task is not None) and time.time() - t < seconds:
        pump(.1)
    pump(.5)


def prepare():
    """A saved project with circles and two saved weeks."""
    T, s, r = start()
    P = QgsProject.instance()
    for l, name in ((s, "sites"), (r, "sources")):
        o = QgsVectorFileWriter.SaveVectorOptions()
        o.driverName = "GPKG"
        (getattr(QgsVectorFileWriter, "writeAsVectorFormatV3", None) or QgsVectorFileWriter.writeAsVectorFormatV2)(l, OUT + "/%s.gpkg" % name, P.transformContext(), o)
        P.addMapLayer(QgsVectorLayer(OUT + "/%s.gpkg" % name, name, "ogr"))
        P.removeMapLayer(l.id())
    c = choose(T)
    s = P.mapLayersByName("sites")[0]
    c.date_edit.setDate(QDate.currentDate())
    for n in range(1, 5):
        c.do_add(s, s.getFeature(n))
    weekly_file("w50.csv", dates(2026, 12, 7), lambda i, k: 6 if i % 3 else 0)
    weekly_file("w51.csv", dates(2026, 12, 14), lambda i, k: 5 if i % 4 else 0)
    for n in range(40, 50):
        weekly_file("o%d.csv" % n, dates(*(datetime.date(2026, 9, 28) + datetime.timedelta(7 * (n - 40))).timetuple()[:3]), lambda i, k: (i + n) % 8)
    T.tool("week_memory").import_files([OUT + "/w50.csv", OUT + "/w51.csv"], OUT + "/master.csv")
    settle(T)
    P.write(OUT + "/proj.qgz")
    json.dump({w["week"]: w["sites"] for w in T.history.timeline()}, open(OUT + "/weeks.json", "w"))
    ok("prepared", len(T.history.timeline()) == 2 and len(circles()) == 4, (len(T.history.timeline()), len(circles())))
    return T


def circles():
    from interference_toolkit.tools.site_circles import site_circles as M
    return M.circle_layers()


def choose(T):
    P, c = QgsProject.instance(), T.tool("site_circles").panel
    c.refresh_targets()
    for combo, name in ((c.combo, "sites"), (c.src_combo, "sources")):
        combo.setCurrentIndex(combo.findData("l:" + P.mapLayersByName(name)[0].id()))
    return c


def work(T):
    P, c, wm, cw = QgsProject.instance(), T.tool("site_circles").panel, T.tool("week_memory"), T.tool("cells_interfered_wedge")
    s = P.mapLayersByName("sites")[0]
    if WORK == "weeks":
        T.panel.open("week_memory")
        pump(.5)
        stop()
        wm.import_files([OUT + "/o%d.csv" % n for n in range(40, 50)], OUT + "/master.csv")
    elif WORK == "run":
        cw.show()
        w = cw.window
        for chip, path in ((w.c_weekly, "/weekly2.csv"), (w.c_master, "/master2.csv"), (w.c_out, "")):
            chip.set_path(OUT + path)
        w.pace.setCurrentIndex(w.pace.findData("Normal" if AFTER > 1 else "Instant"))
        stop()
        w.btn_run.click()
    elif WORK == "circles":
        stop()
        for turn in range(400):               # moves the same circles again and again, and marks them
            if not here():
                return
            c.date_edit.setDate(QDate.currentDate().addDays(turn % 5))
            c.do_add(s, s.getFeature(1 + turn % 9))
            pump(.01)
    elif WORK == "nothing":                   # the person just closes QGIS, with every page open
        for page in ("site_circles", "search_group", "cells_interfered_wedge", "week_memory"):
            T.panel.open(page)
            pump(.4)
        T.tool("week_plan").open()
        pump(1)
        stop()
    elif WORK == "plan":
        T.panel.open("week_memory")
        T.tool("week_plan").open()
        pump(1)
        board = T.tool("week_plan").board
        stop()
        for turn in range(50):
            if not here():
                return
            board.fill_week()
            pump(.05)
            board.save_button.click()
            pump(.2)
            if here():
                P.write(OUT + "/proj.qgz")
            if here():
                board.turn(7)
    t = time.time()
    while time.time() - t < 60:               # killed or closed in here
        if not here():
            return
        pump(.05)
    ok("QGIS was still there after a minute", False)


def check():
    """After starting again with the same profile."""
    T = qgis.utils.plugins.get("interference_toolkit")
    ok("the plugin is there after a restart", T is not None)
    A.install()
    P = QgsProject.instance()
    closer = QTimer()
    closer.timeout.connect(lambda: QApplication.activeModalWidget() and (L("dialog closed:", QApplication.activeModalWidget().windowTitle()),
                                                                         QApplication.activeModalWidget().reject()))
    closer.start(500)
    P.read(OUT + "/proj.qgz")
    pump(1.5)
    c = choose(T)
    known = json.load(open(OUT + "/weeks.json"))
    T.panel.open("week_memory")
    settle(T)
    weeks = {w["week"]: w["sites"] for w in T.history.timeline()}
    ok("the saved weeks are all there and whole", all(weeks.get(k) == v for k, v in known.items()) and not T.history.damaged, weeks)
    ok("no week is there for a part", all(n in (24, 81) for n in weeks.values()), weeks)
    db = sqlite3.connect(T.history.path)
    ok("the file with the weeks is whole", db.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    db.close()
    there = circles()
    ok("every circle can be read", len(there) >= 4 and all(l.isValid() and l.featureCount() == 1 for l in there), [(l.name(), l.isValid(), l.featureCount()) for l in there])
    copy = [f for f in os.listdir(OUT) if "schedule_copy" in f]
    ok("the safety copy is whole", all(json.load(open(OUT + "/" + f)) for f in copy if f.endswith(".json")) and not any("damaged" in f for f in copy), copy)
    # all the circles that were made and not saved with the project can come back
    c.refresh_schedule()
    from interference_toolkit.tools.site_circles import safety
    from interference_toolkit.tools.site_circles import site_circles as M
    lost = [x for x in safety.differences(*M.circle_states(circles())) if x[3]]
    c.ask_back = lambda found: ([(site, kept) for site, kept, _why, is_lost in found if is_lost], False)
    if lost:
        c.bring_back()
        pump(.3)
    left = [x for x in safety.differences(*M.circle_states(circles())) if x[3]]
    ok("lost circles come back", not left, (len(lost), len(left), c.status.text()))
    # and the work can be done again
    T.tool("week_memory").import_files([OUT + "/o41.csv"], OUT + "/master.csv")
    settle(T)
    ok("weeks can be added again", "Added" in T.tool("week_memory").page.note.text(), T.tool("week_memory").page.note.text())
    s = P.mapLayersByName("sites")[0]
    c.do_add(s, s.getFeature(20))
    ok("circles can be added again", "SITE019" in [l.customProperty("circle_site") for l in circles()], c.status.text())
    cw = T.tool("cells_interfered_wedge")
    cw.show()
    w = cw.window
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.btn_run.click()
    settle(T)
    ok("a run works again", w.status.text().startswith("Done"), w.status.text())
    L("files", sorted(f for f in os.listdir(OUT) if f.endswith((".part", "-journal", "-wal", ".damaged"))))


def go():
    try:
        if STEP == "1":
            network()
            if WORK == "bare":                # QGIS as it is, without the plugin, to compare
                sites = QgsVectorLayer("Point", "sites", "memory")
                sites.setCustomProperty("skipMemoryLayersCheck", 1)
                QgsProject.instance().addMapLayer(sites)
                QgsProject.instance().write(OUT + "/proj.qgz")
                stop()
                while here():
                    pump(.05)
            else:
                work(prepare())
        elif WORK != "bare":
            check()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc())
    L("END")
    log.flush()
    if STEP == "2" or HOW == "kill" or here():
        os._exit(0)                           # else QGIS is closing by itself, which has to end well
    if sys.platform == "darwin":              # closed from inside pump(), the loop of a Mac above it never hears of the end
        QTimer.singleShot(0, lambda: QApplication.exit(0))


exec(compile(source[source.index("def hook("):], "end", "exec"))
