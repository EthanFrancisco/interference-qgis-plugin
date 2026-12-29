"""Cells Interfered Wedge: the animated window (Ctrl+Alt+W) and the Wedges page of the side panel."""
from qgis.PyQt.QtWidgets import QAction

SHORTCUT = "Ctrl+Alt+W"


class CellsInterferedWedgeTool:
    name = "Cells Interfered Wedge"

    def __init__(self, host):
        self.host = host
        self.window = None

    def load(self):
        from .page import WedgePage
        from .window import make_icon
        self.page = WedgePage(self)
        self.host.panel.add_page("cells_interfered_wedge", self.page, make_icon(), "Wedges", self.name)
        action = QAction(make_icon(), self.name, self.host.iface.mainWindow())
        action.setToolTip("Open the Cells Interfered Wedge block diagram")
        action.triggered.connect(self.show)
        self.action = self.host.add_action(action, SHORTCUT)

    def show(self, *args):
        from .window import WedgeWindow
        if self.window is None:
            self.window = WedgeWindow()
            self.window.on_done = self.run_done
            self.window.on_panel = self.open_page
        self.window.show()
        self.window.raise_()
        self.window.activateWindow()

    def open_page(self, *args):
        self.host.panel.open("cells_interfered_wedge")
        self.host.iface.mainWindow().activateWindow()

    def run_done(self, layer):
        """A run has finished: Site Circles gets the new wedges without anyone picking them."""
        sites = self.host.tool("site_circles")
        if sites is not None and layer is not None:
            sites.use_wedges(layer)
        self.page.refresh()

    def unload(self):
        if self.window is not None:
            self.window.cancel_flag = True    # stops a run that is still going
            self.window.close()
            self.window.deleteLater()
            self.window = None
        self.action.deleteLater()


TOOL = CellsInterferedWedgeTool
