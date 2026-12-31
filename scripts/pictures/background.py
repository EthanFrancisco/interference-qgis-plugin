"""Cuts the roads around the made-up sites out of the road file, for the map in the pictures: background.py ROADS OUT"""
import json
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../interference_toolkit/tools/site_circles"))
import roads

WEST, SOUTH, EAST, NORTH = 120.72, 15.30, 121.22, 15.70
source, out = roads.Roads(sys.argv[1]), []
for tile in source.ids:
    lines = source.lines(tile)
    if lines is None:
        continue
    starts, x, y = lines
    if not (WEST - .06 < x[0] / 1e5 < EAST + .06 and SOUTH - .06 < y[0] / 1e5 < NORTH + .06):
        continue
    source.load(tile)
    kinds = [link[4] for link in source.links[tile]]
    for i in range(len(starts) - 1):
        a, b = starts[i], starts[i + 1]
        out.append([int(kinds[i]), [[round(p / 1e5, 5), round(q / 1e5, 5)] for p, q in zip(x[a:b].tolist(), y[a:b].tolist())]])
with open(sys.argv[2], "w") as f:
    json.dump(out, f)
print(len(out), "roads")
