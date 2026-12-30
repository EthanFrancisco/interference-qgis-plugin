"""Play the route of a day over the map: on the roads of the road file, or in straight lines without one.

The route is found in a background task. Nothing about a site leaves the computer.
"""
import os
import traceback

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsPointXY, QgsTask
from qgis.PyQt.QtCore import QStandardPaths
from qgis.PyQt.QtWidgets import QFileDialog

from ...layer_cache import heavy_end, heavy_start
from ...ui import motion
from .roads import BadFile, Roads, Stopped, install

FILE = "philippines.roads"


class RoadTask(QgsTask):
    """Runs work(task) away from the main thread, then done(task) on it."""

    def __init__(self, title, work, done):
        super().__init__(title, QgsTask.CanCancel)
        self.work, self.done = work, done
        self.result, self.problem = None, ""

    def run(self):
        try:
            self.result = self.work(self)
            return True
        except Stopped:
            return False
        except (BadFile, OSError) as e:
            self.problem = str(e)
        except Exception:
            self.problem = "The roads could not be read, see the log messages."
            QgsMessageLog.logMessage(traceback.format_exc(), "Interference Toolkit", Qgis.Critical)
        return False

    def finished(self, ok):
        heavy_end()
        self.done(self)


class Drives:
    def __init__(self, folder=None):
        folder = folder or os.path.join(QgsApplication.qgisSettingsDirPath(), "interference_toolkit")
        self.path = os.path.join(folder, FILE)
        self.task = None
        self.known = {}                       # stops -> their legs

    def ready(self):
        return os.path.isfile(self.path)

    def start(self, title, work, done):
        self.stop()

        def last(task):
            if task is self.task:             # else a newer one has taken its place
                self.task = None
                done(task)
        self.task = RoadTask(title, work, last)
        heavy_start()                         # until the task has finished
        QgsApplication.taskManager().addTask(self.task)

    def stop(self):
        task, self.task = self.task, None
        if task is not None:
            task.cancel()

    def play(self, title, stops, tell):
        """Show the stops (WGS 84 points, in visiting order) and run through them. tell(text) says what was found."""
        self.stop()
        motion.stop()
        spots = tuple((p.x(), p.y()) for p in stops)
        if len(spots) < 2 or not self.ready():
            hint = "" if self.ready() or len(spots) < 2 else \
                ". Straight lines: use Route > Add roads on the Sites page to follow the roads"
            self.show(spots, None)
            tell(title + hint)
        elif spots in self.known:
            self.found(title, spots, self.known[spots], tell)
        else:
            tell(title + ". Looking for the way...")

            def work(task):
                roads = Roads(self.path, task.isCanceled)
                try:
                    return roads.route(spots)
                finally:
                    roads.close()

            def done(task):
                if task.result is None:
                    self.show(spots, None)
                    tell(title + ". Straight lines: " + (task.problem or "the search was cancelled."))
                    return
                if len(self.known) > 50:
                    self.known.clear()
                self.known[spots] = task.result
                self.found(title, spots, task.result, tell)
            self.start("Looking for the way", work, done)

    def found(self, title, spots, legs, tell):
        self.show(spots, legs)
        on_road = [leg for leg in legs if leg["road"]]
        text = title
        if on_road:
            text += ". %.0f km by road, about %.1f hours of driving" % (
                sum(leg["km"] for leg in on_road), sum(leg["hours"] for leg in on_road))
        missing = len(legs) - len(on_road)
        if missing:
            text += ". No road found for %d of %d parts, the dashed lines" % (missing, len(legs))
        tell(text + ". Roads: OpenStreetMap contributors")

    def show(self, spots, legs):
        """Zoom to the whole route and play it."""
        points = [QgsPointXY(*s) for s in spots]
        every = list(points)
        parts = None
        if legs is not None:
            parts = []
            for i, leg in enumerate(legs):
                line = [QgsPointXY(*p) for p in leg["line"]]
                every += line
                if leg["road"]:               # from the site to the road and from the road to the next site
                    pieces = [([points[i], line[0]], False), (line, True), ([line[-1], points[i + 1]], False)]
                else:
                    pieces = [(line, False)]
                parts.append([(motion.to_map(q, motion.WGS), solid) for q, solid in pieces])
        wide = max(max(p.x() for p in every) - min(p.x() for p in every), max(p.y() for p in every) - min(p.y() for p in every))
        motion.zoom_to(every, max(0.02, 0.08 * wide))
        motion.play(motion.Route(motion.to_map(points, motion.WGS), legs=parts), 0.4, always=True)

    def add_file(self, parent, tell):
        """Ask for the road file and keep a copy in the QGIS profile, where updates of the plugin leave it alone."""
        start = QStandardPaths.writableLocation(QStandardPaths.StandardLocation.DownloadLocation)
        likely = os.path.join(start, FILE)
        source, _ = QFileDialog.getOpenFileName(parent, "Choose " + FILE, likely if os.path.isfile(likely) else start,
                                                "Road file (*.roads);;All files (*)")
        if source:
            self.take(source, tell)

    def take(self, source, tell):
        tell("Adding the roads...")

        def done(task):
            self.known.clear()
            tell("The roads were not added. " + task.problem if task.problem else
                 "The roads are added. Play route follows them now.")
        self.start("Adding the roads", lambda task: install(source, self.path), done)
