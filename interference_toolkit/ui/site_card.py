"""The site card above the pages: everything the toolkit knows about the site that was clicked last."""
from qgis.core import QgsPointXY
from qgis.PyQt.QtCore import QRectF, Qt
from qgis.PyQt.QtGui import QColor, QPainter
from qgis.PyQt.QtWidgets import QGridLayout, QHBoxLayout, QLabel, QPushButton, QSizePolicy, QVBoxLayout, QWidget

from ..history import DAYS, key, weekday_text
from . import motion
from .widgets import hours_text, km_text, row


class Bars(QWidget):
    """Interfered cells for each saved week."""

    def __init__(self):
        super().__init__()
        self.setFixedHeight(34)
        self.weeks = []

    def set_weeks(self, weeks):
        self.weeks = weeks
        self.setToolTip("\n".join("%s: %d of %d cells interfered, worst %d days"
                                  % (w["week"], w["bad"], w["cells"], w["days"]) for w in weeks))
        self.setVisible(len(weeks) > 1)       # one week is no trend
        self.update()

    def paintEvent(self, event):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        p.setPen(Qt.PenStyle.NoPen)
        top = max([w["bad"] for w in self.weeks] or [1]) or 1
        step = self.width() / float(max(6, len(self.weeks)))
        for i, w in enumerate(self.weeks):
            h = 3 + (self.height() - 3) * w["bad"] / float(top) if w["bad"] else 3
            p.setBrush(QColor(motion.ORANGE if w["bad"] else motion.GREEN))
            p.drawRoundedRect(QRectF(i * step, self.height() - h, step - 5, h), 2, 2)


class SiteCard(QWidget):
    def __init__(self, host):
        super().__init__()
        self.host = host
        self.stale = False                    # to be read again when the card comes into view
        self.bcf = self.site_name = ""
        self.place = None                     # QgsPointXY in WGS 84
        self.setObjectName("card")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        self.title = QLabel()
        self.title.setObjectName("title")
        self.title.setSizePolicy(QSizePolicy.Policy.Ignored, QSizePolicy.Policy.Preferred)
        self.state = QLabel()
        self.state.setObjectName("tag")
        close = QPushButton("\u00d7")
        close.setObjectName("close")
        close.setFixedSize(20, 20)
        close.setToolTip("Close the site card")
        close.clicked.connect(self.close_card)
        head = QHBoxLayout()
        head.addWidget(self.title, 1)
        head.addWidget(self.state)
        head.addWidget(close)
        self.bars = Bars()
        self.grid = QGridLayout()
        self.grid.setHorizontalSpacing(10)
        self.grid.setVerticalSpacing(3)
        self.grid.setColumnStretch(1, 1)
        self.values, self.labels = {}, {}
        for i, name in enumerate(("Area", "Interfered", "Weekdays", "Likely source", "Known sources", "Roads", "Drive test")):
            label, value = QLabel(name), QLabel()
            label.setObjectName("tag")
            value.setWordWrap(True)
            self.grid.addWidget(label, i, 0, Qt.AlignmentFlag.AlignTop)
            self.grid.addWidget(value, i, 1)
            self.values[name] = value
            self.labels[name] = label
        self.zoom_button = QPushButton("Zoom")
        self.plan_button = QPushButton("Plan")
        self.find_button = QPushButton("Find")
        self.zoom_button.clicked.connect(self.zoom)
        self.plan_button.clicked.connect(self.plan)
        self.find_button.clicked.connect(self.find)
        self.find_button.setToolTip("Look for this site on the Search page")
        inner = QVBoxLayout(self)
        inner.setContentsMargins(11, 8, 11, 9)
        inner.setSpacing(6)
        inner.addLayout(head)
        inner.addWidget(self.bars)
        inner.addLayout(self.grid)
        inner.addLayout(row(self.zoom_button, self.plan_button, self.find_button))
        self.hide()

    def framed(self):
        """In line with the pages, and no space taken while the card is closed."""
        lay = QVBoxLayout()
        lay.setContentsMargins(9, 0, 9, 0)
        lay.setSpacing(0)
        self.gap = QWidget()
        self.gap.setFixedHeight(8)
        self.gap.hide()
        lay.addWidget(self.gap)
        lay.addWidget(self)
        return lay

    def showEvent(self, event):
        self.gap.show()
        if self.stale:
            self.refresh()
        super().showEvent(event)

    def hideEvent(self, event):
        self.gap.setVisible(not self.isHidden())   # hidden with the whole panel is not closed
        super().hideEvent(event)

    # ---------- which site ----------
    def show_site(self, bcf, name=""):
        self.bcf, self.site_name = str(bcf or "").strip(), str(name or "").strip()
        if not self.bcf:
            self.hide()
            return
        self.refresh()
        self.show()

    def map_selection(self, layer):
        """One site selected on the map with any QGIS tool."""
        sites = self.host.tool("site_circles")
        try:
            if sites is None or layer is None or not sites.is_site(layer) or layer.selectedFeatureCount() != 1:
                return
            sites.show_card_by_id(layer, layer.selectedFeatureIds()[0])
        except (AttributeError, RuntimeError):
            pass                              # not a vector layer, or it is being removed

    def close_card(self, *args):
        self.bcf = ""
        self.hide()

    # ---------- what is known ----------
    def refresh(self):
        if not self.bcf:
            return
        # nobody sees the card while the panel is closed or behind another one
        self.stale = not (self.isVisible() if not self.isHidden() else self.parentWidget().isVisible())
        if self.stale:
            return
        weeks = self.host.history.site(self.bcf)
        sites = self.host.tool("site_circles")
        finder = self.host.tool("source_finder")
        info = sites.site_info(self.bcf) if sites is not None else None
        self.place = None
        if info is not None:
            self.site_name, self.place = info["name"], info["place"]
        elif weeks and weeks[-1]["lat"] is not None:
            self.place = QgsPointXY(weeks[-1]["lon"], weeks[-1]["lat"])
        both = self.site_name and self.site_name != self.bcf
        self.title.setText(self.bcf)
        self.title.setToolTip("%s, %s" % (self.bcf, self.site_name) if both else self.bcf)
        self.bars.set_weeks(weeks)
        area = ", ".join(x for x in self.host.territory.area(self.bcf) if x)
        self.values["Area"].setText(area)
        for part in (self.values["Area"], self.labels["Area"]):
            part.setVisible(bool(area))
        last = weeks[-1] if weeks else None
        if last is None:
            self.state.setText("")
            self.values["Interfered"].setText("No outdoor cells in the saved weeks yet")
        else:
            self.state.setText("%s, %s" % (self.host.history.state(weeks), last["week"]))
            text = "%d of %d cells, worst %d days" % (last["bad"], last["cells"], last["days"])
            if last["level"] is not None:
                text += ", %.0f dBm" % last["level"]
            points = self.host.history.site_impact(last["week"], self.bcf) if last["bad"] else None
            if points is not None:
                text += ". Impact %s" % (format(points, ",.0f") if points >= 20 else "%.1f" % points)
            self.values["Interfered"].setText(text)
        shares, count = self.host.history.weekdays([self.bcf]).get(key(self.bcf), ((), 0)) if last and last["bad"] else ((), 0)
        self.values["Weekdays"].setText(weekday_text(shares, count))
        self.values["Weekdays"].setToolTip("Bad cells per day: " + ", ".join(
            "%s %.0f%%" % (d, 100 * v) for d, v in zip(DAYS, shares) if v is not None))
        for part in (self.values["Weekdays"], self.labels["Weekdays"]):
            part.setVisible(bool(count))
        near = finder.near_site(self.bcf, self.place) if finder is not None else ""
        self.values["Likely source"].setText(near or "None found for this site")
        self.values["Known sources"].setText(
            "%d within %s m" % (info["sources"], format(info["radius"], ",")) if info is not None
            else "Choose your Sites layer in Visits > Setup")
        held = sites.panel.drives.inside([(info["place"], info["radius"])]) if info is not None else None
        self.values["Roads"].setText("" if held is None else "None known within %s m" % format(info["radius"], ",") if not held[0]
                                     else "%s of public road within %s m" % (km_text(held[0]), format(info["radius"], ",")))
        self.values["Roads"].setToolTip("" if not held or not held[0] else "Driving each of them once takes about %s, without "
                                        "traffic. In practice it is about a third more, because some roads are driven twice. "
                                        "Roads: OpenStreetMap contributors" % hours_text(held[1]))
        for part in (self.values["Roads"], self.labels["Roads"]):
            part.setVisible(held is not None)
        self.values["Drive test"].setText(info["plan"] or "Not planned" if info is not None else "Not known")
        self.zoom_button.setEnabled(self.place is not None)
        self.plan_button.setEnabled(info is not None and not info["plan"])
        self.plan_button.setToolTip(
            "This site is not in the Sites layer. Choose the right one in Visits > Setup" if info is None
            else "This site has a circle already. Give it another date in Visits > Schedule. After a visit, a later date plans a new one" if info["plan"]
            else "Add a circle for this site, on the date set on the Visits page")

    # ---------- what to do ----------
    def zoom(self, *args):
        if self.place is not None:
            motion.zoom_to([self.place], 0.012)
            motion.play(motion.LockOn(motion.to_map([self.place], motion.WGS)[0]), 0.15)

    def plan(self, *args):
        self.host.tool("site_circles").plan([self.bcf])
        self.refresh()

    def find(self, *args):
        search, sites = self.host.tool("search_group"), self.host.tool("site_circles")
        if search is not None:
            search.find([self.bcf], sites.site_layer() if sites is not None else None)
