"""Parking markings on the existing deck: bays, PMR spaces and aisle arrows.

Every painted vertex samples the real GTAR deck; a bay whose divider, back or
centre cannot be verified on deck is skipped and reported. Run with a pristine
source and a staged output tree.
"""
import argparse
import struct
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




def deck_ring(base, chunks_spec, legs_spec, half_width=25., step=.75):
    """Usable-area polygon from the GAME's asphalt, not from the ortho: along
    the v3 legs, probe the deck extent sideways, filtered to the asphalt
    tone(s) found under the leg corridor (so the paseo/park surfaces, being a
    different material, never count as parking deck). Returns (ring_world,
    deck, q, aisle, n) with deck the filtered RoadDeck to paint on."""
    chunks = {}
    for ck in chunks_spec:
        d = WORLD / 'chunks' / ck
        g = read(base / d / 'road_graph.json'); x, z = g['chunk_center_world_xz']
        chunks[ck] = (np.array([x, 0., z]), g)
    legs = [assemble(chunks, [tuple(r) for r in leg]) for leg in legs_spec]
    q, aisle = aisle_center(legs)
    n = lateral(aisle)
    groups = []
    for ck, (c, _) in chunks.items():
        d = WORLD / 'chunks' / ck
        grp = [f.copy() for f in read_chunks(base / d / 'roads_mesh.bin', b'GTAR')]
        for f in grp:
            f[:, :, :3] += c
        groups.append(grp)
    deck_faces = np.concatenate([grp[0] for grp in groups] + [grp[1] for grp in groups])
    # asphalt tones under the leg corridor (within 6 m of the path)
    cents = deck_faces[:, :, [0, 2]].mean(1)
    tones = []
    for k in range(0, len(q), 4):
        near = np.hypot(cents[:, 0] - aisle[k][0], cents[:, 1] - aisle[k][2]) < 6.
        for col in deck_faces[near, 0, 6:10]:
            if not any(np.linalg.norm(col - t) < .06 for t in tones):
                tones.append(col)
    keep = np.zeros(len(deck_faces), bool)
    for t in tones:
        keep |= np.linalg.norm(deck_faces[:, 0, 6:10] - t, axis=1) < .06
    filtered = deck_faces[keep]
    pts_all = aisle[:, [0, 2]]
    region = box(pts_all[:, 0].min() - 30, pts_all[:, 1].min() - 30,
                 pts_all[:, 0].max() + 30, pts_all[:, 1].max() + 30)
    deck = RoadDeck((filtered,), region)
    west, east = [], []
    for k in range(len(q)):
        for side, acc in ((-1., west), (1., east)):
            extent = 0.0
            last_t = None
            prev_decked = False
            for t in np.arange(0., half_width, .5):
                p = aisle[k] + n[k] * side * t
                hit = deck.at(p[[0, 2]], aisle[k][1], max_distance=.10, max_height_delta=25.)
                if hit is None:
                    if last_t is None and t < 3.:
                        continue          # axis may sit on a joint; keep looking
                    break
                if last_t is None and t > 3.:
                    break                 # separate surface, not our band
                last_t = t
            acc.append(aisle[k] + n[k] * side * last_t if last_t is not None else aisle[k].copy())
    ring = [p[[0, 2]].tolist() for p in west] + [p[[0, 2]].tolist() for p in reversed(east)]
    return ring, deck, q, aisle, n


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
    bands. Circulation is reserved first: full `aisle` gaps between bands."""
    if W < row + lane_min:
        return -1
    if W < 2 * row + aisle:
        return 0
    # core(k) = two edge rows + k double bands + (k+1) aisles
    k = 0
    while 2 * row + (k + 1) * 2 * row + (k + 2) * aisle <= W:
        k += 1
    return k


def pack_k(W, row, aisle, k, lane_min=3.5):
    """Pack width W with structure k. Edge rows anchor AT the section edges
    (they follow the lot boundary smoothly); interior double bands sit
    between them; the leftover width becomes the aisles between bands (never
    below `aisle` by choose_k), so rows stay put as W jitters."""
    if k < 0 or W < row + lane_min:
        return [('aisle', 0.0, W)]
    if k == 0:
        if W >= 2 * row + aisle:
            return [('row', 0.0, row), ('aisle', row, W - row), ('row', W - row, W)]
        return [('row', 0.0, row), ('aisle', row, W)]
    gap = (W - (2 * row + k * 2 * row)) / (k + 1)
    zones = [('row', 0.0, row)]
    t = row
    for _ in range(k):
        zones.append(('aisle', t, t + gap)); t += gap
        zones.append(('row', t, t + 2 * row)); t += 2 * row
    zones.append(('aisle', t, t + gap)); t += gap
    zones.append(('row', t, W))
    return zones


def mode_filter(ks, half=9):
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


def _cut(poly, p, d):
    """Segments of the polygon along the line through p perpendicular to d.
    Returns sorted [(ta, tb)] in signed perpendicular offsets from p."""
    from shapely import LineString
    perp = np.array([-d[1], d[0]])
    line = LineString([p - perp * 600., p + perp * 600.])
    inter = poly.intersection(line)
    geoms = [inter] if inter.geom_type == 'LineString' else [g for g in getattr(inter, 'geoms', []) if g.geom_type == 'LineString']
    segs = []
    for g in geoms:
        coords = np.asarray(g.coords)
        if coords.size == 0:
            continue
        t = (coords - p) @ perp
        segs.append((float(t.min()), float(t.max())))
    return sorted(segs)


def _walk(poly, seed, d0, step):
    """Walk the lot centerline from seed along d0 until the polygon runs out.
    Returns [(point, dir)] — one entry per step, seed excluded."""
    out = []
    p = np.asarray(seed, float)
    d = np.asarray(d0, float) / np.linalg.norm(d0)
    prev_mid = None
    misses = 0
    visited = set()
    for _ in range(2000):
        cell = (int(p[0] // .5), int(p[1] // .5))
        if cell in visited:
            break
        visited.add(cell)
        segs = _cut(poly, p, d)
        home = [sg for sg in segs if sg[0] <= 0. <= sg[1]]
        if not home:
            misses += 1
            if misses > 2:
                break
            p = p + d * step
            continue
        misses = 0
        ta, tb = home[0]
        mid = p + np.array([-d[1], d[0]]) * ((ta + tb) / 2)
        if prev_mid is not None:
            d_raw = mid - prev_mid
            n = np.linalg.norm(d_raw)
            if n > .3 * step and np.dot(d_raw, d) > 0:
                d = d * .6 + (d_raw / n) * .4
                d = d / np.linalg.norm(d)
        out.append((mid, d.copy()))
        prev_mid = mid
        p = mid + d * step
    return out


def layout_polygon(ring_world, stall_w, stall_d, aisle_w, step=.75):
    """Slice the usable polygon along its CURVED centerline (straight PCA
    axes re-anchor bands on curved lots — El Camello's spine turns ~112 deg).
    The spine comes from a straight PCA slice (monotonic, cannot loop): the
    home-segment midpoints form a polyline that is smoothed over ~9 m, and
    every station is re-cut perpendicular to the local smoothed tangent.
    Cross-section segments are chained into tracks (holes such as the mirador
    disk split the section), their extents median+average smoothed, and the
    row structure is mode-filtered so it holds over sustained width regimes.
    Returns (poly, sections); sections are (s, mid2, dir2, zones) with s the
    arc length along the spine."""
    from shapely import Polygon
    pts = np.asarray(ring_world, float)[:, :2]
    poly = Polygon(pts)
    c0 = pts.mean(0)
    vals, vecs = np.linalg.eigh(np.cov((pts - c0).T))
    axis = vecs[:, int(np.argmax(vals))]
    axis = axis / np.linalg.norm(axis)
    perp = np.array([-axis[1], axis[0]])
    s_all = (pts - c0) @ axis
    # pass 1: straight slice, pick the continuous home (main) segment
    raw = []
    for s in np.arange(s_all.min() + .1, s_all.max() - .1, step):
        p = c0 + axis * s
        segs = _cut(poly, p, axis)
        raw.append((float(s), p, segs))
    home = []
    prev = None
    for s, p, segs in raw:
        if not segs:
            home.append(None); continue
        if prev is None:
            cur = max(segs, key=lambda ab: ab[1] - ab[0])
        else:
            cur = max(segs, key=lambda ab: min(ab[1], prev[1]) - max(ab[0], prev[0]))
        home.append(cur); prev = cur if cur[1] - cur[0] > 1. else prev
    spine_pts = []
    for (s, p, _), hg in zip(raw, home):
        if hg is None:
            continue
        spine_pts.append(p + perp * ((hg[0] + hg[1]) / 2))
    spine = np.stack(spine_pts)
    # pass 2: smooth the spine polyline (~9 m), tangents from neighbours
    k = 6
    sm = np.stack([spine[max(0, i - k):i + k + 1].mean(0) for i in range(len(spine))])
    s_acc = [0.0]
    for i in range(1, len(sm)):
        s_acc.append(s_acc[-1] + float(np.linalg.norm(sm[i] - sm[i - 1])))
    # pass 3: re-cut perpendicular to the local tangent on the smoothed spine
    stations = []  # (s, mid2, dir2, [(ta, tb), ...])
    for i in range(len(sm)):
        i0 = max(0, i - 2); i1 = min(len(sm) - 1, i + 2)
        d = sm[i1] - sm[i0]
        n = np.linalg.norm(d)
        if n < 1e-6:
            continue
        d = d / n
        segs = _cut(poly, sm[i], d)
        if not any(sg[0] <= 0. <= sg[1] for sg in segs):
            continue
        stations.append((s_acc[i], sm[i], d, segs))
    # chain segments into tracks by t-overlap; median then average smoothing
    tracks = []
    open_tracks = []
    for i, (s, mid, d, segs) in enumerate(stations):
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
    for tr in tracks:
        idxs = sorted(tr['segs'])
        smoothed = {}
        for pos, i in enumerate(idxs):
            lo = max(0, pos - 4); hi = min(len(idxs), pos + 5)
            ta = float(np.median([tr['segs'][j][0] for j in idxs[lo:hi]]))
            tb = float(np.median([tr['segs'][j][1] for j in idxs[lo:hi]]))
            smoothed[i] = (ta, tb)
        for pos, i in enumerate(idxs):
            lo = max(0, pos - 4); hi = min(len(idxs), pos + 5)
            ta = float(np.mean([smoothed[j][0] for j in idxs[lo:hi]]))
            tb = float(np.mean([smoothed[j][1] for j in idxs[lo:hi]]))
            smoothed[i] = (ta, tb)
        tr['segs'] = smoothed
        ks = [choose_k(tr['segs'][i][1] - tr['segs'][i][0], stall_d, aisle_w) for i in idxs]
        ks = mode_filter(ks)
        tr['ks'] = dict(zip(idxs, ks))
    sections = []
    for i, (s, mid, d, _) in enumerate(stations):
        zones = []
        for tr in tracks:
            if i not in tr['segs']:
                continue
            ta, tb = tr['segs'][i]
            for kind, a, b in pack_k(tb - ta, stall_d, aisle_w, tr['ks'][i]):
                zones.append((kind, ta + a, ta + b))
        sections.append((s, mid, d, sorted(zones, key=lambda z: z[1])))
    return poly, sections


def aisle_reach(sections):
    """Connectivity of the aisle network to the lot's two ends.
    Returns (intervals, minus, plus): intervals[i] is the list of aisle
    (ta, tb) of section i; minus[i][j] / plus[i][j] say whether that interval
    is chained through overlapping aisle intervals to the first (-s) resp.
    last (+s) section — the open taper/exit ends of the lot."""
    ints = [[(ta, tb) for kind, ta, tb in zones if kind == 'aisle'] for *_, zones in sections]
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
    """Trim row chains so no stall empties into a dead aisle pocket without
    maneuvering room. A chain end is fine when its flanking aisle is connected
    to a lot end (aisle_reach); otherwise the aisle must continue clear for
    `turn_reserve` meters beyond the chain end, or the chain is trimmed back
    until it does. Chains left shorter than `min_band` are dropped. Chains are
    dicts {segs: {station: (ta, tb)}, i0, i1}; returns (chains, decisions)."""
    ints, minus, plus = aisle_reach(sections)
    n = len(sections)
    decisions = []
    out = []
    for ch in bands:
        segs = ch['segs']
        i0, i1 = ch['i0'], ch['i1']
        w_avg = float(np.mean([b - a for a, b in segs.values()]))
        double = w_avg > 1.5 * stall_d
        for end in ('i0', 'i1'):
            i_end = i0 if end == 'i0' else i1
            ta, tb = segs[i_end]
            flags = minus if end == 'i0' else plus
            scan = -1 if end == 'i0' else 1
            flanks = [k for k, iv in enumerate(ints[i_end])
                      if abs(iv[1] - ta) < .6 or abs(iv[0] - tb) < .6]
            if not flanks or all(flags[i_end][k] for k in flanks):
                continue
            if not double and any(flags[i_end][k] for k in flanks):
                # single edge row: one connected flanking aisle is enough
                continue
            # clear aisle length beyond the chain end (band + flank t-range)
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
                             % (segs[ch['i0']][0], segs[ch['i0']][1], length, min_band))
            continue
        out.append({'kind': 'row', 'segs': segs, 'i0': i0, 'i1': i1})
    return out, decisions


def paint_layout(paint, poly, sections, stall_w, stall_d, spec):
    """Paint dividers/backs of every row band; arrows along aisle corridors.
    Bands are first refined against aisle connectivity (no dead-end rows,
    turning pockets at unconnected ends); arrows point toward connected ends
    (real circulation exits), falling back to the nearest end. Strokes that
    would leave the usable polygon are discarded (smoothed band anchors may
    poke slightly past the raw boundary). Sections carry per-station frames:
    (s, mid2, dir2, zones) along the curved spine."""
    from shapely import Point
    from shapely.prepared import prep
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
    # continuous chains: a zone chain continues while the next section has a
    # zone of the same kind and width class overlapping it in t — chains
    # follow the lot edges as they curve and taper, instead of demanding
    # constant anchors
    chains = []
    open_zones = []
    for i, (s, mid_s, d_s, zones) in enumerate(sections):
        new = []
        for kind, ta, tb in zones:
            hit = None
            for z in open_zones:
                if z['kind'] != kind:
                    continue
                la, lb = z['segs'][z['i1']]
                ov = min(tb, lb) - max(ta, la)
                if ov > .4 * min(tb - ta, lb - la) and abs((tb - ta) - (lb - la)) < 2.:
                    hit = z; break
            if hit is None:
                hit = {'kind': kind, 'segs': {}, 'i0': i, 'i1': i}
                chains.append(hit)
            hit['segs'][i] = (ta, tb); hit['i1'] = i
            new.append(hit)
        open_zones = new
    bands = [c for c in chains if c['kind'] == 'row']
    corr = [c for c in chains if c['kind'] == 'aisle']
    turn_reserve = float(spec.get('turn_reserve_m', 6.0))
    bands, decisions = refine_bands(sections, bands, stall_d, turn_reserve)
    dropped_cells = resolve_overlaps(sections, bands, decisions)
    bands = trim_by_turning(sections, poly, bands, stall_d, decisions, spec=spec)
    def frame_pt(i, t):
        _, mid, d, _ = sections[i]
        perp = np.array([-d[1], d[0]])
        return mid + perp * t
    for ci, ch in enumerate(bands):
        dropped = dropped_cells.get(ci, set())
        idxs = [i for i in sorted(ch['segs']) if ch['i0'] <= i <= ch['i1']]
        div_at = set(idxs[::step_idx]) | {idxs[-1]}
        for j, i in enumerate(idxs):
            ta, tb = ch['segs'][i]
            prev_dropped = j > 0 and idxs[j - 1] in dropped
            if i in div_at and i not in dropped and not prev_dropped:
                a3 = np.array([frame_pt(i, ta)[0], 0., frame_pt(i, ta)[1]])
                b3 = np.array([frame_pt(i, tb)[0], 0., frame_pt(i, tb)[1]])
                stroke([a3, b3], WHITE)
            if j + 1 < len(idxs):
                i2 = idxs[j + 1]
                ta2, tb2 = ch['segs'][i2]
                for t1, t2 in ((ta, ta2), (tb, tb2)):
                    p0 = np.array([frame_pt(i, t1)[0], 0., frame_pt(i, t1)[1]])
                    p1 = np.array([frame_pt(i2, t2)[0], 0., frame_pt(i2, t2)[1]])
                    if i in dropped:
                        skipped_poly += 1
                        continue
                    if np.hypot(p1[0] - p0[0], p1[2] - p0[2]) > 2.5:
                        # frame rotation at a corner would sweep a long
                        # diagonal: skip, the next chain paints the far side
                        skipped_poly += 1
                        continue
                    stroke([p0, p1], WHITE)
    # arrows on the aisle network itself, pointing only toward VERIFIED
    # vehicle accesses (spec['verified_accesses']: list of world [x, z]);
    # with none verified there is no confirmed exit, so paint no arrows
    ints, minus, plus = aisle_reach(sections)
    s_max = sections[-1][0]
    unconnected = 0
    accesses = [np.asarray(a, float)[:2] for a in spec.get('verified_accesses', [])]
    s_arrow = 20.
    while accesses and s_arrow < s_max - 10.:
        ia = min(range(len(sections)), key=lambda i: abs(sections[i][0] - s_arrow))
        for j, (ta, tb) in enumerate(ints[ia]):
            if tb - ta < 2.5:
                continue
            conn_m = minus[ia][j]
            conn_p = plus[ia][j]
            if conn_m and conn_p:
                direction = 1. if s_arrow > s_max / 2 else -1.
            elif conn_p:
                direction = 1.
            elif conn_m:
                direction = -1.
            else:
                direction = 1. if s_arrow > s_max / 2 else -1.
                unconnected += 1
            p = frame_pt(ia, (ta + tb) / 2)
            t = sections[ia][2] * direction
            s_perp = np.array([t[1], -t[0]])
            c = np.array([p[0], 0., p[1]])
            t3 = np.array([t[0], 0., t[1]]); s3 = np.array([s_perp[0], 0., s_perp[1]])
            tip = c + t3 * 2.9
            stroke([c - t3 * 1.8, c + t3 * .2], WHITE)
            stroke([c + t3 * .2, tip], WHITE)
            stroke([tip - t3 * 1.5 - s3 * .95, tip], WHITE)
            stroke([tip - t3 * 1.5 + s3 * .95, tip], WHITE)
        s_arrow += 40.
    if unconnected:
        decisions.append('flechas en calle sin conexion a extremos: %d (orientadas al extremo mas cercano)' % unconnected)
    if not accesses:
        decisions.append('sin flechas de direccion: no hay accesos rodados verificados (extremos del grafo no son accesos confirmados)')
    if skipped_poly:
        decisions.append('trazos descartados por salirse del poligono util: %d' % skipped_poly)
    return placed, bands, corr, decisions


def write_mark_group(source, dest, faces, center):
    """Keep GTAR groups 0-2 byte-for-byte; replace only non-colliding paint."""
    raw = source.read_bytes()
    if struct.unpack_from('<4sII', raw) != (b'GTAR', 3, 4):
        raise ValueError(f'not a GTAR road mesh: {source}')
    off = 12
    for _ in range(3):
        nv, ni = struct.unpack_from('<II', raw, off)
        off += 8 + nv * 40 + ni * 4
    rows = np.asarray(faces).reshape(-1,10).copy()
    rows[:,:3] -= center
    vertices, idx = np.unique(np.round(rows,5),axis=0,return_inverse=True)
    dest.parent.mkdir(parents=True,exist_ok=True)
    payload = b''.join(np.asarray(vertices[:,a:b],'<f4').tobytes() for a,b in ((0,3),(3,6),(6,10)))
    tmp = dest.with_suffix('.bin.parkings-tmp')
    tmp.write_bytes(raw[:off]+struct.pack('<II',len(vertices),idx.size)+payload+np.asarray(idx,'<u4').tobytes())
    tmp.replace(dest)


def paint_legacy_legs(spec, chunks, groups):
    legs = []
    for leg in spec['aisle_legs']:
        if isinstance(leg, dict) and 'polyline_world' in leg:
            legs.append(np.asarray([[p[0], 0.0, p[1]] for p in leg['polyline_world']], float))
        else:
            legs.append(assemble(chunks, [tuple(r) for r in leg]))
    q, aisle = aisle_center(legs)
    if len(q) < 2:
        return None, 0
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
    return paint, placed


def write_apron(spec, base, out, chunks, groups):
    from shapely import points, covers
    from .apron import generate
    paint, wipe, lanes, bays = generate(spec,chunks,groups)
    marks = np.asarray(paint.marks).reshape(-1,3,10)
    # Recreate the accepted v3 paint on its original graph lanes from the
    # pristine deck. Never require an already-painted input or wipe native paint.
    kept_v3 = []
    for refs in spec.get('baseline_aisles',[]):
        names = {ref[0] for ref in refs}
        old, _ = paint_legacy_legs({**spec,'aisle_legs':[refs], 'arrow_stations':[]},
                                 {k:chunks[k] for k in names}, {k:groups[k] for k in names})
        if old is not None and old.marks:
            old_marks = np.asarray(old.marks).reshape(-1,3,10)
            stale = covers(wipe,points(old_marks[:,:,[0,2]].mean(1)))
            kept_v3.extend(old_marks[~stale])
    if kept_v3:
        marks = np.concatenate([marks, np.asarray(kept_v3)])
    centers = marks[:,:,[0,2]].mean(1)
    result = []
    for ck,(c, _) in chunks.items():
        d = WORLD/'chunks'/ck/'roads_mesh.bin'
        own = ((centers >= c[[0,2]]-250)&(centers<c[[0,2]]+250)).all(1)
        if own.any():
            write_mark_group(base/d,out/d,np.concatenate([groups[ck][3],marks[own]]),c)
            result.append(out/d)
    print(spec['id'], 'connected aisles:',lanes,'whole cells:',bays,'skipped strokes:',paint.skipped)
    return result


def write_deckfollow(spec, base, out, chunks, groups):
    from shapely import Polygon, union_all
    ring, deck, q, aisle, n = deck_ring(base, spec['chunks'], spec['aisle_legs'])
    paint = Painter(deck)
    depth = float(spec['stall_depth_m']); width = float(spec['stall_width_m'])
    gap = float(spec['aisle_half_gap_m']); inset = float(spec.get('edge_inset_m', .15))
    min_depth = float(spec.get('stall_min_depth_m', depth-.3))
    k = len(q)
    edge = [np.linalg.norm(np.asarray(p)-aisle[:,[0,2]],axis=1) for p in (ring[:k],ring[k:][::-1])]
    paved = union_all(deck.polys,grid_size=.002).buffer(.055)
    samples = np.arange(0.,q[-1]+.001,width)
    center = np.stack([np.interp(samples,q,aisle[:,j]) for j in range(3)],axis=-1)
    normal = lateral(center)
    ext = [np.interp(samples,q,v) for v in edge]
    arrows = spec.get('arrow_stations',[])
    def point(i,t): return center[i]+normal[i]*t
    occupied = []
    seen = set()
    def paint_line(a,b):
        key = tuple(sorted((tuple(a.round(5)),tuple(b.round(5)))))
        if key not in seen:
            seen.add(key)
            paint.polyline([a,b],WHITE)
    def paint_row(side, back, front, ok, min_cells=2):
        chain = []
        count = 0
        for i in range(len(samples)):
            if i+1 < len(samples) and ok[i] and ok[i+1]:
                p = [point(i,side*front[i]),point(i+1,side*front[i+1]),
                     point(i+1,side*back[i+1]),point(i,side*back[i])]
                poly = Polygon([a[[0,2]] for a in p])
                if (poly.is_valid and paved.covers(poly)
                        and all(poly.intersection(o).area<.01 for o in occupied)
                        and all(poly.intersection(o).area<.01 for _,o in chain[-2:])):
                    chain.append((p,poly))
                    continue
            if len(chain) >= min_cells:
                for p,poly in chain:
                    paint_line(p[0],p[3]); paint_line(p[1],p[2]); paint_line(p[2],p[3]); occupied.append(poly)
                    count += 1
            chain = []
        return count
    sides = []
    for side,e in zip((-1.,1.),ext):
        back = e-inset; front = np.maximum(gap,back-depth)
        sides.append(paint_row(side,back,front,back-front >= min_depth))
    central = [0,0]
    if spec.get('center_rows'):
        # A centre island needs two independently clear aisles, not just a
        # momentarily wide total section. No isolated dividers at peaks.
        lane = float(spec.get('center_aisle_width_m',6.0))
        ok = (np.minimum(*ext)-inset >= 2*depth+lane)
        for a in arrows:
            ok &= (np.abs(samples-float(a))>=6.)
        for j,side in enumerate((-1.,1.)):
            central[j] = paint_row(side,np.zeros_like(samples),np.full_like(samples,depth),ok,min_cells=3)
    for station in arrows:
        i = int(np.argmin(np.abs(q-float(station))))
        t = aisle[min(i+2,k-1)]-aisle[max(i-2,0)]; t /= max(np.linalg.norm(t),1e-8)
        s = np.array([t[2],0.,-t[0]]); c = aisle[i]; tip = c+t*2.9
        for a,b in ((c-t*1.8,tip),(tip-t*1.5-s*.95,tip),(tip-t*1.5+s*.95,tip)):
            paint_line(a,b)
    marks = np.asarray(paint.marks).reshape(-1,3,10)
    centers = marks[:,:,[0,2]].mean(1)
    changed = []
    for ck,(c,_) in chunks.items():
        d = WORLD/'chunks'/ck/'roads_mesh.bin'
        prev = groups[ck][3]; own = ((centers>=c[[0,2]]-250)&(centers<c[[0,2]]+250)).all(1)
        if own.any():
            write_mark_group(base/d,out/d,np.concatenate([prev,marks[own]]),c)
            changed.append(out/d)
    print(spec['id'],'edge cells per side:',sides,'center cells per side:',central,
          'max width from sampled deck:',round(float(np.max(ext[0]+ext[1])),2),'skipped strokes:',paint.skipped)
    return changed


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
    if 'apron_fill' in spec:
        return write_apron(spec, base, out, chunks, groups)
    if 'polygon_utm' in spec:
        ring = utm_ring_to_world(spec['polygon_utm'])
        pts = np.asarray(ring, float)
        region = box(pts[:, 0].min() - 15, pts[:, 1].min() - 15, pts[:, 0].max() + 15, pts[:, 1].max() + 15)
        deck = RoadDeck((f for grp in groups.values() for f in grp[:2]), region)
        paint = Painter(deck)
        aisle_w = float(spec.get('aisle_width_m', 6.0))
        depth = float(spec['stall_depth_m']); width = float(spec['stall_width_m'])
        poly, sections = layout_polygon(ring, width, depth, aisle_w)
        placed, bands, corr, decisions = paint_layout(paint, poly, sections, width, depth, spec)
        print(spec['id'], 'layout bands:', len(bands), 'corridors:', len(corr))
        for ch in bands:
            ta, tb = ch['segs'][ch['i0']]
            print('  row band t=%.1f..%.1f s=%.1f..%.1f' % (ta, tb, sections[ch['i0']][0], sections[ch['i1']][0]))
        for ch in corr:
            ta, tb = ch['segs'][ch['i0']]
            print('  corridor t=%.1f..%.1f s=%.1f..%.1f' % (ta, tb, sections[ch['i0']][0], sections[ch['i1']][0]))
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
    if spec.get('deckfollow'):
        return write_deckfollow(spec, base, out, chunks, groups)
    paint, placed = paint_legacy_legs(spec,chunks,groups)
    if paint is None:
        raise ValueError('legacy aisle has fewer than two samples')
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




def _chain_cells(ch, sections):
    """Per-cell world quads of a row chain: one per consecutive station pair,
    with the divider cell at each station start."""
    from shapely import MultiPoint
    idxs = [i for i in sorted(ch['segs']) if ch['i0'] <= i <= ch['i1']]
    def fpt(i, t):
        _, mid, d, _ = sections[i]
        return mid + np.array([-d[1], d[0]]) * t
    cells = []
    for a, b in zip(idxs, idxs[1:]):
        q = [fpt(a, ch['segs'][a][0]), fpt(b, ch['segs'][b][0]),
             fpt(b, ch['segs'][b][1]), fpt(a, ch['segs'][a][1])]
        cells.append((a, MultiPoint([(p[0], p[1]) for p in q]).convex_hull))
    return cells


def resolve_overlaps(sections, bands, decisions, min_area=.4):
    """Detect plan overlap between stall cells of different row chains
    (happens at curvature/structure changes) and drop the overlapping cells
    of the shorter chain. Returns {chain_index: set(dropped_start_stations)}.
    """
    cells = [_chain_cells(ch, sections) for ch in bands]
    dropped = {ci: set() for ci in range(len(bands))}
    order = sorted(range(len(bands)), key=lambda ci: -len(cells[ci]))
    for x in range(len(order)):
        for y in range(x + 1, len(order)):
            hi, lo = order[x], order[y]
            for a, qa in cells[hi]:
                for b, qb in cells[lo]:
                    if qa.intersects(qb) and qa.intersection(qb).area > min_area:
                        dropped[lo].add(b)
    n = sum(len(v) for v in dropped.values())
    if n:
        decisions.append('solapes de huellas entre cadenas resueltos: %d plazas retiradas de cadenas cortas en cambios de curvatura' % n)
    return dropped


def trim_by_turning(sections, poly, bands, stall_d, decisions, max_rounds=12, spec=None):
    """Trim chain ends whose critical-stall exit maneuver fails the
    swept-path test (strictly inside the mask), one stall per round, until
    they pass or the chain is dropped. Returns final bands."""
    stall_step = max(2, int(round(2.5 / .75)))
    bands = [dict(ch) for ch in bands]
    for rnd in range(max_rounds):
        checks, _ = turning_checks(sections, poly, bands, stall_d, spec)
        fails = [(bi, end) for bi, end, mode, ok in checks if ok is not True]
        if not fails:
            if rnd:
                decisions.append('giros OK tras %d ronda(s) de recorte' % rnd)
            return bands
        for bi, end in fails:
            ch = bands[bi]
            ta, tb = ch['segs'][ch[end]]
            if end == 'i0':
                ch['i0'] = min(ch['i1'], ch['i0'] + stall_step)
            else:
                ch['i1'] = max(ch['i0'], ch['i1'] - stall_step)
            decisions.append('cadena t=%.1f..%.1f recortada una plaza en %s: maniobra de salida no verificada dentro de la mascara'
                             % (ta, tb, end))
    kept = []
    checks, _ = turning_checks(sections, poly, bands, stall_d, spec)
    failing = {(bi, end) for bi, end, mode, ok in checks if ok is not True}
    for bi, ch in enumerate(bands):
        if ch['i1'] <= ch['i0'] or sections[ch['i1']][0] - sections[ch['i0']][0] < 5.0:
            decisions.append('cadena descartada: sin longitud util tras recortar maniobras')
        elif any(b == bi for b, _ in failing):
            decisions.append('cadena t=%.1f..%.1f descartada: la maniobra de salida no cabe en la mascara ni con correccion (falta real de espacio)'
                             % (ch['segs'][ch['i0']][0], ch['segs'][ch['i0']][1]))
        else:
            kept.append(ch)
    return kept


def turning_checks(sections, poly, bands, stall_d, spec=None):
    spec = spec or {}
    car_len = float(spec.get('car_length_m', 4.6))
    car_w = float(spec.get('car_width_m', 1.85))
    wheelbase = float(spec.get('car_wheelbase_m', 2.7))
    delta_max = np.radians(float(spec.get('car_max_steer_deg', 33.)))
    """Swept-path proof that a car can leave the critical stall at every row
    chain end: nose-in, reverse out, swing into the aisle toward the exit;
    at ends whose flanking aisle reaches no lot end (turning pockets), a full
    three-point U-turn inside the pocket instead. Returns (checks, paths):
    checks = [(end_label, mode, ok)], paths for rendering."""
    from shapely import Point, Polygon as SPoly, unary_union
    # forbidden space: every painted row chain (other stalls occupied)
    quads = []
    for ch in bands:
        idxs = sorted(ch['segs'])
        def fpt(i, t):
            _, mid, d, _ = sections[i]
            return mid + np.array([-d[1], d[0]]) * t
        for a, b in zip(idxs, idxs[1:]):
            q = [fpt(a, ch['segs'][a][0]), fpt(b, ch['segs'][b][0]),
                 fpt(b, ch['segs'][b][1]), fpt(a, ch['segs'][a][1])]
            # consecutive frames can rotate enough to bowtie the quad
            from shapely import MultiPoint
            quads.append(MultiPoint([(p[0], p[1]) for p in q]).convex_hull)
    forbidden = unary_union(quads) if quads else SPoly()
    # at connected ends the aisle continues through the lot's opening, so a
    # maneuver may use the mouth of the exit road; pockets stay strict
    boundary_open = poly.buffer(2.5).boundary
    boundary = poly.boundary
    ints, minus, plus = aisle_reach(sections)
    r = car_w / 2 + .02
    offs = (-1.55, -.5, .55, 1.6)

    def free_at(x, y, hard):
        p = Point(x, y)
        return (hard.covers(p) and hard.boundary.distance(p) > .35
                and forbidden.distance(p) > r)

    def simulate(start, heading, phases, hard):
        """phases: list of (gear, delta, stop) with stop=('dtheta', val) or
        ('dist', val). Returns (ok, [(x, y)])"""
        x, y, th = start[0], start[1], heading
        path = [(x, y)]
        th0 = th
        for pi, (gear, delta, stop) in enumerate(phases):
            acc = 0.0
            steps = 0
            while steps < 400:
                ds = .2 * gear
                th += ds / wheelbase * np.tan(delta)
                x += ds * np.cos(th)
                y += ds * np.sin(th)
                path.append((x, y))
                for off in offs:
                    cx = x + off * np.cos(th); cy = y + off * np.sin(th)
                    if not free_at(cx, cy, hard):
                        p = Point(cx, cy)
                        return ('colision fase %d paso %d: covers=%s bd=%.2f fd=%.2f'
                                % (pi, steps, hard.covers(p), hard.boundary.distance(p), forbidden.distance(p))), path
                steps += 1
                if stop[0] == 'dtheta':
                    acc = th - th0
                    if (stop[1] > 0 and acc >= stop[1]) or (stop[1] < 0 and acc <= stop[1]):
                        break
                else:
                    acc += abs(ds)
                    if acc >= stop[1]:
                        break
            else:
                return 'sin convergencia en fase', path
        return True, path

    checks = []
    paths = []
    for ci, ch in enumerate(bands):
        idxs = sorted(ch['segs'])
        for end in ('i0', 'i1'):
            i_end = ch[end]
            ta, tb = ch['segs'][i_end]
            _, mid, d, _ = sections[i_end]
            perp = np.array([-d[1], d[0]])
            flanks = [iv for iv in ints[i_end]
                      if abs(iv[1] - ta) < .6 or abs(iv[0] - tb) < .6]
            if not flanks:
                continue
            # car faces away from the widest flanking aisle (nose-in)
            double = (tb - ta) > 1.5 * stall_d
            if double:
                # back-to-back band: test the lower row — aisle on the ta
                # side, nose toward the band center
                face = 1.
            else:
                fl = max(flanks, key=lambda iv: iv[1] - iv[0])
                face = -1. if abs(fl[0] - tb) < .6 else 1.   # aisle at tb -> face -perp
            if double:
                fl = min(flanks, key=lambda iv: abs(iv[1] - ta))  # ta-side aisle
            conn = (minus[i_end][ints[i_end].index(fl)] if end == 'i0'
                    else plus[i_end][ints[i_end].index(fl)])
            sgn = -1. if end == 'i0' else 1.             # exit travels outward
            # nose-in: heading points away from the flanking aisle
            h_stall = np.arctan2(face * perp[1], face * perp[0])
            # car sits in the stall at the chain end (1.5 m in, past the
            # corner stall), nose 0.2 m from the stall's far end
            c_t = ta + .2 + car_len / 2
            p0 = mid + perp * c_t
            p0 = p0 - d * (sgn * 1.5)
            # the car sweeps its own stall plus the straight exit corridor;
            # other stalls stay forbidden
            from shapely import LineString as _LS
            H = face * perp  # heading (nose direction)
            nose = p0 + H * 2.6
            mouth = p0 - H * (stall_d + 1.5)
            own = _LS([(nose[0], nose[1]), (mouth[0], mouth[1])]).buffer(1.4, cap_style=2)
            forbidden = forbidden.difference(own)
            h_aisle = np.arctan2(sgn * d[1], sgn * d[0])
            if conn:
                # reverse out, swing to the aisle heading, drive 6 m
                turn = 1. if ((h_aisle - h_stall + np.pi) % (2 * np.pi) - np.pi) > 0 else -1.
                # reverse straight until the nose clears the stall line,
                # then keep reversing with lock so the nose sweeps AWAY from
                # the stalls while the car rotates to the aisle heading
                ok = False
                for sgn_try in (sgn, -sgn):  # both aisle directions are legal exits
                    h_try = np.arctan2(sgn_try * d[1], sgn_try * d[0])
                    tgt = (h_try - h_stall + np.pi) % (2 * np.pi) - np.pi
                    turn_t = 1. if tgt > 0 else -1.
                    # reverse straight until the nose clears the stall line,
                    # then keep reversing with lock so the nose sweeps AWAY
                    # from the stalls while rotating to the aisle heading
                    phases = [(-1., 0., ('dist', stall_d + 1.4)),
                              (-1., -turn_t * delta_max, ('dtheta', tgt)),
                              (1., 0., ('dist', 6.))]
                    ok, path = simulate(p0, h_stall, phases, poly)  # strictly inside the mask
                    if ok is not True:
                        # two-point exit: reverse-arc 55% of the turn, then a
                        # forward correction to align — how cars really leave
                        # a stall in a narrow aisle
                        phases = [(-1., 0., ('dist', stall_d + 1.4)),
                                  (-1., -turn_t * delta_max, ('dtheta', tgt * .55)),
                                  (1., turn_t * delta_max, ('dtheta', tgt)),
                                  (1., 0., ('dist', 6.))]
                        ok2, path2 = simulate(p0, h_stall, phases, poly)
                        if ok2 is True:
                            ok, path = ok2, path2
                    if ok is True:
                        break
                checks.append((ci, end, 'salida', ok))
            else:
                # pocket: start in the aisle facing the dead end, U-turn
                p_a = mid + perp * ((fl[0] + fl[1]) / 2) + d * (sgn * 2.)
                h0 = np.arctan2(sgn * d[1], sgn * d[0])
                ok = False
                for turn in (1., -1.):
                    phases = [(1., turn * delta_max, ('dtheta', turn * np.radians(80.))),
                              (-1., -turn * delta_max, ('dtheta', turn * np.radians(70.))),
                              (1., turn * delta_max, ('dtheta', turn * np.radians(35.))),
                              (1., 0., ('dist', 4.))]
                    ok, path = simulate(p_a, h0, phases, poly)
                    if ok is True:
                        break
                checks.append((ci, end, 'giro-en-bolsillo', ok))
            paths.append((ci, end, checks[-1][2], checks[-1][3], path))
    return checks, paths


if __name__ == '__main__':
    main()
