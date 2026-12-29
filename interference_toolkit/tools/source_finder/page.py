"""The Locate page of the side panel: the likely sources of the last run, best first."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QMenu, QPushButton, QTreeWidget,
                                 QTreeWidgetItem, QVBoxLayout, QWidget)

from ...ui import motion
from ...ui.widgets import PanelShell, StackBar, row
from . import layers


class LocatePage(QWidget):
    def __init__(self, tool, icon):
        super().__init__()
        self.tool, self.host = tool, tool.host
        self.week, self.found = "", []
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.bar = StackBar()
        lay.addWidget(self.bar)
        self.weak = QCheckBox("Show weak guesses too")
        self.weak.toggled.connect(self.fill)
        lay.addWidget(self.weak)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["#", "Rating", "Cells", "Sites", "Near", "Band"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SingleSelection)
        self.tree.setMinimumHeight(150)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.tree.itemClicked.connect(self.zoom)
        lay.addWidget(self.tree, 1)
        self.run_button = QPushButton("Choose files and run")
        self.run_button.setObjectName("primary")
        self.run_button.setToolTip("Opens the wedge block diagram. The search starts when its run is done")
        self.run_button.clicked.connect(self.open_wedges)
        lay.addWidget(self.run_button)
        self.plan_button = QPushButton("Plan this source")
        self.plan_button.setObjectName("primary")
        self.plan_button.setToolTip("Add a circle around the likely source, on the date set in Site Circles")
        self.plan_button.clicked.connect(self.plan)
        self.sites_button = QPushButton("Find its sites")
        self.sites_button.setToolTip("Search for the sites this source explains")
        self.sites_button.clicked.connect(self.find)
        lay.addLayout(row(self.plan_button, self.sites_button))
        self.shell = PanelShell(box, icon, "Source Finder", "where interference starts", "likely sources")
        self.shell.progress.button.clicked.connect(tool.cancel)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.shell)
        self.refresh()

    def refresh(self, *args):
        self.week, self.found = layers.current()
        counts = {k: sum(1 for s in self.found if s["rating"] == k) for k in ("Strong", "Fair", "Weak")}
        self.shell.header.set_count(counts["Strong"] + counts["Fair"])
        self.bar.set_parts([(k, counts[k], layers.COLORS[k]) for k in ("Strong", "Fair", "Weak")])
        self.weak.setVisible(counts["Weak"] > 0)
        self.run_button.setVisible(not self.found)
        self.plan_button.setVisible(bool(self.found))
        self.sites_button.setVisible(bool(self.found))
        if self.found:
            self.status.setText("%s: strong and fair spots are worth a drive test. Check them on the map first." % self.week)
        else:
            self.status.setText("No likely sources yet. Choose the weekly and masterlist files and press Run. "
                                "The search starts by itself when the wedges are done.")
        self.fill()

    def fill(self, *args):
        self.tree.clear()
        for s in self.found:
            if s["rating"] == "Weak" and not self.weak.isChecked():
                continue
            item = QTreeWidgetItem([str(s["rank"]), s["rating"], str(s["cells"]), str(len(s["sites"])),
                                    s["sites"][0] if s["sites"] else "", s["bands"]])
            item.setData(0, Qt.UserRole, s["rank"])
            item.setToolTip(4, ", ".join(s["sites"]))
            item.setData(1, Qt.DecorationRole, QColor(layers.COLORS[s["rating"]]))
            for c in (2, 3):
                item.setTextAlignment(c, Qt.AlignRight | Qt.AlignVCenter)
            self.tree.addTopLevelItem(item)
        for c in range(6):
            self.tree.resizeColumnToContents(c)
        if self.found and not self.tree.topLevelItemCount():
            self.status.setText("%s: only weak guesses, too few cells point to one place. "
                                "Tick the box to see them." % self.week)

    def open_wedges(self, *args):
        tool = self.host.tool("cells_interfered_wedge")
        if tool is not None:
            tool.show()

    def chosen(self):
        item = self.tree.currentItem()
        if item is None:
            self.status.setText("Select a source in the list first.")
            return None
        return next((s for s in self.found if s["rank"] == item.data(0, Qt.UserRole)), None)

    def zoom(self, *args):
        s = self.chosen()
        if s is None:
            return
        sites = self.tool.places(s["sites"])
        motion.zoom_to([s["place"]] + sites, 0.006)
        motion.play(motion.LockOn(motion.to_map([s["place"]], motion.WGS)[0], layers.COLORS["Strong"]), 0.15)
        if sites:
            motion.play(motion.Pulses(motion.to_map(sites, motion.WGS), motion.ORANGE), 0.5)

    def plan(self, *args):
        s = self.chosen()
        tool = self.host.tool("site_circles")
        if s is not None and tool is not None:
            # the place is part of the name, so the circle of another week is never replaced by accident
            tool.plan_spot("Source near %s (%.4f, %.4f)" % (s["sites"][0] if s["sites"] else "?", s["place"].y(), s["place"].x()),
                           s["place"])

    def find(self, *args):
        s = self.chosen()
        search, tool = self.host.tool("search_group"), self.host.tool("site_circles")
        if s is not None and search is not None:
            search.find(s["sites"], tool.site_layer() if tool is not None else None)

    def menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        self.tree.setCurrentItem(item)
        menu = QMenu(self)
        menu.addAction("Zoom to source", self.zoom)
        menu.addAction("Plan this source", self.plan)
        menu.addAction("Find its sites", self.find)
        menu.exec_(self.tree.viewport().mapToGlobal(pos))
