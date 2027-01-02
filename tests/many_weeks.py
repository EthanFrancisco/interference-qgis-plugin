"""Runs inside QGIS (tests/run.sh light many_weeks): a team that works with the plugin for months. The clock is moved, so each week has its own file, plan,
visits, proof and saved project. What the plugin says is compared with what really happened in the made-up network.

T_WEEKS=n weeks (13), T_SITES=n sites with 3 cells each (400), T_SEED=n another network."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))

import collections
import datetime
import math



def pump(seconds=.5):
    """Without the clean-up of every_button.py: that would hold up the search in the background."""
    end = time.time() + seconds
    while time.time() < end:
        QApplication.processEvents()
        time.sleep(.01)


WEEKS, SITES = int(os.environ.get("T_WEEKS") or 13), int(os.environ.get("T_SITES") or 400)
R = random.Random(int(os.environ.get("T_SEED") or 1))
MONDAY = datetime.date(2026, 9, 28)
NOW = [MONDAY]
real_date = datetime.date


class Date(real_date):
    """The clock of this test."""
    @classmethod
    def today(cls):
        return real_date(NOW[0].year, NOW[0].month, NOW[0].day)


def set_clock(day):
    NOW[0] = day


def patch_clock():
    datetime.date = Date
    QDate.currentDate = staticmethod(lambda: QDate(NOW[0].year, NOW[0].month, NOW[0].day))


def settle(T, seconds=400):
    from interference_toolkit.layer_cache import heavy
    t = time.time()
    while (heavy() or T.tool("week_memory").task is not None or QgsApplication.taskManager().countActiveTasks()) and time.time() - t < seconds:
        pump(.05)
    pump(.4)


class Network:
    """Sites in towns, and outside sources that come and go. A visit to a site switches the source near it off, mostly."""

    def __init__(self):
        side = int(math.ceil(math.sqrt(SITES)))
        self.at = [(14.6 + (i // side) * .012 + R.random() * .003, 120.6 + (i % side) * .012 + R.random() * .003) for i in range(SITES)]
        self.bad = {}                         # site number -> weeks that its source is still there
        self.days = {}                        # site number -> days of each of its three cells in the present week
        self.told = []                        # for each week {site: interfered cells}
        with open(OUT + "/m.csv", "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Transceiver Name", "Cell Name", "Valid Cell Name", "U2000 Cell Name w/o 4RFS", "LTE Band", "Azimuth", "Coverage Type",
                        "Latitude", "Longitude"])
            for i, (la, lo) in enumerate(self.at):
                for k in range(3):
                    n = "C%05d-%d" % (i, k + 1)
                    w.writerow([n, n, n, n, "L1800", k * 120 + i % 90, "Outdoor", la, lo])

    def next_week(self, monday, fixed):
        """The weekly file of the seven days before this Monday."""
        for i in list(self.bad):
            self.bad[i] -= 1
            if self.bad[i] <= 0 or i in fixed:
                del self.bad[i]
        for _ in range(max(6, SITES // 25)):
            self.bad.setdefault(R.randrange(SITES), R.choice([1, 2, 4, 8, 20]))
        days = [(monday - datetime.timedelta(7 - x)) for x in range(7)]
        now = {}
        path = OUT + "/week_%s.csv" % monday.strftime("%m%d")
        with open(path, "w", newline="") as f:
            w = csv.writer(f)
            w.writerow(["Weekly report"])
            heads = [d.strftime("%m/%d/%Y") for d in days]
            w.writerow(["BCF Name", "Town", "TERR.PROV.TOWN", "CellName_NORFS", "Days >-105", "Remarks"] + heads + heads)
            for i in range(SITES):
                for k in range(3):
                    d = (R.choice([4, 5, 6, 7]) if k <= i % 3 else R.randrange(3)) if i in self.bad else R.choice([0, 0, 0, 0, 1, 3])
                    now[i] = now.get(i, 0) + (d >= 4)
                    w.writerow(["B%05d" % i, "T", "T%d.X.V.P%d.TOWN%d" % (i % 5 + 1, i % 5, i % 9), "C%05d-%d" % (i, k + 1), d, ""]
                               + [round(-100.5 + R.random(), 1) if x < d else round(-113.2 + R.random(), 1) for x in range(7)] + [60 if x < d else 90 for x in range(7)])
        self.told.append(now)
        return path


def main():
    patch_clock()
    T, s, r = start()
    from interference_toolkit.tools.site_circles import site_circles as M
    P = QgsProject.instance()
    P.clear()
    net = Network()
    # Sites and Appsheet as files
    s = QgsVectorLayer("Point?crs=EPSG:4326&field=id:integer&field=a:string&field=b:string&field=SITE NAME:string&field=BCF Name:string&field=Site Type:string", "Sites", "memory")
    r = QgsVectorLayer("Point?crs=EPSG:4326&field=Source Number:string&field=Source Name:string&field=Source Address:string&field=Status:string", "Appsheet", "memory")
    for l in (s, r):
        feats = []
        for i, (la, lo) in enumerate(net.at):
            for n in range(1 if l is s else 2):
                f = QgsFeature(l.fields())
                f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lo + (0 if l is s else R.random() * .006), la + (0 if l is s else R.random() * .006))))
                f.setAttributes([i, "", "", "SITE %05d" % i, "B%05d" % i, "Macro"] if l is s else ["N%d-%d" % (i, n), "Booster", "Addr", "Open"])
                feats.append(f)
        l.dataProvider().addFeatures(feats)
        o = QgsVectorFileWriter.SaveVectorOptions()
        o.driverName = "GPKG"
        (getattr(QgsVectorFileWriter, "writeAsVectorFormatV3", None) or QgsVectorFileWriter.writeAsVectorFormatV2)(l, OUT + "/%s.gpkg" % l.name(), P.transformContext(), o)
        P.addMapLayer(QgsVectorLayer(OUT + "/%s.gpkg" % l.name(), l.name(), "ogr"))
    project = OUT + "/work.qgz"
    P.write(project)
    s = P.mapLayersByName("Sites")[0]
    iface.mapCanvas().setExtent(s.extent())

    def choose():
        c = T.tool("site_circles").panel
        c.refresh_targets()
        c.combo.setCurrentIndex(c.combo.findData("l:" + P.mapLayersByName("Sites")[0].id()))
        return c

    c = choose()
    known, fixed, table = {}, set(), []       # known: circle -> [date, visit, note], as the team would tell it

    def truth(n):
        """{site number: state} of week n, worked out here in another way than the plugin does."""
        out, was = {}, {}
        for k, now in enumerate(net.told[:n + 1]):
            for i, bad in now.items():
                before = was.setdefault(i, [])
                before.append(bad > 0)
        for i, seen in was.items():
            if seen[-1]:
                out[i] = "First week" if len(seen) == 1 else "Still" if seen[-2] else "Came back" if any(seen[:-1]) else "New"
            elif len(seen) > 1 and seen[-2]:
                out[i] = "Cleared"
        return out

    def in_project():
        out = {}
        for l in M.circle_layers():
            site, date = M.circle_info(l)
            out[site] = [date, str(l.customProperty("visit_status") or "Planned"), str(l.customProperty("visit_note") or "")]
        return out

    for n in range(WEEKS):
        monday = MONDAY + datetime.timedelta(7 * n)
        set_clock(monday)
        took = {}

        def timed(name, job, *a):
            t = time.time()
            out = job(*a)
            took[name] = took.get(name, 0) + time.time() - t
            return out
        path = net.next_week(monday, fixed)
        fixed = set()
        # ---- Monday: the run, and what changed
        cw = T.tool("cells_interfered_wedge")
        cw.show()
        w = cw.window
        w.pace.setCurrentIndex(w.pace.findData("Instant"))
        for chip, p in ((w.c_weekly, path), (w.c_master, OUT + "/m.csv"), (w.c_out, OUT)):
            chip.set_path(p)
        timed("run", w.btn_run.click)
        good = w.status.text().startswith("Done: %s wedges" % format(sum(net.told[-1].values()), ","))
        ok("week %d: run" % (n + 1), good, w.status.text())
        w.close()
        timed("search", settle, T)
        name = (monday - datetime.timedelta(1)).strftime("%GWK%V")
        t = time.time()
        T.panel.open("week_memory")
        page = T.tool("week_memory").page
        while time.time() - t < 20 and (page.dirty or not page.weeks or page.weeks[-1]["week"] != name):
            pump(.02)
        took["weeks page"] = time.time() - t
        pump(.6)
        weeks = page.weeks
        ok("week %d: saved as %s" % (n + 1, name), len(weeks) == min(n + 1, 26) and weeks[-1]["week"] == name, [x["week"] for x in weeks][-3:])
        said = {int(x["name"][1:]): x["state"] for x in weeks[-1]["rows"]}
        should = truth(n)
        ok("week %d: the states are right" % (n + 1), said == should, [(i, said.get(i), should.get(i)) for i in set(said) | set(should) if said.get(i) != should.get(i)][:5])
        ok("week %d: interfered cells are right" % (n + 1), {int(x["name"][1:]): x["bad"] for x in weeks[-1]["rows"] if x["bad"]} == {i: b for i, b in net.told[-1].items() if b})
        # ---- the plan
        T.tool("week_plan").open()
        board = T.tool("week_plan").board
        pump(.6)
        before = in_project()
        ok("week %d: circles as the team left them" % (n + 1), before == known, [(k, before.get(k), known.get(k)) for k in set(before) | set(known) if before.get(k) != known.get(k)][:4])
        timed("fill", board.fill_week)
        pump(.3)
        drafts = len(board.drafts)
        timed("save plan", board.save_button.click)
        pump(.5)
        now = in_project()
        dates = [QDate.fromString(v[0], M.DATE_FORMAT).toString("yyyy-MM-dd") for k, v in now.items()]
        per_day = [dates.count((monday + datetime.timedelta(x)).isoformat()) for x in range(7)]
        ok("week %d: plan of at most 5 sites a day" % (n + 1), max(per_day) <= 5 and per_day[5:] == [0, 0] and not board.drafts and drafts > 0, (per_day, drafts, board.note.text() if hasattr(board, "note") else ""))
        ok("week %d: visited circles are not moved by the plan" % (n + 1), all(now[k][:1] == v[:1] for k, v in before.items() if v[1] == "Visited"),
           [(k, v, now[k]) for k, v in before.items() if v[1] == "Visited" and now.get(k) != v][:3])
        known = now
        P.write(project)
        # ---- Monday to Friday: the visits
        for x in range(5):
            set_clock(monday + datetime.timedelta(x))
            T.new_day() if x else None
            c = T.tool("site_circles").panel
            T.panel.open("site_circles")
            c.tabs.setCurrentIndex(2)
            timed("schedule", c.refresh_schedule)
            today = NOW[0].strftime("%m-%d-%Y")
            for site in sorted(k for k, v in known.items() if v[0] == today):
                layer = next(l for l in M.circle_layers() if l.customProperty("circle_site") == site)
                item = next(i for i in tree_items(c) if layer.id() in ids_of(M, i) and len(ids_of(M, i)) == 1)
                item.treeWidget().clearSelection()
                item.setSelected(True)
                luck = R.random()
                if luck < .85:
                    A.text = ("booster off, week %d" % n, True)
                    timed("mark", c.set_visit, "Visited")
                    timed("note", c.edit_note)
                    known[site][1:] = ["Visited", A.text[0]]
                    if R.random() < .7:
                        fixed.add(int(site.split()[-1]) if site.startswith("SITE") else int(site[1:]))
                elif luck < .9:
                    timed("mark", c.set_visit, "Ongoing")
                    known[site][1] = "Ongoing"
                pump(.02)
            if x == 2:                        # the computer restarts: the project is opened again, the plugin too
                P.write(project)
                if n % 3 == 0:
                    qgis.utils.reloadPlugin("interference_toolkit")
                    T = qgis.utils.plugins["interference_toolkit"]
                    from interference_toolkit.tools.site_circles import site_circles as M
                timed("open project", P.read, project)
                pump(1)
                c = T.tool("site_circles").panel
                if not c.combo.currentData():
                    ok("week %d: the Sites layer is still chosen" % (n + 1), False)
                    c = choose()
        again = in_project()
        ok("week %d: visits and notes are kept" % (n + 1), again == known, [(k, again.get(k), known.get(k)) for k in set(again) | set(known) if again.get(k) != known.get(k)][:4])
        # ---- Friday: proof of fix
        T.panel.open("week_memory")
        page = T.tool("week_memory").page
        page.tabs.setCurrentIndex(1)
        t = time.time()
        pump(.8)
        while not page.cases and any(v[1] == "Visited" for v in known.values()) and time.time() - t < 20:
            pump(.05)
        took["proof"] = time.time() - t
        L("cases", len(page.cases), collections.Counter(x["verdict"] for x in page.cases), [(x["name"], x["verdict"], x["date"]) for x in page.cases][:3])
        page.tabs.setCurrentIndex(0)
        P.write(project)
        memory = int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) // 1024 if os.path.exists("/proc/self/status") else 0
        size = lambda p: os.path.getsize(p) // 1024 if os.path.exists(p) else 0
        L("week %2d  %d circles, %d layers, %d MB, weeks %d kB, project %d kB, circles %d kB  " % (
            n + 1, len(M.circle_layers()), len(P.mapLayers()), memory, size(T.history.path), size(project), size(OUT + "/circles.gpkg")),
          ", ".join("%s %.2f" % (k, v) for k, v in took.items()))
        table.append(took)
    qgis.utils.unloadPlugin("interference_toolkit")
    pump(1)
    flush()
    ok("unload", not iface.mainWindow().findChildren(QDockWidget, "InterferenceToolkitPanel"))


def tree_items(c):
    it = QTreeWidgetItemIterator(c.tree)
    while it.value():
        yield it.value()
        it += 1


def ids_of(M, item):
    out = []
    M.collect_circle_ids(item, out)
    return out


exec(compile(source[source.index("def go():"):], "end", "exec"))
