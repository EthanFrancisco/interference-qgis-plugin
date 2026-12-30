"""Plan my week: a board under the map with a column for each day. Fill it with one click, drag to adjust."""
from qgis.core import QgsProject
from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPixmap
from qgis.PyQt.QtWidgets import QAction

SHORTCUT = "Ctrl+Alt+B"


def make_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    for x, blocks in ((5, ((8, 16), (28, 12))), (25, ((8, 10), (22, 20), (46, 10))), (45, ((8, 24),))):
        p.setBrush(QColor(120, 144, 156, 90))
        p.drawRoundedRect(QRectF(x - 2, 4, 18, 56), 4, 4)
        for n, (y, h) in enumerate(blocks):
            p.setBrush(QColor(("#558b2f", "#fb8c00", "#4c9be8")[(n + x) % 3]))
            p.drawRoundedRect(QRectF(x, y, 14, h), 3, 3)
    p.end()
    return QIcon(pm)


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
        self.host.iface.removeDockWidget(self.board)
        self.board.deleteLater()
        self.action.deleteLater()


TOOL = WeekPlanTool
