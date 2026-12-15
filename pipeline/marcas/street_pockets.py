"""Evidence-driven curbside parking pocket generator.

Input evidence: an OSM parking polygon mapped over a sidewalk strip next to a
modeled carriageway, the baked GTAR/GTAP meshes, the native road graph and the
raw OSM extracts (crossings). The generator measures the cross-section, welds
a new pocket to the exact existing asphalt edge, keeps a continuous walkway,
protects junction mouths and crossings, rejects any special surface (cycle
lanes, plazas) inside the strip, and paints only bays whose turn template fits
on real pavement. Every failure rejects with a named reason. It never invents
access, paint colors or geometry beyond the mapped strip.
"""
from pathlib import Path
from collections import Counter
import json, hashlib, xml.etree.ElementTree as ET
import shapely as sh
from shapely import Point, Polygon, LineString, box, union_all, get_parts
from shapely.affinity import scale, translate
import numpy as np
from pyproj import Transformer
from pipeline.interchanges.perimetro import get, mesh, group_bytes
from pipeline.interchanges.arcen import mesh_parts
from pipeline.tunnels.geometry import triangles, orient_face
from pipeline.tunnels.mesh_io import clip_triangles, encode_chunks, read_chunks, Terrain
from pipeline.marcas.parkings import RoadDeck, Painter, WHITE
from pipeline.marcas.apron import to_frame, bay_exit_template, draw_bay_marks

MIN_RUN_M = 13.5
MIN_WALK_M = 1.80
TAPER_M = 6.0
BAY_W, BAY_D = 2.5, 5.0
STEP = 0.75

class Reject(Exception):
    """Named, explainable rejection: str(self) is the reason key."""

def rect_frame(poly, road_union):
    rect = poly.minimum_rotated_rectangle
    pts = np.asarray(rect.exterior.coords[:-1])
    dif = np.roll(pts, -1, axis=0) - pts
    lens = np.linalg.norm(dif, axis=1)
    best = None
    for k in np.argsort(-lens)[:2]:
        vec = dif[k] / lens[k]
        V = np.array([-vec[1], vec[0]])
        if (np.asarray(poly.centroid.coords[0]) - pts[k]) @ V < 0: V = -V
        dist = road_union.distance(Point(*(pts[k] + vec * lens[k] / 2 + V * 1.0)))
        if best is None or dist < best[0]:
            best = (dist, pts[k], vec, V, lens[k])
    _, org, U, V, L = best
    return org, U, V, L

def clip_walk_faces(faces, mask):
    """Split vertical curb/skirt faces at the cut rather than keeping a strip
    that straddles it. Planar sidewalk faces keep ordinary XY clipping.
    """
    xz = faces[:, :, [0, 2]]
    u, v = xz[:, 1] - xz[:, 0], xz[:, 2] - xz[:, 0]
    flat = np.abs(u[:, 0]*v[:, 1] - u[:, 1]*v[:, 0]) < 2e-9
    ordinary = clip_triangles(faces[~flat], lambda _: mask, mask.buffer(.003))
    untouched, split = [], []
    expanded = mask.buffer(.003)
    for tri in faces[flat]:
        xy = tri[:, [0, 2]]
        ii, jj = max(((0, 1), (1, 2), (0, 2)), key=lambda pp: np.linalg.norm(xy[pp[1]]-xy[pp[0]]))
        length = np.linalg.norm(xy[jj]-xy[ii])
        if length < 1e-7:
            if not expanded.covers(Point(*xy[0])):
                untouched.append(tri)
            continue
        line = LineString([xy[ii], xy[jj]])
        if not expanded.intersects(line):
            untouched.append(tri)
            continue
        vec = (xy[jj]-xy[ii])/length
        def station(row):
            return float((row[[0, 2]]-xy[ii])@vec)
        def trim(rows, lim, sign):
            selected = []
            for a, b in zip(rows, rows[1:] + rows[:1]):
                sa, sb = station(a)-lim, station(b)-lim
                if sa*sign >= 0:
                    selected.append(a)
                if (sa*sign >= 0) != (sb*sign >= 0):
                    selected.append(a + (b-a)*sa/(sa-sb))
            return selected
        for piece in get_parts(line.difference(expanded)):
            if piece.geom_type != 'LineString' or piece.length < 1e-7:
                continue
            ends = (np.asarray(piece.coords)[[0,-1]]-xy[ii])@vec
            rows = trim(trim(list(tri), min(ends), 1), max(ends), -1)
            for i in range(1, len(rows)-1):
                t = np.asarray([rows[0], rows[i], rows[i+1]])
                if np.linalg.norm(np.cross(t[1,:3]-t[0,:3], t[2,:3]-t[0,:3])) > 1e-9:
                    split.append(t)
    return np.concatenate([ordinary, np.asarray(untouched+split).reshape(-1,3,faces.shape[-1])])

def prepare_site(base, osm_dir, chunk, world_poly, way_id):
    """Measure-only pass: build the frame and guards for one mapped polygon."""
    d, g, c = get(base, chunk)
    G = mesh(base, chunk)
    poly = Polygon(world_poly)
    area = box(*poly.buffer(18).bounds)
    native = RoadDeck(G[:2], area); walk = RoadDeck((G[2],), area)
    A = union_all(native.polys, grid_size=.002); Q = union_all(walk.polys, grid_size=.002)
    org, U, V, L = rect_frame(poly, A)
    fn = lambda shape: to_frame(shape, org, U, V)
    bounds = fn(poly)
    t0, t1 = bounds.bounds[1], bounds.bounds[3]
    s0, s1 = bounds.bounds[0], bounds.bounds[2]
    # Orient the frame so the feeding carriageway lies on the +t side.
    Al0 = fn(A); mid = (s0 + s1) / 2
    if Al0.distance(Point(mid, t0 - 3.)) < Al0.distance(Point(mid, t1 + 3.)):
        org = org + U * L + V * (t0 + t1); U = -U; V = -V
        fn = lambda shape: to_frame(shape, org, U, V)
        bounds = fn(poly); t0, t1 = bounds.bounds[1], bounds.bounds[3]; s0, s1 = bounds.bounds[0], bounds.bounds[2]
    world = lambda s, t: org + U * s + V * t
    # Native junction mouths near the strip, in the local frame.
    junctions = []
    for n in g['nodes']:
        q = Point(*((np.asarray(n['pos_local']) + c)[[0, 2]]))
        if n['is_intersection'] and not n['is_chunk_border'] and q.distance(poly) < 30:
            a = np.asarray(q.coords[0]); junctions.append([float((a - org) @ U), float((a - org) @ V)])
    # OSM crossing ways near the strip.
    ref = json.load(open(base / 'datos_reales/island_blueprint.json'))
    ox, oz = ref['coordinate_reference_system']['source_origin_e_n_m']
    C = Transformer.from_crs(4326, 25830, always_xy=True)
    paths = []
    for fp in sorted(Path(osm_dir).glob('celda-*.osm')):
        root = ET.parse(fp).getroot(); loc = {}
        for e in root.findall('node'):
            x, y = C.transform(float(e.get('lon')), float(e.get('lat')))
            loc[e.get('id')] = np.array([x - ox, oz - y])
        for e in root.findall('way'):
            tags = {t.get('k'): t.get('v') for t in e.findall('tag')}
            if tags.get('footway') != 'crossing': continue
            cs = [loc[t.get('ref')] for t in e.findall('nd') if t.get('ref') in loc]
            if len(cs) > 1 and LineString(cs).distance(poly) < 30:
                paths.append([[float((a - org) @ U), float((a - org) @ V)] for a in cs])
    guard = union_all([Point(x, z).buffer(5.5) for x, z in junctions] +
                      [LineString(p).buffer(2.1) for p in paths]) if junctions or paths else Polygon()
    # Special GTAP surfaces (cycle lanes, plazas, greens) inside the strip.
    P = read_chunks(d / 'pedestrian_mesh.bin', b'GTAP')[0]; P[:, :, :3] += c
    special = union_all([Polygon(t[:, [0, 2]]) for t in P
                         if Polygon(t[:, [0, 2]]).is_valid and Polygon(t[:, [0, 2]]).area > 1e-7
                         and Polygon(t[:, [0, 2]]).intersects(box(s0 - 1, t0 - 1, s1 + 1, t1 + 6))
                         and not np.allclose(t[0, 6:9], [.85, .77, .66], atol=.03)], grid_size=.001)
    # Per-station measurement, in the local frame.
    Al = fn(A); Ql = fn(Q)
    stations = np.arange(s0 + 3., s1 - 3., STEP)
    rows = []
    for s in stations:
        line = LineString([(s, t1 - 2.), (s, t1 + 14.)])
        road_parts = [w for w in get_parts(Al.intersection(line)) if w.geom_type == 'LineString' and w.length > .5]
        edge = None
        for w in road_parts:
            vv = np.asarray(w.coords); cand = float(vv[:, 1].min())
            if edge is None or cand < edge: edge = cand
        walkw = Ql.intersection(LineString([(s, t0 - 12), (s, t0 + .01)])).length
        blocked = guard.intersects(box(s - .4, t0, s + .4, t1 + 2.5))
        rows.append(dict(s=float(s), edge=edge, walk=float(walkw), blocked=bool(blocked)))
    return dict(chunk=chunk, way=way_id, world=list(map(list, world_poly)), org=org.tolist(), U=U.tolist(), V=V.tolist(),
                L=float(L), t0=float(t0), t1=float(t1), junctions=junctions, crossing_paths=paths,
                special_area_m2=float(special.intersection(to_frame(box(s0, t0, s1, t1 + 2), org, U, V, True)).area), stations=rows)

def usable_run(site):
    ok = []
    for r in site['stations']:
        ok.append(r['edge'] is not None and not r['blocked'] and r['walk'] >= MIN_WALK_M)
    runs = []; start = None
    for i, v in enumerate(list(ok) + [False]):
        if v and start is None: start = i
        if not v and start is not None: runs.append((start, i)); start = None
    if not runs: raise Reject('no_continuous_guarded_run')
    k0, k1 = max(runs, key=lambda q: q[1] - q[0])
    run = [r for r in site['stations']][k0:k1]
    length = (k1 - k0) * STEP
    if length < MIN_RUN_M: raise Reject('run_below_min:%.1fm' % length)
    if any(r['edge'] is None for r in run): raise Reject('no_continuous_road_edge')
    # Curved frontage: the carriageway edge must follow a straight line in the
    # strip frame; a loop or bend needs a different, reviewed intervention.
    es = [(r['s'], r['edge']) for r in run if r['edge'] is not None]
    fit = np.polyfit([e[0] for e in es], [e[1] for e in es], 1)
    resid = max(abs(e[1] - np.polyval(fit, e[0])) for e in es)
    if resid > .75: raise Reject('curved_frontage:%.2fm' % resid)
    if site['special_area_m2'] > .01: raise Reject('special_surface_in_strip:%.2fm2' % site['special_area_m2'])
    return float(run[0]['s']), float(run[-1]['s']), max(r['edge'] for r in run)

def build(base, out, site, extra_gaps=()):
    out = Path(out); out.mkdir(parents=True, exist_ok=True)
    run0, run1, edge_max = usable_run(site)
    chunk = site['chunk']; d, g, c = get(base, chunk)
    f = d / 'roads_mesh.bin'; raw = f.read_bytes(); orig = mesh(base, chunk)
    ground = Terrain(d / 'terrain_mesh.bin', c)
    org = np.asarray(site['org']); U = np.asarray(site['U']); V = np.asarray(site['V'])
    t0, t1 = site['t0'], site['t1']
    poly = Polygon(site['world']); area = box(*poly.buffer(18).bounds)
    native = RoadDeck(orig[:2], area); walk = RoadDeck((orig[2],), area)
    fn = lambda shape: to_frame(shape, org, U, V)
    A = fn(union_all(native.polys, grid_size=.002)); Q = fn(union_all(walk.polys, grid_size=.002))
    world = lambda s, t: org + U * s + V * t
    t_far = t0 + .30; inner = edge_max + 1.25
    outline = Polygon([(run0, inner), (run0 + TAPER_M, t_far), (run1 - TAPER_M, t_far), (run1, inner)])
    new = outline.difference(A)
    if new.geom_type != 'Polygon' or new.area < 8: raise Reject('pocket_outline_degenerate')
    if new.intersection(A).area > 1e-7 or A.distance(new) > 1e-6: raise Reject('pocket_not_welded_to_road')
    widths = []
    for s in np.arange(run0 + TAPER_M, run1 - TAPER_M, 1.):
        widths.append(Q.difference(new).intersection(LineString([(s, t0 - 12), (s, t0 + .01)])).length)
    if min(widths) < MIN_WALK_M: raise Reject('walkway_below_min:%.2fm' % min(widths))
    scoped = lambda faces, region: [Polygon(t[:, [0, 2]]) for t in faces if region.intersects(Polygon(t[:, [0, 2]])) and Polygon(t[:, [0, 2]]).is_valid and Polygon(t[:, [0, 2]]).area > 1e-7]
    mask = fn(new) if False else to_frame(new, org, U, V, True)
    existing = union_all(scoped(orig[3], mask.buffer(9.)), grid_size=.001)
    if mask.intersection(existing).area > .001: raise Reject('existing_markings_in_strip')
    P = read_chunks(d / 'pedestrian_mesh.bin', b'GTAP')[0]; P[:, :, :3] += c
    other = union_all(scoped(P, mask), grid_size=.001)
    overlap = mask.intersection(other).area
    if overlap > .01: raise Reject('special_surface_in_strip:%.2fm2' % overlap)
    seam = new.boundary.intersection(A.boundary)
    lines = [l for l in get_parts(seam) if l.geom_type == 'LineString' and l.length > 1e-6]
    if sum(l.length for l in lines) < .5 * (run1 - run0): raise Reject('seam_too_short')
    ends = (new.bounds[0], new.bounds[2])
    def atedge(s):
        hit = A.intersection(LineString([(s, t1 - 2.), (s, t1 + 12.)]))
        q = [e.bounds[1] for e in get_parts(hit) if e.geom_type == 'LineString' and e.length > .10]
        if not q: raise Reject('no_road_edge_at:%.1f' % s)
        v = min(q); p = world(s, v); h = native.at(p, ground.point(p) + .10, .045, .45)
        if h is None: raise Reject('no_road_height_at:%.1f' % s)
        return v, h.y
    def outer(s):
        if s < run0 + TAPER_M: return t_far + (inner - t_far) * (run0 + TAPER_M - s) / TAPER_M
        if s > run1 - TAPER_M: return t_far + (inner - t_far) * (s - (run1 - TAPER_M)) / TAPER_M
        return t_far
    def calc(s, t):
        edge, y = atedge(s); out_ = outer(s); p = world(s, out_)
        curb = walk.at(p, y + .15, .10, .55); k = 0.
        if curb is not None and edge - out_ > .75:
            k = float(np.clip((curb.y - .14 - y) / (edge - out_), -.027, .019))
        return y + max(0., edge - t) * k
    UP = np.array([0., 1., 0.]); color = np.array([.26, .27, .30, 1.])
    pavement = []; curbs = []; clearance = []; seam_heights = []
    ss = np.unique(np.concatenate([np.linspace(*ends, int(np.ceil((ends[1] - ends[0]) / .65)) + 1),
                                   [run0 + TAPER_M, run1 - TAPER_M], *[np.array(l.coords)[:, 0] for l in lines]]))
    for i in range(len(ss) - 1):
        u, v = ss[i:i + 2]
        if v - u < 1e-7: continue
        for sub in triangles(new.intersection(box(u, t0 - .2, v, inner + .2))):
            vv = []
            for s, t in sub:
                q = world(s, t); y = calc(s, t); vv.append([q[0], y, q[1]])
                # Vertices on the curb line are backed by the curb cladding, not exposed.
                if abs(t - outer(s)) > .05: clearance.append((y - ground.point(q), float(s), float(t)))
                if abs(t - atedge(s)[0]) < .002:
                    expected = native.at(q, y, .014, .3)
                    if not expected: raise Reject('seam_probe_lost')
                    seam_heights.append(abs(y - expected.y))
            r = np.asarray(vv); r = orient_face(r, UP, godot=True)
            pavement.append(np.c_[r, np.broadcast_to(UP, (3, 3)), np.broadcast_to(color, (3, 4))])
        mid = (u + v) * .5
        if atedge(mid)[0] - outer(mid) < .04: continue
        q = [world(s, outer(s)) for s in (u, v)]; bot = [calc(s, outer(s)) for s in (u, v)]; top = []
        for xy, y in zip(q, bot):
            h = walk.at(xy, y + .16, .08, .55); top.append(h.y if h else y)
        if min(y - z for y, z in zip(top, bot)) < -.025 or max(y - z for y, z in zip(top, bot)) > .29:
            raise Reject('curb_height_out_of_range')
        rv = np.array([[q[0][0], bot[0], q[0][1]], [q[1][0], bot[1], q[1][1]], [q[1][0], top[1], q[1][1]], [q[0][0], top[0], q[0][1]]])
        norm = np.array([V[0], 0, V[1]])
        for sel in ([0, 1, 2], [0, 2, 3]):
            if np.linalg.norm(np.cross(rv[sel[1]] - rv[sel[0]], rv[sel[2]] - rv[sel[0]])) < 1e-7: continue
            r = orient_face(rv[sel], norm, godot=True)
            curbs.append(np.c_[r, np.broadcast_to(norm, (3, 3)), np.broadcast_to([.62, .60, .56, 1.], (3, 4))])
    worst = sorted(clearance)[:6]
    if worst[0][0] < .01: raise Reject('terrain_clearance:%.3fm at %s' % (worst[0][0], [(round(a,2), round(b,2)) for _, a, b in worst]))
    if not seam_heights: raise Reject('seam_no_samples')
    if max(seam_heights) >= .004: raise Reject('seam_height_mismatch:%.4fm' % max(seam_heights))
    clearance = [c[0] for c in clearance]
    pavement = np.asarray(pavement); curbs = np.asarray(curbs)
    lip_local = union_all(lines).buffer(.34, cap_style='round').intersection(A)
    walk_cut = mask.union(to_frame(lip_local, org, U, V, True))
    cuts = clip_walk_faces(orig[2], walk_cut)
    combined = (orig[0], np.concatenate([orig[1], pavement]), np.concatenate([cuts, curbs]), orig[3])
    ready = RoadDeck((combined[1],), area); paint = Painter(ready)
    junctions = union_all([Point(x, z).buffer(5.5) for x, z in site['junctions']] +
                          [LineString(p).buffer(2.1) for p in site['crossing_paths']] +
                          [box(a, t0, b, t1).buffer(.8) for a, b in extra_gaps]) if site['junctions'] or site['crossing_paths'] or extra_gaps else Polygon()
    # Dashed pieces are legal to cross during the manoeuvre; solid lines,
    # zebras and boxes are not. Split markings by connected component.
    past = fn(existing); parts_ = [q for q in get_parts(past) if q.area > .002]
    past_solid = union_all([q for q in parts_ if q.area >= 1.0]) if parts_ else Polygon()
    small = sum(1 for q in parts_ if q.area < 1.0); big = sum(1 for q in parts_ if q.area >= 1.0)
    print('marking pieces small(dash)', small, 'big(solid/zebra)', big, flush=True)
    available = A.union(new)
    strip = to_frame(poly, org, U, V).buffer(.25)   # mapped outline; outer curb edge tolerates mapping slack
    support = available.buffer(.01)                 # on pocket or carriageway
    turns = bay_exit_template(6.05, 2.5, 5., 4.6, 1.85, 2.7 / np.tan(np.radians(33.)))
    bays = []; station = []; why = Counter()
    if t1 - t0 < BAY_D + .22: raise Reject('strip_shallow_for_bays:%.2fm' % (t1 - t0))
    v0 = t1 - .12 - BAY_D  # anchored to the carriageway-side edge, constant depth
    for s in np.arange(run0 + TAPER_M, run1 - TAPER_M - BAY_W + .01, BAY_W):
        va = vb = v0
        q = np.array([[s, va + BAY_D], [s + BAY_W, vb + BAY_D], [s + BAY_W, vb], [s, va]])
        footprint = Polygon(q)
        sw = [translate(scale(turns, xfact=sgn, yfact=-1, origin=(0, 0)), xoff=s + BAY_W / 2, yoff=max(va, vb) + BAY_D) for sgn in (1, -1)]
        c1 = strip.covers(footprint) and support.covers(footprint)
        cand = [u for u in sw if available.buffer(.005).covers(u)]
        if not c1: why['berm@%.1f' % s] += 1; continue
        if not cand: why['no_turn_support'] += 1; continue
        clean = [u for u in cand if not junctions.intersects(u)]
        if not clean: why['guard'] += 1; continue
        best = min(clean, key=lambda u: u.intersection(past_solid).area)
        if best.intersection(past_solid).area >= .005: why['solid_paint:%.2f' % best.intersection(past_solid).area] += 1; continue
        bays.append(org + q[:, 0, None] * U + q[:, 1, None] * V); station.append(float(s))
    print('bay diagnostics', dict(why), 'template t-extent', [round(float(b), 2) for b in sw[0].bounds], flush=True)
    if len(bays) < 2: raise Reject('no_bays_fit')
    nom = calc((run0 + run1) / 2, (t0 + t1) / 2)
    draw_bay_marks(paint, bays, lambda v: np.array([v[0], nom, v[1]]), WHITE)
    if paint.skipped: raise Reject('paint_probe_failed:%d' % paint.skipped)
    pre = out / 'road-shell.bin'; encode_chunks(pre, combined, b'GTAR', 3, c)
    parts = mesh_parts(pre.read_bytes()); prior = mesh_parts(raw)
    pre.write_bytes(raw[:12] + prior[0] + parts[1] + parts[2] + prior[3])
    final = out / 'roads_mesh.bin'; final.write_bytes(group_bytes(pre, np.asarray(paint.marks), c))
    if mesh_parts(final.read_bytes())[0] != prior[0]: raise Reject('main_road_group_changed')
    def probe(s, t):
        q = world(s, t); h = ready.at(q, ground.point(q), .035, .5)
        if not h: raise Reject('probe_lost:%.1f,%.1f' % (s, t))
        return [q[0], h.y, q[1]]
    lane_t = edge_max + 2.5
    f1 = [probe(s, lane_t) for s in np.arange(ends[0] - 3., ends[1] + 3., .60)]
    f2 = []
    for s in np.arange(run0 + 4., run1 - 4., .45):
        rel = s - (run0 + 4.); span = (run1 - 4.) - (run0 + 4.)
        a = min(1., rel / 11.); b = min(1., (span - rel) / 11.)
        m = min(a, b); m = m * m * (3 - 2 * m)
        f2.append(probe(s, lane_t - (lane_t - (t0 + 2.2)) * m))
    spots = [dict(id='street-pocket', p=probe(s, t)) for s in np.linspace(run0 + 8, run1 - 8, 5) for t in (t0 + .8, t0 + 2.5, t0 + 4.2, edge_max + 1.)]
    walk_checks = []
    for s in np.linspace(run0 + 10, run1 - 10, 4):
        q = world(s, t0 - .55); qh = walk.at(q, calc(s, t_far) + .15, .035, .45)
        if not qh: raise Reject('walk_probe_lost:%.1f' % s)
        walk_checks.append([q[0], qh.y, q[1]])
    (out / 'drive.json').write_text(json.dumps(dict(bridge_surface=f1[len(f1) // 5], clearance_points=[], aux_probes=spots, walk_probes=walk_checks,
                                                    routes=[dict(id='carril-original', points=f1), dict(id='cruce-de-union', points=f2)])))
    center = world((run0 + run1) / 2, (t0 + t1) / 2); span = run1 - run0 + 26
    cams = [[center[0], nom, center[1], 'cenital', center[0], nom + span, center[1], -span]]
    for us, so, tag in ((run0 + 9, run0 + 18, 'union-a'), (run1 - 9, run1 - 20, 'union-b'), ((run0 + run1) / 2, (run0 + run1) / 2 + 4, 'rasante')):
        q = world(us, t0 + 1); eye = world(so, t1 + 9)
        cams.append([q[0], calc(us, t0 + 1), q[1], tag, eye[0], calc(so, t1 + 9) + 2.65, eye[1], 59])
    (out / 'cameras.txt').write_text('\n'.join(' '.join(map(str, r)) for r in cams) + '\n')
    return dict(pocket_area_m2=round(float(new.area), 2), bays=len(bays), stations_m=station,
                remaining_walk_min_m=round(min(widths), 3), terrain_clearance_min_m=round(min(clearance), 4),
                seam_checks=len(seam_heights), max_seam_error_m=max(seam_heights), run_m=[run0, run1],
                mesh_sha256=hashlib.sha256(final.read_bytes()).hexdigest(), chunk=chunk, way=site['way'])
