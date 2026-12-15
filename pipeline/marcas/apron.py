"""Automatic extensions between existing parking connectors on GAME asphalt.

The site selects existing graph ways and the asphalt material, not new paths.
Coordinates of new aisles, reservations and bays are derived at run time.
"""
import numpy as np
import shapely as sh
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import transform


def to_frame(geom, origin, d, n, inverse=False):
    def fn(x, z, *_):
        if inverse:
            return origin[0] + x*d[0] + z*n[0], origin[1] + x*d[1] + z*n[1]
        return (x-origin[0])*d[0] + (z-origin[1])*d[1], (x-origin[0])*n[0] + (z-origin[1])*n[1]
    return transform(fn, geom)


def lines(geom):
    if geom.geom_type == 'LineString':
        return [geom] if geom.length > .05 else []
    return [l for g in getattr(geom, 'geoms', []) for l in lines(g)]


def graph_paths(chunks, way_ids):
    wanted = set(map(str, way_ids))
    return [np.asarray(e['spline_points_local']) + c for c, g in chunks.values() for e in g['edges']
            if str(e.get('osm_id')) in wanted and e.get('structure', 'ground') == 'ground'
            and e.get('length_m', 0.) > .1]


def swept_arc(a, v, sign, toward, radius, length, width):
    """Union of sampled rigid vehicle footprints at a right-angle connection.

    Rear axle at the midpoint of the reference rear axle. Buffer between
    samples bounds the motion omitted by discretization.
    """
    q = np.linspace(0., np.pi/2, 49)
    h = np.column_stack([toward*np.cos(q), sign*np.sin(q)])
    axle = np.column_stack([a-toward*radius+toward*radius*np.sin(q),
                            v+sign*radius*(1-np.cos(q))])
    r = np.column_stack([-h[:, 1], h[:, 0]])
    rear = -min(1., length*.23)
    pts = np.stack([axle+h*long+r*lat for long, lat in ((rear,-width/2),(rear,width/2),
                                                        (rear+length,width/2),(rear+length,-width/2))], axis=1)
    return sh.union_all(sh.polygons(pts)).buffer(.15)


def bay_exit_template(aisle, width, depth, length, vehicle_w, radius):
    """Rigid footprint in the stall plus its aisle with neighbors occupied.

    Find a reverse / forward / reverse turn. The template is checked at each
    actual cell position in either direction; it cannot use nearby stalls.
    """
    free = sh.union_all([sh.box(-12,-aisle,12,0),sh.box(-width/2,0,width/2,depth)])
    rear = -min(1.,length*.23)
    for t1 in np.arange(.26,.72,.02):
        for t2 in np.arange(max(.85,t1+.15),1.48,.04):
            t = np.r_[np.linspace(0,t1,40),np.linspace(t1,t2,50),np.linspace(t2,np.pi/2,45)]
            gear = np.r_[np.full(40,-1),np.ones(50),np.full(45,-1)]
            x = np.cumsum(np.diff(np.cos(t),prepend=1)*-gear*radius)
            y = np.cumsum(np.diff(np.sin(t),prepend=0)*gear*radius)
            h = np.c_[np.sin(t),np.cos(t)]; n = np.c_[-h[:,1],h[:,0]]
            body = np.stack([np.c_[x,y]+h*a+n*b for a,b in ((rear,-vehicle_w/2),
                            (rear,vehicle_w/2),(rear+length,vehicle_w/2),(rear+length,-vehicle_w/2))], axis=1)
            protrudes = np.abs(body[:,:,0]) > width/2-.03
            pivot = -float(body[:,:,1][protrudes].max())-.052
            body[:,:,1] += pivot
            if body[:,:,1].min() < -aisle+.03: continue
            park_y = depth-(rear+length)-.04
            if park_y < -rear+.025 or park_y < pivot: continue
            straight = sh.box(-vehicle_w/2,pivot+rear,vehicle_w/2,park_y+rear+length)
            swept = sh.union_all([straight, *sh.polygons(body)]).buffer(.025)
            if free.covers(swept): return swept
    return None


def plan_apron(asphalt, connectors, seeds, depth, width, aisle, car, protected=()):
    """Pack cells between connected cross aisles in the inferred local frame.

    Protect every verified turn before assigning stalls. A lane needs a link
    at both ends, a continuously clear aisle, and supported whole bay cells.
    Existing longitudinal seed axes take precedence over synthetic spacing.
    """
    connect = [sh.union_all(ls) for ls in connectors]
    lo, v0, hi, v1 = asphalt.bounds
    radius = float(car.get('car_wheelbase_m', 2.7))/np.tan(np.radians(float(car.get('car_max_steer_deg', 33.))))
    length, vehicle_w = float(car.get('car_length_m', 4.6)), float(car.get('car_width_m', 1.85))
    centers = []
    min_depth = max(length+.065,depth-.35)
    spacing = aisle + 2*depth
    safe_spacing = aisle+2*min_depth
    for v in seeds:
        if v0 < v < v1 and all(abs(v-vv) >= spacing - 1.0 for vv in centers):
            centers.append(v)
    if len(centers) < 2:
        return [], [], 0
    # In unseeded bands subdivide only to the size a real aisle and its rows allow.
    sorted_seeds = sorted(centers)
    for va, vb in zip(sorted_seeds, sorted_seeds[1:]):
        k = int((vb-va+.3)//spacing)
        if k > 1:
            centers.extend(np.linspace(va, vb, k+1)[1:-1])
    # Keep map alignments within a fraction of a metre while making room for
    # both rows and the checked aisle. Reject if a tighter lot cannot fit.
    nominal = np.array(sorted(centers))
    adjusted = nominal.copy()
    for _ in range(20):
        for i in range(len(adjusted)-1):
            need = max(0.,safe_spacing+.03 - (adjusted[i+1]-adjusted[i]))/2
            adjusted[i] -= need; adjusted[i+1] += need
        adjusted = np.clip(adjusted,nominal-.5,nominal+.5)
    centers = adjusted
    lanes, reservations = [], list(protected)
    paved = asphalt.buffer(.055)
    # Reserve the existing connector travel lanes; preserve the measured alignment.
    reservations.extend([g.buffer(aisle/2, cap_style='flat') for g in connect])
    for v in sorted(centers):
        cross = LineString([(lo-5,v),(hi+5,v)])
        hits = [g.intersection(cross) for g in connect]
        if any(h.is_empty or h.geom_type != 'Point' for h in hits):
            continue
        a,b = sorted(float(h.x) for h in hits)
        corridor = LineString([(a,v),(b,v)]).buffer(aisle/2, cap_style='flat')
        if not paved.covers(corridor):
            continue
        arcs = [[swept_arc(u,v,side,toward,radius,length,vehicle_w) for side in (-1.,1.)]
                for u,toward in ((a,-1.),(b,1.))]
        good = [[arc for arc in end if paved.covers(arc)] for end in arcs]
        if not all(good):
            continue
        lanes.append((v,a,b))
        reservations.append(corridor)
        reservations.extend(good[0]+good[1])
    reserved = sh.union_all(reservations)
    bays, checked = [], 0
    exit_template = bay_exit_template(aisle,width,min_depth,length,vehicle_w,radius)
    if exit_template is None:
        return lanes, [], 0
    from shapely.affinity import scale, translate
    for v,a,b in lanes:
        for sign in (-1.,1.):
            # Each row starts on the same local phase, so dividers align across rows.
            chain = []
            neighbors = [sign*(vv-v) for vv,_,_ in lanes if sign*(vv-v)>0.]
            row_depth = min(depth, (min(neighbors)-aisle)/2 if neighbors else depth)
            if row_depth < min_depth-1.e-6:
                continue
            u0 = np.ceil((a+aisle/2)/width)*width
            for u in np.arange(u0, b-aisle/2-width+.001, width):
                near = v+sign*aisle/2
                far = near+sign*row_depth
                quad = np.array([[u,near],[u+width,near],[u+width,far],[u,far]])
                foot = Polygon(quad)
                valid = paved.covers(foot) and reserved.intersection(foot).area < .001
                if valid:
                    turn = scale(exit_template,yfact=sign,origin=(0,0))
                    valid = any(paved.covers(translate(scale(turn,xfact=direction,origin=(0,0)),
                                                      xoff=u+width/2,yoff=near)) for direction in (1.,-1.))
                if valid:
                    chain.append(quad)
                elif chain:
                    if len(chain) >= 2: bays.extend(chain)
                    chain = []
                checked += 1
            if len(chain) >= 2: bays.extend(chain)
    return lanes, bays, checked


def draw_bay_marks(paint, bays, xyz, color):
    unique = {}
    for q in bays:
        for i,j in ((0,3),(1,2),(2,3)):
            p,r = q[i],q[j]
            key = tuple(sorted((tuple(np.round(p,5)),tuple(np.round(r,5)))))
            unique[key] = (p,r)
    for p,r in unique.values():
        paint.polyline([xyz(p),xyz(r)],color)


def edge_cells_on_loop(asphalt, corners, gate, aisle, width, depth):
    """Outside the circulation loop, use the actual first edge of paving.

    The real edge must leave a full row in addition to the existing aisle.
    The driveway and intersections are kept free even if they look wide.
    """
    from shapely.geometry.polygon import orient
    p = orient(Polygon(corners),sign=1.)
    out = []
    paved = asphalt.buffer(.055)
    gate_guard = gate.buffer(aisle+depth)
    for a,b in zip(np.array(p.exterior.coords)[:-1],np.array(p.exterior.coords)[1:]):
        ds = np.linalg.norm(b-a); along = (b-a)/ds; n = np.array([along[1],-along[0]])
        footprints = []
        def measure(s):
            c = a+s*along
            ray = LineString([c,c+n*(aisle/2+2*depth)])
            segs = [l for l in lines(paved.intersection(ray)) if l.distance(Point(c))<.04]
            if not segs: return None
            limit = max(np.max((np.asarray(l.coords)-c)@n) for l in segs)-.16
            return limit if limit-depth >= aisle/2 else None
        for s in np.arange(aisle,ds-aisle-width+.001,width):
            e,f = measure(s),measure(s+width)
            if e is not None and f is not None:
                a0,b0 = a+s*along,a+(s+width)*along
                q = np.array([a0+n*(e-depth),b0+n*(f-depth),b0+n*f,a0+n*e])
                foot = Polygon(q)
                if paved.covers(foot) and not gate_guard.intersects(foot):
                    footprints.append(q)
                    continue
            if len(footprints)>=2: out.extend(footprints)
            footprints=[]
        if len(footprints)>=2: out.extend(footprints)
    return out


def generate_single_gate(spec, chunks, groups):
    from .parkings import Painter,RoadDeck,WHITE
    cfg = spec['apron_fill']
    paths = graph_paths(chunks,cfg['loop_ways'])
    closed = [p for p in paths if len(p)>5 and np.linalg.norm(p[0,[0,2]]-p[-1,[0,2]])<.12]
    if len(closed)!=1:
        raise ValueError('single-gate layout needs one existing closed service loop')
    close = LineString(closed[0][:,[0,2]])
    other = [LineString(p[:,[0,2]]) for p in paths if p is not closed[0]]
    gate_candidates = [l for l in other if l.length>5 and l.distance(close)<.1]
    if len(gate_candidates)!=1:
        raise ValueError('a unique existing driveway into the service loop is required')
    gate = gate_candidates[0]
    corners = np.asarray(close.simplify(.85,preserve_topology=False).coords)
    if len(corners)!=5 or not Polygon(corners).is_valid:
        raise ValueError('single-gate planner expects a quadrilateral service loop')
    region = sh.box(*gate.union(close).buffer(10.).bounds)
    faces = np.concatenate([f for grp in groups.values() for f in grp[:2]])
    rgb = np.asarray(cfg['asphalt_rgb'])
    faces = faces[(np.abs(faces[:,0,6:9]-rgb).max(1)<.005)&(faces[:,:,4].min(1)>.55)]
    deck=RoadDeck((faces,),region)
    asphalt=sh.union_all(deck.polys,grid_size=.002).intersection(region)
    depth,width,aisle = [float(spec[k]) for k in ('stall_depth_m','stall_width_m','aisle_width_m')]
    car_w=float(spec.get('car_width_m',1.85))
    if not asphalt.buffer(.055).covers(gate.buffer(car_w/2+.12,cap_style='flat')):
        raise ValueError('the mapped gate has no continuous game asphalt')
    perimeter = edge_cells_on_loop(asphalt,corners,gate,aisle,width,depth)
    origin = corners[:-1].mean(0)
    delta=np.diff(corners,axis=0)
    ds=delta/np.linalg.norm(delta,axis=1)[:,None]
    keep = [gate.buffer(aisle+depth),close.buffer(aisle/2)]
    best = None
    spacing = aisle + 2*depth
    for i,j in ((0,2),(1,3)):
        n=ds[i]-ds[j]; n/=np.linalg.norm(n); d=np.array([n[1],-n[0]])
        tf=lambda p:to_frame(p,origin,d,n)
        connector_lines=[[tf(LineString(corners[k:k+2]))] for k in (i,j)]
        lo=max(ls[0].bounds[1] for ls in connector_lines)
        hi=min(ls[0].bounds[3] for ls in connector_lines)
        for phase in np.arange(0.,spacing,.75):
            seeds=np.arange(lo+aisle/2+phase,hi-aisle/2+.001,spacing)
            lanes,bays,checked=plan_apron(tf(asphalt),connector_lines,seeds,depth,width,aisle,spec,
                                         protected=[tf(p) for p in keep])
            if bays and (best is None or (len(bays),len(lanes))>(len(best[1]),len(best[0]))):
                best=(lanes,bays,d,n)
    if best is None:
        raise ValueError('verified gate but no interior rows with connected aisles')
    lanes,bays,d,n=best
    paint=Painter(deck)
    nominal = float(np.median(closed[0][:,1]))
    xyz=lambda q:np.array([q[0],nominal,q[1]])
    draw_bay_marks(paint,perimeter,xyz,WHITE)
    draw_bay_marks(paint,bays,lambda q:xyz(origin+q[0]*d+q[1]*n),WHITE)
    print('single verified gate, edge-anchored cells:',len(perimeter),'interior cells:',len(bays))
    if paint.skipped:
        raise ValueError(f'whole-cell plan did not survive height sampling ({paint.skipped} strokes)')
    return paint,sh.Polygon(),len(lanes),len(bays)+len(perimeter)


def generate(spec, chunks, groups):
    from .parkings import Painter, RoadDeck, WHITE
    cfg = spec['apron_fill']
    if cfg.get('border_first'):
        from .border_first import generate as generate_border_first
        return generate_border_first(spec,chunks,groups)
    if 'loop_ways' in cfg:
        return generate_single_gate(spec,chunks,groups)
    refs = graph_paths(chunks, cfg['seed_ways'])
    cs = [graph_paths(chunks, group) for group in cfg['connector_ways']]
    if not refs or len(cs) != 2 or not all(cs):
        raise ValueError('apron requires graph seeds and two cross connectors')
    vecs = np.array([p[-1,[0,2]]-p[0,[0,2]] for p in refs])
    vecs = vecs[np.linalg.norm(vecs,axis=1)>5.]
    _, vs = np.linalg.eigh(vecs.T@vecs)
    d = vs[:,-1]; d = d if d[0]>=0 else -d
    n = np.array([-d[1],d[0]])
    origin = np.mean(np.concatenate([p[:,[0,2]] for p in refs]),axis=0)
    xf = lambda xyz: (xyz-origin) @ np.array([d,n]).T
    paths = [[xf(p[:,[0,2]]) for p in ps] for ps in cs]
    connector_lines = [[LineString(p) for p in pp if abs(p[-1,1]-p[0,1]) > abs(p[-1,0]-p[0,0])*1.75] for pp in paths]
    connector_lines.sort(key=lambda ls: np.mean([l.centroid.x for l in ls]))
    a,b = [np.mean([l.centroid.x for l in ls]) for ls in connector_lines]
    seeds = []
    for p in refs:
        uv = xf(p[:,[0,2]])
        du,dv = abs(uv[-1]-uv[0])
        if du < 5 or du < 4*dv: continue
        # Prefer axes already mapped inside the target before extending the others.
        reaches = b-5 > uv[:,0].mean() > a+2
        seeds.append((not reaches, -du, float(uv[:,1].mean())))
    span_v = np.concatenate([p[:,1] for ps in paths for p in ps])
    region = to_frame(sh.box(a-12, min(span_v)-15, b+12, max(span_v)+15), origin,d,n,True)
    faces = np.concatenate([f for grp in groups.values() for f in grp[:2]])
    rgb = np.asarray(cfg['asphalt_rgb'])
    faces = faces[(np.abs(faces[:,0,6:9]-rgb).max(1)<.005)&(faces[:,:,4].min(1)>.55)]
    deck = RoadDeck((faces,), region)
    world_asphalt = sh.union_all(deck.polys,grid_size=.002).intersection(region)
    asphalt = to_frame(world_asphalt,origin,d,n)
    depth,width,aisle = [float(spec[k]) for k in ('stall_depth_m','stall_width_m','aisle_width_m')]
    lanes,bays,checked = plan_apron(asphalt, connector_lines, [v for _,_,v in sorted(seeds)], depth,width,aisle,spec)
    print('verified connector pairs:', len(lanes), 'candidate cells:', checked, 'accepted cells:', len(bays))
    print('lanes:', [(round(v,1),round(a,1),round(b,1)) for v,a,b in lanes])
    if not lanes or not bays:
        raise ValueError('No extension with verified two-end turns and bay footprints')
    paint = Painter(deck)
    xyz = lambda p: np.array([*(origin + p[0]*d + p[1]*n), 0.])[[0,2,1]]
    draw_bay_marks(paint,bays,xyz,WHITE)
    # Clean only the older generator's white marks in the replaced half, including
    # the centre connector. Road and untouched western-row triangles are preserved.
    west = sh.union_all(connector_lines[0]); east = sh.union_all(connector_lines[1])
    u0,v0,u1,v1=west.bounds
    wipe = to_frame(sh.box(u0-aisle/2,v0-3,b+7,v1+6),origin,d,n,True).intersection(world_asphalt)
    return paint, wipe, len(lanes), len(bays)
