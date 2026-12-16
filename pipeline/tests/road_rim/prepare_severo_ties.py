"""Generate QA paths on the baked mesh, including native approach segments."""
import json
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator


def native_link(rows, source, at_end):
    # Follow the real neighboring road_graph splines in order, including any
    # small segments split at the near side-street crossing.
    native=[np.array(r['spline_points_local'])+source[0] for r in rows]
    p=source[1].copy(); points=[p.copy()]
    while native:
        d=[(np.linalg.norm(v[k,[0,2]]-p[[0,2]]),i,k) for i,v in enumerate(native) for k in (0,-1)]
        m,i,k=min(d)
        if m>.075:break
        v=native.pop(i)
        v=v if k==0 else v[::-1]
        if len(points)==1: points[0][1]=v[0,1]
        points.extend(v[1:]);p=v[-1]
    pts=np.array(points)
    steps=np.r_[0., np.linalg.norm(np.diff(pts[:,[0,2]],axis=0),axis=1).cumsum()]
    return steps[-1],PchipInterpolator(steps,pts,axis=0), (1. if at_end else -1.)


def prepare(out, road_graphs, shifts, secs, locs, sample, north):
    out=Path(out);out.mkdir(exist_ok=True,parents=True)
    A,B,S,Q=locs
    north_point,north_offset,north_end=north
    # Use lateral offsets from the original public roadway. No straight-line
    # extension past the ends of the mapped bridge ways.
    links=[('102856392',0,'70984688',1),('277958330',1,'130013973',0)]
    def ground(p, layers, tol=1.35):
        y=sample(p,layers,p[1]);
        if y is not None and abs(y-p[1])<tol:
            q=p.copy();q[1]=y;return q
        raise RuntimeError(('unsupported route station',p.round(3).tolist(),y))
    routes=[]
    def add_drive(name, points):
        for tag,p in [('forward',points),('reverse',points[::-1])]:
            name1=f'severo-{name}-{tag}'
            routes.append({'id':name1,'points':[q.tolist() for q in p]})
    def link_data(id,c,p,at_end):
        return native_link([e for e in road_graphs[c]['edges'] if str(e['osm_id'])==id],(shifts[c],p),at_end)
    def march(a,b,s=.65):return np.linspace(a,b,int(np.ceil((b-a)/s))+1)
    walk=[]
    for sec,(left,a,right,b) in zip(secs,links):
        pre=link_data(left,a,sec.at(0.),False)
        post=link_data(right,b,sec.at(sec.span),True)
        def loc(t,l):
            if 0.<=t<=sec.span:return sec.point(t,l)
            length,curve,sign=pre if t<0 else post
            z=-t if t<0 else t-sec.span
            p=curve(z); v=sign*curve.derivative()(z)[[0,2]]
            p[[0,2]]+=np.r_[-v[1],v[0]]*l/np.linalg.norm(v)
            return p
        for li,l in enumerate([0.] if sec.i==0 else [-1.68,1.68]):
            # Original asphalt tie, along the actual adjoining ways at both ends.
            tl,tr=(18.,35.) if sec.i==0 else (35.,18.)
            ts=march(-min(pre[0]-.2,tl),sec.span+min(post[0]-.2,tr),2.03)
            points=[ground(loc(t,l),[A]) for t in ts]
            add_drive(f'car-{sec.i}-{li}',points)
        if sec.i==0:
            points=[]
            for t in march(-8.0,sec.span,1.73):
                s=np.clip(t,0,sec.span);l=sec.curb_l(s)+.86
                # Approach sidewalk follows native verge as the road curves.
                if t<0.:l+=.025*min(-t,7.)
                p=loc(t,l);p[1]+=.12;points.append(ground(p,[S,Q,B],.58))
            for d in march(.6,north_end,1.30):
                points.append(ground(north_point(d,1.86),[S,Q],.24))
            for d in (north_end+.6,north_end+1.2):
                p=north_offset(d,1.86);p[1]=62.;points.append(ground(p,[S,Q],.55))
        else:
            points=[]
            for t in march(-28.,sec.span+9.0,1.73):
                p=loc(t,4.72);p[1]+=.12;points.append(ground(p,[S,Q],.76))
        print('walk',sec.i,len(points),points[0].round(2),points[-1].round(2))
        walk.append(points)
    sec=secs[0]; bike=[]; raysets={}
    for delta in (-.94,0.,.94):
        pts=[]
        for t in march(-16.0,sec.span,.56):
            l=sec.cycle_c(t)+delta
            if t<0:p=sec.offset(t,l);p[1]=sec.ys[0]
            else:p=sec.bike_edge(t,l,'out' if delta>0 else 'in')
            pts.append(ground(p,[A,B],.47))
        for d in march(.56,north_end+1.8,.56):
            p=north_offset(d,delta); p[1]=north_point(min(d,north_end),1.)[1]-.04
            pts.append(ground(p,[A,B,Q],.39))
        if delta==0.:bike=pts
        ya=np.array(pts); sy=np.abs(np.diff(ya[:,1])); steps=np.linalg.norm(np.diff(ya[:,[0,2]],axis=0),axis=1)
        print('bike',delta,len(pts),'maximum consecutive elevation',float(sy.max()),'largest XY step',float(steps.max()),'ends',ya[0].round(2),ya[-1].round(2))
        if (sy>.23).any():
            raise RuntimeError(('unexpected step on cycle path', delta,ya[1+np.argmax(sy)].tolist()))
        raysets[str(delta)]=ya.tolist()
    (out/'severo-drive-all.json').write_text(json.dumps(routes,allow_nan=False))
    focus=secs[0].at(secs[0].span*.5).tolist()
    (out/'severo-travel-walk.json').write_text(json.dumps({'routes':[[q.tolist() for q in p] for p in walk]+[[q.tolist() for q in bike[::3]]+[bike[-1].tolist()]],'focus':focus},allow_nan=False))
    (out/'severo-cycle-rays.json').write_text(json.dumps({'routes':raysets,'focus':focus},allow_nan=False))
