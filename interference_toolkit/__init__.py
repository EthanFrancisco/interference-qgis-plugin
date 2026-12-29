"""Interference Toolkit: one QGIS plugin that holds the interference team's tools."""


def classFactory(iface):
    from .plugin import InterferenceToolkit
    return InterferenceToolkit(iface)
