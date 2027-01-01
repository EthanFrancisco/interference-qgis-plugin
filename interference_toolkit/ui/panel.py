"""The toolkit's one side panel: a switcher on top and a page for each tool."""
from qgis.core import QgsSettings
from qgis.PyQt.QtCore import QEasingCurve, QSize, Qt, QTimer, QVariantAnimation
from qgis.PyQt.QtGui import QPainter
from qgis.PyQt.QtWidgets import (QButtonGroup, QComboBox, QDockWidget, QFrame, QHBoxLayout, QLabel, QPushButton, QScrollArea, QSizePolicy, QStackedWidget,
                                 QVBoxLayout, QWidget)
from qgis.utils import iface

from ..turns import goes_first
from . import motion
from .theme import is_dark_theme, panel_style
from .widgets import FlowLine

LAST_PAGE = "InterferenceToolkit/page"


class Slide(QWidget):
    """Pictures of the old and the new page, moving sideways over the real one."""

    def __init__(self, parent, old, new, forward):
        super().__init__(parent)
        self.old, self.new, self.side, self.t = old, new, 1 if forward else -1, 0.0
        self.setGeometry(parent.rect())
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(240)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self.move_to)
        self.anim.finished.connect(self.deleteLater)
        self.show()
        self.raise_()
        self.anim.start()

    def move_to(self, t):
        self.t = t
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        w = self.width() * self.side
        p.drawPixmap(int(-w * self.t), 0, self.old)
        p.drawPixmap(int(w * (1 - self.t)), 0, self.new)


class PageScroll(QScrollArea):
    """Scrolls up and down only, and asks for very little height."""

    def __init__(self):
        super().__init__()
        self.setObjectName("pages")
        self.setWidgetResizable(True)
        self.setFrameShape(QFrame.Shape.NoFrame)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def minimumSizeHint(self):
        width = self.widget().minimumSizeHint().width() if self.widget() is not None else 0
        return QSize(width + self.verticalScrollBar().sizeHint().width(), 90)


class Stack(QStackedWidget):
    """As high as the highest page, but not for the help: its text scrolls by itself, and two scroll bars are one too many."""
    help = None

    def minimumSizeHint(self):
        size = super().minimumSizeHint()
        if self.help is not None and self.currentWidget() is self.help:
            size.setHeight(self.help.minimumSizeHint().height())
        return size


class PlaceBox(QComboBox):
    """A list of places that starts with All. It never makes the panel wider, and scrolling over it changes nothing."""

    def __init__(self, everything):
        super().__init__()
        self.everything, self.names = everything, None
        self.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Fixed)
        self.setMinimumWidth(90)
        self.setMaxVisibleItems(18)

    def fill(self, names, chosen, tip):
        if names != self.names:
            self.names = names
            self.clear()
            self.addItem(self.everything, "")
            for name in names:
                self.addItem(name, name)
        self.setCurrentIndex(max(0, self.findData(chosen)))
        self.setEnabled(bool(names))
        self.setToolTip(tip)

    def wheelEvent(self, event):
        event.ignore()


class ToolkitPanel(QDockWidget):
    def __init__(self, docks):
        super().__init__("Interference Toolkit", iface.mainWindow())
        self.setObjectName("InterferenceToolkitPanel")
        self.docks = docks
        self.pages = {}                       # key -> (page, button)
        self.help = ()                        # (key, page, button)
        self.dark = None
        self.loading = True                   # until ready(): the colours are set once, when all pages are there
        self.body = QWidget()
        self.body.setObjectName("win")
        self.body.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.nav = QHBoxLayout()
        self.nav.setContentsMargins(9, 9, 9, 0)
        self.nav.setSpacing(5)
        self.buttons = QButtonGroup(self)
        self.stack = Stack()
        layout = QVBoxLayout(self.body)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(self.nav)
        self.hints = QHBoxLayout()            # the line that says what comes next
        self.hints.setContentsMargins(9, 3, 9, 0)
        layout.addLayout(self.hints)
        self.territories = QHBoxLayout()      # filled by set_territory()
        self.territories.setContentsMargins(9, 6, 9, 0)
        self.territories.setSpacing(4)
        above = QVBoxLayout()                 # scrolls with the page: another panel in the same area can leave little height
        above.setContentsMargins(0, 0, 0, 0)
        above.setSpacing(0)
        above.addLayout(self.territories)
        places = QHBoxLayout()                # filled by set_places()
        places.setContentsMargins(9, 5, 9, 0)
        places.setSpacing(4)
        self.place_changed = (None, None)     # what to call for a click on a province, and on a town
        self.province, self.town = PlaceBox("All provinces"), PlaceBox("All towns")
        for n, box in enumerate((self.province, self.town)):
            box.activated.connect(lambda i, n=n, box=box: self.place_changed[n](box.itemData(i) or ""))
            places.addWidget(box, 1)
        above.addLayout(places)
        self.set_places([], "", [], "")
        self.territory_note = QLabel()
        self.territory_note.setWordWrap(True)
        self.territory_note.setTextFormat(Qt.TextFormat.PlainText)
        self.territory_note.setContentsMargins(11, 4, 11, 0)
        self.territory_note.hide()
        above.addWidget(self.territory_note)
        # The card and the page scroll when they don't fit. Without this, a tall page makes the whole QGIS
        # window grow, even past the edge of the screen.
        inside = QWidget()
        inside.setObjectName("win")
        self.top = QVBoxLayout(inside)        # the site card goes above the page
        self.top.setContentsMargins(0, 0, 0, 0)
        self.top.setSpacing(0)
        self.top.addLayout(above)
        self.top.addWidget(self.stack, 1)
        self.scroll = PageScroll()
        self.scroll.setWidget(inside)
        layout.addWidget(self.scroll, 1)
        self.setWidget(self.body)
        self.visibilityChanged.connect(self.apply_theme)
        iface.currentThemeChanged.connect(self.theme_changed)

    # ---------- territory ----------
    def set_territory(self, choices, chosen, changed):
        """The territory buttons. changed('T1') is called on a click, changed('') for All."""
        self.territories.addWidget(QLabel("Territory"))
        self.territory_buttons = QButtonGroup(self)
        for choice in ("",) + tuple(choices):
            button = QPushButton(choice or "All")
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setChecked(choice == chosen)
            button.setMinimumWidth(30)
            button.setToolTip("Show only the sites of %s in every page and on the map" % choice if choice
                              else "Show the sites of every territory")
            button.clicked.connect(lambda checked=False, c=choice: changed(c))
            self.territory_buttons.addButton(button)
            self.territories.addWidget(button, 1)

    def set_places(self, provinces, province, towns, town, why=""):
        """The provinces of the chosen territory and the towns of the chosen province. why = why there are none."""
        self.province.fill(provinces, province, "Show only the sites of one province" if provinces
                           else "No provinces are known. " + why if why else "No provinces are known yet. A wedge run reads them from TERR.PROV.TOWN in the weekly file")
        self.town.fill(towns, town, "Show only the sites of one town" if towns
                       else "Choose a province first" if not province else "No towns are known in this province")

    def note_territory(self, text, more=""):
        self.territory_note.setText(text)
        self.territory_note.setToolTip(more)
        self.territory_note.setVisible(bool(text))

    # ---------- pages ----------
    def add_page(self, key, page, icon, label, tip):
        button = QPushButton(icon, label)
        button.setObjectName("nav")
        button.setCheckable(True)
        button.setToolTip(tip)
        button.clicked.connect(lambda checked=False: self.go(key))
        self.buttons.addButton(button)
        self.nav.addWidget(button, 1)
        self.stack.addWidget(page)
        self.pages[key] = (page, button)
        if len(self.pages) == 1 or key == QgsSettings().value(LAST_PAGE, ""):
            self.go(key)
        self.dark = None                      # the new page needs the colours too
        self.apply_theme()

    def add_help(self, key, page, clicked):
        """The Help button, beside the line that says what comes next: there it makes the panel no wider. The help is not
        in pages, so QGIS does not start with it."""
        button = QPushButton("Help")
        button.setObjectName("help")
        button.setCheckable(True)
        button.setToolTip("Help for the page that is open")
        button.clicked.connect(lambda checked=False: clicked())
        self.buttons.addButton(button)
        self.hints.addWidget(button, 0, Qt.AlignmentFlag.AlignRight)
        self.stack.addWidget(page)
        self.help = (key, page, button)
        self.stack.help = page
        self.dark = None
        self.apply_theme()

    def ready(self):
        """All pages are there."""
        self.loading = False
        self.apply_theme()

    def current(self):
        for key, (page, _) in self.pages.items():
            if page is self.stack.currentWidget():
                return key
        return self.help[0] if self.help and self.help[1] is self.stack.currentWidget() else None

    def in_front(self):
        return self.isVisible() and not self.visibleRegion().isEmpty()   # no region = behind another tab

    @goes_first
    def go(self, key):
        is_help = bool(self.help) and key == self.help[0]
        page, button = self.help[1:] if is_help else self.pages[key]
        button.setChecked(True)
        if self.stack.currentWidget() is page:
            return
        moving = motion.enabled() and self.in_front()
        before = self.stack.currentIndex()
        old = self.stack.grab() if moving else None
        self.stack.setCurrentWidget(page)
        self.stack.updateGeometry()
        if not is_help:
            QgsSettings().setValue(LAST_PAGE, key)
        if moving:
            Slide(self.stack, old, self.stack.grab(), self.stack.currentIndex() > before)

    @goes_first
    def open(self, key):
        """Show the panel with this page in front."""
        self.go(key)
        if not self.in_front():
            self.show()
            self.docks.place(self)
            self.raise_()

    def toggle(self, key):
        """For the toolbar and shortcuts. Returns True when the page is now in front."""
        if self.in_front() and self.current() == key:
            self.hide()
            return False
        self.open(key)
        return True

    # ---------- theme ----------
    def theme_changed(self, *args):
        QTimer.singleShot(200, self.apply_theme)   # QGIS sets its new palette first

    def apply_theme(self, *args):
        if self.loading:
            return
        dark = is_dark_theme()
        if dark == self.dark:
            return
        self.dark = dark
        self.body.setStyleSheet(panel_style(dark))
        for line in self.body.findChildren(FlowLine):
            line.dark = dark
