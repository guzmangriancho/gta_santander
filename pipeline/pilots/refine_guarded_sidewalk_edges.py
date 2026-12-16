"""Second, measured pass over stair runs the first pass left guarded.

The first pass rejected a whole run when its trim patch touched a nav-graph
corridor or a building buffer. Those guards are coarse: a corridor includes
margin beyond the walk line and the building buffer is 0.85 m. Here each run
is tried physically: apply the trim to the in-memory stone, then verify every
nav centerline point that had stone cover keeps it with margin, and that the
trim stays off real building footprints. Runs that fail are split at the
protected steps and each clear sub-run is verified the same way. Authored
boundary locks (e.g. MUPAC) stay absolute.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from shapely import STRtree, get_parts, polygons, union_all
from shapely.affinity import translate
from shapely.geometry import LineString, Point
from shapely.ops import polygonize

from pipeline.pavement_blocks import contour_dry, load_boundary_locks
from pipeline.pavement_migrate import replace_sidewalk_group
from pipeline.src.urban_boolean import _sample_chunk_hm_batch
from pipeline.tunnels.mesh_io import clip_triangles, encode_chunks, read_chunks
from pipeline.pilots.straighten_sidewalk_edges import (LIP, STONE, buildings_index,
    foot, geo_index, nav_index, rgb, road_cut_index, skirt)

ROOT = Path(__file__).resolve().parents[2]


def nav_lines(chunk):
    fn = chunk/'pedestrian_zones.json'
    if not fn.exists():
        return []
    graph = json.loads(fn.read_text())['nav_graph']
    return [(np.asarray(e['points_local'])[:, [0, 2]], e['width_m'])
            for e in graph['edges'] if len(e['points_local']) >= 2]


def nav_kept_covered(lines, old_scene, new_scene, patch):
    """Every nav centerline point with stone cover keeps >=0.30 m of it."""
    near = patch.buffer(2.5)
    for pts, _w in lines:
        line = LineString(pts)
        if not line.intersects(near):
            continue
        n = max(2, int(line.length/1.0)+1)
        samples = [line.interpolate(i/(n-1), normalized=True) for i in range(n)]
        for p in samples:
            q = Point(p.x, p.y)
            if old_scene.buffer(-0.30).covers(q) and not new_scene.buffer(-0.30).covers(q):
                return False
    return True


def building_clear(chunk, patch):
    fn = chunk/'buildings_and_pois.json'
    if not fn.exists():
        return True
    for b in json.loads(fn.read_text())['buildings']:
        for part in b.get('parts', []):
            ring = part.get('outer_ring_local', [])
            if len(ring) >= 3:
                from shapely.geometry import Polygon
                fp = Polygon(np.asarray(ring)[:, -2:]).buffer(0)
                if not fp.is_empty and fp.buffer(.25).intersects(patch):
                    return False
    return True


def tooth_patches(P):
    """One polygon per 5 m jog of the stair polyline against its own chord."""
    out = []
    for i in range(len(P)-2):
        seg = LineString(P[i:i+3])
        chord = LineString([P[i], P[i+2]])
        u = union_all([seg, chord], grid_size=.001)
        for poly in polygonize(u):
            if poly.area > .5:
                out.append((i, poly.buffer(0)))
    return out


def try_apply(scene, patch, nav, chunk, why=None):
    new = scene.difference(patch).buffer(0)
    before = len([p for p in get_parts(scene) if p.area > .08])
    after = len([p for p in get_parts(new) if p.area > .08])
    if after != before:
        if why is not None: why.append('disconnects pavement')
        return None
    if not nav_kept_covered(nav, scene, new, patch):
        if why is not None: why.append('nav path loses stone')
        return None
    if not building_clear(chunk, patch):
        if why is not None: why.append('building footprint')
        return None
    return new


def refine_chunk(root, world, out, source, candidates, top, locks):
    chunk = world/source['dir']; f = chunk/'roads_mesh.bin'
    groups = read_chunks(f, b'GTAR'); G = groups[2]
    origin = np.asarray(source['center_world_xz']); x, z = origin
    hm = np.fromfile(chunk/'terrain_heightmap.bin', '<f4').reshape(101, 101)
    ground = _sample_chunk_hm_batch(hm, -250., -250., 5., G[:, :, [0, 2]].reshape(-1, 2)).reshape(-1, 3)
    target = rgb(G, STONE) & foot(G) & (abs(G[:, :, 1]-ground-top) < .052).all(1)
    at_grade = geo_index(G[target])
    other = geo_index(G[foot(G) & ~target])
    road = geo_index(np.concatenate([r[foot(r)] for r in (groups[0], groups[1], groups[3])]))
    nav = nav_lines(chunk)
    reject = Counter(); accepted = []; ribbons = []; walls = []
    applied = []
    for cand in candidates:
        P = np.array(cand['xy'])-origin
        steps = LineString(P); chord = LineString(P[[0, -1]])
        patch = union_all(list(polygonize(union_all([steps, chord], grid_size=.001))), grid_size=.001)
        world_p = translate(patch, x, z)
        if not world_p.disjoint(locks):
            reject['authored boundary lock'] += 1; continue
        # Sub-runs: maximal clear step sequences. Try the whole run first.
        teeth = tooth_patches(P)
        protected_steps = set()
        for i, tooth in teeth:
            tw = translate(tooth, x, z)
            if (len(road.query(tooth.buffer(.50), predicate='intersects'))
                    or len(other.query(tooth.buffer(.135), predicate='intersects'))
                    or not building_clear(chunk, tooth)):
                protected_steps.add(i)
        intervals = []
        start = None
        for i in range(len(P)-2):
            if i in protected_steps:
                if start is not None and i-start >= 1:
                    intervals.append((start, i+1))
                start = None
            elif start is None:
                start = i
        if start is not None and len(P)-2-start >= 1:
            intervals.append((start, len(P)))
        # Prefer the whole run when nothing is step-protected and it verifies.
        if not protected_steps:
            intervals = [(0, len(P))]
        done = False
        for a, b in intervals:
            sub = P[a:b+1]
            if len(sub) < 3:
                continue
            sub_line = LineString(sub); sub_chord = LineString(sub[[0, -1]])
            if sub_chord.length < 13.5:
                reject['sub: protected steps break run']+=1
                continue
            sp = union_all(list(polygonize(union_all([sub_line, sub_chord], grid_size=.001))), grid_size=.001)
            if sp.is_empty:
                reject['sub: no closed trim polygon']+=1
                continue
            neighborhood = sp.envelope.buffer(6.0)
            nearby = at_grade.query(neighborhood, predicate='intersects')
            scene_all = union_all(at_grade.geometries[nearby], grid_size=.004).buffer(0).intersection(neighborhood)
            for earlier in applied:
                if earlier.intersects(neighborhood):
                    scene_all = scene_all.difference(earlier)
            if scene_all.intersection(sp).area < sp.area*.997:
                reject['sub: no longer all generic stone']+=1
                continue
            if len(road.query(sp.buffer(.50), predicate='intersects')) or len(other.query(sp.buffer(.135), predicate='intersects')):
                reject['sub: road or other finish']+=1
                continue
            sw = translate(sp, x, z)
            if (chunk/'terrain_contour.bin').exists():
                dry = contour_dry(chunk, origin, sw.envelope.buffer(.05))
                if sw.difference(dry).area > .04:
                    reject['sub: coast or terrain cutout']+=1
                    continue
            B = np.array([sub_chord.interpolate(t, normalized=True).coords[0] for t in np.linspace(0., 1., 9)])
            if _sample_chunk_hm_batch(hm, -250., -250., 5., B).min() < .95:
                reject['sub: water-level ground']+=1
                continue
            why=[]
            new_scene = try_apply(scene_all, sp, nav, chunk, why)
            if new_scene is None:
                for w in set(why): reject['sub: '+w]+=1
                continue
            applied.append(sp)
            ribbons.append(sp); walls.extend(skirt(sub_chord, sp, hm, top))
            accepted.append({'m': round(float(sub_chord.length), 2), 'xy': (np.asarray(sub)+origin).round(3).tolist(),
                             'area': round(float(sp.area), 3), 'partial': (a, b) != (0, len(P))})
            done = True
        if not done:
            reject['fails physical verification'] += 1
    if ribbons:
        cut = union_all(ribbons, grid_size=.001).buffer(0); softened = cut.buffer(.006)
        lip = rgb(G, LIP) & (abs(G[:, :, 4]) < .18).all(1) & (abs(G[:, :, 1].max(1)-(ground+top).max(1)) < .31)
        chosen = target | lip
        new = clip_triangles(G[chosen], lambda _: softened, softened)
        G = np.concatenate([G[~chosen], new, np.asarray(walls).reshape(-1, 3, 10)])
        home = out/source['dir']; home.mkdir(parents=True, exist_ok=True)
        final = home/f.name; tmp = home/'.refine.tmp'
        encode_chunks(tmp, [G], b'GTAR', 3, np.zeros(3))
        final.write_bytes(replace_sidewalk_group(f.read_bytes(), tmp.read_bytes()[12:])); tmp.unlink()
    return {'accepted': accepted, 'rejected': dict(reject)}


def main():
    P = argparse.ArgumentParser(description=__doc__)
    P.add_argument('world', type=Path); P.add_argument('output', type=Path)
    P.add_argument('--candidates', type=Path, required=True)
    P.add_argument('--root', type=Path, default=ROOT)
    cfg = P.parse_args()
    root = cfg.root.resolve(); world = cfg.world.resolve(); out = cfg.output.resolve()
    if out == world or world in out.parents:
        P.error('Use a separate output directory')
    out.mkdir(parents=True, exist_ok=True)
    idx = json.loads((world/'world_index.json').read_text()); allc = {c['id']: c for c in idx['chunks']}
    top_cfg = json.loads((root/'config/pipeline_params.json').read_text())['roads']
    top = top_cfg['boolean_asphalt_clearance_m']+top_cfg['sidewalk_height_m']
    locks = load_boundary_locks(root)
    raw = json.loads(cfg.candidates.read_text()); audit = {}
    for k in sorted(raw):
        audit[k] = refine_chunk(root, world, out, allc[k], raw[k], top, locks)
        if audit[k]['accepted']:
            print(k, 'refined', len(audit[k]['accepted']), flush=True)
    dest = out/'sidewalk_refine_audit.json'
    dest.write_text(json.dumps(audit, ensure_ascii=False, indent=2)+'\n')
    print('saved', dest)


if __name__ == '__main__':
    main()
