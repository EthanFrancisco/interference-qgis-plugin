"""Interference Toolkit: one QGIS plugin that holds the interference team's tools."""
import gc
import sys
import types

older = []


def keep_older():
    """Versions up to 1.17.0-trial4 left calls behind in the circle layers of the open project when they were updated. QGIS closed
    when Python had cleaned them up and a circle changed. Holding on to them until QGIS closes prevents that."""
    from qgis.core import QgsProject
    if QgsProject.instance().mapLayers():
        older.extend(f for f in gc.get_objects() if type(f) is types.FunctionType
                     and "interference_toolkit" in f.__code__.co_filename and f.__name__ == "<lambda>")


def classFactory(iface):
    # After an update without a restart, QGIS still has modules of the old version in memory, and old and new
    # code would run together. Forget them all, so that everything is read from the new files.
    keep_older()
    for name in [n for n in sys.modules if n.startswith(__name__ + ".")]:
        del sys.modules[name]
    from .plugin import InterferenceToolkit
    return InterferenceToolkit(iface)
