"""Finds where outside interference probably comes from. NumPy only, no QGIS imports, so it can be tested outside QGIS.

Every cell is a direction and a level. For each spot on a grid this asks how much better a source at that
spot explains the levels around it than no source does. Clean cells count too: they speak against a source
in front of them. The best spot is taken, what it explains is set aside, and the search goes on.
Each band is searched by itself, because a source on one band leaves the others clean.
"""
import math

import numpy as np

STEP_M = 200.0            # grid spacing
TILE = 20                 # grid squares along one side of a tile
REACH_M = 5000.0          # a cell further away says nothing about a spot
NEAR_M = 2500.0           # spots further than this from every interfered cell are not searched
LIMIT_DBM = -105.0
SLOPE = 35.0              # loss for ten times the distance, dB
BEAM = 65.0               # horizontal beam of a sector antenna, degrees
BACK = 23.0               # front to back, dB
STRENGTHS = np.arange(-125.0, -79.0, 5.0)   # level of the source at 1 km in the middle of the beam, dBm
OUTLIER = 0.08            # share of cells that are bad (or good) for a reason of their own
STRONG, FAIR, WEAK = 12.0, 6.0, 3.0         # score limits, set with tests/source_finder_check.py
MERGE_M = 500.0           # spots on different bands this close are one source
DEG_M = 111320.0
# stand-in levels when the weekly file has only the number of days
DAYS_DBM = (-114.0, -110.0, -108.0, -106.5, -104.5, -103.0, -101.0, -97.0)


def rating(score, sites):
    """One mast gives a direction but no crossing point, so it never rates above Weak."""
    if sites < 2:
        return "Weak"
    return "Strong" if score >= STRONG else "Fair" if score >= FAIR else "Weak"


def _add_db(a, b):
    return 10 * np.log10(10 ** (a / 10) + 10 ** (b / 10))


def _log_fit(diff, sigma):
    """Log likelihood of a difference, with a floor so that one odd cell cannot decide anything."""
    return np.log((1 - OUTLIER) * np.exp(-0.5 * (diff / sigma) ** 2) / (sigma * 2.5066) + OUTLIER / 50.0)


class Band:
    """The sectors of one band. Cells on the same mast, in the same direction, are one sector (the worst level counts)."""

    def __init__(self, cells):
        sectors = {}
        for c in cells:
            key = (round(c["lat"], 5), round(c["lon"], 5), tuple(sorted(int(round(a)) % 360 for a in c["azimuths"])))
            s = sectors.setdefault(key, {"level": c["level"], "cells": [], "sites": set()})
            s["level"] = max(s["level"], c["level"])
            s["cells"].append(c["cell"])
            s["sites"].add(c["bcf"])
        self.sectors = list(sectors.values())
        self.lat = np.array([k[0] for k in sectors])
        self.lon = np.array([k[1] for k in sectors])
        self.level = np.array([s["level"] for s in self.sectors])
        n = max([len(k[2]) for k in sectors] or [1])
        self.az = np.array([(list(k[2]) + [k[2][0]] * n)[:n] for k in sectors], float).reshape(-1, n)
        clean = self.level[self.level < LIMIT_DBM]
        # the quiet level of this band; the lower half, so a busy network does not hide it
        quiet = float(np.percentile(clean, 40)) if len(clean) else -115.0
        self.floor = np.full(len(self.level), min(quiet, -110.0))

    def geometry(self, lat, lon, idx):
        """Path from spots to sectors: relative level (dB, 0 = 1 km, middle of the beam) and distance."""
        cos = math.cos(math.radians(float(np.mean(lat))))
        dx = (lon[:, None] - self.lon[idx][None]) * DEG_M * cos
        dy = (lat[:, None] - self.lat[idx][None]) * DEG_M
        r = np.hypot(dx, dy)
        bearing = np.degrees(np.arctan2(dx, dy))
        gain = np.full(r.shape, -BACK)
        for k in range(self.az.shape[1]):
            off = np.abs((bearing - self.az[idx, k][None] + 180) % 360 - 180)
            gain = np.maximum(gain, -np.minimum(12 * (off / BEAM) ** 2, BACK))
        return -SLOPE * np.log10(np.maximum(r, 80.0) / 1000.0) + gain, r

    def score(self, lat, lon, idx):
        """For each spot: how much better a source there explains the sectors, and its strength."""
        base, r = self.geometry(lat, lon, idx)
        base, r = base.astype("f4"), r.astype("f4")        # half the size, twice as fast
        floor, level = self.floor[idx][None].astype("f4"), self.level[idx][None].astype("f4")
        floor_mw, base_mw = 10 ** (floor / 10), 10 ** (base / 10)
        weight = np.exp(-np.maximum(r - 2500.0, 0) / 1000.0) * (r < REACH_M)
        none = _log_fit(level - floor, 4.0)
        rows = []
        for k in STRENGTHS:
            want = 10 * np.log10(floor_mw + base_mw * np.float32(10 ** (k / 10)))
            rows.append(((_log_fit(level - want, 4.0 + np.minimum(want - floor, 8) * np.float32(0.5)) - none) * weight).sum(1))
        rows = np.array(rows, float)
        top = rows.max(0)
        # averaged over the strengths, so having many to choose from is no advantage
        return top + np.log(np.exp(rows - top).mean(0)), STRENGTHS[rows.argmax(0)]


def _tiles(band, dlat, dlon):
    """Grid squares near at least two interfered masts, by tile: {(row, col): squares}."""
    out = {}
    near = int(math.ceil(NEAR_M / STEP_M))
    ring = [(i, j) for i in range(-near, near + 1) for j in range(-near, near + 1) if i * i + j * j <= near * near]
    spots = {}
    for lat, lon in {(a, b) for a, b, v in zip(band.lat, band.lon, band.level) if v >= LIMIT_DBM}:
        r, c = int(round(lat / dlat)), int(round(lon / dlon))
        for i, j in ring:
            spots[(r + i, c + j)] = spots.get((r + i, c + j), 0) + 1
    for (r, c), masts in spots.items():
        if masts >= 2:                        # a single mast has no crossing point to search for
            out.setdefault((r // TILE, c // TILE), []).append((r, c))
    return {k: np.array(sorted(v)) for k, v in out.items()}


def _search(band, name, dlat, dlon, heat, tick, limit):
    tiles = _tiles(band, dlat, dlon)
    place, best = {}, {}
    half_deg = TILE * dlat / 2
    for key, rc in tiles.items():
        lat, lon = rc[:, 0] * dlat, rc[:, 1] * dlon
        clat, clon = lat.mean(), lon.mean()
        cos = math.cos(math.radians(clat))
        far = np.hypot((band.lat - clat), (band.lon - clon) * cos) * DEG_M
        place[key] = (lat, lon, np.nonzero(far < REACH_M + half_deg * DEG_M * 1.5)[0])

    def work(key):
        lat, lon, idx = place[key]
        score, strength = band.score(lat, lon, idx)
        i = int(score.argmax())
        best[key] = (float(score[i]), lat[i], lon[i], float(strength[i]))
        for (r, c), s in zip(tiles[key], score):
            if s > 1.0 and s > heat.get((int(r), int(c)), 0):
                heat[(int(r), int(c))] = float(s)

    for n, key in enumerate(place):
        work(key)
        tick(n + 1, len(place), name)
    found = []
    while best and len(found) < limit:
        key = max(best, key=lambda k: best[k][0])
        score, lat, lon, strength = best[key]
        if score < WEAK:
            break
        # a closer look around the best spot
        fine = np.arange(-1.0, 1.01, 0.25)
        la, lo = [g.ravel() for g in np.meshgrid(lat + fine * dlat, lon + fine * dlon)]
        idx = place[key][2]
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
        band.floor[idx] = np.where(near, want, band.floor[idx])
        for other in place:
            if abs(other[0] - key[0]) <= 3 and abs(other[1] - key[1]) <= 3 and changed[place[other][2]].any():
                work(other)
        tick(len(place), len(place), name)
    return found


def distance_m(lat1, lon1, lat2, lon2):
    cos = math.cos(math.radians((lat1 + lat2) / 2))
    return math.hypot((lat1 - lat2) * DEG_M, (lon1 - lon2) * DEG_M * cos)


def find_sources(cells, tick=None, limit=150):
    """cells = [{cell, bcf, lat, lon, azimuths, band, level (dBm)}], clean cells included.

    Returns (sources, heat, (dlat, dlon)). sources are sorted best first. heat maps a grid square
    (row, col) to its best score; its middle is at lat = row * dlat, lon = col * dlon.
    """
    tick = tick or (lambda done, total, band: None)
    bad = [c for c in cells if c["level"] >= LIMIT_DBM]
    if not bad:
        return [], {}, (0.0, 0.0)
    dlat = STEP_M / DEG_M
    dlon = STEP_M / (DEG_M * math.cos(math.radians(sum(c["lat"] for c in bad) / len(bad))))
    bands, found, heat = {}, [], {}
    for c in cells:
        bands.setdefault(c["band"] or "", []).append(c)
    for name in sorted({c["band"] or "" for c in bad}):
        found += _search(Band(bands[name]), name or "?", dlat, dlon, heat, tick, limit)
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
    return out, heat, (dlat, dlon)
