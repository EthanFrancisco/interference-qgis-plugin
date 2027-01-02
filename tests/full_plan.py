"""The jobs of .github/workflows/full.yml: python3 tests/full_plan.py RUN writes one line for each area, area=(jobs as JSON).

RUN is the number of the run on GitHub: it moves the random tests on, so each night tries something nobody tried before. Every
seed is printed in the logs, and the same seed does the same again."""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import qgis_versions
from stress_plan import LINUX, job, many, seeds, split

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = int(sys.argv[1]) if len(sys.argv) > 1 else 1
NEW = 10000 + RUN * 1000                       # the first seed of this run
SUPPORTED = tuple(map(int, re.search(r"^qgisMinimumVersion=(\d+)\.(\d+)", open(os.path.join(ROOT, "interference_toolkit", "metadata.txt"), encoding="utf-8").read(), re.M).groups()))
RELEASES = sorted((re.search(r"-(\d+\.\d+\.\d+)\.zip$", p).group(1) for p in glob.glob(os.path.join(ROOT, "releases", "*.zip")) if "with" not in p), key=lambda v: tuple(map(int, v.split("."))))[:-1]


def versions():
    """Each QGIS there is, on Linux, on Windows, and as some systems ship it themselves."""
    jobs, lists = [], qgis_versions.versions()
    for system, name in (("Linux", "linux"), ("Windows", "windows")):
        for v, image in lists[name].items():
            old = tuple(map(int, v.split("."))) < SUPPORTED
            more = {"T_ANY": 1, "T_PREV": ""} if old else {}
            jobs.append(job("every tool", v, image=image, system=system, soft=old, **more))
            if not old:
                jobs.append(job("random clicks", v, "random_use", seeds(NEW, 3), 3, image, system, T_STEPS=1500))
    jobs.append(job("every tool", "nightly", image="qgis/qgis:nightly", system="Linux", soft=True))
    for system, v, image in (("Ubuntu 22.04", "3.22", "ubuntu:22.04"), ("Ubuntu 24.04", "3.34", "ubuntu:24.04"), ("Debian 12", "3.22", "debian:12"), ("Debian 13", "3.40", "debian:13")):
        jobs.append(job("every tool", v, image=image, system=system))
    return jobs


AREAS = {
    "versions": versions(),
    # files of every kind, a full disk, and QGIS ended in the middle of work
    "files": [*[job("odd files", v, "odd_files", seeds(NEW, 6), 3) for v in LINUX], job("odd files", "win", "odd_files", seeds(NEW, 3)), job("odd files, shared folder", "win", "odd_files", T_SHARE=1),
              *[job("a write fails: " + w, "3.44", "fails_at", "0 1 2 3", 4, T_OF=4, T_WORKS=w) for w in ("weeks", "run", "circle", "move", "visit", "plan", "csv")],
              *[job("a write fails: " + w, "win", "fails_at", "1", T_WORKS=w, T_MINUTES=40) for w in ("weeks circle", "run", "move", "visit plan csv")],
              job("a write fails: circle and move", "3.22", "fails_at", "0 1", 2, T_OF=2, T_WORKS="circle move"), job("a write fails: circle and move", "4.4", "fails_at", "0 1", 2, T_OF=2, T_WORKS="circle move"),
              *[job("QGIS killed: " + w, v, "killed", T_WORKS=w) for v in LINUX for w in ("weeks run", "circles plan")]],
    # work of every release, opened and continued
    "upgrades": [job("from %s to %s" % (part[0], part[-1]), "3.44", "upgrade", " ".join(part), 3) for part in (RELEASES[i:i + 6] for i in range(0, len(RELEASES), 6))]
                + [job("from the last ones", "3.22", "upgrade", " ".join(RELEASES[-4:]), 2)],
    "map": [*[job("every button", v, "every_button") for v in LINUX], *[job("circles", v, "circle_storm", seeds(NEW, 6), 3) for v in LINUX], *[job("circles as one", v, "circles_drawn") for v in LINUX],
            *[job("day of trackings", v, "day_storm", seeds(NEW, 2), 2) for v in LINUX], job("circles", "win", "circle_storm", seeds(NEW, 4)), job("day of trackings", "win", "day_storm"),
            job("circles as one", "win", "circles_drawn"), job("online maps without internet", "win", "picture_storm", seeds(NEW, 20), T_ONLY="offline", T_STEPS=1, T_MINUTES=3, T_QGIS="qgis")],
    # what differs between the computers of colleagues
    "computers": [job("update from 1.16.1", "win", T_OLDER="1.16.1"), job("first install, dark", "win", T_THEME="dark"), job("small screen", "win", T_SCREEN="1280x720"),
                  job("screen at 125%", "win", QT_SCALE_FACTOR="1.25"), job("screen at 150%", "win", QT_SCALE_FACTOR="1.5", T_SCREEN="1920x1080"), job("shared folder", "win", T_SHARE=1),
                  job("QGIS in German", "win", T_LANG="de"), job("every button", "win", "every_button"), job("every button, 150%", "win", "every_button", QT_SCALE_FACTOR="1.5", T_SCREEN="1920x1080"),
                  job("every button, newest QGIS", "win", "every_button", T_QGIS="qgis"), job("circles, shared folder", "win", "circle_storm", "1 2", T_SHARE=1)],
    "speed": [job("against 1.16.1", v, "faster", "1.16.1", T_MAX=6000) for v in LINUX] + [job("times", "win", "speed")],
    "long": [*[job("weeks of use", v, "many_weeks") for v in LINUX], *[job("long session", v, "long_session") for v in LINUX], job("long session", "win", "long_session"),
             *many("random clicks", "win", "random_use", 4, 6, first=NEW + 100, T_STEPS=2500), *[x for v in LINUX for x in many("random clicks", v, "random_use", 2, 12, 3, first=NEW + 200, T_STEPS=2500)]],
    "lines": [job(name, "3.44", test, "1", T_COVER=1, **env) for name, test, env in (
        ("every tool", "smoke", {}), ("every button", "every_button", {}), ("odd files", "odd_files", {}), ("random clicks", "random_use", {"T_STEPS": 1500}), ("day of trackings", "day_storm", {}),
        ("circles", "circle_storm", {}), ("weeks of use", "many_weeks", {}), ("long session", "long_session", {}))],
}

if __name__ == "__main__":
    for area, jobs in AREAS.items():
        for n, x in enumerate(jobs):
            x["id"] = "%s-%03d" % (area, n)
        for system, part in split(jobs).items():
            print("%s_%s=%s" % (area, system, json.dumps(part)))
    print("first=%d" % NEW)
