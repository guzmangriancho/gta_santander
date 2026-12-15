"""Conservative pavement extension: fill missing-deck edge strips inside a
site's usable polygon by extruding the existing GTAR deck boundary outward.

Rules (per assignment):
- patch only no-deck runs ADJACENT to the polygon boundary whose inner side
  reaches the existing deck within a few meters (edge strips, never islands);
- inherit the height at the deck edge, checked for grade breaks (rasante):
  a zone whose edge heights jump splits or is left unpatched;
- check what lies just OUTSIDE the polygon (paseo, mirador structures): if
  there is deck within 1 m and its height differs by more than 15 cm, the
  zone is doubtful and stays unpatched;
- every skip is logged as a decision.
"""
import numpy as np
from shapely import Point

from ..tunnels.build import deck_triangles, read, clip_new
from ..tunnels.mesh_io import read_chunks, encode_chunks
from ..tunnels.portal_grade import RoadDeck
from .parkings import WORLD, utm_ring_to_world, layout_polygon, box

PROBE_STEP = .5
MIN_RUN = .8        # ignore slivers narrower than this
MAX_RUN = 10.       # wider than this is not an edge strip: doubtful
SEAM_OVERLAP = .30  # patch tucks this far under the existing deck
SEAM_DROP = .002
GRADE_JUMP = .35    # max height change between adjacent stations in a zone
OUTSIDE_DELTA = .15


def deck_color(faces, p):
    """Color of the nearest deck face vertex (asphalt tone may vary)."""
    c = faces[:, :, [0, 2]].mean(1)
    i = int(np.argmin(np.hypot(c[:, 0] - p[0], c[:, 1] - p[1])))
    return faces[i, 0, 6:10].copy()


def plan_patches(poly, sections, deck, deck_faces):
    """Probe every station on both sides for no-deck runs next to the polygon
    boundary. Returns (zones, decisions); a zone is a dict per side with a
    list of (station, t_inner, t_edge, y)."""
    decisions = []
    runs = {-1: [], 1: []}   # side -> list of (i, t_inner, t_edge, y)
    for i, (s, mid, d, zones) in enumerate(sections):
        perp = np.array([-d[1], d[0]])
        for side in (-1, 1):
            # walk outward from the spine to the polygon edge
            t = 1.0
            samples = []
            while t < 80.:
                p = mid + perp * (side * t)
                if not poly.covers(Point(p[0], p[1])):
                    break
                samples.append((t, p))
                t += PROBE_STEP
            if len(samples) < 2:
                continue
            t_edge = samples[-1][0]
            # scan from the edge inward: contiguous no-deck run at the edge
            inner = None
            for t, p in reversed(samples):
                hit = deck.at(np.array([p[0], p[1]]), 0., max_distance=.10, max_height_delta=25.)
                if hit is None:
                    inner = (t, p)
                else:
                    if inner is not None:
                        break
            if inner is None:
                continue  # deck reaches the polygon edge: nothing to patch
            t_inner, p_inner = inner
            # there must be deck just inside the run (this is an edge strip)
            q = mid + perp * (side * (t_inner - 1.0))
            hit = deck.at(np.array([q[0], q[1]]), 0., max_distance=.10, max_height_delta=25.)
            if hit is None:
                q = mid + perp * (side * max(0., t_inner - 2.0))
                hit = deck.at(np.array([q[0], q[1]]), 0., max_distance=.10, max_height_delta=25.)
            if hit is None:
                decisions.append('zona sin firme isla en s=%.0f lado %s: sin cubierta interior a la que extruir, sin parche'
                                 % (s, 'W' if side < 0 else 'E'))
                continue
            run_w = t_edge - t_inner
            if run_w < MIN_RUN:
                continue
            if run_w > MAX_RUN:
                decisions.append('franja sin firme de %.1f m en s=%.0f lado %s supera el maximo de franja: dudosa, sin parche'
                                 % (run_w, s, 'W' if side < 0 else 'E'))
                continue
            # what lies just outside the polygon here?
            po = mid + perp * (side * (t_edge + 1.0))
            ho = deck.at(np.array([po[0], po[1]]), 0., max_distance=.10, max_height_delta=25.)
            y_in = float(hit.y)
            if ho is not None and abs(float(ho.y) - y_in) > OUTSIDE_DELTA:
                decisions.append('franja en s=%.0f lado %s: estructura exterior a %.2f m de cota distinta (%.2f vs %.2f), sin parche'
                                 % (s, 'W' if side < 0 else 'E', 1.0, float(ho.y), y_in))
                continue
            runs[side].append((i, t_inner, t_edge, y_in))
    # group consecutive stations with similar heights into zones
    zones = []
    for side, rows in runs.items():
        cur = []
        for row in rows:
            i, t_inner, t_edge, y = row
            if cur and (i > cur[-1][0] + 2 or abs(y - cur[-1][3]) > GRADE_JUMP):
                zones.append({'side': side, 'rows': cur})
                cur = []
            cur.append(row)
        if cur:
            zones.append({'side': side, 'rows': cur})
    # drop zones shorter than 3 stations (dubious specks)
    out = []
    for z in zones:
        if len(z['rows']) < 3:
            decisions.append('mini-zona de %d estaciones en lado %s: dudosa, sin parche'
                             % (len(z['rows']), 'W' if z['side'] < 0 else 'E'))
        else:
            out.append(z)
    return out, decisions


def build_patch_faces(poly, sections, deck, deck_faces, zone):
    """Extrude the deck edge over one zone: ribbon from just inside the deck
    (seam overlap, dropped 2 mm) to the polygon boundary, flat at the edge
    height. Returns (faces, color)."""
    side = zone['side']
    inner, outer = [], []
    color = None
    for i, t_inner, t_edge, y in zone['rows']:
        _, mid, d, _ = sections[i]
        perp = np.array([-d[1], d[0]])
        p_in = mid + perp * (side * (t_inner - SEAM_OVERLAP))
        p_out = mid + perp * (side * (t_edge - .05))
        inner.append(np.array([p_in[0], y - SEAM_DROP, p_in[1]]))
        outer.append(np.array([p_out[0], y - SEAM_DROP, p_out[1]]))
        if color is None:
            color = deck_color(deck_faces, p_in)
    inner = np.stack(inner)
    outer = np.stack(outer)
    faces = list(deck_triangles(inner, outer, color))
    return faces, color


def main():
    import argparse, json
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('spec', type=__import__('pathlib').Path)
    p.add_argument('--base', type=__import__('pathlib').Path, required=True)
    p.add_argument('--root', type=__import__('pathlib').Path, required=True)
    a = p.parse_args()
    spec = json.loads(a.spec.read_text())
    base = a.base.resolve()
    out = a.root.resolve()
    ring = utm_ring_to_world(spec['polygon_utm'])
    pts = np.asarray(ring, float)
    region = box(pts[:, 0].min() - 15, pts[:, 1].min() - 15, pts[:, 0].max() + 15, pts[:, 1].max() + 15)
    poly, sections = layout_polygon(ring, 2.5, 5.0, 6.0)
    for ck in spec['chunks']:
        d = WORLD / 'chunks' / ck
        g = read(base / d / 'road_graph.json')
        cx, cz = g['chunk_center_world_xz']
        c = np.array([cx, 0., cz])
        grp = [f.copy() for f in read_chunks(base / d / 'roads_mesh.bin', b'GTAR')]
        for f in grp:
            f[:, :, :3] += c
        deck_faces = np.concatenate([grp[0], grp[1]])
        deck = RoadDeck((f for f in (grp[0], grp[1])), region)
        zones, decisions = plan_patches(poly, sections, deck, deck_faces)
        total = 0
        for z in zones:
            faces, color = build_patch_faces(poly, sections, deck, deck_faces, z)
            if not faces:
                continue
            # never let a patch face cross the mask boundary (paseo, muro)
            faces = list(clip_new(np.asarray(faces).reshape(-1, 3, 10), poly.buffer(-.02)))
            if not faces:
                decisions.append('parche lado %s s=%.0f..%.0f: descartado entero al recortar a la mascara'
                                 % ('W' if z['side'] < 0 else 'E',
                                    sections[z['rows'][0][0]][0], sections[z['rows'][-1][0]][0]))
                continue
            total += len(faces)
            grp[1] = np.concatenate([grp[1], np.asarray(faces).reshape(-1, 3, 10)])
            s0 = sections[z['rows'][0][0]][0]
            s1 = sections[z['rows'][-1][0]][0]
            decisions.append('parche lado %s s=%.0f..%.0f: %d caras, %.1f m de longitud'
                             % ('W' if z['side'] < 0 else 'E', s0, s1, len(faces), s1 - s0))
        dest = out / d
        dest.mkdir(parents=True, exist_ok=True)
        encode_chunks(dest / 'roads_mesh.bin', [f for f in grp], b'GTAR', 3, c)
        print(spec['id'], 'zonas de parche:', len(zones), 'caras añadidas:', total)
        for dtxt in decisions:
            print('  decision:', dtxt)


if __name__ == '__main__':
    main()
