"""Large invented territory over many weeks, same physics as experiments/world.py but vectorised, with sources/faults that begin and end."""
import numpy as np
SPACE={"city":700,"town":1500,"rural":3000}; DENS={"city":6/46.6,"town":8/153.,"rural":8/612.}
LIM=-105
def lives(rng,active,days,mean_w,short=.0):
    """begin,end day of causes with `active` on average at any moment. short = share OF BIRTHS that last ~1 week."""
    def L(n): 
        s=rng.random(n)<short
        return np.where(s,rng.exponential(7,n)+1,rng.exponential(mean_w*7,n)+1)
    m=short*8+(1-short)*(mean_w*7+1)
    warm=int(mean_w*7*5); n=rng.poisson(active*(days+warm)/m)
    b=rng.uniform(-warm,days,n); e=b+L(n); k=e>0
    return np.floor(b[k]).astype(int),np.floor(e[k]).astype(int)
class World:
    def __init__(s,seed,area="city",weeks=6,n=30,mean_w=12,short=.3,faults=.05,odd=.03,on=.85,dens=1.,both=0.,fone=0.):
        rng=s.rng=np.random.default_rng([seed,len(area),n,4]); D=s.D=weeks*7; s.weeks=weeks
        sp=SPACE[area]; g=(np.arange(n)-(n-1)/2)*sp; x,y=np.meshgrid(g,g)
        s.P=P=np.c_[x.ravel(),y.ravel()]+rng.normal(0,sp*.22,(n*n,2)); M=len(P)
        a0=rng.uniform(0,120,M)
        s.mast=np.repeat(np.arange(M),6); s.sec=np.tile(np.repeat(np.arange(3),2),M); s.band=np.tile([0,1],3*M)
        s.az=(a0[s.mast]+120*s.sec)%360; C=len(s.mast)
        s.base=10**((rng.normal(-114.5,2.2,C)[:,None]+rng.normal(0,1.2,(C,D)))/10)
        ext=g[-1]; act=DENS[area]*dens*(2*ext/1000)**2
        b,e=lives(rng,act,D,mean_w,short); S=len(b); s.b,s.e=b,e
        s.xy=rng.uniform(-ext,ext,(S,2)); s.sband=rng.integers(0,2,S); pw=rng.uniform(0,20,S)
        s.con=[]   # per source: cell idx, lin contributions (cells x D) before life
        for q in range(S):
            d=s.xy[q]-P; r=np.hypot(*d.T); near=np.nonzero(r<9000)[0]
            sh=dict(zip(near,rng.normal(0,7,len(near))))
            wide=rng.random()<both; idx=np.nonzero(((s.band==s.sband[q])|wide)&(r[s.mast]<9000))[0]; m=s.mast[idx]
            off=np.abs((np.degrees(np.arctan2(d[m,0],d[m,1]))-s.az[idx]+180)%360-180)
            lv=pw[q]-13-37*np.log10(np.maximum(r[m],40))-np.minimum(12*(off/70)**2,21)+np.array([sh[i] for i in m])+rng.normal(0,2.5,len(idx))
            keep=lv>-122; idx,lv=idx[keep],lv[keep]
            s.con.append((idx,10**((lv[:,None]+rng.normal(0,3,(len(idx),D)))/10)*(rng.random(D)<on)))
        # faults (sector, both bands) and odd cells
        s.own=np.zeros((C,D),"f4")-200
        fb,fe=lives(rng,faults*M,D,mean_w,short)
        for i in range(len(fb)):
            k=np.nonzero((s.mast==rng.integers(M))&(s.sec==rng.integers(3)))[0]; k=k[:1] if rng.random()<fone else k; a,z=max(fb[i],0),min(fe[i],D)
            if z>a: s.own[k,a:z]=np.maximum(s.own[k,a:z],rng.uniform(-104,-92)+rng.normal(0,3,(len(k),1))+rng.normal(0,2,(len(k),z-a)))
        ob,oe=lives(rng,odd*C,D,mean_w,short)
        for i in range(len(ob)):
            k=rng.integers(C); a,z=max(ob[i],0),min(oe[i],D)
            if z>a: s.own[k,a:z]=np.maximum(s.own[k,a:z],rng.uniform(-104,-92)+rng.normal(0,2,z-a))
        s.build()
    def window(s,q): return np.arange(s.D)[max(s.b[q],0):min(s.e[q],s.D)]
    def build(s):
        lin=s.base.copy(); best=np.zeros((len(s.mast),s.weeks)); s.cause=np.full(best.shape,-1)
        for q,(idx,c) in enumerate(s.con):
            a,z=max(s.b[q],0),min(s.e[q],s.D)
            if z<=a: continue
            t=np.zeros_like(c); t[:,a:z]=c[:,a:z]; lin[idx]+=t
            w=t.reshape(len(idx),s.weeks,7).mean(2); up=w>best[idx]
            best[idx]=np.where(up,w,best[idx]); s.cause[idx]=np.where(up,q,s.cause[idx])
        day=10*np.log10(lin); own=s.own>=day; s.day=np.maximum(day,s.own)
        s.over=s.day>LIM; s.days=s.over.reshape(-1,s.weeks,7).sum(2); s.bad=s.days>=4
        s.cause[own.reshape(-1,s.weeks,7).sum(2)>=4]=-2      # own fault or odd cell
    def site_bad(s,w): return np.bincount(s.mast,s.bad[:,w],len(s.P))
    def matter(s,w):
        """sources that are the main cause of a bad cell this week"""
        c=s.cause[s.bad[:,w],w]; return np.unique(c[c>=0])
def ms(v): 
    v=np.asarray(v,float); return "%.2f±%.2f(sd %.2f)"%(v.mean(),1.96*v.std(ddof=1)/len(v)**.5,v.std(ddof=1))
