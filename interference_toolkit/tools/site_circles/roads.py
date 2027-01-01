"""Driving routes from the road file (philippines.roads), without internet and without QGIS.

The file is made by roadpack.py from the packed one. It holds the roads in small tiles, so a route reads only
the tiles it passes. A Roads object belongs to the thread that made it.
"""
import heapq
import math
import os
import shutil
import sqlite3
import time
import zlib
from bisect import bisect_right

import numpy as np

try:
    from . import roadpack
except ImportError:              # used without the plugin, by the tests
    import roadpack

VERSION = "1"
GRID = 1e5                       # coordinates in the file are whole numbers of 0.00001 degree
# km/h that a car really makes there, in the order of CLASSES in build_roads.py: motorway, trunk, primary,
# secondary, tertiary, unclassified, unknown, residential, living_street, service, track
SPEED = (80, 45, 40, 35, 30, 22, 15, 18, 12, 12, 10)
PUBLIC = 9                       # classes from here on are service roads and tracks: driveways, parking, farm tracks
LOCAL = 6                        # classes from here on are used only near the start and the end of a leg
NEAR_KM = 4
CORNER_M = 15
FAR_KM = 5                       # a site further than this from every road gets a straight line
MOST = 900000                    # places to look at before giving up


class BadFile(Exception):
    """The road file can't be used. The text says why."""


class Stopped(Exception):
    pass


def check(path):
    """Raises BadFile unless this is a road file of this version."""
    try:
        db = sqlite3.connect("file:%s?mode=ro" % _quoted(path), uri=True)
        try:
            info = dict(db.execute("SELECT name, value FROM info"))
            db.execute("SELECT id, links, lines FROM tile LIMIT 1").fetchone()
            size = db.execute("PRAGMA page_count").fetchone()[0] * db.execute("PRAGMA page_size").fetchone()[0]
        finally:
            db.close()
    except sqlite3.Error:
        raise BadFile("This is not a road file, or not a complete one. Choose the file philippines.roads.")
    if info.get("version") != VERSION:
        raise BadFile("This road file is for another version of the plugin.")
    if os.path.getsize(path) < size:
        raise BadFile("This road file is not complete. Download it again.")
    return info


def _quoted(path):
    from urllib.parse import quote
    path = os.path.abspath(path).replace("\\", "/")
    # //server/share needs two more slashes, C:/ needs one
    return ("//" if path.startswith("//") else "" if path.startswith("/") else "/") + quote(path, safe="/:")


def about(path):
    """(info, packed) of a road file in either form. Raises BadFile."""
    try:
        return roadpack.head(path), True
    except roadpack.NotPacked as e:
        if str(e) == "cut":
            raise BadFile("This road file is not complete. Download it again.")
    return check(path), False


def install(source, target, stopped=lambda: False):
    """Put a road file in its place, unpacked. The old one stays until the new one is complete."""
    packed = about(source)[1]
    if os.path.exists(target) and os.path.samefile(source, target):
        return
    os.makedirs(os.path.dirname(target), exist_ok=True)
    part = target + ".part"
    try:
        if packed:
            try:
                whole = roadpack.unpack(source, part, stopped)
            except (ValueError, IndexError, EOFError, zlib.error, ImportError) + roadpack.damage() as e:
                raise BadFile("This road file could not be unpacked (%s). Download it again." % e)
            if not whole:
                raise Stopped()
        else:
            shutil.copyfile(source, part)
        check(part)
        for wait in (0.2, 0.5, 1, 2, None):
            try:
                os.replace(part, target)
                break
            except PermissionError:          # Windows, while a search that was stopped still has the old one open
                if wait is None:
                    raise
                time.sleep(wait)
    finally:
        if os.path.exists(part):
            os.remove(part)


def metres(a, b):
    """Between two (lon, lat), good enough over a few hundred km."""
    k = math.cos(math.radians((a[1] + b[1]) / 2))
    return math.hypot((a[0] - b[0]) * k, a[1] - b[1]) * 111195


class Spot:
    """The nearest place on a road: road number, ends, seconds to each end, and the point itself."""

    def __init__(self, away, road, at, piece, link):
        self.away, self.road, self.at, self.piece = away, road, at, piece
        self.a, self.b, self.metres, self.net, self.kind, self.way = link


class Roads:
    def __init__(self, path, stopped=lambda: False):
        info = check(path)
        self.stopped = stopped
        self.cell = int(info["cell"])
        self.source = info.get("source", "")
        self.db = sqlite3.connect("file:%s?mode=ro" % _quoted(path), uri=True)
        rows = self.db.execute("SELECT id, node, road FROM tile ORDER BY node").fetchall()
        self.ids = [r[0] for r in rows]
        self.known = set(self.ids)
        self.first_node = [r[1] for r in rows]
        self.first_road = [r[2] for r in rows]
        self.next = {}           # place -> [(place, seconds, metres, class, road)]
        self.spots = {}          # place -> (x, y)
        self.links = {}          # tile -> its roads, for finding the nearest one
        self.near = {}           # point -> the roads around it
        self.shapes = {}         # tile -> (start of each line, x, y)

    def close(self):
        self.db.close()

    # ---------- reading ----------
    def load(self, tile):
        if tile in self.links:
            return
        if self.stopped():
            raise Stopped()
        n0, n, r0, r, more, blob = self.db.execute(
            "SELECT node, nodes, road, roads, more, links FROM tile WHERE id=?", (tile,)).fetchone()
        data, at, total = zlib.decompress(blob), 0, r + more

        def take(kind, count):
            nonlocal at
            out = np.frombuffer(data, kind, count, at)
            at += out.nbytes
            return out
        xs, ys = take("<i4", n).tolist(), take("<i4", n).tolist()
        road = list(range(r0, r0 + r)) + take("<i4", more).tolist()
        a, b = take("<i4", total).tolist(), take("<i4", total).tolist()
        long = (take("<u4", total) / 10.0).tolist()
        net, kind, way = take("<u2", total).tolist(), take("u1", total).tolist(), take("u1", total).tolist()
        self.links[tile] = list(zip(a, b, long, net, kind, way))
        go = [[] for _ in range(n)]
        for i in range(total):
            secs = long[i] * 3.6 / SPEED[kind[i]]
            if way[i] & 1 and 0 <= a[i] - n0 < n:
                go[a[i] - n0].append((b[i], secs, long[i], kind[i], road[i]))
            if way[i] & 2 and 0 <= b[i] - n0 < n:
                go[b[i] - n0].append((a[i], secs, long[i], kind[i], road[i]))
        for i in range(n):
            self.next[n0 + i] = go[i]
            self.spots[n0 + i] = (xs[i], ys[i])

    def lines(self, tile):
        """The lines of the roads of a tile, as (where each begins, all x, all y)."""
        if tile not in self.shapes:
            r, blob = self.db.execute("SELECT roads, lines FROM tile WHERE id=?", (tile,)).fetchone()
            if not r:
                self.shapes[tile] = None
                return None
            data = zlib.decompress(blob)
            size = np.frombuffer(data, "<u4", r).astype(np.int64)
            start = np.concatenate(([0], np.cumsum(size)))
            firsts = np.frombuffer(data, "<i4", 2 * r, 4 * r).reshape(2, r)
            steps = np.frombuffer(data, "<i2", -1, 12 * r).reshape(2, -1)
            out = []
            for k in range(2):
                d = np.zeros(start[-1], np.int64)
                inner = np.ones(len(d), bool)
                inner[start[:-1]] = False
                d[inner] = steps[k]
                run = np.cumsum(d)
                # each line counts from its own first point
                out.append(run - np.repeat(run[start[:-1]] - firsts[k], size))
            self.shapes[tile] = (start, out[0], out[1])
        return self.shapes[tile]

    def tile_of(self, place):
        return self.ids[bisect_right(self.first_node, place) - 1]

    def line(self, road):
        """The points of one road, as an array of (lon, lat)."""
        # a tile without own roads has the same first number as the next, bisect_right takes the last of them
        k = bisect_right(self.first_road, road) - 1
        start, x, y = self.lines(self.ids[k])
        i = road - self.first_road[k]
        s = slice(start[i], start[i + 1])
        return np.column_stack((x[s], y[s])) / GRID

    def around(self, west, south, east, north):
        """The public roads of an area in degrees, as [(class, points as an array of lon, lat)], small ones first."""
        west, south, east, north = west * GRID, south * GRID, east * GRID, north * GRID
        out = []
        for ty in range(int(south // self.cell) - 1, int(north // self.cell) + 2):
            for tx in range(int(west // self.cell) - 1, int(east // self.cell) + 2):
                tile = ty * 10000 + tx                # a road belongs to one tile and can reach into the next
                if tile not in self.known:
                    continue
                self.load(tile)
                got = self.lines(tile)
                if got is None:
                    continue
                start, x, y = got
                for i, link in enumerate(self.links[tile][:len(start) - 1]):
                    px, py = x[start[i]:start[i + 1]], y[start[i]:start[i + 1]]
                    if link[4] < PUBLIC and px.max() >= west and px.min() <= east and py.max() >= south and py.min() <= north:
                        out.append((link[4], np.column_stack((px, py)) / GRID))
        return sorted(out, key=lambda r: -r[0])

    # ---------- how much road there is ----------
    def inside(self, circles):
        """(km, hours) to drive every public road inside these circles [(lon, lat, metres)] once. Where they overlap a
        road counts once. The two sides of a divided road are two roads, as each has to be driven."""
        seconds = far = 0.0
        tiles = set()
        for lon, lat, m in circles:
            dy = m / 111195 * GRID
            dx = dy / math.cos(math.radians(lat))
            # a road belongs to one tile and can reach into the next
            for ty in range(int((lat * GRID - dy) // self.cell) - 1, int((lat * GRID + dy) // self.cell) + 2):
                for tx in range(int((lon * GRID - dx) // self.cell) - 1, int((lon * GRID + dx) // self.cell) + 2):
                    tiles.add(ty * 10000 + tx)
        for tile in tiles & self.known:
            if self.stopped():
                raise Stopped()
            self.load(tile)
            got = self.lines(tile)
            if got is None:
                continue
            start, x, y = got
            kind = np.array([q[4] for q in self.links[tile][:len(start) - 1]])
            kind = np.repeat(kind, np.diff(start))[:-1]           # of each piece between two points
            whole = np.ones(len(x) - 1, bool)
            whole[start[1:-1] - 1] = False                        # not from the end of one road to the next
            k = math.cos(math.radians(float(y.mean()) / GRID)) * 111195 / GRID
            up = 111195 / GRID
            px, py = x * k, y * up
            size = np.hypot(np.diff(px), np.diff(py))
            near = np.zeros(len(size), bool)
            for lon, lat, m in circles:
                away = np.hypot(px - lon * GRID * k, py - lat * GRID * up)
                near |= np.minimum(away[:-1], away[1:]) < m + size / 2
            pick = np.nonzero(near & whole & (kind < PUBLIC) & (size > 0))[0]
            if not len(pick):
                continue
            parts = np.ceil(size[pick] / 20).astype(np.int64)     # in parts of 20 m at most, each inside or not
            one = np.repeat(pick, parts)
            nth = np.arange(len(one)) - np.repeat(np.cumsum(parts) - parts, parts)
            t = (nth + 0.5) / np.repeat(parts, parts)
            mx, my = px[one] + t * (px[one + 1] - px[one]), py[one] + t * (py[one + 1] - py[one])
            hit = np.zeros(len(one), bool)
            for lon, lat, m in circles:
                hit |= np.hypot(mx - lon * GRID * k, my - lat * GRID * up) <= m
            metres_ = (size[one] / np.repeat(parts, parts))[hit]
            far += metres_.sum()
            seconds += (metres_ * 3.6 / np.array(SPEED, float)[kind[one[hit]]]).sum()
        return float(far) / 1000, float(seconds) / 3600

    # ---------- the nearest road ----------
    def nearest(self, point):
        """{road network: Spot} for the roads around a (lon, lat)."""
        if point not in self.near:
            self.near[point] = self.look_around(point)
        return self.near[point]

    def look_around(self, point):
        px, py = point[0] * GRID, point[1] * GRID
        k = math.cos(math.radians(point[1]))
        tx, ty = int(px // self.cell), int(py // self.cell)
        found = {}
        for dy in (-1, 0, 1):
            for dx in (-1, 0, 1):
                tile = (ty + dy) * 10000 + tx + dx
                if tile not in self.known:
                    continue
                self.load(tile)
                got = self.lines(tile)
                if got is None:
                    continue
                start, x, y = got
                ax, ay = (x[:-1] - px) * k, (y[:-1] - py).astype(float)
                bx, by = np.diff(x) * k, np.diff(y).astype(float)
                size = bx * bx + by * by
                t = np.clip(-(ax * bx + ay * by) / np.where(size > 0, size, 1), 0, 1)
                away = np.hypot(ax + t * bx, ay + t * by) * 111195 / GRID
                away[start[1:-1] - 1] = np.inf                   # not from the end of one road to the next
                best = np.minimum.reduceat(np.append(away, np.inf), start[:-1])
                net = np.array([q[3] for q in self.links[tile][:len(best)]])
                for n in np.unique(net):
                    i = int(np.where(net == n, best, np.inf).argmin())
                    if best[i] > FAR_KM * 1000 or (n in found and found[n].away <= best[i]):
                        continue
                    j = int(start[i] + away[start[i]:start[i + 1] - 1].argmin())
                    at = (float(x[j] + t[j] * (x[j + 1] - x[j])) / GRID, float(y[j] + t[j] * (y[j + 1] - y[j])) / GRID)
                    road = self.first_road[self.ids.index(tile)] + i
                    found[int(n)] = Spot(float(best[i]), road, at, j - int(start[i]), self.links[tile][i])
        # not the roads across the water when the site has roads of its own
        close = min((s.away for s in found.values()), default=0)
        return {n: s for n, s in found.items() if s.away <= max(500, 2 * close)}

    def halves(self, spot):
        """The line of the road of a spot, cut at the spot: (from a to the spot, from the spot to b)."""
        line = [tuple(p) for p in self.line(spot.road).tolist()]
        return line[:spot.piece + 1] + [spot.at], [spot.at] + line[spot.piece + 1:]

    # ---------- the route ----------
    def leg(self, here, there):
        """(points, metres, seconds) of the quickest drive between two spots of one network, or None."""
        a1, b1 = self.halves(here)
        a2, b2 = self.halves(there)
        speed1, speed2 = SPEED[here.kind] / 3.6, SPEED[there.kind] / 3.6
        total1, total2 = length(a1) + length(b1) or 1.0, length(a2) + length(b2) or 1.0
        # to each end of the first road and from each end of the last road, along the way a car may go
        out, back = [], {}
        # at a junction every road of it may be used, also when the nearest one is one-way
        if here.way & 1 or length(b1) < CORNER_M:
            out.append((here.b, length(b1) / total1 * here.metres, b1))
        if here.way & 2 or length(a1) < CORNER_M:
            out.append((here.a, length(a1) / total1 * here.metres, a1[::-1]))
        if there.way & 1 or length(a2) < CORNER_M:
            back[there.a] = (length(a2) / total2 * there.metres, a2)
        if there.way & 2 or length(b2) < CORNER_M:
            way = (length(b2) / total2 * there.metres, b2[::-1])
            if there.b not in back or way[0] < back[there.b][0]:
                back[there.b] = way
        direct = None
        if here.road == there.road:
            line = [tuple(p) for p in self.line(here.road).tolist()]
            gone, goal = length(a1), length(a2)
            if goal >= gone and here.way & 1:
                direct = [here.at] + line[here.piece + 1:there.piece + 1] + [there.at]
            elif goal < gone and here.way & 2:
                direct = [here.at] + line[there.piece + 1:here.piece + 1][::-1] + [there.at]
            if direct:
                far = length(direct)
                return direct, far, far / speed1
        first = [(n, d / speed1) for n, d, _ in out]
        last = {n: d / speed2 for n, (d, _) in back.items()}
        air = metres(here.at, there.at) / 1000
        got = self.search(here.at, there.at, first, last, False, 30000 + 1500 * air)
        if got is None or got[0] / 3600 * 30 > 10 + 2.5 * air:
            # no way over the larger roads, or a long way round: a small road may be the short cut
            more = self.search(here.at, there.at, first, last, True, MOST)
            if more and (got is None or more[0] < got[0]):
                got = more
        if got is None:
            return None
        seconds, places, roads = got
        begin = next(o for o in sorted(out, key=lambda o: o[1]) if o[0] == places[0])
        points, far = list(begin[2]), begin[1]
        for place, (road, long) in zip(places, roads):
            line = [tuple(p) for p in self.line(road).tolist()]
            x, y = self.spots[place]
            if metres(line[0], (x / GRID, y / GRID)) > metres(line[-1], (x / GRID, y / GRID)):
                line.reverse()
            elif line[0] == line[-1]:
                pass
            points += line[1:]
            far += long
        end = back[places[-1]]
        return points + end[1][1:], far + end[0], seconds

    def search(self, start, goal, out, back, all_roads, most):
        """A* over at most so many junctions. Small roads count only near both ends, unless all_roads."""
        k = math.cos(math.radians((start[1] + goal[1]) / 2)) * 111195 / GRID
        up = 111195 / GRID
        sx, sy, gx, gy = start[0] * GRID, start[1] * GRID, goal[0] * GRID, goal[1] * GRID
        near = (NEAR_KM * 1000) ** 2
        top = max(SPEED) / 3.6
        cost, came, done = {}, {}, set()
        heap = []

        def left(place):
            if place not in self.next:
                self.load(self.tile_of(place))
            x, y = self.spots[place]
            dx, dy = (x - gx) * k, (y - gy) * up
            return math.sqrt(dx * dx + dy * dy) / top
        for place, secs in out:
            if secs < cost.get(place, math.inf):
                cost[place] = secs
                heapq.heappush(heap, (secs + left(place), place))
        best, last = math.inf, None
        while heap:
            guess, place = heapq.heappop(heap)
            if guess >= best:
                break
            if place in done:
                continue
            done.add(place)
            if len(done) % 500 == 0 and self.stopped():
                raise Stopped()
            if len(done) > most:
                break
            secs = cost[place]
            if place in back and secs + back[place] < best:
                best, last = secs + back[place], place
            if all_roads:
                small = True
            else:
                x, y = self.spots[place]
                small = (((x - sx) * k) ** 2 + ((y - sy) * up) ** 2 < near
                         or ((x - gx) * k) ** 2 + ((y - gy) * up) ** 2 < near)
            for to, more, long, kind, road in self.next[place]:
                if to in done or (kind >= LOCAL and not small):
                    continue
                new = secs + more
                if new < cost.get(to, math.inf):
                    cost[to] = new
                    came[to] = (place, road, long)
                    heapq.heappush(heap, (new + left(to), to))
        if last is None:
            return None
        places, roads = [last], []
        while places[-1] in came:
            place, road, long = came[places[-1]]
            places.append(place)
            roads.append((road, long))
        return best, places[::-1], roads[::-1]

    def route(self, points):
        """One leg for each pair of points: {'line', 'km', 'hours', 'road'}, road is False for a straight line."""
        near = [self.nearest(p) for p in points]
        legs = []
        for i in range(len(points) - 1):
            both = sorted(set(near[i]) & set(near[i + 1]), key=lambda n: near[i][n].away + near[i + 1][n].away)
            got = self.leg(near[i][both[0]], near[i + 1][both[0]]) if both else None
            if got is None:
                legs.append({"line": [points[i], points[i + 1]], "km": metres(points[i], points[i + 1]) / 1000,
                             "hours": 0.0, "road": False})
            else:
                legs.append({"line": got[0], "km": got[1] / 1000, "hours": got[2] / 3600, "road": True})
        return legs


def length(line):
    return sum(metres(p, q) for p, q in zip(line, line[1:]))
