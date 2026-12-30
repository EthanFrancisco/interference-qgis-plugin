"""The plan board: a list "To plan" and seven days. Cards are circles; dashed cards are suggestions, not saved yet."""
from qgis.core import QgsGeometry, QgsPointXY, QgsProject
from qgis.PyQt.QtCore import QDate, QEvent, QEventLoop, QLocale, QRectF, QSize, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPen
from qgis.PyQt.QtWidgets import (QAbstractItemView, QApplication, QDockWidget, QFrame, QHBoxLayout, QLabel, QListWidget,
                                 QListWidgetItem, QMenu, QPushButton, QScrollArea, QSizePolicy, QStyle, QStyledItemDelegate,
                                 QVBoxLayout, QWidget)

from ...history import DAYS, QUIET, key, state_text
from ...ui import motion
from ...ui.theme import flags, is_dark_theme, panel_style
from ...ui.widgets import counted
from ..site_circles import site_circles as sc
from . import planner

KEY = Qt.ItemDataRole.UserRole
POOL = 60                 # interfered sites that are looked at for suggestions
SHOWN = 25                # and how many of the best end up in the list
SUGGEST_SOURCES = False   # the team adds the likely sources of Locate by hand for now, with Plan this source
RATING = {"Strong": 1.5, "Fair": 1.2}
SOURCE, SITE = "#ba68c8", "#e53935"


class CardDelegate(QStyledItemDelegate):
    """Draws a circle as a card: a coloured edge, the name and one line below it."""

    def __init__(self, board):
        super().__init__(board)
        self.board = board

    def sizeHint(self, option, index):
        return QSize(60, 44)

    def paint(self, p, option, index):
        card = self.board.cards.get(index.data(KEY))
        if card is None:
            return
        dark = self.board.dark
        box = QRectF(option.rect).adjusted(2, 2, -2, -2)
        chosen = option.state & QStyle.StateFlag.State_Selected
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pen = QPen(QColor("#7cb342" if chosen else "#2c3f63" if dark else "#c3cfdd"), 2 if chosen else 1)
        if card["draft"]:
            pen.setStyle(Qt.PenStyle.DashLine)
        p.setPen(pen)
        p.setBrush(QColor(("#17264a" if dark else "#eef4e6") if chosen else "#121f3a" if dark else "#ffffff"))
        p.drawRoundedRect(box, 6, 6)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(card["color"]))
        p.drawRoundedRect(QRectF(box.x() + 4, box.y() + 5, 4, box.height() - 10), 2, 2)
        font = QFont(option.font)
        font.setBold(True)
        p.setFont(font)
        words = box.adjusted(14, 3, -6, -3)
        p.setPen(QColor("#e8eef9" if dark else "#1b2733"))
        p.drawText(QRectF(words.x(), words.y(), words.width(), words.height() / 2), flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(card["title"], Qt.TextElideMode.ElideRight, int(words.width())))
        font.setBold(False)
        p.setFont(font)
        text = card["text"]
        if card.get("warn"):
            text = card["warn"] + ", " + text
            p.setPen(QColor("#ff8a65" if dark else "#b3400f"))
        else:
            p.setPen(QColor("#8da2c0" if dark else "#5d6f86"))
        p.drawText(QRectF(words.x(), words.y() + words.height() / 2, words.width(), words.height() / 2),
                   flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(text, Qt.TextElideMode.ElideRight, int(words.width())))
        p.restore()


class Cards(QListWidget):
    """One column. Cards can be dragged from any column to any other."""

    def __init__(self, board, day):
        super().__init__()
        self.board, self.day = board, day     # day = yyyy-MM-dd, "" for the list "To plan"
        self.setItemDelegate(board.delegate)
        self.setSelectionMode(QAbstractItemView.SelectionMode.ExtendedSelection)
        self.setDragEnabled(True)
        self.setAcceptDrops(True)
        self.setDropIndicatorShown(False)
        self.setDragDropMode(QAbstractItemView.DragDropMode.DragDrop)
        self.setDefaultDropAction(Qt.DropAction.MoveAction)
        self.setVerticalScrollMode(QAbstractItemView.ScrollMode.ScrollPerPixel)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setMinimumHeight(56)
        self.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.customContextMenuRequested.connect(self.menu)
        self.itemClicked.connect(lambda item: board.zoom(item.data(KEY)))

    def chosen(self):
        return [i.data(KEY) for i in self.selectedItems()]

    def hover(self, on):
        self.setProperty("target", on)
        self.style().unpolish(self)
        self.style().polish(self)

    def dragEnterEvent(self, event):
        if isinstance(event.source(), Cards):
            event.acceptProposedAction()
            self.hover(True)

    def dragMoveEvent(self, event):
        if isinstance(event.source(), Cards):
            event.acceptProposedAction()

    def dragLeaveEvent(self, event):
        self.hover(False)

    def dropEvent(self, event):
        self.hover(False)
        source = event.source()
        if not isinstance(source, Cards) or source is self:
            event.ignore()
            return
        ids = source.chosen()
        event.setDropAction(Qt.DropAction.CopyAction)    # the board rebuilds the lists, so Qt must not remove anything itself
        event.accept()
        QTimer.singleShot(0, lambda: self.board.move(ids, self.day))    # after the drag has ended

    def menu(self, pos):
        ids = self.chosen()
        if not ids:
            return
        menu = QMenu(self)
        menu.addAction("Zoom to it", lambda: self.board.zoom(ids[0]))
        days = menu.addMenu("Move to")
        for column in self.board.columns:
            if column.day and column.day != self.day:
                days.addAction(self.board.day_title(column.day), lambda d=column.day: self.board.move(ids, d))
        if self.day and any(self.board.cards[i]["draft"] for i in ids if i in self.board.cards):
            menu.addAction("Back to the list", lambda: self.board.move(ids, ""))
        menu.exec(self.viewport().mapToGlobal(pos))


class Board(QDockWidget):
    def __init__(self, tool):
        super().__init__("Plan my week", tool.host.iface.mainWindow())
        self.setObjectName("InterferenceToolkitBoard")
        self.host = tool.host
        self.cards = {}                       # id -> card
        self.drafts = {}                      # id -> day, for suggestions that already have a day
        self.monday = None
        self.stale, self.busy, self.dark = True, False, None
        self.context = self.pool = None       # the source layers and the raw candidates, until something changes
        self.records, self.radius = {}, 0
        self.weekdays = {}                    # BCF name -> how often each weekday is bad, or None
        self.delegate = CardDelegate(self)
        body = QWidget()
        body.setObjectName("win")
        body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        lay = QVBoxLayout(body)
        lay.setContentsMargins(9, 7, 9, 7)
        lay.setSpacing(6)
        bar = QHBoxLayout()
        bar.setSpacing(6)
        back, self.week_button, ahead = QPushButton("\u2039"), QPushButton(), QPushButton("\u203a")
        for b, tip, slot in ((back, "Week before", lambda: self.turn(-7)), (ahead, "Next week", lambda: self.turn(7)),
                             (self.week_button, "Back to this week, and read everything again", self.this_week)):
            b.setToolTip(tip)
            b.clicked.connect(lambda checked=False, s=slot: s())
            bar.addWidget(b)
        back.setFixedWidth(30)
        ahead.setFixedWidth(30)
        self.fill_button = QPushButton("Fill the week")
        self.fill_button.setObjectName("primary")
        self.fill_button.setToolTip("Spread the best circles over the working days that are left, within your daily limits")
        self.fill_button.clicked.connect(self.fill_week)
        self.save_button = QPushButton()
        self.save_button.setObjectName("primary")
        self.save_button.setToolTip("Add the dashed cards to the schedule as circles")
        self.save_button.clicked.connect(self.save)
        self.clear_button = QPushButton("Clear suggestions")
        self.clear_button.clicked.connect(self.clear)
        for b in (self.fill_button, self.save_button, self.clear_button):
            bar.addWidget(b)
        self.status = QLabel()
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bar.addWidget(self.status, 1)
        lay.addLayout(bar)
        inside = QWidget()
        inside.setObjectName("win")
        self.row = QHBoxLayout(inside)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(6)
        self.columns, self.heads = [], []
        for n in range(8):                    # the list and seven days
            column = Cards(self, "")
            head = QPushButton()
            head.setObjectName("day")
            head.clicked.connect(lambda checked=False, c=column: self.show_day(c.day))
            box = QVBoxLayout()
            box.setSpacing(3)
            box.addWidget(head)
            box.addWidget(column, 1)
            holder = QWidget()
            holder.setLayout(box)
            box.setContentsMargins(0, 0, 0, 0)
            holder.setMinimumWidth(135 if n else 170)
            self.row.addWidget(holder, 1 if n else 0)
            if not n:
                holder.setFixedWidth(190)
            self.columns.append(column)
            self.heads.append(head)
        scroll = QScrollArea()
        scroll.setObjectName("pages")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(inside)
        scroll.setMinimumSize(200, 110)       # small, so the board never makes the QGIS window grow
        lay.addWidget(scroll, 1)
        self.setWidget(body)
        self.body = body
        self.visibilityChanged.connect(self.shown)
        self.host.iface.currentThemeChanged.connect(self.theme_changed)
        QgsProject.instance().layersRemoved.connect(self.changed)
        QgsProject.instance().layersAdded.connect(self.changed)
        self.later = QTimer(self)
        self.later.setSingleShot(True)
        self.later.setInterval(150)
        self.later.timeout.connect(self.refresh)

    def sizeHint(self):
        return QSize(900, 250)

    # ---------- when to draw ----------
    def close_down(self):
        self.later.stop()
        for signal, slot in ((QgsProject.instance().layersRemoved, self.changed),
                             (QgsProject.instance().layersAdded, self.changed),
                             (self.host.iface.currentThemeChanged, self.theme_changed)):
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass

    def shown(self, on):
        if on:
            self.apply_theme()
            self.later.start(0)

    def event(self, event):
        if event.type() == QEvent.Type.WindowActivate and self.isVisible():
            self.later.start(150)             # circles may have changed elsewhere while it floats
        return super().event(event)

    def changed(self, *args):
        """Something in the project or the history changed. Redraw once it is quiet, if anyone looks."""
        self.stale = True
        if self.isVisible() and not self.busy:
            self.later.start(150)

    def project_changed(self, *args):
        self.drafts = {}
        self.cards = {}
        self.changed()

    def theme_changed(self, *args):
        QTimer.singleShot(200, self.apply_theme)

    def apply_theme(self):
        dark = is_dark_theme()
        if dark != self.dark:
            self.dark = dark
            line, back = ("#7cb342", "#0e1a31") if dark else ("#558b2f", "#f1f5fa")
            self.body.setStyleSheet(panel_style(dark) + """
                QListWidget { background: %s; border: 1px solid %s; border-radius: 8px; padding: 2px; }
                QListWidget[target="true"] { border: 2px solid %s; }
                QPushButton#day { padding: 4px 6px; text-align: left; border: none; background: transparent; }
                QPushButton#day:hover { color: %s; }
                """ % (back, "#2c3f63" if dark else "#c3cfdd", line, line))

    # ---------- weeks and days ----------
    def this_week(self):
        """This week, or next week on a weekend: a week without working days left needs no plan."""
        today = QDate.currentDate()
        self.monday = today.addDays(1 - today.dayOfWeek() + (7 if today.dayOfWeek() > 5 else 0))
        self.stale = True
        self.refresh()

    def turn(self, days):
        self.monday = self.monday.addDays(days)
        self.refresh()

    @staticmethod
    def day_title(day):
        return QLocale(QLocale.Language.English).toString(QDate.fromString(day, "yyyy-MM-dd"), "ddd d MMM")

    # ---------- reading ----------
    def refresh(self):
        """Read the circles of this week and the best candidates, and draw every column."""
        self.later.stop()
        if not self.isVisible():
            return
        if self.monday is None:
            self.this_week()
            return
        if self.stale and not self.host.when_ready("timeline", self.refresh):
            self.tell("Reading the saved weeks...")
            return
        panel = self.host.tool("site_circles").panel
        if self.stale:
            self.context = panel.make_context()
            self.pool, self.records, self.stale = None, {}, False
            self.weekdays = {}
        days = [self.monday.addDays(n).toString("yyyy-MM-dd") for n in range(7)]
        kept = {i: c for i, c in self.cards.items() if i in self.drafts}
        self.cards = {}
        self.places = []                      # of every circle in the project, any week
        names = set()
        stops = {d: [] for d in days}
        for layer in sc.circle_layers():
            name, text = sc.circle_info(layer)
            shape = sc.circle_shape(layer)
            centre = shape.centroid().asPoint()
            names.add(name)
            self.places.append((centre.y(), centre.x(), shape.boundingBox().height() / 2 * 111.32))
            day = sc.day_key(text)
            if day in stops:
                known = self.records.get(layer.id())
                if known is None:
                    known = self.records[layer.id()] = sc.make_record(layer, name, text, shape, layer.crs(), self.context)
                # the day and the visit can change without anything else changing
                card = self.card(dict(known, date=text, visit=str(layer.customProperty("visit_status") or "Planned")))
                self.cards[card["id"]] = card
                stops[day].append(card)
        for i, card in kept.items():
            if card["name"] in names:         # it got a circle in another way
                self.drafts.pop(i)
                continue
            self.cards[i] = card
            if self.drafts[i] in stops:
                stops[self.drafts[i]].append(card)
        waiting = [c for c in self.candidates(names) if c["id"] not in self.drafts]
        for c in waiting:
            self.cards[c["id"]] = c
        self.stops = stops
        self.read_weekdays(waiting + [c for each in stops.values() for c in each])
        self.draw(days, waiting)

    def read_weekdays(self, cards):
        """On which weekdays each site is usually bad."""
        bcf = self.host.tool("site_circles").bcf_of([c["name"] for c in cards if not c["bcf"]])
        names = {c["id"]: c["bcf"] or bcf.get(c["name"], "") for c in cards}
        new = {n for n in names.values() if n and n not in self.weekdays}
        if new:
            found = self.host.history.weekdays(new)
            self.weekdays.update({n: found.get(key(n), (None, 0))[0] for n in new})
        for c in cards:
            c["weekdays"] = self.weekdays.get(names[c["id"]])

    @staticmethod
    def quiet_on(card, day):
        """What to say when the site is usually quiet on this day."""
        n = QDate.fromString(day, "yyyy-MM-dd").dayOfWeek() - 1 if day else 0
        share = card["weekdays"][n] if day and card.get("weekdays") and card["visit"] != "Visited" else None
        return "quiet on " + DAYS[n] if share is not None and share < QUIET else ""

    def roads_learned(self):
        """Distances by road were looked up: other km, and maybe another order."""
        if self.isVisible() and not self.busy:
            text = self.status.text()
            self.refresh()
            self.tell(text)

    def card(self, record, **more):
        """What the board needs to know about a circle or a suggestion."""
        cells = sum(v[0] for v in record["bcf_info"].values())
        layer = record["layer"]
        card = dict(record, id=layer.id() if layer is not None else "draft:" + record["site"], name=record["site"],
                    draft=layer is None, at=(record["center"].y(), record["center"].x()), score=cells,
                    title=record["site"], color=sc.VISIT_COLORS.get(record["visit"], "#78909c"), bcf="")
        sources = len(record["src_keys"])
        card["text"] = "%s, %d src" % (record["visit"], sources)
        card.update(more)
        return card

    def candidates(self, names):
        """The worst interfered sites that no circle covers yet, best first."""
        panel = self.host.tool("site_circles").panel
        radius = panel.radius.value()         # 0 = each site has the radius of its territory
        if self.pool is None or radius != self.radius:
            self.pool, self.radius = self.read_pool(), radius
            self.records = {k: v for k, v in self.records.items() if not k.startswith("draft:")}
            for c in self.pool:
                c["radius"] = panel.radius_for(*([c["bcf"]] if c["bcf"] else c["sites"]))
        taken = self.places + [(*self.cards[i]["at"], self.cards[i]["radius"] / 1000.0) for i in self.drafts if i in self.cards]
        out = planner.shortlist([c for c in self.pool if c["name"] not in names], taken, SHOWN)
        cards = []
        for c in out:
            record = self.records.get("draft:" + c["name"])
            if record is None:
                shape = QgsGeometry.fromPolygonXY([sc.circle_ring(c["place"], c["radius"])])
                record = self.records["draft:" + c["name"]] = sc.make_record(None, c["name"], "", shape, sc.WGS, self.context)
                record["center"] = c["place"]
            text = "%s, %s, %d src" % (c["text"], c["more"], len(record["src_keys"]))
            cards.append(self.card(record, text=text, **{k: c[k] for k in ("title", "color", "score", "bcf", "at", "radius")}))
        return cards

    def read_pool(self):
        """The worst sites, wherever they are, and the likely sources when SUGGEST_SOURCES says so."""
        tool = self.host.tool("site_circles")
        finder = self.host.tool("source_finder") if SUGGEST_SOURCES else None
        weeks = self.host.history.timeline()
        rows = self.host.territory.rows(weeks[-1]["rows"])[0] if weeks else []
        rows = [r for r in rows if r["bad"]][:POOL]
        self.week_used = weeks[-1]["week"] if weeks else ""
        found = tool.find_sites([r["name"] for r in rows]) if rows else {}
        out = []
        for r in rows:
            if r["name"] in found:
                layer, feature = found[r["name"]]
                name, place = sc.name_of(feature), sc.wgs_point(layer, feature)
            elif r["lat"] is not None:        # not in the Sites layer: the masterlist has a place too
                name, place = r["name"], QgsPointXY(r["lon"], r["lat"])
            else:
                continue
            out.append({"name": name, "bcf": r["name"], "place": place, "at": (place.y(), place.x()), "score": float(r["bad"]),
                        "color": SITE, "text": counted(r["bad"], "cell"), "more": state_text(r["state"], self.week_used),
                        "title": name})
        for s in finder.page.sources() if finder is not None else []:
            if s["rating"] in RATING:
                out.append({"name": finder.page.spot_name(s), "bcf": "", "sites": s["sites"], "place": s["place"],
                            "at": (s["place"].y(), s["place"].x()), "score": s["cells"] * RATING[s["rating"]], "color": SOURCE,
                            "title": "Source %d" % s["rank"], "text": "%d cells" % s["cells"], "more": s["rating"]})
        return out

    # ---------- drawing ----------
    def draw(self, days, waiting):
        today = QDate.currentDate().toString("yyyy-MM-dd")
        self.week_button.setText(sc.week_of(self.monday.toString(sc.DATE_FORMAT)))
        self.fill_column(0, "", waiting)
        self.heads[0].setText("To plan (%d)" % len(waiting))
        self.heads[0].setToolTip("The worst sites that no circle covers yet. Drag one to a day")
        for n, day in enumerate(days, 1):
            stops, km, hours, keys, flags = self.sum_up(self.stops[day])
            self.fill_column(n, day, stops)
            head = self.heads[n]
            text = self.day_title(day) + (" (today)" if day == today else "")
            if stops:
                text += "\n%d stop%s, %.0f km, %d src" % (len(stops), "" if len(stops) == 1 else "s", km, keys)
            else:
                text += "\npast" if day < today else "\nfree"
            head.setText(text)
            head.setToolTip("Over the daily limit: " + ", ".join(flags) if flags
                            else "About %.1f hours of driving. Click to play the route" % hours if stops else "")
            head.setStyleSheet("color: #ff7043; font-weight: bold;" if flags
                               else "font-weight: bold;" if day == today else "")
        drafts = len(self.drafts)
        self.save_button.setText("Save plan (%d)" % drafts)
        self.save_button.setVisible(drafts > 0)
        self.clear_button.setVisible(drafts > 0)
        self.fill_button.setEnabled(bool(waiting) and any(d >= today for d in days[:5]))
        if not self.week_used:
            self.tell("Run the wedges first. The board then suggests the worst sites.")
        elif drafts:
            self.tell("Dashed cards are suggestions. Drag them to another day, then save the plan.")
        elif not waiting:
            self.tell("Every interfered site of %s that can be planned has a circle." % self.week_used)
        else:
            self.tell("Suggestions come from %s. Drag a card to a day, or fill the week." % self.week_used)

    def tell(self, text):
        self.status.setText(text)
        self.status.setToolTip(text)

    def fill_column(self, n, day, cards):
        column = self.columns[n]
        column.day = day
        column.clear()
        for c in cards:
            item = QListWidgetItem()
            item.setData(KEY, c["id"])
            c["warn"] = self.quiet_on(c, day)
            item.setToolTip("%s\n%s" % (c["name"], c["text"]) + ("\nIn the saved weeks this site was usually " + c["warn"]
                            + ". Another day has a better chance to find the source" if c["warn"] else ""))
            column.addItem(item)

    @staticmethod
    def sum_up(stops, ask=True):
        if not stops:
            return [], 0.0, 0.0, 0, []
        ordered, km, hours = sc.plan_day(stops, ask)
        keys, info = sc.day_summary(ordered)
        return ordered, km, hours, len(keys), sc.limit_flags(len(ordered), len(keys), km, hours)

    # ---------- planning ----------
    def fill_week(self, *args):
        today = QDate.currentDate().toString("yyyy-MM-dd")
        days = {c.day: self.stops[c.day] for c in self.columns[1:6] if c.day >= today}
        waiting = [self.cards[self.columns[0].item(i).data(KEY)] for i in range(self.columns[0].count())]
        plan = planner.spread(waiting, days, lambda stops: not self.sum_up(stops, False)[4])
        spots = []
        for day, cards in plan.items():
            for c in cards:
                self.drafts[c["id"]] = day
                spots.append(c["center"])
        self.refresh()
        if spots:
            motion.zoom_to(spots, 0.02)
            motion.play(motion.Pulses(motion.to_map(spots, motion.WGS), motion.ORANGE), 0.3)
        else:
            self.tell("The days that are left are full. Drag a card to go over the limit on purpose.")

    def move(self, ids, day):
        """Cards were dropped on a day, or on the list for an empty day."""
        cards = [self.cards[i] for i in ids if i in self.cards]
        fixed = [c["layer"] for c in cards if not c["draft"]]
        note = ""
        for c in cards:
            if c["draft"] and day:
                self.drafts[c["id"]] = day
            elif c["draft"]:
                self.drafts.pop(c["id"], None)
        if fixed and day:
            self.busy = True
            try:
                panel = self.host.tool("site_circles").panel
                panel.move_circles(fixed, QDate.fromString(day, "yyyy-MM-dd"))
            finally:
                self.busy = False
            self.host.refresh_site()
        elif fixed:
            note = "Saved circles stay in the schedule. Delete them on the Sites page."
        self.refresh()
        if note:
            self.tell(note)

    def clear(self, *args):
        self.drafts = {}
        self.refresh()

    def save(self, *args):
        """Turn the suggestions into circles."""
        if not QgsProject.instance().homePath():
            self.tell("Save your QGIS project first, so the circles have a place to go.")
            self.host.iface.messageBar().pushWarning("Plan my week", "Save your QGIS project first.")
            return
        panel = self.host.tool("site_circles").panel
        saved, self.busy = 0, True
        try:
            with panel.several(), sc.QuietMap():
                for i, day in sorted(self.drafts.items(), key=lambda d: d[1]):
                    c = self.cards.get(i)
                    if c is None or not panel.make_circle(
                            c["name"], c["center"], QDate.fromString(day, "yyyy-MM-dd"), c["radius"]):
                        break                 # make_circle has said why
                    self.drafts.pop(i, None)
                    saved += 1
                    QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)    # they appear one by one
        finally:
            self.busy = False
        panel.sched_dirty = True
        self.refresh()
        self.host.refresh_site()
        self.tell("%s added to the schedule. Save the project to keep %s." % (counted(saved, "circle"), "it" if saved == 1 else "them"))

    # ---------- the map ----------
    def zoom(self, i):
        c = self.cards.get(i)
        if c is None:
            return
        motion.zoom_to([c["center"]], 0.02)
        motion.play(motion.LockOn(motion.to_map([c["center"]], motion.WGS)[0], c["color"]), 0.15)
        if c["bcf"]:
            self.host.show_site(c["bcf"])
        elif not c["draft"]:
            self.host.tool("site_circles").show_card_of(c["name"])

    def show_day(self, day):
        stops = self.sum_up(self.stops.get(day, []))[0] if day else []
        if not stops:
            return
        self.host.tool("site_circles").panel.drives.play(
            self.day_title(day), [c["center"] for c in stops], self.tell)
