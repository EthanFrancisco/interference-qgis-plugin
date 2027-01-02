"""Runs inside QGIS (tests/run.sh light random_use): thousands of random clicks, menus, words and project changes, often faster than the plugin can finish.

T_SEED=n picks another order, T_STEPS=n the number of steps. On an error the log shows the steps before it. Each step has random
numbers of its own, so T_TAKE="3 17 40" does only these steps, as they were. shorten.py finds the few that matter that way."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))

import collections

from qgis.PyQt import sip

SEED, STEPS = int(os.environ.get("T_SEED") or 1), int(os.environ.get("T_STEPS") or 3000)
TAKE = [int(x) for x in os.environ.get("T_TAKE", "").split()] or range(STEPS)
FAULT = {int(x) for x in os.environ.get("T_FAULT", "").split()}       # steps that fail when all of them were done, to try shorten.py
R = random.Random(SEED)
last = collections.deque(maxlen=14)
trail = open(OUT + "/steps.txt", "w", encoding="utf-8")
count = collections.Counter()
quick_pump = globals()["pump"]


def note(*a):
    last.append(" ".join(str(x) for x in a)[:110])
    print(last[-1], file=trail, flush=True)       # when QGIS crashes, this file has the steps before it
    count[a[0]] += 1


def hook(t, v, tb, messagebar=False):
    L("FAIL uncaught", "".join(traceback.format_exception(t, v, tb)), "after:\n   " + "\n   ".join(last))


WORDS = ["booster 1", "SITE00", "bcf001", "", "x", "(", "[a-z", "SITE001, SITE002\nSITE003\tnone", "ñ", "'", '"', "\\", "%", "1" * 300]


class Someone:
    """Answers dialogs and menus at random."""
    @staticmethod
    def menu(menu, *a):
        def every(m):
            for x in m.actions():
                if x.menu() is not None:
                    yield from every(x.menu())
                elif not x.isSeparator() and x.isEnabled():
                    yield x
        actions = list(every(menu))
        if not actions or R.random() < .2:
            return None
        x = R.choice(actions)
        note("menu", x.text())
        x.trigger()
        return x

    @staticmethod
    def dialog(d, *a):
        note("dialog", type(d).__name__)
        for w in d.findChildren(QPlainTextEdit):
            w.setPlainText("\n".join("BCF%03d\t%s" % (R.randrange(40), R.choice(["", "12-30-2026", "2027-01-05", "x"])) for _ in range(R.randrange(12))))
        for t in d.findChildren(QTableWidget):
            for i in range(t.rowCount()):
                if t.item(i, 0) is not None and R.random() < .3:
                    t.item(i, 0).setCheckState(R.choice([Qt.CheckState.Checked, Qt.CheckState.Unchecked]))
        quick_pump(.05)
        if R.random() < .7:
            boxes = [b for b in d.findChildren(QPushButton) if b.isEnabled()]
            if boxes:
                b = R.choice(boxes)
                note("presses", b.text())
                if b.menu() is not None:         # a real menu would wait for a real mouse
                    b.menu().aboutToShow.emit()
                    Someone.menu(b.menu())
                else:
                    b.click()
        code = d.result()
        d.hide()
        return code


def install():
    A.install()
    QMenu.exec = lambda self, *a: Someone.menu(self, *a)
    if hasattr(QMenu, "exec_"):
        QMenu.exec_ = QMenu.exec
    QDialog.exec = lambda self, *a: Someone.dialog(self, *a)
    QMessageBox.question = staticmethod(lambda *a, **k: R.choice([Yes, Yes, No, QMessageBox.StandardButton.Cancel]))
    for name in ("warning", "information", "critical"):
        setattr(QMessageBox, name, staticmethod(lambda *a, **k: note("message", a[2])))
    path = lambda *a, **k: (R.choice([OUT + "/r%d%s" % (R.randrange(5), R.choice([".csv", ".xlsx", ".pdf", ""])), "", OUT + "/none/x.csv"]), "")
    QFileDialog.getSaveFileName = staticmethod(path)
    QFileDialog.getOpenFileName = staticmethod(lambda *a, **k: (R.choice([OUT + "/weekly.csv", OUT + "/master.csv", OUT + "/weekly2.csv", OUT + "/master2.csv", "", OUT + "/none.csv"]), ""))
    QFileDialog.getOpenFileNames = staticmethod(lambda *a, **k: (R.sample([OUT + "/w%d.csv" % n for n in (50, 51, 53)] + [OUT + "/master.csv"], R.randrange(4)), ""))
    QFileDialog.getExistingDirectory = staticmethod(lambda *a, **k: R.choice([OUT, OUT, ""]))
    QInputDialog.getText = staticmethod(lambda *a, **k: (R.choice(["01-05-2027", "12-31-2026", "13-45-2026", "", "gate locked"]), R.random() < .8))
    QInputDialog.getItem = staticmethod(lambda *a, **k: (R.choice(a[3]), R.random() < .8))


def own_log(text, tag, level, *a):
    """What the plugin writes in the log of QGIS. An error that it caught itself shows nowhere else."""
    if tag == "Interference Toolkit":
        bad = "could not start" in text or "unload" in text       # the others, such as a file that isn't there, are expected
        L("FAIL in the log" if bad else "LOG", text, "after:\n   " + "\n   ".join(last) if bad else "")


def main():
    QgsApplication.messageLog().messageReceived.connect(own_log)
    T, s, r = start()
    install()
    network()
    import datetime
    for n, monday in ((50, (2026, 12, 7)), (51, (2026, 12, 14)), (53, (2026, 12, 28))):
        days = [(datetime.date(*monday) + datetime.timedelta(x)).strftime("%m/%d/%Y") for x in range(7)]
        weekly_file("w%d.csv" % n, days, lambda i, k: (i * n + k) % 8)
    P, canvas, win = QgsProject.instance(), iface.mapCanvas(), iface.mainWindow()
    from interference_toolkit.tools.site_circles import site_circles as M
    # the made-up layers as files, so they are still there after a project is opened again
    for l, name in ((s, "sites"), (r, "sources")):
        o = QgsVectorFileWriter.SaveVectorOptions()
        o.driverName = "GPKG"
        (getattr(QgsVectorFileWriter, "writeAsVectorFormatV3", None) or QgsVectorFileWriter.writeAsVectorFormatV2)(l, OUT + "/%s.gpkg" % name, P.transformContext(), o)
        g = P.layerTreeRoot().findLayer(l.id()).parent()
        new = QgsVectorLayer(OUT + "/%s.gpkg" % name, name, "ogr")
        P.addMapLayer(new, False)
        g.addLayer(new)
        P.removeMapLayer(l.id())
    c = T.tool("site_circles").panel
    c.refresh_targets()
    for combo, name in ((c.combo, "sites"), (c.src_combo, "sources")):
        combo.setCurrentIndex(combo.findData("l:" + P.mapLayersByName(name)[0].id()))
    P.write(OUT + "/proj.qgz")


    def diagram():
        """The window of the block diagram. It is made when it is opened for the first time."""
        tool = qgis.utils.plugins["interference_toolkit"].tool("cells_interfered_wedge")
        if tool.window is None:
            tool.show()
            tool.window.pace.setCurrentIndex(tool.window.pace.findData("Instant"))
        return tool.window

    w = diagram()
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)

    def places():
        T = qgis.utils.plugins["interference_toolkit"]
        # the panel more often, as most of the plugin is there
        return [x for x in (T.panel, T.panel, T.panel, T.tool("week_plan").board, T.tool("week_plan").board, diagram()) if x.isVisible()] or [T.panel]

    def visible(kind):
        found = [x for x in R.choice(places()).findChildren(kind) if x.isVisible() and x.isEnabled()]
        return R.choice(found) if found else None

    def click():
        b = visible(QAbstractButton)
        if b is not None and (b.text() != "Replay" or R.random() < .1):
            note("click", type(b).__name__, b.text() or b.objectName() or b.toolTip())
            if isinstance(b, (QToolButton, QPushButton)) and b.menu() is not None:
                b.menu().aboutToShow.emit()       # a real menu would wait for a real mouse
                Someone.menu(b.menu())
            else:
                b.click()

    def page():
        T = qgis.utils.plugins["interference_toolkit"]
        a = R.choice(T.toolbar.actions())
        note("toolbar", a.text())
        a.trigger()

    def row():
        t = visible(QTreeWidget) or visible(QTableWidget)
        if isinstance(t, QTreeWidget) and t.topLevelItemCount():
            i = t.topLevelItem(R.randrange(t.topLevelItemCount()))
            while i.childCount() and R.random() < .7:
                i.setExpanded(True)
                i = i.child(R.randrange(i.childCount()))
            note("row", i.text(0), "of", t.headerItem().text(0))
            if R.random() < .5:
                t.clearSelection()
            t.setCurrentItem(i)
            i.setSelected(True)
            pos = t.visualItemRect(i).center()
            what = R.randrange(3)
            if what == 0:
                t.itemClicked.emit(i, 0)
            elif what == 1:
                t.itemDoubleClicked.emit(i, 0)
            else:
                t.customContextMenuRequested.emit(pos)
        elif isinstance(t, QTableWidget) and t.rowCount():
            n = R.randrange(t.rowCount())
            note("table row", n)
            t.selectRow(n)
            if R.random() < .5:
                t.cellClicked.emit(n, 0)
            else:
                t.customContextMenuRequested.emit(t.visualItemRect(t.item(n, 0)).center())

    def cards():
        l = visible(QListWidget)
        if l is not None and l.count():
            i = l.item(R.randrange(l.count()))
            note("card", i.text())
            i.setSelected(True)
            if R.random() < .4:
                l.itemClicked.emit(i)
            else:
                l.customContextMenuRequested.emit(l.visualItemRect(i).center())

    def header():
        t = visible(QHeaderView)
        if t is not None and t.count():
            note("header", t.count())
            t.sectionClicked.emit(R.randrange(t.count()))

    def tab():
        t = visible(QTabWidget)
        if t is not None:
            note("tab", t.count())
            t.setCurrentIndex(R.randrange(t.count()))

    def pick():
        b = visible(QComboBox)
        if b is not None and b.count() and b is not w.pace:
            n = R.randrange(b.count())
            note("combo", b.itemText(n))
            b.setCurrentIndex(n)
            b.activated.emit(n)

    def write():
        e = visible(R.choice([QLineEdit, QPlainTextEdit]))
        if e is not None:
            text = R.choice(WORDS)
            note("type", repr(text))
            e.setPlainText(text) if isinstance(e, QPlainTextEdit) else e.setText(text)

    def number():
        e = visible(R.choice([QSpinBox, QSlider, QDateEdit]))
        if isinstance(e, QDateEdit):
            e.setDate(QDate(2026, 12, 20).addDays(R.randrange(30)))
        elif e is not None:
            e.setValue(R.randint(e.minimum(), min(e.maximum(), e.minimum() + 40)))
        note("number", type(e).__name__)

    def on_map():
        layers = [l for l in P.mapLayers().values() if isinstance(l, QgsVectorLayer) and l.isValid() and l.featureCount() > 0]
        if layers:
            l = R.choice(layers)
            ids = [f.id() for f in l.getFeatures(QgsFeatureRequest().setLimit(40))]
            note("select", l.name(), len(ids))
            l.selectByIds(R.sample(ids, min(len(ids), R.choice([0, 1, 1, 3]))))
        if R.random() < .3 and P.mapLayersByName("sites"):
            l = P.mapLayersByName("sites")[0]
            f = next(l.getFeatures(QgsFeatureRequest().setFilterFid(1 + R.randrange(30))), None)
            if f is not None:
                note("map tool", f.id())
                R.choice([c.do_add, c.do_select])(l, f)
        canvas.zoomByFactor(R.choice([.5, 2, 1]))

    def layers_panel():
        nodes = P.layerTreeRoot().findLayers()
        if nodes:
            n = R.choice(nodes)
            keep = n.name() in ("sites", "sources")
            what = R.randrange(4)
            note("layer", n.name(), what)
            if what == 0 and not keep:
                P.removeMapLayer(n.layerId())
            elif what == 1:
                n.setItemVisibilityChecked(not n.itemVisibilityChecked())
            elif what == 2:
                n.layer() and n.layer().setName(n.name() if keep else "renamed %d" % R.randrange(9))
            # not a filter on a temporary layer: QGIS 3.22 to 4.4 can crash then, when a layer comes or goes while the map is drawn
            # (QgsMemoryFeatureSource asks the project from the thread that draws, and QgsProject forgets its variables meanwhile)
            elif n.layer() is not None and isinstance(n.layer(), QgsVectorLayer) and n.layer().providerType() != "memory" and not keep:
                n.layer().setSubsetString(R.choice(["", "1=0"]))

    def project():
        what = R.randrange(6)
        note("project", what)
        if what < 3:
            P.write(OUT + "/proj.qgz")
        elif what < 5:
            P.read(OUT + "/proj.qgz")
        else:
            P.clear()
            P.read(OUT + "/proj.qgz")

    def plugin():
        if R.random() < .15:
            note("reload")
            nonlocal T, c, w
            old = T.tool("week_plan").board
            T.tool("week_plan").open()
            quick_pump(.05)
            before = old.isVisible(), old.isFloating()

            def back(on, old=old):
                if on:                        # the board of a version that is gone may never show again
                    L("FAIL uncaught, the old board came back", before, old.isFloating(), "".join(traceback.format_stack(limit=12)[2:]), "after:\n   " + "\n   ".join(last))
            old.visibilityChanged.connect(back)
            state = win.saveState(77)
            qgis.utils.reloadPlugin("interference_toolkit")
            win.restoreState(state, 77)       # as Data Plotly does when a project opens, which shows every dock with a name it knows
            if not sip.isdeleted(old) and old.isVisible():
                L("FAIL uncaught, the old board is still there", before, old.isFloating(), old.parent(), [x.objectName() for x in win.findChildren(QDockWidget) if x.isVisible()])
            T = qgis.utils.plugins["interference_toolkit"]
            c = T.tool("site_circles").panel
            w = diagram()
        else:
            win.resize(R.randint(1000, 1500), R.randint(650, 950))
            note("resize")

    def states():
        """What the project knows of each circle. Layers that this test filtered by hand are left out."""
        M.READ.clear()
        own = [l for l in M.circle_layers() if l.isValid() and M.OWN_FILTER.fullmatch(l.subsetString().strip())]
        return {l.id(): (M.circle_info(l), str(l.customProperty("visit_status") or ""), str(l.customProperty("visit_note") or "")) for l in own}

    def rules(step):
        """What must be true whatever anyone did before (the idea of property-based testing)."""
        import sqlite3
        c = T.tool("site_circles").panel
        layers = M.circle_layers()
        sites = [l.customProperty("circle_site") for l in layers]
        ok("no site has two circles, step %d" % step, len(sites) == len(set(sites)), [x for x in sites if sites.count(x) > 1])
        now = states()
        ok("every circle has its day, step %d" % step, all(M.day_key(x[0][1]) != x[0][1] for x in now.values()), [x for x in now.values() if M.day_key(x[0][1]) == x[0][1]][:3])
        T.panel.open("site_circles")
        c.tabs.setCurrentIndex(2)
        for combo in (c.week_combo, c.visit_combo) if hasattr(c, "week_combo") and hasattr(c, "visit_combo") else ():
            combo.setCurrentIndex(0)
        c.refresh_schedule()
        group = P.layerTreeRoot().findGroup(M.SCHEDULE_GROUP)
        for week in group.children() if group is not None else ():
            days = {M.week_of(d.name()) for d in week.children()} - {""}
            ok("a week holds its own days, step %d" % step, days <= {week.name()} or not M.WEEK_GROUP.fullmatch(week.name()), (week.name(), days)) if days - {week.name()} else None
        if not os.path.exists(T.history.path):        # no week was saved yet
            return
        db = sqlite3.connect(T.history.path)
        ok("the saved weeks are whole, step %d" % step, db.execute("PRAGMA quick_check").fetchone()[0] == "ok" and not T.history.damaged)
        db.close()
        ok("no half files, step %d" % step, not [f for f in os.listdir(OUT) if f.endswith((".part", "-journal"))], [f for f in os.listdir(OUT) if f.endswith((".part", "-journal"))])
        P.write(OUT + "/proj.qgz")
        P.read(OUT + "/proj.qgz")
        quick_pump(.5)
        ok("a project opens as it was saved, step %d" % step, states() == now, [(k, v, states().get(k)) for k, v in now.items() if states().get(k) != v][:3])

    jobs = [(click, 30), (page, 9), (row, 20), (cards, 9), (header, 4), (tab, 7), (pick, 7), (write, 6), (number, 5), (on_map, 5), (layers_panel, 3),
            (project, 1), (plugin, 1)]
    bag = [j for j, n in jobs for _ in range(n)]
    began, slow = time.time(), []
    done = set()
    for n in TAKE:
        R.seed("%d step %d" % (SEED, n))
        print("#%d" % n, file=trail, flush=True)
        done.add(n)
        if FAULT and FAULT <= done:
            FAULT.clear()
            L("FAIL a mistake on purpose")
        job = R.choice(bag)
        t = time.time()
        try:
            job()
        except Exception:
            text = traceback.format_exc()
            L("FAIL step %d" % n, text, "after:\n   " + "\n   ".join(last))
        t = time.time() - t
        if t > 1.5:
            slow.append(("%.1f s" % t, list(last)[-2:]))
        wait = R.random()
        if wait < .5:
            QApplication.processEvents()
        elif wait < .9:
            end = time.time() + R.random() * .15
            while time.time() < end:
                QApplication.processEvents()
        elif wait > .985:
            quick_pump(.5)                    # with a clean-up of Python
        if n % 500 == 499:
            from interference_toolkit.layer_cache import heavy      # a reload has made a new one
            t = time.time()
            while (heavy() or QgsApplication.taskManager().countActiveTasks()) and time.time() - t < 180:       # the real roads of a very large circle
                quick_pump(.2)
            quick_pump(1)
            T = qgis.utils.plugins["interference_toolkit"]
            w = diagram()
            pages = [x.shell.progress for x in (T.tool("site_circles").panel, T.tool("search_group").page, T.tool("week_memory").page)]
            memory = int(next(l for l in open("/proc/self/status") if l.startswith("VmRSS")).split()[1]) // 1024 if os.path.exists("/proc/self/status") else 0
            ok("quiet after step %d" % (n + 1), not heavy() and gc.isenabled() and not M.QuietMap.depth and not canvas.isFrozen() and w.btn_run.isEnabled()
               and not w.busy and all(p.content.isEnabled() and p.isHidden() for p in pages),
               (heavy(), gc.isenabled(), M.QuietMap.depth, canvas.isFrozen(), w.btn_run.isEnabled(), w.busy, [(p.content.isEnabled(), p.isHidden()) for p in pages],
                "%d MB, %d circles, %.0f s" % (memory, len(M.circle_layers()), time.time() - began),
                [(x.description(), int(x.status()), x.isCanceled()) for x in QgsApplication.taskManager().activeTasks()]))
        if n % 500 == 499 and P.homePath():
            rules(n + 1)
    L("steps", dict(count))
    L("slow", slow[:20])
    qgis.utils.unloadPlugin("interference_toolkit")
    quick_pump(1)
    flush()
    ok("unload", not win.findChildren(QDockWidget, "InterferenceToolkitPanel"))


def go():
    try:
        main()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc(), "after:\n   " + "\n   ".join(last))
    L("END")
    log.flush()
    os._exit(0)


sys.excepthook = hook
qgis.utils.showException = lambda t, v, tb, *a, **k: hook(t, v, tb)
QTimer.singleShot(3000, go)
