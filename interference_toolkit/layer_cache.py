"""Keeps what was read from a layer, so a click does not read the whole layer again.

    LAYERS.get(layer, "my list", build)     # build(layer) runs only when the layer has changed since the last time
    LAYERS.warm(layer, "my list", build)    # the same, in small pieces while QGIS has nothing to do

build is a generator: it yields now and then, and returns the finished value. Only for the main thread.
"""
import gc
import os
import sys
import time

from qgis.core import QgsApplication, QgsProject, QgsProviderRegistry
from qgis.PyQt.QtCore import QTimer

from .turns import give_way, goes_first

SIGNALS = ("attributeValueChanged", "featureAdded", "featureDeleted", "geometryChanged", "dataChanged", "updatedFields",
           "subsetStringChanged", "dataSourceChanged", "afterRollBack", "afterCommitChanges")
MAX_AGE = 60.0            # seconds, for layers without a local file: nothing tells when someone else changes those
KEEP = ("wedges",)        # what is kept for the other filters of a layer too, so going back to one takes no time
MOST_FILTERS = 6
SLICE = 0.006             # seconds of work at a time while warming up


def finish(steps):
    """Run a builder to its end and give its value."""
    while True:
        try:
            next(steps)
        except StopIteration as end:
            return end.value


class Slices:
    """Runs a builder in small pieces between clicks. What takes less than a moment is done at once."""

    def __init__(self, parent):
        self.steps = self.done = None
        self.timer = QTimer(parent)
        self.timer.timeout.connect(self.turn)

    def start(self, steps, done=None):
        """done(value) gets what the builder returns. New work takes the place of work that is not ready yet."""
        self.steps, self.done = steps, done
        self.timer.start(0)
        self.turn(0.02)

    def stop(self):
        self.timer.stop()
        self.steps = self.done = None

    @goes_first
    def turn(self, seconds=0.01):
        steps, done, end = self.steps, self.done, time.monotonic() + seconds
        try:
            while steps is not None and time.monotonic() < end:
                next(steps)
        except StopIteration as last:
            self.stop()
            if done is not None:
                done(last.value)
        except Exception:
            self.stop()
            raise


class Entry:
    def __init__(self, layer):
        self.version = 0
        self.stamp = self.place = None
        self.read = 0.0
        self.values = {}
        self.others = {}                      # what KEEP says, for the filters that the layer had before
        self.started = {}                     # name -> builder that is part of the way
        self.links = []
        for name in SIGNALS:
            signal = getattr(layer, name, None)
            if signal is not None:
                signal.connect(self.changed)
                self.links.append(signal)
        self.look_at(layer)

    def look_at(self, layer):
        """Which file the layer shows. It can get another one and stay the same layer."""
        self.source = layer.source()
        self.path = QgsProviderRegistry.instance().decodeUri(layer.providerType(), self.source).get("path") or ""

    def changed(self, *args):
        self.version += 1

    def file_state(self):
        out = []
        for path in (self.path, self.path + "-wal"):      # new rows of a GeoPackage wait in the -wal file first
            try:
                s = os.stat(path)
                out.append((s.st_mtime_ns, s.st_size) if s.st_size else None)
            except (OSError, ValueError):
                out.append(None)
        return tuple(out)

    def unlink(self):
        for signal in self.links:
            try:
                signal.disconnect(self.changed)
            except (TypeError, RuntimeError):
                pass
        self.links = []


class LayerCache:
    def __init__(self):
        self.entries = {}
        self.queue = []                       # (layer id, name, builder) to warm up
        self.timer = None
        self.linked = False

    def _entry(self, layer):
        """The entry of this layer, emptied when the layer is not what it was."""
        if not self.linked:
            QgsProject.instance().layersWillBeRemoved.connect(self.forget)
            self.linked = True
        entry = self.entries.get(layer.id())
        if entry is None:
            entry = self.entries[layer.id()] = Entry(layer)
        elif entry.source != layer.source():
            entry.look_at(layer)
        files = entry.file_state()
        stamp = (entry.version, layer.source(), layer.subsetString(), layer.featureCount(), files)
        old = (files[0] is None and time.monotonic() - entry.read > MAX_AGE
               and not layer.customProperty("toolkit_sites"))      # that one only changes with the saved weeks
        if stamp != entry.stamp or old:
            if files[0] is not None and not layer.isEditable():
                place = files, stamp[1:3]     # the same file with a filter it had before: that was read already
                if entry.place is not None and entry.place[0] == files:
                    entry.others[entry.place] = {k: v for k, v in entry.values.items() if k in KEEP}
                else:
                    entry.others = {}
                entry.place, entry.values = place, entry.others.pop(place, {})
                for older in list(entry.others)[:-MOST_FILTERS]:
                    del entry.others[older]
            else:
                entry.place, entry.values, entry.others = None, {}, {}
            entry.stamp, entry.read, entry.started = stamp, time.monotonic(), {}
        return entry

    def stamp(self, layer):
        """Changes when the layer changes. Compare it to know if something made from the layer is still right."""
        entry = self._entry(layer)
        return layer.id(), entry.stamp, entry.read

    @goes_first
    def get(self, layer, name, build):
        entry = self._entry(layer)
        if name not in entry.values:
            entry.values[name] = finish(entry.started.pop(name, None) or build(layer))
        return entry.values[name]

    def has(self, layer, name):
        return name in self._entry(layer).values

    def read(self, layer, name, build, tick):
        """Like get(), and calls tick() between the steps. None when tick() says False: stop."""
        if not self.has(layer, name):
            self.queue = [q for q in self.queue if q[:2] != (layer.id(), name)]
            steps = self._entry(layer).started.pop(name, None) or build(layer)     # go on where warm() was
            while True:
                try:
                    next(steps)
                except StopIteration as end:
                    self._entry(layer).values[name] = end.value
                    return end.value
                if not tick():
                    return None
        return self._entry(layer).values[name]

    def warm(self, layer, name, build):
        if (layer.id(), name) not in [q[:2] for q in self.queue]:
            self.queue.append((layer.id(), name, build))
        if self.timer is None:
            self.timer = QTimer()
            self.timer.timeout.connect(self._work)
        self.timer.start(25)

    @goes_first
    def _work(self):
        if not self.queue:
            self.timer.stop()
            return
        key, name, build = self.queue[0]
        layer = QgsProject.instance().mapLayer(key)
        if layer is None:
            self.queue.pop(0)
            return
        entry = self._entry(layer)
        if name not in entry.values:
            steps = entry.started.get(name)
            if steps is None:
                steps = entry.started[name] = build(layer)
            end = time.monotonic() + SLICE
            try:
                while time.monotonic() < end:
                    next(steps)
                return
            except StopIteration as done:
                entry.values[name] = done.value
            except Exception:                 # get() will show what is wrong when the value is needed
                pass
            entry.started.pop(name, None)
        self.queue.pop(0)

    def forget(self, ids):
        for key in ids:
            entry = self.entries.pop(key, None)
            if entry is not None:
                entry.unlink()

    def unload(self):
        self.queue = []
        if self.timer is not None:
            self.timer.stop()
        self.forget(list(self.entries))
        if self.linked:
            QgsProject.instance().layersWillBeRemoved.disconnect(self.forget)
            self.linked = False


LAYERS = LayerCache()

# ---- keep QGIS quick while a lot of data is worked on ----

_busy = 0
_interval = sys.getswitchinterval()


def let_go(rows):
    """Empty a long list from a background task, a few thousand rows at a time. Dropping 200,000 rows in one go holds
    up the window for a quarter of a second."""
    while rows:
        del rows[-2000:]
        give_way()


def give_back():
    """Hand the memory of a finished run back to the computer. Without this QGIS keeps hundreds of megabytes that nobody uses."""
    if _busy:
        return                                # the next work needs it again
    try:
        import ctypes
        if os.name == "nt":
            class Wish(ctypes.Structure):
                _fields_ = [("version", ctypes.c_uint32), ("flags", ctypes.c_uint32)]
            tidy = ctypes.WinDLL("kernel32").HeapSetInformation      # HeapOptimizeResources, for all heaps
            tidy.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p, ctypes.c_size_t]
            tidy(None, 3, ctypes.byref(Wish(1, 0)), ctypes.sizeof(Wish))
        elif sys.platform.startswith("linux"):
            ctypes.CDLL(None).malloc_trim(0)
    except (ImportError, AttributeError, OSError):
        pass                                  # another system: it only saves memory


def heavy_start():
    """Call before work on a whole weekly run, and heavy_end() when it is over, as many times.

    Python stops now and then to look for unused objects. With 200,000 cells in memory each look freezes QGIS for a
    quarter of a second, so that waits. And a background task hands over to the window every half millisecond
    instead of every five."""
    global _busy, _interval
    if not _busy:
        gc.disable()
        gc.unfreeze()
        _interval = sys.getswitchinterval()
        sys.setswitchinterval(0.0005)
    _busy += 1


def heavy():
    return _busy > 0


def heavy_end():
    global _busy
    _busy = max(0, _busy - 1)
    if not _busy:
        gc.freeze()                           # else each look goes over the cells of the run that are still in memory
        gc.enable()
        sys.setswitchinterval(_interval)
        QTimer.singleShot(3000, give_back)    # when the result is drawn


_tasks = {}                                   # the background tasks that are not finished yet


def start_task(task):
    """Start a background task that works on a lot. Its finished() has to call task_over().

    The task is kept here until then. When nobody in Python holds a task that runs, QGIS never calls its finished(), and the
    plugin would stay in heavy work for good."""
    _tasks[id(task)] = task
    heavy_start()
    QgsApplication.taskManager().addTask(task)


def task_over(task):
    if _tasks.pop(id(task), None) is not None:
        heavy_end()


def cancel_task(task):
    """Stop a background task. One that is over may be deleted by QGIS already, a moment before its result is on the map."""
    try:
        task.cancel()
    except RuntimeError:
        pass


def stop_tasks():
    """The plugin is switched off: nothing of it may go on, and Python cleans up again."""
    for task in list(_tasks.values()):
        cancel_task(task)
        task_over(task)
