"""Coordinate transformations, chunk grid indexing, and 2D (XZ) geometry utilities."""

from __future__ import annotations

import math
from typing import Iterable, Sequence

import numpy as np

Point2D = tuple[float, float]
Ring2D = list[Point2D]

EPS = 1e-6


class WorldProjection:
    """
    Converts EPSG:25830 UTM coordinates (E, N) to unified world Godot (x, z)
    centered at source_origin_e_n_m (Paseo de Pereda = (0, 0)), north_up=True:
        x = easting - origin_e   (+X East)
        z = -(northing - origin_n) (-Z North, +Z South)
    Also manages the 500x500 m spatial chunk grid (cx, cy).
    """

    def __init__(
        self,
        origin_e_n_m: Sequence[float],
        chunk_size_m: float = 500.0,
        grid_origin_e_n_m: Sequence[float] = (420500.0, 4806500.0),
        grid_size_x_y: Sequence[int] = (44, 20),
    ) -> None:
        self.origin_x = float(origin_e_n_m[0])
        self.origin_y = float(origin_e_n_m[1])
        self.chunk_size_m = float(chunk_size_m)
        self.grid_origin_e = float(grid_origin_e_n_m[0])
        self.grid_origin_n = float(grid_origin_e_n_m[1])
        self.grid_nx = int(grid_size_x_y[0])
        self.grid_ny = int(grid_size_x_y[1])

        self.world_xmin = self.grid_origin_e - self.origin_x
        self.world_xmax = self.grid_origin_e + self.grid_nx * self.chunk_size_m - self.origin_x
        self.world_zmax = -(self.grid_origin_n - self.origin_y)
        self.world_zmin = -(self.grid_origin_n + self.grid_ny * self.chunk_size_m - self.origin_y)

    def utm_to_xz(self, easting_m: float, northing_m: float) -> Point2D:
        """Convert UTM (easting, northing) in float64 to world (x=+East, z=+South)."""
        return (
            round(float(easting_m) - self.origin_x, 4),
            round(-(float(northing_m) - self.origin_y), 4),
        )

    def xz_to_utm(self, x: float, z: float) -> Point2D:
        """Convert Godot world (x, z) back to EPSG:25830 (easting, northing)."""
        return (float(x) + self.origin_x, self.origin_y - float(z))

    def utm_ring_to_xz(self, coords: Iterable[Sequence[float]]) -> Ring2D:
        """Convert a GeoJSON coordinate ring into a cleaned open XZ ring."""
        pts = [self.utm_to_xz(c[0], c[1]) for c in coords]
        return clean_ring(pts)

    def utm_to_chunk(self, easting_m: float, northing_m: float) -> tuple[int, int]:
        """Return (cx, cy) chunk indices clamped to the grid."""
        cx = int(math.floor((float(easting_m) - self.grid_origin_e) / self.chunk_size_m))
        cy = int(math.floor((float(northing_m) - self.grid_origin_n) / self.chunk_size_m))
        cx = max(0, min(self.grid_nx - 1, cx))
        cy = max(0, min(self.grid_ny - 1, cy))
        return cx, cy

    def xz_to_chunk(self, x: float, z: float) -> tuple[int, int]:
        """Return (cx, cy) chunk indices from world (x, z)."""
        e, n = self.xz_to_utm(x, z)
        return self.utm_to_chunk(e, n)

    def chunk_bounds_utm(self, cx: int, cy: int) -> tuple[float, float, float, float]:
        """Return (emin, nmin, emax, nmax) in EPSG:25830."""
        e0 = self.grid_origin_e + cx * self.chunk_size_m
        n0 = self.grid_origin_n + cy * self.chunk_size_m
        return (e0, n0, e0 + self.chunk_size_m, n0 + self.chunk_size_m)

    def chunk_bounds_xz(self, cx: int, cy: int) -> tuple[float, float, float, float]:
        """Return (xmin, zmin, xmax, zmax) in Godot world coordinates."""
        e0, n0, e1, n1 = self.chunk_bounds_utm(cx, cy)
        xmin = e0 - self.origin_x
        xmax = e1 - self.origin_x
        zmin = -(n1 - self.origin_y)
        zmax = -(n0 - self.origin_y)
        return (xmin, zmin, xmax, zmax)

    def chunk_center_xz(self, cx: int, cy: int) -> Point2D:
        """Return world (x, z) center of chunk (cx, cy)."""
        xmin, zmin, xmax, zmax = self.chunk_bounds_xz(cx, cy)
        return (round(0.5 * (xmin + xmax), 4), round(0.5 * (zmin + zmax), 4))


def clean_ring(ring: Sequence[Point2D], min_dist: float = 1e-3) -> Ring2D:
    """Remove closing duplicate vertex and consecutive near-duplicate vertices."""
    if not ring:
        return []
    cleaned: Ring2D = []
    min_d_sq = min_dist * min_dist
    for x, z in ring:
        pt = (float(x), float(z))
        if not cleaned:
            cleaned.append(pt)
        else:
            dx = pt[0] - cleaned[-1][0]
            dz = pt[1] - cleaned[-1][1]
            if dx * dx + dz * dz >= min_d_sq:
                cleaned.append(pt)
    if len(cleaned) > 1:
        dx = cleaned[0][0] - cleaned[-1][0]
        dz = cleaned[0][1] - cleaned[-1][1]
        if dx * dx + dz * dz < min_d_sq:
            cleaned.pop()
    return cleaned


def ring_signed_area_xz(ring: Sequence[Point2D]) -> float:
    """
    Signed area in (x, z) plane.
    With +X right and +Z down (viewed from +Y):
    > 0 means clockwise (CW), < 0 means counter-clockwise (CCW).
    """
    n = len(ring)
    if n < 3:
        return 0.0
    total = 0.0
    x1, z1 = ring[-1]
    for x2, z2 in ring:
        total += x1 * z2 - x2 * z1
        x1, z1 = x2, z2
    return 0.5 * total


def normalize_ring_winding(ring: Sequence[Point2D], clockwise: bool = True) -> Ring2D:
    """Return a clean ring oriented CW (if clockwise=True) or CCW (if False)."""
    pts = clean_ring(ring)
    if len(pts) < 3:
        return pts
    area = ring_signed_area_xz(pts)
    if clockwise and area < 0.0:
        pts.reverse()
    elif not clockwise and area > 0.0:
        pts.reverse()
    return pts


def point_in_ring_xz(x: float, z: float, ring: Sequence[Point2D]) -> bool:
    """Ray-casting point-in-ring test in XZ."""
    n = len(ring)
    if n < 3:
        return False
    inside = False
    x1, z1 = ring[-1]
    for x2, z2 in ring:
        if ((z1 > z) != (z2 > z)) and (x < (x2 - x1) * (z - z1) / (z2 - z1 + 1e-15) + x1):
            inside = not inside
        x1, z1 = x2, z2
    return inside


def point_in_ring_batch(xs: np.ndarray, ys: np.ndarray, ring_np: np.ndarray) -> np.ndarray:
    """Vectorized point-in-polygon ray-casting for arrays of coordinates (xs, ys)."""
    rx = ring_np[:, 0]
    ry = ring_np[:, 1]
    x1 = rx
    y1 = ry
    x2 = np.roll(rx, -1)
    y2 = np.roll(ry, -1)

    inside = np.zeros(xs.shape, dtype=bool)
    px = xs[:, None]
    py = ys[:, None]
    cond_y = (y1[None, :] > py) != (y2[None, :] > py)
    x_intersect = (x2[None, :] - x1[None, :]) * (py - y1[None, :]) / (y2[None, :] - y1[None, :] + 1e-15) + x1[None, :]
    crossings = cond_y & (px < x_intersect)
    inside = np.bitwise_xor.reduce(crossings, axis=1)
    return inside


def point_in_polygon_xz(x: float, z: float, outer: Sequence[Point2D], holes: Sequence[Sequence[Point2D]]) -> bool:
    """Check if (x, z) lies inside outer ring and outside all holes."""
    if not point_in_ring_xz(x, z, outer):
        return False
    for hole in holes:
        if point_in_ring_xz(x, z, hole):
            return False
    return True


def point_to_segment_dist_and_proj(
    px: float,
    pz: float,
    ax: float,
    az: float,
    bx: float,
    bz: float,
) -> tuple[float, float, float, float]:
    """Return (distance, closest_x, closest_z, t) from point P to segment AB."""
    dx = bx - ax
    dz = bz - az
    len_sq = dx * dx + dz * dz
    if len_sq <= 1e-12:
        return math.hypot(px - ax, pz - az), ax, az, 0.0
    t = ((px - ax) * dx + (pz - az) * dz) / len_sq
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    cx = ax + t * dx
    cz = az + t * dz
    return math.hypot(px - cx, pz - cz), cx, cz, t


def point_to_ring_distance_and_edge(
    px: float,
    pz: float,
    ring: Sequence[Point2D],
) -> tuple[float, Point2D, Point2D, Point2D]:
    """Return (min_dist, closest_point, edge_a, edge_b) for a closed ring."""
    best_dist = float("inf")
    best_pt: Point2D = (px, pz)
    best_a: Point2D = ring[0]
    best_b: Point2D = ring[0]
    n = len(ring)
    for i in range(n):
        a = ring[i]
        b = ring[(i + 1) % n]
        dist, cx, cz, _ = point_to_segment_dist_and_proj(px, pz, a[0], a[1], b[0], b[1])
        if dist < best_dist:
            best_dist = dist
            best_pt = (cx, cz)
            best_a = a
            best_b = b
    return best_dist, best_pt, best_a, best_b


def clip_segment_to_rect(
    x0: float,
    z0: float,
    x1: float,
    z1: float,
    xmin: float,
    zmin: float,
    xmax: float,
    zmax: float,
) -> tuple[float, float, float, float, float, float] | None:
    """
    Liang-Barsky segment clipping against [xmin, xmax] x [zmin, zmax].
    Returns (cx0, cz0, cx1, cz1, t0, t1) or None if outside.
    """
    dx = x1 - x0
    dz = z1 - z0
    t0 = 0.0
    t1 = 1.0
    for p, q in ((-dx, x0 - xmin), (dx, xmax - x0), (-dz, z0 - zmin), (dz, zmax - z0)):
        if abs(p) <= 1e-12:
            if q < -1e-9:
                return None
        else:
            r = q / p
            if p < 0.0:
                if r > t1:
                    return None
                if r > t0:
                    t0 = r
            else:
                if r < t0:
                    return None
                if r < t1:
                    t1 = r
    if t1 < t0 - 1e-12:
        return None
    if abs(t1 - t0) <= 1e-9 and (dx * dx + dz * dz) > 1e-6:
        return None
    return (
        x0 + t0 * dx,
        z0 + t0 * dz,
        x0 + t1 * dx,
        z0 + t1 * dz,
        t0,
        t1,
    )


def clip_polyline3d_to_rect_xz(
    pts: Sequence[Sequence[float]],
    xmin: float,
    zmin: float,
    xmax: float,
    zmax: float,
) -> list[list[list[float]]]:
    """
    Clip a 3D polyline (x, y, z) to an XZ axis-aligned chunk rectangle.
    Interpolates Y linearly at clip boundaries and splits into maximal contiguous runs.
    """
    if len(pts) < 2:
        return []
    runs: list[list[list[float]]] = []
    current: list[list[float]] = []

    for i in range(len(pts) - 1):
        ax, ay, az = float(pts[i][0]), float(pts[i][1]), float(pts[i][2])
        bx, by, bz = float(pts[i + 1][0]), float(pts[i + 1][1]), float(pts[i + 1][2])
        clipped = clip_segment_to_rect(ax, az, bx, bz, xmin, zmin, xmax, zmax)
        if clipped is None:
            if len(current) >= 2:
                runs.append(current)
            current = []
            continue

        cx0, cz0, cx1, cz1, t0, t1 = clipped
        cy0 = ay + t0 * (by - ay)
        cy1 = ay + t1 * (by - ay)
        p_start = [round(cx0, 4), round(cy0, 4), round(cz0, 4)]
        p_end = [round(cx1, 4), round(cy1, 4), round(cz1, 4)]

        if math.hypot(p_end[0] - p_start[0], p_end[2] - p_start[2]) < 1e-4:
            if len(current) >= 2 and t1 >= 1.0 - 1e-6:
                continue
            continue

        if not current:
            current = [p_start, p_end]
        else:
            last = current[-1]
            if math.hypot(last[0] - p_start[0], last[2] - p_start[2]) <= 1e-2:
                current.append(p_end)
            else:
                if len(current) >= 2:
                    runs.append(current)
                current = [p_start, p_end]

    if len(current) >= 2:
        runs.append(current)
    return runs


def _orient2d(ax: float, az: float, bx: float, bz: float, cx: float, cz: float) -> float:
    return (bx - ax) * (cz - az) - (bz - az) * (cx - ax)


def _segments_properly_intersect(
    a: Point2D,
    b: Point2D,
    c: Point2D,
    d: Point2D,
    tol: float = 1e-7,
) -> bool:
    """True if segment AB crosses segment CD strictly."""
    if max(a[0], b[0]) < min(c[0], d[0]) - tol:
        return False
    if min(a[0], b[0]) > max(c[0], d[0]) + tol:
        return False
    if max(a[1], b[1]) < min(c[1], d[1]) - tol:
        return False
    if min(a[1], b[1]) > max(c[1], d[1]) + tol:
        return False

    o1 = _orient2d(a[0], a[1], b[0], b[1], c[0], c[1])
    o2 = _orient2d(a[0], a[1], b[0], b[1], d[0], d[1])
    o3 = _orient2d(c[0], c[1], d[0], d[1], a[0], a[1])
    o4 = _orient2d(c[0], c[1], d[0], d[1], b[0], b[1])

    if (o1 > tol and o2 < -tol or o1 < -tol and o2 > tol) and (
        o3 > tol and o4 < -tol or o3 < -tol and o4 > tol
    ):
        return True
    return False


def _point_near_any_vertex(p: Point2D, q: Point2D, tol: float = 1e-5) -> bool:
    dx = p[0] - q[0]
    dz = p[1] - q[1]
    return (dx * dx + dz * dz) < tol * tol


def _in_cw_interior_wedge(prev_pt: Point2D, v_pt: Point2D, next_pt: Point2D, target_pt: Point2D) -> bool:
    """True if ray v_pt->target_pt falls strictly inside the interior wedge of a CW ring at v_pt."""
    turn = _orient2d(prev_pt[0], prev_pt[1], v_pt[0], v_pt[1], next_pt[0], next_pt[1])
    o_prev = _orient2d(prev_pt[0], prev_pt[1], v_pt[0], v_pt[1], target_pt[0], target_pt[1])
    o_next = _orient2d(v_pt[0], v_pt[1], next_pt[0], next_pt[1], target_pt[0], target_pt[1])
    if turn > 1e-9:
        return o_prev > 1e-9 and o_next > 1e-9
    return o_prev > 1e-9 or o_next > 1e-9


def _segment_clear_of_rings(
    m: Point2D,
    v: Point2D,
    rings: Sequence[Sequence[Point2D]],
    tol: float = 1e-6,
) -> bool:
    """Verify bridge segment MV does not cross any edge or pass through a third vertex."""
    for ring in rings:
        n = len(ring)
        for i in range(n):
            a = ring[i]
            b = ring[(i + 1) % n]
            if (
                _point_near_any_vertex(m, a)
                or _point_near_any_vertex(m, b)
                or _point_near_any_vertex(v, a)
                or _point_near_any_vertex(v, b)
            ):
                continue
            if _segments_properly_intersect(m, v, a, b, tol=tol):
                return False
            for pt in (a, b):
                dist, _, _, t = point_to_segment_dist_and_proj(pt[0], pt[1], m[0], m[1], v[0], v[1])
                if 0.0 < t < 1.0 and dist < 1e-4:
                    return False
    return True


def _point_in_triangle_strict(p: Point2D, a: Point2D, b: Point2D, c: Point2D) -> bool:
    """Check if p is inside triangle ABC."""
    o1 = _orient2d(a[0], a[1], b[0], b[1], p[0], p[1])
    o2 = _orient2d(b[0], b[1], c[0], c[1], p[0], p[1])
    o3 = _orient2d(c[0], c[1], a[0], a[1], p[0], p[1])
    has_neg = (o1 < -1e-7) or (o2 < -1e-7) or (o3 < -1e-7)
    has_pos = (o1 > 1e-7) or (o2 > 1e-7) or (o3 > 1e-7)
    return not (has_neg and has_pos)


def bridge_polygon_holes(
    outer_ring: Sequence[Point2D],
    holes: Sequence[Sequence[Point2D]],
    area_tol: float = 0.05,
) -> tuple[Ring2D, bool]:
    """
    Merge interior holes into an outer ring via wedge-checked visibility bridges
    (or direct splice when a hole touches the outer boundary at a shared vertex).
    Returns (bridged_ring_cw, area_verified).
    """
    outer = normalize_ring_winding(outer_ring, clockwise=True)
    clean_holes = [normalize_ring_winding(h, clockwise=False) for h in holes if len(clean_ring(h)) >= 3]
    if not clean_holes:
        return outer, True

    expected_area = ring_signed_area_xz(outer) + sum(ring_signed_area_xz(h) for h in clean_holes)

    indexed_holes: list[tuple[float, int, Ring2D]] = []
    for h in clean_holes:
        m_idx = max(range(len(h)), key=lambda i: (h[i][0], -h[i][1]))
        indexed_holes.append((h[m_idx][0], m_idx, h))
    indexed_holes.sort(key=lambda item: item[0], reverse=True)

    merged = list(outer)
    for k, (_, m_idx, hole) in enumerate(indexed_holes):
        remaining = [item[2] for item in indexed_holes[k + 1 :]]

        shared_pair: tuple[int, int] | None = None
        for v_i, v_pt in enumerate(merged):
            for h_i, h_pt in enumerate(hole):
                if _point_near_any_vertex(v_pt, h_pt, tol=1e-4):
                    shared_pair = (v_i, h_i)
                    break
            if shared_pair is not None:
                break

        if shared_pair is not None:
            v_i, h_i = shared_pair
            hole_rotated = hole[h_i:] + hole[:h_i]
            merged = merged[: v_i + 1] + hole_rotated[1:] + [merged[v_i]] + merged[v_i + 1 :]
            continue

        m_pt = hole[m_idx]
        n_m = len(merged)
        all_rings = [merged, hole, *remaining]
        h_prev = hole[(m_idx - 1) % len(hole)]
        h_next = hole[(m_idx + 1) % len(hole)]
        candidates = sorted(
            range(n_m),
            key=lambda i: math.hypot(merged[i][0] - m_pt[0], merged[i][1] - m_pt[1]),
        )
        chosen: int | None = None
        for idx in candidates:
            v_pt = merged[idx]
            if _point_near_any_vertex(m_pt, v_pt, tol=1e-4):
                continue
            prev_pt = merged[(idx - 1) % n_m]
            next_pt = merged[(idx + 1) % n_m]
            if not _in_cw_interior_wedge(prev_pt, v_pt, next_pt, m_pt):
                continue
            if not _in_cw_interior_wedge(h_prev, m_pt, h_next, v_pt):
                continue
            mid = (0.5 * (m_pt[0] + v_pt[0]), 0.5 * (m_pt[1] + v_pt[1]))
            if not point_in_ring_xz(mid[0], mid[1], outer):
                continue
            if any(point_in_ring_xz(mid[0], mid[1], rh) for rh in [hole, *remaining]):
                continue
            if _segment_clear_of_rings(m_pt, v_pt, all_rings):
                chosen = idx
                break

        if chosen is None:
            return outer, False

        hole_rotated = hole[m_idx:] + hole[:m_idx]
        v_pt = merged[chosen]
        merged = merged[: chosen + 1] + hole_rotated + [m_pt, v_pt] + merged[chosen + 1 :]

    merged_area = ring_signed_area_xz(merged)
    verified = abs(merged_area - expected_area) <= area_tol
    return merged, verified


def triangulate_polygon_xz(ring: Sequence[Point2D]) -> list[int]:
    """
    Fast ear-clipping triangulator for CW XZ polygons (including bridged holes).
    Uses fast-paths for triangles and convex quads before falling back to full ear-clipping.
    Returns flat index list [i0, i1, i2, ...] with every triangle oriented CW (> 0 area).
    """
    n = len(ring)
    if n < 3:
        return []
    if n == 3:
        return [0, 1, 2] if ring_signed_area_xz(ring) >= 0 else [0, 2, 1]
    if n == 4:
        p0, p1, p2, p3 = ring[0], ring[1], ring[2], ring[3]
        if (
            _orient2d(p0[0], p0[1], p1[0], p1[1], p2[0], p2[1]) > 1e-9
            and _orient2d(p0[0], p0[1], p2[0], p2[1], p3[0], p3[1]) > 1e-9
            and _orient2d(p1[0], p1[1], p2[0], p2[1], p3[0], p3[1]) > 1e-9
            and _orient2d(p1[0], p1[1], p3[0], p3[1], p0[0], p0[1]) > 1e-9
        ):
            return [0, 1, 2, 0, 2, 3]

    verts = list(range(n))
    indices: list[int] = []

    def is_ear(pos: int) -> bool:
        m = len(verts)
        prev_i = verts[(pos - 1) % m]
        curr_i = verts[pos]
        next_i = verts[(pos + 1) % m]
        a, b, c = ring[prev_i], ring[curr_i], ring[next_i]
        if _orient2d(a[0], a[1], b[0], b[1], c[0], c[1]) <= 1e-9:
            return False

        prev_prev = ring[verts[(pos - 2) % m]]
        next_next = ring[verts[(pos + 2) % m]]
        if not _in_cw_interior_wedge(prev_prev, a, b, c):
            return False
        if not _in_cw_interior_wedge(b, c, next_next, a):
            return False

        minx = min(a[0], b[0], c[0]) - 1e-8
        maxx = max(a[0], b[0], c[0]) + 1e-8
        minz = min(a[1], b[1], c[1]) - 1e-8
        maxz = max(a[1], b[1], c[1]) + 1e-8

        for k in range(m):
            vi = verts[k]
            if vi in (prev_i, curr_i, next_i):
                continue
            p = ring[vi]
            if (
                _point_near_any_vertex(p, a, 1e-6)
                or _point_near_any_vertex(p, b, 1e-6)
                or _point_near_any_vertex(p, c, 1e-6)
            ):
                continue
            if minx <= p[0] <= maxx and minz <= p[1] <= maxz:
                if _point_in_triangle_strict(p, a, b, c):
                    return False

        for k in range(m):
            u_i = verts[k]
            w_i = verts[(k + 1) % m]
            if u_i in (prev_i, curr_i, next_i) or w_i in (prev_i, curr_i, next_i):
                continue
            u, w = ring[u_i], ring[w_i]
            if (
                _point_near_any_vertex(a, u, 1e-6)
                or _point_near_any_vertex(a, w, 1e-6)
                or _point_near_any_vertex(c, u, 1e-6)
                or _point_near_any_vertex(c, w, 1e-6)
            ):
                continue
            if _segments_properly_intersect(a, c, u, w, tol=1e-7):
                return False

        return True

    guard = 0
    max_iters = n * n + 20
    idx = 0
    while len(verts) > 3 and guard < max_iters:
        guard += 1
        m = len(verts)
        found = False
        for step in range(m):
            pos = (idx + step) % m
            if is_ear(pos):
                prev_i = verts[(pos - 1) % m]
                curr_i = verts[pos]
                next_i = verts[(pos + 1) % m]
                indices.extend((prev_i, curr_i, next_i))
                verts.pop(pos)
                idx = pos % len(verts)
                found = True
                break
        if not found:
            removed = False
            for pos in range(m):
                a = ring[verts[(pos - 1) % m]]
                b = ring[verts[pos]]
                c = ring[verts[(pos + 1) % m]]
                if abs(_orient2d(a[0], a[1], b[0], b[1], c[0], c[1])) <= 1e-6:
                    verts.pop(pos)
                    idx = 0
                    removed = True
                    break
            if not removed:
                break

    if len(verts) == 3:
        a, b, c = verts
        if _orient2d(ring[a][0], ring[a][1], ring[b][0], ring[b][1], ring[c][0], ring[c][1]) > 1e-9:
            indices.extend((a, b, c))

    return indices
