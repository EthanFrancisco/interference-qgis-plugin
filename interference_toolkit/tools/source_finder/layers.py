"""Map side of the source finder: a heat map and a point for each likely source."""
import json
import math
import os

import numpy as np
from osgeo import gdal, osr
from qgis.core import (
    QgsBilinearRasterResampler,
    QgsCategorizedSymbolRenderer, QgsColorRampShader, QgsFeature, QgsGeometry, QgsMarkerSymbol, QgsPalLayerSettings,
    QgsPointXY, QgsProject, QgsRasterLayer, QgsRasterShader, QgsRendererCategory, QgsSingleBandPseudoColorRenderer,
    QgsVectorFileWriter, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtGui import QColor

from . import core

TAG = "source_finder"
WEEK = TAG + "_week"
POINTS = "Likely sources"
HEAT = "Source heat map"
COLORS = {"Strong": "#c2185b", "Fair": "#f4a261", "Weak": "#90a4ae"}
URI = ("Point?crs=EPSG:4326&field=rank:integer&field=rating:string&field=score:double&field=cells:integer"
       "&field=sites:integer&field=bands:string&field=site_list:string&field=cell_list:string")


def write_heat(path, heat, step):
    """The heat map as a GeoTIFF. Only strips are kept in memory, so a whole country fits."""
    dlat, dlon = step
    rows, cols = [k[0] for k in heat], [k[1] for k in heat]
    top, left = max(rows) + 1, min(cols) - 1
    height, width = top - min(rows) + 2, max(cols) - left + 2
    ds = gdal.GetDriverByName("GTiff").Create(path, width, height, 1, gdal.GDT_Float32,
                                              ["COMPRESS=DEFLATE", "TILED=YES", "SPARSE_OK=TRUE"])
    if ds is None:
        raise RuntimeError("Could not write " + path)
    ds.SetGeoTransform(((left - 0.5) * dlon, dlon, 0, (top + 0.5) * dlat, 0, -dlat))
    srs = osr.SpatialReference()
    srs.ImportFromEPSG(4326)
    ds.SetProjection(srs.ExportToWkt())
    band = ds.GetRasterBand(1)
    band.SetNoDataValue(0)
    strips = {}
    for (r, c), score in heat.items():
        strips.setdefault((top - r) // 256, []).append((top - r, c - left, score))
    for n, spots in strips.items():
        block = np.zeros((min(256, height - n * 256), width), np.float32)
        for r, c, score in spots:
            block[r - n * 256, c] = score
        band.WriteArray(block, 0, n * 256)
    band.FlushCache()
    ds = None


def heat_layer(path):
    layer = QgsRasterLayer(path, HEAT)
    ramp = QgsColorRampShader(1, core.STRONG * 1.5)
    ramp.setColorRampType(QgsColorRampShader.Interpolated)
    ramp.setColorRampItemList([QgsColorRampShader.ColorRampItem(v, QColor(*c), name) for v, c, name in (
        (1.0, (255, 224, 130, 0), ""), (core.WEAK, (255, 213, 79, 110), "Weak"), (core.FAIR, (251, 140, 0, 160), "Fair"),
        (core.STRONG, (216, 27, 96, 200), "Strong"), (core.STRONG * 1.5, (136, 14, 79, 215), ""))])
    shader = QgsRasterShader()
    shader.setRasterShaderFunction(ramp)
    layer.setRenderer(QgsSingleBandPseudoColorRenderer(layer.dataProvider(), 1, shader))
    layer.resampleFilter().setZoomedInResampler(QgsBilinearRasterResampler())    # no hard squares
    return layer


def point_layer(found, path):
    mem = QgsVectorLayer(URI, POINTS, "memory")
    feats = []
    for i, s in enumerate(found):
        f = QgsFeature(mem.fields())
        f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(s["lon"], s["lat"])))
        f.setAttributes([i + 1, s["rating"], round(s["score"], 1), len(s["cells"]), len(s["sites"]),
                         ", ".join(s["bands"]), "; ".join(s["sites"]), "; ".join(s["cells"])])
        feats.append(f)
    mem.dataProvider().addFeatures(feats)
    mem.updateExtents()
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName, opts.layerName = "GPKG", "likely_sources"
    result = QgsVectorFileWriter.writeAsVectorFormatV3(mem, path, QgsProject.instance().transformContext(), opts)
    if result[0] != QgsVectorFileWriter.NoError:
        raise RuntimeError(str(result[1]))
    layer = QgsVectorLayer(path + "|layername=likely_sources", POINTS, "ogr")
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


def remove_layers():
    project = QgsProject.instance()
    project.removeMapLayers([l.id() for l in project.mapLayers().values() if l.customProperty(TAG) == "1"])


def add_to_map(found, heat, step, week, folder, stamp):
    """Replace the last result. The files of older runs stay in the output folder."""
    remove_layers()
    project = QgsProject.instance()
    root = project.layerTreeRoot()
    new = []
    if heat:
        path = os.path.join(folder, "source_heat_%s.tif" % stamp)
        write_heat(path, heat, step)
        new.append(heat_layer(path))
    if found:
        new.append(point_layer(found, os.path.join(folder, "likely_sources_%s.gpkg" % stamp)))
    for layer in new:                         # heat first, so the points end up on top
        if not layer.isValid():
            raise RuntimeError("Could not open " + layer.name())
        layer.setCustomProperty(TAG, "1")
        layer.setCustomProperty(WEEK, week)
        project.addMapLayer(layer, False)
        # below the wedges, so they stay readable
        at = 0
        if layer.name() == HEAT:
            wedges = [i for i, n in enumerate(root.children()) if getattr(n, "layer", None) and n.layer() is not None
                      and n.layer().customProperty("cells_interfered_wedge") == "1"]
            at = max(wedges) + 1 if wedges else 0
        root.insertLayer(at, layer)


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
            for f in layer.getFeatures():
                p = f.geometry().asPoint()
                out.append({"rank": f["rank"], "rating": f["rating"], "score": f["score"], "cells": f["cells"],
                            "bands": f["bands"] or "", "sites": [s for s in str(f["site_list"] or "").split("; ") if s],
                            "place": QgsPointXY(p.x(), p.y())})
            return str(layer.customProperty(WEEK) or ""), sorted(out, key=lambda s: s["rank"])
    return "", []


def direction(a, b):
    """'1.2 km north-east': from a to b."""
    dy = (b.y() - a.y()) * core.DEG_M
    dx = (b.x() - a.x()) * core.DEG_M * math.cos(math.radians(a.y()))
    d = math.hypot(dx, dy)
    names = ("north", "north-east", "east", "south-east", "south", "south-west", "west", "north-west")
    name = names[int(round(math.degrees(math.atan2(dx, dy)) / 45.0)) % 8]
    return ("%.0f m %s" % (round(d, -1), name)) if d < 1000 else ("%.1f km %s" % (d / 1000.0, name))
