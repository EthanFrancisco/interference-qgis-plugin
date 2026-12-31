"""Runs inside QGIS (tests/run.sh light odd_files): files and layers that are not as they should be. Nothing may fail without a clear message, and
nothing that was saved before may be lost."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))

import re
import sqlite3


def put(name, text, enc="utf-8"):
    with open(OUT + "/" + name, "wb") as f:
        f.write(text if isinstance(text, bytes) else text.encode(enc))
    return OUT + "/" + name


def workbook(name, *sheets, change=lambda part, xml: xml, more=()):
    """Writes an .xlsx by hand, so that the test needs no library. A sheet is (its name, CSV text[, "hidden"]). A date in the
    cells becomes a real Excel date, shown as 14-Dec, and a text goes to the shared texts."""
    import datetime
    import zipfile
    from html import escape
    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    main = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main" xmlns:r="http://schemas.openxmlformats.org/officeDocument/2006/relationships"'
    texts, parts, listed, links = {}, {}, "", ""

    def cell(place, v):
        day = re.fullmatch(r"(\d{4})-(\d\d)-(\d\d)", v)
        if day:
            return '<c r="%s" s="1"><v>%d</v></c>' % (place, (datetime.date(*map(int, day.groups())) - datetime.date(1899, 12, 30)).days)
        if re.fullmatch(r"-?\d+(\.\d+)?", v):
            return '<c r="%s"><v>%s</v></c>' % (place, v)
        return '<c r="%s" t="s"><v>%d</v></c>' % (place, texts.setdefault(v, len(texts)))
    for n, (title, text, *state) in enumerate(sheets, 1):
        rows = "".join('<row r="%d">%s</row>' % (y, "".join(cell("%s%d" % (chr(65 + x), y), v) for x, v in enumerate(row) if v))
                       for y, row in enumerate(csv.reader(text.splitlines()), 1) if any(row))
        parts["xl/worksheets/sheet%d.xml" % n] = '%s<worksheet %s><sheetData>%s</sheetData></worksheet>' % (head, main, rows)
        listed += '<sheet name="%s" sheetId="%d" %sr:id="r%d"/>' % (escape(title), n, 'state="hidden" ' if state else "", n)
        links += '<Relationship Id="r%d" Type="x/worksheet" Target="worksheets/sheet%d.xml"/>' % (n, n)
    parts["xl/workbook.xml"] = '%s<workbook %s><sheets>%s</sheets></workbook>' % (head, main, listed)
    parts["xl/_rels/workbook.xml.rels"] = ('%s<Relationships>%s<Relationship Id="s" Type="x/styles" Target="styles.xml"/><Relationship Id="t" '
                                           'Type="x/sharedStrings" Target="/xl/sharedStrings.xml"/></Relationships>') % (head, links)
    parts["xl/styles.xml"] = ('%s<styleSheet %s><numFmts count="1"><numFmt numFmtId="164" formatCode="d\\-mmm"/></numFmts><cellXfs count="2">'
                              '<xf numFmtId="0"/><xf numFmtId="164"/></cellXfs></styleSheet>') % (head, main)
    parts["xl/sharedStrings.xml"] = "%s<sst %s>%s</sst>" % (head, main, "".join("<si><t>%s</t></si>" % escape(t) for t in texts))
    with zipfile.ZipFile(OUT + "/" + name, "w", zipfile.ZIP_DEFLATED) as z:
        for part, xml in list(parts.items()) + list(more):
            z.writestr(part, change(part, xml))
    return OUT + "/" + name


def small_rows():
    """Rows are kept packed, and the columns that nobody asks for as one text. They still give every value."""
    from interference_toolkit.rows import BETWEEN, FIRST, Rows, row_type
    names, out = ["a", "b", "c", "d"], []
    rows = Rows(names, out, lambda: {"c", "a"})
    given = [("1", "x", None, ""), ("2", None, "z", "w"), ("3", "p" + BETWEEN + "q", "", "r")]
    for n in range(FIRST + 50):
        rows.add(given[n % 3])
    ok("values of packed rows", all([r.get(n) or "" for n in names] == [(v or "").replace(BETWEEN, " ") for v in given[i % 3]] for i, r in enumerate(out)), out[:3])
    ok("packed after the first rows", len(out) == FIRST + 50 and all(len(r) == 3 for r in out), (len(out), out[-1]))
    ok("a column that is not there", (out[0].get("e"), out[0].get("e", 5), out[0].get("c", "-"), out[0].get("d", "-")) == (None, 5, "-", ""), out[0])
    ok("all values in order", row_type(names).of(given[1]).all() == given[1] and list(out[1].all()) == ["2", "", "z", "w"], out[1].all())


def excel(T, s, r):
    """Workbooks: the right sheet is found, the answers are those of the CSV files, and a message says what is wrong."""
    small_rows()
    cw, wm = T.tool("cells_interfered_wedge"), T.tool("week_memory")
    from interference_toolkit.tools.cells_interfered_wedge import core, window
    cw.show()
    w = cw.window
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.c_out.set_path(OUT)
    w.min_days.setValue(4)
    weekly, master = open(OUT + "/weekly.csv", encoding="utf-8").read(), open(OUT + "/master.csv", encoding="utf-8").read()
    text = lambda n: "\n".join(",".join("%s" % n if x and y else "Note" for x in range(4)) for y in range(5))
    asked, answer = [], [None]

    def ask(parent, title, question, labels, current, editable):
        asked.append((question, labels, current))
        return (labels[current if answer[0] is None else answer[0]], True) if answer[0] != "cancel" else ("", False)
    real = window.QInputDialog.getItem
    window.QInputDialog.getItem = ask

    def run(a, b):
        del asked[:]
        w.c_weekly.set_path(a)
        w.c_master.set_path(b)
        w.btn_run.click()
        wait(T.tool)
        return w.status.text()

    def result():
        return [{k: x[k] for k in ("cell", "days", "azimuth", "lat", "lon", "beam_type", "band")} for x in w.res["wedges"]]

    def picked(chip, path):                   # what a click on the chip does
        chip.set_path(path)
        chip.changed(chip)
    try:
        run(OUT + "/weekly.csv", OUT + "/master.csv")
        good = result()
        old = {x["week"]: x["sites"] for x in T.history.timeline()}
        a = workbook("w.xlsx", ("Read me", text(1)), ("Assessment", weekly), ("Pivot", text(2)))
        b = workbook("m.xlsx", ("Changes & notes", text(3)), ("LTE", master))
        both = workbook("both.xlsx", ("Weekly", weekly), ("Masterlist", master), ("Old", weekly, "hidden"))
        for name, one, two in (("workbooks", a, b), ("weekly workbook, CSV masterlist", a, OUT + "/master.csv"),
                               ("CSV weekly, masterlist workbook", OUT + "/weekly.csv", b), ("both in one workbook", both, both)):
            said = run(one, two)
            ok("Excel: " + name, said.startswith("Done") and result() == good and not asked, (said[:200], asked))
        ok("Excel: same week as the CSV", {x["week"]: x["sites"] for x in T.history.timeline()} == old, old)
        ok("Excel: the sheet is named in the step", any("sheet Weekly" in str(x[2]) for x in w.step_log), w.step_log[:1])

        # the rows of the last workbooks are kept, and never used for a workbook that was changed
        from interference_toolkit.workbook import Workbook
        rows, unpacked = Workbook.rows, []
        Workbook.rows = lambda self, sheet, *x, **y: (unpacked.append(sheet), rows(self, sheet, *x, **y))[1]
        run(a, b)
        del unpacked[:]
        said = run(a, b)
        ok("Excel: the same workbooks again are not unpacked again", not unpacked and result() == good, (unpacked, said))
        was = os.stat(b)
        workbook("m.xlsx", ("Changes & notes", text(3)), ("LTE", master.replace("L1800", "L2100")))
        os.utime(b, ns=(was.st_atime_ns, was.st_mtime_ns))
        run(a, b)
        ok("Excel: a changed masterlist is read again, also with the same name and date", unpacked == ["LTE"] and os.stat(b).st_mtime_ns == was.st_mtime_ns
           and result() != good and {x["band"] for x in w.res["wedges"]} >= {"L2100"}, unpacked)
        with open(w.kept_file("master"), "r+b") as f:      # damaged
            f.truncate(200)
        b = workbook("m.xlsx", ("Changes & notes", text(3)), ("LTE", master))
        ok("Excel: damaged kept rows do no harm", run(a, b).startswith("Done") and result() == good, w.status.text())
        with open(w.kept_file("master"), "r+b") as f:
            f.truncate(max(300, os.path.getsize(w.kept_file("master")) - 40))
        ok("Excel: kept rows that are cut off are not used", run(a, b).startswith("Done") and result() == good, w.status.text())
        Workbook.rows = rows

        # two sheets that fit
        move = lambda text, days: re.sub(r"20\d\d-\d\d-\d\d", lambda m: str(datetime.date(*map(int, m.group(0).split("-"))) - datetime.timedelta(days)), text)
        import datetime
        W = weekly.splitlines()
        dated = re.sub(r"(\d\d)/(\d\d)/(\d{4})", r"\3-\1-\2", weekly)      # as real Excel dates
        two = workbook("two.xlsx", ("Before", move(dated, 7)), ("Now", dated))
        picked(w.c_weekly, two)
        said = run(two, b)
        ok("Excel: asks once and suggests the newest", len(asked) == 1 and asked[0][2] == 1 and "27 Dec 2026" in asked[0][1][1] and said.startswith("Done"), (asked, said))
        ok("Excel: remembers the answer", run(two, b).startswith("Done") and not asked, asked)
        answer[0] = "cancel"
        picked(w.c_weekly, two)
        ok("Excel: asks again for a file chosen again, and can be cancelled", run(two, b) == "Cancelled." and len(asked) == 1 and not w.busy, w.status.text())
        answer[0] = None
        wm.import_files([two], b)
        wait(T.tool)
        ok("Excel: a workbook with two weeks adds both", all(x in wm.page.note.text() for x in ("2026WK51", "2026WK52")), wm.page.note.text())
        part = workbook("part.xlsx", ("All", dated), ("Mine", "\n".join(dated.splitlines()[:20])))
        wm.import_files([part], b)
        wait(T.tool)
        ok("Excel: a sheet with some of the cells does not replace the full one", "another sheet has more cells" in wm.page.note.text(), wm.page.note.text())

        # workbooks that can't be used
        whole = open(a, "rb").read()
        for name, one, two, want in (
            ("no sheet fits", workbook("x.xlsx", ("A", text(1)), ("B", text(2))), b, "Its sheets are: A, B"),
            ("one sheet, a column is missing", workbook("x1.xlsx", ("A", weekly.replace("Days >-105", "Days"))), b, "has no column"),
            ("swapped", workbook("x2.xlsx", ("A", master)), workbook("x3.xlsx", ("A", weekly)), "swapped"),
            ("empty", workbook("x4.xlsx", ("A", "")), b, "is empty"),
            ("cut off", put("x5.xlsx", whole[:len(whole) // 2]), b, "damaged"),
            ("a wrong byte", put("x6.xlsx", whole[:900] + bytes([whole[900] ^ 255]) + whole[901:]), b, "damaged"),
            ("binary workbook", workbook("x7.xlsb", ("A", weekly), more=[("xl/workbook.bin", "")]), b, ".xlsb"),
            ("old workbook", put("x8.xls", b"\xd0\xcf\x11\xe0" + bytes(900)), b, "old Excel format"),
            ("password", put("x9.xlsx", b"\xd0\xcf\x11\xe0" + bytes(900) + "EncryptedPackage".encode("utf-16-le")), b, "protected"),
            ("formulas without results", workbook("x11.xlsx", ("A", weekly), change=lambda part, xml: re.sub(
                r'(<c r="%s(?!2")\d+">)<v>\d+</v>' % chr(65 + next(csv.reader([W[1]])).index("Days >-105")), r"\1<f>1+1</f>", xml)), b, "formulas without results"),
        ):
            said = run(one, two)
            ok("Excel: " + name, want in said and not w.busy, said[:260])
    finally:
        window.QInputDialog.getItem = real
    w.close()


def close_dialogs():
    """QGIS asks what to do about a layer whose file is gone. The person closes that."""
    d = QApplication.activeModalWidget()
    if d is not None:
        L("dialog closed:", d.windowTitle(), type(d).__name__)
        d.reject() if isinstance(d, QDialog) else d.close()


closer = QTimer()
closer.timeout.connect(close_dialogs)
closer.start(400)


def wait(tool, seconds=60):
    """Until the background work of the plugin is done."""
    from interference_toolkit.layer_cache import heavy
    t = time.time()
    while (heavy() or tool("week_memory").task is not None) and time.time() - t < seconds:
        pump(.1)
    pump(.3)
    return not heavy()


def files(T, s, r):
    """Every odd file as the weekly file or the masterlist, in the diagram and in Weeks."""
    cw, wm = T.tool("cells_interfered_wedge"), T.tool("week_memory")
    cw.show()
    w = cw.window
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.c_out.set_path(OUT)
    weekly, master = open(OUT + "/weekly.csv", encoding="utf-8").read(), open(OUT + "/master.csv", encoding="utf-8").read()
    W, M = weekly.splitlines(), master.splitlines()
    semi = lambda text: "\r\n".join(";".join('"%s"' % c for c in row) for row in csv.reader(text.splitlines()))

    def cells(change):
        rows = [row.split(",") for row in M]
        for n, row in enumerate(rows[1:]):
            change(n, row)
        return "\n".join(",".join(row) for row in rows)

    def set_col(col, value):
        def change(n, row):
            row[col] = value(n, row[col]) if callable(value) else value
        return change
    good = None
    # name, weekly, masterlist, wedges: "same" as with good files, a number, or None when a message has to come
    cases = [
        ("good files", weekly, master, "same"),
        ("semicolons and quotes", semi(weekly), semi(master), "same"),
        ("tabs", weekly.replace(",", "\t"), master.replace(",", "\t"), "same"),
        ("UTF-16 from Excel", weekly.replace(",", "\t").encode("utf-16"), master.replace(",", "\t").encode("utf-16"), "same"),
        ("Windows letters", weekly.replace("Weekly report", "Peña").encode("cp1252"), master.replace("L1800", "Peña").encode("cp1252"), "same"),
        ("old Mac line ends", weekly.replace("\r\n", "\n").replace("\n", "\r"), master, "same"),
        ("no line end at the end", weekly.rstrip(), master.rstrip(), "same"),
        ("ten empty rows at the end", weekly + "\n" * 10 + ",,,,\n" * 10, master + ",,,,,,,,\n" * 10, "same"),
        ("columns in another order", weekly, "\n".join(",".join(reversed(x.split(","))) for x in M), "same"),
        ("small letters in the headers", W[0] + "\n" + W[1].lower() + "\n" + "\n".join(W[2:]), M[0].upper() + "\n" + "\n".join(M[1:]), "same"),
        ("bytes that are zero", weekly.replace("BCF000", "BCF000\0\0"), master, "same"),
        ("cut off in the middle of a row", weekly[:len(weekly) // 2], master, "some"),
        ("a quote that never closes", weekly.replace("CELL004-1", '"CELL004-1', 1), master, "any"),
        ("header only, weekly", "\n".join(W[:2]) + "\n", master, None),
        ("header only, masterlist", weekly, M[0] + "\n", None),
        ("empty weekly file", "", master, None),
        ("empty masterlist", weekly, "", None),
        ("only spaces", " \n \n", master, None),
        ("a picture", bytes(range(256)) * 40, master, None),
        ("a web page", "<html><body>Sign in, please, to go on</body></html>", master, None),
        ("a workbook as masterlist", weekly, b"PK\x03\x04" + bytes(900), None),
        ("an old workbook", b"\xd0\xcf\x11\xe0" + bytes(900), master, None),
        ("the same file twice", weekly, weekly, None),
        ("no azimuth column", weekly, master.replace("Azimuth", "Bearing"), None),
        ("no lookup columns", weekly, M[0].replace("Name", "Nom") + "\n" + "\n".join(M[1:]), None),
        ("days as text", weekly.replace(",7,", ",seven,"), master, "any"),
        ("latitude and longitude swapped", weekly, "\n".join([M[0]] + [",".join(x.split(",")[:-2] + x.split(",")[:-3:-1]) for x in M[1:]]), 0),
        ("coordinates of zero", weekly, cells(lambda n, x: x.__setitem__(slice(-2, None), ["0", "0"])), 0),
        ("coordinates in meters", weekly, cells(lambda n, x: x.__setitem__(slice(-2, None), ["1770000", "245000"])), 0),
        ("coordinates missing in some rows", weekly, cells(lambda n, x: x.__setitem__(-1, "" if n % 2 else x[-1])), "some"),
        ("text as coordinates", weekly, cells(set_col(-1, "#N/A")), 0),
        ("azimuth above 360", weekly, cells(set_col(5, lambda n, v: str(int(v) + 720))), "same"),
        ("decimal comma", weekly, "\n".join(";".join(c.replace(".", ",") if n and i > 6 else c for i, c in enumerate(x.split(","))) for n, x in enumerate(M)), "same"),
        ("every cell twice in the masterlist", weekly, master + "\n".join(M[1:]) + "\n", "any"),
    ]
    history = T.history
    w.min_days.setValue(4)
    for name, a, b, want in cases:
        w.c_weekly.set_path(put("odd_weekly.csv", a))
        w.c_master.set_path(put("odd_master.csv", b))
        w.btn_run.click()
        text = w.status.text()
        n = len(w.res["wedges"]) if text.startswith("Done") else None
        if "coordinates of" in name or "swapped" in name or "in meters" in name:
            ok("says why: " + name, "can't be right" in text, text)
        if name == "good files":
            good = n
        fine = n == good if want == "same" else 0 < (n or 0) < good if want == "some" else True if want == "any" else n == want and (
            n is not None or text.startswith("Stopped: ") and "Error" not in text and "object" not in text and len(text) > 25)
        ok("diagram: " + name, fine and not w.busy and w.btn_run.isEnabled(), (n, good, text[:260]))
        ok("map stays sane: " + name, all(abs(x["lat"]) <= 90 and abs(x["lon"]) <= 180 for x in (w.res["wedges"] if n else [])))
        ok("search ends: " + name, wait(T.tool), T.tool("source_finder").page.note.text()[:200] if hasattr(T.tool("source_finder").page, "note") else "")
        before = [x["week"] for x in history.timeline()]
        wm.import_files([OUT + "/odd_weekly.csv"], OUT + "/odd_master.csv")
        wait(T.tool)
        note = wm.page.note.text()
        after = [x["week"] for x in history.timeline()]
        ok("weeks: " + name, len(note) > 10 and set(before) <= set(after) and wm.task is None and "object" not in note and ("Added" in note) == (n is not None), note[:260])
    w.close()


def locked(T, s, r):
    """Files that another program holds, folders that are gone, and files that vanish during the work."""
    import builtins
    cw, wm = T.tool("cells_interfered_wedge"), T.tool("week_memory")
    cw.show()
    w = cw.window
    w.c_weekly.set_path(OUT + "/weekly.csv")
    w.c_master.set_path(OUT + "/master.csv")
    real = builtins.open

    def refuse(part, modes):
        def fake(path, mode="r", *a, **k):
            if part in str(path) and any(m in mode for m in modes):
                raise PermissionError(13, "Permission denied", str(path))
            return real(path, mode, *a, **k)
        return fake
    for name, part, modes in (("weekly file open in Excel", "weekly.csv", "r"), ("masterlist open in Excel", "master.csv", "r"),
                              ("results cannot be written", "still_unmatched", "w")):
        builtins.open = refuse(part, modes)
        try:
            w.btn_run.click()
        finally:
            builtins.open = real
        ok(name, "in use or locked" in w.status.text() and not w.busy, w.status.text())
        wait(T.tool)
    builtins.open = refuse("weekly.csv", "r")
    try:
        wm.import_files([OUT + "/weekly.csv"], OUT + "/master.csv")
        wait(T.tool)
    finally:
        builtins.open = real
    ok("Weeks with a file open in Excel", "Left out" in wm.page.note.text(), wm.page.note.text())
    wm.import_files([OUT + "/weekly.csv"], OUT + "/not there.csv")
    wait(T.tool)
    ok("Weeks without its masterlist", "No week was added" in wm.page.note.text(), wm.page.note.text())
    wm.import_files([OUT + "/weekly.csv"], OUT + "/master.csv")
    wait(T.tool)
    # another program (a second QGIS) holds the saved weeks
    path = T.history.path
    db = sqlite3.connect(path, timeout=1)
    db.execute("BEGIN EXCLUSIVE")
    wm.import_files([OUT + "/weekly.csv"], OUT + "/master.csv")
    T.panel.open("week_memory")
    t = time.time()
    longest = 0
    while wm.task is not None and time.time() - t < 40:
        a = time.time()
        pump(.05)
        longest = max(longest, time.time() - a)
    ok("a second QGIS holds the saved weeks", longest < 1.5 and "in use by another QGIS" in wm.page.note.text(), (round(longest, 2), wm.page.note.text()))
    db.rollback()
    db.close()
    before = len(T.history.timeline())
    wm.import_files([OUT + "/weekly.csv"], OUT + "/master.csv")
    wait(T.tool)
    ok("and then lets go", before >= 1 and len(T.history.timeline()) >= before and "Added" in wm.page.note.text(), wm.page.note.text())
    w.close()


NAMES = ["O'Brien \"North\"", "50% off_site", "<b>Bold</b> & Co", "Peña Ñ 站", "x" * 300, "", "  spaces  ", "a/b\\c:d*?", "{1} %s %d", "SITE;DROP TABLE",
         "=1+1", "line\nbreak", "SITE,1", "[a-z", "\\1"]


def odd_layer(kind):
    """A Sites layer that is not what the tools expect."""
    names = "&field=".join(["Point?crs=EPSG:4326", "id:integer", "a:string", "b:string", "SITE NAME:string(0)", "BCF Name:string(0)", "Site Type:string"])
    if kind == "meters":
        names = names.replace("4326", "3857")
    elif kind == "many points":
        names = names.replace("Point", "MultiPointZ")
    elif kind == "one column":
        names = "Point?crs=EPSG:4326&field=x:integer"
    elif kind == "no columns":
        names = "Point?crs=EPSG:4326"
    elif kind == "no crs":
        names = names.replace("crs=EPSG:4326&", "")
    elif kind == "numbers as names":
        names = names.replace("SITE NAME:string(0)", "SITE NAME:double").replace("BCF Name:string(0)", "BCF Name:integer")
    l = QgsVectorLayer(names, "odd " + kind, "memory")
    feats = []
    for i in range(0 if kind == "empty" else 15):
        f = QgsFeature(l.fields())
        x, y = 120.5 + (i % 6) * .02, 16 + (i // 6) * .02
        g = QgsGeometry.fromPointXY(QgsPointXY(x, y))
        if kind == "meters":
            g.transform(QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), l.crs(), QgsProject.instance()))
        elif kind == "many points":
            g = QgsGeometry.fromWkt("MultiPointZ((%f %f 5),(%f %f 7))" % (x, y, x + .001, y))
        elif kind == "outside the world":
            g = QgsGeometry.fromWkt("Point(%f %f)" % ((y, 1000 + x) if i % 2 else (x, y)))
        elif kind == "not a number":
            g = QgsGeometry.fromWkt("Point(nan nan)" if i % 2 else "Point EMPTY")
        if not (kind == "no place" and i % 2):
            f.setGeometry(g)
        if kind == "numbers as names":
            f.setAttributes([i, "", "", 1000.0 + i, 2000 + i, ""])
        elif kind == "nothing filled in":
            pass
        elif len(l.fields()) > 3:
            f.setAttributes([i, "", "", NAMES[i], NAMES[-i], "Macro"])
        feats.append(f)
    l.dataProvider().addFeatures(feats)
    l.updateExtents()
    return l


def layers(T, s, r):
    from interference_toolkit.tools.site_circles import site_circles as M
    c, g, P = T.tool("site_circles").panel, T.tool("search_group").page, QgsProject.instance()
    board = T.tool("week_plan").board
    for kind in ("odd names", "meters", "many points", "outside the world", "not a number", "no place", "one column", "no columns", "no crs",
                 "numbers as names", "nothing filled in", "empty"):
        P.write(OUT + "/odd.qgz")
        l = odd_layer(kind)
        P.addMapLayer(l)
        T.panel.open("site_circles")
        c.refresh_targets()
        c.combo.setCurrentIndex(c.combo.findData("l:" + l.id()))
        pump(.4)
        said = []
        c.date_edit.setDate(QDate.currentDate())
        for n, f in enumerate(l.getFeatures()):
            had = len(M.circle_layers())
            c.status.setText("")
            A.said.clear()
            c.do_add(l, f)
            said.append(c.status.text()[:60])
            c.do_select(l, f)
            T.tool("site_circles").show_card(l, f)
            if had == len(M.circle_layers()) and not c.status.text() and not A.said:
                ok("%s: feature %d says nothing" % (kind, n), False)
        pump(.4)
        ok("circles: " + kind, l.featureCount() == 0 or all(said), (len(M.circle_layers()), sorted(set(said))[:5]))
        for i, name in enumerate(("sites", "sources", "schedule")):
            c.tabs.setCurrentIndex(i)
            for end in ("csv", "xlsx"):
                A.path = OUT + "/odd_%s.%s" % (name, end)
                c.btn_export.click()
            c.btn_copy.click()
        circles = M.circle_layers()
        names = sorted(str(x.customProperty("circle_site")) for x in circles)
        T.panel.open("search_group")

        for word in ("a", "'", "%", "[a-z", "1000", "\n".join(NAMES)):
            T.tool("search_group").find(word.split("\n"), l)
            pump(.2)
        # the project is saved and opened again: every circle is still there with its name
        T.tool("week_plan").open()
        pump(.3)
        board.refresh()
        board.fill_week()
        P.write(OUT + "/odd.qgz")
        P.read(OUT + "/odd.qgz")
        pump(.6)
        again = sorted(str(x.customProperty("circle_site")) for x in M.circle_layers())
        ok("saved and opened: " + kind, set(names) <= set(again) and all(x.featureCount() == 1 for x in M.circle_layers()),
           (len(names), len(again), sorted(set(names) - set(again))[:3]))
        P.clear()
        c.site_table.setRowCount(0)
        pump(.3)
    # a layer whose file is gone, and one that is deleted while the tools use it
    P.clear()
    s, r = data()
    path = OUT + "/gone.csv"
    with open(path, "w", encoding="utf-8") as f:
        f.write("SITE NAME,BCF Name,Site Type,lat,lon\n" + "".join("S%d,B%d,Macro,%f,%f\n" % (i, i, 16 + i / 100, 120.5) for i in range(200)))
    l = QgsVectorLayer(QUrl.fromLocalFile(path).toString() + "?type=csv&xField=lon&yField=lat&crs=EPSG:4326&watchFile=no", "gone", "delimitedtext")
    P.addMapLayer(l)
    c.refresh_targets()
    c.combo.setCurrentIndex(c.combo.findData("l:" + l.id()))
    pump(1)
    f = l.getFeature(3)
    c.do_add(l, f)
    try:
        os.remove(path)
    except PermissionError:                   # Windows keeps a file that is open
        open(path, "w").close()
    c.do_add(l, l.getFeature(5) if l.getFeature(5).isValid() else f)
    c.do_select(l, f)
    ok("a CSV that is gone", bool(c.status.text()), c.status.text())
    P.write(OUT + "/gone.qgz")
    P.read(OUT + "/gone.qgz")
    pump(.6)
    l = P.mapLayersByName("gone")[0]
    ok("the project opens with a broken layer", (not l.isValid() or not l.featureCount()) and len(M.circle_layers()) >= 1, len(M.circle_layers()))
    c.refresh_targets()
    T.panel.open("search_group")
    pump(.3)
    T.panel.open("site_circles")
    c.combo.setCurrentIndex(max(0, c.combo.findData("l:" + l.id())))
    pump(.3)


def damaged(T, s, r):
    """The plugin's own files, damaged or gone."""
    from interference_toolkit.tools.site_circles import site_circles as M, safety
    c, P = T.tool("site_circles").panel, QgsProject.instance()
    P.clear()
    s, r = data()
    pump(.5)
    c.refresh_targets()
    c.combo.setCurrentIndex(c.combo.findData("l:" + s.id()))
    feats = list(s.getFeatures())
    for i in range(3):
        c.do_add(s, feats[i])
    P.write(OUT + "/proj.qgz")
    c.set_visit("Visited")
    copy = safety.copy_path()
    for name, text in (("empty", ""), ("cut off", '{"circles": {"a": '), ("a list", "[1,2]"), ("wrong values", '{"circles": {"SITE000": 5, "Z": {"date": 7, "center": "x"}}}'),
                       ("binary", b"\xff\x00\x01")):
        with open(copy, "wb") as f:
            f.write(text if isinstance(text, bytes) else text.encode())
        P.read(OUT + "/proj.qgz")
        pump(.4)
        c.bring_back()
        l = M.circle_layers()[0]
        l2 = [x for x in P.mapLayersByName("sites")]
        c.do_add(l2[0], next(l2[0].getFeatures())) if l2 and l2[0].isValid() and l2[0].featureCount() else None
        pump(.2)
        ok("schedule copy " + name, len(M.circle_layers()) == 3, c.status.text())
    # settings of an older or strange version
    st = QgsSettings()
    for key in ("CellsInterferedWedge/min_days", "CellsInterferedWedge/pace", "CellsInterferedWedge/weekly", "SiteCircles/radius"):
        st.setValue(key, "not a number")
    st.sync()
    qgis.utils.reloadPlugin("interference_toolkit")
    pump(1)
    T = qgis.utils.plugins["interference_toolkit"]
    T.tool("cells_interfered_wedge").show()
    for page in ("site_circles", "search_group", "week_memory", "cells_interfered_wedge"):
        T.panel.open(page)
        pump(.3)
    ok("strange settings", T.tool("cells_interfered_wedge").window.min_days.value() >= 1, T.tool("cells_interfered_wedge").window.min_days.value())
    T.tool("cells_interfered_wedge").window.close()
    for key in ("CellsInterferedWedge/min_days", "CellsInterferedWedge/pace", "CellsInterferedWedge/weekly", "SiteCircles/radius"):
        st.remove(key)


def main():
    T, s, r = start()
    only = os.environ.get("T_PART")
    for part in (files, excel, locked, layers, damaged):
        if only and part.__name__ != only:
            continue
        try:
            part(T, s, r)
        except Exception:
            ok(part.__name__, False, traceback.format_exc())
    qgis.utils.unloadPlugin("interference_toolkit")
    pump(1)
    flush()
    ok("unload", not iface.mainWindow().findChildren(QDockWidget, "InterferenceToolkitPanel"))


exec(compile(source[source.index("def go():"):], "end", "exec"))
