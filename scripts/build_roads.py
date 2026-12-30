"""Makes the road file of the plugin (philippines.roads) from open map data.

    pip install pyarrow numpy scipy shapely
    python3 scripts/build_roads.py RELEASE OUTPUT        for example 2026-12-16.0 philippines.roads

The roads are OpenStreetMap, as published by the Overture Maps Foundation. RELEASE is one of the
folders in https://overturemaps-us-west-2.s3.amazonaws.com/?prefix=release/&delimiter=/ (they keep the
last two). It downloads about 700 MB and takes a few minutes. The file is written and read by
interference_toolkit/tools/site_circles/roadpack.py.
"""
import hashlib
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pyarrow as pa
import pyarrow.compute as pc
import pyarrow.fs as pafs
import pyarrow.parquet as pq
import shapely
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "interference_toolkit", "tools", "site_circles"))
import roadpack  # noqa: E402

SOURCE = "OpenStreetMap contributors (ODbL), by Overture Maps Foundation"
CELL = 0.05                     # degrees, the size of one tile
GRID = 1e5                      # coordinates are whole numbers of 0.00001 degree, about a metre
STEP = 2                        # and are written in steps of so many of them
SMOOTH = 0.00008                # leave out bends smaller than this, in degrees
WEST, EAST, SOUTH, NORTH = 116.5, 127.0, 4.4, 21.3
LEAST_KM = 10                   # a piece of road network that is not joined to the rest must be this long
# the order is the order of size: classes up to roads.py LOCAL are used only near the start and the end
CLASSES = ["motorway", "trunk", "primary", "secondary", "tertiary", "unclassified", "unknown",
           "residential", "living_street", "service", "track"]
BUCKET = "overturemaps-us-west-2/release/%s/theme=transportation/type=segment"


def store():
    ca = os.environ.get("AWS_CA_BUNDLE") or os.environ.get("SSL_CERT_FILE") or ""
    return pafs.S3FileSystem(anonymous=True, region="us-west-2", proxy_options=os.environ.get("HTTPS_PROXY"),
                             tls_ca_file_path=ca or None)


def parts_with_data(path):
    meta, hits = pq.ParquetFile(store().open_input_file(path)).metadata, []
    for i in range(meta.num_row_groups):
        group, box = meta.row_group(i), {}
        for k in range(group.num_columns):
            col = group.column(k)
            if col.path_in_schema.startswith("bbox."):
                box[col.path_in_schema[5:]] = (col.statistics.min, col.statistics.max)
        if box["xmin"][0] <= EAST and box["xmax"][1] >= WEST and box["ymin"][0] <= NORTH and box["ymax"][1] >= SOUTH:
            hits.append(i)
    return [(path, hits[i:i + 6]) for i in range(0, len(hits), 6)]


def download(job):
    path, groups = job
    file, out = pq.ParquetFile(store().open_input_file(path)), []
    for g in groups:
        t = file.read_row_group(g, columns=["id", "class", "connectors", "access_restrictions", "road_flags",
                                            "geometry", "bbox"])
        box = t["bbox"].combine_chunks()
        keep = pc.is_in(t["class"], value_set=pa.array(CLASSES))
        for name, test, limit in (("xmin", pc.less, EAST), ("xmax", pc.greater, WEST),
                                  ("ymin", pc.less, NORTH), ("ymax", pc.greater, SOUTH)):
            keep = pc.and_(keep, test(box.field(name), limit))
        x, y = box.field("xmin"), box.field("ymin")         # the north of Borneo
        borneo = pc.or_(pc.and_(pc.less(x, 117.8), pc.less(y, 7.5)), pc.and_(pc.less(x, 119.3), pc.less(y, 6.7)))
        out.append(t.filter(pc.and_(keep, pc.invert(borneo))).drop(["bbox"]))
    return pa.concat_tables(out)


def number(text):
    return int.from_bytes(hashlib.blake2b(text.encode(), digest_size=8).digest(), "little", signed=True)


CARS = {"vehicle", "motor_vehicle", "car"}


def ways(rules):
    """(a car may go forward, a car may go backward) from the access rules of a road."""
    ahead = back = True
    allowed = False
    for r in rules or []:
        when = r["when"] or {}
        if when.get("during") or when.get("vehicle") or when.get("recognized") or when.get("using"):
            continue
        if when.get("mode") and not CARS & set(when["mode"]):
            continue
        if r["access_type"] == "denied":
            if when.get("heading") != "backward":
                ahead = False
            if when.get("heading") != "forward":
                back = False
        elif when.get("mode") and not when.get("heading"):
            allowed = True                  # closed, but not for cars
    return (True, True) if allowed and not (ahead or back) else (ahead, back)


def cut(job):
    """Roads as pieces between junctions, in arrays: from, to, class, ways, metres, points of each, coordinates."""
    table, junctions = job
    out = []
    ends = pc.list_flatten(table["connectors"]).combine_chunks().field("connector_id").unique().to_pylist()
    codes = np.array([number(e) for e in ends], np.int64)
    junctions = set(codes[np.isin(codes, junctions)].tolist())
    del ends, codes
    lines = shapely.from_wkb(table["geometry"].to_numpy(zero_copy_only=False))
    ids, classes = table["id"].to_pylist(), table["class"].to_pylist()
    joins, rules = table["connectors"].to_pylist(), table["access_restrictions"].to_pylist()
    flags = table["road_flags"].to_pylist()
    for i, line in enumerate(lines):
        if any(set(f["values"] or []) & {"is_under_construction", "is_abandoned"} for f in flags[i] or []):
            continue
        ahead, back = ways(rules[i])
        if not (ahead or back):
            continue
        xy = shapely.get_coordinates(line)
        mid = np.radians(xy[:, 1].mean())
        step = np.hypot(np.diff(xy[:, 0]) * np.cos(mid), np.diff(xy[:, 1])) * 111195
        along = np.concatenate(([0], np.cumsum(step)))
        total = along[-1]
        if total <= 0:
            continue
        cuts = {}                           # number of the point -> junction
        for c in joins[i] or []:
            n, at = number(c["connector_id"]), c["at"]
            if at <= 0 or at >= 1 or n in junctions:
                cuts[0 if at <= 0 else len(xy) - 1 if at >= 1 else int(np.abs(along - at * total).argmin())] = n
        cuts.setdefault(0, number(ids[i] + "a"))
        cuts.setdefault(len(xy) - 1, number(ids[i] + "z"))
        tile = np.floor(xy / CELL).astype(int)
        for k in np.nonzero((np.diff(tile, axis=0) != 0).any(axis=1))[0] + 1:
            cuts.setdefault(int(k), number("%s %d" % (ids[i], k)))      # a long road is cut where it enters a tile
        order = sorted(cuts)
        for a, b in zip(order, order[1:]):
            piece = shapely.get_coordinates(shapely.simplify(shapely.linestrings(xy[a:b + 1]), SMOOTH))
            out.append((cuts[a], cuts[b], CLASSES.index(classes[i]), ahead + 2 * back, along[b] - along[a],
                        np.rint(piece * GRID / STEP).astype(np.int32)))
    a, b, kind, way, metres, lines = zip(*out)
    return (np.array(a), np.array(b), np.array(kind, np.uint8), np.array(way, np.uint8), np.array(metres),
            np.array([len(q) for q in lines]), np.concatenate(lines))


def build(table, target, release):
    # a junction is where more than two ends of road meet; anything else is only a point along one road
    ends = pc.list_flatten(table["connectors"]).combine_chunks()
    names, at = ends.field("connector_id"), ends.field("at").to_numpy(zero_copy_only=False)
    codes = names.dictionary_encode()
    weight = np.where((at <= 0) | (at >= 1), 1, 2)
    count = np.bincount(codes.indices.to_numpy(), weights=weight)
    many = codes.dictionary.filter(pa.array(count > 2)).to_pylist()
    junctions = np.array(sorted(number(n) for n in many), np.int64)
    del codes, names, ends, many
    size = len(table) // 24 + 1
    # two at a time and only arrays, because the computers of GitHub have little memory
    with ProcessPoolExecutor(2) as pool:
        parts = list(pool.map(cut, [(table.slice(i, size), junctions) for i in range(0, len(table), size)]))
    a, b, kind, way, metres, counts, xy = (np.concatenate(p) for p in zip(*parts))
    del parts, table
    print("pieces of road:", len(a), flush=True)
    nodes, idx = np.unique(np.concatenate((a, b)), return_inverse=True)
    a, b = idx[:len(a)], idx[len(a):]
    # keep only places from which every other place of the same network can be reached and left again
    ahead, back = (way & 1) > 0, (way & 2) > 0
    f, t = np.concatenate((a[ahead], b[back])), np.concatenate((b[ahead], a[back]))
    n, net = connected_components(coo_matrix((np.ones(len(f), np.int8), (f, t)), shape=(len(nodes),) * 2), True, "strong")
    same = net[a] == net[b]
    km = np.bincount(net[a[same]], weights=metres[same], minlength=n) / 1000
    order = [i for i in np.argsort(-km)[:65000] if km[i] >= LEAST_KM]
    rank = np.zeros(n, int)
    rank[order] = np.arange(1, len(order) + 1)
    net = rank[net]
    keep = np.nonzero(same & (net[a] > 0))[0]
    print("networks:", len(order), " longest, km:", np.round(km[order[:6]]), " left out: %.1f%%" % (100 * (1 - metres[keep].sum() / metres.sum())), flush=True)
    # merge what the coarser steps put on one spot, then put the roads in the order of a drive
    held = np.zeros(len(a), bool)
    held[keep] = True
    xy, counts = xy[np.repeat(held, counts)].astype(np.int64), counts[keep]
    start = np.concatenate(([0], np.cumsum(counts)))
    order, turned, back, moves = walk(xy[start[:-1]], xy[start[1:] - 1], kind[keep])
    out, kinds, ways, nets = [], [], [], []
    last = np.zeros((1, 2), np.int64)
    for n, (i, turn) in enumerate(zip(order, turned)):
        if i < 0:                           # a step to another network, from the end of the road before it
            line = np.concatenate((last, moves[n][None]))
            row = (roadpack.MOVE, 0, 0)
        else:
            line = xy[start[i]:start[i + 1]]
            w = int(way[keep[i]])
            if turn:
                line, w = line[::-1], (0, 2, 1, 3)[w]
            row = (int(kind[keep[i]]), w, int(net[a[keep[i]]]))
        out.append(line)
        last = line[-1:]
        kinds.append(row[0]), ways.append(row[1]), nets.append(row[2])
    whole = np.concatenate(out)
    sizes = roadpack.pack(target, whole[:, 0], whole[:, 1], np.array([len(q) for q in out]), np.array(kinds), np.array(ways),
                          np.array(nets), np.array(back), STEP, {"release": release, "source": SOURCE})
    print("roads:", len(keep), " points:", len(whole), " bytes:", sizes, " size: %.1f MB" % (os.path.getsize(target) / 1e6))


def walk(first, last, kind):
    """The order in which to write the roads, so that most begin where the one before it ends.

    (roads, turned round, how many roads back the start is, {place in the list: first road}). -1 is a move."""
    n = len(first)
    code = np.concatenate((first, last))
    code = (code[:, 1] << 32) + code[:, 0]
    places, at = np.unique(code, return_inverse=True)
    by = np.argsort(at, kind="stable")
    begin = np.searchsorted(at[by], np.arange(len(places) + 1)).tolist()
    roads, a, b, kinds = (by % n).tolist(), at[:n].tolist(), at[n:].tolist(), kind.tolist()
    pos, used = begin[:-1], bytearray(n)
    order, turned, back, moves = [], [], [], {}
    for road in range(n):
        if used[road]:
            continue
        moves[len(order)] = road
        order.append(-1), turned.append(False), back.append(0)
        stack = [(a[road], len(order))]     # places with roads left, and how long the list was on arrival
        while stack:
            here, came = stack[-1]
            while pos[here] < begin[here + 1] and used[roads[pos[here]]]:
                pos[here] += 1
            left = [r for r in roads[pos[here]:begin[here + 1]] if not used[r]]
            if not left:
                stack.pop()
                continue
            same = kinds[order[-1]] if order[-1] >= 0 else None
            pick = next((r for r in left if kinds[r] == same), left[0])
            used[pick] = 1
            turn = a[pick] != here
            back.append(len(order) - came)
            order.append(pick), turned.append(turn)
            stack.append((a[pick] if turn else b[pick], len(order)))
    return order, turned, back, {k: first[r] for k, r in moves.items()}


if __name__ == "__main__":
    release, target = sys.argv[1:3]
    start = time.time()
    raw = target + ".download"
    if not os.path.exists(raw):
        files = [f.path for f in store().get_file_info(pafs.FileSelector(BUCKET % release))]
        with ProcessPoolExecutor(2) as pool:
            jobs = [j for part in pool.map(parts_with_data, files) for j in part]
            pq.write_table(pa.concat_tables(pool.map(download, jobs)), raw)
        print("downloaded in %.0f s" % (time.time() - start), flush=True)
    build(pq.read_table(raw), target, release)
    os.remove(raw) if "--keep" not in sys.argv else None
    print("%.0f s" % (time.time() - start))
