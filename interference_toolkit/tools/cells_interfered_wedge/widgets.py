"""Small shared helpers for the animation stage."""
import math

from qgis.PyQt.QtCore import QPointF, QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter, QPainterPath, QPen

PENDING, ACTIVE, DONE, SKIPPED, ERROR = "pending", "active", "done", "skipped", "error"


def _ease_out_back(t):
    t = max(0.0, min(1.0, t))
    c1, c3 = 1.70158, 2.70158
    return 1 + c3 * (t - 1) ** 3 + c1 * (t - 1) ** 2


def _alpha(color, a):
    c = QColor(color)
    c.setAlphaF(max(0.0, min(1.0, a)))
    return c


class _Row:
    __slots__ = ("key", "title", "hint", "detail", "badge", "state", "t0", "t1", "frac", "elapsed")

    def __init__(self, key, title, hint):
        self.key, self.title, self.hint = key, title, hint
        self.detail = self.badge = ""
        self.state = PENDING
        self.t0 = self.t1 = 0.0
        self.frac = None
        self.elapsed = 0.0


def _glyph(p, kind, cx, cy, col):
    """Tiny line icons, about 14 px."""
    p.save()
    p.setPen(QPen(col, 1.4, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.translate(cx, cy)
    if kind == "file":
        p.drawRoundedRect(QRectF(-4, -5.5, 8, 11), 1.5, 1.5)
        p.drawLine(QPointF(-2, -1.5), QPointF(2, -1.5))
        p.drawLine(QPointF(-2, 1), QPointF(2, 1))
        p.drawLine(QPointF(-2, 3.2), QPointF(1, 3.2))
    elif kind == "sliders":
        for y, x in ((-3.5, -2), (0, 2), (3.5, -1)):
            p.drawLine(QPointF(-5, y), QPointF(5, y))
            p.setBrush(col)
            p.drawEllipse(QPointF(x, y), 1.5, 1.5)
            p.setBrush(Qt.BrushStyle.NoBrush)
    elif kind == "filter":
        p.drawPolygon(*[QPointF(a, b) for a, b in ((-5.5, -4.5), (5.5, -4.5), (1, 0.5), (1, 5), (-1, 3.8), (-1, 0.5))])
    elif kind == "key":
        p.drawEllipse(QPointF(-2.8, -1.5), 2.6, 2.6)
        p.drawLine(QPointF(-0.8, 0.5), QPointF(5, 6))
        p.drawLine(QPointF(3, 4.2), QPointF(5, 2.4))
    elif kind == "join":
        p.drawEllipse(QPointF(-2.2, 0), 4, 4)
        p.drawEllipse(QPointF(2.2, 0), 4, 4)
    elif kind == "x":
        p.drawEllipse(QPointF(0, 0), 5.2, 5.2)
        p.drawLine(QPointF(-2.4, -2.4), QPointF(2.4, 2.4))
        p.drawLine(QPointF(2.4, -2.4), QPointF(-2.4, 2.4))
    elif kind == "merge":
        p.drawLine(QPointF(-5, -4), QPointF(0, 0))
        p.drawLine(QPointF(-5, 4), QPointF(0, 0))
        p.drawLine(QPointF(0, 0), QPointF(5, 0))
        p.drawLine(QPointF(2.6, -2.4), QPointF(5, 0))
        p.drawLine(QPointF(2.6, 2.4), QPointF(5, 0))
    elif kind == "pin":
        path = QPainterPath()
        path.moveTo(0, 6)
        path.cubicTo(-7, -1, -4.5, -6, 0, -6)
        path.cubicTo(4.5, -6, 7, -1, 0, 6)
        p.drawPath(path)
        p.drawEllipse(QPointF(0, -1.6), 1.7, 1.7)
    elif kind == "table":
        p.drawRoundedRect(QRectF(-5.5, -4.5, 11, 9), 1.5, 1.5)
        p.drawLine(QPointF(-5.5, -1), QPointF(5.5, -1))
        p.drawLine(QPointF(-1.8, -4.5), QPointF(-1.8, 4.5))
        p.drawLine(QPointF(1.8, -4.5), QPointF(1.8, 4.5))
    elif kind in ("angle", "wedge"):
        r = QRectF(-6, -6, 12, 12) if kind == "wedge" else QRectF(-6, -4, 12, 12)
        p.drawPie(r, 35 * 16, 110 * 16) if kind == "wedge" else p.drawPie(r, 40 * 16, 100 * 16)
    elif kind == "layers":
        for dy in (-3, 0, 3):
            p.drawPolygon(*[QPointF(a, b + dy) for a, b in ((0, -3), (5.5, 0), (0, 3), (-5.5, 0))])
    p.restore()
