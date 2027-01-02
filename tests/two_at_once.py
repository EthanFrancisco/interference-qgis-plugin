"""Runs inside QGIS (tests/run.sh light two_at_once): two windows of QGIS work with the same profile, the same saved weeks and the same
project at the same time, as when someone starts QGIS twice. Nothing that the plugin said it saved may be lost.

The first QGIS prepares the project, starts the second one, and looks at the end what is left. T_SEED, T_STEPS as in random_use.py."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
ME = os.environ.get("T_ME", "1")
os.environ.setdefault("T_WORK", ""), os.environ.setdefault("T_AFTER", "0"), os.environ.setdefault("T_HOW", ""), os.environ.setdefault("T_STEP", "1")
killed = open(os.path.join(HERE, "killed.py"), encoding="utf-8").read()
if ME == "2":                                  # its own log, the other one prints it at the end
    killed = killed.replace('"helpers", "exec"))', '"helpers", "exec"))\nlog = open(OUT + "/log2.txt", "w", encoding="utf-8")', 1)
    _open = open

    def open(path, *a, **k):
        return _open(str(path).replace("/log.txt", "/log2.txt"), *a, **k)
exec(compile(killed[:killed.index("def check():")], "helpers", "exec"))

SEED, STEPS = int(os.environ.get("T_SEED") or 1), int(os.environ.get("T_STEPS") or 60)
R = random.Random("%d of %s" % (SEED, ME))
WEEKS = {"1": range(40, 45), "2": range(45, 50)}[ME]
SITES = {"1": range(1, 11), "2": range(11, 21)}[ME]
saved, made = set(), {}
trail = open(OUT + "/steps%s.txt" % ("" if ME == "1" else "2"), "w", encoding="utf-8")


def both_work(T):
    """Each has weeks and sites of its own, and some that both want."""
    from interference_toolkit.tools.site_circles import site_circles as M
    P, c, wm = QgsProject.instance(), T.tool("site_circles").panel, T.tool("week_memory")
    told, failed = [], []

    def week():
        n = R.choice([*WEEKS, 50, 51])
        wm.import_files([OUT + "/%s%d.csv" % ("o" if n < 50 else "w", n)], OUT + "/master.csv")
        settle(T, 120)
        said = wm.page.note.text()
        told.append(said[:160])
        if "Added" in said:
            saved.add(n)

    def circle():
        s = P.mapLayersByName("sites")[0]
        n = R.choice([*SITES, *SITES, 25])
        day = QDate.currentDate().addDays(R.randrange(6))
        c.date_edit.setDate(day)
        before, was = len(A.said), {l.customProperty("circle_site"): M.circle_info(l)[1] for l in circles()}
        c.do_add(s, s.getFeature(n))
        now = {l.customProperty("circle_site"): M.circle_info(l)[1] for l in circles()}
        site, text = s.getFeature(n)["SITE NAME"], c.status.text()
        if now.get(site) and "%s (%s" % (site, now[site]) in text:        # a full day gives the next one with room, and says so
            made[site] = now[site]
        elif len(A.said) > before and site not in text:                   # not saved, and a message said so
            L("LOG not saved:", site, A.said[before:])
            failed.append(site)
            ok("a circle that could not be saved stays as it was", now.get(site) == was.get(site), (was.get(site), now.get(site)))
        else:
            ok("the circle that was asked for is there", False, (site, "asked " + day.toString(M.DATE_FORMAT), now.get(site), text))

    def visit():
        mine = [l for l in circles() if l.customProperty("circle_site") in made]
        if mine:
            l = R.choice(mine)
            sel, c.selected_circles = c.selected_circles, lambda: [l]
            c.set_visit(R.choice(["Visited", "Ongoing", "Planned"]))
            c.selected_circles = sel

    def look():
        T.panel.open(R.choice(["week_memory", "site_circles", "search_group", "cells_interfered_wedge"]))
        settle(T)

    def write():
        ok("the project can be saved", P.write(OUT + "/proj.qgz"), P.error())

    def again():
        P.read(OUT + "/proj.qgz")
        pump(.5)
        choose(T)

    jobs = [week, week, circle, circle, circle, circle, visit, look, write, again]
    for n in range(STEPS):
        job = R.choice(jobs)
        print("#%d %s" % (n, job.__name__), file=trail, flush=True)
        try:
            job()
        except Exception:
            L("FAIL step %d %s" % (n, job.__name__), traceback.format_exc())
        pump(R.random() * .3)
    settle(T, 120)
    write()
    L("LOG messages", collections.Counter(told).most_common(6) if told else "")


def watch():
    """Nobody is there to answer a question."""
    global closer
    closer = QTimer()
    closer.timeout.connect(lambda: QApplication.activeModalWidget() and (L("LOG dialog closed:", QApplication.activeModalWidget().windowTitle()), QApplication.activeModalWidget().reject()))
    closer.start(500)


def second():
    T = qgis.utils.plugins.get("interference_toolkit")
    ok("the plugin is in the second QGIS too", T is not None)
    A.install()
    watch()
    QgsProject.instance().read(OUT + "/proj.qgz")
    pump(1)
    choose(T)
    open(OUT + "/second.txt", "w").write("here")
    both_work(T)
    json.dump({"weeks": sorted(saved), "sites": made}, open(OUT + "/second.json", "w"))


def first():
    network()
    T = prepare()
    watch()
    place = os.path.join(os.environ.get("T_HOME") or OUT, "profile")
    QgsSettings().sync()
    other = subprocess.Popen([QApplication.applicationFilePath(), "--nologo", "--noversioncheck", "--profiles-path", place, "--code", os.path.join(HERE, "two_at_once.py")],
                             env=dict(os.environ, T_ME="2"), stdout=open(OUT + "/qgis2.txt", "w"), stderr=subprocess.STDOUT)
    t = time.time()
    while not os.path.exists(OUT + "/second.txt") and other.poll() is None and time.time() - t < 120:
        pump(.2)
    ok("a second QGIS works beside this one", os.path.exists(OUT + "/second.txt"), other.poll())
    both_work(T)
    t = time.time()
    while other.poll() is None and time.time() - t < 400:
        pump(.2)
    ok("the second QGIS came to its end", other.poll() == 0 and os.path.exists(OUT + "/second.json"), (other.poll(), open(OUT + "/steps2.txt").read()[-200:]))
    if other.poll() is None:
        other.kill()
    for line in open(OUT + "/log2.txt", encoding="utf-8").read().splitlines():
        L(line if line != "END" else "LOG the second one ended")
    theirs = json.load(open(OUT + "/second.json"))
    # what is there when someone opens it the next day
    P = QgsProject.instance()
    P.clear()
    P.read(OUT + "/proj.qgz")
    pump(1)
    c = choose(T)
    settle(T)
    from interference_toolkit.weeks import from_calendar
    weeks = {w["week"]: w["sites"] for w in T.history.timeline()}
    want = {from_calendar("2026WK%d" % n) for n in saved | set(theirs["weeks"]) | {50, 51}}
    ok("every week that was added is there", want <= set(weeks), (sorted(want - set(weeks)), sorted(weeks)))
    ok("no week is there for a part", all(n == 24 for n in weeks.values()), weeks)
    db = sqlite3.connect(T.history.path)
    ok("the file with the weeks is whole", db.execute("PRAGMA integrity_check").fetchone()[0] == "ok" and not T.history.damaged)
    db.close()
    ok("every circle can be read", all(l.isValid() and l.featureCount() == 1 for l in circles()), [(l.name(), l.isValid(), l.featureCount()) for l in circles()])
    from interference_toolkit.tools.site_circles import safety
    from interference_toolkit.tools.site_circles import site_circles as M
    c.ask_back = lambda found: ([(site, kept) for site, kept, _why, is_lost in found if is_lost], False)
    was = len(circles())
    c.bring_back()
    pump(.5)
    now = {l.customProperty("circle_site"): M.circle_info(l)[1] for l in circles()}
    every = set(made) | set(theirs["sites"])
    ok("every circle is in the project or can come back", every <= set(now), (sorted(every - set(now)), was, len(now), c.status.text()))
    L("LOG", len(weeks), "weeks,", was, "circles in the project,", len(now) - was, "came back")


def go():
    try:
        second() if ME == "2" else first()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc())
    L("END")
    log.flush()
    os._exit(0)


import collections
exec(compile(source[source.index("def hook("):], "end", "exec"))
