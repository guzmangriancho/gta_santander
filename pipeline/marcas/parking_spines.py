"""Opt-in retry of paved parking without a single continuous perimeter."""
from collections import Counter, defaultdict, deque
from functools import lru_cache
from math import tan, radians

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


# Orthophoto-backed mapped-aisle fallback; does not change the original perimeter mode.
VEHICLE = frozenset(('service','residential','unclassified','living_street'))

def connected_aisles(chunks,lot,paved,width=1.85, source=None):
    """Return edges on reachable entrance-to-exit paths and their measured mouth keys.

    Tile-border endpoints must match the global source edge and coordinates.
    Original junctions use the native node ID, never planar line crossings.
    """
    region=lot.buffer(13); inside=lot.buffer(-.22); edges=[]; adj=defaultdict(list); rev=defaultdict(list); gate_in=set();gate_out=set();
    for ck,(c,g) in sorted(chunks.items()):
        nodes={n['id']:n for n in g['nodes']}
        for e in g['edges']:
            if e['structure']!='ground' or e['highway'] not in VEHICLE or e.get('is_shared_pedestrian') or e.get('is_roundabout') or e['width_m'] < width+.25: continue
            if e.get('surface') in ('grass','gravel','dirt','sand','unpaved','ground','grass_paver'): continue
            if source is not None and str(e['osm_id']) not in source: continue
            pts=np.asarray(e['spline_points_local'])+c; L=LineString(pts[:,[0,2]]);
            if L.length<.25 or not region.intersects(L): continue
            # Never certify an unmapped part, an unsupported aisle, steep drop or a raised crossing.
            if np.any(np.abs(np.diff(pts[:,1])) > np.maximum(.06,.30*np.linalg.norm(np.diff(pts[:,[0,2]],axis=0),axis=1))): continue
            lt=L.intersection(inside); local_len=lt.length
            if local_len>.2 and not paved.covers(lt.buffer(width/2+.075,cap_style='flat')): continue
            def key(i,pt):
                n=nodes[i]; return ('seam',e['global_edge_id'],*np.rint(pt*1000).astype(int)) if n['is_chunk_border'] else ('node',ck,i)
            a,b=key(e['from_node'],pts[0]),key(e['to_node'],pts[-1]); idx=len(edges); outside=[not lot.buffer(.85).covers(Point(p)) for p in L.coords];
            edges.append((e,pts,L,a,b,local_len))
            forward=e.get('oneway') in ('forward','bidirectional'); backward=e.get('oneway') in ('reverse','bidirectional')
            if forward: adj[a].append((b,idx));rev[b].append((a,idx))
            if backward: adj[b].append((a,idx));rev[a].append((b,idx))
            # Exterior segments can connect to another interior edge at a boundary node;
            # source gates are based on real crossing, not proximity to an arbitrary center.
            if local_len>.20 and L.crosses(lot):
                if outside[0] and forward: gate_in.add(a)
                if outside[-1] and backward: gate_in.add(b)
                if outside[-1] and forward: gate_out.add(b)
                if outside[0] and backward: gate_out.add(a)
    def walk(start,pos):
        labels=defaultdict(set); q=deque((k,k) for k in start)
        while q:
            node,root=q.popleft();
            if root in labels[node]: continue
            labels[node].add(root); q.extend((b,root) for b,_ in pos[node] if root not in labels[b]);
        return labels
    reach,leave=walk(gate_in,adj),walk(gate_out,rev)
    result=[]
    for i,(e,pts,L,a,b,n) in enumerate(edges):
        if n<.25: continue
        for first,last,route in ((a,b,pts),(b,a,pts[::-1])):
            if not any(k==i and there==last for there,k in adj[first]): continue
            if any(start!=end for start in reach[first] for end in leave[last]): result.append((e,route));
    return result,{'entrances':len(gate_in),'exits':len(gate_out),'native_route_edges':len({e['id'] for e,_ in result})}


@lru_cache(maxsize=128)
def _short_aisle_template(aisle, wid=2.5, depth=5., length=4.6, width=1.85,
                          radius=2.7/tan(radians(33)), nose_out=False):
    """Search bounded gear phases of fixed-radius arcs and verify the swept footprint."""
    rear=-(length-min(1.,length*.23)) if nose_out else -min(1.,length*.23); p0=depth-(rear+length)-.07
    n=181; t=np.linspace(0,np.pi/2,n)
    offsets=np.array([[-width/2,rear],[width/2,rear],[width/2,rear+length],[-width/2,rear+length]])
    h=np.c_[np.sin(t),np.cos(t)]; normal=np.c_[h[:,1],-h[:,0]]
    car=h[:,None,:]*offsets[None,:,1:]+normal[:,None,:]*offsets[None,:,:1]
    tx=-np.diff(np.cos(t),prepend=1)*radius; ty=np.diff(np.sin(t),prepend=0)*radius
    rng=np.random.default_rng(26211)
    for pieces in (3,5,7,9,11,13):
        nudge=.035; min_arc=8
        # Deterministic bounded phases; all motion consists of valid rigid arcs.
        for k in range(5):
            cut=np.sort(rng.integers(2,179,size=(2048,pieces-1)),axis=1); good=(np.diff(np.c_[np.zeros(len(cut)),cut,np.full(len(cut),180)],axis=1).min(1)>=min_arc); cut=cut[good];
            g=2*((np.arange(n)[None,:,None]>=cut[:,None,:]).sum(2)%2)-1
            dx=np.cumsum(g*tx,axis=1); dy=np.cumsum(g*ty,axis=1)
            car_x=car[None,:,:,0]+dx[:,:,None]; car_y=car[None,:,:,1]+dy[:,:,None]
            mx=np.where(np.abs(car_x)>wid/2-nudge,car_y,-999).max(2)
            # Clip the body at the two lateral boundaries; use each edge intersection too.
            nx=np.roll(car_x,-1,axis=2); ny=np.roll(car_y,-1,axis=2); change=nx-car_x
            for rim in (-wid/2+nudge,wid/2-nudge):
                frac=(rim-car_x)/np.where(np.abs(change)>1.e-9,change,1.e-9); inter=np.where((frac>=0)&(frac<=1),car_y+frac*(ny-car_y),-999).max(2); mx=np.maximum(mx,inter)
            cap=np.minimum(p0,np.minimum(-mx-nudge,depth-car_y.max(2)-nudge).min(1))
            floor=-aisle+nudge-car_y.min(axis=(1,2)); margins=cap-floor
            for ii in np.argsort(-margins):
                if margins[ii]<0: break
                y=cap[ii]; poly=sh.polygons(np.stack([car_x[ii],car_y[ii]+y],axis=2)); swept=sh.union_all([sh.box(-width/2,y+rear,width/2,p0+rear+length),*poly]).buffer(.022)
                target_fits=(-aisle+width/2+.02 <= dy[ii,-1]+y <= -width/2-.02)
                if target_fits and sh.union_all([sh.box(-15,-aisle,15,0),sh.box(-wid/2,0,wid/2,depth)]).covers(swept):
                    return swept,(pieces,cut[ii].tolist(),float(y),float(dx[ii,-1]),float(y+dy[ii,-1]))
    return None,None


def detect_ortho_rows(image, center, size, routes):
    """Find recurring transverse divider strikes along native permitted aisles."""
    from scipy.ndimage import map_coordinates, gaussian_filter1d
    from scipy.signal import find_peaks
    from shapely import MultiLineString, get_parts, line_merge
    rgb = np.asarray(image, dtype=float) / 255.
    gray = rgb.mean(2)
    chroma = rgb.max(2) - rgb.min(2)
    pixels = rgb.shape[0]
    scale = pixels / size
    def sample(coords):
        p = pixels*.5+(coords-np.asarray(center))*scale-.5
        return tuple(map_coordinates(a,[p[...,1],p[...,0]],order=1) for a in (gray,chroma))
    ways=defaultdict(list)
    for e in routes:
        if e['oneway']=='bidirectional' and any(q[0]==e['edge'] for q in ways[e['way']]): continue
        coords=np.array(e['coords'])[:,[0,2]]; ways[e['way']].append((e['edge'],LineString(coords),e['width']))
    stripe_reports=[]
    for w,group in sorted(ways.items()):
        merged=line_merge(MultiLineString([r[1] for r in group]),directed=True)
        for g in get_parts(merged):
            poly=np.asarray(g.simplify(.3).coords)
            for e,(a,b) in enumerate(zip(poly[:-1],poly[1:])):
                leng=np.linalg.norm(b-a)
                if leng<10.:continue
                d=(b-a)/leng; normal=np.array([-d[1],d[0]])
                for side in (-1,1):
                    k=normal*side
                    uu=np.arange(2.0,leng-2.,.075); vv=np.arange(1.5,10.4,.10)
                    coords=a+uu[:,None,None]*d+vv[None,:,None]*k
                    yl,cl=sample(coords-.35*d); yr,cr=sample(coords+.35*d); y,chr=sample(coords);
                    p=np.clip((y-np.maximum(yl,yr))-.029,0,None)*(y>.43)*(chr<.16)
                    # Score candidates by highest mean contrast in any continuous 3.8m of their divider.
                    span=38; z=np.c_[np.zeros(len(uu)),np.cumsum(p,axis=1)]; windows=(z[:,span:]-z[:,:-span])/span
                    band_score=gaussian_filter1d(windows.max(1),.70); opens=windows.argmax(1); peaks=find_peaks(band_score,distance=18,prominence=.0025)[0];
                    runs=[]
                    for idx in peaks:
                        if band_score[idx]<.008:continue
                        for spacing in np.arange(2.35,3.101,.05):
                            if opens[idx]*.1+1.5>4.0:continue
                            passing=[]; total=0
                            for t in range(-12,20):
                                xp=uu[idx]+t*spacing; off=int(round((xp-uu[0])/.075));
                                if off<2 or off>len(uu)-3:continue
                                opts=range(off-2,off+3); near=max(opts,key=lambda j:band_score[j]);
                                if band_score[near]<.0075 or abs(int(opens[near])-int(opens[idx]))>11: continue
                                passing.append((t,near)); total+=float(band_score[near]);
                            if len(passing)>=4 and passing[-1][0]-passing[0][0]+1<=len(passing)*1.5:
                                runs.append((total,len(passing),idx,spacing,passing))
                    if not runs: continue
                    _,_,i,pitch,pts=max(runs,key=lambda v:(v[1],v[0],-v[2]));
                    obs=sorted([(round(float(uu[j]),2),round(float(vv[opens[j]]),2),round(float(band_score[j]),4),ii) for ii,j in pts]);
                    if len(obs)<4:continue
                    off=np.median([q[1] for q in obs]);
                    sr=dict(way=w,segment=e,side=side,axis=[a.tolist(),b.tolist()],pitch=round(pitch,2),offset=round(off,2),observed=obs,confidence=round(sum(q[2] for q in obs),3)); stripe_reports.append(sr)
    return stripe_reports


def screen_ortho_bays(image, center, size, stripes, routes, lot, chunks, groups, deck, asphalt):
    """Check measured pairs on the real deck including a fixed-radius reverse-in swept footprint."""
    from scipy.ndimage import map_coordinates
    old=[]; protected=[]; traffic=[]; region=sh.box(*lot.buffer(12.).bounds); expected=[]; anchor=[]; records=[]; pixels=image.shape[0]; rgb=np.asarray(image)/255.
    for ck,(c,g) in chunks.items():
     m=groups[ck];
     for e in g['edges']:
      if e['structure']!='ground':continue
      t=(np.array(e['spline_points_local'])+c)[:,[0,2]]; L=sh.LineString(t)
      if not L.intersects(region):continue
      if e.get('is_shared_pedestrian') or e['highway'] in ('cycleway','footway','pedestrian','path','steps'):
       protected.append(L.buffer(max(.8,float(e['width_m'])/2+.12)));continue
      traffic.append(L.buffer(float(e['width_m'])/2+.028))
     for ff in m[3]:
      if ff[:,4].min()<.64:continue
      t=sh.Polygon(ff[:,[0,2]])
      if t.is_valid and t.area>1.e-7 and t.intersects(region): old.append(t);
    keep=sh.union_all(traffic)
    walk=sh.union_all(protected)
    prior=sh.union_all(old)
    paved=asphalt.buffer(.035)
    inner_lot=lot.buffer(-.12)
    def pix(xy):return pixels*.5+(np.asarray(xy)-np.asarray(center))*(pixels/size)-.5
    def photos(xy):
     a=pix(xy);return np.stack([map_coordinates(rgb[:,:,c],[a[...,1],a[...,0]],order=1) for c in range(3)],axis=-1)
    for st in stripes:
     w=st['way']; a,b=np.asarray(st['axis']); d=(b-a)/np.linalg.norm(b-a); n=np.array([-d[1],d[0]])*st['side']; matches=[e for e in routes if e['way']==w]; width=min(e['width'] for e in matches); front=max(width*.5+.075,min(st['offset'],width*.5+.26));
     for l,h in zip(st['observed'][:-1],st['observed'][1:]):
      wid=h[0]-l[0]
      if h[3]-l[3]!=1 or not 2.5<=wid<=3.10 or min(l[2],h[2])<.020 or not 2.5<=st['pitch']<=3.10:continue
      if abs(l[1]-h[1])>1.55 or front-1.0>min(l[1],h[1]) or max(l[1],h[1])>front+1.55:continue
      org=a+d*(h[0]+l[0])/2+n*front; u=np.array([-wid/2,wid/2,wid/2,-wid/2]); v=np.array([0,0,5,5]); q=org+u[:,None]*d+v[:,None]*n; box=sh.Polygon(q); mark=sh.MultiLineString([[q[0],q[3]],[q[1],q[2]]]);
      if not inner_lot.covers(box): why='outside_lot'
      elif not paved.covers(box): why='incomplete_asphalt'
      elif keep.intersection(box).area>.015 or walk.intersection(box).area>.005: why='circulation_or_crossing'
      elif prior.intersection(mark.buffer(.07)).area>.016: why='existing_paint'
      else:
       grid=org+np.linspace(-wid*.47,wid*.47,15)[:,None,None]*d+np.linspace(.1,4.93,27)[None,:,None]*n; c=photos(grid); veg=(c[...,1]-c[...,0]>.024)&(c[...,1]-c[...,2]>.021); blue=(c[...,2]-c[...,0]>.125)&(c[...,2]-c[...,1]>.09); low=c.mean(2)<.17
       if veg.mean()>.065 or veg[:,-8:].mean()>.125 or low.mean()>.28 or blue.mean()>.065:why='ortho_vegetation_shadow_or_blue'
       else: why='can_test_parking_exit'; expected.append(box)
      records.append(dict(way=w,axis=[a.tolist(),b.tolist()],corners=q.tolist(),nominal_width_m=round(wid,2),front_m=round(front,2),why=why));
      if why=='can_test_parking_exit':anchor.append((records[-1],org,d,n,box,width,wid));
    for rec,org,d,n,box,width,wid in anchor:
     conservative_w=np.floor((wid+1e-5)*20)/20; clearance=np.floor((rec['front_m']+width/2-.025)*10)/10;
     if clearance<4.15: rec['why']='mapped_aisle_below_sweep_search';continue
     s,t=_short_aisle_template(float(clearance),wid=float(conservative_w),nose_out=True);
     if s is None:rec['why']='no_confirmed_swept_exit';continue
     s=to_frame(scale(s,xfact=-1,origin=(0,0)),org,d,n,True); collisions=sh.union_all([q for q in expected if q is not box and box.distance(q)<10.]);
     if not paved.covers(s) or not lot.covers(s):rec['why']='swept_exit_leaves_deck_or_lot';continue
     if walk.intersects(s) or collisions.intersection(s).area>.003:rec['why']='swept_exit_reserved_footprint';continue
     if abs(t[4]+rec['front_m']) > width*.5-1.0:rec['why']='swept_exit_does_not_reach_native_lane';continue
     rec['why']='candidate_full_native_sweep';rec['sweep_params']=t
    return records, deck


def exterior_runs(lot, records):
    """Keep continuous real rows backed by the mapped exterior boundary."""
    options=[]
    for a in records:
     if a['why']!='candidate_full_native_sweep':continue
     xy=np.array(a['corners']); edge=sh.LineString(xy[2:4]);
     if edge.distance(lot.boundary)>.65:continue
     shared=edge.buffer(.65).intersection(lot.boundary)
     if shared.length<edge.length*.92:continue
     options.append(a)
    groups=[]
    for p in options:
     q0=np.asarray(p['corners']);
     group=next((grp for grp in groups if grp[-1]['way']==p['way'] and np.max(np.linalg.norm(np.asarray(grp[-1]['corners'])[[1,2]]-q0[[0,3]],axis=1))<=.25),None)
     if group is None: groups.append([p]);
     else: group.append(p)
    return [g for g in groups if len(g)>=4]


def generate_evidenced_rows(spec, chunks, groups, image, image_reference):
    """Generate review-only outer banks from a frozen georeferenced orthophoto.

    The lot geometry and native graph come from the standard island workflow.
    Each evidence image supplies its square extent, center and verified digest.
    No per-site angles, waypoints or bay polygons are accepted.
    """
    from .parkings import Painter, RoadDeck, WHITE
    cfg=spec['apron_fill']
    lot=Polygon(cfg['verified_outline_world'])
    if image.ndim!=3 or image.shape[0]!=image.shape[1] or image.shape[2]!=3:
        raise ValueError('orthophoto must be square RGB')
    center=np.asarray(image_reference['center'],dtype=float)
    size=float(image_reference['size'])
    if center.shape!=(2,) or not np.isfinite(center).all() or not 20<=size<=1000:
        raise ValueError('invalid orthophoto georeference')
    if not sh.box(*(np.r_[center-size/2,center+size/2])).covers(lot):
        raise ValueError('orthophoto does not cover mapped lot')
    region=sh.box(*lot.buffer(15.).bounds)
    fs=np.concatenate([f for m in groups.values() for f in m[:2]])
    pal=np.array([[.20,.21,.24],[.26,.27,.30]])
    f=fs[(np.abs(fs[:,0,None,6:9]-pal).max(2).min(1)<.004)&(fs[:,:,4].min(1)>.55)]
    d=RoadDeck((f,),region)
    asphalt=sh.union_all(d.polys,grid_size=.002)
    native,proof=connected_aisles(chunks,lot,asphalt.intersection(region).buffer(.045),source=image_reference['native_osm_ways'])
    cfg['directed_access']=proof
    if not native:
        raise ValueError('no directed native entrance-to-exit path')
    routes=[dict(edge=e['id'],way=str(e['osm_id']),width=e['width_m'],oneway=e['oneway'],coords=pts.tolist()) for e,pts in native]
    stripes=detect_ortho_rows(image,center,size,routes)
    rec,deck=screen_ortho_bays(image,center,size,stripes,routes,lot,chunks,groups,d,asphalt)
    cfg['ortho_row_hypotheses']=len(stripes)
    cfg['bay_screen']=dict(Counter(p['why'] for p in rec))
    banks=exterior_runs(lot,rec)
    if not banks:
        raise ValueError('no continuous evidenced perimeter row')
    paint=Painter(deck)
    found=set()
    for bank in banks:
        way=bank[0]['way']
        h=float(np.median([np.median(np.array(e['spline_points_local'])[:,1]) for _,g in chunks.values() for e in g['edges'] if str(e['osm_id'])==way]))
        def xyz(q):
            v=deck.at(q,h,.045,4.1)
            if v is None: raise ValueError('divider has no support on native level')
            return np.array([q[0],v.y,q[1]])
        for b in bank:
            q=np.array(b['corners'])
            for i,j in ((0,3),(1,2)):
                front,back=q[i],q[j]
                key=tuple(np.rint(front*10).astype(int))
                if key in found: continue
                found.add(key)
                shift=(back-front)*.026
                if not paint.polyline([xyz(front+shift),xyz(back-shift)],WHITE):
                    raise ValueError('divider loses height along the deck')
    return paint,sh.Polygon(),0,sum(map(len,banks))
