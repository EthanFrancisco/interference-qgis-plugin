"""Source Finder: works out where outside interference probably comes from, after every wedge run."""
import traceback

from qgis.core import QgsApplication, QgsPointXY, QgsProject, QgsTask
from qgis.PyQt.QtCore import QPointF, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import QAction

from ...history import key
from ...layer_cache import heavy_end, heavy_start, let_go
from ...turns import give_way, in_turns

SHORTCUT = "Ctrl+Alt+L"


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for r, color in ((27, "#ffd54f"), (19, "#fb8c00"), (11, "#d81b60")):
        p.setBrush(QColor(color))
        p.drawEllipse(QPointF(32, 32), r, r)
    p.setPen(QPen(QColor("#ffffff"), 4))
    for a, b in (((32, 4), (32, 22)), ((32, 42), (32, 60)), ((4, 32), (22, 32)), ((42, 32), (60, 32))):
        p.drawLine(QPointF(*a), QPointF(*b))
    p.end()
    return QIcon(pm)


class Cancelled(Exception):
    pass


class SearchTask(QgsTask):
    """The search, away from the main thread, so QGIS stays usable. It only gets plain Python data."""

    def __init__(self, prepare, done):
        super().__init__("Looking for interference sources", QgsTask.CanCancel)
        self.prepare, self.done = prepare, done
        self.week, self.count, self.problem = "", 0, ""
        self.facts = {}                       # what was read, for the page
        self.result, self.error = None, ""
        self.history = None

    def by_pattern(self, usable, result, tick):
        """Sources from the day pattern of the saved weeks, added to the result. A Weak guess at the same place goes."""
        from . import core, patterns
        weeks = self.history.daily(self.week) if self.history is not None and self.week else []
        days = sum(w[1] for w in weeks)
        self.facts["pattern_weeks"] = len(weeks)
        if days < patterns.MIN_DAYS:
            return result
        spots = patterns.find(usable, patterns.join(weeks, [c["cell"] for c in usable]), tick)

        def same(a, b):
            return set(a["bands"]) & set(b["bands"]) and core.distance_m(a["lat"], a["lon"], b["lat"], b["lon"]) < patterns.APART_M

        sure = [s for s in result if s["rating"] != "Weak"]
        for s in sure:
            if any(same(s, p) for p in spots):
                s["found_by"] = "Both"
        new = [dict(p, rating="Fair", score=0.0, found_by="Day pattern") for p in spots if not any(same(p, s) for s in sure)]
        self.facts["pattern_new"] = len(new)
        return sure + new + [s for s in result if s["rating"] == "Weak" and not any(same(s, p) for p in new)]

    def run(self):
        from . import core
        core.turns = in_turns

        def tick(n, total):
            give_way()
            if self.isCanceled():
                raise Cancelled()
            self.setProgress(10 + 70.0 * n / max(1, total))

        cells, usable = [], []
        try:
            prepare, self.prepare = self.prepare, None
            cells, self.week, daily, self.problem = prepare()
            del prepare                       # it holds both files
            for c in in_turns(cells):
                if c["outdoor"] and c["azimuths"]:
                    level = c["level"]
                    if level is None:
                        level = core.DAYS_DBM[max(0, min(7, c["days"]))]
                    elif c["days"] >= 4:
                        level = max(level, core.LIMIT_DBM)    # interfered, also when a day is missing
                    c["level"] = level
                    usable.append(c)
            self.count = len(usable)
            bad = [c for c in usable if c["level"] >= core.LIMIT_DBM]
            self.facts = {"week": self.week, "read": len(cells), "used": len(usable), "bad": len(bad), "daily": bool(daily),
                          "placed": sum(1 for c in cells if c["lat"] is not None),
                          "masts": len({(round(c["lat"], 5), round(c["lon"], 5)) for c in bad})}
            raised = []
            result = core.find_sources(usable, tick, raised=raised)

            def tick_pattern(n, total):
                give_way()
                if self.isCanceled():
                    raise Cancelled()
                self.setProgress(80 + 20.0 * n / max(1, total))

            result = self.by_pattern(usable, result, tick_pattern)
            areas = {key(c["bcf"]): c["area"] for c in cells if c.get("area")}
            for s in result:
                s["areas"] = {areas[key(n)] for n in s["sites"] if key(n) in areas}
            for a in raised:
                a["area"] = areas.get(key(a["site"]), ["", "", ""])[:3]
            self.facts.update(raised=raised, found=len(result), codes=sorted({a.code for a in areas.values()} - {""}),
                              provinces=any(a.province for a in areas.values()))
            self.result = result
            return True
        except Cancelled:
            return False
        except Exception:
            self.error = traceback.format_exc()
            return False
        finally:
            let_go(usable)
            let_go(cells)

    def finished(self, ok):
        heavy_end()
        self.done(self)


class SourceFinderTool:
    name = "Source Finder"

    def __init__(self, host):
        self.host = host
        self.task = None
        self.job = None
        self.saved = None
        self.best = (None, {})                # (result, site -> its best source)
        self.project = 0                      # goes up when another project is opened

    def load(self):
        from .page import LocatePage
        icon = make_icon()
        self.page = LocatePage(self, icon)
        self.host.panel.add_page("source_finder", self.page, icon, "Locate", self.name)
        self.action = QAction(icon, self.name, self.host.iface.mainWindow())
        self.action.setToolTip("Show or hide the Locate page")
        self.action.triggered.connect(self.toggle)
        self.host.add_action(self.action, SHORTCUT)
        QgsProject.instance().readProject.connect(self.project_changed)
        QgsProject.instance().cleared.connect(self.project_changed)

    def project_changed(self, *args):
        self.project += 1
        self.page.refresh()

    def toggle(self, *args):
        self.host.panel.toggle("source_finder")

    # ---------- the search ----------
    def start(self, prepare, folder, stamp, saved=None):
        """Search a weekly run. prepare() gives (cells, week, had dBm levels, problem) and runs in the background.
        saved(week) is called when that week is in the history."""
        self.cancel()
        self.saved = saved
        self.job = (folder, stamp, self.project)
        self.page.shell.progress.start("Reading the cells...", 100)
        self.task = SearchTask(prepare, self.finish)
        self.task.history = self.host.history
        self.task.progressChanged.connect(self.progress)
        heavy_start()                         # until the task has finished
        QgsApplication.taskManager().addTask(self.task)

    def progress(self, value):
        bar = self.page.shell.progress
        bar.bar.setValue(int(value))
        if self.task is not None and self.task.count:
            bar.label.setText("Looking for sources, %s cells. You can keep working." % format(self.task.count, ","))

    def cancel(self, *args):
        if self.task is not None:
            self.task.cancel()

    def finish(self, task):
        if task is not self.task:
            return                            # a newer search has taken its place
        self.page.shell.progress.finish()
        if task.problem:
            self.host.iface.messageBar().pushWarning(self.name, task.problem)
        self.host.week_saved()                # also when the search was cancelled
        if self.saved is not None and task.week and not task.problem:
            self.saved(task.week)
        QTimer.singleShot(20, lambda: self.show_result(task))     # QGIS has a turn first, both parts take a moment

    def show_result(self, task):
        if task is not self.task:
            return
        self.task = None
        folder, stamp, project = self.job
        if project != self.project:
            self.page.refresh()
            self.page.status.setText("Another project was opened during the search, so the result was not added. "
                                     "Run the wedges again in this project.")
            return
        if task.result is None:
            self.page.status.setText("The search stopped with an error, see the log messages." if task.error else "Cancelled.")
            if task.error:
                self.log(task.error)
            return
        from . import layers
        found = task.result
        try:
            layers.add_to_map(found, task.week, folder, stamp)
            layers.save_facts(task.facts)
            self.host.territory.apply()
        except Exception as e:
            self.log(traceback.format_exc())
            self.page.status.setText("Could not save the result: %s" % e)
            return
        self.page.refresh()
        self.host.refresh_site()

    def territory_changed(self):
        self.page.refresh()
        self.host.refresh_site()

    def log(self, text):
        from qgis.core import Qgis, QgsMessageLog
        QgsMessageLog.logMessage(text, "Interference Toolkit", Qgis.Critical)

    # ---------- used by the other tools ----------
    def places(self, sites):
        """Where these sites are, from the saved weeks."""
        return [QgsPointXY(lon, lat) for lat, lon in self.host.history.places(sites[:40])]

    def near_site(self, bcf, place):
        """One line for the site card: the best source that explains this site."""
        from . import layers
        if self.best[0] is not self.page.found:   # a new result: note the best source of every site
            best = {}
            for s in self.page.found:
                for n in s["sites"]:
                    best.setdefault(key(n), s)
            self.best = (self.page.found, best)
        s = self.best[1].get(key(bcf))
        if s is None:
            return ""
        where = ", " + layers.direction(place, s["place"]) if place is not None else ""
        return "%s %d%s" % (s["rating"], s["rank"], where)

    def unload(self):
        self.cancel()
        self.task = None
        for signal in (QgsProject.instance().readProject, QgsProject.instance().cleared):
            try:
                signal.disconnect(self.project_changed)
            except (TypeError, RuntimeError):
                pass
        self.action.deleteLater()


TOOL = SourceFinderTool
