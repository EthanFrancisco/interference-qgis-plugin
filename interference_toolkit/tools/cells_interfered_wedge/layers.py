"""Map side: builds the two model outputs (table and wedge layer), saves them and adds them to the project."""
import os
import re
import tempfile
from urllib.parse import quote

from qgis.core import (
    QgsSingleSymbolRenderer, QgsCoordinateReferenceSystem, QgsDataProvider,
    QgsCoordinateTransform, QgsFeature, QgsFeatureSink, QgsFillSymbol, QgsGeometry,
    QgsPointXY, QgsProject, QgsVectorFileWriter, QgsVectorLayer,
)

from ...territory import FIELD, PLACES, area_values, mark
from ...weeks import get_week
from . import core

TAG = "cells_interfered_wedge"
STAMP = TAG + "_run"
READ = TAG + "_read"        # which columns of the weekly file were used
WEEK = TAG + "_week"        # the saved week of this run, for the impact of its sites
NAME = TAG + "_name"        # the name that the plugin gave, so a name given by hand can be told from it
WEDGE_LAYER = "Interfered Cells (Outdoor)"
TABLE_LAYER = "Interfered Cells"     # the week comes in front of both, such as 2026WK51_Interfered Cells
OLDER = re.compile(r"(\d{4}WK\d\d_.*, older|(%s|%s), .*)$" % (re.escape(WEDGE_LAYER), re.escape(TABLE_LAYER)))
# same field names as the model's "Clean fields" step, so wedge_style.qml keeps working
# string(0): no length limit. With plain "string" one text over 255 characters makes QGIS refuse all rows
WEDGE_URI = ("Polygon?crs=EPSG:4326&field=bcf_name:string(0)&field=transceiver_name:string(0)"
             "&field=cell_name:string(0)&field=valid_cell_name:string(0)&field=u2000_cell_name_w/o_4rfs:string(0)"
             "&field=band:string(0)&field=coverage_type:string(0)&field=days:integer"
             "&field=azimuth:double&field=latitude:double&field=longitude:double"
             "&field=beam_width:double&field=beam_type:string(0)&field=weekly_cell:string(0)"
             "&field=matched_by:integer&field=vendor:string(0)&field=" + FIELD + ":string(0)&field=" + PLACES + ":string(0)")
TABLE_TYPES = ["string"] * 6 + ["integer"] + ["string"] * 2 + ["double"] * 3 + ["string"]   # = core.ATTR_HEADERS

WEDGE_FILL, WEDGE_LINE = "229,57,53,90", "183,28,28,235"      # one red for every beam width


def _ok_code():
    code = getattr(QgsVectorFileWriter, "NoError", None)
    if code is None:
        code = QgsVectorFileWriter.WriterError.NoError
    return code


def _num(v, kind):
    f = core.to_float(v)
    if f is None:
        return None
    return int(round(f)) if kind == "integer" else f


def make_layers(res, settings, cb):
    """Wedges in EPSG:4326 with the model's 0.00065 degree radius, plus the merged table when it is wanted, else None."""
    wl = QgsVectorLayer(WEDGE_URI, WEDGE_LAYER, "memory")
    feats = []
    total = len(res["wedges"])
    for i, rec in enumerate(res["wedges"]):
        pts = core.wedge_points(rec["lon"], rec["lat"], rec["azimuth"], rec["beam_width"], core.RADIUS_DEG)
        f = QgsFeature(wl.fields())
        f.setGeometry(QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in pts]]))
        f.setAttributes([rec["bcf"], rec["transceiver"], rec["cell_name"], rec["valid_name"],
                         rec["u2000_name"], rec["band"], rec["coverage_type"], rec["days"],
                         rec["azimuth"], rec["lat"], rec["lon"], rec["beam_width"],
                         rec["beam_type"], rec["cell"], rec["matched_by"], rec["area"].vendor] + area_values([rec["area"]]))
        feats.append(f)
        if len(feats) == 200 or i == total - 1:
            wl.dataProvider().addFeatures(feats)
            feats = []
            cb.tick(i, total)
    wl.updateExtents()
    if not settings["table"]:
        return wl, None, 0

    uri = "none?" + "&".join("field=%s:%s" % (quote(h, safe=""), t.replace("string", "string(0)"))
                             for h, t in zip(core.ATTR_HEADERS, TABLE_TYPES)) + "&field=%s:string(0)&field=%s:string(0)" % (FIELD, PLACES)
    tl = QgsVectorLayer(uri, TABLE_LAYER, "memory")
    tfeats = []
    for row, area in zip(res["table_rows"], res["table_areas"]):
        f = QgsFeature(tl.fields())
        f.setAttributes([v if t == "string" else _num(v, t) for v, t in zip(row, TABLE_TYPES)]
                        + area_values([area]))
        tfeats.append(f)
        if len(tfeats) == 200:
            tl.dataProvider().addFeatures(tfeats)
            tfeats = []
            cb.tick(total, total)
    tl.dataProvider().addFeatures(tfeats)
    tl.updateExtents()
    return wl, tl, 0


def _write_gpkg(layer, path, name, first, tick):
    """A few hundred rows at a time, so the window keeps moving."""
    opts = QgsVectorFileWriter.SaveVectorOptions()
    opts.driverName = "GPKG"
    opts.layerName = name
    opts.actionOnExistingFile = (QgsVectorFileWriter.CreateOrOverwriteFile if first
                                 else QgsVectorFileWriter.CreateOrOverwriteLayer)
    writer = QgsVectorFileWriter.create(path, layer.fields(), layer.wkbType(), layer.crs(),
                                        QgsProject.instance().transformContext(), opts)
    ok, rows, fast = _ok_code(), [], QgsFeatureSink.Flag.FastInsert
    try:
        if writer.hasError() == ok:
            for f in layer.getFeatures():
                rows.append(f)
                if len(rows) == 200:
                    writer.addFeatures(rows, fast)
                    rows = []
                    tick()
            writer.addFeatures(rows, fast)
        if writer.hasError() != ok:
            raise RuntimeError(writer.errorMessage())
    finally:
        del writer                            # this closes the file


def cannot_write(folder):
    """Why no file can be saved in this folder, or ''."""
    try:
        with tempfile.TemporaryFile(dir=folder):
            return ""
    except OSError as e:
        return "No files can be saved in %s (%s). Choose another output folder." % (folder, e.strerror or e)


def save_outputs(res, wl, tl, out_dir, stamp, cb):
    out = {"attr": os.path.join(out_dir, "attribute_table_%s.csv" % stamp) if tl is not None else None,
           "unmatched": os.path.join(out_dir, "still_unmatched_%s.csv" % stamp),
           "gpkg": None, "wedge_layer": wl, "table_layer": tl, "gpkg_error": ""}
    if tl is not None:
        core.write_csv(out["attr"], core.ATTR_HEADERS, res["table_rows"])
    cb.tick(1, 3)
    heads = res["weekly_headers"]
    core.write_csv(out["unmatched"], heads, [[r.get(h, "") for h in heads] for r in res["unmatched"]])
    cb.tick(2, 3)
    if wl.featureCount() == 0:
        return out
    gpkg = os.path.join(out_dir, "cells_interfered_wedge_%s.gpkg" % stamp)
    try:
        _write_gpkg(wl, gpkg, "Interfered_Cells_Outdoor", True, lambda: cb.tick(2, 3))
        if tl is not None:
            _write_gpkg(tl, gpkg, "Interfered_Cells", False, lambda: cb.tick(2, 3))
        w2 = QgsVectorLayer("%s|layername=Interfered_Cells_Outdoor" % gpkg, WEDGE_LAYER, "ogr")
        t2 = QgsVectorLayer("%s|layername=Interfered_Cells" % gpkg, TABLE_LAYER, "ogr") if tl is not None else None
        if w2.isValid() and (t2 is None or t2.isValid()):
            out["gpkg"], out["wedge_layer"], out["table_layer"] = gpkg, w2, t2
        else:
            out["gpkg_error"] = "GeoPackage could not be read back"
    except cb.stopped:
        raise
    except Exception as e:
        out["gpkg_error"] = str(e)
    cb.tick(3, 3)
    return out


def style_wedges(layer):
    layer.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(
        {"color": WEDGE_FILL, "outline_color": WEDGE_LINE, "outline_width": "0.26"})))
    layer.triggerRepaint()


def find_style():
    """A wedge_style.qml that someone put next to this file, otherwise None."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "wedge_style.qml")
    return path if os.path.isfile(path) else None


def layer_name(kind, week):
    return "%s_%s" % (week, kind) if week else kind


def has_our_name(layer, kind):
    """True when nobody renamed this layer. Before 1.17.0 the names had no week."""
    name = layer.name()
    return name == kind or name == layer.customProperty(NAME) and re.fullmatch(r"\d{4}WK\d\d_" + re.escape(kind), name) is not None


def give_name(layer, name):
    layer.setName(name)
    layer.setCustomProperty(NAME, name)


def put_aside(proj, root, stay=()):
    """Wedges of earlier runs that do not get the new ones, such as the extra layers of an older version of the plugin.
    They look the same as the new ones, so they are switched off and get their week in the name. Layers with a name of
    their own were kept on purpose, and stay as they are."""
    ours = [l for l in proj.mapLayers().values() if l.customProperty(TAG) == "1"]
    weeks = {l.customProperty(STAMP): get_week(l, WEEK) for l in ours if l.customProperty(WEEK)}      # only the wedges have it
    for lyr in ours:
        kind = next((k for k in (WEDGE_LAYER, TABLE_LAYER) if has_our_name(lyr, k)), None)
        if kind and lyr not in stay:
            stamp = lyr.customProperty(STAMP)
            week = lyr.name()[:-len(kind) - 1] or weeks.get(stamp)
            give_name(lyr, layer_name(kind, week) + ", older" if week else "%s, %s" % (kind, stamp or "earlier"))
            node = root.findLayer(lyr.id())
            if node is not None:
                node.setItemVisibilityChecked(False)


def last_layer(proj, kind):
    """The layer that gets the new run: the newest one that still has the plugin's name. None when there is none, or when
    someone is editing it."""
    found = [l for l in proj.mapLayers().values()
             if isinstance(l, QgsVectorLayer) and l.customProperty(TAG) == "1" and has_our_name(l, kind)]
    last = max(found, key=lambda l: str(l.customProperty(STAMP, "")), default=None)
    return None if last is None or last.isEditable() else last


def renew(layer, new):
    """Show the new run in a layer that is in the project already, so its style and its place stay. False when that
    did not work, and then it still shows the old run."""
    if new.providerType() != "ogr":           # no GeoPackage could be saved, and the rows in memory can't move
        return False
    old, provider, by_hand = layer.source(), layer.providerType(), layer.subsetString()
    if not by_hand or by_hand.startswith(('"%s" ' % FIELD, '"%s" ' % PLACES)):
        by_hand = ""                          # our own filter: the territory puts it back as it fits the new rows
    options = QgsDataProvider.ProviderOptions()
    layer.removeSelection()                   # the numbers of the rows mean other cells now
    layer.setDataSource(new.source(), layer.name(), "ogr", options, False)
    if not layer.isValid():
        layer.setDataSource(old, layer.name(), provider, options, False)
        return False
    if by_hand and layer.subsetString() != by_hand:
        layer.setSubsetString(by_hand)
    for name in (WEEK, READ):                 # they belong to the old run, the new ones come when its week is saved
        layer.removeCustomProperty(name)
    layer.triggerRepaint()
    return True


def add_to_map(out, settings, stamp, areas):
    """Show both outputs in the layers of the run before, or add them to the project (no group). Returns the wedge layer."""
    if out["wedge_layer"].featureCount() == 0:
        return None
    proj = QgsProject.instance()
    root = proj.layerTreeRoot()
    areas = set(areas)
    jobs = [(key, out[key], last_layer(proj, kind), layer_name(kind, out.get("week")))      # table first, so the wedge layer ends up on top
            for key, kind in (("table_layer", TABLE_LAYER), ("wedge_layer", WEDGE_LAYER)) if out[key] is not None]
    waiting = [old for _key, _new, old, _name in jobs if old is not None]
    put_aside(proj, root, waiting)
    for key, lyr, old, name in jobs:
        out["renewed"] = old is not None and renew(old, lyr)       # the wedges come last, so it is about them
        if out["renewed"]:
            lyr = out[key] = old
        else:
            if old is not None:
                put_aside(proj, root, [l for l in proj.mapLayers().values() if l is not old])
            if key == "wedge_layer":
                qml = find_style()
                if qml:
                    lyr.loadNamedStyle(qml)
                else:
                    style_wedges(lyr)
        give_name(lyr, name)
        lyr.setCustomProperty(TAG, "1")
        lyr.setCustomProperty(STAMP, stamp)
        mark(lyr, areas)
        if not out["renewed"]:
            proj.addMapLayer(lyr, False)
        node = root.findLayer(lyr.id())
        if node is None:                     # not "or": in QGIS 4.0 a node without children counts as False
            node = root.insertLayer(0, lyr)
        if key == "wedge_layer":
            node.setItemVisibilityCheckedParentRecursive(True)     # who runs the wedges wants to see them
    proj.setDirty(True)
    return out["wedge_layer"]


def remove_older():
    """Take the wedges out that put_aside() switched off. Their files stay, so rows that are in no file stay too."""
    proj = QgsProject.instance()
    ids = [l.id() for l in proj.mapLayers().values() if l.customProperty(TAG) == "1" and l.providerType() != "memory"
           and l.name() == l.customProperty(NAME, l.name()) and OLDER.match(l.name())]
    proj.removeMapLayers(ids)
    return len(ids)


def remove_layers():
    proj = QgsProject.instance()
    ids = [l.id() for l in proj.mapLayers().values() if l.customProperty(TAG) == "1"]
    proj.removeMapLayers(ids)
    return len(ids)


def zoom_to(iface, layer):
    if layer is None:
        return
    canvas = iface.mapCanvas()
    xf = QgsCoordinateTransform(layer.crs(), canvas.mapSettings().destinationCrs(), QgsProject.instance())
    rect = xf.transformBoundingBox(layer.extent())
    rect.scale(1.15)
    canvas.setExtent(rect)
    canvas.refresh()


def zoom_to_wedges(iface, recs):
    """Centre the map on a group of wedges (one site) and flash them all."""
    if not recs:
        return
    canvas = iface.mapCanvas()
    src = QgsCoordinateReferenceSystem("EPSG:4326")
    geoms = []
    for rec in recs:
        pts = core.wedge_points(rec["lon"], rec["lat"], rec["azimuth"], rec["beam_width"], core.RADIUS_DEG)
        geoms.append(QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in pts]]))
    union = QgsGeometry.unaryUnion(geoms)
    g2 = QgsGeometry(union)
    g2.transform(QgsCoordinateTransform(src, canvas.mapSettings().destinationCrs(), QgsProject.instance()))
    box = g2.boundingBox()
    box.scale(4.0)
    canvas.setExtent(box)
    canvas.refresh()
    try:
        canvas.flashGeometries(geoms, src)
    except Exception:
        pass


def zoom_to_wedge(iface, rec):
    """Centre the map on one wedge and flash it."""
    canvas = iface.mapCanvas()
    src = QgsCoordinateReferenceSystem("EPSG:4326")
    pts = core.wedge_points(rec["lon"], rec["lat"], rec["azimuth"], rec["beam_width"], core.RADIUS_DEG)
    geom = QgsGeometry.fromPolygonXY([[QgsPointXY(x, y) for x, y in pts]])
    g2 = QgsGeometry(geom)
    g2.transform(QgsCoordinateTransform(src, canvas.mapSettings().destinationCrs(), QgsProject.instance()))
    box = g2.boundingBox()
    box.scale(4.0)
    canvas.setExtent(box)
    canvas.refresh()
    try:
        canvas.flashGeometries([geom], src)
    except Exception:
        pass
