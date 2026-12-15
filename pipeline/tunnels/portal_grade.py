"""Road-tunnel ties to the receiving deck. Coordinate frame is game X/Y/Z.

The road extends past the visible mouth to a tie on the existing asphalt. Fit
height and tangent at that tie, fading back to the designed grade inboard.
A terrain height under a painted road is not a receiving-deck measurement.
"""
from __future__ import annotations
from dataclasses import dataclass

import numpy as np
from shapely import Point, Polygon, STRtree
from shapely.ops import nearest_points


@dataclass(frozen=True)
class DeckSample:
    y: float
    gradient_xz: tuple[float, float]
    distance_m: float


class RoadDeck:
    def __init__(self, faces, region):
        self.polys, self.planes = [], []
        xmin,zmin,xmax,zmax=region.bounds
        for group in faces:
            xz=group[:,:,[0,2]]; lo=xz.min(1); hi=xz.max(1)
            good=(hi[:,0]>=xmin)&(lo[:,0]<=xmax)&(hi[:,1]>=zmin)&(lo[:,1]<=zmax)&(group[:,:,4].min(1)>.55)
            for f in group[good]:
                tri=f[:,[0,2]]; poly=Polygon(tri)
                if poly.area < 1.e-7 or not region.intersects(poly): continue
                grad=np.linalg.solve(tri[1:]-tri[0],f[1:,1]-f[0,1]); y=f[0,1]
                self.polys.append(poly);self.planes.append((tri[0],float(y),grad))
        self.tree=STRtree(self.polys)

    def at(self, xz, nominal, max_distance=.65, max_height_delta=1.8):
        p=Point(*xz); ids=self.tree.query(p,predicate='dwithin',distance=max_distance)
        candidates=[]
        for i in ids:
            poly=self.polys[i]; dist=poly.distance(p); anchor,y,grad=self.planes[i]
            nearest=np.asarray(nearest_points(poly,p)[0].coords[0]) if dist>1e-7 else xz
            dy_at_face=y+(nearest-anchor)@grad
            if abs(dy_at_face-nominal)>max_height_delta:continue
            if np.linalg.norm(grad)>.34:continue
            # For a sub-millimetre probe outside a triangulated boundary, use
            # that same plane. A remote plane cannot silently add a new road.
            sample=DeckSample(float(y+(xz-anchor)@grad),tuple(grad),float(dist))
            candidates.append((dist,abs(sample.y-nominal),i,sample))
        return min(candidates)[-1] if candidates else None


def quintic(x):
    x=np.clip(x,0.,1.); return x*x*x*(10.+x*(-15.+6.*x))


def clamp_tie(q, y, endpoint, inward, goal_y, slope_in, distance, derivative_in):
    """Height and first derivative at tie are exact; both corrections vanish inboard."""
    if distance<=0.:raise ValueError('portal blend must have positive length')
    stations=inward*(q-q[endpoint]); t=np.clip(stations/distance,0.,1.)
    weight=1.-quintic(t)
    # t*(1-t)^3 has zero height and unit derivative at t=0, and zero
    # height, slope and curvature at t=1. Corrections do not bleed inboard.
    a=goal_y-y[endpoint]; b=slope_in-derivative_in
    return a*weight+b*distance*t*(1.-t)**3


def fit_row(q, row, deck, *, blend=14., required=True, tolerance=.65, height_window=1.8):
    q=np.asarray(q,float); row=np.asarray(row,float); result=row.copy()
    if len(q)<3 or np.any(np.diff(q)<=0.):raise ValueError('portal stations must be strictly increasing')
    width=min(float(blend),(q[-1]-q[0])*.48)
    for end,near,sign in ((0,1,1),(-1,-2,-1)):
        p=row[end,[0,2]]; hit=deck.at(p,row[end,1],max_distance=tolerance,max_height_delta=height_window)
        if hit is None:
            if required:raise ValueError(f'no verified receiving asphalt for tie {p.tolist()} at Y={row[end,1]:.3f}')
            continue
        ds=abs(q[near]-q[end]); direction=(row[near,[0,2]]-p)/ds
        goal_slope=np.asarray(hit.gradient_xz)@direction
        nominal=float((row[near,1]-row[end,1])/ds)
        result[:,1]+=clamp_tie(q,row[:,1],end,sign,hit.y,float(goal_slope),width,nominal)
        if abs(result[end,1]-hit.y)>1.e-8:raise ValueError('portal mismatch after fit')
    return result


def provisional_portal_profile(s, raw, start=None, finish=None, transition=42., offset=4.5):
    """Non-authored OSM fallback: drop from approach level on smooth ramps.

    Arguments start/finish are (asphalt Y, inward derivative). A tunnel-only
    split isn't a portal, so no approach rise is inserted there. This profile
    does not cut terrain, infer a mouth, or claim a measured bore. Use the
    authored generator to make a playable covered tunnel.
    """
    s=np.asarray(s,float); raw=np.asarray(raw,float)
    if len(s)<2 or np.any(np.diff(s)<=0.):raise ValueError('tunnel stations must increase')
    q=s-s[0]; length=float(q[-1]); y=raw-offset
    span=min(float(transition), length*(.49 if start is not None and finish is not None else .92))
    old=y.copy()
    for tie,end,near,side in ((start,0,1,1),(finish,-1,-2,-1)):
        if tie is None:continue
        nominal=(old[near]-old[end])/abs(q[near]-q[end]); dh,ds=map(float,tie)
        y+=clamp_tie(q,old,end,side,dh,ds,span,nominal)
    return y


def tunnel_profiles(nodes, edges, stations, terrain, clearance, offset, transition):
    """Apply terminal ties to whole unbranched OSM tunnel chains, not split edges."""
    from collections import defaultdict
    by_ground=defaultdict(list)
    for n in nodes:
        if n['incident_ground']:
            by_ground[(round(n['x'],2),round(n['z'],2))].append(n)
    adj=[[(eid,st) for eid,st in n['incident_all'] if edges[eid]['structure']=='tunnel'] for n in nodes]

    def anchor(nid, eid, start):
        if len(adj[nid])!=1:return None
        n=nodes[nid]; p=np.asarray([n['x'],n['z']]); p2=np.asarray(edges[eid]['pts_w2d'][1 if start else -2]); d=p2-p
        if np.linalg.norm(d)<1.e-7:return None
        d/=np.linalg.norm(d)
        for other in by_ground[(round(p[0],2),round(p[1],2))]:
            if other['layer']!=0:continue
            for si,si_start in other['incident_ground']:
                sr=edges[si]
                if sr['structure']!='ground':continue
                if sr.get('oneway') and edges[eid].get('oneway') and si_start==start:continue
                v=np.asarray(sr['pts_w2d'][1 if si_start else -2])-p
                if v@d < -.78*max(np.linalg.norm(v),1.e-7):
                    y0,y1=terrain.sample_mesh_tri_xz_batch([tuple(p),tuple(p-d*.50)])
                    return float(y0)+clearance,float(np.clip((y0-y1)/.50,-.24,.24))
        return None

    result={}; used=set()
    for nid,inc in enumerate(adj):
        if len(inc)==2:continue
        for eid,start in inc:
            if eid in used:continue
            first=(nid,eid,start); chain=[]; end=nid
            while eid not in used:
                used.add(eid); e=edges[eid]; end=e['to_node'] if start else e['from_node']; chain.append((eid,start))
                more=[a for a in adj[end] if a[0]!=eid]
                if len(adj[end])!=2 or not more:break
                eid,start=more[0]
            a=anchor(*first); b=anchor(end,chain[-1][0],not chain[-1][1]); q=[]; h=[]; slices=[]
            for i,forward in chain:
                st=np.asarray(edges[i]['s_arr'],dtype=float); y=np.asarray(stations[i],dtype=float)
                if not forward:st=st[-1]-st[::-1]; y=y[::-1]
                if q:
                    st=st+q[-1]; slices.append(slice(len(q)-1,len(q)-1+len(st))); q.extend(st[1:]); h.extend(y[1:]);
                else:
                    slices.append(slice(0,len(st))); q.extend(st); h.extend(y)
            span=q[-1]-q[0]
            # A short raw way cannot fit a buried floor and two ramps. If
            # both receivers exist, emit only a continuous provisional tie;
            # do not invent a steep dip or imply a playable tunnel structure.
            # For one known endpoint, leave short underpasses to authoring.
            if a and b and span<transition*2.:
                t=np.asarray(q)/span
                limit=abs((b[0]-a[0])/span)+.02
                m0=np.clip(a[1],-limit,limit)*span; m1=np.clip(-b[1],-limit,limit)*span
                profile=(2*t**3-3*t**2+1)*a[0]+(t**3-2*t**2+t)*m0+(-2*t**3+3*t**2)*b[0]+(t**3-t**2)*m1
                # A shallow dip keeps it on a distinct level where possible.
                # Bound the added grade and keep zero derivative at both ties.
                depth=min(offset+clearance,.11*span/3.08)
                profile-=depth*(16*t**2*(1-t)**2)
            else:
                if span<transition*.72:a=b=None
                profile=provisional_portal_profile(q,h,a,b,transition=transition,offset=offset)
            for (i,forward),sl in zip(chain,slices):
                result[i]=profile[sl].copy() if forward else profile[sl][::-1].copy()
    for e in edges:
        if e['structure']=='tunnel' and e['id'] not in result:
            # Closed loops have no terminal surface receiver.
            result[e['id']]=np.asarray(stations[e['id']],dtype=float)-offset
    return result


