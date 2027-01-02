"""Runs inside QGIS (T_WITH="QuickOSM,..." T_THEN=every_button): first installs other plugins that many people have, from the plugin
repository of QGIS, then does another test with all of them active. A problem counts only when our plugin is part of it.
Needs internet. A plugin that isn't there for this version of QGIS is left out."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
THEN = os.environ.get("T_THEN") or "every_button"
then = open(os.path.join(HERE, ("qgis_smoke_test" if THEN == "smoke" else THEN) + ".py"), encoding="utf-8").read()


def install_others():
    import re
    import urllib.request
    import xml.etree.ElementTree as ET
    import zipfile

    import qgis.utils
    from qgis.core import Qgis, QgsApplication
    from qgis.PyQt.QtCore import QCoreApplication, QTimer
    from qgis.PyQt.QtWidgets import QApplication, QMessageBox
    out, said = os.environ["T_OUT"], []
    for name in ("question", "warning", "information", "critical"):       # a question at the start would wait for ever
        setattr(QMessageBox, name, staticmethod(lambda *a, **k: QMessageBox.StandardButton.Ok))

    def step(text):                       # when QGIS hangs here, the last line tells where
        with open(os.path.join(out, "steps.txt"), "a", encoding="utf-8") as f:
            f.write(text + "\n")

    def hello():                          # a window that another plugin opens at its start would wait for ever
        w = QApplication.activeModalWidget()
        if w is not None:
            step("closed: %s %s" % (type(w).__name__, w.windowTitle()))
            w.close()
    timer = QTimer()
    timer.timeout.connect(hello)
    timer.start(500)

    def get(url):
        return urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "QGIS plugin test"}), timeout=120).read()
    version = ".".join(Qgis.QGIS_VERSION.split("-")[0].split(".")[:2])
    there = {}
    for x in ET.fromstring(get("https://plugins.qgis.org/plugins/plugins.xml?qgis=" + version)):
        if x.findtext("experimental") != "True" or x.get("name") not in there:
            there[x.get("name")] = x.findtext("download_url")
    folder = os.path.join(QgsApplication.qgisSettingsDirPath(), "python", "plugins")
    os.makedirs(folder, exist_ok=True)
    for name in os.environ["T_WITH"].split(","):
        if name not in there:
            said.append("LOG %s is not there for QGIS %s" % (name, version))
            continue
        step("installing " + name)
        try:
            path = os.path.join(out, re.sub(r"\W", "_", name) + ".zip")
            with open(path, "wb") as f:
                f.write(get(there[name]))
            with zipfile.ZipFile(path) as z:
                package = z.namelist()[0].split("/")[0]
                z.extractall(folder)
            qgis.utils.updateAvailablePlugins()
            started = qgis.utils.loadPlugin(package) and qgis.utils.startPlugin(package)
            said.append("LOG %s: %s" % (name, "active" if started else "does not start"))
        except Exception as e:
            said.append("LOG %s: %r" % (name, e))
        QCoreApplication.processEvents()
    for w in QApplication.topLevelWidgets():       # windows that say hello
        if w.isModal():
            w.close()
    timer.stop()
    step("installed")
    return said


try:
    OTHERS = install_others()
except Exception as e:
    OTHERS = ["LOG no other plugins: %r" % e]
exec(compile(then, THEN, "exec"))
for line in OTHERS:
    L(line)
ok("several other plugins are active", sum(": active" in x for x in OTHERS) >= min(3, len(os.environ["T_WITH"].split(","))), OTHERS)
# what goes wrong in another plugin alone is not ours
_hook = sys.excepthook


def only_ours(t, v, tb, *a, **k):
    text = "".join(traceback.format_exception(t, v, tb))
    if "interference_toolkit" in text or "<string>" in text:
        _hook(t, v, tb)
    else:
        L("LOG another plugin:", text[-600:].replace("\n", " | "))


sys.excepthook = only_ours
qgis.utils.showException = only_ours
