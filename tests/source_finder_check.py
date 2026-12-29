"""Checks the source finder on invented networks with hidden sources.   source_finder_check.py SEED SCENARIO [days]

The invented radio world (loss, antenna, shadowing, busy cells) differs from what the finder assumes.
Scenarios: 0 city, 1 town, 2 rural, 3 city without any source.
"""
import importlib.util, os, sys, time
import numpy as np
p=os.path.join(os.path.dirname(os.path.abspath(__file__)),'..','interference_toolkit','tools','source_finder','core.py')
spec=importlib.util.spec_from_file_location('finder',p); F=importlib.util.module_from_spec(spec); spec.loader.exec_module(F)
seed,sc=int(sys.argv[1]),int(sys.argv[2]); days_only='days' in sys.argv
space,nsrc,trials=[(700,4,14),(1500,4,20),(3000,4,20),(700,0,14)][sc]
rng=np.random.default_rng(seed*10+sc); LAT0,LON0=16.,120.5; KX=F.DEG_M*np.cos(np.radians(LAT0))
rows=[]; near=[]; worst=[]; t0=time.time()
for _ in range(trials):
    n=13 if space<1000 else 11; g=(np.arange(n)-(n-1)/2)*space; x,y=np.meshgrid(g,g)
    P=np.c_[x.ravel(),y.ravel()]+rng.normal(0,space*.22,(n*n,2)); a0=rng.uniform(0,120,len(P)); ext=g[-1]*.75
    src=rng.uniform(-ext,ext,(nsrc,2)); power=rng.uniform(0,20,nsrc); band=rng.integers(0,2,nsrc); on=rng.random((nsrc,7))<.85
    shadow=rng.normal(0,7,(nsrc,len(P))); cells=[]
    for s,(px,py) in enumerate(P):
        for k in range(3):
            az=(a0[s]+120*k)%360
            for b in (0,1):
                quiet=rng.normal(-114.5,2.2); lin=10**((quiet+rng.normal(0,1.2,7))/10)
                for q in range(nsrc):
                    if band[q]!=b: continue
                    dx,dy=src[q]-(px,py); r=max(np.hypot(dx,dy),40); off=abs((np.degrees(np.arctan2(dx,dy))-az+180)%360-180)
                    lv=power[q]-13-37*np.log10(r)-min(12*(off/70)**2,21)+shadow[q,s]+rng.normal(0,2.5)
                    lin=lin+10**((lv+rng.normal(0,3,7))/10)*on[q]
                day=10*np.log10(lin)
                if rng.random()<.03: day=np.maximum(day,rng.uniform(-104,-92)+rng.normal(0,2,7))
                bad=int((day>-105).sum())
                cells.append(dict(cell='C%d-%d-%d'%(s,k,b),bcf='B%d'%s,lat=LAT0+py/F.DEG_M,lon=LON0+px/KX,azimuths=[az],band='L%d'%b,level=F.DAYS_DBM[bad] if days_only else float(np.median(day)),bad=bad))
    found,heat,_s=F.find_sources(cells)
    pos=[((s['lon']-LON0)*KX,(s['lat']-LAT0)*F.DEG_M) for s in found]
    for s,q in zip(found,pos): rows.append((['Weak','Fair','Strong'].index(s['rating']),np.hypot(*(src-q).T).min() if nsrc else 1e9))
    for q in src: near.append(min([np.hypot(*(q-np.array(u))) for u,s in zip(pos,found) if s['rating']!='Weak'] or [1e9]))
    if nsrc:
        cnt=np.zeros(len(P)); np.add.at(cnt,[int(c['bcf'][1:]) for c in cells],[c['bad']>=4 for c in cells])
        worst+=[np.hypot(*(src-P[i]).T).min() for i in np.argsort(-cnt)[:nsrc]]
a=np.array(rows).reshape(-1,2); near=np.array(near); worst=np.array(worst)
print(['city','town','rural','city, no source'][sc],'days' if days_only else 'dBm','seed',seed,'%.1f s a run'%((time.time()-t0)/trials))
for lo,l in((2,'Strong'),(1,'Fair'),(0,'Weak')):
    m=a[:,0]==lo
    if m.any(): print('  %-6s %3d spots  within 500 m %3.0f%%  within 1500 m %3.0f%%'%(l,m.sum(),100*(a[m,1]<500).mean(),100*(a[m,1]<1500).mean()))
if nsrc: print('  sources with a strong or fair spot within 1500 m: %.0f%%   worst sites within 1500 m: %.0f%%'%(100*(near<1500).mean(),100*(worst<1500).mean()))
