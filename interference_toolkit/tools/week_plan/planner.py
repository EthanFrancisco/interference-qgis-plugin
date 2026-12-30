"""Spreads circles over the days of a week. Plain Python, so it can be tested outside QGIS."""
import datetime
import heapq
import math


def km(a, b):
    """Straight-line distance between two (lat, lon) places."""
    cos = math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot((a[0] - b[0]) * 111.32, (a[1] - b[1]) * 111.32 * cos)


class Ground:
    """The interfered sites in squares of about 1 km, to find those inside a circle without looking at all of them."""
    STEP = 0.01

    def __init__(self, sites):
        """sites = [{"at": (lat, lon), "score": interfered cells, "radius": metres, ...}]"""
        self.sites = sites
        self.squares, self.cells = {}, {}
        for n, s in enumerate(sites):
            at = self.square(*s["at"])
            self.squares.setdefault(at, []).append(n)
            self.cells[at] = self.cells.get(at, 0) + s["score"]
        self.around = {}                      # what each circle holds, worked out once
        self.most = {}                        # and what the circles of one square can hold at most

    def square(self, lat, lon):
        return math.floor(lat / self.STEP), math.floor(lon / self.STEP)

    def limit(self, at, radius):
        """No circle with its centre in the square of this place holds more cells than this. Much quicker than counting."""
        key = self.square(*at) + (radius,)
        if key not in self.most:
            dlat = radius / 111.0
            dlon = dlat / max(0.05, math.cos(math.radians(abs(at[0]) + self.STEP + dlat)))
            up, side = math.ceil(dlat / self.STEP), math.ceil(dlon / self.STEP)
            self.most[key] = sum(self.cells.get((y, x), 0) for y in range(key[0] - up, key[0] + up + 1)
                                 for x in range(key[1] - side, key[1] + side + 1))
        return self.most[key]

    def inside(self, at, radius):
        """Numbers of the sites within this many km."""
        dlat = radius / 111.0
        dlon = dlat / max(0.05, math.cos(math.radians(abs(at[0]) + dlat)))
        y0, x0 = self.square(at[0] - dlat, at[1] - dlon)
        y1, x1 = self.square(at[0] + dlat, at[1] + dlon)
        return [n for y in range(y0, y1 + 1) for x in range(x0, x1 + 1) for n in self.squares.get((y, x), ())
                if km(at, self.sites[n]["at"]) <= radius]

    def shortlist(self, taken, count):
        """See steps()."""
        steps = self.steps(taken, count)
        while True:
            try:
                next(steps)
            except StopIteration as last:
                return last.value

    def steps(self, taken, count):
        """The circles that together hold the most interfered cells, best first.

        taken = (lat, lon, radius in km) of the circles that are there already. What they or a better circle hold does
        not count again, and the centre of a circle lies outside every other circle.
        Returns copies of the sites, with the cells and sites that are new in their circle as score and covers.
        """
        gone = set()
        for t in taken:
            gone.update(self.inside(t[:2], t[2]))
        out, used, queue, tried = [], [], [], 0
        for n, s in enumerate(self.sites):
            if n in gone:
                continue
            known = self.around.get(n)
            queue.append((-(known[1] if known else self.limit(s["at"], s["radius"] / 1000.0)), -s["score"], n))
        heapq.heapify(queue)                  # by the most a circle can add. That only shrinks when others are chosen
        while queue and len(out) < count:
            most, own, n = heapq.heappop(queue)
            tried += 1
            if not tried % 50:                # the first time takes a moment, so a click can come in between
                yield
            s = self.sites[n]
            radius = s["radius"] / 1000.0
            if n in gone or any(km(s["at"], u) < max(radius, u[2]) for u in used) \
                    or any(km(s["at"], t) < radius for t in taken):
                continue
            if n not in self.around:
                members = self.inside(s["at"], radius)
                self.around[n] = (members, sum(self.sites[m]["score"] for m in members))
            new = [m for m in self.around[n][0] if m not in gone]
            score = sum(self.sites[m]["score"] for m in new)
            if queue and (-score, own, n) > queue[0]:
                heapq.heappush(queue, (-score, own, n))
                continue
            out.append(dict(s, score=score, covers=len(new)))
            used.append((*s["at"], radius))
            gone.update(new)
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
