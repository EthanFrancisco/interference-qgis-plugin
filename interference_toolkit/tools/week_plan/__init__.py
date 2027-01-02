"""Plan my week: a board under the map with a column for each day. Fill it with one click, drag to adjust."""
from qgis.core import QgsProject
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import QAction

from ...icons import tool_icon
from ...ui.motion import still

SHORTCUT = "Ctrl+Alt+B"


def make_icon():
    return tool_icon("week_plan")


class WeekPlanTool:
    name = "Plan My Week"

    def __init__(self, host):
        self.host = host

    def load(self):
        from .board import Board
        main = self.host.iface.mainWindow()
        self.board = Board(self)
        self.host.iface.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, self.board)
        self.board.hide()
        sites = self.host.tool("site_circles").panel
        for combo in (sites.combo, sites.src_combo, sites.int_combo):
            combo.currentIndexChanged.connect(self.board.changed)
        self.action = QAction(make_icon(), self.name, main)
        self.action.setToolTip("Show or hide the plan board under the map")
        self.action.triggered.connect(self.toggle)
        self.host.add_action(self.action, SHORTCUT)
        QgsProject.instance().readProject.connect(self.board.project_changed)
        QgsProject.instance().cleared.connect(self.board.project_changed)

    def toggle(self, *args):
        if self.board.isVisible():
            self.board.hide()
        else:
            self.open()

    def open(self, *args):
        self.board.show()
        self.board.raise_()

    def week_saved(self):
        self.board.changed()

    def territory_changed(self):
        self.board.changed()

    def unload(self):
        for signal in (QgsProject.instance().readProject, QgsProject.instance().cleared):
            try:
                signal.disconnect(self.board.project_changed)
            except (TypeError, RuntimeError):
                pass
        self.board.close_down()
        still(self.board)
        self.host.iface.removeDockWidget(self.board)
        self.board.deleteLater()
        self.action.deleteLater()


TOOL = WeekPlanTool
