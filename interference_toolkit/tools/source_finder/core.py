"""Finds where outside interference probably comes from. NumPy only, no QGIS imports, so it can be tested outside QGIS.

Every cell is a direction and a level. For each spot on a grid this asks how much better a source at that
spot explains the levels around it than no source does. Clean cells count too: they speak against a source
in front of them. The best spot is taken, what it explains is set aside, and the search goes on.
Each band is searched by itself, because a source on one band leaves the others clean.
"""
import heapq
import math

import numpy as np

STEP_M = 200.0            # grid spacing
TILE = 16                 # grid squares along one side of a tile
REACH_M = 5000.0          # a cell further away says nothing about a spot
NEAR_M = 2500.0           # spots further than this from every interfered cell are not searched
LIMIT_DBM = -105.0
AROUND_M = 6000.0         # the surroundings of a cell, to see whether a whole area is raised
AROUND_DBM = -108.0       # surroundings below this are normal, a strong source alone can lift them a little
AROUND_SHARE = 0.4        # warn when this share of the sectors there is interfered
AROUND_MIN = 30           # sectors that are needed to judge that
SLOPE = 35.0              # loss for ten times the distance, dB
BEAM = 65.0               # horizontal beam of a sector antenna, degrees
ODD_DB = 15.0             # interfered cells are spread over about this many dB
BACK = 23.0               # front to back, dB
X_LOW, X_STEP, X_COUNT = -140.0, 0.5, 211   # levels that a source can cause, worked out ahead (dBm)
BELOW = 90                # more steps than from the weakest to the strongest source: columns before X_LOW in that table, all the same: nothing arrives
STRENGTHS = np.arange(-125.0, -79.0, 5.0)   # level of the source at 1 km in the middle of the beam, dBm
COARSE = -1.0             # squares that score less in the first look are left out
OUTLIER = 0.08            # share of cells that are bad (or good) for a reason of their own
STRONG, FAIR, WEAK = 12.0, 8.0, 3.0         # score limits, set with tests/source_finder_check.py
MERGE_M = 500.0           # spots on different bands this close are one source
DEG_M = 111320.0
# stand-in levels when the weekly file has only the number of days
DAYS_DBM = (-114.0, -110.0, -108.0, -106.5, -104.5, -103.0, -101.0, -97.0)


turns = iter              # the plugin puts in_turns() here, so a click goes before the search


def rating(score, sites):
    """One mast gives a direction but no crossing point, so it never rates above Weak."""
    if sites < 2:
        return "Weak"
    return "Strong" if score >= STRONG else "Fair" if score >= FAIR else "Weak"


def _add_db(a, b):
    return 10 * np.log10(10 ** (a / 10) + 10 ** (b / 10))


def _log_fit(diff, sigma, odd):
    """Log likelihood of a difference. odd (per dB) is a floor, so that one odd cell cannot decide anything."""
    return np.log((1 - OUTLIER) * np.exp(-0.5 * (diff / sigma) ** 2) / (sigma * 2.5066) + odd)


class Band:
    """The sectors of one band. Cells on the same mast, in the same direction, are one sector (the worst level counts)."""

    def __init__(self, cells):
        sectors = {}
        for c in turns(cells):
            key = (round(c["lat"], 5), round(c["lon"], 5), tuple(sorted(int(round(a)) % 360 for a in c["azimuths"])))
            s = sectors.setdefault(key, {"level": c["level"], "cells": [], "sites": set()})
            s["level"] = max(s["level"], c["level"])
            s["cells"].append(c["cell"])
            s["sites"].add(c["bcf"])
        sectors = dict(sorted(sectors.items()))   # by latitude, so the sectors near a place are found fast
        self.sectors = list(sectors.values())
        self.lat = np.array([k[0] for k in sectors])
        self.lon = np.array([k[1] for k in sectors])
        self.level = np.array([s["level"] for s in self.sectors])
        n = max([len(k[2]) for k in sectors] or [1])
        self.az = np.array([(list(k[2]) + [k[2][0]] * n)[:n] for k in turns(sectors)], float).reshape(-1, n)
        clean = self.level[self.level < LIMIT_DBM]
        # the quiet level of this band; the lower half, so a busy network does not hide it
        quiet = float(np.percentile(clean, 40)) if len(clean) else -115.0
        usual = self.around()
        self.raised = np.nonzero(np.isfinite(usual))[0]
        self.floor = np.maximum(usual, min(quiet, -110.0))
        # where many cells are interfered, a few next to each other mean less
        self.odd = max(OUTLIER / 50.0, float((self.level >= LIMIT_DBM).mean()) / ODD_DB)
        self.gain = np.zeros((len(self.level), BELOW + X_COUNT), "f4")
        for n in turns(range(0, len(self.level), 4000)):
            self.explain(np.arange(n, min(n + 4000, len(self.level))))

    def around(self):
        """The usual level around each sector: 40% of the sectors nearby are below it.

        When a whole area goes bad on one band there is no local source, for example far-away stations that reach
        it over the air, or a timing fault. A source has to stand out from its surroundings, not from the network."""
        out = np.full(len(self.level), -np.inf)
        if not len(out):
            return out
        size = AROUND_M / 2
        cos = np.cos(np.radians(self.lat))
        tile = np.c_[np.floor(self.lat * DEG_M / size), np.floor(self.lon * DEG_M * cos / size)].astype(np.int64)
        for key, part in _groups(tile):
            lat, lon, c = self.lat[part].mean(), self.lon[part].mean(), cos[part[0]]
            a, b = np.searchsorted(self.lat, (lat - AROUND_M / DEG_M, lat + AROUND_M / DEG_M))
            near = np.hypot(self.lat[a:b] - lat, (self.lon[a:b] - lon) * c) * DEG_M < AROUND_M
            if near.sum() >= AROUND_MIN:
                usual = np.percentile(self.level[a:b][near], 40)
                if usual > AROUND_DBM:
                    out[part] = usual
        return out

    def raised_area(self):
        """{sites, bad, site, lat, lon} when a whole area is raised on this band, else None. site is one in the middle."""
        idx = self.raised
        if len(idx) < AROUND_MIN or (self.level[idx] >= LIMIT_DBM).mean() < AROUND_SHARE:
            return None
        lat, lon = float(np.median(self.lat[idx])), float(np.median(self.lon[idx]))
        cos = math.cos(math.radians(lat))
        mid = idx[np.argmin(np.hypot(self.lat[idx] - lat, (self.lon[idx] - lon) * cos))]
        sites = set().union(*(self.sectors[i]["sites"] for i in idx))
        bad = set().union(*(self.sectors[i]["sites"] for i in idx if self.level[i] >= LIMIT_DBM))
        return {"sites": len(sites), "bad": len(bad), "site": min(self.sectors[mid]["sites"]),
                "lat": float(self.lat[mid]), "lon": float(self.lon[mid])}

    def geometry(self, lat, lon, idx):
        """Path from spots to sectors: relative level (dB, 0 = 1 km, middle of the beam) and distance."""
        cos = math.cos(math.radians(float(np.mean(lat))))
        dx = ((lon[:, None] - self.lon[idx][None]) * DEG_M * cos).astype("f4")
        dy = ((lat[:, None] - self.lat[idx][None]) * DEG_M).astype("f4")    # half the size, twice as fast
        r = np.hypot(dx, dy)
        bearing = np.degrees(np.arctan2(dx, dy))
        gain = np.full(r.shape, -BACK, "f4")
        for k in range(self.az.shape[1]):
            off = bearing - self.az[idx, k][None].astype("f4")
            off = np.abs(off - 360 * np.rint(off / 360))
            gain = np.maximum(gain, -np.minimum(12 * (off / BEAM) ** 2, BACK))
        return -SLOPE * np.log10(np.maximum(r, 80.0) / 1000.0) + gain, r

    def explain(self, idx, floor=None):
        """Set the quiet level of these sectors, and work out ahead how well every level from a source fits them.

        gain[sector, step] is how much better the sector is explained when a source reaches it with
        X_LOW + step * X_STEP dBm. Looking this up is many times faster than working it out for every spot."""
        if floor is not None:
            self.floor[idx] = floor
        quiet, level = self.floor[idx][:, None], self.level[idx][:, None]
        want = _add_db(quiet, X_LOW + X_STEP * np.arange(X_COUNT)[None])
        gain = (_log_fit(level - want, 4.0 + np.minimum(want - quiet, 8.0) * 0.5, self.odd)
                - _log_fit(level - quiet, 4.0, self.odd))
        self.gain[idx] = np.concatenate([np.repeat(gain[:, :1], BELOW, axis=1), gain], axis=1)

    def score(self, lat, lon, idx, strengths=STRENGTHS):
        """For each spot: how much better a source there explains the sectors, and its strength."""
        base, r = self.geometry(lat, lon, idx)
        weight = np.exp(-np.maximum(r - 2500.0, 0) / 1000.0) * (r < REACH_M)
        # only pairs that matter: near enough, and not so weak that nothing would change even at full strength
        pairs = np.flatnonzero((weight > 0) & (base + strengths[-1] > X_LOW))
        a = pairs // len(idx)
        weight = weight.ravel()[pairs]
        step = np.rint((base.ravel()[pairs] - X_LOW) / X_STEP).astype(np.int64)
        # places in the table as one long row, for the weakest source. A stronger one is the same place some steps further
        steps = [round(float(k) / X_STEP) for k in strengths]
        at = idx[pairs - a * len(idx)] * self.gain.shape[1] + step + BELOW + steps[0]
        table = self.gain.ravel()
        starts = np.flatnonzero(np.r_[True, a[1:] != a[:-1]]) if len(a) else a
        rows = np.zeros((len(strengths), len(lat)))
        for n, k in enumerate(steps):
            if len(a):
                rows[n, a[starts]] = np.add.reduceat(table[k - steps[0]:].take(at) * weight, starts)
        top = rows.max(0)
        # averaged over the strengths, so having many to choose from is no advantage
        return top + np.log(np.exp(rows - top).mean(0)), strengths[rows.argmax(0)]


def _groups(tile):
    """(tile, positions) for each different row of an array of tiles."""
    order = np.lexsort((tile[:, 1], tile[:, 0]))
    cuts = np.nonzero(np.any(np.diff(tile[order], axis=0) != 0, axis=1))[0] + 1
    return [(tuple(tile[p[0]]), p) for p in np.split(order, cuts)]


def _tiles(band, dlat, dlon):
    """Grid squares near at least two interfered masts, by tile: {(row, col): squares}."""
    near = int(math.ceil(NEAR_M / STEP_M))
    i, j = np.mgrid[-near:near + 1, -near:near + 1]
    keep = i * i + j * j <= near * near
    i, j = i[keep], j[keep]
    bad = band.level >= LIMIT_DBM
    masts = np.unique(np.c_[band.lat[bad], band.lon[bad]], axis=0)
    if not len(masts):
        return {}
    r = (np.rint(masts[:, 0] / dlat).astype(np.int64)[:, None] + i).ravel()
    c = (np.rint(masts[:, 1] / dlon).astype(np.int64)[:, None] + j).ravel()
    wide = 1 << 32
    spots, count = np.unique((r + (1 << 24)) * wide + c + (1 << 24), return_counts=True)
    spots = spots[count >= 2]                 # a single mast has no crossing point to search for
    rc = np.c_[spots // wide - (1 << 24), spots % wide - (1 << 24)]
    tile = rc // TILE
    order = np.lexsort((tile[:, 1], tile[:, 0]))
    rc, tile = rc[order], tile[order]
    cuts = np.nonzero(np.any(np.diff(tile, axis=0) != 0, axis=1))[0] + 1
    return {tuple(int(v) for v in t[0]): part for t, part in zip(np.split(tile, cuts), np.split(rc, cuts)) if len(part)}


def _first_look(band, rc, idx, dlat, dlon):
    """Scores of the squares of one tile. Every second square is tried first, and the ones in between only
    where that shows something. Returns the squares worth keeping and their scores and strengths."""
    coarse = (rc % 2 == 0).all(1)
    if not coarse.any():
        coarse[:] = True
    first = band.score(rc[coarse, 0] * dlat, rc[coarse, 1] * dlon, idx, STRENGTHS[1::2])[0]
    score, strength = np.full(len(rc), -99.0), np.zeros(len(rc))
    good = rc[coarse][first > COARSE]
    if len(good):
        close = np.abs(rc[:, None] - good[None]).max(2).min(1) <= 1
        score[close], strength[close] = band.score(rc[close, 0] * dlat, rc[close, 1] * dlon, idx)
    keep = score > COARSE
    return rc[keep], score[keep], strength[keep]


def _search(band, name, dlat, dlon, tick, limit):
    """tick gets the share of this band that is done, 0 to 1."""
    tiles = _tiles(band, dlat, dlon)
    place, squares, queue = {}, {}, []
    reach = REACH_M + TILE * STEP_M * 0.71 + 1.0      # to the corner of a tile

    def look(item):
        key, rc = item
        lat, lon = (key[0] + 0.5) * TILE * dlat, (key[1] + 0.5) * TILE * dlon
        cos = math.cos(math.radians(lat))
        a, b = np.searchsorted(band.lat, (lat - reach / DEG_M, lat + reach / DEG_M))
        idx = a + np.nonzero(np.hypot(band.lat[a:b] - lat, (band.lon[a:b] - lon) * cos) * DEG_M < reach)[0]
        return key, idx, _first_look(band, rc, idx, dlat, dlon)

    def enter(key, score, strength):
        i = int(score.argmax())
        if score[i] >= WEAK:
            heapq.heappush(queue, (-float(score[i]), key, i, float(strength[i])))

    for n, (key, idx, (rc, score, strength)) in enumerate(map(look, tiles.items())):
        tick(0.85 * (n + 1) / len(tiles))
        if not len(rc):
            continue
        place[key], squares[key] = idx, rc
        enter(key, score, strength)

    found, dirty = [], set()
    while queue and len(found) < limit:
        top, key, i, strength = heapq.heappop(queue)
        idx, rc = place[key], squares[key]
        if key in dirty:
            # a source found since then explains part of this tile, so score it again before trusting it
            dirty.discard(key)
            enter(key, *band.score(rc[:, 0] * dlat, rc[:, 1] * dlon, idx))
            continue
        tick(0.85 + 0.15 * len(found) / limit)
        # a closer look around the best spot
        fine = np.arange(-1.0, 1.01, 0.25)
        la, lo = [g.ravel() for g in np.meshgrid((rc[i, 0] + fine) * dlat, (rc[i, 1] + fine) * dlon)]
        s, k = band.score(la, lo, idx)
        i = int(s.argmax())
        lat, lon, score, strength = float(la[i]), float(lo[i]), float(s[i]), float(k[i])
        base, dist = band.geometry(np.array([lat]), np.array([lon]), idx)
        want = _add_db(band.floor[idx], base[0] + strength)
        # sectors this source explains: interfered, near enough, and lifted well above the quiet level
        hit = [int(j) for j, w, d in zip(idx, want, dist[0])
               if band.level[j] >= LIMIT_DBM and w - band.floor[j] >= 4 and w >= LIMIT_DBM - 8 and d < REACH_M]
        found.append({"lat": lat, "lon": lon, "score": score, "bands": [name],
                      "cells": sorted({c for j in hit for c in band.sectors[j]["cells"]}),
                      "sites": sorted({b for j in hit for b in band.sectors[j]["sites"] if b})})
        near = dist[0] < REACH_M
        changed = np.zeros(len(band.floor), bool)
        changed[idx] = near & (want - band.floor[idx] > 1)
        band.explain(idx[near], want[near])
        enter(key, *band.score(rc[:, 0] * dlat, rc[:, 1] * dlon, idx))
        span = int(math.ceil(2 * reach / (TILE * STEP_M)))
        for a in range(key[0] - span, key[0] + span + 1):
            for b in range(key[1] - span, key[1] + span + 1):
                if (a, b) != key and (a, b) in place and changed[place[(a, b)]].any():
                    dirty.add((a, b))
    return found


def distance_m(lat1, lon1, lat2, lon2):
    cos = math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot((lat1 - lat2) * DEG_M, (lon1 - lon2) * DEG_M * cos)


def find_sources(cells, tick=None, limit=150, raised=None):
    """cells = [{cell, bcf, lat, lon, azimuths, band, level (dBm)}], clean cells included.

    Returns the sources, best first. raised, if given, is a list that gets the areas where a whole band is bad.
    """
    tick = tick or (lambda done, total: None)
    bad = [c for c in cells if c["level"] >= LIMIT_DBM]
    if not bad:
        return []
    dlat = STEP_M / DEG_M
    dlon = STEP_M / (DEG_M * math.cos(math.radians(sum(c["lat"] for c in bad) / len(bad))))
    bands, found = {}, []
    for c in turns(cells):
        bands.setdefault(c["band"] or "", []).append(c)
    todo = sorted({c["band"] or "" for c in bad})
    for n, name in enumerate(todo):
        tick(n, len(todo))
        band = Band(bands[name])
        area = band.raised_area() if raised is not None else None
        if area:
            raised.append(dict(area, band=name))
        found += _search(band, name or "?", dlat, dlon, lambda share: tick(n + share, len(todo)), limit)
    found.sort(key=lambda s: -s["score"])
    out = []
    for s in found:
        for o in out:
            if s["bands"][0] not in o["bands"] and distance_m(s["lat"], s["lon"], o["lat"], o["lon"]) < MERGE_M:
                o["score"] += s["score"]          # two bands agree on one place
                o["bands"] += s["bands"]
                o["cells"] = sorted(set(o["cells"]) | set(s["cells"]))
                o["sites"] = sorted(set(o["sites"]) | set(s["sites"]))
                break
        else:
            out.append(s)
    out = [s for s in out if len(s["cells"]) >= 2]    # one cell alone cannot point to a place
    out.sort(key=lambda s: -s["score"])
    for s in out:
        s["rating"] = rating(s["score"], len(s["sites"]))
    return out
