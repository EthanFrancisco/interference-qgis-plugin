"""Map side of the source finder: a point for each likely source."""
import json
import math
import os

from qgis.core import (
    QgsCategorizedSymbolRenderer, QgsFeature, QgsGeometry, QgsMarkerSymbol, QgsPalLayerSettings,
    QgsPointXY, QgsProject, QgsRendererCategory,
    QgsVectorFileWriter, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor

from ... import helper_layers
from ...exports import write_layer
from ...territory import FIELD, PLACES, area_values, mark
from ...weeks import get_week, set_week
from . import core

TAG = "source_finder"
WEEK = TAG + "_week"
POINTS = "Likely sources"
COLORS = {"Strong": "#ba68c8", "Fair": "#f4a261", "Weak": "#90a4ae"}
# string(0) has no length limit. Plain "string" stops at 255 characters, and one longer list of cells makes QGIS
# refuse all the points
URI = ("Point?crs=EPSG:4326&field=rank:integer&field=rating:string&field=score:double&field=cells:integer"
       "&field=sites:integer&field=bands:string(0)&field=site_list:string(0)&field=cell_list:string(0)&field=found_by:string(0)&field=" + FIELD + ":string(0)&field=" + PLACES + ":string(0)")


def point_layer(found, path):
    mem = QgsVectorLayer(URI, POINTS, "memory")
    feats = []
    for i, s in enumerate(found):
        f = QgsFeature(mem.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(s["lon"], s["lat"])))
        f.setAttributes([i + 1, s["rating"], round(s["score"], 1), len(s["cells"]), len(s["sites"]),
                         ", ".join(s["bands"]), "; ".join(s["sites"]), "; ".join(s["cells"]), s.get("found_by", "Levels")] + area_values(s["areas"]))
        feats.append(f)
    if not mem.dataProvider().addFeatures(feats)[0] or mem.featureCount() != len(found):
        raise RuntimeError("QGIS did not accept the points. " + "; ".join(mem.dataProvider().errors()))
    mem.updateExtents()
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName, opts.layerName = "GPKG", "likely_sources"
    result = write_layer(mem, path, QgsProject.instance().transformContext(), opts)
    if result[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(str(result[1]))
    layer = QgsVectorLayer(path + "|layername=likely_sources", POINTS, "ogr")
    if layer.featureCount() != len(found):
        raise RuntimeError("Not all points were saved to " + path)
    cats = []
    for name, size in (("Strong", "5.4"), ("Fair", "4.6"), ("Weak", "3.4")):
        symbol = QgsMarkerSymbol.createSimple({"name": "cross_fill", "color": COLORS[name], "size": size,
                                               "outline_color": "#ffffff", "outline_width": "0.3"})
        cats.append(QgsRendererCategory(name, symbol, name))
    layer.setRenderer(QgsCategorizedSymbolRenderer("rating", cats))
    label = QgsPalLayerSettings()
    label.isExpression = True
    label.fieldName = "CASE WHEN rating <> 'Weak' THEN rating || ' ' || rank END"
    text = label.format()
    text.setSize(9)
    text.buffer().setEnabled(True)
    label.setFormat(text)
    layer.setLabeling(QgsVectorLayerSimpleLabeling(label))
    layer.setLabelsEnabled(True)
    return layer


def find():
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(TAG) == "1":
            return layer
    return None


def remove_layers():
    project = QgsProject.instance()
    project.removeMapLayers([l.id() for l in project.mapLayers().values() if l.customProperty(TAG) == "1"])


def add_to_map(found, week, folder, stamp):
    """Replace the last result. The files of older runs stay in the output folder."""
    remove_layers()
    if not found:
        return
    layer = point_layer(found, os.path.join(folder, "likely_sources_%s.gpkg" % stamp))
    if not layer.isValid():
        raise RuntimeError("Could not open " + layer.name())
    layer.setCustomProperty(TAG, "1")
    set_week(layer, WEEK, week)
    mark(layer, {a for s in found for a in s["areas"]})
    helper_layers.add(layer)


def save_facts(facts):
    """Keep what the last search read in the project, so the page can explain an empty result later too."""
    QgsProject.instance().writeEntry("InterferenceToolkit", "locate_facts", json.dumps(facts))


def facts():
    try:
        return dict(json.loads(QgsProject.instance().readEntry("InterferenceToolkit", "locate_facts", "")[0]))
    except (ValueError, TypeError):
        return {}


def current():
    """(week, sources) of the result in this project, read back from the map layer."""
    for layer in QgsProject.instance().mapLayers().values():
        if layer.customProperty(TAG) == "1" and isinstance(layer, QgsVectorLayer) and layer.isValid():
            out = []
            how = layer.fields().indexOf("found_by")      # not in the layers of versions before 1.5.0
            for f in layer.getFeatures():
                p = f.geometry().asPoint()
                out.append({"rank": f["rank"], "rating": f["rating"], "score": f["score"], "cells": f["cells"],
                            "bands": f["bands"] or "", "sites": [s for s in str(f["site_list"] or "").split("; ") if s],
                            "found_by": str(f[how] or "") if how >= 0 else "",
                            "place": QgsPointXY(p.x(), p.y())})
            return get_week(layer, WEEK), sorted(out, key=lambda s: s["rank"])
    return "", []


def direction(a, b):
    """'1.2 km north-east': from a to b."""
    dy = (b.y() - a.y()) * core.DEG_M
    dx = (b.x() - a.x()) * core.DEG_M * math.cos(math.radians(a.y()))
    d = math.hypot(dx, dy)
    names = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
    name = names[int(round(math.degrees(math.atan2(dx, dy)) / 45.0)) % 8]
    return ("%.0f m %s" % (round(d, -1), name)) if d < 1000 else ("%.1f km %s" % (d / 1000.0, name))
