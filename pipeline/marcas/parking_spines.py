"""Opt-in retry of paved parking without a single continuous perimeter."""
import numpy as np
import shapely as sh
from shapely import LineString, Point, Polygon
from shapely.affinity import scale,translate
from pipeline.marcas.apron import to_frame,bay_exit_template,lines

def reversal(r,l,w):
    dis=np.r_[np.linspace(0,np.pi/3,32),np.linspace(np.pi/3,2*np.pi/3,32),np.linspace(2*np.pi/3,np.pi,32)]
    gear=np.r_[np.ones(32),-np.ones(32),np.ones(32)]
    xx=np.cumsum(np.diff(np.sin(dis),prepend=0)*gear*r); yy=np.cumsum(-np.diff(np.cos(dis),prepend=1)*gear*r)
    assert abs(xx[-1])+abs(yy[-1])<1e-7
    axle=np.c_[xx,yy]; h=np.c_[np.cos(dis),np.sin(dis)]; n=np.c_[-h[:,1],h[:,0]]; back=min(1.,l*.23)
    return sh.union_all(sh.polygons(np.stack([axle+a*h+b*n for a,b in ((-back,-w/2),(-back,w/2),(l-back,w/2),(l-back,-w/2))],axis=1))).buffer(.12)

def candidate_spine(paved,lot,routes,mouths,spec,deck):
    dep, width, aisle=(float(spec[k]) for k in ('stall_depth_m','stall_width_m','aisle_width_m'))
    length=float(spec.get('car_length_m',4.6)); w=float(spec.get('car_width_m',1.85)); r=float(spec.get('car_wheelbase_m',2.7))/np.tan(np.radians(float(spec.get('car_max_steer_deg',33.))))
    template=bay_exit_template(aisle,width,dep,length,w,r); turn=reversal(r,length,w); best=[]; record=None
    if template is None:return best,record
    clipped=paved.intersection(lot.buffer(-.24)); entrances_buffer=sh.union_all([p.buffer(aisle+r) for p in mouths]);
    for route in routes:
        line=LineString(route[:,[0,2]]); hits=[q for q in sh.get_parts(line.intersection(lot.boundary)) if q.geom_type=='Point']
        for pt in hits:
            t=line.project(pt)
            for forward in (1,-1):
                if not 0<t-forward*2.2<line.length or not 0<t+forward*3.5<line.length:continue
                pts=[line.interpolate(t+i*forward) for i in (-2.2,-.7,1.4,3.5)];
                if lot.covers(pts[0]) or not all(lot.covers(q) for q in pts[2:]):continue
                org=np.asarray(pt.coords[0]); native=np.asarray([q.coords[0] for q in pts]); face=native[-1]-native[0]; face/=np.linalg.norm(face); perp=np.array([-face[1],face[0]]); local=lambda a:to_frame(a,org,face,perp)
                if np.max(np.abs((native-org)@perp))>.45:continue
                assert local(pt).distance(Point(0,0))<1e-6
                base=local(paved); body=local(clipped)
                if not base.covers(sh.box(-2.2,-w/2-.2,3.5,w/2+.2)):continue
                gate_guard=local(entrances_buffer)
                for end in range(65,17,-2):
                    corridor=sh.box(3.5,-aisle/2,end,aisle/2)
                    if not body.covers(corridor):continue
                    end_zone=next((a for a in (translate(turn,xoff=end),translate(scale(turn,yfact=-1,origin=(0,0)),xoff=end)) if body.covers(a)),None)
                    if end_zone is None:continue
                    branch=[]; nom=float(np.median(route[:,1])); last=None
                    for k in np.linspace(-2.,end,max(12,int(end*2.5))):
                        xz=org+face*k; hit=deck.at(xz,nom if last is None else last,.055,3.0 if last is None else .18)
                        if hit is None:break
                        last=hit.y; branch.append([float(xz[0]),float(hit.y),float(xz[1])])
                    else:
                        endcheck=[]
                        for t in np.asarray(end_zone.exterior.coords)[::max(1,len(end_zone.exterior.coords)//32)]:
                            xz=org+face*t[0]+perp*t[1]; h=deck.at(xz,last,.055,.65)
                            if h is None:break
                            endcheck.append([float(xz[0]),float(h.y),float(xz[1])])
                        else:
                            pending_proof={'corridor':branch,'turn_perimeter_probes':endcheck}
                            endcheck=None
                        if endcheck is not None:continue
                    if len(branch)<max(12,int(end*2.5)):continue
                    free=body.difference(sh.union_all([gate_guard,end_zone.buffer(.25)])); accepted=[]
                    for side in (1,-1):
                        chain=[]; row_sweep=scale(template,yfact=side,origin=(0,0));
                        for u in np.arange(10.,end-7.-width,width):
                            near=side*aisle/2; far=side*(aisle/2+dep); row=np.array([[u,near],[u+width,near],[u+width,far],[u,far]]); cell=Polygon(row)
                            gs=[translate(scale(row_sweep,xfact=sign,origin=(0,0)),xoff=u+width/2,yoff=near) for sign in (1,-1)]
                            good=free.covers(cell) and any(free.covers(g) for g in gs)
                            if good:chain.append(row)
                            elif chain:
                                if len(chain)>=2:accepted.extend(chain)
                                chain=[]
                        if len(chain)>=2:accepted.extend(chain)
                    if len(accepted)>len(best):
                        best=[org+row[:,0,None]*face+row[:,1,None]*perp for row in accepted]; record=pending_proof
                    break
    return best,record
from .border_first import (polygons, wide_body, mapped_mouths, find_gate_ties, prioritize_edges, fit_center)
from .apron import draw_bay_marks, graph_paths


def generate(spec,chunks,groups):
    from pipeline.marcas.parkings import Painter,RoadDeck,WHITE
    cfg=spec['apron_fill']; seed=np.asarray(cfg['seed_world'],float)
    radius=float(cfg['search_radius_m']); region=sh.box(*(np.r_[seed-radius,seed+radius]))
    rgb=np.asarray(cfg['asphalt_rgb']); faces=np.concatenate([f for g in groups.values() for f in g[:2]])
    f=faces[(np.abs(faces[:,0,6:9]-rgb).max(1)<.005)&(faces[:,:,4].min(1)>.55)]
    deck=RoadDeck((f,),region); paved=sh.union_all(deck.polys,grid_size=.002).intersection(region).buffer(.025)
    has_wide_body=True
    try:
        body=wide_body(paved,seed)
        if 'verified_outline_world' in cfg:
            clip=sh.Polygon(cfg['verified_outline_world']).buffer(-.24)
            if not clip.is_valid or clip.is_empty:raise ValueError('invalid verified parking outline')
            parts=[p for p in polygons(body.intersection(clip)) if p.covers(sh.Point(*seed))]
            if len(parts)!=1:raise ValueError('no supported parking body inside mapped outline')
            body=parts[0]
    except ValueError:
        has_wide_body=False
        parts=polygons(paved.intersection(sh.Polygon(cfg["verified_outline_world"]).buffer(-.24)))
        if not parts:raise
        body=max(parts,key=lambda p:p.area)
    depth,width,aisle=[float(spec[k]) for k in ('stall_depth_m','stall_width_m','aisle_width_m')]
    inset=body.buffer(-(depth+aisle/2+.3))
    pieces=polygons(inset.buffer(-4.3).buffer(4.3,quad_segs=10))
    routes=graph_paths(chunks,cfg['entry_ways'])
    mouths=mapped_mouths(body,chunks)
    car_w=float(spec.get('car_width_m',1.85)); car_l=float(spec.get('car_length_m',4.6)); car_r=float(spec.get('car_wheelbase_m',2.7))/np.tan(np.radians(float(spec.get('car_max_steer_deg',33.))))
    layouts=[]
    for part in pieces if has_wide_body else []:
        ring=part.exterior
        if not paved.buffer(.045).covers(ring.buffer(car_w/2+.18)):continue
        gates,_=find_gate_ties(paved,body,ring,routes,aisle,car_w,car_l,car_r)
        if not gates:continue
        outer,sweeps=prioritize_edges(paved,body,ring,gates,aisle,width,depth,spec,mouths)
        if not outer:continue
        lanes,center=fit_center(body,paved,part,ring,outer,gates,sweeps,width,depth,aisle,spec,None)
        layouts.append((outer,center,lanes,gates,'reachable_component'))
    # Alternatively follow a pre-existing drive-through lane, not a guessed
    # dead end. Both original path ends leave the mapped lot, the full native
    # corridor clears a design vehicle, and existing junctions stay clear.
    for instead in sh.get_parts(sh.line_merge(sh.union_all([LineString(r[:,[0,2]]) for r in routes]))):
        if instead.geom_type!='LineString' or instead.is_ring:continue
        full=sh.Polygon(cfg['verified_outline_world']); outside=full.buffer(.65)
        if outside.covers(Point(instead.coords[0])) or outside.covers(Point(instead.coords[-1])):continue
        crossings=instead.intersection(full.boundary); pp=[k for k in sh.get_parts(crossings) if k.geom_type=='Point']
        if len(pp)!=2 or pp[0].distance(pp[1])<12.:continue
        native=lines(instead.intersection(full));
        if len(native)!=1 or not paved.buffer(.045).covers(native[0].buffer(car_w/2+.18,cap_style='flat')):continue
        simplified=native[0].simplify(.12); q=np.asarray(simplified.coords); d=np.diff(q,axis=0); lens=np.linalg.norm(d,axis=1)
        if np.any(lens<.02) or np.any((d[1:]*d[:-1]).sum(1)/(lens[1:]*lens[:-1])<.87):continue
        guard=[*pp,*mouths]; outer,sweeps=prioritize_edges(paved,body,native[0],guard,aisle,width,depth,spec,())
        outer=[v for v in outer if full.buffer(-.24).covers(Polygon(v)) and native[0].buffer(aisle/2-.08).intersection(Polygon(v)).area<.001]
        if outer:layouts.append((outer,[],[],guard,'mapped_through_aisle'))
    if not layouts:
        spine,proof=candidate_spine(paved,sh.Polygon(cfg["verified_outline_world"]),routes,mouths,spec,deck)
        if spine:layouts.append((spine,[],[],[],"mapped_gate_and_checked_turnaround")); cfg["spine_proof"]=proof
    if not layouts:raise ValueError('no validated aisle or turnaround with complete bays')
    outer,center,lanes,gates,method=max(layouts,key=lambda v:len(v[0])+len(v[1])); cfg['trial_layout']=method
    paint=Painter(deck)
    nominal=float(np.median(np.concatenate([p[:,1] for p in routes])))
    draw_bay_marks(paint,outer+center,lambda p:np.array([p[0],nominal,p[1]]),WHITE)
    print('perimeter first: connected gates',len(gates),'mapped mouths reserved',len(mouths),'edge bays',len(outer),'center bays',len(center),
          'interior aisles',len(lanes),'rejected strokes',paint.skipped)
    if paint.skipped:raise ValueError('strokes over the validated plane failed the height check')
    return paint,sh.Polygon(),len(lanes),len(center)+len(outer)
