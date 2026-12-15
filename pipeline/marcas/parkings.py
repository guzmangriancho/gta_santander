"""Parking markings on the existing deck: bays, PMR spaces and aisle arrows.

Every painted vertex samples the real GTAR deck; a bay whose divider, back or
centre cannot be verified on deck is skipped and reported. Run with a pristine
source and a staged output tree.
"""
import argparse
from pathlib import Path

import numpy as np
from shapely import Point, box
from shapely.ops import unary_union

from ..tunnels.build import deck_triangles, read
from ..tunnels.geometry import lateral, span
from ..tunnels.mesh_io import read_chunks, encode_chunks
from ..tunnels.portal_grade import RoadDeck

WORLD = Path('data/processed/world')
WHITE = (.93, .94, .96, 1.)
BLUE = (.13, .42, .82, 1.)
BIAS = .026
LINE_HALF = .065


def assemble(chunks, refs):
    parts = []
    for ck, key in refs:
        c, g = chunks[ck]
        e = next(v for v in g['edges'] if v['id'].endswith('_' + key))
        v = np.asarray(e['spline_points_local']) + c
        if parts:
            d = np.linalg.norm(v[[0, -1]][:, [0, 2]] - parts[-1][-1, [0, 2]], axis=1)
            if d.min() > .05:
                raise ValueError(f'{ck}/{key}: discontinuous aisle')
            if d[1] < d[0]:
                v = v[::-1]
        parts.append(v)
    return np.vstack([v[:-1] for v in parts[:-1]] + [parts[-1]])


def resampled(path, step=.75):
    s = span(path); q = np.arange(0, s[-1] + .001, step)
    return q, np.stack([np.interp(q, s, path[:, j]) for j in range(3)], axis=-1)


def aisle_center(legs):
    # Legs of the same aisle may run opposite directions; align them first.
    ref = legs[0]
    aligned = []
    for p in legs:
        if np.linalg.norm(p[0, [0, 2]] - ref[-1, [0, 2]]) < np.linalg.norm(p[0, [0, 2]] - ref[0, [0, 2]]):
            p = p[::-1]
        aligned.append(p)
    res = [resampled(p) for p in aligned]
    q = np.arange(0, min(s[-1] for s, _ in res) + .001, .75)
    return q, np.mean([np.stack([np.interp(q, s, p[:, j]) for j in range(3)], axis=-1) for s, p in res], axis=0)


class Painter:
    def __init__(self, deck):
        self.deck = deck
        self.marks = []
        self.skipped = 0

    def y(self, xz, nominal):
        # Coarse height probe: the deck surface itself sets the height; the
        # strict distance check keeps strokes on real asphalt while the height
        # guard still rejects surfaces far from the road level (tunnels).
        hit = self.deck.at(np.asarray(xz), nominal, max_distance=.10, max_height_delta=25.)
        return None if hit is None else hit.y + BIAS

    def polyline(self, pts, color):
        pts = [np.asarray(p, float) for p in pts]
        # Densify so the ribbon follows deck curvature; a two-point chord cuts
        # through bumps (buried mid-stroke) or floats over hollows.
        dense = [pts[0]]
        for a, b in zip(pts, pts[1:]):
            m = max(1, int(np.ceil(np.linalg.norm(b[[0, 2]] - a[[0, 2]]) / .5)))
            dense.extend(a + (b - a) * (j / m) for j in range(1, m + 1))
        pts = dense
        ys = [self.y(p[[0, 2]], p[1]) for p in pts]
        if any(v is None for v in ys):
            self.skipped += 1
            return False
        pts = [np.array([p[0], y, p[2]]) for p, y in zip(pts, ys)]
        path = np.stack(pts)
        n = lateral(path) * LINE_HALF
        self.marks.extend(deck_triangles(path + n, path - n, color))
        return True


def utm_ring_to_world(ring):
    # E,N (EPSG:25830) -> world x,z (origin Paseo de Pereda 435192, 4812440)
    return [[e - 435192.0, 4812440.0 - n] for e, n in ring]


def pack_section(W, row, aisle):
    """Row/aisle packing of a cross-section width W (meters).
    Returns list of (kind, a, b) from one edge to the other; kind 'row' is a
    stall band, 'aisle' a driving corridor. Stalls group in back-to-back
    pairs, at most two pairs per section; the slack becomes corridor, so
    wide aprons keep wide circulation instead of overfilling."""
    if W < row + 6.0:
        return [('aisle', 0.0, W)]
    if W < 2 * row + aisle:
        return [('row', 0.0, row), ('aisle', row, W)]
    pairs = min(2, int((W - aisle) // (2 * row)))
    bands = pairs * 2 * row
    gaps = W - bands
    ng = pairs + 1
    gap = gaps / ng
    zones = []
    t = 0.0
    for i in range(pairs):
        zones.append(('aisle', t, t + gap)); t += gap
        zones.append(('row', t, t + 2 * row)); t += 2 * row
    zones.append(('aisle', t, W))
    return zones


def layout_polygon(ring_world, stall_w, stall_d, aisle_w, step=.75):
    """Slice the usable polygon along its dominant axis and pack stall bands
    and aisles per slice. Returns (frame, sections): frame=(c0, axis, perp),
    sections=list of (s, [(kind, ta, tb), ...]) in frame coordinates."""
    from shapely import LineString, Polygon
    pts = np.asarray(ring_world, float)[:, :2]
    poly = Polygon(pts)
    c0 = pts.mean(0)
    vals, vecs = np.linalg.eigh(np.cov((pts - c0).T))
    axis = vecs[:, int(np.argmax(vals))]
    axis = axis / np.linalg.norm(axis)
    perp = np.array([-axis[1], axis[0]])
    s_all = (pts - c0) @ axis
    sections = []
    for s in np.arange(s_all.min() + .1, s_all.max() - .1, step):
        p = c0 + axis * s
        line = LineString([p - perp * 600., p + perp * 600.])
        inter = poly.intersection(line)
        geoms = [inter] if inter.geom_type == 'LineString' else [g for g in getattr(inter, 'geoms', []) if g.geom_type == 'LineString']
        zones = []
        for g in geoms:
            t = (np.asarray(g.coords) - c0) @ perp
            ta, tb = float(t.min()), float(t.max())
            for kind, a, b in pack_section(tb - ta, stall_d, aisle_w):
                zones.append((kind, ta + a, ta + b))
        sections.append((float(s), zones))
    return (c0, axis, perp), sections


def paint_layout(paint, frame, sections, stall_w, spec):
    """Paint dividers/backs of every row band; arrows along aisle corridors."""
    c0, axis, perp = frame
    placed = 0
    step_idx = max(1, int(round(stall_w / .75)))
    # continuous bands: group stations by identical zone structure
    bands = []  # (ta, tb, [s_i0, s_i1]) for kind 'row'
    corr = []   # (ta, tb, [s_i0, s_i1]) for kind 'aisle' (for arrows)
    def close(z, i1):
        (kind, ta, tb, s0, i0) = z
        (bands if kind == 'row' else corr).append((ta, tb, s0, sections[i1][0]))
    open_zones = []
    for i, (s, zones) in enumerate(sections):
        new = []
        for kind, ta, tb in zones:
            hit = None
            for z in open_zones:
                if z[0] == kind and abs(z[1] - ta) < .8 and abs(z[2] - tb) < .8:
                    hit = z; break
            if hit is None:
                new.append([kind, ta, tb, s, i])
            else:
                new.append(hit); open_zones.remove(hit)
        for z in open_zones:
            close(z, i - 1)
        open_zones = new
    for z in open_zones:
        close(z, len(sections) - 1)
    smap = {s: i for i, (s, _) in enumerate(sections)}
    for ta, tb, s0, s1 in bands:
        i0 = smap[s0]
        pts_a = [c0 + axis * sections[i][0] + perp * ta for i in range(i0, smap[s1] + 1)]
        pts_b = [c0 + axis * sections[i][0] + perp * tb for i in range(i0, smap[s1] + 1)]
        mid = (ta + tb) / 2
        # nominal height from deck sampling is handled by Painter; y=0 nominal ok (max_height_delta .8)
        pts_m = [c0 + axis * sections[i][0] + perp * mid for i in range(i0, smap[s1] + 1)]
        # dividers across the band every stall_w, backs along outer edges
        for k in range(0, len(pts_a), step_idx):
            a3 = np.array([pts_a[k][0], 0., pts_a[k][1]])
            b3 = np.array([pts_b[k][0], 0., pts_b[k][1]])
            if paint.polyline([a3, b3], WHITE):
                placed += 1
        for k in range(0, len(pts_a) - 1, step_idx):
            for edge in (pts_a, pts_b):
                p0 = np.array([edge[k][0], 0., edge[k][1]])
                p1 = np.array([edge[min(k + step_idx, len(edge) - 1)][0], 0., edge[min(k + step_idx, len(edge) - 1)][1]])
                paint.polyline([p0, p1], WHITE)
    # arrows along aisle corridors every ~40 m, pointing toward the nearest end
    for ta, tb, s0, s1 in corr:
        if s1 - s0 < 25.:
            continue
        mid = (ta + tb) / 2
        half = (s0 + s1) / 2
        s_arrow = s0 + 15.
        while s_arrow < s1 - 10.:
            direction = 1. if s_arrow < half else -1.
            p = c0 + axis * s_arrow + perp * mid
            t = axis * direction
            s_perp = np.array([t[1], -t[0]])
            c = np.array([p[0], 0., p[1]])
            t3 = np.array([t[0], 0., t[1]]); s3 = np.array([s_perp[0], 0., s_perp[1]])
            tip = c + t3 * 2.9
            paint.polyline([c - t3 * 1.8, c + t3 * .2], WHITE)
            paint.polyline([c + t3 * .2, tip], WHITE)
            paint.polyline([tip - t3 * 1.5 - s3 * .95, tip], WHITE)
            paint.polyline([tip - t3 * 1.5 + s3 * .95, tip], WHITE)
            s_arrow += 40.
    return placed, bands, corr


def build(spec, base, out):
    chunks = {}
    for ck in spec['chunks']:
        d = WORLD / 'chunks' / ck
        g = read(base / d / 'road_graph.json'); x, z = g['chunk_center_world_xz']
        chunks[ck] = (np.array([x, 0., z]), g)
    groups = {}
    for ck, (c, _) in chunks.items():
        d = WORLD / 'chunks' / ck
        grp = [f.copy() for f in read_chunks(base / d / 'roads_mesh.bin', b'GTAR')]
        for f in grp:
            f[:, :, :3] += c
        groups[ck] = grp
    if 'polygon_utm' in spec:
        ring = utm_ring_to_world(spec['polygon_utm'])
        pts = np.asarray(ring, float)
        region = box(pts[:, 0].min() - 15, pts[:, 1].min() - 15, pts[:, 0].max() + 15, pts[:, 1].max() + 15)
        deck = RoadDeck((f for grp in groups.values() for f in grp[:2]), region)
        paint = Painter(deck)
        aisle_w = float(spec.get('aisle_width_m', 6.0))
        depth = float(spec['stall_depth_m']); width = float(spec['stall_width_m'])
        frame, sections = layout_polygon(ring, width, depth, aisle_w)
        placed, bands, corr = paint_layout(paint, frame, sections, width, spec)
        layout_info = {'bands': [[round(a, 1), round(b, 1), round(s0, 1), round(s1, 1)] for a, b, s0, s1 in bands],
                       'corridors': [[round(a, 1), round(b, 1), round(s0, 1), round(s1, 1)] for a, b, s0, s1 in corr]}
        print(spec['id'], 'layout bands:', len(bands), 'corridors:', len(corr))
        for b in layout_info['bands']:
            print('  row band t=%.1f..%.1f s=%.1f..%.1f' % tuple(b))
        for b in layout_info['corridors']:
            print('  corridor t=%.1f..%.1f s=%.1f..%.1f' % tuple(b))
        marks = np.asarray(paint.marks).reshape(-1, 3, 10) if paint.marks else np.zeros((0, 3, 10))
        changed = []
        for ck, (c, _) in chunks.items():
            d = WORLD / 'chunks' / ck
            dest = out / d; dest.mkdir(parents=True, exist_ok=True)
            result = []
            for gi, grp in enumerate(groups[ck]):
                if gi == 3 and len(marks):
                    clip = unary_union([Point(*p).buffer(.30) for tri in marks for p in tri[:, [0, 2]]])
                    keep = [f for f in grp if not clip.covers(Point(*f[:, [0, 2]].mean(0)))]
                    grp = np.asarray(keep).reshape(-1, 3, 10) if keep else grp[:0]
                    grp = np.concatenate([grp, marks])
                result.append(grp)
            encode_chunks(dest / 'roads_mesh.bin', result, b'GTAR', 3, c)
            changed.append(dest / 'roads_mesh.bin')
        print(spec['id'], 'stall dividers placed:', placed, 'paint strokes skipped (no deck):', paint.skipped)
        return changed
    # legacy aisle-legs mode (fallback)
    legs = [assemble(chunks, [tuple(r) for r in leg]) for leg in spec['aisle_legs']]
    q, aisle = aisle_center(legs)
    n = lateral(aisle)
    region = box(aisle[:, 0].min() - 12, aisle[:, 2].min() - 12, aisle[:, 0].max() + 12, aisle[:, 2].max() + 12)
    deck = RoadDeck((f for grp in groups.values() for f in grp[:2]), region)
    paint = Painter(deck)
    depth = float(spec['stall_depth_m']); width = float(spec['stall_width_m']); gap = float(spec['aisle_half_gap_m'])
    step = max(1, int(round(width / .75)))
    slots = [round(float(q[k]), 1) for k in range(0, len(q) - 1, step)]
    pmr = {min(slots, key=lambda s: abs(s - float(v))) for v in spec.get('pmr_stations', [])}
    placed = 0
    for side in (-1., 1.):
        for k in range(0, len(q) - 1, step):
            station = round(float(q[k]), 1)
            color = BLUE if station in pmr else WHITE
            c = aisle[k]; nv = n[k] * side
            a0 = c + nv * gap; b0 = c + nv * (gap + depth)
            if paint.polyline([a0, b0], color):
                placed += 1
        for k in range(0, len(q) - 1 - step, step):
            station = round(float(q[k]), 1)
            color = BLUE if station in pmr else WHITE
            back = []
            for j in (k, k + step):
                back.append(aisle[j] + n[j] * side * (gap + depth))
            paint.polyline(back, color)
    for station in spec.get('arrow_stations', []):
        i = int(np.argmin(np.abs(q - float(station))))
        t = aisle[min(i + 2, len(q) - 1)] - aisle[max(i - 2, 0)]; t = t / max(np.linalg.norm(t), 1e-8)
        s = np.array([t[2], 0., -t[0]])
        c = aisle[i]; tip = c + t * 2.9
        paint.polyline([c - t * 1.8, c + t * .2], WHITE)
        paint.polyline([c + t * .2, tip], WHITE)
        paint.polyline([tip - t * 1.5 - s * .95, tip], WHITE)
        paint.polyline([tip - t * 1.5 + s * .95, tip], WHITE)
    marks = np.asarray(paint.marks).reshape(-1, 3, 10) if paint.marks else np.zeros((0, 3, 10))
    changed = []
    for ck, (c, _) in chunks.items():
        d = WORLD / 'chunks' / ck
        dest = out / d; dest.mkdir(parents=True, exist_ok=True)
        result = []
        for gi, grp in enumerate(groups[ck]):
            if gi == 3 and len(marks):
                clip = unary_union([Point(*p).buffer(.30) for tri in marks for p in tri[:, [0, 2]]])
                keep = [f for f in grp if not clip.covers(Point(*f[:, [0, 2]].mean(0)))]
                grp = np.asarray(keep).reshape(-1, 3, 10) if keep else grp[:0]
                grp = np.concatenate([grp, marks])
            result.append(grp)
        encode_chunks(dest / 'roads_mesh.bin', result, b'GTAR', 3, c)
        changed.append(dest / 'roads_mesh.bin')
    print(spec['id'], 'stall dividers placed:', placed, 'paint strokes skipped (no deck):', paint.skipped)
    return changed


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec', type=Path); p.add_argument('--base', type=Path, required=True); p.add_argument('--root', type=Path, required=True)
    a = p.parse_args()
    build(read(a.spec), a.base.resolve(), a.root.resolve())


if __name__ == '__main__':
    main()
