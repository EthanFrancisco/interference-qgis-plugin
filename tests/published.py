"""Runs inside QGIS (T_PUBLISHED=FILE.zip): the newest published version, downloaded and installed like a colleague does, in a new profile.

Then the update notice, with the real answer of GitHub: an older version hears of the newest one, the newest one hears of nothing, and
a trial reaches only people who chose it. Needs internet. T_ZIP is this version, T_LATEST and T_TRIAL what GitHub has (made by full.yml)."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))
import zipfile

PUBLISHED, LATEST, TRIAL = os.environ["T_PUBLISHED"], os.environ["T_LATEST"], os.environ.get("T_TRIAL", "")


def renumbered(path, version):
    """The same ZIP with another number in it."""
    new = "%s/as-%s.zip" % (OUT, version)
    with zipfile.ZipFile(path) as a, zipfile.ZipFile(new, "w", zipfile.ZIP_DEFLATED) as b:
        for x in a.infolist():
            data = a.read(x)
            if x.filename == "interference_toolkit/metadata.txt":
                data = re.sub(rb"(?m)^version=.*$", b"version=" + version.encode(), data)
            b.writestr(x, data)
    return new


def install(path):
    from pyplugin_installer import instance
    instance().installFromZipFile(path)
    if "interference_toolkit" not in qgis.utils.active_plugins:
        qgis.utils.loadPlugin("interference_toolkit")
        qgis.utils.startPlugin("interference_toolkit")
    pump(1)
    return qgis.utils.plugins["interference_toolkit"]


def notice(seconds=25):
    """What the message bar says of a newer version."""
    from qgis.gui import QgsMessageBarItem
    end = time.time() + seconds
    while time.time() < end:
        for item in iface.messageBar().findChildren(QgsMessageBarItem) + iface.mainWindow().findChildren(QgsMessageBarItem):
            said = item.text() + " ".join(x.text() for x in item.findChildren(QLabel))
            m = re.search(r"\d+\.\d+\.\d+(?:-trial\d+)?", said)
            if m and re.search("new|version|available", said, re.I) and "What is new" not in said:
                return m.group(0)
        pump(.5)
    return ""


def refused():
    import urllib.error
    import urllib.request
    try:
        urllib.request.urlopen(sys.modules["interference_toolkit.ui.updates"].PAGE, timeout=30).read()
        return ""
    except urllib.error.HTTPError as e:
        return "HTTP %d" % e.code
    except OSError as e:
        L("LOG", e)
        return ""


def fresh():
    for key in ("update_asked", "update_told", "update_trials"):
        QgsSettings().remove("InterferenceToolkit/" + key)
    iface.messageBar().clearWidgets()
    pump(.3)


def colleague():
    ok("the profile is new", "interference_toolkit" not in qgis.utils.plugins)
    A.install()
    T = install(PUBLISHED)
    have = qgis.utils.pluginMetadata("interference_toolkit", "version")
    ok("the published ZIP holds the version of its release", have == LATEST, (have, LATEST))
    ok("six tools after the install", len(T.tools) == 6)
    for t in T.toolbar.actions():
        t.trigger()
        pump(.4)
    for w in QApplication.topLevelWidgets():
        if w is not iface.mainWindow() and w.isVisible() and w.windowTitle():
            w.close()
    s, r = data()
    csvs()
    T.tool("cells_interfered_wedge").show()
    w = T.tool("cells_interfered_wedge").window
    for chip, path in ((w.c_weekly, "/weekly.csv"), (w.c_master, "/master.csv"), (w.c_out, "")):
        chip.set_path(OUT + path)
    w.pace.setCurrentIndex(w.pace.findData("Instant"))
    w.btn_run.click()
    t = time.time()
    while not w.status.text().startswith("Done") and time.time() - t < 60:
        pump(.3)
    ok("its first run works", w.status.text().startswith("Done"), w.status.text())
    w.close()
    # the notice, always with the real answer of GitHub
    for name, path in (("published", PUBLISHED), ("this version", os.environ["T_ZIP"])):
        for number, trials, want in ((LATEST, False, ""), ("1.0.1", False, LATEST), ("1.0.1", True, TRIAL or LATEST)):
            if trials and name == "published" and not hasattr(sys.modules.get("interference_toolkit.ui.updates"), "want_trials"):
                L("LOG the published version has no choice for trials yet")
                continue
            fresh()
            if trials:
                QgsSettings().setValue("InterferenceToolkit/update_trials", True)
            install(renumbered(path, number))
            told = notice(40 if want else 20)
            if want and not told:             # many computers share an address at GitHub, which answers 60 questions an hour for each
                why = refused()
                if why:
                    L("LOG GitHub gave no answer here (%s), so this was not tested: %s as %s" % (why, name, number))
                    continue
            ok("%s as %s%s hears of %s" % (name, number, ", trials chosen" if trials else "", want or "nothing"), told == want, told)


def go():
    try:
        colleague()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc())
    L("END")
    log.flush()
    os._exit(0)


exec(compile(source[source.index("def hook("):], "end", "exec"))
