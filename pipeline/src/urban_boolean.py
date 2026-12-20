"""2D boolean asphalt/pedestrian union & subtraction before 5m terrain-aligned 3D triangulation (PoC 3.5)."""

from __future__ import annotations

import json
import math
import os
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import shapely
from shapely import box
from shapely.geometry import GeometryCollection, LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge, nearest_points, triangulate as shapely_delaunay_triangulate
from shapely.strtree import STRtree

from .coords import (
    Point2D,
    Ring2D,
    WorldProjection,
    bridge_polygon_holes,
    clean_ring,
    normalize_ring_winding,
    ring_signed_area_xz,
    triangulate_polygon_xz,
)
from .island_mask import IslandMask
from .pedestrian import _write_ped_bin
from .pavement import connector_candidates, is_paved_surface_path, partition_pavement
from .roads import _asphalt_rgba, _emit_dashed_centerline, _emit_flat_ribbon, _write_roads_bin_v3
from .terrain import TerrainData


def _extract_polygons(geom: BaseGeometry | None, min_area: float = 1e-4) -> list[Polygon]:
    """Unwrap Polygon/MultiPolygon/GeometryCollection cleanly into polygons >= min_area."""
    if geom is None or geom.is_empty:
        return []

    out: list[Polygon] = []
    stack: list[BaseGeometry] = [geom]
    while stack:
        g = stack.pop()
        if g.is_empty:
            continue
        if isinstance(g, Polygon):
            if g.area >= min_area:
                out.append(g)
        elif isinstance(g, (MultiPolygon, GeometryCollection)):
            stack.extend(g.geoms)
    return out


def _clean_union(geoms: Sequence[BaseGeometry], min_area: float = 0.05) -> BaseGeometry:
    """Robustly union 2D polygons and discard degenerate slivers."""
    valid_polys: list[Polygon] = []
    for g in geoms:
        valid_polys.extend(_extract_polygons(g, min_area=min_area * 0.25))
    if not valid_polys:
        return GeometryCollection()
    if len(valid_polys) == 1:
        kept = [p for p in valid_polys if p.area >= min_area]
        return kept[0] if kept else GeometryCollection()
    try:
        merged = shapely.unary_union(valid_polys)
    except Exception:
        repaired = [p if p.is_valid else shapely.make_valid(p) for p in valid_polys]
        merged = shapely.unary_union(repaired)
    if not merged.is_valid:
        merged = shapely.make_valid(merged)
    kept = _extract_polygons(merged, min_area=min_area)
    if not kept:
        return GeometryCollection()
    return kept[0] if len(kept) == 1 else MultiPolygon(kept)


def _sample_chunk_hm_batch(
    hm_101: np.ndarray,
    cxmin: float,
    czmin: float,
    cell_m: float,
    pts_xz: np.ndarray | Sequence[Sequence[float]],
) -> np.ndarray:
    """
    Exact barycentric elevation on a chunk's 101x101 terrain_mesh lattice (SW/NE cell split NW->SE):
    matches TerrainData.sample_mesh_tri_xz_batch without global array locks or UTM conversion.
    """
    arr = np.asarray(pts_xz, dtype=np.float64)
    if len(arr) == 0:
        return np.zeros((0,), dtype=np.float32)

    mh, mw = hm_101.shape
    fc = np.clip((arr[:, 0] - cxmin) / cell_m, 0.0, float(mw - 1) - 1e-5)
    fr = np.clip((arr[:, 1] - czmin) / cell_m, 0.0, float(mh - 1) - 1e-5)

    ic = np.floor(fc).astype(np.int32)
    ir = np.floor(fr).astype(np.int32)
    u = (fc - ic).astype(np.float32)
    v = (fr - ir).astype(np.float32)

    z00 = hm_101[ir, ic]
    z10 = hm_101[ir, ic + 1]
    z01 = hm_101[ir + 1, ic]
    z11 = hm_101[ir + 1, ic + 1]

    return np.where(
        u >= v,
        z00 + u * (z10 - z00) + v * (z11 - z10),
        z00 + v * (z01 - z00) + u * (z11 - z01),
    ).astype(np.float32)


def _filter_min_area(geom: BaseGeometry | None, min_area: float = 0.35) -> BaseGeometry:
    polys = _extract_polygons(geom, min_area=min_area)
    if not polys:
        return GeometryCollection()
    return polys[0] if len(polys) == 1 else MultiPolygon(polys)


def _safe_simplify(geom: BaseGeometry, tol: float, min_area: float = 0.05) -> BaseGeometry:
    """Simplify 2D geometry while guaranteeing GEOS validity and dropping sub-threshold slivers."""
    if geom.is_empty:
        return GeometryCollection()
    res = geom.simplify(tol, preserve_topology=True)
    if not res.is_valid:
        res = shapely.make_valid(res)
    return _filter_min_area(res, min_area)


def _safe_diff(a: BaseGeometry, b: BaseGeometry, min_area: float = 0.05) -> BaseGeometry:
    if a.is_empty:
        return GeometryCollection()
    if b.is_empty:
        return _filter_min_area(a, min_area)
    try:
        res = a.difference(b)
    except Exception:
        res = shapely.make_valid(a).difference(shapely.make_valid(b))
    return _filter_min_area(res, min_area)


def _safe_inter(a: BaseGeometry, b: BaseGeometry, min_area: float = 1e-4) -> BaseGeometry:
    if a.is_empty or b.is_empty:
        return GeometryCollection()
    try:
        res = a.intersection(b)
    except Exception:
        res = shapely.make_valid(a).intersection(shapely.make_valid(b))
    return _filter_min_area(res, min_area)


def _extract_linestrings(geom: BaseGeometry | None, min_len: float = 0.2) -> list[LineString]:
    if geom is None or geom.is_empty:
        return []
    out: list[LineString] = []
    stack: list[BaseGeometry] = [geom]
    while stack:
        g = stack.pop()
        if g.is_empty:
            continue
        if isinstance(g, LineString):
            if g.length >= min_len:
                out.append(g)
        elif isinstance(g, (MultiLineString, GeometryCollection)):
            stack.extend(g.geoms)
    return out


def _strip_collinear_xz(ring: Sequence[Point2D], tol: float = 1e-5) -> Ring2D:
    """Remove strictly collinear consecutive points in an open polygon ring while keeping >= 3 vertices."""
    pts = clean_ring(ring, min_dist=5e-4)
    n = len(pts)
    if n <= 3:
        return pts
    kept: Ring2D = []
    for i in range(n):
        a = pts[i - 1]
        b = pts[i]
        c = pts[(i + 1) % n]
        acx, acz = c[0] - a[0], c[1] - a[1]
        acl = math.hypot(acx, acz)
        if acl <= 1e-7:
            continue
        cross = abs((b[0] - a[0]) * acz - (b[1] - a[1]) * acx)
        dot = (b[0] - a[0]) * acx + (b[1] - a[1]) * acz
        if cross / acl <= tol and -1e-6 <= dot <= acl * acl + 1e-6:
            continue
        kept.append(b)
    return kept if len(kept) >= 3 else pts


def _triangulate_cell_polygon(poly: Polygon, _allow_repair: bool = True) -> list[tuple[Point2D, Point2D, Point2D]]:
    """
    Triangulate a 2D Shapely polygon piece (typically inside one 5x5m terrain cell or diagonal triangle).
    Returns triangles with strict CW winding viewed from +Y.
    """
    if poly.area <= 1e-7:
        return []

    ext = [(float(c[0]), float(c[1])) for c in poly.exterior.coords]
    holes = [[(float(c[0]), float(c[1])) for c in r.coords] for r in poly.interiors]
    ext_cw = normalize_ring_winding(_strip_collinear_xz(ext, tol=5e-6), clockwise=True)
    if len(ext_cw) < 3 or ring_signed_area_xz(ext_cw) <= 1e-7:
        return []

    holes_ccw = [normalize_ring_winding(_strip_collinear_xz(h, tol=5e-6), clockwise=False) for h in holes]
    holes_ccw = [h for h in holes_ccw if len(h) >= 3 and abs(ring_signed_area_xz(h)) > 1e-6]

    if not holes_ccw:
        if len(ext_cw) == 3:
            p0, p1, p2 = ext_cw
            if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) < 0.0:
                p1, p2 = p2, p1
            return [(p0, p1, p2)]
        bridged = ext_cw
        ok = True
    else:
        bridged, ok = bridge_polygon_holes(ext_cw, holes_ccw, area_tol=0.05)

    t_idx = triangulate_polygon_xz(bridged)
    tris: list[tuple[Point2D, Point2D, Point2D]] = []
    tri_area = 0.0
    for t in range(0, len(t_idx), 3):
        p0, p1, p2 = bridged[t_idx[t]], bridged[t_idx[t + 1]], bridged[t_idx[t + 2]]
        det = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
        if abs(det) <= 1e-7:
            continue
        if det < 0.0:
            p1, p2 = p2, p1
            det = -det
        tris.append((p0, p1, p2))
        tri_area += 0.5 * det

    if ok and tris and tri_area >= 0.85 * poly.area:
        return tris

    # Fallback for heavily pinched GEOS boundaries in Shapely 2.0.x (keep Delaunay tris inside poly)
    if not poly.is_valid:
        if _allow_repair:
            repaired_tris: list[tuple[Point2D, Point2D, Point2D]] = []
            for vp in _extract_polygons(shapely.make_valid(poly), min_area=1e-4):
                repaired_tris.extend(_triangulate_cell_polygon(vp, _allow_repair=False))
            return repaired_tris if repaired_tris else tris
        return tris

    fallback_tris: list[tuple[Point2D, Point2D, Point2D]] = []
    try:
        for dtri in shapely_delaunay_triangulate(poly):
            if dtri.area <= 1e-7:
                continue
            rep = dtri.representative_point()
            if not poly.contains(rep):
                continue
            dc = [(float(c[0]), float(c[1])) for c in dtri.exterior.coords[:3]]
            if len(dc) < 3:
                continue
            p0, p1, p2 = dc[0], dc[1], dc[2]
            m01 = Point(0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1]))
            m12 = Point(0.5 * (p1[0] + p2[0]), 0.5 * (p1[1] + p2[1]))
            m20 = Point(0.5 * (p2[0] + p0[0]), 0.5 * (p2[1] + p0[1]))
            if not (poly.covers(m01) and poly.covers(m12) and poly.covers(m20)):
                continue
            det = (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0])
            if det < 0.0:
                p1, p2 = p2, p1
            fallback_tris.append((p0, p1, p2))
    except Exception:
        return tris

    return fallback_tris if fallback_tris else tris


def _emit_boolean_skirts(
    geom: BaseGeometry,
    cxmin: float,
    czmin: float,
    cxmax: float,
    czmax: float,
    ccx: float,
    ccz: float,
    hm_101: np.ndarray,
    cell_m: float,
    y_bias: float,
    skirt_depth_m: float,
    skirt_rgba: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
    max_step_m: float = 10.0,
    skip_polys: Sequence[Polygon] | None = None,
    skip_dist: float = 0.18,
    simplify_tol_m: float = 0.0,
) -> None:
    """Emit compact shared-station downward skirts on non-cut perimeter rings & holes."""
    if skirt_depth_m <= 0.01 or geom.is_empty:
        return
    geom_use = _safe_simplify(geom, simplify_tol_m, min_area=0.25) if simplify_tol_m > 0.0 else geom
    polys = _extract_polygons(geom_use, min_area=0.25)
    if not polys:
        return

    sk_col = [skirt_rgba[0], skirt_rgba[1], skirt_rgba[2], skirt_rgba[3]]
    cand_segs: list[tuple[tuple[float, float], tuple[float, float], float, float]] = []
    mid_coords: list[tuple[float, float]] = []
    cand_items: list[int | None] = []

    for poly in polys:
        ext = normalize_ring_winding([(float(c[0]), float(c[1])) for c in poly.exterior.coords], clockwise=True)
        rings = [ext] + [
            normalize_ring_winding([(float(c[0]), float(c[1])) for c in h.coords], clockwise=False)
            for h in poly.interiors
        ]
        for ring in rings:
            n = len(ring)
            if n < 3:
                continue
            for i in range(n):
                ax, az = ring[i]
                bx, bz = ring[(i + 1) % n]
                seg_len = math.hypot(bx - ax, bz - az)
                if seg_len <= 1e-4:
                    continue

                on_cut = (
                    (abs(ax - cxmin) <= 2e-3 and abs(bx - cxmin) <= 2e-3)
                    or (abs(ax - cxmax) <= 2e-3 and abs(bx - cxmax) <= 2e-3)
                    or (abs(az - czmin) <= 2e-3 and abs(bz - czmin) <= 2e-3)
                    or (abs(az - czmax) <= 2e-3 and abs(bz - czmax) <= 2e-3)
                )
                if on_cut:
                    if cand_items and cand_items[-1] is not None:
                        cand_items.append(None)
                    continue

                tx, tz = (bx - ax) / seg_len, (bz - az) / seg_len
                steps = max(1, int(math.ceil(seg_len / max_step_m)))
                for s in range(steps):
                    t0 = s / steps
                    t1 = (s + 1) / steps
                    p0 = (ax + t0 * (bx - ax), az + t0 * (bz - az))
                    p1 = (ax + t1 * (bx - ax), az + t1 * (bz - az))
                    seg_id = len(cand_segs)
                    cand_segs.append((p0, p1, tx, tz))
                    mid_coords.append((0.5 * (p0[0] + p1[0]), 0.5 * (p0[1] + p1[1])))
                    cand_items.append(seg_id)

            if cand_items and cand_items[-1] is not None:
                cand_items.append(None)

    if not cand_segs:
        return

    covered_mask: np.ndarray | None = None
    if skip_polys:
        skip_list = list(skip_polys)
        if skip_list:
            skip_tree = STRtree(skip_list)
            mid_pts = shapely.points(mid_coords)
            hits = skip_tree.query(mid_pts, predicate="dwithin", distance=skip_dist)
            if hits.shape[1] > 0:
                covered_mask = np.zeros(len(cand_segs), dtype=bool)
                covered_mask[hits[0]] = True

    runs_2d: list[list[tuple[float, float]]] = []
    cur_run: list[tuple[float, float]] = []
    prev_t: tuple[float, float] | None = None

    for item in cand_items:
        if item is None or (covered_mask is not None and bool(covered_mask[item])):
            if len(cur_run) >= 2:
                runs_2d.append(cur_run)
            cur_run = []
            prev_t = None
            continue

        p0, p1, tx, tz = cand_segs[item]
        if not cur_run:
            cur_run = [p0, p1]
            prev_t = (tx, tz)
        else:
            gap = math.hypot(p0[0] - cur_run[-1][0], p0[1] - cur_run[-1][1])
            sharp = prev_t is not None and (prev_t[0] * tx + prev_t[1] * tz) < 0.15
            if gap > 1e-3 or sharp:
                if len(cur_run) >= 2:
                    runs_2d.append(cur_run)
                cur_run = [p0, p1]
                prev_t = (tx, tz)
            else:
                cur_run.append(p1)
                prev_t = (tx, tz)

    if len(cur_run) >= 2:
        runs_2d.append(cur_run)

    if not runs_2d:
        return

    all_pts: list[tuple[float, float]] = []
    run_ranges: list[tuple[int, int]] = []
    for r in runs_2d:
        s0 = len(all_pts)
        all_pts.extend(r)
        run_ranges.append((s0, len(all_pts)))

    ys_top = _sample_chunk_hm_batch(hm_101, cxmin, czmin, cell_m, all_pts) + y_bias

    # Shared-station strips: 2 vertices per station + 6 indices per segment
    for r_i, (s0, s1) in enumerate(run_ranges):
        pts = runs_2d[r_i]
        m = len(pts)
        if m < 2:
            continue

        seg_nrms: list[tuple[float, float]] = []
        for i in range(m - 1):
            dx_s = pts[i + 1][0] - pts[i][0]
            dz_s = pts[i + 1][1] - pts[i][1]
            sl = math.hypot(dx_s, dz_s)
            seg_nrms.append((dz_s / sl, -dx_s / sl) if sl > 1e-5 else (0.0, 1.0))

        sb = len(pos_buf)
        for i in range(m):
            nx = nz = 0.0
            if i > 0:
                nx += seg_nrms[i - 1][0]
                nz += seg_nrms[i - 1][1]
            if i < m - 1:
                nx += seg_nrms[i][0]
                nz += seg_nrms[i][1]
            nl = math.hypot(nx, nz)
            snrm = [nx / nl, 0.0, nz / nl] if nl > 1e-6 else [0.0, 0.0, 1.0]
            lx = pts[i][0] - ccx
            lz = pts[i][1] - ccz
            yt = float(ys_top[s0 + i])
            pos_buf.extend([[lx, yt, lz], [lx, yt - skirt_depth_m, lz]])
            nrm_buf.extend([snrm, snrm])
            col_buf.extend([sk_col, sk_col])

        for i in range(m - 1):
            dx_s = pts[i + 1][0] - pts[i][0]
            dz_s = pts[i + 1][1] - pts[i][1]
            if dx_s * dx_s + dz_s * dz_s <= 1e-8:
                continue
            at = sb + 2 * i
            ab = at + 1
            bt = at + 2
            bb = at + 3
            idx_buf.extend([ab, bt, at, ab, bb, bt])


def _fast_clip_rect(geom: BaseGeometry, xmin: float, ymin: float, xmax: float, ymax: float) -> BaseGeometry:
    """Clip a 2D geometry against an axis-aligned rectangle using GEOS clip_by_rect with safe fallback."""
    if geom.is_empty:
        return GeometryCollection()
    try:
        return shapely.clip_by_rect(geom, xmin, ymin, xmax, ymax)
    except Exception:
        return _safe_inter(geom, box(xmin, ymin, xmax, ymax), min_area=1e-4)


def _lerp_edge_sym(p1: Sequence[float], d1: float, p2: Sequence[float], d2: float) -> Point2D:
    """Symmetric zero-crossing edge interpolation so adjacent triangles share bit-identical split vertices."""
    x1, z1 = float(p1[0]), float(p1[1])
    x2, z2 = float(p2[0]), float(p2[1])
    if x1 > x2 or (x1 == x2 and z1 > z2):
        x1, z1, d1, x2, z2, d2 = x2, z2, d2, x1, z1, d1
    t = d1 / (d1 - d2)
    return (x1 + t * (x2 - x1), z1 + t * (z2 - z1))


def _split_tri_by_diag(
    p0: Point2D,
    p1: Point2D,
    p2: Point2D,
    sx0: float,
    sz0: float,
) -> list[tuple[Point2D, Point2D, Point2D]]:
    """Split a CW triangle across the 5m NW->SE cell diagonal (x - sx0) == (z - sz0) without GEOS calls."""
    d0 = (p0[0] - sx0) - (p0[1] - sz0)
    d1 = (p1[0] - sx0) - (p1[1] - sz0)
    d2 = (p2[0] - sx0) - (p2[1] - sz0)
    eps = 1e-6
    if (d0 >= -eps and d1 >= -eps and d2 >= -eps) or (d0 <= eps and d1 <= eps and d2 <= eps):
        return [(p0, p1, p2)]

    s0 = 1 if d0 > eps else (-1 if d0 < -eps else 0)
    s1 = 1 if d1 > eps else (-1 if d1 < -eps else 0)
    s2 = 1 if d2 > eps else (-1 if d2 < -eps else 0)
    if s0 != 0 and s0 != s1 and s0 != s2:
        A, dA, B, dB, C, dC = p0, d0, p1, d1, p2, d2
    elif s1 != 0 and s1 != s2 and s1 != s0:
        A, dA, B, dB, C, dC = p1, d1, p2, d2, p0, d0
    elif s2 != 0 and s2 != s0 and s2 != s1:
        A, dA, B, dB, C, dC = p2, d2, p0, d0, p1, d1
    else:
        return [(p0, p1, p2)]

    if abs(dB) <= eps:
        Q = _lerp_edge_sym(A, dA, C, dC)
        return [(A, B, Q), (Q, B, C)]
    if abs(dC) <= eps:
        P = _lerp_edge_sym(A, dA, B, dB)
        return [(A, P, C), (P, B, C)]

    P = _lerp_edge_sym(A, dA, B, dB)
    Q = _lerp_edge_sym(A, dA, C, dC)
    return [(A, P, Q), (P, B, C), (P, C, Q)]


def _fast_tri_simple_cw(pts: Sequence[Sequence[float]]) -> list[tuple[Point2D, Point2D, Point2D]] | None:
    """Fast O(n) convex fan + reflex-only ear-clipper for simple rings (CW from +Y); returns None on fallback."""
    n_in = len(pts)
    if n_in < 3:
        return None
    ring: list[Point2D] = [(float(pts[0][0]), float(pts[0][1]))]
    for i in range(1, n_in):
        px, pz = float(pts[i][0]), float(pts[i][1])
        if (px - ring[-1][0]) ** 2 + (pz - ring[-1][1]) ** 2 > 1e-10:
            ring.append((px, pz))
    if len(ring) >= 2 and (ring[0][0] - ring[-1][0]) ** 2 + (ring[0][1] - ring[-1][1]) ** 2 <= 1e-10:
        ring.pop()

    n = len(ring)
    if n < 3:
        return []

    area2 = 0.0
    for i in range(n):
        x0, z0 = ring[i]
        x1, z1 = ring[(i + 1) % n]
        area2 += x0 * z1 - x1 * z0
    if abs(area2) <= 1e-7:
        return []
    if area2 < 0.0:
        ring.reverse()

    if n == 3:
        return [(ring[0], ring[1], ring[2])]

    reflex: list[int] = []
    for i in range(n):
        ax, az = ring[i - 1]
        bx, bz = ring[i]
        cx, cz = ring[(i + 1) % n]
        if (bx - ax) * (cz - az) - (bz - az) * (cx - ax) < -1e-9:
            reflex.append(i)

    if not reflex:
        p0 = ring[0]
        fan: list[tuple[Point2D, Point2D, Point2D]] = []
        for i in range(1, n - 1):
            p1, p2 = ring[i], ring[i + 1]
            if (p1[0] - p0[0]) * (p2[1] - p0[1]) - (p1[1] - p0[1]) * (p2[0] - p0[0]) > 1e-8:
                fan.append((p0, p1, p2))
        return fan

    verts = list(range(n))
    ref_set = set(reflex)
    tris: list[tuple[Point2D, Point2D, Point2D]] = []
    guard = n * n + 10
    idx = 0
    while len(verts) > 3 and guard > 0:
        guard -= 1
        m = len(verts)
        clipped = False
        for step in range(m):
            pos = (idx + step) % m
            vi = verts[pos]
            if vi in ref_set:
                continue
            vp = verts[pos - 1]
            vn = verts[(pos + 1) % m]
            ax, az = ring[vp]
            bx, bz = ring[vi]
            cx, cz = ring[vn]
            if (bx - ax) * (cz - az) - (bz - az) * (cx - ax) <= 1e-10:
                continue
            minx = (ax if ax < bx else bx)
            if cx < minx:
                minx = cx
            maxx = (ax if ax > bx else bx)
            if cx > maxx:
                maxx = cx
            minz = (az if az < bz else bz)
            if cz < minz:
                minz = cz
            maxz = (az if az > bz else bz)
            if cz > maxz:
                maxz = cz
            minx -= 1e-9
            maxx += 1e-9
            minz -= 1e-9
            maxz += 1e-9

            ok = True
            for rv in ref_set:
                if rv == vp or rv == vi or rv == vn:
                    continue
                px, pz = ring[rv]
                if px < minx or px > maxx or pz < minz or pz > maxz:
                    continue
                if (
                    (bx - ax) * (pz - az) - (bz - az) * (px - ax) >= -1e-9
                    and (cx - bx) * (pz - bz) - (cz - bz) * (px - bx) >= -1e-9
                    and (ax - cx) * (pz - cz) - (az - cz) * (px - cx) >= -1e-9
                ):
                    ok = False
                    break
            if ok:
                tris.append((ring[vp], ring[vi], ring[vn]))
                verts.pop(pos)
                nm = len(verts)
                for nb_pos in ((pos - 1) % nm, pos % nm):
                    nb_v = verts[nb_pos]
                    if nb_v in ref_set:
                        pa = ring[verts[nb_pos - 1]]
                        pb = ring[nb_v]
                        pc = ring[verts[(nb_pos + 1) % nm]]
                        if (pb[0] - pa[0]) * (pc[1] - pa[1]) - (pb[1] - pa[1]) * (pc[0] - pa[0]) >= -1e-9:
                            ref_set.discard(nb_v)
                idx = pos % nm
                clipped = True
                break
        if not clipped:
            return None

    if len(verts) == 3:
        a, b, c = ring[verts[0]], ring[verts[1]], ring[verts[2]]
        if (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 1e-10:
            tris.append((a, b, c))
    return tris


def _emit_boolean_surface(
    geom: BaseGeometry,
    cxmin: float,
    czmin: float,
    cxmax: float,
    czmax: float,
    ccx: float,
    ccz: float,
    hm_101: np.ndarray,
    cell_m: float,
    y_bias: float,
    rgba: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
    skirt_depth_m: float = 0.0,
    skirt_rgba: tuple[float, float, float, float] | None = None,
    force_5m_mask: np.ndarray | None = None,
    force_5m_all: bool = False,
) -> None:
    """
    Adaptive 10.0m -> 5.0m terrain-aligned surface slicer and draper:
    - Vectorized 50x50 planar test + 100x100 convex NW->SE diagonal ridge check.
    - Supports mandatory 5.0m cell-exact alignment on crosswalks, markings, and chunk seams.
    """
    polys_in = _extract_polygons(geom, min_area=1e-3)
    if not polys_in:
        return

    mh = hm_101.shape[0] - 1  # 100
    nb = mh // 2  # 50
    block_m = cell_m * 2.0  # 10.0 m blocks
    block_area = block_m * block_m
    cell_area = cell_m * cell_m

    z00 = hm_101[0:mh:2, 0:mh:2]
    z20 = hm_101[0:mh:2, 2 : mh + 1 : 2]
    z02 = hm_101[2 : mh + 1 : 2, 0:mh:2]
    z22 = hm_101[2 : mh + 1 : 2, 2 : mh + 1 : 2]
    d0 = hm_101[0:mh:2, 1:mh:2] - 0.5 * (z00 + z20)
    d1 = hm_101[2 : mh + 1 : 2, 1:mh:2] - 0.5 * (z02 + z22)
    d2 = hm_101[1:mh:2, 0:mh:2] - 0.5 * (z00 + z02)
    d3 = hm_101[1:mh:2, 2 : mh + 1 : 2] - 0.5 * (z20 + z22)
    d4 = hm_101[1:mh:2, 1:mh:2] - 0.25 * (z00 + z20 + z02 + z22)
    d5 = 0.25 * ((z00 + z22) - (z20 + z02))
    max_pos10 = np.maximum.reduce([d0, d1, d2, d3, d4, d5])
    max_neg10 = -np.minimum.reduce([d0, d1, d2, d3, d4, d5])
    diag_diff5 = (hm_101[:-1, :-1] + hm_101[1:, 1:]) - (hm_101[:-1, 1:] + hm_101[1:, :-1])

    if force_5m_all:
        ok10_grid = np.zeros((nb, nb), dtype=bool)
        diag_grid = np.abs(diag_diff5) > 0.002
    else:
        if y_bias < 0.15:
            ridge_tol, valley_tol, diag_tol = 0.022, 0.028, 0.045
        else:
            ridge_tol, valley_tol, diag_tol = 0.090, 0.130, 0.200

        ok10_grid = (max_pos10 <= ridge_tol) & (max_neg10 <= valley_tol)
        diag_grid = diag_diff5 > diag_tol
        if force_5m_mask is not None:
            ok10_grid &= ~force_5m_mask
            forced_100 = np.repeat(np.repeat(force_5m_mask, 2, axis=0), 2, axis=1)
            diag_grid |= forced_100 & (np.abs(diag_diff5) > 0.002)

    top_vmap: dict[tuple[int, int], int] = {}
    unique_world_xz: list[tuple[float, float]] = []
    local_tris: list[tuple[int, int, int]] = []

    def get_top_vid(wx: float, wz: float) -> int:
        key = (int(round(wx * 1000.0)), int(round(wz * 1000.0)))
        vid = top_vmap.get(key)
        if vid is None:
            vid = len(unique_world_xz)
            top_vmap[key] = vid
            unique_world_xz.append((wx, wz))
        return vid

    geom_use = polys_in[0] if len(polys_in) == 1 else MultiPolygon(polys_in)
    gxmin, gzmin, gxmax, gzmax = geom_use.bounds
    ir_lo = max(0, int(math.floor((gzmin - czmin) / block_m)))
    ir_hi = min(nb - 1, int(math.ceil((gzmax - czmin) / block_m)) - 1)

    simple_polys: list[Polygon] = []
    simple_diags: list[tuple[float, float] | None] = []
    hole_polys: list[Polygon] = []
    hole_diags: list[tuple[float, float] | None] = []

    row_xlo = max(cxmin, gxmin - 0.1)
    row_xhi = min(cxmax, gxmax + 0.1)

    for ir2 in range(ir_lo, ir_hi + 1):
        z0 = czmin + ir2 * block_m
        z1 = z0 + block_m
        row_clip = _fast_clip_rect(geom_use, row_xlo, z0, row_xhi, z1)
        row_polys = _extract_polygons(row_clip, min_area=1e-4)
        if not row_polys:
            continue

        gr = ir2 * 2
        for rp in row_polys:
            pxmin, _, pxmax, _ = rp.bounds
            ic_lo = max(0, int(math.floor((pxmin - cxmin) / block_m)))
            ic_hi = min(nb - 1, int(math.ceil((pxmax - cxmin) / block_m)) - 1)
            if ic_hi < ic_lo:
                continue

            for ic2 in range(ic_lo, ic_hi + 1):
                bx0 = cxmin + ic2 * block_m
                bx1 = bx0 + block_m
                pc = rp if (ic_lo == ic_hi) else _fast_clip_rect(rp, bx0, z0, bx1, z1)
                if pc.is_empty:
                    continue
                area = pc.area
                if area < 1e-4:
                    continue

                ok10 = bool(ok10_grid[ir2, ic2])
                if area >= block_area - 1e-3:
                    if ok10:
                        v00 = get_top_vid(bx0, z0)
                        v20 = get_top_vid(bx1, z0)
                        v02 = get_top_vid(bx0, z1)
                        v22 = get_top_vid(bx1, z1)
                        local_tris.append((v00, v20, v22))
                        local_tris.append((v00, v22, v02))
                    else:
                        for sz in (0, 1):
                            sz0 = z0 + sz * cell_m
                            sz1 = sz0 + cell_m
                            for sx in (0, 1):
                                sx0 = bx0 + sx * cell_m
                                sx1 = sx0 + cell_m
                                v00 = get_top_vid(sx0, sz0)
                                v10 = get_top_vid(sx1, sz0)
                                v01 = get_top_vid(sx0, sz1)
                                v11 = get_top_vid(sx1, sz1)
                                local_tris.append((v00, v10, v11))
                                local_tris.append((v00, v11, v01))
                    continue

                if ok10:
                    for sp in _extract_polygons(pc, 1e-4):
                        if sp.interiors:
                            hole_polys.append(sp)
                            hole_diags.append(None)
                        else:
                            simple_polys.append(sp)
                            simple_diags.append(None)
                else:
                    gc = ic2 * 2
                    bx_lo, bz_lo, bx_hi, bz_hi = pc.bounds
                    for sz in (0, 1):
                        sz0 = z0 + sz * cell_m
                        sz1 = sz0 + cell_m
                        if bz_hi <= sz0 + 1e-6 or bz_lo >= sz1 - 1e-6:
                            continue
                        for sx in (0, 1):
                            sx0 = bx0 + sx * cell_m
                            sx1 = sx0 + cell_m
                            if bx_hi <= sx0 + 1e-6 or bx_lo >= sx1 - 1e-6:
                                continue
                            spc = _fast_clip_rect(pc, sx0, sz0, sx1, sz1)
                            if spc.is_empty:
                                continue
                            sarea = spc.area
                            if sarea < 1e-4:
                                continue
                            if sarea >= cell_area - 1e-3:
                                v00 = get_top_vid(sx0, sz0)
                                v10 = get_top_vid(sx1, sz0)
                                v01 = get_top_vid(sx0, sz1)
                                v11 = get_top_vid(sx1, sz1)
                                local_tris.append((v00, v10, v11))
                                local_tris.append((v00, v11, v01))
                                continue
                            dinfo = (sx0, sz0) if bool(diag_grid[gr + sz, gc + sx]) else None
                            for sp in _extract_polygons(spc, 1e-4):
                                if sp.interiors:
                                    hole_polys.append(sp)
                                    hole_diags.append(dinfo)
                                else:
                                    simple_polys.append(sp)
                                    simple_diags.append(dinfo)

    def _emit_tri_list(tris: Sequence[tuple[Point2D, Point2D, Point2D]], dinfo: tuple[float, float] | None) -> None:
        if dinfo is not None:
            sx0, sz0 = dinfo
            for t0p, t1p, t2p in tris:
                for p0, p1, p2 in _split_tri_by_diag(t0p, t1p, t2p, sx0, sz0):
                    v0 = get_top_vid(p0[0], p0[1])
                    v1 = get_top_vid(p1[0], p1[1])
                    v2 = get_top_vid(p2[0], p2[1])
                    if v0 != v1 and v1 != v2 and v0 != v2:
                        local_tris.append((v0, v1, v2))
        else:
            for p0, p1, p2 in tris:
                v0 = get_top_vid(p0[0], p0[1])
                v1 = get_top_vid(p1[0], p1[1])
                v2 = get_top_vid(p2[0], p2[1])
                if v0 != v1 and v1 != v2 and v0 != v2:
                    local_tris.append((v0, v1, v2))

    if simple_polys:
        exts = shapely.get_exterior_ring(simple_polys)
        coords, idxs = shapely.get_coordinates(exts, return_index=True)
        counts = np.bincount(idxs, minlength=len(simple_polys))
        starts = np.empty(len(simple_polys) + 1, dtype=np.int64)
        starts[0] = 0
        np.cumsum(counts, out=starts[1:])
        coords_list = coords.tolist()
        for pi in range(len(simple_polys)):
            c0 = int(starts[pi])
            c1 = int(starts[pi + 1])
            ts = _fast_tri_simple_cw(coords_list[c0 : c1 - 1])
            if ts is None:
                ts = _triangulate_cell_polygon(simple_polys[pi])
            if ts:
                _emit_tri_list(ts, simple_diags[pi])

    for sp, dinfo in zip(hole_polys, hole_diags):
        ts = _triangulate_cell_polygon(sp)
        if ts:
            _emit_tri_list(ts, dinfo)

    if local_tris and unique_world_xz:
        ys_top = _sample_chunk_hm_batch(hm_101, cxmin, czmin, cell_m, unique_world_xz) + y_bias
        pts_arr = np.asarray(unique_world_xz, dtype=np.float64)
        nv = len(unique_world_xz)
        loc_arr = np.empty((nv, 3), dtype=np.float64)
        loc_arr[:, 0] = pts_arr[:, 0] - ccx
        loc_arr[:, 1] = ys_top
        loc_arr[:, 2] = pts_arr[:, 1] - ccz

        tri_arr = np.asarray(local_tris, dtype=np.int32)
        p0_a = loc_arr[tri_arr[:, 0]]
        fn = np.cross(loc_arr[tri_arr[:, 1]] - p0_a, loc_arr[tri_arr[:, 2]] - p0_a)
        flip = fn[:, 1] < 0.0
        if np.any(flip):
            fn[flip] = -fn[flip]

        acc_nrm = np.zeros((nv, 3), dtype=np.float64)
        np.add.at(acc_nrm, tri_arr[:, 0], fn)
        np.add.at(acc_nrm, tri_arr[:, 1], fn)
        np.add.at(acc_nrm, tri_arr[:, 2], fn)

        nl = np.linalg.norm(acc_nrm, axis=1)
        valid_n = nl > 1e-8
        acc_nrm[valid_n] /= nl[valid_n, None]
        acc_nrm[~valid_n] = np.array([0.0, 1.0, 0.0], dtype=np.float64)

        nrm_f32 = acc_nrm.astype(np.float32)
        nl32 = np.linalg.norm(nrm_f32, axis=1)
        vn32 = nl32 > 1e-6
        nrm_f32[vn32] /= nl32[vn32, None]
        nrm_f32[~vn32] = np.array([0.0, 1.0, 0.0], dtype=np.float32)

        c_list = [rgba[0], rgba[1], rgba[2], rgba[3]]
        base = len(pos_buf)
        pos_buf.extend(loc_arr.astype(np.float32).tolist())
        nrm_buf.extend(nrm_f32.tolist())
        col_buf.extend([c_list] * nv)
        idx_buf.extend((tri_arr + base).reshape(-1).tolist())

    if skirt_depth_m > 0.01:
        _emit_boolean_skirts(
            geom,
            cxmin,
            czmin,
            cxmax,
            czmax,
            ccx,
            ccz,
            hm_101,
            cell_m,
            y_bias,
            skirt_depth_m,
            skirt_rgba or rgba,
            pos_buf,
            nrm_buf,
            col_buf,
            idx_buf,
        )


def _emit_clipped_zebra_bars(
    near_crossings: Sequence[dict[str, Any]],
    chunk_box: BaseGeometry,
    asphalt_union_chunk: BaseGeometry,
    cxmin: float,
    czmin: float,
    cxmax: float,
    czmax: float,
    ccx: float,
    ccz: float,
    hm_101: np.ndarray,
    cell_m: float,
    y_bias: float,
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
) -> int:
    """
    Collect and union all zebra crosswalk bars clipped strictly inside unified chunk asphalt,
    then drape on exact 5.0m terrain + diagonal cells at +3.2 cm above asphalt.
    """
    clipped_bars: list[Polygon] = []
    emitted = 0

    for cr in near_crossings:
        if not shapely.dwithin(asphalt_union_chunk, Point(cr["cx"], cr["cz"]), 1.5):
            continue
        for bar in cr["zebra_bars_world"]:
            if len(bar) < 3:
                continue
            bar_poly = Polygon([(float(p[0]), float(p[1])) for p in bar])
            if not bar_poly.is_valid:
                bar_poly = shapely.make_valid(bar_poly)
            clipped = _safe_inter(_safe_inter(bar_poly, chunk_box, 0.05), asphalt_union_chunk, 0.10)
            polys = _extract_polygons(clipped, min_area=0.10)
            if polys:
                clipped_bars.extend(polys)
                emitted += 1

    if not clipped_bars:
        return 0

    zebra_union = _clean_union(clipped_bars, min_area=0.10)
    if zebra_union.is_empty:
        return 0

    _emit_boolean_surface(
        zebra_union,
        cxmin,
        czmin,
        cxmax,
        czmax,
        ccx,
        ccz,
        hm_101,
        cell_m,
        y_bias,
        (0.97, 0.97, 0.98, 1.0),
        pos_buf,
        nrm_buf,
        col_buf,
        idx_buf,
        force_5m_all=True,
    )
    return emitted


def _build_sidewalk_curb_bridges(
    osm_sw_lines: Sequence[LineString],
    asp_urban_polys: Sequence[BaseGeometry],
    chunk_box: BaseGeometry,
    parks_raw: BaseGeometry,
    bldg_union: BaseGeometry,
    bridge_max_m: float,
) -> list[Polygon]:
    """
    Bridge artificial green verges between separately mapped OSM `footway=sidewalk` ribbons
    and adjacent urban roadway curbs, preserving explicit parks/gardens and building footprints.
    """
    if not osm_sw_lines or not asp_urban_polys or bridge_max_m <= 0.5:
        return []

    asp_urban_c = _safe_inter(_clean_union(asp_urban_polys, min_area=0.10), chunk_box.buffer(8.0), min_area=0.10)
    urb_polys = _extract_polygons(asp_urban_c, min_area=0.10)
    if not urb_polys:
        return []

    urb_tree = STRtree(urb_polys)
    quads: list[Polygon] = []

    for ls in osm_sw_lines:
        if ls.length < 0.30:
            continue
        pts = _subdivide_pts_3d_xy(list(ls.coords), max_step=6.0)
        for i in range(len(pts) - 1):
            p0 = pts[i]
            p1 = pts[i + 1]
            seg_len = math.hypot(p1[0] - p0[0], p1[1] - p0[1])
            if seg_len < 0.25:
                continue
            seg_ls = LineString([p0, p1])
            cand_idxs = urb_tree.query(seg_ls, predicate="dwithin", distance=bridge_max_m + 0.5)
            if len(cand_idxs) == 0:
                continue
            cand_g = urb_polys[int(cand_idxs[0])] if len(cand_idxs) == 1 else shapely.unary_union([urb_polys[int(k)] for k in cand_idxs])

            pt0, pt1 = Point(p0), Point(p1)
            d0 = float(pt0.distance(cand_g))
            d1 = float(pt1.distance(cand_g))
            if max(d0, d1) <= 0.85 or d0 > bridge_max_m or d1 > bridge_max_m:
                continue

            if d0 <= 0.05:
                q0 = p0
            else:
                np0 = nearest_points(pt0, cand_g)[1]
                q0 = (float(np0.x) + 0.25 * (float(np0.x) - p0[0]) / d0, float(np0.y) + 0.25 * (float(np0.y) - p0[1]) / d0)

            if d1 <= 0.05:
                q1 = p1
            else:
                np1 = nearest_points(pt1, cand_g)[1]
                q1 = (float(np1.x) + 0.25 * (float(np1.x) - p1[0]) / d1, float(np1.y) + 0.25 * (float(np1.y) - p1[1]) / d1)

            if d0 > 0.20 and d1 > 0.20:
                v0x, v0z = q0[0] - p0[0], q0[1] - p0[1]
                v1x, v1z = q1[0] - p1[0], q1[1] - p1[1]
                if v0x * v1x + v0z * v1z <= 0.0:
                    continue

            q_span = math.hypot(q1[0] - q0[0], q1[1] - q0[1])
            if q_span < 0.15 or q_span > max(2.2 * seg_len, seg_len + 5.0):
                continue

            quad = Polygon([p0, p1, q1, q0])
            if not quad.is_valid:
                quad = shapely.make_valid(quad)
            quads.extend(_extract_polygons(quad, min_area=0.10))

    if not quads:
        return []

    bridged = _safe_inter(_clean_union(quads, min_area=0.10), chunk_box, min_area=0.10)
    if not parks_raw.is_empty:
        bridged = _safe_diff(bridged, parks_raw, min_area=0.10)
    if not bldg_union.is_empty:
        bridged = _safe_diff(bridged, bldg_union, min_area=0.10)
    return _extract_polygons(bridged, min_area=0.10)


def _subdivide_pts_3d_xy(pts: Sequence[Sequence[float]], max_step: float = 5.0) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = [(float(pts[0][0]), float(pts[0][1]))]
    for i in range(len(pts) - 1):
        ax, az = float(pts[i][0]), float(pts[i][1])
        bx, bz = float(pts[i + 1][0]), float(pts[i + 1][1])
        d = math.hypot(bx - ax, bz - az)
        if d < 1e-4:
            continue
        steps = max(1, int(math.ceil(d / max_step)))
        for s in range(1, steps + 1):
            t = s / steps
            out.append((ax + t * (bx - ax), az + t * (bz - az)))
    return out


def _emit_solid_centerline(
    pts_local: Sequence[Sequence[float]],
    lateral_offset: float,
    half_w: float,
    y_bias: float,
    rgba: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    """Emit a continuous shared-station stripe along pts_local (CW from +Y)."""
    n = len(pts_local)
    if n < 2:
        return
    c_list = [rgba[0], rgba[1], rgba[2], rgba[3]]
    up = [0.0, 1.0, 0.0]
    sb = len(pos_buf)
    for i in range(n):
        cx, cy, cz = float(pts_local[i][0]), float(pts_local[i][1]) + y_bias, float(pts_local[i][2])
        dx = dz = 0.0
        if i > 0:
            vx, vz = cx - float(pts_local[i - 1][0]), cz - float(pts_local[i - 1][2])
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        if i < n - 1:
            vx, vz = float(pts_local[i + 1][0]) - cx, float(pts_local[i + 1][2]) - cz
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        dl = math.hypot(dx, dz)
        tx, tz = (dx / dl, dz / dl) if dl > 1e-4 else (1.0, 0.0)
        lx_u, lz_u = tz, -tx
        off_l = lateral_offset + half_w
        off_r = lateral_offset - half_w
        pos_buf.extend([
            [cx + lx_u * off_l, cy, cz + lz_u * off_l],
            [cx + lx_u * off_r, cy, cz + lz_u * off_r],
        ])
        nrm_buf.extend([up, up])
        col_buf.extend([c_list, c_list])
    for i in range(n - 1):
        a0 = sb + 2 * i
        b0 = a0 + 1
        a1 = a0 + 2
        b1 = a0 + 3
        idx_buf.extend([a0, a1, b1, a0, b1, b0])


def _process_boolean_chunk_worker(task: dict[str, Any]) -> dict[str, Any]:
    """Worker entrypoint (top-level picklable) for per-chunk 2D booleans and mesh baking."""
    cxmin = float(task["cxmin"])
    czmin = float(task["czmin"])
    cxmax = float(task["cxmax"])
    czmax = float(task["czmax"])
    ccx = float(task["ccx"])
    ccz = float(task["ccz"])
    hm_101: np.ndarray = task["hm_101"]
    chunk_dir = Path(task["chunk_dir_str"])
    chunk_dir.mkdir(parents=True, exist_ok=True)

    cell_m = float(task["cell_m"])
    asphalt_clr = float(task["asphalt_clr"])
    sw_y_bias = float(task["sw_y_bias"])
    marking_y_bias = float(task["marking_y_bias"])
    zebra_y_bias = float(task["zebra_y_bias"])
    asp_skirt = float(task["asp_skirt"])
    sw_skirt = float(task["sw_skirt"])
    plaza_skirt = float(task["plaza_skirt"])

    maj_polys = task["maj_polys"]
    min_polys = task["min_polys"]
    trk_polys = task["trk_polys"]
    rnd_polys = task["rnd_polys"]
    proc_sw_polys = task["proc_sw_polys"]
    marking_lines = task["marking_lines"]
    bidir_marking_lines = task["bidir_marking_lines"]
    double_divider_lines = task["double_divider_lines"]
    osm_sw_polys = task["osm_sw_polys"]
    osm_wk_polys = task["osm_wk_polys"]
    mapped_paths = task["mapped_paths"]
    mapped_decks = task["mapped_decks"]
    plaza_list = task["plaza_list"]
    park_list = task["park_list"]
    hub_discs = task["hub_discs"]
    near_crossings = task["near_crossings"]
    bt_edges = task["bt_edges"]
    bridge_wks = task["bridge_wks"]
    urban_asp_polys = task["urban_asp_polys"]
    osm_sw_lines = task["osm_sw_lines"]
    bldg_polys = task["bldg_polys"]
    curb_bridge_max_m = float(task["curb_bridge_max_m"])
    jardines_excl_poly = task.get("jardines_excl_poly")

    maj_col = (0.20, 0.21, 0.24, 1.0)
    min_col = (0.26, 0.27, 0.30, 1.0)
    trk_col = (0.42, 0.36, 0.28, 1.0)
    asp_sk_col = (0.15, 0.16, 0.18, 1.0)
    sw_deck_col = (0.73, 0.71, 0.67, 1.0)
    sw_curb_col = (0.50, 0.50, 0.48, 1.0)
    stripe_col = (0.94, 0.95, 0.96, 1.0)
    plaza_col = (0.85, 0.77, 0.66, 1.0)
    plaza_sk_col = (0.61, 0.55, 0.47, 1.0)
    # Reserved GTAP material tags consumed by physical_pedestrian.gdshader.
    # Keep top and skirt faces homogeneous; do not assign to unrelated meshes.
    park_col = (0.35, 0.65, 0.37, 1.0)
    park_sk_col = (0.25, 0.47, 0.27, 1.0)

    chunk_box = box(cxmin, czmin, cxmax, czmax)

    # Mandatory 5.0m cells along chunk seams (zero T-junctions across borders) and crosswalks
    nb = (hm_101.shape[0] - 1) // 2  # 50
    block_m = cell_m * 2.0
    asp_force_5m = np.zeros((nb, nb), dtype=bool)
    asp_force_5m[0, :] = True
    asp_force_5m[-1, :] = True
    asp_force_5m[:, 0] = True
    asp_force_5m[:, -1] = True
    for cr in near_crossings:
        rad = 0.5 * float(cr["road_width_m"]) + 5.0
        ir0 = max(0, int(math.floor((float(cr["cz"]) - rad - czmin) / block_m)))
        ir1 = min(nb - 1, int(math.floor((float(cr["cz"]) + rad - czmin) / block_m)))
        ic0 = max(0, int(math.floor((float(cr["cx"]) - rad - cxmin) / block_m)))
        ic1 = min(nb - 1, int(math.floor((float(cr["cx"]) + rad - cxmin) / block_m)))
        if ir1 >= ir0 and ic1 >= ic0:
            asp_force_5m[ir0 : ir1 + 1, ic0 : ic1 + 1] = True

    # A. 2D Asphalt Boolean Union + Disjoint Tier Separation (all ops confined to chunk_box)
    asp_maj_c = _safe_inter(_clean_union(maj_polys, min_area=0.10), chunk_box, min_area=0.05) if maj_polys else GeometryCollection()
    if not asp_maj_c.is_empty:
        asp_maj_c = _safe_simplify(asp_maj_c, 0.04, min_area=0.05)
    asp_min_raw = _safe_inter(_clean_union(min_polys, min_area=0.10), chunk_box, min_area=0.05) if min_polys else GeometryCollection()
    if not asp_min_raw.is_empty:
        asp_min_raw = _safe_simplify(asp_min_raw, 0.04, min_area=0.05)
    asp_min_c = _safe_diff(asp_min_raw, asp_maj_c, 0.05) if not asp_maj_c.is_empty else asp_min_raw
    if trk_polys:
        asp_trk_raw = _safe_inter(_clean_union(trk_polys, min_area=0.10), chunk_box, min_area=0.05)
        if not asp_trk_raw.is_empty:
            asp_trk_raw = _safe_simplify(asp_trk_raw, 0.04, min_area=0.05)
        asp_trk_c = _safe_diff(asp_trk_raw, asp_maj_c, 0.05)
        if not asp_trk_c.is_empty and not asp_min_c.is_empty:
            asp_trk_c = _safe_diff(asp_trk_c, asp_min_c, 0.05)
    else:
        asp_trk_c = GeometryCollection()

    asp_union_parts = [g for g in (asp_maj_c, asp_min_c, asp_trk_c) if not g.is_empty]
    if not asp_union_parts:
        asp_union_c: BaseGeometry = GeometryCollection()
    elif len(asp_union_parts) == 1:
        asp_union_c = asp_union_parts[0]
    else:
        asp_union_c = _clean_union(asp_union_parts, min_area=0.05)

    ov_mm = _safe_inter(asp_maj_c, asp_min_c, min_area=1e-6).area if (not asp_maj_c.is_empty and not asp_min_c.is_empty) else 0.0

    maj_pos: list[list[float]] = []
    maj_nrm: list[list[float]] = []
    maj_col_b: list[list[float]] = []
    maj_idx: list[int] = []
    min_pos: list[list[float]] = []
    min_nrm: list[list[float]] = []
    min_col_b: list[list[float]] = []
    min_idx: list[int] = []
    sw_pos: list[list[float]] = []
    sw_nrm: list[list[float]] = []
    sw_col_b: list[list[float]] = []
    sw_idx: list[int] = []
    mk_pos: list[list[float]] = []
    mk_nrm: list[list[float]] = []
    mk_col_b: list[list[float]] = []
    mk_idx: list[int] = []

    if not asp_maj_c.is_empty:
        _emit_boolean_surface(
            asp_maj_c, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, asphalt_clr, maj_col,
            maj_pos, maj_nrm, maj_col_b, maj_idx,
            force_5m_mask=asp_force_5m,
        )
    if not asp_min_c.is_empty:
        _emit_boolean_surface(
            asp_min_c, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, asphalt_clr, min_col,
            min_pos, min_nrm, min_col_b, min_idx,
            force_5m_mask=asp_force_5m,
        )
    if not asp_trk_c.is_empty:
        _emit_boolean_surface(
            asp_trk_c, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, asphalt_clr, trk_col,
            min_pos, min_nrm, min_col_b, min_idx,
            force_5m_mask=asp_force_5m,
        )

    # B. Pedestrian Union & Sidewalk-Curb Bridging -> Subtraction against Asphalt
    plazas_raw = (
        _safe_inter(_clean_union([*plaza_list, *osm_wk_polys], min_area=0.10), chunk_box, min_area=0.10)
        if (plaza_list or osm_wk_polys)
        else GeometryCollection()
    )
    if not plazas_raw.is_empty:
        plazas_raw = _safe_simplify(plazas_raw, 0.04, min_area=0.10)
    parks_raw = (
        _safe_inter(_clean_union(park_list, min_area=0.10), chunk_box, min_area=0.10)
        if park_list
        else GeometryCollection()
    )
    if not parks_raw.is_empty:
        parks_raw = _safe_simplify(parks_raw, 0.04, min_area=0.10)
    bldg_union = (
        _safe_inter(_clean_union([p.buffer(0.30, quad_segs=2) for p in bldg_polys], min_area=0.5), chunk_box, min_area=0.5)
        if bldg_polys
        else GeometryCollection()
    )

    sw_bridge_polys = _build_sidewalk_curb_bridges(
        osm_sw_lines, urban_asp_polys, chunk_box, parks_raw, bldg_union, curb_bridge_max_m
    )
    had_sw_bridge = 1 if sw_bridge_polys else 0

    sw_sources = [*proc_sw_polys, *osm_sw_polys, *sw_bridge_polys]
    sidewalks_raw = (
        _safe_inter(_clean_union(sw_sources, min_area=0.10), chunk_box, min_area=0.10)
        if sw_sources
        else GeometryCollection()
    )
    if not sidewalks_raw.is_empty:
        sidewalks_raw = _safe_simplify(sidewalks_raw, 0.04, min_area=0.10)

    plazas_clean = _safe_diff(plazas_raw, asp_union_c, min_area=0.35)
    sidewalks_clean = _safe_diff(sidewalks_raw, asp_union_c, min_area=0.35)
    # Mapped paved paths own one finished surface. Do not render the same area
    # as both an untextured plaza path and a road-sidewalk strip.
    if mapped_decks:
        mapped = _safe_inter(_clean_union(mapped_decks), chunk_box)
        protected = _clean_union([parks_raw, bldg_union]
                                 + ([jardines_excl_poly] if jardines_excl_poly is not None else []))
        walk_edges = _extract_polygons(sidewalks_raw, .1) + _extract_polygons(plazas_raw, .1)
        road_edges = _extract_polygons(_clean_union(urban_asp_polys), .1)
        # A short gap may close to a neighboring filled curb or plaza. Don't
        # use limited-access or unclassified track edges as destinations.
        allowed = _clean_union([mapped.buffer(.38), sidewalks_raw.buffer(.38), plazas_raw.buffer(.38),
                                *[edge.buffer(.38) for edge in road_edges]])
        connectors = connector_candidates(mapped_paths, [*road_edges, *walk_edges], allowed, protected,
                                          max_gap=2.5)
        connectors = _safe_inter(connectors, chunk_box)
        # A curated ground pattern or a structural deck still owns its footprint.
        mapped_deck, remaining_walk = partition_pavement(mapped, connectors, asp_union_c, sidewalks_clean, protected)
        plazas_clean = _safe_diff(plazas_clean, mapped_deck, min_area=0.01)
        sidewalks_clean = _clean_union([remaining_walk, mapped_deck], min_area=0.01)
    if not sidewalks_clean.is_empty and not plazas_clean.is_empty:
        sidewalks_clean = _safe_diff(sidewalks_clean, plazas_clean, min_area=0.35)

    parks_clean = _safe_diff(parks_raw, asp_union_c, min_area=0.35)
    if not parks_clean.is_empty and not plazas_clean.is_empty:
        parks_clean = _safe_diff(parks_clean, plazas_clean, min_area=0.35)
    if not parks_clean.is_empty and not sidewalks_clean.is_empty:
        parks_clean = _safe_diff(parks_clean, sidewalks_clean, min_area=0.35)

    if jardines_excl_poly is not None and not jardines_excl_poly.is_empty:
        if not plazas_clean.is_empty:
            plazas_clean = _safe_diff(plazas_clean, jardines_excl_poly, min_area=0.35)
        if not parks_clean.is_empty:
            parks_clean = _safe_diff(parks_clean, jardines_excl_poly, min_area=0.35)
        if not sidewalks_clean.is_empty:
            sidewalks_clean = _safe_diff(sidewalks_clean, jardines_excl_poly, min_area=0.35)

    ov_pa = 0.0
    if not asp_union_c.is_empty:
        for pg in (plazas_clean, sidewalks_clean, parks_clean):
            if not pg.is_empty:
                ov_pa += _safe_inter(pg, asp_union_c, min_area=1e-6).area

    ped_skip_polys = (
        _extract_polygons(plazas_clean, min_area=0.25)
        + _extract_polygons(sidewalks_clean, min_area=0.25)
        + _extract_polygons(parks_clean, min_area=0.25)
    )

    # Asphalt edge skirt strictly along exposed edges NOT covered by adjacent sidewalks/plazas/parks
    if not asp_union_c.is_empty:
        _emit_boolean_skirts(
            asp_union_c, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, asphalt_clr, asp_skirt, asp_sk_col,
            min_pos, min_nrm, min_col_b, min_idx,
            max_step_m=12.0, skip_polys=ped_skip_polys, skip_dist=0.18, simplify_tol_m=0.04,
        )

    if not sidewalks_clean.is_empty:
        _emit_boolean_surface(
            sidewalks_clean, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, sw_y_bias, sw_deck_col,
            sw_pos, sw_nrm, sw_col_b, sw_idx,
            skirt_depth_m=sw_skirt, skirt_rgba=sw_curb_col,
        )

    ped_pos: list[list[float]] = []
    ped_nrm: list[list[float]] = []
    ped_col: list[list[float]] = []
    ped_idx: list[int] = []

    if not plazas_clean.is_empty:
        _emit_boolean_surface(
            plazas_clean, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, sw_y_bias, plaza_col,
            ped_pos, ped_nrm, ped_col, ped_idx,
            skirt_depth_m=plaza_skirt, skirt_rgba=plaza_sk_col,
        )
    if not parks_clean.is_empty:
        _emit_boolean_surface(
            parks_clean, cxmin, czmin, cxmax, czmax, ccx, ccz,
            hm_101, cell_m, sw_y_bias, park_col,
            ped_pos, ped_nrm, ped_col, ped_idx,
            skirt_depth_m=plaza_skirt, skirt_rgba=park_sk_col,
        )

    # C. Separate multi-level highway bridges & tunnels + pedestrian footbridges (preserved 3D ribbons)
    for bt in bt_edges:
        rgba_bt = _asphalt_rgba(bt["highway"], bt["tier"], bt["structure"])
        hw_bt = 0.5 * bt["width_m"]
        is_maj_bt = bt["tier"] == "major"
        ap_pos = maj_pos if is_maj_bt else min_pos
        ap_nrm = maj_nrm if is_maj_bt else min_nrm
        ap_col = maj_col_b if is_maj_bt else min_col_b
        ap_idx = maj_idx if is_maj_bt else min_idx
        for v_loc in bt["runs_local"]:
            v_start = len(ap_pos)
            _emit_flat_ribbon(
                v_loc, hw_bt, -hw_bt, 0.0, rgba_bt,
                ap_pos, ap_nrm, ap_col, ap_idx,
                skirt_depth_left=asp_skirt, skirt_depth_right=asp_skirt, rgba_skirt=asp_sk_col,
            )
            if bt["structure"] == "bridge" and len(ap_pos) > v_start:
                top_indices = [vi for vi in range(v_start, len(ap_pos)) if ap_nrm[vi][1] > 0.5]
                if top_indices:
                    w_top = [(ap_pos[vi][0] + ccx, ap_pos[vi][2] + ccz) for vi in top_indices]
                    req_ys = _sample_chunk_hm_batch(hm_101, cxmin, czmin, cell_m, w_top) + asphalt_clr
                    lift_by_xz: dict[tuple[int, int], float] = {}
                    for vi, ry in zip(top_indices, req_ys):
                        diff_l = float(ry) - float(ap_pos[vi][1])
                        if diff_l > 0.0:
                            k_xz = (int(round(ap_pos[vi][0] * 1000.0)), int(round(ap_pos[vi][2] * 1000.0)))
                            if diff_l > lift_by_xz.get(k_xz, 0.0):
                                lift_by_xz[k_xz] = diff_l
                    if lift_by_xz:
                        for vi in range(v_start, len(ap_pos)):
                            k_xz = (int(round(ap_pos[vi][0] * 1000.0)), int(round(ap_pos[vi][2] * 1000.0)))
                            dl = lift_by_xz.get(k_xz)
                            if dl is not None:
                                ap_pos[vi][1] = float(ap_pos[vi][1]) + dl

    for pbr in bridge_wks:
        c_wk = (0.88, 0.44, 0.36, 1.0) if pbr["kind"] == "steps" else (0.76, 0.68, 0.58, 1.0)
        c_sk = (0.58, 0.32, 0.28, 1.0) if pbr["kind"] == "steps" else (0.54, 0.50, 0.45, 1.0)
        hw_wk = 0.5 * pbr["width_m"]
        _emit_flat_ribbon(
            pbr["points_local"], hw_wk, -hw_wk, 0.0, c_wk,
            ped_pos, ped_nrm, ped_col, ped_idx,
            skirt_depth_left=0.45, skirt_depth_right=0.45, rgba_skirt=c_sk,
        )

    # D. Clip white zebra bars strictly onto asphalt (+3.2 cm) inside RoadMarkings (mk_*, unshaded, no collider)
    zebra_bars_emitted = 0
    if not asp_union_c.is_empty and near_crossings:
        zebra_bars_emitted = _emit_clipped_zebra_bars(
            near_crossings,
            chunk_box,
            asp_union_c,
            cxmin,
            czmin,
            cxmax,
            czmax,
            ccx,
            ccz,
            hm_101,
            cell_m,
            zebra_y_bias,
            mk_pos,
            mk_nrm,
            mk_col_b,
            mk_idx,
        )

    # E. Clip dashed lane dividers & double-solid opposing road centerlines (+2.6 cm)
    markings_emitted = 0
    double_dividers_emitted = 0
    if marking_lines or bidir_marking_lines or double_divider_lines:
        excl_parts: list[BaseGeometry] = list(hub_discs)
        for rp in rnd_polys:
            excl_parts.append(rp.buffer(1.8, quad_segs=3))
        for cr in near_crossings:
            r_cr = max(2.8, 0.45 * cr["road_width_m"] + 1.2)
            if abs(cr["cx"] - ccx) <= 250.0 + r_cr and abs(cr["cz"] - ccz) <= 250.0 + r_cr:
                excl_parts.append(Point(cr["cx"], cr["cz"]).buffer(r_cr, quad_segs=4))
        marking_excl = _clean_union(excl_parts, min_area=0.10) if excl_parts else GeometryCollection()

        def _clip_marking_ls(src_lines: Sequence[LineString]) -> list[LineString]:
            res_ls: list[LineString] = []
            for ls in src_lines:
                try:
                    tr = ls.intersection(chunk_box)
                    if not marking_excl.is_empty:
                        tr = tr.difference(marking_excl)
                    if not asp_union_c.is_empty:
                        tr = tr.intersection(asp_union_c)
                except Exception:
                    continue
                res_ls.extend(_extract_linestrings(tr, min_len=1.5))
            return res_ls

        for mls in _clip_marking_ls(double_divider_lines):
            pts2 = _subdivide_pts_3d_xy(list(mls.coords), max_step=5.0)
            if len(pts2) < 2:
                continue
            ys = _sample_chunk_hm_batch(hm_101, cxmin, czmin, cell_m, pts2) + marking_y_bias
            pts_loc = [[wx - ccx, float(py), wz - ccz] for (wx, wz), py in zip(pts2, ys)]
            _emit_solid_centerline(pts_loc, -0.13, 0.055, 0.0, stripe_col, mk_pos, mk_nrm, mk_col_b, mk_idx)
            _emit_solid_centerline(pts_loc, +0.13, 0.055, 0.0, stripe_col, mk_pos, mk_nrm, mk_col_b, mk_idx)
            double_dividers_emitted += 1
            markings_emitted += 1

        for mls in _clip_marking_ls(bidir_marking_lines):
            pts2 = _subdivide_pts_3d_xy(list(mls.coords), max_step=5.0)
            if len(pts2) < 2:
                continue
            ys = _sample_chunk_hm_batch(hm_101, cxmin, czmin, cell_m, pts2) + marking_y_bias
            pts_loc = [[wx - ccx, float(py), wz - ccz] for (wx, wz), py in zip(pts2, ys)]
            _emit_dashed_centerline(
                pts_loc, 3.0, 3.8, 0.10, 0.0, stripe_col,
                mk_pos, mk_nrm, mk_col_b, mk_idx,
            )
            markings_emitted += 1

        for mls in _clip_marking_ls(marking_lines):
            pts2 = _subdivide_pts_3d_xy(list(mls.coords), max_step=5.0)
            if len(pts2) < 2:
                continue
            ys = _sample_chunk_hm_batch(hm_101, cxmin, czmin, cell_m, pts2) + marking_y_bias
            pts_loc = [[wx - ccx, float(py), wz - ccz] for (wx, wz), py in zip(pts2, ys)]
            _emit_dashed_centerline(
                pts_loc, 3.0, 4.0, 0.09, 0.0, stripe_col,
                mk_pos, mk_nrm, mk_col_b, mk_idx,
            )
            markings_emitted += 1

    roads_bin_path = chunk_dir / "roads_mesh.bin"
    has_roads = bool(maj_idx or min_idx or sw_idx or mk_idx)
    if has_roads:
        _write_roads_bin_v3(
            roads_bin_path,
            [
                (maj_pos, maj_nrm, maj_col_b, maj_idx),
                (min_pos, min_nrm, min_col_b, min_idx),
                (sw_pos, sw_nrm, sw_col_b, sw_idx),
                (mk_pos, mk_nrm, mk_col_b, mk_idx),
            ],
        )
    elif roads_bin_path.exists():
        roads_bin_path.unlink()

    ped_bin_path = chunk_dir / "pedestrian_mesh.bin"
    has_ped = bool(ped_idx)
    if has_ped:
        _write_ped_bin(ped_bin_path, ped_pos, ped_nrm, ped_col, ped_idx)
    elif ped_bin_path.exists():
        ped_bin_path.unlink()

    return {
        "has_roads": has_roads,
        "has_ped": has_ped,
        "road_verts": (len(maj_pos) + len(min_pos) + len(sw_pos) + len(mk_pos)) if has_roads else 0,
        "road_tris": ((len(maj_idx) + len(min_idx) + len(sw_idx) + len(mk_idx)) // 3) if has_roads else 0,
        "ped_verts": len(ped_pos) if has_ped else 0,
        "ped_tris": (len(ped_idx) // 3) if has_ped else 0,
        "markings_emitted": markings_emitted,
        "double_dividers_emitted": double_dividers_emitted,
        "zebra_bars_emitted": zebra_bars_emitted,
        "had_sw_bridge": had_sw_bridge,
        "ov_pa": ov_pa,
        "ov_mm": ov_mm,
    }


def bake_boolean_urban_meshes(
    road_boolean_inputs: dict[str, Any],
    ped_boolean_inputs: dict[str, Any],
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    terrain: TerrainData,
    out_dir: Path,
    building_footprints_xz: Sequence[Polygon] = (),
) -> dict[str, Any]:
    """
    Perform exact per-chunk 2D Shapely boolean operations for layer == 0 roads and pedestrian areas,
    subdivide along the 5.0m terrain lattice, and bake GTAR v3 (`roads_mesh.bin`) + GTAP v2 (`pedestrian_mesh.bin`).
    """
    r_cfg = params["roads"]
    p_cfg = params["pedestrian"]

    margin_m = float(r_cfg.get("boolean_chunk_margin_m", 35.0))
    quad_segs = int(r_cfg.get("boolean_quad_segs", 3))
    cell_m = float(r_cfg.get("boolean_grid_cell_m", 5.0))
    asphalt_clr = float(r_cfg.get("boolean_asphalt_clearance_m", 0.085))
    sw_h = float(r_cfg.get("sidewalk_height_m", 0.15))
    sw_y_bias = asphalt_clr + sw_h
    marking_y_bias = asphalt_clr + float(r_cfg.get("boolean_markings_bias_m", 0.026))
    zebra_y_bias = asphalt_clr + float(r_cfg.get("boolean_zebra_bias_m", 0.032))

    asp_skirt = float(r_cfg.get("asphalt_skirt_depth_m", 0.40))
    sw_skirt = float(r_cfg.get("sidewalk_skirt_depth_m", 0.55))
    plaza_skirt = float(p_cfg.get("plaza_skirt_depth_m", 0.55))
    curb_bridge_max_m = float(r_cfg.get("sidewalk_curb_bridge_max_m", 6.5))
    urban_sw_hw = set(r_cfg.get("urban_sidewalk_highways", ["residential", "tertiary", "secondary", "primary", "living_street"]))
    primary_max_spd = int(r_cfg.get("primary_urban_maxspeed_kmh", 50))

    global_edges = road_boolean_inputs["global_edges"]
    hubs_world = road_boolean_inputs["junction_hubs_world"]
    bridge_tunnel_by_chunk = road_boolean_inputs["bridge_tunnel_edges_by_chunk"]
    parking_apron_polys = road_boolean_inputs.get("parking_apron_polys", [])
    median_fill_polys = road_boolean_inputs.get("median_fill_polys", [])
    median_fill_is_major = road_boolean_inputs.get("median_fill_is_major", [])
    median_divider_lines = road_boolean_inputs.get("median_divider_lines", [])
    median_dashed_lines = road_boolean_inputs.get("median_dashed_lines", [])

    ground_walkways = ped_boolean_inputs["ground_walkways_world"]
    bridge_walkways_by_chunk = ped_boolean_inputs["bridge_walkways_by_chunk"]
    plaza_polys_world = ped_boolean_inputs["plaza_polys_world"]
    crossings_by_chunk = ped_boolean_inputs["crossings_by_chunk"]

    jardines_excl_poly: Polygon | None = None
    jardines_excl_bounds: tuple[float, float, float, float] | None = None
    repo_root = Path(__file__).resolve().parents[2]
    pereda_cut_path = repo_root / "config" / "pereda_cutout.json"
    if pereda_cut_path.exists() and (repo_root / "assets" / "mapa" / "zonas" / "centro" / "pereda").exists():
        p_cut = json.loads(pereda_cut_path.read_text(encoding="utf-8"))
        j_ring = p_cut.get("jardines_exclusion_ring_xz", [])
        if len(j_ring) >= 3:
            jp = Polygon([(float(c[0]), float(c[1])) for c in j_ring])
            if not jp.is_valid:
                jp = shapely.make_valid(jp)
            j_polys = _extract_polygons(jp, min_area=10.0)
            if j_polys:
                jardines_excl_poly = max(j_polys, key=lambda g: g.area)
                jardines_excl_bounds = jardines_excl_poly.bounds

    mvz = terrain.mesh_vertex_z
    assert mvz is not None

    # 1. Pre-build global STRtree spatial indexes with node degrees for square dead-end caps
    road_node_deg: Counter[int] = Counter()
    sw_node_deg: Counter[int] = Counter()
    road_node_r: dict[int, float] = {}
    road_node_tier: dict[int, str] = {}
    sw_node_r: dict[int, float] = {}
    node_xy: dict[int, Point2D] = {}

    for e in global_edges:
        if e["structure"] not in ("ground", "building_passage"):
            continue
        pts2 = e["pts_w2d"]
        if len(pts2) < 2:
            continue
        fn_id, tn_id = int(e["from_node"]), int(e["to_node"])
        node_xy[fn_id] = pts2[0]
        node_xy[tn_id] = pts2[-1]
        road_node_deg[fn_id] += 1
        road_node_deg[tn_id] += 1
        hw_e = 0.5 * e["width_m"]
        road_node_r[fn_id] = max(road_node_r.get(fn_id, 0.0), hw_e)
        road_node_r[tn_id] = max(road_node_r.get(tn_id, 0.0), hw_e)
        if e["tier"] == "major":
            road_node_tier[fn_id] = "major"
            road_node_tier[tn_id] = "major"
        else:
            road_node_tier.setdefault(fn_id, "minor")
            road_node_tier.setdefault(tn_id, "minor")

        sw_max_e = max(float(e["sw_left_w"]), float(e["sw_right_w"]))
        if sw_max_e > 0.0:
            sw_node_deg[fn_id] += 1
            sw_node_deg[tn_id] += 1
            r_sw = hw_e + sw_max_e
            sw_node_r[fn_id] = max(sw_node_r.get(fn_id, 0.0), r_sw)
            sw_node_r[tn_id] = max(sw_node_r.get(tn_id, 0.0), r_sw)

    road_records: list[dict[str, Any]] = []
    road_geoms: list[BaseGeometry] = []
    seen_sw_edges: set[int] = set()
    auto_sw_by_hw: Counter[str] = Counter()

    for e in global_edges:
        if e["structure"] not in ("ground", "building_passage"):
            continue
        pts2 = e["pts_w2d"]
        if len(pts2) < 2:
            continue
        ls = LineString(pts2)
        if ls.length < 0.2:
            continue

        # In (wx, wz), +d single-sided buffer lies on the RIGHT side of travel (roundabout exterior)
        # Square/flat caps eliminate semicircular protruding ends on terminated sidewalks & cul-de-sacs.
        sw_polys_edge: list[Polygon] = []
        if e["sw_left_w"] > 0.0 or e["sw_right_w"] > 0.0:
            if e["id"] not in seen_sw_edges:
                seen_sw_edges.add(e["id"])
                auto_sw_by_hw[e["sidewalk_source_hw"]] += 1
            hw_r = 0.5 * e["width_m"]
            if e["sw_left_w"] > 0.0 and e["sw_right_w"] > 0.0:
                sw_g = ls.buffer(
                    hw_r + max(e["sw_left_w"], e["sw_right_w"]),
                    quad_segs=quad_segs,
                    cap_style="flat",
                    join_style="mitre",
                    mitre_limit=2.0,
                )
                if not sw_g.is_valid:
                    sw_g = shapely.make_valid(sw_g)
                sw_polys_edge.extend(_extract_polygons(sw_g, min_area=0.05))
            else:
                if e["sw_right_w"] > 0.0:
                    sw_g = ls.buffer(
                        +(hw_r + e["sw_right_w"]),
                        single_sided=True,
                        quad_segs=quad_segs,
                        cap_style="flat",
                        join_style="mitre",
                        mitre_limit=2.0,
                    )
                    if not sw_g.is_valid:
                        sw_g = shapely.make_valid(sw_g)
                    sw_polys_edge.extend(_extract_polygons(sw_g, min_area=0.05))
                if e["sw_left_w"] > 0.0:
                    sw_g = ls.buffer(
                        -(hw_r + e["sw_left_w"]),
                        single_sided=True,
                        quad_segs=quad_segs,
                        cap_style="flat",
                        join_style="mitre",
                        mitre_limit=2.0,
                    )
                    if not sw_g.is_valid:
                        sw_g = shapely.make_valid(sw_g)
                    sw_polys_edge.extend(_extract_polygons(sw_g, min_area=0.05))

        asp_cap = "flat" if (road_node_deg[int(e["from_node"])] <= 1 or road_node_deg[int(e["to_node"])] <= 1) else "round"
        asp_g = ls.buffer(0.5 * e["width_m"], quad_segs=quad_segs, cap_style=asp_cap, join_style="round")
        if not asp_g.is_valid:
            asp_g = shapely.make_valid(asp_g)

        road_geoms.append(ls)
        road_records.append(
            {
                "edge": e,
                "ls": ls,
                "asp_poly": asp_g,
                "sw_polys": sw_polys_edge,
            }
        )

    road_tree = STRtree(road_geoms) if road_geoms else None

    sw_joint_polys: list[Polygon] = []
    for nid, deg in sw_node_deg.items():
        if deg >= 2 and nid in node_xy and sw_node_r.get(nid, 0.0) > 0.5:
            jp_sw = Point(node_xy[nid]).buffer(sw_node_r[nid], quad_segs=2)
            sw_joint_polys.extend(_extract_polygons(jp_sw, min_area=0.10))
    sw_joint_tree = STRtree(sw_joint_polys) if sw_joint_polys else None

    # Photo-proven striped-asphalt strips inside mapped parking: convert the
    # procedural sidewalk there to minor asphalt. Empty list = pristine.
    strip_masks = road_boolean_inputs.get("sidewalk_strip_masks", [])
    park_strip_polys: list[Polygon] = []
    if strip_masks:
        strip_u = shapely.union_all(strip_masks, grid_size=0.004)
        for rec in road_records:
            if not rec["sw_polys"]:
                continue
            kept_sw: list[Polygon] = []
            for swp in rec["sw_polys"]:
                if not swp.intersects(strip_u):
                    kept_sw.append(swp)
                    continue
                park_strip_polys.extend(_extract_polygons(swp.intersection(strip_u), min_area=0.25))
                kept_sw.extend(_extract_polygons(swp.difference(strip_u), min_area=0.05))
            rec["sw_polys"] = kept_sw
        if sw_joint_polys:
            kept_j: list[Polygon] = []
            for jp in sw_joint_polys:
                if not jp.intersects(strip_u):
                    kept_j.append(jp)
                    continue
                park_strip_polys.extend(_extract_polygons(jp.intersection(strip_u), min_area=0.25))
                kept_j.extend(_extract_polygons(jp.difference(strip_u), min_area=0.10))
            sw_joint_polys = kept_j
            sw_joint_tree = STRtree(sw_joint_polys) if sw_joint_polys else None
    park_strip_tree = STRtree(park_strip_polys) if park_strip_polys else None

    road_joint_maj_polys: list[Polygon] = []
    road_joint_min_polys: list[Polygon] = []
    for nid, deg in road_node_deg.items():
        if deg >= 2 and nid in node_xy and road_node_r.get(nid, 0.0) > 0.5:
            jp_rd = Point(node_xy[nid]).buffer(road_node_r[nid], quad_segs=2)
            dst_j = road_joint_maj_polys if road_node_tier.get(nid) == "major" else road_joint_min_polys
            dst_j.extend(_extract_polygons(jp_rd, min_area=0.10))
    road_joint_maj_tree = STRtree(road_joint_maj_polys) if road_joint_maj_polys else None
    road_joint_min_tree = STRtree(road_joint_min_polys) if road_joint_min_polys else None

    # Merge contiguous ground walkways by (kind, width_m) before buffering with flat/square caps
    wk_grouped_lines: dict[tuple[str, float, bool], list[LineString]] = defaultdict(list)
    osm_sw_line_records: list[LineString] = []
    for wk in ground_walkways:
        pts2 = wk["pts_w2d"]
        if len(pts2) < 2:
            continue
        ls = LineString(pts2)
        if ls.length < 0.2:
            continue
        if wk["kind"] == "sidewalk":
            osm_sw_line_records.append(ls)
        paved = is_paved_surface_path(str(wk["kind"]), wk.get("surface"), bool(wk.get("grade_separated")))
        wk_grouped_lines[(str(wk["kind"]), round(float(wk["width_m"]), 2), paved)].append(ls)

    wk_records: list[dict[str, Any]] = []
    wk_geoms: list[BaseGeometry] = []
    for (wk_kind, wk_w, paved), seg_list in wk_grouped_lines.items():
        merged_wk = linemerge(seg_list) if len(seg_list) > 1 else seg_list[0]
        merged_ls_list = (
            [merged_wk] if isinstance(merged_wk, LineString)
            else list(getattr(merged_wk, "geoms", ()))
        )
        for mls in merged_ls_list:
            if not isinstance(mls, LineString) or mls.length < 0.2:
                continue
            buf = mls.buffer(0.5 * wk_w, quad_segs=2, cap_style="flat", join_style="mitre", mitre_limit=2.0)
            if not buf.is_valid:
                buf = shapely.make_valid(buf)
            wk_geoms.append(buf)
            wk_records.append({"kind": wk_kind, "poly": buf, "ls": mls, "mapped_paved": paved, "width": wk_w})
    wk_tree = STRtree(wk_geoms) if wk_geoms else None
    osm_sw_line_tree = STRtree(osm_sw_line_records) if osm_sw_line_records else None

    plaza_records: list[dict[str, Any]] = []
    plaza_geoms: list[BaseGeometry] = []
    for pz in plaza_polys_world:
        poly = Polygon(pz["outer_cw"], pz["holes_ccw"])
        if not poly.is_valid:
            poly = shapely.make_valid(poly)
        if poly.area < 0.5:
            continue
        plaza_geoms.append(poly)
        plaza_records.append({"zone_type": pz["zone_type"], "poly": poly})
    plaza_tree = STRtree(plaza_geoms) if plaza_geoms else None

    # Rules that intentionally texture an existing pedestrian surface keep its
    # existing GTAP geometry and material id, rather than creating a second deck.
    authored_mat_chunks = set()
    for manifest in (repo_root / "assets/mapa/zonas").rglob("superficies.json"):
        for rule in json.loads(manifest.read_text(encoding="utf-8")).get("items", []):
            if rule.get("aplicacion") == "malla_peatonal" and rule.get("chunk"):
                authored_mat_chunks.add(rule["chunk"])

    hub_discs = [Point(vx, vz).buffer(hub_r + 1.5, quad_segs=3) for vx, vz, hub_r in hubs_world]
    hub_tree = STRtree(hub_discs) if hub_discs else None

    park_apron_tree = STRtree(parking_apron_polys) if parking_apron_polys else None
    median_tree = STRtree(median_fill_polys) if median_fill_polys else None
    med_div_tree = STRtree(median_divider_lines) if median_divider_lines else None
    med_dash_tree = STRtree(median_dashed_lines) if median_dashed_lines else None
    bldg_valid = [b if b.is_valid else shapely.make_valid(b) for b in building_footprints_xz]
    bldg_tree = STRtree(bldg_valid) if bldg_valid else None

    # 2. Gather per-chunk picklable tasks intersecting each chunk box
    tasks: list[dict[str, Any]] = []
    for cx, cy in island_mask.active_chunks:
        cxmin, czmin, cxmax, czmax = proj.chunk_bounds_xz(cx, cy)
        ccx, ccz = proj.chunk_center_xz(cx, cy)
        chunk_dir = out_dir / "chunks" / f"c_{cx:02d}_{cy:02d}"

        chunk_box = box(cxmin, czmin, cxmax, czmax)
        query_box = box(cxmin - margin_m, czmin - margin_m, cxmax + margin_m, czmax + margin_m)
        urb_box = box(cxmin - 8.0, czmin - 8.0, cxmax + 8.0, czmax + 8.0)
        sw_line_box = box(cxmin - 4.0, czmin - 4.0, cxmax + 4.0, czmax + 4.0)
        rnd_box = box(cxmin - 2.0, czmin - 2.0, cxmax + 2.0, czmax + 2.0)

        maj_polys: list[BaseGeometry] = []
        min_polys: list[BaseGeometry] = []
        trk_polys: list[BaseGeometry] = []
        rnd_polys: list[BaseGeometry] = []
        proc_sw_polys: list[BaseGeometry] = []
        urban_asp_polys: list[BaseGeometry] = []
        marking_lines: list[LineString] = []
        bidir_marking_lines: list[LineString] = []
        double_divider_lines: list[LineString] = []

        if road_tree is not None:
            for ridx in road_tree.query(query_box):
                rec = road_records[int(ridx)]
                e = rec["edge"]
                asp_p = rec["asp_poly"]
                if asp_p.intersects(chunk_box):
                    if e["tier"] == "major":
                        maj_polys.append(asp_p)
                    elif e["highway"] == "track":
                        trk_polys.append(asp_p)
                    else:
                        min_polys.append(asp_p)

                hw_e = e["highway"]
                ref_str = str(e.get("ref") or "").upper()
                is_urb_p = (hw_e != "primary") or (
                    e["maxspeed_kmh"] <= primary_max_spd
                    and not (not e.get("name") and ref_str.startswith(("A-", "S-", "N-")))
                )
                if hw_e in urban_sw_hw and is_urb_p and asp_p.intersects(urb_box):
                    urban_asp_polys.append(asp_p)

                if e["is_roundabout"] and asp_p.intersects(rnd_box):
                    rnd_polys.append(asp_p)

                for swp in rec["sw_polys"]:
                    if swp.intersects(chunk_box):
                        proc_sw_polys.append(swp)

                has_line_cand = (
                    e["structure"] == "ground"
                    and not e["is_roundabout"]
                    and hw_e not in ("track", "service", "living_street")
                    and (e["lanes"] >= 2 or (e["oneway"] == "bidirectional" and e["width_m"] >= 5.6))
                    and rec["ls"].intersects(chunk_box)
                )
                if has_line_cand:
                    if e["oneway"] == "bidirectional":
                        if e["lanes"] >= 4 and hw_e in ("trunk", "primary", "secondary"):
                            double_divider_lines.append(rec["ls"])
                        else:
                            bidir_marking_lines.append(rec["ls"])
                    else:
                        marking_lines.append(rec["ls"])

        if sw_joint_tree is not None:
            for jidx in sw_joint_tree.query(chunk_box):
                jp = sw_joint_polys[int(jidx)]
                if jp.intersects(chunk_box):
                    proc_sw_polys.append(jp)
        if road_joint_maj_tree is not None:
            for jidx in road_joint_maj_tree.query(chunk_box):
                jp = road_joint_maj_polys[int(jidx)]
                if jp.intersects(chunk_box):
                    maj_polys.append(jp)
        if road_joint_min_tree is not None:
            for jidx in road_joint_min_tree.query(chunk_box):
                jp = road_joint_min_polys[int(jidx)]
                if jp.intersects(chunk_box):
                    min_polys.append(jp)

        if park_apron_tree is not None:
            for pidx in park_apron_tree.query(chunk_box):
                pa = parking_apron_polys[int(pidx)]
                if pa.intersects(chunk_box):
                    min_polys.append(pa)

        if park_strip_tree is not None:
            for sidx in park_strip_tree.query(chunk_box):
                pstrip = park_strip_polys[int(sidx)]
                if pstrip.intersects(chunk_box):
                    min_polys.append(pstrip)

        if median_tree is not None:
            for midx in median_tree.query(urb_box):
                mi = int(midx)
                mp = median_fill_polys[mi]
                if mp.intersects(chunk_box):
                    is_m = bool(median_fill_is_major[mi]) if mi < len(median_fill_is_major) else True
                    if is_m:
                        maj_polys.append(mp)
                    else:
                        min_polys.append(mp)
                if mp.intersects(urb_box):
                    urban_asp_polys.append(mp)

        if med_div_tree is not None:
            for didx in med_div_tree.query(chunk_box):
                dls = median_divider_lines[int(didx)]
                if dls.intersects(chunk_box):
                    double_divider_lines.append(dls)
        if med_dash_tree is not None:
            for didx in med_dash_tree.query(chunk_box):
                dls = median_dashed_lines[int(didx)]
                if dls.intersects(chunk_box):
                    marking_lines.append(dls)

        osm_sw_polys: list[BaseGeometry] = []
        osm_sw_lines: list[LineString] = []
        osm_wk_polys: list[BaseGeometry] = []
        mapped_paths: list[tuple[LineString, float]] = []
        mapped_decks: list[BaseGeometry] = []
        authored_chunk = chunk_dir.name in authored_mat_chunks
        if wk_tree is not None:
            for widx in wk_tree.query(chunk_box):
                wrec = wk_records[int(widx)]
                if not wrec["poly"].intersects(chunk_box):
                    continue
                if wrec["mapped_paved"] and not authored_chunk:
                    mapped_decks.append(wrec["poly"])
                    mapped_paths.append((wrec["ls"], wrec["width"]))
                elif wrec["kind"] == "sidewalk":
                    osm_sw_polys.append(wrec["poly"])
                else:
                    osm_wk_polys.append(wrec["poly"])
        if osm_sw_line_tree is not None:
            for sidx in osm_sw_line_tree.query(sw_line_box):
                sls = osm_sw_line_records[int(sidx)]
                if sls.intersects(sw_line_box):
                    osm_sw_lines.extend(_extract_linestrings(sls.intersection(sw_line_box), min_len=0.25))

        plaza_list: list[BaseGeometry] = []
        park_list: list[BaseGeometry] = []
        if plaza_tree is not None:
            for pidx in plaza_tree.query(chunk_box):
                prec = plaza_records[int(pidx)]
                if prec["poly"].intersects(chunk_box):
                    if prec["zone_type"] in ("park", "garden", "playground"):
                        park_list.append(prec["poly"])
                    else:
                        plaza_list.append(prec["poly"])

        bldg_polys_c: list[BaseGeometry] = []
        if bldg_tree is not None:
            for bidx in bldg_tree.query(urb_box):
                bp = bldg_valid[int(bidx)]
                if bp.intersects(urb_box):
                    bldg_polys_c.append(bp)

        bt_edges = bridge_tunnel_by_chunk.get((cx, cy), [])
        bridge_wks = bridge_walkways_by_chunk.get((cx, cy), [])

        if not (
            maj_polys
            or min_polys
            or trk_polys
            or proc_sw_polys
            or osm_sw_polys
            or osm_wk_polys
            or mapped_decks
            or plaza_list
            or park_list
            or bt_edges
            or bridge_wks
        ):
            for stale in (chunk_dir / "roads_mesh.bin", chunk_dir / "pedestrian_mesh.bin"):
                if stale.exists():
                    stale.unlink()
            continue

        hub_discs_c: list[BaseGeometry] = []
        if hub_tree is not None:
            for hidx in hub_tree.query(chunk_box):
                hd = hub_discs[int(hidx)]
                if hd.intersects(chunk_box):
                    hub_discs_c.append(hd)

        near_crossings: list[dict[str, Any]] = []
        for nx_c in (cx - 1, cx, cx + 1):
            for ny_c in (cy - 1, cy, cy + 1):
                for cr in crossings_by_chunk.get((nx_c, ny_c), ()):
                    lim = 250.0 + cr["road_width_m"] + 15.0
                    if abs(cr["cx"] - ccx) <= lim and abs(cr["cz"] - ccz) <= lim:
                        near_crossings.append(
                            {
                                "cx": cr["cx"],
                                "cz": cr["cz"],
                                "road_width_m": cr["road_width_m"],
                                "zebra_bars_world": cr["zebra_bars_world"],
                            }
                        )

        lattice_x, lattice_z = terrain.mesh_origin_xz or (proj.world_xmin, proj.world_zmin)
        c0_glob = round((cxmin - lattice_x) / terrain.mesh_cell_m)
        r0_glob = round((czmin - lattice_z) / terrain.mesh_cell_m)
        hm_101 = mvz[r0_glob : r0_glob + 101, c0_glob : c0_glob + 101].copy()

        chunk_jard_excl = None
        if jardines_excl_poly is not None and jardines_excl_bounds is not None:
            jb = jardines_excl_bounds
            if not (cxmax < jb[0] or cxmin > jb[2] or czmax < jb[1] or czmin > jb[3]):
                chunk_jard_excl = jardines_excl_poly

        tasks.append(
            {
                "cxmin": cxmin,
                "czmin": czmin,
                "cxmax": cxmax,
                "czmax": czmax,
                "ccx": ccx,
                "ccz": ccz,
                "hm_101": hm_101,
                "chunk_dir_str": str(chunk_dir),
                "cell_m": cell_m,
                "asphalt_clr": asphalt_clr,
                "sw_y_bias": sw_y_bias,
                "marking_y_bias": marking_y_bias,
                "zebra_y_bias": zebra_y_bias,
                "asp_skirt": asp_skirt,
                "sw_skirt": sw_skirt,
                "plaza_skirt": plaza_skirt,
                "curb_bridge_max_m": curb_bridge_max_m,
                "maj_polys": maj_polys,
                "min_polys": min_polys,
                "trk_polys": trk_polys,
                "rnd_polys": rnd_polys,
                "proc_sw_polys": proc_sw_polys,
                "urban_asp_polys": urban_asp_polys,
                "marking_lines": marking_lines,
                "bidir_marking_lines": bidir_marking_lines,
                "double_divider_lines": double_divider_lines,
                "osm_sw_polys": osm_sw_polys,
                "osm_sw_lines": osm_sw_lines,
                "osm_wk_polys": osm_wk_polys,
                "mapped_paths": mapped_paths,
                "mapped_decks": mapped_decks,
                "plaza_list": plaza_list,
                "park_list": park_list,
                "bldg_polys": bldg_polys_c,
                "hub_discs": hub_discs_c,
                "near_crossings": near_crossings,
                "bt_edges": bt_edges,
                "bridge_wks": bridge_wks,
                "jardines_excl_poly": chunk_jard_excl,
            }
        )

    # 3. Execute chunk boolean & triangulation work in parallel
    chunks_with_roads = 0
    chunks_with_ped = 0
    total_road_verts = 0
    total_road_tris = 0
    total_ped_verts = 0
    total_ped_tris = 0
    markings_emitted = 0
    double_dividers_emitted = 0
    zebra_bars_emitted = 0
    sidewalk_bridges_chunks = 0
    max_ped_asphalt_overlap_m2 = 0.0
    max_major_minor_overlap_m2 = 0.0

    total_tasks = len(tasks)
    if total_tasks > 0:
        n_workers = min(6, os.cpu_count() or 4, total_tasks)
        print(f"      [boolean] Dispatching {total_tasks} non-empty chunks across {n_workers} workers...", flush=True)

        def _accumulate(res: dict[str, Any]) -> None:
            nonlocal chunks_with_roads, chunks_with_ped
            nonlocal total_road_verts, total_road_tris, total_ped_verts, total_ped_tris
            nonlocal markings_emitted, double_dividers_emitted, zebra_bars_emitted, sidewalk_bridges_chunks
            nonlocal max_ped_asphalt_overlap_m2, max_major_minor_overlap_m2
            if res["has_roads"]:
                chunks_with_roads += 1
                total_road_verts += res["road_verts"]
                total_road_tris += res["road_tris"]
            if res["has_ped"]:
                chunks_with_ped += 1
                total_ped_verts += res["ped_verts"]
                total_ped_tris += res["ped_tris"]
            markings_emitted += res["markings_emitted"]
            double_dividers_emitted += res.get("double_dividers_emitted", 0)
            zebra_bars_emitted += res["zebra_bars_emitted"]
            sidewalk_bridges_chunks += res.get("had_sw_bridge", 0)
            if res["ov_pa"] > max_ped_asphalt_overlap_m2:
                max_ped_asphalt_overlap_m2 = res["ov_pa"]
            if res["ov_mm"] > max_major_minor_overlap_m2:
                max_major_minor_overlap_m2 = res["ov_mm"]

        done_cnt = 0
        if n_workers > 1:
            try:
                with ProcessPoolExecutor(max_workers=n_workers) as pool:
                    futures = [pool.submit(_process_boolean_chunk_worker, t) for t in tasks]
                    for fut in as_completed(futures):
                        _accumulate(fut.result())
                        done_cnt += 1
                        if done_cnt % 50 == 0 or done_cnt == total_tasks:
                            print(f"      [boolean] {done_cnt}/{total_tasks} chunks...", flush=True)
            except (PermissionError, NotImplementedError, OSError) as exc:
                print(f"      [boolean] Pool unavailable ({exc}); running sequential fallback...", flush=True)
                for t in tasks:
                    _accumulate(_process_boolean_chunk_worker(t))
                    done_cnt += 1
                    if done_cnt % 50 == 0 or done_cnt == total_tasks:
                        print(f"      [boolean] {done_cnt}/{total_tasks} chunks...", flush=True)
        else:
            for t in tasks:
                _accumulate(_process_boolean_chunk_worker(t))
                done_cnt += 1
                if done_cnt % 50 == 0 or done_cnt == total_tasks:
                    print(f"      [boolean] {done_cnt}/{total_tasks} chunks...", flush=True)

    return {
        "chunks_with_roads_mesh": chunks_with_roads,
        "chunks_with_pedestrian_mesh": chunks_with_ped,
        "total_road_verts": total_road_verts,
        "total_road_tris": total_road_tris,
        "total_ped_verts": total_ped_verts,
        "total_ped_tris": total_ped_tris,
        "markings_clipped_runs": markings_emitted,
        "double_dividers_emitted": double_dividers_emitted,
        "zebra_bars_emitted": zebra_bars_emitted,
        "sidewalk_bridges_chunks": sidewalk_bridges_chunks,
        "max_ped_asphalt_overlap_m2": round(max_ped_asphalt_overlap_m2, 6),
        "max_major_minor_overlap_m2": round(max_major_minor_overlap_m2, 6),
        "auto_sidewalk_edges_by_hw": dict(auto_sw_by_hw),
    }
