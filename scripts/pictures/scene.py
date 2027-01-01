"""Runs inside QGIS: installs the ZIP, works through a week with the invented network and takes the screenshots.

shot() also writes down where every button, tab, list and row is, so pictures.html can mark them by name."""
import datetime
import json
import os
import sys
import time
import traceback

from qgis.core import *
from qgis.PyQt.QtCore import *
from qgis.PyQt.QtGui import *
from qgis.PyQt.QtWidgets import *
from qgis.utils import iface
import qgis.utils

OUT = os.environ["G_OUT"]
HOME = OUT + "/project"
DARK = os.environ["G_THEME"] == "dark"
sys.path.insert(0, os.environ["G_HERE"])
import world as W

places = {}                                   # picture -> its size, and name -> [x, y, width, height]
logfile = open(OUT + "/log.txt", "w")


def say(*text):
    print(*text, file=logfile, flush=True)


def pump(seconds=.5):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(.01)


def until(done, seconds=60):
    end = time.time() + seconds
    while not done() and time.time() < end:
        pump(.1)


def shot(widget, name, extra=None):
    iface.messageBar().clearWidgets()
    pump(.6)
    widget.grab().save("%s/%s.png" % (OUT, name))
    found = places[name] = {"size": [widget.width(), widget.height()]}
    whole = QRect(0, 0, widget.width(), widget.height())

    def note(key, w, rect):
        r = QRect(w.mapTo(widget, rect.topLeft()), rect.size()) & whole
        key = " ".join(key.replace("\u25b6", "").split())
        if key and r.width() > 4 and r.height() > 4:
            found.setdefault(key, [r.x(), r.y(), r.width(), r.height()])
    for w in widget.findChildren(QWidget):
        if not w.isVisible() or w.visibleRegion().isEmpty():
            continue
        if isinstance(w, QTabBar):
            for i in range(w.count()):
                note(w.tabText(i).split(" (")[0], w, w.tabRect(i))
        elif isinstance(w, (QAbstractButton, QGroupBox)):
            note(w.text() if isinstance(w, QAbstractButton) else w.title(), w, w.rect())
        elif isinstance(w, QTreeWidget):
            it = QTreeWidgetItemIterator(w)
            while it.value():
                note("row " + it.value().text(0), w.viewport(), w.visualItemRect(it.value()))
                it += 1
    for key, w in (extra or {}).items():
        note(key, w, w.rect())
    say("shot", name, *found["size"])


def grab_menu(menu, name):
    menu.popup(QPoint(40, 40))
    pump(.4)
    menu.grab().save("%s/%s.png" % (OUT, name))
    places[name] = {"size": [menu.width(), menu.height()]}
    for a in menu.actions():
        r = menu.actionGeometry(a)
        places[name][a.text()] = [r.x(), r.y(), r.width(), r.height()]
    menu.close()


def main():
    window, canvas, project = iface.mainWindow(), iface.mapCanvas(), QgsProject.instance()
    if DARK:
        QgsApplication.setUITheme("Night Mapping")
        iface.currentThemeChanged.emit("Night Mapping")
        pump(1)
    window.resize(1500, 940)
    for d in window.findChildren(QDockWidget):
        d.hide()
    import pyplugin_installer
    pyplugin_installer.instance().installFromZipFile(os.environ["G_ZIP"])
    kit = qgis.utils.plugins["interference_toolkit"]
    pump(4)
    sites, search, wedges, finder, memory, plan = (kit.tool(n) for n in (
        "site_circles", "search_group", "cells_interfered_wedge", "source_finder", "week_memory", "week_plan"))
    from interference_toolkit.tools.site_circles import site_circles as circles
    page, dock = sites.panel, kit.panel
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    QMessageBox.warning = staticmethod(lambda *a, **k: say("WARNING", a[1:]))

    # ---- the project: roads, sites and known sources
    plain = QColor("#1c2128" if DARK else "#f7f8f6")
    project.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    canvas.setCanvasColor(plain)
    project.setBackgroundColor(plain)
    root = project.layerTreeRoot()

    def layer(kind, name, features, symbol, group):
        new = QgsVectorLayer(kind, name, "memory")
        rows = []
        for geometry, values in features:
            f = QgsFeature(new.fields())
            f.setGeometry(geometry)
            f.setAttributes(values)
            rows.append(f)
        new.dataProvider().addFeatures(rows)
        new.updateExtents()
        new.setRenderer(QgsSingleSymbolRenderer(symbol))
        project.addMapLayer(new, False)
        (root.findGroup(group) or root.insertGroup(0, group)).addLayer(new)
        return new

    with open(os.environ["G_BASE"] + "/background.json") as f:
        roads = json.load(f)
    for name, kinds, color, width in (("small", range(3, 9), "#343b44" if DARK else "#dcdfe0", ".25"), ("main", range(3), "#525b66" if DARK else "#c3c9cc", ".7")):
        layer("LineString?crs=EPSG:4326", name, [(QgsGeometry.fromPolylineXY([QgsPointXY(*p) for p in line]), []) for k, line in roads if k in kinds],
              QgsLineSymbol.createSimple({"color": color, "width": width}), "Roads")
    import random
    random.seed(9)
    edge = "#1c2128" if DARK else "white"
    point = lambda x, y: QgsGeometry.fromPointXY(QgsPointXY(x, y))
    known = layer("Point?crs=EPSG:4326&" + "&".join("field=%s:string" % n for n in (
        "Source Number", "Source Name", "Source Address", "Activity", "Status", "Affected Site")), "Appsheet",
        [(point(W.X + random.uniform(-.09, .09), W.Y + random.uniform(-.07, .07)),
          ["S%03d" % i, "Booster %d" % i, "Made-up street %d" % i, "Scan", "Open", W.SITES[i % 80]["name"]]) for i in range(70)],
        QgsMarkerSymbol.createSimple({"name": "diamond", "color": "#fb8c00", "outline_color": edge, "size": "2.4"}), "Sources")
    masts = layer("Point?crs=EPSG:4326&field=SITE NAME:string&field=BCF Name:string&field=Site Type:string", "Sites",
                  [(point(q["x"], q["y"]), [q["name"], q["name"], "Macro"]) for q in W.SITES],
                  QgsMarkerSymbol.createSimple({"name": "circle", "color": "#c9d1d9" if DARK else "#37474f", "outline_color": edge, "size": "2.2"}), "Sites")
    project.write(HOME + "/week.qgz")
    files = W.write(HOME)
    everything = masts.extent()
    everything.scale(1.05)

    def look_at(rect):
        canvas.setExtent(rect)
        pump(1)
        until(lambda: not canvas.isDrawing(), 20)
        pump(.5)

    look_at(everything)
    until(lambda: page.drives.setup is None, 120)
    say("roads", page.drives.ready())
    page.refresh_targets()
    page.combo.setCurrentIndex(page.combo.findData("l:" + masts.id()))
    page.src_combo.setCurrentIndex(page.src_combo.findData("l:" + known.id()))
    top = {"next step": kit.next_step, "territory": dock.territory_buttons.buttons()[0].parentWidget()}

    def install():
        def look():
            box = QApplication.activeModalWidget()
            try:
                tabs = next(w for w in box.findChildren(QListWidget) if w.objectName() == "mOptionsListWidget")
                tabs.setCurrentRow(next(i for i in range(tabs.count()) if "ZIP" in tabs.item(i).text()))
                box.resize(820, 420)
                pump(.8)
                field = next(q for q in box.findChildren(QgsFileWidget) if q.isVisible())
                os.makedirs(OUT + "/Downloads", exist_ok=True)
                os.chdir(OUT + "/Downloads")
                open("interference_toolkit-with-roads.zip", "w").close()      # else the button stays grey
                field.lineEdit().setText("interference_toolkit-with-roads.zip")
                if DARK:                              # this theme of QGIS writes black on black here
                    field.lineEdit().setStyleSheet("color: #dddddd")
                shot(box, "install", {"file": field, "tabs": tabs})
                r = tabs.visualItemRect(tabs.currentItem())
                p = tabs.viewport().mapTo(box, r.topLeft())
                places["install"]["Install from ZIP"] = [p.x(), p.y(), r.width(), r.height()]
            except Exception:
                say("FAIL install", traceback.format_exc())
            box.reject()
        QTimer.singleShot(3000, look)
        iface.actionManagePlugins().trigger()
        pump(1)

    def setup():
        next(b for b in dock.territory_buttons.buttons() if b.text() == "T2").click()
        dock.open("site_circles")
        page.setup_box.setCollapsed(False)
        shot(dock, "setup", dict(top, sites=page.combo, sources=page.src_combo))
        page.setup_box.setCollapsed(True)

    def run():
        dock.open("cells_interfered_wedge")
        wedges.show()
        w = wedges.window
        w.c_weekly.set_path(files[3])
        w.c_master.set_path(HOME + "/Masterlist.csv")
        os.makedirs(HOME + "/Results", exist_ok=True)
        w.c_out.set_path(HOME + "/Results")
        w.pace.setCurrentIndex(w.pace.findData("Instant"))
        w.resize(1000, 660)
        chips = {"weekly": w.c_weekly, "masterlist": w.c_master, "Appsheet file": w.c_sources, "output": w.c_out, "run": w.btn_run, "results": w.drawer, "status": w.status}
        shot(w, "run", chips)
        w.build()
        until(lambda: finder.task is None)
        pump(3)
        shot(w, "run_done", chips)
        w.resize(1300, 660)
        shot(w, "files", chips)
        w.resize(1000, 660)
        more = next(b for b in w.findChildren(QAbstractButton) if b.text().startswith("More"))
        grab_menu(more.menu(), "menu_more")
        w.close()
        memory.import_files(files[:3], HOME + "/Masterlist.csv")
        until(lambda: memory.task is None)
        pump(1)
        wedges.show()                         # again, now with the day pattern of four weeks
        w.build()
        until(lambda: finder.task is None)
        pump(2)
        w.close()
        # the layers of the first run are not needed
        project.removeMapLayers([l.id() for l in project.mapLayers().values() if ", 20" in l.name()])
        memory.page.note.hide()

    def lists():
        dock.open("cells_interfered_wedge")
        pump(1)
        wedges.page.tree.clearSelection()
        shot(dock, "wedges", dict(top, list=wedges.page.tree))
        wedges.page.tree.topLevelItem(0).setSelected(True)
        kit.show_site(wedges.page.tree.topLevelItem(0).text(0))
        pump(1)
        shot(dock, "card", dict(top, card=kit.card))
        kit.card.close_card()

    def locate():
        dock.open("source_finder")
        g = finder.page
        g.tree.setCurrentItem(g.tree.topLevelItem(0))
        g.zoom()
        q = g.found[0]["place"]
        look_at(QgsRectangle(q.x() - .014, q.y() - .009, q.x() + .014, q.y() + .009))
        shot(dock, "locate", dict(top, list=g.tree))
        shot(canvas, "map_locate")

    def weeks():
        dock.open("week_memory")
        memory.page.tabs.setCurrentIndex(0)
        memory.page.on_map.setChecked(True)
        look_at(everything)
        pump(1)
        shot(dock, "weeks", dict(top, slider=memory.page.slider, list=memory.page.tree))
        window.resize(1180, 760)
        look_at(everything)
        shot(window, "window", dict(top, panel=dock, map=canvas, toolbar=kit.toolbar, list=memory.page.tree))
        window.resize(1500, 940)
        memory.page.on_map.setChecked(False)

    def board():
        b = plan.board
        plan.open()
        pump(1)
        m = W.NEXT_MONDAY
        b.monday = QDate(m.year, m.month, m.day)
        b.refresh()
        pump(1)
        b.resize(1180, 480)
        shot(b, "board_empty", {"to plan": b.columns[0]})
        b.fill_week()
        until(lambda: not (page.drives.held_task or page.drives.pair_task or page.drives.wanted), 20)
        pump(1)
        shot(b, "board", {"monday": b.columns[1], "monday head": b.heads[1], "to plan": b.columns[0]})
        b.list_days_off()
        grab_menu(b.off_menu, "menu_off")
        b.save()
        pump(1)
        b.hide()

    def schedule():
        dock.open("site_circles")
        page.tabs.setCurrentIndex(2)
        page.refresh_schedule()
        look_at(everything)
        shot(dock, "sites", dict(top, date=page.date_edit, radius=page.radius))
        for text in ("Visit", "Edit", "Route"):
            grab_menu(next(b for b in page.findChildren(QToolButton) if b.text() == text).menu(), "menu_" + text.lower())
        day = W.NEXT_MONDAY.strftime("%m-%d-%Y")
        # the parts of the map, for the page with the words
        ring = next(l for l in circles.circle_layers() if circles.circle_info(l)[1] == day)
        spot = finder.page.found[0]["place"]
        near = min(circles.circle_layers(), key=lambda l: circles.circle_shape(l).centroid().asPoint().sqrDist(spot))
        c = circles.circle_shape(near).centroid().asPoint()
        look_at(QgsRectangle(c.x() - .027, c.y() - .017, c.x() + .027, c.y() + .017))
        shot(canvas, "map_words")
        xy = canvas.getCoordinateTransform()
        marks = places["map_words"]
        view = canvas.extent()

        def mark(name, p):
            q = xy.transform(p)
            marks[name] = [round(q.x()) - 12, round(q.y()) - 12, 24, 24]
        mark("spot", spot)
        mark("circle", QgsPointXY(c.x(), circles.circle_shape(near).boundingBox().yMaximum()))
        red = sorted((s for s in W.SITES if view.contains(QgsPointXY(s["x"], s["y"]))), key=lambda s: QgsPointXY(s["x"], s["y"]).sqrDist(spot))
        bad = {r["bcf"] for r in wedges.window.res["wedges"]}
        mark("wedge", next(QgsPointXY(s["x"], s["y"]) for s in red if s["name"] in bad))
        edges = [(circles.circle_shape(l).centroid().asPoint(), circles.circle_shape(l).boundingBox().width() / 2) for l in circles.circle_layers()]
        clean = [s for s in red if s["name"] not in bad and all(abs(p.distance(s["x"], s["y"]) - r) > .003 for p, r in edges)]
        if clean:
            mark("site", QgsPointXY(clean[0]["x"], clean[0]["y"]))
        inside = [f.geometry().asPoint() for f in known.getFeatures() if view.contains(f.geometry().asPoint())]
        if inside:
            mark("source", min(inside, key=lambda p: p.sqrDist(c)))
        # the sources in the circles of one day
        for l in circles.circle_layers():
            root.findLayer(l.id()).setItemVisibilityChecked(circles.circle_info(l)[1] == day)
        look_at(everything)
        first = page.tree.topLevelItem(0).child(0)
        page.tree.clearSelection()
        first.setSelected(True)
        page.list_sources()
        pump(1)
        shot(dock, "sources", dict(top, list=page.src_table))
        for l in (known, masts):
            l.removeSelection()
        page.tabs.setCurrentIndex(2)
        pump(.5)
        first = page.tree.topLevelItem(0).child(0)
        page.tree.clearSelection()
        first.setSelected(True)
        page.play_route()
        until(lambda: page.drives.task is None, 30)
        for i in range(40):
            canvas.grab().scaledToWidth(1100, Qt.TransformationMode.SmoothTransformation).save("%s/route%02d.png" % (OUT, i))
            pump(.05)
        shot(dock, "route", top)
        shot(canvas, "map_route")

    def proof():
        x, y = W.SOURCES[1][:2]
        q = min(W.SITES, key=lambda s: (s["x"] - x) ** 2 + (s["y"] - y) ** 2)
        d = W.VISIT
        page.make_circle(q["name"], QgsPointXY(q["x"], q["y"]), QDate(d.year, d.month, d.day))
        l = next(l for l in circles.circle_layers() if circles.circle_info(l)[:2] == (q["name"], d.strftime("%m-%d-%Y")))
        l.setCustomProperty("visit_status", "Visited")
        l.setCustomProperty("visit_note", "Booster switched off by the owner")
        dock.open("week_memory")
        memory.page.tabs.setCurrentIndex(1)
        pump(2)
        shot(dock, "proof", dict(top, visits=memory.page.proof_tree, cells=memory.page.case_cells))

    def find():
        dock.open("search_group")
        d = search.page
        pump(.5)
        d.group_box.setCurrentIndex(d.group_box.findText("Sites"))
        d.refresh_fields()
        d.text_box.setPlainText("LAKE, GREEN HILL")
        d.search()
        pump(1)
        shot(dock, "search", dict(top, group=d.group_box, terms=d.text_box, list=d.results))

    def guide():
        dock.open("week_memory")
        kit.help.toggle()
        pump(2)
        shot(dock, "help", dict(top, topic=kit.help.findChild(QComboBox), search=kit.help.findChild(QLineEdit),
                                text=kit.help.findChild(QTextBrowser)))

    def verify():
        source = min(known.getFeatures(), key=lambda f: f.geometry().asPoint().sqrDist(QgsPointXY(W.X, W.Y)))
        day = W.NEXT_MONDAY + datetime.timedelta(days=4)
        dock.open("site_circles")
        page.date_edit.setDate(QDate(day.year, day.month, day.day))
        page.verify([(known, source)])
        p = source.geometry().asPoint()
        look_at(QgsRectangle(p.x() - .027, p.y() - .017, p.x() + .027, p.y() + .017))
        shot(canvas, "map_verify")

    for step in (install, setup, run, lists, locate, weeks, board, schedule, proof, find, guide, verify):
        try:
            step()
            say("ok", step.__name__)
        except Exception:
            say("FAIL", step.__name__, traceback.format_exc())
    with open(OUT + "/places.js", "w") as f:
        f.write("window.PLACES = %s;\n" % json.dumps(places, indent=1))
    say("END")


def go():
    try:
        main()
    except Exception:
        say("FAIL main", traceback.format_exc())
    QgsProject.instance().setDirty(False)
    os._exit(0)


QTimer.singleShot(3000, go)
