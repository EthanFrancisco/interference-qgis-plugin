"""The plan board: a list "To plan" and seven days. Cards are circles; dashed cards are suggestions, not saved yet."""
import json

from qgis.core import QgsGeometry, QgsPointXY, QgsProject, QgsSettings
from qgis.PyQt import sip
from qgis.PyQt.QtCore import QDate, QEvent, QEventLoop, QLocale, QRectF, QSize, Qt, QTimer
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPen
from qgis.PyQt.QtWidgets import (QAbstractItemView, QApplication, QDateEdit, QDialog, QDialogButtonBox, QDockWidget, QFormLayout,
                                 QFrame, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QStyle,
                                 QStyledItemDelegate, QVBoxLayout, QWidget)

from ...history import DAYS, QUIET, key, state_text
from ...layer_cache import Slices
from ...ui import motion
from ...ui.theme import dress, flags, is_dark_theme, panel_style
from ...ui.widgets import counted, hours_text, km_text
from ..site_circles import days as day_rule
from ..site_circles import daysoff
from ..site_circles import site_circles as sc
from ..site_circles.check import COLOR as CHECK_COLOR
from ..site_circles.check import PREFIX, is_check
from ..week_memory.visits import week_key
from . import planner

KEY = Qt.ItemDataRole.UserRole
DRAFTS = "InterferenceToolkit/plan_drafts"
SHOWN = 25                # suggestions in the list "To plan"
AGAIN = 10                # and visited circles that still hold interfered cells
MISSED = 15               # and circles whose day passed without a visit,
MISSED_DAYS = 28          # not longer ago than this. The Schedule tab has all of them
SUGGEST_SOURCES = False   # the team adds the likely sources of Locate by hand for now, with Plan this source
RATING = {"Strong": 1.5, "Fair": 1.2}
HIGH, LOW = 44, 24        # a card, and a card on a board with little room
WIDE = 1170               # the board needs this much for seven full days
SOURCE, SITE = "#ba68c8", "#e53935"


def as_date(day):
    return QDate.fromString(day, "yyyy-MM-dd")


class CardDelegate(QStyledItemDelegate):
    """Draws a circle as a card: a coloured edge, the name and one line below it."""

    def __init__(self, board):
        super().__init__(board)
        self.board = board

    def sizeHint(self, option, index):
        return QSize(60, LOW if self.board.tight else HIGH)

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
        low = box.height() < HIGH - 10        # the name only, the tooltip has the rest
        words = box.adjusted(14, 1, -4, -1) if low else box.adjusted(14, 3, -6, -3)
        high = words.height() if low else words.height() / 2
        orange = QColor("#ff8a65" if dark else "#b3400f")
        p.setPen(orange if low and card.get("warn") else QColor("#e8eef9" if dark else "#1b2733"))
        p.drawText(QRectF(words.x(), words.y(), words.width(), high), flags(Qt.AlignmentFlag.AlignLeft, Qt.AlignmentFlag.AlignVCenter),
                   p.fontMetrics().elidedText(card["title"], Qt.TextElideMode.ElideRight, int(words.width())))
        if low:
            p.restore()
            return
        font.setBold(False)
        p.setFont(font)
        text = card["text"]
        if card.get("warn"):
            text = card["warn"] + ", " + text
            p.setPen(orange)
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
        loads = self.board.loads(ids)
        for column in self.board.columns:
            if column.day and column.day != self.day:
                no = len(self.board.too_many([i for i in ids if i in self.board.cards], loads, column.day)) == len(ids)
                days.addAction(self.board.day_title(column.day) + (
                    " (day off)" if day_rule.off(as_date(column.day)) else " (full)" if no else ""),
                               lambda d=column.day: self.board.move(ids, d))
        if self.day and any(self.board.cards[i]["draft"] for i in ids if i in self.board.cards):
            menu.addAction("Back to the list", lambda: self.board.move(ids, ""))
        menu.exec(self.viewport().mapToGlobal(pos))


class Room(QScrollArea):
    """Starts a timer when it gets another size."""

    def __init__(self, timer):
        super().__init__()
        self.timer = timer

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.timer.start(0)


class Board(QDockWidget):
    def __init__(self, tool):
        super().__init__("Plan my week", tool.host.iface.mainWindow())
        self.setObjectName("InterferenceToolkitBoard")
        self.host = tool.host
        self.cards = {}                       # id -> card
        self.drafts = {}                      # id -> day, for suggestions that already have a day
        self.restore = self.kept_drafts()     # those of the last time, until the board has looked for them
        self.home = QgsProject.instance().fileName()     # the project that the days belong to
        self.monday = None
        self.stale, self.busy, self.dark = True, False, None
        self.context = self.ground = None     # the source layers and the interfered sites, until something changes
        self.records, self.names, self.opened, self.read_from = {}, {}, None, ()
        self.ground_ready = self.reading = False
        self.sums = {}                        # day -> what sum_up() says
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
        self.fill_button.setToolTip("Spread the best circles over the working days that are left. Verifications and days off stay as you "
                                    "chose them")
        self.fill_button.clicked.connect(self.fill_week)
        self.save_button = QPushButton()
        self.save_button.setObjectName("primary")
        self.save_button.setToolTip("Add the dashed cards to the schedule as circles")
        self.save_button.clicked.connect(self.save)
        self.clear_button = QPushButton("Clear suggestions")
        self.clear_button.clicked.connect(self.clear)
        self.off_button = QPushButton("Days off")
        self.off_button.setToolTip("Holidays and leave: nothing is planned on those days")
        self.off_menu = QMenu(self.off_button)
        self.off_menu.setObjectName("ticks")      # the dark theme of QGIS shows no boxes in menus
        self.off_menu.aboutToShow.connect(self.list_days_off)
        self.off_button.setMenu(self.off_menu)
        for b in (self.fill_button, self.save_button, self.clear_button, self.off_button):
            bar.addWidget(b)
        self.status = QLabel()
        self.status.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        bar.addWidget(self.status, 1)
        self.help_button = QPushButton("?")
        self.help_button.setFixedWidth(30)
        self.help_button.setToolTip("Help for this board, in the side panel")
        self.help_button.setAccessibleName("Help")
        self.help_button.clicked.connect(lambda checked=False: self.host.help.open("week_plan"))
        bar.addWidget(self.help_button)
        lay.addLayout(bar)
        inside = QWidget()
        inside.setObjectName("win")
        self.row = QHBoxLayout(inside)
        self.row.setContentsMargins(0, 0, 0, 0)
        self.row.setSpacing(6)
        self.columns, self.heads, self.holders = [], [], []
        self.narrow = self.tight = False
        for n in range(8):                    # the list and seven days
            column = Cards(self, "")
            head = QPushButton()
            head.setObjectName("day")
            head.clicked.connect(lambda checked=False, c=column: self.show_day(c.day))
            head.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            head.customContextMenuRequested.connect(lambda pos, c=column, h=head: self.day_menu(c.day, h.mapToGlobal(pos)))
            box = QVBoxLayout()
            box.setSpacing(3)
            box.addWidget(head)
            box.addWidget(column, 1)
            holder = QWidget()
            holder.setLayout(box)
            box.setContentsMargins(0, 0, 0, 0)
            self.holders.append(holder)
            self.row.addWidget(holder, 1 if n else 0)
            self.columns.append(column)
            self.heads.append(head)
        self.resized = QTimer(self)
        self.resized.setSingleShot(True)
        self.resized.timeout.connect(self.size_changed)
        scroll = Room(self.resized)
        scroll.setObjectName("pages")
        scroll.setWidgetResizable(True)
        scroll.setFrameShape(QFrame.Shape.NoFrame)
        scroll.setWidget(inside)
        scroll.setMinimumSize(200, 84)       # small, so the board never makes the QGIS window grow
        lay.addWidget(scroll, 1)
        self.scroll = scroll
        self.share_width()
        self.setWidget(body)
        self.body = body
        self.visibilityChanged.connect(self.shown)
        self.host.iface.currentThemeChanged.connect(self.theme_changed)
        QgsProject.instance().layersRemoved.connect(self.changed)
        QgsProject.instance().layersAdded.connect(self.changed)
        self.first = Slices(self)             # looks for the best circles
        self.later = QTimer(self)
        self.later.setSingleShot(True)
        self.later.setInterval(150)
        self.later.timeout.connect(self.refresh)

    def sizeHint(self):
        return QSize(900, 250)

    # ---------- room ----------
    def size_changed(self):
        if self.isVisible() and self.monday is not None:      # refresh() does it for a board that is opened
            self.fit()

    def fit(self):
        """A narrow board gets narrow columns, and a low one cards with the name only, before anything has to scroll."""
        narrow = self.scroll.width() < WIDE
        if narrow != self.narrow:
            self.narrow = narrow
            self.share_width()
            self.draw_heads()
        room = min(c.viewport().height() for c in self.columns[1:])
        tight = max(c.count() for c in self.columns[1:]) * HIGH > room
        if tight != self.tight:
            self.tight = tight
            for column in self.columns:
                column.scheduleDelayedItemsLayout()

    def share_width(self):
        """On a narrow board a day without work, such as a day off, leaves its room to the others."""
        self.holders[0].setFixedWidth(150 if self.narrow else 190)
        for n, holder in enumerate(self.holders[1:], 1):
            day = as_date(self.columns[n].day)
            idle = self.narrow and day.isValid() and not self.columns[n].count() and not (daysoff.works(day) and not day_rule.off(day))
            holder.setMinimumWidth(135 if not self.narrow else 70 if idle else 106)
            self.row.setStretch(n, 1 if idle else 2)

    # ---------- when to draw ----------
    def close_down(self):
        self.later.stop()
        self.resized.stop()
        self.first.stop()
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
            if self.monday is not None and self.opened != QDate.currentDate():
                self.monday = None            # QGIS stayed open since then: start at the week of today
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
        self.drafts, self.restore, self.home = {}, self.kept_drafts(), QgsProject.instance().fileName()
        self.cards = {}
        self.changed()

    def kept_drafts(self):
        """{id: day} of the suggestions that had a day when this project was open last, on this computer."""
        path = QgsProject.instance().fileName()
        try:
            return dict(json.loads(QgsSettings().value(DRAFTS, "") or "{}").get(path, {})) if path else {}
        except (ValueError, TypeError, AttributeError):
            return {}

    def keep_drafts(self):
        path = QgsProject.instance().fileName()
        if not path or self.drafts == self.kept_drafts() or not self.drafts and path != self.home:
            return                            # the last: a project that is still opening has no days yet
        self.home = path
        try:
            every = dict(json.loads(QgsSettings().value(DRAFTS, "") or "{}"))
        except (ValueError, TypeError):
            every = {}
        every.pop(path, None)
        if self.drafts:
            every[path] = self.drafts
        QgsSettings().setValue(DRAFTS, json.dumps(dict(list(every.items())[-10:])))      # the last ten projects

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
    @staticmethod
    def week_to_plan(today):
        """This week, or the next one: a week without working days left needs no plan."""
        return daysoff.week_to_plan(today)

    def this_week(self):
        self.opened = QDate.currentDate()
        self.monday = self.week_to_plan(self.opened)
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
        today = QDate.currentDate()
        if self.opened != today:              # QGIS stayed open since then: go along, unless someone looks at another week
            if self.monday == self.week_to_plan(self.opened):
                self.monday = self.week_to_plan(today)
            self.opened = today
        if self.stale and not all(self.host.when_ready(name, self.refresh) for name in ("timeline", "areas")):
            self.tell("Reading the saved weeks...")
            return
        if not self.read_ground():
            self.tell("Looking for the best circles...")
            return
        panel = self.host.tool("site_circles").panel
        if self.stale:
            self.context = panel.make_context()
            self.records, self.names, self.stale = {}, {}, False      # names: BCF name -> (name, place) in the Sites layer
            self.weekdays = {}
        days = [self.monday.addDays(n).toString("yyyy-MM-dd") for n in range(7)]
        kept = {i: c for i, c in self.cards.items() if i in self.drafts}
        self.cards = {}
        self.places = []                      # of every circle in the project, any week
        self.done = []                        # visited circles of which a later week is saved: (layer, name, place, last day)
        self.missed = []                      # the same for circles whose day has passed without a visit
        names, today = set(), QDate.currentDate()
        stops = {d: [] for d in days}
        loads = {}                            # how much of each day is taken, any week
        for layer in sc.circle_layers():
            name, text = sc.circle_info(layer)
            shape = sc.circle_shape(layer)
            day = sc.day_key(text)
            loads[day] = loads.get(day, 0) + sc.circle_cost(layer)
            if shape.isEmpty():               # its file is damaged or gone. The Schedule tab says so
                names.add(name)
                continue
            centre = shape.centroid().asPoint()
            planned = QDate.fromString(text, sc.DATE_FORMAT)
            place = (centre.y(), centre.x(), shape.boundingBox().height() / 2 * 111.32)
            visited = sc.visit_days(text, layer.customProperty("visit_logged")) if layer.customProperty("visit_status") == "Visited" else []
            if visited and week_key(max(visited)) < self.week_used and not is_check(name):
                self.done.append((layer, name, place, max(visited)))
            elif layer.customProperty("visit_status") != "Visited" and 0 < planned.daysTo(today) <= MISSED_DAYS:
                self.missed.append((layer, name, place, planned))
                self.places.append(place)
            else:
                names.add(name)
                self.places.append(place)
            if day in stops:
                known = self.records.get(layer.id())
                if known is None:
                    known = self.records[layer.id()] = sc.make_record(layer, name, text, shape, layer.crs(), self.context)
                # the day and the visit can change without anything else changing
                card = self.card(dict(known, date=text, visit=str(layer.customProperty("visit_status") or "Planned")),
                                 radius=round(place[2] * 993.5, -1))      # degrees to the north are 110.6 km here, not 111.32
                self.cards[card["id"]] = card
                stops[day].append(card)
        for i, card in kept.items():
            if card["name"] in names:         # it got a circle in another way
                self.drafts.pop(i)
                continue
            self.cards[i] = card
            if self.drafts[i] in stops:
                stops[self.drafts[i]].append(card)
        too_many = self.keep_to_limit(loads, stops)
        waiting = self.candidates(names) + self.unsolved() + self.not_visited()
        today = today.toString("yyyy-MM-dd")
        back = {c["id"]: self.restore[c["id"]] for c in waiting if self.restore.get(c["id"], "") >= today}
        if waiting:
            self.restore = {}
        if back:                              # they had a day when this project was closed
            self.cards.update((c["id"], c) for c in waiting if c["id"] in back)
            self.drafts.update(back)
            self.refresh()
            return
        if not self.restore:
            self.keep_drafts()
        waiting = sorted((c for c in waiting if c["id"] not in self.drafts), key=lambda c: (not c.get("missed"), -c["score"]))
        for c in waiting:
            self.cards[c["id"]] = c
        self.stops = stops
        self.read_weekdays(waiting + [c for each in stops.values() for c in each])
        self.draw(days, waiting)
        if too_many:
            self.tell("%s went back to the list. %s." % (counted(too_many, "suggestion"), day_rule.RULE))

    def keep_to_limit(self, loads, stops):
        """Suggestions on a day that got full meanwhile go back to the list, the smallest first. Returns how many."""
        gone = 0
        for day in set(self.drafts.values()):
            here = [i for i, d in self.drafts.items() if d == day and i in self.cards]
            here.sort(key=lambda i: (not self.cards[i].get("missed"), -self.cards[i]["score"]))
            for i in self.too_many(here, loads, day):
                self.drafts.pop(i)
                card = self.cards.pop(i)
                if day in stops:
                    stops[day].remove(card)
                gone += 1
        return gone

    def too_many(self, ids, loads, day):
        """The cards for which this day has no room. Those in front go first."""
        taken, out = dict(loads), []
        for i in ids:
            part = day_rule.cost(self.cards[i]["name"])
            if day_rule.room(taken, as_date(day), part):
                day_rule.add(taken, as_date(day), part)
            else:
                out.append(i)
        return out

    def loads(self, leave=()):
        """{day: how much of it the circles and suggestions take}, without these cards."""
        loads = sc.day_loads(leave)
        for i, day in self.drafts.items():
            if i not in leave:                # a missed verification can be a suggestion too
                loads[day] = loads.get(day, 0) + day_rule.cost(self.cards[i]["name"] if i in self.cards else "")
        return loads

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
        if is_check(record["site"]):          # it has no circle, so nothing to count inside
            card["text"] = "Verification" + ("" if record["visit"] == "Planned" else ", " + record["visit"].lower())
            card["title"] = record["site"][len(PREFIX):]
            if record["visit"] == "Planned":
                card["color"] = CHECK_COLOR
        card.update(more)
        return card

    def candidates(self, names):
        """Circles around interfered sites that no circle covers yet, those with the most interfered cells first."""
        taken = self.places + [d[2] for d in self.done]
        taken += [(*self.cards[i]["at"], self.cards[i]["radius"] / 1000.0) for i in self.drafts if i in self.cards]
        # a site can have a circle while the masterlist has it elsewhere, so ask for some more than are shown
        out = self.ground.shortlist(taken, SHOWN + 10)
        self.look_up(out)
        out = [c for c in out if c["name"] not in names][:SHOWN]
        cards = []
        for c in out:
            record = self.records.get("draft:" + c["name"])
            if record is None:
                shape = QgsGeometry.fromPolygonXY([sc.circle_ring(c["place"], c["radius"])])
                record = self.records["draft:" + c["name"]] = sc.make_record(None, c["name"], "", shape, sc.WGS, self.context)
                record["center"] = c["place"]
            cells = counted(int(c["score"]), "cell") + (" at %d sites" % c["covers"] if c["covers"] > 1 else "")
            text = "%s, %s, %d src" % (cells, c["more"], len(record["src_keys"]))
            cards.append(self.card(record, text=text, **{k: c[k] for k in ("title", "color", "score", "bcf", "at", "radius")}))
        return cards

    def unsolved(self):
        """Visited circles in which cells are still interfered, a full week or more after the visit."""
        cards = [c for c in map(self.holds, self.done) if c[0]]
        return [self.old_card("again", "visited", c) for c in sorted(cards, key=lambda c: -c[0])[:AGAIN]]

    def not_visited(self):
        """Circles that were planned and not marked Visited, the last ones first."""
        cards = sorted(self.missed, key=lambda c: -c[3].toJulianDay())[:MISSED]
        return [self.old_card("missed", "missed", c) for c in map(self.holds, cards)]

    def holds(self, circle):
        """(interfered cells in it now, at how many sites, layer, name, day)"""
        layer, name, place, day = circle
        sites = [self.ground.sites[n] for n in self.ground.inside(place[:2], place[2])]
        return int(sum(s["score"] for s in sites)), len(sites), layer, name, day

    def old_card(self, kind, word, circle):
        """A circle that is there already, as a suggestion to give it another day. Saving moves it."""
        cells, sites, layer, name, day = circle
        key_ = kind + ":" + name
        record = self.records.get(key_)
        if record is None:
            record = self.records[key_] = sc.make_record(None, name, "", sc.circle_shape(layer), layer.crs(), self.context)
            record["radius"] = (sc.circle_state(layer) or {}).get("radius") or 1500
        if is_check(name):
            text = "verification"
        else:
            text = "%s%s, %d src" % (counted(cells, "cell"), " at %d sites" % sites if sites > 1 else "", len(record["src_keys"]))
        return self.card(record, id=key_, title=name[len(PREFIX):] if is_check(name) else name, color=CHECK_COLOR if is_check(name) else SITE, score=float(cells), radius=record["radius"],
                         since="%s %s" % (word, QLocale(QLocale.Language.English).toString(day, "d MMM")), **{kind: True},
                         text=text)

    def look_up(self, cands):
        """Give them the name and the place that the Sites layer has. The masterlist only has a place."""
        new = [c["bcf"] for c in cands if c["bcf"] and c["bcf"] not in self.names]
        found = self.host.tool("site_circles").find_sites(new) if new else {}
        self.names.update({n: (sc.name_of(found[n][1]), sc.wgs_point(*found[n])) if n in found else None for n in new})
        for c in cands:
            c["place"] = QgsPointXY(c["at"][1], c["at"][0])
            c["more"] = c.get("more") or state_text(c["state"], self.week_used)
            if self.names.get(c["bcf"]):
                name, place = self.names[c["bcf"]]
                c.update(name=name, title=name, place=place, at=(place.y(), place.x()))

    def read_ground(self):
        """Every interfered site of the newest week, and the likely sources when SUGGEST_SOURCES says so. True when it is
        there. If not, the board is drawn as soon as it is."""
        weeks = self.host.history.timeline()
        radius = self.host.tool("site_circles").panel.radius.value()      # 0 = each site has the radius of its territory
        layers = [layer.id() for layer in sc.get_click_layers()]
        # most changes in the project leave this as it is, and it takes a moment
        if self.ground is not None and self.read_from[0] is weeks and self.read_from[1:] == (self.host.territory.chosen, radius, layers):
            return self.ground_ready
        self.read_from = (weeks, self.host.territory.chosen, radius, layers)
        self.records = {k: v for k, v in self.records.items() if not k.startswith("draft:")}
        self.ground = planner.Ground(self.read_pool(weeks, radius))
        self.ground_ready, self.reading = False, True
        self.first.start(self.ground.steps((), SHOWN + 10), self.ground_done)
        self.reading = False
        return self.ground_ready

    def ground_done(self, *args):
        self.ground_ready = True
        if not self.reading:
            self.refresh()

    def read_pool(self, weeks, radius):
        tool = self.host.tool("site_circles")
        finder = self.host.tool("source_finder") if SUGGEST_SOURCES else None
        rows = self.host.territory.rows(weeks[-1]["rows"])[0] if weeks else []
        rows = [r for r in rows if r["bad"]]
        radii = [max(100, radius)] * len(rows) if radius else self.host.territory.radii([r["site"] for r in rows])
        self.week_used = weeks[-1]["week"] if weeks else ""
        nowhere = [r["name"] for r in rows if r["lat"] is None]        # not in the masterlist: maybe in the Sites layer
        found = tool.find_sites(nowhere) if nowhere else {}
        out = []
        for r, reach in zip(rows, radii):
            name, at = r["name"], (r["lat"], r["lon"])
            if at[0] is None:
                if name not in found:
                    continue
                place = sc.wgs_point(*found[name])
                at = (place.y(), place.x())
            out.append({"name": name, "bcf": name, "title": name, "at": at, "score": r["bad"], "color": SITE, "state": r["state"],
                        "radius": reach})
        for s in finder.page.sources() if finder is not None else []:
            if s["rating"] in RATING:
                out.append({"name": finder.page.spot_name(s), "bcf": "", "sites": s["sites"], "place": s["place"],
                            "at": (s["place"].y(), s["place"].x()), "score": s["cells"] * RATING[s["rating"]], "color": SOURCE,
                            "title": "Source %d" % s["rank"], "more": s["rating"],
                            "radius": tool.panel.radius_for(*s["sites"])})
        return out

    # ---------- drawing ----------
    def draw(self, days, waiting):
        today = QDate.currentDate().toString("yyyy-MM-dd")
        self.week_button.setText(sc.week_of(self.monday.toString(sc.DATE_FORMAT)))
        self.fill_column(0, "", waiting)
        self.heads[0].setText("To plan (%d)" % len(waiting))
        self.heads[0].setToolTip("Circles that hold the most interfered cells and are not planned yet. Orange: missed, or visited but "
                                 "interfered in a later week. Drag one to a day")
        self.sums = {}
        for n, day in enumerate(days, 1):
            self.sums[day] = self.sum_up(self.stops[day])
            self.fill_column(n, day, self.sums[day][0])
        self.share_width()
        self.draw_heads()
        self.fit()
        drafts = len(self.drafts)
        self.save_button.setText("Save plan (%d)" % drafts)
        self.save_button.setVisible(drafts > 0)
        self.clear_button.setVisible(drafts > 0)
        again = sum(1 for c in waiting if c.get("again"))
        self.fill_button.setEnabled(len(waiting) > again and any(d >= today and daysoff.works(as_date(d)) and not day_rule.off(as_date(d)) for d in days))
        if not self.week_used:
            self.tell("Run the wedges first. The board then suggests the worst sites.")
        elif drafts:
            self.tell("Dashed cards are suggestions. Drag them to another day, then save the plan.")
        elif any(c.get("missed") for c in waiting):
            self.tell("In orange on top: %s not marked Visited. Fill the week gives them a new day first."
                      % counted(sum(1 for c in waiting if c.get("missed")), "circle"))
        elif again:
            self.tell("Suggestions come from %s. In orange: %s with interfered cells now. Drag one to a day to go again."
                      % (self.week_used, counted(again, "visited circle")))
        elif not waiting:
            self.tell("Every interfered site of %s that can be planned has a circle." % self.week_used)
        else:
            self.tell("Suggestions come from %s. Drag a card to a day, or fill the week." % self.week_used)

    def draw_heads(self):
        """The title of each day, with what it holds."""
        today = QDate.currentDate().toString("yyyy-MM-dd")
        drives, loads = self.host.tool("site_circles").panel.drives, self.loads()
        for n, (day, (stops, km, hours, keys, flags)) in enumerate(self.sums.items(), 1):
            head = self.heads[n]
            text = self.day_title(day) + (" (today)" if day == today else "")
            tip = ""
            held = drives.inside([(c["center"], c["radius"]) for c in stops]) if drives.ready() else None
            name = day_rule.off(as_date(day))
            if stops:
                text += "\n%d stop%s, %.0f km" % (len(stops), "" if len(stops) == 1 else "s", km)
                if not self.narrow:
                    text += ", %d src" % keys
                tip = "%s in the circles. About %.1f hours of driving between them. Click to play the route" % (counted(keys, "source"), hours)
                if day >= today and not flags:
                    tip = "%s.\n%s" % (day_rule.left(loads, as_date(day)).capitalize(), tip)
            else:
                text += "\n" + (name if name else "past" if day < today else "free")
            if name:
                tip = "\n".join(filter(None, ("Day off: nothing is planned here. Days off changes that" if name == "Day off" else
                                              "%s, a day off. Days off changes that" % name, tip)))
                if stops:
                    text += "\n" + name.lower() if name == "Day off" else "\n" + name
            if held and held[0]:
                text += "\n+ %s inside" % km_text(held[0])
                tip += ("\nInside the circles are %s of public road, without driveways and farm tracks. Driving each once takes about "
                        "%s, without traffic" % (km_text(held[0]), hours_text(held[1])))
            head.setText(text)
            head.setToolTip("More than a full day: " + ", ".join(flags) + "\n" + tip if flags else tip)
            head.setStyleSheet("color: #ff7043; font-weight: bold;" if flags or name and any(c["visit"] != "Visited" for c in stops)
                               else "color: %s;" % ("#8da2c0" if self.dark else "#5d6f86") if name
                               else "font-weight: bold;" if day == today else "")

    def show_roads(self):
        """The km of road inside the circles are there."""
        if self.isVisible() and not self.busy and not self.stale:
            self.draw_heads()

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
            quiet = self.quiet_on(c, day)
            c["warn"] = quiet or c.get("since", "")
            item.setToolTip("%s\n%s" % (c["name"], c["text"]) + ("\nIn the saved weeks this site was usually " + quiet
                            + ". Another day has a better chance to find the source" if quiet else "")
                            + ("\n%s, interfered in %s. Fill the week leaves it out. A new visit keeps the earlier one for Proof of fix"
                               % (c["since"][0].upper() + c["since"][1:], self.week_used) if c.get("again") else "")
                            + ("\nIt was planned and not marked Visited. Were you there? Then mark it on the Visits page"
                               if c.get("missed") else ""))
            column.addItem(item)

    @staticmethod
    def sum_up(stops, ask=True):
        if not stops:
            return [], 0.0, 0.0, 0, []
        ordered, km, hours = sc.plan_day(stops, ask)
        keys, info = sc.day_summary(ordered)
        return ordered, km, hours, len(keys), sc.limit_flags(ordered, len(keys), km, hours)

    # ---------- planning ----------
    def fill_week(self, *args):
        if self.stale:                        # another project was opened a moment ago, and the lists still show the old one
            self.refresh()
        today = QDate.currentDate().toString("yyyy-MM-dd")
        days = {c.day: self.stops[c.day] for c in self.columns[1:] if c.day >= today and daysoff.works(as_date(c.day)) and not day_rule.off(as_date(c.day))}
        waiting = [self.cards.get(self.columns[0].item(i).data(KEY)) for i in range(self.columns[0].count())]
        # "again": its source may be known and waiting for the owner. Verifications are chosen by people only
        waiting = [c for c in waiting if c is not None and not c.get("again") and not is_check(c["name"])]
        fits = lambda stops: not self.sum_up(stops, False)[4]
        plan = planner.spread([c for c in waiting if c.get("missed")], days, fits)         # these were chosen before
        more = planner.spread([c for c in waiting if not c.get("missed")], {d: days[d] + plan[d] for d in days}, fits)
        plan = {d: plan[d] + more[d] for d in days}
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
            self.tell("The days that are left are full. Plan the rest in the next week." if days else
                      "No working day is left in this week. Plan the next one.")

    def move(self, ids, day):
        """Cards were dropped on a day, or on the list for an empty day."""
        cards = [self.cards[i] for i in ids if i in self.cards]
        cards = [c for c in cards if c["draft"] or not sip.isdeleted(c["layer"])]      # its circle was removed a moment ago
        full = ""
        if day:
            date = QDate.fromString(day, "yyyy-MM-dd")
            # what is on that day already, and visits that were on that day, always go
            free = [c for c in cards if self.day_of(c) == day or not c["draft"] and sc.is_record(c["layer"], date)]
            coming = [c for c in cards if c not in free]
            loads = self.loads([c["id"] for c in cards])
            for c in free:
                day_rule.add(loads, date, day_rule.cost(c["name"]))
            stay = self.too_many([c["id"] for c in coming], loads, day)
            if stay:
                cards = [c for c in cards if c["id"] not in stay]
                for c in coming:
                    if c["id"] not in stay:
                        day_rule.add(loads, date, day_rule.cost(c["name"]))
                part = day_rule.cost(self.cards[stay[0]]["name"])
                full = "%s %s has room.%s" % (
                    day_rule.why_not(loads, date), day_rule.title(day_rule.next_with_room(loads, date, part)),
                    " %s stayed." % counted(len(stay), "card") if len(coming) > len(stay) else "")
        fixed = [c["layer"] for c in cards if not c["draft"]]
        done = [c for c in cards if not c["draft"] and c["visit"] == "Visited"]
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
            if done and QDate.fromString(day, "yyyy-MM-dd") > QDate.currentDate():
                note = "Planned another visit for %s. The earlier one is kept for Proof of fix." % (
                    done[0]["title"] if len(done) == 1 else counted(len(done), "circle"))
        elif fixed:
            note = "Saved circles stay in the schedule. Delete them on the Visits page."
        self.refresh()
        if full or note:
            self.tell(" ".join(filter(None, (full, note))))

    def day_of(self, card):
        return self.drafts.get(card["id"], "") if card["draft"] else sc.day_key(card["date"])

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
        saved, failed, self.busy = 0, False, True
        loads = sc.day_loads()
        try:
            with panel.several(), sc.QuietMap():
                for i, day in sorted(self.drafts.items(), key=lambda d: d[1]):
                    c = self.cards.get(i)
                    part = day_rule.cost(c["name"]) if c is not None else day_rule.TRACK
                    if not day_rule.room(loads, as_date(day), part):
                        continue              # it got full meanwhile: refresh() puts the card back in the list
                    if c is None or not panel.make_circle(
                            c["name"], c["center"], QDate.fromString(day, "yyyy-MM-dd"), c["radius"], bool(c.get("again"))):
                        failed = True         # make_circle has said why
                        break
                    self.drafts.pop(i, None)
                    day_rule.add(loads, as_date(day), part)
                    saved += 1
                    QApplication.processEvents(QEventLoop.ProcessEventsFlag.ExcludeUserInputEvents)    # they appear one by one
        finally:
            self.busy = False
        panel.sched_dirty = True
        self.refresh()
        self.host.refresh_site()
        text = "%s added to the schedule. Save the project to keep %s." % (counted(saved, "circle"), "it" if saved == 1 else "them")
        if failed:
            text = "Not everything could be saved. " + (text if saved else "The suggestions are still here.")
        self.tell(text)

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

    # ---------- days off ----------
    def list_days_off(self):
        """The days of the week that is shown, with a tick for each day off."""
        menu = self.off_menu
        menu.clear()
        for column in self.columns[1:]:
            if column.day:
                name = day_rule.off(as_date(column.day))
                act = menu.addAction(self.day_title(column.day) + (": " + name if name and name != "Day off" else ""))
                act.setCheckable(True)
                act.setChecked(bool(name))
                act.triggered.connect(lambda on, d=column.day: self.set_off([as_date(d)], on))
        menu.addSeparator()
        menu.addAction("Several days...", self.ask_leave)
        week, names = menu.addMenu("My working days"), QLocale(QLocale.Language.English)
        for n in range(1, 8):
            act = week.addAction(names.dayName(n))
            act.setCheckable(True)
            act.setChecked(n in daysoff.working_days())
            act.triggered.connect(lambda on, d=n: self.set_week(d, on))

    def set_week(self, day, on):
        """One day of the week is worked or not. What is planned stays where it is."""
        days = daysoff.working_days() ^ {day}
        if not days:
            self.tell("One working day has to stay.")
            return
        daysoff.set_working_days(days)
        self.refresh()
        names = QLocale(QLocale.Language.English)
        self.tell("Your working days: %s." % ", ".join(names.dayName(d) for d in sorted(days)))

    def ask_leave(self):
        """The first and the last day of a leave."""
        dialog = dress(QDialog(self.host.iface.mainWindow()))
        dialog.setWindowTitle("Days off")
        form = QFormLayout(dialog)
        first = max(QDate.currentDate(), self.monday)
        ends = QDateEdit(first), QDateEdit(first.addDays(4))
        for label, box in zip(("First day off", "Last day off"), ends):
            box.setCalendarPopup(True)
            box.setDisplayFormat(sc.DATE_FORMAT)
            form.addRow(label, box)
        ends[0].dateChanged.connect(lambda d: ends[1].setMinimumDate(d))
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        buttons.accepted.connect(dialog.accept)
        buttons.rejected.connect(dialog.reject)
        form.addRow(buttons)
        if dialog.exec() == QDialog.DialogCode.Accepted:
            start, days = ends[0].date(), min(366, ends[0].date().daysTo(ends[1].date()) + 1)
            self.set_off([start.addDays(n) for n in range(days)], True)
        dialog.deleteLater()

    def set_off(self, dates, on):
        """Mark days as off, or as worked. What is planned on them can move to the next days with room."""
        daysoff.set_off(dates, on)
        moved, names = 0, {day_rule.iso(d) for d in dates}
        if on:
            for i in [i for i, d in self.drafts.items() if d in names]:
                self.drafts.pop(i)
            layers = [layer for layer in sc.circle_layers() if sc.day_key(sc.circle_info(layer)[1]) in names
                      and layer.customProperty("visit_status") != "Visited" and sc.circle_day(layer) >= QDate.currentDate()]
            if layers and QMessageBox.question(
                    self.host.iface.mainWindow(), "Days off",
                    "%s planned on %s.\n\nMove %s to the next days with room?" % (
                        counted(len(layers), "stop is", "stops are"), "that day" if len(dates) == 1 else "those days",
                        "it" if len(layers) == 1 else "them"),
                    QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No) == QMessageBox.StandardButton.Yes:
                loads, panel, self.busy = sc.day_loads([layer.id() for layer in layers]), self.host.tool("site_circles").panel, True
                try:
                    for day, some in day_rule.share_out(sorted(layers, key=lambda x: sc.day_key(sc.circle_info(x)[1])),
                                                        dates[0], loads, sc.circle_cost):
                        panel.move_circles(some, day)
                        moved += len(some)
                finally:
                    self.busy = False
                if panel.tabs.currentIndex() == 2:
                    panel.refresh_schedule()
                self.host.refresh_site()
        self.refresh()
        what = self.day_title(day_rule.iso(dates[0])) if len(dates) == 1 else counted(len(dates), "day")
        self.tell("%s: %s.%s" % (what, "off" if on else "working day" + ("" if len(dates) == 1 else "s"),
                                 " %s moved. Save the project to keep this." % counted(moved, "stop") if moved else ""))

    def day_menu(self, day, where):
        if not day:
            return
        menu, name = QMenu(self), day_rule.off(as_date(day))
        copy = menu.addAction("Copy the day plan", lambda: self.copy_day(day))
        edit = menu.addAction("Edit the day plan...", lambda: self.copy_day(day, True))
        pictures = menu.addAction("Copy the pictures of the day", lambda: self.copy_pictures(day))
        for a in (copy, edit, pictures):
            a.setEnabled(any(not c["draft"] for c in self.stops.get(day, [])))
        menu.addAction("Make it a working day" if name else "Day off", lambda: self.set_off([as_date(day)], not name))
        menu.exec(where)

    def copy_day(self, day, edit=False):
        """The saved stops of a day as text for the drive test engineer."""
        stops = [c for c in self.stops[day] if not c["draft"]]
        panel = self.host.tool("site_circles").panel
        text = panel.edit_plan(as_date(day).toString(sc.DATE_FORMAT), stops) if edit else panel.copy_plan(
            as_date(day).toString(sc.DATE_FORMAT), stops, self.tell)
        if not text:
            return
        self.tell(text + (" The dashed cards are not in it, save the plan first." if len(stops) < len(self.stops[day]) else ""))

    def copy_pictures(self, day):
        stops = [c for c in self.stops[day] if not c["draft"]]
        self.host.tool("site_circles").panel.make_pictures(as_date(day).toString(sc.DATE_FORMAT), stops, self.tell)

    def show_day(self, day):
        stops = self.sum_up(self.stops.get(day, []))[0] if day else []
        if not stops:
            return
        self.host.tool("site_circles").panel.drives.play(
            self.day_title(day), [c["center"] for c in stops], self.tell)
