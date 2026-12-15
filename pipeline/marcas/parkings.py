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


def pack_section(W, row, aisle, lane_min=3.5):
    """Comb packing of a cross-section width W (meters), edge to edge:
    single stall rows against both edges, back-to-back double bands in the
    interior, driving aisles between bands. Circulation is reserved first:
    aisles between bands never go below `aisle`, single-row sections need a
    lane of at least `lane_min`, and leftover width widens aisles instead of
    cramming stalls. Returns [(kind, a, b), ...] ordered across the section.
    Widths below one row plus a lane stay fully aisle (natural turning space
    at tapering ends)."""
    if W < row + lane_min:
        return [('aisle', 0.0, W)]
    if W < 2 * row + aisle:
        return [('row', 0.0, row), ('aisle', row, W)]
    k = max(0, int((W - 2 * row - aisle) // (2 * row + aisle)))
    bands_w = 2 * row + k * 2 * row
    gap = (W - bands_w) / (k + 1)
    zones = [('row', 0.0, row)]
    t = row
    for _ in range(k):
        zones.append(('aisle', t, t + gap)); t += gap
        zones.append(('row', t, t + 2 * row)); t += 2 * row
    zones.append(('aisle', t, t + gap)); t += gap
    zones.append(('row', t, W))
    return zones


def choose_k(W, row, aisle, lane_min=3.5):
    """Row-band count for width W: -1 = all aisle (narrower than a row plus
    a lane), 0 = edge row(s), k >= 1 = edge rows plus k interior double
    bands. Circulation is reserved first: interior bands only fit with full
    `aisle` gaps."""
    if W < row + lane_min:
        return -1
    if W < 2 * row + aisle:
        return 0
    return max(0, int((W - 2 * row - aisle) // (2 * row + aisle)))


def pack_k(W, row, aisle, k, lane_min=3.5):
    """Pack width W with the structure choose_k picked, allowing aisles to
    squeeze to 75% of `aisle` before a band is dropped locally."""
    if k < 0 or W < row + lane_min:
        return [('aisle', 0.0, W)]
    if k == 0:
        if W >= 2 * row + aisle * .75:
            return [('row', 0.0, row), ('aisle', row, W - row), ('row', W - row, W)]
        return [('row', 0.0, row), ('aisle', row, W)]
    bands_w = 2 * row + k * 2 * row
    if (W - bands_w) / (k + 1) < aisle * .75 and k > 0:
        k -= 1
        bands_w = 2 * row + k * 2 * row
        if k == 0:
            return pack_k(W, row, aisle, 0, lane_min)
    gap = (W - bands_w) / (k + 1)
    zones = [('row', 0.0, row)]
    t = row
    for _ in range(k):
        zones.append(('aisle', t, t + gap)); t += gap
        zones.append(('row', t, t + 2 * row)); t += 2 * row
    zones.append(('aisle', t, t + gap)); t += gap
    zones.append(('row', t, W))
    return zones


def mode_filter(ks, half=5):
    """Majority filter over a small int series: a structure change must hold
    for a sustained run of stations to take effect."""
    out = []
    n = len(ks)
    for i in range(n):
        win = ks[max(0, i - half):min(n, i + half + 1)]
        counts = {}
        for v in win:
            counts[v] = counts.get(v, 0) + 1
        best = max(counts.values())
        out.append(min(k for k, c in counts.items() if c == best))
    return out


def layout_polygon(ring_world, stall_w, stall_d, aisle_w, step=.75):
    """Slice the usable polygon along its dominant axis and pack stall bands
    and aisles per slice. Cross-section segments are chained into tracks
    across stations (handles holes splitting the section, e.g. the mirador
    disk) and their extents are smoothed over ~7 m so boundary jags do not
    re-anchor the packing every slice. Returns (frame, sections) with
    frame=(c0, axis, perp, poly)."""
    from shapely import LineString, Polygon
    pts = np.asarray(ring_world, float)[:, :2]
    poly = Polygon(pts)
    c0 = pts.mean(0)
    vals, vecs = np.linalg.eigh(np.cov((pts - c0).T))
    axis = vecs[:, int(np.argmax(vals))]
    axis = axis / np.linalg.norm(axis)
    perp = np.array([-axis[1], axis[0]])
    s_all = (pts - c0) @ axis
    stations = []
    for s in np.arange(s_all.min() + .1, s_all.max() - .1, step):
        p = c0 + axis * s
        line = LineString([p - perp * 600., p + perp * 600.])
        inter = poly.intersection(line)
        geoms = [inter] if inter.geom_type == 'LineString' else [g for g in getattr(inter, 'geoms', []) if g.geom_type == 'LineString']
        segs = []
        for g in geoms:
            t = (np.asarray(g.coords) - c0) @ perp
            segs.append((float(t.min()), float(t.max())))
        stations.append((float(s), sorted(segs)))
    # chain each station's segments into continuous tracks by t-overlap
    tracks = []
    open_tracks = []
    for i, (s, segs) in enumerate(stations):
        new = []
        for ta, tb in segs:
            hit = None
            for tr in open_tracks:
                la, lb = tr['segs'][tr['last']]
                if min(tb, lb) - max(ta, la) > .3:
                    hit = tr; break
            if hit is None:
                hit = {'segs': {}, 'last': -1}
                tracks.append(hit)
            hit['segs'][i] = (ta, tb); hit['last'] = i
            new.append(hit)
        open_tracks = new
    # smooth each track's extents over a centered ~7 m window
    for tr in tracks:
        idxs = sorted(tr['segs'])
        smoothed = {}
        for pos, i in enumerate(idxs):
            lo = max(0, pos - 4); hi = min(len(idxs), pos + 5)
            ta = float(np.median([tr['segs'][j][0] for j in idxs[lo:hi]]))
            tb = float(np.median([tr['segs'][j][1] for j in idxs[lo:hi]]))
            smoothed[i] = (ta, tb)
        tr['segs'] = smoothed
    # per track: pick the row structure per station, then hold each structure
    # over sustained width regimes (mode filter) so bands stay continuous
    for tr in tracks:
        idxs = sorted(tr['segs'])
        ks = [choose_k(tr['segs'][i][1] - tr['segs'][i][0], stall_d, aisle_w) for i in idxs]
        ks = mode_filter(ks)
        tr['ks'] = dict(zip(idxs, ks))
    sections = []
    for i, (s, _) in enumerate(stations):
        zones = []
        for tr in tracks:
            if i not in tr['segs']:
                continue
            ta, tb = tr['segs'][i]
            for kind, a, b in pack_k(tb - ta, stall_d, aisle_w, tr['ks'][i]):
                zones.append((kind, ta + a, ta + b))
        sections.append((s, sorted(zones, key=lambda z: z[1])))
    return (c0, axis, perp, poly), sections


def aisle_reach(sections):
    """Connectivity of the aisle network to the lot's two ends.
    Returns (intervals, minus, plus): intervals[i] is the list of aisle
    (ta, tb) of section i; minus[i][j] / plus[i][j] say whether that interval
    is chained through overlapping aisle intervals to the first (-s) resp.
    last (+s) section — the open taper/exit ends of the lot."""
    ints = [[(ta, tb) for kind, ta, tb in zones if kind == 'aisle'] for _, zones in sections]
    n = len(ints)
    minus = [[False] * len(ints[i]) for i in range(n)]
    plus = [[False] * len(ints[i]) for i in range(n)]
    if n:
        minus[0] = [True] * len(ints[0])
        plus[-1] = [True] * len(ints[-1])
    for i in range(1, n):
        for j, (a, b) in enumerate(ints[i]):
            minus[i][j] = any(minus[i - 1][k] and min(b, b2) - max(a, a2) > .3
                              for k, (a2, b2) in enumerate(ints[i - 1]))
    for i in range(n - 2, -1, -1):
        for j, (a, b) in enumerate(ints[i]):
            plus[i][j] = any(plus[i + 1][k] and min(b, b2) - max(a, a2) > .3
                             for k, (a2, b2) in enumerate(ints[i + 1]))
    return ints, minus, plus


def refine_bands(sections, bands, stall_d, turn_reserve=6.0, min_band=5.0):
    """Trim row bands so no stall empties into a dead aisle pocket without
    maneuvering room. A band end is fine when its flanking aisle is connected
    to a lot end (aisle_reach); otherwise the aisle must continue clear for
    `turn_reserve` meters beyond the band end, or the band is trimmed back
    until it does. Bands left shorter than `min_band` are dropped. Returns
    (bands, decisions); bands are [ta, tb, i0, i1] with section indices."""
    ints, minus, plus = aisle_reach(sections)
    n = len(sections)
    decisions = []
    out = []
    for ta, tb, i0, i1 in bands:
        double = (tb - ta) > 1.5 * stall_d
        for end in ('i0', 'i1'):
            i_end = i0 if end == 'i0' else i1
            flags = minus if end == 'i0' else plus
            scan = -1 if end == 'i0' else 1
            flanks = [k for k, iv in enumerate(ints[i_end])
                      if abs(iv[1] - ta) < .6 or abs(iv[0] - tb) < .6]
            if not flanks or all(flags[i_end][k] for k in flanks):
                continue
            if not double and any(flags[i_end][k] for k in flanks):
                # single edge row: one connected flanking aisle is enough
                continue
            # clear aisle length beyond the band end (band + flank t-range)
            L = 0.0
            i = i_end + scan
            s_end = sections[i_end][0]
            while 0 <= i < n:
                if any(min(tb + 3., iv[1]) - max(ta - 3., iv[0]) > .3 for iv in ints[i]):
                    L = abs(sections[i][0] - s_end)
                    i += scan
                else:
                    break
            if L >= turn_reserve:
                continue
            trim = turn_reserve - L
            if end == 'i0':
                new = i0
                while new <= i1 and sections[new][0] < sections[i0][0] + trim:
                    new += 1
                decisions.append('banda t=%.1f..%.1f recortada %.1f m en s=%.1f: callejon sin salida a -s, reserva de giro %.1f m'
                                 % (ta, tb, trim, sections[i0][0], turn_reserve))
                i0 = new
            else:
                new = i1
                while new >= i0 and sections[new][0] > sections[i1][0] - trim:
                    new -= 1
                decisions.append('banda t=%.1f..%.1f recortada %.1f m en s=%.1f: callejon sin salida a +s, reserva de giro %.1f m'
                                 % (ta, tb, trim, sections[i1][0], turn_reserve))
                i1 = new
        length = sections[i1][0] - sections[i0][0] if i1 >= i0 else 0.0
        if i1 <= i0 or length < min_band:
            decisions.append('banda t=%.1f..%.1f descartada: quedaria de %.1f m (< %.1f m) tras reservas de giro'
                             % (ta, tb, length, min_band))
            continue
        out.append([ta, tb, i0, i1])
    return out, decisions


def paint_layout(paint, frame, sections, stall_w, stall_d, spec):
    """Paint dividers/backs of every row band; arrows along aisle corridors.
    Bands are first refined against aisle connectivity (no dead-end rows,
    turning pockets at unconnected ends); arrows point toward connected ends
    (real circulation exits), falling back to the nearest end. Strokes that
    would leave the usable polygon are discarded (smoothed band anchors may
    poke slightly past the raw boundary)."""
    from shapely import Point
    from shapely.prepared import prep
    c0, axis, perp, poly = frame
    bound = prep(poly.buffer(.25))
    skipped_poly = 0
    placed = 0
    step_idx = max(1, int(round(stall_w / .75)))
    def inside(pts):
        # sample the stroke every ~2 m; all samples must sit in the polygon
        for a, b in zip(pts, pts[1:]):
            a = np.asarray(a, float); b = np.asarray(b, float)
            m = max(1, int(np.ceil(np.hypot(b[0] - a[0], b[-1] - a[-1]) / 2.)))
            for j in range(m + 1):
                p = a + (b - a) * (j / m)
                if not bound.contains(Point(p[0], p[-1])):
                    return False
        return True
    def stroke(pts, color):
        nonlocal placed, skipped_poly
        if not inside(pts):
            skipped_poly += 1
            return False
        if paint.polyline(pts, color):
            placed += 1
            return True
        return False
    # continuous bands: group stations by identical zone structure
    bands = []  # [ta, tb, i0, i1] section indices, kind 'row'
    corr = []   # same, kind 'aisle' (for arrows)
    def close(z, i1):
        kind, ta, tb, i0 = z
        (bands if kind == 'row' else corr).append([ta, tb, i0, i1])
    open_zones = []
    for i, (s, zones) in enumerate(sections):
        new = []
        for kind, ta, tb in zones:
            hit = None
            for z in open_zones:
                if z[0] == kind and abs(z[1] - ta) < .8 and abs(z[2] - tb) < .8:
                    hit = z; break
            if hit is None:
                new.append([kind, ta, tb, i])
            else:
                new.append(hit); open_zones.remove(hit)
        for z in open_zones:
            close(z, i - 1)
        open_zones = new
    for z in open_zones:
        close(z, len(sections) - 1)
    turn_reserve = float(spec.get('turn_reserve_m', 6.0))
    bands, decisions = refine_bands(sections, bands, stall_d, turn_reserve)
    for ta, tb, i0, i1 in bands:
        pts_a = [c0 + axis * sections[i][0] + perp * ta for i in range(i0, i1 + 1)]
        pts_b = [c0 + axis * sections[i][0] + perp * tb for i in range(i0, i1 + 1)]
        # dividers across the band every stall_w, backs along outer edges
        for k in range(0, len(pts_a), step_idx):
            a3 = np.array([pts_a[k][0], 0., pts_a[k][1]])
            b3 = np.array([pts_b[k][0], 0., pts_b[k][1]])
            stroke([a3, b3], WHITE)
        for k in range(0, len(pts_a) - 1, step_idx):
            for edge in (pts_a, pts_b):
                p0 = np.array([edge[k][0], 0., edge[k][1]])
                p1 = np.array([edge[min(k + step_idx, len(edge) - 1)][0], 0., edge[min(k + step_idx, len(edge) - 1)][1]])
                stroke([p0, p1], WHITE)
    # arrows along aisle corridors every ~40 m, toward the connected end(s)
    ints, minus, plus = aisle_reach(sections)
    for ta, tb, i0, i1 in corr:
        s0, s1 = sections[i0][0], sections[i1][0]
        if s1 - s0 < 25. or tb - ta < 2.5:
            continue
        mid = (ta + tb) / 2
        conn_m = any(minus[i0][k] and min(tb, iv[1]) - max(ta, iv[0]) > .3
                     for k, iv in enumerate(ints[i0]))
        conn_p = any(plus[i1][k] and min(tb, iv[1]) - max(ta, iv[0]) > .3
                     for k, iv in enumerate(ints[i1]))
        if not conn_m and not conn_p:
            decisions.append('corredor t=%.1f..%.1f sin conexion a extremos; flechas al extremo mas cercano' % (ta, tb))
        half = (s0 + s1) / 2
        s_arrow = s0 + 15.
        while s_arrow < s1 - 10.:
            if conn_m and conn_p:
                direction = 1. if s_arrow < half else -1.
            elif conn_p:
                direction = 1.
            else:
                direction = -1.
            p = c0 + axis * s_arrow + perp * mid
            t = axis * direction
            s_perp = np.array([t[1], -t[0]])
            c = np.array([p[0], 0., p[1]])
            t3 = np.array([t[0], 0., t[1]]); s3 = np.array([s_perp[0], 0., s_perp[1]])
            tip = c + t3 * 2.9
            stroke([c - t3 * 1.8, c + t3 * .2], WHITE)
            stroke([c + t3 * .2, tip], WHITE)
            stroke([tip - t3 * 1.5 - s3 * .95, tip], WHITE)
            stroke([tip - t3 * 1.5 + s3 * .95, tip], WHITE)
            s_arrow += 40.
    if skipped_poly:
        decisions.append('trazos descartados por salirse del poligono util: %d' % skipped_poly)
    return placed, bands, corr, decisions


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
        placed, bands, corr, decisions = paint_layout(paint, frame, sections, width, depth, spec)
        print(spec['id'], 'layout bands:', len(bands), 'corridors:', len(corr))
        for ta, tb, i0, i1 in bands:
            print('  row band t=%.1f..%.1f s=%.1f..%.1f' % (ta, tb, sections[i0][0], sections[i1][0]))
        for ta, tb, i0, i1 in corr:
            print('  corridor t=%.1f..%.1f s=%.1f..%.1f' % (ta, tb, sections[i0][0], sections[i1][0]))
        for dtxt in decisions:
            print('  decision:', dtxt)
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
