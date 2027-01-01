"""Keeps QGIS from crashing when the tiles of an online layer don't arrive, for example without internet.

QGIS counts the failed tiles of each layer in a list that all threads share without a lock (QgsWmsStatistics, 3.22 to 4.4). When
two maps are drawn at once, such as the map and a picture for the DTE, and both enter the layer there for the first time,
the memory of QGIS is damaged. Asking for the layer's information enters it early, from one thread."""
from qgis.core import QgsProject


def enter(layers):
    for layer in layers:
        try:
            if layer.providerType() == "wms" and "type=xyz" in layer.source():      # others could ask their server now
                layer.dataProvider().htmlMetadata()
        except (AttributeError, RuntimeError):
            pass                              # no provider, or the layer is gone again


def start():
    project = QgsProject.instance()
    project.layersAdded.connect(enter)
    enter(project.mapLayers().values())


def stop():
    try:
        QgsProject.instance().layersAdded.disconnect(enter)
    except (TypeError, RuntimeError):
        pass
