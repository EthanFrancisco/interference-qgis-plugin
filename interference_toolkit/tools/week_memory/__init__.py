"""Week memory: what changed between the saved weekly runs, and whether a visit helped."""
import os
import traceback

from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsProject, QgsSettings, QgsTask
from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPixmap
from qgis.PyQt.QtWidgets import QAction, QFileDialog, QMessageBox

from ...layer_cache import heavy_end, heavy_start, let_go
from ...ui.widgets import counted
from ...workbook import KINDS

SHORTCUT = "Ctrl+Alt+K"


def make_icon():
    """Four weeks as bars, going down to a green one."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for i, (height, color) in enumerate(((52, "#e53935"), (42, "#e53935"), (28, "#fb8c00"), (14, "#43a047"))):
        p.setBrush(QColor(color))
        p.drawRoundedRect(QRectF(5 + i * 14, 58 - height, 11, height), 3, 3)
    p.end()
    return QIcon(pm)


class Cancelled(Exception):
    pass



class ImportTask(QgsTask):
    """Reads older weekly files into the history, away from the main thread."""

    def __init__(self, files, master, history, done, master_sheet=None, kept=None):
        super().__init__("Adding older weeks", QgsTask.CanCancel)
        self.kept = kept                      # the rows of the last masterlist that was a workbook
        self.master_sheet = master_sheet      # the one that was chosen for the last run, if the masterlist has more
        self.files, self.master, self.history, self.done = files, master, history, done
        self.saved, self.skipped, self.error = [], [], ""

    def run(self):
        from ..cells_interfered_wedge import core
        col = core.DEFAULT_COLS

        def tick(*args):
            if self.isCanceled():
                raise Cancelled()

        try:
            master = core.read_table(self.master, None, [col["m_lat"], col["m_lon"], col["m_coverage"]], tick, col.values(), self.master_sheet, self.kept)
            for n, path in enumerate(self.files):
                self.setProgress(100.0 * n / len(self.files))
                file, wanted, sizes = os.path.basename(path), [col["w_cell"], col["w_days"]], {}
                try:                          # a workbook can hold several weeks, one on each sheet
                    sheets = list(core.sheets_that_fit(path, wanted, tick) or [None])
                except Cancelled:
                    raise
                except Exception as e:
                    self.skipped.append("%s (%s)" % (file, str(e).rstrip(".")))
                    continue
                for sheet in sheets:
                    name = "%s, sheet %s" % (file, sheet) if len(sheets) > 1 else file
                    try:
                        weekly = core.read_table(path, None, wanted, tick, sheet=sheet)
                        core.check_files(weekly, master, col)
                        cells, info = core.cell_levels(weekly, master)
                    except Cancelled:
                        raise
                    except Exception as e:    # one wrong file must not stop the others
                        self.skipped.append("%s (%s)" % (name, str(e).rstrip(".")))
                        continue
                    let_go(weekly.rows)
                    tick()
                    week = info["week"]
                    if not cells:
                        self.skipped.append(name + " (no cells found)")
                    elif not week:
                        self.skipped.append(name + " (no dates in its headers, so its week is not known)")
                    elif len(cells) <= sizes.get(week, 0):      # a copy with only some of the rows
                        self.skipped.append("%s (another sheet has more cells of %s)" % (name, week))
                    else:
                        sizes[week] = len(cells)
                        self.history.save(week, cells, info["dates"])
                        self.saved.append(week)
                    let_go(cells)
            let_go(master.rows)
            return True
        except Cancelled:
            return False
        except Exception as e:
            self.error = str(e)
            QgsMessageLog.logMessage(traceback.format_exc(), "Interference Toolkit", Qgis.Critical)
            return False

    def finished(self, ok):
        heavy_end()
        self.done(self)


class RemoveTask(QgsTask):
    """Takes one week out of the history. A big week takes a moment, so not on the main thread."""

    def __init__(self, week, history, done):
        super().__init__("Removing a saved week")
        self.week, self.history, self.done = week, history, done
        self.error = ""

    def run(self):
        try:
            self.history.remove(self.week)
            return True
        except Exception as e:
            self.error = str(e)
            QgsMessageLog.logMessage(traceback.format_exc(), "Interference Toolkit", Qgis.Critical)
            return False

    def finished(self, ok):
        self.done(self)


class WeekMemoryTool:
    name = "Week Memory"

    def __init__(self, host):
        self.host = host
        self.task = None

    def load(self):
        from .page import WeeksPage
        icon = make_icon()
        self.page = WeeksPage(self, icon)
        self.host.panel.add_page("week_memory", self.page, icon, "Weeks", self.name)
        self.action = QAction(icon, self.name, self.host.iface.mainWindow())
        self.action.setToolTip("Show or hide the Weeks page")
        self.action.triggered.connect(self.toggle)
        self.host.add_action(self.action, SHORTCUT)
        project = QgsProject.instance()
        self.links = [(project.readProject, self.page.project_changed), (project.cleared, self.page.project_closed),
                      (project.layersAdded, self.page.layers_added)]
        for signal, slot in self.links:
            signal.connect(slot)

    def toggle(self, *args):
        self.host.panel.toggle("week_memory")

    def week_saved(self):
        """A run was added to the history."""
        self.page.reload()

    def territory_changed(self):
        self.page.territory_changed()

    # ---------- older weeks ----------
    def add_weeks(self, *args):
        settings = QgsSettings()
        scope = "CellsInterferedWedge/"       # the files of the last wedge run
        folder = os.path.dirname(str(settings.value(scope + "weekly", "")))
        files = QFileDialog.getOpenFileNames(self.page, "Choose older weekly files", folder, KINDS)[0]
        if not files:
            return
        master = str(settings.value(scope + "master", ""))
        if not os.path.isfile(master):
            master = QFileDialog.getOpenFileName(self.page, "Choose the masterlist", folder, KINDS)[0]
            if not master:
                return
        self.import_files(files, master)

    def import_files(self, files, master):
        if self.task is not None:
            self.busy()
            return
        from ..cells_interfered_wedge.window import chosen_sheet, kept_file
        self.page.shell.progress.start("Adding %s. You can keep working." % counted(len(files), "weekly file"), 100)
        self.task = ImportTask(files, master, self.host.history, self.import_done, chosen_sheet("master", master),
                               kept_file(os.path.dirname(self.host.history.path), "master"))
        self.task.progressChanged.connect(lambda v: self.page.shell.progress.bar.setValue(int(v)))
        heavy_start()                         # until the task has finished
        QgsApplication.taskManager().addTask(self.task)

    def busy(self):
        self.page.note.setText("Please wait until the saved weeks are updated, then try again.")
        self.page.note.show()

    # ---------- a week saved by mistake ----------
    def remove_week(self, *args):
        """Asks first, then forgets the week that the page shows."""
        self.page.play.setChecked(False)
        week = self.page.week()
        if week is None:
            return
        if self.task is not None:
            self.busy()
            return
        name, sites = week["week"], format(week["sites"], ",")
        yes, no = QMessageBox.StandardButton.Yes, QMessageBox.StandardButton.Cancel
        if QMessageBox.question(
                self.page, "Remove a saved week",
                "Remove %s (%s sites) from the saved weeks?\n\nThe other weeks are compared again without it. Your "
                "weekly files, wedge layers and circles stay as they are. To bring the week back, add its weekly file "
                "again." % (name, sites), yes | no, no) != yes:
            return
        if self.task is not None:             # something began while the question was open
            self.busy()
            return
        self.task = RemoveTask(name, self.host.history, self.remove_done)
        self.page.remove_button.setEnabled(False)
        QgsApplication.taskManager().addTask(self.task)

    def remove_done(self, task):
        if task is not self.task:
            return
        self.task = None
        self.page.remove_button.setEnabled(True)
        if task.error:
            text = "%s could not be removed, nothing was changed: %s" % (task.week, task.error)
        else:
            text = "Removed: %s." % task.week
            self.page.stay = self.page.slider.value()
            self.host.week_saved()            # every page reads the history again
        self.page.note.setText(text)
        self.page.note.show()

    def cancel(self, *args):
        if isinstance(self.task, ImportTask):
            self.task.cancel()

    def import_done(self, task):
        if task is not self.task:
            return
        self.task = None
        self.page.shell.progress.finish()
        self.host.week_saved()
        parts = ["Added: " + ", ".join(sorted(set(task.saved))) if task.saved else "No week was added"]
        if task.skipped:
            parts.append("Left out: " + "; ".join(task.skipped))
        if task.error:
            parts.append("Stopped: " + task.error)
        self.page.note.setText(" ".join(p if p.endswith(".") else p + "." for p in parts))
        self.page.note.show()

    def unload(self):
        self.cancel()
        self.task = None
        self.page.timer.stop()
        self.page.points.stop()
        self.page.proof.stop()
        for signal, slot in self.links:
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.action.deleteLater()


TOOL = WeekMemoryTool
