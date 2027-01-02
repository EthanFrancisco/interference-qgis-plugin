"""Cells Interfered Wedge: a separate window with the animated block diagram of the model."""
import datetime
import json
import os
import time
import traceback
from html import escape

from qgis.PyQt import sip
from qgis.PyQt.QtCore import (
    QAbstractTableModel, QEvent, QModelIndex, QSortFilterProxyModel, QTimer, QUrl, Qt, QVariantAnimation,
)
from qgis.PyQt.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import (
    QAbstractItemView, QApplication, QCheckBox, QTableView, QComboBox, QFileDialog, QHBoxLayout, QInputDialog, QLabel, QLineEdit, QMenu,
    QMessageBox, QPushButton, QSizePolicy, QSpinBox, QSplitter,     QTabWidget, QTextBrowser, QToolButton, QVBoxLayout, QWidget,
)
from qgis.core import QgsSettings
from qgis.utils import iface

from ...exports import broken_xlsx
from ...layer_cache import heavy_end, heavy_start
from ...ui.theme import arrow_style, flags, is_dark_theme, make_style
from ...ui.widgets import counted
from ...workbook import KINDS
from . import core, layers
from . import stage as stage_mod
from .stage import Stage

SETTINGS_SCOPE = "CellsInterferedWedge/"
PACE = {"Cinematic": 1.1, "Normal": 0.65, "Fast": 0.22, "Instant": 0.0}
STEP_ORDER = [k for k, _, _ in core.STEP_DEFS]
INT_HEADERS = ("Days >-105", "Width", "Days", "Lookup")
FLOAT_HEADERS = ("Longitude", "Latitude", "Azimuth")

def make_icon():
    """Site point with three red wedges."""
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    for start in (30, 150, 270):
        c = QColor("#e53935")
        c.setAlpha(210)
        p.setBrush(c)
        p.setPen(QPen(QColor("#1b1b1b"), 2))
        p.drawPie(4, 4, 56, 56, start * 16, 60 * 16)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffffff"))
    p.drawEllipse(26, 26, 12, 12)
    p.end()
    return QIcon(pm)


def row(*widgets):
    layout = QHBoxLayout()
    layout.setSpacing(6)
    for w in widgets:
        layout.addWidget(w)
    return layout


def compact(combo):
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(6)
    combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    combo.setMaxVisibleItems(12)
    return combo


class Cancelled(Exception):
    """Raised inside a long step when Cancel was pressed."""


class RowsModel(QAbstractTableModel):
    """Plain list of rows behind a table view. Far lighter than one QTableWidgetItem per cell."""

    SORT = Qt.ItemDataRole.UserRole + 1

    def __init__(self, headers, numeric=()):
        super().__init__()
        self.headers, self.rows, self.payload, self.numeric = list(headers), [], [], set(numeric)
        self._keys = {}

    def set_rows(self, rows, payload=None):
        self.beginResetModel()
        self._keys = {}
        self.rows = rows
        self.payload = payload if payload is not None else list(range(len(rows)))
        self.endResetModel()

    def rowCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.rows)

    def columnCount(self, parent=QModelIndex()):
        return 0 if parent.isValid() else len(self.headers)

    def data(self, idx, role=Qt.ItemDataRole.DisplayRole):
        if not idx.isValid():
            return None
        r, c = idx.row(), idx.column()
        if role == Qt.ItemDataRole.DisplayRole:
            return str(self.rows[r][c])
        if role == self.SORT:
            keys = self._keys.get(c)
            if keys is None:           # built once per column, the first time it is sorted
                if c in self.numeric:
                    keys = [(core.to_float(row[c]) if core.to_float(row[c]) is not None else float("-inf"))
                            for row in self.rows]
                else:
                    keys = [str(row[c]).lower() for row in self.rows]
                self._keys[c] = keys
            return keys[r]
        if role == Qt.ItemDataRole.UserRole:
            return self.payload[r]
        if role == Qt.ItemDataRole.TextAlignmentRole and c in self.numeric:
            return flags(Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignVCenter)
        return None

    def headerData(self, section, orientation, role=Qt.ItemDataRole.DisplayRole):
        if role == Qt.ItemDataRole.DisplayRole and orientation == Qt.Orientation.Horizontal:
            return self.headers[section]
        return None


def make_table(headers, numeric=(), on_click=None):
    view = QTableView()
    view.src = RowsModel(headers, numeric)
    view.proxy = QSortFilterProxyModel(view)
    view.proxy.setSourceModel(view.src)
    view.proxy.setSortRole(RowsModel.SORT)
    view.setModel(view.proxy)
    view.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    view.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    view.setAlternatingRowColors(True)
    view.setShowGrid(False)
    view.setMinimumHeight(80)
    view.verticalHeader().setVisible(False)
    view.verticalHeader().setDefaultSectionSize(26)
    head = view.horizontalHeader()
    head.setStretchLastSection(True)
    head.setResizeContentsPrecision(150)
    head.setSortIndicatorShown(True)
    head.setSectionsClickable(True)
    view.sort_state = [-1, Qt.SortOrder.AscendingOrder]

    # "head" must not be used in here: Python would count the header and this function as garbage that only refers to
    # itself, and the next click on a header would crash QGIS
    def on_header(col):
        # sorting only happens when a header is clicked, never while the table is being filled
        order = Qt.SortOrder.DescendingOrder if (view.sort_state[0] == col and view.sort_state[1] == Qt.SortOrder.AscendingOrder) else Qt.SortOrder.AscendingOrder
        view.sort_state = [col, order]
        view.horizontalHeader().setSortIndicator(col, order)
        view.proxy.sort(col, order)
    head.sectionClicked.connect(on_header)
    if on_click:
        view.clicked.connect(lambda idx: on_click(view, view.proxy.mapToSource(idx).row()))
    return view


def set_table(view, rows, payload=None, fit=True):
    """fit=False keeps the widths of the columns, for a search that shows part of the same rows."""
    view.proxy.sort(-1)                       # back to file order, no sorting work while filling
    view.sort_state = [-1, Qt.SortOrder.AscendingOrder]
    view.horizontalHeader().setSortIndicator(-1, Qt.SortOrder.AscendingOrder)
    view.src.set_rows(rows, payload)
    if fit:
        view.resizeColumnsToContents()
    view.horizontalHeader().setStretchLastSection(True)


def table_data(view):
    heads = list(view.src.headers)
    rows = [view.src.rows[view.proxy.mapToSource(view.proxy.index(r, 0)).row()] for r in range(view.proxy.rowCount())]
    return heads, [[str(v) for v in r] for r in rows]


def write_xlsx(path, sheet, heads, rows):
    """Excel export through QGIS. Returns (ok, message)."""
    try:
        from urllib.parse import quote
        from qgis.core import QgsFeature, QgsProject, QgsVectorFileWriter, QgsVectorLayer
        types = []
        for c, h in enumerate(heads):
            kind = "integer" if h in INT_HEADERS else ("double" if h in FLOAT_HEADERS else "string")
            if kind != "string":
                for r in rows:
                    if r[c] == "":
                        continue
                    try:
                        float(r[c])
                    except ValueError:
                        kind = "string"
                        break
            types.append(kind)
        mem = QgsVectorLayer("none?" + "&".join("field=%s:%s" % (quote(h, safe=""), t.replace("string", "string(0)"))
                                                for h, t in zip(heads, types)), sheet, "memory")
        feats = []
        for r in rows:
            nf = QgsFeature(mem.fields())
            attrs = []
            for v, t in zip(r, types):
                if t == "string":
                    attrs.append(v)
                elif v == "":
                    attrs.append(None)
                elif t == "integer":
                    attrs.append(int(round(float(v))))
                else:
                    attrs.append(float(v))
            nf.setAttributes(attrs)
            feats.append(nf)
        mem.dataProvider().addFeatures(feats)
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = "XLSX"
        opts.layerName = sheet
        res = QgsVectorFileWriter.writeAsVectorFormatV3(
            mem, path, QgsProject.instance().transformContext(), opts)
        code = getattr(QgsVectorFileWriter, "NoError", None)
        if code is None:
            code = QgsVectorFileWriter.WriterError.NoError
        if res[0] != code:
            return False, str(res[1])
        problem = broken_xlsx(path)
        return not problem, problem
    except Exception as e:
        return False, str(e)




WEEKLY_HEADER_SKIP = 1   # the weekly file normally has its header on row 2; falls back to auto-detect if not


def kept_file(folder, key):
    return os.path.join(folder, "last_%s.json" % key) if folder else None


def chosen_sheet(key, path, names=None):
    """The sheet that was chosen for this file, "weekly" or "master", or None. With names only when it still has these sheets."""
    try:
        file, before, sheet = json.loads(QgsSettings().value(SETTINGS_SCOPE + "sheet_" + key, None))
    except (TypeError, ValueError):
        return None
    return sheet if file == path and names in (None, before) else None


class Chip(QPushButton):
    """A file or folder picker shown as a labelled chip."""

    def __init__(self, label, kind, parent=None):
        super().__init__(parent)
        self.setObjectName("chip")
        self.label, self.kind, self.path = label, kind, ""
        self.clicked.connect(self.pick)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(120)
        self.changed = None
        self._refresh()

    def set_path(self, p):
        self.path = p or ""
        self._refresh()

    def _refresh(self):
        name = os.path.basename(self.path.rstrip("/\\")) if self.path else "choose..."
        head = "%s   " % self.label
        room = max(40, self.width() - self.fontMetrics().horizontalAdvance(head) - 30) if self.width() > 60 else 400
        self.setText(head + self.fontMetrics().elidedText(name, Qt.TextElideMode.ElideMiddle, room))
        self.setToolTip(self.path or "Click to choose")

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self._refresh()

    def pick(self):
        start = self.path or os.path.expanduser("~")
        if self.kind == "folder":
            path = QFileDialog.getExistingDirectory(self.window(), self.label, start)
        else:
            path, _ = QFileDialog.getOpenFileName(self.window(), self.label,
                                                  os.path.dirname(start) if self.path else start,
                                                  KINDS)
        if path:
            self.set_path(path)
            if self.changed:
                self.changed(self)


class WedgeWindow(QWidget):
    def __init__(self):
        super().__init__(iface.mainWindow(), Qt.WindowType.Window | Qt.WindowType.WindowMinMaxButtonsHint
                         | Qt.WindowType.WindowCloseButtonHint)
        self.setObjectName("win")
        self.setWindowTitle("Cells Interfered Wedge")
        self.setWindowIcon(make_icon())
        room = iface.mainWindow().screen().availableGeometry()     # a laptop at 150% scaling has about 1280 x 680
        self.resize(min(1560, room.width() - 40), min(900, room.height() - 60))
        self.qs = QgsSettings()
        self.res, self.out, self.wedge_layer = None, {}, None
        self.step_log, self._cur, self._t_step, self._last_pump = [], None, 0.0, 0.0
        self.busy, self.cancel_flag = False, False
        self.territory, self.fits, self.filled = None, lambda area: True, ()   # the choice above the pages, set by the toolkit
        self.keep_in = None                   # the folder of the saved weeks, set by the toolkit
        self.on_done = self.on_panel = self.on_help = self.on_sources = lambda *args: None      # set by the toolkit

        root = QVBoxLayout(self)
        root.setContentsMargins(14, 10, 14, 12)
        root.setSpacing(8)

        # header
        top = QHBoxLayout()
        logo = QLabel()
        logo.setPixmap(make_icon().pixmap(34, 34))
        top.addWidget(logo)
        col = QVBoxLayout()
        col.setSpacing(0)
        t = QLabel("Cells Interfered Wedge")
        t.setObjectName("title")
        tag = QLabel("weekly assessment + masterlist  \u2192  outdoor interference wedges")
        tag.setObjectName("tag")
        col.addWidget(t)
        col.addWidget(tag)
        top.addLayout(col)
        top.addStretch(1)

        # inputs: small chips tucked into the header row
        self.c_weekly = Chip("Weekly", "file")
        self.c_master = Chip("Masterlist", "file")
        self.c_sources = Chip("Appsheet", "file")
        self.c_out = Chip("Output", "folder")
        self.c_weekly.key, self.c_master.key = "weekly", "master"
        self.c_weekly.set_path(str(self.qs.value(SETTINGS_SCOPE + "weekly", "")))
        self.c_master.set_path(str(self.qs.value(SETTINGS_SCOPE + "master", "")))
        self.c_out.set_path(str(self.qs.value(SETTINGS_SCOPE + "outdir", "")))
        self.c_weekly.changed = self._weekly_changed
        self.c_master.changed = self._file_chosen
        self.c_sources.pick = lambda: self.on_sources()
        self.c_sources.clicked.disconnect()
        self.c_sources.clicked.connect(lambda checked=False: self.c_sources.pick())
        for c in (self.c_weekly, self.c_master, self.c_sources, self.c_out):
            c.setMaximumWidth(250)
            top.addWidget(c, 5)
        root.addLayout(top)

        ctl = QHBoxLayout()
        ctl.setSpacing(8)
        ctl.addWidget(QLabel("Min days interfered"))
        self.min_days = QSpinBox()
        self.min_days.setRange(0, 31)
        self.min_days.setValue(core.to_int(self.qs.value(SETTINGS_SCOPE + "min_days", 4)) or 4)
        ctl.addWidget(self.min_days)
        self.with_table = QCheckBox("Export table")
        self.with_table.setToolTip("Also make the attribute table of all interfered cells, indoor and outdoor: a CSV file and a table "
                                   "in the Layers panel. The wedges and the other pages do not need it")
        self.with_table.setChecked(self.qs.value(SETTINGS_SCOPE + "table", False, type=bool))
        self.with_table.toggled.connect(self._table_toggled)
        ctl.addWidget(self.with_table)
        self.pace = QComboBox()
        for name in PACE:
            self.pace.addItem("Speed: " + name, name)
        self.pace.setCurrentIndex(max(0, self.pace.findData(str(self.qs.value(SETTINGS_SCOPE + "pace", "Normal")))))
        ctl.addWidget(self.pace)
        ctl.addStretch(1)
        self.btn_run = QPushButton("\u25B6  Run")
        self.btn_run.setObjectName("primary")
        self.btn_run.clicked.connect(self.on_run)
        self.btn_replay = QPushButton("Replay")
        self.btn_replay.clicked.connect(self.replay)
        ctl.addWidget(self.btn_run)
        ctl.addWidget(self.btn_replay)
        more = QToolButton()
        more.setText("More \u25BE")
        more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(more)
        menu.addAction("Plan sites in the side panel", lambda: self.on_panel())
        menu.addSeparator()
        menu.addAction("Export open table...", self.export_table)
        menu.addAction("Zoom to wedges", self.zoom_to_wedges)
        menu.addAction("Copy open table", self.copy_table)
        menu.addAction("Open output folder", self.open_folder)
        menu.addSeparator()
        menu.addAction("Remove only older wedge layers", self.remove_older)
        menu.addAction("Remove wedge layers from project", self.remove_layers)
        more.setMenu(menu)
        ctl.addWidget(more)
        self.btn_more = more
        self.btn_help = QPushButton("?")
        self.btn_help.setToolTip("Help for the wedges, in the side panel")
        self.btn_help.setAccessibleName("Help")
        self.btn_help.clicked.connect(lambda checked=False: self.on_help())
        ctl.addWidget(self.btn_help)
        root.addLayout(ctl)

        # stage + results
        self.stage = Stage()
        self.tabs = QTabWidget()
        self.wedge_table = make_table(["Cell", "BCF", "Band", "Azimuth", "Beam", "Width", "Join pass", "Days", "Vendor"],
                                      (3, 5, 6, 7), self.on_wedge_click)
        self.unm_table = make_table(["Cell", "BCF", "Days", "Vendor"], (2,))
        self.attr_table = make_table(core.ATTR_HEADERS, tuple(i for i, h in enumerate(core.ATTR_HEADERS)
                                                              if h in INT_HEADERS or h in FLOAT_HEADERS))
        self.summary = QTextBrowser()
        self.summary.setOpenExternalLinks(True)
        self.f_search = QLineEdit()
        self.f_search.setPlaceholderText("Search wedges...")
        self.f_search.setClearButtonEnabled(True)
        self.f_search.textChanged.connect(self.show_wedges)
        wpage = QWidget()
        wl = QVBoxLayout(wpage)
        wl.setContentsMargins(6, 6, 6, 6)
        wl.addWidget(self.f_search)
        wl.addWidget(self.wedge_table, 1)
        self.tabs.addTab(wpage, "Wedges (0)")
        self.tabs.addTab(self.searchable(self.unm_table, "Search unmatched cells...", 1), "Unmatched (0)")
        self.tabs.addTab(self.searchable(self.attr_table, "Search the table...", 2), "Table (0)")
        self.tabs.addTab(self.summary, "Summary")
        self.split = QSplitter(Qt.Orientation.Vertical)
        self.split.addWidget(self.stage)
        self.split.addWidget(self.tabs)
        self.split.setChildrenCollapsible(True)
        self.split.setStretchFactor(0, 1)
        self.split.setSizes([900, 0])
        self.split.setMinimumHeight(330)      # small enough for a laptop, the results take their room from the diagram
        root.addWidget(self.split, 1)
        self.drawer = QPushButton("\u25B2  Results  \u2013  appear here after a run")
        self.drawer.setObjectName("drawer")
        self.drawer.setCursor(Qt.CursorShape.PointingHandCursor)
        self.drawer.clicked.connect(self.toggle_results)
        self.drawer_open, self.drawer_new = False, False
        self._blink = QTimer(self)
        self._blink.setInterval(550)
        self._blink.timeout.connect(self._blink_tick)
        root.addWidget(self.drawer)
        self.status = QLabel("Choose the weekly file and the masterlist (Excel or CSV), then press Run.")
        self.status.setObjectName("tag")
        self.status.setWordWrap(True)         # a long message must not make the window wider than the screen
        root.addWidget(self.status)
        self.stage.on_pick = self.on_map_pick
        self.apply_theme()
        self._anim = None
        self._reset_stage()

    def searchable(self, view, hint, tab_index):
        """A table with a search box above it; the box filters every column."""
        view.proxy.setFilterCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
        view.proxy.setFilterKeyColumn(-1)
        box = QLineEdit()
        box.setPlaceholderText(hint)
        box.setClearButtonEnabled(True)
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.setContentsMargins(6, 6, 6, 6)
        lay.addWidget(box)
        lay.addWidget(view, 1)
        names = {1: "Unmatched", 2: "Table"}

        def changed(text):
            view.proxy.setFilterFixedString(text.strip())
            total = view.src.rowCount()
            shown = view.proxy.rowCount()
            self.tabs.setTabText(tab_index, "%s (%s)" % (names[tab_index], shown if shown == total else "%d of %d" % (shown, total)))
            if self.res is not None:
                self.drawer.setText(self._drawer_text())
        box.textChanged.connect(changed)
        view.search_box = box
        return page

    # ------------------------------------------------------------ theme
    def apply_theme(self):
        self.dark = is_dark_theme()
        stage_mod.set_theme(self.dark)
        self.setStyleSheet(make_style(self.dark) + arrow_style())
        self.stage.update()

    def showEvent(self, e):
        if is_dark_theme() != getattr(self, "dark", None):
            self.apply_theme()
        super().showEvent(e)

    # ------------------------------------------------------------ small helpers
    def _file_chosen(self, chip):
        self.qs.remove(SETTINGS_SCOPE + "sheet_" + chip.key)      # a file chosen again: ask for its sheet again

    def _weekly_changed(self, chip):
        self._file_chosen(chip)
        if not self.c_out.path:
            self.c_out.set_path(os.path.dirname(chip.path))

    def _reset_stage(self):
        c = core.DEFAULT_COLS
        self.stage.reset()
        self.stage.set_steps(core.STEP_DEFS)
        self.stage.set_cols([c["m_key%d" % i] for i in (1, 2, 3, 4)])
        self.stage.min_days = self.min_days.value()
        self.stage.set_sub("weekly", os.path.basename(self.c_weekly.path) or "Excel or CSV")
        self.stage.set_sub("master", os.path.basename(self.c_master.path) or "Excel or CSV")
        self.stage.set_sub("mindays", "keep >= %d days" % self.min_days.value())
        self._table_toggled(self.with_table.isChecked())

    def _table_toggled(self, on):
        """The blocks say it too."""
        self.stage.set_sub("export", "indoor + outdoor" if on else "turned off")
        self.stage.set_sub("tableout", "CSV + table layer" if on else "turned off")

    def pace_seconds(self):
        return PACE.get(self.pace.currentData(), 0.65)

    def _pump(self):
        self._last_pump = time.monotonic()
        QApplication.processEvents()

    def toggle_results(self):
        self._open_results(not self.drawer_open)

    def _blink_tick(self):
        self.drawer.setProperty("pulse", not self.drawer.property("pulse"))
        self.drawer.style().unpolish(self.drawer)
        self.drawer.style().polish(self.drawer)

    def _drawer_text(self):
        if self.res is None:
            return "\u25B2  Results  \u2013  appear here after a run"
        n = self.tabs.count()
        parts = "   \u00B7   ".join(self.tabs.tabText(i) for i in range(n - 1))
        return ("\u25BC  Hide results" if self.drawer_open else "\u25B2  Show results") + "   \u2013   " + parts

    def _open_results(self, open_=True):
        self.drawer_open = bool(open_)
        if open_:
            self._blink.stop()
            self.drawer.setProperty("pulse", False)
            self.drawer.setProperty("fresh", False)
        self.drawer.setText(self._drawer_text())
        self.drawer.style().unpolish(self.drawer)
        self.drawer.style().polish(self.drawer)
        total = max(self.split.height(), 600)
        target = int(total * 0.36) if open_ else 0
        cur = self.split.sizes()
        if self._anim is not None:
            self._anim.stop()
            self._anim.deleteLater()
        self._anim = QVariantAnimation(self)
        self._anim.setDuration(550)
        self._anim.setStartValue(float(cur[1]))
        self._anim.setEndValue(float(target))
        self._anim.valueChanged.connect(lambda v: self.split.setSizes([max(1, total - int(v)), int(v)]))
        self._anim.start()

    # ------------------------------------------------------------ the pipeline talks to us through these
    def _overall(self, key, frac):
        pass

    stopped = Cancelled                       # what tick() raises after Cancel

    def begin(self, key):
        self._cur = key
        self._t_step = time.monotonic()
        self.stage.begin(key)
        self.status.setText("Step %d of %d: %s" % (STEP_ORDER.index(key) + 1, len(STEP_ORDER), self.stage.index[key].title))
        self._pump()

    def tick(self, done, total):
        if self._cur is None:
            return
        self.stage.progress(self._cur, (done / total) if total else 1.0)
        # drawing takes about a tenth of the time, so a large screen does not slow the run down
        if time.monotonic() - self._last_pump > max(0.04, 8 * self.stage.paint_ema):
            self._pump()
        if self.cancel_flag:
            raise Cancelled()

    def _wait_pace(self, key):
        pace = self.pace_seconds()
        if pace <= 0:
            return
        base = self.stage.index[key].frac or 0.0
        while True:
            el = time.monotonic() - self._t_step
            if el >= pace:
                break
            self.stage.progress(key, max(base, el / pace))
            self._pump()
            time.sleep(0.01)
            if self.cancel_flag:
                raise Cancelled()

    def end(self, key, detail="", data=None):
        self._wait_pace(key)
        self.stage.end(key, detail)
        self.stage.feed(key, data or {})
        self.step_log.append(("end", key, detail, data))
        self._pump()

    def skip(self, key, detail=""):
        self._cur = key
        self._t_step = time.monotonic()
        self.stage.begin(key)
        self._wait_pace(key)
        self.stage.skip(key, detail)
        self.step_log.append(("skip", key, detail, None))
        self._pump()

    def log(self, msg):
        pass

    # ------------------------------------------------------------ run
    def on_run(self):
        if self.busy:
            self.cancel_flag = True
            self.status.setText("Cancelling...")
            return
        self.build()

    @staticmethod
    def where(table):
        return (", sheet %s" % table.sheet if table.sheet else "") + (", header on line %d" % (table.skipped + 1) if table.skipped else "")

    def kept_file(self, key):
        """Where the rows of the last workbook are kept. The masterlist is often the same for weeks."""
        return kept_file(self.keep_in, key)

    def sheet_of(self, chip, wanted):
        """The sheet of a workbook to read, None for a CSV or when no sheet fits. Asks only when more than one fits, and
        remembers the answer for this file as long as it has the same sheets."""
        fits = core.sheets_that_fit(chip.path, wanted, self.tick)
        if not fits or len(fits) == 1:
            return next(iter(fits), None) if fits else None
        names, setting = list(fits), SETTINGS_SCOPE + "sheet_" + chip.key
        known = chosen_sheet(chip.key, chip.path, names)
        if known is not None:
            return known
        days = [core.newest_day(fits[n]) for n in names]
        labels = [n + (" (up to %s)" % d.strftime("%d %b %Y").lstrip("0") if d else "") for n, d in zip(names, days)]
        newest = max(range(len(names)), key=lambda i: (days[i] is not None, days[i] or 0, -i))
        label, yes = QInputDialog.getItem(
            self, "Choose the sheet", "%s has %d sheets that fit.\nWhich one is the %s?" % (
                os.path.basename(chip.path), len(names), {"weekly": "weekly assessment", "master": "masterlist"}[chip.key]), labels, newest, False)
        if not yes or self.cancel_flag:
            raise Cancelled()
        name = names[labels.index(label)]
        self.qs.setValue(setting, json.dumps([chip.path, names, name]))
        return name

    def _set_busy(self, on):
        self.busy = on
        self.cancel_flag = False
        self.btn_run.setText("\u25A0  Cancel" if on else "\u25B6  Run")
        self.btn_run.setObjectName("danger" if on else "primary")
        self.btn_run.setStyle(self.btn_run.style())
        self.setStyleSheet(make_style(self.dark) + arrow_style())
        self.btn_run.setEnabled(True)         # a replay turns it off
        for w in (self.c_weekly, self.c_master, self.c_sources, self.c_out, self.min_days, self.with_table, self.pace, self.btn_replay):
            w.setEnabled(not on)

    def build(self):
        weekly_path, master_path = self.c_weekly.path, self.c_master.path
        if not (os.path.isfile(weekly_path) and os.path.isfile(master_path)):
            self.status.setText("Choose both files first (Weekly and Masterlist).")
            return
        out_dir = self.c_out.path if os.path.isdir(self.c_out.path) else os.path.dirname(weekly_path)
        problem = layers.cannot_write(out_dir)
        if problem:                           # say it now, not after the whole run
            self.status.setText(problem)
            iface.messageBar().pushWarning("Cells Interfered Wedge", problem)
            return
        self.c_out.set_path(out_dir)
        settings = {"min_days": self.min_days.value(), "table": self.with_table.isChecked()}
        for k, v in (("weekly", weekly_path), ("master", master_path), ("outdir", out_dir),
                     ("min_days", settings["min_days"]), ("table", settings["table"]), ("pace", self.pace.currentData())):
            self.qs.setValue(SETTINGS_SCOPE + k, v)
        now = datetime.datetime.now()
        while True:                           # a run that was cancelled in this second has files with this name already
            stamp = now.strftime("%Y%m%d_%H%M%S")
            if not any(os.path.exists(os.path.join(out_dir, n % stamp)) for n in ("cells_interfered_wedge_%s.gpkg", "still_unmatched_%s.csv")):
                break
            now += datetime.timedelta(seconds=1)
        self.step_log = []
        self._open_results(False)
        self._reset_stage()
        self._set_busy(True)
        heavy_start()
        try:
            self.begin("read_w")
            c = core.DEFAULT_COLS
            w_wanted, m_wanted = [c["w_cell"], c["w_days"]], core.MASTER
            # both questions come at the start, so that the person can leave the run alone after them
            w_sheet, m_sheet = self.sheet_of(self.c_weekly, w_wanted), self.sheet_of(self.c_master, m_wanted)
            weekly = core.read_table(weekly_path, WEEKLY_HEADER_SKIP, w_wanted, self.tick, sheet=w_sheet,
                                     kept=self.kept_file("weekly"))
            self.end("read_w", "%s rows, %d columns%s" % (format(len(weekly.rows), ","), len(weekly.headers),
                     self.where(weekly)),
                     {"rows": len(weekly.rows)})
            self.begin("read_m")
            master = core.read_table(master_path, None, m_wanted, self.tick, core.master_columns, m_sheet, self.kept_file("master"))
            self.end("read_m", "%s rows, %d columns%s" % (format(len(master.rows), ","), len(master.headers),
                     self.where(master)),
                     {"rows": len(master.rows)})
            res = core.run_pipeline(weekly, master, core.DEFAULT_COLS, settings, cb=self)
            self.res = res
            self.stage.set_map(res["wedges"])

            self.begin("wedges")
            wl, tl, failed = layers.make_layers(res, settings, self)
            self.end("wedges", "%s wedges built" % format(wl.featureCount(), ","), {"wedges": wl.featureCount()})

            self.begin("save")
            out = layers.save_outputs(res, wl, tl, out_dir, stamp, self)
            out["week"] = core.week_of_file(weekly)
            self.out = out
            self.end("save", ("2 CSV files" if settings["table"] else "1 CSV file") + (" + GeoPackage" if out["gpkg"] else ""),
                     {"rows": res["stats"]["table_rows"] if settings["table"] else 0})

            if wl.featureCount() == 0:
                self.skip("layers", "no wedges to draw")
                self.wedge_layer = None
            else:
                self.begin("layers")
                self.tick(0, 1)               # the last moment to cancel: from here on the old wedges are replaced
                self.btn_run.setEnabled(False)
                self.wedge_layer = layers.add_to_map(out, settings, stamp, res["table_areas"])
                self.end("layers", ("table + wedge layer" if settings["table"] else "wedge layer")
                         + (" updated" if out["renewed"] else " added to the project"), {})

            self.fill_tables(res)
            self._pump()                      # a breath between the long steps, so the window keeps moving
            self.fill_summary(res, settings, stamp, out_dir)
            st = res["stats"]
            self.status.setText("Done: %s wedges from %s weekly rows, %s cells unmatched. The map stays where it was. "
                                "Click a wedge row to zoom to it, or choose More > Zoom to wedges."
                                % (format(st["wedges"], ","), format(st["weekly_kept"], ","), format(st["unmatched_cells"], ",")))
            if st["bad_coords"] and not st["wedges"]:
                self.status.setText("Done: no wedges. The %s outdoor cells have no azimuth, or a latitude and longitude that can't be right "
                                    "(empty, zero, swapped or in meters). Check these columns of the masterlist." % format(st["bad_coords"], ","))
            self._pump()
            self.on_done(self.wedge_layer, weekly, master, out_dir, stamp)
            self.stage.celebrate()
            self.drawer.setText(self._drawer_text())
            self.drawer.setProperty("fresh", True)
            self.drawer.style().unpolish(self.drawer)
            self.drawer.style().polish(self.drawer)
            self._blink.start()
        except Cancelled:
            if sip.isdeleted(self):           # QGIS was closed, or the plugin updated, during the run
                return
            self.stage.fail(self._cur, "Cancelled")
            self.status.setText("Cancelled.")
        except Exception as e:
            if sip.isdeleted(self):
                return
            text = str(e)
            if isinstance(e, PermissionError):
                text = "%s is in use or locked. Close it in Excel and run again." % os.path.basename(str(e.filename or "A file"))
            elif isinstance(e, MemoryError):
                text = "This computer has not enough free memory. Close other programs and run again."
            self.stage.fail(self._cur, text)
            self.status.setText("Stopped: %s" % text)
            print("Cells Interfered Wedge failed:\n" + traceback.format_exc())
            try:
                iface.messageBar().pushWarning("Cells Interfered Wedge", text)
            except Exception:
                pass
        finally:
            heavy_end()
            if not sip.isdeleted(self):
                self._set_busy(False)

    def replay(self):
        if self.busy or not self.step_log:
            self.status.setText("Nothing to replay yet. Press Run first.")
            return
        log, self.step_log = list(self.step_log), []
        self._set_busy(True)
        self.btn_run.setEnabled(False)
        try:
            self._reset_stage()
            self.stage.set_map(self.res["wedges"] if self.res else [])
            pace = self.pace_seconds() or 0.35
            for kind, key, detail, data in log:
                self._cur = key
                self._t_step = time.monotonic()
                self.stage.begin(key)
                self.status.setText("Replay: %s" % self.stage.index[key].title)
                t0 = time.monotonic()
                while time.monotonic() - t0 < pace:
                    self.stage.progress(key, (time.monotonic() - t0) / pace)
                    self._pump()
                    time.sleep(0.01)
                if kind == "skip":
                    self.stage.skip(key, detail)
                else:
                    self.stage.end(key, detail)
                    self.stage.feed(key, data or {})
                self.step_log.append((kind, key, detail, data))
            self.stage.celebrate()
            self.status.setText("Replay finished.")
        except Exception as e:
            if not sip.isdeleted(self):
                self.status.setText("Replay stopped: %s" % e)
        finally:
            if not sip.isdeleted(self):
                self._set_busy(False)

    # ------------------------------------------------------------ tables
    def territory_changed(self):
        """Also called when the window opens: a closed window does not make the click wait."""
        if self.res and not self.busy and self.isVisible() and self.filled != self.territory.chosen:
            self.fill_tables(self.res, fit=False)

    def fill_tables(self, res, fit=True):
        """fit=False: the same run with other rows, so the columns keep their widths."""
        if self.territory is not None:
            self.filled = self.territory.chosen
            self.fits = self.territory.picker(set(res["table_areas"]) | set(res["unmatched_areas"]))
        for v in (self.unm_table, self.attr_table):
            v.search_box.clear()
        self.show_wedges(None, fit)
        rows = [(r.get(res["unmatched_cell_col"], ""), r.get(res["unmatched_bcf_col"], "") if res["unmatched_bcf_col"] else "",
                 r.get(res["unmatched_days_col"], ""), area.vendor)
                for r, area in zip(res["unmatched"], res["unmatched_areas"]) if self.fits(area)]
        set_table(self.unm_table, rows, fit=fit)
        self.tabs.setTabText(1, "Unmatched (%d)" % len(rows))
        self._pump()
        rows = [r for r, area in zip(res["table_rows"], res["table_areas"]) if self.fits(area)]
        set_table(self.attr_table, rows, fit=fit)
        self.tabs.setTabText(2, "Table (%d)" % len(rows))

    def show_wedges(self, text=None, fit=True):
        if not self.res:
            return
        q = self.f_search.text().strip().lower()
        rows, payload = [], []
        for i, w in enumerate(self.res["wedges"]):
            if not self.fits(w["area"]):
                continue
            if q and q not in (w["cell"] + " " + w["bcf"] + " " + w["transceiver"]).lower():
                continue
            rows.append((w["cell"], w["bcf"], w["band"], "%.0f" % w["azimuth"], w["beam_type"],
                         "%g" % w["beam_width"], w["matched_by"], w["days"], w["area"].vendor))
            payload.append(i)
        set_table(self.wedge_table, rows, payload, fit=fit and text is None)
        self.tabs.setTabText(0, "Wedges (%d)" % len(rows))

    def site_wedges(self, i):
        """Every wedge of the same site as wedge i (same BCF, else same coordinates)."""
        recs = self.res["wedges"]
        r = recs[i]
        key = r.get("bcf")
        if key:
            return [x for x in recs if x.get("bcf") == key]
        return [x for x in recs if x["lat"] == r["lat"] and x["lon"] == r["lon"]]

    def on_map_pick(self, i):
        """A wedge was clicked on the little map: show its whole site on the real QGIS map."""
        if not self.res or i >= len(self.res["wedges"]):
            return
        group = self.site_wedges(i)
        w = self.res["wedges"][i]
        if len(group) > 1:
            self.status.setText("%s: %d wedges (%s)" % (w.get("bcf") or w["cell"], len(group), ", ".join(x["cell"] for x in group[:6])
                                                       + (" ..." if len(group) > 6 else "")))
        else:
            self.status.setText("%s  |  %s  |  azimuth %.0f  |  %s  |  %s days" % (w["cell"], w["band"], w["azimuth"], w["beam_type"], w["days"]))
        try:
            layers.zoom_to_wedges(iface, group)
        except Exception:
            print(traceback.format_exc())

    def on_wedge_click(self, view, src_row):
        if not self.res or src_row < 0:
            return
        try:
            i = view.src.payload[src_row]
            self.stage.select_wedge(i)
            layers.zoom_to_wedges(iface, self.site_wedges(i))
        except Exception:
            print(traceback.format_exc())

    # ------------------------------------------------------------ summary
    def fill_summary(self, res, settings, stamp, out_dir):
        st = res["stats"]
        n = lambda v: format(int(v), ",")

        def tbl(rows):
            return "<table cellspacing='0' cellpadding='3' width='100%%'>%s</table>" % "".join(
                "<tr><td>%s</td><td align='right'><b>%s</b></td></tr>" % (escape(str(a)), escape(str(b))) for a, b in rows)
        c_h, c_l, c_w = (("#b2ff59", "#7cc4ff", "#ffca28") if self.dark else ("#33691e", "#1565c0", "#b26a00"))
        h = lambda t: "<h4 style='color:%s;margin:10px 0 2px 0'>%s</h4>" % (c_h, escape(t))
        look = [("Join pass %d: %s%s" % (l["pos"], l["name"], "" if l["found"] else " (column not found)"), n(l["matched"]))
                for l in res["lookups"]]
        link = lambda p: "<a style='color:%s' href='%s'>%s</a>" % (c_l, QUrl.fromLocalFile(p).toString(), escape(os.path.basename(p)))
        files = [link(p) for p in (self.out.get("attr"), self.out.get("unmatched"), self.out.get("gpkg")) if p]
        html = ["<h3 style='color:%s;margin:0'>%s wedges</h3><span>from %s weekly rows, run %s</span>"
                % (c_h, n(st["wedges"]), n(st["weekly_total"]), escape(stamp)),
                h("Weekly rows"),
                tbl([("Total", n(st["weekly_total"])), ("Kept (%d days or more)" % settings["min_days"], n(st["weekly_kept"]))]
                    + look + [("Unmatched rows", n(st["unmatched_rows"])), ("Unmatched cells", n(st["unmatched_cells"]))]),
                h("Merged table"),
                tbl([("Rows (one per beam)", n(st["table_rows"])), ("Cells", n(st["matched_cells"])),
                     ("Outdoor wedges", n(st["wedges"])), ("Indoor / other", n(st["indoor_other"])),
                     ("Outdoor but no azimuth or coordinates", n(st["bad_coords"]))]),
                h("Wedges by beam type"),
                tbl([(k, n(v)) for k, v in sorted(res["beam_counts"].items())] or [("none", "0")]),
                h("Wedges by band"),
                tbl([(k, n(v)) for k, v in sorted(res["band_counts"].items())] or [("none", "0")]),
                h("Model settings used"),
                tbl([("Beam widths", "%g / %g / %g" % (core.WIDTH_STD, core.WIDTH_TWIN, core.WIDTH_QUAD)),
                     ("Radius", "%g degrees (about 72 m)" % core.RADIUS_DEG), ("Style", layers.find_style() or "built-in colours")]),
                h("Files"), "<p>%s</p>" % "<br>".join(files),
                "<p><a style='color:%s' href='%s'>Open output folder</a></p>" % (c_l, QUrl.fromLocalFile(out_dir).toString())]
        if self.out.get("gpkg_error"):
            html.append("<p style='color:%s'>GeoPackage not saved: %s. The layers on the map are temporary.</p>" % (c_w, escape(self.out["gpkg_error"])))
        self.summary.setHtml("".join(html))

    # ------------------------------------------------------------ actions
    def _current(self):
        i = self.tabs.currentIndex()
        tbl = {0: ("wedges", self.wedge_table), 1: ("unmatched", self.unm_table), 2: ("table", self.attr_table)}.get(i)
        return (tbl[0], table_data(tbl[1])) if tbl else (None, ([], []))

    def export_table(self):
        name, (heads, rows) = self._current()
        if not name or not rows:
            self.status.setText("Open the Wedges, Unmatched or Table tab (with rows in it) to export.")
            return
        default = os.path.join(self.c_out.path or os.path.expanduser("~"), "%s_%s" % (name, datetime.date.today().strftime("%Y%m%d")))
        path, chosen = QFileDialog.getSaveFileName(self, "Export " + name, default, "Excel workbook (*.xlsx);;CSV file (*.csv)")
        if not path:
            return
        if not path.lower().endswith((".xlsx", ".csv")):
            path += ".csv" if "csv" in chosen.lower() else ".xlsx"
        try:
            if path.lower().endswith(".csv"):
                core.write_csv(path, heads, rows)
            else:
                ok, msg = write_xlsx(path, name, heads, rows)
                if not ok:
                    path = path[:-5] + ".csv"
                    core.write_csv(path, heads, rows)
                    QMessageBox.warning(self, "Export", "Excel export failed (%s).\nSaved as CSV instead:\n%s" % (msg, path))
            self.status.setText("Saved: " + path)
        except Exception as e:
            QMessageBox.warning(self, "Export", "Could not save the file. Is it open in Excel?\n" + str(e))

    def copy_table(self):
        name, (heads, rows) = self._current()
        if not name:
            self.status.setText("Open the Wedges, Unmatched or Table tab first.")
            return
        QApplication.clipboard().setText("\n".join(["\t".join(heads)] + ["\t".join(r) for r in rows]))
        self.status.setText("Table copied. Paste it into Excel.")

    def open_folder(self):
        if self.c_out.path and os.path.isdir(self.c_out.path):
            QDesktopServices.openUrl(QUrl.fromLocalFile(self.c_out.path))

    def zoom_to_wedges(self):
        layer = self.wedge_layer
        if layer is None or sip.isdeleted(layer):      # it can be removed in the Layers panel too
            self.wedge_layer = None
            self.status.setText("No wedge layer in the project. Press Run first.")
            return
        layers.zoom_to(iface, layer)

    def remove_older(self):
        k = layers.remove_older()
        self.status.setText("Removed %s of earlier runs. The files are still in the output folder." % counted(k, "layer") if k
                            else "No layers of earlier runs in the project.")

    def remove_layers(self):
        k = layers.remove_layers()
        self.wedge_layer = None
        self.status.setText("Removed %s from the project." % counted(k, "layer") if k else "No wedge layers in the project.")
