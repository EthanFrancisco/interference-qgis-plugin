"""Animations drawn over the map, and the switch that turns all animations on or off.

Nothing runs while idle: the timer stops as soon as the last effect has ended. Effects only keep
coordinates, never layers or features, so removing a layer while one plays is safe.
"""
import math
import time
from bisect import bisect_right

from qgis.core import QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsPointXY, QgsProject, QgsRectangle, QgsSettings, QgsVector
from qgis.gui import QgsMapCanvasItem
from qgis.PyQt.QtCore import QAbstractAnimation, QPointF, QRectF, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QConicalGradient, QFont, QPainter, QPen, QPolygonF
from qgis.utils import iface

KEY = "InterferenceToolkit/animations"
WGS = QgsCoordinateReferenceSystem("EPSG:4326")
GREEN, BLUE, ORANGE = "#7cb342", "#4c9be8", "#f4a261"
MAX_PULSES = 250          # more than this only slows the map down


def enabled():
    return QgsSettings().value(KEY, True, type=bool)


def set_enabled(on):
    QgsSettings().setValue(KEY, bool(on))
    if not on:
        stop()


def ease_out(t):
    return 1 - (1 - min(1.0, max(0.0, t))) ** 3


def ease_out_back(t):
    t = min(1.0, max(0.0, t))
    return 1 + 2.70158 * (t - 1) ** 3 + 1.70158 * (t - 1) ** 2


def shade(color, alpha):
    c = QColor(color)
    c.setAlphaF(min(1.0, max(0.0, alpha)))
    return c


def to_map(points, crs):
    """Points in the coordinates of the map window."""
    xf = QgsCoordinateTransform(crs, iface.mapCanvas().mapSettings().destinationCrs(), QgsProject.instance())
    return [xf.transform(QgsPointXY(p)) for p in points]


# ---- effects: seconds is how long it lasts, paint() gets the seconds since the start ----

class Pulses:
    """A ring that opens and fades on each point, one after the other."""

    def __init__(self, points, color=GREEN, spread=0.5):
        self.points, self.color, self.spread = points[:MAX_PULSES], color, spread
        self.seconds = spread + 0.9

    def paint(self, p, s, px):
        p.setBrush(Qt.BrushStyle.NoBrush)
        n = max(1, len(self.points))
        for i, point in enumerate(self.points):
            t = (s - self.spread * i / n) / 0.9
            if 0 < t < 1:
                p.setPen(QPen(shade(self.color, 1 - t), 2.5))
                r = 5 + 20 * ease_out(t)
                p.drawEllipse(px(point), r, r)


class LockOn:
    """A target that closes in on one point."""
    seconds = 1.3

    def __init__(self, point, color=GREEN):
        self.point, self.color = point, color

    def paint(self, p, s, px):
        t = ease_out(s / 0.6)
        fade = 1 - max(0.0, (s - 0.9) / 0.4)
        c, r = px(self.point), 70 - 54 * t
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.setPen(QPen(shade("#ffffff", fade * 0.8), 5))
        p.drawEllipse(c, r, r)
        p.setPen(QPen(shade(self.color, fade), 2.5))
        p.drawEllipse(c, r, r)
        for k in range(4):
            a = math.radians(90 * k + 90 * (1 - t))
            d = QPointF(math.cos(a), math.sin(a))
            p.drawLine(c + d * (r + 2), c + d * (r + 10))


class GrowCircle:
    """A new circle opens from its site to its full radius."""
    seconds = 1.2

    def __init__(self, center, ring, color):
        self.center, self.ring, self.color = center, ring, color

    def paint(self, p, s, px):
        c = px(self.center)
        edge = [px(q) - c for q in self.ring]
        fade = 1 - max(0.0, (s - 0.7) / 0.5)
        for size, alpha in ((ease_out_back(s / 0.7), 1.0), (ease_out(s / 0.45) * 1.12, 0.35)):
            p.setBrush(shade(self.color, 0.16 * fade * alpha))
            p.setPen(QPen(shade(self.color, fade * alpha), 3))
            p.drawPolygon(QPolygonF([c + q * size for q in edge]))


class Radar:
    """A sweep around the circle. Each source lights up as the sweep passes it."""
    seconds = 2.1

    def __init__(self, center, ring, points, color):
        self.center, self.ring, self.points, self.color = center, ring, points[:MAX_PULSES], color

    def paint(self, p, s, px):
        c = px(self.center)
        turn = min(1.0, s / 1.3)
        if turn < 1:
            sweep = QConicalGradient(c, 90 - 360 * turn)      # Qt counts counter-clockwise from 3 o'clock
            sweep.setColorAt(0, shade(self.color, 0.55))
            sweep.setColorAt(min(0.25, max(0.001, turn)), shade(self.color, 0))
            sweep.setColorAt(1, shade(self.color, 0))
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(sweep)
            p.drawPolygon(QPolygonF([px(q) for q in self.ring]))
        p.setBrush(Qt.BrushStyle.NoBrush)
        for point in self.points:
            q = px(point)
            d = q - c
            angle = math.degrees(math.atan2(d.x(), -d.y())) % 360     # clockwise from north
            t = (s - 1.3 * angle / 360) / 0.8
            if 0 < t < 1:
                p.setPen(QPen(shade(ORANGE, 1 - t), 2.5))
                r = 4 + 13 * ease_out(t)
                p.drawEllipse(q, r, r)


class Route:
    """The stops of one day, linked in visiting order.

    legs has one list for each pair of stops, with its parts as (points, on a road). Without legs the
    stops are linked by straight lines."""

    def __init__(self, points, color=BLUE, legs=None):
        self.points, self.color = points, color
        self.legs = legs or [[([a, b], True)] for a, b in zip(points, points[1:])]
        self.leg = min(0.8, 6.0 / max(1, len(points)))
        self.travel = self.leg * max(0, len(points) - 1) + 0.4
        self.seconds = self.travel + (6.0 if legs else 2.5)     # a road route is worth a longer look
        self.view, self.lines = None, []

    def on_screen(self, px):
        """The legs in pixels: [[(points, distance along the leg at each point, on a road)]]. Made again only when
        the map moved, and without points that fall on the same pixel, because a day can have thousands."""
        view = [(q.x(), q.y()) for q in (px(self.points[0]), px(self.points[0] + QgsVector(1, 1)))]
        if view != self.view:
            self.view, self.lines = view, []
            for leg in self.legs:
                parts, far = [], 0.0
                for points, road in leg:
                    line = [px(points[0])]
                    along = [far]
                    for q in map(px, points[1:]):
                        step = math.hypot(q.x() - line[-1].x(), q.y() - line[-1].y())
                        if step >= 1.5:
                            far += step
                            line.append(q)
                            along.append(far)
                    if len(line) > 1:
                        parts.append((line, along, road))
                self.lines.append(parts)
        return self.lines

    def paint(self, p, s, px):
        pts = [px(q) for q in self.points]
        fade = 1 - max(0.0, (s - self.seconds + 0.6) / 0.6)
        at = min(len(pts) - 1.0, max(0.0, s - 0.4) / self.leg)
        done = int(at)
        head, lines = pts[done], []                   # where the dot is, and what is drawn up to there
        for n, parts in enumerate(self.on_screen(px)[:done + 1]):
            if n < done:
                lines += [(line, road) for line, along, road in parts]
                continue
            end = (at - done) * (parts[-1][1][-1] if parts else 0)
            for line, along, road in parts:
                k = bisect_right(along, end)
                if k == 0:
                    break
                shown = line[:k]
                if k < len(line):
                    t = (end - along[k - 1]) / (along[k] - along[k - 1])
                    shown = shown + [line[k - 1] + (line[k] - line[k - 1]) * t]
                lines.append((shown, road))
                head = shown[-1]
        for color, width in (("#ffffff", 7), (self.color, 3.5)):
            pen = QPen(shade(color, fade * 0.9), width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin)
            dashed = QPen(pen)
            dashed.setDashPattern([9.0 / width, 11.0 / width])
            for line, road in lines:
                p.setPen(pen if road else dashed)
                p.drawPolyline(QPolygonF(line))
        if done < len(pts) - 1:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(shade(ORANGE, 0.35))
            p.drawEllipse(head, 12, 12)
            p.setBrush(shade(ORANGE, 1))
            p.drawEllipse(head, 6, 6)
        font = QFont(p.font())
        font.setBold(True)
        font.setPixelSize(13)
        p.setFont(font)
        for i in range(done + 1):
            r = 13 * ease_out_back((s - 0.1 - self.leg * i) / 0.35)
            if r <= 0:
                continue
            p.setPen(QPen(shade("#ffffff", fade), 2))
            p.setBrush(shade(self.color, fade))
            p.drawEllipse(pts[i], r, r)
            p.drawText(QRectF(pts[i].x() - 15, pts[i].y() - 15, 30, 30), Qt.AlignmentFlag.AlignCenter, str(i + 1))


# ---- the layer above the map that draws them ----

class MapMotion(QgsMapCanvasItem):
    def __init__(self, canvas):
        super().__init__(canvas)
        self.canvas = canvas
        self.effects = []                     # (start time, effect)
        self.setZValue(1000)
        self.timer = QTimer(canvas)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.step)

    def play(self, effect, delay=0.0):
        self.effects.append((time.monotonic() + delay, effect))
        self.show()
        self.timer.start()

    def step(self):
        now = time.monotonic()
        self.effects = [(t0, e) for t0, e in self.effects if now - t0 < e.seconds]
        if not self.effects:
            self.timer.stop()
            self.hide()
        self.update()

    def boundingRect(self):
        return QRectF(self.canvas.rect())

    def updatePosition(self):
        self.setPos(0, 0)

    def paint(self, painter, option=None, widget=None):
        now = time.monotonic()
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        for t0, effect in self.effects:
            if now >= t0:
                painter.save()
                effect.paint(painter, now - t0, self.toCanvasCoordinates)
                painter.restore()


_item = None


def play(effect, delay=0.0, always=False):
    """Play an effect over the map. always=True ignores the switch, for something the user pressed Play on."""
    global _item
    if not (always or enabled()):
        return
    if _item is None:
        _item = MapMotion(iface.mapCanvas())
    _item.play(effect, delay)


def stop():
    if _item is not None:
        _item.effects = []
        _item.step()


def still(widget):
    """Stops every timer and animation in a widget that is about to go. Python may clean up the widget before Qt deletes it, and
    an animation that calls into it then closes QGIS."""
    for kind in (QAbstractAnimation, QTimer):
        for child in widget.findChildren(kind):
            child.stop()


def unload():
    global _item
    if _item is not None:
        _item.timer.stop()
        _item.timer.deleteLater()
        iface.mapCanvas().scene().removeItem(_item)
        _item = None


def zoom_to(points, margin):
    """Show these WGS 84 points, with a margin in degrees around them."""
    canvas = iface.mapCanvas()
    xs, ys = [p.x() for p in points], [p.y() for p in points]
    box = QgsRectangle(min(xs) - margin, min(ys) - margin, max(xs) + margin, max(ys) + margin)
    xf = QgsCoordinateTransform(WGS, canvas.mapSettings().destinationCrs(), QgsProject.instance())
    canvas.setExtent(xf.transformBoundingBox(box))
    canvas.refresh()
