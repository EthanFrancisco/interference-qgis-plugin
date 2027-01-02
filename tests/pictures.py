"""Runs inside QGIS (see pictures.sh): a picture of every page, tab, window and help page, always with the same made-up data."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))
PLACE = os.environ["T_PICTURES"]


def picture(widget, name, size=None):
    if size:
        widget.resize(*size)
    for w in widget.findChildren(QWidget):          # a cursor that blinks is not a change
        if isinstance(w, (QLineEdit, QTextEdit, QPlainTextEdit)):
            w.clearFocus()
    pump(.7)
    image = widget.grab().toImage()
    image.save("%s/%s.png" % (PLACE, name))
    L("LOG", name, image.width(), image.height())


def main():
    QgsSettings().setValue("InterferenceToolkit/motion", False)
    QgsSettings().setValue("InterferenceToolkit/animations", False)
    if DARK:
        QgsApplication.setUITheme("Night Mapping")
        iface.currentThemeChanged.emit("Night Mapping")
    iface.mainWindow().resize(1500, 950)
    T, s, r = start()
    pump(4)
    from interference_toolkit.ui import motion
    motion.enabled = lambda *a: False
    qgis.utils.iface.messageBar().clearWidgets()
    c = T.tool("site_circles").panel
    T.panel.open("site_circles")
    c.refresh_targets()
    c.combo.setCurrentIndex(c.combo.findData("l:" + s.id()))
    c.src_combo.setCurrentIndex(c.src_combo.findData("l:" + r.id()))
    day = QDate.currentDate()
    for n, f in enumerate(list(s.getFeatures())[:6]):
        c.date_edit.setDate(day.addDays(n // 2))
        c.do_add(s, f)
    weekly_file("w50.csv", ["12/%d/2026" % d for d in range(7, 14)], lambda i, k: (i + k) % 8)
    weekly_file("w51.csv", ["12/%d/2026" % d for d in range(14, 21)], lambda i, k: (i * 2 + k) % 8)
    T.tool("week_memory").import_files([OUT + "/w50.csv", OUT + "/w51.csv"], OUT + "/master.csv")
    T.tool("cells_interfered_wedge").show()
    w = T.tool("cells_interfered_wedge").window
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)
    picture(w, "window-before")
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.btn_run.click()
    from interference_toolkit.layer_cache import heavy
    t = time.time()
    while (heavy() or w.busy or T.tool("week_memory").task is not None) and time.time() - t < 120:
        pump(.3)
    pump(2)
    picture(w, "window-after")
    w.hide()
    panel = T.panel
    for wide in (380, 560):
        for key, (page, _button) in panel.pages.items():
            panel.open(key)
            tabs = page.findChildren(QTabWidget)
            for n in range(tabs[0].count() if tabs else 1):
                if tabs:
                    tabs[0].setCurrentIndex(n)
                    pump(.3)
                picture(panel.body, "%s%s-%d" % (key, "-%d" % (n + 1) if tabs else "", wide), (wide, 800))
    T.tool("week_plan").open()
    board = T.tool("week_plan").board
    pump(1)
    picture(board, "plan-my-week", (1100, 700))
    board.fill_week()
    picture(board, "plan-my-week-filled", (1100, 700))
    board.hide()
    for i in range(T.help.topic.count()):
        key = T.help.topic.itemData(i)
        if key is not None:
            T.help.open(key)
            picture(panel.body, "help-" + str(key), (460, 900))


def go():
    try:
        main()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc())
    L("END")
    log.flush()
    os._exit(0)


exec(compile(source[source.index("def hook("):], "end", "exec"))
