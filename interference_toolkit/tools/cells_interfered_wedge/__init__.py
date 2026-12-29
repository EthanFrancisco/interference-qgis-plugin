"""Cells Interfered Wedge: opens its own window (Ctrl+Alt+W)."""
from qgis.PyQt.QtWidgets import QAction

SHORTCUT = "Ctrl+Alt+W"


class CellsInterferedWedgeTool:
    name = "Cells Interfered Wedge"

    def __init__(self, host):
        self.host = host
        self.window = None

    def load(self):
        from .window import make_icon
        action = QAction(make_icon(), self.name, self.host.iface.mainWindow())
        action.setToolTip("Open Cells Interfered Wedge")
        action.triggered.connect(self.show)
        self.action = self.host.add_action(action, SHORTCUT)

    def show(self, *args):
        from .window import WedgeWindow
        if self.window is None:
            self.window = WedgeWindow()
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def unload(self):
        if self.window is not None:
            self.window.cancel_flag = True    # stops a run that is still going
            self.window.close()
            self.window.deleteLater()
            self.window = None
        self.action.deleteLater()


TOOL = CellsInterferedWedgeTool
