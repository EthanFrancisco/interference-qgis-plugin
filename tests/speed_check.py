"""Runs inside QGIS (see speed.sh): uses the plugin on a made-up network of real size and times every action.

For each action it writes two numbers: how long the click took, and the longest moment QGIS did not respond.
T_CELLS and T_MASTER set the rows of the weekly file and of the masterlist. Use another T_DATA with them. T_PKG is the folder that holds the plugin to test.
T_PART=run stops after the source search, T_PART=map leaves the search out, T_PART=weeks tests only the Weeks page
and the plan board, with 12 saved weeks, T_PART=excel only the weekly run with Excel files. T_SITES=cells takes the masterlist CSV
itself as the Sites layer, with a row for each cell, and T_SITES=csv takes CSV files for sites and sources."""
import csv
import json
import math
import os
import random
import re
import shutil
import sys
import threading
import time
import traceback
import zipfile
from html import escape

from qgis.core import (QgsCoordinateReferenceSystem, QgsFeature, QgsGeometry, QgsPointXY, QgsProject,
                       QgsVectorFileWriter, QgsVectorLayer)
from qgis.PyQt.QtCore import QCoreApplication, QDate, QObject, Qt, QTimer
from qgis.PyQt.QtWidgets import QApplication, QDockWidget, QMessageBox
from qgis.utils import iface

OUT, DATA = os.environ["T_OUT"], os.environ["T_DATA"]
CELLS = int(os.environ.get("T_CELLS", 225000))        # rows of the weekly file
MASTER = int(os.environ.get("T_MASTER", 390000))      # rows of the masterlist, which has many cells the weekly file has not
PER_SITE = 9
SITES = -(-MASTER // PER_SITE)
SOURCES, CIRCLES = 6000, 60
DAYS = ["12/%d/2026" % d for d in range(21, 28)]
log = open(OUT + "/speed.txt", "w")
SLOW = 0.1                                            # seconds that a turn may take during the search


class Watch:
    """Where the main thread was when a turn took long. faulthandler.dump_traceback_later() does that too, but in Python 3.12 it reads
    the other threads while they run, and that closed QGIS twice on Windows."""
    began, seen, main = None, [], threading.get_ident()

    @classmethod
    def look(cls):
        last = None
        while True:
            time.sleep(SLOW / 4)
            began = cls.began
            if began is not None and began != last and time.perf_counter() - began > SLOW:
                last = began
                frame = sys._current_frames().get(cls.main)
                if cls.began == began:
                    cls.seen.append([x.name + ", line %d in %s" % (x.lineno, os.path.basename(x.filename)) for x in reversed(traceback.extract_stack(frame))])


threading.Thread(target=Watch.look, daemon=True).start()
results = []


def say(*a):
    print(*a, file=log, flush=True)


class Pulse(QObject):
    """A timer that should fire all the time. The longest wait between two turns is a freeze."""

    def __init__(self):
        super().__init__()
        self.last, self.worst = time.perf_counter(), 0.0
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.turn)
        self.timer.start(5)

    def turn(self):
        now = time.perf_counter()
        self.worst = max(self.worst, now - self.last)
        self.last = now

    def reset(self):
        self.last, self.worst = time.perf_counter(), 0.0


def pump(seconds):
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(0.002)


def settle():
    """Wait until the map is drawn and every timer has had its turn."""
    pump(0.4)
    end = time.time() + 20
    while iface.mapCanvas().isDrawing() and time.time() < end:
        pump(0.1)
    pump(0.2)


def make_data():
    """The same network every time: towns with sites, a few outside sources, with the size of a real run."""
    rnd = random.Random(5)
    towns = [(14.5 + rnd.random() * 4, 120.2 + rnd.random() * 1.6, 0.02 + rnd.random() * 0.08) for _ in range(120)]
    places = []
    for i in range(SITES):
        t = towns[int(len(towns) * rnd.random() ** 2)]
        places.append((t[0] + rnd.gauss(0, t[2]), t[1] + rnd.gauss(0, t[2])))
    noisy = [places[rnd.randrange(SITES)] for _ in range(150)]
    grid = {}
    for la, lo in noisy:
        grid.setdefault((round(la, 1), round(lo, 1)), []).append((la, lo))

    def near(la, lo):
        key = (round(la, 1), round(lo, 1))
        spots = [s for a in (-.1, 0, .1) for b in (-.1, 0, .1) for s in grid.get((round(key[0] + a, 1), round(key[1] + b, 1)), ())]
        return min([math.hypot((la - s[0]) * 111, (lo - s[1]) * 107) for s in spots] or [99])

    bands = ("L700", "L1800", "L2100", "L2600")
    extra = ["KPI %d" % n for n in range(1, 11)]
    with open(DATA + "/weekly.csv", "w", newline="") as f, open(DATA + "/master.csv", "w", newline="") as g, \
            open(DATA + "/sites.csv", "w", newline="") as h:
        w, m, s = csv.writer(f), csv.writer(g), csv.writer(h)
        w.writerow(["Weekly report"])
        w.writerow(["BCF Name", "Town", "TERR.PROV.TOWN", "CellName_NORFS", "Days >-105", "Remarks", "Region", "Vendor", "Territory"] + DAYS + ["Avg"] + DAYS)
        m.writerow(["Transceiver Name", "Cell Name", "Valid Cell Name", "U2000 Cell Name w/o 4RFS", "LTE Band", "Azimuth",
                    "Coverage Type", "Latitude", "Longitude", "BCF Name", "Town", "Region", "Vendor", "PLAID", "Site Name"] + extra)
        names = ["PLA ID", "Region", "Province", "BCF Name", "SITE NAME", "Town", "Latitude", "Longitude", "Vendor", "Owner",
                 "Height", "Status", "Site Type"]
        s.writerow(names)
        for i, (la, lo) in enumerate(places):
            bcf, town = "BCF_PROV_TOWN%03d_%05d" % (i % 120, i), "TOWN%03d" % (i % 120)
            s.writerow([i, "R%d" % (i % 4), "P%d" % (i % 30), bcf, "SITE %05d %s" % (i, town), town, la, lo, "V", "O", 30, "On air", "Macro"])
            far = near(la, lo)
            for k in range(PER_SITE):
                band = bands[k // 3 % 4]
                bad = rnd.random() < (0.55 if far < 3 else 0.02) and band != "L700"
                days = rnd.randint(4, 7) if bad else (rnd.randint(1, 3) if rnd.random() < .05 else 0)
                tag = ("L", "R")[k % 2] if i % 11 == 0 else ""
                name = "PROV_%s_%05d_%s-%s%d" % (town, i, band, tag, k + 1)
                level = [round((-101 if x < days else -113) + rnd.gauss(0, 1), 1) for x in range(7)]
                if i * PER_SITE + k >= MASTER:
                    break
                if i * PER_SITE + k < CELLS:
                    w.writerow([bcf, town, "T%d.ABC.%s.P%d.%s" % (1 + i % 5, "MGS" if i % 4 else "HUA", i % 30, town), name, days, "", "R1", "V", "T%d" % (1 + i % 5)] + level + [-108] + [60 if v > -105 else 90 for v in level])
                m.writerow([name, name, name, name, band, (i * 37 + k * 120) % 360, "Outdoor" if i % 9 else "Indoor", la, lo,
                            bcf, town, "R1", "V", "PL%05d" % i, "SITE %05d %s" % (i, town)] + [n * 1.5 for n in range(10)])
    crs = QgsCoordinateReferenceSystem("EPSG:4326")
    ctx = QgsProject.instance().transformContext()

    def save(uri, name, rows):
        lyr = QgsVectorLayer(uri, name, "memory")
        feats = []
        for lo, la, attrs in rows:
            f = QgsFeature(lyr.fields())
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lo, la)))
            f.setAttributes(attrs)
            feats.append(f)
        assert lyr.dataProvider().addFeatures(feats)[0], lyr.dataProvider().errors()
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName, opts.layerName = "GPKG", name
        (getattr(QgsVectorFileWriter, "writeAsVectorFormatV3", None) or QgsVectorFileWriter.writeAsVectorFormatV2)(lyr, DATA + "/%s.gpkg" % name, ctx, opts)

    with open(DATA + "/sites.csv", newline="") as h:
        r = list(csv.reader(h))
    save("Point?crs=EPSG:4326&" + "&".join("field=%s:string(0)" % n for n in r[0]), "sites",
         [(float(x[7]), float(x[6]), x) for x in r[1:]])
    rows = []
    for i in range(SOURCES):
        la, lo = places[rnd.randrange(SITES)]
        la, lo = la + rnd.gauss(0, .008), lo + rnd.gauss(0, .008)
        rows.append((lo, la, ["S%d" % i, "Booster %d" % i, "%d Some Street, Town" % i, "Scan" if i % 2 else "Visit",
                              "Open" if i % 3 else "Closed", "SITE %05d" % rnd.randrange(SITES)]))
    save("Point?crs=EPSG:4326&field=Source Number:string&field=Source Name:string&field=Source Address:string"
         "&field=Activity:string&field=Status:string&field=Near:string", "sources", rows)


pulse = Pulse()


def act(name, job, after=0.5):
    """Do one thing the way a click does it, then let QGIS catch up."""
    pump(0.05)
    pulse.reset()
    t = time.perf_counter()
    out = job()
    took = time.perf_counter() - t
    pump(after)
    results.append((name, took * 1000, pulse.worst * 1000))
    say("%-46s %9.0f ms   frozen %7.0f ms" % (name, took * 1000, pulse.worst * 1000))
    settle()
    return out


def make_history(history):
    """Twelve weekly runs of the whole network, saved the way the plugin saves them."""
    rnd = random.Random(8)
    kept = DATA + "/history.sqlite"
    if not os.path.isfile(kept):
        say("making the weeks...")
        with open(DATA + "/master.csv", newline="") as f:
            r = csv.reader(f)
            next(r)
            cells = [{"cell": x[0], "bcf": x[9], "lat": float(x[7]), "lon": float(x[8]), "days": 0, "level": None}
                     for n, x in enumerate(r) if n < CELLS]
        bad = {n for n in range(len(cells)) if rnd.random() < .07}
        for week in range(41, 53):
            bad = {n for n in bad if rnd.random() < .85} | {n for n in range(len(cells)) if rnd.random() < .012}
            for n, c in enumerate(cells):
                c["days"] = rnd.randint(4, 7) if n in bad else rnd.randint(1, 3) if rnd.random() < .05 else 0
                c["level"] = -100.0 if n in bad else -112.0
            t = time.perf_counter()
            history.save("2026WK%02d" % week, cells)
            took = time.perf_counter() - t
        say("    saving one week takes %.1f s" % took)
        shutil.copy(history.path, kept)
    os.makedirs(os.path.dirname(history.path), exist_ok=True)
    shutil.copy(kept, history.path)


def make_daily(history):
    """The daily levels of the three weeks before the run, for the day pattern."""
    from interference_toolkit.tools.cells_interfered_wedge import core
    cells, info = core.cell_levels(core.read_table(DATA + "/weekly.csv", None, ["Days >-105"]),
                                   core.read_table(DATA + "/master.csv", None, ["Latitude", "Longitude"]))
    rnd = random.Random(9)
    for week in (49, 50, 51):
        order = {}                            # the sites of one town go bad on the same days
        for c in cells:
            days = order.setdefault(c["bcf"][:17], rnd.sample(range(7), 7))
            c["daily"] = bytes(c["daily"][d] for d in days)
        t = time.perf_counter()
        history.save("2026WK%d" % week, cells)
        say("saving a week with its daily levels takes %.1f s" % (time.perf_counter() - t))
    say("the history is %.0f MB" % (os.path.getsize(history.path) / 1e6))


def weeks(T, sites):
    """The Weeks page and the plan board."""
    from qgis.PyQt.QtCore import QDate
    make_history(T.history)
    T.week_saved()
    sc = T.tool("site_circles").panel
    memory, plan = T.tool("week_memory"), T.tool("week_plan")
    page, board = memory.page, plan.board
    act("Open the Weeks page right after a save", lambda: T.panel.go("week_memory"), 2.0)
    say("   ", page.title.text(), len(page.rows), "sites")
    act("Go to another page", lambda: T.panel.go("site_circles"))
    act("Open the Weeks page again", lambda: T.panel.go("week_memory"))
    act("Slide to the week before", lambda: page.slider.setValue(10))
    act("Slide over all weeks", lambda: [(page.slider.setValue(n), pump(.03)) for n in range(12)], 1.0)
    act("Filter the changed sites, one letter", lambda: page.search.setText("1"))
    act("Filter the changed sites, another letter", lambda: page.search.setText("12"))
    page.search.clear()
    act("Show only one state", lambda: page.state.setCurrentIndex(1))
    page.state.setCurrentIndex(0)
    act("Sort by site", lambda: page.tree.sortByColumn(0, Qt.SortOrder.AscendingOrder))
    act("Click a site in Weeks", lambda: page.zoom(page.tree.topLevelItem(5)))
    act("Click another site in Weeks", lambda: page.zoom(page.tree.topLevelItem(9)))
    act("Play all weeks", lambda: page.play.setChecked(True), 14)
    page.play.setChecked(False)
    act("Hide the weeks on the map", lambda: page.on_map.setChecked(False))
    act("Show the weeks on the map", lambda: page.on_map.setChecked(True))

    act("Open the plan board", plan.open, 1.5)
    act("Open the plan board again", lambda: (board.hide(), board.show()), 1.0)
    act("Next week", lambda: board.turn(7))
    act("Fill the week", board.fill_week, 1.0)
    say("   ", board.status.text(), len(board.drafts))
    drafts = list(board.drafts)
    act("Drag a suggestion to another day", lambda: board.move(drafts[:1], board.columns[3].day))
    act("Click a suggestion", lambda: board.zoom(drafts[2]))
    act("Play a day", lambda: board.show_day(board.columns[1].day))
    act("Save the plan", board.save, 1.5)
    say("   ", board.status.text())

    want = {i * 97 for i in range(CIRCLES)}
    board.hide()
    T.panel.go("site_circles")
    for n, f in enumerate([f for n, f in enumerate(sites.getFeatures()) if n in want]):
        sc.date_edit.setDate(QDate(2026, 10, 12).addDays(n))
        sc.do_add(sites, f)
        pump(.01)
    sys.path.insert(0, os.environ["T_PKG"])
    from interference_toolkit.tools.site_circles import site_circles
    for layer in site_circles.circle_layers():
        layer.setCustomProperty("visit_status", "Visited")
    pump(2)
    act("Open the plan board, 60 circles", lambda: board.show(), 1.5)
    act("Turn the board to another week", lambda: board.turn(-7))
    fixed = [i for i, c in board.cards.items() if not c["draft"]]
    if fixed:
        act("Drag a saved circle to another day", lambda: board.move(fixed[:1], board.columns[2].day), 1.0)
    T.panel.go("week_memory")
    path = OUT + "/older.csv"
    shutil.copy(DATA + "/weekly.csv", path)
    act("Add an older week in the background", lambda: memory.import_files([path], DATA + "/master.csv"), 0.1)
    t = time.perf_counter()
    pulse.reset()
    while memory.task is not None and time.perf_counter() - t < 90:
        pump(.05)
    say("    added in %.1f s, longest freeze %.0f ms" % (time.perf_counter() - t, pulse.worst * 1000), page.note.text())
    settle()
    t = time.perf_counter()
    act("Open Proof of fix, 60 visits", lambda: page.tabs.setCurrentIndex(1), 0.1)
    while not page.cases and time.perf_counter() - t < 20:
        pump(.05)
    say("    filled after %.1f s," % (time.perf_counter() - t), len(page.cases), "visits")
    settle()
    act("Click another visit", lambda: page.proof_tree.setCurrentItem(page.proof_tree.topLevelItem(20)))
    act("Mark a visit with the board open", lambda: (T.panel.go("site_circles"), sc.tabs.setCurrentIndex(2),
        sc.tree.setCurrentItem(sc.tree.topLevelItem(0).child(0).child(0)), sc.set_visit("Visited")), 1.0)


def make_workbook(name):
    """The CSV file as Excel saves it: the texts in one list, the rows in a sheet behind another one."""
    head, main = '<?xml version="1.0" encoding="UTF-8"?>\n', 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
    texts, rel = {}, "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
    letters = [chr(65 + n) if n < 26 else "A" + chr(39 + n) for n in range(52)]
    number = re.compile(r"-?\d+(\.\d+)?")
    with zipfile.ZipFile(OUT + "/part.xlsx", "w", zipfile.ZIP_DEFLATED) as z, open(DATA + "/%s.csv" % name, newline="") as f:
        z.writestr("xl/workbook.xml", '%s<workbook %s xmlns:r="%s"><sheets><sheet name="Notes" sheetId="1" r:id="r1"/>'
                   '<sheet name="Data" sheetId="2" r:id="r2"/></sheets></workbook>' % (head, main, rel))
        z.writestr("xl/_rels/workbook.xml.rels", "%s<Relationships>%s</Relationships>" % (head, "".join(
            '<Relationship Id="r%d" Type="%s/%s" Target="%s.xml"/>' % (n, rel, kind, part) for n, (kind, part) in enumerate((
                ("worksheet", "worksheets/sheet1"), ("worksheet", "worksheets/sheet2"), ("sharedStrings", "sharedStrings")), 1))))
        z.writestr("xl/worksheets/sheet1.xml", "%s<worksheet %s><sheetData/></worksheet>" % (head, main))
        with z.open("xl/worksheets/sheet2.xml", "w", force_zip64=True) as sheet:
            sheet.write(("%s<worksheet %s><sheetData>" % (head, main)).encode())
            for y, row in enumerate(csv.reader(f), 1):
                cells = ['<c r="%s%d"><v>%s</v></c>' % (letters[x], y, v) if number.fullmatch(v) else
                         '<c r="%s%d" t="s"><v>%d</v></c>' % (letters[x], y, texts.setdefault(v, len(texts)))
                         for x, v in enumerate(row) if v]
                sheet.write(('<row r="%d">%s</row>' % (y, "".join(cells))).encode())
            sheet.write(b"</sheetData></worksheet>")
        with z.open("xl/sharedStrings.xml", "w", force_zip64=True) as shared:
            shared.write(("%s<sst %s>" % (head, main)).encode())
            for t in texts:
                shared.write(("<si><t>%s</t></si>" % escape(t)).encode())
            shared.write(b"</sst>")
    os.replace(OUT + "/part.xlsx", DATA + "/%s.xlsx" % name)


def excel(W, sf):
    """The weekly run with workbooks: the first time, and again with the rows that the plugin kept."""
    for name in ("weekly", "master"):
        if not os.path.isfile(DATA + "/%s.xlsx" % name):
            make_workbook(name)
        say("    %s.xlsx is %.0f MB" % (name, os.path.getsize(DATA + "/%s.xlsx" % name) / 1e6))
    W.c_weekly.set_path(DATA + "/weekly.xlsx")
    W.c_master.set_path(DATA + "/master.xlsx")
    W.c_out.set_path(OUT)
    W.pace.setCurrentIndex(W.pace.findData("Instant"))
    say("memory before the run with Excel files: %s" % memory())
    for name in ("Weekly run with Excel files", "Weekly run with the same Excel files"):
        act(name, W.build, 1.0)
        say("   ", W.status.text())
        say("memory after the run: %s" % memory())
        t = time.perf_counter()
        while sf.task is not None and time.perf_counter() - t < 300:
            pump(.05)
        say("    the search took %.0f s more and found %d" % (time.perf_counter() - t, len(sf.page.found)))
        pump(4)
        if not W.res:
            say("FAIL the run with Excel files did not finish")
            return
        say("    wedges", len(W.res["wedges"]))
        settle()
        say("memory after the search: %s" % memory())


def memory():
    """What this QGIS takes, and the most it took so far."""
    if os.name != "nt":
        lines = dict(x.split(":") for x in open("/proc/self/status"))
        return "%d MB, highest %d MB" % tuple(int(lines[k].split()[0]) // 1024 for k in ("VmRSS", "VmHWM"))
    import ctypes
    from ctypes import wintypes

    class Counters(ctypes.Structure):
        _fields_ = [("cb", wintypes.DWORD), ("faults", wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
            "peak", "now", "a", "b", "c", "d", "private", "peak_private")]
    c = Counters()
    c.cb = ctypes.sizeof(c)
    ctypes.windll.kernel32.GetCurrentProcess.restype = wintypes.HANDLE
    ctypes.windll.psapi.GetProcessMemoryInfo(wintypes.HANDLE(ctypes.windll.kernel32.GetCurrentProcess()), ctypes.byref(c), c.cb)
    return "%d MB, highest %d MB, in use %d MB" % (c.private // 1024 ** 2, c.peak_private // 1024 ** 2, c.now // 1024 ** 2)


def pans(code):
    """One move of the map on a large and on a 4K screen, with only the circles on it, the way the map of QGIS draws it."""
    from qgis.core import QgsMapRendererCache, QgsMapRendererParallelJob, QgsMapSettings
    from qgis.PyQt.QtCore import QSize
    for size in ((1920, 1080), (3840, 2160)):
        one, used = QgsMapSettings(iface.mapCanvas().mapSettings()), memory()
        one.setOutputSize(QSize(*size))
        one.setLayers([x for x in one.layers() if x.customProperty("circle_site") or x.customProperty("circles_as_one")])
        took = []
        for _ in range(5):
            job, cache = QgsMapRendererParallelJob(one), QgsMapRendererCache()
            job.setCache(cache)
            t = time.perf_counter()
            job.start()
            job.waitForFinished()
            job.renderedImage()
            took.append((time.perf_counter() - t) * 1000)
        say("one move of the map, %d x %d, %d circles in %d pictures: %.0f ms. Memory %s, before %s" % (
            *size, len(code.circle_layers()), len(one.layers()), sorted(took)[2], memory(), used))


def day_plan(T, c, code, sources):
    """A day with trackings and verifications: its text in the window, and its pictures."""
    from interference_toolkit.tools.site_circles import day_plan as plan
    day = QDate(2027, 3, 1)
    some = [(sources, f) for n, f in enumerate(sources.getFeatures()) if n % 400 == 7][:5]
    act("Verify 5 sources", lambda: c.verify(some))
    c.move_circles(code.circle_layers()[:8] + [x for x in code.circle_layers() if code.check.is_check(x.customProperty("circle_site"))], day)
    c.tabs.setCurrentIndex(2)
    c.refresh_schedule()
    stops = c.sched_data["plans"][day.toString(code.DATE_FORMAT)]["ordered"]
    say("    stops of the day:", len(stops))
    plan.EditPlan.exec = lambda self: plan.EditPlan.DialogCode.Accepted
    act("The names of the masterlist, from the file", lambda: (setattr(T.history, "names", None), T.history.names_of()))
    say("    names:", len(T.history.names_of()[1].exact))
    code.FOUND_SITE.clear()
    act("Copy the day plan, the first time", lambda: c.edit_plan(day.toString(code.DATE_FORMAT), stops))
    act("Copy the day plan again", lambda: c.edit_plan(day.toString(code.DATE_FORMAT), stops))
    told = []
    act("Copy the pictures of the day, the click", lambda: c.make_pictures(day.toString(code.DATE_FORMAT), stops, told.append), 0)
    pulse.reset()
    t = time.perf_counter()
    while not (told and told[-1].startswith(("Copied", "No pictures"))) and time.perf_counter() - t < 120:
        pump(.02)
    say("    pictures: %s after %.1f s, frozen %.0f ms" % (told[-1:], time.perf_counter() - t, pulse.worst * 1000))


def main():
    win = iface.mainWindow()
    win.resize(1500, 950)
    QMessageBox.question = staticmethod(lambda *a, **k: QMessageBox.StandardButton.Yes)
    QMessageBox.warning = staticmethod(lambda *a, **k: say("WARN", a[1:]))
    if not os.path.isfile(DATA + "/sources.gpkg"):
        say("making the data...")
        make_data()
    import qgis.utils
    sys.path.insert(0, os.environ["T_PKG"])
    qgis.utils.plugin_paths.append(os.environ["T_PKG"])
    qgis.utils.updateAvailablePlugins()
    pulse.reset()
    t = time.perf_counter()
    qgis.utils.loadPlugin("interference_toolkit")
    assert qgis.utils.startPlugin("interference_toolkit")
    say("plugin start %.0f ms" % ((time.perf_counter() - t) * 1000))
    T = qgis.utils.plugins["interference_toolkit"]
    P = QgsProject.instance()
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:4326"))
    root = P.layerTreeRoot()
    kind, part = os.environ.get("T_SITES", ""), os.environ.get("T_PART", "")
    lay = {}
    for name in ("sites", "sources"):
        lay[name] = QgsVectorLayer(DATA + "/%s.gpkg|layername=%s" % (name, name), name, "ogr")
        if kind:
            path = OUT + "/%s.csv" % name
            opts = QgsVectorFileWriter.SaveVectorOptions()
            opts.driverName = "CSV"
            if name == "sources":
                opts.layerOptions = ["GEOMETRY=AS_XY"]
                (getattr(QgsVectorFileWriter, "writeAsVectorFormatV3", None) or QgsVectorFileWriter.writeAsVectorFormatV2)(lay[name], path, P.transformContext(), opts)
            x, y = ("X", "Y") if name == "sources" else ("Longitude", "Latitude")
            path = path if name == "sources" else DATA + ("/master.csv" if kind == "cells" else "/sites.csv")
            lay[name] = QgsVectorLayer("file://%s?delimiter=,&xField=%s&yField=%s&crs=EPSG:4326" % (path, x, y),
                                       name, "delimitedtext")
        assert lay[name].isValid()
        P.addMapLayer(lay[name], False)
        root.addGroup(name.title()).addLayer(lay[name])
    sites, sources = lay["sites"], lay["sources"]
    for f in ("site_circles.gpkg", "circles.gpkg", "proj.qgz"):
        if os.path.exists(OUT + "/" + f):
            os.remove(OUT + "/" + f)
    P.write(OUT + "/proj.qgz")
    canvas = iface.mapCanvas()
    canvas.setExtent(sites.extent())
    settle()
    sc, sg, cw, sf = [T.tool(n) for n in ("site_circles", "search_group", "cells_interfered_wedge", "source_finder")]
    c, d = sc.panel, sg.page

    act("Open the panel (Sites)", lambda: T.panel.open("site_circles"))
    c.refresh_targets()
    c.combo.setCurrentIndex(c.combo.findData("l:" + sites.id()))
    c.src_combo.setCurrentIndex(c.src_combo.findData("l:" + sources.id()))
    settle()

    if part == "weeks":
        weeks(T, sites)
        return

    if part == "excel":
        cw.show()
        excel(cw.window, sf)
        return
    if part != "map":
        make_daily(T.history)
    # ---- the weekly run ----
    say("memory before the run: %s" % memory())
    act("Open the block diagram", cw.show)
    W = cw.window
    W.c_weekly.set_path(DATA + "/weekly.csv")
    W.c_master.set_path(DATA + "/master.csv")
    W.c_out.set_path(OUT)
    W.pace.setCurrentIndex(W.pace.findData("Instant"))
    act("Weekly run (%s cells)" % format(CELLS, ","), W.build, 1.0)
    say("   ", W.status.text())
    say("    wedges", len(W.res["wedges"]))

    pulse.reset()
    t = time.perf_counter()
    turns, clicked = [], [0]
    if part == "map":
        sf.cancel()
    names = [w["bcf"] for w in W.res["wedges"][::1500]]
    while sf.task is not None and time.perf_counter() - t < 300:   # QGIS is used while the search runs
        if len(clicked) < len(names) and time.perf_counter() - t > 3 * len(clicked) + 3:
            a = time.perf_counter()
            Watch.began = time.perf_counter()
            T.show_site(names[len(clicked)])
            Watch.began = None
            clicked.append(time.perf_counter() - a)
        a = time.perf_counter()
        Watch.began = time.perf_counter()
        QApplication.processEvents()
        Watch.began = None
        turns.append(time.perf_counter() - a)
        if turns[-1] > 2 * SLOW:
            say("    a turn of %.0f ms, %.1f s after the start" % (turns[-1] * 1000, a - t))
        time.sleep(0.002)
    results.append(("Source search in the background", (time.perf_counter() - t) * 1000, pulse.worst * 1000))
    say("%-46s %9.0f ms   frozen %7.0f ms   turns over 50 ms: %d of %d" % (
        "Source search in the background", results[-1][1], results[-1][2], sum(x > .05 for x in turns), len(turns)))
    say("    site card during the search: %s ms" % ", ".join("%.0f" % (x * 1000) for x in clicked))
    for lines in Watch.seen:                   # where QGIS was when a turn took long
        say("    slow in:", " < ".join(lines[:7]))
    say("    found", len(sf.page.found), sf.page.status.text()[:80], "|", sf.page.read.text())
    settle()
    say("memory after the run and the search: %s" % memory())
    say("memory after a while: %s" % memory())
    # ---- the territory buttons ----
    buttons = {b.text(): b for b in T.panel.territory_buttons.buttons()}
    for key, other in (("cells_interfered_wedge", "T1"), ("source_finder", "T2"), ("week_memory", "T3"), ("site_circles", "T4")):
        T.panel.open(key)
        settle()
        act("Choose %s on the page %s" % (other, key), buttons[other].click, 0.6)
    act("Choose All again", buttons["All"].click, 0.6)

    def pick(box, n):
        box.setCurrentIndex(n)
        box.activated.emit(n)
    T.panel.open("cells_interfered_wedge")
    settle()
    act("Choose a province", lambda: pick(T.panel.province, 1), 0.6)
    act("Choose a town", lambda: pick(T.panel.town, 1), 0.6)
    act("Choose all provinces again", lambda: pick(T.panel.province, 0), 0.6)
    if part == "run":
        return
    act("Click a wedge in the results table", lambda: W.on_wedge_click(W.wedge_table, 100))
    act("Search the results table", lambda: W.f_search.setText("00123"))
    act("Clear that search", lambda: W.f_search.setText(""))
    act("Open the results drawer", W.toggle_results, 1.0)
    st = W.stage
    for label, mv in (("Block diagram, one frame", [1.0, 0.0, 0.0]), ("Block diagram, zoomed frame", [3.0, 20.0, 20.0])):
        st.mv = mv
        pump(.5)
        a = time.perf_counter()
        for _ in range(20):
            st.repaint()
        say("%-46s %9.1f ms" % (label, (time.perf_counter() - a) * 50))
    from qgis.PyQt.QtCore import QEvent, QPointF
    from qgis.PyQt.QtGui import QMouseEvent
    inner = st._map_inner
    s, ox, oy = st._fit()

    def move():
        for n in range(30):
            pos = QPointF(ox + s * (inner.left() + 40 + n * 5), oy + s * (inner.top() + 60 + n * 5))
            st.mouseMoveEvent(QMouseEvent(QEvent.Type.MouseMove, pos, Qt.MouseButton.NoButton, Qt.MouseButton.NoButton, Qt.KeyboardModifier.NoModifier))
            QApplication.processEvents()
    act("Move the mouse over the small map (30 moves)", move)
    pump(3)
    t = time.process_time()
    pump(5)
    say("block diagram open, nothing running: %.0f%% of one processor" % ((time.process_time() - t) * 20))
    W.close()

    # ---- pages ----
    for key, name in (("cells_interfered_wedge", "Wedges"), ("source_finder", "Locate"), ("search_group", "Search"),
                      ("site_circles", "Sites"), ("cells_interfered_wedge", "Wedges, second time")):
        act("Go to the page " + name, lambda: T.panel.go(key), 0.6)
    page = cw.page
    say("    sites listed", page.tree.topLevelItemCount(), page.status.text())
    act("Filter the wedge sites, one letter", lambda: page.search.setText("1"))
    act("Filter the wedge sites, another letter", lambda: page.search.setText("12"))
    page.search.clear()
    if sf.page.found:
        T.panel.go("source_finder")
        sf.page.tree.setCurrentItem(sf.page.tree.topLevelItem(1))
        act("Click a source in Locate", sf.page.zoom)
    T.panel.go("cells_interfered_wedge")
    act("Click a site in Wedges", lambda: page.zoom(page.tree.topLevelItem(3)))
    act("Click another site in Wedges", lambda: page.zoom(page.tree.topLevelItem(9)))

    # ---- circles ----
    T.panel.go("site_circles")
    want = {i * 97 * (PER_SITE if kind == "cells" else 1) for i in range(CIRCLES + 1)}
    picks = [f for n, f in enumerate(sites.getFeatures()) if n in want]
    from qgis.PyQt.QtCore import QDate
    t = time.perf_counter()
    for n, f in enumerate(picks[:-1]):
        c.date_edit.setDate(QDate(2026, 12, 14).addDays(n // 5))
        c.do_add(sites, f)
        pump(.01)
    say("    %d circles in %.1f s" % (CIRCLES, time.perf_counter() - t))
    pump(2)
    act("Add one more circle", lambda: c.do_add(sites, picks[-1]))
    act("Select inside a circle", lambda: c.do_select(sites, picks[5]))
    act("Open the Schedule tab", lambda: c.tabs.setCurrentIndex(2))
    act("Refresh the schedule", c.refresh_schedule)
    top = c.tree.topLevelItem(0)
    leaf = top.child(0).child(0)
    c.tree.setCurrentItem(leaf)
    act("Mark a circle as visited", lambda: c.set_visit("Visited"))
    act("Double-click a circle", lambda: c.zoom_item(c.tree.topLevelItem(0).child(0).child(0), 0))
    act("Click a site on the map", lambda: (sites.selectByIds([picks[7].id()])))
    act("Click a row in the Sites table", lambda: (c.tabs.setCurrentIndex(0), c.pan_to_row(c.site_table, 0)))
    act("Turn a layer off", lambda: root.findLayer(sources.id()).setItemVisibilityChecked(False))
    act("Turn it on again", lambda: root.findLayer(sources.id()).setItemVisibilityChecked(True))
    act("Refresh the site card", T.card.refresh)

    # ---- search ----
    T.panel.go("search_group")
    d.group_box.setCurrentIndex(d.group_box.findText("Sites"))
    d.refresh_fields()
    settle()
    d.text_box.setPlainText("TOWN012")
    act("Search all fields of the sites", d.search, 1.5)
    from interference_toolkit.layer_cache import LAYERS
    for node in d.layers():
        LAYERS._entry(node.layer()).values.pop("text", None)
    d.text_box.setPlainText("TOWN013")
    pump(6)
    act("Search all fields, read while typing", d.search, 1.5)
    say("   ", d.status.text())
    d.text_box.setPlainText("\n".join("BCF_PROV_TOWN%03d_%05d" % (i % 120, i) for i in range(0, 3000, 30)))
    act("Search 100 names", d.search, 1.5)
    say("   ", d.status.text())
    act("Click a search result", lambda: d.go_to(d.results.topLevelItem(2)))
    act("Show only matches", lambda: d.only_button.setChecked(True))
    act("Show everything again", lambda: d.only_button.setChecked(False))
    act("Zoom to all matches", d.zoom_all)
    d.text_box.setPlainText("TOWN01, TOWN02, TOWN03")
    d.search()
    say("   ", d.status.text().replace("\n", " "))
    act("Show only 5,700 matches, and draw the map", lambda: (d.only_button.setChecked(True), iface.mapCanvas().waitWhileRendering()))
    act("Show everything, and draw the map", lambda: (d.only_button.setChecked(False), iface.mapCanvas().waitWhileRendering()))
    act("Find a site from the card", T.card.find, 1.0)

    # ---- moving around with everything on the map ----
    T.panel.go("cells_interfered_wedge")
    settle()
    box = canvas.extent()
    act("Go to the page Wedges, 60 circles", lambda: T.panel.go("site_circles") or T.panel.go("cells_interfered_wedge"))
    act("Plan three sites from Wedges", lambda: sc.plan(list(page.recs)[:3]))

    # ---- a pasted list, and the safety copy of the schedule ----
    rows = [f for n, f in enumerate(sites.getFeatures()) if n % 997 == 5]
    lines = "\n".join("%s\t01-%02d-2027" % (f["BCF Name"], 4 + n // 5) for n, f in enumerate(rows[:40]))
    from interference_toolkit.tools.site_circles import paste, site_circles as code

    def answer(dialog):                       # in place of the person who pastes the list
        dialog.box.setPlainText(lines)
        a = time.perf_counter()
        dialog.accept()
        say("    the preview of 40 pasted sites takes %.0f ms" % ((time.perf_counter() - a) * 1000))
        return dialog.DialogCode.Accepted
    paste.PasteList.exec = answer
    act("Add circles for a pasted list of 40 sites", c.add_list, 1.5)
    say("   ", c.status.text())
    act("Compare the schedule with its safety copy", lambda: c.check_copy(code.circle_layers()))
    act("Add a circle, with 100 in the schedule", lambda: c.do_add(sites, rows[41]))
    pans(code)
    say("memory before the day plan: %s" % memory())
    if hasattr(c, "edit_plan"):
        day_plan(T, c, code, sources)
    say("memory after the day plan: %s" % memory())
    act("Save the project", P.write)
    n = len(code.circle_layers())
    act("Open the project again, %d circles" % n, lambda: P.read(OUT + "/proj.qgz"), 2.0)
    say("    circles that can be read: %d" % sum(1 for x in code.circle_layers() if not code.circle_shape(x).isEmpty()))
    pulse.reset()
    t = time.process_time()
    pump(5)
    say("idle: %.0f%% of one processor, longest freeze %.0f ms" % ((time.process_time() - t) * 20, pulse.worst * 1000))
    excel(W, sf)
    json.dump(results, open(OUT + "/speed.json", "w"))


def go():
    try:
        main()
    except Exception:
        say("FAIL\n" + traceback.format_exc())
    say("END")
    os._exit(0)


def hook(t, v, tb, *a, **k):
    say("FAIL uncaught", "".join(traceback.format_exception(t, v, tb)))


sys.excepthook = hook
import qgis.utils
qgis.utils.showException = hook
QTimer.singleShot(3000, go)
