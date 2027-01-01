"""A picture of the map around each tracking of a day, with the line of that stop under it, to send with the day plan.

They are drawn beside the map, one after the other in the background, so the map stays where it is and QGIS can be used
meanwhile. They show real sites: they stay in the folder of the project, and only the person sends them."""
import os
import re

from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsMapRendererParallelJob, QgsMapSettings, QgsProject
from qgis.PyQt.QtCore import QMimeData, QPointF, QRectF, QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QColor, QFont, QFontMetricsF, QImage, QPainter, QPainterPath, QPen
from qgis.PyQt.QtWidgets import QApplication
from qgis.utils import iface

from ...ui import motion

FOLDER = 'day plan pictures'          # beside the project, with a folder for each day
MAP = QSize(1200, 1100)               # sharp on a phone, and small enough for a chat
EDGE = 26                             # around the line under the map
SECONDS = 20                          # an online background that is slower than this is left as far as it got
OURS = re.compile(r'\d\d .+\.jpg')


def file_name(number, site):
    """A name that Windows takes too."""
    return '%02d %s.jpg' % (number, re.sub(r'[\\/:*?"<>|\x00-\x1f]+', '-', site).strip(' .')[:80] or 'site')


def with_line(picture, line, outline, color):
    """The picture of the map with the circle on it and the line of the stop below."""
    font = QFont('Arial')
    font.setBold(True)
    size = 34
    flags = int(Qt.AlignmentFlag.AlignCenter) | int(Qt.TextFlag.TextWrapAnywhere if ' ' not in line else Qt.TextFlag.TextWordWrap)
    wide = picture.width() - 2 * EDGE
    while True:                       # smaller until it fits, a very long line goes on below
        font.setPixelSize(size)
        box = QFontMetricsF(font).boundingRect(QRectF(0, 0, wide, 10000), flags, line)
        if size <= 20 or box.width() <= wide and box.height() < size * 1.6:
            break
        size -= 2
    image = QImage(picture.width(), picture.height() + int(box.height()) + 2 * EDGE, QImage.Format.Format_RGB32)
    image.fill(QColor('white'))
    p = QPainter(image)
    try:
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing)
        p.drawImage(0, 0, picture)
        p.setClipRect(picture.rect())
        for pen in (QPen(QColor(255, 255, 255, 150), 9), QPen(QColor(color), 5)):       # seen on every background
            p.setPen(pen)
            p.drawPath(outline)
        p.setClipping(False)
        p.setPen(QColor('#1b2733'))
        p.setFont(font)
        p.drawText(QRectF(EDGE, picture.height() + EDGE, wide, box.height() + 4), flags, line)
    finally:
        p.end()
    return image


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

    def start(self, day, stops, color, tell, done):
        """day = 'yyyy-MM-dd'. stops = [(number, site, line, its circle in WGS 84)]. tell(text) says how far it is,
        done(files, how many are without a complete background, problem) ends it."""
        self.stop()
        home = QgsProject.instance().homePath()
        self.folder = os.path.join(home, FOLDER, day) if home else ''
        self.stops, self.files, self.slow = list(stops), [], 0
        self.count, self.color, self.tell, self.done = len(self.stops), color, tell, done
        # the circles are drawn here: each picture has only its own, and the file of the circles is left alone
        self.layers = [x.id() for x in iface.mapCanvas().mapSettings().layers() if not x.customProperty('circle_site')]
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
        if settings.destinationCrs().isGeographic():  # a circle is an ellipse in degrees
            settings.setDestinationCrs(QgsCoordinateReferenceSystem('EPSG:3857'))
        self.way = QgsCoordinateTransform(motion.WGS, settings.destinationCrs(), project)
        area = self.way.transformBoundingBox(shape.boundingBox())
        area.scale(1.2)
        settings.setExtent(area)
        self.seen = settings.visibleExtent()
        self.old, self.job = self.job, QgsMapRendererParallelJob(settings)
        self.job.finished.connect(self.drawn)
        self.clock.start(SECONDS * 1000)
        self.job.start()

    def too_slow(self):
        if self.job is not None and self.job.isActive():
            self.slow += 1
            self.job.cancelWithoutBlocking()          # finished() follows

    def drawn(self):
        self.clock.stop()
        if not self.stops:
            return
        number, site, line, shape = self.stops.pop(0)
        picture, outline = self.job.renderedImage(), QPainterPath()
        for ring in (part[0] for part in (shape.asMultiPolygon() if shape.isMultipart() else [shape.asPolygon()]) if part):
            points = [self.way.transform(q) for q in ring]
            spots = [QPointF((q.x() - self.seen.xMinimum()) / self.seen.width() * picture.width(),
                             (self.seen.yMaximum() - q.y()) / self.seen.height() * picture.height()) for q in points]
            outline.moveTo(spots[0])
            for q in spots[1:]:
                outline.lineTo(q)
        path = os.path.join(self.folder, file_name(number, site))
        if not with_line(picture, line, outline, self.color).save(path, 'JPG', 88):
            return self.end('they could not be saved in %s' % self.folder)
        self.files.append(path)
        self.next.start()                             # not from here, the job is still telling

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
