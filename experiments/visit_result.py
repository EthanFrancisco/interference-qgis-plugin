"""Is it worth going back to a circle where the drive test found nothing? Nine invented weeks, 25 circles a week.

Never going back (Fill the week today), going back to every circle that is still interfered, or only to those where nothing
was found. Assumed: a source that is on is found in 60% of the visits, and is off two to five weeks after that.
Usage: python3 experiments/visit_result.py
"""
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "interference_toolkit", "tools", "week_plan"))
import numpy as np
from planner import Ground
from world_weeks import World
def run(seed,area,radius,n,policy,W=9,per=25,detect=.6,fix=(2,6)):
    w=World(seed+500,area,weeks=W,n=n); rng=np.random.default_rng(seed); found={}; visits=[]; wasted=0; again=0; mixed=[0,0]
    end=w.e.copy()
    for wk in range(1,W):
        bad=w.site_bad(wk-1); sites=[dict(at=(w.P[i][1]/111320,w.P[i][0]/111320),score=int(bad[i]),radius=radius,n=i) for i in np.nonzero(bad)[0]]
        act=w.matter(wk-1); G=Ground(sites)
        def has(i): return [q for q in act if np.hypot(*(w.xy[q]-w.P[i]))<=radius]
        held=[(i,r) for i,r,k in visits if k<wk-1 and G.inside((w.P[i][1]/111320,w.P[i][0]/111320),radius/1000)]
        last={i:r for i,r in held}
        for i,r in last.items(): mixed[0]+=1; mixed[1]+=r
        km=radius/1000
        if policy=='now': block=[i for i,_,_ in visits]
        elif policy=='blind': block=[i for i,_,k in visits if k==wk-1]
        else: block=[i for i,r,k in visits if k==wk-1 or r]
        pick=G.shortlist([(w.P[i][1]/111320,w.P[i][0]/111320,km) for i in set(block)],per)
        for c in pick:
            i=c['n']; hit=False; before=any(q in found for q in has(i)) and any(v[0]==i for v in visits)
            for q in range(len(w.b)):
                if w.b[q]<=wk*7+2<w.e[q] and np.hypot(*(w.xy[q]-w.P[i]))<=radius and rng.random()<.85*detect:
                    if q not in found: found[q]=wk; w.e[q]=min(w.e[q],wk*7+7*rng.integers(*fix)); 
                    hit=True
            if any(v[0]==i for v in visits): again+=1; wasted+=before
            visits.append((i,hit,wk))
        w.build()
    return len(found),again,wasted,mixed[0],mixed[1],int(w.bad[:,W-1].sum())
for area,radius,n in (('city',1500,30),('city',1500,50),('town',1500,40),('town',500,40)):
    res={}
    for p in ('now','blind','result'): res[p]=np.array([run(s,area,radius,n,p) for s in range(12)],float)
    print(area,radius,'m,',n*n,'sites');
    for p,a in res.items(): print('   %-7s found %.1f (diff to now %+.1f +/- %.1f)  second visits %.1f, of them to a source found before %.0f%%  bad cells at the end %.0f'%(p,a[:,0].mean(),(a[:,0]-res['now'][:,0]).mean(),1.96*(a[:,0]-res['now'][:,0]).std(ddof=1)/len(a)**.5,a[:,1].mean(),100*a[:,2].sum()/max(1,a[:,1].sum()),a[:,5].mean()))
    m=res['now']; print('   circles still interfered after a visit: %.0f per season-week-sum, source already found in %.0f%%'%(m[:,3].mean(),100*m[:,4].sum()/m[:,3].sum()),flush=True)
