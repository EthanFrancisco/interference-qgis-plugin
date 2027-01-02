"""Runs inside QGIS (tests/run.sh light circles_drawn): all circles are drawn as one picture, and everything of QGIS still works
with them: hiding, identify, saving, removing, switching it off. T_FILE = a project of another QGIS version to open too."""
import os, sys
HERE=os.path.dirname(os.path.abspath(os.environ["T_TEST"]))
source = open(os.path.join(HERE,"every_button.py"),encoding="utf-8").read()
exec(compile(source[:source.index("def sites_page(")],"helpers","exec"))
from qgis.PyQt.QtCore import QDate
def main():
    T,s,r=start(); P=QgsProject.instance(); canvas=iface.mapCanvas(); c=T.tool("site_circles").panel
    from interference_toolkit.tools.site_circles import site_circles as M, day_pictures as D
    new=hasattr(QgsLayerTreeGroup,"convertToGroupLayer"); root=P.layerTreeRoot(); grp=lambda: root.findGroup(M.SCHEDULE_GROUP)
    pics=lambda:[l for l in P.mapLayers().values() if l.customProperty(D.AS_ONE)]
    P.setCrs(QgsCoordinateReferenceSystem("EPSG:4326")); P.setDirty(False)
    for n in range(5): c.make_circle("S%d"%n,QgsPointXY(120+n/50,16),QDate(2027,1,1).addDays(n//2))
    pump(1); ok("one picture",len(pics())==new,len(pics())); names=lambda ls:sorted(l.name() for l in ls)
    if new: ok("all circles are in it",names(pics()[0].childLayers())==["S%d"%n for n in range(5)],names(pics()[0].childLayers()))
    ok("the map has no circle of its own",not any(l.customProperty("circle_site") for l in canvas.mapSettings().layers())==new,names(canvas.mapSettings().layers()))
    ok("pictures of the day leave them out",not [l for l in D.other_layers(canvas.mapSettings().layers()) if l.customProperty("circle_site") or l.customProperty(D.AS_ONE)])
    def px():
        pump(.3); canvas.setExtent(QgsRectangle(119.98,15.95,120.1,16.05)); canvas.refresh(); canvas.waitWhileRendering(); pump(.3); img=canvas.grab().toImage(); p=canvas.mapSettings().mapToPixel().transform(QgsPointXY(120.02,16)); d=img.devicePixelRatio(); return sum(img.pixelColor(x,y).name()!="#ffffff" for x in range(0,img.width(),2) for y in range(0,img.height(),2)), img
    shown,img=px(); by={l.name():l for l in M.circle_layers()}; root.findLayer(by["S1"].id()).setItemVisibilityChecked(False); hidden,_=px(); ok("hiding one works",shown!=hidden,(shown,hidden)); root.findLayer(by["S1"].id()).setItemVisibilityChecked(True)
    pump(.5); res=QgsMapToolIdentify(canvas).identify(int(canvas.mapSettings().mapToPixel().transform(QgsPointXY(120.02,16)).x()),int(canvas.mapSettings().mapToPixel().transform(QgsPointXY(120.02,16)).y()),QgsMapToolIdentify.TopDownAll); ok("QGIS still finds the circle","S1" in [x.mLayer.name() for x in res],[x.mLayer.name() for x in res])
    c.move_circles([by["S1"]],QDate(2027,2,1)); pump(.5); ok("still one after a move",len(pics())==new and (not new or len(pics()[0].childLayers())==5))
    P.write(OUT+"/one.qgz"); P.clear(); pump(.3); P.read(OUT+"/one.qgz"); L("LOG at once",len(pics()),grp().groupLayer() if new else "", grp().customProperty(D.AS_ONE)); pump(1); ok("opened again",len(pics())==new and len(M.circle_layers())==5 and not P.isDirty(),(len(pics()),P.isDirty())); again=px()[0]; ok("same picture",abs(again-shown)<.1*shown and again-hidden>50,(again,shown,hidden))
    P.removeMapLayer(M.circle_layers()[0].id()); pump(.3); ok("a circle removed",len(M.circle_layers())==4)
    if new:
        # as the checkbox of QGIS does it
        g,l=grp(),pics()[0]; g.setGroupLayer(None); P.removeMapLayer(l.id()); c.make_circle("S9",QgsPointXY(120.1,16),QDate(2027,1,9)); P.write(); P.read(P.fileName()); pump(.5); ok("switched off stays off",not pics() and len(M.circle_layers())==5,(len(pics()),len(M.circle_layers())))
        P.clear(); P.read(OUT+"/one.qgz"); [x.parent().removeChildNode(x) for x in [grp()]]; pump(.5); c.make_circle("N",QgsPointXY(120.1,16),QDate(2027,1,9)); pump(.3); ok("group removed, a new one",len(pics())==1 and names(pics()[0].childLayers())==["N"],names(P.mapLayers().values()))
    if os.environ.get("T_FILE"): P.read(os.environ["T_FILE"]); pump(1); L("LOG the file of another QGIS:",names(P.mapLayers().values()),len(M.circle_layers()),len(pics())); ok("opens",len(M.circle_layers())==5)
def go():
    try: main()
    except Exception: L("FAIL exception\n"+traceback.format_exc())
    L("END"); log.flush(); os._exit(0)
from qgis.core import *; from qgis.gui import QgsMapToolIdentify
QTimer.singleShot(3000,go)
