"""The two activities. Tracking drives the roads inside a circle around a site. Verification only checks a known source:
it has no circle, so it is kept as a tiny one with a pin. Its name begins with PREFIX, that is how all pages know it."""
from qgis.core import QgsCentroidFillSymbolLayer, QgsMarkerSymbol
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor, QIcon, QPainter, QPixmap, QPolygonF
from qgis.PyQt.QtCore import QPointF

PREFIX = 'Verify: '
TRACKING, VERIFICATION = 'Tracking', 'Verification'
RADIUS = 50                       # metres
COLOR, DONE = '#7e57c2', '#43a047'


def is_check(name):
    return str(name or '').startswith(PREFIX)


def activity(name):
    return VERIFICATION if is_check(name) else TRACKING


def name_for(number, name, fid):
    return PREFIX + (' '.join(x for x in (number, name) if x) or 'source %s' % fid)


def add_pin(layer):
    """The circle is too small to see, so a pin of the same size at every zoom marks the source."""
    pin = QgsCentroidFillSymbolLayer()
    pin.setSubSymbol(QgsMarkerSymbol.createSimple(
        {'name': 'diamond', 'color': COLOR, 'size': '4.4', 'outline_color': 'white', 'outline_width': '0.4'}))
    layer.renderer().symbol().appendSymbolLayer(pin)


def color_pin(symbol, done):
    """Green once the source was visited. True when that changed something."""
    changed, color = False, QColor(DONE if done else COLOR)
    for i in range(symbol.symbolLayerCount()):
        part = symbol.symbolLayer(i)
        if isinstance(part, QgsCentroidFillSymbolLayer) and part.subSymbol() is not None and part.subSymbol().color() != color:
            part.subSymbol().setColor(color)
            changed = True
    return changed


def icon():
    pix = QPixmap(48, 48)
    pix.fill(Qt.GlobalColor.transparent)
    p = QPainter(pix)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(COLOR))
    p.drawPolygon(QPolygonF([QPointF(24, 5), QPointF(43, 24), QPointF(24, 43), QPointF(5, 24)]))
    p.end()
    return QIcon(pix)
