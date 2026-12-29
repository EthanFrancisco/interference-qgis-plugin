"""Source Finder: works out where outside interference probably comes from, after every wedge run."""
import traceback

from qgis.core import QgsApplication, QgsPointXY, QgsProject, QgsTask
from qgis.PyQt.QtCore import QPointF, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import QAction

SHORTCUT = "Ctrl+Alt+L"


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.Antialiasing)
    p.setPen(Qt.NoPen)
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

    def __init__(self, cells, done):
        super().__init__("Looking for interference sources", QgsTask.CanCancel)
        self.cells, self.done = cells, done
        self.result, self.error = None, ""

    def run(self):
        from . import core

        def tick(n, total, band):
            if self.isCanceled():
                raise Cancelled()
            self.setProgress(100.0 * n / max(1, total))

        try:
            self.result = core.find_sources(self.cells, tick)
            return True
        except Cancelled:
            return False
        except Exception:
            self.error = traceback.format_exc()
            return False

    def finished(self, ok):
        self.done(self)


class SourceFinderTool:
    name = "Source Finder"

    def __init__(self, host):
        self.host = host
        self.task = None
        self.job = None

    def load(self):
        from .page import LocatePage
        icon = make_icon()
        self.page = LocatePage(self, icon)
        self.host.panel.add_page("source_finder", self.page, icon, "Locate", self.name)
        self.action = QAction(icon, self.name, self.host.iface.mainWindow())
        self.action.setToolTip("Show or hide Source Finder")
        self.action.triggered.connect(self.toggle)
        self.host.add_action(self.action, SHORTCUT)
        QgsProject.instance().readProject.connect(self.page.refresh)
        QgsProject.instance().cleared.connect(self.page.refresh)

    def toggle(self, *args):
        self.host.panel.toggle("source_finder")

    # ---------- the search ----------
    def start(self, cells, week, folder, stamp, daily):
        """Search the cells of a weekly run. daily = the file had levels in dBm."""
        from . import core
        self.cancel()
        usable = []
        for c in cells:
            if c["outdoor"] and c["azimuths"]:
                level = c["level"]
                if level is None:
                    level = core.DAYS_DBM[max(0, min(7, c["days"]))]
                usable.append(dict(c, level=level))
        self.job = (week, folder, stamp, daily, len(usable), QgsProject.instance().fileName())
        self.page.shell.progress.start("Looking for sources, %s cells..." % format(len(usable), ","), 100)
        self.task = SearchTask(usable, self.finish)
        self.task.progressChanged.connect(self.progress)
        QgsApplication.taskManager().addTask(self.task)

    def progress(self, value):
        self.page.shell.progress.bar.setValue(int(value))

    def cancel(self, *args):
        if self.task is not None:
            self.task.cancel()

    def finish(self, task):
        if task is not self.task:
            return                            # a newer search has taken its place
        self.task = None
        self.page.shell.progress.finish()
        week, folder, stamp, daily, count, project = self.job
        if project != QgsProject.instance().fileName():
            self.page.refresh()               # another project was opened meanwhile
            return
        if task.result is None:
            self.page.status.setText("The search stopped with an error, see the log messages." if task.error else "Cancelled.")
            if task.error:
                self.log(task.error)
            return
        from . import layers
        found, heat, step = task.result
        try:
            layers.add_to_map(found, heat, step, week, folder, stamp)
        except Exception as e:
            self.log(traceback.format_exc())
            self.page.status.setText("Could not save the result: %s" % e)
            return
        self.page.refresh()
        if not found:
            self.page.status.setText("%s: no place explains the interfered cells better than chance." % week)
        elif not daily:
            self.page.status.setText(self.page.status.text() + " No daily dBm levels were found in the weekly file, "
                                     "so this used the number of days, which finds fewer sources.")
        self.host.refresh_site()

    def log(self, text):
        from qgis.core import Qgis, QgsMessageLog
        QgsMessageLog.logMessage(text, "Interference Toolkit", Qgis.Critical)

    # ---------- used by the other tools ----------
    def places(self, sites):
        """Where these sites are, from the saved weeks."""
        out = []
        for bcf in sites[:40]:
            weeks = self.host.history.site(bcf, 1)
            if weeks and weeks[-1]["lat"] is not None:
                out.append(QgsPointXY(weeks[-1]["lon"], weeks[-1]["lat"]))
        return out

    def near_site(self, bcf, place):
        """One line for the site card: the best source that explains this site."""
        from ...history import key
        from . import layers
        for s in self.page.found:
            if key(bcf) in [key(n) for n in s["sites"]]:
                where = ", " + layers.direction(place, s["place"]) if place is not None else ""
                return "%s %d%s" % (s["rating"], s["rank"], where)
        return ""

    def unload(self):
        self.cancel()
        self.task = None
        for signal in (QgsProject.instance().readProject, QgsProject.instance().cleared):
            try:
                signal.disconnect(self.page.refresh)
            except (TypeError, RuntimeError):
                pass
        self.action.deleteLater()


TOOL = SourceFinderTool
