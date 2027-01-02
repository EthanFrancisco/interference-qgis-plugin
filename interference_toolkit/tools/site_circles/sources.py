"""Swapping in a newer Appsheet: the old layer stays, with its style, name and place in the project, and shows the new file.

The file is copied to a GeoPackage beside the project, so the original may be moved or deleted and is never changed."""
import datetime
import os
import re

from qgis.core import (NULL, QgsDataProvider, QgsFeature, QgsField, QgsGeometry, QgsPointXY, QgsProject, QgsVectorFileWriter,
                       QgsVectorLayer, QgsWkbTypes)
from qgis.PyQt.QtCore import QTimer, QVariant
from qgis.PyQt.QtWidgets import QFileDialog, QInputDialog, QMessageBox, QPushButton
from qgis.utils import iface

from ...exports import write_layer
from ...ui.widgets import counted
from ...workbook import is_workbook
from ..cells_interfered_wedge import core

NAME = 'Appsheet'
KINDS = 'Appsheet (*.csv *.txt *.xlsx *.xlsm *.gpkg *.geojson *.json *.kml *.kmz *.shp);;All files (*.*)'
TABLES = ('.csv', '.txt', '.tsv', '.xlsx', '.xlsm', '.xls', '.xlsb')
LAT = ('latitude', 'lat', 'latitudey', 'sourcelatitude', 'sourcelat', 'gpslatitude', 'y')
LON = ('longitude', 'long', 'lon', 'lng', 'longitudex', 'sourcelongitude', 'sourcelong', 'sourcelon', 'gpslongitude', 'x')
BOTH = ('latlong', 'latlon', 'latlng', 'coordinates', 'coordinate', 'location', 'gps', 'gpscoordinates', 'latitudelongitude')
PAIR = re.compile(r'^\s*\(?\s*(-?\d+(?:\.\d+)?)\s*[,;\s]\s*(-?\d+(?:\.\d+)?)\s*\)?\s*$')
AREA = (4.0, 22.0, 116.0, 128.0)          # the Philippines: tells a latitude from a longitude when the names don't
FILE = 'sources_file'                     # layer property: (name of the file, when it came)


def small(text):
    return re.sub(r'[^a-z0-9]', '', str(text or '').lower())


def pair(text):
    found = PAIR.match(str(text or ''))
    return (float(found.group(1)), float(found.group(2))) if found else None


def share(values, low, high):
    """The part of the filled cells that is a number between these two."""
    numbers = [core.to_float(v) for v in values if v]
    return sum(1 for n in numbers if n is not None and low <= n <= high) / len(numbers) if numbers else 0


def place_columns(headers, rows):
    """(column of the latitude, column of the longitude), twice the same when one column has both, or None.
    By name first. When no name fits, by what is in the columns."""
    some = rows[:300]
    column = {h: [r.get(h) for r in some] for h in headers}
    lat = next((h for name in LAT for h in headers if small(h) == name and share(column[h], -90, 90) > .5), None)
    lon = next((h for name in LON for h in headers if small(h) == name and share(column[h], -180, 180) > .5), None)
    if lat and lon:
        return lat, lon
    pairs = [h for h in headers if sum(1 for v in column[h] if pair(v)) > .5 * max(1, sum(1 for v in column[h] if v))]
    if pairs:
        return (next((h for h in pairs if small(h) in BOTH), pairs[0]),) * 2
    lats = [h for h in headers if share(column[h], *AREA[:2]) > .9 and any('.' in str(v) for v in column[h] if v)]
    lons = [h for h in headers if share(column[h], *AREA[2:]) > .9 and any('.' in str(v) for v in column[h] if v)]
    return (lats[0], lons[0]) if len(lats) == 1 and len(lons) == 1 else None


def ask_columns(headers):
    out = []
    for what, hint in (('latitude', 'like 14.5995'), ('longitude', 'like 120.9842')):
        name, yes = QInputDialog.getItem(iface.mainWindow(), 'New Appsheet',
                                         'Which column has the %s, %s?' % (what, hint), headers, 0, False)
        if not yes:
            return None
        out.append(name)
    return tuple(out)


def wrong_file(headers):
    """The weekly file or the masterlist was chosen by mistake."""
    names = {core._loose(h) for h in headers}
    if core._loose(core.DEFAULT_COLS['w_days']) in names:
        return 'This is a weekly assessment. Choose it under Weekly in the block diagram of Wedges.'
    if core._loose(core.DEFAULT_COLS['m_coverage']) in names and core._loose(core.DEFAULT_COLS['m_azimuth']) in names:
        return 'This is a masterlist. Choose it under Masterlist in the block diagram of Wedges.'
    return ''


def first_lines(path):
    """The column names, without reading a big file as a whole."""
    encoding = core.look_at(path)[0]
    with open(path, encoding=encoding, errors='replace') as f:
        lines = [line.rstrip('\r\n') for _, line in zip(range(25), f)]
    line = lines[core.find_header(lines, None)] if lines else ''
    return core._split_line(line, max(',;\t', key=line.count))


def read_table(path):
    """(headers, [(values, lat, lon or None)]) of a CSV or an Excel file, or None when the person stopped."""
    sheet = None
    if is_workbook(path):
        with core.Workbook(path) as book:
            sheets = [n for n in book.sheets if n not in book.hidden]
        if len(sheets) > 1:
            sheet, yes = QInputDialog.getItem(iface.mainWindow(), 'New Appsheet', 'Which sheet has the sources?', sheets, 0, False)
            if not yes:
                return None
    else:
        problem = wrong_file(first_lines(path))
        if problem:
            raise ValueError(problem)
    table = core.read_table(path, sheet=sheet)
    problem = wrong_file(table.headers)
    if problem:
        raise ValueError(problem)
    if not table.rows:
        raise ValueError('There are no rows in this file.')
    where = place_columns(table.headers, table.rows) or ask_columns(table.headers)
    if where is None:
        return None
    out = []
    for row in table.rows:
        if where[0] == where[1]:
            spot = pair(row.get(where[0]))
        else:
            spot = core.to_float(row.get(where[0])), core.to_float(row.get(where[1]))
        if spot is not None and not (None not in spot and core.on_earth(*spot)):
            spot = None
        out.append(([row.get(h) for h in table.headers], spot))
    return table.headers, out


def read_layer(path):
    """The same for a file that QGIS reads as a map layer."""
    from .site_circles import WGS, fmt, wgs_place
    layer = QgsVectorLayer(path, 'new', 'ogr')
    parts = [p.split(QgsDataProvider.SUBLAYER_SEPARATOR)[1] for p in layer.dataProvider().subLayers()] if layer.isValid() else []
    for name in parts if len(parts) > 1 else ():
        one = QgsVectorLayer('%s|layername=%s' % (path, name), name, 'ogr')
        if one.isValid() and one.geometryType() == QgsWkbTypes.PointGeometry:
            layer = one
            break
    if not layer.isValid() or layer.geometryType() != QgsWkbTypes.PointGeometry:
        raise ValueError('There are no points in this file.')
    if not layer.crs().isValid():
        layer.setCrs(WGS)
    out = []
    for f in layer.getFeatures():
        spot = wgs_place(layer, f) if f.hasGeometry() else None
        out.append(([fmt(v) for v in f.attributes()], (spot.y(), spot.x()) if spot is not None else None))
    return [x.name() for x in layer.fields()], out


def field_names(headers):
    """The column names as a GeoPackage takes them: no two that only differ in capitals, and not its own."""
    out, seen = [], {'fid', 'geom'}
    for h in headers:
        name, n = h, 2
        while name.lower() in seen:
            name, n = '%s (%d)' % (h, n), n + 1
        seen.add(name.lower())
        out.append(name)
    return out


def write(headers, rows, folder):
    """Save the rows that have a place in a new file, and give its path."""
    temp = QgsVectorLayer('Point?crs=EPSG:4326', 'sources', 'memory')
    temp.dataProvider().addAttributes([QgsField(n, QVariant.String) for n in field_names(headers)])
    temp.updateFields()
    feats = []
    for values, spot in rows:
        if spot is not None:
            f = QgsFeature(temp.fields())
            f.setAttributes([NULL if v in (None, '') else str(v) for v in values])
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(spot[1], spot[0])))
            feats.append(f)
    temp.dataProvider().addFeatures(feats)
    base, n = os.path.join(folder, 'appsheet_' + datetime.datetime.now().strftime('%Y%m%d_%H%M%S')), 2
    path = base + '.gpkg'
    while os.path.exists(path):
        path, n = '%s_%d.gpkg' % (base, n), n + 1
    options = QgsVectorFileWriter.SaveVectorOptions()
    options.driverName, options.layerName = 'GPKG', 'sources'
    result = write_layer(temp, path, QgsProject.instance().transformContext(), options)
    if result[0] != QgsVectorFileWriter.NoError:
        raise OSError(str(result[1]))
    return path


def known_by(headers):
    """key(values) -> what tells one source from another, and a text for people."""
    at = {small(h): i for i, h in enumerate(headers)}
    number, name, address = (at.get(small(h)) for h in ('Source Number', 'Source Name', 'Source Address'))

    def words(values, *which):
        return [' '.join(str(values[i] or '').split()) for i in which if i is not None and values[i]]

    def key(values, spot):
        if number is not None and values[number]:
            return small(values[number])
        found = small(''.join(words(values, name, address)))
        return found or ('%.4f,%.4f' % spot if spot else '')
    return key, lambda values: ' '.join(words(values, number, name)) or ' '.join(words(values, address)) or 'without a name'


def compare(old, new):
    """(new sources, gone sources) as texts. old and new = (headers, [(values, spot)])."""
    found = []
    for headers, rows in (old, new):
        key, text = known_by(headers)
        found.append({k: text(v) for v, spot in rows for k in [key(v, spot)] if k})
    was, now = found
    return sorted(now[k] for k in now if k not in was), sorted(was[k] for k in was if k not in now)


def show_result(text, details):
    """True when the old one has to come back."""
    box = QMessageBox(QMessageBox.Icon.Information, 'New Appsheet', text, QMessageBox.StandardButton.Ok, iface.mainWindow())
    if details:
        box.setDetailedText(details)
    back = box.addButton('Put the old one back', QMessageBox.ButtonRole.RejectRole)
    box.setDefaultButton(QMessageBox.StandardButton.Ok)
    box.exec()
    return box.clickedButton() is back


def swap(panel, path=''):
    """Let someone choose the newer file and show it in the layer of the old one. True when it was done."""
    from .site_circles import SOURCE_SITE, SRC_COLS, fmt, wgs_place
    say, project = panel.status.setText, QgsProject.instance()
    if not project.homePath():
        QMessageBox.warning(iface.mainWindow(), 'New Appsheet', 'Save your QGIS project first. The sources are kept beside it.')
        return False
    layer = panel.sources_layer()
    if not path:
        start = panel.last_folder()
        path, _ = QFileDialog.getOpenFileName(iface.mainWindow(), 'Choose the newer Appsheet', start, KINDS)
        if not path:
            return False
        panel.last_folder(os.path.dirname(path))
    file = os.path.basename(path)
    try:
        table = path.lower().endswith(TABLES) or is_workbook(path) and not path.lower().endswith(('.kmz', '.zip'))
        new = read_table(path) if table else read_layer(path)
        if new is None:
            say('Nothing changed.')
            return False
        good = sum(1 for _v, spot in new[1] if spot is not None)
        if not good:
            raise ValueError('No row has a latitude and longitude that can be right.')
        old = None
        if layer is not None and layer.isValid():
            old = [x.name() for x in layer.fields()], [
                ([fmt(v) for v in f.attributes()], (spot.y(), spot.x()) if spot is not None else None)
                for f in layer.getFeatures() for spot in [wgs_place(layer, f) if f.hasGeometry() else None]]
        gone_columns = [h for h in (old[0] if old else [h for h, _ in SRC_COLS if h != SOURCE_SITE])
                        if small(h) not in {small(x) for x in new[0]} and small(h) != 'fid']
        same = (len(old[0]) if old else len(SRC_COLS) - 1) - len(gone_columns)
        if same < 2 and QMessageBox.question(
                iface.mainWindow(), 'New Appsheet',
                '%s has other columns than the Appsheet. Its columns are: %s.\n\nUse it anyway?' % (
                    file, ', '.join(new[0][:12]) + (' ...' if len(new[0]) > 12 else '')),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) != QMessageBox.StandardButton.Yes:
            say('Nothing changed.')
            return False
        store = write(*new, project.homePath())
    except (OSError, ValueError, KeyError, RuntimeError) as e:
        text = '%s could not be used. %s' % (file, e)
        say(text)
        QMessageBox.warning(iface.mainWindow(), 'New Appsheet', text)
        return False
    source, choice = store + '|layername=sources', panel.src_combo.currentData() or ''
    if layer is None:
        layer = QgsVectorLayer(source, NAME, 'ogr')
        layer.setCustomProperty(FILE, file)
        project.addMapLayer(layer)
        before = None
    else:
        kept = layer.source(), layer.providerType()
        if kept[1] == 'memory' and old:                   # a temporary layer: its rows would be lost
            try:
                kept = write(old[0], old[1], project.homePath()) + '|layername=sources', 'ogr'
            except (OSError, RuntimeError) as e:
                say('The old sources could not be saved, so nothing changed. %s' % e)
                return False
        before = kept[0], kept[1], layer.name(), layer.customProperty(FILE), layer.crs()
        name = layer.name()
        if name == os.path.splitext(str(before[3] or os.path.basename(kept[0].split('|')[0].split('?')[0])))[0]:
            name = os.path.splitext(file)[0]              # it had the name of its file, so it follows
            if 'appsheet' not in small(name):
                name = NAME + ' ' + name
        if not point_to(layer, source, name, 'ogr'):
            point_to(layer, before[0], before[2], before[1])
            say('%s could not be opened. Nothing changed.' % file)
            return False
        layer.setCustomProperty(FILE, file)
    panel.sources_changed(layer, choice)
    lines = ['%s now has %s.' % (layer.name(), counted(good, 'source'))]
    details = []
    if old:
        come, gone = compare(old, new)
        lines.append('%s new, %s not in it any more.' % (format(len(come), ','), format(len(gone), ',')))
        for title, names in (('New', come), ('Not in it any more', gone)):
            if names:
                details.append('%s (%d)\n%s' % (title, len(names), '\n'.join(names[:500])))
    lost = len(new[1]) - good
    if lost:
        lines.append('%s without a usable place, left out.' % counted(lost, 'row'))
    if old and gone_columns:
        lines.append('Columns that are not in the new file: %s.' % ', '.join(gone_columns[:8]))
    text = ' '.join(lines)
    if before is not None and show_result('\n'.join(lines), '\n\n'.join(details)):
        point_to(layer, before[0], before[2], before[1])
        layer.setCrs(before[4])
        layer.setCustomProperty(FILE, before[3] or '')
        panel.sources_changed(layer, choice)
        try:
            os.remove(store)
        except OSError:
            pass
        say('The old Appsheet is back.')
        return False
    project.setDirty(True)
    say(text + ' Save the project to keep this.')
    return True


def point_to(layer, source, name, provider):
    """Another file in the same layer. Its style, its labels and its place in the Layers panel stay."""
    keep = layer.subsetString()
    layer.setDataSource(source, name, provider, QgsDataProvider.ProviderOptions(), False)
    if keep and layer.isValid() and not layer.subsetString() and not layer.setSubsetString(keep):
        layer.setSubsetString('')
    layer.triggerRepaint()
    return layer.isValid()


class Watch:
    """Someone adds a newer Appsheet with QGIS itself, or removes the old one: the old one must not stay in use beside it."""

    def __init__(self, panel):
        self.panel = panel
        self.known = None
        self.timer = QTimer(panel)
        self.timer.setSingleShot(True)
        self.timer.setInterval(400)
        self.timer.timeout.connect(self.look)

    def soon(self, *args):
        self.timer.start()

    def settle(self):
        """A project was opened: its layers are not new."""
        self.known = {x[2:] for x in self.appsheets()}

    def appsheets(self):
        combo = self.panel.src_combo
        return [str(combo.itemData(i)) for i in range(combo.count()) if str(combo.itemData(i)).startswith('l:')
                and 'appsheet' in small(combo.itemText(i))]

    def look(self):
        panel, project = self.panel, QgsProject.instance()
        chosen = panel.src_combo.currentData() or ''
        was_sheet = chosen[2:] in (self.known or ())
        panel.refresh_targets()
        now = self.appsheets()
        fresh = [x for x in now if self.known is not None and x[2:] not in self.known]
        self.known = {x[2:] for x in now}
        choice = panel.src_combo.currentData() or ''
        if chosen and not choice and was_sheet and now:           # the one in use was removed
            panel.src_combo.setCurrentIndex(panel.src_combo.findData(now[-1]))
        elif chosen != choice:
            panel.save_choices()
        elif fresh and not choice:
            panel.src_combo.setCurrentIndex(panel.src_combo.findData(fresh[-1]))
            panel.status.setText('The sources come from %s now.' % project.mapLayer(fresh[-1][2:]).name())
        elif fresh and choice.startswith('l:') and choice != fresh[-1] and (choice[2:] in self.known):
            self.offer(choice[2:], fresh[-1][2:])

    def offer(self, old, new):
        project, bar = QgsProject.instance(), iface.messageBar()
        layer = project.mapLayer(new)
        message = bar.createMessage('Interference Toolkit', '%s was added. The old one is still in use for the sources' % layer.name())
        button = QPushButton('Use the new one')

        def use(checked=False):
            bar.popWidget(message)
            self.use(old, new)
        button.clicked.connect(use)
        message.layout().addWidget(button)
        bar.pushWidget(message)

    def use(self, old, new):
        """The new layer is used, looks like the old one, and the old one is hidden."""
        project, combo = QgsProject.instance(), self.panel.src_combo
        was, layer = project.mapLayer(old), project.mapLayer(new)
        if layer is None:
            return
        if was is not None:
            if was.renderer() is not None:
                layer.setRenderer(was.renderer().clone())
                layer.triggerRepaint()
            node = project.layerTreeRoot().findLayer(old)
            if node is not None:
                node.setItemVisibilityChecked(False)
        self.panel.refresh_targets()
        combo.setCurrentIndex(max(0, combo.findData('l:' + new)))
        self.panel.status.setText('The sources come from %s now. The old layer is hidden and not counted.' % layer.name())

    def close_down(self):
        self.timer.stop()
