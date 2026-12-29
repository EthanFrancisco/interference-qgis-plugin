"""The map layer of the Weeks page: one point for each site that is interfered or has just cleared.

It is a temporary layer that is filled from the history, so the project file never holds site data of its own.
"""
from qgis.core import (QgsCategorizedSymbolRenderer, QgsFeature, QgsGeometry, QgsMarkerSymbol, QgsPointXY, QgsProject,
                       QgsRendererCategory, QgsVectorLayer)

TAG = "week_memory"
NAME = "Weeks"
COLORS = {"New": "#fb8c00", "Came back": "#1e88e5", "Still": "#c62828", "Cleared": "#43a047", "First week": "#8d6e63"}
URI = ("Point?crs=EPSG:4326&field=site:string(0)&field=state:string(0)&field=interfered_cells:integer"
       "&field=cells_before:integer&field=max_days:integer&field=level_dbm:double&field=week:string(0)")


def find():
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(TAG) == "1":
            return layer
    return None


def create():
    layer = QgsVectorLayer(URI, NAME, "memory")
    layer.setCustomProperty(TAG, "1")
    layer.setCustomProperty("skipMemoryLayersCheck", 1)      # no question about a temporary layer when QGIS closes
    layer.setRenderer(QgsCategorizedSymbolRenderer("state", [
        QgsRendererCategory(name, QgsMarkerSymbol.createSimple(
            {"name": "circle", "color": color, "size": "3.4" if name != "Cleared" else "3.0",
             "outline_color": "#ffffff", "outline_width": "0.3"}), name)
        for name, color in COLORS.items()]))
    project = QgsProject.instance()
    project.addMapLayer(layer, False)
    project.layerTreeRoot().insertLayer(0, layer)
    return layer


def fill(layer, week, rows):
    """Puts the points of a week in the layer, in small pieces: 12,000 at once would stop QGIS for a moment."""
    key = layer.id()
    feats, fields = [], layer.fields()
    for n, r in enumerate(rows, 1):
        if r["lat"] is not None:
            f = QgsFeature(fields)
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(r["lon"], r["lat"])))
            f.setAttributes([r["name"], r["state"], r["bad"], r["before"], r["days"], r["level"], week])
            feats.append(f)
        if not n % 200:
            yield
    for n in range(0, max(1, len(feats)), 1500):
        layer = QgsProject.instance().mapLayer(key)
        if layer is None:                 # taken out of the project in the meantime
            return
        provider = layer.dataProvider()
        if not n:
            provider.truncate()
        part = feats[n:n + 1500]
        if part and not provider.addFeatures(part)[0]:
            raise RuntimeError("; ".join(provider.errors()) or "QGIS did not accept the points")
        yield
    layer = QgsProject.instance().mapLayer(key)
    if layer is not None:
        layer.setName("%s: %s" % (NAME, week))
        layer.updateExtents()
        layer.triggerRepaint()


def remove():
    layer = find()
    if layer is not None:
        QgsProject.instance().removeMapLayer(layer.id())
