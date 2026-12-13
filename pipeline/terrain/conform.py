"""Conform the 5 m terrain lattice so it never crosses above baked hardscape.

Surface roads (GTAR major/minor/sidewalk strips) and pedestrian areas (GTAP)
are the top surface wherever they exist: the terrain grid must stay at or
below them there. Profile smoothing, authored gardens and other later edits
can leave lattice nodes poking through sidewalks and road edges; this pass
lowers those nodes and rewrites terrain_mesh.bin, terrain_heightmap.bin and
the tree canopy rows consistently.

Excluded on purpose (intentional grade separations):
- chunks with an authored terrain_contour.bin (tunnel contour, e.g. Botin);
- corridors of road-graph edges with structure == "tunnel" (their decks run
  under the terrain and must never pull it down);
- any remaining excess above BANK_MAX_M, treated as a retained bank, not a
  tongue.

Only lowering is ever applied; surfaces are never raised. Run as
    python -m pipeline.terrain.conform --root . [--dry-run] [--chunks c_32_14 ...]
"""
import argparse
import json
import struct
import sys
from pathlib import Path

import numpy as np
from shapely.geometry import LineString, Point, Polygon

from ..tunnels.mesh_io import read_chunks

TOL_M = 0.045        # excess above hardscape that counts as a tongue
INSET_M = 0.03       # target below the hardscape surface
BANK_MAX_M = 0.9     # larger excess next to a surface is a retained bank
SAMPLE_STEP_M = 1.4
CANOPY_MAGIC = 0x56415447  # GTAV little-endian


def load_gtat(path):
    raw = path.read_bytes()
    magic, ver, w, h = struct.unpack_from('<4sIII', raw)
    assert (magic, ver, w, h) == (b'GTAT', 1, 101, 101), path
    v = np.frombuffer(raw, '<f4', w * h * 6, 16).reshape(2, h, w, 3).astype(float)
    return v  # v[0]=positions (local), v[1]=normals


def save_gtat(path, v, changed):
    """Write positions and recompute normals around changed nodes."""
    grid = v[0]
    normals = v[1]
    gz, gx = np.gradient(grid[:, :, 1], 5., 5.)
    nn = np.stack((-gx, np.ones_like(gx), -gz), axis=-1)
    nn /= np.linalg.norm(nn, axis=-1, keepdims=True)
    mask = changed.copy()
    mask[1:, :] |= mask[:-1, :]
    mask[:, 1:] |= mask[:, :-1]
    m2 = mask.copy()
    m2[1:, :] |= mask[:-1, :]
    m2[:-1, :] |= mask[1:, :]
    m2[:, 1:] |= mask[:, :-1]
    m2[:, :-1] |= mask[:, 1:]
    normals[m2] = nn[m2]
    path.write_bytes(struct.pack('<4sIII', b'GTAT', 1, 101, 101)
                     + grid.astype('<f4').tobytes() + normals.astype('<f4').tobytes())
    path.with_name('terrain_heightmap.bin').write_bytes(grid[:, :, 1].astype('<f4').tobytes())


def grid_heights(v, xz):
    """Vectorized terrain height; exact same cell split as mesh_io.Terrain.point."""
    q = np.asarray(xz, float).reshape(-1, 2) - v[0, 0, 0][[0, 2]]
    i = np.clip(np.floor(q[:, 0] / 5).astype(int), 0, 99)
    j = np.clip(np.floor(q[:, 1] / 5).astype(int), 0, 99)
    dx = np.clip(q[:, 0] / 5 - i, 0, 1)
    dz = np.clip(q[:, 1] / 5 - j, 0, 1)
    h = v[0, :, :, 1]
    h00, h01, h10, h11 = h[j, i], h[j, i + 1], h[j + 1, i], h[j + 1, i + 1]
    return np.where(dx >= dz,
                    h00 + (h01 - h00) * dx + (h11 - h01) * dz,
                    h00 + (h10 - h00) * dz + (h11 - h10) * dx)


def top_faces(path, magic, groups, center):
    try:
        chunks = read_chunks(path, magic)
    except AssertionError:
        return []
    out = []
    for g in groups:
        if g >= len(chunks):
            continue
        faces = chunks[g]
        if not len(faces):
            continue
        faces = faces.copy()
        faces[:, :, :3] += center
        keep = faces[:, :, 4].mean(axis=1) > 0.45  # upward faces only, no skirts
        out.append(faces[keep][:, :, :3])
    return out


def tri_records(faces):
    """Precompute barycentric query data for each source triangle."""
    faces = np.concatenate([f for f in faces if len(f)]).reshape(-1, 3, 3)
    tris = []
    for tri in faces:
        a = tri[:, [0, 2]]
        m = (a[1:] - a[0]).T
        if abs(np.linalg.det(m)) < 1e-9:
            continue
        tris.append((a[0], np.linalg.inv(m), tri[:, 1], a.min(axis=0), a.max(axis=0)))
    return tris


def tunnel_exclusions(graph_path, center):
    j = json.loads(graph_path.read_text())
    polys = []
    for e in j['edges']:
        if e.get('structure') == 'tunnel':
            pts = np.asarray(e['spline_points_local'], float)[:, [0, 2]] + center[[0, 2]]
            if len(pts) >= 2:
                polys.append(LineString(pts).buffer(e['width_m'] / 2 + 2., cap_style='flat'))
    return polys


def adjust_canopy(path, old_v, new_v, center):
    """Lower baked tree rows by the local terrain drop; never raise them."""
    if not path.exists():
        return 0
    raw = path.read_bytes()
    if len(raw) < 8 or struct.unpack_from('<I', raw, 0)[0] != CANOPY_MAGIC:
        return 0
    count = struct.unpack_from('<I', raw, 4)[0]
    if 8 + 24 * count != len(raw):
        return 0
    rows = np.frombuffer(raw, '<f4', count * 6, 8).reshape(count, 6).astype(float)
    xz = rows[:, [0, 2]] + center[[0, 2]]
    delta = grid_heights(new_v, xz) - grid_heights(old_v, xz)
    moved = delta < -0.005
    if not moved.any():
        return 0
    rows[moved, 1] += delta[moved]
    rows[moved, 5] += delta[moved]
    path.write_bytes(raw[:8] + rows.astype('<f4').tobytes())
    return int(moved.sum())



def _tongue_sweep(v, old, changed, sp, sh, tris, bins, cap, node_mask=None):
    """Lower terrain-cell corner nodes that lean over source samples.

    At most `cap` metres below the original height `old`, and only nodes
    selected by `node_mask` when given. Returns the count of violating
    samples seen across iterations.
    """
    if not len(sp):
        return 0
    xs = v[0, 0, 0, 0] + np.arange(101) * 5.
    zs = v[0, 0, 0, 2] + np.arange(101) * 5.
    tongue_samples = 0
    for _ in range(4):
        t_h = grid_heights(v, sp)
        bad = t_h > sh + TOL_M
        tongue_samples += int(bad.sum())
        if not bad.any():
            break
        sweep = 0
        for p in sp[bad]:
            # The violating terrain cell's own corner nodes.
            i = int(np.clip(np.floor((p[0] - xs[0]) / 5), 0, 99))
            j = int(np.clip(np.floor((p[1] - zs[0]) / 5), 0, 99))
            # Surface height at this sample: recompute against the covering
            # source triangles (few candidates via the spatial bin).
            best = np.nan
            for k in bins.get((int(np.floor(p[0] / 5)), int(np.floor(p[1] / 5))), []):
                origin, inv, ys, lo, hi = tris[k]
                if p[0] < lo[0] - .01 or p[0] > hi[0] + .01 or p[1] < lo[1] - .01 or p[1] > hi[1] + .01:
                    continue
                uv = (p - origin) @ inv.T
                w = np.array([1. - uv.sum(), uv[0], uv[1]])
                if (w >= -0.02).all():
                    best = np.fmax(best, float(w @ ys))
            if np.isnan(best):
                continue
            for dj in (0, 1):
                for di in (0, 1):
                    if node_mask is not None and not node_mask[j + dj, i + di]:
                        continue
                    exc = v[0, j + dj, i + di, 1] - best
                    if TOL_M < exc and (node_mask is not None or exc <= cap):
                        pass
                    else:
                        continue
                    target = max(best - INSET_M, old[j + dj, i + di] - cap)
                    if target < v[0, j + dj, i + di, 1]:
                        v[0, j + dj, i + di, 1] = target
                        changed[j + dj, i + di] = True
                        sweep += 1
        if not sweep:
            break
    return tongue_samples

def conform_chunk(chunk, dry_run=False, sites=None):
    terrain_path = chunk / 'terrain_mesh.bin'
    graph_path = chunk / 'road_graph.json'
    if not terrain_path.exists() or not graph_path.exists():
        return None
    if (chunk / 'terrain_contour.bin').exists():
        return {'chunk': chunk.name, 'skipped': 'authored terrain contour'}
    c = json.loads((chunk / 'buildings_and_pois.json').read_text())['chunk_center_world_xz']
    center = np.array([c[0], 0., c[1]])
    polys = tunnel_exclusions(graph_path, center)
    faces = []
    rp = chunk / 'roads_mesh.bin'
    if rp.exists():
        faces += top_faces(rp, b'GTAR', (0, 1, 2), center)
    pp = chunk / 'pedestrian_mesh.bin'
    if pp.exists():
        faces += top_faces(pp, b'GTAP', (0,), center)
    if polys:
        kept = []
        for arr in faces:
            for t in arr:
                c = t[:, [0, 2]].mean(axis=0)
                if not any(p.covers(Point(c[0], c[1])) for p in polys):
                    kept.append(t)
        faces = kept
    if not faces:
        return None
    tris = tri_records(faces)
    v = load_gtat(terrain_path)
    v[0] += center  # world coords while conforming
    old = v[0, :, :, 1].copy()
    changed = np.zeros((101, 101), bool)

    # Pass 1: lattice nodes covered by hardscape must sit below it.
    xs = v[0, 0, 0, 0] + np.arange(101) * 5.
    zs = v[0, 0, 0, 2] + np.arange(101) * 5.
    h = np.full((101, 101), np.nan)
    for origin, inv, ys, lo, hi in tris:
        i0 = max(0, int(np.floor((lo[0] - xs[0]) / 5)) - 1)
        i1 = min(100, int(np.ceil((hi[0] - xs[0]) / 5)) + 1)
        j0 = max(0, int(np.floor((lo[1] - zs[0]) / 5)) - 1)
        j1 = min(100, int(np.ceil((hi[1] - zs[0]) / 5)) + 1)
        gx, gz = np.meshgrid(xs[i0:i1 + 1], zs[j0:j1 + 1])
        q = np.c_[gx.ravel(), gz.ravel()]
        uv = (q - origin) @ inv.T
        w = np.c_[1. - uv.sum(axis=1), uv]
        ok = (w >= -0.02).all(axis=1)
        if not ok.any():
            continue
        sub = h[j0:j1 + 1, i0:i1 + 1].ravel()
        sub[ok] = np.fmax(sub[ok], (w[ok] @ ys))
    excess = v[0, :, :, 1] - h
    hit = (~np.isnan(h)) & (excess > TOL_M)
    v[0, :, :, 1][hit] = h[hit] - INSET_M
    changed |= hit
    pass1 = int(hit.sum())

    # Pass 2: tongues leaning over the surface from nearby nodes.
    # Precompute sample points once: position and local surface height.
    sp, sh = [], []
    for origin, inv, ys, lo, hi in tris:
        nx = max(1, int(np.ceil((hi[0] - lo[0]) / SAMPLE_STEP_M))) + 2
        nz = max(1, int(np.ceil((hi[1] - lo[1]) / SAMPLE_STEP_M))) + 2
        gx, gz = np.meshgrid(np.linspace(lo[0], hi[0], nx)[1:-1] if nx > 2 else [(lo[0] + hi[0]) / 2],
                             np.linspace(lo[1], hi[1], nz)[1:-1] if nz > 2 else [(lo[1] + hi[1]) / 2])
        q = np.c_[gx.ravel(), gz.ravel()]
        uv = (q - origin) @ inv.T
        w = np.c_[1. - uv.sum(axis=1), uv]
        ok = (w >= -0.01).all(axis=1)
        q, w = q[ok], w[ok]
        if not len(q):
            continue
        sp.append(q)
        sh.append(w @ ys)
    sp = np.vstack(sp) if sp else np.zeros((0, 2))
    sh = np.concatenate(sh) if sh else np.zeros(0)
    # Spatial bin of source triangles for cheap per-point re-queries.
    bins = {}
    for k, (origin, inv, ys, lo, hi) in enumerate(tris):
        for cx in range(int(np.floor(lo[0] / 5)), int(np.floor(hi[0] / 5)) + 1):
            for cz in range(int(np.floor(lo[1] / 5)), int(np.floor(hi[1] / 5)) + 1):
                bins.setdefault((cx, cz), []).append(k)
    tongue_samples = _tongue_sweep(v, old, changed, sp, sh, tris, bins, BANK_MAX_M)

    # Site-scoped passes: a local polygon may allow a larger cumulative drop
    # (e.g. a walkable path cut into the foot of a retained bank) without
    # relaxing the general BANK_MAX_M limit anywhere else.
    for site in sites or []:
        before = int(changed.sum())
        poly = Polygon(site['polygon'])
        cap = float(site.get('bank_max_m', BANK_MAX_M))
        gx, gz = np.meshgrid(xs, zs)
        inside = np.array([poly.covers(Point(q)) for q in np.c_[gx.ravel(), gz.ravel()]]).reshape(101, 101)
        s_mask = np.array([poly.covers(Point(q)) for q in sp])
        if not s_mask.any():
            continue
        _tongue_sweep(v, old, changed, sp[s_mask], sh[s_mask], tris, bins, cap,
                      node_mask=inside)
        site['nodes_lowered'] = int(changed.sum()) - before

    # Residual violations left by the bank cap or intentional separations.
    residual = int((grid_heights(v, sp) > sh + TOL_M).sum()) if len(sp) else 0

    delta = old - v[0, :, :, 1]
    site_reports = [{'name': t['name'], 'nodes_lowered': int(t.get('nodes_lowered', 0))}
                    for t in sites or []]
    report = {
        'chunk': chunk.name,
        'nodes_lowered': int(changed.sum()),
        'pass1_nodes': pass1,
        'max_drop_m': round(float(delta[changed].max()), 3) if changed.any() else 0.,
        'tongue_samples': tongue_samples,
        'residual_samples': residual,
        'canopy_rows': 0,
        'sites': site_reports,
    }
    if not changed.any():
        return report
    if not dry_run:
        old_world = v.copy()
        old_world[0, :, :, 1] = old
        new_world = v.copy()
        v[0] -= center
        save_gtat(terrain_path, v, changed)
        report['canopy_rows'] = adjust_canopy(chunk / 'terrain_canopy.bin', old_world, new_world, center)
    return report


def main():
    ap = argparse.ArgumentParser(__doc__)
    ap.add_argument('--root', type=Path, default=Path(__file__).resolve().parents[2])
    ap.add_argument('--chunks', nargs='*')
    ap.add_argument('--dry-run', action='store_true')
    ap.add_argument('--sites', type=Path, help='JSON list of site-scoped passes')
    ap.add_argument('--report', type=Path)
    args = ap.parse_args()
    base = args.root / 'data/processed/world/chunks'
    names = args.chunks or sorted(p.name for p in base.iterdir() if p.is_dir())
    all_sites = json.loads(args.sites.read_text()) if args.sites else []
    reports = []
    for name in names:
        r = conform_chunk(base / name, dry_run=args.dry_run,
                          sites=[t for t in all_sites if t['chunk'] == name])
        if r:
            reports.append(r)
            print(json.dumps(r, ensure_ascii=False))
    summary = {'chunks_touched': sum(1 for r in reports if r.get('nodes_lowered')),
               'chunks_skipped': [r['chunk'] for r in reports if r.get('skipped')],
               'nodes_lowered': sum(r.get('nodes_lowered', 0) for r in reports),
               'max_drop_m': max((r.get('max_drop_m', 0) for r in reports), default=0)}
    print(json.dumps(summary, ensure_ascii=False))
    if args.report:
        args.report.write_text(json.dumps({'summary': summary, 'chunks': reports}, indent=1))


if __name__ == '__main__':
    sys.exit(main())
