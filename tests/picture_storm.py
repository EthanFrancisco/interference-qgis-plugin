"""Runs inside QGIS (tests/run.sh light picture_storm): the pictures of a day are made, stopped and made again in a random order, with
satellite layers that answer, fail or refuse, while routes are looked up and layers disappear. Looks for crashes of QGIS.

T_SEED=n picks another order, T_STEPS=n the number of rounds, T_ONLY=refused only that kind of layer.
T_ONLY=offline: a new layer without internet each time, in view on the map while the pictures are made. T_RAW=1 switches off
interference_toolkit/online_layers.py."""
import os
import sys

HERE = os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE, "every_button.py"), encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")], "helpers", "exec"))

import http.server
import threading

from qgis.PyQt.QtCore import QBuffer, QDate
from qgis.PyQt.QtGui import QImage
from qgis.PyQt.QtWidgets import QApplication, QDialog

STOPS = 4
R = random.Random(int(os.environ.get("T_SEED") or 1))
ONLY = os.environ.get("T_ONLY")
DAY = QDate(2027, 3, 1)


def tile():
    image = QImage(256, 256, QImage.Format.Format_RGB32)
    image.fill(QColor("#3c6b3a"))
    data = QBuffer()
    data.open(QBuffer.OpenModeFlag.WriteOnly if hasattr(QBuffer, "OpenModeFlag") else QBuffer.WriteOnly)
    image.save(data, "PNG")
    return bytes(data.data())


PNG, asked = tile(), [0]


class Tiles(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        asked[0] += 1
        kind, z, x, y = self.path.strip("/").split("/")[:4]
        body, code = PNG, 200
        if kind.startswith("slow"):
            time.sleep(.4)
        elif kind.startswith("hangs"):
            time.sleep(45)
        elif kind.startswith("broken"):
            code, body = 500, b"no"
        elif kind.startswith("junk"):
            body = b"<html>log in to the network first</html>"
        elif kind.startswith("half") and int(x) % 2:
            code, body = 404, b""
        try:
            self.send_response(code)
            self.send_header("Content-Type", "image/png")
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except OSError:
            pass                                  # QGIS did not wait

    def log_message(self, *a):
        pass


def main():
    servers = []
    for _ in range(2):                            # the slowest one alone: QGIS opens only a few connections to one server
        servers.append(http.server.ThreadingHTTPServer(("127.0.0.1", 0), Tiles))
        servers[-1].daemon_threads = True
        threading.Thread(target=servers[-1].serve_forever, daemon=True).start()
    T, s, r = start()
    P = QgsProject.instance()
    from interference_toolkit.tools.site_circles import day_plan as plan, site_circles as M
    c = T.tool("site_circles").panel
    T.panel.open("site_circles")
    P.write(OUT + "/day.qgz")
    want = DAY.toString(M.DATE_FORMAT)

    def fill():
        for n in range(STOPS):
            c.make_circle("PICTURE SITE %02d" % n, QgsPointXY(120.4 + n * .05, 16 + n * .03), DAY)
        c.tabs.setCurrentIndex(2)
        c.refresh_schedule()

    def stops():
        c.refresh_schedule()
        return c.sched_data["plans"][want]["ordered"]

    def layer(kind):
        for old in [x for x in P.mapLayers().values() if x.name() == "Satellite test"]:
            P.removeMapLayer(old.id())
        new = QgsRasterLayer("type=xyz&url=http://127.0.0.1:%d/%s/{z}/{x}/{y}.png&zmax=19&zmin=0" % (servers[kind == "hangs"].server_address[1], kind), "Satellite test", "wms")
        P.addMapLayer(new, False)
        P.layerTreeRoot().addLayer(new).setItemVisibilityChecked(False)
        return new

    def make(longest, meanwhile=None, known=None):
        """Makes the pictures. (what it said last, its files, seconds, the longest time that QGIS did not answer)"""
        told, t, worst, last = [], time.time(), 0, time.time()
        QApplication.clipboard().setText("before")
        c.make_pictures(want, known or stops(), told.append)
        while time.time() - t < longest:
            QApplication.processEvents()
            now = time.time()
            worst, last = max(worst, now - last), now
            if told and told[-1].startswith(("Copied", "No pictures", "The satellite")):
                break
            if meanwhile is not None and c.pictures.busy() and now - t > 1:
                meanwhile, job = None, meanwhile
                job()
                last = time.time()
            time.sleep(.005)
        urls = [u.toLocalFile() for u in QApplication.clipboard().mimeData().urls()]
        return (told or ["nothing"])[-1], urls, round(time.time() - t, 1), round(worst * 1000)

    def refused():
        new = layer("refused")
        P.removeMapLayer(new.id())
        new = QgsRasterLayer("type=xyz&url=http://127.0.0.1:9/{z}/{x}/{y}.png&zmax=19&zmin=0", "Satellite test", "wms")
        P.addMapLayer(new, False)
        P.layerTreeRoot().addLayer(new).setItemVisibilityChecked(R.random() < .3)

    fill()
    steps = open(OUT + "/steps.txt", "w")
    route = [QgsPointXY(120.5 + n * .2, 16 + n * .15) for n in range(4)]
    t0, n = time.time(), 0
    if os.environ.get("T_RAW"):
        from interference_toolkit import online_layers
        online_layers.stop()
    while ONLY == "offline" and n < int(os.environ.get("T_STEPS") or 20):
        n += 1
        steps.write("%d\n" % n)
        steps.flush()
        c.drives.pairs = {}
        new = QgsRasterLayer("type=xyz&url=http://127.0.0.1:9/%d/{z}/{x}/{y}.png&zmax=19&zmin=0" % n, "Satellite test", "wms")
        P.addMapLayer(new, False)
        P.layerTreeRoot().addLayer(new)
        make(60, known=stops())
        P.removeMapLayer(new.id())
        pump(.3)
    while ONLY != "offline" and n < int(os.environ.get("T_STEPS") or 60) and time.time() - t0 < 600:
        n += 1
        kind = ONLY or R.choice(["refused", "refused", "refused", "quick", "broken", "junk", "half", "slow"])
        refused() if kind == "refused" else layer(kind)
        longest, doing = R.choice([.05, .3, 1, 3, 8, 30]), [R.choice(["route", "again", "layer", "map", "stop", "pairs", "nothing"]) for _ in range(3)]
        steps.write("%d %s %s %s\n" % (n, kind, longest, doing))
        steps.flush()
        known = stops()
        make(longest, known=known)
        for what in doing:
            if what == "route":
                c.drives.known.clear()
                c.drives.play("Test", [QgsPointXY(p.x() + R.random() / 9, p.y()) for p in route], lambda text: None)
            elif what == "pairs":
                c.drives.forget_pairs()
                c.drives.pairs = {}
                c.drives.want([((120.5, 16.0), (120.6 + R.randrange(9) / 10, 16.1))])
            elif what == "again":
                make(R.choice([.05, .5, 2]), known=known)
            elif what == "layer":
                [P.removeMapLayer(x.id()) for x in list(P.mapLayers().values()) if x.name() == "Satellite test"]
            elif what == "map":
                canvas = iface.mapCanvas()
                canvas.zoomByFactor(R.choice([.8, 1.25]))
                canvas.refresh()
            elif what == "stop":
                c.pictures.stop()
            pump(R.choice([0, .05, .4]))
        if not n % 10:
            gc.collect()
    c.pictures.stop()
    c.drives.stop()
    ok("no crash in %d rounds" % n, True, "%d s, %d tiles" % (time.time() - t0, asked[0]))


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
