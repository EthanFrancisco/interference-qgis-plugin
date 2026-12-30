"""The map layer of the Weeks page: one point for each site that is interfered or has just cleared.

It is a temporary layer that is filled from the history, so the project file never holds site data of its own.
"""
import re

from qgis.core import (QgsCategorizedSymbolRenderer, QgsFeature, QgsGeometry, QgsMapLayerLegend, QgsMarkerSymbol, QgsPointXY,
                       QgsProject, QgsProperty, QgsRendererCategory, QgsSymbolLayer, QgsVectorLayer)

from ...history import FIRST, state_text

TAG = "week_memory"
NAME = "Weeks"
SIZE = QgsSymbolLayer.Property.PropertySize if hasattr(QgsSymbolLayer, "Property") else QgsSymbolLayer.PropertySize
WEEK = re.compile(r"\d{4}WK\d\d$")
COLORS = {"New": "#fb8c00", "Came back": "#1e88e5", "Still": "#c62828", "Cleared": "#43a047", "First week": "#8d6e63"}
URI = ("Point?crs=EPSG:4326&field=site:string(0)&field=state:string(0)&field=interfered_cells:integer"
       "&field=cells_before:integer&field=max_days:integer&field=level_dbm:double&field=week:string(0)")


def find():
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(TAG) == "1":
            return layer
    return None


def renderer():
    """Small points that grow a little when you zoom in: a whole network has to stay readable."""
    out = []
    for name, color in COLORS.items():
        small = name == "Cleared"             # good news may be quieter
        out.append(QgsRendererCategory(name, QgsMarkerSymbol.createSimple(
            {"name": "circle", "color": color, "size": "1.7" if small else "2.2",
             "outline_color": "255,255,255,170", "outline_width": "0.1"}), name))
        out[-1].symbol().symbolLayer(0).setDataDefinedProperty(SIZE, QgsProperty.fromExpression(
            "min(%s, max(%s, 250000 / @map_scale))" % (("1.7", "1") if small else ("2.2", "1.3"))))
    return QgsCategorizedSymbolRenderer("state", out)


def create():
    layer = QgsVectorLayer(URI, NAME, "memory")
    layer.setCustomProperty(TAG, "1")
    layer.setCustomProperty("skipMemoryLayersCheck", 1)      # no question about a temporary layer when QGIS closes
    layer.setRenderer(renderer())
    project = QgsProject.instance()
    project.addMapLayer(layer, False)
    project.layerTreeRoot().insertLayer(0, layer)
    return layer


def renew(layer):
    """A layer from a project that was saved before 1.5.1 has big points. Someone's own style is left alone."""
    old = layer.renderer()
    if not isinstance(old, QgsCategorizedSymbolRenderer):
        return
    sizes = {c.value(): c.symbol().size() for c in old.categories() if c.symbol() is not None
             and isinstance(c.symbol(), QgsMarkerSymbol)}
    if sizes != {name: 3.0 if name == "Cleared" else 3.4 for name in COLORS}:
        return
    new = renderer()
    for i, c in enumerate(old.categories()):  # a state that was switched off stays off
        new.updateCategoryRenderState([n.value() for n in new.categories()].index(c.value()), c.renderState())
    layer.setRenderer(new)
    layer.setLegend(QgsMapLayerLegend.defaultVectorLegend(layer))


def name_first(layer, week):
    """In the legend, the sites that no earlier week has go by the week itself, such as 2026WK51."""
    now = layer.renderer()
    if not isinstance(now, QgsCategorizedSymbolRenderer):
        return                                # someone gave the layer another style
    for i, c in enumerate(now.categories()):
        if (c.value() == FIRST or WEEK.match(str(c.value()))) and c.value() != week:
            now = now.clone()
            now.updateCategoryValue(i, week)
            now.updateCategoryLabel(i, week)
            layer.setRenderer(now)
            layer.setLegend(QgsMapLayerLegend.defaultVectorLegend(layer))
            return


def fill(layer, week, rows):
    """Puts the points of a week in the layer, in small pieces: 12,000 at once would stop QGIS for a moment."""
    key = layer.id()
    feats, fields = [], layer.fields()
    for n, r in enumerate(reversed(rows), 1):  # the worst sites last, so they are drawn on top
        if r["lat"] is not None:
            f = QgsFeature(fields)
            f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(r["lon"], r["lat"])))
            f.setAttributes([r["name"], state_text(r["state"], week), r["bad"], r["before"], r["days"], r["level"], week])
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
            renew(layer)
            name_first(layer, week)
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
