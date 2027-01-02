"""Proof of fix on one A4 page. Drawn by hand, so it always fits one page and looks the same everywhere."""
from qgis.core import QgsCoordinateTransform, QgsMapRendererParallelJob, QgsMapSettings, QgsProject, QgsRectangle
from qgis.PyQt.QtCore import QDate, QEventLoop, QMarginsF, QPointF, QRectF, QSize, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QFont, QFontMetricsF, QPageLayout, QPageSize, QPainter, QPdfWriter, QPen, QPolygonF
from qgis.utils import iface

from ...history import LIMIT_DAYS
from ...ui import motion
from ...ui.theme import flags
from ...ui.widgets import counted
from ...weeks import say
from . import visits

WIDTH, HEIGHT = 1190.0, 1684.0      # A4 in the units used below
EDGE = 80.0
INK, SOFT, LINE = QColor("#1b2733"), QColor("#5d6f86"), QColor("#c3cfdd")
MAP_SECONDS = 20                    # an online basemap that is slower than this is left as far as it got
MAX_CELLS = 14


def map_picture(case, size):
    """The map as it is on screen now, around the circle. Returns (image, function from WGS 84 to image points)."""
    canvas = iface.mapCanvas()
    settings = QgsMapSettings(canvas.mapSettings())
    settings.setOutputSize(size)
    settings.setOutputDpi(130)
    settings.setRotation(0)
    settings.setDevicePixelRatio(1)     # screens with scaling would give another image size
    dlat = case["dlat"] * 1.25
    dlon = dlat * 1.05 * size.width() / size.height()
    p = case["place"]
    xf = QgsCoordinateTransform(motion.WGS, settings.destinationCrs(), QgsProject.instance())
    settings.setExtent(xf.transformBoundingBox(QgsRectangle(p.x() - dlon, p.y() - dlat, p.x() + dlon, p.y() + dlat)))
    job = QgsMapRendererParallelJob(settings)
    loop = QEventLoop()
    job.finished.connect(loop.quit)
    job.start()
    if job.isActive():
        QTimer.singleShot(MAP_SECONDS * 1000, loop.quit)
        loop.exec(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)
    image = job.renderedImage()
    if job.isActive():
        job.cancelWithoutBlocking()
        job.waitForFinished()
    seen = QgsRectangle(settings.visibleExtent())

    def spot(point):
        q = xf.transform(point)
        return QPointF((q.x() - seen.xMinimum()) / seen.width() * image.width(),
                       (seen.yMaximum() - q.y()) / seen.height() * image.height())
    return image, spot


def write(path, case):
    image, spot = map_picture(case, QSize(1030, 560))
    pdf = QPdfWriter(path)
    try:
        pdf.setPageSize(QPageSize(QPageSize.PageSizeId.A4))
    except TypeError:                         # Qt before 5.15
        pdf.setPageSize(pdf.PageSize.A4 if hasattr(pdf.PageSize, "A4") else pdf.A4)
    pdf.setPageOrientation(QPageLayout.Orientation.Portrait)
    pdf.setPageMargins(QMarginsF(0, 0, 0, 0))
    pdf.setResolution(200)
    pdf.setTitle("Proof of fix: " + case["name"])
    pdf.setCreator("Interference Toolkit")
    p = QPainter()
    if not p.begin(pdf):
        raise OSError("the file can't be written. Is it open in another program?")
    try:
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.TextAntialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        p.scale(pdf.width() / WIDTH, pdf.height() / HEIGHT)
        draw(p, case, image, spot)
    finally:
        p.end()


def draw(p, case, image, spot):
    def font(size, bold=False):
        f = QFont("Arial")
        f.setPixelSize(size)
        f.setBold(bold)
        p.setFont(f)
        return QFontMetricsF(f)

    def text(x, y, w, h, words, size, color=INK, bold=False, align=Qt.AlignmentFlag.AlignLeft | Qt.AlignmentFlag.AlignVCenter, wrap=False):
        fm = font(size, bold)
        p.setPen(color)
        if wrap:
            p.drawText(QRectF(x, y, w, h), flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignTop, Qt.TextFlag.TextWordWrap), words)
        else:
            p.drawText(QRectF(x, y, w, h), int(align), fm.elidedText(words, Qt.TextElideMode.ElideRight, w))

    wide = WIDTH - 2 * EDGE
    color = QColor(visits.COLORS[case["verdict"]])
    text(EDGE, 62, wide, 26, "PROOF OF FIX", 19, SOFT, True)
    tag = {"Not yet": "Not fixed yet", "Better": "Partly recovered"}.get(case["verdict"], case["verdict"])
    size = font(24, True).horizontalAdvance(tag) + 48
    text(EDGE, 90, wide - size - 24, 54, case["name"], 40, INK, True)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(color)
    p.drawRoundedRect(QRectF(WIDTH - EDGE - size, 94, size, 46), 23, 23)
    text(WIDTH - EDGE - size, 94, size, 46, tag, 24, QColor("#ffffff") if color.lightness() < 150 else INK, True, Qt.AlignmentFlag.AlignCenter)
    text(EDGE, 148, wide, 28, "Visited %s (%s)   |   %.4f, %.4f   |   circle of %s m, %s inside" % (
        say(case["day"], "d MMMM yyyy"), case["week"], case["place"].y(), case["place"].x(),
        format(int(round(case["radius"], -1)), ","), counted(len(case["sites"]), "site")), 19, SOFT)
    words = (visits.explain(case) + " " + visits.sources_now(case)).strip()
    text(EDGE, 186, wide, 66, words, 21 if len(words) < 190 else 17, wrap=True)

    # the map
    top, high = 256.0, 560.0
    box = QRectF(EDGE, top, wide, high)
    p.save()
    p.setClipRect(box)
    p.drawImage(box, image)
    scale = wide / image.width()
    dlat = case["dlat"]
    middle, north = spot(case["place"]), spot(type(case["place"])(case["place"].x(), case["place"].y() + dlat))
    r = abs(middle.y() - north.y()) * scale
    at = QPointF(box.x() + middle.x() * scale, box.y() + middle.y() * scale)
    p.setBrush(Qt.BrushStyle.NoBrush)
    for pen in (QPen(QColor("#ffffff"), 8), QPen(QColor("#2e7d32"), 4)):
        p.setPen(pen)
        p.drawEllipse(at, r, r)
    worst = {}
    for c in case["cells"]:
        now = c["after"] if case["after"] else c["days"]
        s = worst.setdefault(c["site"], [0, False])
        s[0], s[1] = max(s[0], now or 0), s[1] or now is None
    p.setPen(QPen(QColor("#ffffff"), 2))
    for place, site in case["spots"]:
        if site in worst:                     # sites that were interfered before the visit
            days, unknown = worst[site]
            shade = visits.COLORS["Not yet" if days >= LIMIT_DAYS else "Not in the file" if unknown else "Cleared"]
            q = spot(place)
            p.setBrush(QColor(shade))
            p.drawEllipse(QPointF(box.x() + q.x() * scale, box.y() + q.y() * scale), 10, 10)
    p.restore()
    p.setPen(QPen(LINE, 1.5))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawRect(box)
    x, y = EDGE, top + high + 8
    names = (("Not yet", "still interfered"), ("Cleared", "recovered"), ("Not in the file", "not in the newer file"))
    if not case["after"]:
        names = (("Not yet", "interfered before the visit"),)
    for state, words in names:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(visits.COLORS[state]))
        p.drawEllipse(QPointF(x + 8, y + 13), 7, 7)
        text(x + 22, y, 300, 26, words, 17, SOFT)
        x += 50 + font(17).horizontalAdvance(words)

    # weeks
    top = 878.0
    text(EDGE, top, wide, 28, "Interfered cells in the circle, by week (%d days or more above -105 dBm)" % LIMIT_DAYS, 20, INK, True)
    bars(p, case, QRectF(EDGE, top + 40, wide, 190), text)

    # cells
    top = 1138.0
    text(EDGE, top, wide, 28, "Cells that were interfered before the visit", 20, INK, True)
    heads = ("Cell", "Site", "Days in " + case["before"] if case["before"] else "Before",
             "Days in " + case["after"] if case["after"] else "After")
    at = (0.0, 0.42, 0.66, 0.83, 1.0)
    y = top + 34
    for n, h in enumerate(heads):
        text(EDGE + at[n] * wide, y, (at[n + 1] - at[n]) * wide - 12, 24, h, 16, SOFT, True)
    y += 26
    more = len(case["cells"]) - MAX_CELLS
    for c in case["cells"][:MAX_CELLS]:
        p.setPen(QPen(LINE, 1))
        p.drawLine(QPointF(EDGE, y), QPointF(EDGE + wide, y))
        level = lambda v: "" if v is None else ", %.0f dBm" % v
        after = "waiting" if not case["after"] else "not in the file" if c["after"] is None else "%d%s" % (c["after"], level(c["after_level"]))
        for n, words in enumerate((c["cell"], c["site"].upper(), "%d%s" % (c["days"], level(c["level"])), after)):
            shade = QColor(visits.cell_color(c)).darker(125) if n == 3 and case["after"] else INK
            text(EDGE + at[n] * wide, y, (at[n + 1] - at[n]) * wide - 12, 23, words, 16, shade, n == 3)
        y += 23
    if more > 0:
        text(EDGE, y, wide, 24, "and %d more" % more, 16, SOFT)
    if not case["cells"]:
        text(EDGE, y, wide, 24, "None", 16, SOFT)

    y = 1550.0
    if case["note"]:
        text(EDGE, y - 4, wide, 46, "Note: " + case["note"], 17, wrap=True)
    p.setPen(QPen(LINE, 1))
    p.drawLine(QPointF(EDGE, 1602), QPointF(WIDTH - EDGE, 1602))
    text(EDGE, 1610, wide, 24, "Compares the last saved week before the visit with the newest one after it%s. "
         "It shows that the cells changed, not what caused it." % (", up to the next visit" if case["until"] else ""), 15, SOFT)
    text(EDGE, 1632, wide, 24, "Interference Toolkit, %s" % say(QDate.currentDate(), "d MMMM yyyy"), 15, SOFT)


def bars(p, case, box, text):
    trend = case["trend"][-16:]
    if not trend:
        text(box.x(), box.y(), box.width(), 24, "No saved weeks", 16, SOFT)
        return
    top = max(max(v for _, v in trend), 1)
    step = min(box.width() / len(trend), 110.0)
    floor = box.bottom() - 30
    x = box.x()
    for week, value in trend:
        h = (floor - box.y() - 24) * value / top
        visit = week == case["week"]
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#fb8c00" if visit else "#90a4ae" if week < case["week"] else "#43a047" if not value else "#e53935"))
        p.drawRoundedRect(QRectF(x + 6, floor - max(h, 3), step - 12, max(h, 3)), 4, 4)
        text(x, floor - max(h, 3) - 24, step, 22, str(value), 16, INK, True, Qt.AlignmentFlag.AlignCenter)
        text(x, floor + 4, step, 22, week[-4:], 15, SOFT, False, Qt.AlignmentFlag.AlignCenter)
        x += step
    # the visit falls between two bars when its own week was not saved
    n = sum(1 for w, _ in trend if w < case["week"])
    own = any(w == case["week"] for w, _ in trend)
    at = box.x() + step * (n + (0.5 if own else 0))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#fb8c00"))
    p.drawPolygon(QPolygonF([QPointF(at - 7, floor + 38), QPointF(at + 7, floor + 38), QPointF(at, floor + 27)]))
    text(at + 12, floor + 24, 160, 22, "visit", 15, QColor("#b35f00"), True)
