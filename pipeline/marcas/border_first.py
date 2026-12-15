"""Perimeter-first parking on a measured GTAR surface.

1. Find the wide body of the parking surface and its mapped gate(s).
2. Reserve the gate, the continuous perimeter aisle and its corners.
3. Fit and validate complete bays along the actual surface boundary.
4. Fill remaining interior space with connected aisles and complete bays.
"""
from __future__ import annotations
import numpy as np
import shapely as sh
from shapely.affinity import scale
from shapely.geometry import Point, LineString, Polygon
from shapely.geometry.polygon import orient

from .apron import (bay_exit_template, draw_bay_marks, graph_paths, lines,
                    plan_apron, to_frame)


def polygons(g):
    if g.geom_type == 'Polygon': return [g] if not g.is_empty else []
    return [p for obj in getattr(g,'geoms',[]) for p in polygons(obj)]


def wide_body(asphalt, seed, close_radius=5.2):
    cores=polygons(asphalt.buffer(-close_radius))
    fits=[x for x in cores if x.distance(Point(*seed))<1.]
    if not fits: raise ValueError('site seed is not on one wide paved body')
    core=max(fits,key=lambda q:q.area)
    bodies=polygons(asphalt.intersection(core.buffer(close_radius+.95)))
    return orient(max(bodies,key=lambda q:q.area),sign=1.)


def mapped_mouths(body, chunks):
    kinds={'service','residential','living_street','unclassified','tertiary','secondary','primary',
           'tertiary_link','secondary_link','primary_link'}
    found=[]
    for center,g in chunks.values():
        for e in g['edges']:
            if (e.get('structure')!='ground' or e.get('highway') not in kinds
                    or e.get('is_shared_pedestrian') or e.get('length_m',0.)<4.):continue
            seq=np.asarray(e['spline_points_local'])+center
            path=LineString(seq[:,[0,2]])
            if not path.intersects(body.boundary): continue
            if path.intersection(body).length<1.5 or path.difference(body).length<1.5: continue
            cuts=path.intersection(body.boundary)
            for pt in ([cuts] if cuts.geom_type=='Point' else getattr(cuts,'geoms',[])):
                if pt.geom_type=='Point' and not any(pt.distance(p)<3. for p in found): found.append(pt)
    return found


def find_gate_ties(paved, body, ring, routes, aisle, car_width, car_length=4.6, radius=4.3):
    paths, anchors = [], []
    asphalt=paved.buffer(.055)
    turn90=lambda d:np.array([-d[1],d[0]])
    for raw in routes:
        li=LineString(raw[:,[0,2]])
        xs=li.intersection(body.boundary)
        points=[xs] if xs.geom_type=='Point' else [p for p in getattr(xs,'geoms',[]) if p.geom_type=='Point']
        for pt in points:
            s=li.project(pt)
            l,r=li.interpolate(max(0.,s-1.5)),li.interpolate(min(s+1.5,li.length))
            if body.covers(l)==body.covers(r): continue
            outside,inside=(r,l) if body.covers(l) else (l,r)
            if any(pt.distance(a)<3. for a in anchors):continue
            v=np.asarray(inside.coords[0])-np.asarray(outside.coords[0]); v/=np.linalg.norm(v)
            q=np.asarray(pt.coords[0]); start=np.asarray(outside.coords[0]); options=[]
            for advance in (0.,2.,4.,6.):
                p0=q+v*advance
                for degrees in (0.,14.,-14.,28.,-28.,42.,-42.,60.,-60.,78.,-78.):
                    turn=np.radians(degrees); side=1. if turn>=0 else -1.
                    a=np.linspace(0.,abs(turn),max(2,int(abs(turn)/.025)+1)); perp=turn90(v)*side
                    arc=p0+radius*(np.sin(a)[:,None]*v+(1-np.cos(a))[:,None]*perp)
                    d=np.cos(a[-1])*v+np.sin(a[-1])*perp
                    head=arc[-1]
                    ray=LineString([head,head+d*24.])
                    x=ray.intersection(ring)
                    targets=([x] if x.geom_type=='Point' else list(getattr(x,'geoms',[]))) if not x.is_empty else []
                    for target in sorted([p for p in targets if p.geom_type=='Point'],key=Point(*head).distance):
                        coords=[start,*arc.tolist(),list(target.coords[0])]
                        tie=LineString(coords)
                        if not asphalt.covers(tie.buffer(car_width/2+.18,cap_style='flat')):continue
                        normals = [turn90(w) for w in np.cos(a)[:,None]*v+np.sin(a)[:,None]*perp]
                        # Rear axle follows the arc; check body overhang, not just the centreline.
                        headings=np.cos(a)[:,None]*v+np.sin(a)[:,None]*perp
                        quads=np.stack([arc+u*headings+lateral*np.asarray(normals) for u,lateral in
                                        ((-1.,-car_width/2),(-1.,car_width/2),
                                         (car_length-1,car_width/2),(car_length-1,-car_width/2))],axis=1)
                        if not asphalt.covers(sh.union_all(sh.polygons(quads)).buffer(.035)):continue
                        options.append((tie.length+abs(degrees)*.04,tie))
                        break
            if options:
                anchors.append(pt); paths.append(min(options,key=lambda p:p[0])[1])
    return paths,anchors


def prioritize_edges(paved, body, ring, gates, aisle, width, depth, car, mouths=()):
    length=float(car.get('car_length_m',4.6)); vehicle_w=float(car.get('car_width_m',1.85))
    radius=float(car.get('car_wheelbase_m',2.7))/np.tan(np.radians(float(car.get('car_max_steer_deg',33.))))
    exit_pattern=bay_exit_template(aisle,width,depth,length,vehicle_w,radius)
    if exit_pattern is None: return [],[]
    simplified=orient(body.simplify(.85,preserve_topology=True),sign=1.)
    shell=np.asarray(simplified.exterior.coords)
    paved=paved.buffer(.045)
    gate_guard=sh.union_all([p.buffer(aisle+radius,cap_style='round') for p in (*gates,*mouths)])
    raw=[]
    for a,b in zip(shell[:-1],shell[1:]):
        size=np.linalg.norm(b-a)
        if size<max(14.,2.*radius+2.*width): continue
        along=(b-a)/size; out=np.array([along[1],-along[0]])
        def actual(s):
            p=a+s*along; ray=LineString([p-out*(depth+1.25),p+out*3.5]); start=Point(*ray.coords[0]);
            hits=[v for v in lines(body.intersection(ray)) if v.distance(start)<.075]
            if not hits: return None
            limit=max(np.max((np.asarray(q.coords)-p)@out) for q in hits)
            return limit-.16
        chain=[]
        corner=max(radius+1.,4.5)
        for s in np.arange(corner,size-corner-width+.001,width):
            back_a, back_b=actual(s),actual(s+width)
            valid=False
            if back_a is not None and back_b is not None and abs(back_a-back_b)<.6:
                a0=a+s*along+out*back_a; b0=a+(s+width)*along+out*back_b
                q=np.asarray([a0-out*depth,b0-out*depth,b0,a0]); quad=Polygon(q)
                middle=(q[0]+q[1])/2.
                if paved.covers(quad) and not gate_guard.intersects(quad) and ring.distance(Point(*middle))<aisle/2+1.2:
                    turns=[to_frame(scale(exit_pattern,xfact=k,origin=(0,0)),middle,along,out,True) for k in (1.,-1.)]
                    turns=[g for g in turns if paved.covers(g) and g.intersects(ring)]
                    if turns:
                        chain.append((q,quad,turns)); valid=True
            if not valid:
                if len(chain)>=2:raw.extend(chain)
                chain=[]
        if len(chain)>=2:raw.extend(chain)
    # Keep full adjacent bays occupied while testing each exit. If a tapered
    # corner defeats an exit, leave that cell empty rather than blocking it.
    occ=[x[1] for x in raw]; result=[]; sweeps=[]
    for i,(q,foot,turns) in enumerate(raw):
        others=sh.union_all([p for j,p in enumerate(occ) if j!=i and p.distance(foot)<6.5])
        if others.intersection(foot).area>.008: continue
        good=[p for p in turns if others.intersection(p).area<.006]
        if good:
            result.append(q); sweeps.append(good[0])
    return result,sweeps


def ring_connectors(ring_uv, v_min, v_max, u_min, u_max):
    left,right=[],[]
    for v in np.linspace(v_min+.25,v_max-.25,max(10,int((v_max-v_min)/.5))):
        cross=LineString([(u_min-1.,v),(u_max+1.,v)])
        x=cross.intersection(ring_uv)
        pts=([x] if x.geom_type=='Point' else list(getattr(x,'geoms',[]))) if not x.is_empty else []
        vals=sorted(float(p.x) for p in pts if p.geom_type=='Point')
        if len(vals)>=2:
            left.append((vals[0],v)); right.append((vals[-1],v))
    return ([[LineString(left)],[LineString(right)]] if len(left)>3 else None)


def separate_asymmetric_banks(bays, bay_width, min_depth, gap=.32):
    """Give a short opposing row a visible seam from a long shared back.

    Opposing cells already do not overlap. At a strongly unequal partial
    back-to-back row, inset only the short bank's back, and only if its
    verified car footprint and the standard minimum depth still fit. Aisles
    and all other cells stay unchanged.
    """
    groups={}
    for i,q in enumerate(bays):
        direction=1 if q[2,1]>q[1,1] else -1
        key=(round(float(q[2,1]),4),direction)
        groups.setdefault(key,[]).append(i)
    runs={}
    for key,indices in groups.items():
        runs[key]=[]
        for i in sorted(indices,key=lambda i:bays[i][0,0]):
            if not runs[key] or bays[i][0,0]-bays[runs[key][-1][-1]][0,0]>bay_width+.01:
                runs[key].append([])
            runs[key][-1].append(i)
    result=[q.copy() for q in bays]
    for (edge,direction),seq in runs.items():
        for row in seq:
            if len(row)>5:continue
            xa,xb=bays[row[0]][0,0],bays[row[-1]][1,0]
            for neighbor in runs.get((edge,-direction),[]):
                if len(neighbor)<len(row)*1.85:continue
                na,nb=bays[neighbor[0]][0,0],bays[neighbor[-1]][1,0]
                if min(xb,nb)-max(xa,na)<.75*(xb-xa):continue
                spacing=min(abs(float(bays[i][2,1]-bays[i][1,1]))-min_depth for i in row)
                cut=min(gap,spacing-.008)
                if cut>=.20:
                    for i in row:result[i][2:,1]-=direction*cut
                break
    return result


def fit_center(body,paved,inset,ring,outer,gates,sweeps,width,depth,aisle,spec,preferred_axis=None):
    shell=np.asarray(body.simplify(1.05).exterior.coords)
    vs=np.diff(shell,axis=0); sizes=np.linalg.norm(vs,axis=1)
    origin=np.asarray(inset.centroid.coords[0]); primary=[]
    for i in np.argsort(sizes)[::-1]:
        axis=vs[i]/sizes[i]
        if any(abs(axis@d)>.97 for d in primary):continue
        primary.append(axis)
        if len(primary)>=2:break
    if preferred_axis is not None:
        primary=[preferred_axis]
    outside=sh.union_all([Polygon(q) for q in outer])
    routing=paved.difference(outside.buffer(.018))
    ring_keep=ring.buffer(aisle/2,cap_style='round')
    protected=[ring_keep,*(p.buffer(aisle/2) for p in gates),*sweeps]
    best=None
    for d in primary:
        n=np.array([-d[1],d[0]])
        tf=lambda p:to_frame(p,origin,d,n)
        r=tf(ring); uv=tf(routing)
        u0,v0,u1,v1=r.bounds; width_step=aisle+2*depth
        corridors=ring_connectors(r,v0,v1,u0,u1)
        if corridors is None:continue
        prot=[tf(p) for p in protected]
        for phase in np.arange(.5,width_step,.65 if preferred_axis is not None else 2.):
            seeds=np.arange(v0+aisle/2+phase,v1-aisle/2,width_step)
            lanes,bays,_=plan_apron(uv,corridors,seeds,depth,width,aisle,spec,protected=prot)
            if bays and (best is None or (len(bays),len(lanes))>(len(best[1]),len(best[0]))):
                clean=separate_asymmetric_banks(bays,width,max(float(spec.get('car_length_m',4.6))+.065,depth-.35))
                world=[origin+q[:,0,None]*d+q[:,1,None]*n for q in clean]
                best=lanes,world
    return best if best is not None else ([],[])


def preferred_axis_of_loop(chunks, spec):
    """Reuse the orientation perpendicular to the longer sides of a mapped loop.

    This pins heading only, not positions, lane count, or individual spaces.
    It never takes precedence over the perimeter or vehicle clearances.
    """
    if not spec: return None
    routes=graph_paths(chunks,[spec['loop_way']])
    loops=[p for p in routes if len(p)>5 and np.linalg.norm(p[0,[0,2]]-p[-1,[0,2]])<.12]
    if len(loops)!=1: raise ValueError('preferred centre axis needs one existing closed loop')
    frame=np.asarray(LineString(loops[0][:,[0,2]]).simplify(.85,preserve_topology=False).coords)
    if len(frame)!=5: raise ValueError('cannot read the longer opposing sides of centre-axis loop')
    vs=np.diff(frame,axis=0); length=np.linalg.norm(vs,axis=1)
    a,b=max(((0,2),(1,3)),key=lambda ij:length[ij[0]]+length[ij[1]])
    n=vs[a]/length[a]-vs[b]/length[b]; n/=np.linalg.norm(n)
    return np.array([n[1],-n[0]])


def generate(spec,chunks,groups):
    from .parkings import Painter,RoadDeck,WHITE
    cfg=spec['apron_fill']; seed=np.asarray(cfg['seed_world'],float)
    radius=float(cfg['search_radius_m']); region=sh.box(*(np.r_[seed-radius,seed+radius]))
    rgb=np.asarray(cfg['asphalt_rgb']); faces=np.concatenate([f for g in groups.values() for f in g[:2]])
    f=faces[(np.abs(faces[:,0,6:9]-rgb).max(1)<.005)&(faces[:,:,4].min(1)>.55)]
    deck=RoadDeck((f,),region); paved=sh.union_all(deck.polys,grid_size=.002).intersection(region).buffer(.025)
    body=wide_body(paved,seed)
    if 'verified_outline_world' in cfg:
        clip=sh.Polygon(cfg['verified_outline_world']).buffer(-.24)
        if not clip.is_valid or clip.is_empty:raise ValueError('invalid verified parking outline')
        parts=[p for p in polygons(body.intersection(clip)) if p.covers(sh.Point(*seed))]
        if len(parts)!=1:raise ValueError('no supported parking body inside mapped outline')
        body=parts[0]
    depth,width,aisle=[float(spec[k]) for k in ('stall_depth_m','stall_width_m','aisle_width_m')]
    inset=body.buffer(-(depth+aisle/2+.3))
    pieces=polygons(inset.buffer(-4.3).buffer(4.3,quad_segs=10))
    if len(pieces)!=1: raise ValueError('no single supported perimeter aisle')
    inset=pieces[0]; ring=inset.exterior
    car_width=float(spec.get('car_width_m',1.85))
    if not paved.buffer(.045).covers(ring.buffer(car_width/2+.18)):
        raise ValueError('perimeter route is not continuously supported by existing asphalt')
    routes=graph_paths(chunks,cfg['entry_ways'])
    mouths=mapped_mouths(body,chunks)
    car_l=float(spec.get('car_length_m',4.6))
    car_r=float(spec.get('car_wheelbase_m',2.7))/np.tan(np.radians(float(spec.get('car_max_steer_deg',33.))))
    gates,anchors=find_gate_ties(paved,body,ring,routes,aisle,car_width,car_l,car_r)
    if not gates:raise ValueError('no proven vehicle connection from existing gate to perimeter')
    outer,sweeps=prioritize_edges(paved,body,ring,gates,aisle,width,depth,spec,mouths)
    if not outer:raise ValueError('no complete edge bays fit with the existing gate and perimeter aisle')
    fixed=preferred_axis_of_loop(chunks,cfg.get('preferred_center_axis'))
    lanes,center=fit_center(body,paved,inset,ring,outer,gates,sweeps,width,depth,aisle,spec,fixed)
    if fixed is not None:
        print('preferred centre direction',fixed.round(4).tolist())
    paint=Painter(deck)
    nominal=float(np.median(np.concatenate([p[:,1] for p in routes])))
    draw_bay_marks(paint,outer+center,lambda p:np.array([p[0],nominal,p[1]]),WHITE)
    print('perimeter first: connected gates',len(gates),'mapped mouths reserved',len(mouths),'edge bays',len(outer),'center bays',len(center),
          'interior aisles',len(lanes),'rejected strokes',paint.skipped)
    if paint.skipped:raise ValueError('strokes over the validated plane failed the height check')
    return paint,sh.Polygon(),len(lanes),len(center)+len(outer)
