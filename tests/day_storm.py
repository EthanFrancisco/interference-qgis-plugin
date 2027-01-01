"""Runs inside QGIS (tests/run.sh light day_storm): the pictures and the text of a full day, with an online satellite layer that is
quick, slow, broken or gone, and with the project, the circles and the plugin changing meanwhile. The layer is served from here."""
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

STOPS = 12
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

    fill()
    ok("a day with many trackings", len(stops()) == STOPS, len(stops()))
    for kind, longest, fits in (
            ("quick", 90, lambda said, files: len(files) == STOPS and "not complete" not in said),
            ("slow", 240, lambda said, files: len(files) == STOPS),
            ("half", 120, lambda said, files: len(files) == STOPS and "not complete" in said or "did not load" in said),
            ("broken", 90, lambda said, files: not files and "did not load" in said),
            ("junk", 90, lambda said, files: not files and "did not load" in said),
            ("hangs", 90, lambda said, files: not files and "did not load" in said)):
        layer(kind)
        said, files, took, frozen = make(longest)
        ok("pictures, %s" % kind, fits(said, files) and frozen < 1500, (said, len(files), "%s s, frozen %d ms, %d tiles" % (took, frozen, asked[0])))

    # things that people do while the pictures are made
    def gone():
        P.removeMapLayers([x.id() for x in P.mapLayers().values() if x.name() == "Satellite test"])

    def moved():
        c.move_circles(M.circle_layers()[:3], DAY.addDays(1))

    def taken_away():
        P.removeMapLayers([x.id() for x in M.circle_layers()[:3]])

    def other_page():
        T.panel.go("week_memory")
        iface.mapCanvas().zoomScale(50000)
        T.panel.go("site_circles")
        P.write()

    def again():
        c.make_pictures(want, stops(), lambda text: None)

    for job in (other_page, moved, taken_away, gone, again):
        layer("slow-" + job.__name__)
        said, files, took, frozen = make(60, job)
        c.pictures.stop()
        ok("meanwhile: %s" % job.__name__, said != "nothing" and frozen < 2500 and (job is not other_page or len(files) == STOPS), (said, len(files), took, frozen))
        for x in M.circle_layers():
            P.removeMapLayer(x.id())
        fill()
    layer("slow-new")
    make(20, lambda: (P.write(), P.clear()))
    pump(2)
    ok("meanwhile: another project", not M.circle_layers())
    P.read(OUT + "/day.qgz")
    pump(1)
    ok("the day is there again", len(stops()) == STOPS, len(stops()))

    # the window on a small screen, and with text that people may have
    sizes = []

    def look(self):
        screen = self.screen().availableGeometry() if hasattr(self, "screen") else QApplication.primaryScreen().availableGeometry()
        self.show()
        pump(.4)
        frame = self.frameGeometry()
        bar = self.scroll.verticalScrollBar()
        sizes.append((screen.width(), screen.height(), frame.width(), frame.height(), bar.maximum()))
        self.hide()
        return QDialog.DialogCode.Accepted
    was, plan.EditPlan.exec = plan.EditPlan.exec, look
    try:
        text = c.edit_plan(want, stops())
    finally:
        plan.EditPlan.exec = was
    w, h, width, height, scroll = sizes[0]
    ok("the window of the day fits the screen", width <= w and height <= h and scroll == 0, sizes)
    ok("every stop is in the text", sum("PICTURE SITE" in l for l in QApplication.clipboard().text().splitlines()) == STOPS, QApplication.clipboard().text()[:300])

    # a circle that can't be read at this moment is left out, and that is said
    layer("quick-unread")
    real, known, nobody = M.circle_shape, stops(), [M.circle_layers()[0]]
    M.circle_shape = lambda x: QgsGeometry() if x in nobody else real(x)
    try:
        said, files, *_ = make(60, known=known)
        ok("one circle can't be read", len(files) == STOPS - 1 and "Left out" in said, (said, len(files)))
        nobody[:] = M.circle_layers()
        said, files, *_ = make(5, known=known)
        ok("no circle can be read", not files and "can't be read right now" in said, (said, len(files)))
    finally:
        M.circle_shape = real

    layer("slow-unload")
    c.make_pictures(want, stops(), lambda text: None)
    pump(1)
    qgis.utils.unloadPlugin("interference_toolkit")
    pump(2)
    ok("switched off while it makes pictures", True)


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
