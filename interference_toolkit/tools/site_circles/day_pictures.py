"""A picture of each tracking of a day, with the line of that stop under it, to send with the day plan. It is the satellite
layer of the project with the roads of the plugin on it, and nothing else. Without such a layer it is the map as it is.

They are drawn beside the map, one after the other in the background, so the map stays where it is and QGIS can be used
meanwhile. They show real sites: they stay in the folder of the project, and only the person sends them."""
import os
import re

from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsMapRendererParallelJob, QgsMapSettings, QgsPointXY, QgsProject
from qgis.PyQt.QtCore import QMimeData, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen
from qgis.PyQt.QtWidgets import QApplication
from qgis.utils import iface

from ...ui import motion

FOLDER = 'day plan pictures'          # beside the project, with a folder for each day
MAP = QSize(1200, 1100)               # sharp on a phone, and small enough for a chat
EDGE = 26                             # around the line under the map
SECONDS = 20                          # an online background that is slower than this is left as far as it got
NO_IMAGE = 'the satellite image did not load. Is there internet? Try again'
EMPTY = QColor(254, 253, 255)          # of a part without an image, a color that no image has in large parts
# the roads help to find the way, and the image stays readable: (classes of roads.py, color, width, how much is seen)
ROADS = ((5, 99, '#ffffff', 2.6, .66), (4, 4, '#ffffff', 3.6, .75), (0, 3, '#ffe082', 4.8, .82))
AROUND = QColor(0, 0, 0, 105)          # over the land outside the circle
OURS = re.compile(r'\d\d .+\.jpg')


def file_name(number, site):
    """A name that Windows takes too."""
    return '%02d %s.jpg' % (number, re.sub(r'[\\/:*?"<>|\x00-\x1f]+', '-', site).strip(' .')[:80] or 'site')


def not_loaded(picture):
    """The part of a picture that stayed empty, 0 to 1."""
    spots = [picture.pixelColor(x, y).rgb() for x in range(10, picture.width(), 40) for y in range(10, picture.height(), 40)]
    return spots.count(EMPTY.rgb()) / max(1, len(spots))


def draw_mark(p, spot):
    """The site itself: a small point, so that it covers little."""
    p.setPen(Qt.PenStyle.NoPen)
    for size, color in ((12, '#ffffff'), (8.5, '#d50000'), (3, '#ffffff')):      # seen on every background
        p.setBrush(QColor(color))
        p.drawEllipse(spot, size, size)


def draw_name(p, spot, name, area, sheets):
    """The name beside the point, without a box, on the side where it covers the least road."""
    font = QFont('Arial')
    font.setPixelSize(30)
    font.setBold(True)
    metrics = QFontMetricsF(font)
    name = metrics.elidedText(name, Qt.TextElideMode.ElideRight, area.width() * 0.6)
    wide, tall = metrics.horizontalAdvance(name) + 8, metrics.height()
    x, y, gap = spot.x(), spot.y(), 16
    inside = QRectF(area).adjusted(6, 6, -6, -34)         # the credit is at the bottom
    places = [QRectF(left, top, wide, tall) for left, top in (
        (x - wide / 2, y + gap), (x - wide / 2, y - gap - tall), (x + gap, y - tall / 2), (x - gap - wide, y - tall / 2),
        (x + gap, y + gap), (x - gap - wide, y + gap), (x + gap, y - gap - tall), (x - gap - wide, y - gap - tall))]
    places = [q for q in places if inside.contains(q)] or places[:1]

    def covered(q):
        spots = [(i, j) for i in range(int(q.left()), int(q.right()), 4) for j in range(int(q.top()), int(q.bottom()), 4)]
        return sum(1 for sheet in sheets for i, j in spots if sheet.valid(i, j) and sheet.pixelColor(i, j).alpha() > 60)
    best = min(places, key=covered)                       # the first one when they are equal
    letters = QPainterPath()
    letters.addText(QPointF(best.left() + 4, best.top() + metrics.ascent()), font, name)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(0, 0, 0, 190), 6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.drawPath(letters)
    p.fillPath(letters, QColor('white'))


def road_sheet(size, paths, color, wide):
    """These roads on an empty sheet, which is laid over the image as a whole: so crossings do not get brighter."""
    sheet = QImage(size, QImage.Format.Format_ARGB32_Premultiplied)
    sheet.fill(Qt.GlobalColor.transparent)
    p = QPainter(sheet)
    try:
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        for color_, wide_ in ((QColor(20, 20, 20, 170), wide + 1.6), (QColor(color), wide)):     # all dark edges first
            p.setPen(QPen(color_, wide_, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            for path in paths:
                p.drawPath(path)
    finally:
        p.end()
    return sheet


def fitting(words, size, least, bold, wide):
    """The largest font with the words on one line, and the height they need. Very long ones go on below."""
    font = QFont('Arial')
    font.setBold(bold)
    flags = int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWrapAnywhere if ' ' not in words else Qt.TextFlag.TextWordWrap)
    while True:
        font.setPixelSize(size)
        box = QFontMetricsF(font).boundingRect(QRectF(0, 0, wide, 10000), flags, words)
        if size <= least or box.width() <= wide and box.height() < size * 1.6:
            return font, flags, box.height() + 4
        size -= 2


def with_line(picture, line, outline, color, roads=(), credit='', mark=None):
    """The picture of the map with the roads, the circle and the site on it, and the line of the stop below. The land around
    the circle is darker, so that the circle is seen first.
    roads = [(class, path)], see roads.py. mark = (where the site is, its name)."""
    wide = picture.width() - 2 * EDGE
    font, flags, high = fitting(line, 36, 22, True, wide)
    below = high + 2 * EDGE
    image = QImage(picture.width(), picture.height() + int(below), QImage.Format.Format_RGB32)
    image.fill(QColor('white'))
    p = QPainter(image)
    try:
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.drawImage(0, 0, picture)
        p.setClipRect(picture.rect())
        sheets = []
        for first, last, color_, wide_, seen in ROADS:
            sheets.append(road_sheet(picture.size(), [path for kind, path in roads if first <= kind <= last], color_, wide_))
            p.setOpacity(seen)
            p.drawImage(0, 0, sheets[-1])
        p.setOpacity(1)
        around = QPainterPath()
        around.addRect(QRectF(picture.rect()))
        p.fillPath(around.subtracted(outline), AROUND)
        p.setBrush(Qt.BrushStyle.NoBrush)
        for pen in (QPen(QColor(255, 255, 255, 150), 9), QPen(QColor(color), 5)):       # seen on every background
            p.setPen(pen)
            p.drawPath(outline)
        if mark is not None and picture.rect().contains(mark[0].toPoint()):
            draw_mark(p, mark[0])
            draw_name(p, *mark, picture.rect(), sheets)
        p.setClipping(False)
        if credit:
            small = QFont('Arial')
            small.setPixelSize(17)
            p.setFont(small)
            size_ = QFontMetricsF(small).boundingRect(credit)
            bar = QRectF(picture.width() - size_.width() - 20, picture.height() - 28, size_.width() + 20, 28)
            p.fillRect(bar, QColor(255, 255, 255, 190))
            p.setPen(QColor('#1b2733'))
            p.drawText(bar, int(Qt.AlignmentFlag.AlignCenter), credit)
        p.setPen(QColor('#1b2733'))
        p.setFont(font)
        p.drawText(QRectF(EDGE, picture.height() + EDGE, wide, high), flags, line)
    finally:
        p.end()
    return image


AS_ONE = 'circles_as_one'         # marks the group of the circles and its one picture, see draw_as_one() in site_circles.py


def other_layers(layers):
    """The layers of a map without the circles."""
    found = []
    for layer in layers:
        if layer.customProperty(AS_ONE):
            found += other_layers(layer.childLayers())
        elif not layer.customProperty('circle_site'):
            found.append(layer)
    return found


class DayPictures:
    """Makes them one by one. A job of QGIS is kept until the next one has begun: one that goes while it is telling that it
    has finished takes QGIS with it."""

    def __init__(self):
        self.job, self.old = None, None
        self.stops, self.files, self.slow = [], [], 0
        self.clock = QTimer()
        self.clock.setSingleShot(True)
        self.clock.timeout.connect(self.too_slow)
        self.next = QTimer()
        self.next.setSingleShot(True)
        self.next.setInterval(0)
        self.next.timeout.connect(self.make)

    def busy(self):
        return bool(self.stops)

    def start(self, day, stops, color, tell, done, satellite=None, roads=None, credit=''):
        """day = 'yyyy-MM-dd'. stops = [(number, site, line, its circle and the place
        of the site in WGS 84)]. tell(text) says how far it is,
        done(files, how many are without a complete background, problem) ends it. satellite = the layer to show alone.
        roads = for each stop [(class, points)]."""
        self.stop()
        home = QgsProject.instance().homePath()
        self.folder = os.path.join(home, FOLDER, day) if home else ''
        self.stops, self.files, self.slow, self.missing = list(stops), [], 0, 0
        self.count, self.color, self.tell, self.done = len(self.stops), color, tell, done
        self.roads, self.credit, self.alone = list(roads or []), credit, satellite is not None
        # the circles are drawn here: each picture has only its own, and the file of the circles is left alone
        self.layers = [satellite.id()] if self.alone else [x.id() for x in other_layers(iface.mapCanvas().mapSettings().layers())]
        try:
            if not home:
                raise OSError('save the project first')
            os.makedirs(self.folder, exist_ok=True)
            for name in os.listdir(self.folder):      # of a stop that is on another day now
                if OURS.fullmatch(name):
                    os.remove(os.path.join(self.folder, name))
        except OSError as e:
            return self.end(e)
        self.next.start()

    def make(self):
        if not self.stops:
            return self.end()
        self.tell('Making picture %d of %d...' % (self.count - len(self.stops) + 1, self.count))
        shape = self.stops[0][3]
        project = QgsProject.instance()
        settings = QgsMapSettings(iface.mapCanvas().mapSettings())
        settings.setLayers([x for x in map(project.mapLayer, self.layers) if x is not None and x.isValid()])
        settings.setOutputSize(MAP)
        settings.setOutputDpi(130)
        settings.setDevicePixelRatio(1)               # screens with scaling would give another size
        settings.setRotation(0)
        if self.alone:
            settings.setBackgroundColor(EMPTY)
        if settings.destinationCrs().isGeographic():  # a circle is an ellipse in degrees
            settings.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:3857'))
        self.way = QgsCoordinateTransform(motion.WGS, settings.destinationCrs(), project)
        area = self.way.transformBoundingBox(shape.boundingBox())
        area.scale(1.2)
        settings.setExtent(area)
        self.seen = settings.visibleExtent()
        self.cut = False
        self.old, self.job = self.job, QgsMapRendererParallelJob(settings)
        self.job.finished.connect(self.drawn)
        self.clock.start(SECONDS * 1000)
        self.job.start()

    def too_slow(self):
        if self.job is not None and self.job.isActive():
            self.cut = True
            self.job.cancelWithoutBlocking()          # finished() follows

    def drawn(self):
        self.clock.stop()
        if not self.stops:
            return
        number, site, line, shape, spot = self.stops.pop(0)
        picture, outline = self.job.renderedImage(), QPainterPath()
        empty = not_loaded(picture) if self.alone else 0
        roads = self.roads.pop(0) if self.roads else []
        if empty > 0.9:                               # nobody can use a circle on nothing
            self.missing += 1
            if not self.files and (self.cut or self.missing > 1 or not self.stops):
                return self.end(NO_IMAGE)             # there is no internet, so don't wait for each of them
            return self.next.start()
        self.slow += self.cut or empty > 0.03
        for ring in (part[0] for part in (shape.asMultiPolygon() if shape.isMultipart() else [shape.asPolygon()]) if part):
            outline.addPath(self.path_of(ring, picture))
        roads = [(kind, self.path_of([QgsPointXY(x, y) for x, y in points.tolist()], picture)) for kind, points in roads]
        path = os.path.join(self.folder, file_name(number, site))
        if not with_line(picture, line, outline, self.color, roads, self.credit,
                         (self.path_of([spot], picture).currentPosition(), site)).save(path, 'JPG', 88):
            return self.end('they could not be saved in %s' % self.folder)
        self.files.append(path)
        self.next.start()                             # not from here, the job is still telling

    def path_of(self, points, picture):
        """A line in WGS 84 as a path on the picture."""
        path = QPainterPath()
        for n, q in enumerate(map(self.way.transform, points)):
            spot = QPointF((q.x() - self.seen.xMinimum()) / self.seen.width() * picture.width(),
                           (self.seen.yMaximum() - q.y()) / self.seen.height() * picture.height())
            path.lineTo(spot) if n else path.moveTo(spot)
        return path

    def end(self, problem=''):
        self.stops = []
        self.done(self.files, self.slow, str(problem))

    def stop(self):
        """Nothing is told any more, for a new day or when the plugin goes."""
        self.stops = []
        self.next.stop()
        self.clock.stop()
        if self.job is not None:
            try:
                self.job.finished.disconnect(self.drawn)
            except (TypeError, RuntimeError):
                pass
            if self.job.isActive():
                self.job.cancel()


def copy_files(files):
    """On the clipboard as files, as from a folder: one paste in a chat sends them all."""
    data = QMimeData()
    data.setUrls([QUrl.fromLocalFile(f) for f in files])
    QApplication.clipboard().setMimeData(data)
