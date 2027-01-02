"""An invented network for the pictures. Every name, place, source and level is made up. The weeks are the last four."""
import csv
import datetime
import math
import os
import random
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "interference_toolkit"))
from weeks import week_name

FIRST = ["GREEN", "BLUE", "SUNNY", "QUIET", "NORTH", "SOUTH", "EAST", "WEST", "OLD", "NEW"]
LAST = ["HILL", "LAKE", "RIVER", "BRIDGE", "GARDEN", "MARKET", "FARM", "HARBOR"]
TOWNS = ["LAKE TOWN", "HILL TOWN", "MILL TOWN"]
X, Y = 120.965, 15.49
random.seed(4)
SITES = [dict(name=FIRST[(i * 3 + i // 10) % 10] + " " + LAST[i // 10],
              x=X + (i % 10 - 4.5) * .0165 + random.uniform(-.004, .004), y=Y + (i // 10 - 3.5) * .0155 + random.uniform(-.004, .004),
              town=TOWNS[i % 10 // 4], code="T2" if i % 10 < 9 else "T3") for i in range(80)]
# place, and the weeks in which it is on (0 is the oldest of the four)
SOURCES = [(X - .036, Y + .026, {0, 1, 2, 3}), (X + .022, Y - .030, {0, 1}), (X + .050, Y + .030, {3}),
           (X - .052, Y - .036, {1, 2, 3}), (X + .004, Y + .044, {2, 3}), (X + .046, Y - .012, {0, 1, 2, 3})]
today = datetime.date.today()
THIS_MONDAY = today - datetime.timedelta(today.weekday())
MONDAYS = [THIS_MONDAY - datetime.timedelta(7 * n) for n in (4, 3, 2, 1)]
NEXT_MONDAY = THIS_MONDAY + datetime.timedelta(7)
VISIT = MONDAYS[2] + datetime.timedelta(2)      # the visit in Proof of fix


def cells():
    for i, site in enumerate(SITES):
        for k in range(3):
            yield site, "%s-%d" % (site["name"], k + 1), (i * 37 + k * 120) % 360


def write(folder):
    """Writes the masterlist and four weekly files, and gives the names of the weekly files."""
    with open(folder + "/Masterlist.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["Transceiver Name", "Cell Name", "Valid Cell Name", "U2000 Cell Name w/o 4RFS", "LTE Band", "Azimuth",
                      "Coverage Type", "Latitude", "Longitude"])
        for site, name, azimuth in cells():
            out.writerow([name] * 4 + ["L1800", azimuth, "Outdoor", site["y"], site["x"]])
    files = []
    for week, monday in enumerate(MONDAYS):
        days = [(monday + datetime.timedelta(d)).strftime("%m/%d/%Y") for d in range(7)]
        files.append(folder + "/Weekly assessment %s.csv" % week_name(monday))
        with open(files[-1], "w", newline="") as f:
            out = csv.writer(f)
            out.writerow(["BCF Name", "Town", "Territory", "TERR.PROV.TOWN", "CellName_NORFS", "Days >-105", "Remarks"] + days
                         + ["Health Index " + d for d in days])
            for site, name, azimuth in cells():
                power = 10 ** -11.4
                for x, y, on in SOURCES:
                    if week in on:
                        north, east = (y - site["y"]) * 111320, (x - site["x"]) * 107270
                        away = abs((math.degrees(math.atan2(east, north)) - azimuth + 180) % 360 - 180)
                        power += 10 ** ((-88 - 35 * math.log10(max(80, math.hypot(east, north)) / 1000) - min(23, 12 * (away / 65) ** 2)) / 10)
                levels = [round(10 * math.log10(power) + random.gauss(0, 1), 1) for _ in days]
                health = [round(96 - max(0, v + 108) * .9 + random.gauss(0, .6), 1) for v in levels]
                out.writerow([site["name"], site["town"], site["code"], "%s.ABC.NORTHLAND.%s" % (site["code"], site["town"]), name,
                              sum(v > -105 for v in levels), ""] + levels + health)
    return files
