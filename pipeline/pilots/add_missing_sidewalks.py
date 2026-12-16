"""Add physical sidewalks along in-scope roads that lack them, map-wide.

Scope approved by the owner: every road except autovias (motorway/trunk and
their links), service ways and tracks, structures (bridge/tunnel/layer) and
ways tagged sidewalk=no. The strip is generated as part of the road mesh
(GTAR group 2), seated on the terrain with the standard curb height and
skirts - nothing is stacked over an existing surface: strips are trimmed
against carriageways, markings, existing sidewalk, pedestrian decks,
buildings, protected edges and open tunnel cuts, and only emitted where the
ground next to the carriageway sits at road grade, so cuttings and
embankments are left alone. Groups 0/1/3 are preserved byte-exact via
replace_sidewalk_group. Read-only source world; writes only to the output
directory given.
"""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import sys

import numpy as np
from shapely import STRtree, box, get_parts, polygons, union_all
from shapely.affinity import translate
from shapely.geometry import LineString, MultiLineString, Polygon
from shapely.ops import substring

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline.pavement_blocks import contour_dry, load_boundary_locks
from pipeline.pavement_migrate import replace_sidewalk_group
from pipeline.src.urban_boolean import _emit_boolean_surface, _sample_chunk_hm_batch
from pipeline.tunnels.mesh_io import encode_chunks, read_chunks

SCOPE = {'primary','primary_link','secondary','secondary_link','tertiary','tertiary_link',
         'residential','unclassified','living_street'}
ASPHALT = (.73, .71, .67, 1.)
SKIRT = (.57, .55, .51, 1.)
TOP = 0.235          # sidewalk deck over terrain grade (road + 0.15)
SW_MAJOR = 2.0
SW_MINOR = 1.6


def read_ped(path):
    """GTAP v2 (read_chunks) or the two v3 files in the world, same layout."""
    import struct
    raw = path.read_bytes()
    if struct.unpack_from('<4sII', raw)[1] == 2:
        return read_chunks(path, b'GTAP')[0]
    groups = []; off = 12
    for _ in range(struct.unpack_from('<4sII', raw)[2]):
        vc, ic = struct.unpack_from('<II', raw, off); off += 8
        v = np.frombuffer(raw, '<f4', 3*vc, off).reshape(-1, 3); off += 12*vc
        nn = np.frombuffer(raw, '<f4', 3*vc, off).reshape(-1, 3); off += 12*vc
        cc = np.frombuffer(raw, '<f4', 4*vc, off).reshape(-1, 4); off += 16*vc
        i = np.frombuffer(raw, '<u4', ic, off).reshape(-1, 3); off += 4*ic
        groups.append(np.c_[v, nn, cc][i].astype(float))
    return np.concatenate(groups) if groups else np.empty((0, 3, 10))


def top_faces(faces):
    return faces[(faces[:, :, 4] > .5).all(1)]


def plan_of(faces):
    if not len(faces):
        return Polygon()
    return union_all(polygons(faces[:, :, [0, 2]]), grid_size=.004).buffer(0)


def run_chunk(world, out, source, locks, tunnel):
    key = source['id']; chunk = world/source['dir']
    f = chunk/'roads_mesh.bin'
    if not f.exists():
        return None
    g = json.loads((chunk/'road_graph.json').read_text())
    C = np.array(g['chunk_center_world_xz']); x, z = C
    groups = read_chunks(f, b'GTAR')
    sw = groups[2]
    road_top = plan_of(top_faces(np.concatenate([groups[0], groups[1]])))
    marks = plan_of(top_faces(groups[3]))
    walk = plan_of(top_faces(sw))
    ped = Polygon()
    pf = chunk/'pedestrian_mesh.bin'
    if pf.exists():
        ped = plan_of(top_faces(read_ped(pf)))
    buildings = Polygon()
    bf = chunk/'buildings_and_pois.json'
    if bf.exists():
        parts = []
        for b in json.loads(bf.read_text())['buildings']:
            for p in b.get('parts', []):
                ring = p.get('outer_ring_local', [])
                if len(ring) >= 3:
                    q = Polygon(np.asarray(ring)[:, -2:]).buffer(0)
                    if not q.is_empty:
                        parts.append(q)
        if parts:
            buildings = union_all(parts, grid_size=.004).buffer(0)
    ground = np.fromfile(chunk/'terrain_heightmap.bin', '<f4').reshape(101, 101)
    core = box(-252., -252., 252., 252.)
    inner = box(-249.5, -249.5, 249.5, 249.5)
    blocked = union_all([g0 for g0 in (road_top, marks, walk, ped, buildings.buffer(.30),
                                       translate(locks, -x, -z), translate(tunnel, -x, -z)) if not g0.is_empty],
                        grid_size=.004).buffer(0)
    v, n, col, idx = [], [], [], []
    emitted = []
    stats = Counter(); added_m = 0.
    road_tops_arr = top_faces(np.concatenate([groups[0], groups[1]]))
    road_pts = road_tops_arr[:, :, :3].mean(1) if len(road_tops_arr) else np.empty((0, 3))

    def grade_ok(line):
        pts = np.asarray(line.coords)[::2]
        gnd = _sample_chunk_hm_batch(ground, -250., -250., 5., pts)
        if (gnd < .95).any():
            return False
        # ground must sit at road grade: road deck = ground + clearance here
        if len(road_pts):
            for p, gv in zip(pts, gnd):
                d = np.hypot(road_pts[:, 0]-p[0], road_pts[:, 2]-p[1])
                j = np.argmin(d)
                if d[j] > 6.0 or abs(road_pts[j, 1]-(gv+0.085)) > .55:
                    return False
        return True

    for e in g['edges']:
        if e['highway'] not in SCOPE and not (e['highway'] == 'service' and e.get('name')):
            continue  # named service ways are real streets; unnamed ones are aisles and driveways
        if e.get('structure') != 'ground':
            stats['skip: structure'] += 1; continue
        hint = e.get('sidewalk_hint') or {}
        if str(hint.get('sidewalk', '')).lower() in ('no', 'none'):
            stats['skip: sidewalk=no'] += 1; continue
        P = np.array(e['spline_points_local'])
        if len(P) < 2:
            continue
        line0 = LineString(P[:, [0, 2]])
        sw = SW_MAJOR if e.get('tier') == 'major' else SW_MINOR
        off = e['width_m']/2. + sw/2. + 0.05
        left = line0.offset_curve(off)
        right = line0.offset_curve(-off)
        for side, cand in (('left', left), ('right', right)):
            if cand.is_empty:
                continue
            for cand_line in (cand.geoms if hasattr(cand, 'geoms') else [cand]):
                if cand_line.length < 6.:
                    continue
                cand_line = cand_line.intersection(core)
                if cand_line.is_empty:
                    continue
                lines = cand_line.geoms if hasattr(cand_line, 'geoms') else [cand_line]
                for li in lines:
                    if li.length < 6.:
                        continue
                    strip = li.buffer(sw/2., cap_style='flat', join_style='mitre')
                    # already have sidewalk along most of this side?
                    if not walk.is_empty and walk.intersection(strip).area > .55*strip.area:
                        stats['have sidewalk'] += 1; continue
                    if not grade_ok(li):
                        stats['guard: grade or water'] += 1; continue
                    keep = strip.difference(blocked, grid_size=.004).buffer(0)
                    if emitted:
                        keep = keep.difference(union_all(emitted, grid_size=.004).buffer(.12), grid_size=.004).buffer(0)
                    for part in get_parts(keep.intersection(inner)):
                        if part.geom_type != 'Polygon' or part.area < 6.:
                            continue
                        v0 = len(idx)
                        _emit_boolean_surface(translate(part, x, z), x-250., z-250., x+250., z+250., x, z, ground, 5., TOP,
                                              ASPHALT, v, n, col, idx,
                                              skirt_depth_m=TOP+.025, skirt_rgba=SKIRT, force_5m_all=True)
                        if len(idx) > v0:
                            added_m += part.area
                            emitted.append(part)
                            stats['added strip'] += 1
    if not len(idx):
        return {'added_m2': 0., 'stats': dict(stats)}
    new = np.c_[v, n, col][np.asarray(idx).reshape(-1, 3)]
    outdir = out/source['dir']; outdir.mkdir(parents=True, exist_ok=True)
    tmp = outdir/'.sw.tmp'; final = outdir/'roads_mesh.bin'
    encode_chunks(tmp, [np.concatenate([groups[2], new])], b'GTAR', 3, np.zeros(3))
    final.write_bytes(replace_sidewalk_group(f.read_bytes(), tmp.read_bytes()[12:])); tmp.unlink()
    return {'added_m2': round(added_m, 1), 'stats': dict(stats)}


def main():
    P = argparse.ArgumentParser(description=__doc__)
    P.add_argument('world', type=Path); P.add_argument('output', type=Path)
    P.add_argument('--root', type=Path, default=ROOT)
    P.add_argument('--only', type=Path, help='JSON list of chunk ids')
    P.add_argument('--shard', type=int, default=0); P.add_argument('--shards', type=int, default=1)
    cfg = P.parse_args()
    world = cfg.world.resolve(); out = cfg.output.resolve()
    if out == world or world in out.parents:
        P.error('Use a separate output directory')
    out.mkdir(parents=True, exist_ok=True)
    idxj = json.loads((world/'world_index.json').read_text())
    chunks = idxj['chunks'][cfg.shard::cfg.shards]
    if cfg.only:
        keep = set(json.loads(cfg.only.read_text())); chunks = [c for c in chunks if c['id'] in keep]
    locks = load_boundary_locks(cfg.root.resolve())
    dry = world/'tunnel_dry_areas.json'
    tunnel = union_all([Polygon(r).buffer(0) for areas in json.loads(dry.read_text()).get('sites', {}).values()
                        for r in areas if len(r) >= 3]) if dry.exists() else Polygon()
    audit_dir = out/'audit'; audit_dir.mkdir(exist_ok=True)
    for c in chunks:
        mark = audit_dir/f"{c['id']}.json"
        if mark.exists():
            continue  # resumable: finished chunks are skipped
        r = run_chunk(world, out, c, locks, tunnel)
        mark.write_text(json.dumps(r or {'added_m2': 0., 'stats': {}}))
        if r and r['added_m2']:
            print(c['id'], 'added m2', r['added_m2'], flush=True)
    done = {m.stem: json.loads(m.read_text()) for m in audit_dir.glob('*.json')}
    (out/'sidewalk_gen_audit.json').write_text(json.dumps(done, ensure_ascii=False, indent=2)+'\n')
    print('chunks done', len(done), 'of', len(idxj['chunks']))


if __name__ == '__main__':
    main()
