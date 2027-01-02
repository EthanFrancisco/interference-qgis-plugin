"""The Wedges page of the side panel: the sites of the newest wedge layer, worst first, ready to be planned."""
from qgis.core import QgsFeatureRequest, QgsProject, QgsVectorLayer
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtWidgets import (QAbstractItemView, QHBoxLayout, QLabel, QLineEdit, QMenu, QPushButton, QTreeWidget,
                                 QTreeWidgetItem, QVBoxLayout, QWidget)
from qgis.utils import iface

from ...history import key
from ...layer_cache import LAYERS
from ...territory import CODES, has_places
from ...ui import motion
from ...ui.widgets import PanelShell, StackBar, counted, row
from ...weeks import get_week
from . import core, layers
from .window import make_icon

# all wedges are red on the map, so the counts are only shades of it
BEAMS = ((core.BEAM_STD, "#ef5350"), (core.BEAM_TWIN, "#ffab91"), (core.BEAM_QUAD, "#ef9a9a"))

IMPACT_TIP = ("How much worse the Health Index is on the days with interference, added over the interfered cells of the "
              "site. Click to put the sites that suffer most first")


def newest_wedges():
    """The wedge layer of the last run that is still in the project."""
    found = [lyr for lyr in QgsProject.instance().mapLayers().values()
             if isinstance(lyr, QgsVectorLayer) and lyr.customProperty(layers.TAG) == "1"
             and lyr.isSpatial() and lyr.fields().indexOf("bcf_name") >= 0]
    return max(found, key=lambda lyr: str(lyr.customProperty(layers.STAMP, "")), default=None)


def read_wedges(layer):
    """({BCF name: its wedges}, {beam type: number of wedges})"""
    columns = ("bcf_name", "weekly_cell", "days", "longitude", "latitude", "azimuth", "beam_width", "beam_type", "vendor")
    keys = ("bcf", "cell", "days", "lon", "lat", "azimuth", "beam_width", None, "vendor")
    at = [layer.fields().indexOf(n) for n in columns]
    if at[-1] < 0:                            # a run from before 1.8.0
        at, keys = at[:-1], keys[:-1]
    request = QgsFeatureRequest().setFlags(QgsFeatureRequest.NoGeometry).setSubsetOfAttributes(at)
    recs, beams = {}, {}
    for n, f in enumerate(layer.getFeatures(request)):
        if n % 200 == 199:
            yield
        row = f.attributes()
        rec = {k: row[i] for k, i in zip(keys, at) if k}
        recs.setdefault(str(rec["bcf"] or "(no BCF name)"), []).append(rec)
        beams[row[at[7]]] = beams.get(row[at[7]], 0) + 1
    return recs, beams


class WedgePage(QWidget):
    def __init__(self, tool):
        super().__init__()
        self.tool, self.host = tool, tool.host
        self.recs = {}                        # BCF name -> its wedges
        self.items = {}                       # BCF name -> its line in the list
        self.dates = {}                       # BCF name -> planned date
        self.points = {}                      # BCF name -> impact
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        self.open_button = open_button = QPushButton("Open block diagram")
        open_button.setObjectName("primary")
        open_button.setToolTip("Choose the files, run and watch every step")
        open_button.clicked.connect(tool.show)
        lay.addWidget(open_button)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.read = QLabel()                  # the columns of the weekly file that were used
        self.read.setObjectName("hint")
        self.read.setWordWrap(True)
        lay.addWidget(self.read)
        self.bar = StackBar()                 # wedges by beam type
        lay.addWidget(self.bar)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter sites...")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.filter)
        lay.addWidget(self.search)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["Site", "Cells", "Max days", "Impact", "Planned", "Vendor"])
        self.tree.header().moveSection(5, 1)  # beside the site, where it is seen without scrolling
        self.tree.headerItem().setToolTip(3, IMPACT_TIP)
        self.tree.setColumnHidden(3, True)    # until a run with a Health Index
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setMinimumHeight(150)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(1, Qt.SortOrder.DescendingOrder)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.tree.itemClicked.connect(self.zoom)
        lay.addWidget(self.tree, 1)
        self.plan_button = plan = QPushButton("Plan selected sites")
        plan.setToolTip("Add a circle for each selected site, on the date set on the Visits page")
        plan.clicked.connect(self.plan)
        tool.host.plan_buttons.append(plan)
        find = QPushButton("Find in Search")
        find.clicked.connect(self.find)
        lay.addLayout(row(plan, find))
        self.shell = PanelShell(box, make_icon(), "Wedges", "worst sites first, ready to plan", "wedges")
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.shell)

    def showEvent(self, event):
        super().showEvent(event)
        self.refresh()

    def refresh(self):
        layer = newest_wedges()
        recs, beams = LAYERS.get(layer, "wedges", read_wedges) if layer is not None else ({}, {})
        self.tree.setSortingEnabled(False)    # once at the end, not after each column
        if recs is not self.recs or not recs:     # else the list is still right
            self.recs = recs
            self.fill(beams)
        sites = self.host.tool("site_circles")
        dates = sites.planned(self.recs) if sites is not None and self.recs else {}
        if dates != self.dates:
            for name in set(dates) | set(self.dates):
                if dates.get(name) != self.dates.get(name):
                    self.items[name].setText(4, dates.get(name, ""))
            self.tree.resizeColumnToContents(4)
            self.dates = dates
        self.show_impact(layer)
        self.tree.setSortingEnabled(True)
        self.read.setText(str(layer.customProperty(layers.READ) or "") if layer is not None else "")
        self.read.setVisible(bool(self.read.text()))
        if layer is None:
            self.status.setText("No wedges in this project yet. Open the block diagram and press Run.")
        else:
            chosen, places = self.host.territory, has_places(layer)
            choice = chosen.label(places) if layer.customProperty(CODES) else chosen.label() if places else ""
            self.status.setText("%s interfered%s, %d planned." % (counted(len(self.items), "site"), " in " + choice if choice else "", len(dates)))
            if chosen.choice and not layer.customProperty(CODES) or chosen.province and not places:
                self.status.setText(self.status.text() + " These wedges do not say the %s of their sites, so they show every "
                                    "one. Run again to see only yours." % ("province" if layer.customProperty(CODES) else "territory"))

    def show_impact(self, layer):
        week = get_week(layer, layers.WEEK) if layer is not None else ""
        found = self.host.history.impact(week) if week else {}
        points = {name: found[key(name)] for name in self.recs if key(name) in found}
        self.tree.setColumnHidden(3, not points)
        if points == self.points:
            return
        top = max(points.values(), default=0)
        digits = 0 if top >= 20 else 1 if top >= 2 else 2
        for name, item in self.items.items():
            value = points.get(name)          # "" sorts below every number
            item.setData(3, Qt.ItemDataRole.DisplayRole, "" if value is None else round(value, digits) if digits else int(round(value)))
        self.tree.resizeColumnToContents(3)
        self.points = points

    def fill(self, beams):
        chosen = {i.text(0) for i in self.tree.selectedItems()}
        self.shell.header.set_count(sum(beams.values()))
        self.bar.set_parts([(name, beams.get(name, 0), color) for name, color in BEAMS])
        self.tree.clear()
        self.items, self.dates, self.points = {}, {}, {}
        items = []
        number, right = Qt.ItemDataRole.DisplayRole, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter
        for name, recs in self.recs.items():
            item = self.items[name] = QTreeWidgetItem([name, "", "", "", "", next((str(r["vendor"]) for r in recs if r.get("vendor")), "")])
            item.setData(1, number, len({str(r["cell"]) for r in recs}))      # numbers, so they sort as numbers
            item.setData(2, number, max(int(r["days"] or 0) for r in recs))
            for c in (1, 2, 3):
                item.setTextAlignment(c, right)
            items.append(item)
        self.tree.addTopLevelItems(items)
        for name in chosen:
            if name in self.items:
                self.items[name].setSelected(True)
        self.tree.setColumnHidden(5, not any(i.text(5) for i in items))    # runs before 1.8.0 did not save the vendor
        for c in range(6):
            self.tree.resizeColumnToContents(c)
        if self.search.text().strip():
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
        menu.addAction("Find on the Search page", self.find)
        menu.exec(self.tree.viewport().mapToGlobal(pos))
