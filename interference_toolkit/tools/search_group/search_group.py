import csv
import html
import json
import math
import os
import re
from datetime import datetime

from qgis.PyQt.QtCore import Qt, QSettings, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon, QKeySequence
from qgis.PyQt.QtWidgets import (QAction, QApplication, QCheckBox, QComboBox,
                                 QFileDialog, QInputDialog, QLabel, QMenu, QPlainTextEdit, QPushButton,
                                 QShortcut, QTreeWidget, QTreeWidgetItem, QVBoxLayout,
                                 QWidget)
from qgis.core import (QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsCsException,
                       QgsFeatureRequest, QgsProject, QgsReadWriteContext, QgsRectangle,
                       QgsRuleBasedRenderer, QgsVectorLayer, QgsWkbTypes, NULL)
from qgis.gui import QgsCollapsibleGroupBox
from qgis.PyQt.QtWidgets import QFormLayout
from qgis.utils import iface

from ...layer_cache import LAYERS, Slices
from ...turns import goes_first
from ...ui import motion
from ...ui.widgets import PanelShell, StackBar, compact, counted, row
from ..site_circles.site_circles import build_places, needs_places
from .close_names import suggest

SETTING = "search_group/last_group"
MAX_ROWS = 1000
HISTORY = "search_group/history"
MAX_HISTORY = 10
SHORTCUT = "Ctrl+Alt+F"
ICON_PATH = os.path.join(os.path.dirname(__file__), "search_group.svg")


STEP = 500                # rows to read at a time
KEEP_TEXT = 500000        # the text of larger layers is read again for each search, it would take too much memory
WORTH_WARMING = 5000      # rows. Smaller layers are read in no time, and circles must not be read while they are saved


def read_text(layer):
    """Every row as text, for LAYERS: [(feature ids, rows)]. The columns of a row are joined with \x1f."""
    out = []
    for ids, rows in _read_blocks(layer):
        out.append((ids, rows))
        yield
    return out


def _read_blocks(layer):
    ids, rows = [], []
    for feature in layer.getFeatures(QgsFeatureRequest().setFlags(QgsFeatureRequest.NoGeometry)):
        ids.append(feature.id())
        # comparing with NULL is slow, and most values are text or numbers
        rows.append("\x1f".join([v if type(v) is str else str(v) if type(v) in (int, float) else
                                 "" if v == NULL else str(v) for v in feature.attributes()]))
        if len(ids) == STEP:
            yield ids, rows
            ids, rows = [], []
    if ids:
        yield ids, rows


def read_words(path):
    """The text of a file, in the ways that Excel and Notepad save it. None when it is no text."""
    with open(path, "rb") as f:
        data = f.read()
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):     # "Unicode text" of Excel
        return data.decode("utf-16", "replace")
    if b"\0" in data[:4096] or data[:2] == b"PK":   # an Excel workbook, for example
        return None
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def text_blocks(layer, tick):
    """The rows of a layer as text. Reading a layer takes most of a search, so the next search uses the same text."""
    if 0 <= layer.featureCount() <= KEEP_TEXT:
        yield from LAYERS.read(layer, "text", read_text, tick) or []
        return
    for block in _read_blocks(layer):
        if not tick():
            return
        yield block


def candidates(blocks, any_term, progress):
    """(feature id, columns) of each row that holds a term somewhere."""
    for ids, rows in blocks:
        if progress.canceled:
            return
        progress.pump()
        if any_term("\n".join(rows).lower()):
            for fid, text in zip(ids, rows):
                if any_term(text.lower()):
                    yield fid, text.split("\x1f")


def zoom_to_feature(layer, feature):
    """What zoomToFeatureIds() of the map does. That reads a layer without a spatial index twice, which takes
    seconds with a large CSV file, so those use the index that the plugin has made."""
    canvas = iface.mapCanvas()
    if not needs_places(layer) or layer.geometryType() != QgsWkbTypes.PointGeometry or not feature.hasGeometry():
        canvas.zoomToFeatureIds(layer, [feature.id()])
        return
    index = LAYERS.get(layer, "places", build_places)[0]
    here = feature.geometry().boundingBox().center()
    around = canvas.mapSettings().mapToLayerCoordinates(layer, canvas.extent()).scaled(0.05, here)
    nearest, count = None, 0
    while nearest is None and count < 1000:   # more and more, as many cells can share one place
        count = count * 4 or 16
        spots = [index.geometry(i).boundingBox().center() for i in index.nearestNeighbor(here, count)]
        spots = [p for p in spots if here.sqrDist(p) > 1e-15]
        nearest = min(spots, key=here.sqrDist, default=None)
    if nearest is not None and not around.contains(nearest):
        nearest = None
    center = canvas.mapSettings().layerToMapCoordinates(layer, here)
    box = QgsRectangle(center, center)
    if nearest is not None:                   # close enough to see it apart from the one beside it
        box.combineExtentWith(canvas.mapSettings().layerToMapCoordinates(layer, nearest))
        box.scale(5, center)
    canvas.zoomToFeatureExtent(box)


def with_progress(task):
    """Always re-enable the panel, even if the task fails or returns early."""
    def wrapper(self, *args):
        try:
            return task(self)
        finally:
            self.progress.finish()
    return wrapper


class SearchGroupPage(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.groups = {}
        self.matches = []  # (layer_id, feature_id, field, value)
        self.original_styles = {}  # layer_id -> renderer before filtering

        self.group_box = QComboBox()
        self.field_box = QComboBox()
        self.text_box = QPlainTextEdit()
        self.text_box.setPlaceholderText(
            "One or more terms, separated by commas or new lines.\nCtrl+Enter to search.")
        self.text_box.setMaximumHeight(90)
        self.history_box = QComboBox()
        load_button = QPushButton("Load terms from file")
        self.only_button = QPushButton("Show only matches")
        self.only_button.setCheckable(True)
        save_button = QPushButton("Save matches as new layer")
        self.exact = QCheckBox("Exact match")
        self.visible_only = QCheckBox("Visible layers only")
        search_button = QPushButton("Search")
        zoom_button = QPushButton("Zoom to all matches")
        export_button = QPushButton("Export to CSV")
        clear_button = QPushButton("Clear")
        more = QgsCollapsibleGroupBox("More actions")
        more_layout = QVBoxLayout(more)
        for w in (load_button, save_button, export_button):
            more_layout.addWidget(w)
        self.status = QLabel()
        self.status.setWordWrap(True)
        self.results = QTreeWidget()
        self.results.setHeaderLabels(["Layer", "Match"])
        self.results.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)

        box = QWidget()
        layout = QVBoxLayout(box)
        layout.setSpacing(8)

        for combo in (self.group_box, self.field_box, self.history_box):
            compact(combo)

        form = QFormLayout()
        form.addRow("Group", self.group_box)
        form.addRow("Field", self.field_box)
        layout.addLayout(form)

        layout.addWidget(self.history_box)
        layout.addWidget(self.text_box)
        layout.addLayout(row(self.exact, self.visible_only))

        search_button.setObjectName("primary")
        layout.addLayout(row(search_button, clear_button))
        layout.addWidget(self.status)
        self.close_text = QLabel()            # names close to the terms that were not found
        self.close_text.setWordWrap(True)
        self.close_text.setTextFormat(Qt.TextFormat.RichText)
        self.close_text.linkActivated.connect(self.use_close)
        self.close_text.hide()
        self.close, self.finder = {}, Slices(self)
        layout.addWidget(self.close_text)
        self.bar = StackBar()  # matches per layer
        layout.addWidget(self.bar)
        layout.addWidget(self.results, 1)
        layout.addLayout(row(zoom_button, self.only_button))
        layout.addWidget(more)

        self.results.setAlternatingRowColors(True)
        self.results.setRootIsDecorated(False)
        self.results.setColumnWidth(0, 130)
        self.results.setMinimumHeight(150)
        self.shell = PanelShell(box, QIcon(ICON_PATH), "Search",
                                "one layer group, one term or a list", "matches")
        self.progress = self.shell.progress
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.shell)
        more.setCollapsed(True)

        search_button.clicked.connect(self.search)
        load_button.clicked.connect(self.load_terms)
        save_button.clicked.connect(self.save_layers)
        self.only_button.toggled.connect(self.toggle_only)
        self.history_box.activated.connect(self.use_history)
        clear_button.clicked.connect(self.clear_all)
        QgsProject.instance().cleared.connect(self.reset)
        QgsProject.instance().cleared.connect(self.progress.cancel)
        QgsProject.instance().layersWillBeRemoved.connect(self.progress.cancel)
        QgsProject.instance().writeMapLayer.connect(self.keep_original_style)
        zoom_button.clicked.connect(self.zoom_all)
        export_button.clicked.connect(self.export_csv)
        for keys in ("Ctrl+Return", "Ctrl+Enter"):
            shortcut = QShortcut(QKeySequence(keys), self.text_box)
            shortcut.setContext(Qt.ShortcutContext.WidgetShortcut)
            shortcut.activated.connect(self.search)
        self.group_box.activated.connect(self.group_chosen)
        self.typed = QTimer(self)             # a term is being typed: a good moment to read the layers for the search
        self.typed.setSingleShot(True)
        self.typed.setInterval(300)
        self.typed.timeout.connect(self.read_ahead)
        self.text_box.textChanged.connect(self.typed.start)
        self.results.itemClicked.connect(self.go_to)
        self.results.customContextMenuRequested.connect(self.show_menu)

        # opening a project changes the groups hundreds of times, so read them once when that is over
        self.later = QTimer(self)
        self.later.setSingleShot(True)
        self.later.setInterval(150)
        self.later.timeout.connect(self.refresh_groups)
        root = QgsProject.instance().layerTreeRoot()
        for signal in (root.addedChildren, root.removedChildren, root.nameChanged):
            signal.connect(self.groups_changed)
        self.refresh_groups()
        self.refresh_history()

    # ---------- groups and fields ----------
    def groups_changed(self, *args):
        self.later.start()

    def refresh_groups(self, *args):
        self.later.stop()
        self.groups = {}
        root = QgsProject.instance().layerTreeRoot()

        def walk(parent, prefix):
            for node in parent.children():
                if root.isGroup(node):
                    path = prefix + node.name()
                    label, n = path, 2
                    while label in self.groups:
                        label, n = f"{path} ({n})", n + 1
                    self.groups[label] = node
                    walk(node, path + " / ")

        walk(root, "")
        self.group_box.clear()
        self.group_box.addItems(list(self.groups))
        index = self.group_box.findText(QSettings().value(SETTING, ""))
        if index >= 0:
            self.group_box.setCurrentIndex(index)
        self.refresh_fields()

    def group_chosen(self, *args):
        QSettings().setValue(SETTING, self.group_box.currentText())
        self.refresh_fields()

    def layers(self):
        if self.later.isActive():             # a group may be gone already
            self.refresh_groups()
        group = self.groups.get(self.group_box.currentText())
        if group is None:
            return []
        return [n for n in group.findLayers() if isinstance(n.layer(), QgsVectorLayer)]

    def read_ahead(self):
        """Read the text of the large layers in small pieces, so the search itself takes less time."""
        if not self.text_box.toPlainText().strip():
            return
        for node in self.layers():
            if self.visible_only.isChecked() and not node.isVisible():
                continue
            if WORTH_WARMING <= node.layer().featureCount() <= KEEP_TEXT:
                LAYERS.warm(node.layer(), "text", read_text)

    def refresh_fields(self):
        current = self.field_box.currentText()
        names = sorted({f.name() for n in self.layers() for f in n.layer().fields()})
        self.field_box.clear()
        self.field_box.addItems(["All fields"] + names)
        self.field_box.setCurrentIndex(max(0, self.field_box.findText(current)))

    # ---------- search ----------
    @with_progress
    @goes_first
    def search(self):
        self.restore_styles()
        self.forget_close()
        self.results.clear()
        self.matches = []
        self.shell.header.set_count(0)
        self.bar.set_parts([])
        terms = {}  # lowercase -> as typed
        for part in re.split(r"[,;\n\t]+", self.text_box.toPlainText()):
            if part.strip():
                terms[part.strip().lower()] = part.strip()
        if not terms or not self.groups:
            self.status.setText("Enter a search term and pick a group.")
            return

        self.add_history(self.text_box.toPlainText().strip())
        QSettings().setValue(SETTING, self.group_box.currentText())
        field = self.field_box.currentText() if self.field_box.currentIndex() > 0 else None
        exact = self.exact.isChecked()
        found = set()
        # all terms in one pattern: with a long pasted list that is far quicker than trying them one by one
        any_term = re.compile("|".join(re.escape(t) for t in terms)).search

        nodes = self.layers()
        for node in nodes:
            node.layer().removeSelection()
        if self.visible_only.isChecked():
            nodes = [n for n in nodes if n.isVisible()]
        total = sum(max(0, n.layer().featureCount()) for n in nodes)
        progress = self.progress
        progress.start("Searching...", total, wait=True)
        done = 0

        for node in nodes:
            layer = node.layer()
            names = [f.name() for f in layer.fields()]
            if field and field not in names:
                continue

            columns = [(name, layer.fields().indexOf(name)) for name in ([field] if field else names)]
            ids = []
            progress.label.setText(f"Searching {layer.name()}...")

            def tick():
                nonlocal done
                done += STEP
                progress.update_to(min(done, total))
                return not progress.canceled

            for fid, row in candidates(text_blocks(layer, tick), any_term, progress):
                first = None
                for name, i in columns:
                    value = row[i]
                    if not value:             # empty, or NULL
                        continue
                    text = value.strip().lower()
                    if exact:
                        hits = [text] if text in terms else []
                    else:
                        hits = [t for t in terms if t in text] if any_term(text) else []
                    if hits:
                        found.update(hits)
                        first = first or (name, value)
                if first:
                    ids.append(fid)
                    self.matches.append((layer.id(), fid) + first)
                    if len(self.matches) <= MAX_ROWS:
                        item = QTreeWidgetItem([layer.name(), f"{first[0]}: {first[1]}"])
                        item.setData(0, Qt.ItemDataRole.UserRole, len(self.matches) - 1)
                        self.results.addTopLevelItem(item)
            if progress.canceled:
                break
            layer.selectByIds(ids)

        if progress.canceled:
            for node in self.layers():
                node.layer().removeSelection()
            self.matches = []
            self.results.clear()
            self.only_button.setChecked(False)
            self.status.setText("Search canceled.")
            return

        self.shell.header.set_count(len(self.matches))
        self.show_spread()
        message = counted(len(self.matches), "match", "matches")
        if len(self.matches) > MAX_ROWS:
            message += f" (list shows first {MAX_ROWS})"
        missing = [shown for low, shown in terms.items() if low not in found]
        if missing:
            message += "\nNot found: " + ", ".join(missing)
            self.finder.start(self.look_for_close(missing, nodes, field, exact), self.show_close)
        self.status.setText(message)
        if self.only_button.isChecked():
            self.apply_filter()

    # ---------- names close to what was not found ----------
    def forget_close(self):
        self.finder.stop()
        self.close = {}
        self.close_text.hide()

    def look_for_close(self, missing, nodes, field, exact):
        """Builder: {term: [names]}. Uses the text that the search has read, so it reads no layer again."""
        out = {}
        for key in [n.layer().id() for n in nodes]:
            layer = QgsProject.instance().mapLayer(key)
            left = [t for t in missing if t not in out]
            if layer is None or not left or not LAYERS.has(layer, "text"):
                continue
            column = layer.fields().indexOf(field) if field else None
            if column == -1:
                continue
            found = yield from suggest(left, LAYERS.get(layer, "text", read_text), column, exact)
            for term, names in found.items():
                names = [n for n in names if not re.search(r"[,;\n\t]", n)]     # those would be cut in two terms
                if names:
                    out[term] = names
        return out

    def show_close(self, found):
        self.close = found
        if not found:
            return
        lines = []
        for n, (term, names) in enumerate(list(found.items())[:10]):
            links = ", ".join('<a style="color:#1e88e5" href="%d/%d">%s</a>' % (n, i, html.escape(name)) for i, name in enumerate(names))
            lines.append("%s: did you mean %s?" % (html.escape(term), links))
        if len(found) > 10:
            lines.append("and %d more" % (len(found) - 10))
        if len(found) > 1:
            lines.append('<a style="color:#1e88e5" href="all">Use the first name of all %d</a>' % len(found))
        self.close_text.setText("<br>".join(lines))
        self.close_text.show()

    def use_close(self, link):
        """Put the name that was clicked in the place of the term, and search again."""
        terms = list(self.close)
        if link == "all":
            swap = {t.lower(): self.close[t][0] for t in terms}
        else:
            n, i = link.split("/")
            swap = {terms[int(n)].lower(): self.close[terms[int(n)]][int(i)]}
        parts = re.split(r"([,;\n\t]+)", self.text_box.toPlainText())
        self.text_box.setPlainText("".join(swap.get(p.strip().lower(), p) for p in parts))
        self.search()

    def show_spread(self):
        """Bar with the matches per layer, and a pulse on each match in view."""
        counts = {}
        for layer_id, *_ in self.matches:
            counts[layer_id] = counts.get(layer_id, 0) + 1
        ranked = sorted(counts.items(), key=lambda c: -c[1])
        parts = [(QgsProject.instance().mapLayer(layer_id).name(), n, StackBar.COLORS[i])
                 for i, (layer_id, n) in enumerate(ranked[:5])]
        if len(ranked) > 5:
            parts.append(("Other layers", sum(n for _, n in ranked[5:]), StackBar.COLORS[5]))
        self.bar.set_parts(parts)
        if not self.matches or not motion.enabled():
            return

        canvas = iface.mapCanvas()
        points = []
        for layer_id in counts:
            layer = QgsProject.instance().mapLayer(layer_id)
            if not layer.isSpatial() or len(points) >= motion.MAX_PULSES:
                continue
            view = QgsCoordinateTransform(
                canvas.mapSettings().destinationCrs(), layer.crs(), QgsProject.instance())
            try:
                area = view.transformBoundingBox(canvas.extent())
                found = []
                if needs_places(layer):       # asking the layer would read the whole file again
                    index = LAYERS.get(layer, "places", build_places)[0]
                    chosen = set(layer.selectedFeatureIds())
                    for i in index.intersects(area):
                        if i in chosen and len(points) + len(found) < motion.MAX_PULSES:
                            found.append(index.geometry(i).pointOnSurface().asPoint())
                    points += motion.to_map(found, layer.crs())
                    continue
                for feature in layer.getSelectedFeatures(QgsFeatureRequest(area)):
                    if feature.hasGeometry():
                        found.append(feature.geometry().pointOnSurface().asPoint())
                    if len(points) + len(found) >= motion.MAX_PULSES:
                        break
                points += motion.to_map(found, layer.crs())
            except QgsCsException:
                continue  # the view is outside what this layer's CRS can show
        points.sort(key=lambda q: q.x())  # the pulses run across the map from the left
        motion.play(motion.Pulses(points))

    # ---------- history ----------
    def history(self):
        return json.loads(QSettings().value(HISTORY, "[]"))

    def add_history(self, text):
        items = [text] + [t for t in self.history() if t != text]
        QSettings().setValue(HISTORY, json.dumps(items[:MAX_HISTORY]))
        self.refresh_history()

    def refresh_history(self):
        self.history_box.clear()
        self.history_box.addItem("Recent searches...")
        for text in self.history():
            label = ", ".join(text.split("\n"))
            self.history_box.addItem(label[:60], text)

    def use_history(self, index):
        if index > 0:
            self.text_box.setPlainText(self.history_box.itemData(index))

    # ---------- load terms ----------
    def load_terms(self):
        path, _ = QFileDialog.getOpenFileName(
            iface.mainWindow(), "Load search terms", "", "CSV or text (*.csv *.txt)")
        if not path:
            return
        try:
            content = read_words(path)
        except OSError as error:
            self.status.setText(f"Could not open file: {error}")
            return
        if content is None:
            self.status.setText("This is not a text or CSV file. In Excel, use Save As > CSV and choose that file.")
            return

        if path.lower().endswith(".csv"):
            rows = list(csv.reader(content.splitlines()))
            if not rows:
                self.status.setText("The file is empty.")
                return
            headers = [f"{i + 1}: {name}" for i, name in enumerate(rows[0])]
            choice, ok = QInputDialog.getItem(
                iface.mainWindow(), "Load terms", "Column (first row is the header):", headers, 0, False)
            if not ok:
                return
            column = headers.index(choice)
            values = [r[column] for r in rows[1:] if len(r) > column]
        else:
            values = content.splitlines()

        values = list(dict.fromkeys(v.strip() for v in values if v.strip()))
        self.text_box.setPlainText("\n".join(values))
        self.status.setText(f"Loaded {counted(len(values), 'term')}.")

    # ---------- show only matches ----------
    def toggle_only(self, checked):
        if checked:
            self.apply_filter()
        else:
            self.restore_styles()

    def apply_filter(self):
        self.restore_styles()
        if not self.matches:
            self.status.setText("Run a search with results first.")
            self.only_button.setChecked(False)
            return
        ids_by_layer = {}
        for layer_id, fid, *_ in self.matches:
            ids_by_layer.setdefault(layer_id, []).append(str(fid))

        skipped = []
        for node in self.layers():
            layer = node.layer()
            if not layer.isSpatial() or layer.renderer() is None:
                continue
            converted = QgsRuleBasedRenderer.convertFromRenderer(layer.renderer())
            if converted is None:
                skipped.append(layer.name())
                continue
            ids = ids_by_layer.get(layer.id())
            # looked up at once. "$id IN (...)" compares every feature with every number, and with thousands
            # of matches each move of the map then takes seconds
            known = ",".join(f'"{i}":1' for i in ids or [])
            expression = f"map_exist(from_json('{{{known}}}'), to_string($id))" if ids else "FALSE"
            root = QgsRuleBasedRenderer.Rule(None)
            parent = QgsRuleBasedRenderer.Rule(None)
            parent.setFilterExpression(expression)
            for child in converted.rootRule().children():
                parent.appendChild(child.clone())
            root.appendChild(parent)
            self.original_styles[layer.id()] = layer.renderer().clone()
            layer.setRenderer(QgsRuleBasedRenderer(root))
            layer.triggerRepaint()
        if skipped:
            self.status.setText("Could not filter: " + ", ".join(skipped))

    def restore_styles(self):
        for layer_id, renderer in self.original_styles.items():
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer is not None:
                layer.setRenderer(renderer)
                layer.triggerRepaint()
        self.original_styles = {}

    def reset(self):
        self.forget_close()
        self.original_styles = {}
        self.matches = []
        self.shell.header.set_count(0)
        self.bar.set_parts([])
        self.results.clear()
        self.status.clear()
        self.only_button.setChecked(False)

    # ---------- save as layers ----------
    def save_layers(self):
        ids_by_layer = {}
        for layer_id, fid, *_ in self.matches:
            ids_by_layer.setdefault(layer_id, []).append(fid)
        copies = []
        for layer_id, ids in ids_by_layer.items():
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer is None:
                continue
            copy = layer.materialize(QgsFeatureRequest().setFilterFids(ids))
            copy.setName(f"{layer.name()} (matches)")
            style = self.original_styles.get(layer_id) or layer.renderer()
            if style is not None:
                copy.setRenderer(style.clone())
            copies.append(copy)
        if not copies:
            self.status.setText("Nothing to save. Run a search first.")
            return

        name = f"Search results {datetime.now():%H:%M:%S}"
        group = QgsProject.instance().layerTreeRoot().insertGroup(0, name)
        for copy in copies:
            QgsProject.instance().addMapLayer(copy, False)
            group.addLayer(copy)
        self.status.setText(f"Added {counted(len(copies), 'temporary layer')} in '{name}'.")

    # ---------- clear and saving ----------
    def clear_all(self):
        self.restore_styles()
        for node in self.layers():
            node.layer().removeSelection()
        for layer_id in {m[0] for m in self.matches}:
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer is not None:
                layer.removeSelection()
        self.reset()
        self.text_box.clear()
        self.history_box.setCurrentIndex(0)
        self.text_box.setFocus()

    def keep_original_style(self, layer, element, document):
        """While saving, write the unfiltered style into the project file."""
        renderer = self.original_styles.get(layer.id())
        if renderer is None:
            return
        filtered = element.firstChildElement("renderer-v2")
        if not filtered.isNull():
            element.replaceChild(renderer.save(document, QgsReadWriteContext()), filtered)

    # ---------- helpers ----------
    def lookup(self, index):
        layer_id, fid = self.matches[index][:2]
        layer = QgsProject.instance().mapLayer(layer_id)
        if layer is None:
            return None, None
        feature = layer.getFeature(fid)
        return layer, feature if feature.isValid() else None

    def lat_lon(self, layer, feature):
        if not layer.isSpatial() or not feature.hasGeometry():
            return None
        transform = QgsCoordinateTransform(
            layer.crs(), QgsCoordinateReferenceSystem("EPSG:4326"), QgsProject.instance())
        geometry = feature.geometry().pointOnSurface()
        try:
            geometry.transform(transform)
            point = geometry.asPoint()
        except (ValueError, QgsCsException):
            return None                       # an empty or impossible place
        if not (math.isfinite(point.x()) and math.isfinite(point.y())):
            return None
        return round(point.y(), 6), round(point.x(), 6)

    # ---------- map actions ----------
    @goes_first
    def go_to(self, item, column=0):
        layer, feature = self.lookup(item.data(0, Qt.ItemDataRole.UserRole))
        if feature is not None and layer.isSpatial():
            zoom_to_feature(layer, feature)
            if motion.enabled() and self.lat_lon(layer, feature) is not None:
                spot = feature.geometry().pointOnSurface().asPoint()
                motion.play(motion.LockOn(motion.to_map([spot], layer.crs())[0]), 0.15)
            else:
                iface.mapCanvas().flashFeatureIds(layer, [feature.id()])
            sites = self.host.tool("site_circles")
            if sites is not None:
                sites.show_card(layer, feature)

    def zoom_all(self):
        canvas = iface.mapCanvas()
        ids_by_layer = {}
        for layer_id, fid, *_ in self.matches:
            ids_by_layer.setdefault(layer_id, []).append(fid)

        boxes = []
        for layer_id, ids in ids_by_layer.items():
            layer = QgsProject.instance().mapLayer(layer_id)
            if layer is None or not layer.isSpatial():
                continue
            transform = QgsCoordinateTransform(
                layer.crs(), canvas.mapSettings().destinationCrs(), QgsProject.instance())
            if needs_places(layer):
                index = LAYERS.get(layer, "places", build_places)[0]
                places = set(index.intersects(layer.extent().buffered(1))).intersection(ids)
                boxes += [transform.transformBoundingBox(index.geometry(i).boundingBox()) for i in places]
                continue
            for feature in layer.getFeatures(QgsFeatureRequest().setFilterFids(ids).setNoAttributes()):
                if feature.hasGeometry():
                    boxes.append(transform.transformBoundingBox(
                        feature.geometry().boundingBox()))
        if not boxes:
            self.status.setText("No mappable matches to zoom to.")
            return

        extent = QgsRectangle(min(b.xMinimum() for b in boxes),
                              min(b.yMinimum() for b in boxes),
                              max(b.xMaximum() for b in boxes),
                              max(b.yMaximum() for b in boxes))
        if extent.width() == 0 and extent.height() == 0:
            canvas.setCenter(extent.center())
            canvas.zoomScale(5000)
        else:
            extent.scale(1.2)
            canvas.setExtent(extent)
        canvas.refresh()

    # ---------- export ----------
    @with_progress
    def export_csv(self):
        if not self.matches:
            self.status.setText("Nothing to export. Run a search first.")
            return
        path, _ = QFileDialog.getSaveFileName(
            iface.mainWindow(), "Export results", "search_results.csv", "CSV (*.csv)")
        if not path:
            return

        rows, attribute_names = [], []
        progress = self.progress
        progress.start("Exporting...", len(self.matches))
        for index, (_, _, field, value) in enumerate(self.matches):
            if index % 50 == 0:
                progress.update_to(index)
                if progress.canceled:
                    self.status.setText("Export canceled. No file was written.")
                    return
            layer, feature = self.lookup(index)
            if feature is None:
                continue
            position = self.lat_lon(layer, feature) or ("", "")
            attributes = {}
            for f in layer.fields():
                v = feature[f.name()]
                attributes[f.name()] = "" if v == NULL else v
                if f.name() not in attribute_names:
                    attribute_names.append(f.name())
            rows.append(([layer.name(), field, value, *position], attributes))

        try:
            with open(path, "w", newline="", encoding="utf-8-sig") as out:
                writer = csv.writer(out)
                writer.writerow(["layer", "matched_field", "matched_value",
                                 "latitude", "longitude"] + attribute_names)
                for base, attributes in rows:
                    writer.writerow(base + [attributes.get(n, "") for n in attribute_names])
            self.status.setText(f"Exported {counted(len(rows), 'row')} to {path}")
        except OSError as error:
            self.status.setText(f"Could not save (is the file open in Excel?): {error}")

    # ---------- right-click menu ----------
    def show_menu(self, pos):
        item = self.results.itemAt(pos)
        if item is None:
            return
        index = item.data(0, Qt.ItemDataRole.UserRole)
        layer, feature = self.lookup(index)
        if feature is None:
            return
        position = self.lat_lon(layer, feature)

        menu = QMenu(self)
        zoom = menu.addAction("Zoom to feature")
        copy_value = menu.addAction("Copy value")
        copy_position = menu.addAction("Copy coordinates")
        form = menu.addAction("Open attribute form")
        maps = menu.addAction("Open in Google Maps")
        copy_position.setEnabled(position is not None)
        maps.setEnabled(position is not None)
        circle = inside = None
        sites = self.host.tool("site_circles")
        if sites is not None and sites.is_site(layer):
            menu.addSeparator()
            circle = menu.addAction("Add circle for this site")
            inside = menu.addAction("Select inside its circle")
            inside.setEnabled(sites.has_circle(feature))
        verify = None
        if sites is not None and circle is None and sites.is_source(layer):
            menu.addSeparator()
            verify = menu.addAction("Verify this source")

        chosen = menu.exec(self.results.viewport().mapToGlobal(pos))
        if chosen is None:
            return
        if chosen == circle:
            sites.add_circle(layer, feature)
        elif chosen == inside:
            sites.select_inside(layer, feature)
        elif chosen == verify:
            sites.verify(layer, feature)
        elif chosen == zoom:
            self.go_to(item)
        elif chosen == copy_value:
            QApplication.clipboard().setText(self.matches[index][3])
        elif chosen == copy_position:
            QApplication.clipboard().setText(f"{position[0]}, {position[1]}")
        elif chosen == form:
            iface.openFeatureForm(layer, feature)
        elif chosen == maps:
            QDesktopServices.openUrl(QUrl(
                "https://www.google.com/maps/search/?api=1"
                f"&query={position[0]},{position[1]}"))


class SearchGroupTool:
    name = "Search Group"

    def __init__(self, host):
        self.host = host

    def load(self):
        self.page = SearchGroupPage(self.host)
        self.host.panel.add_page("search_group", self.page, QIcon(ICON_PATH), "Search", self.name)
        self.action = QAction(QIcon(ICON_PATH), self.name, iface.mainWindow())
        self.action.setToolTip("Show or hide the Search page")
        self.action.triggered.connect(self.toggle)
        self.host.add_action(self.action, SHORTCUT)

    def toggle(self, *args):
        if self.host.panel.toggle("search_group"):
            self.page.refresh_groups()
            self.page.text_box.setFocus()

    def find(self, terms, layer=None):
        """Search for these terms, in the smallest group that holds the layer. Used by the other tools."""
        page = self.page
        page.refresh_groups()
        sizes = {}
        for label, group in page.groups.items():
            ids = [n.layerId() for n in group.findLayers()]
            if layer is not None and layer.id() in ids:
                sizes[label] = len(ids)
        if sizes:
            page.group_box.setCurrentIndex(page.group_box.findText(min(sizes, key=sizes.get)))
            page.refresh_fields()
        page.field_box.setCurrentIndex(0)
        page.text_box.setPlainText("\n".join(terms))
        self.host.panel.open("search_group")
        page.search()

    def unload(self):
        page = self.page
        page.progress.cancel()
        page.later.stop()
        page.typed.stop()
        page.finder.stop()
        page.restore_styles()     # never leave the map filtered
        project = QgsProject.instance()
        root = project.layerTreeRoot()
        for signal, slot in (
                (root.addedChildren, page.groups_changed),
                (root.removedChildren, page.groups_changed),
                (root.nameChanged, page.groups_changed),
                (project.cleared, page.reset),
                (project.cleared, page.progress.cancel),
                (project.layersWillBeRemoved, page.progress.cancel),
                (project.writeMapLayer, page.keep_original_style)):
            try:
                signal.disconnect(slot)
            except TypeError:
                pass  # already disconnected
        self.action.deleteLater()
