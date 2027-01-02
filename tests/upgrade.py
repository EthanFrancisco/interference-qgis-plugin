"""Runs inside QGIS twice (see upgrade.sh): an older release makes circles, a wedge run and saved weeks, then this version is
installed over it, the project opens again, and everything must be there. T_FROM = the ZIP of the older release, T_STEP = 1 or 2.

Older releases have less, so the first step notes what it could do, and the second one looks for exactly that."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")].replace("OUT + \"/crash.txt\", \"w\"", "OUT + \"/crash.txt\", \"a\""), "helpers", "exec"))
import json
import sqlite3

NEW, STEP = os.environ["T_ZIP"], os.environ["T_STEP"]


def tools(T):
    return {type(t).__module__.split(".tools.")[-1].split(".")[0]: t for t in T.tools}


def attempt(facts, name, call):
    """What this release can't do is written down, it is not a mistake of the new one."""
    try:
        facts[name] = call()
    except Exception as e:
        L("not in this release:", name, type(e).__name__, str(e)[:150])


def wait(T, seconds=40):
    end = time.time() + seconds
    while time.time() < end and QgsApplication.taskManager().countActiveTasks():
        pump(.2)
    pump(1)


def circles():
    """{site: (date, visit, note)}, read without the plugin, as any release keeps them."""
    out = {}
    for l in QgsProject.instance().mapLayers().values():
        if l.customProperty("circle_site"):
            f = next(l.getFeatures(), None)
            date = str(f["date"]) if f is not None and "date" in f.fields().names() else ""
            out[str(l.customProperty("circle_site"))] = [date, str(l.customProperty("visit_status") or "Planned"), str(l.customProperty("visit_note") or ""), round(f.geometry().area(), 9) if f is not None else 0]
    return out


def before():
    os.environ["T_ZIP"] = os.environ["T_FROM"]
    T, s, r = start()
    from interference_toolkit import plugin
    L("older release", plugin.version())
    P, facts, by = QgsProject.instance(), {}, tools(T)
    for l, name in ((s, "sites"), (r, "sources")):
        o = QgsVectorFileWriter.SaveVectorOptions()
        o.driverName = "GPKG"
        (getattr(QgsVectorFileWriter, "writeAsVectorFormatV3", None) or QgsVectorFileWriter.writeAsVectorFormatV2)(l, OUT + "/%s.gpkg" % name, P.transformContext(), o)
        P.addMapLayer(QgsVectorLayer(OUT + "/%s.gpkg" % name, name, "ogr"))
        P.removeMapLayer(l.id())
    P.write(OUT + "/proj.qgz")
    s, c = P.mapLayersByName("sites")[0], by["site_circles"].panel
    c.refresh_targets()
    for combo, name in ((c.combo, "sites"), (c.src_combo, "sources")):
        combo.setCurrentIndex(max(combo.findData("l:" + P.mapLayersByName(name)[0].id()), 0))
    if c.combo.currentData() != "l:" + s.id():
        L("not in this release: one layer as the sites")

    def plan():
        for n in range(1, 8):
            c.date_edit.setDate(QDate.currentDate().addDays(n // 4))
            c.do_add(s, s.getFeature(n))
        return sorted(circles())
    attempt(facts, "circles", plan)

    def visit():
        c.tabs.setCurrentIndex(2)
        c.refresh_schedule()
        i = c.tree.topLevelItem(0)
        while i.childCount():
            i = i.child(0)
        c.tree.clearSelection()
        i.setSelected(True)
        c.set_visit("Visited")
        return [k for k, v in circles().items() if v[1] == "Visited"]
    attempt(facts, "visited", visit)

    def run():
        cw = by["cells_interfered_wedge"]
        cw.show()
        w = getattr(cw, "window", None) or cw.win
        for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
            chip.set_path(OUT + path)
        w.pace.setCurrentIndex(w.pace.findData("Instant"))
        (w.run if hasattr(w, "run") and not hasattr(w, "build") else w.build)()
        wait(T)
        return w.wedge_layer.featureCount()
    attempt(facts, "wedges", run)
    attempt(facts, "weeks", lambda: {x["week"]: x["sites"] for x in T.history.timeline()})
    attempt(facts, "history", lambda: T.history.path)
    P.write(OUT + "/proj.qgz")
    facts["all"] = circles()
    json.dump(facts, open(OUT + "/facts.json", "w"))
    ok("the older release made something to find again", len(facts["all"]) == 7, facts)


def after():
    facts = json.load(open(OUT + "/facts.json"))
    from pyplugin_installer import instance
    instance().installFromZipFile(NEW)
    T = qgis.utils.plugins["interference_toolkit"]
    from interference_toolkit import plugin, weeks
    L("this version", plugin.version())
    A.install()
    no_holidays()
    P = QgsProject.instance()
    P.read(OUT + "/proj.qgz")
    wait(T)
    now = circles()
    ok("every circle is there, with its day, visit, note and size", now == facts["all"], [(k, v, now.get(k)) for k, v in facts["all"].items() if now.get(k) != v])
    c = T.tool("site_circles").panel
    T.panel.open("site_circles")
    c.tabs.setCurrentIndex(2)
    c.refresh_schedule()
    pump(.5)
    listed = [x for x in c.sched_flat]
    ok("the schedule lists them", len(listed) == len(now), (len(listed), c.status.text()))
    from interference_toolkit.tools.site_circles import site_circles as M
    groups = [g.name() for g in P.layerTreeRoot().findGroup(M.SCHEDULE_GROUP).children()]
    ok("the groups of the weeks have the names of now", set(groups) == {M.week_of(v[0]) for v in now.values()}, groups)
    if "weeks" in facts:
        want = {weeks.from_calendar(k): v for k, v in facts["weeks"].items()}
        got = {x["week"]: x["sites"] for x in T.history.timeline()}
        ok("the saved weeks are there, by their name of now", got == want and T.history.path == facts["history"], (got, want))
    wedges = [l for l in P.mapLayers().values() if l.customProperty("cells_interfered_wedge") and l.isSpatial()]
    if facts.get("wedges"):
        ok("the wedges are there", len(wedges) == 1 and wedges[0].featureCount() == facts["wedges"], [(l.name(), l.featureCount()) for l in wedges])
    # a new run goes into that layer, and the work goes on
    cw = T.tool("cells_interfered_wedge")
    cw.show()
    w = cw.window
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.build()
    wait(T)
    ok("a run works", w.status.text().startswith("Done"), w.status.text())
    ok("it has the week in its name", w.wedge_layer.name() == "2026WK52_Interfered Cells (Outdoor)", w.wedge_layer.name())
    if len(wedges) == 1 and wedges[0].name():
        ok("the run went into the layer that was there", w.wedge_layer.id() == wedges[0].id() or len([l for l in P.mapLayers().values() if l.customProperty("cells_interfered_wedge") and l.isSpatial()]) == 2, [l.name() for l in P.mapLayers().values()])
    s = P.mapLayersByName("sites")[0]
    c.refresh_targets()
    ok("the layers of sites and sources are still chosen", c.combo.currentData() == "l:" + s.id() and c.src_combo.currentText() == "sources", (c.combo.currentText(), c.src_combo.currentText()))
    c.combo.setCurrentIndex(c.combo.findData("l:" + s.id()))
    c.date_edit.setDate(QDate.currentDate().addDays(3))
    c.do_add(s, s.getFeature(20))
    c.do_add(s, s.getFeature(1))
    later = circles()
    ok("a new circle, and an old one that moves", "SITE019" in later and later["SITE000"][0] != facts["all"]["SITE000"][0] and len(later) == 8, (c.status.text(), later.get("SITE000")))
    for page in ("search_group", "cells_interfered_wedge", "source_finder", "week_memory", "site_circles"):
        T.panel.open(page)
        pump(.4)
    T.tool("week_plan").open()
    pump(1)
    P.write(OUT + "/proj.qgz")
    P.read(OUT + "/proj.qgz")
    wait(T)
    ok("all of it is there after opening the project again", circles() == later, circles())
    db = sqlite3.connect(T.history.path)
    ok("the file of the weeks is whole", db.execute("PRAGMA integrity_check").fetchone()[0] == "ok")
    db.close()


def main():
    before() if STEP == "1" else after()


exec(compile("def go():" + open(os.path.join(HERE, "qgis_smoke_test.py"), encoding="utf-8").read().split("def go():", 1)[1], "end", "exec"))
