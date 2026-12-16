"""Native eastern sidewalk on the north continuation to the next mapped zebra."""
import numpy as np
import shapely as sh
from functools import lru_cache
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon


def emit_approach(sec, source_xy, S, Q, A, terrain, sample, emit, colors):
    # First section is welded to the deck crossfall at the existing assembly
    # station. From there the native width-2 cycle track is retained inboard.
    t0=sec.span
    center=sec.offset(t0,sec.cycle_c(t0))[[0,2]]
    tangent=(sec.at(t0)-sec.at(t0-.1))[[0,2]];tangent/=np.linalg.norm(tangent)
    xy=np.vstack([center,source_xy[1:]])
    st=np.r_[0.,np.linalg.norm(np.diff(xy,axis=0),axis=1).cumsum()]
    fit=PchipInterpolator(st,xy,axis=0)
    spos=148.6
    @lru_cache(maxsize=None)
    def basis(d):
        xy=fit(d); v=tangent if d==0. else fit.derivative()(d); v/=np.linalg.norm(v)
        return xy,np.r_[-v[1],v[0]]
    def offsets(d,l):
        xy,v=basis(d); q=xy+v*l
        return np.r_[q[0],0.,q[1]]
    raw={}
    for d in np.arange(145,151,.35):
        p=[offsets(d,l) for l in [1.25,1.55,1.85,2.15,2.52,2.75]]
        raw[round(d,2)]=[sample(q,[S],62) for q in p]
    keep=[k for k,row in raw.items() if all(a is not None for a in row[1:5])]
    if keep: spos=min(keep)
    print('north sidewalk terminates in native S approach at',spos,'m. Available S sections:',keep)
    uv=np.unique(np.r_[np.linspace(0,spos,int(spos/.7)+1),st[(st>0)&(st<spos)],0.,spos]);
    up=np.array([0.,1.,0.]); cap=sec.bike_edge(t0,sec.curb_l(t0),'out')[1]
    def fit_y(p,base,d):
        old=sample(p,[S],base)
        mix=np.clip((d-(spos-3.5))/3.5,0.,1.)
        return (base*(1-mix)+old*mix) if old is not None else base
    light,fas,bike,stripe,up=colors
    cap_left=sec.bike_edge(t0,sec.drive_out(t0),'in')[1]
    @lru_cache(maxsize=None)
    def grade(d):
        q=offsets(d,.76); guess=terrain.point(q[[0,2]])+.1
        grade=sample(q,[Q],guess)
        if grade is None:grade=sample(q,[A,S],guess)
        return grade if grade is not None else guess
    def cycle(d,l):
        q=offsets(d,l);y=grade(d)
        natural=sample(q,[Q],y)
        if natural is None:natural=y
        if l<-.7:
            street=sample(offsets(d,-1.09),[A],y)
            if street is not None:natural+=(street-natural)*np.clip((-l-.7)/.3,0.,1.)
        dock=cap_left+(cap-cap_left)*(l+1.)/2.
        u=np.clip(d/2.,0.,1.);u=u*u*(3.-2.*u)
        # In the last few metres blend back to native pavement, before the zebra.
        return np.r_[q[0],dock*(1-u)+natural*u,q[2]]
    def point(d,l):
        p=offsets(d,l);p[1]=cycle(d,1.)[1]
        curb=.115*min(d/3.8,(spos-d)/4.5,1.)
        p[1]+=max(0.,curb)-(l-1.)*.008*min(d/2.,1.)
        p[1]=fit_y(p,p[1],d)
        return p
    for a,b in zip(uv,uv[1:]):
        p,q,r,s=[point(d,l) for d,l in [(a,1.),(a,2.82),(b,2.82),(b,1.)]]
        emit(2,[p,q,r,s],light,up)
        aa=q.copy();bb=r.copy()
        aa[1]=min(q[1]-.012,terrain.point(q[[0,2]]));bb[1]=min(r[1]-.012,terrain.point(r[[0,2]]))
        emit(1,[q,aa,bb,r],fas,q-p)
        c1,c2,c3,c4=[cycle(d,l) for d,l in [(a,-1.),(a,1.),(b,1.),(b,-1.)]]
        # Same native footprint as the mapped track, now asphalt rather than
        # the pedestrian material that used to hide the cycle lane.
        emit(0,[c1,c2,c3,c4],bike,up)
        emit(1,[p,c2,c3,s],fas,c1-c2)
        for l in (-.93,-.71):
            if (a+b)*.5>spos-1.3:continue
            lift=up*.009
            emit(3,[cycle(a,l)+lift,cycle(a,l+.047)+lift,cycle(b,l+.047)+lift,cycle(b,l)+lift],stripe,up)
    window=Polygon([offsets(d,-1.)[[0,2]] for d in uv]+[offsets(d,2.82)[[0,2]] for d in uv[::-1]]).buffer(0.)
    return window, point, offsets, spos
