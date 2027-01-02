import contextlib
import csv
import hashlib
import itertools
import json
import math
import os
import re
import time
import traceback
import uuid
from urllib.parse import quote, unquote

from qgis.PyQt.QtCore import Qt, QDate, QDateTime, QEventLoop
from qgis.PyQt.QtCore import QTimer, QUrl, QVariant
from qgis.PyQt.QtGui import QColor, QDesktopServices, QIcon, QPainter, QPen, QPixmap
from qgis.PyQt.QtWidgets import QAbstractItemView, QAction, QApplication
from qgis.PyQt.QtWidgets import QComboBox, QMenu
from qgis.PyQt.QtWidgets import QSizePolicy
from qgis.PyQt.QtWidgets import QToolButton, QCalendarWidget
from qgis.PyQt.QtWidgets import QDateEdit, QDialog, QFileDialog, QFormLayout
from qgis.PyQt.QtWidgets import QHBoxLayout, QInputDialog, QLabel, QLineEdit
from qgis.PyQt.QtWidgets import QMessageBox, QPushButton, QSpinBox
from qgis.PyQt.QtWidgets import QTabWidget, QTableWidget, QTableWidgetItem
from qgis.PyQt.QtWidgets import QTreeWidget, QTreeWidgetItem
from qgis.PyQt.QtWidgets import QTreeWidgetItemIterator
from qgis.PyQt.QtWidgets import QVBoxLayout, QWidget
from qgis.core import *
from qgis.gui import QgsMapToolIdentify
from qgis.gui import QgsCollapsibleGroupBox
from qgis.utils import iface

from ... import site_names
from ...exports import broken_xlsx, write_layer
from ...icons import tool_icon
from ...layer_cache import LAYERS
from ...territory import OTHER_RADIUS_M, RADIUS_M
from ...turns import goes_first, in_turns
from ...ui import motion
from ...ui.widgets import Buttons, PanelShell, StackBar, compact, counted, row
from ...weeks import week_name
from . import days as day_rule
from . import check, day_pictures, day_plan, paste, safety, sources
from .drive import Drives
from .names_reader import NamesReader

# ---- settings you can edit ----------------------------------------
# column used to name each circle layer (4th column = index 3)
NAME_FIELD = 'SITE NAME'
NAME_INDEX = 3

# (column name, fallback column position or None)
SITE_COLS = [
    ('BCF Name', 3),
    ('Site Type', 12),
]
SOURCE_SITE = 'Site'     # no column has this name, see source_site_column()
SRC_COLS = [
    ('Source Number', 0),
    ('Source Name', 1),
    ('Source Address', 2),
    ('Longitude', 8),
    ('Latitude', 9),
    ('Activity', 18),
    ('Last Visit Date', None),
    ('Status', None),
    (SOURCE_SITE, None),
    ('Affected Band', None),
]

# the team's layer of active sources: chosen by itself when no Sources layer
# was chosen. A source that is turned off disappears from it.
SOURCES_LAYER = 'appsheet'

# a layer that the plugin makes itself: the places in the masterlist, for who
# has no Sites layer
SAVED_SITES = 'toolkit_sites'

# what the tab and the top of this page say. The help and docs name it too
PAGE = 'Visits'

DATE_FORMAT = 'MM-dd-yyyy'
OUTLINE_WIDTH = '0.8'
GPKG_NAME = 'circles.gpkg'     # site_circles.gpkg holds those from before 1.9.1
SAVED_GPKG = 'selected_sources.gpkg'

WEEK_GROUP = re.compile(r"\d{4}WK\d\d")
# layer tree: DT Scheduling > 2027WK01 > 12-28-2026 > site circle
SCHEDULE_GROUP = 'DT Scheduling'

# circle colour depends on which basemap is switched on
OSM_COLOR = '#FF0000'            # red on OpenStreetMap
SAT_COLOR = '#39FF14'            # neon green on Google satellite
OSM_KEYWORDS = ['openstreetmap', 'osm']
SAT_KEYWORDS = ['satellite', 'google', 'hybrid', 'imagery']
# layers with these words in the name are overlays, not basemaps
IGNORE_KEYWORDS = ['road', 'overlay']

# ---- route order and drive estimate --------------------------------
# Fixed start point as (latitude, longitude), for example (16.05, 120.33).
# None = no fixed start, the route simply links the circles of the day.
START_LATLON = None
RETURN_TO_START = False          # add the drive back to the start point
# used while there is no road file, and where no road is found:
ROAD_FACTOR = 1.3                # straight-line km x this = road km
AVG_SPEED_KMH = 30.0             # used for the estimated drive hours

# ---- daily limits (0 = no limit). These are guesses, set your own ---
# What fits on a day is not a setting: see days.py
MAX_SOURCES_PER_DAY = 40
MAX_KM_PER_DAY = 0               # the team doesn't limit km, they are only shown
MAX_HOURS_PER_DAY = 0

# ---- interference priority -----------------------------------------
# Load your weekly assessment CSV in QGIS as an attribute-only table,
# then pick it in the panel. These are the column names it looks for.
INT_BCF_NAMES = ['BCF Name', 'BCF', 'BCF_Name']
INT_DAYS_NAMES = ['Days >-105', 'Days > -105', 'Days Interfered',
                  'Days Above -105',
                  'Days']          # the wedge layer of Cells Interfered Wedge
INT_MIN_DAYS = 4                 # interfered = 4 days or more > -105 dBm
HIGH_CELLS = 10                  # interfered cells for a High priority
MED_CELLS = 3                    # interfered cells for a Medium priority

VISIT_STATES = ['Planned', 'Ongoing', 'Visited']
# what a circle knows of its visits. visits_before: the earlier ones, as JSON
VISIT_PROPS = ('visit_status', 'visit_logged', 'visit_note', 'visits_before')
VISIT_COLORS = {'Planned': '#78909c', 'Ongoing': '#f9a825',
                'Visited': '#43a047'}

# Shortcut that shows or hides the panel ('' = none)
PANEL_SHORTCUT = 'Ctrl+Alt+D'

# Export: these table headers are written as numbers in Excel
INT_HEADERS = ('Distance (m)', 'Sources', 'Order', 'Interfered Cells',
               'Max Days')
FLOAT_HEADERS = ('Longitude', 'Latitude', 'Leg km')
# -------------------------------------------------------------------

SC = {}
SC_SCOPE = 'SiteCircles'
WGS = QgsCoordinateReferenceSystem('EPSG:4326')
SCHED_HEADS = ['Schedule', '#', 'Sources', 'Cells', 'Max d', 'Prio',
               'Visit', 'Flags', 'Note']
SCHED_FLAT_HEADS = ['Week', 'Date', 'Order', 'Site', 'Sources',
                    'Interfered Cells', 'Max Days', 'Priority',
                    'Visit', 'Note', 'Activity']


def settings_key(name):
    path = QgsProject.instance().fileName() or 'unsaved'
    path = re.sub(r'[\\/]+', '_', path)
    return 'SiteCircles/' + path + '/' + name


def make_icon(select=False):
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor('#1b1b1b'), 9))
    p.drawEllipse(8, 8, 48, 48)
    p.setPen(QPen(QColor('#39FF14'), 5))
    p.drawEllipse(8, 8, 48, 48)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor('#d00000'))
    p.drawEllipse(27, 27, 10, 10)
    if select:
        p.setBrush(QColor('#ffd400'))
        for x, y in [(17, 29), (40, 16), (39, 41)]:
            p.drawEllipse(x, y, 8, 8)
    p.end()
    return QIcon(pm)


def fmt(val):
    if val is None:
        return ''
    if isinstance(val, (QDate, QDateTime)):
        return val.toString(DATE_FORMAT)
    if val == NULL:
        return ''
    if isinstance(val, float):
        return ('%.6f' % val).rstrip('0').rstrip('.')
    return str(val)


SPACES = re.compile(r'[\s_]+')


def norm(text):
    return SPACES.sub(' ', str(text).strip().lower())


def find_col(fields, field_name, index):
    """Position by column name (ignores case/spaces), else the given one.
    -1 when there is no such column."""
    want = norm(field_name)
    for i in range(len(fields)):
        if norm(fields[i].name()) == want:
            return i
    if index is None or index >= len(fields):
        return -1
    return index


def get_col(feat, field_name, index):
    """Value by column name (ignores case/spaces), else by position."""
    idx = find_col(feat.fields(), field_name, index)
    return fmt(feat[idx]) if idx >= 0 else ''


def name_of(feat):
    return get_col(feat, NAME_FIELD, NAME_INDEX)


def wgs_point(layer, feat):
    geom = QgsGeometry(feat.geometry())
    xform = QgsCoordinateTransform(
        layer.crs(), WGS, QgsProject.instance())
    geom.transform(xform)
    return geom.centroid().asPoint()


def usable(x, y, degrees=True):
    """False for no number, 0,0 and, in degrees, what is not on the earth:
    swapped or wrong coordinates of a masterlist."""
    if not (math.isfinite(x) and math.isfinite(y)):
        return False
    return not degrees or bool(abs(x) <= 180 and abs(y) <= 90 and (x or y))


def wgs_place(layer, feat):
    """Like wgs_point(), or None for a row without a usable place."""
    try:
        place = wgs_point(layer, feat)
    except (ValueError, QgsCsException):
        return None
    return place if usable(place.x(), place.y()) else None


def row_values(lyr, feat, cols, wait=True):
    vals = []
    for header, index in cols:
        if header == SOURCE_SITE:
            name = source_site_column(lyr, wait)
            vals.append(fmt(feat[name]) if name else '')
            continue
        v = get_col(feat, header, index)
        if v == '' and header in ('Longitude', 'Latitude'):
            pt = wgs_place(lyr, feat)
            if pt is not None:
                v = '%.6f' % (pt.x() if header == 'Longitude' else pt.y())
        vals.append(v)
    return vals


SITE_KEY = 'InterferenceToolkit/source_site_column'      # chosen by the person
SITE_HEADER = (12, '9d1baefa186abdab')     # length and hash of a header that is taken first
FOUND_SITE = {}          # layer id -> (when, the column that was found or '')


site_words = site_names.parts


NOT_SITES = ('sourcenumber', 'sourcename', 'sourceaddress', 'longitude',
             'latitude', 'activity', 'status', 'lastvisitdate', 'fid')


def site_header(names):
    """The position of the header that SITE_HEADER means, or None. Capitals,
    signs and an s at the end do not matter, more words behind it do little."""
    size, known = SITE_HEADER
    found = []
    for i, name in enumerate(names):
        name = site_names.letters(name)
        if hashlib.sha256(name[:size].encode()).hexdigest()[:16] == known:
            rest = name[size:]
            if not re.search('type|date|status|count|number', rest):
                found.append((len(rest), i))
    return min(found)[1] if found else None


def source_site_column(lyr, wait=True):
    """The column of a sources layer with the site of each source: the chosen
    one, else the one with a known header, else the one in which most cells name a site of the Sites layer or of
    the masterlist. A header that speaks of a site helps when it is close.
    wait=False for a click: reading the names of the masterlist takes half a
    second, so that happens in the background and is used the next time."""
    fields = lyr.fields()
    at = find_col(fields, QgsSettings().value(SITE_KEY, '') or ' ', None)
    if at >= 0:
        return fields[at].name()
    at = site_header([f.name() for f in fields])
    if at is not None:
        return fields[at].name()
    when, name = FOUND_SITE.get(lyr.id(), (0, ''))
    if name and fields.indexOf(name) >= 0 or time.time() - when < 5:
        return name
    known = [site_index(x) for x in get_click_layers() if x.id() != lyr.id()]
    look = [i for i in range(len(fields))
            if squash(fields[i].name()) not in NOT_SITES]
    filled, answers = {}, {}
    req = QgsFeatureRequest().setLimit(300)
    req.setFlags(QgsFeatureRequest.NoGeometry)
    rows = [[(i, fmt(f.attribute(i))) for i in look]
            for f in lyr.getFeatures(req)]
    for row in rows:
        for i, text in row:
            if text:
                filled[i] = filled.get(i, 0) + 1
                answers.setdefault(text, False)
    says = {i: 0.2 * ('site' in site_names.letters(fields[i].name()))
            for i in look}

    def names_a_site(word):
        return any(x.find(word) is not None for x in known)

    def count():
        """The column in which most cells name a site, and its part."""
        for text, found in answers.items():
            if not found:
                answers[text] = any(map(names_a_site, site_words(text)))
        good = dict.fromkeys(filled, 0)
        for row in rows:
            for i, text in row:
                if text:
                    good[i] += answers[text]
        best = max(good, key=lambda i: good[i] / filled[i] + says[i],
                   default=None)
        return best, good[best] / filled[best] if best is not None else 0

    best, part = count()
    panel = SC.get('panel')
    unsure = False
    if part < 0.5 and filled and panel is not None:
        if wait or panel.host.history.names is not None:
            names_a_site = panel.host.history.names_of()[1].knows
            best, part = count()
        else:
            panel.names.warm()
            unsure = True
    if best is None or part < 0.2:
        # no name is known: the header alone, when only one speaks of a site
        named = [i for i in filled if says[i] and not re.search(
            'type|date|status|visit|count|number', fields[i].name().lower())]
        best = named[0] if len(named) == 1 else None
    name = fields[best].name() if best is not None else ''
    if not unsure:
        FOUND_SITE[lyr.id()] = (time.time(), name)
    return name


def col_pos(cols, header):
    for i, (h, idx) in enumerate(cols):
        if h == header:
            return i
    return -1


def is_site_layer(lyr):
    if not isinstance(lyr, QgsVectorLayer):
        return False
    if lyr.customProperty('circle_site'):
        return False
    if lyr.customProperty('sources_of'):
        return False
    # points that the toolkit made itself are not sites or sources
    if lyr.customProperty('week_memory') or lyr.customProperty('source_finder'):
        return False
    return lyr.geometryType() == QgsWkbTypes.PointGeometry


def find_group(path):
    node = QgsProject.instance().layerTreeRoot()
    for part in path.split('/')[1:]:
        nxt = None
        for child in node.children():
            if QgsLayerTree.isGroup(child) and child.name() == part:
                nxt = child
                break
        if nxt is None:
            return None
        node = nxt
    return node


def layers_in_group(group):
    layers = []
    for ln in group.findLayers():
        lyr = ln.layer()
        if ln.isVisible() and is_site_layer(lyr):
            layers.append(lyr)
    return layers


def all_visible_site_layers():
    layers = []
    root = QgsProject.instance().layerTreeRoot()
    for ln in root.findLayers():
        lyr = ln.layer()
        if ln.isVisible() and is_site_layer(lyr):
            layers.append(lyr)
    return layers


def layers_from_key(key):
    layers = []
    if key.startswith('g:'):
        group = find_group(key[2:])
        if group is not None:
            layers = layers_in_group(group)
    elif key.startswith('l:'):
        lyr = QgsProject.instance().mapLayer(key[2:])
        if is_site_layer(lyr):
            layers.append(lyr)
    return layers


def get_click_layers():
    """The layers with the sites. A Sites layer is used whenever there is one,
    else the places that the saved weeks have from the masterlist."""
    return own_site_layers() or saved_sites()


def own_site_layers():
    panel = SC.get('panel')
    key = ''
    if panel is not None:
        key = panel.combo.currentData() or ''
    if key:
        return layers_from_key(key)
    node = iface.layerTreeView().currentNode()
    if node is not None and QgsLayerTree.isGroup(node):
        found = layers_in_group(node)
    else:
        lyr = iface.activeLayer()
        found = [lyr] if is_site_layer(lyr) else []
    return [x for x in found if not is_sources(x)] or known_site_layers()


def is_sources(lyr):
    """Is this the layer of the sources? Then it is not that of the sites."""
    panel = SC.get('panel')
    if panel is not None and panel.src_combo.currentData() == 'l:' + lyr.id():
        return True
    return (SOURCES_LAYER in squash(lyr.name())
            or find_col(lyr.fields(), 'Source Name', None) >= 0)


def known_site_layers():
    """A layer that nobody chose, but that has the columns of a Sites layer.
    With several it is the one with the most sites."""
    found = []
    for lyr in QgsProject.instance().layerTreeRoot().layerOrder():
        if (is_site_layer(lyr) and lyr.isValid()
                and find_col(lyr.fields(), NAME_FIELD, None) >= 0
                and find_col(lyr.fields(), SITE_COLS[0][0], None) >= 0
                and not is_sources(lyr)):
            found.append(lyr)
    return [max(found, key=lambda x: x.featureCount())] if found else []


def saved_sites():
    """[layer with the places of the saved weeks], or [] before the first run.
    It is not in the project. The BCF name is also the name of the site."""
    panel = SC.get('panel')
    if panel is None:
        return []
    places = panel.host.history.all_places()
    known, layer = SC.get('saved_sites', (None, None))
    if known is not places and known != places:
        if layer is not None:
            LAYERS.forget([layer.id()])
        layer = QgsVectorLayer(
            'Point?crs=EPSG:4326&index=yes&field=' + NAME_FIELD
            + ':string(0)&field=' + SITE_COLS[0][0] + ':string(0)',
            'Masterlist', 'memory')
        layer.setCustomProperty(SAVED_SITES, '1')
        feats = []
        for name, lat, lon in in_turns(places):
            f = QgsFeature(layer.fields())
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(lon, lat)))
            f.setAttributes([name, name])
            feats.append(f)
        layer.dataProvider().addFeatures(feats)
        layer.updateExtents()
    SC['saved_sites'] = (places, layer)
    return [layer] if places else []


def layer_of(key):
    """The layer with this id, also when it is the one of the saved weeks."""
    saved = SC.get('saved_sites', (None, None))[1]
    if saved is not None and saved.id() == key:
        return saved
    return QgsProject.instance().mapLayer(key)


def get_source_layers(site_layers):
    panel = SC.get('panel')
    key = ''
    if panel is not None:
        key = panel.src_combo.currentData() or ''
    if key:
        return layers_from_key(key)
    skip = [l.id() for l in site_layers]
    layers = []
    for lyr in all_visible_site_layers():
        if lyr.id() not in skip:
            layers.append(lyr)
    return layers


def source_layers():
    return get_source_layers(get_click_layers())


def get_interference_layer():
    panel = SC.get('panel')
    if panel is None:
        return None
    key = panel.int_combo.currentData() or ''
    if key.startswith('l:'):
        return QgsProject.instance().mapLayer(key[2:])
    return None


class SiteIndex:
    """Where each site is in a Sites layer, read once for every click.
    The first row wins, and only rows with a place count for the BCF name."""

    def __init__(self):
        self.names = {}         # feature id -> (BCF name, site name)
        self.by_bcf = {}        # normal BCF name -> (feature id, geometry)
        self.by_name = {}       # site name -> feature id
        self.by_norm = {}       # the same for the normal site name

    def find(self, text):
        """The feature of a site by its name or BCF name, or None."""
        fid = self.by_name.get(text)
        if fid is None:
            fid = self.by_norm.get(norm(text))
        return self.by_bcf.get(norm(text), (None,))[0] if fid is None else fid


def build_site_index(lyr):
    fields = lyr.fields()
    header, pos = SITE_COLS[0]
    bi = find_col(fields, header, pos)
    ni = find_col(fields, NAME_FIELD, NAME_INDEX)
    req = QgsFeatureRequest()
    req.setSubsetOfAttributes([i for i in {bi, ni} if i >= 0])
    out = SiteIndex()
    degrees = lyr.crs().isGeographic()
    for n, f in enumerate(lyr.getFeatures(req)):
        if n % 200 == 199:
            yield
        name = fmt(f.attribute(ni)) if ni >= 0 else ''
        bcf = fmt(f.attribute(bi)) if bi >= 0 else ''
        out.names[f.id()] = (bcf, name)
        if name:
            out.by_name.setdefault(name, f.id())
            out.by_norm.setdefault(norm(name), f.id())
        key = norm(bcf)
        if key not in out.by_bcf and f.hasGeometry():
            geom = f.geometry()
            spot = geom.boundingBox().center()
            if not geom.isEmpty() and usable(spot.x(), spot.y(), degrees):
                out.by_bcf[key] = (f.id(), geom)
    return out


def site_index(lyr):
    return LAYERS.get(lyr, 'site index', build_site_index)


KEEP_ROWS = 30000       # a CSV layer up to this size stays in memory


def build_places(lyr):
    """(spatial index, rows) for layers without a spatial index of their own,
    such as CSV. rows = {feature id: feature}, or None when there are too
    many."""
    index = QgsSpatialIndex(QgsSpatialIndex.FlagStoreFeatureGeometries)
    rows = {} if lyr.featureCount() <= KEEP_ROWS else None
    req = QgsFeatureRequest()
    if rows is None:
        req.setNoAttributes()
    for n, f in enumerate(lyr.getFeatures(req)):
        if n % 200 == 199:
            yield
        if f.hasGeometry():
            index.addFeature(f)
            if rows is not None:
                rows[f.id()] = f
    return index, rows


def needs_places(lyr):
    """Only layers that say they have no index. Others may be on a server,
    and must not be read as a whole for this."""
    return lyr.hasSpatialIndex() == QgsFeatureSource.SpatialIndexNotPresent


def warm_up():
    """Read the chosen layers while nothing else happens, so the first
    click is as quick as the next one."""
    if SC.get('panel') is None:
        return                  # the plugin was turned off in the meantime
    if not own_site_layers() and not SC['panel'].host.when_ready(
            'all_places', warm_up):
        return
    sites = get_click_layers()
    for lyr in sites:
        LAYERS.warm(lyr, 'site index', build_site_index)
    for lyr in sites + get_source_layers(sites):
        if needs_places(lyr):
            LAYERS.warm(lyr, 'places', build_places)


def area_in(lyr, shape, shape_crs):
    area = QgsGeometry(shape)
    area.transform(QgsCoordinateTransform(
        shape_crs, lyr.crs(), QgsProject.instance()))
    return area


def ids_in_shape(lyr, shape, shape_crs):
    """Ids of the features inside, without reading their columns."""
    area = area_in(lyr, shape, shape_crs)
    box = area.boundingBox()
    if needs_places(lyr):
        index = LAYERS.get(lyr, 'places', build_places)[0]
        return sorted(i for i in index.intersects(box)
                      if area.intersects(index.geometry(i)))
    req = QgsFeatureRequest()
    req.setFilterRect(box)
    req.setNoAttributes()
    return [f.id() for f in lyr.getFeatures(req)
            if f.hasGeometry() and area.intersects(f.geometry())]


def get_rows(lyr, ids):
    """These features. Reading many by id takes a CSV layer through its whole
    file, so a few are read one by one."""
    if needs_places(lyr):
        rows = LAYERS.get(lyr, 'places', build_places)[1]
        if rows is not None:
            return [rows[i] if i in rows else lyr.getFeature(i) for i in ids]
        if len(ids) <= 15:
            return [lyr.getFeature(i) for i in ids]
    req = QgsFeatureRequest()
    req.setFilterFids(list(ids))
    found = {f.id(): f for f in lyr.getFeatures(req)}
    return [found[i] for i in ids if i in found]


def features_in_shape(lyr, shape, shape_crs):
    if needs_places(lyr):
        return get_rows(lyr, ids_in_shape(lyr, shape, shape_crs))
    area = area_in(lyr, shape, shape_crs)
    req = QgsFeatureRequest()
    req.setFilterRect(area.boundingBox())
    found = []
    for f in lyr.getFeatures(req):
        if f.hasGeometry() and area.intersects(f.geometry()):
            found.append(f)
    return found


def clear_selections():
    for lyr in QgsProject.instance().mapLayers().values():
        if isinstance(lyr, QgsVectorLayer):
            lyr.removeSelection()


def select_on_map(rows):
    clear_selections()
    per = {}
    for lyr, f, label in rows:
        if lyr.id() not in per:
            per[lyr.id()] = (lyr, [])
        per[lyr.id()][1].append(f.id())
    for lyr, ids in per.values():
        lyr.selectByIds(ids)


# ---- circle layers -------------------------------------------------

CIRCLE_ID = re.compile(r'"circle_id" = \'(\w+)\'')


def circle_layer(path, key, name):
    """The map layer of one circle. All circles are rows of one table: with a
    table for each, as before 1.9.1, QGIS takes 10 seconds to open a project
    with 150 circles, because it looks at every table for every layer."""
    lyr = QgsVectorLayer(path + '|subset="circle_id" = \'' + key + '\'',
                         name, 'ogr')
    return lyr if lyr.isValid() else None


def save_circle(site, date_text, geom, old):
    """Write a circle and give its layer. old = the layers of this site: their
    row is used again, so a project that was not saved still has its circle."""
    path = circles_file()
    key = ''
    for lyr in old:
        found = CIRCLE_ID.search(lyr.subsetString())
        if found and os.path.normcase(os.path.abspath(
                lyr.source().split('|')[0])) == os.path.normcase(
                os.path.abspath(path)):
            key = found.group(1)
    fresh = not key
    key = key or uuid.uuid4().hex
    if not os.path.exists(path):
        temp = QgsVectorLayer('Polygon?crs=EPSG:4326&field=circle_id:string(0)'
                              '&field=site:string(0)&field=date:string(0)',
                              'temp', 'memory')
        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = 'GPKG'
        opts.layerName = 'circles'
        result = write_layer(
            temp, path, QgsProject.instance().transformContext(), opts)
        if result[0] != QgsVectorFileWriter.NoError:
            raise OSError(str(result[1]))
    circle = circle_layer(path, key, site)
    if circle is None:
        raise OSError('Could not open ' + path)
    data = circle.dataProvider()
    rows = [] if fresh else [f.id() for f in circle_rows(circle)]
    f = QgsFeature(circle.fields())
    f.setGeometry(geom)
    f['circle_id'], f['site'], f['date'] = key, site, date_text
    if not data.addFeatures([f])[0]:
        raise OSError('; '.join(data.errors()) or 'Could not write to ' + path)
    # the new row is safe, so the old one can go
    if rows and not data.deleteFeatures(rows):
        new = [x.id() for x in circle_rows(circle) if x.id() not in rows]
        if data.deleteFeatures(new):            # as it was before
            raise OSError('Could not write to ' + path)
        # not even that: the new row counts, one_row_each() repairs the file
    circle.updateExtents()
    return circle


def circle_layers():
    layers = []
    for lyr in QgsProject.instance().mapLayers().values():
        if isinstance(lyr, QgsVectorLayer):
            if lyr.customProperty('circle_site'):
                layers.append(lyr)
    return layers


READ = {}         # layer id -> (when, date, shape), what was read of a circle
LISTENS = {}      # layer id -> what hears that the circle has changed
READ_AGE = 10     # seconds, as someone else can have the same project open
CIRCLE_SIGNALS = ('attributeValueChanged', 'featureAdded', 'featureDeleted',
                  'geometryChanged', 'dataChanged', 'dataSourceChanged',
                  'subsetStringChanged', 'afterRollBack',
                  'afterCommitChanges')


OWN_FILTER = re.compile(r'(%s)?' % CIRCLE_ID.pattern)


def circle_rows(lyr):
    """The rows of a circle layer. While QGIS writes to the circles file, the
    file is in another mode (WAL), and layers that had it open read nothing
    from it, without an error. Opening it again helps. A layer with a filter
    of someone else can be empty for good, so that one is left alone."""
    rows = list(lyr.getFeatures())
    if (not rows and lyr.isValid()
            and OWN_FILTER.fullmatch(lyr.subsetString().strip())):
        lyr.dataProvider().reloadData()
        rows = list(lyr.getFeatures())
        if rows:
            lyr.triggerRepaint()        # the map could not read it either
    return rows


def one_row_each():
    """QGIS or the computer stopped while a circle was saved again: the new
    row was there already and the old one not gone yet. Keep the new one."""
    twice = [lyr for lyr in circle_layers()
             if CIRCLE_ID.fullmatch(lyr.subsetString().strip())
             and lyr.featureCount() > 1]
    if twice:
        with QuietMap():
            for lyr in twice:
                old = sorted(f.id() for f in circle_rows(lyr))[:-1]
                lyr.dataProvider().deleteFeatures(old)
                lyr.updateExtents()
                forget_circle(lyr.id())


def forget_circle(key):
    if key in READ:
        READ[key] = None


def read_circle(lyr):
    """(date, shape) of a circle layer. Every circle is a table in one file,
    so reading all of them again for each click takes a while."""
    key = lyr.id()
    known = READ.get(key)
    if known is not None and time.monotonic() - known[0] < READ_AGE:
        return known[1:]
    feats = circle_rows(lyr)
    if len(feats) > 1 and CIRCLE_ID.fullmatch(lyr.subsetString().strip()):
        feats = [max(feats, key=lambda f: f.id())]      # see one_row_each()
    date_text = ''
    if feats and 'date' in feats[0].fields().names():
        date_text = fmt(feats[0]['date'])
    shape = QgsGeometry.unaryUnion([f.geometry() for f in feats])
    if feats:
        if key not in READ:
            def changed(*a):
                forget_circle(key)
            for name in CIRCLE_SIGNALS:
                getattr(lyr, name).connect(changed)
            LISTENS[key] = changed
        READ[key] = (time.monotonic(), date_text, shape)
    return date_text, shape


def stop_listening():
    """Before the plugin goes: a circle that calls what Python has cleaned up
    closes QGIS. Only layers that are there, a signal of a gone one does too."""
    for lyr in circle_layers():
        slot = LISTENS.get(lyr.id())
        for name in CIRCLE_SIGNALS if slot is not None else ():
            try:
                getattr(lyr, name).disconnect(slot)
            except (TypeError, RuntimeError):
                pass
    LISTENS.clear()


def circle_info(lyr):
    return str(lyr.customProperty('circle_site')), read_circle(lyr)[0]


def circle_day(lyr):
    return QDate.fromString(circle_info(lyr)[1], DATE_FORMAT)


def circle_cost(lyr):
    return day_rule.cost(lyr.customProperty('circle_site'))


def day_loads(leave=()):
    """{'yyyy-MM-dd': how much of that day is taken}, see days.py. Without the
    layers in leave."""
    loads = {}
    for lyr in circle_layers():
        if lyr.id() not in leave:
            day = day_key(circle_info(lyr)[1])
            loads[day] = loads.get(day, 0) + circle_cost(lyr)
    return loads


def is_record(lyr, date):
    """Visited, and it gets a date up to today: that says when the visit was.
    It is written down as it was, also on a full day."""
    return (lyr.customProperty('visit_status') == 'Visited'
            and date <= QDate.currentDate())


def circle_for(name, bcf=''):
    """The circle of this site, or None. One that was planned without a Sites
    layer has the BCF name."""
    named = {c.customProperty('circle_site'): c for c in circle_layers()}
    return named.get(name) or (named.get(bcf) if bcf else None)


def circle_ring(center, radius):
    """A true circle on the ground: corner points around a WGS 84 point."""
    da = QgsDistanceArea()
    da.setEllipsoid('WGS84')
    return [da.computeSpheroidProject(center, radius, math.radians(i * 5))
            for i in range(73)]


def circle_shape(lyr):
    return QgsGeometry(read_circle(lyr)[1])


def visit_days(planned, logged):
    """The day a visit was planned for and the day it was marked, as dates."""
    days = [QDate.fromString(str(t or ''), DATE_FORMAT) for t in (planned, logged)]
    return [d for d in days if d.isValid()]


def earlier_visits(lyr):
    """[{date, logged, note}] of the visits before the present one."""
    try:
        found = json.loads(str(lyr.customProperty('visits_before') or '[]'))
        return [v for v in found if isinstance(v, dict)]
    except (ValueError, TypeError):
        return []


def visit_on(lyr, date, again=False):
    """The visit properties of a circle that gets this date.

    A visited circle that gets a date in the future is going to be visited
    again. The visit that was is kept for Proof of fix. A date up to today
    corrects the day of the visit. again: a new visit, whatever the date."""
    props = {p: str(lyr.customProperty(p) or '') for p in VISIT_PROPS}
    if props['visit_status'] != 'Visited':
        return props
    if not again and date <= QDate.currentDate():
        props['visit_logged'] = date.toString(DATE_FORMAT)
        return props
    was = {'date': circle_info(lyr)[1], 'logged': props['visit_logged'],
           'note': props['visit_note']}
    return {'visit_status': 'Planned', 'visit_logged': '', 'visit_note': '',
            'visits_before': json.dumps(earlier_visits(lyr) + [was],
                                        ensure_ascii=False)}


def circle_state(lyr):
    """What the safety copy keeps of a circle, or None when it can't be read."""
    date_text, shape = read_circle(lyr)
    if shape.isEmpty():
        return None
    center = shape.centroid().asPoint()
    da = QgsDistanceArea()
    da.setEllipsoid('WGS84')
    edge = QgsPointXY(next(shape.vertices()))
    visit = str(lyr.customProperty('visit_status') or 'Planned')
    return {'date': date_text,
            'visit': visit if visit in VISIT_STATES else 'Planned',
            'logged': str(lyr.customProperty('visit_logged') or ''),
            'note': str(lyr.customProperty('visit_note') or ''),
            'earlier': str(lyr.customProperty('visits_before') or ''),
            'lon': center.x(), 'lat': center.y(),
            'radius': round(da.measureLine(center, edge))}


def circle_states(layers):
    """(site -> state, sites that can't be read)."""
    states, unreadable = {}, set()
    for lyr in layers:
        site = str(lyr.customProperty('circle_site'))
        state = circle_state(lyr)
        if state is None:
            unreadable.add(site)
        else:
            states[site] = state
    return states, unreadable


def circles_file():
    """The file for the circles. After a damaged file it is a new one."""
    project = QgsProject.instance()
    name = project.readEntry(SC_SCOPE, 'circles_store', GPKG_NAME)[0]
    return os.path.join(project.homePath(), name or GPKG_NAME)


def new_circles_file():
    base, n = GPKG_NAME[:-5], 2
    home = QgsProject.instance().homePath()
    while os.path.exists(os.path.join(home, '%s_%d.gpkg' % (base, n))):
        n += 1
    QgsProject.instance().writeEntry(SC_SCOPE, 'circles_store',
                                     '%s_%d.gpkg' % (base, n))


class QuietMap:
    """Use it around writing to the circles file: with QuietMap(): ...

    QGIS draws the map in the background and reads the circles for that. When
    a circle is saved at that moment, one of the two can see half a file:
    "database disk image is malformed". So wait for the drawing to end, and
    let the map draw again after the last circle."""
    depth = 0
    was_frozen = False

    def __enter__(self):
        canvas = iface.mapCanvas()
        if not QuietMap.depth:
            for limit in (0.4, 0.3):
                end = time.monotonic() + limit
                while canvas.isDrawing() and time.monotonic() < end:
                    QApplication.processEvents(
                        QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents, 10)
                if canvas.isDrawing():      # a slow map, for example tiles
                    canvas.stopRendering()
                    time.sleep(0.05)
            QuietMap.was_frozen = canvas.isFrozen()
            canvas.freeze(True)
        QuietMap.depth += 1

    def __exit__(self, *args):
        QuietMap.depth -= 1
        if not QuietMap.depth and not QuietMap.was_frozen:
            canvas = iface.mapCanvas()
            canvas.freeze(False)
            canvas.refresh()


def week_of(date_text):
    d = QDate.fromString(date_text, DATE_FORMAT)
    if not d.isValid():
        return ''
    return week_name(d)


def day_key(date_text):
    d = QDate.fromString(date_text, DATE_FORMAT)
    if d.isValid():
        return d.toString('yyyy-MM-dd')
    return date_text


def file_circle(layer, date):
    """Put a circle layer in DT Scheduling > week > day."""
    project = QgsProject.instance()
    root = project.layerTreeRoot()
    text = date.toString(DATE_FORMAT)
    week = week_name(date)

    old = root.findLayer(layer.id())

    dt_group = root.findGroup(SCHEDULE_GROUP)
    if dt_group is None:
        dt_group = root.insertGroup(0, SCHEDULE_GROUP)
        draw_as_one()

    week_group = dt_group.findGroup(week)
    if week_group is None:
        week_group = dt_group.insertGroup(0, week)

    day_group = week_group.findGroup(text)
    if day_group is None:
        day_group = week_group.addGroup(text)

    if old is not None and old.parent() is day_group:
        return
    day_group.addLayer(layer)
    # only now, because QGIS deletes a layer that leaves the layer tree
    if old is not None:
        old.parent().removeChildNode(old)


def name_weeks():
    """Until 1.16.1 the groups had the calendar week, see weeks.py."""
    dt_group = QgsProject.instance().layerTreeRoot().findGroup(SCHEDULE_GROUP)
    for group in dt_group.children() if dt_group is not None else ():
        if QgsLayerTree.isGroup(group) and WEEK_GROUP.fullmatch(group.name()):
            weeks = {week_of(day.name()) for day in group.children()} - {''}
            if len(weeks) == 1 and group.name() not in weeks:
                group.setName(weeks.pop())


def cleanup_groups():
    root = QgsProject.instance().layerTreeRoot()
    dt_group = root.findGroup(SCHEDULE_GROUP)
    if dt_group is None:
        return
    for week in list(dt_group.children()):
        if not QgsLayerTree.isGroup(week):
            continue
        for day in list(week.children()):
            if QgsLayerTree.isGroup(day) and not day.children():
                week.removeChildNode(day)
        if not week.children():
            dt_group.removeChildNode(week)


def draw_as_one():
    """Let QGIS draw all circles as one picture ("Render layers as a group",
    QGIS 3.24 and newer). Otherwise it makes a picture as large as the map for
    each of them: 40 circles took 0.3 s for every move of a Full HD map, and
    1.3 s and 1.2 GB on a 4K screen. Who switches it off keeps it off."""
    project = QgsProject.instance()
    groups = [x for x in project.layerTreeRoot().children()
              if QgsLayerTree.isGroup(x) and x.name() == SCHEDULE_GROUP]
    was_changed = project.isDirty()
    for group in groups:
        if not hasattr(group, 'convertToGroupLayer'):
            # an older QGIS lost the layer of the group, a newer one makes it
            group.removeCustomProperty(day_pictures.AS_ONE)
        elif (group.groupLayer() is None
              and not group.customProperty(day_pictures.AS_ONE)):
            picture = group.convertToGroupLayer(QgsGroupLayer.LayerOptions(
                project.transformContext()))
            if picture is not None:
                picture.setCustomProperty(day_pictures.AS_ONE, '1')
                group.setCustomProperty(day_pictures.AS_ONE, '1')
                project.addMapLayer(picture, False)
        elif group.groupLayer() is not None and group.customProperty(
                day_pictures.AS_ONE):       # QGIS does not save this mark
            group.groupLayer().setCustomProperty(day_pictures.AS_ONE, '1')
    # the picture of a group that was removed in the Layers panel
    used = [x.groupLayer().id() for x in groups
            if hasattr(x, 'groupLayer') and x.groupLayer() is not None]
    project.removeMapLayers([
        key for key, lyr in project.mapLayers().items()
        if lyr.customProperty(day_pictures.AS_ONE) and key not in used])
    if not was_changed:         # opening a project is not a change to save
        project.setDirty(False)


# ---- circle colour follows the basemap ---------------------------------

def classify_basemap(lyr):
    """Returns 'sat', 'osm', 'ignore' or None for a raster layer."""
    name = lyr.name().lower()
    src = unquote(lyr.source()).lower()
    if 'lyrs=h' in src:
        return 'ignore'                 # Google roads-only overlay
    if 'lyrs=s' in src or 'lyrs=y' in src:
        return 'sat'                    # Google satellite / hybrid tiles
    if 'openstreetmap' in src or 'tile.osm' in src:
        return 'osm'
    if any(k in name for k in IGNORE_KEYWORDS):
        return 'ignore'
    if any(k in name for k in OSM_KEYWORDS):
        return 'osm'
    if any(k in name for k in SAT_KEYWORDS):
        return 'sat'
    return None


def satellite_layer():
    """The satellite image for pictures: one without names and shops on it
    when there is a choice, and it may be switched off on the map."""
    found = []
    for ln in QgsProject.instance().layerTreeRoot().findLayers():
        lyr = ln.layer()
        if (isinstance(lyr, QgsRasterLayer) and lyr.isValid()
                and classify_basemap(lyr) == 'sat'):
            text = (lyr.name() + ' ' + unquote(lyr.source())).lower()
            found.append(('lyrs=y' in text or 'hybrid' in text,
                          not ln.isVisible(), len(found), lyr))
    return min(found, key=lambda x: x[:3])[3] if found else None


def basemap_kind():
    """Looks at the visible raster layers, top of the panel first."""
    root = QgsProject.instance().layerTreeRoot()
    for ln in root.findLayers():
        lyr = ln.layer()
        if lyr is None or not ln.isVisible():
            continue
        if not isinstance(lyr, QgsRasterLayer):
            continue
        kind = classify_basemap(lyr)
        if kind in ('osm', 'sat'):
            return kind
    return None


def set_circle_color(lyr, qcolor):
    renderer = lyr.renderer()
    if renderer is None:
        return
    getter = getattr(renderer, 'symbol', None)
    if getter is None:
        return
    sym = getter()
    if sym is None:
        return
    changed = False
    for i in range(sym.symbolLayerCount()):
        sl = sym.symbolLayer(i)
        if hasattr(sl, 'setStrokeColor'):
            if sl.strokeColor() != qcolor:
                sl.setStrokeColor(qcolor)
                changed = True
    if changed:
        lyr.triggerRepaint()
        iface.layerTreeView().refreshLayerSymbology(lyr.id())


def show_visit(lyr):
    """A visited circle has a dashed line, so the map shows what is done.
    The colour is taken: it follows the basemap."""
    renderer = lyr.renderer()
    getter = getattr(renderer, 'symbol', None)
    sym = getter() if getter is not None else None
    if sym is None:
        return
    done = lyr.customProperty('visit_status') == 'Visited'
    old, new = Qt.PenStyle.SolidLine, Qt.PenStyle.DashLine
    if not done:
        old, new = new, old
    changed = False
    for i in range(sym.symbolLayerCount()):
        sl = sym.symbolLayer(i)
        # any other line was chosen by hand and stays
        if hasattr(sl, 'setStrokeStyle') and sl.strokeStyle() == old:
            sl.setStrokeStyle(new)
            changed = True
    if check.is_check(lyr.customProperty('circle_site')):
        changed = check.color_pin(sym, done) or changed
    if changed:
        lyr.triggerRepaint()
        iface.layerTreeView().refreshLayerSymbology(lyr.id())


def current_circle_color():
    kind = basemap_kind()
    if kind == 'osm':
        return OSM_COLOR
    return SAT_COLOR


def update_circle_colors(*args):
    try:
        kind = basemap_kind()
        if kind is None:
            return
        color = OSM_COLOR if kind == 'osm' else SAT_COLOR
        qcolor = QColor(color)
        for lyr in circle_layers():
            try:
                set_circle_color(lyr, qcolor)
            except Exception:
                print('Site Circles: could not recolour ' + lyr.name()
                      + ':\n' + traceback.format_exc())
        if SC.get('kind') != kind:
            SC['kind'] = kind
            panel = SC.get('panel')
            if panel is not None:
                if kind == 'osm':
                    panel.status.setText('Circle colour: OpenStreetMap')
                else:
                    panel.status.setText('Circle colour: satellite')
    except Exception:
        print('Site Circles colour update failed:\n'
              + traceback.format_exc())


def queue_color_update(*args):
    """Waits a moment so a burst of signals only runs one update."""
    timer = SC.get('timer')
    if timer is None:
        timer = QTimer()
        timer.setSingleShot(True)
        timer.timeout.connect(update_circle_colors)
        SC['timer'] = timer
    timer.start(80)


# ---- route order and distance ------------------------------------------

def hav_km(a, b):
    r = 6371.0088
    p1 = math.radians(a.y())
    p2 = math.radians(b.y())
    dphi = p2 - p1
    dlam = math.radians(b.x() - a.x())
    h = math.sin(dphi / 2) ** 2
    h += math.cos(p1) * math.cos(p2) * math.sin(dlam / 2) ** 2
    return 2 * r * math.asin(math.sqrt(h))


def start_point():
    if START_LATLON:
        return QgsPointXY(START_LATLON[1], START_LATLON[0])
    return None


DRIVES = {}                      # 'now': the roads, while the plugin is loaded


def gaps(points, ask=True):
    """way(p, q) -> (km, hours) between these points: by road when the roads
    of all of them are known, else an estimate from the straight distance."""
    table = DRIVES['now'].table(points, ask) if 'now' in DRIVES else None

    def way(p, q):
        known = table(p, q) if table is not None else None
        if known is not None:
            return known
        km = hav_km(p, q) * ROAD_FACTOR
        return km, km / AVG_SPEED_KMH if AVG_SPEED_KMH else 0.0
    return way


def best_route(points, way):
    """Visiting order (list of indexes) with the quickest total drive."""
    n = len(points)
    if n <= 1:
        return list(range(n))
    start = start_point()

    def cost_of(a, b):
        return way(a, b)[1 if AVG_SPEED_KMH else 0]
    dist = []
    for a in points:
        dist.append([cost_of(a, b) for b in points])
    d_start = None
    if start is not None:
        d_start = [cost_of(start, p) for p in points]

    def cost(order):
        total = d_start[order[0]] if d_start else 0.0
        for i in range(len(order) - 1):
            total += dist[order[i]][order[i + 1]]
        if RETURN_TO_START and d_start:
            total += d_start[order[-1]]
        return total

    if n <= 8:
        best = None
        best_cost = None
        for perm in itertools.permutations(range(n)):
            if d_start is None and perm[0] > perm[-1]:
                continue
            c = cost(perm)
            if best_cost is None or c < best_cost:
                best = perm
                best_cost = c
        return list(best)

    # many circles: nearest neighbour
    if d_start:
        cur = min(range(n), key=lambda i: d_start[i])
    else:
        cx = sum(p.x() for p in points) / n
        cy = sum(p.y() for p in points) / n
        centre = QgsPointXY(cx, cy)
        cur = max(range(n), key=lambda i: hav_km(centre, points[i]))
    order = [cur]
    left = set(range(n))
    left.discard(cur)
    while left:
        nxt = min(left, key=lambda j: dist[order[-1]][j])
        order.append(nxt)
        left.discard(nxt)
    return order


def plan_day(recs, ask=True):
    """Orders a day's circle records and returns (ordered, km, hours).
    ask=False doesn't look up roads, for days that are only tried out."""
    centers = [r['center'] for r in recs]
    start = start_point()
    way = gaps(centers + ([start] if start is not None else []), ask)
    ordered = [recs[i] for i in best_route(centers, way)]
    km = hrs = 0.0
    last = start
    for n, r in enumerate(ordered):
        leg = way(last, r['center']) if last is not None else (0.0, 0.0)
        r['order'] = n + 1
        r['leg_km'] = leg[0]
        km += leg[0]
        hrs += leg[1]
        last = r['center']
    if RETURN_TO_START and start is not None and ordered:
        leg = way(last, start)
        km += leg[0]
        hrs += leg[1]
    return ordered, km, hrs


MAPS_STOPS = 11         # Google Maps takes a start, nine stops and an end


def maps_link(points):
    """A link to the driving route through these points (WGS 84), in this order."""
    spots = ['%.6f,%.6f' % (p.y(), p.x()) for p in points[:MAPS_STOPS]]
    parts = [('destination', spots[-1])]
    if len(spots) > 1:
        parts.insert(0, ('origin', spots[0]))
    if len(spots) > 2:
        parts.append(('waypoints', '|'.join(spots[1:-1])))
    parts.append(('travelmode', 'driving'))
    return ('https://www.google.com/maps/dir/?api=1&'
            + '&'.join(k + '=' + quote(v, safe='') for k, v in parts))


def day_summary(ordered):
    keys = set()
    info = {}
    for r in ordered:
        keys |= r['src_keys']
        for b, v in r['bcf_info'].items():
            info[b] = v
    return keys, info


def info_totals(info):
    cells = sum(v[0] for v in info.values())
    maxd = max([v[1] for v in info.values()] or [0])
    return cells, maxd


def limit_flags(stops, src, km, hrs):
    """stops = the records of the day."""
    out = []
    more = day_rule.too_much([r['site'] for r in stops])
    if more:                         # planned before the plugin kept to it
        out.append(more)
    if MAX_SOURCES_PER_DAY and src > MAX_SOURCES_PER_DAY:
        out.append('sources %d > %d' % (src, MAX_SOURCES_PER_DAY))
    if MAX_KM_PER_DAY and km > MAX_KM_PER_DAY:
        out.append('km %.0f > %d' % (km, MAX_KM_PER_DAY))
    if MAX_HOURS_PER_DAY and hrs > MAX_HOURS_PER_DAY:
        out.append('hours %.1f > %s' % (hrs, MAX_HOURS_PER_DAY))
    return out


# ---- interference priority ---------------------------------------------

def squash(text):
    return re.sub(r'[\s_]+', '', str(text).lower())


def find_col_index(fields, names):
    """Column position by name, ignoring case, spaces and underscores."""
    wanted = [squash(n) for n in names]
    for i in range(len(fields)):
        if squash(fields[i].name()) in wanted:
            return i
    return -1


def build_interference_index(layer):
    """BCF name -> {'cells', 'total', 'max'} from the weekly table."""
    if layer is None:
        return {}, ''
    return LAYERS.get(layer, 'interference', read_interference)


def read_interference(layer):
    index = {}
    fields = layer.fields()
    bi = find_col_index(fields, INT_BCF_NAMES)
    di = find_col_index(fields, INT_DAYS_NAMES)
    if bi < 0 or di < 0:
        msg = ('Could not find the BCF Name or days column in '
               + layer.name() + '.')
        return index, msg
    req = QgsFeatureRequest()
    req.setFlags(QgsFeatureRequest.NoGeometry)
    req.setSubsetOfAttributes([bi, di])
    for n, f in enumerate(layer.getFeatures(req)):
        if n % 200 == 199:
            yield
        key = norm(fmt(f.attribute(bi)))
        if not key:
            continue
        try:
            days = float(f.attribute(di))
        except (TypeError, ValueError):
            continue
        if key not in index:
            index[key] = {'cells': 0, 'total': 0, 'max': 0}
        entry = index[key]
        entry['total'] += 1
        if days >= INT_MIN_DAYS:
            entry['cells'] += 1
        if days > entry['max']:
            entry['max'] = days
    return index, ''


def priority_text(cells):
    if cells >= HIGH_CELLS:
        return 'High'
    if cells >= MED_CELLS:
        return 'Medium'
    if cells > 0:
        return 'Low'
    return '-'


def visit_icon(state):
    """A small coloured dot for a visit state."""
    cache = SC.setdefault('visit_icons', {})
    if state not in cache:
        pm = QPixmap(14, 14)
        pm.fill(Qt.GlobalColor.transparent)
        p = QPainter(pm)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(VISIT_COLORS.get(state, '#78909c')))
        p.drawEllipse(2, 2, 10, 10)
        p.end()
        cache[state] = QIcon(pm)
    return cache[state]


def group_state(total, visited, ongoing):
    """Dot colour for a day or week: all done, started, or not started."""
    if total and visited == total:
        return 'Visited'
    if visited or ongoing:
        return 'Ongoing'
    return 'Planned'


def make_record(layer, site, date_text, shape, crs, ctx):
    # what is inside a circle stays the same until a layer changes
    memo = ctx.get('memo', {})
    where = (bytes(shape.asWkb()), crs.authid() or crs.toWkt())
    if where not in memo:
        keys = set()
        for lyr in ctx['src_layers']:
            for fid in ids_in_shape(lyr, shape, crs):
                keys.add((lyr.id(), fid))
        names = []
        for lyr in ctx['site_layers'] if not check.is_check(site) else ():
            known = site_index(lyr).names
            for fid in ids_in_shape(lyr, shape, crs):
                names.append(norm(known[fid][0]))
        memo[where] = (keys, names)
    keys, names = memo[where]
    info = {}
    for b in names:
        if b and b not in info:
            e = ctx['index'].get(b)
            if e:
                info[b] = (e['cells'], e['max'])
            else:
                info[b] = (0, 0)
    visit = 'Planned'
    note = ''
    if layer is not None:
        visit = layer.customProperty('visit_status') or 'Planned'
        if visit not in VISIT_STATES:
            visit = 'Planned'          # old 'Not visited' entries
        note = layer.customProperty('visit_note') or ''
    return {
        'layer': layer,
        'key': layer.id() if layer is not None else '',  # the layer can go
        'site': site,
        'date': date_text,
        'week': week_of(date_text),
        'shape': shape,
        'center': shape.centroid().asPoint(),
        'src_keys': set(keys),
        'bcf_info': info,
        'visit': str(visit),
        'note': str(note),
        'order': 0,
        'leg_km': 0.0,
    }


# ---- export helpers ------------------------------------------------

def table_data(table):
    heads = []
    for c in range(table.columnCount()):
        heads.append(table.horizontalHeaderItem(c).text())
    rows = []
    for r in range(table.rowCount()):
        row = []
        for c in range(table.columnCount()):
            item = table.item(r, c)
            row.append(item.text() if item is not None else '')
        rows.append(row)
    return heads, rows


def write_csv(path, heads, rows):
    with open(path, 'w', newline='', encoding='utf-8-sig') as fh:
        writer = csv.writer(fh)
        writer.writerow(heads)
        writer.writerows(rows)


def column_types(heads, rows):
    types = []
    for c, h in enumerate(heads):
        kind = 'string'
        if h in INT_HEADERS:
            kind = 'integer'
        elif h in FLOAT_HEADERS:
            kind = 'double'
        if kind != 'string':
            for row in rows:
                v = row[c]
                if v == '':
                    continue
                try:
                    float(v)
                except ValueError:
                    kind = 'string'
                    break
        types.append(kind)
    return types


def write_xlsx(path, sheet, heads, rows):
    try:
        types = column_types(heads, rows)
        parts = []
        for h, t in zip(heads, types):
            parts.append('field=' + quote(h, safe='') + ':' + t.replace('string', 'string(0)'))
        mem = QgsVectorLayer('none?' + '&'.join(parts), sheet, 'memory')
        if not mem.isValid() or mem.fields().count() != len(heads):
            return False, 'could not build the table'
        feats = []
        for row in rows:
            nf = QgsFeature(mem.fields())
            attrs = []
            for v, t in zip(row, types):
                if t == 'string':
                    attrs.append(v)
                elif v == '':
                    attrs.append(None)
                elif t == 'integer':
                    attrs.append(int(round(float(v))))
                else:
                    attrs.append(float(v))
            nf.setAttributes(attrs)
            feats.append(nf)
        mem.dataProvider().addFeatures(feats)

        opts = QgsVectorFileWriter.SaveVectorOptions()
        opts.driverName = 'XLSX'
        opts.layerName = sheet
        ctx = QgsProject.instance().transformContext()
        result = write_layer(
            mem, path, ctx, opts)
        if result[0] != QgsVectorFileWriter.NoError:
            return False, str(result[1])
        problem = broken_xlsx(path)
        return not problem, problem
    except Exception as e:
        return False, str(e)


# ---- schedule tree helpers ----


def tree_tag(item):
    return item.data(0, Qt.ItemDataRole.UserRole) or ''


def collect_circle_ids(item, out):
    tag = tree_tag(item)
    if tag.startswith('c|'):
        if tag[2:] not in out:
            out.append(tag[2:])
        return
    for i in range(item.childCount()):
        collect_circle_ids(item.child(i), out)


def zoom_to_layers(layers):
    if not layers:
        return
    canvas = iface.mapCanvas()
    dest = canvas.mapSettings().destinationCrs()
    project = QgsProject.instance()
    rect = None
    for lyr in layers:
        xform = QgsCoordinateTransform(lyr.crs(), dest, project)
        r = xform.transformBoundingBox(lyr.extent())
        if rect is None:
            rect = QgsRectangle(r)
        else:
            rect.combineExtentWith(r)
    rect.scale(1.3)
    canvas.setExtent(rect)
    canvas.refresh()


# ---- map tool, combos, tables ---------------------------------------

class SiteTool(QgsMapToolIdentify):
    def __init__(self, callback, layers=None):
        super().__init__(iface.mapCanvas())
        self.callback = callback
        self.layers = layers or get_click_layers

    def canvasReleaseEvent(self, event):
        layers = self.layers()
        if not layers:
            iface.messageBar().pushWarning(
                'Site Circles',
                'Choose the layer under Setup in the panel first.')
            return
        if layers[0].customProperty(SAVED_SITES):
            self.nearest(event.pos(), layers[0])
            return
        mode = QgsMapToolIdentify.TopDownStopAtFirst
        results = self.identify(event.pos().x(), event.pos().y(), layers, mode)
        if not results:
            return
        hit = results[0]
        self.callback(hit.mLayer, hit.mFeature)

    def nearest(self, pos, layer):
        """The places of the masterlist are not on the map: take the nearest
        one, the point where the wedges of a site meet."""
        here = self.toMapCoordinates(pos)
        side = 14 * self.canvas().mapUnitsPerPixel()
        box = QgsGeometry.fromRect(QgsRectangle(
            here.x() - side, here.y() - side, here.x() + side, here.y() + side))
        found = features_in_shape(
            layer, box, self.canvas().mapSettings().destinationCrs())
        if not found:
            return
        spots = motion.to_map([f.geometry().asPoint() for f in found], WGS)
        near = min(range(len(found)), key=lambda i: spots[i].sqrDist(here))
        self.callback(layer, found[near])


class TargetCombo(QComboBox):
    def __init__(self, refresh):
        super().__init__()
        self._refresh = refresh

    def showPopup(self):
        self._refresh()
        super().showPopup()


def make_table(headers, on_click):
    table = QTableWidget(0, len(headers))
    table.setHorizontalHeaderLabels(headers)
    table.setEditTriggers(QAbstractItemView.EditTrigger.NoEditTriggers)
    table.setSelectionBehavior(QAbstractItemView.SelectionBehavior.SelectRows)
    table.setSortingEnabled(True)
    table.setMinimumHeight(80)
    table.setAlternatingRowColors(True)
    table.setShowGrid(False)
    table.verticalHeader().setVisible(False)
    table.cellClicked.connect(lambda r, c: on_click(table, r))
    return table


class Cancelled(Exception):
    """Raised inside a long task when the Cancel button was pressed."""


class SiteCirclesPanel(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.setMinimumWidth(300)
        self.site_rows = []
        self.src_rows = []
        self.src_vals = []
        self.src_shown = []
        self.last_site = ''
        self.restoring = False
        self.sched_dirty = True
        self.sched_data = None
        self.sched_flat = []
        self.expanded = set()
        self.expanded_init = False
        self.rendering = False
        self.setup_opened = False    # by the plugin, not by the person
        self.many = False       # several circles are being added
        self.agreed = False     # the question about the limits was asked once for all
        self.overlapping = 0    # how many of them share sources with another circle
        self.uncopied = []      # those that the safety copy does not have yet
        self.memo = (None, {})  # what is inside each circle
        self.watch = sources.Watch(self)

        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)

        # 1) Setup: the three dropdowns, folded away once they are chosen
        self.setup_box = QgsCollapsibleGroupBox('Setup')
        sform = QFormLayout(self.setup_box)
        self.combo = compact(TargetCombo(self.refresh_targets))
        self.src_combo = compact(TargetCombo(self.refresh_targets))
        self.int_combo = compact(TargetCombo(self.refresh_targets))
        sform.addRow('Sites', self.combo)
        self.btn_sources = QPushButton('New file...')
        self.btn_sources.setToolTip('Swap in a newer Appsheet. It takes the '
                                    'place of the old one and keeps its style')
        self.btn_sources.clicked.connect(
            lambda checked=False: self.new_sources())
        self.btn_sources.setSizePolicy(QSizePolicy.Policy.Maximum,
                                       QSizePolicy.Policy.Fixed)
        self.src_row = QHBoxLayout()
        self.src_row.setSpacing(6)
        self.src_row.addWidget(self.src_combo, 1)
        self.src_row.addWidget(self.btn_sources)
        sform.addRow('Sources', self.src_row)
        sform.addRow('Interference', self.int_combo)
        lay.addWidget(self.setup_box)

        # 2) Date and radius on one slim row
        drow = QHBoxLayout()
        drow.setSpacing(6)
        self.date_edit = QDateEdit(QDate.currentDate())
        self.own_day = QDate.currentDate()      # the date nobody chose
        self.date_edit.dateChanged.connect(self.host.plan_date_changed)
        self.date_edit.setCalendarPopup(True)
        self.date_edit.setDisplayFormat(DATE_FORMAT)
        cal = QCalendarWidget()
        cal.setGridVisible(False)
        cal.setVerticalHeaderFormat(QCalendarWidget.VerticalHeaderFormat.NoVerticalHeader)
        cal.setHorizontalHeaderFormat(QCalendarWidget.HorizontalHeaderFormat.ShortDayNames)
        cal.setFirstDayOfWeek(Qt.DayOfWeek.Monday)
        self.date_edit.setCalendarWidget(cal)
        self.radius = QSpinBox()
        self.radius.setRange(0, 20000)
        self.radius.setSpecialValueText('By territory')     # shown for 0
        self.radius.setSingleStep(100)
        self.radius.setSuffix(' m')
        self.radius.setToolTip(
            'Radius of new circles. Choosing a territory above sets it: '
            + ', '.join('%s %d m' % c for c in RADIUS_M.items())
            + '.\nBy territory (the lowest value) gives each site the radius '
            'of its own territory, and %d m when that is not known.\n'
            'You can type another radius. Circles that exist keep theirs.' % OTHER_RADIUS_M)
        self.radius_choice = None           # the territory that has set it
        self.follow_territory()
        drow.addWidget(QLabel('Date'))
        drow.addWidget(self.date_edit, 1)
        drow.addWidget(QLabel('Radius'))
        drow.addWidget(self.radius, 1)
        lay.addLayout(drow)

        # 3) The two map tools
        self.btn_add = QPushButton(make_icon(False), ' Add circle')
        self.btn_check = QPushButton(check.icon(), ' Verify')
        self.btn_sel = QPushButton(make_icon(True), ' Select inside')
        self.btn_add.setToolTip('Tracking: click a site on the map. The roads '
                                'inside its circle are driven')
        self.btn_sel.setToolTip('Click a site that has a circle, to list what '
                                'is inside')
        self.btn_check.setToolTip('Verification: click a source on the map, to '
                                  'plan a stop that only checks that source')
        self.btn_add.setObjectName('primary')
        self.tool_add = SiteTool(self.do_add)
        self.tool_sel = SiteTool(self.do_select)
        self.tool_check = SiteTool(
            lambda layer, feat: self.verify([(layer, feat)]), source_layers)
        pairs = [(self.btn_add, self.tool_add),
                 (self.btn_sel, self.tool_sel),
                 (self.btn_check, self.tool_check)]
        for btn, tool in pairs:
            btn.setCheckable(True)
            btn.toggled.connect(
                lambda on, t=tool: self.activate(t, on))
            tool.deactivated.connect(
                lambda b=btn: b.setChecked(False))
        lay.addLayout(row(self.btn_add, self.btn_check, self.btn_sel))
        self.btn_week = QPushButton('Plan my week')
        self.btn_week.setToolTip('Open the board under the map: suggestions '
                                 'for each day, drag to adjust')
        self.btn_week.clicked.connect(self.open_board)
        self.btn_list = QPushButton('Add from a list')
        self.btn_list.setToolTip('Paste sites, with their dates if you like, '
                                 'and add all their circles')
        self.btn_list.clicked.connect(self.add_list)
        lay.addLayout(row(self.btn_week, self.btn_list))

        self.status = QLabel()
        self.status.setWordWrap(True)
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        lay.addWidget(self.status)

        # table headers
        site_headers = ['Layer']
        for header, index in SITE_COLS:
            site_headers.append(header)
        site_headers.extend(['Vendor', 'Distance (m)'])
        src_headers = ['Layer']
        for header, index in SRC_COLS:
            src_headers.append(header)
        src_headers.append('Circle Sites')

        self.site_table = make_table(site_headers, self.pan_to_row)
        self.src_table = make_table(src_headers, self.pan_to_row)
        for table, header in ((self.site_table, SITE_COLS[0][0]),
                              (self.src_table, 'Source Name')):
            table.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            table.customContextMenuRequested.connect(
                lambda pos, t=table, h=header: self.table_menu(t, h, pos))

        # Sources tab = one slim filter row + table
        src_page = QWidget()
        sl = QVBoxLayout(src_page)
        sl.setContentsMargins(6, 6, 6, 6)
        sl.setSpacing(6)
        self.f_activity = compact(QComboBox())
        self.f_status = compact(QComboBox())
        self.f_search = QLineEdit()
        self.f_search.setObjectName('search')
        self.f_search.setPlaceholderText('Search...')
        self.f_search.setClearButtonEnabled(True)
        self.f_search.setMinimumWidth(60)
        frow = QHBoxLayout()
        frow.setSpacing(6)
        frow.addWidget(self.f_activity, 1)
        frow.addWidget(self.f_status, 1)
        frow.addWidget(self.f_search, 1)
        sl.addLayout(frow)
        sl.addWidget(self.src_table, 1)
        self.btn_verify = QPushButton('Verify the selected sources')
        self.btn_verify.setToolTip('Plan a stop that only checks each source, '
                                   'on the date above. No circle to drive')
        self.btn_verify.clicked.connect(
            lambda checked=False: self.verify(self.chosen_sources()))
        sl.addWidget(self.btn_verify)
        self.fill_filter(self.f_activity, 'All activities', [])
        self.fill_filter(self.f_status, 'All statuses', [])
        self.f_activity.currentIndexChanged.connect(self.show_sources)
        self.f_status.currentIndexChanged.connect(self.show_sources)
        self.f_search.textChanged.connect(self.show_sources)

        # Schedule tab = filters, one toolbar and the week > day tree
        sched_page = QWidget()
        cl = QVBoxLayout(sched_page)
        cl.setContentsMargins(6, 6, 6, 6)
        cl.setSpacing(6)

        self.f_week = compact(QComboBox())
        self.f_visit = compact(QComboBox())
        self.f_order = compact(QComboBox())
        self.f_week.addItem('All weeks', '')
        self.f_visit.addItem('All visits', '')
        for s in VISIT_STATES:
            self.f_visit.addItem(visit_icon(s), s, s)
        self.f_order.addItem('Route order', 'route')
        self.f_order.addItem('Priority first', 'priority')
        for combo in (self.f_week, self.f_visit, self.f_order):
            combo.currentIndexChanged.connect(self.render_schedule)
        cl.addLayout(row(self.f_week, self.f_visit, self.f_order))

        # the same actions feed the toolbar and the right-click menu
        self.act_refresh = self.make_action('Refresh', self.refresh_schedule)
        self.act_refresh.setIcon(QgsApplication.getThemeIcon(
            '/mActionRefresh.svg'))
        self.act_refresh.setToolTip('Read the circles and count again')
        self.act_plan = self.make_action(
            'Planned', lambda: self.set_visit('Planned'))
        self.act_ongoing = self.make_action(
            'Ongoing', lambda: self.set_visit('Ongoing'))
        self.act_done = self.make_action(
            'Visited', lambda: self.set_visit('Visited'))
        self.act_plan.setIcon(visit_icon('Planned'))
        self.act_ongoing.setIcon(visit_icon('Ongoing'))
        self.act_done.setIcon(visit_icon('Visited'))
        self.act_note = self.make_action('Add note...', self.edit_note)
        self.act_date = self.make_action('Change date...', self.change_date)
        self.act_delete = self.make_action('Delete...', self.delete_circles)
        self.act_back = self.make_action('Bring back circles...',
                                         self.bring_back)
        self.act_route = self.make_action('Play route', self.play_route)
        self.act_route.setToolTip('Run through the selected day on the map, '
                                  'in visiting order')
        self.drives = DRIVES['now'] = Drives()
        self.drives.learned_more = self.roads_learned
        self.drives.measured = self.roads_measured
        self.drives.settle()
        self.act_roads = self.make_action('Add roads...', self.add_roads)
        self.act_roads.setToolTip('Choose the file philippines.roads once. '
                                  'Play route then follows the roads, also '
                                  'without internet')
        self.act_maps = self.make_action('Open route in Google Maps',
                                         self.open_maps)
        self.act_maps.setToolTip('The driving route of the selected day on '
                                 'real roads, in your browser')
        self.act_maps_copy = self.make_action('Copy the Google Maps link',
                                              self.copy_maps)
        self.act_day = self.make_action('Copy the day plan...', self.copy_day)
        self.act_day.setToolTip('See the stops of the selected day, and copy '
                                'them as text for the drive test engineer')
        self.pictures = day_pictures.DayPictures()
        self.names = NamesReader(host.history, FOUND_SITE.clear)
        self.act_pictures = self.make_action('Copy the pictures of the day',
                                             self.copy_pictures)
        self.act_pictures.setToolTip('The map around each tracking of the '
                                     'selected day, with its circle and its '
                                     'line: paste them in a chat')
        self.act_list = self.make_action(
            'Sources of selection', self.list_sources)
        self.act_list.setIconText('Sources')        # short, so the row fits
        self.act_list.setToolTip('List the sources inside the selected week, '
                                 'day or circles')

        visit_menu = QMenu(self)
        for a in (self.act_plan, self.act_ongoing, self.act_done):
            visit_menu.addAction(a)
        visit_menu.addSeparator()
        visit_menu.addAction(self.act_note)
        self.visit_btn = QToolButton()
        self.visit_btn.setText('Visit')
        self.visit_btn.setMenu(visit_menu)
        self.visit_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        edit_menu = QMenu(self)
        edit_menu.addAction(self.act_date)
        edit_menu.addAction(self.act_delete)
        edit_menu.addSeparator()
        edit_menu.addAction(self.act_back)
        self.edit_btn = QToolButton()
        self.edit_btn.setText('Edit')
        self.edit_btn.setMenu(edit_menu)
        self.edit_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)

        route_menu = QMenu(self)
        route_menu.addAction(self.act_day)
        route_menu.addAction(self.act_pictures)
        route_menu.addSeparator()
        for a in (self.act_route, self.act_maps, self.act_maps_copy):
            route_menu.addAction(a)
        route_menu.addSeparator()
        route_menu.addAction(self.act_roads)
        route_menu.aboutToShow.connect(lambda: self.act_roads.setText(
            'Change the roads...' if self.drives.ready() else 'Add roads...'))
        self.route_btn = QToolButton()
        self.route_btn.setText('Route')
        self.route_btn.setMenu(route_menu)
        self.route_btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        self.buttons = Buttons(self.act_refresh, self.visit_btn, self.edit_btn,
                               self.route_btn, self.act_list)
        cl.addWidget(self.buttons)
        self.visit_bar = StackBar()     # planned, ongoing, visited
        cl.addWidget(self.visit_bar)
        self.gone = {}                  # circles that just left the project
        self.no_copy = False            # the safety copy could not be written the last time
        self.overdue = []               # circles whose day has passed without a visit
        self.overdue_btn = QPushButton()
        self.overdue_btn.setToolTip('Give all of them one new date. To move only '
                                    'some, select those and use Edit > Change date')
        self.overdue_btn.clicked.connect(self.move_overdue)
        self.overdue_btn.hide()
        cl.addWidget(self.overdue_btn)
        self.lost_btn = QPushButton()   # the safety copy has more than the project
        self.lost_btn.setToolTip('For example after QGIS stopped before the '
                                 'project was saved')
        self.lost_btn.clicked.connect(self.bring_back)
        self.lost_btn.hide()
        cl.addWidget(self.lost_btn)

        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(SCHED_HEADS)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.tree.setUniformRowHeights(True)
        self.tree.setAlternatingRowColors(True)
        self.tree.setMinimumHeight(80)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.tree_menu)
        self.tree.itemDoubleClicked.connect(self.zoom_item)
        self.tree.itemExpanded.connect(self.on_expanded)
        self.tree.itemCollapsed.connect(self.on_collapsed)
        cl.addWidget(self.tree, 1)

        # the tabs take all the spare room
        self.tabs = QTabWidget()
        self.tabs.addTab(self.site_table, 'Sites (0)')
        self.tabs.addTab(src_page, 'Sources (0)')
        self.tabs.addTab(sched_page, 'Schedule (0)')
        self.tabs.currentChanged.connect(self.on_tab_changed)
        lay.addWidget(self.tabs, 1)

        # two everyday buttons, the rest tucked into "More actions"
        self.btn_export = QPushButton('Export table')
        self.btn_clear = QPushButton('Deselect all')
        self.btn_layer = QPushButton('Save tab as new layer')
        self.btn_copy = QPushButton('Copy table')
        self.btn_export.clicked.connect(self.export_table)
        self.btn_clear.clicked.connect(self.deselect_all)
        self.btn_layer.clicked.connect(self.save_layer)
        self.btn_copy.clicked.connect(self.copy_table)
        lay.addLayout(row(self.btn_export, self.btn_clear))
        more = QgsCollapsibleGroupBox('More actions')
        more_layout = QVBoxLayout(more)
        more_layout.addWidget(self.btn_layer)
        more_layout.addWidget(self.btn_copy)
        lay.addWidget(more)

        # progress bar + Cancel live under the content, like Search Group
        self.shell = PanelShell(box, tool_icon("site_circles"), PAGE,
                                'circles and drive tests',
                                'sources')
        self.progress = self.shell.progress
        page_layout = QVBoxLayout(self)
        page_layout.setContentsMargins(0, 0, 0, 0)
        page_layout.addWidget(self.shell)
        self.setup_box.setCollapsed(True)
        more.setCollapsed(True)
        QgsProject.instance().cleared.connect(self.progress.cancel)

        self.refresh_targets()

        # remember the choices in the project file and QGIS settings
        self.combo.currentIndexChanged.connect(self.save_choices)
        self.src_combo.currentIndexChanged.connect(self.save_choices)
        self.int_combo.currentIndexChanged.connect(self.save_choices)

    def showEvent(self, event):
        super().showEvent(event)
        if self.sched_dirty and self.tabs.currentIndex() == 2:
            QTimer.singleShot(0, self.refresh_schedule)

    # ---- handing work to Search Group ----

    def open_board(self, *args):
        tool = self.host.tool('week_plan')
        if tool is not None:
            tool.open()

    def find_in_search(self, text, layer=None):
        search = self.host.tool('search_group')
        if search is not None and text:
            search.find([text], layer)

    def table_menu(self, table, header, pos):
        item = table.itemAt(pos)
        if item is None:
            return
        heads = [table.horizontalHeaderItem(c).text()
                 for c in range(table.columnCount())]
        cell = table.item(item.row(), heads.index(header))
        data = table.item(item.row(), 0).data(Qt.ItemDataRole.UserRole) or ''
        layer = QgsProject.instance().mapLayer(data.split('|')[0])
        text = cell.text() if cell is not None else ''
        menu = QMenu(self)
        rows = self.chosen_sources() if table is self.src_table else []
        plan = menu.addAction('Verify this source' if len(rows) == 1 else
                              'Verify %d sources' % len(rows)) if rows else None
        find = menu.addAction('Find "' + text + '" on the Search page')
        find.setEnabled(bool(text))
        chosen = menu.exec(table.viewport().mapToGlobal(pos))
        if chosen == find:
            self.find_in_search(text, layer)
        elif plan is not None and chosen == plan:
            self.verify(rows)

    def chosen_sources(self):
        """[(layer, feature)] of the selected rows of the Sources tab."""
        table = self.src_table
        wanted = {table.item(i.row(), 0).data(Qt.ItemDataRole.UserRole)
                  for i in table.selectionModel().selectedRows()}
        return [(r[0], r[1]) for r in self.src_rows
                if r[0].id() + '|' + str(r[1].id()) in wanted]

    # ---- small ui helpers ----

    def make_action(self, text, slot):
        act = QAction(text, self)
        act.triggered.connect(lambda checked=False: slot())
        return act

    def tree_menu(self, pos):
        menu = QMenu(self)
        for a in (self.act_plan, self.act_ongoing, self.act_done,
                  self.act_note):
            menu.addAction(a)
        menu.addSeparator()
        menu.addAction(self.act_date)
        menu.addAction(self.act_delete)
        menu.addSeparator()
        menu.addAction(self.act_day)
        menu.addAction(self.act_pictures)
        menu.addAction(self.act_route)
        menu.addAction(self.act_maps)
        menu.addAction(self.act_maps_copy)
        menu.addAction(self.act_list)
        circles = self.selected_circles()
        if len(circles) == 1:
            site = circle_info(circles[0])[0]
            menu.addAction('Find "' + site + '" on the Search page',
                           lambda: self.find_in_search(
                               site, (own_site_layers() or [None])[0]))
        point = self.tree.viewport().mapToGlobal(pos)
        run = getattr(menu, 'exec_', None) or menu.exec
        run(point)

    def busy_start(self, total, text=''):
        self.progress.start(text or 'Working...', total, wait=True)

    def busy_step(self, text=None):
        if text:
            self.progress.label.setText(text)
        self.progress.update_to(self.progress.bar.value() + 1)
        if self.progress.canceled:
            raise Cancelled()

    def busy_end(self):
        self.progress.finish()

    # ---- remembered dropdown choices ----

    def save_choices(self, *args):
        if self.restoring:
            return
        project = QgsProject.instance()
        settings = QgsSettings()
        pairs = [('sites_key', self.combo),
                 ('sources_key', self.src_combo),
                 ('int_key', self.int_combo)]
        for entry, combo in pairs:
            key = combo.currentData() or ''
            project.writeEntry(SC_SCOPE, entry, key)
            settings.setValue(settings_key(entry), key)
        self.sched_dirty = True
        QTimer.singleShot(300, warm_up)
        self.refresh_card(100)

    def refresh_card(self, tries=1):
        """The site card counts sources and knows the circle, so it has to
        follow. It waits until the new Sites layer was read in the background."""
        if SC.get('panel') is not self:
            return              # the plugin was turned off in the meantime
        if all(LAYERS.has(lyr, 'site index') for lyr in get_click_layers()):
            self.host.refresh_site()
        elif tries > 1:
            QTimer.singleShot(400, lambda: self.refresh_card(tries - 1))

    def restore_choices(self, *args):
        project = QgsProject.instance()
        settings = QgsSettings()
        self.restoring = True
        try:
            self.refresh_targets()
            pairs = [(self.combo, 'sites_key'),
                     (self.src_combo, 'sources_key'),
                     (self.int_combo, 'int_key')]
            for combo, entry in pairs:
                # the choice on this computer, then the one in the project: a
                # layer that was removed and added again has another id
                idx = -1
                for key in (settings.value(settings_key(entry), ''),
                            project.readEntry(SC_SCOPE, entry, '')[0]):
                    if key and idx < 0:
                        idx = combo.findData(key)
                if idx < 0 and combo is self.src_combo:
                    idx = self.team_sources()
                combo.setCurrentIndex(idx if idx >= 0 else 0)
        finally:
            self.restoring = False
        self.watch.settle()
        self.sched_dirty = True
        QTimer.singleShot(1500, warm_up)

    def team_sources(self):
        """Position of the team's sources layer in the dropdown, or -1."""
        for i in range(self.src_combo.count()):
            if (SOURCES_LAYER in squash(self.src_combo.itemText(i))
                    and str(self.src_combo.itemData(i)).startswith('l:')):
                return i
        return -1

    def refresh_targets(self):
        self.fill_combo(self.combo, 'Found by itself')
        self.fill_combo(self.src_combo,
                        'All visible point layers (except site layers)')
        self.fill_int_combo()

    def fill_int_combo(self):
        combo = self.int_combo
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem('None (no interference data)', '')
        for lyr in QgsProject.instance().mapLayers().values():
            if not isinstance(lyr, QgsVectorLayer):
                continue
            if lyr.customProperty('circle_site'):
                continue
            if lyr.customProperty('sources_of'):
                continue
            fields = lyr.fields()
            if find_col_index(fields, INT_BCF_NAMES) < 0:
                continue
            if find_col_index(fields, INT_DAYS_NAMES) < 0:
                continue
            combo.addItem(lyr.name(), 'l:' + lyr.id())
        idx = combo.findData(current)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        combo.blockSignals(False)

    def fill_combo(self, combo, first_text):
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(first_text, '')
        root = QgsProject.instance().layerTreeRoot()
        self.add_children(combo, root, 0, '')
        idx = combo.findData(current)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        combo.blockSignals(False)

    def add_children(self, combo, group, depth, path):
        pad = '    ' * depth
        for child in group.children():
            if QgsLayerTree.isGroup(child):
                cpath = path + '/' + child.name()
                combo.addItem(pad + '[Group] ' + child.name(),
                              'g:' + cpath)
                self.add_children(combo, child, depth + 1, cpath)
            elif QgsLayerTree.isLayer(child):
                lyr = child.layer()
                if is_site_layer(lyr):
                    combo.addItem(pad + lyr.name(), 'l:' + lyr.id())

    def open_setup(self, text):
        """A layer is missing: show where to choose it."""
        self.setup_box.setCollapsed(False)
        self.setup_opened = True
        self.status.setText(text)

    def fold_setup(self):
        """Fold Setup again, unless the person opened it."""
        if self.setup_opened:
            self.setup_box.setCollapsed(True)
            self.setup_opened = False

    def activate(self, tool, on):
        checks = tool is self.tool_check
        if on and not (source_layers() if checks else get_click_layers()):
            # say it now, not after a click on the map
            self.open_setup(
                'Choose the layer with your sources under Setup > Sources '
                'first.' if checks else
                'Choose the layer with your sites under Setup > Sites first. '
                'Or run the wedges, then the masterlist is used.')
            for btn in (self.btn_add, self.btn_sel, self.btn_check):
                btn.setChecked(False)
        elif on:
            self.fold_setup()
            iface.mapCanvas().setMapTool(tool)
            if checks:
                self.status.setText('Click a source on the map.')
            elif get_click_layers()[0].customProperty(SAVED_SITES):
                self.status.setText(
                    'No Sites layer, so the places come from the masterlist. '
                    'Click where the wedges of a site meet.')
        elif iface.mapCanvas().mapTool() == tool:
            iface.actionPan().trigger()

    # ---- table helpers ----

    def current_data(self):
        """(name, headers, rows) of the tab that is open."""
        idx = self.tabs.currentIndex()
        if idx == 2:
            if self.sched_dirty:
                self.refresh_schedule()
            return 'Schedule', SCHED_FLAT_HEADS, self.sched_flat
        table = self.site_table if idx == 0 else self.src_table
        heads, rows = table_data(table)
        return ['Sites', 'Sources'][idx], heads, rows

    @goes_first
    def on_tab_changed(self, index):
        if index == 2 and self.sched_dirty:
            self.refresh_schedule()

    def deselect_all(self):
        clear_selections()
        iface.mapCanvas().refresh()
        self.site_rows = []
        self.set_sources([])
        self.fill_sites([])
        self.status.setText('')

    def copy_table(self):
        name, heads, rows = self.current_data()
        lines = ['\t'.join(heads)]
        for row in rows:
            lines.append('\t'.join([str(v) for v in row]))
        QApplication.clipboard().setText('\n'.join(lines))
        self.status.setText('Table copied. Paste it into Excel.')

    def pan_to_row(self, table, row):
        item = table.item(row, 0)
        if item is None:
            return
        data = item.data(Qt.ItemDataRole.UserRole)
        if not data:
            return
        layer_id, fid = data.split('|')
        layer = layer_of(layer_id)
        if layer is None:
            return
        # the rows of the tables hold their features, no need to read them
        feat = next((r[1] for r in self.site_rows + self.src_rows
                     if r[1].id() == int(fid) and r[0] == layer), None)
        if feat is None or not feat.hasGeometry():
            iface.mapCanvas().panToFeatureIds(layer, [int(fid)])
        else:
            box = feat.geometry().boundingBox()
            iface.mapCanvas().setCenter(
                motion.to_map([box.center()], layer.crs())[0])
            iface.mapCanvas().refresh()
        tool = self.host.tool('site_circles')
        if tool is not None:
            tool.show_card_by_id(layer, int(fid))

    def show_card(self, layer, feat):
        tool = self.host.tool('site_circles')
        if tool is not None:
            tool.show_card(layer, feat)

    # ---- export ----

    def export_table(self):
        name, heads, rows = self.current_data()
        if not rows:
            self.status.setText('Nothing in the ' + name + ' tab yet.')
            return
        rows = [[str(v) for v in row] for row in rows]
        project = QgsProject.instance()
        folder = project.homePath() or os.path.expanduser('~')
        stamp = QDate.currentDate().toString('yyyyMMdd')
        default = os.path.join(folder, name + '_' + stamp)
        path, chosen = QFileDialog.getSaveFileName(
            iface.mainWindow(), 'Export ' + name, default,
            'Excel workbook (*.xlsx);;CSV file (*.csv)')
        if not path:
            return
        low = path.lower()
        if not (low.endswith('.xlsx') or low.endswith('.csv')):
            path += '.csv' if 'csv' in chosen.lower() else '.xlsx'
        try:
            if path.lower().endswith('.csv'):
                write_csv(path, heads, rows)
                self.status.setText('Saved: ' + path)
                return
            ok, msg = write_xlsx(path, name, heads, rows)
            if ok:
                self.status.setText('Saved: ' + path)
                return
            csv_path = path[:-5] + '.csv'
            write_csv(csv_path, heads, rows)
            QMessageBox.warning(
                iface.mainWindow(), 'Export',
                'Excel export failed (' + msg + ').\n'
                'Saved as CSV instead:\n' + csv_path)
            self.status.setText('Saved: ' + csv_path)
        except Exception as e:
            QMessageBox.warning(
                iface.mainWindow(), 'Export',
                'Could not save the file. Is it open in Excel?\n' + str(e))

    # ---- adding circles ----

    def make_context(self):
        site_layers = get_click_layers()
        src_layers = get_source_layers(site_layers)
        index, msg = build_interference_index(get_interference_layer())
        stamp = [[LAYERS.stamp(lyr) for lyr in group]
                 for group in (site_layers, src_layers)]
        if self.memo[0] != stamp:
            self.memo = (stamp, {})
        return {'site_layers': site_layers, 'src_layers': src_layers,
                'index': index, 'msg': msg, 'memo': self.memo[1]}

    def check_overlap(self, name, new_geom):
        src_layers = get_source_layers(get_click_layers())
        lines = []
        quiet = 0
        for clyr in circle_layers():
            site, date_text = circle_info(clyr)
            if site == name or check.is_check(site):
                continue
            shape = circle_shape(clyr)
            if not shape.boundingBoxIntersects(new_geom):
                continue
            inter = new_geom.intersection(shape)
            if inter is None or inter.isEmpty() or inter.area() <= 0:
                continue
            total = 0
            for lyr in src_layers:
                total += len(ids_in_shape(lyr, inter, WGS))
            if total > 0:
                lines.append(site + ' (' + date_text + '): '
                             + str(total) + ' sources already covered')
            else:
                quiet += 1
        return lines, quiet

    def limit_problems(self, name, text, new_geom, ctx):
        recs = []
        for clyr in circle_layers():
            site, dt = circle_info(clyr)
            if site == name or dt != text:
                continue
            recs.append(make_record(clyr, site, dt, circle_shape(clyr),
                                    clyr.crs(), ctx))
        recs.append(make_record(None, name, text, new_geom, WGS, ctx))
        ordered, km, hrs = plan_day(recs)
        keys, info = day_summary(ordered)
        flags = limit_flags((), len(keys), km, hrs)    # sites: see do_add
        if not flags:
            return []
        total = ('Day total: %d sites, %d sources, %.0f km (~%.1f h)'
                 % (len(ordered), len(keys), km, hrs))
        return flags + [total]

    def follow_territory(self):
        """Another territory was chosen: its radius. A radius that was typed
        stays until then."""
        choice = self.host.territory.choice
        if choice != self.radius_choice:
            self.radius_choice = choice
            self.radius.setValue(RADIUS_M.get(choice, 0))

    def radius_for(self, *sites):
        """The radius of a new circle for a site (its BCF name)."""
        typed = self.radius.value()
        return max(100, typed) if typed else self.host.territory.radius(*sites)

    @goes_first
    def do_add(self, layer, feat, sites=(), date=None):
        """sites: BCF names that say the territory of a place without one.
        date: a day that has room, else the one on the page is used."""
        project = QgsProject.instance()
        name = name_of(feat)
        if not name:
            self.status.setText('This site has no name in the ' + NAME_FIELD
                                + ' column, so it cannot get a circle.')
            return

        if not project.homePath():
            QMessageBox.warning(iface.mainWindow(), 'Site circle',
                                'Save your QGIS project first.')
            return

        given = date is not None
        date = date or self.date_edit.date()
        text = date.toString(DATE_FORMAT)
        old = circle_for(name, get_col(feat, SITE_COLS[0][0], None))
        if old is not None:
            name = circle_info(old)[0]
        was = circle_info(old)[1] if old is not None else ''
        full = None
        if not given and was != text and not (
                old is not None and is_record(old, date)):
            loads = day_loads([old.id()] if old is not None else ())
            if not day_rule.room(loads, date):
                full, date = date, day_rule.next_with_room(loads, date)
                text = date.toString(DATE_FORMAT)
        header, pos = SITE_COLS[0]
        radius = self.radius_for(*(sites or [get_col(feat, header, pos)]))

        center = wgs_place(layer, feat)
        if center is None:
            self.status.setText(name + ' has no usable latitude and longitude '
                                'in the Sites layer, so it cannot get a '
                                'circle.')
            return
        ring = circle_ring(center, radius)
        new_geom = QgsGeometry.fromPolygonXY([ring])

        # overlap and daily-limit warnings
        lines, quiet = self.check_overlap(name, new_geom)
        ctx = self.make_context()
        problems = self.limit_problems(name, text, new_geom, ctx)
        seen = self.visit_text(old) if old is not None and was != text else ''
        if self.agreed:                       # asked once for all of them
            self.overlapping += bool(lines)
        elif lines or problems or seen or full:
            parts = []
            if full:
                parts.append('%s The next day with room is %s.'
                             % (day_rule.why_not(loads, full),
                                day_rule.title(date)))
            if seen:
                more = ' and keeps its visit and note.'
                if (old.customProperty('visit_status') == 'Visited'
                        and date > QDate.currentDate()):
                    more = ' for another visit. The earlier one is kept.'
                parts.append('This site already has a circle on ' + was + ' ('
                             + seen + '). It moves to ' + text + more)
            if lines:
                shown = lines[:10]
                if len(lines) > 10:
                    shown.append('... and ' + str(len(lines) - 10)
                                 + ' more')
                parts.append('Overlaps circles that already cover '
                             'sources:\n' + '\n'.join(shown))
            if problems:
                parts.append('Daily limits for ' + text + ':\n'
                             + '\n'.join(problems))
            msg = '\n\n'.join(parts) + (
                '\n\nMove it?' if seen and len(parts) == 1 + bool(full)
                else '\n\nUse that day?' if full and len(parts) == 1
                else '\n\nAdd it anyway?')
            answer = QMessageBox.question(
                iface.mainWindow(), name, msg, QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                self.status.setText('Cancelled: ' + name)
                return

        if not self.make_circle(name, center, date, radius):
            return
        if full:                   # so the next click does not ask again
            self.date_edit.setDate(date)
        self.sched_dirty = True
        if self.tabs.currentIndex() == 2:
            self.refresh_schedule()
        note = ''
        if quiet:
            note = '. Overlaps ' + counted(quiet, 'other circle') + ', '
            note += 'no sources in the overlap'
        if was and was != text:
            head = 'Moved from %s: ' % was
        else:
            head = 'Replaced: ' if was else 'Added: '
        self.status.setText('%s%s (%s, %d m)%s' % (head, name, text, radius, note))
        self.show_card(layer, feat)

    @staticmethod
    def visit_text(circle):
        """What was written down for a circle, or '' for one that is only
        planned."""
        visit = str(circle.customProperty('visit_status') or 'Planned')
        note = str(circle.customProperty('visit_note') or '')
        parts = [visit] if visit != 'Planned' else []
        if note:
            parts.append('note: ' + (note if len(note) <= 60 else note[:60] + '...'))
        return ', '.join(parts)

    # ---- adding circles from a pasted list ----

    def site_finder(self):
        """find(text) -> (layer id, feature id, site name) or None."""
        books = []
        for lyr in get_click_layers():
            index = site_index(lyr)
            names = {}
            for name, fid in index.by_name.items():
                names.setdefault(norm(name), fid)
            books.append((lyr.id(), index, names))

        def find(text):
            key = norm(text)
            for lid, index, names in books if key else ():
                fid = index.by_bcf[key][0] if key in index.by_bcf else names.get(key)
                if fid is not None and index.names[fid][1]:
                    return lid, fid, index.names[fid][1]
            return None
        return find

    def list_radius(self, site):
        """The radius for a (layer id, feature id, name) of the pasted list."""
        lyr = layer_of(site[0])
        names = site_index(lyr).names.get(site[1]) if lyr is not None else None
        return self.radius_for(names[0] if names else '')

    def ask_list(self):
        planned = dict(circle_info(c) for c in circle_layers())
        dialog = paste.PasteList(self.site_finder(), planned, self.date_edit.date(),
                                 DATE_FORMAT, iface.mainWindow(),
                                 self.list_radius)
        return dialog.new if dialog.exec() == QDialog.DialogCode.Accepted else []

    @goes_first
    def add_list(self, *args):
        if not QgsProject.instance().homePath():
            QMessageBox.warning(iface.mainWindow(), 'Site circle',
                                'Save your QGIS project first.')
            return
        if not get_click_layers():
            self.open_setup('Choose your Sites layer in Setup first, or run '
                            'the wedges.')
            return
        self.fold_setup()
        new = self.ask_list()
        if not new:
            return
        wanted = {}
        for (lid, fid, _name), _date in new:
            wanted.setdefault(lid, []).append(fid)
        rows = {}
        for lid, ids in wanted.items():
            lyr = layer_of(lid)
            for f in get_rows(lyr, ids) if lyr is not None else ():
                rows[(lid, f.id())] = wgs_place(lyr, f)
        done, stopped = 0, False
        self.busy_start(len(new), 'Adding circles...')
        try:
            with self.several(), QuietMap():
                for (lid, fid, name), date in new:
                    self.busy_step()
                    place = rows.get((lid, fid))
                    if place is None:
                        continue
                    if not self.make_circle(name, place, date,
                                            self.list_radius((lid, fid, name))):
                        break
                    done += 1
        except Cancelled:
            stopped = True
        finally:
            self.busy_end()
        self.sched_dirty = True
        self.tabs.setCurrentIndex(2)
        if self.sched_dirty:
            self.refresh_schedule()
        text = 'Added %d of %s' % (done, counted(len(new), 'circle'))
        if stopped:
            text += ', then stopped'
        elif done < len(new):
            text += '. The others have no place or could not be saved'
        self.status.setText(text + '. Save the project to keep them.')

    @contextlib.contextmanager
    def several(self):
        """Around adding many circles: what is needed once is done at the end,
        and not after each circle."""
        self.many = True
        try:
            yield
        finally:
            self.many = False
            ids, self.uncopied = self.uncopied, []
            layers = [QgsProject.instance().mapLayer(i) for i in ids]
            cleanup_groups()
            update_circle_colors()
            self.copy_circles([x for x in layers if x is not None])

    def make_circle(self, name, center, date, radius=None, again=False):
        """Save a circle and put it in the schedule, without questions.
        again: for a new visit, see visit_on()."""
        with QuietMap():
            return self.write_circle(name, center, date, radius, again)

    def write_circle(self, name, center, date, radius, again=False):
        project = QgsProject.instance()
        if not project.homePath():            # closed while circles were added
            return False
        text = date.toString(DATE_FORMAT)
        ring = circle_ring(center, radius or self.radius_for(name))
        new_geom = QgsGeometry.fromPolygonXY([ring])
        # clicking the same site again replaces its old circle,
        # and keeps its visit log
        keep = {}
        old = [lyr for lyr in project.mapLayers().values()
               if lyr.customProperty('circle_site') == name]
        for lyr in old:
            keep.update({p: v for p, v in visit_on(lyr, date, again).items() if v})

        try:
            circle = save_circle(name, text, new_geom, old)
        except OSError as e:
            QMessageBox.warning(iface.mainWindow(), 'Site circle', str(e))
            return False
        # only now: when saving fails, the old circle has to stay
        project.removeMapLayers([lyr.id() for lyr in old])

        circle.setCustomProperty('circle_site', name)
        for prop, val in keep.items():
            circle.setCustomProperty(prop, val)
        style = {}
        style['style'] = 'no'
        style['outline_color'] = current_circle_color()
        style['outline_width'] = OUTLINE_WIDTH
        circle.renderer().setSymbol(QgsFillSymbol.createSimple(style))
        if check.is_check(name):
            check.add_pin(circle)
        show_visit(circle)

        project.addMapLayer(circle, False)
        file_circle(circle, date)
        if self.many:
            self.uncopied.append(circle.id())
        else:
            cleanup_groups()
            update_circle_colors()
            self.copy_circles([circle])

        self.expanded.add('w|' + week_of(text))
        self.expanded.add('d|' + text)
        spots = motion.to_map([center] + ring, WGS)
        motion.play(motion.GrowCircle(spots[0], spots[1:],
                                      current_circle_color()))
        return True

    # ---- selecting inside a circle ----

    def inside(self, lyr, shape, circle_crs):
        found = features_in_shape(lyr, shape, circle_crs)
        lyr.selectByIds([f.id() for f in found])
        return found

    @goes_first
    def do_select(self, layer, feat):
        project = QgsProject.instance()
        name = name_of(feat)

        circle = circle_for(name, get_col(feat, SITE_COLS[0][0], None))
        if circle is None:
            QMessageBox.information(iface.mainWindow(), name,
                                    'No circle yet for this site.')
            return
        shape = circle_shape(circle)
        if shape.isEmpty():
            self.status.setText('The circle of ' + name + ' can not be read. '
                                'Schedule > Edit > Bring back circles can '
                                'make it again.')
            return

        center = wgs_place(layer, feat) or shape.centroid().asPoint()
        da = QgsDistanceArea()
        da.setSourceCrs(WGS, project.transformContext())
        da.setEllipsoid('WGS84')

        # clear the old selection first
        clear_selections()

        site_layers = get_click_layers()
        site_rows = []
        for lyr in site_layers:
            for f in self.inside(lyr, shape, circle.crs()):
                dist = da.measureLine(center, wgs_point(lyr, f))
                site_rows.append((lyr, f, dist))

        src_rows = []
        for lyr in get_source_layers(site_layers):
            for f in self.inside(lyr, shape, circle.crs()):
                src_rows.append((lyr, f, name))

        self.site_rows = site_rows
        self.last_site = name
        self.show_card(layer, feat)
        self.fill_sites(site_rows)
        self.set_sources(src_rows)
        self.status.setText(
            name + ': ' + str(len(site_rows)) + ' sites, '
            + str(len(src_rows)) + ' sources inside the circle')
        if motion.enabled():
            ring = [QgsPointXY(v) for v in shape.vertices()]
            spots = motion.to_map([shape.centroid().asPoint()] + ring,
                                  circle.crs())
            pts = [wgs_point(lyr, f)
                   for lyr, f, _ in src_rows[:motion.MAX_PULSES]]
            motion.play(motion.Radar(spots[0], spots[1:],
                                     motion.to_map(pts, WGS),
                                     current_circle_color()))

    # ---- sites table ----

    def fill_sites(self, rows):
        table = self.site_table
        table.setSortingEnabled(False)
        table.setRowCount(len(rows))
        last = len(SITE_COLS) + 2
        for r, (lyr, f, dist) in enumerate(rows):
            first = QTableWidgetItem(lyr.name())
            first.setData(Qt.ItemDataRole.UserRole, lyr.id() + '|' + str(f.id()))
            table.setItem(r, 0, first)
            vals = row_values(lyr, f, SITE_COLS)
            for c, v in enumerate(vals):
                table.setItem(r, c + 1, QTableWidgetItem(v))
            table.setItem(r, last - 1, QTableWidgetItem(
                self.host.territory.area(vals[0]).vendor))
            dist_item = QTableWidgetItem()
            dist_item.setData(Qt.ItemDataRole.DisplayRole, int(round(dist)))
            table.setItem(r, last, dist_item)
        table.setSortingEnabled(True)
        table.sortItems(last, Qt.SortOrder.AscendingOrder)
        # empty until a wedge run has saved the vendors
        table.setColumnHidden(last - 1, bool(rows) and not any(
            table.item(r, last - 1).text() for r in range(len(rows))))
        table.resizeColumnsToContents()
        self.tabs.setTabText(0, 'Sites (' + str(len(rows)) + ')')

    def rows_leave(self, ids):
        """Layers are being removed: their rows can't be used any more."""
        ids = set(ids)
        keep = [r for r in self.site_rows if r[0].id() not in ids]
        if len(keep) < len(self.site_rows):
            self.site_rows = keep
            self.fill_sites(keep)
        both = [(r, v) for r, v in zip(self.src_rows, self.src_vals)
                if r[0].id() not in ids]
        if len(both) < len(self.src_rows):
            self.src_rows = [r for r, _v in both]
            self.src_vals = [v for _r, v in both]
            self.show_sources()

    # ---- sources table and filters ----

    def fill_filter(self, combo, first, values):
        combo.blockSignals(True)
        combo.clear()
        combo.addItem(first, '')
        for v in sorted(values):
            if v:
                combo.addItem(v, v)
        combo.setCurrentIndex(0)
        combo.blockSignals(False)

    def set_sources(self, rows):
        """rows = list of (layer, feature, circle label)."""
        self.src_rows = rows
        self.src_vals = []
        acts = set()
        sts = set()
        ai = col_pos(SRC_COLS, 'Activity')
        si = col_pos(SRC_COLS, 'Status')
        for lyr, f, label in rows:
            vals = row_values(lyr, f, SRC_COLS, wait=False)
            self.src_vals.append(vals)
            if ai >= 0:
                acts.add(vals[ai])
            if si >= 0:
                sts.add(vals[si])
        self.fill_filter(self.f_activity, 'All activities', acts)
        self.fill_filter(self.f_status, 'All statuses', sts)
        self.f_search.blockSignals(True)
        self.f_search.clear()
        self.f_search.blockSignals(False)
        self.show_sources()

    def show_sources(self, *args):
        act = self.f_activity.currentData() or ''
        st = self.f_status.currentData() or ''
        text = self.f_search.text().strip().lower()
        ai = col_pos(SRC_COLS, 'Activity')
        si = col_pos(SRC_COLS, 'Status')
        shown = []
        for (lyr, f, label), vals in zip(self.src_rows, self.src_vals):
            if act and ai >= 0 and vals[ai] != act:
                continue
            if st and si >= 0 and vals[si] != st:
                continue
            if text:
                hay = lyr.name() + ' ' + ' '.join(vals) + ' ' + label
                if text not in hay.lower():
                    continue
            shown.append((lyr, f, label, vals))
        self.src_shown = shown
        self.fill_sources(shown)
        self.shell.header.set_count(len(shown))
        total = len(self.src_rows)
        if len(shown) == total:
            label = 'Sources (' + str(total) + ')'
        else:
            label = 'Sources (' + str(len(shown)) + '/' + str(total) + ')'
        self.tabs.setTabText(1, label)

    def fill_sources(self, shown):
        table = self.src_table
        table.setSortingEnabled(False)
        table.setRowCount(len(shown))
        ncols = table.columnCount()
        for r, (lyr, f, label, vals) in enumerate(shown):
            first = QTableWidgetItem(lyr.name())
            first.setData(Qt.ItemDataRole.UserRole, lyr.id() + '|' + str(f.id()))
            table.setItem(r, 0, first)
            for c, v in enumerate(vals):
                table.setItem(r, c + 1, QTableWidgetItem(v))
            table.setItem(r, ncols - 1, QTableWidgetItem(label))
        table.setSortingEnabled(True)
        table.resizeColumnsToContents()

    # ---- schedule tab: calculation ----

    @goes_first
    def refresh_schedule(self, *args):
        if self.many:
            self.sched_dirty = True
            return
        circles = circle_layers()
        if circles:
            self.names.warm()           # the day plan needs them
        self.busy_start(len(circles) + 2, 'Reading the schedule...')
        try:
            ctx = self.make_context()
            self.busy_step()
            recs = []
            for clyr in circles:
                show_visit(clyr)        # circles of an older version
                site, dt = circle_info(clyr)
                if circle_shape(clyr).isEmpty():     # its file is damaged or gone
                    self.busy_step()
                    continue
                recs.append(make_record(clyr, site, dt, circle_shape(clyr),
                                        clyr.crs(), ctx))
                self.busy_step()
            days = {}
            for r in recs:
                days.setdefault(r['date'], []).append(r)
            plans = {}
            for dt, drecs in days.items():
                ordered, km, hrs = plan_day(drecs)
                keys, info = day_summary(ordered)
                flags = limit_flags(ordered, len(keys), km, hrs)
                plans[dt] = {'ordered': ordered, 'km': km, 'hrs': hrs,
                             'keys': keys, 'info': info, 'flags': flags}
            weeks = {}
            for dt in plans:
                wk = week_of(dt) or '(no date)'
                weeks.setdefault(wk, []).append(dt)
            self.sched_data = {'plans': plans, 'weeks': weeks,
                               'has_int': bool(ctx['index']),
                               'msg': ctx['msg']}
            self.sched_dirty = False
            self.fill_week_filter(sorted(weeks, reverse=True))
            self.busy_step('Drawing the schedule...')
        except Cancelled:
            self.status.setText('Cancelled.')
            return
        finally:
            self.busy_end()
        self.render_schedule()
        self.check_copy(circles)
        self.refresh_card()
        board = self.host.tool('week_plan')
        if board is not None:
            board.week_saved()

    def keep_selection(self, draw):
        """Draw the schedule again. What is selected stays selected."""
        tags = {tree_tag(i) for i in self.tree.selectedItems()}
        place = self.tree.verticalScrollBar().value()
        draw()
        walk = QTreeWidgetItemIterator(self.tree)
        while walk.value():
            if tree_tag(walk.value()) in tags:
                walk.value().setSelected(True)
            walk += 1
        self.tree.verticalScrollBar().setValue(place)

    def roads_learned(self):
        """The distances by road are there: new order, km and limits, from
        what was read already. What is selected stays selected."""
        data = self.sched_data
        if data is not None and not self.sched_dirty:
            for p in data['plans'].values():
                p['ordered'], p['km'], p['hrs'] = plan_day(p['ordered'])
                p['flags'] = limit_flags(p['ordered'], len(p['keys']),
                                         p['km'], p['hrs'])
            text = self.status.text()
            self.keep_selection(self.render_schedule)
            self.status.setText(text)
        board = self.host.tool('week_plan')
        if board is not None:
            board.board.roads_learned()

    def roads_measured(self):
        """The km of road inside circles are there."""
        self.refresh_card()
        board = self.host.tool('week_plan')
        if board is not None:
            board.board.show_roads()

    def fill_week_filter(self, weeks):
        combo = self.f_week
        current = combo.currentData()
        combo.blockSignals(True)
        combo.clear()
        combo.addItem('All weeks', '')
        for wk in weeks:
            combo.addItem(wk, wk)
        idx = combo.findData(current)
        combo.setCurrentIndex(idx if idx >= 0 else 0)
        combo.blockSignals(False)

    # ---- schedule tab: drawing the tree ----

    def add_item(self, parent, texts, tag):
        item = QTreeWidgetItem(texts)
        item.setData(0, Qt.ItemDataRole.UserRole, tag)
        for c in range(1, 6):
            item.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
        if parent is None:
            self.tree.addTopLevelItem(item)
        else:
            parent.addChild(item)
        return item

    def render_schedule(self, *args):
        data = self.sched_data
        self.tree.clear()
        self.sched_flat = []
        self.overdue = []
        self.overdue_btn.hide()
        if data is None:
            return
        plans = data['plans']
        now = day_key(QDate.currentDate().toString(DATE_FORMAT))
        late = {dt for dt in plans
                if QDate.fromString(dt, DATE_FORMAT).isValid() and day_key(dt) < now}
        self.overdue = [r['key'] for dt in late
                        for r in plans[dt]['ordered'] if r['visit'] != 'Visited']
        n = len(self.overdue)
        self.overdue_btn.setText(
            ('1 circle is' if n == 1 else str(n) + ' circles are')
            + ' past the date and not visited. Move...')
        self.overdue_btn.setVisible(n > 0)
        weeks = data['weeks']
        has_int = data['has_int']
        wsel = self.f_week.currentData() or ''
        vsel = self.f_visit.currentData() or ''
        by_priority = self.f_order.currentData() == 'priority'
        red = QColor('#e53935')

        if not self.expanded_init and weeks:
            today = QDate.currentDate().toString(DATE_FORMAT)
            wk = week_of(today)
            if wk not in weeks:
                wk = sorted(weeks)[-1]
            self.expanded.add('w|' + wk)
            for dt in weeks[wk]:
                self.expanded.add('d|' + dt)
            self.expanded_init = True

        # the bar follows the week filter, not the visit filter
        states = [r['visit'] for wk in weeks if not wsel or wk == wsel
                  for dt in weeks[wk] for r in plans[dt]['ordered']]
        self.visit_bar.set_parts([(s, states.count(s), VISIT_COLORS[s])
                                  for s in VISIT_STATES])

        total_circles = 0
        self.rendering = True
        try:
            for wk in sorted(weeks, reverse=True):
                if wsel and wk != wsel:
                    continue
                wdays = sorted(weeks[wk], key=day_key)

                shown_days = []
                for dt in wdays:
                    shown = []
                    for r in plans[dt]['ordered']:
                        if vsel and r['visit'] != vsel:
                            continue
                        shown.append(r)
                    if shown:
                        shown_days.append((dt, shown))
                if not shown_days:
                    continue

                # week totals use every day, even filtered-out circles
                w_keys = set()
                w_info = {}
                w_km = 0.0
                w_hrs = 0.0
                w_over = 0
                w_n = 0
                w_vis = 0
                w_ong = 0
                for dt in wdays:
                    p = plans[dt]
                    w_keys |= p['keys']
                    for b, v in p['info'].items():
                        w_info[b] = v
                    w_km += p['km']
                    w_hrs += p['hrs']
                    if p['flags']:
                        w_over += 1
                    for r in p['ordered']:
                        w_n += 1
                        if r['visit'] == 'Visited':
                            w_vis += 1
                        elif r['visit'] == 'Ongoing':
                            w_ong += 1
                w_cells, w_maxd = info_totals(w_info)
                week_texts = [
                    wk + '  (' + counted(len(wdays), 'day') + ', '
                    + counted(w_n, 'circle') + ')',
                    '', str(len(w_keys)),
                    str(w_cells) if has_int else '',
                    str(int(w_maxd)) if has_int else '',
                    '',
                    str(w_vis) + '/' + str(w_n) + ' visited',
                    (counted(w_over, 'day') + ' over') if w_over else '', '']
                wtag = 'w|' + wk
                week_item = self.add_item(None, week_texts, wtag)
                fnt = week_item.font(0)
                fnt.setBold(True)
                week_item.setFont(0, fnt)
                week_item.setIcon(6, visit_icon(group_state(w_n, w_vis, w_ong)))
                if w_over:
                    week_item.setForeground(7, red)

                for dt, shown in shown_days:
                    p = plans[dt]
                    cells, maxd = info_totals(p['info'])
                    d = QDate.fromString(dt, DATE_FORMAT)
                    label = dt
                    if d.isValid():
                        label = dt + '  (' + d.toString('ddd') + ')'
                    d_vis = 0
                    d_ong = 0
                    for r in p['ordered']:
                        if r['visit'] == 'Visited':
                            d_vis += 1
                        elif r['visit'] == 'Ongoing':
                            d_ong += 1
                    flags_txt = ''
                    if p['flags']:
                        flags_txt = 'Over: ' + ', '.join(p['flags'])
                    day_texts = [
                        label, str(len(p['ordered'])), str(len(p['keys'])),
                        str(cells) if has_int else '',
                        str(int(maxd)) if has_int else '',
                        priority_text(cells) if has_int else '',
                        str(d_vis) + '/' + str(len(p['ordered'])),
                        flags_txt, '']
                    dtag = 'd|' + dt
                    day_item = self.add_item(week_item, day_texts, dtag)
                    day_item.setIcon(6, visit_icon(group_state(
                        len(p['ordered']), d_vis, d_ong)))
                    if p['flags']:
                        day_item.setForeground(7, red)

                    rows = list(shown)
                    if by_priority:
                        rows.sort(key=lambda r: (
                            -info_totals(r['bcf_info'])[0],
                            -info_totals(r['bcf_info'])[1]))
                    for r in rows:
                        rc, rm = info_totals(r['bcf_info'])
                        circle_texts = [
                            r['site'], str(r['order']),
                            str(len(r['src_keys'])),
                            str(rc) if has_int else '',
                            str(int(rm)) if has_int else '',
                            priority_text(rc) if has_int else '',
                            r['visit'], '', r['note']]
                        citem = self.add_item(day_item, circle_texts,
                                              'c|' + r['key'])
                        citem.setIcon(6, visit_icon(r['visit']))
                        citem.setForeground(
                            6, QColor(VISIT_COLORS.get(r['visit'], '#78909c')))
                        total_circles += 1
                        self.sched_flat.append([
                            wk, dt, str(r['order']), r['site'],
                            str(len(r['src_keys'])),
                            str(rc) if has_int else '',
                            str(int(rm)) if has_int else '',
                            priority_text(rc) if has_int else '',
                            r['visit'], r['note'],
                            check.activity(r['site'])])
                    day_item.setExpanded(dtag in self.expanded)
                week_item.setExpanded(wtag in self.expanded)
        finally:
            self.rendering = False

        for c in range(len(SCHED_HEADS)):
            self.tree.resizeColumnToContents(c)
        self.tabs.setTabText(2, 'Schedule (' + str(total_circles) + ')')
        msg = data['msg']
        if msg:
            self.status.setText(msg)

    def on_expanded(self, item):
        if not self.rendering:
            self.expanded.add(tree_tag(item))

    def on_collapsed(self, item):
        if not self.rendering:
            self.expanded.discard(tree_tag(item))

    # ---- schedule tab: working with the selection ----

    def selected_circles(self):
        project = QgsProject.instance()
        ids = []
        for item in self.tree.selectedItems():
            collect_circle_ids(item, ids)
        layers = []
        for lid in ids:
            lyr = project.mapLayer(lid)
            if lyr is not None:
                layers.append(lyr)
        return layers

    def selected_days(self):
        days = set()
        for lyr in self.selected_circles():
            days.add(circle_info(lyr)[1])
        return sorted(days)

    def zoom_item(self, item, col):
        ids = []
        collect_circle_ids(item, ids)
        project = QgsProject.instance()
        layers = []
        for lid in ids:
            lyr = project.mapLayer(lid)
            if lyr is not None:
                layers.append(lyr)
        zoom_to_layers(layers)
        tool = self.host.tool('site_circles')
        if len(layers) == 1 and tool is not None:
            tool.show_card_of(circle_info(layers[0])[0])

    def change_date(self):
        layers = self.selected_circles()
        if not layers:
            self.status.setText('Select a week, day or circle in the '
                                'Schedule tab first.')
            return
        self.ask_date(layers)

    def move_overdue(self, *args):
        project = QgsProject.instance()
        layers = [project.mapLayer(lid) for lid in self.overdue]
        layers = [lyr for lyr in layers if lyr is not None]
        if layers:
            self.ask_date(layers)

    def ask_date(self, layers):
        today = QDate.currentDate().toString(DATE_FORMAT)
        label = ('New date for ' + counted(len(layers), 'circle') + ' ('
                 + DATE_FORMAT.upper() + '):')
        text, ok = QInputDialog.getText(
            iface.mainWindow(), 'Change date', label, text=today)
        if not ok:
            return
        date = paste.read_date(text.strip())
        if date is None:
            self.status.setText('Nothing moved: "' + text.strip()[:40] + '" is '
                                'not a date. Write it like ' + today + '.')
            return
        done = [lyr for lyr in layers
                if lyr.customProperty('visit_status') == 'Visited']
        note = ''
        if date > QDate.currentDate() and done:
            if len(done) < len(layers):
                # a whole day or week was selected: what is visited stays there
                layers = [lyr for lyr in layers if lyr not in done]
                note = ('. ' + counted(len(done), 'visited circle')
                        + ' stayed. Select only those to visit them again')
            else:
                note = ', for another visit. The earlier one is kept'
        # those that are there already, and visits that were on that day
        fixed = [lyr for lyr in layers if is_record(lyr, date)
                 or circle_day(lyr) == date]
        moving = [lyr for lyr in layers if lyr not in fixed]
        loads = day_loads([lyr.id() for lyr in layers])
        for lyr in fixed:
            day_rule.add(loads, date, circle_cost(lyr))
        shares = day_rule.share_out(moving, date, loads, circle_cost)
        if any(day != date for day, _some in shares):
            answer = QMessageBox.question(
                iface.mainWindow(), 'Change date',
                day_rule.question(shares, date, loads, 'circle'),
                QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
            if answer != QMessageBox.StandardButton.Yes:
                self.status.setText('Nothing moved.')
                return
        stay = self.move_circles(fixed, date) if fixed else []
        for day, some in shares:
            stay += self.move_circles(some, day)
        self.keep_selection(self.refresh_schedule)
        if len(stay) == len(layers):
            self.status.setText('Nothing moved.')
            return
        layers = [lyr for lyr in layers if lyr not in stay]
        used = [day for day, _some in shares]
        if fixed and date not in used:
            used.insert(0, date)
        self.status.setText('Moved ' + counted(len(layers), 'circle') + ' to '
                            + self.days_text(used) + note
                            + '. Save the project to keep this.')

    @staticmethod
    def days_text(used):
        if len(used) == 1:
            return used[0].toString(DATE_FORMAT)
        return '%d days, %s to %s' % (len(used), used[0].toString(DATE_FORMAT),
                                      used[-1].toString(DATE_FORMAT))

    def move_circles(self, layers, date):
        """Give circles another day, without questions. Gives the circles that
        could not be saved: they stay on their day, and a message says so."""
        text = date.toString(DATE_FORMAT)
        stay = []
        with QuietMap():
            for lyr in layers:
                # each try waits 5 seconds for a locked file: one is enough
                if stay or not self.save_day(lyr, text):
                    stay.append(lyr)
                    continue
                if lyr.customProperty('visit_status') == 'Visited':
                    for prop, val in visit_on(lyr, date).items():
                        lyr.setCustomProperty(prop, val)
                    show_visit(lyr)
                file_circle(lyr, date)
            cleanup_groups()
        self.copy_circles(layers)
        self.expanded.add('w|' + week_of(text))
        self.expanded.add('d|' + text)
        self.sched_dirty = True
        QgsProject.instance().setDirty(True)
        self.host.next_step.soon()
        if stay:
            names = [str(x.customProperty('circle_site')) for x in stay]
            iface.messageBar().pushWarning(
                'Not moved',
                'The circles file can\'t be changed right now, so %s on %s '
                'day. Another program or person may be using the file. Try '
                'again in a moment.' % (
                    names[0] + ' stays' if len(names) == 1 else
                    '%d circles stay (%s)' % (
                        len(names), ', '.join(names[:3])
                        + (', ...' if len(names) > 3 else '')),
                    'its' if len(names) == 1 else 'their'))
        return stay

    @staticmethod
    def save_day(lyr, text):
        """Write the day in the file of the circle. False when it can't be."""
        idx = lyr.fields().indexOf('date')
        if idx < 0:
            return lyr.isValid()
        changes = {f.id(): {idx: text} for f in circle_rows(lyr)}
        saved = bool(changes) and lyr.dataProvider().changeAttributeValues(
            changes)
        forget_circle(lyr.id())
        return saved

    # ---- the safety copy ----

    def copy_circles(self, layers, only_new=False):
        self.note_gone()
        problem = safety.record(circle_states(layers)[0], only_new=only_new)
        if problem and not self.no_copy:   # the line below says something else a moment later, and once is enough
            iface.messageBar().pushWarning(
                'Interference Toolkit', 'The safety copy of the schedule '
                'could not be saved: %s. Your circles are fine.' % problem)
        self.no_copy = bool(problem)

    def circles_leave(self, ids):
        """Circles that are deleted, here or in the Layers panel. When the
        project closes they leave too, and that is not deleting. QGIS says
        "cleared" right after that, so wait a moment before writing it down."""
        project = QgsProject.instance()
        layers = [project.mapLayer(i) for i in ids]
        layers = [x for x in layers if x is not None
                  and x.customProperty('circle_site')]
        # circles of a damaged file are left as they are in the copy: QGIS
        # offers to remove such layers, and then they have to come back
        states = circle_states(layers)[0]
        if layers:
            self.sched_dirty = True
        if states:
            self.gone.update(states)
            QTimer.singleShot(0, self.note_gone)

    def note_gone(self):
        gone, self.gone = self.gone, {}
        safety.record(gone, removed=True)
        # deleted in the Layers panel: the list must not keep the row
        if (gone and self.sched_dirty and self.tabs.currentIndex() == 2
                and self.isVisible()):
            self.refresh_schedule()

    def project_closed(self):
        self.gone = {}
        READ.clear()        # the same project has the same layer ids again

    def check_copy(self, circles):
        """Add circles that the copy does not have yet, and say what is lost."""
        self.copy_circles(circles, only_new=True)
        n = sum(1 for x in safety.differences(*circle_states(circles)) if x[3])
        self.lost_btn.setText(
            ('1 circle differs' if n == 1 else str(n) + ' circles differ')
            + ' from the safety copy. Compare...')
        self.lost_btn.setVisible(n > 0)

    def ask_back(self, found):
        dialog = safety.BringBack(found, iface.mainWindow())
        done = dialog.exec() == QDialog.DialogCode.Accepted
        return dialog.ticked() if done else [], dialog.keep

    def bring_back(self, *args):
        self.note_gone()
        circles = circle_layers()
        states, unreadable = circle_states(circles)
        found = safety.differences(states, unreadable)
        ticked, keep = self.ask_back(found)
        if keep:
            gone = {site: kept for site, kept, _why, lost in found
                    if lost and site not in states}
            problem = (safety.record(gone, removed=True)
                       or safety.record({x[0]: states[x[0]] for x in found
                                         if x[0] in states}))
            if problem:
                self.status.setText('No safety copy of the schedule: ' + problem)
            else:
                self.lost_btn.hide()
            return
        if not ticked:
            return
        files = {x.source().split('|')[0] for x in circles}
        damaged = [x for x in files | {circles_file()} if safety.is_damaged(x)]
        if circles_file() in damaged:
            new_circles_file()
        done = 0
        with QuietMap():
            for site, kept in ticked:
                if self.put_back(site, kept, site in states and not damaged):
                    done += 1
        self.refresh_schedule()
        self.status.setText('Brought back %d of %s. Save the project to keep '
                            'this.' % (done, counted(len(ticked), 'circle')))

    def put_back(self, site, kept, readable):
        """Make the circle of this site as it is in the copy."""
        date = QDate.fromString(str(kept.get('date', '')), DATE_FORMAT)
        try:
            center = QgsPointXY(float(kept['lon']), float(kept['lat']))
            radius = float(kept['radius'])
        except (KeyError, TypeError, ValueError):
            return False
        if not date.isValid():
            return False
        layers = [x for x in circle_layers()
                  if str(x.customProperty('circle_site')) == site]
        if readable:
            if self.move_circles(layers, date):
                return False
        elif not self.make_circle(site, center, date, radius):
            return False
        layers = [x for x in circle_layers()
                  if str(x.customProperty('circle_site')) == site]
        for lyr in layers:
            lyr.setCustomProperty('visit_status', kept.get('visit', 'Planned'))
            lyr.setCustomProperty('visit_logged', kept.get('logged', ''))
            lyr.setCustomProperty('visit_note', kept.get('note', ''))
            lyr.setCustomProperty('visits_before', kept.get('earlier', ''))
            show_visit(lyr)
        self.copy_circles(layers)
        QgsProject.instance().setDirty(True)
        return True

    def delete_circles(self):
        layers = self.selected_circles()
        if not layers:
            self.status.setText('Select a week, day or circle in the '
                                'Schedule tab first.')
            return
        msg = ('Delete ' + counted(len(layers), 'circle') + ' from the '
               'project?\nEdit > Bring back circles can undo this.')
        answer = QMessageBox.question(
            iface.mainWindow(), 'Delete circles', msg,
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No)
        if answer != QMessageBox.StandardButton.Yes:
            return
        for lyr in layers:
            QgsProject.instance().removeMapLayer(lyr.id())
        cleanup_groups()
        self.refresh_schedule()
        self.status.setText('Deleted ' + counted(len(layers), 'circle')
                            + '. Edit > Bring back circles can undo this.')

    # ---- visit log ----

    def set_visit(self, status):
        layers = self.selected_circles()
        if not layers:
            self.status.setText('Select a week, day or circle in the '
                                'Schedule tab first.')
            return
        stamp = QDate.currentDate().toString(DATE_FORMAT)
        for lyr in layers:
            same = lyr.customProperty('visit_status') == status
            lyr.setCustomProperty('visit_status', status)
            if status == 'Planned':
                lyr.setCustomProperty('visit_logged', '')
            elif not same:        # marked twice: the first time counts
                lyr.setCustomProperty('visit_logged', stamp)
            show_visit(lyr)
        self.copy_circles(layers)
        QgsProject.instance().setDirty(True)
        self.host.next_step.soon()
        self.keep_selection(self.refresh_schedule)
        self.status.setText(counted(len(layers), 'circle') + ' marked '
                            + status + '. Save the project to keep this.')
        spots = []
        for lyr in layers:
            shape = circle_shape(lyr)
            if not shape.isEmpty():     # else its file is damaged or gone
                spots += motion.to_map([shape.centroid().asPoint()], lyr.crs())
        motion.play(motion.Pulses(spots, VISIT_COLORS[status], 0.3))

    def day_stops(self):
        """(day, its circles in visiting order) for the selected day."""
        days = self.selected_days()
        if not days:
            self.status.setText('Select a day or one of its circles in the '
                                'Schedule tab first.')
            return None, []
        if self.sched_dirty:
            self.refresh_schedule()
        day = sorted(days, key=day_key)[0]
        plan = (self.sched_data or {'plans': {}})['plans'].get(day)
        return day, plan['ordered'] if plan else []

    def play_route(self):
        """Zoom to one day and run through its circles in visiting order."""
        day, stops = self.day_stops()
        if not stops:
            return
        self.drives.play(day + ': ' + ' > '.join(r['site'] for r in stops),
                         [r['center'] for r in stops], self.status.setText)

    def add_roads(self):
        self.drives.add_file(self, self.status.setText)

    def day_link(self):
        """(link, what to say) for the selected day, or None."""
        day, stops = self.day_stops()
        if not stops:
            return None
        points = [r['center'] for r in stops]
        start = start_point()
        if start is not None:
            points.insert(0, start)
        text = day + ', ' + counted(len(stops), 'circle') + ' in visiting order'
        if len(points) > MAPS_STOPS:
            text += ('. Google Maps takes ' + str(MAPS_STOPS)
                     + ' places, so the last '
                     + str(len(points) - MAPS_STOPS) + ' are left out')
        return maps_link(points), text

    def open_maps(self):
        link = self.day_link()
        if link is not None:
            QDesktopServices.openUrl(QUrl(link[0], QUrl.ParsingMode.StrictMode))
            self.status.setText('Opened in Google Maps: ' + link[1] + '.')

    def copy_maps(self):
        link = self.day_link()
        if link is not None:
            QApplication.clipboard().setText(link[0])
            self.status.setText('Copied the Google Maps link: ' + link[1] + '.')

    def edit_note(self):
        layers = self.selected_circles()
        if not layers:
            self.status.setText('Select a week, day or circle in the '
                                'Schedule tab first.')
            return
        notes = {str(lyr.customProperty('visit_note') or '') for lyr in layers}
        current = notes.pop() if len(notes) == 1 else ''
        label = 'Note for ' + counted(len(layers), 'circle') + ':'
        if notes:
            label += '\nThey have different notes now. This replaces all of them.'
        text, ok = QInputDialog.getText(
            iface.mainWindow(), 'Visit note', label, text=str(current))
        if not ok:
            return
        for lyr in layers:
            lyr.setCustomProperty('visit_note', text)
        self.copy_circles(layers)
        QgsProject.instance().setDirty(True)
        self.keep_selection(self.refresh_schedule)

    # ---- verification: a stop that only checks a source ----

    def verify(self, rows):
        """Plan a verification for each of these sources: (layer, feature)."""
        if not rows:
            self.status.setText('Select sources in the Sources tab first, or '
                                'press Verify and click one on the map.')
            return
        if not QgsProject.instance().homePath():
            QMessageBox.warning(iface.mainWindow(), 'Verify',
                                'Save your QGIS project first.')
            return
        there = {circle_info(c)[0] for c in circle_layers()}
        new, known, lost = {}, 0, 0
        for lyr, feat in rows:
            name = check.name_for(get_col(feat, 'Source Number', None),
                                  get_col(feat, 'Source Name', None), feat.id())
            place = wgs_place(lyr, feat)
            if name in there or name in new:
                known += 1
            elif place is None:
                lost += 1
            else:
                new[name] = place
        date = self.date_edit.date()
        loads = day_loads()
        shares = day_rule.share_out(list(new), date, loads, day_rule.cost)
        if any(day != date for day, _some in shares):
            if QMessageBox.question(
                    iface.mainWindow(), 'Verify',
                    day_rule.question(shares, date, loads, 'source'),
                    QMessageBox.StandardButton.Yes
                    | QMessageBox.StandardButton.No
                    ) != QMessageBox.StandardButton.Yes:
                self.status.setText('Nothing added.')
                return
        done, used = 0, []
        with self.several(), QuietMap():
            for day, some in shares:
                for name in some:
                    if self.make_circle(name, new[name], day, check.RADIUS):
                        done += 1
                        used.append(day)
        if done:
            self.sched_dirty = True
            self.tabs.setCurrentIndex(2)
        if self.sched_dirty and self.tabs.currentIndex() == 2:
            self.refresh_schedule()
        parts = []
        if done:
            parts.append(counted(done, 'verification') + ' planned for '
                         + self.days_text(list(dict.fromkeys(used)))
                         + '. Save the project to keep '
                         + ('it' if done == 1 else 'them'))
        if known:
            parts.append(str(known) + ' already planned. Use Edit > Change '
                         'date to go again')
        if lost:
            parts.append(str(lost) + ' without a place left out')
        self.status.setText('. '.join(parts))

    # ---- a newer Appsheet ----

    def new_sources(self, path=''):
        """Swap in a newer file with the sources. True when it was done."""
        return sources.swap(self, path)

    def last_folder(self, new=''):
        """Where the last Appsheet was chosen."""
        settings = QgsSettings()
        if new:
            settings.setValue(settings_key('sources_folder'), new)
        old = str(settings.value(settings_key('sources_folder'), '') or '')
        return old if os.path.isdir(old) else os.path.expanduser('~')

    def sources_changed(self, layer, choice=''):
        """This layer shows another file now, or is new."""
        self.watch.settle()
        self.refresh_targets()
        if not (choice.startswith('g:') and layer in layers_from_key(choice)):
            choice = 'l:' + layer.id()
        self.src_combo.setCurrentIndex(max(0, self.src_combo.findData(choice)))
        self.set_sources([])
        self.sched_dirty = True
        if self.tabs.currentIndex() == 2:
            self.refresh_schedule()
        warm_up()
        self.refresh_card(100)
        board = self.host.tool('week_plan')
        if board is not None:
            board.board.changed()

    def sources_layer(self):
        """The layer that a newer Appsheet takes the place of, or None."""
        key = self.src_combo.currentData() or ''
        if key.startswith('l:'):
            return QgsProject.instance().mapLayer(key[2:])
        i = self.team_sources()
        return QgsProject.instance().mapLayer(
            self.src_combo.itemData(i)[2:]) if i >= 0 else None

    # ---- the day plan ----

    def copy_day(self, *args):
        day, stops = self.day_stops()
        if stops:
            self.edit_plan(day, stops)

    def look_up_first(self, then):
        """What to show while the masterlist is read, or '' when its names are
        known already. then() goes on afterwards."""
        if not self.names.start(then):
            return ''
        return 'Looking up the PLAIDs in the masterlist...'

    def edit_plan(self, day, stops):
        """Show the day, then copy it as text. '' when it was closed."""
        def sites(chosen=None):
            """The columns of the sources, for who knows better which of them
            has the site. With a choice, everything is read again."""
            layers = [x for x in map(layer_of, dict.fromkeys(
                k[0] for r in stops if check.is_check(r['site'])
                for k in r['src_keys'])) if x is not None]
            if chosen:
                QgsSettings().setValue(SITE_KEY, chosen)
                return self.day_writer(day, stops)
            return (list(dict.fromkeys(f.name() for x in layers
                                       for f in x.fields())),
                    next(filter(None, map(source_site_column, layers)), ''))

        dialog = day_plan.EditPlan(day, *self.day_writer(day, stops),
                                   parent=iface.mainWindow(), sites=sites)

        def look_up():
            """The names of the masterlist come in while the window is open."""
            dialog.looking(self.names.start(lambda: dialog.looked_up(
                *self.day_writer(day, stops))))
        dialog.look_up = look_up
        look_up()
        done = dialog.exec() == QDialog.DialogCode.Accepted
        self.names.forget()
        text = dialog.plan()
        dialog.deleteLater()
        return self.plan_copied(day, stops, text) if done else ''

    def plan_copied(self, day, stops, plan):
        QApplication.clipboard().setText(plan)
        who = day_plan.read_choice()['dte']
        text = ('Copied the plan of %s%s, %s. Paste it in a chat or a mail.'
                % (day, ' for ' + who if who and who in plan else '',
                   counted(len(stops), 'stop')))
        self.status.setText(text)
        return text

    def day_writer(self, day, stops):
        """(choice -> heading, stops and cards, choice -> what the layers lack).
        The stops are looked up once."""
        ordered, km, hrs = self.day_facts(stops)
        date = QDate.fromString(day, DATE_FORMAT)
        return (lambda choice: day_plan.text(date, ordered, km, hrs,
                                             maps_link, choice),
                lambda choice: day_plan.missing(ordered, choice,
                                                self.names.problem))

    def day_facts(self, stops):
        """(stops in visiting order with all that the day plan says of them,
        km, hours)."""
        ordered, km, hrs = plan_day(stops)
        for r in ordered:
            sources = self.known_sources(r)
            r['known'] = [s['words'] for s in sources]
            r['source'] = ('', '')
            r['earlier'] = earlier_visits(r['layer'])
            r['radius'] = (circle_state(r['layer']) or {}).get('radius', 0)
            names = [r['site']]
            if check.is_check(r['site']):
                source = self.checked_source(r['site'], sources)
                # without its layer, the name of the stop still says which
                r['source'] = ('', r['site'][len(check.PREFIX):])
                r['known'] = [source['words']] if source else []
                names = []
                if source:
                    r['source'] = (source['number'], source['name'])
                    names = site_words(source['site'])
            self.add_site_facts(r, names)
        return ordered, km, hrs

    # ---- its pictures ----

    def copy_pictures(self, *args):
        day, stops = self.day_stops()
        if stops:
            self.make_pictures(day, stops, self.status.setText)

    def make_pictures(self, day, stops, tell):
        """A picture of each tracking, on the clipboard when they are ready.
        tell(text) shows how far it is, on the page of the click."""
        text = self.look_up_first(lambda: self.make_pictures(day, stops, tell))
        if text:
            tell(text)
            return
        ordered = [(n, r) for n, r in enumerate(self.day_facts(stops)[0], 1)
                   if not check.is_check(r['site'])]
        if not ordered:
            tell('%s has no tracking, so there is no circle to make a picture '
                 'of.' % day)
            return
        choice = day_plan.read_choice()
        rows = [(n, r['site'], day_plan.line_of(r, choice),
                 circle_shape(r['layer']), r['spot']) for n, r in ordered]
        unread = [x[1] for x in rows if x[3].isEmpty()]
        rows = [x for x in rows if not x[3].isEmpty()]
        if not rows:
            tell('No pictures of %s: the circles can\'t be read right now. Is '
                 'their file in use? Try again in a moment.' % day)
            return

        def done(files, slow, problem):
            if problem or not files:
                tell('No pictures of %s: %s.' % (day, problem or 'nothing to '
                                                 'show'))
                return
            day_pictures.copy_files(files)
            what = counted(len(files), 'picture')
            missing = self.pictures.missing
            tell('Copied %s of %s. Paste in your chat.%s%s%s%s' % (
                what, day, ' Left out, as the circle can\'t be read right '
                'now: %s.' % ', '.join(unread) if unread else '', ' %d left out, without a satellite image there.'
                % missing if missing else '', ' The background of %d is not complete. Is the '
                'internet slow?' % slow if slow else '', '' if satellite
                is not None else ' For a satellite image, add a satellite '
                'layer to the project.'))
            bar = iface.messageBar()
            note = bar.createMessage(
                'Interference Toolkit', 'Copied %s of %s. Paste in your chat'
                % (what, day))
            button = QPushButton('Open the folder')
            folder = os.path.dirname(files[0])
            button.clicked.connect(lambda: QDesktopServices.openUrl(
                QUrl.fromLocalFile(folder)))
            note.layout().addWidget(button)
            bar.pushWidget(note, Qgis.Info, 30)

        satellite = satellite_layer()
        iso = QDate.fromString(day, DATE_FORMAT).toString('yyyy-MM-dd')
        if satellite is None:
            self.pictures.start(iso, rows, current_circle_color(), tell, done)
            return
        credit = 'Image: %s' % (satellite.attribution() or satellite.name())
        key = satellite.id()

        def go(roads):
            layer = QgsProject.instance().mapLayer(key)
            if layer is None:
                tell('The satellite layer is gone. Try again.')
                return
            self.pictures.start(
                iso, rows, SAT_COLOR, tell, done, layer, roads, credit
                + ('. Roads © OpenStreetMap contributors' if roads else ''))

        areas = []
        for row in rows:
            box = row[3].boundingBox()
            box.scale(1.4)
            areas.append((box.xMinimum(), box.yMinimum(), box.xMaximum(),
                          box.yMaximum()))
        if not self.drives.ready():
            go(None)
            return
        tell('Looking for the roads...')
        self.drives.around(areas, go)

    def add_site_facts(self, record, names):
        """The name, PLAID and territory of the first of these sites that the
        Sites layer or the masterlist knows. names = [the whole text, its
        parts]."""
        bcf = record['site_name'] = names[0] if names else ''
        record['spot'] = record['center']    # a circle can be moved by hand
        known = self.host.history.names_of()[1]
        in_layer = False
        for lyr, name in ((x, n) for n in names for x in get_click_layers()):
            index = site_index(lyr)
            fid = index.find(name)
            if fid is not None:
                bcf, site = index.names[fid]
                record['site_name'] = site or bcf
                record['spot'] = wgs_place(
                    lyr, lyr.getFeature(fid)) or record['center']
                in_layer = True
                break
        # the BCF name is the surest, then the name of the site. A cell with
        # several sites is for the first one that is known
        tries = ([bcf, record['site_name']] if in_layer else names
                 if names and known.same(names[0])
                 else names[1:] + names[:1])
        found = [known.find(n) for n in dict.fromkeys(filter(None, tries))]
        best = next((f for f in found if f.plaid), None)
        unsure = next((f.remark for f in found if f.remark), '')
        record['plaid'] = best.plaid if best else ''
        record['unsure'] = '' if best else unsure
        if not best and not unsure and record['site_name']:
            like = known.like(record['site_name'])
            record['unsure'] = '%s is not in the masterlist%s' % (
                record['site_name'], '. Is it %s?' % like if like else '')
        if best and not in_layer:
            bcf = record['site_name'] = best.site or bcf
        territory = self.host.territory
        record['territory'] = (territory.area(bcf).code if bcf
                               else '') or territory.choice

    def checked_source(self, site, sources):
        """The source of a verification among those at its pin."""
        for s in sources:
            if check.name_for(s['number'], s['name'], s['fid']) == site:
                return s
        return sources[0] if sources else None

    def known_sources(self, record):
        """The sources inside a circle. words = each in a few words."""
        out, by_layer = [], {}
        for lid, fid in record['src_keys']:
            by_layer.setdefault(lid, []).append(fid)
        for lid, ids in by_layer.items():
            lyr = layer_of(lid)
            for f in get_rows(lyr, sorted(ids)[:30]) if lyr is not None else ():
                number, name, address, status = [
                    get_col(f, h, None) for h in
                    ('Source Number', 'Source Name', 'Source Address',
                     'Status')]
                column = source_site_column(lyr)
                site = fmt(f[column]) if column else ''
                out.append({
                    'words': [w for w in (number, name, address, status) if w],
                    'number': number, 'name': name, 'site': site,
                    'fid': f.id()})
        return out

    # ---- list the sources of the selection ----

    def gather_sources(self, circles, step=None):
        src_layers = get_source_layers(get_click_layers())
        seen = {}
        order = []
        for clyr in circles:
            site = circle_info(clyr)[0]
            shape = circle_shape(clyr)
            for lyr in src_layers:
                for f in features_in_shape(lyr, shape, clyr.crs()):
                    key = (lyr.id(), f.id())
                    if key not in seen:
                        seen[key] = [lyr, f, [site]]
                        order.append(key)
                    elif site not in seen[key][2]:
                        seen[key][2].append(site)
            if step:
                step()
        rows = []
        for key in order:
            lyr, f, sites = seen[key]
            rows.append((lyr, f, ', '.join(sites)))
        return rows

    def list_sources(self):
        circles = self.selected_circles()
        if not circles:
            self.status.setText('Select a week, day or circle in the '
                                'Schedule tab first.')
            return
        days = set()
        weeks = set()
        for lyr in circles:
            dt = circle_info(lyr)[1]
            days.add(dt)
            weeks.add(week_of(dt))
        if len(circles) == 1:
            label = circle_info(circles[0])[0]
        elif len(days) == 1:
            label = sorted(days)[0]
        elif len(weeks) == 1:
            label = sorted(weeks)[0]
        else:
            label = 'Selected circles'
        self.busy_start(len(circles) + 1, 'Finding the sources...')
        try:
            rows = self.gather_sources(circles, self.busy_step)
            select_on_map(rows)
            self.busy_step()
        except Cancelled:
            self.status.setText('Cancelled.')
            return
        finally:
            self.busy_end()
        self.site_rows = []
        self.fill_sites([])
        self.last_site = label
        self.set_sources(rows)
        self.tabs.setCurrentIndex(1)
        self.status.setText(
            label + ': ' + str(len(rows)) + ' sources in '
            + counted(len(circles), 'circle') + ', each counted once')

    # ---- save a tab as a layer ----

    def save_layer(self):
        project = QgsProject.instance()
        idx = self.tabs.currentIndex()
        if idx == 2:
            self.status.setText('Open the Sites or Sources tab to save '
                                'a layer.')
            return
        is_sites = idx == 0
        kind = 'Sites' if is_sites else 'Sources'
        cols = SITE_COLS if is_sites else SRC_COLS
        count = len(self.site_rows) if is_sites else len(self.src_shown)
        if count == 0:
            self.status.setText('Nothing in the ' + kind + ' tab yet.')
            return
        if not project.homePath():
            QMessageBox.warning(iface.mainWindow(), kind,
                                'Save your QGIS project first.')
            return

        site = self.last_site
        title = kind + ' - ' + site

        names = ['layer']
        for header, index in cols:
            names.append(re.sub(r'\W+', '_', header).lower().strip('_'))
        if not is_sites:
            names.append('circle_sites')
        uri = 'Point?crs=EPSG:4326'
        for n in names:
            uri = uri + '&field=' + n + ':string(0)'
        if is_sites:
            uri = uri + '&field=vendor:string(0)&field=distance_m:integer'
        temp = QgsVectorLayer(uri, 'temp', 'memory')

        feats = []
        if is_sites:
            for lyr, f, dist in self.site_rows:
                nf = QgsFeature(temp.fields())
                pt = wgs_point(lyr, f)
                nf.setGeometry(QgsGeometry.fromPointXY(pt))
                attrs = [lyr.name()] + row_values(lyr, f, cols)
                attrs.append(self.host.territory.area(attrs[1]).vendor)
                attrs.append(int(round(dist)))
                nf.setAttributes(attrs)
                feats.append(nf)
        else:
            for lyr, f, label, vals in self.src_shown:
                nf = QgsFeature(temp.fields())
                pt = wgs_point(lyr, f)
                nf.setGeometry(QgsGeometry.fromPointXY(pt))
                nf.setAttributes([lyr.name()] + vals + [label])
                feats.append(nf)
        temp.dataProvider().addFeatures(feats)

        key = kind + '|' + site
        path = os.path.join(project.homePath(), SAVED_GPKG)
        table = re.sub(r'\W+', '_', title)
        writer = QgsVectorFileWriter
        opts = writer.SaveVectorOptions()
        opts.driverName = 'GPKG'
        opts.layerName = table
        if os.path.exists(path):
            opts.actionOnExistingFile = writer.CreateOrOverwriteLayer
        ctx = project.transformContext()
        result = write_layer(temp, path, ctx, opts)
        if result[0] != writer.NoError:
            QMessageBox.warning(iface.mainWindow(), kind, str(result[1]))
            return

        # replace an older copy for the same site, now that saving worked
        for old in list(project.mapLayers().values()):
            if old.customProperty('sources_of') == key:
                project.removeMapLayer(old.id())
        new_layer = QgsVectorLayer(path + '|layername=' + table,
                                   title, 'ogr')
        new_layer.setCustomProperty('sources_of', key)
        project.addMapLayer(new_layer)
        self.status.setText('Saved layer: ' + title)


class SiteCirclesTool:
    """Builds the panel on load, cleans up on unload."""
    name = 'Site Circles'

    def __init__(self, host):
        self.host = host
        self.panel = None
        self.connections = []

    def _connect(self, signal, slot):
        signal.connect(slot)
        self.connections.append((signal, slot))

    def load(self):
        panel = SiteCirclesPanel(self.host)
        self.panel = panel
        SC['panel'] = panel
        self.host.panel.add_page('site_circles', panel, tool_icon("site_circles"),
                                 PAGE, self.name)
        self.action = QAction(tool_icon("site_circles"), self.name, iface.mainWindow())
        self.action.setToolTip('Show or hide the %s page' % PAGE)
        self.action.triggered.connect(self.toggle)
        self.host.add_action(self.action, PANEL_SHORTCUT)

        # recolour the circles whenever the basemap changes
        project = QgsProject.instance()
        self._connect(project.layerTreeRoot().visibilityChanged,
                      queue_color_update)
        self._connect(iface.mapCanvas().layersChanged, queue_color_update)
        self._connect(project.readProject, queue_color_update)
        self._connect(project.readProject, panel.restore_choices)
        self._connect(project.readProject, draw_as_one)
        self._connect(project.readProject, one_row_each)
        self._connect(project.readProject, name_weeks)
        self._connect(project.layersWillBeRemoved, panel.circles_leave)
        self._connect(project.layersWillBeRemoved, panel.rows_leave)
        self._connect(project.cleared, panel.project_closed)
        self._connect(project.layersAdded, panel.watch.soon)
        self._connect(project.layersRemoved, panel.watch.soon)
        panel.restore_choices()
        queue_color_update()
        draw_as_one()

    def toggle(self, *args):
        self.host.panel.toggle('site_circles')

    # ---- used by the other tools ----

    def site_layer(self):
        """The first layer chosen under Setup > Sites, or None."""
        return (own_site_layers() or [None])[0]

    def is_site(self, layer):
        return layer in get_click_layers()

    def has_circle(self, feat):
        return circle_for(name_of(feat), get_col(
            feat, SITE_COLS[0][0], None)) is not None

    def add_circle(self, layer, feat):
        self.host.panel.open('site_circles')
        self.panel.do_add(layer, feat)

    def is_source(self, layer):
        return layer in source_layers()

    def verify(self, layer, feat):
        self.host.panel.open('site_circles')
        self.panel.verify([(layer, feat)])

    def select_inside(self, layer, feat):
        self.host.panel.open('site_circles')
        self.panel.do_select(layer, feat)

    def names_of(self, feat):
        """(BCF name, site name) of a feature of the Sites layer."""
        header, pos = SITE_COLS[0]
        return get_col(feat, header, pos), name_of(feat)

    def show_card(self, layer, feat):
        """The site card, if this feature is a site."""
        if self.is_site(layer):
            self.host.show_site(*self.names_of(feat))

    @goes_first
    def show_card_by_id(self, layer, fid):
        """The same, without reading the feature again."""
        if self.is_site(layer):
            names = site_index(layer).names.get(fid)
            if names is not None:
                self.host.show_site(*names)

    def show_card_of(self, site_name):
        """The site card for a circle, which only knows the site name."""
        for lyr in get_click_layers():
            index = site_index(lyr)
            fid = index.by_name.get(site_name)
            if fid is not None:
                self.host.show_site(*index.names[fid])
                return

    @goes_first
    def bcf_of(self, site_names):
        """Site name -> BCF name, for the names in the Sites layers."""
        found = {}
        for lyr in get_click_layers() if site_names else ():
            index = site_index(lyr)
            for name in site_names:
                fid = index.by_name.get(name)
                if fid is not None:
                    found.setdefault(name, index.names[fid][0])
        return found

    def site_info(self, bcf):
        """What the site card shows, or None when the site is not in the Sites layer."""
        for lyr in get_click_layers():
            index = site_index(lyr)
            if norm(bcf) in index.by_bcf:
                break
        else:
            return None
        fid, geom = index.by_bcf[norm(bcf)]
        name = index.names[fid][1]
        geom = QgsGeometry(geom)
        geom.transform(QgsCoordinateTransform(
            lyr.crs(), WGS, QgsProject.instance()))
        place = geom.centroid().asPoint()
        radius = self.panel.radius_for(bcf)
        shape = QgsGeometry.fromPolygonXY([circle_ring(place, radius)])
        sources = 0
        for src in get_source_layers(get_click_layers()):
            sources += len(ids_in_shape(src, shape, WGS))
        plan = ''
        circle = circle_for(name, bcf)
        if circle is not None:
            plan = (circle_info(circle)[1] + ', '
                    + (circle.customProperty('visit_status') or 'Planned'))
            before = earlier_visits(circle)
            if before:
                plan += '. Visited before on ' + ', '.join(
                    str(v.get('date', '')) for v in before[-3:])
        return {'name': name, 'place': place, 'sources': sources,
                'radius': radius, 'plan': plan}

    def plan_spot(self, name, place, sites=()):
        """Add a circle around a place that is not a site. sites = BCF names near it."""
        self.host.panel.open('site_circles')
        spot = QgsVectorLayer('Point?crs=EPSG:4326', 'spot', 'memory')
        spot.dataProvider().addAttributes([QgsField(NAME_FIELD, QVariant.String)])
        spot.updateFields()
        feat = QgsFeature(spot.fields())
        feat.setGeometry(QgsGeometry.fromPointXY(place))
        feat.setAttributes([name])
        self.panel.do_add(spot, feat, sites)
        self.panel.tabs.setCurrentIndex(2)

    def find_sites(self, bcf_names):
        """BCF name -> (layer, feature) for the names in the Sites layers."""
        wanted = {norm(n): n for n in bcf_names}
        found = {}
        for lyr in get_click_layers():
            by_bcf = site_index(lyr).by_bcf
            ids = {by_bcf[b][0]: n for b, n in wanted.items()
                   if b in by_bcf and n not in found}
            for f in get_rows(lyr, list(ids)):
                found[ids[f.id()]] = (lyr, f)
        return found

    def planned(self, bcf_names):
        """BCF name -> date, for the sites that have a circle."""
        dates = dict(circle_info(c) for c in circle_layers())
        if not dates:
            return {}
        out = {}
        seen = set()
        for lyr in get_click_layers():
            index = site_index(lyr)
            for n in bcf_names:
                site = index.by_bcf.get(norm(n))
                if site is None or n in seen:
                    continue
                seen.add(n)
                name = index.names[site[0]][1]
                if name in dates or n in dates:
                    out[n] = dates.get(name) or dates.get(n) or ''
        return out

    @goes_first
    def plan(self, bcf_names):
        """Add a circle for each site that has none, on the date in the panel."""
        panel = self.panel
        self.host.panel.open('site_circles')
        if not QgsProject.instance().homePath():
            QMessageBox.warning(iface.mainWindow(), 'Site circle',
                                'Save your QGIS project first.')
            return
        found = self.find_sites(bcf_names)
        if not found:
            panel.open_setup(
                'None of these sites are in the Sites layer. Choose the right '
                'one in Setup.' if own_site_layers() else
                'The masterlist has no place for these sites. Choose your '
                'Sites layer in Setup.')
            return
        panel.fold_setup()
        already = [n for n in found if self.has_circle(found[n][1])]
        new = [n for n in dict.fromkeys(bcf_names)
               if n in found and n not in already]
        date = panel.date_edit.date()
        before = len(circle_layers())
        shares = [(None, new)]
        if len(new) > 1:                      # one question, not one for each
            loads = day_loads()
            shares = day_rule.share_out(new, date, loads)
            if any(day != date for day, _some in shares):
                if QMessageBox.question(
                        iface.mainWindow(), 'Plan selected sites',
                        day_rule.question(shares, date, loads),
                        QMessageBox.StandardButton.Yes
                        | QMessageBox.StandardButton.No
                        ) != QMessageBox.StandardButton.Yes:
                    panel.status.setText('Nothing added.')
                    return
        panel.agreed, panel.overlapping = len(new) > 1, 0
        try:
            with panel.several(), QuietMap():
                for day, some in shares:
                    for name in some:
                        panel.do_add(*found[name], date=day)
        finally:
            panel.agreed = False
        if panel.sched_dirty and panel.tabs.currentIndex() == 2:
            panel.refresh_schedule()
        parts = [counted(len(circle_layers()) - before, 'circle') + ' added for '
                 + panel.days_text([day for day, _some in shares if day]
                                   or [panel.date_edit.date()])]
        if panel.overlapping:
            parts.append(counted(panel.overlapping, 'of them overlaps', 'of them overlap')
                         + ' a circle with the same sources')
        if already:
            parts.append(str(len(already)) + ' already planned')
        missing = [n for n in bcf_names if n not in found]
        if missing:
            parts.append(('not in the Sites layer: ' if own_site_layers() else
                          'no place in the masterlist: ')
                         + ', '.join(missing[:8])
                         + (' ...' if len(missing) > 8 else ''))
        if not own_site_layers():
            parts.append('No Sites layer, so the places come from the '
                         'masterlist')
        panel.tabs.setCurrentIndex(2)
        panel.status.setText('. '.join(parts))

    def territory_changed(self):
        """The interference layer shows other sites now, so the schedule counts other cells."""
        self.panel.follow_territory()
        self.panel.sched_dirty = True
        self.panel.refresh_card()
        if self.panel.isVisible() and self.panel.tabs.currentIndex() == 2:
            self.panel.refresh_schedule()

    def use_wedges(self, layer):
        """New wedges replace older wedges as the interference layer.
        A layer that was picked by hand is left alone."""
        old = get_interference_layer()
        if old is not None and not old.customProperty('cells_interfered_wedge'):
            return
        combo = self.panel.int_combo
        self.panel.fill_int_combo()
        idx = combo.findData('l:' + layer.id())
        if idx >= 0:
            combo.setCurrentIndex(idx)
            self.panel.sched_dirty = True

    def unload(self):
        for signal, slot in self.connections:
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.connections = []
        stop_listening()
        READ.clear()
        if 'timer' in SC:
            SC['timer'].stop()
        canvas = iface.mapCanvas()
        for tool in (self.panel.tool_add, self.panel.tool_sel,
                     self.panel.tool_check):
            if canvas.mapTool() == tool:
                canvas.unsetMapTool(tool)
            # it belongs to the map, which would keep it and this panel
            tool.deleteLater()
        self.panel.progress.cancel()
        self.panel.watch.close_down()
        self.panel.pictures.stop()
        self.panel.names.stop()
        self.panel.drives.stop()
        self.panel.drives.forget_pairs()
        self.panel.drives.stop_setup()
        DRIVES.clear()
        saved = SC.get('saved_sites', (None, None))[1]
        if saved is not None:       # before it goes: Qt crashes on signals of
            LAYERS.forget([saved.id()])             # a layer that is gone
        self.action.deleteLater()
        self.panel = None
        SC.clear()
