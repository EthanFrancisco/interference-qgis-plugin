"""Runs inside QGIS (see run.sh): installs the ZIP, uses every tool on made-up data, reloads and unloads."""
import os,re,sys,traceback,csv,random,time
from qgis.PyQt.QtCore import QTimer,Qt,QDate,QSettings,QLocale,QUrl,QItemSelectionModel
from qgis.PyQt.QtWidgets import *
from qgis.PyQt.QtGui import QPalette,QColor,QTextCursor,QImage
from qgis.core import *
from qgis.utils import iface
import qgis.utils
OUT=os.environ['T_OUT']; DARK=os.environ.get('T_DARK')=='1'; OLD=os.environ.get('T_OLD')
log=open(OUT+'/log.txt','w',encoding='utf-8')
def L(*a): print(*a,file=log,flush=True)
def ok(n,c,extra=''): L('PASS' if c else 'FAIL',n,extra)
def written(day,form): return QLocale(QLocale.Language.English).toString(day,form)      # QDate.toString() writes ٢٠٢٧ on some computers
def pump(s=0.5):
    t=time.time()
    while time.time()-t<s: QApplication.processEvents(); time.sleep(.01)
def flush():
    from qgis.PyQt.QtCore import QCoreApplication,QEvent
    QCoreApplication.sendPostedEvents(None,QEvent.Type.DeferredDelete); pump(.3)
def shot(w,n): pump(.4); w.grab().save(OUT+'/'+n+'.png')
random.seed(1)
def data():
    p=QgsProject.instance(); p.setCrs(QgsCoordinateReferenceSystem('EPSG:4326'))
    g=p.layerTreeRoot().addGroup('Sites'); g2=p.layerTreeRoot().addGroup('Sources')
    s=QgsVectorLayer('Point?crs=EPSG:4326&field=id:integer&field=a:string&field=b:string&field=SITE NAME:string&field=BCF Name:string&field=Site Type:string','sites','memory')
    fs=[]
    for i in range(30):
        f=QgsFeature(s.fields()); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(120.5+(i%6)*.02,16+(i//6)*.02))); f.setAttributes([i,'','','SITE%03d'%i,'BCF%03d'%i,'Macro']); fs.append(f)
    s.dataProvider().addFeatures(fs); s.updateExtents()
    r=QgsVectorLayer('Point?crs=EPSG:4326&field=Source Number:string&field=Source Name:string&field=Source Address:string&field=Activity:string&field=Status:string&field=Near:string','sources','memory')
    fs=[]
    for i in range(400):
        f=QgsFeature(r.fields()); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(120.49+random.random()*.12,15.99+random.random()*.1))); f.setAttributes(['S%d'%i,'Booster %d'%i,'Addr','Scan' if i%2 else 'Visit','Open' if i%3 else 'Closed','SITE%03d'%(i%30)]); fs.append(f)
    r.dataProvider().addFeatures(fs); r.updateExtents()
    for l,gg in((s,g),(r,g2)): p.addMapLayer(l,False); gg.addLayer(l)
    p.write(OUT+'/proj.qgz'); return s,r
DAYS=['12/%d/2026'%d for d in range(21,28)]      # UL interference and Health Index share these headers
def network():
    import math
    lat0,lon0=15.5,120.9; src=(15.5031,120.9042)
    with open(OUT+'/weekly2.csv','w',newline='') as f, open(OUT+'/master2.csv','w',newline='') as g:
        w=csv.writer(f); m=csv.writer(g); w.writerow(['Weekly report']); w.writerow(['BCF Name','Town','TERR.PROV.TOWN','CellName_NORFS','Days >-105','Remarks']+DAYS+DAYS)
        m.writerow(['Transceiver Name','Cell Name','Valid Cell Name','U2000 Cell Name w/o 4RFS','LTE Band','Azimuth','Coverage Type','Latitude','Longitude'])
        for i in range(81):
            la,lo=lat0+(i//9-4)*.0072,lon0+(i%9-4)*.0075
            for k in range(3):
                az=(i*37+k*120)%360; dy,dx=(src[0]-la)*111320,(src[1]-lo)*107270; r=max(80,math.hypot(dx,dy)); off=abs((math.degrees(math.atan2(dx,dy))-az+180)%360-180)
                v=10*math.log10(10**-11.4+10**((-98-35*math.log10(r/1000)-min(23,12*(off/65)**2))/10)); d=[round(v+random.gauss(0,1),1) for _ in range(7)]
                n='NET%03d-%d'%(i,k+1); w.writerow(['NBCF%03d'%i,'T','X',n,sum(x>-105 for x in d),'']+d+[60 if x>-105 else 90 for x in d]); m.writerow([n,n,n,n,'L1800',az,'Outdoor',la,lo])
    return src
def csvs():
    with open(OUT+'/weekly.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['Weekly report']); w.writerow(['BCF Name','Town','TERR.PROV.TOWN','CellName_NORFS','Days >-105','Remarks']+DAYS+['Avg']+DAYS)
        for i in range(30):
            for k in range(3): w.writerow(['BCF%03d'%i,'T','X','CELL%03d-L%d'%(i,k+1) if i%2 else 'CELL%03d-%d'%(i,k+1),(i+k)%8,'r'*(300 if i==4 else 1)]+[-100.5 if x<(i+k)%8 else -113.2 for x in range(7)]+[-107]+[80+x for x in range(7)])
        w.writerow(['ZZ','T','X','NOPE-1',7,''])
    with open(OUT+'/master.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['Transceiver Name','Cell Name','Valid Cell Name','U2000 Cell Name w/o 4RFS','LTE Band','Azimuth','Coverage Type','Latitude','Longitude'])
        for i in range(30):
            for k in range(3):
                n='CELL%03d-%s%d'%(i,'L' if i%2 else '',k+1); w.writerow([n,n,n,n,'L1800',k*120,'Outdoor' if i%5 else 'Indoor',16+(i//6)*.02,120.5+(i%6)*.02])
def weekly_file(name,days,pattern):
    with open(OUT+'/'+name,'w',newline='') as f:
        w=csv.writer(f); w.writerow(['BCF Name','CellName_NORFS','Days >-105']+days)
        for i in range(30):
            for k in range(3):
                d=pattern(i,k); w.writerow(['BCF%03d'%i,'CELL%03d-L%d'%(i,k+1) if i%2 else 'CELL%03d-%d'%(i,k+1),d]+[-100.5 if x<d else -113.2 for x in range(7)])
    return OUT+'/'+name
def count_days(M):
    n={}
    for l in M.circle_layers(): d=M.day_key(M.circle_info(l)[1]); n[d]=n.get(d,0)+1
    return n
def no_holidays():
    """The tests plan on the days after today, whatever is in the calendar."""
    import json
    QgsSettings().setValue('InterferenceToolkit/days_off',json.dumps({written(QDate.currentDate().addDays(i),'yyyy-MM-dd'):0 for i in range(-90,250)}))
def weeks_test(T,wm,wp,c,win,s,M,P,Mo):
    import datetime
    from qgis.PyQt.QtCore import QMimeData,QPointF,QPoint
    from interference_toolkit.tools.week_memory import layer as WL, visits as V, report as R
    from interference_toolkit.tools.week_plan import planner as PL
    def dates(monday): return [(datetime.date(*monday)+datetime.timedelta(x)).strftime('%m/%d/%Y') for x in range(7)]
    fs=[weekly_file('w50.csv',dates((2026,12,7)),lambda i,k:6 if i in (1,2,3,4) else 0),weekly_file('w51.csv',dates((2026,12,14)),lambda i,k:5 if i in (2,3,8) else 0),
        weekly_file('w53.csv',dates((2026,12,28)),lambda i,k:7 if i in (1,2,4,9,10,11,12,13,16,17,18,19,20,22,23,24,26) and k<=i%3 else 0),weekly_file('nodate.csv',list('ABCDEFG'),lambda i,k:5)]
    P.clear(); s,r=data(); pump(.3); c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id()))
    T.panel.open('week_memory'); pump(.5); p=wm.page; ok('weeks page',T.panel.current()=='week_memory' and [w['week'] for w in p.weeks]==['2026WK52','2027WK01'],[w['week'] for w in p.weeks])
    wm.import_files(fs,OUT+'/master.csv'); t=time.time()
    while wm.task is not None and time.time()-t<30: pump(.1)
    pump(.5); ok('older weeks added',[w['week'] for w in p.weeks]==['2026WK50','2026WK51','2026WK52','2027WK01'] and 'no dates' in p.note.text() and p.slider.maximum()==3,p.note.text())
    st=lambda n:{r['name']:r['state'] for r in p.weeks[n]['rows']}
    ok('states',st(1)['BCF001']=='Cleared' and st(1)['BCF002']=='Still' and st(1)['BCF008']=='New' and st(0)['BCF001']=='First week' and st(2)['BCF004']=='Came back',(st(0),st(1),st(2).get('BCF004')))
    lay=WL.find(); ok('weeks layer',lay is not None and lay.featureCount()==len([r for r in p.weeks[3]['rows'] if r['lat'] is not None])>10,lay and lay.featureCount())
    iface.mapCanvas().setExtent(s.extent()); p.slider.setValue(1); pump(.6); ok('slider changes map and list',{f['site'] for f in lay.getFeatures()}==set(st(1)) and p.tree.topLevelItemCount()==len(st(1)) and p.title.text()=='2026WK51',(p.title.text(),lay.featureCount()))
    p.play.setChecked(True); pump(2.8); ok('play runs',p.title.text()=='2027WK01',p.title.text()); pump(1.5); ok('play stops',not p.play.isChecked() and not p.timer.isActive()); shot(win,'weeks_win'); shot(T.panel,'weeks')
    p.state.setCurrentIndex(p.state.findData('New')); ok('filter by state',{p.tree.topLevelItem(i).text(1) for i in range(p.tree.topLevelItemCount())}=={'New'}); p.state.setCurrentIndex(0)
    P.removeMapLayer(WL.find().id()); pump(.2); p.slider.setValue(2); pump(.4); ok('a removed layer stays away',WL.find() is None and not p.on_map.isChecked()); p.on_map.setChecked(True); ok('back on the map',WL.find() is not None)
    # a week saved by mistake can be removed, and comes back with its file
    from qgis.PyQt.QtWidgets import QMessageBox as MB
    asked=[]; question=MB.question; weeks=lambda:[w['week'] for w in p.weeks]
    def remove(answer): MB.question=staticmethod(lambda *x:(asked.append(x[2]),answer)[1]); p.remove_button.click(); t=time.time()
    def settle():
        t=time.time()
        while wm.task is not None and time.time()-t<20: pump(.1)
        pump(.6)
    four=weeks(); p.slider.setValue(1); pump(.4); remove(MB.StandardButton.Cancel); settle(); ok('cancel keeps the week',weeks()==four and '2026WK51' in asked[0] and T.history.site('BCF002')!=[])
    remove(MB.StandardButton.Yes); settle(); ok('week removed',weeks()==[four[0],four[2],four[3]] and p.title.text()=='2026WK52' and p.slider.maximum()==2 and 'Removed: 2026WK51' in p.note.text() and '2026WK51' not in [w['week'] for w in T.history.site('BCF002')] and '2026WK51' not in T.history.weeks_of(['BCF002']) and WL.find().name().endswith('2026WK52'),(weeks(),p.title.text(),p.note.text()))
    ok('compared without it',st(1)['BCF004']=='Still',st(1).get('BCF004')); shot(T.panel,'weeks_removed')
    real_remove=T.history.remove; T.history.remove=lambda w:(_ for _ in ()).throw(RuntimeError('locked')); remove(MB.StandardButton.Yes); settle(); T.history.remove=real_remove; ok('a failed removal says so','nothing was changed' in p.note.text() and p.remove_button.isEnabled() and len(weeks())==3,p.note.text())
    MB.question=question; wm.import_files(fs[1:2],OUT+'/master.csv'); settle(); ok('the week comes back',weeks()==four and st(2)['BCF004']=='Came back',weeks()); p.slider.setValue(2); pump(.4)
    # a site without an earlier week shows the week itself, in the list, the filter, the bar and the legend
    p.slider.setValue(0); pump(.8); wk=four[0]; legend=lambda:[(c.value(),c.label()) for c in WL.find().renderer().categories()]
    ok('the first week shows its name',{p.tree.topLevelItem(i).text(1) for i in range(p.tree.topLevelItemCount())}=={wk} and any(p.state.itemText(i).startswith(wk) for i in range(p.state.count())) and {f['state'] for f in WL.find().getFeatures()}=={wk} and (wk,wk) in legend() and len(legend())==5 and wk in [x[0] for x in p.bar.parts],(legend(),p.bar.parts)); shot(win,'weeks_first')
    p.zoom(p.tree.topLevelItem(0)); pump(.3); p.slider.setValue(3); pump(.8); ok('legend follows the week',(four[3],four[3]) in legend() and wk not in [x[0] for x in legend()] and len(legend())==5 and all(f['state'] in [x[0] for x in legend()] for f in WL.find().getFeatures()),legend())
    # a layer with the big points of 1.5.0 and older gets the small ones, an own style stays
    lay=WL.find();
    old=lambda a,b:QgsCategorizedSymbolRenderer('state',[QgsRendererCategory(n,QgsMarkerSymbol.createSimple({'name':'circle','color':k,'size':str(b if n=='Cleared' else a)}),n) for n,k in WL.COLORS.items()])
    unit=lambda:{str(c.symbol().sizeUnit()) for c in lay.renderer().categories()}; new=unit()
    o=old(3.4,3.0); o.updateCategoryRenderState(3,False); lay.setRenderer(o); p.show_week(); pump(.6); ok('old big points are renewed',unit()==new and not lay.renderer().categories()[3].renderState() and (four[3],four[3]) in legend(),(unit(),new))
    lay.setRenderer(old(2.0,2.0)); p.show_week(); pump(.6); ok('an own style stays',{c.symbol().size() for c in lay.renderer().categories()}=={2.0}); lay.setRenderer(WL.renderer()); p.show_week(); pump(.6)
    # indoor cells are left out, also of weeks that an older version saved, and can be brought back
    import sqlite3,tempfile
    from interference_toolkit import history as HI
    from interference_toolkit.tools.cells_interfered_wedge import core as WC
    ok('coverage types',[WC.coverage_of([{'c':x} for x in v],'c') for v in (['Outdoor '],['INDOOR'],['Indoor','outdoor'],['IBS'],[None],[])]==['outdoor','indoor','outdoor','IBS','',''])
    def cs(cov): return [dict(dict(cell=n,bcf=x,days=d,level=l,lat=1.,lon=2.),**(dict(coverage=k) if cov else {})) for n,x,d,l,k in (('a1','A',6,-90.,'indoor'),('a2','A',5,-100.,'outdoor'),('a3','A',0,-114.,'indoor'),('b1','B',7,-91.,'indoor'),('c1','C',4,-101.,'IBS'))]
    dump=lambda h:[(w['week'],[(r['name'],r['cells'],r['bad'],r['days'],r['level']) for r in w['rows']]) for w in h.timeline()]
    h=HI.History(tempfile.mkdtemp()+'/h.sqlite'); HI.OUTDOOR_ONLY=False; h.save('2026WK50',cs(0)); HI.OUTDOOR_ONLY=True; was=dump(h); db=sqlite3.connect(h.path)
    for t in ('indoor','facts','indoor_sites','indoor_cells'): db.execute('DROP TABLE '+t)
    db.commit(); db.close(); n0=h.coverage(); h.save('2026WK51',cs(1)); h.save('2026WK51',cs(1)); left=[('A',1,1,5,-100.),('C',1,1,4,-101.)]
    ok('indoor cells are left out of old and new weeks',dump(h)==[('2026WK50',left),('2026WK51',left)] and set(h.weeks_of(['A','B'])['2026WK50']['cells'])=={'a2'} and 'still count indoor' in n0 and h.coverage().startswith('1 interfered') and 'IBS' in h.coverage(),(dump(h),n0,h.coverage()))
    HI.OUTDOOR_ONLY=False; h.save('2026WK51',cs(1)); back=dump(h); HI.OUTDOOR_ONLY=True; ok('indoor can come back',len(was[0][1])==3 and back[0]==was[0] and back[1][1]==was[0][1],back); h.save('2026WK52',cs(1)); ok('and be left out again',all(x[1]==left for x in dump(h)) and h.remove('2026WK50')==2,dump(h))
    # plan my week
    b=wp.board; size=(win.width(),win.height()); win.resize(1280,700); pump(.4); now=(win.width(),win.height()); c.date_edit.setDate(QDate(2027,1,4)); wp.open(); pump(1); ok('board keeps the window size',(win.width(),win.height())==now,(now,win.width(),win.height(),b.minimumSizeHint().height())); win.resize(*size); pump(.5)
    b.monday=QDate.currentDate().addDays(8-QDate.currentDate().dayOfWeek()); b.refresh(); pump(.3); n0=b.columns[0].count(); ok('suggestions',n0>=8 and b.fill_button.isEnabled(),(n0,b.status.text()))
    ok('no likely sources among the suggestions',not any('Source' in b.columns[0].item(k).text() for k in range(b.columns[0].count())) and all(not x['title'].startswith('Source') for x in b.ground.sites)); b.fill_week(); pump(1); per=[len(b.stops[x.day]) for x in b.columns[1:]]; ok('week filled',sum(per)>=8 and per[6:]==[0] and all(not b.sum_up(b.stops[x.day])[4] or len(b.stops[x.day])==1 for x in b.columns[1:]),(per,[b.sum_up(b.stops[x.day])[4] for x in b.columns[1:]])); shot(win,'board_win'); shot(b,'board')
    # drag a card from the first day to the last one, with the same calls as the mouse
    a=b.columns[1]; z=b.columns[7]; a.setCurrentRow(0); i=a.item(0).data(Qt.ItemDataRole.UserRole); a.item(0).setSelected(True)
    class Drop:
        def source(self): return a
        def setDropAction(self,x): pass
        def accept(self): pass
        def ignore(self): raise RuntimeError('ignored')
    z.dropEvent(Drop()); pump(.4); ok('drag to another day',b.drafts.get(i)==z.day and [z.item(k).data(Qt.ItemDataRole.UserRole) for k in range(z.count())]==[i])
    b.move([i],''); pump(.2); ok('back to the list',i not in b.drafts and i in [b.columns[0].item(k).data(Qt.ItemDataRole.UserRole) for k in range(b.columns[0].count())]); b.move([i],b.columns[1].day)
    m0=len(M.circle_layers()); d0=len(b.drafts); b.save(); pump(1.5); ok('plan saved',len(M.circle_layers())==m0+d0 and not b.drafts and not b.save_button.isVisible(),(m0,d0,len(M.circle_layers()),b.status.text()))
    day=b.columns[2]; i=day.item(0).data(Qt.ItemDataRole.UserRole); b.move([i],b.columns[4].day); pump(.3); ok('saved circle moved',M.day_key(M.circle_info(P.mapLayer(i))[1])==b.columns[4].day and i in [x['id'] for x in b.stops[b.columns[4].day]]); b.show_day(b.columns[4].day); pump(.3)
    ok('planner keeps days compact',(lambda q:sorted(map(len,q.values())))(PL.spread([dict(score=1,at=(16+k//5*.5,120+k%5*.01)) for k in range(15)],{1:[],2:[],3:[]},lambda x:len(x)<=5))==[5,5,5])
    # the team's layer of active sources is found by name, and our own points are no sources
    r.setName('Appsheet'); keep=c.src_combo.currentData(); QgsSettings().setValue(M.settings_key('sources_key'),''); P.removeEntry('SiteCircles','sources_key'); c.src_combo.setCurrentIndex(0); ok('own points are no sources',WL.find() is not None and WL.find() not in M.get_source_layers([])); c.restore_choices(); ok('Appsheet is found',c.src_combo.currentData()=='l:'+r.id(),c.src_combo.currentText())
    # proof of fix
    lay=M.circle_layers(); q=[l for l in lay if l.customProperty('circle_site')=='SITE003'] or None
    if q is None: c.make_circle('SITE003',QgsPointXY(120.56,16),QDate(2026,12,22)); q=[l for l in M.circle_layers() if l.customProperty('circle_site')=='SITE003']
    c.move_circles(q,QDate(2026,12,22)); q[0].setCustomProperty('visit_status','Visited'); q[0].setCustomProperty('visit_note','Booster switched off by the owner'); c.make_circle('SITE002',QgsPointXY(120.54,16),QDate(2026,12,22)); q2=[l for l in M.circle_layers() if l.customProperty('circle_site')=='SITE002'][0]; q2.setCustomProperty('visit_status','Visited')
    ok('the map draws again after saving circles',not iface.mapCanvas().isFrozen() and __import__('interference_toolkit.tools.site_circles.site_circles',fromlist=['x']).QuietMap.depth==0)
    T.panel.open('week_memory'); p.tabs.setCurrentIndex(1); pump(.4); [pump(.2) for _ in range(75) if not p.cases]; res={x['name']:x for x in p.cases}; ok('proof is there soon',bool(res),'%d cases'%len(res)); ok('proof',res['SITE003']['verdict']=='Cleared' and res['SITE003']['before']=='2026WK51' and res['SITE003']['after']=='2027WK01' and res['SITE002']['verdict']=='Not yet',[(x['name'],x['verdict'],x['before'],x['after'],x['cleared'],x['bad']) for x in p.cases]); ok('known sources in the proof','(Appsheet)' in p.case_text.text(),p.case_text.text()); shot(T.panel,'proof')
    from qgis.PyQt.QtCore import QSize
    im,at=R.map_picture(res['SITE003'],QSize(1030,560)); z=at(res['SITE003']['place']); ok('places on the report',(im.width(),im.height())==(1030,560) and abs(z.x()-515)<2 and abs(z.y()-280)<2 and res['SITE003']['radius']==1500,(im.width(),im.height(),z.x(),z.y()))
    for n in ('SITE003','SITE002'):
        t=time.time(); R.write(OUT+'/proof_%s.pdf'%n,res[n]); ok('pdf '+n,open(OUT+'/proof_%s.pdf'%n,'rb').read(4)==b'%PDF' and os.path.getsize(OUT+'/proof_%s.pdf'%n)>20000,'%.1f s'%(time.time()-t))
    P.write(); P.read(P.fileName()); pump(1); ok('weeks layer after reopen',WL.find() is not None and WL.find().featureCount()>10,WL.find() and WL.find().featureCount()); helpers_test(T,P,WL,p); room_test(T,p,b,win); b.hide()
def helpers_test(T,P,WL,p):
    """Our own points are on the map and not in the Layers panel. In the file, they are ordinary layers."""
    import re
    from interference_toolkit import helper_layers as HL
    l=WL.find(); view=iface.layerTreeView(); names=lambda:[view.model().index(i,0).data() for i in range(view.model().rowCount())]
    if HL.PRIVATE is None: return          # QGIS before 3.18 has no hidden layers
    ok('not in the Layers panel',bool(l.flags()&HL.PRIVATE) and l.name() not in names() and len(names())>0,(l.name(),names())); ok('but on the map',l.id() in [x.id() for x in iface.mapCanvas().layers()])
    path=OUT+'/helpers.qgs'; was=P.fileName(); P.write(path); xml=open(path,encoding='utf-8').read(); flags=re.findall(r'<Private>(.*?)</Private>',xml)
    ok('ordinary layers in the file',flags and set(flags)=={'0'} and bool(l.flags()&HL.PRIVATE) and not P.isDirty(),(set(flags),P.isDirty())); P.write('/not/there/x.qgs'); pump(.2); ok('hidden again when saving fails',bool(l.flags()&HL.PRIVATE))
    P.read(path); pump(1); l=WL.find(); ok('hidden after opening, and nothing to save',bool(l.flags()&HL.PRIVATE) and l.name() not in names(),(names(),P.isDirty()))
    HL.show(l,False); pump(.5); ok('switched off',l.id() not in [x.id() for x in iface.mapCanvas().layers()] and not HL.shown(l)); p.show_week(); pump(.5); ok('the page brings it back',HL.shown(l))
    T.helpers.close_down(); ok('in the panel without the plugin',l.name() in names() or not l.flags()&HL.PRIVATE); T.helpers=HL.Helpers(); ok('and out of it with it',bool(l.flags()&HL.PRIVATE))
    rows,p.rows=p.rows,[]; p.draw(p.week()); ok('no empty layer',WL.find() is None and p.on_map.isChecked()); p.rows=rows; p.draw(p.week()); pump(.5); ok('back with points',WL.find() is not None and WL.find().featureCount()>10)
    P.write(was); P.read(was); pump(1)
def room_test(T,p,b,win):
    """Another panel below and one beside ours: the QGIS window must not grow past the screen, and nothing may be out of reach."""
    from qgis.PyQt.QtWidgets import QLabel
    was=(win.width(),win.height()); A=Qt.DockWidgetArea; docks=[]; page=T.panel.current()
    board_was=b.isVisible()
    for name in ('Below','Beside'):
        d=QDockWidget(name,win); w=QLabel(name); w.setMinimumSize(200,90); d.setWidget(w); docks.append(d)
    area=win.dockWidgetArea(T.panel); win.addDockWidget(area,docks[0]); win.splitDockWidget(T.panel,docks[0],Qt.Orientation.Vertical)
    win.addDockWidget(A.RightDockWidgetArea if area==A.LeftDockWidgetArea else A.LeftDockWidgetArea,docks[1])
    for d in docks: d.show()
    seen={}
    T.panel.hide(); pump(.2); L('room without ours',win.minimumSizeHint().width(),win.minimumSizeHint().height()); T.panel.show(); pump(.2)
    sizes={1366:728,1280:672,1093:574}                       # 1366 x 768, 1920 x 1080 at 150% and 1366 x 768 at 125%, without the taskbar
    # three panels side by side need about 1150 by themselves, most of it is not ours
    for w,h in sizes.items():
        for board in (False,True):
            b.setVisible(board)
            for k in list(T.panel.pages)+[T.panel.help[0]]:
                T.panel.go(k); pump(.15); win.resize(w,h); pump(.25); s=T.panel.scroll
                seen[(w,board,k)]=(win.width(),win.height(),T.panel.stack.currentWidget().minimumSizeHint().width(),win.minimumSizeHint().width(),win.minimumSizeHint().height(),T.panel.minimumSizeHint().width(),T.panel.minimumSizeHint().height(),b.minimumSizeHint().height())
                if k=='week_memory':
                    p.tabs.setCurrentIndex(1); pump(.3); s.verticalScrollBar().setValue(s.verticalScrollBar().maximum()); pump(.1)
                    low=p.case_cells.mapTo(s.viewport(),p.case_cells.rect().bottomLeft()).y(); ok('the last table can be reached %d %s'%(w,board),low<=s.viewport().height() and p.case_cells.header().length()<=p.case_cells.viewport().width()+1,(low,s.viewport().height(),p.case_cells.header().length(),p.case_cells.viewport().width()))
            shot(win,'room_%d_%d'%(w,board))
    L('room',seen)
    ok('QGIS stays within the screen',all(v[0]<=max(k[0],1160) and v[1]<=sizes[k[0]] for k,v in seen.items()),{k:v for k,v in seen.items() if v[0]>max(k[0],1160) or v[1]>sizes[k[0]]})
    for d in docks: win.removeDockWidget(d); d.deleteLater()
    b.setVisible(True)
    for w,h,name in ((1000,700,'narrow'),(1600,950,'wide')):
        win.resize(w,h); pump(.5); bar=b.scroll.horizontalScrollBar().maximum(); L('board',name,b.scroll.width(),b.narrow,b.tight,bar); shot(b,'board_'+name)
    b.setVisible(board_was); win.resize(*was); T.panel.go(page); pump(.5)
def territory_test(T,sc,cw,sf,wm,wp,P,win):
    """T1 to T5 above the pages: a run with sites of five territories, marked HUA or MGS, and without any."""
    from interference_toolkit.territory import parse,split_place,Area,FIELD
    from interference_toolkit.tools.week_memory import layer as WL
    # Placeholders only: names such as HUA T1.BULACAN.MALOLOS, CEBU and MANILA are made up to test how the text is read.
    # They are not real sites, and say nothing about which vendor or territory a place has.
    ok('territory texts',[parse(x) for x in ('HUA T1.BULACAN.MALOLOS','HUA-T2.X','HUAT3.X','T4.CEBU.HUANG','5.X.Y','MGS T1.X','MGST2.X','T10.X','NCR.MANILA','',None)]==['T1','T2','T3','T4','T5','T1','T2','','','',''] and [parse(*x) for x in (('T3','HUA.PROV.TOWN'),('t 3','hua-prov-town'),('3','HUA'),('T3','MGS.PROV.TOWN'),('','HUA T2.X'),('NORTH','HUA.X'))]==['T3','T3','T3','T3','T2',''])
    want_=[('T1.ABC.HUA.NORTHLAND.LAKE CITY','','NORTHLAND','LAKE CITY','HUA'),('t2.abc.mgs.northland.sta.rosa','Sta. Rosa','NORTHLAND','STA. ROSA','MGS'),('T2.ABC.MGS.N. SHORE.STA. ROSA','','N. SHORE','STA. ROSA','MGS'),
        ('T1.ABC.HUA.NORTHLAND.SAN X. (POB.)','','NORTHLAND','SAN X. (POB.)','HUA'),('T1.ABC.NORTHLAND.HILL','','NORTHLAND','HILL',''),('HUA.NORTHLAND.HILL','','NORTHLAND','HILL','HUA'),('T1_ABC_HUA_NORTH LAND_HILL','','NORTH LAND','HILL','HUA'),
        ('T1.ABC.HUA.NORTHLAND','Hill','NORTHLAND','HILL','HUA'),('T1.ABC.HUA.N/A.N/A','','','','HUA'),('HUA','','','','HUA'),('','Hill','','HILL',''),('T1.ABC.HUA','','','','HUA'),('T1.ABC','','','',''),(None,None,'','','')]
    got=[split_place(*x[:2]) for x in want_]; ok('province, town and vendor',got==[x[2:] for x in want_] and parse('','T3.ABC.MGS.NORTHLAND.HILL')=='T3',[g for g,x in zip(got,want_) if g!=x[2:]])
    ok('all by default',T.territory.choice=='' and [b.text() for b in T.panel.territory_buttons.buttons() if b.isChecked()]==['All'])
    press=lambda n:([b.click() for b in T.panel.territory_buttons.buttons() if b.text()==n],pump(.8)); note=lambda:T.panel.territory_note.text()
    press('T2'); ok('nothing is hidden before a run with territories',not T.territory.filtering() and 'Everything is shown' in note(),note()); shot(T.panel,'territory_unknown'); press('All'); ok('the province list says why it is empty','No province was found in TERR.PROV.TOWN, for example' in T.panel.province.toolTip() and not note(),(note(),T.panel.province.toolTip())); T.territory.no_province=''; T.note_territory(); ok('no note for All',not T.panel.territory_note.isVisibleTo(T.panel))
    area=lambda i:'' if i==26 else 'T%d'%(1+i//6)
    ok('no provinces before a run',not T.panel.province.isEnabled() and 'No provinces are known' in T.panel.province.toolTip() and T.panel.province.count()==1)
    def place(i):                             # site 7 has no province. A town and a province share a name, on purpose
        return '.'.join([area(i) or 'X9','ABC','MGS' if i>=27 else 'HUA']+([] if i==7 else [('NORTHLAND',"N'LAND",'S. COAST')[i%3],'STA. ROSA' if i%2 else 'NORTHLAND']))
    pick=lambda box,n:(box.setCurrentIndex(box.findText(n)),box.activated.emit(box.currentIndex()),pump(.8)); names=lambda box:[box.itemText(k) for k in range(box.count())]
    with open(OUT+'/weekly3.csv','w',newline='') as f:
        w=csv.writer(f); w.writerow(['BCF Name','Town','Territory','TERR.PROV.TOWN','CellName_NORFS','Days >-105','Remarks']+['01/%02d/2027'%d for d in range(4,11)])
        for i in range(30):
            for k in range(3): w.writerow(['BCF%03d'%i,'T',area(i),place(i),'CELL%03d-L%d'%(i,k+1) if i%2 else 'CELL%03d-%d'%(i,k+1),6,'']+[-100.5]*6+[-113.2])
    cw.show(); w=cw.window; w.c_weekly.set_path(OUT+'/weekly3.csv'); w.c_master.set_path(OUT+'/master.csv'); w.with_table.setChecked(True); w.build(); t=time.time()
    while sf.task is not None and time.time()-t<30: pump(.2)
    pump(1); wl=w.out['wedge_layer']; tl=w.out['table_layer']; out=lambda i:i%5!=0
    T.panel.open('cells_interfered_wedge'); pump(.5); g=cw.page; sites=lambda:{int(n[3:]) for n in g.recs}; want=lambda a,b:{i for i in range(a,b) if out(i)}
    rows=lambda l:sum(1 for _ in l.getFeatures()); ok('All shows everything, MGS too',sites()==want(0,30) and rows(wl)==3*len(want(0,30)) and rows(tl)==90 and not wl.subsetString(),(sorted(sites()),rows(wl),rows(tl)))
    press('T2'); ok('only T2 in the wedges and on the map',sites()==want(6,12) and {f[FIELD] for f in wl.getFeatures()}=={' T2 '} and rows(tl)==18 and 'in T2' in g.status.text() and note()=='3 cells without a territory: only under All.' and T.panel.territory_note.toolTip().startswith('3 cells of the last run'),(sorted(sites()),wl.subsetString(),g.status.text(),note())); shot(T.panel,'territory_wedges'); shot(win,'territory_win')
    ok('only T2 in the results of the diagram',w.tabs.tabText(0)=='Wedges (%d)'%(3*len(want(6,12))) and w.tabs.tabText(2)=='Table (18)',[w.tabs.tabText(n) for n in range(3)]); w.close()
    T.panel.go('week_memory'); wm.page.tabs.setCurrentIndex(0); pump(1); p=wm.page; ok('only T2 in the weeks, no indoor site',{r['name'] for r in p.rows}=={'BCF%03d'%i for i in range(6,12) if i%5} and p.title.text()=='2027WK02',(p.title.text(),[r['name'] for r in p.rows]))
    p.on_map.setChecked(True); pump(.5); ok('only T2 in the points of the weeks',{f['site'] for f in WL.find().getFeatures()}=={'BCF%03d'%i for i in range(6,12) if i%5}); shot(T.panel,'territory_weeks')
    # a province and a town in it
    pv,tn=T.panel.province,T.panel.town; ok('provinces of T2',names(pv)==['All provinces',"N'LAND",'NORTHLAND','S. COAST'] and not tn.isEnabled(),names(pv)); num=lambda *x:{'BCF%03d'%i for i in x}; pts=lambda:{f['site'] for f in WL.find().getFeatures()}
    pick(pv,'S. COAST'); ok('one province in the weeks and on the map',pts()==num(8,11)=={r['name'] for r in p.rows} and names(tn)==['All towns','NORTHLAND','STA. ROSA'] and note()=='3 cells without a territory and 3 without a province: only under All.' and '3 cells of the last run have no province' in T.panel.territory_note.toolTip() and '2 sites are left out' in p.summary.text(),(pts(),names(tn),note(),p.summary.text())); shot(T.panel,'province_weeks')
    pick(tn,'STA. ROSA'); T.panel.go('cells_interfered_wedge'); pump(.5); ok('one town in the wedges and the table',sites()=={11} and rows(wl)==3 and rows(tl)==3 and 'in STA. ROSA, S. COAST, T2' in g.status.text(),(sites(),rows(wl),rows(tl),g.status.text())); shot(win,'province_win')
    cw.show(); pump(.5); ok('and in the results of the diagram',w.tabs.tabText(0)=='Wedges (3)' and w.tabs.tabText(2)=='Table (3)',[w.tabs.tabText(n) for n in range(3)]); w.close()
    press('T3'); ok('another territory keeps a province that it has',sites()=={17} and T.territory.chosen==('T3','S. COAST','STA. ROSA')); press('All'); ok('a province over all territories',sites()=={11,17,23,29},sites())
    pick(pv,'NORTHLAND'); ok('a town with the same name is not a province',sites()=={i for i in range(0,30,3) if out(i)} and tn.currentText()=='All towns',sites()); pick(pv,"N'LAND"); ok('a quote in a name',sites()=={i for i in range(1,30,3) if out(i) and i!=7} and rows(wl)==3*len(sites()),(sites(),wl.subsetString()))
    ok('remembered with the territory',__import__('interference_toolkit.territory',fromlist=['x']).Territory(T.history).chosen==('',"N'LAND",'')); T.territory.choose_province('GONE'); T.territory_changed(); pump(.5); ok('a province that is gone goes back to All',T.territory.chosen==('','','') and sites()==want(0,30) and pv.currentIndex()==0)
    vend=lambda tree,c:{tree.topLevelItem(k).text(0):tree.topLevelItem(k).text(c) for k in range(tree.topLevelItemCount())}; right=lambda d:len(d)==24 and all(v==('MGS' if int(n[3:])>=27 else 'HUA') for n,v in d.items())
    cw.show(); pump(.8); w.close(); T.panel.go('week_memory'); pump(.3); T.panel.go('cells_interfered_wedge'); pump(.3); ok('vendor in the lists',right(vend(g.tree,5)) and right(vend(p.tree,6)) and {f['vendor'] for f in wl.getFeatures()}=={'HUA','MGS'} and [r[-1] for r in w.wedge_table.src.rows].count('MGS')==9 and tl.fields().indexOf('Vendor')>=0,(vend(g.tree,5),vend(p.tree,6))); shot(T.panel,'vendor_wedges'); T.show_site('BCF028'); pump(.3); ok('area on the site card',T.card.values['Area'].text()=="T5, N'LAND, NORTHLAND, MGS",T.card.values['Area'].text()); shot(T.panel,'vendor_card'); T.card.close_card(); T.panel.go('week_memory'); pump(.4)
    # a history file of 1.7.0 has the territories only
    import sqlite3,tempfile
    from interference_toolkit import history as HI
    h=HI.History(tempfile.mkdtemp()+'/h.sqlite'); cell=lambda b,a:dict(cell=b+'1',bcf=b,days=5,level=-100.,lat=1.,lon=2.,territory=a[0],area=a); h.save('2026WK50',[cell('A',Area('T1','','',''))]); db=sqlite3.connect(h.path); db.execute('DROP TABLE areas'); db.commit(); db.close(); n0=h.areas(); h.save('2026WK51',[cell('A',Area('T1','P','X','HUA'))]); h.save('2026WK49',[cell('A',Area('T2','OLD','X','HUA')),cell('B',Area('T2','OLD','X','HUA'))])
    ok('areas from an older file, and an older week fills gaps only',n0=={'a':('T1','','','')} and h.areas()=={'a':('T1','P','X','HUA'),'b':('T2','OLD','X','HUA')} and [h.area(x) for x in 'AB']==list(h.areas().values()) and not any(h.area('C')),(n0,h.areas()))
    press('T3'); ok('the weeks follow',{f['site'] for f in WL.find().getFeatures()}=={'BCF%03d'%i for i in range(12,18) if i%5}); wp.open(); pump(1); pool=lambda:{c['bcf'] for c in wp.board.ground.sites if c['bcf']}; ok('only T3 is suggested',pool()=={'BCF%03d'%i for i in range(12,18) if i%5},pool()); wp.board.hide()
    T.panel.go('source_finder'); ok('locate page works in a territory',bool(sf.page.status.text())); L('locate',sf.page.status.text())
    ok('remembered on this computer',__import__('interference_toolkit.territory',fromlist=['x']).Territory(T.history).choice=='T3')
    P.write(); T.territory.choose('T4'); P.read(P.fileName()); pump(1); wl=[l for l in P.mapLayers().values() if l.customProperty('cells_interfered_wedge')=='1' and l.isSpatial() and l.customProperty('interference_toolkit_territories')][0]
    ok('a project of a colleague opens in my territory',{f[FIELD] for f in wl.getFeatures()}=={' T4 '},wl.subsetString()); wl.setSubsetString('"days" > 6'); press('T1'); ok('a filter set by hand stays',wl.subsetString()=='"days" > 6'); wl.setSubsetString('')
    spots=[dict(rank=n,rating='Strong',score=9.,cells=['a'],sites=['BCF007','BCF013'][:n],bands=['L'],lat=16.,lon=120.5+n*.01,areas={Area('T2','P','X','HUA'),Area('T3','Q','X','HUA')} if n==2 else {Area('T2','P','X','HUA')}) for n in (1,2)]
    from interference_toolkit.tools.source_finder import layers as SL
    SL.add_to_map(spots,'2027WK01',OUT,'terr'); SL.save_facts({'week':'2027WK01','found':2}); n=[]
    for x in ('T2','T3','T4','All'): press(x); n.append(len(sf.page.found)); x=='T4' and ok('empty territory is explained','in T4' in sf.page.status.text(),sf.page.status.text())
    ok('a source shows in every territory it touches',n==[2,1,0,2],n)
    n=[]; lay=SL.current; T.territory.tidy=lambda:None
    for x in (('T2','P',''),('T3','P',''),('','Q','X'),('','P','')): T.territory.choice,T.territory.province,T.territory.town=x; T.territory.apply(); n.append(len(lay()[1]))
    del T.territory.tidy; T.territory.choose_province(''); press('All'); ok('territory and province count for the same site of a source',n==[2,0,1,2],n)
    # the radius of a circle follows the territory
    from interference_toolkit.tools.site_circles import site_circles as M
    from interference_toolkit.tools.site_circles import paste as L_
    from interference_toolkit.tools.week_plan import planner as PL
    P.clear(); s,r=data(); c=sc.panel; c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id())); T.panel.go('site_circles')
    f={int(x['id']):x for x in s.getFeatures()}; n=[]
    for x in ('T1','T2','T3','T4','T5','All'): press(x); n.append(c.radius.value())
    ok('radius of each territory',n==[1500,1500,500,500,1500,0] and c.radius.text()=='By territory',(n,c.radius.text())); shot(T.panel,'radius_all')
    size=lambda name:[M.circle_state(l)['radius'] for l in M.circle_layers() if M.circle_info(l)[0]==name]; near=lambda got,m:len(got)==1 and abs(got[0]-m)<=2
    c.do_add(s,f[1]); c.do_add(s,f[13]); ok('All: each site has the radius of its territory',near(size('SITE001'),1500) and near(size('SITE013'),500) and '500 m' in c.status.text(),(size('SITE001'),size('SITE013'),c.status.text()))
    c.do_add(s,f[26]); ok('no territory: 1500 m',near(size('SITE026'),1500),size('SITE026')); ok('site card uses it too',[sc.site_info('BCF%03d'%i)['radius'] for i in (1,13,19,26)]==[1500,500,500,1500])
    c.fill_sites([(s,f[1],0.),(s,f[28],5.)]); hd=[c.site_table.horizontalHeaderItem(k).text() for k in range(c.site_table.columnCount())]; ok('vendor in the Sites table',[c.site_table.item(k,hd.index('Vendor')).text() for k in (0,1)]==['HUA','MGS'] and c.site_table.item(1,hd.index('Distance (m)')).text()=='5',hd); c.fill_sites([])
    press('T3'); c.radius.setValue(800); T.territory_changed(); pump(.3); c.do_add(s,f[14]); ok('a typed radius counts',near(size('SITE014'),800) and near(size('SITE013'),500),size('SITE014')); shot(T.panel,'radius_t3')
    press('All'); c.radius.setValue(700); ok('also under All',sc.site_info('BCF013')['radius']==700); c.radius.setValue(0)
    d=L_.PasteList(c.site_finder(),{},QDate(2027,1,4),M.DATE_FORMAT,None,c.list_radius); d.box.setPlainText('SITE002\nBCF020'); d.preview(); got=[d.table.item(i,2).text() for i in range(2)]; ok('the list tells the radius','1500 m' in got[0] and '500 m' in got[1] and '1500' not in got[1],got)
    keep=c.ask_list; c.ask_list=lambda:d.new; c.add_list(); c.ask_list=keep; pump(.5); ok('the list uses it',near(size('SITE002'),1500) and near(size('SITE020'),500),(size('SITE002'),size('SITE020')))
    sc.plan_spot('Spot A',QgsPointXY(120.7,16.2),['BCF019']); ok('a source uses the territory of its sites',near(size('Spot A'),500),size('Spot A'))
    b=wp.board; wp.open(); pump(1.5); b.refresh(); pump(.3); free={x['bcf']:x['radius'] for x in b.ground.sites}; ok('suggestions have the radius of their territory',free['BCF003']==1500 and free['BCF016']==500,free)
    i=next(k for k,x in b.cards.items() if x['draft'] and x['bcf'] in ('BCF%03d'%j for j in range(12,24))); name=b.cards[i]['name']; b.move([i],b.columns[7].day); press('T1'); b.save(); pump(1); ok('a planned card keeps its radius',near(size(name),500),(name,size(name))); press('All'); b.hide()
    two=lambda a,b_,used=():len(PL.Ground([dict(score=2,at=(16,120),radius=a),dict(score=1,at=(16.009,120),radius=b_)]).shortlist(used,9)); ok('no centre inside another circle',(two(500,500),two(1500,500),two(500,1500),two(500,500,[(16.004,120,1.5)]))==(2,1,1,0))
def mouse_test(T,sc,sg,cw,sf,wm,s,r,P):
    """What the mouse does: right-click menus, a click on the map with the circle tool, and the wedge diagram."""
    from qgis.PyQt.QtCore import QEvent,QPoint,QPointF
    from qgis.PyQt.QtGui import QHelpEvent,QWheelEvent
    from qgis.PyQt.QtTest import QTest
    left,none=Qt.MouseButton.LeftButton,Qt.KeyboardModifier.NoModifier; c,d=sc.panel,sg.page
    def menu(name,call):
        seen=[]
        def close():
            m=QApplication.activePopupWidget(); seen.append(len(m.actions()) if m else 0); m and m.close()
        QTimer.singleShot(400,close); err=''
        try: call()
        except Exception as e: err=repr(e)
        pump(.5); ok('menu '+name,not err and seen and seen[0]>0,(err,seen))
    c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); T.panel.go('site_circles'); c.tabs.setCurrentIndex(2); c.refresh_schedule(); menu('schedule',lambda:c.tree_menu(QPoint(20,10)))
    sg.find(['BCF003','BCF004'],s); pump(.5); menu('search',lambda:d.show_menu(d.results.visualItemRect(d.results.topLevelItem(0)).center()))
    for name,page in (('wedges',cw.page),('locate',sf.page),('weeks',wm.page)):
        T.panel.go({'wedges':'cells_interfered_wedge','locate':'source_finder','weeks':'week_memory'}[name]); pump(.5); t=page.tree
        if name=='weeks': page.tabs.setCurrentIndex(0); pump(.2)
        if t.topLevelItemCount(): menu(name,lambda:page.menu(t.visualItemRect(t.topLevelItem(0)).center()))
        else: L('no rows for the menu of',name)
    canvas=iface.mapCanvas(); f=next(s.getFeatures()); at=f.geometry().asPoint(); canvas.setExtent(QgsRectangle(at.x()-.01,at.y()-.01,at.x()+.01,at.y()+.01)); canvas.refresh(); pump(1.5)
    T.panel.go('site_circles'); hits=[]; keep=c.tool_sel.callback; c.tool_sel.callback=lambda l,x:hits.append((l.id(),x.id())); c.btn_sel.setChecked(True); pump(.2)
    q=canvas.getCoordinateTransform().transform(at); QTest.mouseClick(canvas.viewport(),left,none,QPoint(round(q.x()),round(q.y()))); pump(.3)
    ok('click on the map finds the site',hits==[(s.id(),f.id())],hits); c.btn_sel.setChecked(False); c.tool_sel.callback=keep
    cw.show(); g=cw.window.stage; pump(1); key=next(iter(g.blocks)); s2,ox,oy=g._fit(); m=g.blocks[key].center(); m=QPoint(int(m.x()*s2+ox),int(m.y()*s2+oy))
    QTest.mouseMove(g,m); QTest.mouseClick(g,left,none,m); g.hover=key; tip=QHelpEvent(QEvent.Type.ToolTip,m,g.mapToGlobal(m)); ok('diagram tip',g.event(tip) is True)
    if g._map_ready():
        m=g._map_inner.center(); m=QPointF(m.x()*s2+ox,m.y()*s2+oy); z=g.mv[0]
        g.wheelEvent(QWheelEvent(m,QPointF(g.mapToGlobal(m.toPoint())),QPoint(0,0),QPoint(0,120),Qt.MouseButton.NoButton,none,Qt.ScrollPhase.NoScrollPhase,False)); ok('diagram zoom',g.mv[0]>z,g.mv)
        QTest.mousePress(g,left,none,m.toPoint()); QTest.mouseMove(g,m.toPoint()+QPoint(30,20)); pump(.1); QTest.mouseRelease(g,left,none,m.toPoint()+QPoint(30,20)); QTest.mouseDClick(g,left,none,m.toPoint()); ok('diagram back to full size',g.mv[0]==1.0,g.mv)
    cw.window.close(); pump(.3)
def picks_test(T,sg,cw,sf,wm,win,s,r,P):
    """Impact, close names and the day pattern (1.5.0)."""
    from interference_toolkit.tools.cells_interfered_wedge import core as WC
    from interference_toolkit.tools.source_finder import core as F
    from interference_toolkit.history import pack
    # the Health Index: with its name above the columns, with percent signs, turned around, and missing
    D=['12/%d/2026'%x for x in range(21,28)]
    def file(health,title='',names=None):
        path=OUT+'/health.csv'; names=names or [x+' ' for x in D]
        with open(path,'w',newline='') as f:
            w=csv.writer(f); w.writerow(['']*3+['UL Interference (dBm)']+['']*6+['Other']+['']*6+[title]+['']*6); w.writerow(['BCF Name','CellName_NORFS','Days >-105']+D+D+names)
            for i in range(240): d=i%8 if i%3 else 0; w.writerow(['H%03d'%(i//3),'HC%03d-1'%i,d]+[-100 if x<d else -113 for x in range(7)]+[i%5+x for x in range(7)]+[health(x<d,i) for x in range(7)])
        t=WC.read_table(path,None,['Days >-105']); cells,info=WC.cell_levels(t,WC.Table(['Cell Name'],[])); return t,cells
    t,cells=file(lambda bad,i:'%d%%'%(70-i%10 if bad else 95),'Health Index'); got=WC.health_columns(t,D); drops=[x['drop'] for x in cells if 'drop' in x]
    ok('Health Index by its title',len(got)==7 and got[0]==D[0]+' (3)' and drops and all(24<x<36 for x in drops) and all(x['days']>=4 for x in cells if 'drop' in x),(got,drops[:5]))
    ok('a cell without a good day is compared with clean ones',any(x['days']==7 and 'drop' in x for x in cells))
    t,cells=file(lambda bad,i:30 if bad else 5,'Health Index'); ok('a high index that is bad',all(x['drop']==25 for x in cells if 'drop' in x) and any('drop' in x for x in cells))
    t,cells=file(lambda bad,i:5,''); ok('of two groups the one in columns 17 to 23',WC.health_columns(t,D)==t.headers[17:24])
    # impact in the Wedges list
    g=cw.page; T.panel.go('cells_interfered_wedge'); pump(.6); ok('no impact column without a Health Index',g.tree.isColumnHidden(3))
    cw.show(); w=cw.window; w.c_weekly.set_path(OUT+'/weekly.csv'); w.c_master.set_path(OUT+'/master.csv'); w.build(); t=time.time()
    while sf.task is not None and time.time()-t<30: pump(.2)
    w.close(); pump(1)
    ok('impact shown',not g.tree.isColumnHidden(3) and len(g.points)==len(g.recs)>0 and all(v>=0 for v in g.points.values()) and max(g.points.values())>0,(len(g.points),len(g.recs),list(g.points.items())[:3]))
    g.tree.sortByColumn(3,Qt.SortOrder.DescendingOrder); v=[g.tree.topLevelItem(i).data(3,0) for i in range(g.tree.topLevelItemCount())]; ok('columns used are named','7 days (12/21/2026 to 12/27/2026), Health Index of 7 days (12/21/2026 (2)' in g.read.text(),g.read.text()); ok('sorted by impact',v==sorted(v,reverse=True) and v[0]>v[-1],v[:5]); shot(T.panel,'impact')
    [T.history.remove(x['week']) for x in T.history.timeline() if x['week']>'2026WK52']; T.show_site(g.tree.topLevelItem(0).text(0)); ok('impact on the card','Impact' in T.card.values['Interfered'].text(),T.card.values['Interfered'].text()); T.card.close_card(); g.tree.sortByColumn(1,Qt.SortOrder.DescendingOrder)
    # close names
    T.panel.go('search_group'); d=sg.page; s,r=data(); d.refresh_groups(); d.group_box.setCurrentIndex(d.group_box.findText(next(k for k,v in d.groups.items() if v.findLayer(s.id()) is not None))); d.refresh_fields(); d.field_box.setCurrentIndex(0)
    def look(text):
        d.text_box.setPlainText(text); d.search(); t=time.time()
        while d.finder.steps is not None and time.time()-t<10: pump(.05)
        pump(.2); return d.close
    x=look('SITE-007, bcf 8; STIE009\nSITE999, SITE010'); ok('close names',x=={'SITE-007':['SITE007'],'bcf 8':['BCF008'],'STIE009':['SITE009']} and d.close_text.isVisible() and len(d.matches)==1,x); shot(T.panel,'close_names')
    d.use_close('1/0'); pump(.5); ok('one click adds the name','BCF008' in d.text_box.toPlainText() and 'SITE-007' in d.text_box.toPlainText() and len(d.matches)==2 and len(d.close)==2,(d.text_box.toPlainText(),d.close))
    d.use_close('all'); pump(.5); ok('all close names at once',len(d.matches)==4 and not d.close and not d.close_text.isVisible() and 'SITE999' in d.status.text(),(d.status.text(),d.close))
    d.exact.setChecked(True); x=look('site_0-11'); d.exact.setChecked(False); ok('close names in an exact search',x=={'site_0-11':['SITE011']},x)
    d.field_box.setCurrentIndex(d.field_box.findText('Site Type')); x=look('SITE-007'); ok('close names stay in the field',not x,x); d.field_box.setCurrentIndex(0); d.clear_all()
    from interference_toolkit.tools.search_group import search_group as SG
    from interference_toolkit.layer_cache import LAYERS as LC
    big=[n.layer() for n in d.layers()]; old=SG.WORTH_WARMING; SG.WORTH_WARMING=1
    def forget(): [LC._entry(l).values.pop('text',None) for l in big]
    d.exact.setChecked(False); forget(); d.text_box.setPlainText('BCF008'); d.typed.stop(); d.search(); slow=list(d.matches)
    forget(); d.text_box.setPlainText(''); d.text_box.setPlainText('BCF008'); pump(1.5); warm=[LC.has(l,'text') for l in big]; d.search()
    ok('sites are read while typing',all(warm) and big and slow and d.matches==slow,(warm,len(slow),len(d.matches)))
    # a search that starts when a part has been read goes on from there
    forget(); [LC.warm(l,'text',SG.read_text) for l in big]
    for l in big: steps=LC._entry(l).started.setdefault('text',SG.read_text(l)); next(steps,None)
    d.search(); ok('a search goes on where the reading was',d.matches==slow and not LC.queue,(len(d.matches),len(slow),len(LC.queue)))
    SG.WORTH_WARMING=old; d.clear_all()
    # day pattern: three saved weeks and a run of the fourth
    sys.path.insert(0,os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(os.environ['T_TEST']))),'experiments')); import four_weeks as W
    cells,src=W.world(13,'town',.8,28,'plain'); names=['2028WK%d'%n for n in (20,21,22,23)]
    def week(n): return [dict(x,outdoor=True,days=int((x['daily'][n*7:n*7+7]>-105).sum()),level=float(W.np.median(x['daily'][n*7:n*7+7])),daily=pack(x['daily'][n*7:n*7+7].tolist())) for x in cells]
    def run(n):
        cs=week(n); T.history.save(names[n],cs); sf.start(lambda:(cs,names[n],True,''),OUT,'p%d'%(time.time()*1000)); t=time.time()
        while sf.task is not None and time.time()-t<60: pump(.1)
        pump(.3); return [x for x in sf.page.found if x['found_by']=='Day pattern']
    x=run(0); ok('one week has no day pattern',not x and 'two weeks or more' in sf.page.read.text(),sf.page.read.text())
    for n in (1,2): T.history.save(names[n],week(n))
    x=run(3); far=[min(F.distance_m(q['place'].y(),q['place'].x(),W.LAT0+b/F.DEG_M,W.LON0+a/W.KX) for a,b in src['xy']) for q in x]
    ok('day pattern finds sources',len(x)>=2 and max(far)<1000 and all(q['rating']=='Fair' for q in x) and '4 saved weeks added %d'%len(x) in sf.page.read.text(),(far,sf.page.read.text())); T.panel.go('source_finder'); pump(.4); shot(T.panel,'day_pattern')
    ok('daily levels are kept for five weeks',len(T.history.daily(names[3]))==0 or len(T.history.daily(names[3]))<=5)
    for n in names: T.history.remove(n)
    ok('removed weeks take their levels along',not T.history.daily(names[3]) and not T.history.impact(names[3]))
def ready_test(T,cw,wm,P):
    """What colleagues can meet: wrong files, a folder that can't be written, a damaged file with the weeks, a small screen."""
    WC=__import__('interference_toolkit.tools.cells_interfered_wedge.core',fromlist=['x']); WL=__import__('interference_toolkit.tools.cells_interfered_wedge.layers',fromlist=['x'])
    cw.show(); w=cw.window; pump(.5); hint=w.minimumSizeHint(); ok('wedge window fits a laptop',hint.width()<=1240 and hint.height()<=640,(hint.width(),hint.height()))
    good=open(OUT+'/weekly.csv',encoding='utf-8').read(); had=w.res; w.res=None
    def put(name,text,enc='utf-8'):
        with open(OUT+'/'+name,'wb') as f: f.write(text if isinstance(text,bytes) else text.encode(enc))
        return OUT+'/'+name
    def run(weekly,master=OUT+'/master.csv'):
        w.c_weekly.set_path(weekly); w.c_master.set_path(master); w.res=None; w.build(); return w.status.text()
    for name,file,want in (('Excel workbook',put('book.csv',b'PK\x03\x04'+bytes(900)),'damaged'),('empty file',put('empty.csv',''),'empty'),
                           ('renamed column',put('renamed.csv',good.replace('CellName_NORFS','My cells')),"no column 'CellName_NORFS'"),('any text',put('text.csv','hello'),'no column')):
        t=run(file); ok('clear message: '+name,want in t and w.res is None and not w.busy,t[:200])
    t=run(OUT+'/master.csv',OUT+'/weekly.csv'); ok('clear message: swapped files','swapped' in t,t[:200]); ok('a long message keeps the window size',w.minimumSizeHint().width()<=1240,w.minimumSizeHint().width())
    a=WC.read_table(OUT+'/weekly.csv',1,['Days >-105']); names=list(a.headers)
    for name,file in (('UTF-16',put('u16.csv',good,'utf-16')),('spaces in a header',put('spaces.csv',good.replace('Days >-105','days  > - 105').replace('CellName_NORFS','Cell Name NORFS')))):
        b=WC.read_table(file,1,['Days >-105','CellName_NORFS']); ok('read anyway: '+name,len(b.rows)==len(a.rows)>0 and b.rows[3].get(b.col('Days >-105'))==a.rows[3].get(a.col('Days >-105'))!=None and b.col('CellName_NORFS') is not None,(len(b.rows),b.headers[:6]))
    b=WC.read_table(OUT+'/weekly.csv',1,['Days >-105'],None,['Days >-105']); ok('only the asked columns are kept',all(len(r)==1 for r in b.rows) and b.headers==names and [r.get('Days >-105') for r in b.rows]==[r.get('Days >-105') for r in a.rows])
    t=WC.read_table(put('only_days.csv','CellName_NORFS,Days >-105\nC1,5\nC2,0\n'),None,['Days >-105']); found,info=WC.cell_levels(t,WC.Table(['Cell Name'],[])); ok('a weekly file with only the number of days',len(found)==2 and info['week']=='' and info['levels']==[],info)
    ok('folder that cannot be written',not WL.cannot_write(OUT) and 'another output folder' in WL.cannot_write(OUT+'/not there'),WL.cannot_write(OUT+'/not there')); w.res=had; w.close()
    h=T.history; bar=T.iface.messageBar()
    with open(h.path,'r+b') as f: n=os.path.getsize(h.path); f.write(bytes(n))       # what a power cut can leave
    T.panel.open('week_memory'); T.week_saved(); t=time.time()
    while h.damaged=='' and os.path.exists(h.path) and time.time()-t<10: pump(.1)
    pump(1); left=[x for x in os.listdir(os.path.dirname(h.path)) if 'damaged' in x]; ok('damaged weeks put aside',len(left)==1 and not h.damaged and not h.timeline() and bar.currentItem() is not None and 'damaged' in bar.currentItem().text(),(left,h.damaged)); shot(T.iface.mainWindow(),'damaged'); bar.clearWidgets()
    wm.import_files([OUT+'/weekly.csv'],OUT+'/master.csv'); t=time.time()
    while wm.task is not None and time.time()-t<30: pump(.1)
    pump(1); ok('weeks can be added again',len(h.timeline())==1 and wm.page.tree.topLevelItemCount()>0 if hasattr(wm.page,'tree') else len(h.timeline())==1,len(h.timeline()))
def review_test(T,sc,P):
    """What the review before sharing found: rows of removed layers, dates, notes, names, choices, headings."""
    from interference_toolkit.tools.site_circles import site_circles as M, paste
    from interference_toolkit.ui import widgets as W
    c=sc.panel; T.panel.go('site_circles'); c.tabs.setCurrentIndex(0); keep_get=QInputDialog.getText; keep_ask=QMessageBox.question; asked=[]
    P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups(); had=[x.currentData() for x in (c.combo,c.src_combo)]
    def layer(name,rows,extra=''):
        l=QgsVectorLayer('Point?crs=EPSG:4326&field=id:integer&field=a:string&field=b:string&field=SITE NAME:string&field=BCF Name:string'+extra,name,'memory')
        for i,(n,b) in enumerate(rows):
            f=QgsFeature(l.fields()); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(123+i*.003,15))); f.setAttributes([i,'','',n,b]); l.dataProvider().addFeatures([f])
        l.updateExtents(); P.addMapLayer(l); return l
    s=layer('review sites',[('REV0','RB0'),('REV1','RB1'),('','RB2')]); r=layer('review sources',[('X%d'%i,'') for i in range(3)])
    c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id())); f=list(s.getFeatures())
    c.date_edit.setDate(QDate(2027,2,1)); day=lambda n:next((M.circle_info(l)[1] for l in M.circle_layers() if M.circle_info(l)[0]==n),None); of=lambda n:next(l for l in M.circle_layers() if M.circle_info(l)[0]==n)
    try:
        QMessageBox.question=staticmethod(lambda *x,**k:(asked.append(x[2]),QMessageBox.StandardButton.No)[1])
        n0=len(M.circle_layers()); c.do_add(s,f[2]); ok('a site without a name gets no circle',len(M.circle_layers())==n0 and 'no name' in c.status.text(),c.status.text())
        T.show_site('RB0'); pump(.3); c.do_add(s,f[0]); pump(.3); ok('the card knows the new circle',T.card.values['Drive test'].text().startswith('02-01-2027') and not T.card.plan_button.isEnabled() and 'already' in T.card.plan_button.toolTip(),T.card.values['Drive test'].text())
        c.date_edit.setDate(QDate(2027,2,2)); c.do_add(s,f[0]); ok('a planned circle moves and says so',day('REV0')=='02-02-2027' and c.status.text().startswith('Moved from 02-01-2027') and not asked,(c.status.text(),asked))
        of('REV0').setCustomProperty('visit_note','gate locked'); c.date_edit.setDate(QDate(2027,2,3)); c.do_add(s,f[0]); ok('a circle with a note asks first',day('REV0')=='02-02-2027' and len(asked)==1 and 'gate locked' in asked[0],asked)
        QMessageBox.question=staticmethod(lambda *x,**k:QMessageBox.StandardButton.Yes); c.do_add(s,f[1]); c.tabs.setCurrentIndex(2); c.refresh_schedule()
        c.selected_circles=lambda:M.circle_layers(); seen=[]
        QInputDialog.getText=staticmethod(lambda *x,**k:(seen.append((x[2],k['text'])),('',False))[1]); c.edit_note(); of('REV1').setCustomProperty('visit_note','gate locked'); c.edit_note()
        ok('different notes are not copied over each other',seen[0][1]=='' and 'different notes' in seen[0][0] and seen[1][1]=='gate locked' and 'different' not in seen[1][0],seen)
        QInputDialog.getText=staticmethod(lambda *x,**k:('soon',True)); c.change_date(); ok('a date that is no date is said','not a date' in c.status.text() and day('REV0')=='02-02-2027',c.status.text())
        QInputDialog.getText=staticmethod(lambda *x,**k:('2027-2-9',True)); c.change_date(); ok('another way to write a date',day('REV0')==day('REV1')=='02-09-2027' and 'Moved 2 circles to 02-09-2027' in c.status.text(),c.status.text())
        T.show_site('RB0'); pump(.3); ok('the card follows the schedule',T.card.values['Drive test'].text().startswith('02-09-2027'),T.card.values['Drive test'].text())
    finally: QInputDialog.getText=keep_get; QMessageBox.question=keep_ask; c.__dict__.pop('selected_circles',None)
    c.do_select(s,f[0]); a=(len(c.site_rows),len(c.src_rows)); shot(T.panel,'review_sites'); ok('vendor column only with vendors',c.site_table.isColumnHidden(c.site_table.columnCount()-2))
    c.tabs.setCurrentIndex(1); P.removeMapLayer(r.id()); flush(); c.f_search.setText('x'); c.f_search.setText(''); c.save_layer(); ok('rows of a removed layer leave the tables',a==(3,3) and not c.src_rows and c.src_table.rowCount()==0 and len(c.site_rows)==3,(a,len(c.src_rows)))
    P.removeMapLayer(s.id()); flush(); c.tabs.setCurrentIndex(0); c.save_layer(); ok('sites too',not c.site_rows and c.site_table.rowCount()==0)
    # a layer that was added again has another id: the project knows it, the settings of this computer do not
    c.refresh_targets(); P.writeEntry('SiteCircles','sites_key',had[0]); QgsSettings().setValue(M.settings_key('sites_key'),'l:gone'); c.restore_choices(); ok('the choice in the project counts when the other layer is gone',c.combo.currentData()==had[0]!='',(c.combo.currentData(),had))
    for box,key in zip((c.combo,c.src_combo),had): box.setCurrentIndex(max(0,box.findData(key)))
    c.setup_box.setCollapsed(True); chosen=M.get_click_layers; M.get_click_layers=lambda:[]; c.btn_add.setChecked(True); M.get_click_layers=chosen; opened=not c.setup_box.isCollapsed() and not c.btn_add.isChecked(); c.btn_add.setChecked(True)
    ok('Setup folds again by itself',opened and c.setup_box.isCollapsed() and c.btn_add.isChecked(),(opened,c.status.text())); c.btn_add.setChecked(False)
    find=lambda t:{'a':1,'b':2}.get(t.strip().lower()); ok('headings of a pasted table are skipped',[x[1] for x in paste.read_list('Site Name\tDate\nA\t01-05-2027\nB\t01-06-2027',find)]==[1,2] and [x[1] for x in paste.read_list('nowhere\nA',find)]==[None,1])
    ok('plurals',[W.counted(1,'circle'),W.counted(0,'circle'),W.counted(1204,'match','matches')]==['1 circle','0 circles','1,204 matches'] and W.readable_on('#c62828').name()=='#ffffff' and W.readable_on('#f9a825').name()!='#ffffff')
    P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups(); T.card.close_card(); pump(.3)
def overdue_test(T,sc,P):
    """Circles whose day has passed without a visit can be moved together."""
    from interference_toolkit.tools.site_circles import site_circles as M
    c=sc.panel; T.panel.go('site_circles'); c.tabs.setCurrentIndex(2); day=lambda n:QDate.currentDate().addDays(n); text=lambda n:written(day(n),M.DATE_FORMAT)
    P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups()
    for i,n in enumerate((-9,-2,-1,0,3)): c.make_circle('LATE%d'%i,QgsPointXY(121+i*.1,17),day(n))
    of=lambda n:next(l for l in M.circle_layers() if M.circle_info(l)[0]==n)
    of('LATE2').setCustomProperty('visit_status','Visited'); c.refresh_schedule(); pump(.3)
    ok('overdue circles are counted',c.overdue_btn.isVisibleTo(c) and c.overdue_btn.text().startswith('2 circles are past') and {M.circle_info(P.mapLayer(x))[0] for x in c.overdue}=={'LATE0','LATE1'},c.overdue_btn.text()); shot(T.panel,'overdue')
    keep=QInputDialog.getText; QInputDialog.getText=staticmethod(lambda *x,**k:('',False)); c.overdue_btn.click(); ok('cancel moves nothing',len(c.overdue)==2 and M.circle_info(of('LATE0'))[1]==text(-9))
    QInputDialog.getText=staticmethod(lambda *x,**k:(text(1),True)); c.overdue_btn.click(); pump(.5); QInputDialog.getText=keep
    ok('overdue circles get the new date',[M.circle_info(of('LATE%d'%i))[1] for i in range(5)]==[text(1),text(1),text(-1),text(0),text(3)] and not c.overdue_btn.isVisibleTo(c),[M.circle_info(l) for l in M.circle_layers()])
def copy_test(T,sc,P):
    """The safety copy brings back circles after a crash, a delete and a damaged file."""
    from interference_toolkit.tools.site_circles import site_circles as M, safety as S
    c=sc.panel; T.panel.go('site_circles'); c.tabs.setCurrentIndex(2); P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups()
    pump(.1); gone={k:v['removed'] for k,v in S.read(S.copy_path()).items() if k.startswith('LATE')}; os.remove(S.copy_path()); c.make_circle('LATE0',QgsPointXY(121,17),QDate.currentDate()); P.removeMapLayers([l.id() for l in M.circle_layers()]); c.refresh_schedule()
    ok('deleted circles are not reported',len(gone)==5 and all(gone.values()) and not c.lost_btn.isVisibleTo(c) and S.read(S.copy_path())['LATE0']['removed']!='',(gone,c.lost_btn.text()))
    of=lambda n:next((l for l in M.circle_layers() if M.circle_info(l)[0]==n),None); day=QDate.currentDate().addDays(2); text=written(day,M.DATE_FORMAT); ask=c.ask_back; sel=c.selected_circles
    for i in range(3): c.make_circle('KEEP%d'%i,QgsPointXY(122+i*.1,17),day,1500)
    P.write(); c.selected_circles=lambda:[of('KEEP0')]; c.set_visit('Visited')
    keep=QInputDialog.getText; QInputDialog.getText=staticmethod(lambda *x,**k:('Booster off',True)); c.edit_note(); QInputDialog.getText=keep; c.selected_circles=sel
    file=P.fileName(); P.setDirty(False); P.read(file); pump(1); c.refresh_schedule()      # QGIS stopped before the project was saved
    ok('closing is not deleting',not any(S.read(S.copy_path())['KEEP%d'%i]['removed'] for i in range(3)) and not c.gone)
    ok('lost visit is reported',of('KEEP0').customProperty('visit_status')!='Visited' and c.lost_btn.isVisibleTo(c) and c.lost_btn.text().startswith('1 circle differs'),c.lost_btn.text()); shot(T.panel,'lost')
    seen=[]
    def tick(names):
        def answer(found):
            d=S.BringBack(found,iface.mainWindow()); seen.append({x[0]:x[2] for x in found}); d.show(); pump(.2); shot(d,'bring_back'); pre=[s for s,_ in d.ticked()]; d.close()
            return [(x[0],x[1]) for x in found if x[0] in (pre if names is None else names)],False
        return answer
    c.ask_back=tick(None); c.lost_btn.click(); pump(.5); q=of('KEEP0')
    ok('visit and note come back',(q.customProperty('visit_status'),q.customProperty('visit_note'))==('Visited','Booster off') and not c.lost_btn.isVisibleTo(c) and 'LATE0' in seen[0] and 'Brought back 1 of 1' in c.status.text(),(seen,c.status.text()))
    P.removeMapLayer(of('KEEP0').id()); c.ask_back=tick(['KEEP0']); c.bring_back(); pump(.5); q=of('KEEP0'); s=M.circle_state(q) if q else {}
    ok('a deleted circle comes back',q is not None and s['visit']=='Visited' and s['note']=='Booster off' and s['date']==text and abs(s['radius']-1500)<=2 and abs(s['lon']-122)<1e-4 and abs(s['lat']-17)<1e-4 and seen[-1]['KEEP0'].startswith('Removed'),s)
    # the file of the circles is damaged while the project is closed
    P.write(); path=M.circles_file(); P.clear(); pump(.5); t=time.time()
    while time.time()-t<150:         # QGIS keeps the file open for a minute, and Windows does not let go of an open file
        try: [os.remove(path+x) for x in ('-wal','-shm') if os.path.exists(path+x)]; break
        except PermissionError: pump(2)
    data=open(path,'rb').read(); open(path,'wb').write(data[:100]+b'\x99'*(len(data)-100))
    from qgis.PyQt.QtWidgets import QPushButton
    def reopen(answer):              # QGIS asks what to do with layers it cannot open
        pressed=[]
        def press():
            w=QApplication.activeModalWidget(); b=[x for x in w.findChildren(QPushButton) if answer in x.text() or isinstance(w,QMessageBox) and w.standardButton(x) in (QMessageBox.StandardButton.Yes,QMessageBox.StandardButton.Ok)] if w else []
            if w and not b and not isinstance(w,QMessageBox): b=w.findChildren(QPushButton)[{'Keep':0,'Remove':1}[answer]:]      # QGIS in another language
            if b: pressed.append(b[0].text()); QTimer.singleShot(0,b[0].click)
        t=QTimer(); t.timeout.connect(press); t.start(200); P.setDirty(False); P.read(file); pump(1); t.stop(); c.refresh_schedule(); pump(.3); return pressed
    p0=reopen('Remove'); ok('removed by QGIS is not deleted',bool(p0) and not M.circle_layers() and c.lost_btn.isVisibleTo(c) and c.lost_btn.text().startswith('3 circles differ'),(p0,c.lost_btn.text()))
    p1=reopen('Keep'); ok('damaged file is reported',len(M.circle_layers())==3 and S.is_damaged(path) and c.lost_btn.isVisibleTo(c) and c.lost_btn.text().startswith('3 circles differ'),(S.is_damaged(path),c.lost_btn.text(),c.status.text()))
    import sqlite3
    def says(text):
        real=S.sqlite3.connect
        def fail(*x,**k): raise sqlite3.OperationalError(text)
        S.sqlite3.connect=fail
        try: return S.is_damaged(path)
        finally: S.sqlite3.connect=real
    ok('busy is not damaged',[says(x) for x in ('disk I/O error','database is locked','unable to open database file')]==[True,False,False])
    c.ask_back=tick(None); c.lost_btn.click(); pump(.5); st=M.circle_states(M.circle_layers())
    ok('circles come back in a new file',set(st[0])=={'KEEP0','KEEP1','KEEP2'} and not st[1] and st[0]['KEEP0']['note']=='Booster off' and M.circles_file()!=path and os.path.exists(M.circles_file()) and not c.lost_btn.isVisibleTo(c),(st,M.circles_file(),c.status.text()))
    of('KEEP1').setCustomProperty('visit_note','from elsewhere'); c.refresh_schedule(); c.ask_back=lambda found:([],True); c.lost_btn.click(); c.refresh_schedule(); ok('the project can stay as it is',not c.lost_btn.isVisibleTo(c) and of('KEEP1').customProperty('visit_note')=='from elsewhere' and S.read(S.copy_path())['KEEP1']['note']=='from elsewhere')
    open(S.copy_path(),'w').write('{half'); c.refresh_schedule(); ok('a damaged copy starts again',set(S.read(S.copy_path()))=={'KEEP0','KEEP1','KEEP2'} and os.path.exists(S.copy_path()+'.damaged')); c.ask_back=ask
def list_test(T,sc,P):
    """A pasted list becomes circles, after a preview."""
    from interference_toolkit.tools.site_circles import site_circles as M, paste as L_
    c=sc.panel; T.panel.go('site_circles'); P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups()
    lyr=QgsVectorLayer('Point?crs=EPSG:4326&field='+M.NAME_FIELD+':string(0)&field=BCF Name:string(0)','pasted sites','memory'); fs=[]
    for i in range(8): f=QgsFeature(lyr.fields()); f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(120.5+i*.05,16+i*.01))); f.setAttributes(['TOWN, NORTH %d'%i if i==2 else 'TOWN %d'%i,'PBCF_%d'%i]); fs.append(f)
    lyr.dataProvider().addFeatures(fs); P.addMapLayer(lyr); c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+lyr.id())); ok('sites layer for the list',M.get_click_layers()==[lyr]); idx=M.site_index(lyr); keys=[k for k in idx.by_bcf if k][:8]; names=[idx.names[idx.by_bcf[k][0]][1] for k in keys]; ok('sites to paste',len(set(names))==8 and all(names),(names,keys))
    c.make_circle(names[0],QgsPointXY(120.5,16),QDate(2027,1,4))
    text='Site Name\tDate\tRemark\n%s\t01/05/2027\tbooster\n%s\t2027-01-06\tx\n%s\t15/31/2027\n%s, %s; NOWHERE\n%s\n%s'%(names[1],keys[2],names[3],names[4],names[5].lower(),names[1],names[0])
    planned=dict(M.circle_info(x) for x in M.circle_layers()); d=L_.PasteList(c.site_finder(),planned,QDate(2027,1,4),M.DATE_FORMAT,iface.mainWindow()); ok('empty list adds nothing',not d.add.isEnabled() and not d.new)
    d.show(); d.box.setPlainText(text); pump(.5); shot(d,'paste'); got=[tuple(d.table.item(i,k).text() for k in range(3)) for i in range(d.table.rowCount())]
    ok('list is read',[(x[0][2],written(x[1],'yyyy-MM-dd')) for x in d.new]==[(names[1],'2027-01-05'),(names[2],'2027-01-06'),(names[4],'2027-01-04'),(names[5],'2027-01-04')],got)
    ok('list says what is wrong',[g[2].split(',')[0] for g in got]==['New circle','New circle','Date not understood','New circle','New circle','Not found','Twice in the list','Has a circle already'] and not d.sum.text() and d.add.text()=='Add 4 circles',(got,d.sum.text()))
    new=d.new; d.close(); ask=c.ask_list; c.ask_list=lambda:new; c.btn_list.click(); pump(.5); c.ask_list=ask; have=dict(M.circle_info(x) for x in M.circle_layers())
    place=M.wgs_point(lyr,M.get_rows(lyr,[idx.by_bcf[keys[2]][0]])[0]); mid=M.circle_state(next(x for x in M.circle_layers() if M.circle_info(x)[0]==names[2]))
    ok('circles from the list',have=={names[0]:'01-04-2027',names[1]:'01-05-2027',names[2]:'01-06-2027',names[4]:'01-04-2027',names[5]:'01-04-2027'} and 'Added 4 of 4' in c.status.text() and c.tabs.currentIndex()==2 and abs(mid['lat']-place.y())<1e-4,(have,c.status.text(),mid))
import shutil
def satellite():
    """A made-up satellite image around the made-up sites."""
    import numpy as np; from osgeo import gdal
    if not os.path.exists(OUT+'/satellite.tif'):
        g=gdal.GetDriverByName('GTiff').Create(OUT+'/satellite.tif',300,300,3); g.SetGeoTransform((120.3,.002,0,16.3,0,-.002)); g.SetProjection(QgsCoordinateReferenceSystem('EPSG:4326').toWkt()); rs=np.random.RandomState(3)
        for i,(lo,hi) in enumerate(((40,80),(70,110),(40,70))): g.GetRasterBand(i+1).WriteArray(rs.randint(lo,hi,(300,300)).astype('uint8'))
        g=None
    return QgsRasterLayer(OUT+'/satellite.tif','My satellite')

def roads_test(T,sc,wp,P,Mo):
    """Play route on the roads of a road file, in Site Circles and on the plan board."""
    import importlib.util; from interference_toolkit.tools.site_circles import site_circles as M
    spec=importlib.util.spec_from_file_location('roads_check',os.path.join(os.path.dirname(os.environ['T_TEST']),'roads_check.py')); RC=importlib.util.module_from_spec(spec); spec.loader.exec_module(RC)
    c=sc.panel; T.panel.go('site_circles'); c.tabs.setCurrentIndex(2); P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups(); day=QDate(2027,3,1)
    def wait():
        t=time.time()
        while (c.drives.task or c.drives.setup) is not None and time.time()-t<60: pump(.05)
    def closed():                                       # Windows does not remove a file that a task still reads
        t=time.time(); pump(.3)
        while (c.drives.held_task or c.drives.held_wanted or c.drives.pair_task or c.drives.wanted) and time.time()-t<60: pump(.05)
    from interference_toolkit.tools.site_circles import drive as DR,roads as RO
    ok('the installed plugin is tested',os.path.normcase(os.path.abspath(os.environ.get('T_HOME') or OUT)) in os.path.normcase(os.path.abspath(DR.__file__)),DR.__file__)
    if os.environ.get('T_ROADS')=='1':                 # the ZIP with roads inside
        ok('the roads came with the plugin',c.drives.ready() and not os.path.exists(DR.PACKED) and RO.check(c.drives.path).get('release','')>'2026',c.drives.path); t=time.time(); r=RO.Roads(c.drives.path); far=r.route([(120.984,14.599),(120.593,16.412)])[0]; r.close(); ok('a real route',far['road'] and 220<far['km']<280,(far['km'],far['hours'],time.time()-t))
        closed(); os.remove(c.drives.path); c.drives.pairs=None; c.drives.wanted.clear(); c.drives.known.clear()
    for i,(x,y) in enumerate(((120.42,16.0),(120.5,16.07),(120.58,16.02))): c.make_circle('DRIVE%d'%i,QgsPointXY(x,y),day,500)
    c.refresh_schedule(); sel=c.selected_circles; c.selected_circles=lambda:M.circle_layers()[:1]
    c.play_route(); e=Mo._item.effects[-1][1]; ok('straight without roads',not c.drives.ready() and all(len(q)==1 and len(q[0][0])==2 for q in e.legs) and 'Add roads' in c.status.text(),c.status.text())
    spot,roads=RC.make(OUT+'/invented.roads'); open(OUT+'/wrong.roads','w').write('x'); ask=QFileDialog.getOpenFileName
    QFileDialog.getOpenFileName=lambda *a:(OUT+'/wrong.roads',''); c.act_roads.trigger(); wait(); ok('a wrong road file is refused',not c.drives.ready() and 'not a road file' in c.status.text(),c.status.text())
    plan=lambda:c.sched_data['plans']['03-01-2027']; hav=lambda:sum(M.hav_km(a['center'],b['center']) for a,b in zip(plan()['ordered'],plan()['ordered'][1:])); ok('km are estimates without roads',abs(plan()['km']-1.3*hav())<.01 and not c.drives.wanted,plan()['km']); guess=plan()['km']
    QFileDialog.getOpenFileName=lambda *a:(OUT+'/invented.roads',''); c.act_roads.trigger(); wait(); ok('roads added',c.drives.ready() and 'are added' in c.status.text(),(c.status.text(),c.drives.path))
    def pairs():
        t=time.time()
        while (c.drives.pair_task is not None or c.drives.wanted) and time.time()-t<20: pump(.05)
    c.selected_circles=sel; c.refresh_schedule(); top=c.tree.topLevelItem(0); top.child(0).setSelected(True); c.status.setText('stay'); pairs()
    ok('km follow the roads',len(c.drives.pairs)==3 and abs(plan()['km']-guess)>.5 and os.path.isfile(c.drives.store) and len(c.selected_circles())==3 and c.status.text()=='stay',(guess,plan()['km'],plan()['hrs'],c.drives.pairs))
    legs3=[c.drives.pairs[k][1] for k in c.drives.pairs]; ok('the quickest order',abs(plan()['hrs']-(sum(legs3)-max(legs3)))<.01,(plan()['hrs'],legs3)); c.selected_circles=lambda:M.circle_layers()[:1]
    c.play_route(); wait(); ok('same km on the board and in Play route',abs(float(c.status.text().split(' km by road')[0].split()[-1])-plan()['km'])<3,(c.status.text(),plan()['km'])); from interference_toolkit.tools.site_circles.drive import Drives; other=Drives(); ok('distances are remembered',other.table([r['center'] for r in plan()['ordered']],False) is not None and not other.wanted)
    ro=RO.Roads(c.drives.path); one=ro.inside([(120.5,16.07,1500)]); two=ro.inside([(120.5,16.07,1500)]*2); none=ro.inside([(119.0,15.0,500)]); big=ro.inside([(120.5,16.05,30000)]); own=sum(q[2] for t_ in ro.ids for q in (ro.load(t_),ro.links[t_][:ro.db.execute('SELECT roads FROM tile WHERE id=?',(t_,)).fetchone()[0]])[1] if q[4]<RO.PUBLIC)/1000; ro.close()
    ok('km of road inside circles',one==two and none==(0.0,0.0) and 0<one[0]<big[0] and abs(big[0]-own)/own<.02,(one,big,own))
    e=Mo._item.effects[-1][1]; line=[q for leg in e.legs for part,road in leg if road for q in part]
    ok('route on the roads',len(e.legs)==2 and len(line)>30 and 'km by road' in c.status.text() and 'OpenStreetMap' in c.status.text() and 'No road' not in c.status.text(),(len(line),c.status.text()))
    box=iface.mapCanvas().extent(); ok('the whole route is on the map',all(box.contains(q) for q in line)); cost=[]; real=e.paint
    def timed(p,s,px): t=time.perf_counter(); real(p,s,px); cost.append(time.perf_counter()-t)
    e.paint=timed; pump(1.2); iface.mainWindow().grab().save(OUT+'/roads1.png'); pump(3); iface.mainWindow().grab().save(OUT+'/roads2.png'); cost.sort(); ok('road route is light to draw',cost and cost[len(cost)//2]<(.05 if os.environ.get('T_HEAP') else .012),(len(cost),cost[len(cost)//2]*1e3 if cost else None))
    c.play_route(); ok('played again at once',c.drives.task is None and 'km by road' in c.status.text())
    c.make_circle('FAR',QgsPointXY(119.9,15.5),day,500); c.refresh_schedule(); c.play_route(); wait(); ok('no road to a stop',"No road found for 1 of 3 parts" in c.status.text() and sum(not r for leg in Mo._item.effects[-1][1].legs for q,r in leg if len(leg)==1)==1,c.status.text()); pump(4); iface.mainWindow().grab().save(OUT+'/roads3.png')
    sat=satellite(); P.addMapLayer(sat,False); P.layerTreeRoot().addLayer(sat); said=[]; c.make_pictures(*c.day_stops(),said.append); t=time.time()
    while not (said and said[-1].startswith(('Copied','No pictures'))) and time.time()-t<30: pump(.05)
    urls=[u.toLocalFile() for u in QApplication.clipboard().mimeData().urls()]; ok('roads on the satellite pictures','Copied 3 pictures' in said[-1] and '1 left out' in said[-1] and 'OpenStreetMap' in c.pictures.credit and len(urls)==3,(said,c.pictures.credit)); shutil.copy(urls[0],OUT+'/day_picture_roads.jpg') if urls else None; P.removeMapLayer(sat.id())
    c.drives.known.clear(); c.play_route(); c.play_route(); wait(); ok('pressed twice',len(Mo._item.effects)==1 and 'km by road' in c.status.text(),c.status.text())
    b=wp.board; b.show(); b.monday=day; b.refresh(); pump(.5); t=time.time()
    while (c.drives.held_task is not None or c.drives.held_wanted) and time.time()-t<20: pump(.05)
    pump(.3); ok('the board says how much road is inside','km inside' in b.heads[1].text() and 'public road' in b.heads[1].toolTip(),(b.heads[1].text(),b.heads[1].toolTip())); shot(b,'road_km')
    b.show_day('2027-03-01'); wait(); ok('the board follows the roads','km by road' in b.status.text(),b.status.text()); b.hide()
    closed(); open(c.drives.path,'r+b').truncate(9000); c.drives.known.clear(); c.play_route(); wait(); ok('damaged roads fall back',Mo._item.effects and 'Straight lines' in c.status.text(),c.status.text())
    os.makedirs(os.path.dirname(DR.PACKED),exist_ok=True)
    closed()
    if c.drives.ready(): os.remove(c.drives.path)
    def packed(release): RC.make_packed(DR.PACKED,roads,release); c.drives.settle(); was=c.drives.setup is not None; wait(); return was,RO.check(c.drives.path).get('release'),os.path.exists(DR.PACKED)
    got=[packed(x) for x in ('2026-12','2026-11','2027-01')]; ok('packed roads move in, and only newer ones',got==[(True,'2026-12',False),(False,'2026-12',False),(True,'2027-01',False)],got)
    c.play_route(); wait(); ok('route on the packed roads','km by road' in c.status.text(),c.status.text())
    open(DR.PACKED,'w').write('x'); c.drives.settle(); wait(); ok('bad packed roads are left alone',RO.check(c.drives.path)['release']=='2027-01'); os.remove(DR.PACKED)
    closed(); os.remove(c.drives.path); c.selected_circles=sel; QFileDialog.getOpenFileName=ask; Mo.stop(); P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups()
def route_test(T,sc,P):
    """The road route of a day, and visited circles on the map."""
    from interference_toolkit.tools.site_circles import site_circles as M
    c=sc.panel; T.panel.go('site_circles'); c.tabs.setCurrentIndex(2); P.removeMapLayers([l.id() for l in M.circle_layers()]); M.cleanup_groups(); day=QDate(2027,2,1)
    for i in (2,0,1): c.make_circle('ROAD%d'%i,QgsPointXY(120.5+i*.1,-16),day,500)
    c.refresh_schedule(); sel=c.selected_circles; c.selected_circles=lambda:M.circle_layers()[:1]; opened=[]; real=M.QDesktopServices.openUrl; M.QDesktopServices.openUrl=lambda u:opened.append(bytes(u.toEncoded()).decode())
    c.open_maps(); c.copy_maps(); M.QDesktopServices.openUrl=real; link=QApplication.clipboard().text()
    from urllib.parse import urlsplit,parse_qs
    q={k:v[0] for k,v in parse_qs(urlsplit(link).query).items()}; lon=lambda t:round(float(t.split(',')[1]),3)
    ok('road route in Google Maps',opened==[link] and '|' not in link and set(q)=={'api','origin','destination','waypoints','travelmode'} and lon(q['waypoints'])==120.6 and {lon(q['origin']),lon(q['destination'])}=={120.5,120.7} and q['origin'].startswith('-16.0') and '3 circles in' in c.status.text(),(opened,c.status.text()))
    many=M.maps_link([QgsPointXY(120+i*.1,16) for i in range(14)]); one=M.maps_link([QgsPointXY(120,16)]); ok('long and short routes',many.count('%7C')==8 and len(many)<2048 and 'origin' not in one and 'destination=16.000000%2C120.000000' in one,(many,one))
    lay=M.circle_layers()[0]; pen=lambda:lay.renderer().symbol().symbolLayer(0).strokeStyle(); a=pen(); c.selected_circles=lambda:[lay]; c.set_visit('Visited'); b=pen(); c.set_visit('Ongoing'); d=pen()
    lay.renderer().symbol().symbolLayer(0).setStrokeStyle(Qt.PenStyle.DotLine); c.set_visit('Visited'); e=pen(); lay.renderer().symbol().symbolLayer(0).setStrokeStyle(Qt.PenStyle.SolidLine); c.refresh_schedule(); f=pen(); c.selected_circles=sel
    S_=Qt.PenStyle; ok('visited circles are dashed',(a,b,d,e,f)==(S_.SolidLine,S_.DashLine,S_.SolidLine,S_.DotLine,S_.DashLine),(a,b,d,e,f)); M.zoom_to_layers(M.circle_layers()); pump(1.5); shot(iface.mainWindow(),'dashed')
def weekday_test(T,sc,P):
    """On which weekdays a site is bad, and what the plan does with it."""
    import datetime as dt,tempfile
    from interference_toolkit import history as HI
    from interference_toolkit.tools.week_plan import planner as PL
    h=HI.History(tempfile.mkdtemp()+'/h.sqlite'); sunday=lambda w:[dt.date.fromisocalendar(2026,w,7)-dt.timedelta(days=7-i) for i in range(7)]      # Sunday to Saturday
    def cs(quiet,n=2): return [dict(cell='c%s%d'%(b,i),bcf=b,days=7-len(q),level=-90.,lat=1.,lon=2.,coverage='outdoor',daily=HI.pack([-112. if d.weekday() in q else -90. for d in sunday(50)])) for b,q in quiet.items() for i in range(n)]
    h.save('2026WK50',cs({'A':(6,2),'B':()}),sunday(50)); h.save('2026WK51',cs({'A':(6,2,3),'B':(),'CLEAN':(0,1,2,3,4)}),sunday(51)); got=h.weekdays(['a','B','CLEAN','NONE'])
    ok('weekdays of a site',set(got)=={'a','b'} and got['a']==([1,1,0,.5,1,1,0],2) and HI.weekday_text(*got['a'])=='Quiet on Wed, Sun (2 weeks)' and HI.weekday_text(*got['b'])=='Bad on every day (2 weeks)' and HI.weekday_text((),0)=='',got)
    h.save('2026WK52',cs({'A':()}),()); ok('no dates, no weekdays',h.weekdays(['A'])['a'][1]==2); ok('weekdays go with their week',h.remove('2026WK51')>0 and h.weekdays(['A'])['a'][1]==1); [h.save('2027WK%02d'%w,cs({'A':(0,)}),sunday(50)) for w in range(1,8)]; ok('only the newest weeks count',h.weekdays(['A'])['a']==([0,1,1,1,1,1,1],4),h.weekdays(['A']))
    week=['2026-12-%d'%d for d in range(28,32)]+['2027-01-01']; site=lambda n,s,q:dict(name=n,score=s,at=(16,120),weekdays=[0. if i in q else 1. for i in range(7)] if q is not None else None)
    plan=PL.spread([site('a',9,(0,1)),site('b',8,(0,1,2,3)),site('c',1,None),site('d',5,(0,1,2,3,4))],{d:[] for d in week},lambda x:len(x)<=1); ok('plan waits for a good day',[[c['name'] for c in plan[d]] for d in week]==[['d'],['c'],['a'],[],['b']],{d:[c['name'] for c in v] for d,v in plan.items()})
    full=PL.spread([site('a',9,(0,)),site('b',8,(0,))],{d:[] for d in week[:2]},lambda x:len(x)<=1); ok('a quiet day is better than none',[[c['name'] for c in full[d]] for d in week[:2]]==[['b'],['a']],full)
    weeks=T.history.timeline(); r=max(weeks[-1]['rows'],key=lambda r:r['bad']); T.show_site(r['name']); pump(.3); ok('weekdays on the site card',T.card.values['Weekdays'].isVisibleTo(T.card) and 'week' in T.card.values['Weekdays'].text(),(r['name'],T.card.values['Weekdays'].text(),T.card.values['Weekdays'].toolTip())); shot(T.panel,'weekdays')
    runs=[{x['name']:x['run'] for x in w['rows']} for w in weeks]; ok('weeks in a row',all((x['run']>0)==(x['bad']>0) and (x['state']!='Still' or x['run']>1) and (x['state'] not in ('New','Came back','First week') or x['run']==1) for w in weeks for x in w['rows']),runs)
    T.panel.open('week_memory'); pump(.8); p=T.tool('week_memory').page; ok('column In a row',p.tree.headerItem().text(5)=='In a row' and p.tree.topLevelItemCount()>0 and all(p.tree.topLevelItem(i).text(5) for i in range(p.tree.topLevelItemCount()))); shot(T.panel,'in_a_row')
    b=T.tool('week_plan').board; T.tool('week_plan').open(); pump(1); card=next((x for x in b.cards.values() if x['draft']),None); day=b.columns[1].day
    if card: b.weekdays[card['bcf']]=[0.,1.,1.,1.,1.,0.,0.]; b.drafts[card['id']]=day; b.refresh(); pump(.4); c=b.cards[card['id']]; ok('quiet day is marked',c['warn']=='quiet on Mon' and 'better chance' in b.columns[1].item(0).toolTip(),(c['warn'],c['weekdays'])); shot(b,'quiet_day'); b.clear()
    else: ok('quiet day is marked',False,'no suggestion on the board')
    b.hide()
def again_test(T,sc,P):
    """After a visit: every later week counts, a second visit keeps the first, and visited circles that are still bad come back."""
    import datetime as dt
    from interference_toolkit.history import proof
    from interference_toolkit.tools.site_circles import site_circles as M
    from interference_toolkit.tools.week_memory import visits as V
    from interference_toolkit.tools.week_plan import planner as PL
    from interference_toolkit import weeks as WE
    wk=lambda days:{'sites':{'a'},'cells':{'c%d'%i:('a',d,-90.) for i,d in enumerate(days) if d}}; B,C=(7,6),(1,0)
    look=lambda *w,**k:proof({'2026WK%02d'%(40+i):wk(x) for i,x in enumerate(w) if x},'2026WK41',**k); say=lambda r:V.since(r['results'])
    r=[look(B,None,C,C,B),look(B,None,B,B,C),look(B,None,B,B),look(B,None,C,C),look(B,B,(7,0),C,last_week='2026WK43')]
    ok('each week after the visit counts',[x['verdict'] for x in r]==['Came back','Cleared','Not yet','Cleared','Waiting'] and '2026WK42 to 2026WK43' in say(r[0]) and 'Clean for 1 saved week so far' in say(r[1]) and 'first 2 weeks' in say(r[1]) and say(r[2])=='' and '2 saved weeks in a row' in say(r[3]) and say(r[4])=='',[(x['verdict'],say(x)) for x in r])
    s=lambda la,lo,n,r=1500:dict(at=(la,lo),score=float(n),radius=r,name=n); G=PL.Ground([s(16,120,6),s(16.2,120,5),s(16.21,120,4),s(16.4,120,3)]); got=lambda *a:[(c['name'],c['score'],c['covers']) for c in G.shortlist(*a)]
    ok('the circle with the most cells comes first',got([],9)==[(5,9.,2),(6,6.,1),(3,3.,1)] and got([(16.2,120,1.5)],9)==[(6,6.,1),(3,3.,1)],got([],9))
    P.clear(); P.write(OUT+'/again.qgz'); M.new_circles_file(); s_,r_=data(); c=sc.panel; c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s_.id())); T.panel.go('site_circles'); c.tabs.setCurrentIndex(2); b=T.tool('week_plan').board; T.tool('week_plan').open(); pump(1.2); b.refresh(); pump(.3)
    today=QDate.currentDate(); monday=QDate(WE.first_day(b.week_used)); before=monday.addDays(-14); card=next(x for x in b.cards.values() if x['draft'] and x['bcf']); name=card['name']; L('board',b.week_used,name,card['text'])
    one=lambda:next(l for l in M.circle_layers() if M.circle_info(l)[0]==name)
    c.make_circle(name,card['center'],before,1500); one().setCustomProperty('visit_status','Visited'); one().setCustomProperty('visit_logged',written(before,M.DATE_FORMAT)); one().setCustomProperty('visit_note','first')
    b.stale=True; b.refresh(); pump(.4); i='again:'+name; x=b.cards.get(i); waiting=lambda:[b.columns[0].item(k).data(Qt.ItemDataRole.UserRole) for k in range(b.columns[0].count())]
    ok('a visited circle that is still bad comes back',x is not None and i in waiting() and 'draft:'+name not in b.cards and x['warn']=='visited '+QLocale(QLocale.Language.English).toString(before,'d MMM') and 'keeps the earlier' in b.columns[0].item(waiting().index(i)).toolTip() and x['radius']==1500 and 'In orange' in b.status.text(),(x and (x['warn'],x['text'],x['radius']),b.status.text())); shot(b,'again')
    b.monday=today.addDays(8-today.dayOfWeek()); b.refresh(); b.fill_week(); pump(.3); ok('Fill the week leaves it',i not in b.drafts and i in waiting()); b.clear()
    b.move([i],b.columns[1].day); pump(.2); b.save(); pump(1); was=M.earlier_visits(one()); ok('a new visit keeps the first',one().customProperty('visit_status')=='Planned' and not one().customProperty('visit_note') and [v['note'] for v in was]==['first'] and was[0]['date']==written(before,M.DATE_FORMAT) and M.day_key(M.circle_info(one())[1])==b.columns[1].day and i not in b.cards and not b.drafts,(was,b.status.text()))
    c.make_circle('SITE004',QgsPointXY(120.58,16),today,500); x4=next(l for l in M.circle_layers() if M.circle_info(l)[0]=='SITE004'); x4.setCustomProperty('visits_before','[{"date": "12-01-2026"}]'); ok('the site card tells of it','Visited before on 12-01-2026' in sc.site_info('BCF004')['plan'],sc.site_info('BCF004')['plan']); P.removeMapLayer(x4.id())
    ok('Proof of fix still has it',[(v['name'],v['note'],v['until']) for v in V.visited() if v['name']==name]==[(name,'first','')],V.visited())
    # the safety copy
    st=M.circle_state(one()); ok('safety copy has the earlier visit','first' in st['earlier'] and not [d for d in M.safety.differences(*M.circle_states(M.circle_layers())) if d[0]==name and d[3]])
    # marking keeps the selection, a second click keeps the day, and a corrected date counts for the mark too
    c.refresh_schedule(); T.panel.go('site_circles'); it=M.QTreeWidgetItemIterator(c.tree)
    while it.value():
        if M.tree_tag(it.value())=='c|'+one().id(): it.value().setSelected(True)
        it+=1
    c.set_visit('Visited'); ok('marking keeps the selection',[M.circle_info(l)[0] for l in c.selected_circles()]==[name],c.status.text())
    one().setCustomProperty('visit_logged',written(before,M.DATE_FORMAT)); c.set_visit('Visited'); ok('marked twice, the first day counts',one().customProperty('visit_logged')==written(before,M.DATE_FORMAT))
    c.move_circles([one()],today); ok('a date up to today corrects the visit',one().customProperty('visit_status')=='Visited' and one().customProperty('visit_logged')==written(today,M.DATE_FORMAT) and len(M.earlier_visits(one()))==1)
    v=[x for x in V.visited() if x['name']==name]; ok('both visits in Proof of fix',[x['until'] for x in v]==['',V.week_key(today)] and [x['note'] for x in v]==['','first'],[(x['date'],x['until']) for x in v])
    # a whole day to the future: visited circles stay
    c.make_circle('OTHER',QgsPointXY(121.5,17),today,500); get=M.QInputDialog.getText; far=today.addDays(9); M.QInputDialog.getText=staticmethod(lambda *a,**k:(written(far,M.DATE_FORMAT),True)); day=lambda n:next(M.circle_info(l)[1] for l in M.circle_layers() if M.circle_info(l)[0]==n)
    c.ask_date(M.circle_layers()); ok('visited circles stay on their day',day(name)==written(today,M.DATE_FORMAT) and day('OTHER')==written(far,M.DATE_FORMAT) and '1 visited circle stayed' in c.status.text(),c.status.text())
    c.ask_date([one()]); ok('or get another visit when chosen',day(name)==written(far,M.DATE_FORMAT) and len(M.earlier_visits(one()))==2 and 'another visit' in c.status.text(),c.status.text()); M.QInputDialog.getText=get
    T.panel.open('week_memory'); p=T.tool('week_memory').page; p.tabs.setCurrentIndex(1); pump(.8); ok('proof page with earlier visits',len([x for x in p.cases if x['name']==name])==2,[(x['date'],x['verdict'],V.explain(x)) for x in p.cases]); shot(T.panel,'proof_again'); p.tabs.setCurrentIndex(0)
    # a circle that was missed comes back too, and gets the first days
    late=today.addDays(-3); free=next(x for k,x in b.cards.items() if k.startswith('draft:')) if any(k.startswith('draft:') for k in b.cards) else None
    c.make_circle('LATE',QgsPointXY(121.9,17.5),late,700); m='missed:LATE'; b.stale=True; b.monday=today.addDays(8-today.dayOfWeek()); T.tool('week_plan').open(); b.refresh(); pump(.6)
    ok('a missed circle is on top',waiting()[:1]==[m] and b.cards[m]['warn'].startswith('missed') and b.cards[m]['radius']==700 and 'not marked Visited' in b.status.text(),(waiting()[:3],b.status.text())); shot(b,'missed')
    b.fill_week(); pump(.3); ok('Fill the week gives it a day',m in b.drafts,b.drafts); b.save(); pump(.8); lay=[l for l in M.circle_layers() if M.circle_info(l)[0]=='LATE']; ok('and saving moves it',len(lay)==1 and M.circle_info(lay[0])[1]!=written(late,M.DATE_FORMAT) and M.circle_state(lay[0])['radius']==700 and m not in b.cards and m not in b.drafts,[M.circle_info(l) for l in lay])
    # the board after some days, and a plan that can't be saved
    b.monday=before; b.opened=today.addDays(-3); b.hide(); pump(.2); T.tool('week_plan').open(); pump(.8); ok('the board opens at the week of today',b.monday>=today.addDays(-6),b.monday.toString())
    i=next((k for k,x in b.cards.items() if k.startswith('draft:')),None)
    if i:
        b.drafts[i]=b.columns[1].day; b.refresh(); keep=c.make_circle; c.make_circle=lambda *a:False; b.save(); c.make_circle=keep; ok('a plan that fails says so',b.status.text().startswith('Not everything') and i in b.drafts,b.status.text())
    b.clear(); b.hide()
    # wedges of an older run step back
    from interference_toolkit.tools.cells_interfered_wedge import layers as WL
    P.clear(); P.write(OUT+'/after.qgz'); M.new_circles_file(); mk=lambda n,st:(lambda l:(l.setCustomProperty(WL.TAG,'1'),l.setCustomProperty(WL.STAMP,st),P.addMapLayer(l),l)[-1])(QgsVectorLayer('Point?crs=EPSG:4326',n,'memory')); a=mk(WL.WEDGE_LAYER,'s1'); a.setCustomProperty(WL.WEEK,'2026WK51'); t2=mk(WL.TABLE_LAYER,'s1'); own=mk('Kept by me','s0'); root=P.layerTreeRoot(); WL.put_aside(P,root); on=lambda l:root.findLayer(l.id()).itemVisibilityChecked()
    ok('older wedges are switched off and named',(a.name(),t2.name(),own.name())==('2026WK51_Interfered Cells (Outdoor), older','2026WK51_Interfered Cells, older','Kept by me') and (on(a),on(t2),on(own))==(False,False,True),(a.name(),t2.name()))
    wedge_update_test(P,WL)
def wedge_update_test(P,WL):
    """A new run goes into the layer that is there."""
    from qgis.core import QgsFeature, QgsGeometry, QgsPointXY
    from interference_toolkit.territory import CODES, FIELD, Area
    from interference_toolkit.layer_cache import LAYERS
    P.clear(); root=P.layerTreeRoot()
    def run(stamp,n,code='T1',table=False,saved=True,week=''):
        out={'table_layer':None,'week':week}
        for key,uri,name in (('wedge_layer',WL.WEDGE_URI,WL.WEDGE_LAYER),)+((('table_layer','none?field=a:string&field=%s:string'%FIELD,WL.TABLE_LAYER),) if table else ()):
            m=QgsVectorLayer(uri,name,'memory'); fs=[]
            for i in range(n):
                f=QgsFeature(m.fields()); f[FIELD]=' %s '%code; fs.append(f)
                if key=='wedge_layer': f.setGeometry(QgsGeometry.fromPointXY(QgsPointXY(120+i/100,16)).buffer(.001,4))
            m.dataProvider().addFeatures(fs)
            if saved: path='%s/up_%s_%s.gpkg'%(OUT,stamp,key); WL._write_gpkg(m,path,'x',True,lambda:None); m=QgsVectorLayer(path+'|layername=x',name,'ogr')
            out[key]=m
        return WL.add_to_map(out,{},stamp,[Area(code,'','','')]),out
    old=lambda:sorted(l.name() for l in P.mapLayers().values()); node=lambda l:root.findLayer(l.id())
    a,o=run('s1',3); ok('the first run is a new layer',not o['renewed'] and len(P.mapLayers())==1); count=lambda l:LAYERS.get(l,'rows',lambda x:(yield) or sum(1 for _ in x.getFeatures())); ok('rows of the first run',count(a)==3)
    a.renderer().symbol().setColor(QColor('#123456')); top=QgsVectorLayer('Point?crs=EPSG:4326','on top','memory'); P.addMapLayer(top); a.setCustomProperty(WL.WEEK,'2026WK51'); a.selectAll(); a.setSubsetString('"%s" LIKE \'%% T1 %%\''%FIELD); node(a).setItemVisibilityChecked(False); P.setDirty(False)
    b,o=run('s2',5,'T2'); ok('the next run is the same layer',b is a and o['renewed'] and len(P.mapLayers())==2 and count(a)==5 and a.selectedFeatureCount()==0,(old(),count(a)))
    ok('its look and place stay',a.renderer().symbol().color().name()=='#123456' and [n.layerId() for n in root.findLayers()]==[top.id(),a.id()] and a.name()==WL.WEDGE_LAYER and node(a).isVisible())
    ok('what belongs to the old run is gone',not a.subsetString() and not a.customProperty(WL.WEEK) and a.customProperty(CODES)=='T2' and P.isDirty(),a.subsetString())
    ok('the cache watches the new file',LAYERS._entry(a).path.endswith('up_s2_wedge_layer.gpkg'),LAYERS._entry(a).path)
    a.setSubsetString('"fid" < 3'); c,o=run('s3',4,table=True); ok('a filter by hand stays, and a table can join',c is a and a.subsetString()=='"fid" < 3' and a.name()==WL.WEDGE_LAYER and node(a).isVisible() and WL.TABLE_LAYER in old(),(a.subsetString(),old())); a.setSubsetString('')
    a.setCustomProperty(WL.WEEK,'2026WK52'); run('s4',2); ok('a table without a new one steps back','2026WK52_Interfered Cells, older' in old() and count(a)==2,old())
    a.setName('Kept'); d,o=run('s5',6); ok('a renamed layer is kept',d is not a and count(a)==2 and count(d)==6 and {'Kept',WL.WEDGE_LAYER}<=set(old()),old())
    bad=QgsVectorLayer('/nowhere.gpkg|layername=x','x','ogr'); ok('a file that does not open changes nothing',not WL.renew(d,bad) and d.isValid() and count(d)==6)
    d.startEditing(); e,o=run('s6',1); ok('a layer that is edited is left alone',e is not d and count(d)==6 and d.name()!=WL.WEDGE_LAYER,old()); d.rollBack()
    g,o=run('s7',2,saved=False); ok('without a file it is a new layer',g is not e and count(g)==2 and count(e)==1,old()); h,o=run('s8',3); ok('and the next run updates it',h is g and g.providerType()=='ogr' and count(g)==3)
    n=WL.remove_older(); ok('only the older layers go',n==3 and old()==sorted(['Kept',WL.WEDGE_LAYER,'on top']),(n,old()))
    # the week in the names
    old=lambda:sorted(l.name() for l in P.mapLayers().values() if l.customProperty(WL.TAG)=='1' or l.name()=='on top')      # opening a project also brings the points of Weeks
    wk='2026WK52_'+WL.WEDGE_LAYER; h2,o=run('s9',3,table=True,week='2026WK52'); ok('a layer with the old name gets the week',h2 is g and {wk,'2026WK52_'+WL.TABLE_LAYER}<=set(old()),old())
    P.write(OUT+'/names.qgz'); P.read(OUT+'/names.qgz'); i,o=run('t1',4,table=True,week='2026WK53'); ok('the next week renames the same layers, also after opening the project',o['renewed'] and len(old())==4 and {'2026WK53_'+WL.WEDGE_LAYER,'2026WK53_'+WL.TABLE_LAYER}<=set(old()),old())
    i.setName(wk); j,o=run('t2',2,week='2026WK53'); ok('a week typed by hand is kept',j is not i and wk in old() and count(i)==4 and '2026WK53_Interfered Cells, older' in old(),old())
    n=WL.remove_older(); ok('a typed name is not an older layer',n==1 and old()==sorted(['Kept','on top',wk,'2026WK53_'+WL.WEDGE_LAYER]),(n,old()))
    P.clear()
def limit_test(T,sc,P):
    """Never more than 5 sites on a day, whichever way they come."""
    from interference_toolkit.tools.site_circles import site_circles as M, days as D
    c=sc.panel; today=QDate.currentDate(); P.clear(); P.write(OUT+'/limit.qgz'); s_,r_=data(); P.write(OUT+'/limit.qgz'); M.new_circles_file(); c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s_.id())); c.src_combo.setCurrentIndex(0)
    mon=today.addDays(15-today.dayOfWeek()); sat=mon.addDays(5); iso=lambda d:written(d,'yyyy-MM-dd'); many=lambda:count_days(M); on=lambda d:many().get(iso(d),0); lay=lambda n:next(l for l in M.circle_layers() if M.circle_info(l)[0]==n)
    ok('after the last working day comes Monday',D.next_with_room({iso(sat):35},sat)==mon.addDays(7) and D.next_with_room({},today.addDays(-30))>=today and [(iso(d),len(x)) for d,x in D.share_out(range(13),sat,{iso(sat):21})]==[(iso(sat),2),(iso(mon.addDays(7)),5),(iso(mon.addDays(8)),5),(iso(mon.addDays(9)),1)])
    feats=list(s_.getFeatures()); asked=[]; answer=[M.QMessageBox.StandardButton.No]; keep=M.QMessageBox.question; M.QMessageBox.question=staticmethod(lambda *a,**k:(asked.append(a[2]),answer[0])[1]); get=M.QInputDialog.getText
    try:
        for i in range(5): c.make_circle('FULL%d'%i,QgsPointXY(122+i*.1,17),mon,500)
        c.date_edit.setDate(mon); c.do_add(s_,feats[0]); no=(on(mon),len(asked),len(M.circle_layers())); answer[0]=M.QMessageBox.StandardButton.Yes; c.do_add(s_,feats[0])
        ok('a sixth site is offered the next day',no==(5,1,5) and 'is full' in asked[0] and on(mon)==5 and on(mon.addDays(1))==1 and c.date_edit.date()==mon.addDays(1),(no,asked,many()))
        c.date_edit.setDate(mon); del asked[:]; c.make_circle('FULL0',QgsPointXY(122,17),mon,600); ok('a site that is there already is no sixth',on(mon)==5)
        M.QInputDialog.getText=staticmethod(lambda *a,**k:(written(mon,M.DATE_FORMAT),True)); c.ask_date([lay(M.name_of(feats[0]))]); ok('change date',on(mon)==5 and on(mon.addDays(1))==1 and len(asked)==1 and 'is full' in asked[0],(asked,many()))
        old=today.addDays(-20); [c.make_circle('PAST%d'%i,QgsPointXY(123+i*.1,17),old,500) for i in range(5)]; v=lay(M.name_of(feats[0])); v.setCustomProperty('visit_status','Visited'); M.QInputDialog.getText=staticmethod(lambda *a,**k:(written(old,M.DATE_FORMAT),True)); del asked[:]; c.ask_date([v]); ok('the real day of a visit can always be written down',on(old)==6 and not asked,(asked,many()))
        n=many(); c.refresh_schedule(); ok('a day that had more stays and is marked',c.sched_data['plans'][written(old,M.DATE_FORMAT)]['flags']==['6 trackings'] and many()==n)
        M.QInputDialog.getText=staticmethod(lambda *a,**k:(written(mon.addDays(2),M.DATE_FORMAT),True)); c.ask_date([lay('PAST%d'%i) for i in range(5)]+[lay('FULL0'),lay('FULL1')]); ok('many circles go over several days',on(mon.addDays(2))==5 and on(mon.addDays(3))==2 and '2 days' in c.status.text(),(asked,many(),c.status.text()))
        # the pasted list
        text=written(mon,M.DATE_FORMAT); d=M.paste.PasteList(c.site_finder(),{'A%d'%i:text for i in range(3)},mon,M.DATE_FORMAT); N=[M.name_of(f) for f in feats[1:9]]
        d.box.setPlainText('\n'.join(N[:4]+[x+'\t'+text for x in N[4:7]])); d.preview(); got={}; [got.setdefault(iso(q),[]).append(x[2]) for x,q in d.new]
        ok('pasted list',got=={iso(mon):N[4:6],iso(mon.addDays(1)):N[:4]} and 'Not added' in d.table.item(6,2).text() and '1 of the sites is on a full day or a day off' in d.sum.text(),(got,d.sum.text(),[d.table.item(i,2).text() for i in range(7)])); shot(d,'paste_full'); d.close()
        # the board
        b=T.tool('week_plan').board; T.tool('week_plan').open(); b.monday=mon; b.stale=True; b.refresh(); pump(1); day=iso(mon); there=on(mon); ids=[k for k in b.cards if k.startswith('draft:')][:7]
        b.move(ids,day); pump(.2); ok('dropping seven cards',there==3 and len(ids)>2 and len(b.stops[day])==5 and len(b.drafts)==2 and 'is full' in b.status.text() and 'has room' in b.status.text(),(there,len(ids),b.drafts,b.status.text())); shot(b,'full_day')
        other=[lay('PAST0').id()]; b.move(other,day); pump(.2); ok('a saved circle stays too',on(mon)==3 and 'is full' in b.status.text(),(many(),b.status.text()))
        [c.make_circle('LATER%d'%i,QgsPointXY(124+i*.1,17),mon,500) for i in range(2)]; b.stale=True; b.refresh(); ok('suggestions leave a day that got full',not b.drafts and len(b.stops[day])==5 and '2 suggestions went back' in b.status.text(),(b.drafts,b.status.text()))
        b.fill_week(); pump(.3); b.save(); pump(.6); ok('fill and save keep to it',max(n for x,n in many().items() if x>=day)==5,many()); b.clear(); b.hide()
    finally: M.QMessageBox.question=keep; M.QInputDialog.getText=get
    c.date_edit.setDate(today)
def next_test(T,sc,cw,wm,P):
    """The line with the next step, suggestions that outlive QGIS, one question for many circles, and the note after an update."""
    from interference_toolkit import plugin as PG
    from interference_toolkit.ui import next_step as N
    from interference_toolkit.tools.site_circles import site_circles as M
    from qgis.core import QgsSettings
    d=lambda day:QDate(2026,3,day); wed=d(4); go=lambda *a:N.choose(*a)[:2]          # 4 March 2026 is a Wednesday, 2026WK10
    r=[go(wed,'',[]),go(wed,'2026WK09',[(wed,'Planned'),(d(2),'Planned')]),go(wed,'2026WK09',[(d(2),'Planned')]),go(wed,'2026WK08',[]),go(wed,'2026WK09',[]),go(wed,'2026WK09',[(d(6),'Planned'),(d(3),'Visited')]),go(wed,'2026WK09',[(d(3),'Visited')]),go(d(8),'2026WK09',[(d(3),'Visited')]),go(wed,'2026WK09',[(wed.addDays(-60),'Planned'),(d(3),'Visited')])]
    ok('next step of the week',[x[1] for x in r]==['wedges','schedule','schedule','wedges','board','schedule','proof','board','proof'] and '1 stop' in r[1][0] and r[2][0].startswith('1 circle to mark') and '2026WK08' in r[3][0] and '2026WK10' in r[4][0] and 'Fri 6 Mar' in r[5][0] and '2026WK11' in r[7][0],r)
    ok('week numbers around New Year',[N.week_name(QDate(*x)) for x in ((2026,12,31),(2027,1,1),(2027,1,4),(2024,12,30))]==['2027WK01','2027WK01','2027WK02','2025WK01'])
    r=[N.choose(wed,'2026WK08',x,True)[:2] for x in ([],[(d(6),'Planned')],[(wed,'Planned')])]; ok('after a run of an older week it goes on',[x[1] for x in r]==['board','schedule','schedule'] and not any('WK08' in x[0] for x in r),r)
    # a real run: last week's file is not there yet, so the newest one is two weeks old
    import datetime
    P.clear(); pump(.5); had,note=T.history.path,QgsSettings().value(N.RUN); T.history.path=OUT+'/next_weeks.sqlite'; n=T.next_step; T.panel.open('search_group'); now=datetime.date.today(); monday=now-datetime.timedelta(now.weekday()); sf=T.tool('source_finder'); N_=lambda back:N.week_name(QDate(monday-datetime.timedelta(7*back)))
    def run(back):
        f=weekly_file('next%d.csv'%back,[(monday-datetime.timedelta(7*back-x)).strftime('%m/%d/%Y') for x in range(7)],lambda i,k:5 if i%4==0 else 0)
        cw.show(); w=cw.window; w.c_weekly.set_path(f); w.c_master.set_path(OUT+'/master.csv'); w.with_table.setChecked(False); w.build(); ok('a run without the export table',w.out['attr'] is None and w.out['table_layer'] is None and w.out['gpkg'] and not w.out['gpkg_error'] and w.out['wedge_layer'].featureCount()>0 and w.wedge_table.model().rowCount()>0,(w.out['gpkg_error'],w.status.text())); t=time.time()
        while sf.task is not None and time.time()-t<30: pump(.1)
        w.close(); T.panel.open('search_group'); pump(1.5); return n.text()
    try:
        n.soon(); pump(1); ok('no week yet',n.text().startswith('Start here'),n.text())
        t=run(2); ok('the line goes on after a run of an older week',N_(2) not in t and t.startswith('Nothing planned') and N_(2)+'. Run '+N_(1) in n.toolTip(),(t,n.toolTip()))
        t=run(2); ok('and after the same week again',t.startswith('Nothing planned'),t)
        N.note_run(N_(2),QDate.currentDate().addDays(-7)); n.soon(); pump(1); ok('next week it asks for the newer file',n.text().startswith('%s is saved. Run %s'%(N_(2),N_(1))),n.text()); shot(T.panel,'next_file')
        t=run(3); ok('an older file does not hide that',t.startswith(N_(2)+' is saved'),t)
        t=run(1); ok('a newer week is seen',t.startswith('Nothing planned') and 'Newest saved week: '+N_(1)+'\n' in n.toolTip(),(t,n.toolTip()))
    finally: T.history.path=had; QgsSettings().setValue(N.RUN,note or ''); T.week_saved(); pump(1)
    c=sc.panel; today=QDate.currentDate(); P.clear(); P.write(OUT+'/next.qgz'); s_,r_=data(); P.write(OUT+'/next.qgz'); M.new_circles_file(); c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s_.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r_.id())); T.panel.open('search_group'); n=T.next_step
    c.date_edit.setDate(today); c.make_circle('SITE004',QgsPointXY(120.58,16),today,500); pump(1.2); ok('the line follows a new circle',n.isVisible() and n.text().startswith('Today: 1 stop') and 'Newest saved week' in n.toolTip(),n.text()); shot(T.panel,'next_step')
    n.click(); pump(.3); ok('a click goes there',c.isVisible() and c.tabs.currentIndex()==2)
    M.circle_layers()[0].setCustomProperty('visit_status','Visited'); n.soon(); pump(1); ok('and a visit',not n.text().startswith('Today'),n.text())
    n.set_wanted(False); ok('it can be switched off',not n.isVisible()); n.set_wanted(True); pump(.8); ok('and on',n.isVisible())
    # the date that Plan selected uses
    far=today.addDays(9); c.date_edit.setDate(far); say='Plan on '+QLocale(QLocale.Language.English).toString(far,'ddd d MMM'); ok('the plan buttons say the date',len(T.plan_buttons)==2 and all(b.text()==say for b in T.plan_buttons),[b.text() for b in T.plan_buttons])
    c.own_day=today.addDays(-1); T.new_day(); ok('a chosen date stays overnight',c.date_edit.date()==far); c.date_edit.setDate(today.addDays(-1)); c.own_day=today.addDays(-1); T.new_day(); ok('nobody chose: it follows the day',c.date_edit.date()==today)
    # many at once: one question
    names=[f['BCF Name'] for f in s_.getFeatures()][:9]; c.date_edit.setDate(far); keep=M.QMessageBox.question; asked=[]
    try:
        M.QMessageBox.question=staticmethod(lambda *a,**k:(asked.append(a[2]),M.QMessageBox.StandardButton.No)[1]); had=len(M.circle_layers()); sc.plan(names); no=(len(asked),len(M.circle_layers())-had)
        M.QMessageBox.question=staticmethod(lambda *a,**k:(asked.append(a[2]),M.QMessageBox.StandardButton.Yes)[1]); sc.plan(names); pump(.5)
        per=count_days(M); ok('one question for many sites, five on a day',no==(1,0) and len(asked)==2 and 'has room for 5 of these' in asked[1] and len(M.circle_layers())-had>5 and max(per.values())==5 and per[written(far,'yyyy-MM-dd')]==5 and not c.agreed,(no,asked,per,c.status.text()))
        del asked[:]; sc.plan(names[:2]); ok('planned already: no question',not asked,asked)
    finally: M.QMessageBox.question=keep
    c.date_edit.setDate(today)
    # suggestions with a day that were not saved
    b=T.tool('week_plan').board; T.tool('week_plan').open(); b.stale=True; b.this_week(); pump(1); b.turn(7); pump(.6); i=next((k for k in b.cards if k.startswith('draft:')),None); day=b.columns[2].day
    ok('a suggestion to try with',i is not None,list(b.cards))
    if i:
        b.move([i],day); pump(.5); P.write(); P.clear(); pump(.5); ok('another project has none',not b.drafts,b.drafts); P.read(OUT+'/next.qgz'); pump(1.5); b.refresh(); pump(.5)
        ok('suggestions with a day come back',b.drafts=={i:day} and i in [x['id'] for x in b.stops.get(day,[])],(b.drafts,i,b.monday.toString(),b.kept_drafts(),b.restore,list(b.cards)[:40],b.status.text()))
        b.clear(); pump(.4); b.refresh(); ok('cleared is cleared',not b.kept_drafts())
    b.hide()
    # an older week says nothing about the newest one
    h=T.history; cell=lambda w,cov:h.save(w,[dict(cell='ODD-1',bcf='ODD',days=5,level=-90.,lat=16.,lon=120.,outdoor=None,coverage=cov)])
    fact=lambda:h._read(lambda db:db.execute("SELECT value FROM facts WHERE name='unclear_coverage'").fetchone()); cell('2097WK02','x'); a=fact(); h.save('2097WK01',[]); ok('older week keeps the note of the newest',fact()==a,(a,fact())); h.remove('2097WK01'); h.remove('2097WK02')
    # after an update
    bar=T.iface.messageBar(); S=QgsSettings(); shown=[]; keep=QMessageBox.information; QMessageBox.information=staticmethod(lambda *x,**k:shown.append(x[2]))
    try:
        bar.clearWidgets(); S.setValue(PG.VERSION,PG.version()); T.tell_news(); ok('no news twice',bar.currentItem() is None)
        S.setValue(PG.VERSION,''); T.used_before=False; T.tell_news(); w=bar.currentItem(); ok('the guide after a first install',w is not None and S.value(PG.VERSION)==PG.version() and not shown); [x for x in w.findChildren(QPushButton) if x.text()=='Show the first steps'][0].click(); pump(.4); ok('the guide opens',T.panel.current()=='help' and T.help.topic.currentData()=='start'); T.panel.go('site_circles'); bar.clearWidgets()
        S.setValue(PG.VERSION,'1.0.0'); T.tell_news(); w=bar.currentItem(); ok('news after an update',w is not None and w.findChildren(QPushButton)!=[]); [x for x in w.findChildren(QPushButton) if x.text()=='What is new'][0].click(); ok('with the list',len(shown)==1 and PG.news()[0] in shown[0] and len(PG.news())<12,shown); bar.clearWidgets()
    finally: QMessageBox.information=keep
def day_test(T,sc,cw,wp,P):
    """Verification and Tracking, the day plan as text, days off, no Sites layer, and a newer Appsheet."""
    from interference_toolkit.tools.site_circles import site_circles as M, days as D, daysoff as O, check as K, sources as S
    c=sc.panel; today=QDate.currentDate(); B=M.QMessageBox.StandardButton; keep=M.QMessageBox.question,M.QMessageBox.warning,S.show_result,M.QInputDialog.getItem; asked=[]; answer=[B.Yes]
    M.QMessageBox.question=staticmethod(lambda *a,**k:(asked.append(a[2]),answer[0])[1]); M.QMessageBox.warning=staticmethod(lambda *a,**k:asked.append(a[2]))
    lay=lambda n:next(l for l in M.circle_layers() if M.circle_info(l)[0]==n); iso=O.iso; many=lambda d:count_days(M).get(iso(d),0)
    try:
        P.clear(); P.write(OUT+'/day.qgz'); s_,r_=data(); P.write(OUT+'/day.qgz'); M.new_circles_file(); c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s_.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r_.id()))
        mon=today.addDays(15-today.dayOfWeek()); rows=[(r_,f) for f in r_.getFeatures()]; load={}
        # what fits together
        def fits(t,v): return t*D.TRACK+v*D.CHECK<=D.FULL
        ok('5 trackings or 7 verifications, or a mix',all(fits(*x) for x in((5,0),(0,7),(4,1),(3,2),(2,4),(1,5))) and not any(fits(*x) for x in((6,0),(0,8),(4,2),(3,3),(2,5),(1,6),(5,1))))
        D.add(load,mon); D.add(load,mon,D.CHECK); ok('room in words',D.left(load,mon)=='room for 3 trackings or 4 verifications' and D.left({iso(mon):28+5},mon)=='full',D.left(load,mon))
        c.date_edit.setDate(mon); T.panel.open('site_circles'); c.verify(rows[:3]); pump(.5); names=[M.circle_info(l)[0] for l in M.circle_layers()]
        ok('verify three sources',sorted(names)==['Verify: S%d Booster %d'%(i,i) for i in range(3)] and many(mon)==3 and '3 verifications planned' in c.status.text(),(names,c.status.text()))
        c.verify(rows[:1]); ok('not twice',many(mon)==3 and 'already planned' in c.status.text(),(c.status.text(),[(x.name(),x.featureCount()) for x in M.own_site_layers()]))
        feats=list(s_.getFeatures()); del asked[:]
        for f in feats[:2]: c.do_add(s_,f)
        ok('both kinds on one day',many(mon)==5 and not any('Verify' in a for a in asked),(asked,count_days(M))); c.do_add(s_,feats[2]); ok('a third tracking has no room beside three verifications',many(mon)==5 and many(mon.addDays(1))==1,(asked,count_days(M)))
        c.date_edit.setDate(mon.addDays(2)); c.verify(rows[10:19]); ok('nine verifications take two days',many(mon.addDays(2))==7 and many(mon.addDays(3))==2,count_days(M))
        c.refresh_schedule(); p=c.sched_data['plans'][written(mon,M.DATE_FORMAT)]; ok('no day is over',not any(x['flags'] for x in c.sched_data['plans'].values()) and len(p['ordered'])==5)
        ok('the export says the activity',{r[3].startswith('Verify'):r[-1] for r in c.sched_flat}=={True:'Verification',False:'Tracking'} and all(len(r)==len(M.SCHED_FLAT_HEADS) for r in c.sched_flat))
        v=lay('Verify: S0 Booster 0'); v.setCustomProperty('visit_status','Visited'); M.show_visit(v); pin=[v.renderer().symbol().symbolLayer(i) for i in range(v.renderer().symbol().symbolLayerCount())]
        ok('the pin turns green',any(isinstance(x,QgsCentroidFillSymbolLayer) and x.subSymbol().color().name()==K.DONE for x in pin)); v.setCustomProperty('visit_status','Planned'); M.show_visit(v)
        c.set_sources([(r_,f,'x') for _r,f in rows[20:24]]); F=QItemSelectionModel.SelectionFlag; m=c.src_table.selectionModel(); m.select(c.src_table.model().index(1,0),F.ClearAndSelect|F.Rows); ok('selected rows',len(c.chosen_sources())==1); c.btn_verify.click(); ok('verify from the table',any(M.circle_info(l)[0]=='Verify: '+K.name_for(*[M.get_col(f,h,None) for h in('Source Number','Source Name')],0)[len(K.PREFIX):] for l in M.circle_layers() for _r,f in rows[20:24]),c.status.text())
        shot(T.panel,'verify')
        # the text for the engineer
        lay('SITE000').setCustomProperty('visit_note','Gate code at\nthe guard'); c.sched_dirty=True; c.refresh_schedule(); c.tree.clearSelection(); it=QTreeWidgetItemIterator(c.tree)
        while it.value():
            if it.value().text(0).startswith(written(mon,M.DATE_FORMAT)): it.value().setSelected(True)
            it+=1
        from interference_toolkit.tools.site_circles import day_plan as DP; from interference_toolkit.tools.cells_interfered_wedge import core as WC_
        DP.keep_choice({'layout':'long'}); QApplication.clipboard().clear(); real_exec=DP.EditPlan.exec; auto=lambda self:(self.show(),pump(.2),self.accept(),1)[-1]; DP.EditPlan.exec=auto; c.copy_day(); DP.EditPlan.exec=real_exec; t=QApplication.clipboard().text(); open(OUT+'/day_plan.txt','w',encoding='utf-8').write(t)
        ok('day plan as text','INTERFERENCE SCHEDULE' in t.split('\n')[0] and '2 trackings and 3 verifications' in t and t.count('https://www.google.com/maps/')==6 and 'SITE000' in t and 'Gate code at the guard' in t and t.count('VERIFICATION')==3 and 'Known sources inside' in t and 'Paste it' in c.status.text(),t)
        # the short layout, and a layout of one's own. All names are made up
        day,stops=c.day_stops(); w,lacks=c.day_writer(day,stops); DP.QgsSettings().remove(DP.KEPT)
        d=DP.EditPlan(day,w,lacks,iface.mainWindow()); d.show(); d.project.setText('SAMPLE'); d.dte.setEditText('Juan Sample'); pump(.4); shot(d,'edit_plan'); ok('the window fits a small screen',d.minimumSizeHint().height()<520 and d.minimumSizeHint().width()<700 and not d.side.isVisible() and not d.box.isVisible(),d.minimumSizeHint()); ok('a card for each stop',len(d.findChildren(DP.Card))==5 and len(d.scroll.cards)==5 and d.scroll.verticalScrollBar().maximum()==0 and d.project.isVisible(),len(d.findChildren(DP.Card))); d.as_text.click(); pump(.2); shot(d,'edit_plan_text'); t1=d.as_text.text(); d.box.appendPlainText('x'); t2=d.as_text.text(); d.as_text.click(); pump(.2); ok('typing can be undone',(t1,t2,d.as_text.text())==('Show as list','Undo my typing','Edit as text') and not d.plan().endswith('x'),(t1,t2,d.as_text.text())); d.change.click(); pump(.2); ok('also with the layout open',d.minimumSizeHint().height()<560 and d.side.isVisible(),d.minimumSizeHint()); shot(d,'edit_plan_layout'); d.change.click(); e=d.plan(); lines=e.split('\n')
        from qgis.PyQt.QtTest import QTest; two=DP.read_choice(); DP.keep_choice(dict(DP.SHORT,layout='short',project='SAMPLE',dte='Juan Sample')); n_=DP.EditPlan(day,w,lacks,iface.mainWindow()); n_.show(); pump(.3); a_=n_.names.isVisible(); QTest.mouseClick(n_.title,Qt.MouseButton.LeftButton); pump(.2); b_=n_.names.isVisible(); n_.dte.setEditText('Ana Sample'); pump(.4); c_='@Ana Sample' in n_.title.words.text(); QTest.mouseClick(n_.title,Qt.MouseButton.LeftButton); pump(.2); ok('the names are a card the next time',(a_,b_,c_,n_.names.isVisible())==(False,True,True,False) and 'SAMPLE INTERFERENCE SCHEDULE' in n_.title.words.text(),(a_,b_,c_,n_.title.words.text())); n_.change.click(); pump(.2); ok('and in the options',n_.names.isVisible()); n_.reject(); DP.keep_choice(two)
        ok('one @ before the name',[DP.at_name(x) for x in ('Juan','@Juan',' @ Juan ','')]==['@Juan']*3+['']); d.dte.setEditText('@Juan Sample'); ok('the name is kept without it',d.choice()['dte']=='Juan Sample'); d.dte.setEditText('Juan Sample')
        ok('the short day plan',lines[0]=='SAMPLE INTERFERENCE SCHEDULE' and lines[2]==QLocale(QLocale.Language.English).toString(mon,'MMMM d, yyyy') and lines[4]=='T1 NLZ @Juan Sample' and len([x for x in lines if x.startswith('TRACKING_SITE')])==2 and len([x for x in lines if x.startswith('VERIFICATION_')])==3 and len(lines)==11,e)
        ok('the missing PLAID is said, with the reason','PLAID: ' in d.gaps.text(),d.gaps.text()); import re as re_; L('PLAN',e,d.gaps.text()); ok('each line keeps its form',all(re_.fullmatch(r'TRACKING_[^_]+_\[PLAID\]_-?[\d.]+, -?[\d.]+|VERIFICATION_[^_]+_\[PLAID\]_[^_]+_[^_]+_-?[\d.]+, -?[\d.]+',x) for x in lines[6:]),lines[6:])
        d.boxes['tracking'].setPlainText('{No}) {site} {nothing} '); d.cursor_moved(); d.last=d.boxes['tracking']; d.list_fields(); ok('fields to add',len(d.menu.actions())==len(DP.STOP_FIELDS+DP.DAY_FIELDS)); d.last.moveCursor(QTextCursor.MoveOperation.End); d.add_field('map link'); pump(.4); e=d.plan()
        ok('an own layout',d.layouts.currentData()==DP.OWN and ') SITE000 {nothing} https://' in e,e); d.box.appendPlainText('by hand'); d.accept(); ok('typed words are copied',d.box.toPlainText().endswith('by hand')); DP.EditPlan.exec=auto; c.copy_day(); DP.EditPlan.exec=real_exec; ok('the layout is kept, typed words are not',QApplication.clipboard().text()==e)
        d=DP.EditPlan(day,w,lacks,iface.mainWindow()); ok('the names are kept',(d.project.text(),d.dte.currentText())==('SAMPLE','Juan Sample')); ok('and can be chosen again',d.dte.itemText(0)=='Juan Sample' and d.forget.isEnabled()); d.project.setText('x'); d.reject(); ok('Close keeps nothing',DP.read_choice()['project']=='SAMPLE'); d.layouts.setCurrentIndex(0); pump(.3); ok('back to a ready layout',d.choice()['tracking']==DP.SHORT['tracking'] and d.layouts.currentData()=='short'); d.forget.click(); ok('a name is removed',d.dte.count()==0 and not DP.read_list(DP.NAMES) and DP.read_choice()['dte']=='' and DP.read_choice()['project']=='SAMPLE'); d.deleteLater()
        was=DP.QgsSettings().value(DP.COLUMNS,''); why=[]
        for names in ([],['Cell Name'],['PLA_ID']): DP.keep_list(DP.COLUMNS,names); why.append(DP.no_plaid())
        DP.QgsSettings().setValue(DP.COLUMNS,was); ok('each reason for no PLAID',why[0].startswith('choose the masterlist') and 'Options' in why[1] and 'these sites' in why[2],why)
        # the column with the site of a source: found by its values, or chosen
        src=[x for x in M.source_layers() if M.is_sources(x)][0]; M.FOUND_SITE.clear(); import hashlib; was_h=M.SITE_HEADER; M.SITE_HEADER=(9,hashlib.sha256(b'madeupcol').hexdigest()[:16]); ok('a known header comes first',[M.site_header(x) for x in (['Near','Made-up COL'],['made_up cols'],['Made up col type','x'],['MadeUp Col (main)','Made up Cols'],['Near'])]==[1,0,None,1,None])
        M.SITE_HEADER=(6,hashlib.sha256(b'status').hexdigest()[:16]); ok('before the one that is found by its cells',M.source_site_column(src)=='Status',M.source_site_column(src)); M.SITE_HEADER=was_h; M.FOUND_SITE.clear(); ok('the site column is found',M.source_site_column(src)=='Near',M.source_site_column(src))
        shown=[]; DPI=DP.choose
        def pick(*a): shown.extend(a[3]); return 'Status'
        DP.choose=pick
        try:
            whole=[]; was_exec=DP.EditPlan.exec; DP.EditPlan.exec=lambda self:(whole.append(self.pick_site.text()),self.pick_site.click(),whole.append(self.plan()),whole.append(self.pick_site.text()),0)[-1]; c.edit_plan(day,stops)
        finally: DP.EditPlan.exec=was_exec; DP.choose=DPI
        ok('another column can be chosen','Near' in whole[0] and 'Status' in whole[2] and 'Near' in shown and 'VERIFICATION_SITE' not in whole[1] and M.source_site_column(src)=='Status',(whole,shown)); DP.QgsSettings().remove(M.SITE_KEY); M.FOUND_SITE.clear(); ok('several sites in a cell',M.site_words('A, B/C')==['A, B/C','A','B','C'] and M.site_words('')==[])
        v={'a':'1','b':'','c':''}; ok('empty fields leave no gap',[DP.fill(x,v) for x in ('{a}_{b}_{c}_x','{a}, {b}, {c}','{b}{c}\n{a}','{b} WORD','{A}, ')]==['1_x','1','1','WORD','1,'],[DP.fill(x,v) for x in ('{a}_{b}_{c}_x','{a}, {b}, {c}','{b}{c}\n{a}','{b} WORD','{A}, ')])
        row=dict(stops[0],site_name='S',plaid='P1',source=('',''),territory='T3',known=[],earlier=[],radius=0); ok('territory and region',[DP.day_values(mon,[dict(row,territory=x) for x in ts],0,0,M.maps_link,DP.read_choice())['region'] for ts in (['T1','T2'],['T4'],['T5','T1'],[''])]==['NLZ','NCR','NLZ/SLZ',''])
        for bad in ('no json','[1]','{"layout": "own"}','{"layout": 5, "project": null}'):
            DP.QgsSettings().setValue(DP.KEPT,bad); x=DP.read_choice(); ok('a damaged choice is no problem',x['tracking']==DP.SHORT['tracking'],x)
        DP.keep_choice(dict(DP.read_choice(),layout='long',project='',dte=''))
        # the site and the PLAID are found in messy files, without a question
        from interference_toolkit import site_names as SN; from interference_toolkit.history import History
        heads=['Lat','Site Type','SITE\nNAME','BCF Name',' Pla-ID (new)','Old PLAID code of the site']
        some=[dict(zip(heads,('1','Macro')+x+('',))) for x in (('San Jose','SJ_01','P1'),('San Jose 2','SJ_02','P2'),('Bagong Silang','BGS01','P3'),('Twin','TW1','P4'),('Twin','TW2','P5'),('Empty','E1',None))]
        ok('the PLAID column by its name',SN.plaid_column(heads)==heads[4] and SN.plaid_column(['PLAID_A','x'],'x')=='x' and SN.plaid_column(['Plain ID'])is None and SN.name_columns(heads,'BCF Name')==['BCF Name','SITE\nNAME'],(SN.plaid_column(heads),SN.name_columns(heads)))
        N_=SN.SiteNames(SN.read(some,heads[4],SN.name_columns(heads,'BCF Name'))); got={t:N_.find(t).plaid for t in ('san  JOSE','SAN_JOSE-2','sj 02','T1 - Bagong Silang','BGS01: Bagong Silang','P3','San Jose 3','San Jose - 3','San Jose - North','San Jose North','twin','Bagong Silng','12','','Empty')}
        ok('a site by its name',list(got.values())==['P1','P2','P2','P3','P3','P3']+['']*9,got); ok('unsure is said',"more than one PLAID in the masterlist: P4, P5" in N_.find('twin').remark and 'Is it San Jose?' in N_.find('San Jose North').remark and N_.like('Bagong Silng')=='Bagong Silang',(N_.find('twin'),N_.find('San Jose North'),N_.like('Bagong Silng')))
        odd_=SN.SiteNames(SN.read([{'n':'Site %s'%chr(97+i),'p':p} for i,p in enumerate(('#N/A','N/A','-','0','none','AB 12','ab  12','00123','#REF!'))]+[{'n':'Site f','p':'Ab 12'}],'p',['n'])); got=[odd_.find('Site '+x) for x in 'abcdefghi']; ok('a cell without a PLAID is not one, and capitals do not matter',[x.plaid for x in got]==['']*5+['AB 12','AB 12','00123',''] and not any(x.remark for x in got),got)
        h=History(OUT+'/plaid.sqlite'); ok('no PLAID before a run',h.names_of()[0]=='' and not h.names_of()[1].exact); h.save_names(SN.read(some,heads[4],['BCF Name',heads[2]]),'x'); ok('the names are kept',History(OUT+'/plaid.sqlite').names_of()[1].find('sj_01').plaid=='P1' and h.names_of()[0]=='x')
        names_=[x['site_name'] for x in c.day_facts(stops)[0]]+sorted(str(f['Near']) for f in src.getFeatures()); path=OUT+'/messy master.csv'; old_=DP.QgsSettings().value('CellsInterferedWedge/master',''); cols_=DP.QgsSettings().value(DP.COLUMNS,'')
        with open(path,'w',encoding='utf-8') as f: f.write('Masterlist of nobody\n\nmade up,,,\nLatitude,Longitude,Coverage Type,SITE  NAME,BCF Name, PLA ID (new) \n'+''.join('16,120,Outdoor,%s,%s,PL%03d\n'%(n.lower(),'B-%d'%i,i) for i,n in enumerate(dict.fromkeys(names_))))
        src_=src.source(); fld=src.fields().indexOf('Near'); was_={f.id():f['Near'] for f in src.getFeatures()}; src.dataProvider().changeAttributeValues({i:{fld:' T1 - %s '%str(v).lower()} for i,v in was_.items()}); src.dataProvider().renameAttributes({fld:'Made up 7'}) ; src.updateFields(); M.FOUND_SITE.clear()
        DP.QgsSettings().setValue('CellsInterferedWedge/master',path); DP.keep_choice(dict(DP.SHORT,layout='short',project='SAMPLE',dte='')); seen=[]
        def look(self):
            seen.append(self.gaps.text()); t=time.time()
            while self.busy and time.time()-t<30: pump(.05)
            pump(.2); seen.extend((self.plan(),self.gaps.text(),self.hint.isVisibleTo(self),self.pick_site.text())); return 0
        was_exec=DP.EditPlan.exec; DP.EditPlan.exec=look
        try: c.edit_plan(day,stops)
        finally: DP.EditPlan.exec=was_exec
        ok('site and PLAID without a question','Looking up' in seen[0] and '[' not in seen[1] and seen[1].count('_PL0')==5 and not seen[3] and 'Made up 7' in seen[4],seen)
        DP.QgsSettings().setValue('CellsInterferedWedge/master',OUT+'/gone.csv'); ok('a masterlist that is gone is no problem',not c.names.start(None)); open(OUT+'/other.csv','w').write('a,b,c\n1,2,3\n'); DP.QgsSettings().setValue('CellsInterferedWedge/master',OUT+'/other.csv'); t=time.time()
        src.dataProvider().renameAttributes({fld:'Near'}); src.updateFields(); src.dataProvider().changeAttributeValues({i:{fld:v} for i,v in was_.items()}); M.FOUND_SITE.clear(); DP.QgsSettings().setValue('CellsInterferedWedge/master',old_); DP.QgsSettings().setValue(DP.COLUMNS,cols_); c.names.start(lambda:None); t=time.time()
        while c.names.task is not None and time.time()-t<30: pump(.05)
        DP.keep_choice(dict(DP.LONG,layout='long',project='',dte=''))
        # a picture of each tracking
        from interference_toolkit.tools.site_circles import day_pictures as DX
        cv=iface.mapCanvas(); was=cv.extent().toString(); day,stops=c.day_stops(); c.copy_pictures(); ok('the pictures are made beside the map',c.pictures.busy())
        for _ in range(100):
            pump(.2)
            if not c.pictures.stops: break
        pump(.3); urls=[u.toLocalFile() for u in QApplication.clipboard().mimeData().urls()]; ok('a picture for each tracking, none for a verification',[os.path.basename(u)[3:] for u in urls]==['SITE000.jpg','SITE001.jpg'] and all(os.path.getsize(u)>5000 for u in urls) and 'Copied 2 pictures' in c.status.text(),(urls,c.status.text()))
        ok('the map did not move',cv.extent().toString()==was); im=QImage(urls[0]); ok('with room for its line',im.width()==1200 and 1140<im.height()<1300,(im.width(),im.height())); import shutil; shutil.copy(urls[0],OUT+'/day_picture.jpg')
        # on a satellite image: nothing of the map but that, with the roads of the plugin
        said=['']
        def make():
            del said[:]; c.make_pictures(day,stops,said.append)
            for _ in range(450):
                pump(.1)
                if said and said[-1].startswith(('Copied','No pictures')): break
        sat=satellite(); P.addMapLayer(sat,False); P.layerTreeRoot().addLayer(sat).setItemVisibilityChecked(False); ok('the satellite layer is found, also switched off',M.satellite_layer() is not None and M.satellite_layer().id()==sat.id())
        make(); im=QImage(urls[0]); q=im.pixelColor(30,30); ok('a satellite picture',q.green()>q.blue() and q.green()<130 and 'Copied 2 pictures' in said[-1] and 'add a satellite' not in said[-1],(q.name(),said)); shutil.copy(urls[0],OUT+'/day_picture_satellite.jpg'); q=im.pixelColor(605,550); ok('with the site on it',q.red()>150 and q.green()<90,q.name()); ok('with its roads',not c.drives.ready() or 'OpenStreetMap' in c.pictures.credit,c.pictures.credit)
        P.removeMapLayer(sat.id()); off=QgsRasterLayer('type=xyz&url=http://127.0.0.1:9/{z}/{x}/{y}.png&zmax=19&zmin=0','Satellite offline','wms'); P.addMapLayer(off,False); P.layerTreeRoot().addLayer(off); QApplication.clipboard().setText('before'); make(); ok('no blank pictures without internet','did not load' in said[-1] and QApplication.clipboard().text()=='before',said); P.removeMapLayer(off.id()); pump(.3)
        r=[x for x in c.day_facts(stops)[0] if x['site']=='SITE000'][0]; ok('its line',DP.line_of(r,DP.read_choice()).startswith('TRACKING_SITE000_') and DP.line_of(r,dict(DP.SHORT,tracking='{site} {note}')).startswith('SITE000 Note'),DP.line_of(r,DP.read_choice()))
        ok('names for Windows',DX.file_name(3,'A/B: "x"?')=='03 A-B- -x-.jpg',DX.file_name(3,'A/B: "x"?')); open(os.path.join(os.path.dirname(urls[0]),'09 OLD.jpg'),'w').close(); open(os.path.join(os.path.dirname(urls[0]),'mine.txt'),'w').close()
        c.copy_pictures(); pump(.05); c.copy_pictures(); pump(.05); c.pictures.stop(); left=os.listdir(os.path.dirname(urls[0])); pump(1); ok('stopped halfway',not c.pictures.busy() or not c.pictures.job.isActive()); ok('old pictures go, other files stay','09 OLD.jpg' not in left and 'mine.txt' in left,left)
        # the map tool
        ok('the third tool',c.btn_check.isEnabled()); c.btn_check.setChecked(True); ok('verify on the map',iface.mapCanvas().mapTool() is c.tool_check and 'source' in c.status.text()); c.btn_check.setChecked(False)
        # days off
        ok('holidays by rule',[O.holiday(QDate(*x)) for x in((2027,1,1),(2027,3,25),(2027,3,26),(2027,8,30),(2027,11,2),(2027,12,24),(2028,4,14),(2027,1,4))]==["New Year's Day",'Maundy Thursday','Good Friday','National Heroes Day',"All Souls' Day",'Christmas Eve','Good Friday',''],[O.holiday(QDate(*x)) for x in((2027,3,25),(2027,8,30),(2028,4,14))])
        b=T.tool('week_plan').board; T.tool('week_plan').open(); b.monday=mon; b.stale=True; b.refresh(); pump(1); shot(b,'board_mixed'); tue=mon.addDays(1); wed=mon.addDays(2)
        ok('a verification has its own card',any(x['text']=='Verification' and x['title'].startswith('S') and x['color']==K.COLOR for x in b.stops[iso(mon)]),[x['text'] for x in b.stops[iso(mon)]])
        n=many(tue); del asked[:]; b.set_off([tue],True); pump(.4); ok('a day off moves its stops',n==1 and many(tue)==0 and many(mon.addDays(3))>=2 and 'day off' in b.heads[2].text().lower() and 'moved' in b.status.text(),(asked,count_days(M),b.heads[2].text(),b.status.text()))
        b.fill_week(); pump(.5); ok('fill the week leaves it empty',iso(tue) not in b.drafts.values() and b.drafts,b.drafts); ok('and no day gets too much',not any(b.sums[iso(mon.addDays(i))][4] for i in range(5)),[x[4] for x in b.sums.values()]); i=next(iter(b.drafts)); b.move([i],iso(tue)); ok('no card on a day off',b.drafts.get(i)!=iso(tue) and 'is a day off' in b.status.text(),b.status.text()); shot(b,'board_day_off')
        loads=M.day_loads(); ok('nor in any other way',D.room(loads,tue)==0 and D.next_with_room({},mon)==wed); b.set_week(3,False); ok('own working days',D.next_with_room({},mon)!=wed and D.next_with_room({},mon).dayOfWeek()!=3); b.set_week(3,True); [b.set_week(i,False) for i in range(1,7)]; from interference_toolkit.tools.site_circles import daysoff as DO_; ok('one day stays',len(DO_.working_days())==1,DO_.working_days()); b.set_week(7,True); ok('the week that is planned follows',DO_.week_to_plan(QDate(2027,1,10))==QDate(2027,1,4)); DP.QgsSettings().remove(DO_.WEEK); ok('the standard week',DO_.week_to_plan(QDate(2027,1,9))==QDate(2027,1,4) and DO_.week_to_plan(QDate(2027,1,10))==QDate(2027,1,11)); DP.QgsSettings().setValue(DO_.WEEK,'1,2,3'); ok('ticked days stay',DO_.working_days()=={1,2,3}); DP.QgsSettings().remove(DO_.WEEK); b.refresh(); b.list_days_off(); ok('the list of days',len([a for a in b.off_menu.actions() if a.isCheckable()])==7 and [a.isChecked() for a in b.off_menu.actions()][1]); b.set_off([tue],False); ok('a working day again',not O.off(tue)); b.clear(); DP.EditPlan.exec=auto; b.copy_day(iso(mon)); DP.EditPlan.exec=real_exec; ok('copy from the board','VERIFICATION' in QApplication.clipboard().text() and 'Paste it' in b.status.text()); b.hide()
        # no Sites layer
        c.combo.setCurrentIndex(0); iface.setActiveLayer(r_); ok('a Sites layer is found by itself',M.get_click_layers()==[s_]); P.removeMapLayer(s_.id()); pump(.8); own=M.own_site_layers(); saved=M.get_click_layers(); ok('else the masterlist',not own and len(saved)==1 and saved[0].featureCount()>20 and P.mapLayer(saved[0].id()) is None and M.get_click_layers()[0] is saved[0],(own,saved))
        had=len(M.circle_layers()); c.date_edit.setDate(mon.addDays(8)); sc.plan(['BCF011','NBCF040']); pump(.3); ok('plan without a Sites layer',len(M.circle_layers())==had+2 and 'come from the masterlist' in c.status.text(),c.status.text())
        c.sched_dirty=True; c.refresh_schedule(); T.show_site('BCF011'); pump(.3); ok('card and plans know it',sc.planned(['BCF011'])=={'BCF011':written(mon.addDays(8),M.DATE_FORMAT)} and not T.card.plan_button.isEnabled() and T.card.values['Drive test'].text().endswith('Planned'),T.card.values['Drive test'].text()); T.card.close_card()
        c.btn_add.setChecked(True); ok('add by hand too',c.btn_add.isChecked() and 'wedges of a site meet' in c.status.text(),c.status.text()); q=saved[0].getFeature(5); iface.mapCanvas().setCenter(q.geometry().asPoint()); iface.mapCanvas().zoomScale(20000); pump(.5); at=iface.mapCanvas().getCoordinateTransform().transform(q.geometry().asPoint()); got=[]; c.tool_add.callback=lambda l,f:got.append(M.name_of(f)); c.tool_add.nearest(at.toQPointF().toPoint(),saved[0]); c.tool_add.callback=c.do_add; ok('click on the place',got==[M.name_of(q)],got); c.btn_add.setChecked(False)
        s2,r2=data(); P.removeMapLayer(r2.id()); P.write(OUT+'/day.qgz'); pump(.6); ok('with a Sites layer again it is used',M.get_click_layers()==[s2]); f=next(x for x in s2.getFeatures() if x['BCF Name']=='BCF011'); ok('the same site under its other name',sc.has_circle(f) and sc.planned(['BCF011']))
        # a newer Appsheet
        c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r_.id())); r_.setName('Appsheet'); lid=r_.id(); r_.renderer().symbol().setColor(QColor('#123456')); head='Source Number,Source Name,Source Address,Activity,Status,Near,Lat,Long'
        with open(OUT+'/Appsheet new.csv','w') as g: g.write(head+'\n'+'\n'.join('S%d,Booster %d,Addr,Scan,Open,SITE001,%s,%s'%(i,i,16+i*.001 if i!=9 else '',120.5+i*.001) for i in range(5,415))+'\n')
        seen=[]; S.show_result=lambda t,d:(seen.append((t,d)),True)[1]; before=r_.source(),r_.featureCount(); ok('put the old one back',not c.new_sources(OUT+'/Appsheet new.csv') and len(seen)==1 and r_.isValid() and r_.featureCount()==400,(seen,r_.featureCount()) if r_.providerType()!='memory' else (seen,before))
        S.show_result=lambda t,d:(seen.append((t,d)),False)[1]; done=c.new_sources(OUT+'/Appsheet new.csv'); l=P.mapLayer(lid)
        ok('newer Appsheet in the same layer',done and l is r_ and l.featureCount()==409 and l.renderer().symbol().color().name()=='#123456' and M.source_layers()==[l] and l.name()=='Appsheet',(done,l.featureCount(),l.name(),c.status.text()))
        ok('it says what changed','409 sources' in seen[-1][0] and '15 new, 5 not in it any more' in seen[-1][0] and '1 row without' in seen[-1][0] and 'S0 Booster 0' in seen[-1][1],seen[-1:])
        ok('circles count the new ones',len(M.get_col(next(l.getFeatures()),'Source Number',None))>1 and M.LAYERS is not None)
        del asked[:]; ok('the weekly file is refused',not c.new_sources(OUT+'/weekly.csv') and 'weekly assessment' in asked[-1] and l.featureCount()==409,asked); ok('and the masterlist',not c.new_sources(OUT+'/master.csv') and 'masterlist' in asked[-1])
        for name,text in(('semi','Nr;Naam;Plek\n1;A;"16.1, 120.5"\n2;B;"16.2, 120.6"\n'),('values','Nr,North,East\n1,16.123,120.5\n2,16.2,120.61\n'),('swapped','Latitude,Longitude\n120.5,16.1\n120.6,16.2\n')):
            open(OUT+'/%s.csv'%name,'w').write(text); h,x=S.read_table(OUT+'/%s.csv'%name); ok('places found: '+name,x[0][1] is not None and abs(x[0][1][0]-16.1)<.05 and abs(x[0][1][1]-120.5)<.01,x)
        # one that was added with QGIS itself, and the old one that is removed
        c.watch.settle(); n2=QgsVectorLayer('Point?crs=EPSG:4326&field=Source Name:string','appsheet 2','memory'); P.addMapLayer(n2); iface.messageBar().clearWidgets(); btn=[]; t0=time.time()
        while not btn and time.time()-t0<15:      # a slow computer first draws the new layer
            pump(.1); btn=[x for w in iface.messageBar().items() for x in w.findChildren(QPushButton) if x.text()=='Use the new one']
        ok('an added Appsheet is offered',len(btn)==1 and M.source_layers()==[l],(len(btn),round(time.time()-t0,1),[w.text() for w in iface.messageBar().items()],M.source_layers(),c.watch.known,c.watch.timer.isActive()))
        if btn: btn[0].click(); pump(.3); ok('and takes over',M.source_layers()==[n2] and not P.layerTreeRoot().findLayer(l.id()).itemVisibilityChecked(),M.source_layers())
        P.removeMapLayer(n2.id()); pump(.9); ok('when it is removed the other one is used',M.source_layers()==[l],M.source_layers())
        cw.show(); pump(.6); w=cw.window; ok('all three files side by side','Appsheet new.csv' in w.c_sources.path and w.c_sources.isVisible(),w.c_sources.path); shot(w,'three_files'); w.close()
        P.write(); P.clear(); pump(.3); P.read(OUT+'/day.qgz'); pump(1.5); ok('after opening again',c.sources_layer() is not None and c.sources_layer().featureCount()==409 and any(K.is_check(M.circle_info(x)[0]) for x in M.circle_layers()))
        # what the files bring
        H=T.history; a=[dict(cell='MV-1',bcf='MV',days=1,level=-110.,lat=16.,lon=120.,outdoor=None,coverage='outdoor')]; H.save('2097WK03',a); a2=[dict(a[0],lat=16.1),dict(a[0],cell='MW-1',bcf='MW')]; t=H.news('2097WK04',a2); ok('news of a run','Added as 2097WK04' in t and '1 site that 2097WK03 did not have' in t and 'another place for 1 site now: MV' in t,t); ok('the same week again','replaces the 2097WK03' in H.news('2097WK03',a)); H.remove('2097WK03')
        # a task that is stopped while it runs, and that nobody holds: it still has to end
        from interference_toolkit import layer_cache as LC; from interference_toolkit.tools.site_circles import drive as DR; import gc
        t0=time.time()
        while LC.heavy() and time.time()-t0<30: pump(.1)
        ran=[]; over=[]; D=type('D',(),{'task':None,'stop':DR.Drives.stop,'start':DR.Drives.start})()
        def slow(task):
            ran.append(1)
            while not task.stopped(): time.sleep(.002)
            raise DR.Stopped()
        for i in range(5): D.start('slow %d'%i,slow,over.append); pump(.15)
        busy=LC.heavy(); D.stop(); gc.collect(); pump(1); t0=time.time()
        left=lambda:[t.description() for t in getattr(LC,'_tasks',{}).values()]      # roads of the plugin may still be looked up, that takes long on a slow computer
        while any(x.startswith('slow') for x in left()) and time.time()-t0<30: pump(.1)
        ok('stopped tasks end',busy and len(ran)>0 and not any(x.startswith('slow') for x in left()) and LC._busy==len(left()) and gc.isenabled()==(not left()) and not over,(busy,len(ran),LC._busy,left(),gc.isenabled()))
        # the update notice: from the answer of GitHub, silent when there is none
        from interference_toolkit.ui import updates as U
        many=b'[{"tag_name":"v1.17.0-trial3"},{"tag_name":"v1.17.0-trial10"},{"tag_name":"v1.16.1"}]'; ok('trials in their order',U.newer(many,'1.16.1')=='1.17.0-trial10' and U.newer(many,'1.17.0-trial3')=='1.17.0-trial10' and not U.newer(many,'1.17.0-trial10') and not U.newer(many,'1.17.0') and U.newer(b'[{"tag_name":"v1.17.0-trial3"},{"tag_name":"v1.17.0"}]','1.17.0-trial4')=='1.17.0')
        ok('trials only for who wants them',not U.trials_wanted()); U.want_trials(True); on_=U.trials_wanted(); U.want_trials(False); ok('the choice is kept',on_ and not U.trials_wanted() and U.download_page('1.17.0')==U.DOWNLOAD and U.download_page('1.17.0-trial3').endswith('/tag/v1.17.0-trial3'))
        ok('newer versions',U.newer(b'{"tag_name":"v1.17.0"}','1.16.1')=='1.17.0' and U.newer(b'{"tag_name":"v1.16.10"}','1.16.9')=='1.16.10' and U.newer(b'{"tag_name":"v1.16.2"}','1.16.1-trial')=='1.16.2' and U.newer(b'{"tag_name":"v1.16.1"}','1.16.1-trial2')=='1.16.1' and not U.newer(b'{"tag_name":"v1.16.1"}','1.17.0-trial') and not any(U.newer(x,'1.16.1') for x in (b'{"tag_name":"v1.16.1"}',b'{"tag_name":"v1.9.0"}',b'{"tag_name":"new"}',b'{"tag_name":null}',b'{"message":"Not Found"}',b'[]',b'<html>',b'\xff')))
        home_=os.environ.get('T_HOME') or OUT; got=[]; QgsSettings().setValue(U.ASKED,''); open(home_+'/v.json','w').write('{"tag_name": "v99.0.0"}'); gone=U.look('1.0.0',got.append,QUrl.fromLocalFile(home_+'/none.json').toString()); pump(.5); ok('no answer says nothing, and it asks again later',got==[] and not QgsSettings().value(U.ASKED,''))
        import datetime, gc; U.look('1.0.0',got.append,QUrl.fromLocalFile(home_+'/v.json').toString()); gc.collect(); t=time.time()
        while not got and time.time()-t<15: pump(.2)
        pump(.5); ok('it would tell, also when Python cleans up in between',got==['99.0.0'] and not U.WAITING,(got,U.WAITING))
        past=lambda h:QgsSettings().setValue(U.ASKED,(datetime.datetime.now()-datetime.timedelta(hours=h)).isoformat(timespec='seconds'))
        soon=[]
        for h in (0,U.HOURS-.1,U.HOURS+.1,-48): past(h); soon.append(U.too_soon())
        for text in ('','2020-01-01','nonsense'): QgsSettings().setValue(U.ASKED,text); soon.append(U.too_soon())
        ok('asks every few hours',soon==[True,True,False,False,False,False,False],soon); past(0); ok('not too often',U.look('1.0.0',got.append) is None)
        # told once by this QGIS, and once a day by all of them
        said=[]; was=T.tell_update; T.tell_update=said.append; QgsSettings().remove(U.TOLD); T.told.clear(); T.update_found('99.0.0'); T.update_found('99.0.0'); T.told.clear(); T.update_found('99.0.0'); T.update_found('99.1.0'); QgsSettings().setValue(U.TOLD,'99.1.0 2020-01-01'); T.update_found('99.1.0'); T.told.clear(); T.update_found('99.1.0'); T.tell_update=was; ok('the same version is not told again and again',said==['99.0.0','99.1.0','99.1.0'],said)
        ok('the quiet look goes on',T.update_timer.isActive() and T.update_timer.interval() in (8000,U.LOOK_EVERY),T.update_timer.interval())
        # the button on the About page always answers
        from interference_toolkit.ui import help as HP; from interference_toolkit import plugin as PV; h=T.help; h.open('about'); pump(.3); pages=(U.PAGE,U.TRIALS_PAGE); now_=PV.version(); lines=[]
        def press(text,trials=False):
            QgsSettings().setValue(U.TRIALS,trials); h.forget_update()
            name=home_+'/%s.json'%('none' if text is None else 'u')
            if text is not None: open(name,'w').write(text)
            U.PAGE=U.TRIALS_PAGE=QUrl.fromLocalFile(name).toString(); h.update_button.click(); t=time.time(); waits=not h.update_button.isEnabled()
            while not h.update_button.isEnabled() and time.time()-t<15: pump(.1)
            lines.append((waits,h.update_button.text(),h.update_line.text(),h.update_line.isVisible())); return h.update_button.text(),h.update_line.text()
        same=press('{"tag_name":"v1.0.0"}'); none=press(None); page=press('<html>log in'); there=press('[{"tag_name":"v99.0.0-trial2"}]',True); shot(T.panel,'update_button')
        went=[]; was=HP.QDesktopServices; HP.QDesktopServices=type('D',(),{'openUrl':staticmethod(lambda u:went.append(u.toString()))}); h.update_button.click(); HP.QDesktopServices=was
        ok('Check for updates always answers',same[1].startswith(('You have the newest','No newer release')) and now_ in same[1] and none==(HP.CHECK,U.OFFLINE) and page==none and there==('Download 99.0.0-trial2','99.0.0-trial2 is there, you have %s.'%now_) and all(x[0] and x[3] for x in lines),lines)
        ok('and leads to the newer version',went and went[0].endswith('/tag/v99.0.0-trial2'),went); U.PAGE,U.TRIALS_PAGE=pages; T.trials_chosen(False); ok('another choice forgets the answer',h.update_button.text()==HP.CHECK and not h.update_line.isVisible())
        late=[]; U.ask('1.0.0',lambda *x:late.append(x),QUrl.fromLocalFile(home_+'/v.json').toString()); U.stop(); pump(1); ok('no answer after the plugin is gone',not late and not U.WAITING,late)
        from interference_toolkit import plugin as PL; opened=[]; was=PL.QDesktopServices; PL.QDesktopServices=type('D',(),{'openUrl':staticmethod(lambda u:opened.append(u.toString()))})
        iface.messageBar().clearWidgets(); T.tell_update('99.0.0'); pump(.2); w=iface.messageBar().currentItem(); btn=[x for x in w.findChildren(QPushButton) if x.text()=='Download']; btn[0].click(); PL.QDesktopServices=was; ok('the update message leads to the download',opened==[U.DOWNLOAD] and '99.0.0' in w.text(),(opened,w.text())); iface.messageBar().clearWidgets()
    finally: M.QMessageBox.question,M.QMessageBox.warning,S.show_result,M.QInputDialog.getItem=keep
    c.date_edit.setDate(today)
def main():
    win=iface.mainWindow(); win.resize(1500,950); no_holidays()
    QgsApplication.messageLog().messageReceived.connect(lambda text,tag,level,*a:L('LOG',text) if tag=='Interference Toolkit' and level==Qgis.Critical else None)
    if DARK:
        QgsApplication.setUITheme('Night Mapping'); iface.currentThemeChanged.emit('Night Mapping'); pump(1)
    from pyplugin_installer import installer; import pyplugin_installer
    if OLD:
        for z in OLD.split(','): pyplugin_installer.instance().installFromZipFile(z)
        L('old active',qgis.utils.active_plugins)
    if os.environ.get('T_PREV'):           # an update without a restart, as many people do it
        pyplugin_installer.instance().installFromZipFile(os.environ['T_PREV']); pump(1)
        ok('previous release active','interference_toolkit' in qgis.utils.active_plugins); flush()
    pyplugin_installer.instance().installFromZipFile(os.environ['T_ZIP'])
    if 'interference_toolkit' not in qgis.utils.active_plugins:      # QGIS leaves an updated plugin off: tick it again
        qgis.utils.loadPlugin('interference_toolkit'); qgis.utils.startPlugin('interference_toolkit'); L('ticked again')
    flush()
    try: qgis.utils.plugins['interference_toolkit'].show_site('X'); qgis.utils.plugins['interference_toolkit'].card.close_card(); err=''
    except Exception as e: err=repr(e)
    ok('site card works after the update',not err,err)
    for d in QApplication.topLevelWidgets():
        if isinstance(d,QMessageBox): L('BOX',d.text())
    ok('installed and active','interference_toolkit' in qgis.utils.active_plugins)
    T=qgis.utils.plugins['interference_toolkit']; pump(5)
    ok('6 tools',[t.name for t in T.tools]==['Site Circles','Search Group','Cells Interfered Wedge','Source Finder','Week Memory','Plan My Week'])
    ok('toolbar',len(T.toolbar.actions())==6); ok('menu',T.menu.menuAction() in iface.pluginMenu().actions())
    if OLD:
        ok('old warning',T.message is not None,T.message.text() if T.message else '')
        shot(win,'old'); T.turn_off([n for n in ('search_group','site_circles','cells_interfered_wedge') if n in qgis.utils.active_plugins]); pump(1)
        ok('old off',qgis.utils.active_plugins==['interference_toolkit'] or not {'search_group','site_circles','cells_interfered_wedge'}&set(qgis.utils.active_plugins),qgis.utils.active_plugins)
    ok('shortcuts',[a.shortcut().toString() for a,_ in T.shortcuts]==['Ctrl+Alt+D','Ctrl+Alt+F','Ctrl+Alt+W','Ctrl+Alt+L','Ctrl+Alt+K','Ctrl+Alt+B'],[a.shortcut().toString() for a,_ in T.shortcuts])
    keys=[a.shortcut().toString() for a in win.findChildren(QAction) if a.shortcut().toString()]; ok('no shortcut is used twice',all(keys.count(k)==1 for _,k in T.shortcuts),[k for _,k in T.shortcuts if keys.count(k)!=1])
    s,r=data(); csvs(); iface.mapCanvas().setExtent(s.extent()); pump(1)
    sc,sg,cw,sf,wm,wp=T.tools
    from interference_toolkit.ui import motion as Mo
    cost=[]; real=Mo.MapMotion.paint
    def timed(self,*a):
        t=time.perf_counter(); real(self,*a); cost.append(time.perf_counter()-t)
    Mo.MapMotion.paint=timed
    playing=lambda:[type(e).__name__ for _,e in Mo._item.effects] if Mo._item else []
    # search
    sg.toggle(); d=sg.page; pump(.5); ok('panel opens on Search',T.panel.in_front() and T.panel.current()=='search_group'); d.group_box.setCurrentIndex(d.group_box.findText('Sources')); d.refresh_fields()
    d.text_box.setPlainText('booster 1, nothere'); d.exact.setChecked(True); d.exact.setChecked(False); d.visible_only.setChecked(True); d.search(); ok('pulses',playing()==['Pulses'],playing()); pump(.45); win.grab().save(OUT+'/m_pulses.png'); pump(1.5); ok('idle after pulses',not Mo._item.timer.isActive()); ok('layer bar',d.bar.isVisible() and [p[1] for p in d.bar.parts]==[len(d.matches)])
    n=len(d.matches); ok('search',n==111,n); ok('search header',d.shell.header.count.text()==str(n)); ok('not found msg','nothere' in d.status.text())
    ok('selection',r.selectedFeatureCount()==n)
    d.only_button.setChecked(True); ok('filter',r.renderer().type()=='RuleRenderer'); shot(win,'search_win'); shot(d,'search'); d.only_button.setChecked(False); ok('filter off',r.renderer().type()=='singleSymbol')
    d.go_to(d.results.topLevelItem(5)); ok('lock on',playing()==['LockOn'],playing()); pump(.5); win.grab().save(OUT+'/m_lock.png'); pump(1.5)
    d.zoom_all(); d.save_layers(); ok('saved layer',any('(matches)' in l.name() for l in QgsProject.instance().mapLayers().values()))
    p=OUT+'/x.csv'; o=QFileDialog.getSaveFileName; QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:(p,'')); d.export_csv(); ok('csv',len(open(p,encoding='utf-8-sig').readlines())==n+1); 
    d.clear_all(); pump(.7); [pump(.2) for _ in range(75) if d.shell.header.count.text()!='0']; ok('bar cleared',not d.bar.isVisible()); ok('clear',d.shell.header.count.text()=='0')
    # circles
    QMessageBox.question=staticmethod(lambda *a,**k:QMessageBox.StandardButton.Yes); QMessageBox.warning=staticmethod(lambda *a,**k:L('WARN',a[1:]))
    sc.toggle(); pump(1); c=sc.panel
    ok('switched page',T.panel.current()=='site_circles' and c.isVisible() and not d.isVisible()); ok('one panel',len(win.findChildren(QDockWidget,'InterferenceToolkitPanel'))==1)
    c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id()))
    feats=list(s.getFeatures())
    iface.mapCanvas().setExtent(s.extent()); pump(1)
    for i in (0,1,7,14): c.do_add(s,feats[i])
    pump(.3); ok('grow','GrowCircle' in playing(),playing()); win.grab().save(OUT+'/m_grow.png'); pump(1.5)
    from interference_toolkit.tools.site_circles import site_circles as M
    ok('circles',len(M.circle_layers())==4)
    q=M.circle_layers()[0]; q.setCustomProperty('visit_note','keep me'); was=M.circle_info(q)[1]; name=q.id(); keep=QInputDialog.getText; c.selected_circles=lambda:[q]
    for text in ('01-15-2027',was):
        QInputDialog.getText=staticmethod(lambda *x,**k:(text,True)); c.change_date(); pump(1); q=QgsProject.instance().mapLayer(name); ok('change date keeps the circle',q is not None and M.circle_info(q)[1]==text and q.customProperty('visit_note')=='keep me' and len(M.circle_layers())==4)
    QInputDialog.getText=keep; del c.selected_circles
    c.do_select(s,feats[7]); ok('radar',playing()==['Radar'],playing()); pump(.9); win.grab().save(OUT+'/m_radar.png'); pump(1.5); ok('sources',len(c.src_rows)>0 and c.shell.header.count.text()==str(len(c.src_rows)),len(c.src_rows)); c.tabs.setCurrentIndex(1); shot(win,'sites_win'); shot(c,'sources')
    # wedge
    cw.show(); w=cw.window; w.c_weekly.set_path(OUT+'/weekly.csv'); w.c_master.set_path(OUT+'/master.csv'); w.c_out.set_path(OUT); ok('the export table is off by default',not w.with_table.isChecked()); w.with_table.setChecked(True); w.pace.setCurrentIndex(w.pace.findData('Instant')); cv=iface.mapCanvas(); cv.setExtent(QgsRectangle(120.52,16.01,120.55,16.03)); pump(.5); seen=cv.extent().toString(6); here,wide=cv.extent().center(),cv.extent().width(); w.build(); pump(4)
    ok('the map stays where it was after a wedge run',w.wedge_layer is not None and abs(cv.extent().center().x()-here.x())<.001 and abs(cv.extent().center().y()-here.y())<.001 and abs(cv.extent().width()-wide)<.001,(seen,cv.extent().toString(6)))
    L('status',w.status.text()); ok('wedge run',w.status.text().startswith('Done')); shot(w,'wedge')
    exp=sum(1 for i in range(30) for k in range(3) if (i+k)%8>=4 and i%5); wl=w.out['wedge_layer']; ok('one colour for all wedges',wl.renderer().type()=='singleSymbol' and wl.renderer().symbol().color().name()=='#e53935',wl.renderer().type()); ok('wedge count',wl.featureCount()==exp,(wl.featureCount(),exp)); ok('gpkg',bool(w.out['gpkg']),w.out['gpkg_error']); ok('wedge on map',wl.id() in QgsProject.instance().mapLayers())
    # wedge -> circles
    c.refresh_targets(); names=[c.int_combo.itemText(i) for i in range(c.int_combo.count())]; wk=w.out['week']; ok('wedge layers offered, with the week of the file',re.fullmatch(r'\d{4}WK\d\d',wk) and {wk+'_Interfered Cells (Outdoor)',wk+'_Interfered Cells'}<=set(names),names)
    ok('new wedges picked by themselves',c.int_combo.currentData()=='l:'+wl.id()); c.tabs.setCurrentIndex(2); c.refresh_schedule(); L('flat',c.sched_flat); ok('priority filled',any(x[5] not in('','0') for x in c.sched_flat))
    c.tree.topLevelItem(0).setSelected(True); c.set_visit('Ongoing'); ok('visit',all(x[8]=='Ongoing' for x in c.sched_flat)); w.close(); pump(1); shot(c,'schedule')
    ok('4 days counts',M.INT_MIN_DAYS==4); ok('visit bar',[p[1] for p in c.visit_bar.parts]==[0,4,0],c.visit_bar.parts)
    c.tree.topLevelItem(0).setSelected(True); t=time.time()
    while c.drives.setup is not None and time.time()-t<90: pump(.1)
    c.play_route(); t=time.time()
    while c.drives.task is not None and time.time()-t<20: pump(.05)
    ok('route',playing()==['Route'],playing()); pump(2); win.grab().save(OUT+'/m_route.png'); pump(2); win.grab().save(OUT+'/m_route2.png'); pump(8 if c.drives.ready() else 3); ok('idle after route',not Mo._item.timer.isActive())
    cost.sort(); L('paint ms: median %.1f, worst %.1f, frames %d'%(cost[len(cost)//2]*1e3,cost[-1]*1e3,len(cost))); ok('paint is light',cost[len(cost)//2]<.012)
    sw=T.help.switches['Animations']; sw.setChecked(False); c.do_select(s,feats[7]); d.text_box.setPlainText('booster 1'); d.search(); pump(.1); ok('switch off',playing()==[] and not d.shell.flow.timer.isActive() and d.shell.header.count.text()==str(len(d.matches)),playing()); d.clear_all(); sw.setChecked(True); c.tabs.setCurrentIndex(2)
    p=OUT+'/s.xlsx'; c.export_table(); ok('xlsx',os.path.isfile(p) and os.path.getsize(p)>1000,(c.status.text(),os.path.isfile(p) and os.path.getsize(p))); open(OUT+'/cut.xlsx','wb').write(open(p,'rb').read()[:900]); ok('a cut workbook is noticed',M.broken_xlsx(p)=='' and 'not complete, 900 bytes' in M.broken_xlsx(OUT+'/cut.xlsx'),M.broken_xlsx(OUT+'/cut.xlsx'))
    c.tabs.setCurrentIndex(1); c.save_layer(); ok('save tab',c.status.text().startswith('Saved'),c.status.text())
    c.setup_box.setCollapsed(False); cal=c.date_edit.calendarWidget(); cal.window().show(); shot(cal,'cal'); cal.window().hide() if cal.window() is not win else None; c.date_edit.setFocus(); shot(c,'setup')
    # work in the background waits for a click, also when the click waits for something itself, but not for ever
    import threading; from interference_toolkit import turns; done=[0]; stop=[0]
    def work():
        for _ in turns.in_turns(iter(int,1),1):
            done[0]+=1; time.sleep(.001)
            if stop[0]: return
    th=threading.Thread(target=work); th.start(); time.sleep(.1); free=done[0]
    @turns.goes_first
    def click(): time.sleep(.05); n=done[0]; time.sleep(.3); held=done[0]-n; time.sleep(1.2); return held,done[0]-n
    held,later=click(); stop[0]=1; th.join(3); ok('a click goes first',free>1 and held<=1 and later>5 and not th.is_alive(),(free,held,later))
    # names that differ only in symbols or capitals keep their own circle, and a failed save keeps the old one
    names=('TOWN-A 1','TOWN A-1','town a 1'); mine=lambda n:[l for l in QgsProject.instance().mapLayers().values() if l.customProperty('circle_site')==n]
    for i,n in enumerate(names): c.make_circle(n,QgsPointXY(121+i*.1,17),QDate(2026,12,30))
    where=lambda n:[round(l.extent().center().x(),3) for l in mine(n)]
    ok('almost the same names',[where(n) for n in names]==[[121.0],[121.1],[121.2]],[where(n) for n in names])
    mine(names[1])[0].setCustomProperty('visit_note','keep me'); src0=mine(names[1])[0].source(); c.make_circle(names[1],QgsPointXY(121.15,17),QDate(2026,12,30))
    ok('replace keeps the table',where(names[1])==[121.15] and mine(names[1])[0].source()==src0 and mine(names[1])[0].customProperty('visit_note')=='keep me' and where(names[0])==[121.0],(where(names[1]),src0))
    save0=M.circle_layer; warn0=M.QMessageBox.warning; M.QMessageBox.warning=staticmethod(lambda *x:None)
    try:
        M.circle_layer=lambda *x:None; made=c.make_circle(names[1],QgsPointXY(122,17),QDate(2026,12,30))
    finally: M.circle_layer=save0; M.QMessageBox.warning=warn0
    ok('failed save keeps the circle',made is False and where(names[1])==[121.15] and mine(names[1])[0].customProperty('visit_note')=='keep me')
    ok('all circles in one table',all('|layername=' not in l.source() and l.source().split('|')[0]==M.circles_file() and l.featureCount()==1 for l in M.circle_layers()),[l.source() for l in M.circle_layers()])
    # a circle from before 1.9.1 has its own table in another file: it can be read, and goes to the new file when it is made again
    first=mine(names[0])[0]; o=M.QgsVectorFileWriter.SaveVectorOptions(); o.driverName='GPKG'; o.layerName='OLD_1'; older=OUT+'/site_circles.gpkg'; (getattr(M.QgsVectorFileWriter, "writeAsVectorFormatV3", None) or M.QgsVectorFileWriter.writeAsVectorFormatV2)(first,older,QgsProject.instance().transformContext(),o)
    was=M.QgsVectorLayer(older+'|layername=OLD_1','OLD 1','ogr'); was.setCustomProperty('circle_site','OLD 1'); was.setCustomProperty('visit_note','from before'); QgsProject.instance().addMapLayer(was,False); M.file_circle(was,QDate(2026,12,30)); d0=M.circle_info(was)
    c.make_circle('OLD 1',QgsPointXY(121.4,17),QDate(2026,12,31)); now=mine('OLD 1'); ok('a circle of an older version',d0[1]=='12-30-2026' and len(now)==1 and now[0].source().startswith(M.circles_file()) and now[0].customProperty('visit_note')=='from before' and where('OLD 1')==[121.4],(d0,[l.source() for l in now])); QgsProject.instance().removeMapLayers([l.id() for l in now])
    for n in names: QgsProject.instance().removeMapLayers([l.id() for l in mine(n)])
    M.cleanup_groups(); pump(.3)
    QgsProject.instance().write(); QgsProject.instance().read(OUT+'/proj.qgz'); pump(1); ok('circles after reopen',len(M.circle_layers())==4); ok('choice kept',c.int_combo.currentText()==wk+'_Interfered Cells (Outdoor)',c.int_combo.currentText())
    # tools hand work to each other
    s,r=[QgsProject.instance().mapLayersByName(n)[0] for n in ('sites','sources')] if QgsProject.instance().mapLayersByName('sites')[0].featureCount() else data()
    c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id()))
    T.panel.go('cells_interfered_wedge'); g=cw.page; pump(1.2); shot(T.panel,'wedge_page'); shot(win,'wedge_page_win')
    ok('worst sites',g.tree.topLevelItemCount()==len(g.recs)>0 and int(g.tree.topLevelItem(0).text(1))==max(int(g.tree.topLevelItem(i).text(1)) for i in range(g.tree.topLevelItemCount())),len(g.recs))
    ok('planned dates shown',sum(1 for i in range(g.tree.topLevelItemCount()) if g.tree.topLevelItem(i).text(4))>0,g.status.text())
    free=[g.tree.topLevelItem(i) for i in range(g.tree.topLevelItemCount()) if not g.tree.topLevelItem(i).text(4)][:3]; names=[i.text(0) for i in free]
    n0=len(M.circle_layers()); [i.setSelected(True) for i in free]; g.plan(); pump(1); ok('plan from wedges',len(M.circle_layers())==n0+3 and T.panel.current()=='site_circles' and c.tabs.currentIndex()==2,c.status.text()); shot(T.panel,'planned')
    g.plan(); ok('not planned twice',len(M.circle_layers())==n0+3,c.status.text())
    T.panel.go('cells_interfered_wedge'); pump(.6); ok('list knows the new plans',all(any(g.tree.topLevelItem(i).text(0)==n and g.tree.topLevelItem(i).text(4) for i in range(g.tree.topLevelItemCount())) for n in names))
    g.find(); pump(1); ok('find from wedges',T.panel.current()=='search_group' and len(d.matches)==3,(d.status.text(),d.group_box.currentText()))
    ok('search knows sites',sc.is_site(s) and sc.has_circle(d.lookup(0)[1])); sc.select_inside(*d.lookup(0)); pump(1); ok('search to circle',T.panel.current()=='site_circles' and len(c.site_rows)>0,c.status.text())
    c.find_in_search('SITE007',s); pump(.8); ok('circle to search',T.panel.current()=='search_group' and len(d.matches)==1,d.status.text())
    Q=__import__('interference_toolkit.ui.panel',fromlist=['x']); T.panel.go('site_circles'); pump(.1); win.grab().save(OUT+'/m_slide.png'); pump(.6); flush(); ok('slide ends',not T.panel.stack.findChildren(Q.Slide))
    sc.toggle(); ok('same button hides',not T.panel.isVisible()); sc.toggle(); pump(.3); ok('and shows',T.panel.in_front())
    c.combo.setCurrentIndex(0); iface.setActiveLayer(r); sc.plan(['BCF001']); ok('the Sites layer is found although another one is selected','already planned' in c.status.text(),(c.status.text(),[(x.name(),x.featureCount()) for x in M.own_site_layers()]))
    M.READ.clear(); bad=[(x.name(),x.isValid(),x.featureCount(),x.subsetString(),x.source().split('|')[0],os.path.exists(x.source().split('|')[0]),[f.attributes() for f in x.getFeatures()],x.dataProvider().error().message()) for x in M.circle_layers() if not M.circle_info(x)[1]]
    ok('every circle has a date',not bad,(len(M.circle_layers()),bad))
    # the circles file goes to WAL mode while a layer has it open: then the layer reads nothing until it is opened again
    import shutil, sqlite3; one=M.circle_layers()[0]; wal=OUT+'/wal.gpkg'; shutil.copy(one.source().split('|')[0],wal); key=M.CIRCLE_ID.search(one.subsetString())
    if key:
        lw=M.circle_layer(wal,key.group(1),'wal'); had=[f['date'] for f in lw.getFeatures()]; other=sqlite3.connect(wal); mode=other.execute('PRAGMA journal_mode=WAL').fetchone()[0]; other.execute('CREATE TABLE other_row(a)'); other.commit()
        plain=len(list(lw.getFeatures())); ok('a circle is read while its file is written',len(had)==1 and [f['date'] for f in M.circle_rows(lw)]==had,(mode,had,'rows without opening again: %d'%plain)); other.close()
        lw.setSubsetString('1=0'); told=[]; lw.dataProvider().dataChanged.connect(lambda: told.append(1)); ok('a filter of someone else is left alone',M.circle_rows(lw)==[] and not told,told); del lw
    else: ok('a circle is read while its file is written',False,one.source())
    # a circle that can't be read has no date: that must not stop the pages
    circle_was=M.circle_info; M.circle_info=lambda x: (circle_was(x)[0],''); ok('circles without a date',set(sc.planned(cw.page.recs).values())=={''},sc.planned(cw.page.recs)); M.circle_info=circle_was
    # a small screen: the card must not make the window grow
    T.card.close_card(); win.resize(1280,700); pump(.5); size=(win.width(),win.height())
    for k in T.panel.pages:
        T.panel.go(k); T.show_site('BCF004'); pump(.4); now=(win.width(),win.height()); ok('window keeps its size on '+k,now==size and win.minimumSizeHint().height()<=700,(size,now,win.minimumSizeHint().height(),T.panel.minimumSizeHint().height())); shot(win,'small_'+k); T.card.close_card(); pump(.2)
    win.resize(1500,950); pump(.5)
    # history, source finder and site card
    H=T.history.site('bcf004'); ok('week saved',len(H)==1 and H[0]['week']=='2026WK52' and H[0]['cells']==3 and H[0]['bad']==3 and H[0]['level']==-100.5,H)
    ok('clean site saved',T.history.site('BCF001')[0]['bad']==0 and len(T.history.site('BCF001'))==1,T.history.site('BCF001'))
    from interference_toolkit.tools.source_finder import layers as SL, core as SC2
    from interference_toolkit.tools.cells_interfered_wedge import core as WC
    ok('header dates',[str(x) for x in WC.header_dates(['21-Dec','22-Dec'],__import__('datetime').date(2027,1,3))]==['2026-12-21','2026-12-22'] and WC.header_dates(['13/12/2026','14/12/2026'])[0].month==12 and WC.header_dates(['1/2/2026','5/9/2026'])==[])
    tb=WC.read_table(OUT+'/weekly.csv',1,['Days >-105']); ok('7 daily columns, no average or health',WC.level_columns(tb)==DAYS,WC.level_columns(tb)); ok('Health Index columns by place',WC.health_columns(tb,DAYS)==[x+' (2)' for x in DAYS],WC.health_columns(tb,DAYS))
    T.panel.open('source_finder'); pump(.5); shot(T.panel,'locate_empty') if not sf.page.found else None
    ok('empty page offers the run',sf.page.run_button.isVisible()==(not sf.page.found)); src=network(); w.c_weekly.set_path(OUT+'/weekly2.csv'); w.c_master.set_path(OUT+'/master2.csv'); from interference_toolkit.tools.cells_interfered_wedge.page import newest_wedges; lw_=newest_wedges(); was_=lw_.source(); begin_=w.begin; w.begin=lambda k:(begin_(k),setattr(w,'cancel_flag',w.cancel_flag or k=='layers'))[0]; w.build(); w.begin=begin_; ok('a run cancelled at the last moment keeps the old wedges',w.status.text()=='Cancelled.' and lw_.source()==was_ and newest_wedges() is lw_ and not w.busy and w.btn_run.isEnabled(),(w.status.text(),lw_.source())); before_=lw_.id(),lw_.source(),c.int_combo.currentData(),len(QgsProject.instance().mapLayers()); w.build(); now_=w.wedge_layer.id(),w.wedge_layer.source(),c.int_combo.currentData(),len(QgsProject.instance().mapLayers()); ok('a second run updates the layer and the choice stays',now_[0]==before_[0] and now_[1]!=before_[1] and now_[2]==before_[2],(before_,now_)); T.panel.open('source_finder'); t0=time.time()
    while sf.task is not None and time.time()-t0<30: pump(.2)
    w.close(); pump(1); ok('search done',sf.task is None); found=sf.page.found; L('finder %.1f s'%(time.time()-t0),sf.page.status.text(),[(x['rating'],x['score'],x['cells']) for x in found])
    ok('source found',bool(found) and found[0]['rating']!='Weak' and SC2.distance_m(found[0]['place'].y(),found[0]['place'].x(),*src)<500,found and SC2.distance_m(found[0]['place'].y(),found[0]['place'].x(),*src))
    P=QgsProject.instance(); ok('finder layers',len(P.mapLayersByName(SL.POINTS))==1 and not P.mapLayersByName('Source heat map'))
    ok('results replace the run button',not sf.page.run_button.isVisible() and sf.page.plan_button.isVisible()); sf.page.tree.setCurrentItem(sf.page.tree.topLevelItem(0)); sf.page.zoom(); pump(2); shot(win,'finder_win'); shot(T.panel,'finder')
    n0=len(M.circle_layers()); sf.page.plan(); pump(1); ok('plan the source',len(M.circle_layers())==n0+1 and any('Source near' in str(l.customProperty('circle_site')) for l in M.circle_layers()),c.status.text())
    b=found[0]['sites'][0]; T.show_site(b); card=T.card; ok('card without the Sites layer',card.isVisible() and 'dBm' in card.values['Interfered'].text() and card.values['Likely source'].text().startswith(found[0]['rating']) and card.zoom_button.isEnabled() and not card.plan_button.isEnabled(),[v.text() for v in card.values.values()])
    c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id())); T.panel.go('site_circles')
    s.removeSelection(); s.selectByIds([next(f.id() for f in s.getFeatures() if f['BCF Name']=='BCF004')]); pump(.5); ok('card follows the map',card.bcf=='BCF004' and 'within' in card.values['Known sources'].text(),(card.bcf,[v.text() for v in card.values.values()]))
    mouse_test(T,sc,sg,cw,sf,wm,s,r,P); T.panel.go('site_circles'); T.show_site('BCF004'); pump(.3)
    cells=[dict(cell='CELL004-1',bcf='BCF004',days=2,level=-108.,lat=16.,lon=120.58)]; T.history.save('2027WK01',cells); T.refresh_site(); ok('weeks in order',[x['week'] for x in T.history.site('BCF004')]==['2026WK52','2027WK01'] and card.bars.isVisible() and card.state.text()=='Cleared, 2027WK01'); shot(T.panel,'card')
    T.history.save('2027WK01',cells); ok('same week replaced',len(T.history.site('BCF004'))==2)
    dated=any(x for x in sc.planned(['BCF004']).values()); card.plan() if not dated else None; pump(.5); ok('plan from card',not card.plan_button.isEnabled() and card.values['Drive test'].text()!='Not planned',card.values['Drive test'].text())
    P.write(); P.read(OUT+'/proj.qgz'); pump(1); ok('sources after reopen',len(sf.page.found)==len(found) and sf.page.week=='2026WK52',len(sf.page.found))
    sf.start(lambda:([dict(x,outdoor=True,azimuths=[0],band='',days=7) for x in cells],'2027WK01',True,''),OUT,'x'); sf.cancel(); pump(1); ok('cancel',sf.task is None and not sf.page.shell.progress.isVisible(),sf.page.status.text())
    # an empty or weak result must explain itself, and a saved project must not lose it
    far=[dict(cell='C%d'%i,bcf='B%d'%i,days=7 if i<3 else 0,level=-90. if i<3 else -114.,lat=16.+i*.2,lon=120.58,azimuths=[0],outdoor=True,band='L') for i in range(6)]
    def run(cs,during=None):
        sf.start(lambda:(time.sleep(1),([dict(x) for x in cs],'2026WK54',True,''))[1],OUT,'e%d'%(time.time()*1000)); during and during(); t=time.time()
        while sf.task is not None and time.time()-t<20: pump(.1)
        pump(.3); return sf.page.status.text()
    t=run(far); ok('empty result is explained','nothing wrong' in t and '3 of them interfered on 3 masts' in sf.page.read.text() and sf.page.run_button.isVisibleTo(sf.page),(t,sf.page.read.text())); T.panel.go('source_finder'); pump(.5); shot(T.panel,'locate_none')
    ok('no interfered cell',"No outdoor cell" in run(far[3:])); ok('one mast','Only one mast' in run(far[2:])); ok('no place','None of the cells has a place' in run([dict(x,lat=None,lon=None,azimuths=[],outdoor=False) for x in far]))
    near=[dict(far[0],cell='N%d'%i,bcf='N%d'%i,lat=16+la,lon=120.58+lo,azimuths=[az],level=-100.) for i,(la,lo,az) in enumerate(((0,0,90),(0,.012,270),(.006,.006,180),(-.006,.006,0)))]
    near+=[dict(far[5],cell='Q%d'%i,bcf='Q%d'%i,lat=17+i*.2) for i in range(27)]
    t=run(near,lambda:P.write(OUT+'/renamed.qgz')); ok('project saved during the search',P.fileName().endswith('renamed.qgz') and bool(sf.page.found) and sf.page.week=='2026WK54',(t,sf.page.week))
    ok('weak guesses shown at once',all(x['rating']=='Weak' for x in sf.page.found) and sf.page.tree.topLevelItemCount()==len(sf.page.found)>0 and 'weak guesses' in t,t); pump(.3); shot(T.panel,'locate_weak')
    # a whole area that is bad on one band is not a source
    ok('no warning without a raised area',not sf.page.warning.text())
    area=[dict(far[0],cell='W%d_%d'%(i,k),bcf='W%d'%i,lat=16+(i//10)*.009,lon=120.5+(i%10)*.009,azimuths=[(i*37+k*120)%360],band=b,days=5 if b=='L1' else 0,level=(-98. if b=='L1' else -114.)+random.gauss(0,3)) for i in range(100) for k in range(3) for b in ('L1','L2')]
    t=run(area); ok('raised area warned',sf.page.warning.isVisibleTo(sf.page) and sf.page.warning.text().startswith('L1 is bad over a whole area') and 'L2' not in sf.page.warning.text() and not [x for x in sf.page.found if x['rating']!='Weak'],(sf.page.warning.text(),t)); T.panel.go('source_finder'); pump(.4); shot(T.panel,'locate_raised')
    # real names are long, and one long list must not empty the table
    many=[dict(x,cell='REGION_PROVINCE_TOWN_%s_L1800_%02d'%(x['cell'],k),bcf='LONG_SITE_NAME_IN_A_TOWN_'+x['bcf']) for x in near for k in range(30)]
    t=run(many); ok('long cell lists',sf.page.tree.topLevelItemCount()>0 and max(x['cells'] for x in sf.page.found)>=100 and len(P.mapLayersByName(SL.POINTS))==1,(t,[x['cells'] for x in sf.page.found]))
    P.write(); P.read(OUT+'/renamed.qgz'); pump(.5); ok('explanation after reopen','weak guesses' in sf.page.status.text() and sf.page.read.isVisibleTo(sf.page))
    # daily levels: other dBm columns with dates, compact dates, no dates
    def tab(names,extra): return WC.Table(['Days >-105']+extra+names,[dict([('Days >-105',str(i%8))]+[(h,'-90') for h in extra]+[(h,'-100' if x<i%8 else '-112') for x,h in enumerate(names)]) for i in range(80)])
    D=['2026122%d'%x for x in range(1,8)]; o=['RSRP %d-Dec'%x for x in range(21,28)]
    ok('levels checked with the days',WC.level_columns(tab(D,o),'Days >-105')==D and WC.level_columns(tab(list('ABCDEFG'),o),'Days >-105')==list('ABCDEFG') and WC.level_columns(tab([],o),'Days >-105')==[] and WC.header_dates(D)[0].day==21,(WC.level_columns(tab(D,o),'Days >-105')))
    c=sc.panel; T.card.close_card(); weeks_test(T,wm,wp,c,win,s,M,P,Mo)
    territory_test(T,sc,cw,sf,wm,wp,P,win)
    picks_test(T,sg,cw,sf,wm,win,s,r,P)
    overdue_test(T,sc,P)
    list_test(T,sc,P)
    review_test(T,sc,P)
    copy_test(T,sc,P)
    route_test(T,sc,P)
    weekday_test(T,sc,P)
    next_test(T,sc,cw,wm,P)
    again_test(T,sc,P)
    limit_test(T,sc,P)
    day_test(T,sc,cw,wp,P)
    roads_test(T,sc,wp,P,Mo)
    ready_test(T,cw,wm,P)
    # reload twice
    flush(); before=len(win.findChildren(QDockWidget))
    for i in range(2): qgis.utils.reloadPlugin('interference_toolkit'); pump(1); flush()
    ok('reload',len(win.findChildren(QDockWidget))==before and 'interference_toolkit' in qgis.utils.active_plugins,(before,len(win.findChildren(QDockWidget))))
    qgis.utils.unloadPlugin('interference_toolkit'); pump(1); flush()
    ok('overlay removed',Mo._item is None)
    ok('unload',not win.findChildren(QDockWidget,'InterferenceToolkitPanel') and not win.findChildren(QToolBar,'InterferenceToolkitToolbar'))
def go():
    try: main()
    except Exception: L('FAIL exception\n'+traceback.format_exc())
    L('END'); log.flush(); os._exit(0)
def hook(t,v,tb,messagebar=False): L('FAIL uncaught',''.join(traceback.format_exception(t,v,tb)))
sys.excepthook=hook
qgis.utils.showException=lambda t,v,tb,*a,**k:hook(t,v,tb)
QTimer.singleShot(3000,go)
