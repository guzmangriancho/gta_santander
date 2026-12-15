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
        hit = self.deck.at(np.asarray(xz), nominal, max_distance=.10, max_height_delta=.8)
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


def build(spec, base, out):
    chunks = {}
    for ck in spec['chunks']:
        d = WORLD / 'chunks' / ck
        g = read(base / d / 'road_graph.json'); x, z = g['chunk_center_world_xz']
        chunks[ck] = (np.array([x, 0., z]), g)
    legs = [assemble(chunks, [tuple(r) for r in leg]) for leg in spec['aisle_legs']]
    q, aisle = aisle_center(legs)
    n = lateral(aisle)
    groups = {}
    for ck, (c, _) in chunks.items():
        d = WORLD / 'chunks' / ck
        grp = [f.copy() for f in read_chunks(base / d / 'roads_mesh.bin', b'GTAR')]
        for f in grp:
            f[:, :, :3] += c
        groups[ck] = grp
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
