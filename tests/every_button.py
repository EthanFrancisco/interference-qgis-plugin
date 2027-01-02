"""Runs inside QGIS (tests/run.sh light every_button): the buttons, menus and messages that qgis_smoke_test.py does not reach."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "qgis_smoke_test.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def weeks_test(")], "helpers", "exec"))      # data(), csvs(), ok(), pump() and the like

import gc
import re

from qgis.PyQt.QtCore import QPoint, QRect, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QFont

USER = Qt.ItemDataRole.UserRole


def pump(seconds=.5):
    """Also cleans up like Python does now and then. A handler that only refers to itself is gone after that, and a click
    on it crashes QGIS."""
    gc.unfreeze()
    gc.collect()
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(.01)


Yes, No = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.No


class Answers:
    """Stands in for the person at every dialog and menu."""
    said, asked, opened = [], [], []
    answer, path, choice, text, seen = Yes, "", "", ("", True), []

    @classmethod
    def menu(cls, menu, *a):
        def every(m):
            for x in m.actions():
                if x.menu() is not None:
                    yield from every(x.menu())
                elif not x.isSeparator():
                    yield x
        actions = list(every(menu))
        cls.seen = [x.text() for x in actions]
        if not cls.choice:
            return None
        found = next(x for x in actions if x.text().startswith(cls.choice))
        found.trigger()
        return found

    @classmethod
    def install(cls):
        QMenu.exec = lambda self, *a: cls.menu(self, *a)
        if hasattr(QMenu, "exec_"):
            QMenu.exec_ = QMenu.exec
        QMessageBox.question = staticmethod(lambda *a, **k: (cls.asked.append(a[2]), cls.answer)[1])
        for name in ("warning", "information", "critical"):
            setattr(QMessageBox, name, staticmethod(lambda *a, **k: cls.said.append(a[2])))
        QMessageBox.about = staticmethod(lambda *a, **k: cls.said.append(a[2]))
        QFileDialog.getSaveFileName = staticmethod(lambda *a, **k: cls.path if isinstance(cls.path, tuple) else (cls.path, ""))
        QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (cls.path, ""))
        QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: (cls.path if isinstance(cls.path, list) else [], ""))
        QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: cls.path)
        QInputDialog.getText = staticmethod(lambda *a, **k: cls.text)
        QInputDialog.getItem = staticmethod(lambda *a, **k: (a[3][0], cls.text[1]))
        QDesktopServices.openUrl = staticmethod(lambda url: cls.opened.append(url.toString()) or True)


import faulthandler
faulthandler.enable(open(OUT + "/crash.txt", "w"))
A = Answers


def right_click(view, choice, row=0):
    """The menu of a list or table, with this entry chosen."""
    A.choice = choice
    if isinstance(view, QTableWidget):
        pos = view.visualItemRect(view.item(row, 0)).center()
    else:
        pos = view.visualItemRect(view.topLevelItem(row) if isinstance(view, QTreeWidget) else view.item(row)).center()
    view.customContextMenuRequested.emit(pos)
    A.choice = ""
    pump(.3)
    return A.seen


def lines(path):
    return len(open(path, encoding="utf-8-sig").read().splitlines())


def rows_of(path):
    layer = QgsVectorLayer(path, "x", "ogr")
    return layer.featureCount() if layer.isValid() else -1


def start():
    from pyplugin_installer import instance
    instance().installFromZipFile(os.environ["T_ZIP"])
    T = qgis.utils.plugins["interference_toolkit"]
    A.install()
    no_holidays()
    s, r = data()
    csvs()
    iface.mapCanvas().setExtent(s.extent())
    pump(1)
    return T, s, r


def sites_page(T, s, r):
    from interference_toolkit.tools.site_circles import site_circles as M
    c = T.tool("site_circles").panel
    T.panel.open("site_circles")
    c.refresh_targets()
    c.combo.setCurrentIndex(c.combo.findData("l:" + s.id()))
    c.src_combo.setCurrentIndex(c.src_combo.findData("l:" + r.id()))
    feats = list(s.getFeatures())
    P = QgsProject.instance()
    # nothing there yet: each button says so
    for i, name in ((0, "Sites"), (1, "Sources"), (2, "Schedule")):
        c.tabs.setCurrentIndex(i)
        c.btn_export.click()
        ok("export says that %s is empty" % name, "Nothing in the" in c.status.text(), c.status.text())
        c.btn_copy.click()
        c.btn_layer.click()
    for act in (c.act_plan, c.act_note, c.act_date, c.act_delete, c.act_route, c.act_maps, c.act_maps_copy, c.act_list, c.act_day, c.btn_verify):
        c.status.setText("")
        (act.trigger if hasattr(act, "trigger") else act.click)()
        ok("%s without a selection" % act.text(), "first" in c.status.text(), c.status.text())
    c.date_edit.setDate(QDate.currentDate())
    for i in (0, 1, 7):
        c.do_add(s, feats[i])
    c.date_edit.setDate(QDate.currentDate().addDays(1))
    c.do_add(s, feats[14])
    c.do_select(s, feats[7])
    pump(.5)
    ok("circles and lists", len(M.circle_layers()) == 4 and c.site_table.rowCount() and c.src_table.rowCount(),
       (c.site_table.rowCount(), c.src_table.rowCount()))
    # every tab goes to Excel, CSV and the clipboard
    for i, name in ((0, "sites"), (1, "sources"), (2, "schedule")):
        c.tabs.setCurrentIndex(i)
        count = (c.site_table.rowCount(), c.src_table.rowCount(), len(c.sched_flat))[i]
        A.path = OUT + "/%s.xlsx" % name
        c.btn_export.click()
        ok("%s to Excel" % name, rows_of(A.path) == count and "Saved" in c.status.text(), (rows_of(A.path), count, c.status.text()))
        A.path = (OUT + "/%s_2" % name, "CSV file (*.csv)")
        c.btn_export.click()
        ok("%s to CSV, without typing .csv" % name, lines(OUT + "/%s_2.csv" % name) == count + 1, c.status.text())
        c.btn_copy.click()
        ok("%s copied" % name, len(QApplication.clipboard().text().split("\n")) == count + 1)
    A.path = ""
    c.btn_export.click()
    A.said.clear()
    A.path = OUT + "/no_such_folder/x.csv"
    c.btn_export.click()
    ok("a file that can't be written is said", len(A.said) == 1, A.said)
    A.path = OUT + "/no_such_folder/x.xlsx"
    c.btn_export.click()
    ok("the same for Excel", len(A.said) == 2, A.said)
    # a tab as a layer, twice for the same site
    for i, count in ((0, c.site_table.rowCount()), (1, c.src_table.rowCount())):
        c.tabs.setCurrentIndex(i)
        for n in range(2):
            before = len(P.mapLayers())
            c.btn_layer.click()
            pump(.3)
            made = [l for l in P.mapLayers().values() if l.customProperty("sources_of")]
            ok("tab %d as a layer, time %d" % (i, n + 1), len(P.mapLayers()) == before + (n == 0) and made and all(l.isValid() for l in made)
               and count in [l.featureCount() for l in made], (len(made), c.status.text(), A.said[2:]))
    # the menus of the two tables, and a click on a row
    c.tabs.setCurrentIndex(1)
    c.src_table.cellClicked.emit(0, 0)
    pump(.2)
    names = right_click(c.src_table, "Find")
    ok("source found from the menu", T.panel.current() == "search_group" and len(T.tool("search_group").page.matches) > 0, names)
    T.panel.open("site_circles")
    c.tabs.setCurrentIndex(0)
    c.site_table.cellClicked.emit(0, 0)
    pump(.2)
    ok("a click on a site opens its card", T.card.isVisible(), T.card.bcf)
    right_click(c.site_table, "Find")
    ok("site found from the menu", T.panel.current() == "search_group" and T.tool("search_group").page.matches)
    c.table_menu(c.site_table, M.SITE_COLS[0][0], QPoint(5, 5000))
    T.panel.open("site_circles")
    # filters of the sources
    c.tabs.setCurrentIndex(1)
    every = c.src_table.rowCount()
    c.f_search.setText("booster 1")
    pump(.1)
    ok("source filter", 0 < c.src_table.rowCount() < every)
    c.f_activity.setCurrentIndex(1)
    c.f_status.setCurrentIndex(1)
    c.f_search.setText("")
    c.f_activity.setCurrentIndex(0)
    c.f_status.setCurrentIndex(0)
    ok("source filter off", c.src_table.rowCount() == every)
    # the schedule
    c.tabs.setCurrentIndex(2)
    c.refresh_schedule()
    week = c.tree.topLevelItem(0)
    for combo in (c.f_week, c.f_visit, c.f_order):
        for k in range(combo.count()):
            combo.setCurrentIndex(k)
        combo.setCurrentIndex(0)
    week = c.tree.topLevelItem(0)
    week.setSelected(True)
    c.act_list.trigger()
    pump(.3)
    ok("sources of the selection", c.tabs.currentIndex() == 1 and c.src_table.rowCount() > 0 and "each counted once" in c.status.text(), c.status.text())
    c.tabs.setCurrentIndex(2)
    c.refresh_schedule()
    day = c.tree.topLevelItem(0).child(0)
    c.tree.topLevelItem(0).setExpanded(True)
    day.setExpanded(True)
    day.setExpanded(False)
    day.setExpanded(True)
    c.tree.clearSelection()
    one = day.child(0)
    c.tree.itemDoubleClicked.emit(one, 0)
    pump(.5)
    one.setSelected(True)
    pos = c.tree.visualItemRect(one).center()
    A.choice = "Find"
    c.tree_menu(pos)
    ok("circle found from the menu", T.panel.current() == "search_group")
    T.panel.open("site_circles")
    for choice, answer in (("Visited", None), ("Ongoing", None), ("Planned", None), ("Add note", ("gate locked", True)), ("Add note", ("", False)),
                           ("Play route", None), ("Open route", None), ("Copy the Google", None), ("List the sources", None)):
        c.tabs.setCurrentIndex(2)
        A.choice, A.text = choice, answer or A.text
        c.tree_menu(pos)
        pump(.2)
    A.choice = ""
    ok("Google Maps opened and copied", any("google" in u for u in A.opened) and "google" in QApplication.clipboard().text(), A.opened)
    ok("the note is there", any(l.customProperty("visit_note") == "gate locked" for l in M.circle_layers()))
    # delete, and bring back
    c.tabs.setCurrentIndex(2)
    c.refresh_schedule()
    c.tree.topLevelItem(0).child(0).child(0).setSelected(True)
    A.answer = No
    c.act_delete.trigger()
    ok("No keeps the circle", len(M.circle_layers()) == 4)
    A.answer = Yes
    c.act_delete.trigger()
    pump(.5)
    ok("Yes deletes it", len(M.circle_layers()) == 3 and "Bring back" in c.status.text(), c.status.text())
    ask, c.ask_back = c.ask_back, lambda found: ([(x[0], x[1]) for x in found], False)
    c.act_back.trigger()
    c.ask_back = ask
    pump(.5)
    ok("it comes back", len(M.circle_layers()) == 4, (len(M.circle_layers()), c.status.text()))
    for i in range(3):
        c.tabs.setCurrentIndex(i)
    c.btn_clear.click()
    ok("deselect all", c.src_table.rowCount() == 0 and not s.selectedFeatureCount() and not r.selectedFeatureCount())
    c.btn_week.click()
    pump(.5)
    ok("Plan my week opens the board", T.tool("week_plan").board.isVisible())
    T.tool("week_plan").board.hide()
    # circles are recoloured for the background map
    for name, url, kind in (("OpenStreetMap", "https://tile.openstreetmap.org/{z}/{x}/{y}.png", "osm"),
                            ("Google Satellite", "https://mt1.google.com/vt/lyrs%3Ds%26x={x}%26y={y}%26z={z}", "sat")):
        base = QgsRasterLayer("type=xyz&url=" + url, name, "wms")
        P.addMapLayer(base, False)
        P.layerTreeRoot().addLayer(base)
        pump(1)
        M.update_circle_colors()
        ok("colour for " + name, M.basemap_kind() == kind, (M.basemap_kind(), base.isValid(), base.source()))
        P.removeMapLayer(base.id())
        pump(.3)
    # a circle is deleted in the Layers panel, and the list is used at once
    T.panel.open("site_circles")
    c.tabs.setCurrentIndex(2)
    c.refresh_schedule()
    c.f_week.setCurrentIndex(0)
    c.f_visit.setCurrentIndex(0)
    layer = M.circle_layers()[-1]
    site, count = layer.customProperty("circle_site"), len(c.sched_flat)
    P.removeMapLayer(layer.id())
    c.render_schedule()
    pump(.4)
    ok("the schedule follows the Layers panel", len(c.sched_flat) == count - 1 and site not in [x[3] for x in c.sched_flat], (site, count, len(c.sched_flat)))
    c.do_add(s, next(f for f in feats if f["SITE NAME"] == site))


def search_page(T, s, r):
    T.panel.open("search_group")
    d = T.tool("search_group").page
    P = QgsProject.instance()
    d.refresh_groups()
    d.group_box.setCurrentIndex(d.group_box.findText("Sources"))
    d.group_box.activated.emit(d.group_box.currentIndex())
    d.clear_all()
    d.search()
    ok("search without words", "Enter a search term" in d.status.text())
    for call, text in ((d.export_csv, "Nothing to export"), (d.save_layers, "Nothing to save"), (d.zoom_all, "No mappable")):
        call()
        ok(text, text in d.status.text(), d.status.text())
    d.only_button.setChecked(True)
    ok("nothing to filter", not d.only_button.isChecked() and "Run a search" in d.status.text())
    # words from files
    for name, text, count in (("t.txt", "Booster 1\n\nBooster 2\nBooster 1\n", 2), ("t.csv", "Name,Other\nBooster 3,x\nBooster 4,y\n", 2), ("empty.csv", "", 0)):
        A.path, A.text = OUT + "/" + name, ("", True)
        open(A.path, "w", encoding="utf-8").write(text)
        d.load_terms()
        ok("words from " + name, "%d terms" % count in d.status.text() if count else "empty" in d.status.text(), d.status.text())
    open(OUT + "/old.txt", "wb").write("Peñablanca\n".encode("cp1252"))
    A.path = OUT + "/old.txt"
    d.load_terms()
    ok("words from an old Windows file", d.text_box.toPlainText() == "Peñablanca", d.text_box.toPlainText())
    for name, data, words, said in (("excel.txt", "Booster 1\tx\r\nBooster 2\ty\r\n".encode("utf-16"), "Booster 1\tx\nBooster 2\ty", "2 terms"),
                                    ("book.xlsx", b"PK\x03\x04\0\0", "before", "not a text"), ("odd.txt", b"\x81\x8d A\xf1o\n", None, "1 term")):
        d.text_box.setPlainText("before")
        open(OUT + "/" + name, "wb").write(data)
        A.path = OUT + "/" + name
        d.load_terms()
        ok("words from " + name, said in d.status.text() and words in (None, d.text_box.toPlainText()), (d.status.text(), d.text_box.toPlainText()))
    A.path = OUT + "/gone.txt"
    d.load_terms()
    ok("a file that is gone", "Could not open" in d.status.text(), d.status.text())
    d.text_box.setPlainText("Booster 1")
    d.exact.setChecked(True)
    d.search()
    ok("exact search", len(d.matches) == 1, len(d.matches))
    d.exact.setChecked(False)
    d.search()
    n = len(d.matches)
    A.path = OUT + "/found.csv"
    d.export_csv()
    ok("results to CSV", lines(A.path) == n + 1, d.status.text())
    A.path = OUT + "/no_such_folder/x.csv"
    d.export_csv()
    ok("results to a folder that is gone", "Could not save" in d.status.text(), d.status.text())
    names = right_click(d.results, "Copy value")
    ok("copy value", QApplication.clipboard().text().startswith("Booster"), names)
    right_click(d.results, "Copy coordinates")
    ok("copy coordinates", QApplication.clipboard().text().count(",") == 1, QApplication.clipboard().text())
    right_click(d.results, "Open in Google Maps")
    right_click(d.results, "Zoom to feature")
    right_click(d.results, "Open attribute form")
    for w in QApplication.topLevelWidgets():
        if isinstance(w, QDialog) and w.isVisible():
            w.reject()
    # save the project while only matches are shown: the file keeps the real style
    d.only_button.setChecked(True)
    ok("only matches", r.renderer().type() == "RuleRenderer")
    P.write()
    import re
    import zipfile
    book = zipfile.ZipFile(P.fileName())
    text = book.read(next(n for n in book.namelist() if n.endswith(".qgs"))).decode("utf-8")
    kinds = [re.search('renderer-v2[^>]* type="([^"]+)"', x).group(1) for x in re.findall("<maplayer .*?</maplayer>", text, re.S) if ">sources<" in x]
    ok("the saved project has the real style", kinds == ["singleSymbol"], kinds)
    d.only_button.setChecked(False)
    d.group_box.setCurrentIndex(d.group_box.findText("Sites"))
    d.refresh_fields()
    d.history_box.setCurrentIndex(1)
    d.history_box.activated.emit(1)
    ok("earlier search from the list", bool(d.text_box.toPlainText()))


def wedge_window(T, s, r):
    from interference_toolkit.tools.cells_interfered_wedge import layers as WL
    P = QgsProject.instance()
    cw = T.tool("cells_interfered_wedge")
    cw.show()
    w = cw.window
    for c in (w.c_weekly, w.c_master, w.c_out):
        c.set_path("")
    w.btn_run.click()
    ok("run without files", "Choose both" in w.status.text(), w.status.text())
    w.btn_replay.click()
    ok("replay without a run", "Nothing to replay" in w.status.text())
    menu = {a.text(): a for a in next(b for b in w.findChildren(QToolButton) if b.menu()).menu().actions() if a.text()}
    A.path = ""
    for text, a in menu.items():
        a.trigger()
    ok("the More menu before a run", True, w.status.text())
    for chip, path in ((w.c_weekly, OUT + "/weekly.csv"), (w.c_master, OUT + "/master.csv"), (w.c_out, OUT)):
        A.path = path
        chip.click()
    ok("files chosen by hand", w.c_weekly.path.endswith("weekly.csv") and w.c_out.path == OUT)
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.btn_run.click()
    pump(1)
    ok("run", w.status.text().startswith("Done"), w.status.text())
    w.drawer.click()
    pump(.8)
    # every table: search, sort, copy, export
    for i, (name, view) in enumerate((("wedges", w.wedge_table), ("unmatched", w.unm_table), ("table", w.attr_table))):
        w.tabs.setCurrentIndex(i)
        n = view.proxy.rowCount()
        for col in range(view.src.columnCount()):
            view.horizontalHeader().sectionClicked.emit(col)
        view.horizontalHeader().sectionClicked.emit(0)
        view.horizontalHeader().sectionClicked.emit(0)
        A.path = OUT + "/w_%s.xlsx" % name
        menu["Export open table..."].trigger()
        ok("%s to Excel" % name, rows_of(A.path) == n > 0, (rows_of(A.path), n, w.status.text()))
        A.path = (OUT + "/w_%s_2" % name, "CSV file (*.csv)")
        menu["Export open table..."].trigger()
        ok("%s to CSV" % name, lines(OUT + "/w_%s_2.csv" % name) == n + 1)
        menu["Copy open table"].trigger()
        ok("%s copied" % name, len(QApplication.clipboard().text().split("\n")) == n + 1)
    w.tabs.setCurrentIndex(3)
    menu["Export open table..."].trigger()
    menu["Copy open table"].trigger()
    ok("the summary is no table", "first" in w.status.text() or "Open the" in w.status.text(), w.status.text())
    w.unm_table.search_box.setText("NOPE")
    w.unm_table.search_box.setText("nothing like this")
    w.unm_table.search_box.setText("")
    w.f_search.setText("CELL0")
    w.f_search.setText("")
    w.tabs.setCurrentIndex(0)
    w.on_wedge_click(w.wedge_table, 0)
    w.on_map_pick(0)
    w.on_map_pick(10 ** 6)
    menu["Open output folder"].trigger()
    menu["Zoom to wedges"].trigger()
    menu["Plan sites in the side panel"].trigger()
    pump(.3)
    ok("to the side panel", T.panel.current() == "cells_interfered_wedge")
    # the side panel
    p = cw.page
    p.names()
    names = right_click(p.tree, "Zoom to site")
    ok("wedge zoom from the menu", T.card.isVisible(), names)
    p.search.setText("bcf00")
    ok("wedge filter", 0 < sum(not p.tree.topLevelItem(i).isHidden() for i in range(p.tree.topLevelItemCount())) < p.tree.topLevelItemCount())
    p.search.setText("")
    p.tree.clearSelection()
    p.tree.topLevelItem(0).setSelected(True)
    right_click(p.tree, "Find")
    ok("wedge site found", T.panel.current() == "search_group" and T.tool("search_group").page.matches)
    T.panel.open("cells_interfered_wedge")
    p.tree.topLevelItem(1).setSelected(True)
    before = len(T.tool("site_circles").panel.sched_flat)
    right_click(p.tree, "Plan")
    ok("planned from the wedges", T.panel.current() == "site_circles", T.tool("site_circles").panel.status.text())
    # the wedge layer is deleted by hand in the Layers panel, then the window is used again
    P.removeMapLayer(w.wedge_layer.id())
    pump(.3)
    for text in ("Zoom to wedges", "Copy open table"):
        menu[text].trigger()
    w.on_wedge_click(w.wedge_table, 0)
    w.on_map_pick(0)
    ok("the window works without its layer", True, w.status.text())
    T.panel.open("cells_interfered_wedge")
    pump(.3)
    # cancel in the middle, then replay and run again
    w.pace.setCurrentIndex(w.pace.findData("Normal"))
    QTimer.singleShot(400, w.btn_run.click)
    w.btn_run.click()
    ok("cancelled", w.status.text() == "Cancelled." and not w.busy, w.status.text())
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.btn_run.click()
    pump(.5)
    ok("run after a cancel", w.status.text().startswith("Done"), w.status.text())
    w.btn_replay.click()
    ok("replay", "Replay finished" in w.status.text() and w.btn_run.isEnabled(), (w.status.text(), w.btn_run.isEnabled()))
    menu["Remove wedge layers from project"].trigger()
    ok("wedge layers removed", "Removed" in w.status.text() and not [l for l in P.mapLayers().values() if l.customProperty(WL.TAG) == "1"], w.status.text())
    menu["Remove wedge layers from project"].trigger()
    menu["Zoom to wedges"].trigger()
    w.min_days.setValue(31)
    w.btn_run.click()
    pump(.5)
    ok("a run that finds nothing", w.status.text().startswith("Done: 0"), w.status.text())
    menu["Zoom to wedges"].trigger()
    T.panel.open("cells_interfered_wedge")
    w.min_days.setValue(4)
    w.btn_run.click()
    pump(1)
    end = time.time() + 30
    while w.busy and time.time() < end:       # a slow computer is still at it, and a run keeps the diagram awake
        pump(.2)
    pump(.5)
    w.close()
    # the diagram holds still when nobody uses it, and goes on with the mouse
    from interference_toolkit.tools.cells_interfered_wedge import stage as S
    w.show()
    pump(1)                                   # opening it counts as using it
    w.stage.used -= 60
    pump(3)
    still = w.stage._interval
    w.stage.wake()
    ok("the diagram rests without the mouse", (still, w.stage._interval) == (S.RESTING, 50), (still, w.stage._interval))


def weeks_page(T, s, r):
    T.panel.open("week_memory")
    pump(.5)
    p = T.tool("week_memory").page
    P = QgsProject.instance()
    ok("a saved week", len(p.weeks) == 1, len(p.weeks))
    p.names()
    names = right_click(p.tree, "Zoom to site")
    p.tree.clearSelection()
    p.tree.topLevelItem(0).setSelected(True)
    right_click(p.tree, "Find")
    ok("site of a week found", T.panel.current() == "search_group", names)
    T.panel.open("week_memory")
    p.tree.topLevelItem(2).setSelected(True)
    p.plan_button.click()
    pump(.5)
    ok("planned from the weeks", T.panel.current() == "site_circles", T.tool("site_circles").panel.status.text())
    T.panel.open("week_memory")
    import datetime
    def dates(*monday):
        return [(datetime.date(*monday) + datetime.timedelta(x)).strftime("%m/%d/%Y") for x in range(7)]
    A.path = []
    p.add_button.click()
    A.path = [weekly_file("w51.csv", dates(2026, 12, 14), lambda i, k: 6 if i in (2, 3, 8) else 0),
              weekly_file("w53.csv", dates(2026, 12, 28), lambda i, k: 5 if i in (3, 9) else 0)]
    p.add_button.click()
    ok("nothing else on the page while weeks are added", not p.add_button.isEnabled() and not p.remove_button.isEnabled())
    T.tool("week_memory").import_files(A.path, OUT + "/master.csv")
    T.tool("week_memory").remove_week()
    ok("asks to wait", "Please wait" in p.note.text(), p.note.text())
    t = time.time()
    while T.tool("week_memory").task is not None and time.time() - t < 30:
        pump(.1)
    pump(.5)
    ok("older weeks added by the button", len(p.weeks) == 3, p.note.text())
    p.add_button.click()
    p.shell.progress.button.click()           # cancel
    t = time.time()
    while T.tool("week_memory").task is not None and time.time() - t < 30:
        pump(.1)
    ok("cancelling keeps the weeks", len(p.weeks) == 3, p.note.text())
    c = T.tool("site_circles").panel
    from interference_toolkit.tools.site_circles import site_circles as M
    c.make_circle("SITE003", QgsPointXY(120.56, 16), QDate(2026, 12, 22), 1500, False)
    q = next(l for l in M.circle_layers() if l.customProperty("circle_site") == "SITE003")
    q.setCustomProperty("visit_status", "Visited")
    T.panel.open("week_memory")
    p.tabs.setCurrentIndex(1)
    pump(.6)
    ok("a case to prove", bool(p.cases), len(p.cases))
    if p.cases:
        p.proof_tree.itemClicked.emit(p.proof_tree.topLevelItem(0), 0)
        A.path = ""
        p.pdf_button.click()
        A.path = OUT + "/report"
        p.pdf_button.click()
        ok("report saved, without typing .pdf", os.path.getsize(OUT + "/report.pdf") > 10000)
        A.path = OUT + "/no_such_folder/report.pdf"
        p.pdf_button.click()
        ok("report in a folder that is gone", "Could not save" in p.case_text.text() and p.pdf_button.isEnabled(), p.case_text.text())
    p.tabs.setCurrentIndex(0)
    p.play.click()
    pump(1.5)
    p.play.click()


def card_and_board(T, s, r):
    from interference_toolkit.tools.site_circles import site_circles as M
    T.show_site("BCF020")
    pump(.3)
    T.card.zoom_button.click()
    before = len(M.circle_layers())
    if T.card.plan_button.isEnabled():
        T.card.plan_button.click()
        pump(.5)
        ok("planned from the card", len(M.circle_layers()) == before + 1, T.tool("site_circles").panel.status.text())
    T.card.find()
    ok("found from the card", T.panel.current() == "search_group")
    T.show_site("NOT A SITE")
    T.card.zoom()
    T.card.find()
    T.show_site("")
    ok("no card for no site", not T.card.isVisible())
    b = T.tool("week_plan").board
    T.tool("week_plan").open()
    pump(1)
    b.clear()
    pump(.3)
    first = b.columns[0]
    ok("cards to plan", first.count() > 1, first.count())
    names = right_click(first, "Zoom to it") if first.item(0).setSelected(True) is None else ()
    day = next(x for x in b.columns[1:] if x.day)
    first.item(0).setSelected(True)
    key = first.item(0).data(USER)
    title = b.day_title(day.day)
    right_click(first, title)
    ok("moved to a day by the menu", b.drafts.get(key) == day.day, (names, title))
    day.item(0).setSelected(True)
    ids = [day.item(i).data(USER) for i in range(day.count())]
    row = ids.index(key)
    day.clearSelection()
    day.item(row).setSelected(True)
    right_click(day, "Back to the list", row)
    ok("back to the list by the menu", key not in b.drafts)
    b.zoom("not there")
    for i in range(first.count()):
        first.itemClicked.emit(first.item(i))
    b.fill_button.click()
    pump(.5)
    b.save_button.click()
    pump(1)
    ok("the week is saved", not b.drafts, b.status.text())
    for x in b.columns[1:]:
        if x.count():
            x.item(0).setSelected(True)
            right_click(x, "Zoom to it")
            b.show_day(x.day)
            pump(.5)
            b.show_day("")
            break
    b.hide()


def locate_page(T):
    T.panel.open("source_finder")
    p = T.tool("source_finder").page
    p.tree.clearSelection()
    p.tree.setCurrentItem(None)
    for call in (p.zoom, p.plan, p.find):
        call()
    network()
    cw = T.tool("cells_interfered_wedge")
    cw.show()
    w = cw.window
    w.c_weekly.set_path(OUT + "/weekly2.csv")
    w.c_master.set_path(OUT + "/master2.csv")
    w.btn_run.click()
    t = time.time()
    f = T.tool("source_finder")
    while f.task is not None and time.time() - t < 90:
        pump(.1)
    pump(.5)
    w.close()
    T.panel.open("source_finder")
    ok("sources listed", p.tree.topLevelItemCount() > 0, p.status.text())
    if p.tree.topLevelItemCount():
        names = right_click(p.tree, "Zoom to source")
        right_click(p.tree, "Plan this source")
        ok("source planned", T.panel.current() == "site_circles", names)
        T.panel.open("source_finder")
        right_click(p.tree, "Find its sites")
        ok("sites of the source", T.panel.current() == "search_group")
        T.panel.open("source_finder")
        p.weak.click()
        p.weak.click()
    p.open_wedges()
    ok("diagram from Locate", w.isVisible())
    w.close()


def full_guide(T):
    """Every page of the full guide in the plugin, every fold and every link."""
    from interference_toolkit.ui import guide as G, help as H
    from qgis.PyQt.QtGui import QTextDocument
    h = T.help
    h.open("source_finder")
    pump(.3)
    h.full.click()
    pump(.4)
    w = h.window_guide
    ok("the full guide opens where the help is", w.isVisible() and w.page == "tools" and w.tree.currentItem().text(0).startswith("Source Finder")
       and w.text.verticalScrollBar().value() > 0 and not w.back.isEnabled())
    ok("each help topic has a place in it", set(H.GUIDE) == {x[0] for x in H.TOPICS} and all(x in w.guide.above for x in H.GUIDE.values()))
    before = len(Answers.opened)
    count = 0
    for page, title, _ in w.guide.pages:
        w.go(page)
        w.open_folds |= {(page, x[1]) for x in w.guide.parts if x[0] == page and x[1].startswith("fold")}
        w.fill()
        text, source = w.text.toPlainText(), w.text.toHtml()
        pictures = set(re.findall(r'src="(guide:[^"]+)"', source))
        ok("guide " + page, title in text and "sign:closed" not in source and not re.search(r"\*\*|\]\(|<!--|&\w+;", text), text[:80])
        ok("pictures of " + page, pictures and all(w.text.document().resource(QTextDocument.ResourceType.ImageResource, QUrl(p)) is not None for p in pictures), pictures)
        for to in sorted(set(re.findall(r'href="(page:[^"]+)"', source))):
            w.go(page)
            w.link(QUrl(to))
            count += 1
            target, _, name = to[5:].partition("#")
            ok("link " + to, w.page == target and (target, name) in w.guide.above)
        shot(w, "guide_" + page)
    ok("the pages link to each other", count > 8, count)
    w.link(QUrl("https://www.openstreetmap.org/copyright"))
    ok("a web page opens outside", len(Answers.opened) == before + 1)
    w.open_folds.clear()
    w.go("files")
    w.link(QUrl("fold:fold1"))
    ok("a fold opens", "CellName_NORFS" in w.text.toPlainText())
    w.link(QUrl("fold:fold1"))
    ok("and closes", "CellName_NORFS" not in w.text.toPlainText())
    from qgis.PyQt.QtTest import QTest
    for text, name in ((w.text, "guide"), (h.text, "help")):
        if name == "help":
            h.open("trouble")
        text.verticalScrollBar().setValue(0)
        text.scrollToAnchor("fold1" if name == "guide" else "q0")
        pump(.3)
        before = len(text.toPlainText())
        spot = next(QPoint(text.viewport().width() // 2, y) for y in range(4, text.viewport().height(), 3)
                    if text.fold_at(QPoint(text.viewport().width() // 2, y)) and not text.anchorAt(QPoint(text.viewport().width() // 2, y)))
        QTest.mouseClick(text.viewport(), Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, spot)
        pump(.1)
        ok("a click beside the words opens a row of the " + name, len(text.toPlainText()) > before + 20)
        shot(text, "row_" + name)
    from qgis.utils import pluginMetadata
    ok("one author everywhere", pluginMetadata("interference_toolkit", "author") == H.AUTHOR == "ethan and Claude")
    w.search.setText("password")
    ok("the guide finds a word in a closed fold", "protected" in w.text.toPlainText(), w.text.toPlainText()[:200])
    link = re.search(r'href="(page:[^"]+)"', w.text.toHtml())[1]
    w.link(QUrl(link))
    ok("and opens it", w.page == "troubleshooting" and "save a copy without" in w.text.toPlainText() and not w.search.text())
    w.back.click()
    ok("back to what was found", w.search.text() == "password" and "Found" in w.text.toPlainText())
    w.search.setText("zzzz")
    ok("nothing found in the guide", "Nothing found" in w.text.toPlainText())
    w.search.clear()
    item = w.tree.topLevelItem(5)
    w.tree.itemClicked.emit(item, 0)
    ok("a page from the list", w.page == "words")
    w.resize(620, 480)
    pump(.4)
    ok("pictures fit a small window", w.wide < 600 and w.text.horizontalScrollBar().maximum() == 0, (w.wide, w.text.horizontalScrollBar().maximum()))
    shot(w, "guide_small")
    h.search.setText("health index")
    pump(.1)
    ok("the help also finds the guide", "In the full guide" in h.text.toPlainText())
    link = re.search(r'href="(guide:[^"]+)"', h.text.toHtml())[1]
    w.close()
    h.text.anchorClicked.emit(QUrl(link))
    pump(.2)
    ok("and leads there", w.isVisible() and h.window_guide is w)
    h.search.clear()


def moving_pictures(T):
    """The pictures of the guide and the help move while they can be seen, and only then."""
    from qgis.PyQt.QtGui import QMovie, QTextDocument
    from interference_toolkit.ui import motion
    h, run = T.help, QMovie.MovieState.Running
    motion.set_enabled(True)
    T.panel.open("help")
    h.open_guide("weekly-routine")
    w = h.window_guide
    w.resize(1100, 800)
    w.show()
    pump(.6)

    def now(text, name):
        image = text.document().resource(QTextDocument.ResourceType.ImageResource, QUrl(name))
        return image.copy()

    def running(text):
        return {n for n, m in text.movies.items() if m.state() == run}

    def moves(text, name, seconds=4):
        first, end = now(text, name), time.time() + seconds
        while time.time() < end:
            pump(.1)
            if now(text, name) != first:
                return True
        return False

    def seen():
        return {n for n in w.text.movies if w.text.area(n).intersects(w.text.viewport().rect())}
    ok("the guide has moving pictures", len(w.text.movies) > 5 and "guide:week" in running(w.text), sorted(w.text.movies))
    ok("a picture of the guide moves", moves(w.text, "guide:week"))
    height = w.text.verticalScrollBar().maximum()
    used, begin = time.process_time(), time.time()
    pump(8)
    L("the processor while a picture of the guide moves, %:", round(100 * (time.process_time() - used) / (time.time() - begin), 1))
    ok("the text stays where it is", w.text.verticalScrollBar().maximum() == height and w.text.verticalScrollBar().value() == 0)
    w.text.verticalScrollBar().setValue(height)
    pump(3)
    ok("only what can be seen moves", seen() and "guide:week" not in seen() and running(w.text) <= seen(), (running(w.text), seen()))
    w.text.verticalScrollBar().setValue(0)
    pump(.3)
    ok("it moves again after scrolling back", "guide:week" in running(w.text))
    w.text.REST = 1
    for _ in range(200):                      # until the longest picture has come around
        if not running(w.text):
            break
        pump(.1)
    ok("rests without the mouse, complete", not running(w.text) and w.text.movies["guide:week"].currentFrameNumber() == 0)
    del w.text.REST
    w.text.used -= 100
    from qgis.PyQt.QtTest import QTest
    QTest.keyClick(w.text, Qt.Key.Key_Home)
    pump(.5)
    ok("and goes on when someone is there", "guide:week" in running(w.text), running(w.text))
    w.hide()
    pump(3)
    ok("nothing moves in a closed window", not running(w.text), running(w.text))
    w.show()
    pump(.5)
    ok("and again when it opens", "guide:week" in running(w.text))
    motion.set_enabled(False)
    pump(3)
    still = not running(w.text) and now(w.text, "guide:week") == w.text.first["guide:week"]
    w.text.viewport().update()
    pump(.3)
    ok("still and complete without animations", still and not running(w.text))
    motion.set_enabled(True)
    w.text.viewport().update()
    pump(.3)
    ok("and they move again with them", "guide:week" in running(w.text))
    w.close()
    win = iface.mainWindow()                  # high enough for the picture to be in view
    was = win.size()
    win.resize(was.width(), 950)
    pump(.5)
    bar = h.text.verticalScrollBar()          # as wide as on Windows, and wider than any
    for wide in (17, 40):
        bar.setStyleSheet("QScrollBar:vertical { width: %dpx; }" % wide)
        h.open("source_finder")
        pump(.6)
        ok("the page does not scroll sideways, scroll bar %d" % wide, h.text.horizontalScrollBar().maximum() == 0, (h.text.horizontalScrollBar().maximum(), h.wide, h.text.width(), bar.sizeHint().width()))
    bar.setStyleSheet("")
    for key in ("cells_interfered_wedge", "source_finder", "site_circles", "week_plan", "week_memory", "search_group"):
        h.open(key)
        pump(.5)
        area, view = h.text.area("help:" + key), h.text.viewport().rect()
        if not area.intersects(view):             # a low screen
            h.text.verticalScrollBar().setValue(area.top())
            pump(.3)
        L("the help", key, area, view, h.text.horizontalScrollBar().maximum(), h.text.verticalScrollBar().maximum())
        ok("the picture of the help moves: " + key, moves(h.text, "help:" + key) and h.text.horizontalScrollBar().maximum() == 0, (
            area, view, h.text.horizontalScrollBar().maximum(), h.text.isVisible(), T.panel.isVisible(), T.panel.visibleRegion().boundingRect(), h.text.resting(), motion.enabled() if hasattr(motion, "enabled") else "",
            [(m.state(), m.currentFrameNumber(), m.frameCount()) for m in h.text.movies.values()], iface.mainWindow().geometry(), iface.mainWindow().windowState()))
        shot(T.panel, "help_moving_" + key)
    win.resize(was)
    pump(.5)
    for page, _, _ in w.guide.pages * 3:
        w.go(page)
    ok("no movies are left behind", len(w.text.movies) < 20)


def help_page(T):
    """Every topic, and every link in it: it must lead to a button that can be seen."""
    from qgis.PyQt.QtWidgets import QTextBrowser
    from interference_toolkit.ui import help as H
    h, panel = T.help, T.panel
    links = {x for topic in H.TOPICS for q in topic[2] for line in q[2] for x in re.findall(r"\]\((\w+:\w+)\)", line)}
    shows = {x[5:] for x in links if x.startswith("show:")}
    ok("each link has a place, each place a link", shows == set(H.TARGETS) and links - {"show:" + x for x in shows} == {"copy:details"},
       shows ^ set(H.TARGETS))
    ok("no marks left in the text", not re.search(r"\*\*|\]\(", "".join(H.question_html(q) for topic in H.TOPICS for q in topic[2])))
    sharp = panel.help[2]
    T.show_site("BCF004")
    h.open("start")
    pump(.4)
    ok("no site card above the help", not T.card.isVisible() and h.isVisible())
    h.go_back()
    pump(.4)
    ok("the site card is back", T.card.isVisible())
    T.card.close_card()
    for key, (page, button) in panel.pages.items():
        panel.open(key)
        pump(.35)
        sharp.click()
        pump(.35)
        ok("help for " + key, panel.current() == "help" and h.topic.currentData() == key and h.back.text() == "Back to " + button.text(),
           (h.topic.currentData(), h.back.text()))
        ok("QGIS does not start in the help", __import__("qgis.core").core.QgsSettings().value("InterferenceToolkit/page") == key)
        (h.back if key == "week_memory" else sharp).click()
        pump(.35)
        ok("back to " + key, panel.current() == key)
    wedges = T.tool("cells_interfered_wedge")
    for name in sorted(shows):
        place = H.TARGETS[name][0]
        panel.open("site_circles")
        if name == "terms":
            H.motion.set_enabled(False)       # also without animations
        h.open("start")
        h.text.anchorClicked.emit(QUrl("show:" + name))
        pump(.9)
        H.motion.set_enabled(True)
        seen = h.ring is not None and h.ring.isVisible() and h.ring.width() > 12 and h.ring.height() > 12
        L("ring", name, seen and (h.ring.width(), h.ring.height()))
        ok("ring around " + name, seen and all(w.isVisible() for w in h.ring.widgets)
           and not (place in panel.pages and h.ring.widgets == [panel.pages[place][1]]))
        if name in ("add", "visit"):
            shot(panel, "help_ring_" + name)
        if place in ("window", "board"):
            shot(wedges.window if place == "window" else T.tool("week_plan").board, "help_ring_" + name)
    panel.go("site_circles")
    h.open("week_memory")
    pump(.5)
    bars = [h.text.verticalScrollBar(), panel.scroll.verticalScrollBar()]     # which one scrolls depends on the height
    for bar in bars:
        bar.setValue(60)
    at = [bar.value() for bar in bars]
    h.text.anchorClicked.emit(QUrl("show:schedule"))
    pump(.5)
    sharp.click()
    pump(.4)
    ok("the help goes on where it was", h.topic.currentData() == "week_memory" and [bar.value() for bar in bars] == at and any(at), at)
    panel.go("site_circles")
    pump(.3)
    sharp.click()
    pump(.4)
    ok("and only once", h.topic.currentData() == "site_circles", h.topic.currentData())
    wedges.show()
    wedges.window.btn_help.click()
    pump(.4)
    ok("help from the diagram", panel.current() == "help" and h.topic.currentData() == "cells_interfered_wedge")
    wedges.window.close()
    T.tool("week_plan").open()
    T.tool("week_plan").board.help_button.click()
    pump(.4)
    ok("help from the plan board", h.topic.currentData() == "week_plan")
    T.tool("week_plan").board.hide()
    for i in range(h.topic.count()):
        h.topic.setCurrentIndex(i)
        pump(.1)
        ok("text of " + h.topic.currentText(), len(h.text.toPlainText()) > 150)
        shot(panel, "help_" + h.topic.currentData())
    for words, title in (("radius", "Add a circle"), ("empty list", "My list is empty"), ("EXCEL", "A file can not be saved"), ("pdf", "Prove that")):
        h.search.setText(words)
        ok("found: " + words, title in h.text.toPlainText(), h.text.toPlainText()[:200])
    shot(panel, "help_search")
    h.search.setText("<b>xyzzy")
    ok("nothing found says so", "Nothing about <b>xyzzy" in h.text.toPlainText(), h.text.toPlainText())
    h.topic.setCurrentIndex(1)
    ok("a topic ends the search", h.search.text() == "")
    from qgis.core import QgsMessageLog
    try:
        T.panel.go("no page of SECRET SITE")
    except KeyError:
        QgsMessageLog.logMessage(traceback.format_exc(), "Python error")
    QgsMessageLog.logMessage("an error of another plugin", "Python error")
    pump(.2)
    h.text.anchorClicked.emit(QUrl("copy:details"))
    copied = QApplication.clipboard().text()
    ok("details without site data", re.match(r"Interference Toolkit [\d.]+\nQGIS \d", copied) and OUT not in copied and "SECRET" not in copied and re.search(r": KeyError in (turns.py:\d+ inner > )?ui/panel.py:\d+ go$", copied), copied)
    next(a for a in T.menu.actions() if a.text().startswith("Help")).trigger()
    pump(.3)
    ok("help from the menu", panel.current() == "help" and h.topic.currentData() == "start")
    ok("the help is not wider than the pages", h.minimumSizeHint().width() <= max(p.minimumSizeHint().width() for p, _ in panel.pages.values())
       and panel.hints.minimumSize().width() <= panel.nav.minimumSize().width(), h.minimumSizeHint().width())
    ok("a picture for each page", all(h.picture(k) for k in list(panel.pages) + ["week_plan"]))
    panel.go("site_circles")


def narrow(T):
    """Every button of every page can be reached, however narrow the panel and however large the letters."""
    from qgis.PyQt.QtWidgets import QAbstractButton, QTabWidget, QToolButton
    panel, main, bad, lonely = T.panel, iface.mainWindow(), [], []
    was, font = panel.width(), QApplication.font()
    for larger in (0, 4):
        big = QFont(font)
        big.setPointSizeF(font.pointSizeF() + larger)
        QApplication.setFont(big)
        for key in list(panel.pages):
            panel.open(key)
            tabs = [t for t in panel.pages[key][0].findChildren(QTabWidget) if t.isVisible()]
            for n in range(tabs[0].count() if tabs else 1):
                if tabs:
                    tabs[0].setCurrentIndex(n)
                for width in (200, 330, 620):
                    main.resizeDocks([panel], [width], Qt.Orientation.Horizontal)
                    pump(.15)
                    view = panel.scroll.viewport()
                    for b in panel.pages[key][0].findChildren(QAbstractButton):
                        if b.isVisible() and (b.text() or b.objectName() == "qt_toolbar_ext_button"):
                            box = QRect(b.mapTo(view, QPoint(0, 0)), b.size())
                            if box.left() < -1 or box.right() > view.width() + 1 or b.width() < b.minimumSizeHint().width() - 1 or b.objectName() == "qt_toolbar_ext_button":
                                bad.append((key, n, larger, panel.width(), b.text() or b.objectName(), box.left(), box.right(), view.width()))
                    row = T.tool("site_circles").panel.buttons
                    if row.isVisible() and not larger and len({b.y() for b in row.all}) > 1:
                        lonely.append((width, panel.width(), row.width()))
                    panel.pages[key][0].grab().save(OUT + "/narrow_%s_%d_%d_%d.png" % (key, n, larger, width))
    QApplication.setFont(font)
    main.resizeDocks([panel], [was], Qt.Orientation.Horizontal)
    ok("every button fits in a narrow panel", not bad, bad[:12])
    ok("the buttons of the schedule are one line", not lonely, lonely)
    c = T.tool("site_circles").panel
    ok("the sources inside are in the menu Visit", c.act_list in c.visit_btn.menu().actions())
    from interference_toolkit.ui.widgets import Buttons
    row = Buttons(*[QToolButton() for _ in range(5)])
    for b, name in zip(row.all, ("", "Visit", "Edit", "Route", "Sources")):
        b.setText(name)
    row.show()
    for width in (70, 150, 260, 500):
        row.resize(width, row.height())
        pump(.05)
        row.place()
        spots = [b.geometry() for b in row.all]
        bad += [(width, g) for n, g in enumerate(spots) if not row.rect().contains(g) or any(g.intersects(o) for o in spots[:n])]
    ok("a row of buttons wraps and hides none", not bad and row.height() < 60, (bad, row.size()))
    row.deleteLater()


def toolkit(T):
    for a in T.menu.actions():
        if a.text().startswith("About"):
            a.trigger()
    pump(.3)
    said = T.help.text.toPlainText()
    ok("About", T.panel.current() == "help" and "Interference Toolkit" in said and "What is new" in said and "OpenStreetMap" in said, said[:300])
    h, NS = T.help, T.next_step
    ok("the settings are on the About page", h.settings.isVisible() and list(h.switches) == ["Animations", "Next-step hints", "Pre-releases"]
       and not [a.text() for a in T.menu.actions() if a.isCheckable()], [a.text() for a in T.menu.actions() if a.isCheckable()])
    T.panel.grab().save(OUT + "/about.png")
    h.switches["Next-step hints"].setChecked(False)
    off = NS.wanted(), NS.isVisible()
    h.switches["Next-step hints"].setChecked(True)
    ok("the hints go off and on", off == (False, False) and NS.wanted() and NS.isVisible(), off)
    h.search.setText("radius")
    hidden = not h.settings.isVisible()
    h.search.clear()
    h.topic.setCurrentIndex(0)
    ok("only on the About page", hidden and not h.settings.isVisible())
    h.show_target("settings")
    ok("a link goes to the settings", h.settings.isVisible())
    main = iface.mainWindow()
    # a dock that opens on the right joins the tabs of the panel
    other = QDockWidget("Another plugin", main)
    other.setObjectName("AnotherPlugin")
    T.docks.watch()
    main.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, other)
    T.docks.watch()
    pump(.3)
    other.hide()
    pump(.3)
    other.show()
    pump(.8)
    L("docks", T.panel.isVisible(), T.panel.isFloating(), other.isVisible(), other in T.docks.watched, T.docks.on_right(other))
    ok("a new dock shares the tabs", other in main.tabifiedDockWidgets(T.panel) or T.panel in main.tabifiedDockWidgets(other),
       [d.windowTitle() for d in main.tabifiedDockWidgets(T.panel)])
    main.removeDockWidget(other)
    other.deleteLater()
    flush()
    for a in T.toolbar.actions():
        a.trigger()
        pump(.2)
        a.trigger()
        pump(.2)
    for w in QApplication.topLevelWidgets():
        if w.objectName() == "win" and w.isVisible():
            w.close()


def while_moving():
    """An update of the plugin while numbers count up, drawers open and a page slides in. A call into what is gone closes QGIS."""
    circles = [l for l in QgsProject.instance().mapLayers().values() if l.customProperty("circle_site")]
    ok("there are circles to look at", bool(circles), len(circles))
    for wait in (0, .02, .1, .3, .45):
        T = qgis.utils.plugins["interference_toolkit"]
        T.tool("cells_interfered_wedge").show()
        w = T.tool("cells_interfered_wedge").window
        pump(.1)
        for page, _ in T.panel.pages.values():
            if hasattr(page, "shell"):
                page.shell.header.set_count(5000)
        w.toggle_drawer() if hasattr(w, "toggle_drawer") else w.drawer.click()
        T.tool("site_circles").panel.refresh_schedule()
        T.panel.go("week_memory")
        pump(wait) if wait else None
        del w, page, _
        qgis.utils.unloadPlugin("interference_toolkit")
        gc.collect()                          # Python may clean up before Qt deletes the widgets
        for l in circles:                     # and nothing may be left behind in the layers
            l.dataChanged.emit()
        end = time.time() + .8
        while time.time() < end:
            QApplication.processEvents()
        flush()
        qgis.utils.loadPlugin("interference_toolkit")
        qgis.utils.startPlugin("interference_toolkit")
        del T
        pump(.3)
    ok("an update while things move", "interference_toolkit" in qgis.utils.plugins)


def main():
    T, s, r = start()
    from interference_toolkit.layer_cache import heavy
    for part in (sites_page, search_page, wedge_window, weeks_page, card_and_board, locate_page, help_page, full_guide, moving_pictures, toolkit, narrow):
        try:
            part(T, s, r) if part in (sites_page, search_page, wedge_window, weeks_page, card_and_board) else part(T)
            t = time.time()
            while heavy() and time.time() - t < 20:
                pump(.2)
            ok("no work left behind by " + part.__name__, not heavy() and gc.isenabled(), [x.description() for x in QgsApplication.taskManager().activeTasks()])
        except Exception:
            ok(part.__name__, False, traceback.format_exc())
    while_moving()
    # an update of the plugin, or closing QGIS, in the middle of a run and of a replay
    for name in ("btn_run", "btn_replay"):
        T = qgis.utils.plugins["interference_toolkit"]
        T.tool("cells_interfered_wedge").show()
        w = T.tool("cells_interfered_wedge").window
        for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
            chip.set_path(OUT + path)
        if name == "btn_replay":
            w.pace.setCurrentIndex(w.pace.findData("Instant"))
            w.btn_run.click()
        w.pace.setCurrentIndex(w.pace.findData("Normal"))
        there = []

        def update():
            there.append(w.busy)
            qgis.utils.unloadPlugin("interference_toolkit")
            flush()
        QTimer.singleShot(400, update)
        getattr(w, name).click()
        pump(.5)
        ok("updated in the middle of " + name, there == [True] and not heavy(), (there, heavy()))
        qgis.utils.loadPlugin("interference_toolkit")
        qgis.utils.startPlugin("interference_toolkit")
        pump(.5)
    # the same while the result of the search goes on the map
    T = qgis.utils.plugins["interference_toolkit"]
    finder, hit = T.tool("source_finder"), []
    from interference_toolkit.tools.source_finder import layers as SL
    add = SL.add_to_map

    def add_and_update(*a):
        add(*a)
        hit.append(1)
        qgis.utils.unloadPlugin("interference_toolkit")
        flush()
    SL.add_to_map = add_and_update
    T.tool("cells_interfered_wedge").show()
    w = T.tool("cells_interfered_wedge").window
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)
    w.btn_run.click()
    end = time.time() + 60
    while not hit and time.time() < end:
        pump(.2)
    pump(.5)
    ok("updated while the sources come on the map", hit == [1] and finder.gone and not heavy(), (hit, heavy()))
    qgis.utils.loadPlugin("interference_toolkit")
    qgis.utils.startPlugin("interference_toolkit")
    pump(.5)
    # the search is over and QGIS deleted its task, but the result is not on the map yet
    from qgis.PyQt import sip
    said, over = [], QgsTask.fromFunction("over", lambda task: None)
    QgsApplication.messageLog().messageReceived.connect(lambda text, tag, *a: tag == "Interference Toolkit" and said.append(text))
    sip.delete(over)
    qgis.utils.plugins["interference_toolkit"].tool("source_finder").task = over
    qgis.utils.unloadPlugin("interference_toolkit")
    ok("updated between the end of the search and its result", not any("Traceback" in x for x in said), said)
    pump(1)
    flush()
    ok("unload", not iface.mainWindow().findChildren(QDockWidget, "InterferenceToolkitPanel"))


exec(compile(source[source.index("def go():"):], "end", "exec"))
