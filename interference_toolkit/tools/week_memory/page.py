"""The Weeks page of the side panel: what changed from week to week, and proof of fix."""
import re

from qgis.core import QgsPointXY, QgsProject
from qgis.PyQt.QtCore import QSettings, QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QColor, QDesktopServices
from qgis.PyQt.QtWidgets import (QAbstractItemView, QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                                 QMenu, QPushButton, QSlider, QTabWidget, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                                 QWidget)

from ... import helper_layers
from ...history import FIRST, STATES, state_text
from ...layer_cache import Slices
from ...turns import goes_first
from ...ui import motion
from ...ui.widgets import PanelShell, StackBar, compact, counted, row
from . import layer as weeks_layer
from . import visits

SHOW_KEY = "InterferenceToolkit/weeks_on_map"
MAX_ROWS = 500            # more rows only make the list slow; the map shows all


class Item(QTreeWidgetItem):
    """Sorts by the value behind the text."""

    def __lt__(self, other):
        c = self.treeWidget().sortColumn()
        a, b = self.data(c, Qt.ItemDataRole.UserRole), other.data(c, Qt.ItemDataRole.UserRole)
        return a < b if a is not None and b is not None else self.text(c).lower() < other.text(c).lower()


class List(QTreeWidget):
    """Asks for its smallest height only. The layout gives it the room there is, so the page does not get longer than the panel."""

    def sizeHint(self):
        return QSize(super().sizeHint().width(), self.minimumHeight())


def make_tree(heads, minimum):
    tree = List()
    tree.setHeaderLabels(heads)
    tree.setRootIsDecorated(False)
    tree.setAlternatingRowColors(True)
    tree.setUniformRowHeights(True)
    tree.setMinimumHeight(minimum)
    tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
    return tree


def fit_columns(tree):
    """All columns in view: the first one takes what the others leave, and long names lose their middle."""
    head = tree.header()
    head.setStretchLastSection(False)
    head.setMinimumSectionSize(40)
    for c in range(tree.columnCount()):
        head.setSectionResizeMode(c, QHeaderView.ResizeMode.ResizeToContents if c else QHeaderView.ResizeMode.Stretch)
    tree.setTextElideMode(Qt.TextElideMode.ElideMiddle)
    tree.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)


def fit_rows(tree, least):
    """Never higher than its rows, and at least so many rows are in view."""
    count = tree.topLevelItemCount()
    row = max(tree.sizeHintForRow(0), tree.fontMetrics().height() + 2) if count else 0
    around = tree.header().sizeHint().height() + 2 * tree.frameWidth() + 2
    tree.setMinimumHeight(around + row * min(count, least))
    tree.setMaximumHeight(around + row * count)


class WeeksPage(QWidget):
    def __init__(self, tool, icon):
        super().__init__()
        self.tool, self.host = tool, tool.host
        self.weeks, self.rows = [], []
        self.late = False                     # the list waits until someone looks at the page
        self.dirty, self.layer_id, self.cases = True, "", []
        self.sized = False
        self.stay = None                      # where the slider has to stay after a week was removed
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        self.note = QLabel()
        self.note.setWordWrap(True)
        self.note.hide()
        lay.addWidget(self.note)
        self.tabs = QTabWidget()
        self.tabs.addTab(self.changes_tab(), "Changes")
        self.tabs.addTab(self.proof_tab(), "Proof of fix")
        self.tabs.currentChanged.connect(self.tab_changed)
        lay.addWidget(self.tabs, 1)
        self.shell = PanelShell(box, icon, "Weeks", "what changed each week", "interfered sites")
        self.shell.progress.button.clicked.connect(tool.cancel)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.shell)
        self.timer = QTimer(self)             # Play
        self.timer.setInterval(1100)
        self.timer.timeout.connect(self.next_week)
        # True while the project has no layers: no points then. At the start, a layer in the empty project makes QGIS ask
        # to save it. While QGIS closes, a layer that comes after the project was closed makes QGIS crash
        self.empty = not QgsProject.instance().mapLayers()
        self.points = Slices(self)            # fills the map layer
        self.proof = Slices(self)             # looks up what became of the visits
        self.wait = QTimer(self)              # while the slider moves, draw only the week it rests on
        self.wait.setSingleShot(True)
        self.wait.setInterval(90)
        self.wait.timeout.connect(self.show_week)

    # ---------- building ----------
    def changes_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(6, 8, 6, 6)
        lay.setSpacing(7)
        self.title = QLabel()
        self.title.setObjectName("title")
        self.summary = QLabel()
        self.summary.setWordWrap(True)
        self.play = QPushButton("Play")
        self.play.setCheckable(True)
        self.play.setToolTip("Run through the saved weeks on the map")
        self.play.toggled.connect(self.play_toggled)
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setPageStep(1)
        self.slider.setTickPosition(QSlider.TickPosition.TicksBelow)
        self.slider.setTickInterval(1)
        self.slider.valueChanged.connect(self.slid)
        head = QHBoxLayout()
        head.addWidget(self.title)
        self.remove_button = QPushButton("Remove...")
        self.remove_button.setToolTip("Take this week out of the saved weeks, for example after a run with a wrong file")
        self.remove_button.clicked.connect(self.tool.remove_week)
        head.addWidget(self.remove_button)
        head.addStretch(1)
        self.on_map = QCheckBox("Show on map")
        self.on_map.setChecked(QSettings().value(SHOW_KEY, True, type=bool))
        self.on_map.toggled.connect(self.map_toggled)
        head.addWidget(self.on_map)
        lay.addLayout(head)
        self.slider_box = QWidget()
        slide = QHBoxLayout(self.slider_box)
        slide.setContentsMargins(0, 0, 0, 0)
        slide.addWidget(self.slider, 1)
        slide.addWidget(self.play)
        lay.addWidget(self.slider_box)
        self.bar = StackBar()
        lay.addWidget(self.bar)
        lay.addWidget(self.summary)
        self.state = compact(QComboBox())
        self.state.currentIndexChanged.connect(self.fill)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Filter sites...")
        self.search.setClearButtonEnabled(True)
        self.search.setMinimumWidth(60)
        self.search.textChanged.connect(self.fill)
        lay.addLayout(row(self.state, self.search))
        self.tree = make_tree(["Site", "State", "Cells", "Was", "Days", "In a row", "Vendor"], 140)
        self.tree.header().moveSection(6, 1)  # beside the site, where it is seen without scrolling
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setSortingEnabled(True)
        self.tree.sortByColumn(2, Qt.SortOrder.DescendingOrder)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.tree.itemClicked.connect(self.zoom)
        lay.addWidget(self.tree, 1)
        self.plan_button = QPushButton("Plan selected")
        self.plan_button.setToolTip("Add a circle for each selected site, on the date set on the Visits page")
        self.plan_button.clicked.connect(self.plan)
        self.host.plan_buttons.append(self.plan_button)
        self.add_button = QPushButton("Add older weeks...")
        self.add_button.setToolTip("Read older weekly files, so there is more to compare with. "
                                   "The masterlist of the last wedge run is used")
        self.add_button.clicked.connect(self.tool.add_weeks)
        lay.addLayout(row(self.plan_button, self.add_button))
        self.spare = QWidget()                # without a week, this takes the room of the list
        lay.addWidget(self.spare, 1)
        return page

    def proof_tab(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(6, 8, 6, 6)
        lay.setSpacing(7)
        self.proof_text = QLabel()
        self.proof_text.setWordWrap(True)
        top = QHBoxLayout()
        top.addWidget(self.proof_text, 1)
        lay.addLayout(top)
        self.proof_bar = StackBar()
        lay.addWidget(self.proof_bar)
        self.proof_tree = make_tree(["Visit", "Result", "Cells", "Date"], 60)
        fit_columns(self.proof_tree)
        self.proof_tree.currentItemChanged.connect(self.show_case)
        self.proof_tree.itemClicked.connect(self.zoom_case)
        lay.addWidget(self.proof_tree, 2)
        self.case_text = QLabel()
        self.case_text.setWordWrap(True)
        lay.addWidget(self.case_text)
        self.case_cells = make_tree(["Cell", "Before", "After"], 60)
        fit_columns(self.case_cells)
        lay.addWidget(self.case_cells, 3)
        self.rest = QWidget()                 # takes the room that short lists leave
        lay.addWidget(self.rest, 1)
        self.pdf_button = QPushButton("Save PDF...")
        self.pdf_button.setObjectName("primary")
        self.pdf_button.setToolTip("One page with the map, the weeks and the cells before and after the visit")
        self.pdf_button.clicked.connect(self.save_pdf)
        top.addWidget(self.pdf_button, 0, Qt.AlignmentFlag.AlignTop)
        return page

    # ---------- what is shown ----------
    @goes_first
    def showEvent(self, event):
        super().showEvent(event)
        if self.dirty:
            self.reload()
            return
        if self.late:
            self.fill()
        if self.tabs.currentIndex() == 1:
            self.fill_proof()                 # a visit may have been marked in Site Circles

    def hideEvent(self, event):
        self.play.setChecked(False)
        super().hideEvent(event)

    @goes_first
    def reload(self):
        """Read the history again. Waits until someone looks at the page."""
        self.dirty = True
        if not self.isVisible():
            return
        if not self.host.when_ready("timeline", self.reload):
            if not self.weeks:
                self.title.setText("Reading the saved weeks...")
            return
        self.dirty = False
        self.weeks = self.host.history.timeline()
        n = len(self.weeks)
        self.slider.blockSignals(True)
        self.slider.setRange(0, max(0, n - 1))
        self.slider.setValue(max(0, n - 1) if self.stay is None else min(self.stay, max(0, n - 1)))
        self.stay = None
        self.slider.blockSignals(False)
        self.slider_box.setVisible(n > 1)     # one week has nothing to slide to
        self.show_week()
        if self.tabs.currentIndex() == 1:
            self.fill_proof()

    def project_closed(self, *args):
        """The points come back with the next project, the first other layer, or a click on this page."""
        self.empty = True
        self.follow_project()

    def layers_added(self, *args):
        if self.empty:
            self.empty = False
            if self.isVisible():
                self.wait.start()

    def project_changed(self, *args):
        self.empty = False
        self.follow_project()

    def follow_project(self):
        found = weeks_layer.find()
        self.layer_id = found.id() if found is not None else ""
        self.dirty = True
        self.cases = []
        if found is not None and not self.isVisible():
            weeks = self.host.history.timeline()   # the points are not in the project file
            if weeks:
                self.points.start(weeks_layer.fill(found, weeks[-1]["week"], self.host.territory.rows(weeks[-1]["rows"])[0]))
        self.reload()

    def territory_changed(self):
        """Another territory: the same week, other sites. Its points on the map change too, also behind another page."""
        if self.weeks and not self.dirty:
            self.show_week()
        elif weeks_layer.find() is not None:
            self.project_changed()

    def week(self):
        """The week that the slider is on, or None."""
        return self.weeks[min(self.slider.value(), len(self.weeks) - 1)] if self.weeks else None

    def slid(self, *args):
        self.empty = False
        self.title.setText(self.weeks[self.slider.value()]["week"] if self.weeks else "")
        self.wait.start()

    def show_week(self, *args):
        full = bool(self.weeks)
        for w in (self.tree, self.state, self.search, self.plan_button, self.on_map, self.remove_button):
            w.setVisible(full)
        self.spare.setVisible(not full)
        if not full:
            self.title.setText("No saved week yet")
            self.summary.setText("Every wedge run is saved here by itself. Run the wedges first, or add older weekly files.")
            self.bar.set_parts([])
            self.shell.header.set_count(0)
            self.rows = []
            return
        now = self.week()
        self.rows, unknown = self.host.territory.rows(now["rows"])
        counts = {k: sum(1 for r in self.rows if r["state"] == k) for k in STATES}
        self.title.setText(now["week"])
        self.shell.header.set_count(sum(1 for r in self.rows if r["bad"]))
        self.bar.set_parts([(state_text(k, now["week"]), counts[k], weeks_layer.COLORS[k]) for k in STATES])
        i = self.weeks.index(now)
        if i:
            text = "Compared with %s." % self.weeks[i - 1]["week"]
        else:
            text = "This is the first saved week, so there is nothing to compare it with. Add older weekly files to see changes."
        missing = len(self.host.territory.rows([{"site": k} for k in now["missing"]])[0])
        if unknown:
            text += " %s left out, because no run said where %s." % (
                counted(unknown, "site is", "sites are"), "it is" if unknown == 1 else "they are")
        if missing:
            text += " %s not in this file." % counted(
                missing, "site that was interfered before is", "sites that were interfered before are")
        note = self.host.history.coverage()
        self.summary.setText(text + (" " + note if note else ""))
        keep = self.state.currentData()
        self.state.blockSignals(True)
        self.state.clear()
        self.state.addItem("All (%s)" % format(len(self.rows), ","), "")
        for k in STATES:
            if counts[k] or k == keep:
                self.state.addItem("%s (%s)" % (state_text(k, now["week"]), format(counts[k], ",")), k)
        self.state.setCurrentIndex(max(0, self.state.findData(keep)))
        self.state.blockSignals(False)
        self.late = not self.isVisible()
        if not self.late:
            self.fill()
        self.draw(now)

    @goes_first
    def fill(self, *args):
        self.late = False
        state, text = self.state.currentData(), self.search.text().strip().lower()
        rows = [r for r in self.rows if (not state or r["state"] == state) and text in r["name"].lower()]
        self.tree.setSortingEnabled(False)
        self.tree.clear()
        items, week = [], self.week()["week"] if self.weeks else ""
        for r in rows[:MAX_ROWS]:
            before = "-" if r["before"] is None else str(r["before"])
            item = Item([r["name"], state_text(r["state"], week), str(r["bad"]), before, str(r["days"]),
                         str(r["run"] or "-"), self.host.territory.area(r["name"]).vendor])
            for c, v in ((2, r["bad"]), (3, -1 if r["before"] is None else r["before"]), (4, r["days"]), (5, r["run"])):
                item.setData(c, Qt.ItemDataRole.UserRole, v)
                item.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            item.setData(0, Qt.ItemDataRole.UserRole + 1, (r["lon"], r["lat"]))
            item.setData(1, Qt.ItemDataRole.DecorationRole, QColor(weeks_layer.COLORS[r["state"]]))
            item.setData(1, Qt.ItemDataRole.UserRole + 1, r["state"])
            if r["state"] == FIRST:
                item.setToolTip(1, "The first saved week that has this site, so there is nothing to compare it with yet")
            items.append(item)
        self.tree.addTopLevelItems(items)
        vendors = any(i.text(6) for i in items)          # runs before 1.8.0 did not save the vendor
        if vendors == self.tree.isColumnHidden(6):
            self.tree.setColumnHidden(6, not vendors)
            self.tree.resizeColumnToContents(6)
        self.tree.setSortingEnabled(True)
        if not self.sized and items:          # the widths stay right for every week, and measuring takes a moment
            self.sized = True
            text = self.tree.fontMetrics().horizontalAdvance
            for c in range(7):
                self.tree.resizeColumnToContents(c)
            self.tree.setColumnWidth(1, max(self.tree.columnWidth(1), max(text(state_text(k, "2026WK53")) for k in STATES) + 40))
        self.tree.headerItem().setToolTip(2, "Interfered cells in this week")
        self.tree.headerItem().setToolTip(3, "Interfered cells in the week before")
        self.tree.headerItem().setToolTip(4, "Days of the worst cell")
        self.tree.headerItem().setToolTip(5, "Saved weeks in a row that the site was interfered, this one included")
        self.tree.setColumnWidth(0, min(self.tree.columnWidth(0), 120))    # long names must not hide the rest
        self.tree.setToolTip("The %s worst of %s sites. Use the filter for the others."
                             % (format(MAX_ROWS, ","), format(len(rows), ",")) if len(rows) > MAX_ROWS else "")

    # ---------- the map ----------
    def draw(self, now):
        layer = weeks_layer.find()
        if layer is None and self.layer_id:   # someone removed it from the project, so leave it off
            self.layer_id = ""
            self.on_map.setChecked(False)
        if not self.on_map.isChecked():
            return
        if layer is None and self.empty:
            return
        if not self.rows:                     # nothing to draw: no empty layer in the project
            self.layer_id = ""
            self.points.stop()
            weeks_layer.remove()
            return
        if layer is None:
            layer = weeks_layer.create()
        self.layer_id = layer.id()
        helper_layers.show(layer, True)       # someone may have switched it off in the Layers panel
        self.points.start(weeks_layer.fill(layer, now["week"], self.rows))
        fresh = [QgsPointXY(r["lon"], r["lat"]) for r in self.rows if r["state"] == "New" and r["lat"] is not None]
        if self.play.isChecked() and fresh:
            motion.stop()
            motion.play(motion.Pulses(motion.to_map(fresh, motion.WGS), weeks_layer.COLORS["New"], 0.1))

    def map_toggled(self, on):
        self.empty = False
        QSettings().setValue(SHOW_KEY, on)
        if on:
            self.show_week()
        else:
            self.layer_id = ""
            self.points.stop()
            weeks_layer.remove()

    def play_toggled(self, on):
        self.play.setText("Stop" if on else "Play")
        if not on:
            self.timer.stop()
            return
        if self.slider.value() == self.slider.maximum():
            self.slider.setValue(0)
        self.timer.start()

    def next_week(self):
        if self.slider.value() >= self.slider.maximum():
            self.play.setChecked(False)
        else:
            self.slider.setValue(self.slider.value() + 1)

    # ---------- the list ----------
    def zoom(self, item, column=0):
        lon, lat = item.data(0, Qt.ItemDataRole.UserRole + 1)
        if lat is not None:
            place = QgsPointXY(lon, lat)
            motion.zoom_to([place], 0.012)
            motion.play(motion.LockOn(motion.to_map([place], motion.WGS)[0], weeks_layer.COLORS[item.data(1, Qt.ItemDataRole.UserRole + 1)]), 0.15)
        self.host.show_site(item.text(0))

    def names(self):
        rows = (self.tree.topLevelItem(i) for i in range(self.tree.topLevelItemCount()))
        found = [i.text(0) for i in rows if i.isSelected()]
        if not found:
            self.summary.setText("Select one or more sites in the list first.")
        return found

    def plan(self, *args):
        names, sites = self.names(), self.host.tool("site_circles")
        if names and sites is not None:
            sites.plan(names)

    def find(self, *args):
        names, search, sites = self.names(), self.host.tool("search_group"), self.host.tool("site_circles")
        if names and search is not None:
            search.find(names, sites.site_layer() if sites is not None else None)

    def menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        menu = QMenu(self)
        menu.addAction("Zoom to site", lambda: self.zoom(item))
        menu.addAction("Plan selected sites", self.plan)
        menu.addAction("Find on the Search page", self.find)
        menu.exec(self.tree.viewport().mapToGlobal(pos))

    # ---------- proof of fix ----------
    def tab_changed(self, index):
        self.play.setChecked(False)
        if index == 1:
            self.fill_proof()

    @goes_first
    def fill_proof(self):
        if not self.isVisible():
            return
        if not self.cases:
            self.proof_text.setText("Reading the saved weeks...")
        self.proof.start(visits.steps(self.host.history), self.show_proof)

    def show_proof(self, cases):
        if cases is None:                     # a week is being saved. The page is filled again after that
            return
        chosen = self.case()
        self.cases = cases
        self.proof_tree.clear()
        for n, c in enumerate(self.cases):
            done = "%d of %d" % (c["cleared"], c["bad"]) if c["after"] and c["bad"] else str(c["bad"])
            item = QTreeWidgetItem([c["name"], c["verdict"], done, c["date"][:5]])     # the year is in the tooltip
            item.setToolTip(0, c["name"])
            item.setToolTip(3, c["date"])
            item.setData(0, Qt.ItemDataRole.UserRole, n)
            item.setData(1, Qt.ItemDataRole.DecorationRole, QColor(visits.COLORS[c["verdict"]]))
            self.proof_tree.addTopLevelItem(item)
            if chosen is not None and (c["name"], c["date"]) == (chosen["name"], chosen["date"]):
                self.proof_tree.setCurrentItem(item)
        fit_rows(self.proof_tree, 3)
        counts = {}
        for c in self.cases:
            counts[c["verdict"]] = counts.get(c["verdict"], 0) + 1
        self.proof_bar.set_parts([(k, counts.get(k, 0), color) for k, color in visits.COLORS.items()])
        full = bool(self.cases)
        for w in (self.proof_tree, self.case_text, self.case_cells, self.pdf_button):
            w.setVisible(full)
        if full:
            self.proof_text.setText("Did the cells recover after the visit?")
            if self.proof_tree.currentItem() is None:
                self.proof_tree.setCurrentItem(self.proof_tree.topLevelItem(0))
        else:
            self.proof_text.setText("No visited circles yet. In Visits, open the Schedule tab, select a circle and choose "
                                    "Visit > Visited. The result shows here once a later week is saved.")

    def case(self):
        item = self.proof_tree.currentItem()
        if item is None:
            return None
        n = item.data(0, Qt.ItemDataRole.UserRole)
        return self.cases[n] if n < len(self.cases) else None

    def show_case(self, *args):
        c = self.case()
        self.case_cells.clear()
        self.case_text.setText((visits.explain(c) + " " + visits.sources_now(c)).strip() if c is not None else "")
        if c is None:
            return
        for r in c["cells"]:
            item = QTreeWidgetItem([r["cell"], "%d days" % r["days"], visits.after_text(r, c)])
            item.setToolTip(0, r["cell"])
            if c["after"]:
                item.setData(2, Qt.ItemDataRole.DecorationRole, QColor(visits.cell_color(r)))
            self.case_cells.addTopLevelItem(item)
        fit_rows(self.case_cells, 4)

    def zoom_case(self, *args):
        c = self.case()
        if c is not None:
            motion.zoom_to([c["place"]], c["radius"] / 111320.0 * 1.3)

    def save_pdf(self, *args):
        c = self.case()
        if c is None:
            return
        from . import report
        settings = QSettings()
        folder = str(settings.value("InterferenceToolkit/report_folder", "") or "")
        name = "Proof of fix %s %s.pdf" % (re.sub(r"[^\w-]+", "_", c["name"]).strip("_"), c["date"])
        path = QFileDialog.getSaveFileName(self, "Save the report", folder + "/" + name if folder else name, "PDF (*.pdf)")[0]
        if not path:
            return
        if not path.lower().endswith(".pdf"):
            path += ".pdf"
        settings.setValue("InterferenceToolkit/report_folder", path.replace("\\", "/").rpartition("/")[0])
        self.pdf_button.setEnabled(False)
        self.pdf_button.setText("Drawing the map...")
        try:
            report.write(path, c)
        except Exception as e:
            self.case_text.setText("Could not save the PDF: %s" % e)
            return
        finally:
            self.pdf_button.setEnabled(True)
            self.pdf_button.setText("Save PDF...")
        bar = self.host.iface.messageBar()
        message = bar.createMessage("Proof of fix", "Saved " + path)
        button = QPushButton("Open")
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(path)))
        message.layout().addWidget(button)
        bar.pushWidget(message, duration=12)
