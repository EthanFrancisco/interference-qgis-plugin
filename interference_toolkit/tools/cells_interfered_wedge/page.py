"""The Wedges page of the side panel: the sites of the newest wedge layer, worst first, ready to be planned."""
from qgis.core import QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QTreeWidget,
                                 QTreeWidgetItem, QVBoxLayout, QWidget)
from qgis.utils import iface

from ...ui import motion
from ...ui.widgets import PanelShell, StackBar, row
from . import core, layers
from .window import make_icon

# all wedges are red on the map, so the counts are only shades of it
BEAMS = ((core.BEAM_STD, "#ef5350"), (core.BEAM_TWIN, "#ffab91"), (core.BEAM_QUAD, "#ef9a9a"))


def newest_wedges():
    """The wedge layer of the last run that is still in the project."""
    found = [lyr for lyr in QgsProject.instance().mapLayers().values()
             if isinstance(lyr, QgsVectorLayer) and lyr.customProperty(layers.TAG) == "1"
             and lyr.isSpatial() and lyr.fields().indexOf("bcf_name") >= 0]
    return max(found, key=lambda lyr: str(lyr.customProperty(layers.STAMP, "")), default=None)


class SiteItem(QTreeWidgetItem):
    """Sorts the number columns as numbers."""

    def __lt__(self, other):
        c = self.treeWidget().sortColumn()
        if c in (1, 2):
            return int(self.text(c)) < int(other.text(c))
        return self.text(c).lower() < other.text(c).lower()


class WedgePage(QWidget):
    def __init__(self, tool):
        super().__init__()
        self.tool, self.host = tool, tool.host
        self.recs = {}                        # BCF name -> its wedges
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        open_button = QPushButton("Open block diagram")
        open_button.setObjectName("primary")
        open_button.setToolTip("Choose the files, run and watch every step")
        open_button.clicked.connect(tool.show)
        lay.addWidget(open_button)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.bar = StackBar()                 # wedges by beam type
        lay.addWidget(self.bar)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter sites...")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        lay.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Site", "Cells", "Max days", "Planned"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.ExtendedSelection)
        self.tree.setMinimumHeight(150)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(1, Qt.DescendingOrder)
        self.tree.setContextMenuPolicy(Qt.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.tree.itemClicked.connect(self.zoom)
        lay.addWidget(self.tree, 1)
        plan = QPushButton("Plan selected sites")
        plan.setToolTip("Add a circle for each selected site, on the date set in Site Circles")
        plan.clicked.connect(self.plan)
        find = QPushButton("Find in Search")
        find.clicked.connect(self.find)
        lay.addLayout(row(plan, find))
        self.shell = PanelShell(box, make_icon(), "Cells Interfered Wedge", "worst sites first, ready to plan", "wedges")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.shell)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        chosen = {i.text(0) for i in self.tree.selectedItems()}
        layer = newest_wedges()
        self.recs = {}
        beams = {}
        if layer is not None:
            for f in layer.getFeatures():
                rec = {k: f[n] for k, n in (("bcf", "bcf_name"), ("cell", "weekly_cell"), ("days", "days"),
                                            ("lon", "longitude"), ("lat", "latitude"), ("azimuth", "azimuth"),
                                            ("beam_width", "beam_width"))}
                self.recs.setdefault(str(rec["bcf"] or "(no BCF name)"), []).append(rec)
                beams[f["beam_type"]] = beams.get(f["beam_type"], 0) + 1
        self.shell.header.set_count(sum(beams.values()))
        self.bar.set_parts([(name, beams.get(name, 0), color) for name, color in BEAMS])
        sites = self.host.tool("site_circles")
        dates = sites.planned(self.recs) if sites is not None and self.recs else {}
        self.tree.setSortingEnabled(False)    # no sorting work while filling
        self.tree.clear()
        items = []
        for name, recs in self.recs.items():
            item = SiteItem([name, str(len({str(r["cell"]) for r in recs})),
                             str(max(int(r["days"] or 0) for r in recs)), dates.get(name, "")])
            item.setTextAlignment(1, Qt.AlignRight | Qt.AlignVCenter)
            item.setTextAlignment(2, Qt.AlignRight | Qt.AlignVCenter)
            items.append(item)
        self.tree.addTopLevelItems(items)
        for item in items:
            item.setSelected(item.text(0) in chosen)
        self.tree.setSortingEnabled(True)
        for c in range(4):
            self.tree.resizeColumnToContents(c)
        if layer is None:
            self.status.setText("No wedges in this project yet. Open the block diagram and press Run.")
        else:
            self.status.setText("%d sites interfered, %d planned." % (len(items), len(dates)))
        self.filter()

    def filter(self, *args):
        text = self.search.text().strip().lower()
        for i in range(self.tree.topLevelItemCount()):
            item = self.tree.topLevelItem(i)
            item.setHidden(text not in item.text(0).lower())

    def names(self):
        """Selected sites, in the order of the list."""
        rows = (self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount()))
        found = [i.text(0) for i in rows if i.isSelected() and not i.isHidden()]
        if not found:
            self.status.setText("Select one or more sites in the list first.")
        return found

    def zoom(self, item, column=0):
        recs = self.recs.get(item.text(0))
        if recs:
            layers.zoom_to_wedges(iface, recs)
            motion.play(motion.LockOn(motion.to_map(
                [layers.QgsPointXY(recs[0]["lon"], recs[0]["lat"])], motion.WGS)[0], motion.ORANGE), 0.15)
            self.host.show_site(item.text(0))

    def plan(self, *args):
        names = self.names()
        sites = self.host.tool("site_circles")
        if names and sites is not None:
            sites.plan(names)

    def find(self, *args):
        names = self.names()
        search = self.host.tool("search_group")
        if names and search is not None:
            sites = self.host.tool("site_circles")
            search.find(names, sites.site_layer() if sites is not None else None)

    def menu(self, pos):
        if self.tree.itemAt(pos) is None:
            return
        menu = QMenu(self)
        menu.addAction("Zoom to site", lambda: self.zoom(self.tree.itemAt(pos)))
        menu.addAction("Plan selected sites", self.plan)
        menu.addAction("Find in Search Group", self.find)
        menu.exec_(self.tree.viewport().mapToGlobal(pos))
