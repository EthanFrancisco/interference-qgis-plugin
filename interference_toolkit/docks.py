"""Keeps the toolkit's side panel in one tab group with the other right-hand panels."""
from qgis.PyQt.QtCore import QObject, Qt, QTimer
from qgis.PyQt.QtWidgets import QDockWidget

from .layer_cache import heavy
from .ui.motion import still

# Where the side panel goes:
#   'tab'   = share one tab group with the other right-hand panels
#   'float' = a free window you can drag next to the map
#   'dock'  = a plain dock, QGIS decides (can stack with other panels)
PANEL_MODE = 'tab'


def leave(dock):
    """A dock that was removed is deleted a moment later. Until then another plugin that restores the window of QGIS, as Data Plotly does
    when a project opens, would show it again. It finds docks by their name."""
    dock.setObjectName("")
    still(dock)


class DockManager(QObject):
    def __init__(self, iface):
        super().__init__()
        self.iface = iface
        self.main = iface.mainWindow()
        self.panels = []
        self.watched = {}        # dock -> connected slot
        self.timer = QTimer(self)
        self.timer.timeout.connect(self.watch)
        if PANEL_MODE == 'tab':
            self.timer.start(3000)

    # ---------- used by the tools ----------
    def add(self, panel):
        """Add a panel, hidden. QGIS shows it again by itself if it was open last time."""
        self.iface.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea, panel)
        panel.hide()
        self.panels.append(panel)
        self.watch()

    def remove(self, panel):
        if panel in self.panels:
            self.panels.remove(panel)
        self.forget(panel)
        self.iface.removeDockWidget(panel)
        leave(panel)
        panel.deleteLater()

    # ---------- placement ----------
    def docks(self):
        """Every dock of the main window. Without FindDirectChildrenOnly Qt looks through all of QGIS, thousands of
        widgets, and while a background task runs that stops QGIS for seconds. A name of "" would find only docks
        that have no name."""
        return self.main.findChildren(QDockWidget, options=Qt.FindChildOption.FindDirectChildrenOnly)

    def on_right(self, dock):
        return (not dock.isFloating()
                and self.main.dockWidgetArea(dock) == Qt.DockWidgetArea.RightDockWidgetArea)

    def place(self, panel):
        if PANEL_MODE == 'float':
            if not panel.isFloating():
                panel.setFloating(True)
                panel.resize(430, 680)
            return
        if PANEL_MODE != 'tab' or not self.on_right(panel):
            return
        if self.main.tabifiedDockWidgets(panel):
            return                            # already sharing a tab group
        for other in self.docks():
            if other is not panel and other.isVisible() and self.on_right(other):
                self.main.tabifyDockWidget(other, panel)
                panel.raise_()
                return

    def watch(self):
        """Hook every dock, so one that opens later joins the tabs instead of stacking."""
        if PANEL_MODE != 'tab' or heavy():    # a later turn will do
            return
        docks = self.docks()
        for dock in set(self.watched).difference(docks):    # deleted in the meantime
            self.forget(dock)
        for dock in docks:
            if dock in self.watched:
                continue

            def slot(visible, dock=dock):
                if visible:
                    QTimer.singleShot(150, lambda: self.join(dock))

            dock.visibilityChanged.connect(slot)
            self.watched[dock] = slot

    def join(self, dock):
        try:
            if not dock.isVisible() or not self.on_right(dock):
                return
            for panel in self.panels:
                if panel is dock or not panel.isVisible() or not self.on_right(panel):
                    continue
                if dock in self.main.tabifiedDockWidgets(panel):
                    return
                self.main.tabifyDockWidget(panel, dock)
                dock.raise_()
                return
        except RuntimeError:
            pass                              # the panel was deleted in the meantime

    def forget(self, dock):
        slot = self.watched.pop(dock, None)
        if slot is not None:
            try:
                dock.visibilityChanged.disconnect(slot)
            except (TypeError, RuntimeError):
                pass

    def unload(self):
        self.timer.stop()
        for panel in list(self.panels):
            self.remove(panel)
        for dock in list(self.watched):
            self.forget(dock)
