"""One line at the top of the side panel that says what comes next in the week, and goes there with a click."""
from qgis.core import QgsProject, QgsSettings
from qgis.PyQt.QtCore import QDate, QLocale, QTimer
from qgis.PyQt.QtWidgets import QPushButton, QSizePolicy

from ..layer_cache import Slices
from .widgets import counted

SHOW = "InterferenceToolkit/next_step"
RUN = "InterferenceToolkit/last_run"           # the week of the last run, and the week in which it was run
MISSED_DAYS = 28                  # an older circle is history, not work that waits


def week_name(day):
    week, year = day.weekNumber()
    return "%dWK%02d" % (year, week)


def short(day):
    return QLocale(QLocale.Language.English).toString(day, "ddd d MMM")


def note_run(week, today=None):
    """A run is finished and its week is saved. week = of the file, like 2026WK52."""
    QgsSettings().setValue(RUN, "%s %s" % (week, week_name(today or QDate.currentDate())))


def run_this_week(today, saved):
    """Was the newest saved week run in this week? Then its newer file is most likely not there yet."""
    week, _, when = str(QgsSettings().value(RUN, "") or "").partition(" ")
    return bool(saved) and week >= saved and when == week_name(today)


def choose(today, saved, circles, ran=False):
    """What comes next: (text, where a click goes, the whole week in words).

    saved = the newest saved week, like 2026WK52, or ''. circles = [(day, visit)] of the project.
    ran = the newest saved week was run in this week, so that step is done, also when it is an older week.
    """
    open_ = [d for d, visit in circles if visit != "Visited"]
    now = sum(1 for d in open_ if d == today)
    missed = sum(1 for d in open_ if 0 < d.daysTo(today) <= MISSED_DAYS)
    due = week_name(today.addDays(-7))
    # like the plan board: on a weekend the next week counts
    monday = today.addDays(1 - today.dayOfWeek() + (7 if today.dayOfWeek() > 5 else 0))
    plan = week_name(monday)
    planned = sum(1 for d, _ in circles if 0 <= monday.daysTo(d) < 7)
    ahead = min((d for d in open_ if d > today), key=lambda d: d.toJulianDay(), default=None)
    steps = [
        "Newest saved week: %s%s" % (saved or "none yet", ". Run %s when you have it" % due if saved and saved < due else ""),
        "Today: %s" % (counted(now, "stop") if now else "nothing planned"),
        "Past their date and not marked Visited: %s" % (counted(missed, "circle") if missed else "none"),
        "Planned for %s: %s" % (plan, counted(planned, "circle") if planned else "nothing yet"),
    ]
    tip = "Click to go there.\n\n" + "\n".join(steps)
    if not saved:
        return "Start here: run the wedges with a weekly file", "wedges", tip
    if now:
        return "Today: %s. Open the schedule" % counted(now, "stop"), "schedule", tip
    if missed:
        return "%s to mark Visited or to plan again" % counted(missed, "circle"), "schedule", tip
    if saved < due and not ran:
        return "%s is saved. Run %s when you have it" % (saved, due), "wedges", tip
    if not planned:
        return "Nothing planned for %s yet. Open the plan board" % plan, "board", tip
    if ahead is not None:
        n = sum(1 for d in open_ if d == ahead)
        return "Next: %s on %s" % (counted(n, "stop"), short(ahead)), "schedule", tip
    return "All circles are visited. Results are in Proof of fix", "proof", tip


class NextStep(QPushButton):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setObjectName("next")
        self.setFlat(True)
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)      # a long text never widens the panel
        self.target = ""
        self.clicked.connect(self.go)
        self.work = Slices(self)
        self.later = QTimer(self)
        self.later.setSingleShot(True)
        self.later.timeout.connect(self.refresh)
        project = QgsProject.instance()
        self.links = [(s, self.soon) for s in (project.layersAdded, project.layersRemoved, project.readProject, project.cleared)]
        for signal, slot in self.links:
            signal.connect(slot)
        self.setVisible(self.wanted())

    @staticmethod
    def wanted():
        return QgsSettings().value(SHOW, True, type=bool)

    def set_wanted(self, on):
        QgsSettings().setValue(SHOW, bool(on))
        self.setVisible(bool(on))
        self.soon()

    def soon(self, *args):
        """Something changed. Look again once it is quiet."""
        self.later.start(400)

    def showEvent(self, event):
        self.soon()                           # it can be another day by now
        super().showEvent(event)

    def refresh(self):
        self.host.new_day()
        if not self.isVisible() or not self.host.when_ready("timeline", self.refresh):
            return
        self.work.start(self.read(), self.show_step)

    def read(self):
        """The days and visits of the circles, one circle at a time: each is a look in a file."""
        from ..tools.site_circles import site_circles as sc
        found = []
        for layer_id in [layer.id() for layer in sc.circle_layers()]:
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer is not None:             # not removed since the last turn
                day = sc.circle_day(layer)
                if day.isValid():
                    found.append((day, str(layer.customProperty("visit_status") or "Planned")))
            yield
        return found

    def show_step(self, circles):
        weeks = self.host.history.timeline() if self.host.history.ready("timeline") else []
        today, saved = QDate.currentDate(), weeks[-1]["week"] if weeks else ""
        text, self.target, tip = choose(today, saved, circles, run_this_week(today, saved))
        self.setText(text + "  \u203a")
        self.setToolTip(tip)

    def go(self, *args):
        host, target = self.host, self.target
        if target == "wedges" and host.tool("cells_interfered_wedge") is not None:
            host.tool("cells_interfered_wedge").show()
        elif target == "board" and host.tool("week_plan") is not None:
            host.tool("week_plan").open()
        elif target == "proof" and host.tool("week_memory") is not None:
            host.panel.open("week_memory")
            host.tool("week_memory").page.tabs.setCurrentIndex(1)
        elif target and host.tool("site_circles") is not None:
            host.panel.open("site_circles")
            host.tool("site_circles").panel.tabs.setCurrentIndex(2)

    def close_down(self):
        self.later.stop()
        self.work.stop()
        for signal, slot in self.links:
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.links = []
