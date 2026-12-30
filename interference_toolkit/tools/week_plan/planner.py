"""Spreads circles over the days of a week. Plain Python, so it can be tested outside QGIS."""
import datetime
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


def good_day(c, day, later):
    """How good this day is for the site, next to the best of the days that are left: 1 = no better one."""
    shares = c.get("weekdays")
    if not shares:
        return 1.0
    on = {d: shares[datetime.date.fromisoformat(d).weekday()] for d in later}
    best = max((v for v in on.values() if v is not None), default=None)
    return 1.0 if not best or on[day] is None else on[day] / best


def spread(cands, days, fits):
    """Give the candidates a day. days = {day: [stops already there]}, in order. fits(stops) tells if one team can
    do these stops in a day. Returns {day: [candidates]}.

    A day starts with the best candidate that is left and then takes good ones nearby, so a day stays in one area.
    A day that already has stops grows around them. A site that is quiet on some weekdays waits for a day on which it is
    usually bad. When those are full, it gets any day that has room.
    """
    left = sorted(cands, key=lambda c: -c["score"])
    order = list(days)
    plan = {day: [] for day in order}
    for patient in (True, False):
        for n, day in enumerate(order):
            stops = list(days[day]) + plan[day]
            worth = {id(c): good_day(c, day, order[n:]) if patient else 1.0 for c in left}
            refused = {i for i, w in worth.items() if w < 0.5}
            while True:
                open_ = [c for c in left if id(c) not in refused]
                if not open_:
                    break
                pick = max(open_, key=lambda c: c["score"] * worth[id(c)]
                           / (1.0 + min((km(c["at"], s["at"]) for s in stops), default=0.0) / 5.0))
                # one circle can be over a limit by itself, for example with very many sources. It still needs a day
                if stops and not fits(stops + [pick]):
                    refused.add(id(pick))
                    continue
                stops.append(pick)
                plan[day].append(pick)
                left.remove(pick)
    return plan
