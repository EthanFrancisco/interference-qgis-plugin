"""Interference Toolkit: one QGIS plugin that holds the interference team's tools."""
import sys


def classFactory(iface):
    # After an update without a restart, QGIS still has modules of the old version in memory, and old and new
    # code would run together. Forget them all, so that everything is read from the new files.
    for name in [n for n in sys.modules if n.startswith(__name__ + ".")]:
        del sys.modules[name]
    from .plugin import InterferenceToolkit
    return InterferenceToolkit(iface)
