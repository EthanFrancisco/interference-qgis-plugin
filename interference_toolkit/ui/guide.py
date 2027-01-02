"""The full guide: the documentation in a window of its own, without internet.

The text and pictures in interference_toolkit/guide/ are made from docs/ by scripts/guide.py. Change them there.
"""
import html
import json
import os
import re

from qgis.PyQt.QtCore import QEvent, Qt, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QImage
from qgis.PyQt.QtWidgets import QHBoxLayout, QLineEdit, QPushButton, QSplitter, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget

from .. import icons
from . import rich
from .theme import is_dark_theme, panel_style

FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "guide")
WIDEST = 860                     # of a picture
USER = Qt.ItemDataRole.UserRole


def plain(text):
    return html.unescape(re.sub(r"<[^>]+>", " ", text))


class Guide:
    """The pages, and their parts for the search. Read when someone first needs them.

    A part is a heading or a fold with what is under it: (page, name, titles above it and its own, words). The name of a
    heading is its link, that of a fold is "fold" and its number on the page."""
    read = None

    @classmethod
    def get(cls):
        if cls.read is None:
            cls.read = cls()
        return cls.read

    def __init__(self):
        try:
            with open(os.path.join(FOLDER, "guide.json"), encoding="utf-8") as f:
                self.pages = json.load(f)["pages"]
        except (OSError, ValueError, KeyError):
            self.pages = []
        self.parts = []
        self.above = {}                       # (page, name) -> the folds to open to see it
        for page, title, blocks in self.pages:
            self.folds = 0
            self.collect(page, blocks, [title], "", [])

    def collect(self, page, blocks, titles, name, folds):
        words = []
        self.parts.append((page, name, titles, words))
        self.above[page, name] = folds
        base = titles
        for block in blocks:
            if block[0] == "h":
                titles, words = base + [plain(block[2])], []
                self.parts.append((page, block[3], titles, words))
                self.above[page, block[3]] = folds
            elif block[0] == "fold":
                self.folds += 1
                number = "fold%d" % self.folds
                self.collect(page, block[2], titles + [plain(block[1])], number, folds + [number])
            elif block[0] != "buttons":
                words.append(plain(" ".join(block[2]) if block[0] == "list" else block[-1]))

    def find(self, text):
        """The parts that have all the words, the ones with the words in their own title first."""
        words = re.findall(r"\w+", text.lower())
        out = []
        for i, (page, name, titles, body) in enumerate(self.parts):
            own, body = titles[-1].lower(), " ".join(body).lower()
            if words and all(w in own or w in body for w in words):
                out.append((-sum(w in own for w in words), i))
        found = {}                            # a heading and the "All details" under it have one name, and one line
        for _, i in sorted(out):
            found.setdefault(name_of(self.parts[i]), self.parts[i])
        return list(found.values())


def name_of(part):
    """'How to use each tool > Locate', without 'All details'."""
    return " > ".join(t for t in part[2] if t != "All details")


def snippet(part, words, size=130):
    """The words around the first one that was searched."""
    text = re.sub(r"\s+", " ", " ".join(part[3])).strip()
    at = min([i for i in (text.lower().find(w) for w in re.findall(r"\w+", words.lower())) if i >= 0] or [0])
    begin = 0 if at < size // 2 else text.rfind(" ", 0, at - size // 3) + 1
    end = len(text) if begin + size >= len(text) else max(text.rfind(" ", 0, begin + size), begin + 1)
    return ("... " if begin else "") + text[begin:end] + (" ..." if end < len(text) else "")


class GuideWindow(QWidget):
    def __init__(self, parent):
        super().__init__(parent, Qt.WindowType.Window)
        self.setWindowTitle("Interference Toolkit: full guide")
        self.setObjectName("win")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.guide = Guide.get()
        self.page = self.dark = None
        self.open_folds = set()               # of (page, name)
        self.before = []                      # (page, scroll) to go back to
        self.pictures = {}                    # (name, width) -> a picture of the right size
        self.wide = 0
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        self.tree.setMinimumWidth(150)
        self.tree.setAccessibleName("Pages of the guide")
        self.tree.setToolTip("Choose a page or a part of it")
        for page, title, blocks in self.guide.pages:
            item = QTreeWidgetItem(self.tree, [title])
            item.setData(0, USER, (page, ""))
            for block in blocks:
                if block[0] == "h":
                    part = QTreeWidgetItem(item, [plain(block[2])])
                    part.setData(0, USER, (page, block[3]))
        self.tree.itemClicked.connect(self.chosen)
        self.tree.itemActivated.connect(self.chosen)
        self.back = QPushButton("Back")
        self.back.setToolTip("To where you were before")
        self.back.clicked.connect(self.go_back)
        self.search = QLineEdit()
        self.search.setPlaceholderText("Search the guide, such as: route")
        self.search.setAccessibleName("Search the guide")
        self.search.setClearButtonEnabled(True)
        self.search.textChanged.connect(self.searched)
        self.text = rich.Text()
        self.text.document().setDocumentMargin(14)
        self.text.anchorClicked.connect(self.link)
        self.split = QSplitter()
        self.split.addWidget(self.tree)
        self.split.addWidget(self.text)
        self.split.setStretchFactor(1, 1)
        self.split.setSizes([250, 850])
        self.split.setChildrenCollapsible(False)
        self.later = QTimer(self)             # pictures get their new size when the window stops changing
        self.later.setSingleShot(True)
        self.later.timeout.connect(self.new_size)
        self.text.installEventFilter(self)
        head = QHBoxLayout()
        head.addWidget(self.back)
        head.addWidget(self.search, 1)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(9, 9, 9, 9)
        lay.setSpacing(8)
        lay.addLayout(head)
        lay.addWidget(self.split, 1)
        room = self.screen_size()
        self.resize(min(1180, room.width() - 60), min(820, room.height() - 80))
        self.apply_theme()

    def close_down(self):
        self.later.stop()
        self.text.still()
        self.close()
        self.deleteLater()

    def screen_size(self):
        from qgis.PyQt.QtWidgets import QApplication
        window = self.parentWidget().windowHandle() if self.parentWidget() else None
        return (window.screen() if window is not None else QApplication.primaryScreen()).availableGeometry()

    # ---------- the look ----------
    def apply_theme(self):
        self.dark = is_dark_theme()
        self.setStyleSheet(panel_style(self.dark))
        self.text.document().setDefaultStyleSheet(rich.css(self.dark))

    def changeEvent(self, event):
        super().changeEvent(event)
        if event.type() == QEvent.Type.PaletteChange and self.dark is not None and is_dark_theme() != self.dark:
            self.dark = None                  # setting the style comes by here again
            QTimer.singleShot(0, self.new_theme)

    def new_theme(self):
        self.apply_theme()
        self.show_again()

    def eventFilter(self, thing, event):
        if thing is self.text and event.type() == QEvent.Type.Resize:
            self.later.start(120)
        return super().eventFilter(thing, event)

    def picture_width(self):
        return max(240, min(WIDEST, self.text.viewport().width() - 36))

    def new_size(self):
        if self.picture_width() != self.wide:
            self.show_again()

    # ---------- the text ----------
    def go(self, page, name="", remember=True):
        """Show a page, from a heading or fold on. A fold is opened, also the ones around it."""
        pages = [p[0] for p in self.guide.pages]
        if page not in pages:
            self.text.setHtml("<p>The guide is not in this copy of the plugin. Install the plugin again.</p>")
            return
        if remember and self.page is not None:
            self.before.append((self.page, self.search.text(), self.text.verticalScrollBar().value()))
        self.page = page
        self.open_folds |= {(page, fold) for fold in self.guide.above.get((page, name), [])}
        self.search.blockSignals(True)
        self.search.clear()
        self.search.blockSignals(False)
        self.fill()
        if name:
            self.text.scrollToAnchor(name)
        top = self.tree.topLevelItem(pages.index(page))
        self.tree.setCurrentItem(next((top.child(i) for i in range(top.childCount()) if top.child(i).data(0, USER)[1] == name), top))
        for i in range(self.tree.topLevelItemCount()):
            self.tree.topLevelItem(i).setExpanded(i == pages.index(page))

    def go_back(self, *args):
        if self.before:
            page, words, at = self.before.pop()
            self.go(page, remember=False)
            if words:
                self.search.setText(words)
            self.text.verticalScrollBar().setValue(at)
            self.back.setEnabled(bool(self.before))

    def show_again(self):
        at = self.text.verticalScrollBar()
        value = at.value() / max(1, at.maximum())
        self.searched() if self.search.text().strip() else self.fill()
        at.setValue(round(value * at.maximum()))

    def fill(self):
        self.back.setEnabled(bool(self.before))
        if self.page is None:
            return
        self.wide = self.picture_width()
        self.pictures = {k: v for k, v in self.pictures.items() if k[1:] == (self.wide, self.dark)}
        self.folds = 0
        self.text.still()
        self.text.document().clear()          # also forgets the pictures of the page before
        rich.register(self.text.document(), self.dark, self.devicePixelRatioF())
        for file in os.listdir(icons.FOLDER):
            name = file[:-4]
            self.text.document().addResource(2, QUrl("icon:" + name), icons.tool_icon(name).pixmap(48, 48).toImage())
        title, blocks = next((p[1], p[2]) for p in self.guide.pages if p[0] == self.page)
        body = self.blocks(blocks, self.wide)
        self.text.setHtml("<h2>%s</h2>%s" % (html.escape(title), body))

    def blocks(self, blocks, wide, shown=True):
        out = []
        for block in blocks:
            kind = block[0]
            if kind == "fold":
                self.folds += 1               # also in a closed one, to number them like Guide does
                name = "fold%d" % self.folds
                is_open = (self.page, name) in self.open_folds
                inside = self.blocks(block[2], wide - 24, shown and is_open)
                if shown:
                    note = str(len(block[2])) if all(b[0] == "fold" for b in block[2]) else ""
                    out.append(rich.fold(name, block[1], inside, self.dark, is_open, note))
            elif not shown:
                continue
            elif kind == "h":
                out.append('<h%d><a name="%s"></a>%s</h%d>' % (block[1], block[3], block[2], block[1]))
            elif kind == "img":
                out.append(self.picture(block[1], block[2], wide))
            elif kind == "list":
                out.append(rich.rows(block[2], block[1]))
            elif kind == "buttons":
                each = (wide - 20) // 3
                cells = ['<td><a href="page:%s#%s">%s</a></td>' % (self.page, to, self.picture(name, says, each, True)) for to, says, name in block[1]]
                out.append('<table cellspacing="0" cellpadding="3">%s</table>' % "".join(
                    "<tr>%s</tr>" % "".join(cells[i:i + 3]) for i in range(0, len(cells), 3)))
            elif kind == "table":
                out.append('<table border="1" cellspacing="0" cellpadding="6" style="border-collapse: collapse; border-color: %s">%s</table>' % (
                    rich.colors(self.dark)["line"], block[1]))
            elif kind == "pre":
                out.append('<table width="100%%" cellspacing="0" cellpadding="8"><tr><td bgcolor="%s"><pre style="white-space: pre-wrap; margin: 0px">%s</pre></td></tr></table>' % (
                    rich.colors(self.dark)["code"], block[1]))
            else:
                out.append(block[1])
        return "".join(out)

    def picture(self, name, says, wide, alone=False):
        """The picture that fits the theme, made smaller by Qt's good way: the text shows it exactly as it is."""
        image = self.pictures.get((name, self.wide, self.dark))
        ratio = self.devicePixelRatioF()
        file = os.path.join(FOLDER, name + ("-dark" if self.dark and not alone else ""))
        if os.path.exists(file + ".gif"):
            image = self.text.moving("guide:" + name, file + ".gif", round(wide * ratio))
        elif image is None:
            image = QImage(file + ".png")
            if image.width() > wide * ratio:
                image = image.scaledToWidth(round(wide * ratio), Qt.TransformationMode.SmoothTransformation)
            self.pictures[name, self.wide, self.dark] = image
        if image.isNull():
            return "<p>%s</p>" % html.escape(says)
        width = min(wide, image.width())
        self.text.document().addResource(2, QUrl("guide:" + name), image)      # 2 = a picture
        text = '<img src="guide:%s" width="%d" height="%d">' % (name, width, round(image.height() * width / image.width()))
        return text if alone else "<p>%s</p>" % text

    def searched(self, *args):
        words = self.search.text().strip()
        if not words:
            self.fill()
            return
        found = self.guide.find(words)
        self.text.still()
        self.text.setHtml("<h2>%s</h2>" % ("Found in the guide" if found else "Nothing found") + "".join(
            '<p><a href="page:%s#%s"><b>%s</b></a><br><span class="top">%s</span></p>' % (
                p[0], p[1], html.escape(name_of(p)), html.escape(snippet(p, words))) for p in found) + (
            "" if found else "<p>Try one word, such as <i>circle</i>, <i>column</i> or <i>week</i>.</p>"))

    # ---------- links ----------
    def chosen(self, item, column=0):
        page, name = item.data(0, USER)
        self.go(page, name)

    def link(self, url):
        kind, _, rest = url.toString().partition(":")
        if kind == "page":
            page, _, name = rest.partition("#")
            self.go(page, name)
        elif kind == "fold":
            self.open_folds ^= {(self.page, rest)}
            at = self.text.verticalScrollBar().value()
            self.fill()
            self.text.verticalScrollBar().setValue(at)
        elif kind in ("http", "https"):
            QDesktopServices.openUrl(url)
