"""Runs inside QGIS (tests/run.sh light fails_at): the disk is full, or a file can't be written, at the worst moment.

The way SQLite is tested: the first write of some work fails, then the second, and so on, until the work ends without one that fails.
Each time once with a single failure and once with every write after it failing too. Afterwards nothing that was saved before may
be gone or half there, the person is told, and the same work succeeds when the disk works again.
T_SEED=n of T_OF takes only every T_OF-th moment, so many jobs can share the moments. T_WORKS = the kinds of work."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "killed.py"), encoding="utf-8").read()
os.environ.update(T_WORK="", T_AFTER="0", T_HOW="", T_STEP="1")
exec(compile(source[:source.index("def work(T)")], "helpers", "exec"))
import builtins
import collections

PART, OF = int(os.environ.get("T_SEED") or 1) % int(os.environ.get("T_OF") or 1), int(os.environ.get("T_OF") or 1)
WORKS = (os.environ.get("T_WORKS") or "weeks run circle move visit plan csv").split()
NO_ROOM = "No space left on device"


class Disk:
    """Counts what the plugin writes, and lets the n-th time fail."""
    count, at, after, on, failed, kinds = 0, 0, False, False, [], collections.Counter()

    @classmethod
    def begin(cls, at, after):
        cls.count, cls.at, cls.after, cls.on, cls.failed = 0, at, after, True, []

    @classmethod
    def fails(cls, what):
        frame, mine = sys._getframe(2), ""
        for _ in range(12):                   # only what the plugin does, not QGIS or this test
            if frame is None:
                break
            if "interference_toolkit" in frame.f_code.co_filename:
                mine = "%s:%d" % (os.path.basename(frame.f_code.co_filename), frame.f_lineno)
                break
            frame = frame.f_back
        if not cls.on or not mine:
            return False
        cls.count += 1
        if cls.count == cls.at or cls.after and cls.count > cls.at:
            while frame is not None and not frame.f_code.co_name == "save_names":
                frame = frame.f_back
            cls.failed.append("%s in %s" % (what, "save_names, " + mine if frame is not None else mine))
            cls.kinds[cls.failed[-1]] += 1
            return True
        return False


class Written:
    """A file that is open for writing."""

    def __init__(self, f, name):
        self.f, self.name_, self.turn = f, name, 0

    def write(self, text):
        self.turn += 1
        if self.turn in (1, 40) and Disk.fails("write " + self.name_):
            self.f.write(text[:len(text) // 2])      # half of it is there, like on a full disk
            raise OSError(28, NO_ROOM)
        return self.f.write(text)

    def __getattr__(self, name):
        return getattr(self.f, name)

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return self.f.__exit__(*a)

    def __iter__(self):
        return iter(self.f)


class Base(sqlite3.Connection):
    """The file with the saved weeks."""

    def execute(self, text, *a):
        if text.lstrip()[:6].upper() in ("INSERT", "DELETE", "UPDATE", "REPLAC") and Disk.fails(text.split()[0]):
            raise sqlite3.OperationalError("database or disk is full")
        return super().execute(text, *a)

    def executemany(self, *a):
        if Disk.fails("INSERT many"):
            raise sqlite3.OperationalError("disk I/O error")
        return super().executemany(*a)

    def commit(self):
        if Disk.fails("commit"):
            raise sqlite3.OperationalError("disk I/O error")
        return super().commit()


def break_things():
    real_open, replace, connect = builtins.open, os.replace, sqlite3.connect

    def opens(path, mode="r", *a, **k):
        if not isinstance(path, (str, os.PathLike)) or not set(mode) & set("wax+"):
            return real_open(path, mode, *a, **k)
        name = os.path.splitext(str(path))[1]
        if Disk.fails("open " + name):
            raise OSError(28, NO_ROOM, str(path))
        f = real_open(path, mode, *a, **k)
        return Written(f, name) if Disk.on else f

    def replaces(a, b, **k):
        if Disk.fails("replace"):
            raise PermissionError(13, "The file is in use by another program", str(b))
        return replace(a, b, **k)
    builtins.open, os.replace = opens, replaces
    sqlite3.connect = lambda *a, **k: connect(*a, **dict(k, factory=Base))
    for name in ("writeAsVectorFormatV3", "writeAsVectorFormatV2"):
        write = getattr(QgsVectorFileWriter, name, None)
        if write is not None:
            setattr(QgsVectorFileWriter, name, staticmethod(
                lambda *a, write=write, **k: (QgsVectorFileWriter.WriterError.ErrCreateDataSource, NO_ROOM, "", "") if Disk.fails("new layer file") else write(*a, **k)))
    create = QgsVectorFileWriter.create

    class NoWriter:
        def hasError(self): return QgsVectorFileWriter.WriterError.ErrCreateDataSource
        def errorMessage(self): return NO_ROOM
    QgsVectorFileWriter.create = staticmethod(lambda *a, **k: NoWriter() if Disk.fails("new layer file") else create(*a, **k))
    for name in ("addFeatures", "deleteFeatures", "changeAttributeValues", "changeGeometryValues"):
        getattr(QgsVectorDataProvider, name)
        act = next(vars(k)[name] for k in QgsVectorDataProvider.__mro__ if name in vars(k))

        def does(self, *a, act=act, name=name, **k):
            if self.name() == "ogr" and Disk.fails(name):
                self.pushError(NO_ROOM)
                return (False, []) if name == "addFeatures" else False
            return act.__get__(self, type(self))(*a, **k)      # bound, or QGIS would skip what the kind of file does itself
        setattr(QgsVectorDataProvider, name, does)


def words(T):
    """Everything that the person can read now."""
    win, w = iface.mainWindow(), T.tool("cells_interfered_wedge").window
    labels = [x for top in (win, w, T.tool("week_plan").board) if top is not None for x in top.findChildren(QLabel)]
    bar = [x.text() for x in iface.messageBar().items()] + [x.title() for x in iface.messageBar().items()]
    return "\n".join([x.text() for x in labels] + bar + A.said)


TOLD = re.compile(r"(?i)could not|couldn't|can't|cannot|not saved|failed|no space|disk|no GeoPackage|in use")


# drawn again with the next window, and read again from the masterlist with the next look: nobody misses these
QUIET = re.compile(r"in theme\.py|save_names|in drive\.py")      # drive.py: distances by road, looked up again


def states():
    """{site: (date, number of rows)} of the circles, read from their file. When the disk fails at every try, a moved circle can have two rows until the project opens
    again. Then only the new one may count."""
    from interference_toolkit.tools.site_circles import site_circles as M
    M.READ.clear()
    return {l.customProperty("circle_site"): (M.circle_info(l)[1], 1 if M.circle_shape(l).equals(max(l.getFeatures(), key=lambda f: f.id()).geometry()) else 0, l.isValid(), str(l.customProperty("visit_status") or "")) for l in M.circle_layers()}


def main():
    T = prepare()
    network()
    P, c, wm, cw, wp = QgsProject.instance(), T.tool("site_circles").panel, T.tool("week_memory"), T.tool("cells_interfered_wedge"), T.tool("week_plan")
    s, today = P.mapLayersByName("sites")[0], QDate.currentDate()
    cw.show()
    w = cw.window
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.with_table.setChecked(True)
    from interference_toolkit.tools.site_circles import safety
    from interference_toolkit.tools.site_circles import site_circles as M
    turn = [0]

    def run():
        for chip, path in ((w.c_weekly, "/weekly2.csv"), (w.c_master, "/master2.csv"), (w.c_out, "")):
            chip.set_path(OUT + path)
        w.btn_run.click()

    def circle():
        c.date_edit.setDate(today.addDays(turn[0] // 5 % 60))
        c.do_add(s, s.getFeature(5 + turn[0] % 25))

    def move():
        c.date_edit.setDate(today.addDays(turn[0] % 60 + 1))
        c.do_add(s, s.getFeature(1))

    def visit():
        c.tabs.setCurrentIndex(2)
        c.refresh_schedule()
        top = c.tree.topLevelItem(0)
        if top is not None:
            c.tree.clearSelection()
            top.setSelected(True)
            c.set_visit(["Ongoing", "Visited", "Planned"][turn[0] % 3])

    def plan():
        board = wp.board
        board.refresh()
        board.fill_week()
        pump(.1)
        board.save()

    def csv_file():
        A.path = OUT + "/out.csv"
        c.export_table()
        A.path = ""
    jobs = {"weeks": lambda: wm.import_files([OUT + "/o%d.csv" % (40 + turn[0] % 10)], OUT + "/master.csv"), "run": run, "circle": circle, "move": move,
            "visit": visit, "plan": plan, "csv": csv_file}
    whole = json.load(open(OUT + "/weeks.json"))
    break_things()
    for name in WORKS:
        for after in (False, True):
            n, most, tries = 0, 60 * OF, 0
            while n < most:
                n += 1
                if n % OF != PART:
                    continue
                turn[0] += 1
                tries += 1
                here = "%s, write %d%s" % (name, n, " and all after it" if after else "")
                if name == "plan":            # free the sites that the last turn has planned, so there is something to save
                    P.removeMapLayers([l.id() for l in circles() if l.customProperty("circle_site") not in ("SITE000", "SITE001")])
                    wp.open()
                    wp.board.monday = today.addDays(1 - today.dayOfWeek() + 7)
                    wp.board.opened = today
                    wp.board.stale = True
                    wp.board.refresh()
                    settle(T, 20)
                A.said.clear()
                iface.messageBar().clearWidgets()
                before, old_wedges = states(), {l.id(): l.source() for l in P.mapLayers().values() if l.customProperty("cells_interfered_wedge")}
                Disk.begin(n, after)
                jobs[name]()
                settle(T, 30)
                pump(.1)
                text, failed = words(T), list(Disk.failed)
                Disk.on = False
                if not failed:
                    break
                now = states()
                known = {x["week"]: x["sites"] for x in T.history.timeline()}
                ok(here + ": the saved weeks are whole", all(known.get(k) == v for k, v in whole.items()) and all(v in (24, 31, 81) for v in known.values()) and not T.history.damaged, (failed[:3], known))
                ok(here + ": every circle of before is there once", all(k in now and now[k][1] == 1 and now[k][2] for k in before), (failed[:3], [(k, v, now.get(k)) for k, v in before.items() if now.get(k) != v][:4]))
                ok(here + ": no circle is half there", all(x[1] == 1 and x[2] and x[0] for x in now.values()), (failed[:3], [(k, x) for k, x in now.items() if x[1] != 1][:4]))
                ok(here + ": the layers of the wedges still show something", all(l.isValid() for l in P.mapLayers().values() if l.id() in old_wedges), failed[:3])
                ok(here + ": the person is told", bool(TOLD.search(text)) or all("safety.py" in x for x in failed) and not [x for x in safety.differences(*M.circle_states(circles())) if x[3]]
                   or all(QUIET.search(x) for x in failed), (failed[:3], c.status.text(), w.status.text(), wm.page.note.text()))
                ok(here + ": nothing stays busy", not w.busy and w.btn_run.isEnabled() and c.isEnabled(), failed[:3])
                jobs[name]()                  # the same again, with a disk that works
                settle(T, 30)
                ok(here + ": works again", states().keys() >= before.keys() and (name != "run" or w.status.text().startswith("Done")), (w.status.text(), c.status.text()))
            L("moments", name, "all after" if after else "one", tries, "the work has %d writes" % Disk.count)
    for what, times in sorted(Disk.kinds.items(), key=lambda x: -x[1]):
        L("failed", times, "x", what)


exec(compile(open(os.path.join(HERE, "qgis_smoke_test.py"), encoding="utf-8").read().split("def go():", 1)[1].join(["def go():", ""]), "end", "exec"))
