"""The Locate page of the side panel: the likely sources of the last run, best first."""
from qgis.PyQt.QtCore import Qt
from qgis.PyQt.QtGui import QColor
from qgis.PyQt.QtWidgets import (QAbstractItemView, QCheckBox, QHBoxLayout, QLabel, QMenu, QPushButton, QTreeWidget,
                                 QTreeWidgetItem, QVBoxLayout, QWidget)

from ... import helper_layers
from ...territory import fits
from ...ui import motion
from ...ui.widgets import PanelShell, StackBar, row
from . import layers


HOW = {"Levels": "Several cells around this place are interfered, and their levels fit one source",
       "Day pattern": "Cells around this place go bad and recover on the same days over the saved weeks",
       "Both": "The levels and the day pattern point to the same place"}


class LocatePage(QWidget):
    def __init__(self, tool, icon):
        super().__init__()
        self.tool, self.host = tool, tool.host
        self.week, self.found, self.only_weak = "", [], False
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setSpacing(8)
        self.status = QLabel()
        self.status.setWordWrap(True)
        lay.addWidget(self.status)
        self.warning = QLabel()
        self.warning.setWordWrap(True)
        self.warning.setTextFormat(Qt.TextFormat.PlainText)
        lay.addWidget(self.warning)
        self.read = QLabel()
        self.read.setObjectName("hint")
        self.read.setWordWrap(True)
        lay.addWidget(self.read)
        self.bar = StackBar()
        lay.addWidget(self.bar)
        self.weak = QCheckBox("Show weak guesses too")
        self.weak.toggled.connect(self.fill)
        self.on_map = QCheckBox("Show on map")
        self.on_map.setToolTip("The points of the likely sources. They are not in the Layers panel")
        self.on_map.clicked.connect(self.map_clicked)
        ticks = QHBoxLayout()
        ticks.addWidget(self.weak)
        ticks.addStretch(1)
        ticks.addWidget(self.on_map)
        lay.addLayout(ticks)
        self.tree = QTreeWidget()
        self.tree.setHeaderLabels(["#", "Rating", "Cells", "Sites", "Near", "Band", "Found by"])
        self.tree.setRootIsDecorated(False)
        self.tree.setAlternatingRowColors(True)
        self.tree.setUniformRowHeights(True)
        self.tree.setSelectionMode(QAbstractItemView.SelectionMode.SingleSelection)
        self.tree.setMinimumHeight(150)
        self.tree.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.tree.customContextMenuRequested.connect(self.menu)
        self.tree.itemClicked.connect(self.zoom)
        lay.addWidget(self.tree, 1)
        self.run_button = QPushButton("Choose files and run")
        self.run_button.setObjectName("primary")
        self.run_button.setToolTip("Opens the wedge block diagram. The search starts when its run is done")
        self.run_button.clicked.connect(self.open_wedges)
        lay.addWidget(self.run_button)
        self.plan_button = QPushButton("Plan this source")
        self.plan_button.setObjectName("primary")
        self.plan_button.setToolTip("Add a circle around the likely source, on the date set on the Visits page")
        self.plan_button.clicked.connect(self.plan)
        self.sites_button = QPushButton("Find its sites")
        self.sites_button.setToolTip("Search for the sites this source explains")
        self.sites_button.clicked.connect(self.find)
        lay.addLayout(row(self.plan_button, self.sites_button))
        lay.addStretch()
        self.shell = PanelShell(box, icon, "Locate", "where interference starts", "likely sources")
        self.shell.progress.button.clicked.connect(tool.cancel)
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.addWidget(self.shell)
        self.refresh()

    def refresh(self, *args):
        self.week, self.found = layers.current()
        counts = {k: sum(1 for s in self.found if s["rating"] == k) for k in ("Strong", "Fair", "Weak")}
        self.shell.header.set_count(counts["Strong"] + counts["Fair"])
        self.bar.set_parts([(k, counts[k], layers.COLORS[k]) for k in ("Strong", "Fair", "Weak")])
        self.run_button.setVisible(not self.found)
        self.tree.setVisible(bool(self.found))
        self.bar.setVisible(bool(self.found))
        self.plan_button.setVisible(bool(self.found))
        self.sites_button.setVisible(bool(self.found))
        self.only_weak = bool(self.found) and not counts["Strong"] + counts["Fair"]
        self.weak.setVisible(counts["Weak"] > 0 and not self.only_weak)
        layer = layers.find()
        self.on_map.setVisible(bool(self.found))
        self.on_map.setChecked(layer is not None and helper_layers.shown(layer))
        facts = layers.facts()
        self.status.setText(self.message(facts))
        self.warning.setText(self.wide_area(facts))
        self.warning.setVisible(bool(self.warning.text()))
        self.read.setText(self.what_was_read(facts))
        self.read.setVisible(bool(self.read.text()))
        self.fill()

    def map_clicked(self, on):
        for layer in helper_layers.ours():
            if layer.customProperty(layers.TAG) == "1":
                helper_layers.show(layer, on)

    def fill(self, *args):
        self.tree.clear()
        for s in self.found:
            if s["rating"] == "Weak" and not self.weak.isChecked() and not self.only_weak:
                continue
            item = QTreeWidgetItem([str(s["rank"]), s["rating"], str(s["cells"]), str(len(s["sites"])),
                                    s["sites"][0] if s["sites"] else "", s["bands"], s["found_by"]])
            item.setToolTip(6, HOW.get(s["found_by"], ""))
            item.setData(0, Qt.ItemDataRole.UserRole, s["rank"])
            item.setToolTip(4, ", ".join(s["sites"]))
            item.setData(1, Qt.ItemDataRole.DecorationRole, QColor(layers.COLORS[s["rating"]]))
            for c in (2, 3):
                item.setTextAlignment(c, Qt.AlignmentFlag.AlignRight | Qt.AlignmentFlag.AlignVCenter)
            self.tree.addTopLevelItem(item)
        for c in range(7):
            self.tree.resizeColumnToContents(c)

    def message(self, facts):
        """What the result means, in words. An empty list must never look like a mistake of the user."""
        if self.only_weak:
            return ("%s: the search is done. No strong or fair spot, so these are weak guesses, best first. "
                    "Use them as hints and compare them with what you know before a drive test." % self.week)
        if self.found:
            return "%s: strong and fair spots are worth a drive test. Check them on the map first." % self.week
        if not facts:
            return ("No search yet in this project. Choose the weekly and masterlist files and press Run. "
                    "The search starts by itself when the wedges are done.")
        done = "%s: the search is done and found no likely source. " % (facts.get("week") or "Last run")
        if facts.get("found"):                # the list is empty only because of the territory
            return ("%s: none of the %d likely sources has sites in %s. Choose All above to see the others."
                    % (facts.get("week") or "Last run", facts["found"], self.host.territory.label()))
        if not facts.get("placed"):
            return done + "None of the cells has a place in the masterlist. Check that both files belong together."
        if not facts.get("used"):
            return done + "None of the cells is Outdoor with an azimuth in the masterlist, and the search needs both."
        if not facts.get("bad"):
            return done + "No outdoor cell is interfered for 4 days or more."
        if facts.get("masts", 0) < 2:
            return done + "Only one mast is interfered, and it takes two or more to point to a place."
        if self.raised(facts):
            return done.strip()               # the warning below says why
        return done + ("You did nothing wrong: the interfered cells don't point to a common place. "
                       "They may each have a cause of their own, such as a fault at the site.")

    def wide_area(self, facts):
        """A warning when a whole area is bad on one band, because there is no single source to look for then."""
        return "\n".join(
            "%s is bad over a whole area around %s: %s of %s sites there are interfered. That often comes from far-away "
            "stations or a timing fault, so check that first. Only spots that stand out from it are listed."
            % (a["band"] or "One band", a["site"], format(a["bad"], ","), format(a["sites"], ","))
            for a in self.raised(facts))

    def raised(self, facts):
        """The wide areas in the chosen territory, province and town, and those of which it is not known where they are."""
        chosen, out = self.host.territory.chosen, []
        for a in facts.get("raised") or []:
            code, province, town = a.get("area") or (a.get("territory", ""), "", "")      # 1.7.0 saved only the territory
            if fits((code or chosen[0], province or chosen[1], town or chosen[2]), chosen,
                    bool(facts.get("codes")), bool(facts.get("provinces"))):
                out.append(a)
        return out

    def what_was_read(self, facts):
        if not facts:
            return ""
        text = "Read %s cells: %s outdoor with a place, %s of them interfered on %s masts." % tuple(
            format(int(facts.get(k, 0)), ",") for k in ("read", "used", "bad", "masts"))
        if not facts.get("daily"):
            text += (" No daily dBm levels were found in the weekly file, so this used the number of days, "
                     "which finds fewer sources.")
        elif facts.get("pattern_new") is not None:
            text += " The day pattern of %d saved weeks added %d of the sources." % (facts["pattern_weeks"], facts["pattern_new"])
        elif "pattern_weeks" in facts:
            text += (" With two weeks or more saved, the day pattern can find more sources. Add last weeks' files on the "
                     "Weeks page, then run again.")
        return text

    def open_wedges(self, *args):
        tool = self.host.tool("cells_interfered_wedge")
        if tool is not None:
            tool.show()

    def chosen(self):
        item = self.tree.currentItem()
        if item is None:
            self.status.setText("Select a source in the list first.")
            return None
        return next((s for s in self.found if s["rank"] == item.data(0, Qt.ItemDataRole.UserRole)), None)

    def zoom(self, *args):
        s = self.chosen()
        if s is None:
            return
        sites = self.tool.places(s["sites"])
        motion.zoom_to([s["place"]] + sites, 0.006)
        motion.play(motion.LockOn(motion.to_map([s["place"]], motion.WGS)[0], layers.COLORS["Strong"]), 0.15)
        if sites:
            motion.play(motion.Pulses(motion.to_map(sites, motion.WGS), motion.ORANGE), 0.5)

    def sources(self):
        """The sources of the last run, for the other tools."""
        return self.found

    @staticmethod
    def spot_name(s):
        """The name of the circle for a source."""
        return "Source near %s (%.4f, %.4f)" % (s["sites"][0] if s["sites"] else "?", s["place"].y(), s["place"].x())

    def plan(self, *args):
        s = self.chosen()
        tool = self.host.tool("site_circles")
        if s is not None and tool is not None:
            # the place is part of the name, so the circle of another week is never replaced by accident
            tool.plan_spot(self.spot_name(s), s["place"], s["sites"])

    def find(self, *args):
        s = self.chosen()
        search, tool = self.host.tool("search_group"), self.host.tool("site_circles")
        if s is not None and search is not None:
            search.find(s["sites"], tool.site_layer() if tool is not None else None)

    def menu(self, pos):
        item = self.tree.itemAt(pos)
        if item is None:
            return
        self.tree.setCurrentItem(item)
        menu = QMenu(self)
        menu.addAction("Zoom to source", self.zoom)
        menu.addAction("Plan this source", self.plan)
        menu.addAction("Find its sites", self.find)
        menu.exec(self.tree.viewport().mapToGlobal(pos))
