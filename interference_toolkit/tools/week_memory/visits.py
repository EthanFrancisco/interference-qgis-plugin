"""Visited circles and what the weekly files say about them before and after the visit."""
import math
import sqlite3
from bisect import bisect_left, bisect_right

from qgis.core import QgsDistanceArea, QgsGeometry, QgsPointXY
from qgis.PyQt.QtCore import QDate

from ...history import key, proof
from ...layer_cache import finish

COLORS = {"Cleared": "#43a047", "Better": "#c0ca33", "Not yet": "#e53935", "Came back": "#ad1457", "Waiting": "#fb8c00",
          "Was clean": "#90a4ae", "Not in the file": "#b0bec5", "No week before": "#b0bec5", "No week after": "#b0bec5"}
DEG_M = 111320.0


def ground(place, dlat):
    """Metres on the ground for this many degrees to the north."""
    area = QgsDistanceArea()
    area.setEllipsoid("WGS84")
    return area.measureLine(place, QgsPointXY(place.x(), place.y() + dlat))


def week_key(day):
    week, year = day.weekNumber()
    return "%dWK%02d" % (year, week)


def visited():
    """[{name, date, place, radius, note}] for each visit in this project, also the earlier ones of a circle."""
    from ..site_circles import site_circles as sc
    out = []
    for layer in sc.circle_layers():
        name, planned = sc.circle_info(layer)
        visits = [(v.get("date"), v.get("logged"), v.get("note")) for v in sc.earlier_visits(layer)]
        if layer.customProperty("visit_status") == "Visited":
            visits.append((planned, layer.customProperty("visit_logged"), layer.customProperty("visit_note")))
        if not visits:
            continue
        shape = sc.circle_shape(layer)
        if shape.isEmpty():                   # its file is damaged or gone. The Schedule tab says so
            continue
        half = shape.boundingBox().height() / 2.0
        place = shape.centroid().asPoint()
        until = ""                            # the week of the next visit
        for planned, logged, note in reversed(visits):
            days = sc.visit_days(planned, logged)
            if not days:
                continue
            # planned for one day and marked on another: it was on one of them, or in between
            day, last = min(days), max(days)
            out.append({"name": name, "day": day, "last": last, "date": day.toString(sc.DATE_FORMAT), "place": place, "dlat": half,
                        "radius": round(ground(place, half), -1), "note": str(note or ""), "until": until})
            until = week_key(day)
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
        case = dict(c, sites=inside, week=week_key(c["day"]), last_week=week_key(c["last"]))
        weeks = history.weeks_of(inside)
        if c["until"]:                        # what came after the next visit says nothing about this one
            weeks = {w: v for w, v in weeks.items() if w < c["until"]}
        case.update(proof(weeks, case["week"], case["last_week"]))
        if c["until"] and case["verdict"] == "Waiting":
            case["verdict"] = "No week after"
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
        text = "%s interfered in %s. The result shows once a week after %s is saved." % (
            "1 cell was" if c["bad"] == 1 else "%d cells were" % c["bad"], c["before"], c["last_week"])
        if c["last_week"] != c["week"]:
            text += (" It was planned for %s and marked on %s, so only later weeks count. Were you there earlier? Use Edit > "
                     "Change date on the Sites page." % (c["date"], c["last"].toString("MM-dd-yyyy")))
        return text
    if v == "No week after":
        return "No full week is saved between this visit and the next one, so it has no result of its own."
    if v == "Not in the file":
        return "The sites of this circle are not in the newest weekly file, so there is no result."
    text = "%d of %d cells recovered, comparing %s." % (c["cleared"], c["bad"], weeks)
    if c["unknown"]:
        text += " %d can't be checked: their site is not in the newer file." % c["unknown"]
    if c["new"]:
        text += " %d other cells in the circle are interfered now." % c["new"]
    return text + since(c["results"])


def since(results):
    """What the weeks between the visit and now add to it."""
    clean = [v == "Cleared" for _, v in results]
    if not any(clean):
        return ""
    if not clean[-1]:
        if results[-1][1] != "Not yet":
            return ""
        last = max(n for n, v in enumerate(clean) if v)
        first = last
        while first and clean[first - 1]:
            first -= 1
        span = results[first][0] + (" to " + results[last][0] if last > first else "")
        return " The visit seemed to work: all were clean in %s. Then it came back." % span
    run = len(clean) - (max((n for n, v in enumerate(clean) if not v), default=-1) + 1)
    text = " Clean for 1 saved week so far." if run == 1 else " Clean for %d saved weeks in a row." % run
    bad = sum(1 for _, v in results[:len(clean) - run] if v == "Not yet")
    if bad and not any(clean[:len(clean) - run]):
        text += " Still interfered in the first %s after the visit, so something else may have ended it." % (
            "week" if bad == 1 else "%d weeks" % bad)
    return text


def after_text(r, c):
    if not c["after"]:
        return "waiting"
    return "not in the file" if r["after"] is None else "%d days" % r["after"]


def cell_color(r):
    return COLORS["Not in the file"] if r["after"] is None else COLORS["Not yet"] if r["after"] >= 4 else COLORS["Cleared"]
