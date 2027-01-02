"""Widgets shared by the side panels, in the Cells Interfered Wedge design."""
import time

from qgis.PyQt.QtCore import QEasingCurve, QEvent, QPointF, QRectF, QSize, Qt, QTimer, QVariantAnimation
from qgis.PyQt.QtGui import QColor, QLinearGradient, QPainter, QPainterPath
from qgis.PyQt.QtWidgets import (QApplication, QComboBox, QHBoxLayout, QLabel, QProgressBar, QPushButton,
                                 QSizePolicy, QToolButton, QVBoxLayout, QWidget)

from . import motion


def counted(number, one, more=None):
    """'1 circle', '3 circles', '1,204 sites'. more = the plural, when it is not just an s."""
    return "%s %s" % (format(number, ","), one if number == 1 else more or one + "s")


def km_text(km):
    """Rounded as far as a guess allows: 'about 95 km', 'about 120 km', 'about 4 km'."""
    return "about %s km" % format(max(1, round(km) if km < 20 else 5 * round(km / 5) if km < 100 else 10 * round(km / 10)), ",")


def hours_text(hours):
    return "%d minutes" % (10 * max(1, round(hours * 6))) if hours < 0.95 else "%.0f hours" % hours if hours > 9.5 else (
        "%.1f hours" % hours).replace(".0 ", " ").replace("1 hours", "1 hour")


def readable_on(color):
    """Black-blue or white, whichever stands out more on this background."""
    def light(c):
        parts = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in (c.redF(), c.greenF(), c.blueF())]
        return 0.2126 * parts[0] + 0.7152 * parts[1] + 0.0722 * parts[2] + 0.05
    dark, back = QColor("#10202c"), light(QColor(color))
    return dark if back / light(dark) >= 1.05 / back else QColor("#ffffff")


def row(*widgets):
    layout = QHBoxLayout()
    layout.setSpacing(6)
    for w in widgets:
        layout.addWidget(w)
    return layout


class Buttons(QWidget):
    """A row of buttons that fills the width, and goes on in a second line when there is no room. A QToolBar hides what does not fit behind an arrow."""
    GAP = 4

    def __init__(self, *items):
        """items: tool buttons, and actions, which get a button."""
        super().__init__()
        self.setObjectName("buttons")
        self.all = []
        for item in items:
            button = item
            if not isinstance(item, QToolButton):
                button = QToolButton()
                button.setDefaultAction(item)
            button.setParent(self)
            self.all.append(button)

    def button(self, action):
        return next((b for b in self.all if b.defaultAction() is action), None)

    def place(self):
        x = y = high = 0
        spare = self.width() - sum(b.sizeHint().width() for b in self.all) - self.GAP * (len(self.all) - 1)
        named = sum(1 for b in self.all if b.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonIconOnly or b.icon().isNull())
        for b in self.all:
            size = b.sizeHint()
            wide = size.width()
            if spare > 0 and (b.toolButtonStyle() != Qt.ToolButtonStyle.ToolButtonIconOnly or b.icon().isNull()):
                more = spare // named          # one line fills the width, like the rows above it
                wide, spare, named = wide + more, spare - more, named - 1
            if x and x + wide > self.width():
                x, y = 0, y + high + self.GAP
            high = max(high, size.height())
            b.setGeometry(x, y, wide, size.height())
            x += wide + self.GAP
        if y + high != self.height():
            self.setFixedHeight(y + high)

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.place()

    def showEvent(self, event):
        super().showEvent(event)
        self.place()

    def event(self, event):
        if event.type() in (QEvent.Type.LayoutRequest, QEvent.Type.StyleChange, QEvent.Type.FontChange):
            self.place()
        return super().event(event)

    def minimumSizeHint(self):
        return QSize(max(b.sizeHint().width() for b in self.all), 0)

    def sizeHint(self):
        return QSize(sum(b.sizeHint().width() + self.GAP for b in self.all), self.height())


def compact(combo):
    """Keeps a dropdown narrow so it can't widen the side panel, and scrolls long lists."""
    combo.setSizeAdjustPolicy(QComboBox.SizeAdjustPolicy.AdjustToMinimumContentsLengthWithIcon)
    combo.setMinimumContentsLength(6)
    combo.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
    combo.setMaxVisibleItems(12)
    combo.view().setVerticalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAsNeeded)
    return combo


class FlowLine(QWidget):
    """Thin line under the header. Particles run along it while the tool works, then one sweep when it is done."""

    COLORS = ("#4c9be8", "#7cb342", "#f4a261")

    def __init__(self):
        super().__init__()
        self.setFixedHeight(8)
        self.dark = True
        self.t0 = 0.0
        self.until = None                     # None while working, else the time the last sweep ends
        self.timer = QTimer(self)
        self.timer.setInterval(33)
        self.timer.timeout.connect(self.step)

    def start(self):
        if not motion.enabled():
            return
        self.t0, self.until = time.monotonic(), None
        self.timer.start()

    def finish(self):
        if self.timer.isActive():
            self.until = time.monotonic() + 0.9

    def step(self):
        if self.until is not None and time.monotonic() > self.until:
            self.timer.stop()                 # nothing is drawn or timed while idle
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        w, y = self.width(), self.height() / 2.0
        p.setBrush(QColor("#2c3f63" if self.dark else "#c3cfdd"))
        p.drawRoundedRect(QRectF(0, y - 1, w, 2), 1, 1)
        if not self.timer.isActive():
            return
        now = time.monotonic()
        if self.until is not None:
            x = (1 - (self.until - now) / 0.9) * w * 1.3
            grad = QLinearGradient(x - w * 0.3, 0, x, 0)
            clear = QColor("#7cb342")
            clear.setAlpha(0)
            grad.setColorAt(0, clear)
            grad.setColorAt(1, QColor("#7cb342"))
            p.setBrush(grad)
            p.drawRoundedRect(QRectF(x - w * 0.3, y - 1.5, w * 0.3, 3), 1.5, 1.5)
            return
        for i in range(9):
            x = ((now - self.t0) * 0.45 + i / 9.0) % 1.0 * w
            c = QColor(self.COLORS[i % 3])
            c.setAlpha(70)
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), 4, 4)
            c.setAlpha(255)
            p.setBrush(c)
            p.drawEllipse(QPointF(x, y), 2, 2)


class Header(QWidget):
    """Icon, title and tagline, with a number on the right that counts up."""

    def __init__(self, icon, title, tagline, unit):
        super().__init__()
        self.setObjectName("header")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        logo = QLabel()
        logo.setPixmap(icon.pixmap(30, 30))
        name = QLabel(title)
        name.setObjectName("title")
        tag = QLabel(tagline)
        tag.setObjectName("tag")
        tag.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        tag.setToolTip(tagline)
        self.count = QLabel("0")
        self.count.setObjectName("count")
        self.count.setAlignment(Qt.AlignmentFlag.AlignRight)
        unit_label = QLabel(unit)
        unit_label.setObjectName("tag")
        unit_label.setAlignment(Qt.AlignmentFlag.AlignRight)
        left, right = QVBoxLayout(), QVBoxLayout()
        for layout, widgets in ((left, (name, tag)), (right, (self.count, unit_label))):
            layout.setSpacing(0)
            for w in widgets:
                layout.addWidget(w)
        lay = QHBoxLayout(self)
        lay.setContentsMargins(10, 6, 12, 6)
        lay.setSpacing(10)
        lay.addWidget(logo)
        lay.addLayout(left, 1)
        lay.addLayout(right)
        self.value = 0
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(500)
        self.anim.valueChanged.connect(self.show_number)

    def show_number(self, value):
        self.count.setText(format(int(value), ","))

    def set_count(self, value):
        self.anim.stop()
        if not motion.enabled():
            self.value = value
            self.show_number(value)
            return
        self.anim.setStartValue(int(self.value))
        self.anim.setEndValue(int(value))
        self.value = value
        self.anim.start()


class StackBar(QWidget):
    """One bar split into coloured parts that glide to their new sizes. Hidden while it is empty."""

    COLORS = ("#4c9be8", "#7cb342", "#f4a261", "#e74c6f", "#9575cd", "#78909c")

    def __init__(self):
        super().__init__()
        self.setFixedHeight(20)
        self.parts = []                       # (label, value, colour)
        self.old, self.new, self.now = [], [], []
        self.anim = QVariantAnimation(self)
        self.anim.setDuration(700)
        self.anim.setEasingCurve(QEasingCurve.Type.OutCubic)
        self.anim.setStartValue(0.0)
        self.anim.setEndValue(1.0)
        self.anim.valueChanged.connect(self.move_to)
        self.hide()

    def set_parts(self, parts):
        """parts = [(label, value, colour)]. Parts keep their place, so give them in the same order."""
        total = float(sum(v for _, v, _ in parts))
        self.anim.stop()
        if not total:
            self.parts, self.now = [], []
            self.hide()
            return
        self.parts = parts
        self.old = (self.now + [0.0] * len(parts))[:len(parts)]
        self.new = [v / total for _, v, _ in parts]
        self.setToolTip("\n".join("%s: %s" % (label, format(v, ",")) for label, v, _ in parts))
        self.show()
        if motion.enabled():
            self.anim.start()
        else:
            self.move_to(1.0)

    def move_to(self, t):
        self.now = [a + (b - a) * t for a, b in zip(self.old, self.new)]
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        shape = QPainterPath()
        shape.addRoundedRect(QRectF(self.rect()), 7, 7)
        p.setClipPath(shape)
        p.fillRect(self.rect(), QColor(120, 140, 170, 50))
        font = p.font()
        font.setBold(True)
        font.setPixelSize(11)
        p.setFont(font)
        x = 0.0
        for (label, value, color), share in zip(self.parts, self.now):
            w = share * self.width()
            box = QRectF(x, 0, w, self.height())
            p.fillRect(box, QColor(color))
            x += w
            for text in ("%s %s" % (label, format(value, ",")), format(value, ",")):
                if value and p.fontMetrics().horizontalAdvance(text) + 10 <= w:
                    p.setPen(readable_on(color))
                    p.drawText(box, Qt.AlignmentFlag.AlignCenter, text)
                    break


class InlineProgress(QWidget):
    """Progress bar and Cancel button shown inside the panel."""

    def __init__(self, content, flow):
        super().__init__()
        self.content = content                # disabled while a task runs
        self.flow = flow
        self.canceled = False
        self.label = QLabel()
        self.label.setWordWrap(True)
        self.bar = QProgressBar()
        self.button = button = QPushButton("Cancel")
        button.clicked.connect(self.cancel)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(9, 0, 9, 9)
        for w in (self.label, self.bar, button):
            layout.addWidget(w)
        self.hide()

    def start(self, text, maximum, wait=False):
        """wait=True shows nothing until the task has run for a moment. A quick one then never makes the page flicker.
        Such a task must call update_to(), and nothing else may handle events before that."""
        self.canceled = False
        self.began = self.pumped = time.monotonic()
        self.label.setText(text)
        self.bar.setRange(0, max(1, maximum))
        self.bar.setValue(0)
        if not wait:
            self.appear()

    def appear(self):
        self.content.setEnabled(False)
        self.show()
        self.flow.start()
        QApplication.processEvents()

    def update_to(self, value):
        self.bar.setValue(min(value, self.bar.maximum()))
        now = time.monotonic()
        if self.isHidden():
            if now - self.began > 0.15:
                self.appear()
                self.pumped = time.monotonic()
        elif now - self.pumped > 0.04:        # 25 times a second is smooth, more only slows the work down
            QApplication.processEvents()
            self.pumped = time.monotonic()

    def pump(self):
        """The work goes on, but there is no new number to show."""
        self.update_to(self.bar.value())

    def cancel(self, *args):
        self.canceled = True

    def finish(self):
        if self.isHidden():
            return
        self.content.setEnabled(True)
        self.hide()
        self.flow.finish()


class PanelShell(QWidget):
    """A page of the side panel: header, the tool's own content, progress bar."""

    def __init__(self, content, icon, title, tagline, unit):
        super().__init__()
        self.setObjectName("win")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.header = Header(icon, title, tagline, unit)
        self.flow = FlowLine()
        self.progress = InlineProgress(content, self.flow)
        top = QVBoxLayout()
        top.setContentsMargins(9, 9, 9, 0)
        top.setSpacing(4)
        top.addWidget(self.header)
        top.addWidget(self.flow)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addLayout(top)
        layout.addWidget(content, 1)
        layout.addWidget(self.progress)
