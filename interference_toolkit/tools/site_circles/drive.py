"""Play the route of a day over the map: on the roads of the road file, or in straight lines without one.

Distances by road between the circles of a day are looked up here too. Routes are found in a background task. Nothing about a site leaves the computer.
"""
import json
import os
import traceback

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsPointXY, QgsTask
from qgis.PyQt.QtCore import QStandardPaths, QTimer
from qgis.PyQt.QtWidgets import QFileDialog

from ...layer_cache import start_task, task_over
from ...turns import give_way
from ...ui import motion
from .roads import BadFile, Roads, Stopped, about, check, install

FILE = "philippines.roads"
# the ZIP with roads brings the file here. It is unpacked to the QGIS profile, because an update empties this folder
PACKED = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "roads", FILE)
ADDED = "The roads are added. Play route follows them now."
MOST_STOPS = 12              # a day with more circles keeps the estimate: every pair of them needs a route
BATCH = 60                   # pairs for one task
MOST_PAIRS = 30000           # kept in the file


def spot(p):
    """A point as a pair of numbers, about a metre exact."""
    return round(p.x(), 5), round(p.y(), 5)


def both(a, b):
    return (a, b) if a <= b else (b, a)


class RoadTask(QgsTask):
    """Runs work(task) away from the main thread, then done(task) on it."""

    def __init__(self, title, work, done):
        # QGIS asks before it closes while a task is going on. Roads can be measured again, so no question for them
        super().__init__(title, QgsTask.CanCancel | getattr(QgsTask, "CancelWithoutPrompt", QgsTask.CanCancel))
        self.work, self.done = work, done
        self.result, self.problem = None, ""

    def stopped(self):
        """Asked every few milliseconds of work: lets a click go first, then says if the task must stop."""
        give_way()
        return self.isCanceled()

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
        task_over(self)
        self.done(self)


class Drives:
    def __init__(self, folder=None):
        folder = folder or os.path.join(QgsApplication.qgisSettingsDirPath(), "interference_toolkit")
        self.path = os.path.join(folder, FILE)
        self.task = None
        self.setup = None                     # the task that puts a road file in its place
        self.known = {}                       # stops -> their legs
        self.store = os.path.join(folder, "road_distances.json")
        self.pairs = None                     # (spot, spot) -> (km, hours), or None when there is no road
        self.stamp = None                     # the road file they belong to
        self.wanted = {}                      # pairs to look up, in this order
        self.learned_more = lambda: None      # called when distances were added
        self.held = {}                        # circles -> (km, hours) of the roads inside
        self.held_wanted = {}                 # circles to look at, in this order
        self.held_task = None
        self.measured = lambda: None          # called when they are there
        self.pair_task = None
        self.timer = QTimer()
        self.timer.setSingleShot(True)
        self.timer.timeout.connect(self.next_pairs)

    def settle(self, packed=PACKED):
        """Take the roads that came with the plugin, unless the ones that are here are as new."""
        if not os.path.isfile(packed):
            return
        try:
            new = about(packed)[0].get("release", "")
            try:
                old = check(self.path).get("release", "") if self.ready() else None
            except BadFile:
                old = None
            if old is None or old < new:
                self.take(packed, self.settled)
            else:
                os.remove(packed)             # it is in the way of nothing, but takes space
        except (BadFile, OSError) as e:
            self.settled("%s: %s" % (packed, e))

    def settled(self, text):
        QgsMessageLog.logMessage(text, "Interference Toolkit", Qgis.Info)
        if text == ADDED:
            try:
                os.remove(PACKED)
            except OSError:
                pass                          # the next start tries again

    # ---------- distances by road ----------
    def file_stamp(self):
        try:
            info = os.stat(self.path)
            return [info.st_size, int(info.st_mtime)]
        except OSError:
            return None

    def read_pairs(self):
        self.pairs, self.stamp = {}, self.file_stamp()
        if self.stamp is None:
            return
        try:
            with open(self.store, encoding="utf-8") as f:
                saved = json.load(f)
            if saved["roads"] == self.stamp:
                self.pairs = {((a, b), (c, d)): tuple(way) if way else None for a, b, c, d, way in saved["pairs"]}
        except (OSError, ValueError, KeyError, TypeError):
            self.pairs = {}                   # not there, or damaged: they are looked up again

    def save_pairs(self):
        last = list(self.pairs.items())[-MOST_PAIRS:]
        try:
            with open(self.store + ".part", "w", encoding="utf-8") as f:
                json.dump({"roads": self.stamp, "pairs": [[*a, *b, way] for (a, b), way in last]}, f)
            os.replace(self.store + ".part", self.store)
        except OSError:
            pass                              # only costs time at the next start

    def table(self, points, ask=True):
        """way(p, q) -> (km, hours) by road or None, for these points. None while a pair is not looked up yet:
        ask puts it in the queue, and learned_more() is called when it is there."""
        if not 1 < len(points) <= MOST_STOPS or not self.ready():
            return None
        if self.pairs is None:
            self.read_pairs()
        spots = sorted({spot(p) for p in points})
        missing = [(a, b) for i, a in enumerate(spots) for b in spots[i + 1:] if (a, b) not in self.pairs]
        if missing:
            if ask:
                self.want(missing)
            return None

        def way(p, q):
            a, b = spot(p), spot(q)
            return (0.0, 0.0) if a == b else self.pairs[both(a, b)]
        return way

    def want(self, pairs):
        for pair in pairs:
            self.wanted.setdefault(pair)
        if self.wanted and self.pair_task is None:
            self.timer.start(200)

    def next_pairs(self):
        if self.pair_task is not None or not self.wanted or self.setup is not None:      # the file is being replaced
            return
        batch = list(self.wanted)[:BATCH]

        def work(task):
            roads = Roads(self.path, task.stopped)
            out = {}
            try:
                for a, b in batch:
                    leg = roads.route((a, b))[0]
                    out[a, b] = (round(leg["km"], 2), round(leg["hours"], 3)) if leg["road"] else None
            finally:
                roads.close()
            return out

        def done(task):
            if task is not self.pair_task:
                return
            self.pair_task = None
            if task.result is None:           # the file can't be read. Play route says so, the estimates stay
                self.wanted.clear()
                return
            self.pairs.update(task.result)
            for pair in batch:
                self.wanted.pop(pair, None)
            if self.wanted:
                self.timer.start(0)
            else:                             # once for all of them, so the lists don't keep changing
                self.save_pairs()
                self.learned_more()
        self.pair_task = RoadTask("Looking up road distances", work, done)
        start_task(self.pair_task)

    # ---------- roads inside circles ----------
    def inside(self, circles):
        """(km, hours) of the public roads in these circles together, [(point, metres)]. None without roads or while they
        are not looked at yet. measured() is called when they are."""
        if not circles or not self.ready():
            return None
        key = tuple(sorted((*spot(p), round(m)) for p, m in circles))
        if key not in self.held:
            self.held_wanted.setdefault(key)
            QTimer.singleShot(200, self.next_held)
            return None
        return self.held[key]

    def next_held(self):
        if self.held_task is not None or not self.held_wanted or self.setup is not None:
            return
        batch = list(self.held_wanted)

        def work(task):
            roads = Roads(self.path, task.stopped)
            try:
                return {key: roads.inside(key) for key in batch}
            finally:
                roads.close()

        def done(task):
            if task is not self.held_task:
                return
            self.held_task = None
            for key in batch:
                self.held_wanted.pop(key, None)
            if len(self.held) > 2000:
                self.held.clear()
            # a file that can't be read: no numbers, and no second try before it changes
            self.held.update(task.result if task.result is not None else dict.fromkeys(batch))
            if self.held_wanted:
                self.next_held()
            self.measured()
        self.held_task = RoadTask("Measuring the roads in the circles", work, done)
        start_task(self.held_task)

    def forget_pairs(self):
        """Stop looking up, for example because the road file changes."""
        self.held_wanted.clear()
        self.held.clear()
        task, self.held_task = self.held_task, None
        if task is not None:
            task.cancel()
        self.timer.stop()
        self.wanted.clear()
        task, self.pair_task = self.pair_task, None
        if task is not None:
            task.cancel()

    # ---------- the roads on the pictures of a day ----------
    def around(self, areas, done):
        """done([the public roads of each area]) when they are read, or done(None) when that did not work."""
        def work(task):
            roads = Roads(self.path, task.stopped)
            try:
                return [roads.around(*a) for a in areas]
            finally:
                roads.close()
        self.start("Roads for the pictures", work, lambda task: done(task.result))

    # ---------- the route on the map ----------
    def ready(self):
        return os.path.isfile(self.path)

    def start(self, title, work, done):
        self.stop()

        def last(task):
            if task is self.task:             # else a newer one has taken its place
                self.task = None
                done(task)
        self.task = RoadTask(title, work, last)
        start_task(self.task)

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
                ". Straight lines: the roads are being prepared, try again in a moment" if self.setup is not None else \
                ". Straight lines: use Route > Add roads on the Visits page to follow the roads"
            self.show(spots, None)
            tell(title + hint)
        elif spots in self.known:
            self.found(title, spots, self.known[spots], tell)
        else:
            tell(title + ". Looking for the way...")

            def work(task):
                roads = Roads(self.path, task.stopped)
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
        tell("Adding the roads, this takes a moment...")
        self.stop_setup()
        self.forget_pairs()

        def done(task):
            if task is not self.setup:
                return
            self.setup = None
            self.known.clear()
            self.forget_pairs()               # what was asked for meanwhile, it is asked for again
            self.pairs = None
            self.learned_more()               # the lists ask for the distances
            self.measured()
            tell("The roads were not added. " + task.problem if task.problem else
                 "The roads were not added." if task.isCanceled() else ADDED)
        self.setup = RoadTask("Adding the roads", lambda task: install(source, self.path, task.stopped), done)
        start_task(self.setup)

    def stop_setup(self):
        task, self.setup = self.setup, None
        if task is not None:
            task.cancel()
