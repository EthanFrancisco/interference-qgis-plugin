"""Checks the road router on invented roads: python3 tests/roads_check.py (needs only NumPy).
With the real road file, python3 tests/roads_check.py philippines.roads, it also looks at some known drives.

The roads are a grid with one-way streets, a missing corner, a long bend and an island, so the right answer can be
worked out by looking at every road. qgis_smoke_test.py uses make() too.
"""
import heapq
import os
import random
import sqlite3
import sys
import tempfile
import time
import zlib

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
WEST, SOUTH, STEP, SIZE = 120.4, 15.96, 0.01, 26


def make(path, seed=1):
    """Write a road file. Gives its roads as (from, to, metres, network, class, ways, points)."""
    rnd = random.Random(seed)
    spot = {}
    for i in range(SIZE):
        for j in range(SIZE):
            spot[i, j] = (round((WEST + i * STEP) * 1e5) + rnd.randint(-200, 200), round((SOUTH + j * STEP) * 1e5) + rnd.randint(-200, 200))
    roads = []

    def road(a, b, kind, way, net, bend=0):
        (x1, y1), (x2, y2) = spot[a], spot[b]
        line = [(x1, y1), ((x1 + x2) // 2 + bend, (y1 + y2) // 2 + bend), (x2, y2)]
        k = np.cos(np.radians(16.1))
        m = sum(np.hypot((p[0] - q[0]) * k, p[1] - q[1]) for p, q in zip(line, line[1:])) * 1.11195
        roads.append((a, b, float(m), net, kind, way, line))
    for (i, j) in list(spot):
        island = i >= 22
        for di, dj in ((1, 0), (0, 1)):
            to = (i + di, j + dj)
            if to not in spot or (to[0] >= 22) != island or i == 21 and di:
                continue
            # every fifth street is large. One-way streets lie between streets that go both ways
            large = (j if di else i) % 5 == 0
            way = 3 if large or rnd.random() < .8 else rnd.choice((1, 2))
            road((i, j), to, 3 if large else 7, way, 2 if island else 1, rnd.randint(-150, 150))
    per = 5000
    tile = {n: (y // per) * 10000 + x // per for n, (x, y) in spot.items()}
    nodes = sorted(spot, key=lambda n: (tile[n], spot[n]))
    num = {n: i for i, n in enumerate(nodes)}
    roads.sort(key=lambda r: tile[r[0]])
    if os.path.exists(path):
        os.remove(path)
    db = sqlite3.connect(path)
    db.execute("CREATE TABLE info (name TEXT PRIMARY KEY, value TEXT)")
    db.executemany("INSERT INTO info VALUES (?,?)", [("version", "1"), ("cell", str(per)), ("source", "invented")])
    db.execute("CREATE TABLE tile (id INTEGER PRIMARY KEY, node INTEGER, nodes INTEGER, road INTEGER, roads INTEGER, more INTEGER, links BLOB, lines BLOB)")
    pack = lambda *arrays: zlib.compress(b"".join(a.tobytes() for a in arrays))
    for t in sorted(set(tile.values())):
        mine = [n for n in nodes if tile[n] == t]
        own = [i for i, r in enumerate(roads) if tile[r[0]] == t]
        more = [i for i, r in enumerate(roads) if tile[r[1]] == t and tile[r[0]] != t]
        rows = [roads[i] for i in own + more]
        first = own[0] if own else sum(tile[r[0]] < t for r in roads)
        links = pack(np.array([spot[n] for n in mine], "<i4").T, np.array(more, "<i4"), np.array([num[r[0]] for r in rows], "<i4"),
                     np.array([num[r[1]] for r in rows], "<i4"), np.array([r[2] * 10 for r in rows]).astype("<u4"),
                     np.array([r[3] for r in rows], "<u2"), np.array([r[4] for r in rows], "u1"), np.array([r[5] for r in rows], "u1"))
        shapes = [np.array(roads[i][6], "<i4") for i in own]
        lines = pack(np.array([len(s) for s in shapes], "<u4"), np.array([s[0] for s in shapes], "<i4").T,
                     np.concatenate([np.diff(s, axis=0) for s in shapes]).astype("<i2").T) if own else b""
        db.execute("INSERT INTO tile VALUES (?,?,?,?,?,?,?,?)", (t, num[mine[0]], len(mine), first, len(own), len(more), links, lines))
    db.commit()
    db.close()
    return spot, roads


def make_packed(path, roads, release="2026-12"):
    """The same roads as the packed file that comes with the plugin."""
    try:
        from interference_toolkit.tools.site_circles import roadpack as P
    except ImportError:
        import roadpack as P
    lines, kind, way, net, back, last = [], [], [], [], [], (0, 0)
    ends = {}                               # where a road ended -> its number, to begin there without a move
    for a, b, m, n, k, w, line in roads:
        if line[0] in ends:
            back.append(len(lines) - 1 - ends[line[0]])
        else:
            # in two steps, because one step has a limit
            lines.append([last, ((last[0] + line[0][0]) // 2, (last[1] + line[0][1]) // 2), line[0]])
            kind.append(P.MOVE), way.append(0), net.append(0), back.append(0), back.append(0)
        ends[line[-1]] = len(lines)
        lines.append(line)
        kind.append(k), way.append(w), net.append(n)
        last = line[-1]
    xy = np.array([q for line in lines for q in line])
    P.pack(path, xy[:, 0], xy[:, 1], np.array([len(q) for q in lines]), np.array(kind), np.array(way), np.array(net),
           np.array(back), 1, {"release": release, "source": "invented"})


def quickest(roads, speed, start):
    """Seconds from one junction to all others, the plain way."""
    go = {}
    for a, b, m, net, kind, way, line in roads:
        s = m * 3.6 / speed[kind]
        if way & 1:
            go.setdefault(a, []).append((b, s))
        if way & 2:
            go.setdefault(b, []).append((a, s))
    best, heap = {}, [(0.0, start)]
    while heap:
        s, n = heapq.heappop(heap)
        if n not in best:
            best[n] = s
            for to, more in go.get(n, ()):
                heapq.heappush(heap, (s + more, to))
    return best


def known(path):
    """Long drives whose length is about known, and one over water."""
    import roads as R
    start, copy = time.time(), os.path.join(tempfile.mkdtemp(), "philippines.roads")
    R.install(path, copy)
    print("%.1f MB, in use %.1f MB, put in place in %.1f s" % (os.path.getsize(path) / 1e6, os.path.getsize(copy) / 1e6, time.time() - start))
    r = R.Roads(copy)
    places = {"Manila": (120.984, 14.599), "Baguio": (120.593, 16.412), "Davao": (125.6, 7.07), "General Santos": (125.17, 6.11),
              "Cebu": (123.9, 10.31)}
    for a, b, least, most in (("Manila", "Baguio", 220, 280), ("Davao", "General Santos", 130, 170), ("Manila", "Cebu", None, None)):
        leg = r.route([places[a], places[b]])[0]
        print("%s to %s: %.0f km, on roads: %s" % (a, b, leg["km"], leg["road"]))
        assert leg["road"] == (least is not None) and (least is None or least < leg["km"] < most)
    r.close()


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(HERE), "interference_toolkit", "tools", "site_circles"))
    import roads as R
    folder = tempfile.mkdtemp()
    path = os.path.join(folder, "with space # and %.roads")
    spot, roads = make(path)
    r = R.Roads(path)
    place = lambda n: (spot[n][0] / 1e5, spot[n][1] / 1e5)
    rnd, bad, tried = random.Random(2), [], 0
    for n in range(12):
        a = (rnd.randrange(22), rnd.randrange(SIZE))
        best = quickest(roads, R.SPEED, a)
        for m in range(12):
            b = (rnd.randrange(22), rnd.randrange(SIZE))
            leg = r.route([place(a), place(b)])[0]
            tried += 1
            line = leg["line"]
            got, want = leg["hours"] * 3600, best.get(b)
            if a == b:
                continue
            ends = R.metres(line[0], place(a)) + R.metres(line[-1], place(b))
            jumps = max(R.metres(p, q) for p, q in zip(line, line[1:]))
            # small roads far from both ends are left out on purpose, so a little slower is fine, quicker is not
            if not leg["road"] or got < want - 2 or got > want * 1.15 + 60 or ends > 5 or jumps > 1200 \
                    or abs(R.length(line) / 1000 - leg["km"]) > .02 * leg["km"] + .02:
                bad.append((a, b, round(got), round(want), round(ends), round(jumps), leg["km"]))
    assert not bad, bad[:5]
    # from the middle of a street, along a one-way street, over water, far from every road
    oneway = [q for q in roads if q[5] == 1 and 2 < q[0][0] < 18][0]
    x, y = zip(*oneway[6])
    begin, end = ((x[0] * 3 + x[1]) / 4e5, (y[0] * 3 + y[1]) / 4e5), ((x[1] + x[2] * 3) / 4e5, (y[1] + y[2] * 3) / 4e5)
    ahead, back = r.route([begin, end, begin])
    assert ahead["road"] and back["road"] and ahead["km"] < 1.2 < back["km"], (ahead["km"], back["km"])
    same = r.route([begin, begin])[0]
    assert same["road"] and same["km"] < .001, same
    sea = r.route([place((5, 5)), place((24, 5)), place((24, 9)), (119.9, 15.5)])
    assert [q["road"] for q in sea] == [False, True, False] and len(sea[0]["line"]) == 2, sea
    r.close()
    # files that are not right
    copy = os.path.join(folder, "new", "philippines.roads")
    R.install(path, copy)
    R.install(path, copy)
    R.install(copy, copy)
    data = open(path, "rb").read()
    for name, content in (("text", b"not a road file"), ("empty", b""), ("cut", data[:len(data) - 5000])):
        wrong = os.path.join(folder, name)
        with open(wrong, "wb") as f:
            f.write(content)
        try:
            R.install(wrong, copy)
        except R.BadFile as e:
            print("ok", name, "->", e)
        else:
            raise AssertionError(name)
    assert R.check(copy)["version"] == "1" and os.listdir(os.path.dirname(copy)) == ["philippines.roads"]
    # the packed file gives the same routes
    packed = os.path.join(folder, "packed.roads")
    make_packed(packed, roads)
    R.install(packed, copy)
    one, two = R.Roads(path), R.Roads(copy)
    assert R.check(copy)["release"] == "2026-12" and R.about(packed)[1] and not R.about(copy)[1]
    for n in range(60):
        a, b = [(rnd.randrange(SIZE), rnd.randrange(SIZE)) for _ in range(2)]
        p, q = one.route([place(a), place(b)])[0], two.route([place(a), place(b)])[0]
        assert p["road"] == q["road"] and abs(p["km"] - q["km"]) < .02 + .002 * p["km"], (a, b, p["km"], q["km"])
    one.close(), two.close()
    data = open(packed, "rb").read()
    for name, content in (("cut packed", data[:-50]), ("damaged packed", data[:len(data) // 2] + b"xxxxxxxx" + data[len(data) // 2 + 8:])):
        wrong = os.path.join(folder, name)
        with open(wrong, "wb") as f:
            f.write(content)
        try:
            R.install(wrong, copy)
        except R.BadFile as e:
            print("ok", name, "->", e)
        else:
            raise AssertionError(name)
    try:
        R.install(packed, copy, lambda: True)
    except R.Stopped:
        pass
    assert R.check(copy)["version"] == "1" and os.listdir(os.path.dirname(copy)) == ["philippines.roads"]
    r = R.Roads(copy, lambda: True)
    try:
        r.route([place((1, 1)), place((9, 9))])
    except R.Stopped:
        r.close()
    else:
        raise AssertionError("not stopped")
    print("ok %d routes" % tried)


if __name__ == "__main__":
    main()
    if len(sys.argv) > 1:
        known(sys.argv[1])
