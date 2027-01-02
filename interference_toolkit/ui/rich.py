"""The look of the texts in the help and the full guide: numbered steps, points, and rows that open when you click them.

Qt's text can't round or indent much, so these are tables with small drawn signs. A text needs register() once per document.
"""
import time

from qgis.PyQt.QtCore import QBuffer, QByteArray, QIODevice, QPointF, QRect, QRectF, QSize, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QColor, QImage, QImageReader, QMovie, QPainter, QPen
from qgis.PyQt.QtWidgets import QTextBrowser

from . import motion

LIGHT = {"link": "#3f6d1c", "soft": "#5d6f86", "row": "#eef2f7", "open": "#e4efd8", "inside": "#f6f8fb", "line": "#c3cfdd",
         "stripe": "#7cb342", "badge": "#4b7d29", "code": "#e6ebf2"}
DARK = {"link": "#aed581", "soft": "#8da2c0", "row": "#121f3a", "open": "#1b3a12", "inside": "#0e1930", "line": "#2c3f63",
        "stripe": "#558b2f", "badge": "#4b7d29", "code": "#1a2947"}


def colors(dark):
    return DARK if dark else LIGHT


def css(dark):
    c = colors(dark)
    return ("h2 { margin-top: 2px; margin-bottom: 6px; } h3 { margin-top: 16px; margin-bottom: 4px; }"
            "h4 { margin-top: 12px; margin-bottom: 4px; } p { margin-top: 3px; margin-bottom: 6px; }"
            "a { color: %s; text-decoration: none; } code { background-color: %s; }"
            ".top { color: %s; } .say { color: %s; }" % (c["link"], c["code"], c["soft"], c["soft"]))


# ---------- the signs ----------
def sign(size, ratio, draw):
    image = QImage(round(size * ratio), round(size * ratio), QImage.Format.Format_ARGB32_Premultiplied)
    image.fill(Qt.GlobalColor.transparent)
    p = QPainter(image)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.scale(ratio, ratio)
    draw(p)
    p.end()
    return image


def register(document, dark, ratio, steps=20):
    """Give a document the signs. Setting a new text keeps them, clear() does not."""
    c = colors(dark)

    def number(n):
        def draw(p):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(c["badge"]))
            p.drawEllipse(QRectF(0, 0, 18, 18))
            font = p.font()
            font.setPixelSize(11)
            font.setBold(True)
            p.setFont(font)
            p.setPen(QColor("white"))
            p.drawText(QRectF(0, 0, 18, 18), Qt.AlignmentFlag.AlignCenter, str(n))
        return draw

    def dot(p):
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(c["stripe"]))
        p.drawEllipse(QRectF(6, 6.5, 6, 6))

    def arrow(*points):
        def draw(p):
            p.setPen(QPen(QColor(c["link"]), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
            for a, b in zip(points, points[1:]):
                p.drawLine(QPointF(*a), QPointF(*b))
        return draw

    signs = {"n%d" % n: number(n) for n in range(1, steps + 1)}
    signs.update(dot=dot, closed=arrow((7, 5), (11, 9), (7, 13)), opened=arrow((5, 7), (9, 11), (13, 7)))
    for name, draw in signs.items():
        document.addResource(2, QUrl("sign:" + name), sign(18, ratio, draw))      # 2 = a picture


def img(name):
    return '<img src="sign:%s" width="18" height="18">' % name


# ---------- the parts ----------
def rows(lines, ordered):
    """Steps with their number, or points."""
    return '<table width="100%%" cellspacing="0" cellpadding="3">%s</table>' % "".join(
        '<tr><td width="20" valign="top">%s</td><td valign="middle">%s</td></tr>' % (img("n%d" % i if ordered else "dot"), line)
        for i, line in enumerate(lines, 1))


def fold(name, title, inside, dark, is_open, note=""):
    """A row that opens. inside is the HTML that shows then."""
    c = colors(dark)
    out = ('<table width="100%%" cellspacing="0" cellpadding="6" style="margin-top: 3px; margin-bottom: 0px"><tr>'
           '<td width="4" bgcolor="%s" style="padding: 0px"></td>'
           '<td bgcolor="%s" valign="middle"><a name="%s"></a><a href="fold:%s"><b>%s</b></a></td>'
           '<td width="50" align="right" valign="middle" bgcolor="%s"><a href="fold:%s"><span class="say">%s </span>%s</a></td></tr>') % (
        c["stripe"], c["open" if is_open else "row"], name, name, title,
        c["open" if is_open else "row"], name, note, img("opened" if is_open else "closed"))
    if is_open:
        out += '<tr><td bgcolor="%s" style="padding: 0px"></td><td colspan="2" bgcolor="%s">%s</td></tr>' % (c["stripe"], c["inside"], inside)
    return out + "</table>"


class Text(QTextBrowser):
    """A text whose folds open with a click anywhere on their row, and whose pictures can move.

    A picture only costs time while it can be seen: it stops when it is scrolled away or its window is hidden,
    and rests after a minute without the mouse."""
    REST = 60

    def __init__(self):
        super().__init__()
        self.setOpenLinks(False)
        self.movies = {}                      # name of a picture -> QMovie
        self.first = {}                       # name of a picture -> its first moment
        self.used = 0                         # when the mouse was last here, or the text was new
        self.places = {}                      # name of a picture -> where it is in the text, found when it moves

    def still(self):
        """Forget the moving pictures. Call this before the text gets new ones."""
        for movie in self.movies.values():
            movie.stop()
            movie.deleteLater()
        self.movies, self.places, self.first = {}, {}, {}
        self.used = time.monotonic()

    def moving(self, name, path, wide):
        """The first moment of a GIF, which shows everything, at most so many points wide. The others follow by themselves."""
        size = QImageReader(path).size()
        if not size.isValid():
            return QImage()
        with open(path, "rb") as f:           # not by its name: Windows can't replace a file that is in use
            data = QByteArray(f.read())
        movie = QMovie(self)
        buffer = QBuffer(movie)
        buffer.setData(data)
        buffer.open(QIODevice.OpenModeFlag.ReadOnly)
        movie.setDevice(buffer)
        if size.width() > wide:
            movie.setScaledSize(QSize(wide, round(size.height() * wide / size.width())))
        movie.jumpToFrame(0)
        movie.frameChanged.connect(lambda _: self.next_moment(name))
        self.movies[name] = movie
        self.first[name] = movie.currentImage()
        return self.first[name]

    def area(self, name):
        """Where a picture is now, seen from the corner of what is shown. Empty when it is not in the text."""
        if name not in self.places:
            block = self.document().begin()
            while block.isValid():
                it = block.begin()
                while not it.atEnd():
                    form = it.fragment().charFormat()
                    if form.isImageFormat():
                        self.places[form.toImageFormat().name()] = block.position()
                    it += 1
                block = block.next()
            self.places.setdefault(name, None)
        if self.places[name] is None:
            return QRect()
        area = self.document().documentLayout().blockBoundingRect(self.document().findBlock(self.places[name]))
        return area.translated(-self.horizontalScrollBar().value(), -self.verticalScrollBar().value()).toAlignedRect()

    def next_moment(self, name):
        movie = self.movies.get(name)
        if movie is None:
            return
        area, image = self.area(name), movie.currentImage()
        if not motion.enabled():
            movie.setPaused(True)
            image = self.first[name]          # the one with everything in it
        elif not movie.currentFrameNumber() and self.resting():
            movie.setPaused(True)
        self.document().addResource(2, QUrl(name), image)      # 2 = a picture. It has the same size, so the text stays
        if not self.isVisible() or self.window().isMinimized() or not area.intersects(self.viewport().rect()):
            movie.setPaused(True)             # painting wakes it
        self.viewport().update(area)

    def resting(self):
        return time.monotonic() - self.used > self.REST

    def awake(self):
        if self.movies and self.resting():
            self.viewport().update()
        self.used = time.monotonic()

    def wheelEvent(self, event):
        self.awake()
        super().wheelEvent(event)

    def keyPressEvent(self, event):
        self.awake()
        super().keyPressEvent(event)

    def showEvent(self, event):
        self.awake()
        super().showEvent(event)

    def paintEvent(self, event):
        super().paintEvent(event)
        if self.movies and motion.enabled() and not self.resting():
            for name, movie in self.movies.items():
                if movie.state() != QMovie.MovieState.Running and self.area(name).intersects(self.viewport().rect()):
                    if movie.state() == QMovie.MovieState.Paused:
                        movie.setPaused(False)
                    else:
                        QTimer.singleShot(0, movie.start)

    def fold_at(self, pos):
        block = self.cursorForPosition(pos).block()
        area = self.document().documentLayout().blockBoundingRect(block)
        y = pos.y() + self.verticalScrollBar().value()
        if not area.top() - 9 <= y <= area.bottom() + 9:
            return ""
        links = []
        it = block.begin()
        while not it.atEnd():
            links.append(it.fragment().charFormat().anchorHref())
            it += 1
        return links[0] if links and links[0].startswith("fold:") else ""

    def mouseReleaseEvent(self, event):
        pos = event.pos()
        mine = event.button() == Qt.MouseButton.LeftButton and not self.anchorAt(pos) and not self.textCursor().hasSelection()
        link = self.fold_at(pos) if mine else ""
        super().mouseReleaseEvent(event)
        if link:
            self.anchorClicked.emit(QUrl(link))

    def mouseMoveEvent(self, event):
        self.awake()
        super().mouseMoveEvent(event)
        if not event.buttons():
            hand = bool(self.anchorAt(event.pos()) or self.fold_at(event.pos()))
            self.viewport().setCursor(Qt.CursorShape.PointingHandCursor if hand else Qt.CursorShape.IBeamCursor)
