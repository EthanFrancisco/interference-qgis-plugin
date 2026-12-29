"""Runs inside QGIS (see run.sh): installs the ZIP, uses every tool on made-up data, reloads and unloads."""
import os,sys,traceback,csv,random,time
from qgis.PyQt.QtCore import QTimer,Qt,QDate,QSettings
from qgis.PyQt.QtWidgets import *
from qgis.PyQt.QtGui import QPalette,QColor
from qgis.core import *
from qgis.utils import iface
import qgis.utils
OUT=os.environ['T_OUT']; DARK=os.environ.get('T_DARK')=='1'; OLD=os.environ.get('T_OLD')
log=open(OUT+'/log.txt','w')
def L(*a): print(*a,file=log,flush=True)
def ok(n,c,extra=''): L('PASS' if c else 'FAIL',n,extra)
def pump(s=0.5):
    t=time.time()
    while time.time()-t<s: QApplication.processEvents(); time.sleep(.01)
def flush():
    from qgis.PyQt.QtCore import QCoreApplication,QEvent
    QCoreApplication.sendPostedEvents(None,QEvent.DeferredDelete); pump(.3)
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
    r=QgsVectorLayer('Point?crs=EPSG:4326&field=Source Number:string&field=Source Name:string&field=Source Address:string&field=Activity:string&field=Status:string&field=Affected Site:string','sources','memory')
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
                n='NET%03d-%d'%(i,k+1); w.writerow(['NBCF%03d'%i,'T','X',n,sum(x>-105 for x in d),'']+d+[90]*7); m.writerow([n,n,n,n,'L1800',az,'Outdoor',la,lo])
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
def main():
    win=iface.mainWindow(); win.resize(1500,950)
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
    ok('4 tools',[t.name for t in T.tools]==['Site Circles','Search Group','Cells Interfered Wedge','Source Finder'])
    ok('toolbar',len(T.toolbar.actions())==4); ok('menu',T.menu.menuAction() in iface.pluginMenu().actions())
    if OLD:
        ok('old warning',T.message is not None,T.message.text() if T.message else '')
        shot(win,'old'); T.turn_off([n for n in ('search_group','site_circles','cells_interfered_wedge') if n in qgis.utils.active_plugins]); pump(1)
        ok('old off',qgis.utils.active_plugins==['interference_toolkit'] or not {'search_group','site_circles','cells_interfered_wedge'}&set(qgis.utils.active_plugins),qgis.utils.active_plugins)
    ok('shortcuts',[a.shortcut().toString() for a,_ in T.shortcuts]==['Ctrl+Alt+D','Ctrl+Alt+F','Ctrl+Alt+W','Ctrl+Alt+L'],[a.shortcut().toString() for a,_ in T.shortcuts])
    s,r=data(); csvs(); iface.mapCanvas().setExtent(s.extent()); pump(1)
    sc,sg,cw,sf=T.tools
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
    p=OUT+'/x.csv'; o=QFileDialog.getSaveFileName; QFileDialog.getSaveFileName=staticmethod(lambda *a,**k:(p,'')); d.export_csv(); ok('csv',len(open(p).readlines())==n+1); 
    d.clear_all(); pump(.7); ok('bar cleared',not d.bar.isVisible()); ok('clear',d.shell.header.count.text()=='0')
    # circles
    QMessageBox.question=staticmethod(lambda *a,**k:QMessageBox.Yes); QMessageBox.warning=staticmethod(lambda *a,**k:L('WARN',a[1:]))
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
    cw.show(); w=cw.window; w.c_weekly.set_path(OUT+'/weekly.csv'); w.c_master.set_path(OUT+'/master.csv'); w.c_out.set_path(OUT); w.pace.setCurrentIndex(w.pace.findData('Instant')); w.build(); pump(4)
    L('status',w.status.text()); ok('wedge run',w.status.text().startswith('Done')); shot(w,'wedge')
    exp=sum(1 for i in range(30) for k in range(3) if (i+k)%8>=4 and i%5); wl=w.out['wedge_layer']; ok('one colour for all wedges',wl.renderer().type()=='singleSymbol' and wl.renderer().symbol().color().name()=='#e53935',wl.renderer().type()); ok('wedge count',wl.featureCount()==exp,(wl.featureCount(),exp)); ok('gpkg',bool(w.out['gpkg']),w.out['gpkg_error']); ok('wedge on map',wl.id() in QgsProject.instance().mapLayers())
    # wedge -> circles
    c.refresh_targets(); names=[c.int_combo.itemText(i) for i in range(c.int_combo.count())]; ok('wedge layers offered',{'Interfered Cells (Outdoor)','Interfered Cells'}<=set(names),names)
    ok('new wedges picked by themselves',c.int_combo.currentData()=='l:'+wl.id()); c.tabs.setCurrentIndex(2); c.refresh_schedule(); L('flat',c.sched_flat); ok('priority filled',any(x[5] not in('','0') for x in c.sched_flat))
    c.tree.topLevelItem(0).setSelected(True); c.set_visit('Ongoing'); ok('visit',all(x[8]=='Ongoing' for x in c.sched_flat)); w.close(); pump(1); shot(c,'schedule')
    ok('4 days counts',M.INT_MIN_DAYS==4); ok('visit bar',[p[1] for p in c.visit_bar.parts]==[0,4,0],c.visit_bar.parts)
    c.tree.topLevelItem(0).setSelected(True); c.play_route(); ok('route',playing()==['Route'],playing()); pump(2); win.grab().save(OUT+'/m_route.png'); pump(2); win.grab().save(OUT+'/m_route2.png'); pump(3); ok('idle after route',not Mo._item.timer.isActive())
    cost.sort(); L('paint ms: median %.1f, worst %.1f, frames %d'%(cost[len(cost)//2]*1e3,cost[-1]*1e3,len(cost))); ok('paint is light',cost[len(cost)//2]<.012)
    sw=[a for a in T.menu.actions() if a.text()=='Animations'][0]; sw.setChecked(False); c.do_select(s,feats[7]); d.text_box.setPlainText('booster 1'); d.search(); pump(.1); ok('switch off',playing()==[] and not d.shell.flow.timer.isActive() and d.shell.header.count.text()==str(len(d.matches)),playing()); d.clear_all(); sw.setChecked(True); c.tabs.setCurrentIndex(2)
    p=OUT+'/s.xlsx'; c.export_table(); ok('xlsx',os.path.getsize(p)>1000,c.status.text())
    c.tabs.setCurrentIndex(1); c.save_layer(); ok('save tab',c.status.text().startswith('Saved'),c.status.text())
    c.setup_box.setCollapsed(False); cal=c.date_edit.calendarWidget(); cal.window().show(); shot(cal,'cal'); cal.window().hide() if cal.window() is not win else None; c.date_edit.setFocus(); shot(c,'setup')
    QgsProject.instance().write(); QgsProject.instance().read(OUT+'/proj.qgz'); pump(1); ok('circles after reopen',len(M.circle_layers())==4); ok('choice kept',c.int_combo.currentText()=='Interfered Cells (Outdoor)',c.int_combo.currentText())
    # tools hand work to each other
    s,r=[QgsProject.instance().mapLayersByName(n)[0] for n in ('sites','sources')] if QgsProject.instance().mapLayersByName('sites')[0].featureCount() else data()
    c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id()))
    T.panel.go('cells_interfered_wedge'); g=cw.page; pump(1.2); shot(T.panel,'wedge_page'); shot(win,'wedge_page_win')
    ok('worst sites',g.tree.topLevelItemCount()==len(g.recs)>0 and int(g.tree.topLevelItem(0).text(1))==max(int(g.tree.topLevelItem(i).text(1)) for i in range(g.tree.topLevelItemCount())),len(g.recs))
    ok('planned dates shown',sum(1 for i in range(g.tree.topLevelItemCount()) if g.tree.topLevelItem(i).text(3))>0,g.status.text())
    free=[g.tree.topLevelItem(i) for i in range(g.tree.topLevelItemCount()) if not g.tree.topLevelItem(i).text(3)][:3]; names=[i.text(0) for i in free]
    n0=len(M.circle_layers()); [i.setSelected(True) for i in free]; g.plan(); pump(1); ok('plan from wedges',len(M.circle_layers())==n0+3 and T.panel.current()=='site_circles' and c.tabs.currentIndex()==2,c.status.text()); shot(T.panel,'planned')
    g.plan(); ok('not planned twice',len(M.circle_layers())==n0+3,c.status.text())
    T.panel.go('cells_interfered_wedge'); pump(.6); ok('list knows the new plans',all(any(g.tree.topLevelItem(i).text(0)==n and g.tree.topLevelItem(i).text(3) for i in range(g.tree.topLevelItemCount())) for n in names))
    g.find(); pump(1); ok('find from wedges',T.panel.current()=='search_group' and len(d.matches)==3,(d.status.text(),d.group_box.currentText()))
    ok('search knows sites',sc.is_site(s) and sc.has_circle(d.lookup(0)[1])); sc.select_inside(*d.lookup(0)); pump(1); ok('search to circle',T.panel.current()=='site_circles' and len(c.site_rows)>0,c.status.text())
    c.find_in_search('SITE007',s); pump(.8); ok('circle to search',T.panel.current()=='search_group' and len(d.matches)==1,d.status.text())
    Q=__import__('interference_toolkit.ui.panel',fromlist=['x']); T.panel.go('site_circles'); pump(.1); win.grab().save(OUT+'/m_slide.png'); pump(.6); flush(); ok('slide ends',not T.panel.stack.findChildren(Q.Slide))
    sc.toggle(); ok('same button hides',not T.panel.isVisible()); sc.toggle(); pump(.3); ok('and shows',T.panel.in_front())
    c.combo.setCurrentIndex(0); iface.setActiveLayer(r); sc.plan(['BCF001']); ok('wrong layer explained','Setup' in c.status.text(),c.status.text())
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
    tb=WC.read_table(OUT+'/weekly.csv',1,['Days >-105']); ok('7 daily columns, no average or health',WC.level_columns(tb)==DAYS,WC.level_columns(tb))
    T.panel.open('source_finder'); pump(.5); shot(T.panel,'locate_empty') if not sf.page.found else None
    ok('empty page offers the run',sf.page.run_button.isVisible()==(not sf.page.found)); src=network(); w.c_weekly.set_path(OUT+'/weekly2.csv'); w.c_master.set_path(OUT+'/master2.csv'); w.build(); T.panel.open('source_finder'); t0=time.time()
    while sf.task is not None and time.time()-t0<30: pump(.2)
    w.close(); pump(1); ok('search done',sf.task is None); found=sf.page.found; L('finder %.1f s'%(time.time()-t0),sf.page.status.text(),[(x['rating'],x['score'],x['cells']) for x in found])
    ok('source found',bool(found) and found[0]['rating']!='Weak' and SC2.distance_m(found[0]['place'].y(),found[0]['place'].x(),*src)<500,found and SC2.distance_m(found[0]['place'].y(),found[0]['place'].x(),*src))
    P=QgsProject.instance(); ok('finder layers',len(P.mapLayersByName(SL.POINTS))==1 and not P.mapLayersByName('Source heat map'))
    ok('results replace the run button',not sf.page.run_button.isVisible() and sf.page.plan_button.isVisible()); sf.page.tree.setCurrentItem(sf.page.tree.topLevelItem(0)); sf.page.zoom(); pump(2); shot(win,'finder_win'); shot(T.panel,'finder')
    n0=len(M.circle_layers()); sf.page.plan(); pump(1); ok('plan the source',len(M.circle_layers())==n0+1 and any('Source near' in str(l.customProperty('circle_site')) for l in M.circle_layers()),c.status.text())
    b=found[0]['sites'][0]; T.show_site(b); card=T.card; ok('card without the Sites layer',card.isVisible() and 'dBm' in card.values['Interfered'].text() and card.values['Likely source'].text().startswith(found[0]['rating']) and card.zoom_button.isEnabled() and not card.plan_button.isEnabled(),[v.text() for v in card.values.values()])
    c.refresh_targets(); c.combo.setCurrentIndex(c.combo.findData('l:'+s.id())); c.src_combo.setCurrentIndex(c.src_combo.findData('l:'+r.id())); T.panel.go('site_circles')
    s.removeSelection(); s.selectByIds([next(f.id() for f in s.getFeatures() if f['BCF Name']=='BCF004')]); pump(.5); ok('card follows the map',card.bcf=='BCF004' and 'within' in card.values['Known sources'].text(),(card.bcf,[v.text() for v in card.values.values()]))
    cells=[dict(cell='CELL004-1',bcf='BCF004',days=2,level=-108.,lat=16.,lon=120.58)]; T.history.save('2026WK53',cells); T.refresh_site(); ok('weeks in order',[x['week'] for x in T.history.site('BCF004')]==['2026WK52','2026WK53'] and card.bars.isVisible() and card.state.text().startswith('Clean')); shot(T.panel,'card')
    T.history.save('2026WK53',cells); ok('same week replaced',len(T.history.site('BCF004'))==2)
    dated=any(x for x in sc.planned(['BCF004']).values()); card.plan() if not dated else None; pump(.5); ok('plan from card',not card.plan_button.isEnabled() and card.values['Drive test'].text()!='Not planned',card.values['Drive test'].text())
    P.write(); P.read(OUT+'/proj.qgz'); pump(1); ok('sources after reopen',len(sf.page.found)==len(found) and sf.page.week=='2026WK52',len(sf.page.found))
    sf.start(lambda:([dict(x,outdoor=True,azimuths=[0],band='',days=7) for x in cells],'2026WK53',True,''),OUT,'x'); sf.cancel(); pump(1); ok('cancel',sf.task is None and not sf.page.shell.progress.isVisible(),sf.page.status.text())
    # an empty or weak result must explain itself, and a saved project must not lose it
    far=[dict(cell='C%d'%i,bcf='B%d'%i,days=7 if i<3 else 0,level=-90. if i<3 else -114.,lat=16.+i*.2,lon=120.58,azimuths=[0],outdoor=True,band='L') for i in range(6)]
    def run(cs,during=None):
        sf.start(lambda:(time.sleep(1),(cs,'2026WK54',True,''))[1],OUT,'e%d'%(time.time()*1000)); during and during(); t=time.time()
        while sf.task is not None and time.time()-t<20: pump(.1)
        pump(.3); return sf.page.status.text()
    t=run(far); ok('empty result is explained','nothing wrong' in t and '3 of them interfered on 3 masts' in sf.page.read.text() and sf.page.run_button.isVisibleTo(sf.page),(t,sf.page.read.text())); T.panel.go('source_finder'); pump(.5); shot(T.panel,'locate_none')
    ok('no interfered cell',"No outdoor cell" in run(far[3:])); ok('one mast','Only one mast' in run(far[2:])); ok('no place','None of the cells has a place' in run([dict(x,lat=None,lon=None,azimuths=[],outdoor=False) for x in far]))
    near=[dict(far[0],cell='N%d'%i,bcf='N%d'%i,lat=16+la,lon=120.58+lo,azimuths=[az],level=-100.) for i,(la,lo,az) in enumerate(((0,0,90),(0,.012,270),(.006,.006,180),(-.006,.006,0)))]
    near+=[dict(far[5],cell='Q%d'%i,bcf='Q%d'%i,lat=17+i*.2) for i in range(27)]
    t=run(near,lambda:P.write(OUT+'/renamed.qgz')); ok('project saved during the search',P.fileName().endswith('renamed.qgz') and bool(sf.page.found) and sf.page.week=='2026WK54',(t,sf.page.week))
    ok('weak guesses shown at once',all(x['rating']=='Weak' for x in sf.page.found) and sf.page.tree.topLevelItemCount()==len(sf.page.found)>0 and 'weak guesses' in t,t); pump(.3); shot(T.panel,'locate_weak')
    # real names are long, and one long list must not empty the table
    many=[dict(x,cell='REGION_PROVINCE_TOWN_%s_L1800_%02d'%(x['cell'],k),bcf='LONG_SITE_NAME_IN_A_TOWN_'+x['bcf']) for x in near for k in range(30)]
    t=run(many); ok('long cell lists',sf.page.tree.topLevelItemCount()>0 and max(x['cells'] for x in sf.page.found)>=100 and len(P.mapLayersByName(SL.POINTS))==1,(t,[x['cells'] for x in sf.page.found]))
    P.write(); P.read(OUT+'/renamed.qgz'); pump(.5); ok('explanation after reopen','weak guesses' in sf.page.status.text() and sf.page.read.isVisibleTo(sf.page))
    # daily levels: other dBm columns with dates, compact dates, no dates
    def tab(names,extra): return WC.Table(['Days >-105']+extra+names,[dict([('Days >-105',str(i%8))]+[(h,'-90') for h in extra]+[(h,'-100' if x<i%8 else '-112') for x,h in enumerate(names)]) for i in range(80)])
    D=['2026122%d'%x for x in range(1,8)]; o=['RSRP %d-Dec'%x for x in range(21,28)]
    ok('levels checked with the days',WC.level_columns(tab(D,o),'Days >-105')==D and WC.level_columns(tab(list('ABCDEFG'),o),'Days >-105')==list('ABCDEFG') and WC.level_columns(tab([],o),'Days >-105')==[] and WC.header_dates(D)[0].day==21,(WC.level_columns(tab(D,o),'Days >-105')))
    c=sc.panel; T.card.close_card()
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
