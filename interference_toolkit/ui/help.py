"""The Help page of the side panel: short steps for the page someone comes from, a search, and links that show the button."""
import datetime
import html
import os
import platform
import re

from qgis.core import Qgis, QgsApplication, QgsSettings
from qgis.PyQt.QtCore import QEvent, QPoint, QRect, QRectF, Qt, QTimer, QUrl, QVariantAnimation
from qgis.PyQt.QtGui import QColor, QDesktopServices, QPainter, QPen
from qgis.PyQt.QtWidgets import QApplication, QCheckBox, QComboBox, QHBoxLayout, QLabel, QLineEdit, QPushButton, QVBoxLayout, QWidget

from . import guide, motion, rich, updates
from .help_text import AUTHOR, CONTACT, TOPICS
from .next_step import NextStep
from .theme import is_dark_theme
from .widgets import compact

PAGE = "help"
ERROR = "InterferenceToolkit/last_error"
CHECK = "Check for updates"
WIDE = 320                       # of a picture. The files have twice this size, scripts/guide.py makes them
SITES, WEDGES, LOCATE, WEEKS, SEARCH = "site_circles", "cells_interfered_wedge", "source_finder", "week_memory", "search_group"

# name in the text -> (where it is, how to get its widgets from the tool). "panel" is the top of the side panel.
TARGETS = {
    "territory": ("panel", lambda p: p.territory_buttons.buttons()),
    "places": ("panel", lambda p: [p.province, p.town]),
    "next": ("panel", lambda p: [p.hints.itemAt(0).widget()]),
    "settings": ("help", lambda h: h.settings_shown()),
    "setup": (SITES, lambda t: open_setup(t.panel)),
    "date": (SITES, lambda t: [t.panel.date_edit, t.panel.radius]),
    "add": (SITES, lambda t: [t.panel.btn_add]),
    "inside": (SITES, lambda t: [t.panel.btn_sel]),
    "verify": (SITES, lambda t: [t.panel.btn_check]),
    "new_sources": (SITES, lambda t: [open_setup(t.panel), t.panel.btn_sources][1:]),
    "list": (SITES, lambda t: [t.panel.btn_list]),
    "week": (SITES, lambda t: [t.panel.btn_week]),
    "tabs": (SITES, lambda t: [t.panel.tabs.tabBar()]),
    "schedule": (SITES, lambda t: tab(t.panel.tabs, 2, t.panel.tabs.tabBar())),
    "visit": (SITES, lambda t: tab(t.panel.tabs, 2, t.panel.visit_btn)),
    "edit": (SITES, lambda t: tab(t.panel.tabs, 2, t.panel.edit_btn)),
    "route": (SITES, lambda t: tab(t.panel.tabs, 2, t.panel.route_btn)),
    "wedges": (WEDGES, lambda t: [t.page.open_button]),
    "wedge_list": (WEDGES, lambda t: [t.page.tree]),
    "wedge_plan": (WEDGES, lambda t: [t.page.plan_button]),
    "files": ("window", lambda w: [w.c_weekly, w.c_master, w.c_sources, w.c_out]),
    "run": ("window", lambda w: [w.btn_run]),
    "more": ("window", lambda w: [w.btn_more]),
    "locate": (LOCATE, lambda t: [t.page.tree]),
    "source_plan": (LOCATE, lambda t: [t.page.plan_button]),
    "slider": (WEEKS, lambda t: tab(t.page.tabs, 0, t.page.slider_box)),
    "older": (WEEKS, lambda t: tab(t.page.tabs, 0, t.page.add_button)),
    "remove_week": (WEEKS, lambda t: tab(t.page.tabs, 0, t.page.remove_button)),
    "proof": (WEEKS, lambda t: tab(t.page.tabs, 1, t.page.tabs.tabBar())),
    "group": (SEARCH, lambda t: [t.page.group_box]),
    "terms": (SEARCH, lambda t: [t.page.text_box]),
    "only": (SEARCH, lambda t: [t.page.only_button]),
    "fill": ("board", lambda b: [b.fill_button]),
    "days_off": ("board", lambda b: [b.off_button]),
    "save_plan": ("board", lambda b: [b.save_button]),
}


# topic -> where the full guide goes on with it. "" is the top of a page.
GUIDE = {
    "start": ("getting-started", ""),
    WEDGES: ("tools", "cells-interfered-wedge-ctrlaltw"),
    LOCATE: ("tools", "source-finder-ctrlaltl"),
    SITES: ("tools", "site-circles-ctrlaltd"),
    "week_plan": ("tools", "plan-my-week-ctrlaltb"),
    WEEKS: ("tools", "week-memory-ctrlaltk"),
    SEARCH: ("tools", "search-group-ctrlaltf"),
    "trouble": ("troubleshooting", ""),
    "about": ("getting-started", ""),
}


def tab(tabs, index, widget):
    tabs.setCurrentIndex(index)
    return [widget]


def open_setup(panel):
    panel.setup_box.setCollapsed(False)
    return [panel.setup_box]


def find(words, topics=TOPICS):
    """[(topic, question)] that have all the words, the ones with the words in the question first."""
    words = [w for w in re.findall(r"\w+", words.lower()) if w]
    out = []
    for topic in topics:
        for question in topic[2]:
            title, body = question[0].lower(), " ".join((topic[1], question[1]) + tuple(question[2])).lower()
            if words and all(w in title or w in body for w in words):
                out.append((-sum(w in title for w in words), len(out), topic, question))
    return [(topic, question) for _, _, topic, question in sorted(out, key=lambda x: x[:2])]


def error_place(text):
    """'KeyError in plugin.py:12 start > ui/panel.py:40 go' from a Python error in the log, or '' when it is not one of
    this plugin. The message of the error is left out, because it can hold a site name or a path."""
    steps = re.findall(r'File ".*?[\\/]interference_toolkit[\\/](.+?)", line (\d+), in (\S+)', text)
    kinds = re.findall(r"^([A-Za-z_][\w.]*)(?:: |:?$)", text[text.rfind('File "'):], re.M)
    if not steps or not kinds:
        return ""
    return "%s in %s" % (kinds[0], " > ".join("%s:%s %s" % (f.replace("\\", "/"), n, name) for f, n, name in steps[-4:]))


def to_html(text):
    text = html.escape(text.replace("CONTACT", CONTACT), quote=False)
    text = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", text)
    return re.sub(r"\[(.+?)\]\((\w+:\w+)\)", r'<a href="\2">\1</a>', text)


def answer_html(question):
    steps = [to_html(line) for line in question[2] if not line.startswith("- ")]
    notes = [to_html(line[2:]) for line in question[2] if line.startswith("- ")]
    out = "<p>%s</p>" % steps[0] if len(steps) == 1 else rich.rows(steps, True) if steps else ""
    return out + ("<p>%s</p>" % notes[0] if len(notes) == 1 else rich.rows(notes, False) if notes else "")


def question_html(question, above=""):
    out = '<p class="top">%s</p>' % html.escape(above) if above else ""
    return out + "<h3>%s</h3>%s" % (html.escape(question[0]), answer_html(question))


class Ring(QWidget):
    """An orange ring around widgets, for a few seconds. Clicks go through it."""

    def __init__(self, over, widgets):
        super().__init__(over)
        self.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.over, self.widgets, self.t = over, widgets, 0.0
        self.follow()
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(4000)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self.step)
        self.anim.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self.anim.start()

    def follow(self):
        """Around the widgets, also when the panel gets another size or scrolls."""
        area = QRect()
        for w in self.widgets:
            if w.isVisible():
                area = area.united(QRect(w.mapTo(self.over, QPoint(0, 0)), w.size()))
        area = area.adjusted(-4, -4, 4, 4).intersected(self.over.rect()) if not area.isNull() else area
        if area != self.geometry():
            self.setGeometry(area)

    def step(self, t):
        try:
            self.follow()
        except RuntimeError:                  # the widget is gone
            self.hide()
            return
        self.t = t
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        beat = abs((self.t * 8) % 2 - 1) if motion.enabled() else 1.0
        color = QColor("#fb8c00")
        color.setAlphaF(min(1.0, (1 - self.t) * 6) * (0.45 + 0.55 * beat))
        p.setPen(QPen(color, 3))
        p.drawRoundedRect(QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5), 9, 9)


class HelpPage(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.came_from = ""                   # the page to go back to
        self.waits = ""                       # the site whose card is hidden meanwhile
        self.led_to = ""                      # the page that a link has opened
        self.at = (0, 0)                      # how far the panel and the text were scrolled then
        self.settle = QTimer(self)            # scrolls back when the page has its height again
        self.settle.setSingleShot(True)
        self.settle.timeout.connect(self.scroll_back)
        self.fit, self.wide = QTimer(self), WIDE             # the picture gets the width that is there
        self.fit.setSingleShot(True)
        self.fit.setInterval(150)
        self.fit.timeout.connect(self.fit_picture)
        self.dark = None
        self.ring = self.where = None
        self.later = QTimer(self)             # the ring waits until the page has moved in and has its new size
        self.later.setSingleShot(True)
        self.later.timeout.connect(self.put_ring)
        self.setObjectName("win")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        title = QLabel("Help")
        title.setObjectName("title")
        self.full = QPushButton("Full guide")
        self.full.setToolTip("Everything about this, with pictures, in a window of its own")
        self.full.clicked.connect(lambda checked=False: self.open_guide(*GUIDE[self.topic.currentData()]))
        self.window_guide = None              # made when someone first opens it
        self.back = QPushButton()
        self.back.clicked.connect(self.go_back)
        head = QHBoxLayout()
        head.addWidget(title, 1)
        head.addWidget(self.full)
        head.addWidget(self.back)
        self.topic = compact(QComboBox())
        for key, name, _ in TOPICS:
            self.topic.addItem(name, key)
        self.topic.setToolTip("Choose what the help is about")
        self.topic.setAccessibleName("Help topic")
        self.topic.currentIndexChanged.connect(self.topic_chosen)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search the help, such as: radius")
        self.search.setAccessibleName("Search the help")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.fill)
        self.text = rich.Text()
        self.opened = set()                   # the problems whose answer is open
        self.text.setMinimumHeight(120)
        self.text.anchorClicked.connect(self.link)
        QgsApplication.messageLog().messageReceived.connect(self.logged)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(9, 9, 9, 9)
        lay.setSpacing(8)
        lay.addLayout(head)
        lay.addWidget(self.topic)
        lay.addWidget(self.search)
        lay.addWidget(self.settings_box())
        lay.addWidget(self.text, 1)

    # ---------- the settings, on the About page ----------
    def settings_box(self):
        self.settings, self.switches = QWidget(), {}
        lay = QVBoxLayout(self.settings)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(1)
        for name, line, on, change in (
                ("Animations", "Movement on the map and in the side panel", motion.enabled(), motion.set_enabled),
                ("Next-step hints", "The green line that says what to do next", NextStep.wanted(), self.host.next_step.set_wanted),
                ("Pre-releases", "Also tell me about versions to try before their release", updates.trials_wanted(), self.host.trials_chosen)):
            switch, about = QCheckBox(name), QLabel(line)
            switch.setChecked(on)
            switch.setToolTip(line)
            switch.toggled.connect(change)
            about.setObjectName("tag")
            about.setWordWrap(True)
            about.setIndent(22)
            lay.addWidget(switch)
            lay.addWidget(about)
            self.switches[name] = switch
        self.update_button, self.update_line = QPushButton(CHECK), QLabel()
        self.update_button.setToolTip("Ask GitHub for the newest version. It also looks by itself every few hours")
        self.update_button.clicked.connect(self.check_update)
        self.update_line.setObjectName("tag")
        self.update_line.setWordWrap(True)
        self.update_line.hide()
        self.newest = ""
        lay.addSpacing(6)
        lay.addWidget(self.update_button)
        lay.addWidget(self.update_line)
        self.settings.hide()
        return self.settings

    def check_update(self, *args):
        """Asks for a newer version, and always says something. When there is one, the button leads to it."""
        if self.newest:
            QDesktopServices.openUrl(QUrl(updates.download_page(self.newest)))
            return
        self.update_button.setEnabled(False)
        self.say_update("Looking...")
        from ..plugin import version
        updates.ask(version(), self.update_answer)

    def update_answer(self, newest, problem):
        from ..plugin import version
        now = version()
        self.update_button.setEnabled(True)
        self.newest = newest
        self.update_button.setText("Download " + newest if newest else CHECK)
        if newest:
            self.say_update("%s is there, you have %s." % (newest, now))
        elif problem:
            self.say_update(problem)
        elif "-" in now and not updates.trials_wanted():
            self.say_update("No newer release. You have %s. Tick Pre-releases to hear of the next one to try." % now)
        else:
            self.say_update("You have the newest version, %s." % now)

    def say_update(self, line):
        self.update_line.setText(line)
        self.update_line.show()

    def forget_update(self):
        """Pre-releases was switched, so the last answer may be wrong."""
        self.newest = ""
        self.update_button.setText(CHECK)
        self.update_line.hide()

    def settings_shown(self):
        self.open("about")
        return [self.settings]

    # ---------- coming and going ----------
    def open(self, topic=""):
        """Show the help about a topic. Without one, it is where someone was reading."""
        panel = self.host.panel
        if panel.current() not in (PAGE, None):
            self.came_from = panel.current()
        name = panel.pages[self.came_from][1].text() if self.came_from in panel.pages else ""
        self.back.setText("Back to %s" % name)
        self.back.setVisible(bool(name))
        self.led_to = ""
        if topic:
            self.at = (0, 0)
            self.search.clear()
            self.topic.setCurrentIndex(max(0, self.topic.findData(topic)))
            self.fill()
        panel.open(PAGE)
        self.scroll_back()
        self.settle.start(30)

    def bars(self):
        return self.host.panel.scroll.verticalScrollBar(), self.text.verticalScrollBar()

    def scroll_back(self):
        for bar, value in zip(self.bars(), self.at):
            bar.setValue(value)

    def toggle(self, *args):
        """The Help button: help for the page that is open, and back again. After a link it goes on with the same text."""
        page = self.host.panel.current()
        if page == PAGE and self.isVisible():
            self.go_back()
        else:
            self.open("" if page == self.led_to else page or "start")

    def showEvent(self, event):
        """The site card would push the help down, so it waits."""
        card = self.host.card
        self.waits = card.bcf if card is not None and card.isVisible() else ""
        if self.waits:
            card.hide()
        super().showEvent(event)

    def hideEvent(self, event):
        card = self.host.card
        if self.waits and card is not None and card.bcf == self.waits:
            card.show()
        self.waits = ""
        super().hideEvent(event)

    def go_back(self, *args):
        panel = self.host.panel
        panel.go(self.came_from if self.came_from in panel.pages else next(iter(panel.pages)))

    # ---------- the text ----------
    def topic_chosen(self, *args):
        self.search.clear()
        self.fill()

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.StyleChange and self.dark is not None and is_dark_theme() != self.dark:
            self.fill()

    def fill(self, *args):
        self.dark = is_dark_theme()
        self.text.document().setDefaultStyleSheet(rich.css(self.dark))
        self.text.still()
        rich.register(self.text.document(), self.dark, self.devicePixelRatioF())
        words = self.search.text().strip()
        self.settings.setVisible(not words and self.topic.currentData() == "about")
        if words:
            found = find(words)
            more = guide.Guide.get().find(words)[:8]
            body = "".join(question_html(q, topic[1]) for topic, q in found)
            if more:
                body += "<h3>In the full guide</h3>" + rich.rows(['<a href="guide:%s#%s">%s</a>' % (p[0], p[1], html.escape(guide.name_of(p))) for p in more], False)
            body = body or (
                "<p>Nothing about <b>%s</b>. Try one word, such as <i>circle</i>, <i>date</i> or <i>empty</i>, "
                "or choose <b>Something is wrong</b> above.</p>" % html.escape(words))
        else:
            key, questions = self.topic.currentData(), TOPICS[max(0, self.topic.currentIndex())][2]
            if key == "trouble":              # many, so they open with a click
                body = "<p>Click what you see.</p>" + "".join(
                    rich.fold("q%d" % i, html.escape(q[0]), answer_html(q), self.dark, i in self.opened) for i, q in enumerate(questions))
            else:
                body = "".join(question_html(q) for q in questions)
            body = self.picture(key) + body
            if key == "about":
                body = self.about() + body
            if key == "start":
                body = "<p>Click a green word, and the plugin shows you where it is.</p>" + body
        self.text.setHtml(body)               # this also goes back to the top

    def picture(self, key):
        """The moving picture of a page, sharp on every screen."""
        name, self.wide = "help:%s" % key, self.picture_width()
        wide = self.wide
        image = self.text.moving(name, os.path.join(guide.FOLDER, "%s%s.gif" % ("route" if key == SITES else key, "-dark" if self.dark else "")), round(wide * self.devicePixelRatioF()))
        if image.isNull():
            return ""
        self.text.document().addResource(2, QUrl(name), image)      # 2 = a picture
        high = round(image.height() * wide / image.width())
        credit = '<p class="top" style="margin-top: 0">Made-up sites. Roads: OpenStreetMap contributors</p>' if key in (SITES, LOCATE) else ""
        return '<p style="margin-top: 8px"><img src="%s" width="%d" height="%d"></p>%s' % (name, wide, high, credit)

    def picture_width(self):
        """Room for the scroll bar is kept free, on Windows it is wider. Otherwise the page also scrolls sideways."""
        text = self.text
        room = text.width() - 2 * text.frameWidth() - text.verticalScrollBar().sizeHint().width() - 2 * round(text.document().documentMargin())
        return min(WIDE, room) if text.isVisible() and room > 200 else WIDE

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit.start()

    def fit_picture(self):
        if self.text.movies and self.text.isVisible() and self.picture_width() != self.wide:
            at = self.text.verticalScrollBar().value()
            self.fill()
            self.text.verticalScrollBar().setValue(at)

    def about(self):
        from ..plugin import NAME, news, version
        return "<h3>%s %s</h3><p>One plugin for the interference team's QGIS tools.</p><p class='top'>By %s</p><h3>What is new</h3>%s" % (
            NAME, version(), AUTHOR, rich.rows([html.escape(line) for line in news()], False))

    # ---------- the last error ----------
    def logged(self, *args):
        """Everything that QGIS writes in its log comes by here, so this must be quick."""
        if len(args) < 2 or "interference_toolkit" not in str(args[0]):
            return
        place = error_place(str(args[0]))
        if place:
            from ..plugin import version
            QgsSettings().setValue(ERROR, "%s, version %s: %s" % (
                datetime.datetime.now().strftime("%Y-%m-%d %H:%M"), version(), place))

    def close_down(self):
        self.later.stop()
        self.settle.stop()
        self.fit.stop()
        self.text.still()
        if self.window_guide is not None:
            self.window_guide.close_down()
            self.window_guide = None
        try:
            QgsApplication.messageLog().messageReceived.disconnect(self.logged)
        except (TypeError, RuntimeError):
            pass

    # ---------- links ----------
    def link(self, url):
        kind, _, name = url.toString().partition(":")
        if kind == "show":
            self.show_target(name)
        elif kind == "fold":
            at = self.text.verticalScrollBar().value()
            self.opened ^= {int(name[1:])}
            self.fill()
            self.text.verticalScrollBar().setValue(at)
        elif kind == "guide":
            page, _, part = name.partition("#")
            self.open_guide(page, part)
        elif kind == "copy":
            QApplication.clipboard().setText(self.details())
            self.host.iface.messageBar().pushSuccess("Help", "Copied. Paste it in your message with Ctrl+V.")

    def open_guide(self, page="getting-started", part=""):
        """The full guide, in its window."""
        if self.window_guide is None:
            self.window_guide = guide.GuideWindow(self.host.iface.mainWindow())
        window = self.window_guide
        window.setWindowState(window.windowState() & ~Qt.WindowState.WindowMinimized)
        window.show()
        window.raise_()
        window.activateWindow()
        window.go(page, part)

    def details(self):
        from ..plugin import NAME, version
        names = [t for t in ("site_circles", "search_group", WEDGES, LOCATE, WEEKS, "week_plan") if self.host.tool(t) is None]
        return "%s %s\nQGIS %s\n%s%s\nLast error: %s" % (
            NAME, version(), Qgis.QGIS_VERSION, platform.platform(), "\nCould not start: " + ", ".join(names) if names else "",
            QgsSettings().value(ERROR, "") or "none")

    def show_target(self, name):
        """Go to where the button is, and put a ring around it."""
        place, get = TARGETS[name]
        panel, over = self.host.panel, self.host.panel.body
        self.at = tuple(bar.value() for bar in self.bars())
        if place == "panel":
            tool = panel
            if name != "territory" and name != "places" and not panel.hints.itemAt(0).widget().isVisible():
                self.host.iface.messageBar().pushInfo("Help", "The green line is off. Switch on Next-step hints on the About page of this help.")
                return
        elif place == "help":
            tool = over = self
        elif place == "window":
            tool = self.host.tool(WEDGES)
            if tool is not None:
                tool.show()
                tool = over = tool.window
        elif place == "board":
            tool = self.host.tool("week_plan")
            if tool is not None:
                tool.open()
                tool = tool.board
                over = tool.body
        else:
            tool = self.host.tool(place)
            if tool is not None:
                panel.open(place)
                self.led_to = place
        if tool is None:
            self.host.iface.messageBar().pushWarning("Help", "This part of the plugin could not start.")
            return
        self.where = (over, place, get(tool))
        self.later.start(300 if motion.enabled() else 60)

    def put_ring(self):
        over, place, widgets = self.where
        try:
            seen = [w for w in widgets if w.isVisible()]
            panel = self.host.panel
            if panel is None:                 # the plugin was switched off meanwhile
                return
            if not seen and place in panel.pages:     # such as a button that comes only after a run
                seen = [panel.pages[place][1]]
            if not seen:
                return
            if panel.scroll.widget().isAncestorOf(seen[0]):
                panel.scroll.ensureWidgetVisible(seen[0], 10, 30)
        except RuntimeError:                  # a widget is gone
            return
        try:
            self.ring.hide()                  # one ring at a time
            self.ring.deleteLater()
        except (AttributeError, RuntimeError):
            pass                              # none yet, or its time was over
        self.ring = Ring(over, seen)
