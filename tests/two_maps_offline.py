"""Runs inside QGIS (tests/run.sh light two_maps_offline): new online layers whose tiles fail, drawn on two maps at once, again and
again. T_RAW=1: without interference_toolkit/online_layers.py. The first tiles that fail after the start of QGIS are the dangerous ones,
so many short runs (T_STEPS=1, many T_SEED) find more than a long one."""
import os

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))

from qgis.core import QgsMapRendererParallelJob, QgsMapSettings, QgsRectangle
from qgis.PyQt.QtCore import QSize
from qgis.PyQt.QtWidgets import QApplication

AT_ONCE = 8


def main():
    T, s, r = start()
    if os.environ.get("T_RAW"):
        from interference_toolkit import online_layers
        online_layers.stop()
    P = QgsProject.instance()
    steps = int(os.environ.get("T_STEPS") or 150)
    began = time.time()
    for n in range(steps):
        new = [QgsRasterLayer("type=xyz&url=http://127.0.0.1:9/%d/%d/{z}/{x}/{y}.png&zmax=19&zmin=0" % (n, k), "Offline", "wms") for k in range(AT_ONCE)]
        P.addMapLayers(new, False)
        jobs = []
        for k in range(AT_ONCE * 2):           # each layer on two maps
            m = QgsMapSettings()
            m.setLayers([new[k % AT_ONCE]])
            m.setDestinationCrs(new[0].crs())
            m.setOutputSize(QSize(300, 300))
            m.setExtent(QgsRectangle(13400000, 1800000, 13403000, 1803000))
            jobs.append(QgsMapRendererParallelJob(m))
        [j.start() for j in jobs]
        end = time.time() + 20
        while any(j.isActive() for j in jobs) and time.time() < end:
            QApplication.processEvents()
            time.sleep(.002)
        [j.cancel() for j in jobs if j.isActive()]
        P.removeMapLayers([x.id() for x in new])
    ok("no crash with %d online layers that fail" % (steps * AT_ONCE), True, "%d s" % (time.time() - began))


def hook(t, v, tb, messagebar=False):
    L("FAIL uncaught", "".join(traceback.format_exception(t, v, tb)))


def go():
    try:
        main()
    except Exception:
        L("FAIL exception\n" + traceback.format_exc())
    L("END")
    log.flush()
    os._exit(0)


sys.excepthook = hook
qgis.utils.showException = lambda t, v, tb, *a, **k: hook(t, v, tb)
QTimer.singleShot(3000, go)
