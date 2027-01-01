"""Reads the names and PLAIDs of the sites from the masterlist that was chosen for the wedges, in the background and only
when the saved ones are of another file. So nobody has to run the wedges again for a day plan."""
import json
import os

from qgis.core import QgsSettings

from ...layer_cache import start_task
from ..cells_interfered_wedge import core
from ..cells_interfered_wedge.window import SETTINGS_SCOPE, chosen_sheet, kept_file
from .day_plan import COLUMNS
from .drive import RoadTask


class NamesReader:
    def __init__(self, history, changed):
        """changed() is called when other names are known."""
        self.changed, self.warming = changed, None
        self.history, self.task, self.then, self.problem, self.tried = history, None, None, "", ""

    def warm(self):
        """Have the saved names in the memory before someone needs them: with 90,000 that takes half a second."""
        if self.history.names is None and self.warming is None and os.path.isfile(self.history.path):
            self.warming = RoadTask("Reading the names of the sites", lambda task: bool(self.history.names_of()), lambda task: None)
            start_task(self.warming)

    def start(self, then):
        """True when the masterlist is being read, then() comes afterwards. False when there is nothing to wait for."""
        path = str(QgsSettings().value(SETTINGS_SCOPE + "master", "") or "")
        sign = core.file_sign(path)
        if self.task is None:
            if path and not sign and not self.history.names_of()[0]:
                self.problem = "%s is not there any more. Choose the masterlist again in the block diagram of Wedges." % (
                    os.path.basename(path))
            if not sign or sign in (self.history.names_of()[0], self.tried):
                return False
            self.tried, self.problem = sign, ""

            def work(task):
                def tick(*_args):
                    if task.stopped():
                        raise InterruptedError()
                try:
                    master = core.read_table(path, None, core.MASTER, tick, core.master_columns, chosen_sheet("master", path),
                                             kept_file(os.path.dirname(self.history.path), "master"))
                except (ValueError, KeyError) as e:          # with words for people
                    raise OSError(str(e))
                self.history.save_names(core.read_sites(master), sign)
                return list(master.headers)
            self.task = RoadTask("Reading the names in the masterlist", work, self.over)
            start_task(self.task)
        self.then = then
        return True

    def over(self, task):
        if task is not self.task:
            return                            # the plugin was switched off
        self.task, then = None, self.then
        self.then = None
        if task.result is None:
            self.problem = task.problem or "The masterlist could not be read."
        else:
            QgsSettings().setValue(COLUMNS, json.dumps(task.result))
            self.changed()
        if then is not None:
            then()

    def forget(self):
        """Nobody waits for it any more. The reading goes on, for the next time."""
        self.then = None

    def stop(self):
        tasks, self.task, self.warming, self.then = (self.task, self.warming), None, None, None
        for task in tasks:
            if task is not None:
                try:
                    task.cancel()
                except RuntimeError:
                    pass                      # it is over, and QGIS deleted it
