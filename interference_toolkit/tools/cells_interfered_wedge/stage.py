"""The animation stage: the Model Designer model drawn as living blocks.

Everything is painted by hand on one widget so it can glow, stream data along the arrows, ripple,
sparkle and draw the finished wedges on a small map. Logical size is LW x LH and it scales to fit.
"""
import bisect
import math
import random
import time

from qgis.PyQt.QtCore import QEvent, QPointF, QRectF, Qt, QTimer
from qgis.PyQt.QtGui import (
    QBrush, QCursor, QTransform, QColor, QFont, QFontMetrics, QLinearGradient, QPainter, QPainterPath, QPen, QPixmap,
    QRadialGradient,
)
from qgis.PyQt.QtWidgets import QSizePolicy, QToolTip, QWidget

from ...turns import goes_first
from . import core
from .widgets import ACTIVE, DONE, ERROR, PENDING, SKIPPED, _alpha, _ease_out_back, _glyph, _Row

LW, LH = 1660, 752
GREEN = QColor("#7cb342")
AMBER, RED, CYAN = QColor("#ffca28"), QColor("#ff5252"), QColor("#40c4ff")
WEDGE = QColor("#ef5350")                 # every wedge on the map; the counts by beam type are shades of it
BEAM_COL = {core.BEAM_STD: WEDGE, core.BEAM_TWIN: QColor("#ffab91"), core.BEAM_QUAD: QColor("#ef9a9a")}


def set_theme(dark):
    """Colours for a dark or a light QGIS theme. Everything is read from these globals while painting."""
    g = globals()
    g["DARK"] = dark
    if dark:
        g.update(BG_TOP=QColor("#070d1a"), BG_BOT=QColor("#0f1c36"), TXT=QColor("#e8eef9"), DIM=QColor("#8da2c0"),
                 TXT_STRONG=QColor("#f4f8ff"), GREEN_HI=QColor("#b2ff59"), NEUTRAL=(120, 150, 200), OVER=(255, 255, 255),
                 CARD=QColor(255, 255, 255, 8), CARD_P=QColor(255, 255, 255, 10), MAPBG=QColor(0, 0, 0, 50),
                 DISC_ON=0.14, DISC_OFF=0.06, INK_ON=QColor("#e8eef9"), INK_OFF=QColor(150, 170, 205, 150),
                 HI_RGB=(178, 255, 89), GA=1.0, BA=1.0, CORE=QColor("white"),
                 LOOK_COL=[QColor("#448aff"), QColor("#18ffff"), QColor("#64ffda"), QColor("#b388ff")])
    else:
        g.update(BG_TOP=QColor("#f8fafc"), BG_BOT=QColor("#e4ecf5"), TXT=QColor("#1c2b3a"), DIM=QColor("#5d6f86"),
                 TXT_STRONG=QColor("#10243f"), GREEN_HI=QColor("#2e7d32"), NEUTRAL=(90, 110, 140), OVER=(30, 50, 90),
                 CARD=QColor(255, 255, 255, 175), CARD_P=QColor(255, 255, 255, 140), MAPBG=QColor(20, 40, 80, 16),
                 DISC_ON=0.9, DISC_OFF=0.5, INK_ON=QColor("#1c2b3a"), INK_OFF=QColor(110, 125, 150, 175),
                 HI_RGB=(46, 125, 50), GA=2.6, BA=1.9, CORE=QColor("#1b5e20"),
                 LOOK_COL=[QColor("#2962ff"), QColor("#0097a7"), QColor("#00897b"), QColor("#7c4dff")])


def _ne(a):
    return QColor(NEUTRAL[0], NEUTRAL[1], NEUTRAL[2], a)


def _ov(a):
    return QColor(OVER[0], OVER[1], OVER[2], a)


def _hi(a):
    return QColor(HI_RGB[0], HI_RGB[1], HI_RGB[2], a)


set_theme(True)

BLK_W, BLK_H, GROUP_TOP, HEAD = 216, 56, 64, 30

# id, title, colour from the model's group boxes, column x, row y, block gap
GROUP_DEFS = [
    ("inputs", "1  Inputs", "#d9d9d9", 20, "top", 8),
    ("prep", "2  Prepare weekly", "#bdd7ee", 272, "top", 8),
    ("mkeys", "3  Prepare masterlist keys", "#9dc3e6", 20, "bot", 8),
    ("join", "4  Join fallback chain", "#f8cbad", 272, "bot", 14),
    ("combine", "5  Combine and filter", "#ffe699", 524, "bot", 8),
    ("locate", "6  Locate sites", "#c6e0b4", 776, "bot", 8),
    ("wedge", "7  Wedges", "#d9c2e9", 1028, "bot", 8),
    ("outt", "", "#b7e1d8", 524, "out", 8),
    ("outw", "", "#b7e1d8", 1028, "out", 8),
]
# id, group, step, title, sub, glyph  (list order = vertical order inside the group)
BLOCK_DEFS = [
    ("weekly", "inputs", "read_w", "Weekly assessment", "Excel or CSV", "file"),
    ("mindays", "inputs", "days", "Min days interfered", "parameter", "sliders"),
    ("master", "inputs", "read_m", "Masterlist", "Excel or CSV", "file"),
    ("days", "prep", "days", "Filter days", "Days >-105", "filter"),
    ("wkey", "prep", "keys", "Weekly key", "CellName_NORFS", "key"),
    ("k1", "mkeys", "keys", "Masterlist key 1", "", "key"),
    ("k2", "mkeys", "keys", "Masterlist key 2", "", "key"),
    ("k3", "mkeys", "keys", "Masterlist key 3", "", "key"),
    ("k4", "mkeys", "keys", "Masterlist key 4", "", "key"),
    ("j1", "join", "l1", "Join pass 1", "", "join"),
    ("j2", "join", "l2", "Join pass 2", "", "join"),
    ("j3", "join", "l3", "Join pass 3", "", "join"),
    ("j4", "join", "l4", "Join pass 4", "", "join"),
    ("unm", "join", "l4", "Still unmatched", "no key matched", "x"),
    ("outdoor", "combine", "outdoor", "Outdoor only", "Coverage Type", "pin"),
    ("merge", "combine", "merge", "Merge vector layers", "all four passes", "merge"),
    ("export", "combine", "save", "Export table", "indoor + outdoor", "table"),
    ("clean", "locate", "outdoor", "Clean fields", "", "sliders"),
    ("points", "locate", "beams", "Make points", "longitude / latitude", "pin"),
    ("beam", "wedge", "beams", "Beam width", "60 / 35 / 20", "angle"),
    ("build", "wedge", "wedges", "Build wedges", "0.00065 deg radius", "wedge"),
    ("style", "wedge", "layers", "Set layer style", "add to map", "layers"),
    ("tableout", "outt", "save", "Attribute table", "CSV + table layer", "table"),
    ("wedgeout", "outw", "layers", "Wedge layer", "GPKG + QGIS map", "wedge"),
]
GROUP = {g[0]: g for g in GROUP_DEFS}
BLOCK = {b[0]: b for b in BLOCK_DEFS}
STEP_BLOCKS = {}
for _b in BLOCK_DEFS:
    STEP_BLOCKS.setdefault(_b[2], []).append(_b[0])

# (from, to, kind)
EDGE_DEFS = [
    ("weekly", "days", "s"), ("mindays", "days", "s"), ("days", "wkey", "v"),
    ("master", "k1", "v"), ("k1", "k2", "v"), ("k2", "k3", "v"), ("k3", "k4", "v"),
    ("wkey", "j1", "v"),
    ("k4", "j1", "bus1"), ("k4", "j2", "bus1"), ("k4", "j3", "bus1"), ("k4", "j4", "bus1"),
    ("j1", "j2", "v"), ("j2", "j3", "v"), ("j3", "j4", "v"), ("j4", "unm", "v"),
    ("j1", "merge", "bus2"), ("j2", "merge", "bus2"), ("j3", "merge", "bus2"), ("j4", "merge", "bus2"),
    ("merge", "outdoor", "vu"), ("merge", "export", "v"), ("export", "tableout", "v"),
    ("outdoor", "clean", "s"), ("clean", "points", "v"), ("points", "beam", "s"),
    ("beam", "build", "v"), ("build", "style", "v"),
    ("style", "wedgeout", "v"), ("wedgeout", "map", "s"),
]
STEP_TITLES = {k: t for k, t, _ in core.STEP_DEFS}


class Particle:
    __slots__ = ("kind", "path", "t", "dur", "col", "size", "x", "y", "vx", "vy", "life", "age", "rot", "vrot", "delay", "calm")

    def __init__(self, kind, col, size=3.0, **kw):
        self.kind, self.col, self.size = kind, col, size
        self.path, self.t, self.dur = None, 0.0, 1.0
        self.x = self.y = self.vx = self.vy = self.rot = self.vrot = 0.0
        self.life, self.age, self.delay = 1.0, 0.0, 0.0
        self.calm = False                       # only there to look alive while nothing runs
        for k, v in kw.items():
            setattr(self, k, v)


class SegAnim:
    """A stacked bar whose segments glide to new sizes."""

    def __init__(self, title):
        self.title, self.target, self.shown = title, [], []

    def set(self, segs):
        self.target = segs
        while len(self.shown) < len(segs):
            self.shown.append(0.0)
        self.shown = self.shown[:len(segs)]

    def clear(self):
        self.target, self.shown = [], []

    def step(self, dt):
        tot = float(sum(v for _, v, _ in self.target)) or 1.0
        for i, (_, v, _) in enumerate(self.target):
            self.shown[i] += (v / tot - self.shown[i]) * min(1.0, dt * 5)


RESTING = 400                # milliseconds between two looks at whether something has to be drawn
REST_AFTER = 20.0            # seconds without the mouse after which the diagram holds still, to spare the battery
USED = {QEvent.Type.MouseMove, QEvent.Type.Enter, QEvent.Type.Leave, QEvent.Type.Wheel, QEvent.Type.MouseButtonPress, QEvent.Type.WindowActivate}


class Stage(QWidget):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.rows, self.index = [], {}
        self.sub, self.counts, self.hover = {}, {}, None
        self.cols = ["", "", "", ""]
        self.particles, self.ripples, self.queue = [], [], []
        self.tiles = {}
        self.bars = {"rows": SegAnim("Where the weekly rows went"), "cov": SegAnim("Matched rows"),
                     "beam": SegAnim("Wedges by beam type")}
        self.group_done = {}
        self.head_prev, self.head_key, self.head_t = ("", ""), None, 0.0
        self.min_days, self.celebrate_t = 4, 0.0
        self.map_pts, self.map_cache, self.map_t0, self.map_idx, self.map_total = [], None, 0.0, 0, 0
        self.mv, self.map_key, self.map_drag, self.map_sel, self.map_hov = [1.0, 0.0, 0.0], None, None, None, None
        self.map_geom, self.map_busy_until, self.map_by_orig, self._hit_t = None, 0.0, {}, 0.0
        self.map_sites = {}
        self.on_pick = None
        self.matched_total, self.kept, self.total = 0, 0, 0
        self.t_last = time.monotonic()
        self.rand = random.Random(7)
        self.grid = None
        self._bg, self._bgkey = None, None
        self._still, self._stillkey, self._quiet = None, None, 0.0
        self._fonts, self._fms, self._elide = {}, {}, {}
        self.lowq, self.paint_ema, self._interval = False, 0.012, 33
        self.used = time.monotonic()
        self.twinkle = [(self.rand.random() * LW, self.rand.random() * LH, self.rand.random() * 6.28)
                        for _ in range(36)]
        self._build_geometry()
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self._tick)
        self.setMouseTracking(True)
        self.setMinimumSize(640, 330)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.reset_visuals()
        self.set_steps(core.STEP_DEFS)

    # ------------------------------------------------------------ geometry
    def _build_geometry(self):
        self.groups, self.blocks = {}, {}
        y_top, y_bot = GROUP_TOP, None
        members = {}
        for b in BLOCK_DEFS:
            members.setdefault(b[1], []).append(b[0])
        def height(g):
            n, gap = len(members[g[0]]), g[5]
            return HEAD + n * BLK_H + (n - 1) * gap + 10
        top_h = max(max(height(g) for g in GROUP_DEFS if g[4] == "top"), 254)
        y_out = y_top + top_h + 34 + max(height(g) for g in GROUP_DEFS if g[0] in ("combine", "locate", "wedge")) + 40
        y_bot = y_top + top_h + 34
        for g in GROUP_DEFS:
            y = y_top if g[4] == "top" else (y_out if g[4] == "out" else y_bot)
            h = height(g)
            head = HEAD if g[1] else 0
            self.groups[g[0]] = QRectF(g[3], y, 236, h - (HEAD - head))
            for i, bid in enumerate(members[g[0]]):
                self.blocks[bid] = QRectF(g[3] + 10, y + head + i * (BLK_H + g[5]), BLK_W, BLK_H)
        self.dash_rect = QRectF(524, y_top, 740, top_h)
        self.map_rect = QRectF(1292, GROUP_TOP, 348, LH - GROUP_TOP - 14)
        self.paths = []
        self.edge_idx = {}
        for a, b, kind in EDGE_DEFS:
            self.edge_idx.setdefault((a, b), len(self.paths))
            self.paths.append(self._edge_path(a, b, kind))
        # particles follow these pre-sampled points instead of asking the path for every position
        self.samples, self.ends = [], []
        for pth in self.paths:
            pts = [pth.pointAtPercent(k / 48.0) for k in range(49)]
            self.samples.append([(q.x(), q.y()) for q in pts])
            e, pv = pts[-1], pts[-2]
            self.ends.append((e, math.atan2(e.y() - pv.y(), e.x() - pv.x())))

    def _edge_path(self, a, b, kind):
        ra = self.blocks[a]
        rb = self.blocks[b] if b in self.blocks else self.map_rect
        p = QPainterPath()
        if kind == "v":
            p.moveTo(ra.center().x(), ra.bottom())
            p.lineTo(rb.center().x(), rb.top())
        elif kind == "vu":
            p.moveTo(ra.center().x(), ra.top())
            p.lineTo(rb.center().x(), rb.bottom())
        elif kind == "s":
            p0, p1 = QPointF(ra.right(), ra.center().y()), QPointF(rb.left(), rb.center().y())
            dx = (p1.x() - p0.x()) * 0.5
            p.moveTo(p0)
            p.cubicTo(p0.x() + dx, p0.y(), p1.x() - dx, p1.y(), p1.x(), p1.y())
        elif kind == "bus1":
            bx = self.groups["mkeys"].right() + 8
            p.moveTo(ra.right(), ra.center().y())
            p.lineTo(bx, ra.center().y())
            p.lineTo(bx, rb.center().y())
            p.lineTo(rb.left(), rb.center().y())
        elif kind == "bus2":
            bx = self.groups["join"].right() + 8
            p.moveTo(ra.right(), ra.center().y())
            p.lineTo(bx, ra.center().y())
            p.lineTo(bx, rb.center().y())
            p.lineTo(rb.left(), rb.center().y())
        return p

    def _fit(self):
        s = min(self.width() / LW, self.height() / LH)
        return s, (self.width() - LW * s) / 2, (self.height() - LH * s) / 2

    # ------------------------------------------------------------ public API (same calls as before)
    def set_steps(self, steps):
        self.rows = [_Row(k, t, h) for k, t, h in steps]
        self.index = {r.key: r for r in self.rows}
        self._apply_cols()

    def set_cols(self, cols):
        self.cols = list(cols)
        self._apply_cols()

    def _apply_cols(self):
        for i, name in enumerate(self.cols, start=1):
            for bid in ("k%d" % i, "j%d" % i):
                self.sub[bid] = name
            r = self.index.get("l%d" % i)
            if r and name:
                r.title = "Join pass %d: %s" % (i, name)

    def set_sub(self, bid, text):
        self.sub[bid] = text

    def reset_visuals(self):
        self._quiet = 0.0
        self.counts = {}
        self.particles, self.ripples, self.queue = [], [], []
        self.group_done, self.celebrate_t = {}, 0.0
        self.tiles = {k: [0.0, 0.0, c, cap] for k, c, cap in (
            ("kept", QColor("#90a4ae"), "KEPT"), ("matched", QColor("#448aff"), "MATCHED"),
            ("unmatched", QColor("#ff5252"), "UNMATCHED"), ("outdoor", GREEN, "OUTDOOR"),
            ("wedges", QColor("#e040fb"), "WEDGES"))}
        for b in self.bars.values():
            b.clear()
        self.map_cache, self.map_idx, self.map_t0, self.map_pts = None, 0, 0.0, []
        self.mv, self.map_key, self.map_sel, self.map_hov, self.map_by_orig = [1.0, 0.0, 0.0], None, None, None, {}
        self.matched_total = self.kept = self.total = 0
        self.head_key = None

    def reset(self):
        for r in self.rows:
            r.detail = r.badge = ""
            r.state, r.frac, r.t0, r.t1, r.elapsed = PENDING, None, 0.0, 0.0, 0.0
        self.reset_visuals()
        self.update()

    def begin(self, key):
        self._quiet = 0.0
        r = self.index.get(key)
        if r:
            r.state, r.t0, r.frac, r.detail = ACTIVE, time.monotonic(), None, ""

    def progress(self, key, frac):
        r = self.index.get(key)
        if r and r.state == ACTIVE:
            r.frac = max(0.0, min(1.0, frac))

    def end(self, key, detail="", badge=""):
        self._finish(key, DONE, detail)
        for bid in STEP_BLOCKS.get(key, []):
            c = self.blocks[bid].center()
            self.ripples.append((c.x(), c.y(), time.monotonic() + STEP_BLOCKS[key].index(bid) * 0.09,
                                 QColor(GROUP[BLOCK[bid][1]][2])))
            for _ in range(10):
                a = self.rand.random() * 6.283
                sp = 40 + self.rand.random() * 70
                self.particles.append(Particle("spark", GREEN_HI, 2.2, x=c.x(), y=c.y(), vx=math.cos(a) * sp,
                                               vy=math.sin(a) * sp, life=0.7 + self.rand.random() * 0.4,
                                               delay=STEP_BLOCKS[key].index(bid) * 0.09))

    def skip(self, key, detail=""):
        self._finish(key, SKIPPED, detail)

    def fail(self, key, detail=""):
        self._finish(key, ERROR, detail)

    def _finish(self, key, state, detail):
        self._quiet = 0.0
        r = self.index.get(key)
        if r:
            now = time.monotonic()
            r.elapsed = (now - r.t0) if r.t0 else 0.0
            r.state, r.t1, r.frac, r.detail = state, now, None, detail

    # ------------------------------------------------------------ story: what each step tells the data
    def _stream(self, a, b, n, col, span=1.0, size=3.0):
        i = self.edge_idx.get((a, b))
        if i is None or n <= 0:
            return
        for k in range(int(n)):
            self.particles.append(Particle("flow", col, size, path=self.samples[i], dur=0.85 + self.rand.random() * 0.3,
                                           delay=self.rand.random() * span))

    def _fall(self, bid, n, col):
        r = self.blocks[bid]
        for _ in range(int(n)):
            self.particles.append(Particle("spark", col, 2.6, x=r.left() + self.rand.random() * r.width(),
                                           y=r.bottom() - 6, vx=(self.rand.random() - 0.5) * 30,
                                           vy=20 + self.rand.random() * 40, life=1.1 + self.rand.random() * 0.6,
                                           delay=self.rand.random() * 0.5, rot=1.0))

    def _tile(self, name, v):
        self.tiles[name][0] = float(v)

    def feed(self, key, d):
        """Called when a step finishes with its numbers."""
        self._quiet = 0.0
        d = d or {}
        now = time.monotonic()
        cnt = lambda b, v: self.counts.__setitem__(b, (v, now))
        if d.get("skipped"):
            return
        if key == "read_w":
            cnt("weekly", d["rows"])
            self._stream("weekly", "days", 6, CYAN)
        elif key == "read_m":
            cnt("master", d["rows"])
            self._stream("master", "k1", 6, CYAN)
        elif key == "days":
            self.total, self.kept = d["total"], d["kept"]
            cnt("days", d["kept"])
            cnt("mindays", self.min_days)
            self._tile("kept", d["kept"])
            drop = d["total"] - d["kept"]
            self._fall("days", min(36, drop // max(1, d["total"] // 36)), QColor("#78909c"))
            self._stream("days", "wkey", 14, GREEN_HI)
            self._rows_bar()
        elif key == "keys":
            cnt("wkey", d["weekly_keys"])
            cnt("k4", d["master_rows"])
            for a, b in (("k1", "k2"), ("k2", "k3"), ("k3", "k4")):
                self._stream(a, b, 4, GREEN_HI, 0.6)
            for j in ("j1", "j2", "j3", "j4"):
                self._stream("k4", j, 3, CYAN, 0.7)
            self._stream("wkey", "j1", 8, GREEN_HI)
        elif key in ("l1", "l2", "l3", "l4"):
            pos = int(key[1])
            m, left = d["matched"], d["left"]
            cnt("j%d" % pos, m)
            self.matched_total += m
            self._tile("matched", self.matched_total)
            self._tile("unmatched", left)
            tot = float(max(1, m + left))
            self._stream("j%d" % pos, "merge", max(2, int(36 * m / tot)) if m else 0, LOOK_COL[pos - 1], 1.0)
            if pos < 4:
                self._stream("j%d" % pos, "j%d" % (pos + 1), max(2, int(30 * left / tot)) if left else 0, AMBER, 1.0)
            else:
                cnt("unm", left)
                self._stream("j4", "unm", max(2, int(14 * left / tot)) if left else 0, RED, 0.8)
            self._rows_bar(done=pos == 4)
        elif key == "merge":
            cnt("merge", d["rows"])
            self._stream("merge", "outdoor", 14, GREEN_HI)
            self._stream("merge", "export", 14, CYAN)
        elif key == "outdoor":
            cnt("outdoor", d["outdoor"])
            cnt("clean", d["outdoor"])
            self._tile("outdoor", d["outdoor"])
            self._fall("outdoor", min(30, d["other"] // max(1, (d["outdoor"] + d["other"]) // 30 or 1)), QColor("#78909c"))
            self._stream("outdoor", "clean", 12, GREEN_HI)
            self.bars["cov"].set([("Outdoor", d["outdoor"], GREEN), ("Indoor / other", d["other"], QColor("#78909c")),
                                  ("No coordinates", d["bad"], AMBER)])
        elif key == "beams":
            total = sum(v for v in d.values() if isinstance(v, int))
            cnt("points", total)
            cnt("beam", total)
            self.bars["beam"].set([(k, d.get(k, 0), BEAM_COL[k]) for k in (core.BEAM_STD, core.BEAM_TWIN, core.BEAM_QUAD)])
            for k in (core.BEAM_STD, core.BEAM_TWIN, core.BEAM_QUAD):
                self._stream("beam", "build", min(14, d.get(k, 0) * 14 // max(1, total) + 1), BEAM_COL[k], 1.0)
        elif key == "wedges":
            cnt("build", d["wedges"])
            self._tile("wedges", d["wedges"])
            self.map_t0, self.map_idx = now, 0
            self.map_cache = None
        elif key == "save":
            cnt("export", d.get("rows", 0))
            cnt("tableout", d.get("rows", 0))
            self._stream("export", "tableout", 10, CYAN)
        elif key == "layers":
            self.counts["style"] = ("done", now)
            n = self.counts.get("build", (0, 0))[0]
            cnt("wedgeout", n)
            self._stream("style", "wedgeout", 8, GREEN_HI)
            self._stream("wedgeout", "map", 14, GREEN_HI, 1.2)

    def _rows_bar(self, done=False):
        segs = [("Dropped (< %d days)" % self.min_days, self.total - self.kept, QColor("#78909c"))]
        # matched segments are accumulated from counts
        for i in range(1, 5):
            c = self.counts.get("j%d" % i)
            if c and c[0]:
                segs.append((self.cols[i - 1] or "Pass %d" % i, c[0], LOOK_COL[i - 1]))
        waiting = self.kept - sum(v[0] for k, v in self.counts.items() if k in ("j1", "j2", "j3", "j4"))
        segs.append(("Unmatched" if done else "Waiting", max(0, waiting), RED if done else QColor("#37474f")))
        self.bars["rows"].set(segs)

    def set_map(self, wedges):
        """Remember the wedges for the little map preview (schematic, not to scale)."""
        self.map_pts, self.map_cache, self.map_idx, self.map_cache_asp = [], None, 0, None
        if not wedges:
            return
        lons = [w["lon"] for w in wedges]
        lats = [w["lat"] for w in wedges]
        x0, x1, y0, y1 = min(lons), max(lons), min(lats), max(lats)
        dx, dy = (x1 - x0) or 1e-6, (y1 - y0) or 1e-6
        self.map_aspect = max(1e-6, dx * math.cos(math.radians((y0 + y1) / 2))) / max(1e-6, dy)
        pts = [((w["lon"] - x0) / dx, 1 - (w["lat"] - y0) / dy, w["azimuth"], w["beam_width"], w["beam_type"],
                 (w["cell"], w["band"], w["azimuth"], w["beam_type"], w["days"], i,
                  w.get("bcf") or "%.5f,%.5f" % (w["lat"], w["lon"])))
               for i, w in enumerate(wedges)]
        pts.sort(key=lambda t: t[0])
        self.map_pts = pts
        self.map_xs = [t[0] for t in pts]
        self.map_by_orig = {t[5][5]: k for k, t in enumerate(pts)}
        self.map_sites = {}
        for k, t in enumerate(pts):
            self.map_sites.setdefault(t[5][6], []).append(k)
        for v in self.map_sites.values():
            v.sort(key=lambda k: self.map_pts[k][5][0])
        self.mv, self.map_key, self.map_sel, self.map_hov = [1.0, 0.0, 0.0], None, None, None
        self.map_total = len(pts)

    def celebrate(self):
        self.celebrate_t = time.monotonic()
        for _ in range(110):
            self.particles.append(Particle(
                "conf", self.rand.choice([GREEN_HI, CYAN, AMBER, QColor("#ff5c8a"), QColor("#e040fb"), QColor("#4c9be8")]),
                4.0, x=self.rand.random() * LW, y=-20 - self.rand.random() * 200, vx=(self.rand.random() - 0.5) * 40,
                vy=90 + self.rand.random() * 140, life=6.0, rot=self.rand.random() * 6, vrot=(self.rand.random() - 0.5) * 9))

    # ------------------------------------------------------------ simulation
    def wake(self):
        """Someone uses the diagram, so its small movements go on."""
        self.used = time.monotonic()
        if self._interval == RESTING:
            self._interval = 50
            self.timer.setInterval(50)

    def showEvent(self, e):
        self.wake()
        self.t_last = time.monotonic()
        self.timer.start()
        super().showEvent(e)

    def hideEvent(self, e):
        self.timer.stop()
        super().hideEvent(e)

    def resizeEvent(self, e):
        self.grid = None
        super().resizeEvent(e)

    def _tick(self):
        now = time.monotonic()
        dt = min(0.06, now - self.t_last)
        self.t_last = now
        # continuous data flow into whatever is working
        states = {b: self._bstate(b, now)[0] for b in BLOCK}
        for i, (a, b, _) in enumerate(EDGE_DEFS):
            if states.get(b, states["wedgeout"]) == ACTIVE and self.rand.random() < dt * 7:
                self.particles.append(Particle("flow", GREEN_HI, 3.0, path=self.samples[i], dur=0.8))
        # someone is working in another window: draw nothing there, so QGIS stays quick
        away = not self.isActiveWindow() or now - self.used > REST_AFTER
        if not away and not any(r.state == ACTIVE for r in self.rows) and self.rand.random() < dt * 1.6:    # ambient life
            i = self.rand.randrange(len(self.paths))
            self.particles.append(Particle("flow", _ne(110), 2.2, path=self.samples[i], dur=1.6, calm=True))
        keep, drawn = [], bool(self.particles)
        for p in self.particles:
            if p.delay > 0:
                p.delay -= dt
                keep.append(p)
                continue
            p.age += dt
            if p.kind == "flow":
                p.t += dt / p.dur
                if p.t < 1.0:
                    keep.append(p)
            else:
                p.x += p.vx * dt
                p.y += p.vy * dt
                if p.kind == "conf":
                    p.rot += p.vrot * dt
                    p.vx += math.sin(p.age * 3 + p.rot) * 12 * dt
                elif p.rot:                     # falling bits accelerate
                    p.vy += 120 * dt
                if p.age < p.life:
                    keep.append(p)
        self.particles = keep[:(120 if self.lowq else 260)]
        self.ripples = [r for r in self.ripples if now - r[2] < 1.0]
        moving = False
        for t in self.tiles.values():
            t[1] += (t[0] - t[1]) * min(1.0, dt * 5)
            moving = moving or abs(t[0] - t[1]) > 0.4
        for b in self.bars.values():
            b.step(dt)
            moving = moving or any(abs(v / (sum(x[1] for x in b.target) or 1.0) - sh) > 0.002
                                   for (_, v, _), sh in zip(b.target, b.shown))
        # busy: full speed. idle: just a gentle ambient refresh, so QGIS is not kept busy for nothing
        busy = (any(not q.calm for q in self.particles) or self.ripples or moving or any(r.state == ACTIVE for r in self.rows)
                or (self.celebrate_t and now - self.celebrate_t < 3.0) or (self.map_t0 and now - self.map_t0 < 3.2)
                or any(now - t0 < 1.2 for t0 in self.group_done.values()))
        if busy:
            self._quiet = 0.0
        elif not self._quiet:
            self._quiet = now
        want = (50 if self.lowq else 33) if busy else RESTING if away else 50 if self.particles else 160
        if want != self._interval:
            self._interval = want
            self.timer.setInterval(want)
        if want < RESTING or drawn:           # the last dots leave the picture before it holds still
            self.update()

    # ------------------------------------------------------------ state helpers
    def _bstate(self, bid, now):
        r = self.index.get(BLOCK[bid][2])
        if r is None:
            return PENDING, 0.0
        if r.state == DONE:
            age = now - r.t1 - STEP_BLOCKS[BLOCK[bid][2]].index(bid) * 0.09
            return (ACTIVE, 0.0) if age < 0 else (DONE, age)
        return r.state, (now - r.t1) if r.t1 else 0.0

    def _focus(self):
        act = [r for r in self.rows if r.state == ACTIVE]
        if act:
            return max(act, key=lambda r: r.t0)
        fin = [r for r in self.rows if r.state != PENDING]
        return max(fin, key=lambda r: r.t1) if fin else None

    # ------------------------------------------------------------ painting
    def _font(self, px, bold=False):
        key = (px, bold)
        f = self._fonts.get(key)
        if f is None:
            f = QFont(self.font())
            f.setPixelSize(int(px))
            f.setBold(bold)
            self._fonts[key] = f
        return f

    def _fm(self, px, bold=False):
        key = (px, bold)
        m = self._fms.get(key)
        if m is None:
            m = self._fms[key] = QFontMetrics(self._font(px, bold))
        return m

    def _elided(self, text, px, bold, width, mode=Qt.TextElideMode.ElideRight):
        key = (text, px, bold, int(width), mode)
        v = self._elide.get(key)
        if v is None:
            if len(self._elide) > 800:
                self._elide.clear()
            v = self._elide[key] = self._fm(px, bold).elidedText(text, mode, int(width))
        return v

    def _background(self):
        """Gradient and dot grid, painted once per size and theme."""
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), DARK, dpr)
        if self._bgkey != key:
            pm = QPixmap(int(self.width() * dpr) + 1, int(self.height() * dpr) + 1)
            pm.setDevicePixelRatio(dpr)
            q = QPainter(pm)
            g = QLinearGradient(0, 0, 0, self.height())
            g.setColorAt(0, BG_TOP)
            g.setColorAt(1, BG_BOT)
            q.fillRect(QRectF(0, 0, self.width() + 1, self.height() + 1), g)
            s, ox, oy = self._fit()
            q.translate(ox, oy)
            q.scale(s, s)
            q.setPen(Qt.PenStyle.NoPen)
            q.setBrush(_ne(26 if DARK else 24))
            for gx in range(14, LW, 28):
                for gy in range(14, LH, 28):
                    q.drawRect(QRectF(gx, gy, 1.4, 1.4))
            q.end()
            self._bg, self._bgkey = pm, key
        return self._bg

    @goes_first
    def paintEvent(self, event):
        t_start = time.perf_counter()
        now = time.monotonic()
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setRenderHint(QPainter.RenderHint.TextAntialiasing)
        p.drawPixmap(0, 0, self._background())
        s, ox, oy = self._fit()
        p.translate(ox, oy)
        p.scale(s, s)
        p.setPen(Qt.PenStyle.NoPen)
        if DARK and not self.lowq:
            for x, y, ph in self.twinkle:
                p.setBrush(QColor(170, 200, 255, int(70 + 60 * math.sin(now * 1.6 + ph))))
                p.drawEllipse(QPointF(x, y), 1.6, 1.6)

        if self._quiet and now - self._quiet > 1.5:
            p.save()
            p.resetTransform()
            p.drawPixmap(0, 0, self._still_picture(now))
            p.restore()
        else:
            self._still = None
            self._paint_diagram(p, now)
        self._paint_map(p, now)
        self._paint_particles(p, now)
        self._paint_ripples(p, now)
        if self.celebrate_t and now - self.celebrate_t < 2.8:
            a = 1 - (now - self.celebrate_t) / 2.8
            c = QPointF(LW / 2, 34)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_alpha(GREEN_HI, 0.10 * a))
            p.drawEllipse(c, 600 * (1 - a) + 60, 40 + 160 * (1 - a))
        p.end()
        # if drawing is slow on this computer, quietly switch to a lighter look and a lower frame rate
        self.paint_ema = self.paint_ema * 0.9 + (time.perf_counter() - t_start) * 0.1
        if not self.lowq and self.paint_ema > 0.034:
            self.lowq = True
        elif self.lowq and self.paint_ema < 0.016:
            self.lowq = False

    def _paint_diagram(self, p, now):
        states = {b: self._bstate(b, now) for b in BLOCK}
        self._paint_groups(p, now, states)
        self._paint_edges(p, now, states)
        self._paint_blocks(p, now, states)
        self._paint_dash(p, now)

    def _still_picture(self, now):
        """The blocks, arrows and numbers while nothing moves: painted once, until something in them changes."""
        dpr = self.devicePixelRatioF()
        key = (self.width(), self.height(), DARK, dpr, self.lowq, self.hover, self.min_days, tuple(self.cols),
               tuple(self.sub.items()), tuple(self.counts.items()), tuple((r.state, r.title, r.detail) for r in self.rows))
        if self._still is None or self._stillkey != key:
            pm = QPixmap(int(self.width() * dpr) + 1, int(self.height() * dpr) + 1)
            pm.setDevicePixelRatio(dpr)
            pm.fill(Qt.GlobalColor.transparent)
            q = QPainter(pm)
            q.setRenderHint(QPainter.RenderHint.Antialiasing)
            q.setRenderHint(QPainter.RenderHint.TextAntialiasing)
            s, ox, oy = self._fit()
            q.translate(ox, oy)
            q.scale(s, s)
            self._paint_diagram(q, now)
            q.end()
            self._still, self._stillkey = pm, key
        return self._still

    def _paint_groups(self, p, now, states):
        for gid, title, col, _, _, _ in GROUP_DEFS:
            if not title:
                continue
            rect = self.groups[gid]
            c = QColor(col)
            mem = [b for b in BLOCK if BLOCK[b][1] == gid]
            busy = any(states[m][0] == ACTIVE for m in mem)
            done = all(states[m][0] in (DONE, SKIPPED) for m in mem)
            if done and gid not in self.group_done:
                self.group_done[gid] = now
            if not done:
                self.group_done.pop(gid, None)
            a = (0.07 + (0.06 if done else 0) + (0.07 + 0.04 * math.sin(now * 5) if busy else 0)) * GA
            if busy and not self.lowq:
                for k in (3, 2, 1):
                    p.setPen(QPen(_alpha(c, 0.07 * k), 5 + 5 * k * 0.4))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(rect, 14, 14)
            p.setPen(QPen(_alpha(c.darker(100 if DARK else 150), 0.95 if busy else (0.65 if done else 0.4)), 1.6 if busy else 1.2))
            p.setBrush(_alpha(c, a))
            p.drawRoundedRect(rect, 14, 14)
            # number chip + title
            p.setFont(self._font(12.5, True))
            p.setPen(_alpha(TXT, 0.95 if (busy or done) else 0.55))
            p.drawText(QRectF(rect.left() + 14, rect.top() + 4, rect.width() - 20, 24),
                       Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft, title)
            # sheen when the group completes
            t0 = self.group_done.get(gid)
            if t0 and now - t0 < 1.1:
                u = (now - t0) / 1.1
                p.save()
                clip = QPainterPath()
                clip.addRoundedRect(rect, 14, 14)
                p.setClipPath(clip)
                x = rect.left() - 80 + (rect.width() + 160) * u
                lg = QLinearGradient(x - 40, 0, x + 40, 0)
                lg.setColorAt(0, QColor(255, 255, 255, 0))
                lg.setColorAt(0.5, QColor(255, 255, 255, 90))
                lg.setColorAt(1, QColor(255, 255, 255, 0))
                p.fillRect(rect, QBrush(lg))
                p.restore()

    def _paint_edges(self, p, now, states):
        for i, (a, b, kind) in enumerate(EDGE_DEFS):
            path = self.paths[i]
            sa = states[a][0]
            sb = states[b][0] if b in states else states["wedgeout"][0]
            p.setBrush(Qt.BrushStyle.NoBrush)
            if sb == ACTIVE:
                for w, al in (() if self.lowq else ((9, 0.06), (5, 0.12))):
                    p.setPen(QPen(_alpha(GREEN_HI, al), w, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                    p.drawPath(path)
                pen = QPen(GREEN_HI, 2.0)
                pen.setStyle(Qt.PenStyle.CustomDashLine)
                pen.setDashPattern([2.5, 3.5])
                pen.setDashOffset(-now * 16)
                p.setPen(pen)
                p.drawPath(path)
                col = GREEN_HI
            elif sa in (DONE, SKIPPED) and sb in (DONE, SKIPPED):
                col = GREEN if sb == DONE and sa == DONE else AMBER
                p.setPen(QPen(_alpha(col, 0.25), 5))
                p.drawPath(path)
                p.setPen(QPen(_alpha(col, 0.85), 1.6))
                p.drawPath(path)
            else:
                col = QColor(110, 140, 190)
                p.setPen(QPen(_alpha(col, 0.40 if sa == DONE else 0.28), 1.2, Qt.PenStyle.DashLine))
                p.drawPath(path)
            end, ang = self.ends[i]
            tri = QPainterPath()
            tri.moveTo(end)
            for da in (-0.5, 0.5):
                tri.lineTo(end.x() - 7 * math.cos(ang + da), end.y() - 7 * math.sin(ang + da))
            tri.closeSubpath()
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_alpha(col, 0.9 if sb != PENDING else 0.4))
            p.drawPath(tri)

    def _paint_blocks(self, p, now, states):
        for bid, bdef in BLOCK.items():
            rect = self.blocks[bid]
            st, age = states[bid]
            band = QColor(GROUP[bdef[1]][2])
            hot = self.hover == bid
            if st == ACTIVE:
                for k in range(3):
                    ph = (now * 0.8 + k / 3.0) % 1.0
                    p.setPen(QPen(_alpha(GREEN_HI, (1 - ph) * 0.5), 2))
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.drawRoundedRect(rect.adjusted(-ph * 12, -ph * 12, ph * 12, ph * 12), 12 + ph * 8, 12 + ph * 8)
                fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                fill.setColorAt(0, _alpha(band, (0.42 + 0.08 * math.sin(now * 6)) * BA))
                fill.setColorAt(1, _alpha(band, 0.2 * BA))
                p.setPen(QPen(GREEN_HI, 2.2))
                p.setBrush(QBrush(fill))
            elif st == DONE:
                fill = QLinearGradient(rect.topLeft(), rect.bottomLeft())
                fill.setColorAt(0, _alpha(band, 0.34 * BA))
                fill.setColorAt(1, _alpha(band, 0.14 * BA))
                p.setPen(QPen(_alpha(band.darker(100 if DARK else 140), 0.9), 1.4))
                p.setBrush(QBrush(fill))
            elif st == SKIPPED:
                p.setPen(QPen(AMBER, 1.4, Qt.PenStyle.DashLine))
                p.setBrush(_alpha(AMBER, 0.12))
            elif st == ERROR:
                p.setPen(QPen(RED, 2))
                p.setBrush(_alpha(RED, 0.2))
            else:
                p.setPen(QPen(_ne(110), 1.1, Qt.PenStyle.DashLine))
                p.setBrush(CARD_P)
            if hot:
                p.setPen(QPen(TXT, 1.8))
            p.drawRoundedRect(rect, 12, 12)

            # scanning light while working
            if st == ACTIVE:
                p.save()
                clip = QPainterPath()
                clip.addRoundedRect(rect, 12, 12)
                p.setClipPath(clip)
                x = rect.left() + ((now * 0.9) % 1.0) * (rect.width() + 60) - 30
                lg = QLinearGradient(x - 30, 0, x + 30, 0)
                lg.setColorAt(0, _hi(0))
                lg.setColorAt(0.5, _hi(70 if DARK else 55))
                lg.setColorAt(1, _hi(0))
                p.fillRect(rect, QBrush(lg))
                p.restore()

            # glyph disc
            c = QPointF(rect.left() + 30, rect.center().y())
            colored = st != PENDING
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(_alpha(QColor("white"), DISC_ON if colored else DISC_OFF))
            p.drawEllipse(c, 18, 18)
            if st == ACTIVE:
                p.setPen(QPen(GREEN_HI, 2.6, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawArc(QRectF(c.x() - 18, c.y() - 18, 36, 36), -int(now * 480) % 360 * 16, 100 * 16)
                p.drawArc(QRectF(c.x() - 14, c.y() - 14, 28, 28), int(now * 300) % 360 * 16, 60 * 16)
            elif st == DONE:
                p.setPen(QPen(_alpha(GREEN_HI, 0.85), 1.8))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawEllipse(c, 18, 18)
            ink = INK_ON if colored else INK_OFF
            p.save()
            p.translate(c)
            p.scale(1.55, 1.55)
            _glyph(p, bdef[5], 0, 0, GREEN_HI if st == ACTIVE else ink)
            p.restore()
            if st == DONE:
                sc = _ease_out_back(age / 0.35)
                p.save()
                p.translate(c.x() + 14, c.y() + 13)
                p.scale(sc, sc)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(GREEN)
                p.drawEllipse(QPointF(0, 0), 7, 7)
                p.setPen(QPen(QColor("white"), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.drawPolyline(QPointF(-3, 0.2), QPointF(-0.8, 2.6), QPointF(3.4, -2.6))
                p.restore()
            elif st == ERROR:
                p.setPen(QPen(RED, 2.4))
                p.drawLine(QPointF(c.x() - 5, c.y() - 5), QPointF(c.x() + 5, c.y() + 5))
                p.drawLine(QPointF(c.x() + 5, c.y() - 5), QPointF(c.x() - 5, c.y() + 5))

            # title, sub-text, counter. The counter goes on the right of the title, or on the sub-text row
            # when the title is long, so a title is never cut short by its own number.
            tx = rect.left() + 56
            cnt = self.counts.get(bid)
            txt, cs, cw = "", 15, 0
            if cnt and st == DONE:
                val, t_set = cnt
                if isinstance(val, str):
                    txt = val
                else:
                    u = min(1.0, (now - t_set) / 0.9)
                    txt = format(int(val * (1 - (1 - u) ** 3)), ",")
                full = val if isinstance(val, str) else format(int(val), ",")
                cw = self._fm(15, True).horizontalAdvance(full) + 14
            avail = rect.right() - tx - 8
            low = bool(cw) and self._fm(12.5, True).horizontalAdvance(bdef[3]) + cw > avail
            tw = avail if low or not cw else avail - cw
            p.setFont(self._font(12.5, True))
            p.setPen(TXT_STRONG if colored else _alpha(DIM, 0.85))
            p.drawText(QRectF(tx, rect.top() + 9, tw, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       self._elided(bdef[3], 12.5, True, tw))
            sub = self.sub.get(bid, bdef[4])
            sw = avail - cw if (low and cw) else avail
            p.setFont(self._font(10.5))
            p.setPen(_alpha(DIM, 0.95 if colored else 0.6))
            p.drawText(QRectF(tx, rect.top() + 29, sw, 16), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                       self._elided(sub, 10.5, False, sw, Qt.TextElideMode.ElideMiddle))
            if cw:
                p.setFont(self._font(15 if not low else 14, True))
                p.setPen(GREEN_HI if bid != "unm" else RED)
                cy = rect.top() + (6 if not low else 26)
                p.drawText(QRectF(rect.right() - cw - 8, cy, cw, 24), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, txt)
            # progress strip
            if st == ACTIVE:
                tr = QRectF(rect.left() + 12, rect.bottom() - 7, rect.width() - 24, 3.5)
                p.setPen(Qt.PenStyle.NoPen)
                p.setBrush(_ov(40))
                p.drawRoundedRect(tr, 2, 2)
                r = self.index.get(BLOCK[bid][2])
                fr = r.frac if r else None
                p.setBrush(GREEN_HI)
                if fr is None:
                    seg = tr.width() * 0.3
                    x = tr.left() + ((now * 0.8) % 1.0) * (tr.width() + seg) - seg
                    cr = QRectF(max(tr.left(), x), tr.top(), 0, tr.height())
                    cr.setRight(min(tr.right(), x + seg))
                    if cr.width() > 0:
                        p.drawRoundedRect(cr, 2, 2)
                else:
                    p.drawRoundedRect(QRectF(tr.left(), tr.top(), tr.width() * fr, tr.height()), 2, 2)

    def _paint_particles(self, p, now):
        p.setPen(Qt.PenStyle.NoPen)
        for q in self.particles:
            if q.delay > 0:
                continue
            if q.kind == "flow":
                trail = 1 if self.lowq else 3
                base = 0.95 if q.col.alpha() == 255 else q.col.alphaF()
                for k in range(trail):
                    t = q.t - k * 0.03
                    if t < 0:
                        continue
                    pts = q.path
                    n = len(pts) - 1
                    x = min(t, 1.0) * n
                    i0 = min(int(x), n - 1)
                    f = x - i0
                    a0, b0 = pts[i0], pts[i0 + 1]
                    pt = QPointF(a0[0] + (b0[0] - a0[0]) * f, a0[1] + (b0[1] - a0[1]) * f)
                    a = (1 - k / float(trail)) * base
                    r = q.size * (1.9 - k * 0.3)
                    p.setBrush(_alpha(q.col, a * (0.28 if k == 0 else 0.55)))
                    p.drawEllipse(pt, r, r)
                    if k == 0:
                        p.setBrush(_alpha(CORE, a))
                        p.drawEllipse(pt, q.size * 0.55, q.size * 0.55)
            elif q.kind == "spark":
                a = max(0.0, 1 - q.age / q.life)
                p.setBrush(_alpha(q.col, a))
                p.drawEllipse(QPointF(q.x, q.y), q.size * (0.6 + a * 0.6), q.size * (0.6 + a * 0.6))
            elif q.kind == "conf":
                a = min(1.0, (q.life - q.age) / 1.2)
                p.save()
                p.translate(q.x, q.y)
                p.rotate(math.degrees(q.rot))
                p.setBrush(_alpha(q.col, max(0.0, a)))
                p.drawRect(QRectF(-q.size, -q.size * 0.5, q.size * 2, q.size))
                p.restore()

    def _paint_ripples(self, p, now):
        p.setBrush(Qt.BrushStyle.NoBrush)
        for x, y, t0, col in self.ripples:
            u = (now - t0) / 1.0
            if u < 0:
                continue
            p.setPen(QPen(_alpha(GREEN_HI, (1 - u) * 0.8), 2.4 * (1 - u) + 0.5))
            w, h = BLK_W * (0.5 + u * 0.35), BLK_H * (0.5 + u * 0.9)
            p.drawRoundedRect(QRectF(x - w / 2, y - h / 2, w, h), 14, 14)

    # ---- dashboard top right
    def _paint_dash(self, p, now):
        r = self.dash_rect
        p.setPen(QPen(_ne(60 if DARK else 90), 1))
        p.setBrush(CARD)
        p.drawRoundedRect(r, 14, 14)
        total = len(self.rows) or 1
        f = self._focus()
        finished = sum(1 for x in self.rows if x.state in (DONE, SKIPPED))
        if f is None:
            head, detail, frac, chip = "Ready", "Choose the weekly file and the masterlist, then press Run.", 0.0, "IDLE"
        elif f.state == ACTIVE:
            head, chip = f.title, "STEP %d / %d" % (self.rows.index(f) + 1, total)
            detail = (f.detail or f.hint) + "." * (int(now * 3) % 4)
            frac = (finished + (f.frac or 0.0)) / total
        elif f.state == ERROR:
            head, detail, frac, chip = "Stopped: " + f.title, f.detail, finished / total, "ERROR"
        elif finished == total:
            head, chip = "All %d steps complete" % total, "DONE"
            detail, frac = "%.1f s inside the pipeline" % sum(x.elapsed for x in self.rows), 1.0
        else:
            head, detail, frac, chip = f.title, f.detail, finished / total, "STEP %d / %d" % (finished, total)
        if head != self.head_key:
            self.head_prev, self.head_key, self.head_t = (self._shown_head, self._shown_detail) if hasattr(self, "_shown_head") else ("", ""), head, now
        self._shown_head, self._shown_detail = head, detail
        u = min(1.0, (now - self.head_t) / 0.35)
        e = 1 - (1 - u) ** 3
        # chip
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_alpha(GREEN, 0.28))
        p.drawRoundedRect(QRectF(r.left() + 16, r.top() + 10, 96, 18), 9, 9)
        p.setFont(self._font(11, True))
        p.setPen(GREEN_HI)
        p.drawText(QRectF(r.left() + 16, r.top() + 10, 96, 18), Qt.AlignmentFlag.AlignCenter, chip)
        # headline slides in
        p.save()
        p.setClipRect(QRectF(r.left() + 10, r.top() + 30, r.width() - 20, 54))
        if u < 1.0 and self.head_prev[0]:
            p.setFont(self._font(22, True))
            p.setPen(_alpha(TXT, 1 - e))
            p.drawText(QRectF(r.left() + 16, r.top() + 30 - 30 * e, r.width() - 32, 30), Qt.AlignmentFlag.AlignVCenter, self.head_prev[0])
        p.setFont(self._font(22, True))
        p.setPen(_alpha(TXT, e))
        p.drawText(QRectF(r.left() + 16, r.top() + 30 + 30 * (1 - e), r.width() - 32, 30), Qt.AlignmentFlag.AlignVCenter, head)
        p.setFont(self._font(13))
        p.setPen(DIM)
        fm = self._fm(13)
        p.drawText(QRectF(r.left() + 16, r.top() + 61, r.width() - 32, 18), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignLeft,
                   fm.elidedText(detail, Qt.TextElideMode.ElideRight, int(r.width() - 32)))
        p.restore()
        # overall progress with shimmer
        tr = QRectF(r.left() + 16, r.top() + 88, r.width() - 32, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_ov(30 if DARK else 25))
        p.drawRoundedRect(tr, 3, 3)
        fw = tr.width() * max(0.0, min(1.0, frac))
        if fw > 1:
            lg = QLinearGradient(tr.left(), 0, tr.left() + fw, 0)
            lg.setColorAt(0, GREEN)
            lg.setColorAt(1, GREEN_HI)
            p.setBrush(QBrush(lg))
            p.drawRoundedRect(QRectF(tr.left(), tr.top(), fw, tr.height()), 3, 3)
            if f is not None and f.state == ACTIVE:
                x = tr.left() + ((now * 0.7) % 1.0) * fw
                p.setBrush(QColor(255, 255, 255, 120))
                p.drawEllipse(QPointF(x, tr.center().y()), 10, 3)
        # tiles
        tw, gap = 133, 10
        for i, (name, (tgt, shown, col, cap)) in enumerate(self.tiles.items()):
            tr = QRectF(r.left() + 16 + i * (tw + gap), r.top() + 104, tw, 46)
            lit = tgt > 0
            p.setPen(QPen(_alpha(col, 0.7 if lit else 0.25), 1.2))
            p.setBrush(_alpha(col, 0.14 if lit else 0.04))
            p.drawRoundedRect(tr, 10, 10)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(tr.left(), tr.top() + 8, 4, tr.height() - 16), 2, 2)
            p.setFont(self._font(20, True))
            p.setPen(TXT if lit else _alpha(DIM, 0.6))
            p.drawText(QRectF(tr.left() + 14, tr.top() + 2, tw - 18, 26), Qt.AlignmentFlag.AlignVCenter,
                       format(int(round(shown)), ",") if lit else "\u2013")
            p.setFont(self._font(10, True))
            p.setPen(_alpha(col, 0.95))
            p.drawText(QRectF(tr.left() + 14, tr.top() + 28, tw - 18, 14), Qt.AlignmentFlag.AlignVCenter, cap)
        # funnel bars
        y = r.top() + 170
        for key in ("rows", "cov", "beam"):
            self._paint_bar(p, self.bars[key], QRectF(r.left() + 16, y, r.width() - 32, 16), y)
            y += 25
        # legend line for the rows bar
        # (labels are drawn inside the bars when they fit)

    def _paint_bar(self, p, bar, rect, y):
        p.setFont(self._font(9.5, True))
        p.setPen(_alpha(DIM, 0.9))
        p.drawText(QRectF(rect.left(), y, 150, 16), Qt.AlignmentFlag.AlignVCenter, bar.title)
        track = QRectF(rect.left() + 156, y, rect.width() - 156, 16)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(_ov(22 if DARK else 20))
        p.drawRoundedRect(track, 8, 8)
        if not bar.target:
            return
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(track, 8, 8)
        p.setClipPath(clip)
        x = track.left()
        fm = self._fm(9, False)
        for (label, val, col), frac in zip(bar.target, bar.shown):
            w = track.width() * frac
            if w <= 0.5:
                continue
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRect(QRectF(x, track.top(), w, track.height()))
            txt = "%s %s" % (label, format(int(val), ","))
            if fm.horizontalAdvance(txt) + 8 < w:
                p.setFont(self._font(9, True))
                p.setPen(QColor("#06101f"))
                p.drawText(QRectF(x, track.top(), w, track.height()), Qt.AlignmentFlag.AlignCenter, txt)
            elif fm.horizontalAdvance(format(int(val), ",")) + 4 < w:
                p.setFont(self._font(9, True))
                p.setPen(QColor("#06101f"))
                p.drawText(QRectF(x, track.top(), w, track.height()), Qt.AlignmentFlag.AlignCenter, format(int(val), ","))
            x += w
        p.restore()

    # ---- map preview
    def _map_ready(self, now=None):
        return bool(self.map_pts) and self.map_t0 and (now or time.monotonic()) - self.map_t0 > 2.7

    def _screen(self, pt, g):
        """Position of a wedge inside the map's inner rectangle for the current zoom and pan."""
        z, px, py = self.mv
        cx, cy = g["w"] / 2.0, g["h"] / 2.0
        return (cx + (g["pad_x"] + pt[0] * g["iw"] - cx) * z + px, cy + (g["pad_y"] + pt[1] * g["ih"] - cy) * z + py)

    def _paint_map(self, p, now):
        r = self.map_rect
        p.setPen(QPen(_ne(60 if DARK else 90), 1))
        p.setBrush(CARD)
        p.drawRoundedRect(r, 14, 14)
        p.setFont(self._font(12.5, True))
        p.setPen(_alpha(TXT, 0.9))
        p.drawText(QRectF(r.left() + 14, r.top() + 4, 200, 24), Qt.AlignmentFlag.AlignVCenter, "Wedge map")
        if self.mv != [1.0, 0.0, 0.0] and self._map_ready(now):
            p.setFont(self._font(10, True))
            p.setPen(_alpha(GREEN_HI, 0.9))
            p.drawText(QRectF(r.right() - 130, r.top() + 4, 118, 24), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight,
                       "double-click: reset")
        p.setFont(self._font(10))
        p.setPen(_alpha(DIM, 0.8))
        p.drawText(QRectF(r.left() + 14, r.top() + 26, r.width() - 24, 16), Qt.AlignmentFlag.AlignVCenter,
                   self._elided("scroll zoom, drag pan, click a wedge", 10, False, r.width() - 24))
        inner = QRectF(r.left() + 12, r.top() + 50, r.width() - 24, r.height() - 62)
        self._map_inner = inner
        p.setPen(QPen(_ne(40 if DARK else 70), 1))
        p.setBrush(MAPBG)
        p.drawRoundedRect(inner, 8, 8)
        if not self.map_pts or not self.map_t0:
            p.setFont(self._font(12))
            p.setPen(_alpha(DIM, 0.5))
            p.drawText(inner, Qt.TextFlag.TextWordWrap | Qt.AlignmentFlag.AlignCenter, "the finished wedges\nare plotted here at\ntheir real positions")
            return
        n = len(self.map_pts)
        rad = max(3.0, min(8.0, 0.55 * math.sqrt(inner.width() * inner.height() / n)))
        pad = rad + 10
        iw, ih = inner.width() - 2 * pad, inner.height() - 2 * pad - 14
        asp = getattr(self, "map_aspect", 1.0)
        if asp > iw / ih:
            ih2, iw2 = iw / asp, iw
        else:
            iw2, ih2 = ih * asp, ih
        pad_x, pad_y = pad + (iw - iw2) / 2, pad + (ih - ih2) / 2
        iw, ih = iw2, ih2
        g = self.map_geom = {"w": inner.width(), "h": inner.height(), "pad_x": pad_x, "pad_y": pad_y, "iw": iw, "ih": ih, "rad": rad}
        z, px, py = self.mv
        rr = rad * min(z ** 0.6, 6.0)
        W, H = int(inner.width()) + 1, int(inner.height()) + 1
        elapsed = (now - self.map_t0) if self.map_t0 else 99
        dur = 2.6
        scan = min(1.0, elapsed / dur)
        key = (W, H, asp, round(z, 4), round(px, 1), round(py, 1))
        interacting = self.map_drag is not None or now < self.map_busy_until
        reveal = scan < 1.0
        if self.map_cache is None or self.map_cache.width() != W or self.map_cache.height() != H or (self.map_key is not None and key[:3] != self.map_key[:3]):
            self.map_cache = QPixmap(W, H)
            self.map_cache.fill(Qt.GlobalColor.transparent)
            self.map_idx, self.map_key = 0, key
        elif self.map_key != key and not reveal and not interacting:
            self.map_cache.fill(Qt.GlobalColor.transparent)       # settled: redraw sharply at the new zoom
            self.map_idx, self.map_key = 0, key
        grow = 0.07
        lim = scan - grow if reveal else 2.0
        cp = QPainter(self.map_cache)
        cp.setRenderHint(QPainter.RenderHint.Antialiasing)
        kz = self.map_key
        zz, ppx, ppy = kz[3], kz[4], kz[5]
        saved = self.mv
        self.mv = [zz, ppx, ppy]
        rrk = rad * min(zz ** 0.6, 6.0)

        line, fill = QPen(_alpha(WEDGE, 0.95), 0.7), QBrush(_alpha(WEDGE, 0.55))     # the same for all of them
        cp.setPen(line)
        cp.setBrush(fill)

        def draw(pp, pt, ox, oy, scale, rrx):
            x, y = self._screen(pt, g)
            if x < -rrx or y < -rrx or x > W + rrx or y > H + rrx:
                return
            q = rrx * scale
            pp.drawPie(QRectF(ox + x - q, oy + y - q, 2 * q, 2 * q), int((90 - (pt[2] + pt[3] / 2.0)) * 16), int(pt[3] * 16))
        while self.map_idx < n and self.map_pts[self.map_idx][0] < lim:
            draw(cp, self.map_pts[self.map_idx], 0, 0, 1.0, rrk)
            self.map_idx += 1
        cp.end()
        self.mv = saved
        # the cached picture may be one step behind while zooming or dragging: show it transformed
        p.save()
        clip = QPainterPath()
        clip.addRoundedRect(inner, 8, 8)
        p.setClipPath(clip)
        p.translate(inner.topLeft())
        if (zz, ppx, ppy) != (z, px, py) and zz:
            cx, cy = inner.width() / 2.0, inner.height() / 2.0
            tf = QTransform()
            tf.translate(cx + px, cy + py)
            tf.scale(z / zz, z / zz)
            tf.translate(-(cx + ppx), -(cy + ppy))
            p.setTransform(tf, True)
        p.drawPixmap(0, 0, self.map_cache)
        p.restore()
        if reveal:
            k = self.map_idx
            p.setPen(line)
            p.setBrush(fill)
            while k < n and self.map_pts[k][0] < scan:
                u = (scan - self.map_pts[k][0]) / grow
                draw(p, self.map_pts[k], inner.left(), inner.top(), _ease_out_back(u), rr)
                k += 1
            x = inner.left() + pad_x + scan * iw
            lg = QLinearGradient(x - 26, 0, x, 0)
            lg.setColorAt(0, _hi(0))
            lg.setColorAt(1, _hi(110 if DARK else 90))
            p.fillRect(QRectF(x - 26, inner.top() + 2, 26, inner.height() - 4), QBrush(lg))
            p.setPen(QPen(GREEN_HI, 2))
            p.drawLine(QPointF(x, inner.top() + 2), QPointF(x, inner.bottom() - 2))
        else:
            # selected / hovered site: ring every wedge of it, and list them all in a card
            show = self.map_hov if self.map_hov is not None else self.map_sel
            for idx, strong in ((self.map_sel, True), (self.map_hov, False)):
                if idx is None or idx >= n:
                    continue
                ph = (now * 1.2) % 1.0
                for j in self.map_sites.get(self.map_pts[idx][5][6], [idx]):
                    sx, sy = self._screen(self.map_pts[j], g)
                    sx, sy = inner.left() + sx, inner.top() + sy
                    if not inner.contains(QPointF(sx, sy)):
                        continue
                    p.setBrush(Qt.BrushStyle.NoBrush)
                    p.setPen(QPen(_alpha(GREEN_HI, 0.95 if strong else 0.7), 1.8))
                    p.drawEllipse(QPointF(sx, sy), rr + 3, rr + 3)
                    if strong and j == idx:
                        p.setPen(QPen(_alpha(GREEN_HI, (1 - ph) * 0.8), 1.6))
                        p.drawEllipse(QPointF(sx, sy), rr + 3 + ph * 14, rr + 3 + ph * 14)
            if show is not None and show < n:
                members = self.map_sites.get(self.map_pts[show][5][6], [show])
                shown = members[:8]
                site = self.map_pts[show][5][6]
                head = "%s   %d wedge%s" % (site, len(members), "" if len(members) == 1 else "s")
                bar = QRectF(inner.left() + 8, inner.top() + 8, inner.width() - 16, 24 + 15 * len(shown) + (14 if len(members) > 8 else 0))
                p.setPen(QPen(_alpha(GREEN_HI, 0.6), 1))
                p.setBrush(_alpha(BG_TOP, 0.9))
                p.drawRoundedRect(bar, 8, 8)
                p.setFont(self._font(11, True))
                p.setPen(TXT_STRONG)
                p.drawText(QRectF(bar.left() + 8, bar.top() + 3, bar.width() - 16, 17), Qt.AlignmentFlag.AlignVCenter,
                           self._elided(head, 11, True, bar.width() - 16))
                p.setFont(self._font(9.5))
                y = bar.top() + 22
                for j in shown:
                    cell, band, az, bt, days, _, _k = self.map_pts[j][5]
                    p.setBrush(WEDGE)
                    p.setPen(Qt.PenStyle.NoPen)
                    p.drawEllipse(QPointF(bar.left() + 12, y + 7), 3.2, 3.2)
                    p.setPen(TXT if j == self.map_sel or j == self.map_hov else DIM)
                    line = "%s   %s   az %.0f   %s   %sd" % (cell, band, az, bt.split(" ")[0], days)
                    p.drawText(QRectF(bar.left() + 22, y, bar.width() - 30, 15), Qt.AlignmentFlag.AlignVCenter,
                               self._elided(line, 9.5, False, bar.width() - 30))
                    y += 15
                if len(members) > 8:
                    p.setPen(DIM)
                    p.drawText(QRectF(bar.left() + 22, y, bar.width() - 30, 14), Qt.AlignmentFlag.AlignVCenter, "+ %d more" % (len(members) - 8))
        # legend
        lx = inner.left() + 10
        p.setFont(self._font(10, True))
        for name, col in (("Interfered", WEDGE),):
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            p.drawRoundedRect(QRectF(lx, inner.bottom() - 18, 9, 9), 2, 2)
            p.setPen(_alpha(TXT, 0.85))
            p.drawText(QRectF(lx + 13, inner.bottom() - 22, 70, 16), Qt.AlignmentFlag.AlignVCenter, name.split(" ")[0])
            lx += 78

    # ---- map interaction
    def _to_logical(self, pos):
        s, ox, oy = self._fit()
        return QPointF((pos.x() - ox) / s, (pos.y() - oy) / s)

    def _map_hit(self, lp):
        inner, g = getattr(self, "_map_inner", None), self.map_geom
        if not (inner and g and self._map_ready() and inner.contains(lp)):
            return None
        mx, my = lp.x() - inner.left(), lp.y() - inner.top()
        best, bd = None, max(9.0, g["rad"] * min(self.mv[0] ** 0.6, 6.0) + 3)
        bd *= bd
        z, px, py = self.mv
        cx, cy = g["w"] / 2.0, g["h"] / 2.0
        ax, ay, iw, ih = g["pad_x"] - cx, g["pad_y"] - cy, g["iw"], g["ih"]
        # the wedges are sorted from west to east, so only look at the ones near the mouse
        near, to_x = math.sqrt(bd) / (iw * z), ((mx - px - cx) / z - ax) / iw
        first, last = bisect.bisect_left(self.map_xs, to_x - near), bisect.bisect_right(self.map_xs, to_x + near)
        for k in range(first, last):
            pt = self.map_pts[k]
            dx = cx + (ax + pt[0] * iw) * z + px - mx
            if dx * dx > bd:
                continue
            dy = cy + (ay + pt[1] * ih) * z + py - my
            d = dx * dx + dy * dy
            if d < bd:
                best, bd = k, d
        return best

    def select_wedge(self, orig):
        k = self.map_by_orig.get(orig)
        self.map_sel = k
        self.wake()
        self.update()

    def wheelEvent(self, e):
        lp = self._to_logical(e.position() if hasattr(e, "position") else e.posF())      # Qt before 5.14
        inner, g = getattr(self, "_map_inner", None), self.map_geom
        if not (inner and g and self._map_ready() and inner.contains(lp)):
            return super().wheelEvent(e)
        z, px, py = self.mv
        z2 = max(1.0, min(60.0, z * (1.25 if e.angleDelta().y() > 0 else 0.8)))
        if z2 == z:
            return
        cx, cy = g["w"] / 2.0, g["h"] / 2.0
        mx, my = lp.x() - inner.left(), lp.y() - inner.top()
        k = z2 / z
        self.mv = [z2, mx - cx - (mx - cx - px) * k, my - cy - (my - cy - py) * k]
        if z2 == 1.0:
            self.mv = [1.0, 0.0, 0.0]
        self.map_busy_until = time.monotonic() + 0.14
        self.update()

    def mousePressEvent(self, e):
        lp = self._to_logical(e.pos())
        inner = getattr(self, "_map_inner", None)
        if e.button() == Qt.MouseButton.LeftButton and inner and self._map_ready() and inner.contains(lp):
            self.map_drag = [e.pos(), list(self.mv), False]
            self.setCursor(QCursor(Qt.CursorShape.ClosedHandCursor))
        super().mousePressEvent(e)

    def mouseReleaseEvent(self, e):
        d, self.map_drag = self.map_drag, None
        if d is not None:
            self.map_busy_until = time.monotonic() + 0.05
            if not d[2]:                                    # a click, not a drag
                k = self._map_hit(self._to_logical(e.pos()))
                if k is not None:
                    self.map_sel = k
                    if self.on_pick:
                        self.on_pick(self.map_pts[k][5][5])
            self.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
            self.update()
        super().mouseReleaseEvent(e)

    def mouseDoubleClickEvent(self, e):
        inner = getattr(self, "_map_inner", None)
        if inner and self._map_ready() and inner.contains(self._to_logical(e.pos())):
            self.mv = [1.0, 0.0, 0.0]
            self.map_busy_until, self.map_drag = 0.0, None
            self.update()
            return
        super().mouseDoubleClickEvent(e)

    # ---- hover
    def mouseMoveEvent(self, e):
        s, ox, oy = self._fit()
        pt = QPointF((e.pos().x() - ox) / s, (e.pos().y() - oy) / s)
        if self.map_drag is not None:
            d = self.map_drag
            dx, dy = (e.pos().x() - d[0].x()) / s, (e.pos().y() - d[0].y()) / s
            if d[2] or abs(dx) + abs(dy) > 4:
                d[2] = True
                self.mv = [d[1][0], d[1][1] + dx, d[1][2] + dy]
                self.update()
            return
        now = time.monotonic()
        if self.map_pts and now - self._hit_t > 0.03:
            self._hit_t = now
            k = self._map_hit(pt)
            if k != self.map_hov:
                self.map_hov = k
                self.update()
            inner = getattr(self, "_map_inner", None)
            on_map = bool(inner and self._map_ready() and inner.contains(pt))
            self.setCursor(QCursor(Qt.CursorShape.PointingHandCursor if k is not None else
                                   (Qt.CursorShape.OpenHandCursor if on_map else Qt.CursorShape.ArrowCursor)))
        hit = next((b for b, r in self.blocks.items() if r.contains(pt)), None)
        if hit != self.hover:
            self.hover = hit
            self.update()
        super().mouseMoveEvent(e)

    def leaveEvent(self, e):
        self.hover, self.map_hov = None, None
        super().leaveEvent(e)

    def event(self, e):
        if e.type() in USED:
            self.wake()
        if e.type() == QEvent.Type.ToolTip:
            if self.hover:
                b = BLOCK[self.hover]
                r = self.index.get(b[2])
                lines = [b[3] + ((" - " + self.sub[self.hover]) if self.sub.get(self.hover) else "")]
                if r:
                    lines.append(r.hint)
                    if r.detail:
                        lines.append(r.detail)
                    if r.elapsed:
                        lines.append("%.1f s" % r.elapsed)
                QToolTip.showText(e.globalPos(), "\n".join(l for l in lines if l), self)
            else:
                QToolTip.hideText()
            return True
        return super().event(e)
