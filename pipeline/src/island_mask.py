"""Official 1:1 Santander + Somo landmass mask, synthetic channel geometry, and spatial clippers."""

from __future__ import annotations

import json
import math
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np
from scipy.spatial import cKDTree

from .coords import (
    WorldProjection,
    _segments_properly_intersect,
    point_in_ring_batch,
    point_in_ring_xz,
    point_to_segment_dist_and_proj,
)


def _utm_to_dem_px_float(
    pts_utm: np.ndarray,
    x0: float,
    y_top: float,
    px: float,
) -> np.ndarray:
    """Convert UTM (N, 2) array to continuous DEM pixel center coordinates (col, row)."""
    cols = (pts_utm[:, 0] - x0) / px - 0.5
    rows = (y_top - pts_utm[:, 1]) / px - 0.5
    return np.stack([cols, rows], axis=1)


def _fill_poly_subpixel(
    img: np.ndarray,
    ring_utm: np.ndarray,
    value: int,
    x0: float,
    y_top: float,
    px: float,
) -> None:
    """Rasterize a UTM polygon into img with 1/16 pixel subpixel accuracy."""
    pts_f = _utm_to_dem_px_float(ring_utm, x0, y_top, px)
    pts_i = np.round(pts_f * 16.0).astype(np.int32)
    cv2.fillPoly(img, [pts_i], int(value), lineType=cv2.LINE_8, shift=4)


def _sample_ring_pts_and_mids(ring: Sequence[Sequence[float]], max_seg_m: float = 8.0) -> np.ndarray:
    """Collect ring vertices, edge midpoints, and extra samples on long edges."""
    if len(ring) < 3:
        return np.zeros((0, 2), dtype=np.float64)
    pts: list[tuple[float, float]] = []
    n = len(ring)
    # Remove duplicate closing point if present
    last_idx = n - 1 if (abs(ring[0][0] - ring[-1][0]) < 1e-6 and abs(ring[0][1] - ring[-1][1]) < 1e-6) else n
    for i in range(last_idx):
        ax, ay = float(ring[i][0]), float(ring[i][1])
        bx, by = float(ring[(i + 1) % last_idx][0]), float(ring[(i + 1) % last_idx][1])
        seg_len = math.hypot(bx - ax, by - ay)
        steps = max(2, int(math.ceil(seg_len / max_seg_m)))
        for s in range(steps):
            t = s / steps
            pts.append((ax + t * (bx - ax), ay + t * (by - ay)))
    return np.array(pts, dtype=np.float64)


def _min_dist_pts_to_ring(pts: np.ndarray, ring: np.ndarray, ring_tree: cKDTree) -> float:
    """Exact minimum point-to-edge distance from `pts` (M, 2) to closed polygon `ring` (N, 2)."""
    n = len(ring)
    _, idxs = ring_tree.query(pts, k=min(8, n))
    if idxs.ndim == 1:
        idxs = idxs[:, None]
    best = float("inf")
    for p_i in range(len(pts)):
        px, py = float(pts[p_i, 0]), float(pts[p_i, 1])
        cand_edges: set[int] = set()
        for vi in idxs[p_i]:
            cand_edges.add((int(vi) - 1) % n)
            cand_edges.add(int(vi))
        for ei in cand_edges:
            ej = (ei + 1) % n
            d, _, _, _ = point_to_segment_dist_and_proj(
                px, py, float(ring[ei, 0]), float(ring[ei, 1]), float(ring[ej, 0]), float(ring[ej, 1])
            )
            if d < best:
                best = d
    return best


def _ring_segments_intersect_outline(
    ring_utm: np.ndarray,
    outline: np.ndarray,
    outline_tree: cKDTree,
) -> bool:
    """Check if any edge of `ring_utm` properly crosses an edge of `outline`."""
    n_out = len(outline)
    mids = 0.5 * (ring_utm + np.roll(ring_utm, -1, axis=0))
    dists, near_idxs = outline_tree.query(mids, k=min(8, n_out))
    if near_idxs.ndim == 1:
        near_idxs = near_idxs[:, None]
    for i in range(len(ring_utm)):
        a = (float(ring_utm[i, 0]), float(ring_utm[i, 1]))
        b = (float(ring_utm[(i + 1) % len(ring_utm), 0]), float(ring_utm[(i + 1) % len(ring_utm), 1]))
        seg_len = math.hypot(b[0] - a[0], b[1] - a[1])
        if dists[i, 0] > seg_len * 0.6 + 20.0:
            continue
        edges: set[int] = set()
        for vi in near_idxs[i]:
            edges.add((int(vi) - 1) % n_out)
            edges.add(int(vi))
        for ei in edges:
            ej = (ei + 1) % n_out
            c = (float(outline[ei, 0]), float(outline[ei, 1]))
            d = (float(outline[ej, 0]), float(outline[ej, 1]))
            if _segments_properly_intersect(a, b, c, d, tol=1e-4):
                return True
    return False


@dataclass
class IslandMask:
    """Authoritative landmass mask, synthetic channel masks, and chunk activation grid."""

    dem_x0: float
    dem_y_top: float
    dem_px: float
    dem_width: int
    dem_height: int

    main_ring_utm: np.ndarray
    somo_ring_utm: np.ndarray
    pedrena_ring_utm: np.ndarray
    somo_env_utm: np.ndarray
    rework_polys_utm: list[np.ndarray]
    envelope_bboxes: list[tuple[np.ndarray, float, float, float, float]]

    main_tree: cKDTree
    somo_tree: cKDTree
    pedrena_tree: cKDTree | None
    brazo_ficticio_utm: np.ndarray
    somo_channel_utm: np.ndarray
    brazo_tree: cKDTree
    somo_ch_tree: cKDTree

    island_id_grid: np.ndarray   # uint8 (H, W): 0=water/channel, 1=mainland_island, 2=somo_island
    land_mask: np.ndarray        # bool (H, W)
    synth_zone_mask: np.ndarray  # bool (H, W): pixels near fictional channel cuts
    def_in_main: np.ndarray      # bool (H, W)
    def_in_somo: np.ndarray      # bool (H, W)
    def_out: np.ndarray          # bool (H, W)

    active_chunks: list[tuple[int, int]]
    active_chunk_grid: np.ndarray  # bool (grid_ny, grid_nx)
    coast_features_count: int
    airport_blueprint: dict[str, Any]
    landmarks_blueprint: list[dict[str, Any]]

    def shoreline_rings(self) -> tuple[np.ndarray, ...]:
        return (self.main_ring_utm, self.somo_ring_utm, self.pedrena_ring_utm)

    def _somo_contains(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        hit = point_in_ring_batch(x, y, self.somo_ring_utm)
        if len(self.pedrena_ring_utm):
            hit |= point_in_ring_batch(x, y, self.pedrena_ring_utm)
        return hit

    def utm_to_island_id_fast(self, e: float, n: float) -> int:
        c = int(round((e - self.dem_x0) / self.dem_px - 0.5))
        r = int(round((self.dem_y_top - n) / self.dem_px - 0.5))
        if c < 0 or c >= self.dem_width or r < 0 or r >= self.dem_height:
            return 0
        return int(self.island_id_grid[r, c])

    def point_island_id_exact(self, e: float, n: float) -> int:
        """Exact vector containment test (returns 1=main, 2=somo, 0=water/channel)."""
        c = int(round((e - self.dem_x0) / self.dem_px - 0.5))
        r = int(round((self.dem_y_top - n) / self.dem_px - 0.5))
        if 0 <= c < self.dem_width and 0 <= r < self.dem_height:
            if self.def_in_main[r, c]:
                return 1
            if self.def_in_somo[r, c]:
                return 2
            if self.def_out[r, c]:
                return 0
        xs = np.array([e], dtype=np.float64)
        ys = np.array([n], dtype=np.float64)
        if point_in_ring_batch(xs, ys, self.main_ring_utm)[0]:
            return 1
        if self._somo_contains(xs, ys)[0]:
            return 2
        return 0

    def in_fictional_envelope(self, pts_utm: np.ndarray) -> bool:
        """True if any sample point enters candidate_land_to_rework or somo channel_concept_envelope."""
        if len(pts_utm) == 0:
            return False
        xs = pts_utm[:, 0]
        ys = pts_utm[:, 1]
        for poly, xmin, ymin, xmax, ymax in self.envelope_bboxes:
            hit = (xs >= xmin) & (xs <= xmax) & (ys >= ymin) & (ys <= ymax)
            if hit.any():
                if point_in_ring_batch(xs[hit], ys[hit], poly).any():
                    return True
        return False

    def classify_whole_footprint(
        self,
        rings_utm: Sequence[Sequence[Sequence[float]]],
        channel_margin_m: float = 5.0,
    ) -> tuple[bool, int, str]:
        """
        Strict whole-building inclusion test:
        Every vertex and edge midpoint of all outer/part rings must lie strictly inside ONE island outline,
        disjoint from fictional cut envelopes, and >= channel_margin_m inside synthetic channel cuts.
        Never splits a building.
        Returns (retained, island_id, reason).
        """
        raw_verts = [c[:2] for r in rings_utm if len(r) >= 3 for c in r]
        if not raw_verts:
            return False, 0, "empty"
        raw_pts = np.asarray(raw_verts, dtype=np.float64)

        rc_raw = np.round((raw_pts[:, 0] - self.dem_x0) / self.dem_px - 0.5).astype(np.int32)
        rr_raw = np.round((self.dem_y_top - raw_pts[:, 1]) / self.dem_px - 0.5).astype(np.int32)
        if ((rc_raw < 0) | (rc_raw >= self.dem_width) | (rr_raw < 0) | (rr_raw >= self.dem_height)).any():
            return False, 0, "outside_dem"

        # Fast-path on raw vertices when spans <= 25m (30m eroded border prevents chord crossing)
        span_small = (
            (float(raw_pts[:, 0].max() - raw_pts[:, 0].min()) <= 25.0)
            and (float(raw_pts[:, 1].max() - raw_pts[:, 1].min()) <= 25.0)
        )
        if span_small:
            if self.def_in_main[rr_raw, rc_raw].all():
                return True, 1, "retained_main"
            if self.def_in_somo[rr_raw, rc_raw].all():
                return True, 2, "retained_somo"
            if self.def_out[rr_raw, rc_raw].all():
                return False, 0, "outside"

        # Densified sample path for larger spans or borderline buildings
        sample_chunks = [_sample_ring_pts_and_mids(r, max_seg_m=8.0) for r in rings_utm]
        sample_chunks = [s for s in sample_chunks if len(s) > 0]
        if not sample_chunks:
            return False, 0, "empty"
        pts = np.vstack(sample_chunks)

        c = np.round((pts[:, 0] - self.dem_x0) / self.dem_px - 0.5).astype(np.int32)
        r = np.round((self.dem_y_top - pts[:, 1]) / self.dem_px - 0.5).astype(np.int32)
        if ((c < 0) | (c >= self.dem_width) | (r < 0) | (r >= self.dem_height)).any():
            return False, 0, "outside_dem"

        if self.def_in_main[r, c].all():
            return True, 1, "retained_main"
        if self.def_in_somo[r, c].all():
            return True, 2, "retained_somo"
        if self.def_out[r, c].all():
            return False, 0, "outside"

        # Exact vector test on borderline candidates
        m_mask = point_in_ring_batch(pts[:, 0], pts[:, 1], self.main_ring_utm)
        island_id = 0
        on_pedrena = False
        any_in = bool(m_mask.any())
        if m_mask.all():
            island_id = 1
        elif not any_in:
            s_mask = point_in_ring_batch(pts[:, 0], pts[:, 1], self.somo_ring_utm)
            any_in = bool(s_mask.any())
            if s_mask.all():
                island_id = 2
            elif not any_in and len(self.pedrena_ring_utm):
                h = point_in_ring_batch(pts[:, 0], pts[:, 1], self.pedrena_ring_utm)
                any_in = bool(h.any())
                if h.all():
                    island_id = 2
                    on_pedrena = True

        if island_id == 0:
            return False, 0, "crossing_outline" if any_in else "outside"

        outline = self.main_ring_utm if island_id == 1 else self.somo_ring_utm
        outline_tree = self.main_tree if island_id == 1 else self.somo_tree
        if on_pedrena:
            outline, outline_tree = self.pedrena_ring_utm, self.pedrena_tree
        assert outline_tree is not None
        for ring in rings_utm:
            r_arr = np.asarray(ring, dtype=np.float64)[:, :2]
            if len(r_arr) > 1 and np.allclose(r_arr[0], r_arr[-1]):
                r_arr = r_arr[:-1]
            if len(r_arr) >= 3 and _ring_segments_intersect_outline(r_arr, outline, outline_tree):
                return False, 0, "crossing_outline"

        if self.in_fictional_envelope(pts):
            return False, 0, "in_channel_envelope"

        if island_id == 1:
            d_ch, _ = self.brazo_tree.query(pts)
        else:
            d_ch, _ = self.somo_ch_tree.query(pts)
        if d_ch.min() < 200.0:
            if _min_dist_pts_to_ring(pts, outline, outline_tree) < channel_margin_m:
                return False, 0, "within_channel_margin"

        return True, island_id, "retained_main" if island_id == 1 else "retained_somo"

    def _refine_shore_crossing(
        self,
        a: tuple[float, float],
        b: tuple[float, float],
        a_in: bool,
    ) -> tuple[float, float]:
        """Bisection in UTM to find exact shoreline point between inside and outside points."""
        lo = 0.0
        hi = 1.0
        for _ in range(10):
            mid = 0.5 * (lo + hi)
            mx = a[0] + mid * (b[0] - a[0])
            my = a[1] + mid * (b[1] - a[1])
            mid_in = self.point_island_id_exact(mx, my) > 0
            if mid_in == a_in:
                lo = mid
            else:
                hi = mid
        t = lo if a_in else hi
        return (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))

    def points_island_id_exact(self, pts_utm: np.ndarray) -> list[int]:
        """Vectorized exact island containment test (0=water/channel, 1=main, 2=somo)."""
        n = len(pts_utm)
        if n == 0:
            return []
        e = pts_utm[:, 0]
        y = pts_utm[:, 1]
        c = np.round((e - self.dem_x0) / self.dem_px - 0.5).astype(np.int32)
        r = np.round((self.dem_y_top - y) / self.dem_px - 0.5).astype(np.int32)
        in_dem = (c >= 0) & (c < self.dem_width) & (r >= 0) & (r < self.dem_height)

        out = np.zeros(n, dtype=np.int32)
        c_safe = np.clip(c, 0, self.dem_width - 1)
        r_safe = np.clip(r, 0, self.dem_height - 1)

        fast_main = in_dem & self.def_in_main[r_safe, c_safe]
        fast_somo = in_dem & self.def_in_somo[r_safe, c_safe]
        fast_out = (~in_dem) | self.def_out[r_safe, c_safe]

        out[fast_main] = 1
        out[fast_somo] = 2

        amb_idx = np.where(~(fast_main | fast_somo | fast_out))[0]
        if len(amb_idx) > 0:
            ae = e[amb_idx]
            ay = y[amb_idx]
            m_hit = np.zeros(len(amb_idx), dtype=bool)
            s_hit = np.zeros(len(amb_idx), dtype=bool)
            for s in range(0, len(amb_idx), 1024):
                sl = slice(s, s + 1024)
                m_hit[sl] = point_in_ring_batch(ae[sl], ay[sl], self.main_ring_utm)
                not_m = ~m_hit[sl]
                if not_m.any():
                    s_hit[sl][not_m] = self._somo_contains(ae[sl][not_m], ay[sl][not_m])
            out[amb_idx[m_hit]] = 1
            out[amb_idx[s_hit]] = 2
        return out.tolist()

    def clip_polyline_to_islands(
        self,
        coords_utm: Sequence[Sequence[float]],
        sample_step_m: float = 4.0,
    ) -> list[tuple[int, list[tuple[float, float]]]]:
        """
        Clip a UTM polyline against the two retained islands, cleanly snapping cut
        endpoints to the shoreline and dropping all submerged / channel runs.
        Returns list of (island_id, [(e, n), ...]).
        """
        if len(coords_utm) < 2:
            return []

        densified: list[tuple[float, float]] = [(float(coords_utm[0][0]), float(coords_utm[0][1]))]
        is_orig_vertex: list[bool] = [True]

        for i in range(len(coords_utm) - 1):
            ax, ay = float(coords_utm[i][0]), float(coords_utm[i][1])
            bx, by = float(coords_utm[i + 1][0]), float(coords_utm[i + 1][1])
            seg_len = math.hypot(bx - ax, by - ay)
            if seg_len < 1e-4:
                continue
            steps = max(1, int(math.ceil(seg_len / sample_step_m)))
            for s in range(1, steps):
                t = s / steps
                densified.append((ax + t * (bx - ax), ay + t * (by - ay)))
                is_orig_vertex.append(False)
            densified.append((bx, by))
            is_orig_vertex.append(True)

        if len(densified) < 2:
            return []

        ids = self.points_island_id_exact(np.asarray(densified, dtype=np.float64))
        runs: list[tuple[int, list[tuple[float, float]]]] = []
        cur_id = 0
        cur_pts: list[tuple[float, float]] = []

        for i, pt in enumerate(densified):
            pid = ids[i]
            if i == 0:
                if pid > 0:
                    cur_id = pid
                    cur_pts = [pt]
                continue

            prev_pt = densified[i - 1]
            prev_id = ids[i - 1]

            if prev_id > 0 and pid == prev_id:
                if is_orig_vertex[i] or i == len(densified) - 1:
                    cur_pts.append(pt)
            elif prev_id == 0 and pid > 0:
                shore_pt = self._refine_shore_crossing(prev_pt, pt, a_in=False)
                cur_id = pid
                cur_pts = [shore_pt]
                if math.hypot(pt[0] - shore_pt[0], pt[1] - shore_pt[1]) > 0.05 or is_orig_vertex[i]:
                    cur_pts.append(pt)
            elif prev_id > 0 and pid == 0:
                shore_pt = self._refine_shore_crossing(prev_pt, pt, a_in=True)
                if math.hypot(shore_pt[0] - cur_pts[-1][0], shore_pt[1] - cur_pts[-1][1]) > 0.05:
                    cur_pts.append(shore_pt)
                if len(cur_pts) >= 2:
                    runs.append((cur_id, cur_pts))
                cur_id = 0
                cur_pts = []
            elif prev_id > 0 and pid > 0 and prev_id != pid:
                if len(cur_pts) >= 2:
                    runs.append((cur_id, cur_pts))
                cur_id = pid
                cur_pts = [pt]

        if cur_id > 0 and len(cur_pts) >= 2:
            runs.append((cur_id, cur_pts))
        return runs


def build_island_mask(
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    dem_x0: float,
    dem_y_top: float,
    dem_px: float,
    dem_width: int,
    dem_height: int,
) -> IslandMask:
    """Build IslandMask from island_blueprint.json and costa_osm.geojson."""
    w_cfg = params["world"]
    bp = json.loads((repo_root / w_cfg["blueprint_file"]).read_text(encoding="utf-8"))
    costa_path = repo_root / w_cfg["vector_dir"] / "costa_osm.geojson"
    costa = json.loads(costa_path.read_text(encoding="utf-8"))["features"]

    main_raw = bp["island"]["outline"]["coordinates"][0]
    somo_raw = bp["somo_island"]["outline"]["coordinates"][0]
    main_ring = np.asarray(main_raw[:-1] if main_raw[0] == main_raw[-1] else main_raw, dtype=np.float64)[:, :2]
    somo_ring = np.asarray(somo_raw[:-1] if somo_raw[0] == somo_raw[-1] else somo_raw, dtype=np.float64)[:, :2]

    pedrena = bp["somo_island"].get("pedrena_outline")
    ps = pedrena["coordinates"][0] if pedrena else []
    if ps and ps[0] == ps[-1]:
        ps = ps[:-1]
    pedrena_ring = np.asarray(ps, dtype=np.float64).reshape(-1, 2)

    somo_env_raw = bp["somo_island"]["channel_concept_envelope"]["coordinates"][0]
    somo_env = np.asarray(somo_env_raw[:-1] if somo_env_raw[0] == somo_env_raw[-1] else somo_env_raw, dtype=np.float64)[:, :2]
    rework_polys = []
    for poly in bp["channel"]["candidate_land_to_rework"]["coordinates"]:
        ring = poly[0]
        arr = np.asarray(ring[:-1] if ring[0] == ring[-1] else ring, dtype=np.float64)[:, :2]
        rework_polys.append(arr)

    for coord in bp["somo_island"].get("aux_cut_envelopes", []):
        raw = coord["coordinates"][0]
        rework_polys.append(np.asarray(raw[:-1] if raw[0] == raw[-1] else raw, dtype=np.float64))

    island_id_grid = np.zeros((dem_height, dem_width), dtype=np.uint8)
    _fill_poly_subpixel(island_id_grid, main_ring, 1, dem_x0, dem_y_top, dem_px)
    _fill_poly_subpixel(island_id_grid, somo_ring, 2, dem_x0, dem_y_top, dem_px)
    if len(pedrena_ring):
        _fill_poly_subpixel(island_id_grid, pedrena_ring, 2, dem_x0, dem_y_top, dem_px)
    land_mask = island_id_grid > 0

    # Synthetic channel centerlines & proximity zone mask (for tailored riverbank slope + crest bevel)
    brazo_coords = np.asarray(bp["channel"]["segments"]["features"][1]["geometry"]["coordinates"], dtype=np.float64)[:, :2]
    somo_ch_coords = np.asarray(bp["somo_island"]["channel_axis"]["coordinates"], dtype=np.float64)[:, :2]

    synth_zone_mask = np.zeros((dem_height, dem_width), dtype=np.uint8)
    _fill_poly_subpixel(synth_zone_mask, somo_env, 1, dem_x0, dem_y_top, dem_px)
    for rw in rework_polys:
        _fill_poly_subpixel(synth_zone_mask, rw, 1, dem_x0, dem_y_top, dem_px)

    for axis in (brazo_coords, somo_ch_coords):
        pts_px = np.round(_utm_to_dem_px_float(axis, dem_x0, dem_y_top, dem_px)).astype(np.int32)
        cv2.polylines(synth_zone_mask, [pts_px], isClosed=False, color=1, thickness=44)  # +-110m radius around channel axis
    synth_bool = synth_zone_mask > 0

    # 30 m morphology band so >95% of buildings skip vector point-in-polygon
    ker = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (13, 13))
    def_in_main = cv2.erode((island_id_grid == 1).astype(np.uint8), ker) > 0
    def_in_somo = cv2.erode((island_id_grid == 2).astype(np.uint8), ker) > 0
    def_out = cv2.dilate(land_mask.astype(np.uint8), ker) == 0

    # Active chunks grid: chunks touching landmass dilated by water_margin_m
    margin_px = max(1, int(math.ceil(float(w_cfg.get("water_margin_m", 100.0)) / dem_px)))
    k_w = 2 * margin_px + 1
    ker_water = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (k_w, k_w))
    land_or_margin = cv2.dilate(land_mask.astype(np.uint8), ker_water) > 0

    active_chunk_grid = np.zeros((proj.grid_ny, proj.grid_nx), dtype=bool)
    active_chunks: list[tuple[int, int]] = []
    for cy in range(proj.grid_ny):
        for cx in range(proj.grid_nx):
            e0, n0, e1, n1 = proj.chunk_bounds_utm(cx, cy)
            c0 = max(0, int(math.floor((e0 - dem_x0) / dem_px)))
            c1 = min(dem_width, int(math.ceil((e1 - dem_x0) / dem_px)))
            r0 = max(0, int(math.floor((dem_y_top - n1) / dem_px)))
            r1 = min(dem_height, int(math.ceil((dem_y_top - n0) / dem_px)))
            if c1 > c0 and r1 > r0 and land_or_margin[r0:r1, c0:c1].any():
                active_chunk_grid[cy, cx] = True
                active_chunks.append((cx, cy))

    envelope_bboxes = []
    for env_poly in [somo_env, *rework_polys]:
        if len(env_poly) >= 3:
            envelope_bboxes.append((
                env_poly,
                float(env_poly[:, 0].min()),
                float(env_poly[:, 1].min()),
                float(env_poly[:, 0].max()),
                float(env_poly[:, 1].max()),
            ))

    return IslandMask(
        dem_x0=dem_x0,
        dem_y_top=dem_y_top,
        dem_px=dem_px,
        dem_width=dem_width,
        dem_height=dem_height,
        main_ring_utm=main_ring,
        somo_ring_utm=somo_ring,
        pedrena_ring_utm=pedrena_ring,
        somo_env_utm=somo_env,
        rework_polys_utm=rework_polys,
        envelope_bboxes=envelope_bboxes,
        main_tree=cKDTree(main_ring),
        somo_tree=cKDTree(somo_ring),
        pedrena_tree=cKDTree(pedrena_ring) if len(pedrena_ring) else None,
        brazo_ficticio_utm=brazo_coords,
        somo_channel_utm=somo_ch_coords,
        brazo_tree=cKDTree(brazo_coords),
        somo_ch_tree=cKDTree(somo_ch_coords),
        island_id_grid=island_id_grid,
        land_mask=land_mask,
        synth_zone_mask=synth_bool,
        def_in_main=def_in_main,
        def_in_somo=def_in_somo,
        def_out=def_out,
        active_chunks=active_chunks,
        active_chunk_grid=active_chunk_grid,
        coast_features_count=len(costa),
        airport_blueprint=bp["airport"],
        landmarks_blueprint=bp["landmarks"]["features"],
    )
