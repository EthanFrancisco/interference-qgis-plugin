"""Keeps the toolkit's side panels in one tab group with the other right-hand panels."""
from qgis.PyQt.QtCore import QObject, Qt, QTimer
from qgis.PyQt.QtWidgets import QDockWidget

# Where the side panels go:
#   'tab'   = share one tab group with the other right-hand panels
#   'float' = free windows you can drag next to the map
#   'dock'  = plain docks, QGIS decides (can stack with other panels)
PANEL_MODE = 'tab'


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
        self.iface.addDockWidget(Qt.RightDockWidgetArea, panel)
        panel.hide()
        self.panels.append(panel)
        self.watch()

    def remove(self, panel):
        if panel in self.panels:
            self.panels.remove(panel)
        self.forget(panel)
        self.iface.removeDockWidget(panel)
        panel.deleteLater()

    def toggle(self, panel):
        """Show, bring to the front or hide. Returns True when the panel is now in front."""
        # a panel hidden behind another tab has no visible region
        if panel.isVisible() and not panel.visibleRegion().isEmpty():
            panel.hide()
            return False
        panel.show()
        self.place(panel)
        panel.raise_()
        return True

    # ---------- placement ----------
    def on_right(self, dock):
        return (not dock.isFloating()
                and self.main.dockWidgetArea(dock) == Qt.RightDockWidgetArea)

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
        for other in self.main.findChildren(QDockWidget):
            if other is not panel and other.isVisible() and self.on_right(other):
                self.main.tabifyDockWidget(other, panel)
                panel.raise_()
                return

    def watch(self):
        """Hook every dock, so one that opens later joins the tabs instead of stacking."""
        if PANEL_MODE != 'tab':
            return
        for dock in self.main.findChildren(QDockWidget):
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
