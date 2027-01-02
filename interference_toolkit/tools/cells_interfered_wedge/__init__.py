"""Cells Interfered Wedge: the animated window (Ctrl+Alt+W) and the Wedges page of the side panel."""
import datetime
import json
import os

from qgis.core import QgsProject, QgsSettings
from qgis.PyQt.QtCore import QEventLoop, QTimer
from qgis.PyQt.QtWidgets import QAction, QApplication

from ...layer_cache import LAYERS, let_go
from ...ui.motion import still
from ...ui.next_step import note_run
from ...weeks import set_week
from . import core, layers

SHORTCUT = "Ctrl+Alt+W"


class CellsInterferedWedgeTool:
    name = "Cells Interfered Wedge"

    def __init__(self, host):
        self.host = host
        self.window = None

    def load(self):
        from .page import WedgePage, read_wedges
        core.set_plaid(QgsSettings().value("InterferenceToolkit/plaid_column", ""))
        self.read_wedges = read_wedges
        from .window import make_icon
        self.page = WedgePage(self)
        self.host.panel.add_page("cells_interfered_wedge", self.page, make_icon(), "Wedges", self.name)
        action = QAction(make_icon(), self.name, self.host.iface.mainWindow())
        action.setToolTip("Open the Cells Interfered Wedge block diagram")
        action.triggered.connect(self.show)
        QgsProject.instance().cleared.connect(self.project_closed)
        self.action = self.host.add_action(action, SHORTCUT)

    def show(self, *args):
        from .window import WedgeWindow
        if self.window is None:
            self.window = WedgeWindow()
            self.window.territory = self.host.territory
            self.window.keep_in = os.path.dirname(self.host.history.path)
            self.window.on_done = self.run_done
            self.window.on_panel = self.open_page
            self.window.on_help = self.open_help
            self.window.on_sources = self.new_sources
        self.name_sources()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()
        self.window.territory_changed()       # the choice may have changed while it was closed

    def new_sources(self, *args):
        """The third file, beside the weekly file and the masterlist. It needs no run."""
        sites = self.host.tool("site_circles")
        if sites is not None:
            sites.panel.new_sources()
            self.window.status.setText(sites.panel.status.text())
            self.name_sources()

    def name_sources(self):
        """Which file the sources come from, on its button."""
        sites = self.host.tool("site_circles")
        layer = sites.panel.sources_layer() if sites is not None else None
        chip = self.window.c_sources
        chip.set_path(str(layer.customProperty("sources_file") or layer.name()) if layer is not None else "")
        chip.setToolTip("The known sources. Click to choose a newer file: it takes the place of the old one")

    def open_page(self, *args):
        self.host.panel.open("cells_interfered_wedge")
        self.host.iface.mainWindow().activateWindow()

    def open_help(self):
        self.host.help.open("cells_interfered_wedge")
        self.host.iface.mainWindow().activateWindow()

    def run_done(self, layer, weekly, master, out_dir, stamp):
        """A run has finished: the other tools get its results without anyone picking them."""
        self.host.territory.apply()
        sites = self.host.tool("site_circles")
        if sites is not None and layer is not None:
            sites.use_wedges(layer)
        if layer is not None:                 # now, because reading goes slowly once the search has begun
            LAYERS.read(layer, "wedges", self.read_wedges, self.breath)
        self.page.refresh()                   # also when it is closed, so it opens at once
        self.breath()
        history = self.host.history
        QgsSettings().setValue("InterferenceToolkit/master_columns", json.dumps(master.headers))      # to choose the PLAID from
        master_sign = core.file_sign(str(QgsSettings().value("CellsInterferedWedge/master", "")))
        layer_id = layer.id() if layer is not None else ""

        read = []

        def prepare():                        # runs in the background: with 200,000 cells this takes a while
            try:
                history.save_names(core.read_sites(master), master_sign)
            except Exception as e:            # only the day plan needs them, and it reads them itself then
                print("Interference Toolkit could not keep the names of the sites: %s" % e)
            cells, info = core.cell_levels(weekly, master)
            let_go(weekly.rows)               # the search takes most of the time and does not need the files
            let_go(master.rows)
            # without dates in the file, the week of the run is the best guess
            week = info["week"] or core.week_name(datetime.date.today())
            problem = ""
            read.append(core.what_was_read(info))
            if not info["week"]:
                read.append(" The file has no dates in its headers, so it is saved as %s, the week of today." % week)
            self.host.territory.unknown = info["no_territory"]
            self.host.territory.no_province = info["no_province"]
            try:
                read.append(history.news(week, cells))
            except Exception as e:            # only a remark, the week is saved without it
                print("Interference Toolkit could not compare the files: %s" % e)
            try:
                history.save(week, cells, info["dates"])
            except Exception as e:            # the search can go on without it
                problem = "Could not save this week to the history: %s" % e
            return cells, week, bool(info["levels"]), problem

        finder = self.host.tool("source_finder")
        if finder is not None:
            finder.start(prepare, out_dir, stamp, lambda week: self.week_known(layer_id, week, "".join(read), stamp))

    def breath(self):
        """Let the windows draw between two steps of a run."""
        QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
        return True

    def week_known(self, layer_id, week, read, stamp):
        """The week of a run is saved, so the list can show the impact of its sites."""
        if week:
            note_run(week)                    # the line at the top goes on to the next step
        layer = QgsProject.instance().mapLayer(layer_id)
        if layer is not None and week and layer.customProperty(layers.STAMP) == stamp:      # not a newer run in the same layer
            set_week(layer, layers.WEEK, week)
            layer.setCustomProperty(layers.READ, read)
            if self.page.isVisible():
                self.page.refresh()

    def territory_changed(self):
        if self.page.isVisible():
            self.page.refresh()
        QTimer.singleShot(30, self.window_follows)    # after the panel, so the click itself is quick

    def window_follows(self):
        if self.window is not None:
            self.window.territory_changed()

    def project_closed(self, *args):
        """The project of a run that is still going was closed, maybe with QGIS itself. Its wedges have no place to go."""
        if self.window is not None and self.window.busy:
            self.window.cancel_flag = True

    def unload(self):
        try:
            QgsProject.instance().cleared.disconnect(self.project_closed)
        except (TypeError, RuntimeError):
            pass
        if self.window is not None:
            self.window.cancel_flag = True    # stops a run that is still going
            self.window.close()
            still(self.window)
            self.window.deleteLater()
            self.window = None
        self.action.deleteLater()


TOOL = CellsInterferedWedgeTool
