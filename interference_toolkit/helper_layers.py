"""The points that the plugin draws for its own pages, Weeks and Likely sources. They are on the map, but not in the Layers
panel, where they would only be in the way: each page has a tick to show or hide them.

In a saved project they are ordinary layers. Someone who opens it without the plugin sees them in the panel, and can take
them out there."""
from qgis.core import QgsMapLayer, QgsProject
from qgis.PyQt.QtCore import QTimer

TAGS = ("week_memory", "source_finder")
PRIVATE = getattr(QgsMapLayer.LayerFlag, "Private", None)       # QGIS before 3.18 has no hidden layers


def ours():
    return [l for l in QgsProject.instance().mapLayers().values() if any(l.customProperty(t) == "1" for t in TAGS)]


def hide(layer, on=True):
    if PRIVATE is None or bool(layer.flags() & PRIVATE) == on:
        return
    flag = QgsMapLayer.LayerFlag
    kept = [f for f in (flag.Identifiable, flag.Removable, flag.Searchable) if layer.flags() & f] + [PRIVATE] * on
    flags = kept[0] if kept else flag(0)      # put together with | only: "& ~" and "^" give a number in QGIS 4
    for f in kept[1:]:
        flags = flags | f
    layer.setFlags(flags)


def add(layer):
    """Puts a layer of ours on top of the map. It carries its tag already."""
    project = QgsProject.instance()
    hide(layer)
    project.addMapLayer(layer, False)
    project.layerTreeRoot().insertLayer(0, layer)


def shown(layer):
    node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
    return node is not None and node.isVisible()


def show(layer, on):
    """Draws the layer or not. A group that someone put it in is switched on with it."""
    node = QgsProject.instance().layerTreeRoot().findLayer(layer.id())
    if node is not None and on:
        node.setItemVisibilityCheckedParentRecursive(True)
    elif node is not None:
        node.setItemVisibilityChecked(False)


class Helpers:
    """Keeps them out of the panel while the plugin runs."""

    def __init__(self):
        project = QgsProject.instance()
        # QGIS tells writeProject before it writes the layers
        self.links = [(project.readProject, self.hide_all), (project.writeProject, self.saving), (project.projectSaved, self.hide_all)]
        for signal, slot in self.links:
            signal.connect(slot)
        self.again = QTimer()                 # when the project could not be saved, there is no projectSaved
        self.again.setSingleShot(True)
        self.again.timeout.connect(self.hide_all)
        self.hide_all()

    def hide_all(self, *args):
        self.set_all(True)

    def saving(self, *args):
        self.set_all(False)
        self.again.start(0)

    @staticmethod
    def set_all(on):
        project = QgsProject.instance()
        was = project.isDirty()
        for layer in ours():
            hide(layer, on)
        if project.isDirty() != was:          # this is no change of the person's project
            project.setDirty(was)

    def close_down(self):
        """Without the plugin, they are in the panel again."""
        self.again.stop()
        for signal, slot in self.links:
            try:
                signal.disconnect(slot)
            except (TypeError, RuntimeError):
                pass
        self.set_all(False)
