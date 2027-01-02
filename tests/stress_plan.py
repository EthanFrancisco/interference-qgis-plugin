"""The rounds of .github/workflows/stress.yml: python3 tests/stress_plan.py ROUND prints the jobs of that round as JSON.

A job: on = "win" or a QGIS version for Linux, test = the name of a test, seeds = one run for each, at = runs side by side (Linux),
env = more settings for the test, see stress_run.py."""
import json
import sys

from qgis_versions import MACS


def job(name, on, test="smoke", seeds="1", at=1, image="", system="", soft=False, **env):
    """soft: a problem there is told, but the run does not fail for it."""
    if system.startswith("macOS"):
        image = image or MACS[on]
    image = image or {"3.22": "ubuntu:22.04", "3.44": "qgis/qgis:3.44-noble", "4.4": "qgis/qgis:4.4-trixie"}.get(on, "")
    system = system or ("Windows" if on == "win" else "Linux")
    label = "%s, %s" % ("Windows" if on == "win" else "QGIS " + on if system == "Linux" else system + " " + on, name)
    return {"name": name, "on": on, "system": system, "label": label, "image": image, "test": test, "seeds": seeds, "at": at, "soft": soft, "env": {k: str(v) for k, v in env.items()}}


def seeds(first, n):
    return " ".join(str(first + i) for i in range(n))


def many(name, on, test, jobs, runs, at=1, first=1, **env):
    return [job("%s %d" % (name, i + 1), on, test, seeds(first + i * runs, runs), at, **env) for i in range(jobs)]


def split(jobs):
    kind = lambda x: "win" if x["system"] == "Windows" else "mac" if x["system"].startswith("macOS") else "linux"
    return {k: [x for x in jobs if kind(x) == k] for k in ("win", "linux", "mac")}


LINUX = ("3.22", "3.44", "4.4")
ARM, INTEL = "macOS", "macOS Intel"             # a Mac with a chip of Apple, and an older one
OTHERS = "QuickMapServices,QuickOSM,Lat Lon Tools,qgis2web,Profile tool,Point sampling tool,MMQGIS,KML Tools,Data Plotly,Shape Tools,QuickWKT,Plugin Reloader"
ROUNDS = {
    "mac": [job("every tool", "3.44", system=ARM), job("every tool", "4.4", system=ARM), job("every tool", "3.44", system=INTEL), job("every button", "3.44", "every_button", system=ARM)],
    "mac2": [job("every tool", v, image=i, system=INTEL) for v, i in (("3.22", "pr/qgis_pr_final-3_22_3_20220114_155129.dmg"), ("3.28", "ltr/qgis_ltr_final-3_28_15_20240119_170316.dmg"), ("3.34", "ltr/qgis_ltr_final-3_34_15_20250117_182824.dmg"))]
            + [job("odd files", "3.44", "odd_files", "1 2", system=ARM), job("random clicks", "4.4", "random_use", seeds(1, 3), system=ARM, T_STEPS=1500), job("circles", "3.44", "circle_storm", "1 2", system=ARM),
               job("two at once", "4.4", "two_at_once", system=ARM), job("published", "3.44", "published", system=ARM)],
    # the newest parts of the full check, tried on their own
    "new": [job("two at once", "win", "two_at_once", "1 2"), job("published", "win", "published"), job("published", "3.44", "published"), *[job("two at once", v, "two_at_once", "1 2 3", 3) for v in LINUX],
            job("twice the size", "win", "speed", T_CELLS=450000, T_MASTER=780000, T_MINUTES=90), job("numbers of Germany", "win", T_CULTURE="de-DE", T_ZONE="W. Europe Standard Time"), job("the Philippines", "win", T_CULTURE="en-PH", T_ZONE="Singapore Standard Time"),
            job("other plugins", "3.44", "with_others", T_THEN="every_button", T_WITH=OTHERS), job("other plugins", "win", "with_others", T_THEN="random_use", T_STEPS=1500, T_WITH=OTHERS),
            job("pictures", "3.44", "pictures", "1.16.1", T_DATE="2027-01-04 10:00:00"), job("leap day", "3.22", system="Debian 12", image="debian:12", T_DATE="2028-02-28 12:00:00", TZ="Pacific/Kiritimati"), job("German", "3.44", LC_ALL="de_DE.UTF-8", TZ="Europe/Berlin", T_DATE="2027-03-27 15:00:00")],
    # what failed at first: again after the corrections
    "corrected": [job("every tool", "3.44", system=INTEL), job("every tool", "3.34", image="ltr/qgis_ltr_final-3_34_15_20250117_182824.dmg", system=INTEL), job("published", "3.44", "published", system=ARM), job("published", "win", "published"), job("published", "3.44", "published"),
              job("other plugins", "3.44", "with_others", T_THEN="every_button", T_WITH=OTHERS), job("other plugins", "win", "with_others", T_THEN="random_use", T_STEPS=1500, T_WITH=OTHERS),
              job("leap day", "3.22", system="Debian 12", image="debian:12", T_DATE="2028-02-28 12:00:00", TZ="Pacific/Kiritimati")],
    "try": [job("storm", "win", "circle_storm"), job("random", "win", "random_use", "1 2", T_STEPS=300),
            job("random", "3.22", "random_use", "1 2", 2, T_STEPS=300)],
    # Windows with everything that differs between the computers of colleagues, and random clicks everywhere
    "computers": [
        job("update from 1.16.1", "win", T_OLDER="1.16.1"), job("first install, dark", "win", T_THEME="dark"),
        job("small screen", "win", T_SCREEN="1280x720"), job("screen at 125%", "win", QT_SCALE_FACTOR="1.25"),
        job("screen at 150%", "win", QT_SCALE_FACTOR="1.5", T_SCREEN="1920x1080"),
        job("shared folder", "win", T_SHARE=1), job("shared folder, circles", "win", "circle_storm", "1 2 3", T_SHARE=1),
        job("shared folder, odd files", "win", "odd_files", T_SHARE=1),
        job("QGIS in German", "win", T_LANG="de"), job("newest QGIS", "win", T_QGIS="qgis"),
        job("newest QGIS, buttons", "win", "every_button", T_QGIS="qgis"), job("newest QGIS, random", "win", "random_use", "1 2 3 4", T_QGIS="qgis", T_STEPS=2500),
        job("every button", "win", "every_button"), job("odd files", "win", "odd_files", "1 2 3"), job("long session", "win", "long_session"),
        job("circles", "win", "circle_storm", seeds(1, 8)), job("speed", "win", "speed"),
        *many("random", "win", "random_use", 10, 8, first=10, T_STEPS=2500),
        *[x for v in LINUX for x in many("random", v, "random_use", 3, 12, 3, first=200, T_STEPS=2500)],
        *[job("odd files again and again", v, "odd_files", seeds(1, 12), 3) for v in LINUX],
        *[job("weeks of use", v, "many_weeks") for v in LINUX], *[job("killed", v, "killed") for v in LINUX],
        *[job("circles", v, "circle_storm", seeds(20, 12), 3) for v in LINUX], *[job("long session", v, "long_session") for v in LINUX],
    ],
    # what had something to look at in "computers", and a day of trackings with every kind of satellite layer
    "again": [
        job("small screen", "win", T_SCREEN="1280x720"), job("shared folder", "win", T_SHARE=1), job("QGIS in German", "win", T_LANG="de"),
        job("newest QGIS", "win", T_QGIS="qgis"), job("every button", "win", "every_button"), job("newest QGIS, buttons", "win", "every_button", T_QGIS="qgis"),
        job("shared folder, circles", "win", "circle_storm", "1 2 3", T_SHARE=1),
        job("newest QGIS, random", "win", "random_use", "4 5", T_QGIS="qgis", T_STEPS=2500),
        job("day of trackings", "win", "day_storm", "1 2"), job("day of trackings, newest QGIS", "win", "day_storm", "1 2", T_QGIS="qgis"),
        job("day of trackings, small screen", "win", "day_storm", T_SCREEN="1280x720"), job("day of trackings, 150%", "win", "day_storm", QT_SCALE_FACTOR="1.5", T_SCREEN="1920x1080"),
        job("day of trackings, shared folder", "win", "day_storm", T_SHARE=1),
        *[job("day of trackings", v, "day_storm", "1 2", 2) for v in LINUX],
        *[job("random", v, "random_use", "204 209 230 232", 2, T_STEPS=2500) for v in LINUX],
    ],
    # everything once more on Windows, before a version
    "before": [
        job("update from 1.16.1", "win", T_OLDER="1.16.1"), job("first install, dark", "win", T_THEME="dark"), job("small screen", "win", T_SCREEN="1280x720"),
        job("screen at 150%", "win", QT_SCALE_FACTOR="1.5", T_SCREEN="1920x1080"), job("shared folder", "win", T_SHARE=1), job("QGIS in German", "win", T_LANG="de"),
        job("newest QGIS", "win", T_QGIS="qgis"), job("every button", "win", "every_button"), job("newest QGIS, buttons", "win", "every_button", T_QGIS="qgis"),
        job("every button, 150%", "win", "every_button", QT_SCALE_FACTOR="1.5", T_SCREEN="1920x1080"), job("odd files", "win", "odd_files"),
        job("shared folder, odd files", "win", "odd_files", T_SHARE=1), job("long session", "win", "long_session"), job("long session, newest QGIS", "win", "long_session", T_QGIS="qgis"),
        job("long session", "3.22", "long_session"),
        job("circles as one", "win", "circles_drawn"), job("circles as one, newest QGIS", "win", "circles_drawn", T_QGIS="qgis"),
        job("circles", "win", "circle_storm", "1 2 3 4"), job("shared folder, circles", "win", "circle_storm", "1 2", T_SHARE=1), job("day of trackings", "win", "day_storm"),
        job("day of trackings, newest QGIS", "win", "day_storm", T_QGIS="qgis"), job("newest QGIS, random", "win", "random_use", seeds(650, 8), T_QGIS="qgis", T_STEPS=2500),
        job("speed", "win", "speed"), *[job("day of trackings", v, "day_storm") for v in LINUX],
        *many("random", "win", "random_use", 6, 8, first=600, T_STEPS=2500),
        *[x for v in LINUX for x in many("random", v, "random_use", 2, 12, 3, first=700, T_STEPS=2500)],
        *[job("everything", v) for v in LINUX], *[job("circles as one", v, "circles_drawn") for v in LINUX], *[job("killed", v, "killed") for v in LINUX],
        *[job("odd files", v, "odd_files") for v in LINUX], *[job("weeks of use", v, "many_weeks") for v in LINUX],
    ],
    # with "before": work of older releases goes on, a write to the disk fails, and nothing is slower than in the last release
    "older": [*[job("from older releases", "3.44", "upgrade", v, 3) for v in ("1.0.0 1.2.0 1.4.0 1.5.0 1.7.0 1.8.0", "1.9.0 1.10.0 1.11.0 1.12.0 1.13.0 1.13.1", "1.14.0 1.15.0 1.15.1 1.16.0 1.16.1")],
              job("from older releases", "3.22", "upgrade", "1.15.0 1.16.0 1.16.1", 3), *[job("a write fails: " + w, "3.44", "fails_at", "0 1 2 3", 4, T_OF=4, T_WORKS=w) for w in ("weeks circle", "run", "move", "visit plan csv")],
              *[job("against 1.16.1", v, "faster", "1.16.1") for v in LINUX]],
    # the crash of QGIS that came once, while the pictures of a day were made without internet
    "crash": [*many("pictures", "win", "picture_storm", 4, 4, T_QGIS="qgis", T_DEBUG=1, T_STEPS=200), *many("pictures, LTR", "win", "picture_storm", 2, 4, first=50, T_DEBUG=1, T_STEPS=200),
              *many("pictures, refused", "win", "picture_storm", 3, 4, first=100, T_QGIS="qgis", T_DEBUG=1, T_ONLY="refused", T_STEPS=200),
              *many("pictures, memory checked", "win", "picture_storm", 2, 2, first=200, T_QGIS="qgis", T_DEBUG=1, T_HEAP=1, T_STEPS=100),
              job("pictures", "4.4", "picture_storm", seeds(300, 6), 3, T_STEPS=200), job("pictures", "3.44", "picture_storm", seeds(300, 6), 3, T_STEPS=200)],
    "clicks": many("clicks", "win", "random_use", 8, 8, first=900, T_DEBUG=1, T_STEPS=2500) + many("clicks, newest", "win", "random_use", 6, 8, first=1000, T_DEBUG=1, T_QGIS="qgis", T_STEPS=2500),
    "day": many("the day, newest", "win", "smoke", 5, 3, T_DEBUG=1, T_QGIS="qgis") + many("clicks", "win", "random_use", 7, 6, first=616, T_DEBUG=1, T_STEPS=2500),
    "memory": many("the day, memory checked", "win", "smoke", 8, 1, first=100, T_DEBUG=1, T_HEAP=1, T_QGIS="qgis", T_MINUTES=100)
              + many("the day, memory checked, LTR", "win", "smoke", 4, 1, first=200, T_DEBUG=1, T_HEAP=1, T_MINUTES=100) + many("the day, newest", "win", "smoke", 8, 8, first=300, T_DEBUG=1, T_QGIS="qgis"),
    # online layers that fail, as QGIS is and with what the plugin does about it
    # only the first tiles that fail after the start of QGIS are dangerous, so many short runs
    "offline": many("QGIS alone", "win", "picture_storm", 10, 70, T_ONLY="offline", T_RAW=1, T_STEPS=1, T_DEBUG=1, T_MINUTES=3, T_QGIS="qgis")
               + many("with the plugin", "win", "picture_storm", 10, 70, T_ONLY="offline", T_STEPS=1, T_DEBUG=1, T_MINUTES=3, T_QGIS="qgis"),
    # QGIS closed once in a thread of its own, a moment after a weekly run at real size
    "after-run": many("run and search", "win", "speed", 14, 8, T_DEBUG=1, T_PART="run", T_MINUTES=12),
    # on a Mac QGIS did not end after it was closed by the test. With the plugin only, or always?
    "mac-close": [job("closing, " + w, v, "killed", system=ARM, T_WORKS=w, T_HOWS="close", T_AFTERS="0.5") for w in ("bare", "weeks circles") for v in ("3.44", "4.4")],
    # every test with a moved clock
    "clock": [*[job("the day", v, T_DATE=day, TZ=zone, **(dict(system="Debian 12", image="debian:12") if v == "3.22" else {})) for v, day, zone in (("3.44", "2026-12-31 15:00:00", "Asia/Manila"), ("3.22", "2027-01-01 09:00:00", "Asia/Manila"),
                  ("4.4", "2028-03-01 08:00:00", "Pacific/Kiritimati"), ("3.44", "2028-02-28 12:00:00", "America/St_Johns"), ("3.22", "2032-12-29 10:00:00", "Asia/Manila"), ("4.4", "2027-03-27 16:00:00", "Europe/Berlin"))],
              job("weeks over New Year", "3.44", "many_weeks", T_DATE="2026-12-31 10:00:00", TZ="Asia/Manila"), job("day of trackings", "3.44", "day_storm", T_DATE="2026-12-31 15:00:00", TZ="Asia/Manila"),
              *[job("pages against 1.16.1", v, "pictures", "1.16.1", T_THEME="light", T_DATE="2027-01-04 10:00:00") for v in ("3.44", "4.4")]],
    "who": [job("old board, " + x, "3.44", "with_others", "14000 14002", T_THEN="random_use", T_STEPS=1500, T_WITH=x) for x in OTHERS.split(",")],
    "board": many("other plugins, old board", "win", "with_others", 4, 2, first=14000, T_THEN="random_use", T_STEPS=1500, T_WITH=OTHERS),
    "others": [*many("other plugins, random clicks", "win", "with_others", 4, 2, first=14000, T_THEN="random_use", T_STEPS=1500, T_WITH=OTHERS),
               *[job("other plugins, random clicks", v, "with_others", seeds(14000, 3), T_THEN="random_use", T_STEPS=1500, T_WITH=OTHERS) for v in LINUX], job("other plugins, every tool", "4.4", "with_others", T_THEN="smoke", T_WITH=OTHERS),
               *[job("a write fails: " + w, "win", "fails_at", "1", T_WORKS=w, T_MINUTES=40) for w in ("weeks circle", "visit plan csv")]],
    "debugger": [job("crash on purpose, " + (how or "no"), "win", "crash_on_purpose", "1 2", T_DEBUG=1, T_CRASH=how, T_MINUTES=2, T_QGIS=q) for how in ("heap", "nowhere") for q in ("qgis", "qgis-ltr")],
    # one closed by itself with 611 before 1.17.0: the same clicks again and again, with the debugger beside it
    "again611": [job("clicks %d" % i, "win", "random_use", "611 " + seeds(2000 + i * 10, 5), T_DEBUG=1, T_STEPS=2500) for i in range(16)],
    "help": [job("every button", "win", "every_button")],
    "speed": [job("speed", "win", "speed"), job("speed of 1.16.1", "win", "speed", T_OLDER="1.16.1")],
    "look": [job("every button", "win", "every_button"), job("small screen", "win", T_SCREEN="1280x720"), job("shared folder", "win", T_SHARE=1), job("QGIS in German", "win", T_LANG="de"),
             job("newest QGIS", "win", T_QGIS="qgis"), job("random", "win", "random_use", "4 5 6", T_QGIS="qgis", T_STEPS=2500), job("circles as one", "win", "circles_drawn"),
             job("circles as one, newest QGIS", "win", "circles_drawn", T_QGIS="qgis"), job("long session", "win", "long_session"), job("circles", "win", "circle_storm", "1 2 3"),
             *[job("circles as one", v, "circles_drawn") for v in LINUX], *many("random", "4.4", "random_use", 2, 12, 3, first=300, T_STEPS=2500)],
}

if __name__ == "__main__":
    names = sys.argv[1].split("#")[0].split()           # what follows # only starts the same round again
    only = [names.pop(names.index(x))[5:] for x in ("only-win", "only-linux", "only-mac") if x in names]       # one of the systems
    jobs = split([dict(x, id="%s-%02d" % (r, n)) for r in names for n, x in enumerate(ROUNDS[r])])
    print(json.dumps({k: v if k in (only or jobs) else [] for k, v in jobs.items()}))
