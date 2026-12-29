"""Visited circles and what the weekly files say about them before and after the visit."""
import math
import sqlite3
from bisect import bisect_left, bisect_right

from qgis.core import QgsDistanceArea, QgsGeometry, QgsPointXY
from qgis.PyQt.QtCore import QDate

from ...history import key, proof
from ...layer_cache import finish

COLORS = {"Cleared": "#43a047", "Better": "#c0ca33", "Not yet": "#e53935", "Waiting": "#fb8c00", "Was clean": "#90a4ae",
          "Not in the file": "#b0bec5", "No week before": "#b0bec5"}
DEG_M = 111320.0


def ground(place, dlat):
    """Metres on the ground for this many degrees to the north."""
    area = QgsDistanceArea()
    area.setEllipsoid("WGS84")
    return area.measureLine(place, QgsPointXY(place.x(), place.y() + dlat))


def visited():
    """[{name, date, place, radius, note}] for each circle marked Visited in this project."""
    from ..site_circles import site_circles as sc
    out = []
    for layer in sc.circle_layers():
        if layer.customProperty("visit_status") != "Visited":
            continue
        name, planned = sc.circle_info(layer)
        days = [d for d in (QDate.fromString(str(t or ""), sc.DATE_FORMAT)
                            for t in (planned, layer.customProperty("visit_logged"))) if d.isValid()]
        if not days:
            continue
        # planned for one day and marked on another: the earlier one, as marking is often done later
        day = min(days)
        shape = sc.circle_shape(layer)
        box = shape.boundingBox()
        out.append({"name": name, "day": day, "date": day.toString(sc.DATE_FORMAT), "place": shape.centroid().asPoint(),
                    "dlat": box.height() / 2.0,
                    "radius": round(ground(shape.centroid().asPoint(), box.height() / 2.0), -1), "note": str(layer.customProperty("visit_note") or "")})
    return sorted(out, key=lambda c: c["day"].toJulianDay(), reverse=True)


def steps(history):
    """The builder of cases(). It gives None when a week is being saved right now."""
    try:
        return (yield from _cases(history))
    except sqlite3.OperationalError:
        return None


def cases(history):
    """Each visited circle with its result."""
    return finish(steps(history)) or []


def _cases(history):
    circles = visited()
    if not circles:
        return []
    yield
    yield from history.work("all_places")
    places = history.all_places()             # from south to north
    lats = [p[1] for p in places]
    out, found = [], []
    for c in circles:
        lat, lon = c["place"].y(), c["place"].x()
        cos, reach = math.cos(math.radians(lat)), c["dlat"] * DEG_M * 1.002
        band = places[bisect_left(lats, lat - reach / DEG_M):bisect_right(lats, lat + reach / DEG_M)]
        near = sorted((p for p in band if math.hypot((p[1] - lat) * DEG_M, (p[2] - lon) * DEG_M * cos) <= reach),
                      key=lambda p: key(p[0]))
        found.append((c, near))
    names = sorted({p[0] for _, near in found for p in near})
    for n in range(0, len(names), 60):        # reads the sites of all circles, and weeks_of() keeps them
        yield
        history.weeks_of(names[n:n + 60])
    for c, near in found:
        yield
        inside = [p[0] for p in near]
        week, year = c["day"].weekNumber()
        case = dict(c, sites=inside, week="%dWK%02d" % (year, week))
        case.update(proof(history.weeks_of(inside), case["week"]))
        case["spots"] = [(QgsPointXY(o, a), key(n)) for n, a, o in near]
        out.append(case)
    return out


def sources_now(c):
    """How many known sources are inside the circle now, in words. The team's layer holds active sources only."""
    from ..site_circles import site_circles as sc
    layers = sc.get_source_layers(sc.get_click_layers())
    if not layers:
        return ""
    shape = QgsGeometry.fromPolygonXY([sc.circle_ring(c["place"], c["radius"])])
    n = sum(len(sc.features_in_shape(layer, shape, sc.WGS)) for layer in layers)
    where = layers[0].name() if len(layers) == 1 else "%d layers" % len(layers)
    return "Known sources in the circle now: %d (%s)." % (n, where)


def explain(c):
    """The result in words. It says what was measured, not what caused it."""
    weeks = "%s with %s" % (c["before"], c["after"]) if c["after"] else c["before"]
    v = c["verdict"]
    if v == "No week before":
        return "No week from before the visit is saved. Add older weekly files to compare."
    if v == "Was clean":
        return "In %s, before the visit, no cell inside this circle was interfered." % c["before"]
    if v == "Waiting":
        return "%d cells were interfered in %s. The result shows once a week after %s is saved." % (c["bad"], c["before"], c["week"])
    if v == "Not in the file":
        return "The sites of this circle are not in the newest weekly file, so there is no result."
    text = "%d of %d cells recovered, comparing %s." % (c["cleared"], c["bad"], weeks)
    if c["unknown"]:
        text += " %d can't be checked: their site is not in the newer file." % c["unknown"]
    if c["new"]:
        text += " %d other cells in the circle are interfered now." % c["new"]
    return text


def after_text(r, c):
    if not c["after"]:
        return "waiting"
    return "not in the file" if r["after"] is None else "%d days" % r["after"]


def cell_color(r):
    return COLORS["Not in the file"] if r["after"] is None else COLORS["Not yet"] if r["after"] >= 4 else COLORS["Cleared"]
