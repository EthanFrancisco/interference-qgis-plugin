"""Loads every tool of the toolkit and gives them one toolbar and one menu."""
import configparser
import importlib
import os
import traceback

import qgis.utils
from qgis.core import Qgis, QgsApplication, QgsMessageLog, QgsProject, QgsSettings
from qgis.PyQt.QtCore import QDate, QLocale, QTimer, QUrl
from qgis.PyQt.QtGui import QDesktopServices, QIcon
from qgis.PyQt.QtWidgets import QAction, QMenu, QMessageBox, QPushButton

from . import online_layers
from .docks import DockManager
from .helper_layers import Helpers
from .history import History
from .layer_cache import LAYERS, heavy, stop_tasks
from .registry import OLD_PLUGINS, TOOLS
from .territory import CHOICES, Territory
from .turns import goes_first
from .ui import motion, updates
from .ui.help import PAGE, HelpPage
from .ui.next_step import NextStep
from .ui.panel import ToolkitPanel
from .ui.site_card import SiteCard

NAME = "Interference Toolkit"
VERSION = "InterferenceToolkit/version"     # the version that ran here last
HERE = os.path.dirname(os.path.abspath(__file__))


def log(text, level=Qgis.Warning):
    QgsMessageLog.logMessage(str(text), NAME, level)


def version():
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(os.path.join(HERE, "metadata.txt"), encoding="utf-8")
    return cfg.get("general", "version", fallback="?")


def news():
    """What is new in this version, as lines, from the changelog in metadata.txt."""
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.read(os.path.join(HERE, "metadata.txt"), encoding="utf-8")
    out = []
    for line in cfg.get("general", "changelog", fallback="").splitlines()[1:]:
        if not line.strip().startswith("- "):
            break                             # the version before
        out.append(line.strip()[2:])
    return out


class InterferenceToolkit:
    def __init__(self, iface):
        self.iface = iface
        self.icon = QIcon(os.path.join(HERE, "icon.svg"))
        self.toolbar = self.menu = self.docks = self.panel = self.card = None
        self.tools = []          # tools that loaded
        self.by_folder = {}
        self.shortcuts = []      # (action, default keys)
        self.message = None
        self.used_before = False
        self.plan_buttons = []   # they say the date of the Visits page, on which they plan
        self.next_step = self.help = self.helpers = None

    # ---------- used by the tools ----------
    def add_action(self, action, shortcut="", toolbar=True):
        """Put an action in the toolkit menu, and on its toolbar unless toolbar=False."""
        self.menu.addAction(action)
        if toolbar:
            self.toolbar.addAction(action)
        if shortcut:
            self.iface.registerMainWindowAction(action, shortcut)
            self.shortcuts.append((action, shortcut))
        return action

    def tool(self, folder):
        """Another tool, to hand it work. None if it did not load, so always check."""
        return self.by_folder.get(folder)

    @goes_first
    def show_site(self, bcf, name=""):
        """Someone clicked a site, in any tool: show its card above the page."""
        if self.card is not None:
            self.card.show_site(bcf, name)

    @goes_first
    def refresh_site(self):
        if self.card is not None:
            self.card.refresh()

    @goes_first
    def get_ready(self):
        """Read the saved weeks in small pieces while QGIS has nothing to do, so the Weeks page opens at once."""
        if self.history.damaged:
            self.iface.messageBar().pushMessage(
                NAME, "The saved weeks were damaged, so a new file was begun. Use Weeks > Add older weeks to read them again.",
                Qgis.Warning, 0)
            log("The damaged file is kept as %s" % self.history.damaged)
            self.history.damaged = ""
            self.week_saved()                 # the pages show what is left
        if not self.waiting and heavy():
            return
        more = self.history.prepare(0.015 if self.waiting else 0.006)
        for name in list(self.waiting):
            if self.history.ready(name) or not more:
                call = self.waiting[name].pop(0)
                if not self.waiting[name]:
                    del self.waiting[name]
                call()
                return                        # the next one after QGIS had a turn
        if not more:
            self.idle.stop()
        elif not self.waiting:
            self.idle.setInterval(25)

    def when_ready(self, name, call):
        """True when this answer of the history is there. If not, call() runs as soon as it is."""
        if not self.history.ready(name):
            self.history.prepare(0.04)        # a small file needs no waiting
        if self.history.ready(name):
            return True
        calls = self.waiting.setdefault(name, [])
        if call not in calls:
            calls.append(call)
        self.idle.start(0)
        return False

    def choose_territory(self, choice):
        """All (''), or T1 to T5: every tool shows only the sites of it."""
        self.territory.choose(choice)
        self.territory_changed()

    def choose_province(self, province):
        self.territory.choose_province(province)
        self.territory_changed()

    def choose_town(self, town):
        self.territory.choose_town(town)
        self.territory_changed()

    @goes_first
    def territory_changed(self):
        if not self.when_ready("areas", self.territory_changed):
            return
        self.territory.tidy()
        self.territory.apply()
        self.note_territory()
        for tool in self.tools:
            call = getattr(tool, "territory_changed", None)
            if call is not None:
                call()

    def note_territory(self):
        chosen = self.territory
        self.panel.note_territory(*chosen.note())
        self.panel.set_places(chosen.provinces(), chosen.province, chosen.towns(), chosen.town,
                              chosen.why_no_provinces())

    def areas_learned(self):
        """After a run: a province that is gone goes back to All, so the lists must follow."""
        old = self.territory.chosen
        self.territory.tidy()
        if self.territory.chosen != old:
            self.territory_changed()
        else:
            self.note_territory()

    def project_opened(self, *args):
        self.card.close_card()                # its site belongs to the other project
        self.territory.apply()                # it may have been saved by someone of another territory

    @goes_first
    def week_saved(self):
        """A weekly run was added to the history."""
        self.idle.start(25)
        self.next_step.soon()
        self.refresh_site()
        self.territory.remember_unknown()
        if self.when_ready("areas", self.areas_learned):
            self.areas_learned()
        for folder in ("week_memory", "week_plan"):
            tool = self.tool(folder)
            if tool is not None:
                tool.week_saved()

    # ---------- QGIS calls these ----------
    def initGui(self):
        self.toolbar = self.iface.addToolBar(NAME)
        self.toolbar.setObjectName("InterferenceToolkitToolbar")
        self.menu = QMenu(NAME, self.iface.mainWindow())
        self.menu.setIcon(self.icon)
        self.iface.pluginMenu().addMenu(self.menu)
        self.docks = DockManager(self.iface)
        self.panel = ToolkitPanel(self.docks)
        self.docks.add(self.panel)
        path = os.path.join(QgsApplication.qgisSettingsDirPath(), "interference_toolkit", "history.sqlite")
        self.used_before = os.path.isfile(path)
        self.history = History(path)
        self.territory = Territory(self.history)
        self.panel.set_territory(CHOICES, self.territory.choice, self.choose_territory)
        self.panel.place_changed = (self.choose_province, self.choose_town)
        # before the tools connect theirs, so they find the layers filtered already
        QgsProject.instance().readProject.connect(self.project_opened)
        online_layers.start()
        self.helpers = Helpers()
        self.waiting = {}                     # name of an answer of the history -> the calls that wait for it
        self.idle = QTimer(self.toolbar)
        self.idle.timeout.connect(self.get_ready)
        self.card = SiteCard(self)
        self.panel.top.insertLayout(1, self.card.framed())     # below the territory
        self.next_step = NextStep(self)
        self.panel.hints.addWidget(self.next_step, 1)
        self.iface.mapCanvas().selectionChanged.connect(self.card.map_selection)

        failed = []
        for folder in TOOLS:
            try:
                module = importlib.import_module("%s.tools.%s" % (__package__, folder))
                tool = module.TOOL(self)
                self.tools.append(tool)
                tool.load()
                self.by_folder[folder] = tool
            except Exception:                 # one broken tool must not stop the others
                failed.append(folder)
                log("%s could not start:\n%s" % (folder, traceback.format_exc()), Qgis.Critical)
        self.help = HelpPage(self)
        self.panel.add_help(PAGE, self.help, self.help.toggle)
        self.panel.ready()
        if failed:
            self.iface.messageBar().pushMessage(
                NAME, "Could not start: %s. See View > Panels > Log Messages > %s." % (", ".join(failed), NAME),
                Qgis.Critical, 0)

        self.menu.addSeparator()
        moves = QAction("Animations", self.menu)
        moves.setToolTip("Animations on the map and in the side panel")
        moves.setCheckable(True)
        moves.setChecked(motion.enabled())
        moves.toggled.connect(motion.set_enabled)
        self.menu.addAction(moves)
        hint = QAction("Show what comes next", self.menu)
        hint.setToolTip("The line at the top of the side panel with the next step of the week")
        hint.setCheckable(True)
        hint.setChecked(NextStep.wanted())
        hint.toggled.connect(self.next_step.set_wanted)
        self.menu.addAction(hint)
        trials = QAction("Tell me about trial versions", self.menu)
        trials.setToolTip("Also say so when there is a version to try before its release. Without it you hear only of released versions")
        trials.setCheckable(True)
        trials.setChecked(updates.trials_wanted())
        trials.toggled.connect(self.trials_chosen)
        self.menu.addAction(trials)
        self.plan_date_changed()
        guide = QAction(QgsApplication.getThemeIcon("/mActionHelpContents.svg"), "Help and guide", self.menu)
        guide.setToolTip("Short steps for each page, in the side panel")
        guide.triggered.connect(lambda checked=False: self.help.open("start"))
        self.menu.addAction(guide)
        full = QAction("Full guide", self.menu)
        full.setToolTip("Everything about the plugin, with pictures")
        full.triggered.connect(lambda checked=False: self.help.open_guide())
        self.menu.addAction(full)
        about = QAction(self.icon, "About %s" % NAME, self.menu)
        about.triggered.connect(self.about)
        self.menu.addAction(about)

        # the other plugins load after this one, so look for old copies a little later
        self.check = QTimer(self.toolbar)
        self.check.setSingleShot(True)
        self.check.timeout.connect(self.check_old_plugins)
        self.check.start(4000)
        QTimer.singleShot(1500, self.tell_news)
        QTimer.singleShot(8000, self.look_for_update)
        self.idle.start(25)
        self.territory_changed()

    def unload(self):
        self.close_message()
        self.idle.stop()
        self.waiting = {}
        try:
            QgsProject.instance().readProject.disconnect(self.project_opened)
        except (TypeError, RuntimeError):
            pass
        if self.helpers is not None:
            self.helpers.close_down()
            self.helpers = None
        if self.next_step is not None:
            self.next_step.close_down()
        if self.help is not None:
            self.help.close_down()
        if self.card is not None:
            self.iface.mapCanvas().selectionChanged.disconnect(self.card.map_selection)
        for action, _ in self.shortcuts:
            self.iface.unregisterMainWindowAction(action)
        self.shortcuts = []
        for tool in reversed(self.tools):
            try:
                tool.unload()
            except Exception:
                log(traceback.format_exc())
        self.tools = []
        self.by_folder = {}
        online_layers.stop()
        motion.unload()
        stop_tasks()
        LAYERS.unload()
        if self.docks is not None:
            self.docks.unload()
        if self.menu is not None:
            self.iface.pluginMenu().removeAction(self.menu.menuAction())
            self.menu.deleteLater()
        if self.toolbar is not None:
            self.iface.mainWindow().removeToolBar(self.toolbar)
            self.toolbar.deleteLater()
        self.toolbar = self.menu = self.docks = self.panel = self.card = self.help = None

    # ---------- the date to plan on ----------
    def plan_date_changed(self, *args):
        sites = self.tool("site_circles")
        if sites is not None:
            day = QLocale(QLocale.Language.English).toString(sites.panel.date_edit.date(), "ddd d MMM")
            for button in self.plan_buttons:
                button.setText("Plan on " + day)

    def new_day(self):
        """QGIS stayed open overnight: the date on the Visits page follows, unless someone chose one."""
        sites, today = self.tool("site_circles"), QDate.currentDate()
        if sites is not None and sites.panel.own_day != today:
            if sites.panel.date_edit.date() == sites.panel.own_day:
                sites.panel.date_edit.setDate(today)
            sites.panel.own_day = today

    # ---------- after an update ----------
    def tell_news(self):
        """Once after an update: say so, with a button for the list. After a first install the button opens the guide."""
        if self.toolbar is None:
            return
        now, before = version(), QgsSettings().value(VERSION, "")
        if now == before:
            return
        QgsSettings().setValue(VERSION, now)
        first = not before and not self.used_before
        if not first and not news():
            return
        bar = self.iface.messageBar()
        message = bar.createMessage(NAME, "New here? You need the weekly file, the masterlist and your sites layer" if first else "Updated to %s" % now)
        button = QPushButton("Show the first steps" if first else "What is new")
        button.clicked.connect((lambda checked=False: self.help.open("start")) if first else self.show_news)
        message.layout().addWidget(button)
        bar.pushWidget(message, Qgis.Info, 0 if first else 30)

    def look_for_update(self):
        if self.toolbar is not None:
            updates.look(version(), self.tell_update)

    def trials_chosen(self, on):
        updates.want_trials(on)
        if on:
            self.look_for_update()

    def tell_update(self, newest):
        """There is a newer version than this one, see updates.py."""
        if self.toolbar is None:
            return
        bar = self.iface.messageBar()
        message = bar.createMessage(NAME, "%s %s is there, you have %s" % (
            "Version" if updates.numbers(newest)[1] else "The trial version", newest, version()))
        button = QPushButton("Download")
        button.setToolTip("Open the page with the newest version in your browser")
        button.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(updates.download_page(newest))))
        message.layout().addWidget(button)
        bar.pushWidget(message, Qgis.Info, 30)

    def show_news(self, *args):
        QMessageBox.information(self.iface.mainWindow(), "New in %s %s" % (NAME, version()),
                                "\n\n".join("\u2022 " + line for line in news()))

    # ---------- old separate plugins ----------
    def check_old_plugins(self):
        """The separate plugins would add a second panel and block the shortcuts."""
        old = [n for n in OLD_PLUGINS if n in qgis.utils.active_plugins]
        if not old:
            return
        bar = self.iface.messageBar()
        self.message = bar.createMessage(
            NAME, "Old copies still on: " + ", ".join(OLD_PLUGINS[n] for n in old))
        button = QPushButton("Turn them off")
        button.clicked.connect(lambda checked=False: self.turn_off(old))
        self.message.layout().addWidget(button)
        bar.pushWidget(self.message, Qgis.Warning)

    def close_message(self):
        if self.message is not None:
            try:
                self.iface.messageBar().popWidget(self.message)
            except RuntimeError:
                pass                          # the user closed it already
            self.message = None

    def turn_off(self, names):
        """Untick the old plugins. Their files stay installed."""
        self.close_message()
        for name in names:
            qgis.utils.unloadPlugin(name)
            QgsSettings().setValue("PythonPlugins/" + name, False)
        for action, keys in self.shortcuts:   # the keys are free now
            self.iface.unregisterMainWindowAction(action)
            self.iface.registerMainWindowAction(action, keys)
        self.iface.messageBar().pushSuccess(NAME, "The separate plugins are off. You can uninstall them.")

    def about(self, *args):
        self.help.open("about")
