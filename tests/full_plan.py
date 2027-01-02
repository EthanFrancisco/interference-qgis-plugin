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
from stress_plan import ARM, INTEL, LINUX, OTHERS, job, many, seeds, split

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
    for v, image in lists["mac"].items():      # before 3.44 there is none for the chips of Apple
        number = tuple(map(int, v.split(".")))
        if number >= SUPPORTED:
            jobs.append(job("every tool", v, image=image, system=ARM if number >= (3, 44) else INTEL))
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
    "mac": [job("every tool", "3.44", system=INTEL), job("every button", "3.44", "every_button", system=ARM), job("every button", "4.4", "every_button", system=ARM), job("odd files", "3.44", "odd_files", seeds(NEW, 3), system=ARM),
            job("odd files", "4.4", "odd_files", seeds(NEW + 5, 2), system=ARM), job("circles", "3.44", "circle_storm", seeds(NEW, 3), system=ARM), job("day of trackings", "4.4", "day_storm", system=ARM), job("circles as one", "3.44", "circles_drawn", system=ARM),
            job("a write fails", "3.44", "fails_at", "0", T_OF=3, T_WORKS="run circle move", system=ARM), job("QGIS killed", "3.44", "killed", T_WORKS="weeks circles", system=ARM)],
    # the same work on another day, in another part of the world, and with other ways to write numbers
    # 3.22 on Debian, as with the libfaketime of Ubuntu 22.04 QGIS does not start
    "calendar": [*[job("the day " + name, v, T_DATE=day, TZ=zone, **(dict(system="Debian 12", image="debian:12") if v == "3.22" else {})) for name, v, day, zone in (("before New Year", "3.44", "2026-12-31 15:00:00", "Asia/Manila"), ("of New Year", "3.22", "2027-01-01 09:00:00", "Asia/Manila"),
                     ("after a leap day", "4.4", "2028-03-01 08:00:00", "Pacific/Kiritimati"), ("before a leap day", "3.44", "2028-02-28 12:00:00", "America/St_Johns"), ("in a year of 53 weeks", "3.22", "2032-12-29 10:00:00", "Asia/Manila"),
                     ("before summer time", "4.4", "2027-03-27 16:00:00", "Europe/Berlin"))],
                 job("weeks over New Year", "3.44", "many_weeks", T_DATE="2026-12-31 10:00:00", TZ="Asia/Manila"), job("day of trackings at New Year", "3.44", "day_storm", T_DATE="2026-12-31 15:00:00", TZ="Asia/Manila"),
                 *[job("numbers of " + name, v, test, LC_ALL=lang + ".UTF-8") for name, v, test, lang in (("Germany", "3.44", "smoke", "de_DE"), ("France", "4.4", "every_button", "fr_FR"), ("Egypt", "3.44", "smoke", "ar_EG"), ("Germany, files", "3.22", "odd_files", "de_DE"))],
                 job("the Philippines", "win", T_CULTURE="en-PH", T_ZONE="Singapore Standard Time"), job("numbers of Germany", "win", T_CULTURE="de-DE", T_ZONE="W. Europe Standard Time"),
                 job("numbers of Germany, buttons", "win", "every_button", T_CULTURE="de-DE", T_ZONE="W. Europe Standard Time")],
    # other programs at the same time, and other plugins
    "together": [*[job("two QGIS at once", v, "two_at_once", seeds(NEW, 4), 2) for v in LINUX], job("two QGIS at once", "win", "two_at_once", seeds(NEW, 3)), job("two QGIS at once", "3.44", "two_at_once", system=ARM),
                 job("other plugins, buttons", "3.44", "with_others", T_THEN="every_button", T_WITH=OTHERS), job("other plugins, every tool", "4.4", "with_others", T_THEN="smoke", T_WITH=OTHERS),
                 job("other plugins, random clicks", "win", "with_others", seeds(NEW, 2), T_THEN="random_use", T_STEPS=1500, T_WITH=OTHERS)],
    # the newest version on GitHub, downloaded and installed like a colleague does
    "colleague": [job("published version", "win", "published"), job("published version", "3.44", "published"), job("published version", "4.4", "published"), job("published version", "3.44", "published", system=ARM)],
    "pictures": [job("pages against 1.16.1, " + theme, v, "pictures", "1.16.1", T_THEME=theme, T_DATE="2027-01-04 10:00:00") for v, theme in (("3.44", "light"), ("3.44", "dark"), ("4.4", "light"))],
    "speed": [job("against 1.16.1", v, "faster", "1.16.1", T_MAX=6000) for v in LINUX] + [job("times", "win", "speed"), job("files twice the real size", "win", "speed", T_CELLS=450000, T_MASTER=780000, T_MINUTES=90)],
    "long": [*[job("weeks of use", v, "many_weeks") for v in LINUX], *[job("long session", v, "long_session") for v in LINUX], job("long session", "win", "long_session"), job("long session", "3.44", "long_session", system=ARM), *many("random clicks", "4.4", "random_use", 2, 4, first=NEW + 400, system=ARM, T_STEPS=2500),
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
