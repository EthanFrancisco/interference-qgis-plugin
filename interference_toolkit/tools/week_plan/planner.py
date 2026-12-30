"""Spreads circles over the days of a week. Plain Python, so it can be tested outside QGIS."""
import math


def km(a, b):
    """Straight-line distance between two (lat, lon) places."""
    cos = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 111.32, (a[1] - b[1]) * 111.32 * cos)


def shortlist(cands, taken, count):
    """The best candidates that don't look at the same ground twice.

    cands = [{"score", "at": (lat, lon), "radius": metres, ...}]. taken = (lat, lon, radius in km) of the circles that
    are there already. The centre of a circle must lie outside every other circle.
    """
    out, used = [], list(taken)
    for c in sorted(cands, key=lambda c: -c["score"]):
        if len(out) >= count:
            break
        radius = c["radius"] / 1000.0
        if all(km(c["at"], u) >= max(radius, u[2]) for u in used):
            out.append(c)
            used.append((*c["at"], radius))
    return out


def spread(cands, days, fits):
    """Give the candidates a day. days = {day: [stops already there]}, in order. fits(stops) tells if one team can
    do these stops in a day. Returns {day: [candidates]}.

    A day starts with the best candidate that is left and then takes good ones nearby, so a day stays in one area.
    A day that already has stops grows around them.
    """
    left = sorted(cands, key=lambda c: -c["score"])
    plan = {}
    for day, there in days.items():
        stops, new = list(there), []
        refused = set()
        while left:
            open_ = [c for c in left if id(c) not in refused]
            if not open_:
                break
            if stops:
                pick = max(open_, key=lambda c: c["score"] / (1.0 + min(km(c["at"], s["at"]) for s in stops) / 5.0))
            else:
                pick = open_[0]
            # one circle can be over a limit by itself, for example with very many sources. It still needs a day
            if stops and not fits(stops + [pick]):
                refused.add(id(pick))
                continue
            stops.append(pick)
            new.append(pick)
            left.remove(pick)
        plan[day] = new
    return plan
