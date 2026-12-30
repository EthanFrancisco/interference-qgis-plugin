"""Finds sources from the day pattern: cells that go bad and recover on the same days, over some weeks.

The search in core.py looks at one level for each cell, and needs several cells that are interfered. This one also
uses cells that are only a little raised, as long as they move together with an interfered one. The strength
differences inside such a group, and the cells around it that stay quiet, give a place and how sure it is.
NumPy only, no QGIS imports. Checked with experiments/four_weeks.py.
"""
import math

import numpy as np

from ...history import MISSING
from . import core
from .core import BACK, BEAM, DEG_M, LIMIT_DBM, SLOPE

MIN_DAYS = 14             # with fewer days too many cells look alike by accident
REACH_M = 6000.0          # how far from an interfered cell the group can reach
ALIKE = 0.7               # correlation of the daily levels
MOVES_DB = 1.8            # a cell in the group moves at least this much, a quiet one less than STILL_DB
STILL_DB = 1.6
QUIET_DBM = -109.0
AREA_DB = 1.0             # a day is left out when the middle of the cells around is raised by this much
DAYS_LEFT = 0.5
AREA_SHARE = 0.35         # when more of the cells around move together, it is not one source
SPREAD_M = 1000.0         # a place is only reported when it is this sure
APART_M = 1500.0
GRID_M = 250.0
MOST, MOST_QUIET = 40, 120                # cells of a group, and quiet ones around it, that are used
STRENGTHS = np.arange(-125.0, -79.0, 4.0)


def join(weeks, names):
    """The daily levels of these cells in a row of weeks: an array of cells x days, NaN where nothing is known.
    weeks = [(names, days, bytes)] of History.daily(), oldest first."""
    parts = []
    for have, days, levels in weeks:
        levels = np.frombuffer(levels, "u1").reshape(-1, days)
        at = {n: i for i, n in enumerate(core.turns(have))}
        rows = np.array([at.get(n, -1) for n in core.turns(names)], dtype=np.int64)
        part = np.full((len(names), levels.shape[1]), np.nan, "f4")
        ok = rows >= 0
        values = levels[rows[ok]].astype("f4")
        values[values == MISSING] = np.nan
        part[ok] = values / 2 - 140
        parts.append(part)
    return np.concatenate(parts, axis=1)


class Sectors:
    """The sectors of one band with their daily levels. Of cells that share a mast and a direction the worst counts."""

    def __init__(self, cells, daily):
        best = {}
        for n, c in enumerate(core.turns(cells)):
            key = (round(c["lat"], 5), round(c["lon"], 5), tuple(sorted(int(round(a)) % 360 for a in c["azimuths"])))
            if key not in best or cells[best[key]]["level"] < c["level"]:
                best[key] = n
        order = [best[k] for k in sorted(best)]             # by latitude
        self.cells = [cells[n] for n in order]
        X = np.clip(daily[order], -118, -90)
        self.level = np.array([c["level"] for c in self.cells])
        self.X = np.where(np.isnan(X), np.nanmean(X, axis=1, keepdims=True), X)
        self.sd, self.middle = self.X.std(1), np.median(self.X, axis=1)      # when no day is left out
        self.masts = {}                       # place -> what group() found out about the days there
        self.lat = np.array([c["lat"] for c in self.cells])
        self.lon = np.array([c["lon"] for c in self.cells])
        self.cos = np.cos(np.radians(self.lat))
        n = max(len(c["azimuths"]) for c in self.cells)
        self.az = np.array([(list(c["azimuths"]) + [c["azimuths"][0]] * n)[:n] for c in core.turns(self.cells)], "f4").reshape(-1, n)

    def around(self, i):
        """(cells near cell i, the usual level there on each day, the days that count). All sectors of a mast share it."""
        place = float(self.lat[i]), float(self.lon[i])
        if place not in self.masts:
            idx = self.near(i)
            usual = np.median(self.X[idx], axis=0)
            self.masts[place] = idx.astype("i4"), usual, usual < np.median(usual) + AREA_DB
        return self.masts[place]

    def near(self, i):
        a, b = np.searchsorted(self.lat, (self.lat[i] - REACH_M / DEG_M, self.lat[i] + REACH_M / DEG_M))
        d = np.hypot(self.lat[a:b] - self.lat[i], (self.lon[a:b] - self.lon[i]) * self.cos[i]) * DEG_M
        return a + np.nonzero(d < REACH_M)[0]

    def group(self, i):
        """(cells that move together with cell i, quiet cells around it, levels of the first on a bad day), or None."""
        # days when the whole area is raised, for example by far-away stations, say nothing about a source here
        idx, usual, use = self.around(i)
        if use.sum() < max(MIN_DAYS, DAYS_LEFT * len(use)):
            return None
        X = self.X[idx]
        if use.all():
            sd, level = self.sd[idx], self.middle[idx]
        else:
            X, usual = X[:, use], usual[use]
            sd, level = X.std(1), np.median(X, axis=1)
        # what all the cells around share, such as the busy days of the week, is not a source either
        Z = X - usual
        Z = Z - Z.mean(1, keepdims=True)
        Z = Z / np.maximum(np.linalg.norm(Z, axis=1, keepdims=True), 1e-9)
        me = int(np.searchsorted(idx, i))
        like = Z @ Z[me]
        alike = (like > ALIKE) & (sd > MOVES_DB)
        if alike.sum() < 2 or (len(idx) >= 30 and alike.mean() > AREA_SHARE):
            return None
        g = idx[alike]
        if len({(self.lat[j], self.lon[j]) for j in g}) < 2:
            return None                       # one mast alone does not point to a place
        g = idx[alike][np.argsort(-like[alike], kind="stable")[:MOST]]
        g = np.sort(g)
        return g, idx[(sd < STILL_DB) & (level < QUIET_DBM)], np.percentile(self.X[g][:, use], 70, axis=1)

    def place(self, g, quiet, up, grid=GRID_M):
        """(lat, lon, spread in metres): the middle of the likely places of a group."""
        lat0, lon0 = float(self.lat[g].mean()), float(self.lon[g].mean())
        kx = DEG_M * math.cos(math.radians(lat0))
        s = np.arange(-5000, 5001, grid, dtype="f4")
        gx, gy = (v.ravel() for v in np.meshgrid(s, s))

        def path(idx):
            dx = gx[:, None] - ((self.lon[idx] - lon0) * kx).astype("f4")
            dy = gy[:, None] - ((self.lat[idx] - lat0) * DEG_M).astype("f4")
            bearing = np.degrees(np.arctan2(dx, dy))
            gain = np.full(dx.shape, -BACK, "f4")
            for k in range(self.az.shape[1]):
                off = bearing - self.az[idx, k]
                off = np.abs(off - 360 * np.rint(off / 360))
                gain = np.maximum(gain, -np.minimum(12 * (off / BEAM) ** 2, BACK))
            return -SLOPE * np.log10(np.maximum(np.hypot(dx, dy), 80) / 1000) + gain

        if len(quiet) > MOST_QUIET:
            far = np.hypot((self.lon[quiet] - lon0) * kx, (self.lat[quiet] - lat0) * DEG_M)
            quiet = quiet[np.argsort(far, kind="stable")[:MOST_QUIET]]
        base, other = path(g), path(quiet)
        up, total = up.astype("f4"), []
        for v in STRENGTHS.astype("f4"):
            fit = np.log(0.92 / 20 * np.exp(-0.5 * ((up - base - v) / 8) ** 2) + 0.08 / 60).sum(1)
            # a quiet cell should not get more than its own noise from here
            total.append(fit + np.log(0.05 + 0.95 / (1 + np.exp((other + v + 113) / 4.5))).sum(1))
        t = np.array(total, "f8")
        p = np.exp(t - t.max()).sum(0)
        p /= p.sum()
        x, y = float((p * gx).sum()), float((p * gy).sum())
        spread = float(np.sqrt((p * ((gx - x) ** 2 + (gy - y) ** 2)).sum()))
        return lat0 + y / DEG_M, lon0 + x / kx, spread


def find(cells, daily, tick=None):
    """cells as for core.find_sources(), daily = join(...) for them. Returns the places, surest first:
    [{lat, lon, spread, bands, cells, sites}]."""
    tick = tick or (lambda done, total: None)
    known = np.isfinite(daily).sum(1)
    bands = {}
    for n, c in enumerate(core.turns(cells)):
        if known[n] >= max(MIN_DAYS, 0.7 * daily.shape[1]):
            bands.setdefault(c["band"] or "", []).append(n)
    todo, out = [], []
    for name in sorted(bands):
        s = Sectors([cells[n] for n in bands[name]], daily[bands[name]])
        seeds = np.nonzero(s.level >= LIMIT_DBM)[0]
        todo.append((name, s, seeds[np.argsort(-s.level[seeds], kind="stable")]))
    total, done = sum(len(t[2]) for t in todo), 0
    for name, s, seeds in todo:
        spots, seen, placed = [], set(), set()
        for i in seeds:
            tick(done, total)
            done += 1
            if int(i) in placed:
                continue
            found = s.group(int(i))
            if found is None or found[0].tobytes() in seen:
                continue
            seen.add(found[0].tobytes())
            # most groups give no place, and a rough look is enough to see that
            if s.place(*found, grid=2 * GRID_M)[2] > 1.3 * SPREAD_M:
                continue
            lat, lon, spread = s.place(*found)
            if spread < SPREAD_M:
                spots.append((spread, lat, lon, found[0]))
                placed.update(int(j) for j in found[0])
        kept = []
        for spread, lat, lon, g in sorted(spots, key=lambda v: v[0]):
            if all(math.hypot(lat - k["lat"], (lon - k["lon"]) * math.cos(math.radians(lat))) * DEG_M > APART_M for k in kept):
                kept.append({"lat": lat, "lon": lon, "spread": spread, "bands": [name or "?"],
                             "cells": sorted({s.cells[j]["cell"] for j in g if s.level[j] >= LIMIT_DBM}),
                             "sites": sorted({s.cells[j]["bcf"] for j in g if s.cells[j]["bcf"]})})
        out += kept
    return sorted(out, key=lambda k: k["spread"])
