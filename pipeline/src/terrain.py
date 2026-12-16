"""Continuous 1:1 MDT05 terrain smoothing, airport/road/plaza carving, anti-z-fighting shores, and 500m chunks."""

from __future__ import annotations

import json
import math
import struct
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import cv2
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter
from scipy.spatial import cKDTree

from .coords import WorldProjection
from .island_mask import IslandMask, _fill_poly_subpixel, _utm_to_dem_px_float

Image.MAX_IMAGE_PIXELS = None


@dataclass
class TerrainData:
    """Continuous sculpted DEM surface with bilinear height & exact Godot triangle sampling."""

    z_grid: np.ndarray            # float32 (H, W) DEM raster
    nx_grid: np.ndarray           # float32 (H, W)
    ny_grid: np.ndarray           # float32 (H, W)
    nz_grid: np.ndarray           # float32 (H, W)
    x0: float                     # GeoTIFF left edge UTM E
    y_top: float                  # GeoTIFF top edge UTM N
    px: float                     # DEM spacing (5.0 m)
    projection: WorldProjection
    stats: dict[str, Any]
    mesh_vertex_z: np.ndarray | None = None  # float32 (2001, 4401) exact chunk vertex lattice
    mesh_cell_m: float = 5.0
    mesh_origin_xz: tuple[float, float] | None = None

    def sample_utm_batch(self, pts_utm: np.ndarray) -> np.ndarray:
        """Vectorized bilinear sample of elevation (m) at (N, 2) UTM coordinates."""
        if len(pts_utm) == 0:
            return np.zeros((0,), dtype=np.float32)
        h, w = self.z_grid.shape
        fc = np.clip((pts_utm[:, 0] - (self.x0 + 0.5 * self.px)) / self.px, 0.0, float(w - 1))
        fr = np.clip(((self.y_top - 0.5 * self.px) - pts_utm[:, 1]) / self.px, 0.0, float(h - 1))

        c0 = np.floor(fc).astype(np.int32)
        r0 = np.floor(fr).astype(np.int32)
        c1 = np.minimum(c0 + 1, w - 1)
        r1 = np.minimum(r0 + 1, h - 1)
        tc = (fc - c0).astype(np.float32)
        tr = (fr - r0).astype(np.float32)

        z00 = self.z_grid[r0, c0]
        z10 = self.z_grid[r0, c1]
        z01 = self.z_grid[r1, c0]
        z11 = self.z_grid[r1, c1]
        return ((1.0 - tr) * ((1.0 - tc) * z00 + tc * z10) + tr * ((1.0 - tc) * z01 + tc * z11)).astype(np.float32)

    def sample_xz_batch(self, pts_xz: Sequence[Sequence[float]]) -> list[float]:
        if not pts_xz:
            return []
        arr = np.asarray(pts_xz, dtype=np.float64)
        utm = np.empty_like(arr)
        utm[:, 0] = arr[:, 0] + self.projection.origin_x
        utm[:, 1] = self.projection.origin_y - arr[:, 1]
        return self.sample_utm_batch(utm).astype(float).tolist()

    def sample_xz(self, x: float, z: float) -> float:
        e, n = self.projection.xz_to_utm(x, z)
        return float(self.sample_utm_batch(np.array([[e, n]], dtype=np.float64))[0])

    def sample_mesh_tri_xz_batch(self, pts_xz: np.ndarray | Sequence[Sequence[float]]) -> np.ndarray:
        """
        Exact barycentric elevation on Godot terrain_mesh.bin triangles:
        each 5x5m quad splits along NW->SE diagonal into (v00, v10, v11) [u>=v] and (v00, v11, v01) [u<v].
        """
        arr = np.asarray(pts_xz, dtype=np.float64)
        if len(arr) == 0:
            return np.zeros((0,), dtype=np.float32)
        if self.mesh_vertex_z is None:
            return np.asarray(self.sample_xz_batch(arr), dtype=np.float32)

        mvz = self.mesh_vertex_z
        mh, mw = mvz.shape
        xmin, zmin = self.mesh_origin_xz or (self.projection.world_xmin, self.projection.world_zmin)
        fc = np.clip((arr[:, 0] - xmin) / self.mesh_cell_m, 0.0, float(mw - 1) - 1e-5)
        fr = np.clip((arr[:, 1] - zmin) / self.mesh_cell_m, 0.0, float(mh - 1) - 1e-5)

        c0 = np.floor(fc).astype(np.int32)
        r0 = np.floor(fr).astype(np.int32)
        c1 = np.minimum(c0 + 1, mw - 1)
        r1 = np.minimum(r0 + 1, mh - 1)
        u = (fc - c0).astype(np.float32)
        v = (fr - r0).astype(np.float32)

        z00 = mvz[r0, c0]
        z10 = mvz[r0, c1]
        z01 = mvz[r1, c0]
        z11 = mvz[r1, c1]

        return np.where(
            u >= v,
            z00 + u * (z10 - z00) + v * (z11 - z10),
            z00 + v * (z01 - z00) + u * (z11 - z01),
        ).astype(np.float32)

    def sample_mesh_tri_xz(self, x: float, z: float) -> float:
        return float(self.sample_mesh_tri_xz_batch(np.array([[x, z]], dtype=np.float64))[0])

    def sample_utm_with_normals(
        self, e_coords: np.ndarray, n_coords: np.ndarray
    ) -> tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
        """Bilinear sample of (z, nx, ny, nz) for a 2D meshgrid of UTM coordinates."""
        h, w = self.z_grid.shape
        fc = np.clip((e_coords - (self.x0 + 0.5 * self.px)) / self.px, 0.0, float(w - 1))
        fr = np.clip(((self.y_top - 0.5 * self.px) - n_coords) / self.px, 0.0, float(h - 1))

        c0 = np.floor(fc).astype(np.int32)
        r0 = np.floor(fr).astype(np.int32)
        c1 = np.minimum(c0 + 1, w - 1)
        r1 = np.minimum(r0 + 1, h - 1)
        tc = (fc - c0).astype(np.float32)
        tr = (fr - r0).astype(np.float32)

        def bilerp(arr: np.ndarray) -> np.ndarray:
            v00 = arr[r0, c0]
            v10 = arr[r0, c1]
            v01 = arr[r1, c0]
            v11 = arr[r1, c1]
            return (1.0 - tr) * ((1.0 - tc) * v00 + tc * v10) + tr * ((1.0 - tc) * v01 + tc * v11)

        z = bilerp(self.z_grid)
        nx = bilerp(self.nx_grid)
        ny = bilerp(self.ny_grid)
        nz = bilerp(self.nz_grid)
        norm = np.sqrt(nx * nx + ny * ny + nz * nz) + 1e-8
        return z, nx / norm, ny / norm, nz / norm


def read_dem_metadata(dem_path: Path) -> tuple[np.ndarray, float, float, float]:
    """Read MDT05 GeoTIFF elevation array and geo-transform (x0, y_top, px)."""
    with Image.open(dem_path) as im:
        scale_tag = im.tag_v2.get(33550)
        tie_tag = im.tag_v2.get(33922)
        if not scale_tag or not tie_tag:
            raise ValueError(f"Missing GeoTIFF tags in {dem_path}")
        px = float(scale_tag[0])
        py = float(scale_tag[1])
        if abs(px - py) > 1e-6:
            raise ValueError(f"Non-square DEM pixels: {px} vs {py}")
        x0 = float(tie_tag[3])
        y_top = float(tie_tag[4])
        arr = np.array(im, dtype=np.float32)
    return arr, x0, y_top, px


def _build_base_land_and_airport(
    mdt_raw: np.ndarray,
    island_mask: IslandMask,
    t_cfg: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, float]:
    """Smooth MDT05 inside land, elevate coasts >= min_land_coast_m, and level Parayas runway."""
    h, w = mdt_raw.shape
    x0, y_top, px = island_mask.dem_x0, island_mask.dem_y_top, island_mask.dem_px
    land_mask = island_mask.land_mask
    min_coast = float(t_cfg.get("min_land_coast_m", 0.25))

    sigma = float(t_cfg.get("land_smooth_sigma_cells", 1.0))
    weights = land_mask.astype(np.float32)
    num = gaussian_filter(np.where(land_mask, mdt_raw, 0.0), sigma=sigma, mode="nearest")
    den = gaussian_filter(weights, sigma=sigma, mode="nearest")
    z_land = np.zeros_like(mdt_raw, dtype=np.float32)
    np.divide(num, den, out=z_land, where=den > 1e-6)

    d_in_m = distance_transform_edt(land_mask).astype(np.float32) * px
    # Beaches/marshes at <=0m get a clean mild inward slope from +0.25m up toward interior
    beach_slope = min_coast + 0.015 * np.minimum(d_in_m, 20.0)
    z_land = np.where(land_mask, np.maximum(z_land, np.where(mdt_raw <= 0.0, beach_slope, min_coast)), 0.0)

    # Level Parayas Airport runway (LEXJ 11/29)
    runway_ring = np.asarray(island_mask.airport_blueprint["runway_outline"]["coordinates"][0], dtype=np.float64)[:, :2]
    perim_ring = np.asarray(
        island_mask.airport_blueprint["aerodrome_perimeter_reference"]["coordinates"][0], dtype=np.float64
    )[:, :2]
    runway_mask_u8 = np.zeros((h, w), dtype=np.uint8)
    _fill_poly_subpixel(runway_mask_u8, runway_ring, 1, x0, y_top, px)
    runway_mask = (runway_mask_u8 > 0) & land_mask

    perim_mask_u8 = np.zeros((h, w), dtype=np.uint8)
    _fill_poly_subpixel(perim_mask_u8, perim_ring, 1, x0, y_top, px)
    perim_mask = (perim_mask_u8 > 0) & land_mask

    runway_elev = round(float(np.mean(mdt_raw[runway_mask])), 2) if runway_mask.any() else 3.8
    d_rw_m = distance_transform_edt(~runway_mask).astype(np.float32) * px
    blend_m = float(t_cfg.get("runway_apron_blend_m", 15.0))
    t_rw = np.clip(d_rw_m / max(blend_m, 1.0), 0.0, 1.0)
    s_rw = t_rw * t_rw * (3.0 - 2.0 * t_rw)
    z_land = np.where(land_mask, runway_elev * (1.0 - s_rw) + z_land * s_rw, 0.0)
    z_land = np.where(perim_mask, np.maximum(z_land, 2.0), z_land)

    return z_land.astype(np.float32), runway_mask, d_in_m, runway_elev


def build_initial_land_terrain(
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    mdt_raw: np.ndarray,
) -> TerrainData:
    """Create initial terrain sampler (pre-carving) for road & plaza smoothing."""
    t_cfg = params["terrain"]
    z_land, _, _, _ = _build_base_land_and_airport(mdt_raw, island_mask, t_cfg)
    px = island_mask.dem_px
    dz_dr, dz_dc = np.gradient(z_land, px)
    ny = np.ones_like(z_land, dtype=np.float32)
    nl = np.sqrt(dz_dc * dz_dc + ny * ny + dz_dr * dz_dr) + 1e-8
    return TerrainData(
        z_grid=z_land,
        nx_grid=(-dz_dc / nl).astype(np.float32),
        ny_grid=(ny / nl).astype(np.float32),
        nz_grid=(-dz_dr / nl).astype(np.float32),
        x0=island_mask.dem_x0,
        y_top=island_mask.dem_y_top,
        px=px,
        projection=proj,
        stats={},
    )


def _apply_plaza_carving(
    z_land: np.ndarray,
    land_mask: np.ndarray,
    runway_mask: np.ndarray,
    road_core_mask: np.ndarray,
    plaza_carve_polys: Sequence[dict[str, Any]],
    island_mask: IslandMask,
    t_cfg: dict[str, Any],
) -> tuple[np.ndarray, int]:
    """
    Carve pedestrian plazas (-8 cm matching street clearance) using harmonic Laplace relaxation
    strictly inside non-road cells while keeping adjacent streets and perimeter anchored so sloped
    plazas (e.g. Plaza de Canadio) sit flush with surrounding sidewalks/roads.
    """
    if not plaza_carve_polys:
        return z_land, 0
    h, w = z_land.shape
    x0, y_top, px = island_mask.dem_x0, island_mask.dem_y_top, island_mask.dem_px
    clearance = float(t_cfg.get("plaza_carve_clearance_m", 0.08))
    shoulder_m = float(t_cfg.get("plaza_carve_shoulder_m", 5.0))
    min_coast = float(t_cfg.get("min_land_coast_m", 0.25)) + 0.10
    pad_px = max(2, int(math.ceil((shoulder_m + 5.0) / px)) + 1)
    ker3 = np.ones((3, 3), dtype=np.uint8)

    z_out = z_land.copy()
    carved = 0
    for pz in plaza_carve_polys:
        ring = np.asarray(pz["outer_utm"], dtype=np.float64)[:, :2]
        if len(ring) < 3:
            continue
        emin, nmin = ring.min(axis=0)
        emax, nmax = ring.max(axis=0)
        c0 = max(0, int(math.floor((emin - x0) / px)) - pad_px)
        c1 = min(w, int(math.ceil((emax - x0) / px)) + pad_px)
        r0 = max(0, int(math.floor((y_top - nmax) / px)) - pad_px)
        r1 = min(h, int(math.ceil((y_top - nmin) / px)) + pad_px)
        if c1 - c0 < 3 or r1 - r0 < 3:
            continue

        crop_x0 = x0 + c0 * px
        crop_y_top = y_top - r0 * px
        mask_u8 = np.zeros((r1 - r0, c1 - c0), dtype=np.uint8)
        _fill_poly_subpixel(mask_u8, ring, 1, crop_x0, crop_y_top, px)
        for h_ring_raw in pz.get("holes_utm", ()):
            if len(h_ring_raw) >= 3:
                _fill_poly_subpixel(mask_u8, np.asarray(h_ring_raw, dtype=np.float64)[:, :2], 0, crop_x0, crop_y_top, px)
        if not mask_u8.any():
            continue

        land_crop = land_mask[r0:r1, c0:c1] & (~runway_mask[r0:r1, c0:c1])
        road_crop = road_core_mask[r0:r1, c0:c1]
        pz_crop = (mask_u8 > 0) & land_crop
        if not pz_crop.any():
            continue

        z_before = z_out[r0:r1, c0:c1]
        z_work = z_before.copy()

        # Gently taper -8 cm shoulder outside non-road perimeter without touching locked street corridors
        d_m = distance_transform_edt(mask_u8 == 0).astype(np.float32) * px
        u = np.clip(d_m / max(shoulder_m, 1.0), 0.0, 1.0)
        w_blend = (1.0 - u * u * (3.0 - 2.0 * u)).astype(np.float32)
        non_road_valid = land_crop & (~road_crop) & (w_blend > 1e-4)
        z_target_clr = np.maximum(z_before - clearance * w_blend, min_coast)
        z_work = np.where(non_road_valid, z_target_clr, z_work)

        # Harmonic Laplace relaxation strictly on eroded interior cells (streets & perimeter stay pinned!)
        eroded = cv2.erode(mask_u8, ker3) > 0
        interior = eroded & land_crop & (~road_crop)
        if interior[1:-1, 1:-1].any():
            z_lo = np.maximum(min_coast, z_before[1:-1, 1:-1] - 0.85)
            z_hi = z_before[1:-1, 1:-1] + 0.12
            m_in = interior[1:-1, 1:-1]
            for _ in range(28):
                avg = 0.25 * (
                    z_work[:-2, 1:-1] + z_work[2:, 1:-1] + z_work[1:-1, :-2] + z_work[1:-1, 2:]
                )
                clipped = np.clip(avg, z_lo, z_hi)
                z_mid = z_work[1:-1, 1:-1]
                z_mid[m_in] = clipped[m_in]

        z_out[r0:r1, c0:c1] = z_work
        carved += 1

    return z_out, carved


def _apply_road_carving_with_clearance(
    z_land: np.ndarray,
    land_mask: np.ndarray,
    runway_mask: np.ndarray,
    road_carve_lines: Sequence[dict[str, Any]],
    island_mask: IslandMask,
    t_cfg: dict[str, Any],
    r_cfg: dict[str, Any],
) -> tuple[np.ndarray, np.ndarray, np.ndarray, dict[str, Any]]:
    """
    Carve road + sidewalk corridors `road_carve_clearance_m` (8 cm) BELOW precomputed smooth
    road elevations across full corridor width (+ cell padding), with smooth lateral shoulders.
    Returns (z_land_out, road_roi, road_core_mask, stats).
    """
    if not road_carve_lines:
        empty_b = np.zeros_like(land_mask, dtype=bool)
        return z_land, empty_b, empty_b, {"lines_carved": 0, "cells_carved": 0}

    h, w = z_land.shape
    x0, y_top, px = island_mask.dem_x0, island_mask.dem_y_top, island_mask.dem_px
    clearance = float(t_cfg.get("road_carve_clearance_m", 0.08))
    shoulder_m = float(r_cfg.get("carve_shoulder_m", 9.0))
    min_coast = float(t_cfg.get("min_land_coast_m", 0.25)) + 0.10

    road_roi_mask = np.zeros((h, w), dtype=np.uint8)
    carve_en_list: list[np.ndarray] = []
    carve_z_list: list[np.ndarray] = []
    carve_hw_list: list[np.ndarray] = []
    lines_carved = 0

    for item in road_carve_lines:
        arr = np.asarray(item["pts_utm"], dtype=np.float64)
        z_tgt = np.asarray(item["z_target_arr"], dtype=np.float32) - clearance
        z_tgt = np.maximum(z_tgt, min_coast)
        if len(arr) < 2:
            continue
        hw_val = float(item["corridor_half_w"])
        carve_en_list.append(arr)
        carve_z_list.append(z_tgt)
        carve_hw_list.append(np.full(len(arr), hw_val, dtype=np.float32))

        pts_px = np.round(_utm_to_dem_px_float(arr, x0, y_top, px)).astype(np.int32)
        thick = max(3, int(math.ceil(2.0 * (hw_val + shoulder_m) / px)) + 1)
        cv2.polylines(road_roi_mask, [pts_px], isClosed=False, color=1, thickness=thick)
        lines_carved += 1

    road_roi = (road_roi_mask > 0) & land_mask & (~runway_mask)
    if not carve_en_list or not road_roi.any():
        empty_b = np.zeros_like(land_mask, dtype=bool)
        return z_land, road_roi, empty_b, {"lines_carved": 0, "cells_carved": 0}

    all_en = np.vstack(carve_en_list)
    all_z = np.concatenate(carve_z_list)
    all_hw = np.concatenate(carve_hw_list)

    tree = cKDTree(all_en)
    roi_r, roi_c = np.where(road_roi)
    roi_e = x0 + (roi_c.astype(np.float64) + 0.5) * px
    roi_n = y_top - (roi_r.astype(np.float64) + 0.5) * px
    roi_en = np.stack([roi_e, roi_n], axis=1)

    dists, idxs = tree.query(roi_en, workers=-1)
    hw_near = all_hw[idxs]
    z_near = all_z[idxs]
    z_orig = z_land[roi_r, roi_c]

    u = np.clip((dists - hw_near) / max(shoulder_m, 1.0), 0.0, 1.0).astype(np.float32)
    w_blend = 1.0 - (u * u * (3.0 - 2.0 * u))

    z_land_out = z_land.copy()
    z_land_out[roi_r, roi_c] = ((1.0 - w_blend) * z_orig + w_blend * z_near).astype(np.float32)

    road_core_mask = np.zeros((h, w), dtype=bool)
    in_core = dists <= hw_near
    road_core_mask[roi_r[in_core], roi_c[in_core]] = True

    return z_land_out, road_roi, road_core_mask, {
        "lines_carved": lines_carved,
        "cells_carved": int(len(roi_r)),
    }


def _write_terrain_mesh_bin(
    path: Path,
    positions: np.ndarray,
    normals: np.ndarray,
    gw: int,
    gh: int,
) -> None:
    """Write GTAT binary terrain mesh (16B header + float32 positions + float32 normals)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    header = struct.pack("<4sIII", b"GTAT", 1, int(gw), int(gh))
    with open(path, "wb") as f:
        f.write(header)
        f.write(np.ascontiguousarray(positions, dtype=np.float32).tobytes())
        f.write(np.ascontiguousarray(normals, dtype=np.float32).tobytes())


def build_continuous_terrain(
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    mdt_raw: np.ndarray,
    building_protect_mask: np.ndarray,
    plaza_carve_polys: Sequence[dict[str, Any]],
    road_carve_lines: Sequence[dict[str, Any]],
    out_dir: Path,
) -> TerrainData:
    """
    Build the continuous 25x12.2 km sculpted terrain grid:
    - Clean shoreline step (land >= +0.25m, immediate offshore water <= -1.6m -> zero z-fighting)
    - Parayas runway leveled, plazas & roads carved with clearance (-10 cm / -8 cm)
    - Exact 5m chunk vertex lattice `mesh_vertex_z` & clean OverviewTerrain
    """
    t_cfg = params["terrain"]
    r_cfg = params["roads"]

    h, w = mdt_raw.shape
    x0, y_top, px = island_mask.dem_x0, island_mask.dem_y_top, island_mask.dem_px
    land_mask = island_mask.land_mask
    min_coast = float(t_cfg.get("min_land_coast_m", 0.25))

    # 1. Base land + beaches + Parayas
    z_land, runway_mask, d_in_m, runway_elev = _build_base_land_and_airport(mdt_raw, island_mask, t_cfg)

    # 2. Carve vehicular road + sidewalk corridors (-8 cm) FIRST so streets anchor plazas
    z_land, road_roi, road_core_mask, road_carve_stats = _apply_road_carving_with_clearance(
        z_land, land_mask, runway_mask, road_carve_lines, island_mask, t_cfg, r_cfg
    )

    # 3. Carve pedestrian plazas (-8 cm) with harmonic Laplace relaxation anchored to perimeter & streets
    z_land, plazas_carved = _apply_plaza_carving(
        z_land, land_mask, runway_mask, road_core_mask, plaza_carve_polys, island_mask, t_cfg
    )

    # Dry ground >= 0.40 m beneath buildings OUTSIDE road/sidewalk corridors
    min_bldg_z = float(t_cfg.get("min_building_land_m", 0.4))
    z_land = np.where(land_mask & building_protect_mask & (~road_roi), np.maximum(z_land, min_bldg_z), z_land)
    z_land = np.where(land_mask, np.maximum(z_land, min_coast), 0.0)

    # 4. Gentle crest bevel on unprotected synthetic channel rim
    crest_bevel_m = float(t_cfg.get("crest_bevel_m", 5.0))
    rim_mask = land_mask & island_mask.synth_zone_mask & (d_in_m <= crest_bevel_m) & (~building_protect_mask) & (~runway_mask) & (~road_roi)
    if rim_mask.any():
        z_rim_soft = gaussian_filter(np.where(land_mask, z_land, 0.0), sigma=1.2, mode="nearest")
        den_rim = gaussian_filter(land_mask.astype(np.float32), sigma=1.2, mode="nearest")
        soft_val = np.zeros_like(z_land)
        np.divide(z_rim_soft, den_rim, out=soft_val, where=den_rim > 1e-6)
        z_land = np.where(rim_mask, np.maximum(0.5 * z_land + 0.5 * soft_val, min_coast), z_land)

    # 5. Offshore drop & fictional channel banks -> zero flat water strips near 0.0 m
    seabed_m = float(t_cfg.get("seabed_m", -6.0))
    offshore_start = float(t_cfg.get("offshore_drop_start_m", -1.6))
    offshore_w = float(t_cfg.get("offshore_drop_width_m", 18.0))
    bank_min = float(t_cfg.get("bank_min_width_m", 20.0))
    bank_max = float(t_cfg.get("bank_max_width_m", 32.0))
    slope_fac = float(t_cfg.get("bank_slope_factor", 0.25))

    d_out_px, (nr, nc) = distance_transform_edt(~land_mask, return_indices=True)
    d_out_m = d_out_px.astype(np.float32) * px
    edge_z = z_land[nr, nc]
    is_synth_edge = island_mask.synth_zone_mask[nr, nc] | island_mask.synth_zone_mask
    high_bank = is_synth_edge | (edge_z > 2.0)

    bank_w = np.clip(bank_min + slope_fac * np.maximum(edge_z, 0.0), bank_min, bank_max).astype(np.float32)
    t_out = np.clip(d_out_m / np.maximum(bank_w, 1.0), 0.0, 1.0)
    s_out = t_out * t_out * (3.0 - 2.0 * t_out)
    z_out_high = edge_z * (1.0 - s_out) + seabed_m * s_out

    # Natural low coasts drop immediately below sea_level (-1.6 m at 5 m offshore -> -6.0 m)
    t_low = np.clip((d_out_m - px) / max(offshore_w, 1.0), 0.0, 1.0)
    s_low = t_low * t_low * (3.0 - 2.0 * t_low)
    z_out_low = offshore_start * (1.0 - s_low) + seabed_m * s_low

    z_outside = np.where(
        high_bank,
        np.where(edge_z > 2.5, z_out_high, np.minimum(z_out_high, z_out_low)),
        z_out_low,
    )
    z_final = np.where(land_mask, z_land, z_outside).astype(np.float32)

    # The ría has separate high-water limits, intertidal flats and a mapped
    # channel. Use soft slopes instead of stamping a trench or a road causeway
    # through the whole water polygon. These are game depths, not soundings.
    estuary_override = np.zeros_like(land_mask)
    bp = json.loads((repo_root / params["world"]["blueprint_file"]).read_text(encoding="utf-8"))
    estuary = bp.get("somo_island", {}).get("estuary")
    if estuary:
        def paint(geom):
            mask = np.zeros_like(land_mask, dtype=np.uint8)
            parts = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
            for outer, *inner in parts:
                if len(outer) >= 4:
                    _fill_poly_subpixel(mask, np.asarray(outer), 1, x0, y_top, px)
                for hole in inner:
                    if len(hole) >= 4:
                        _fill_poly_subpixel(mask, np.asarray(hole), 0, x0, y_top, px)
            return mask > 0

        rim = paint(estuary["outer"])
        flats = paint(estuary["intertidal"])
        spine = np.zeros_like(land_mask, dtype=np.uint8)
        center = _utm_to_dem_px_float(np.asarray(estuary["thalweg"]["coordinates"]), x0, y_top, px)
        cv2.polylines(spine, [np.rint(center).astype(np.int32)], False, 1, 1)
        to_spine = distance_transform_edt(spine == 0).astype(np.float32) * px
        to_flats = distance_transform_edt(~flats).astype(np.float32) * px
        rim_distance = distance_transform_edt(~rim).astype(np.float32) * px
        blend = np.clip(1.0 - rim_distance / 36.0, 0.0, 1.0)
        blend = np.maximum(blend, np.clip(1.0 - to_flats / 18.0, 0.0, 1.0))
        blend = np.where(land_mask, 0.0, blend).astype(np.float32)
        blend *= blend * (3.0 - 2.0 * blend)
        water = -3.65 + 2.95 * np.clip(to_spine / 52.0, 0.0, 1.0)
        exposed = np.clip(0.10 + mdt_raw * 0.22, -0.15, 0.48)
        flat_blend = np.clip(1.0 - to_flats / 17.0, 0.0, 1.0) * np.clip((to_spine - 23.0) / 23.0, 0.0, 1.0)
        bed = water * (1.0 - flat_blend) + exposed * flat_blend
        z_final = (z_final * (1.0 - blend) + bed * blend).astype(np.float32)
        estuary_override = blend > 0.08

    # 6. Compute seamless global surface normals on DEM
    dz_dr, dz_dc = np.gradient(z_final, px)
    nx_raw = -dz_dc
    nz_raw = -dz_dr
    ny_raw = np.ones_like(z_final, dtype=np.float32)
    norm_len = np.sqrt(nx_raw * nx_raw + ny_raw * ny_raw + nz_raw * nz_raw) + 1e-8
    nx_grid = (nx_raw / norm_len).astype(np.float32)
    ny_grid = (ny_raw / norm_len).astype(np.float32)
    nz_grid = (nz_raw / norm_len).astype(np.float32)

    # 7. Build exact chunk lattice `mesh_vertex_z` (2001 x 4401) enforcing sharp sea boundary
    chunk_cell = float(t_cfg.get("cell_size_m", 5.0))
    steps_per_chunk = int(round(proj.chunk_size_m / chunk_cell))  # 100
    cx0, cx1, cy0, cy1 = 0, proj.grid_nx - 1, 0, proj.grid_ny - 1
    if t_cfg.get("regional_lattice") and island_mask.active_chunks:
        ax, ay = zip(*island_mask.active_chunks)
        cx0, cx1, cy0, cy1 = min(ax), max(ax), min(ay), max(ay)
    lat_w = (cx1 - cx0 + 1) * steps_per_chunk + 1
    lat_h = (cy1 - cy0 + 1) * steps_per_chunk + 1
    lat_e = proj.grid_origin_e + cx0 * proj.chunk_size_m + np.arange(lat_w, dtype=np.float64) * chunk_cell
    lat_n = proj.grid_origin_n + (cy1 + 1) * proj.chunk_size_m - np.arange(lat_h, dtype=np.float64) * chunk_cell
    lee, lnn = np.meshgrid(lat_e, lat_n)

    def _bilerp_lat(arr: np.ndarray) -> np.ndarray:
        fc = np.clip((lee - (x0 + 0.5 * px)) / px, 0.0, float(w - 1))
        fr = np.clip(((y_top - 0.5 * px) - lnn) / px, 0.0, float(h - 1))
        c0 = np.floor(fc).astype(np.int32)
        r0 = np.floor(fr).astype(np.int32)
        c1 = np.minimum(c0 + 1, w - 1)
        r1 = np.minimum(r0 + 1, h - 1)
        tc = (fc - c0).astype(np.float32)
        tr = (fr - r0).astype(np.float32)
        return (1.0 - tr) * ((1.0 - tc) * arr[r0, c0] + tc * arr[r0, c1]) + tr * ((1.0 - tc) * arr[r1, c0] + tc * arr[r1, c1])

    mesh_vertex_z = _bilerp_lat(z_final).astype(np.float32)
    # Classify exact nearest DEM cell at each lattice vertex to eliminate shoreline bilerp around 0.0m
    lat_rc = np.clip(np.round((lee - x0) / px - 0.5).astype(np.int32), 0, w - 1)
    lat_rr = np.clip(np.round((y_top - lnn) / px - 0.5).astype(np.int32), 0, h - 1)
    lat_land = land_mask[lat_rr, lat_rc]
    lat_edge_z = edge_z[lat_rr, lat_rc]
    mesh_vertex_z = np.where(lat_land, np.maximum(mesh_vertex_z, min_coast), mesh_vertex_z)
    mesh_vertex_z = np.where((~lat_land) & (lat_edge_z <= 2.5) & (~estuary_override[lat_rr, lat_rc]), np.minimum(mesh_vertex_z, -1.50), mesh_vertex_z).astype(np.float32)

    # Apply bespoke Centro Botin / Jardines de Pereda bay shoreline cutout if present
    pereda_water_mask = np.zeros_like(lat_land, dtype=bool)
    pereda_cut_path = repo_root / "config" / "pereda_cutout.json"
    if pereda_cut_path.exists():
        p_cut = json.loads(pereda_cut_path.read_text(encoding="utf-8"))
        for wx_c, wz_c, tgt_y in p_cut.get("terrain_cutout_world_xzy", []):
            ic = int(round((float(wx_c) + proj.origin_x - lat_e[0]) / chunk_cell))
            ir = int(round((float(wz_c) - proj.origin_y + lat_n[0]) / chunk_cell))
            if 0 <= ic < lat_w and 0 <= ir < lat_h:
                mesh_vertex_z[ir, ic] = min(mesh_vertex_z[ir, ic], np.float32(tgt_y))
                if float(tgt_y) < min_coast:
                    pereda_water_mask[ir, ic] = True

    ldz_dr, ldz_dc = np.gradient(mesh_vertex_z, chunk_cell)
    lnx = -ldz_dc
    lnz = -ldz_dr
    lny = np.ones_like(mesh_vertex_z, dtype=np.float32)
    lnl = np.sqrt(lnx * lnx + lny * lny + lnz * lnz) + 1e-8
    lat_nx = (lnx / lnl).astype(np.float32)
    lat_ny = (lny / lnl).astype(np.float32)
    lat_nz = (lnz / lnl).astype(np.float32)

    # 8. Export coarse OverviewTerrain binary (441 x 201 at 50 m spacing, no uniform -0.35m coast sink!)
    ov_cell = float(t_cfg.get("overview_cell_size_m", 50.0))
    ov_gw = int(round((proj.grid_nx * proj.chunk_size_m) / ov_cell)) + 1
    ov_gh = int(round((proj.grid_ny * proj.chunk_size_m) / ov_cell)) + 1
    ov_e = proj.grid_origin_e + np.arange(ov_gw, dtype=np.float64) * ov_cell
    ov_n = (proj.grid_origin_n + proj.grid_ny * proj.chunk_size_m) - np.arange(ov_gh, dtype=np.float64) * ov_cell
    ee, nn = np.meshgrid(ov_e, ov_n)

    def _bilerp_ov(arr: np.ndarray) -> np.ndarray:
        fc = np.clip((ee - (x0 + 0.5 * px)) / px, 0.0, float(w - 1))
        fr = np.clip(((y_top - 0.5 * px) - nn) / px, 0.0, float(h - 1))
        c0 = np.floor(fc).astype(np.int32)
        r0 = np.floor(fr).astype(np.int32)
        c1 = np.minimum(c0 + 1, w - 1)
        r1 = np.minimum(r0 + 1, h - 1)
        tc = (fc - c0).astype(np.float32)
        tr = (fr - r0).astype(np.float32)
        return (1.0 - tr) * ((1.0 - tc) * arr[r0, c0] + tc * arr[r0, c1]) + tr * ((1.0 - tc) * arr[r1, c0] + tc * arr[r1, c1])

    oz = _bilerp_ov(z_final).astype(np.float32)
    ov_rc = np.clip(np.round((ee - x0) / px - 0.5).astype(np.int32), 0, w - 1)
    ov_rr = np.clip(np.round((y_top - nn) / px - 0.5).astype(np.int32), 0, h - 1)
    ov_land = land_mask[ov_rr, ov_rc]
    ov_edge_z = edge_z[ov_rr, ov_rc]
    # Tuck only inland high hills slightly (-0.08m); keep low land >= +0.30m and water <= -1.55m
    oz = np.where(ov_land, np.where(oz > 4.0, oz - 0.08, np.maximum(oz, 0.30)), oz)
    oz = np.where((~ov_land) & (ov_edge_z <= 2.5) & (~estuary_override[ov_rr, ov_rc]), np.minimum(oz, -1.55), oz)

    onx = _bilerp_ov(nx_grid)
    ony = _bilerp_ov(ny_grid)
    onz = _bilerp_ov(nz_grid)
    onl = np.sqrt(onx * onx + ony * ony + onz * onz) + 1e-8
    ox = (ee - proj.origin_x).astype(np.float32)
    oz_world = (-(nn - proj.origin_y)).astype(np.float32)
    ov_pos = np.stack([ox, oz, oz_world], axis=-1).reshape(-1, 3)
    ov_nrm = np.stack([onx / onl, ony / onl, onz / onl], axis=-1).reshape(-1, 3)
    _write_terrain_mesh_bin(out_dir / "overview_terrain.bin", ov_pos, ov_nrm, ov_gw, ov_gh)

    ov_meta = {
        "grid_w": ov_gw,
        "grid_h": ov_gh,
        "cell_size_m": ov_cell,
        "grid_origin_e_n_m": [proj.grid_origin_e, proj.grid_origin_n],
        "chunk_grid_nx": proj.grid_nx,
        "chunk_grid_ny": proj.grid_ny,
        "chunk_size_m": proj.chunk_size_m,
        "bounds_world_xz": [proj.world_xmin, proj.world_zmin, proj.world_xmax, proj.world_zmax],
        "y_offset_m": 0.0,
    }
    (out_dir / "overview_terrain_meta.json").write_text(json.dumps(ov_meta, indent=2), encoding="utf-8")

    # 9. Export active 500x500 m chunk meshes sliced straight from global chunk lattice
    c_gw = steps_per_chunk + 1  # 101
    local_offs = np.arange(c_gw, dtype=np.float32) * chunk_cell - 0.5 * proj.chunk_size_m
    lx_grid, lz_grid = np.meshgrid(local_offs, local_offs)

    for cx, cy in island_mask.active_chunks:
        c0 = (cx - cx0) * steps_per_chunk
        r0 = (cy1 - cy) * steps_per_chunk
        cz = mesh_vertex_z[r0 : r0 + c_gw, c0 : c0 + c_gw]
        cnx = lat_nx[r0 : r0 + c_gw, c0 : c0 + c_gw]
        cny = lat_ny[r0 : r0 + c_gw, c0 : c0 + c_gw]
        cnz = lat_nz[r0 : r0 + c_gw, c0 : c0 + c_gw]

        chunk_dir = out_dir / "chunks" / f"c_{cx:02d}_{cy:02d}"
        chunk_dir.mkdir(parents=True, exist_ok=True)
        with open(chunk_dir / "terrain_heightmap.bin", "wb") as hf:
            hf.write(np.ascontiguousarray(cz, dtype=np.float32).tobytes())

        c_pos = np.stack([lx_grid, cz, lz_grid], axis=-1).reshape(-1, 3)
        c_nrm = np.stack([cnx, cny, cnz], axis=-1).reshape(-1, 3)
        _write_terrain_mesh_bin(chunk_dir / "terrain_mesh.bin", c_pos, c_nrm, c_gw, c_gw)

    # Compute QA statistics
    def _sample_pts_min_max(pts_en: np.ndarray) -> tuple[float, float]:
        fc = np.clip((pts_en[:, 0] - (x0 + 0.5 * px)) / px, 0.0, float(w - 1))
        fr = np.clip(((y_top - 0.5 * px) - pts_en[:, 1]) / px, 0.0, float(h - 1))
        vals = z_final[np.round(fr).astype(int), np.round(fc).astype(int)]
        return float(vals.min()), float(vals.max())

    brazo_min, brazo_max = _sample_pts_min_max(island_mask.brazo_ficticio_utm)
    somo_ch_min, somo_ch_max = _sample_pts_min_max(island_mask.somo_channel_utm)
    far_outside_mask = (~land_mask) & (d_out_m > 35.0)
    far_outside_max = float(z_final[far_outside_mask].max()) if far_outside_mask.any() else seabed_m

    low_offshore_mask = (~land_mask) & (~high_bank) & (d_out_m >= px)
    offshore_low_max = float(z_final[low_offshore_mask].max()) if low_offshore_mask.any() else -6.0

    terrain_stats = {
        "dem_size": [w, h],
        "dem_resolution_m": px,
        "land_min_m": round(float(z_final[land_mask].min()), 3),
        "land_max_m": round(float(z_final[land_mask].max()), 3),
        "lat_land_min_m": round(float(mesh_vertex_z[lat_land & (~pereda_water_mask)].min()), 3),
        "offshore_low_max_m": round(offshore_low_max, 3),
        "overview_land_min_m": round(float(oz[ov_land].min()), 3),
        "overview_water_low_max_m": round(float(oz[(~ov_land) & (ov_edge_z <= 2.5)].max()), 3),
        "runway_target_elev_m": runway_elev,
        "runway_min_m": round(float(z_final[runway_mask].min()), 3) if runway_mask.any() else None,
        "runway_max_m": round(float(z_final[runway_mask].max()), 3) if runway_mask.any() else None,
        "brazo_ficticio_z_minmax_m": [round(brazo_min, 3), round(brazo_max, 3)],
        "somo_channel_z_minmax_m": [round(somo_ch_min, 3), round(somo_ch_max, 3)],
        "far_outside_max_z_m": round(far_outside_max, 3),
        "plazas_carved": plazas_carved,
        "road_carve": road_carve_stats,
    }

    return TerrainData(
        z_grid=z_final,
        nx_grid=nx_grid,
        ny_grid=ny_grid,
        nz_grid=nz_grid,
        x0=x0,
        y_top=y_top,
        px=px,
        projection=proj,
        stats=terrain_stats,
        mesh_vertex_z=mesh_vertex_z,
        mesh_cell_m=chunk_cell,
        mesh_origin_xz=(float(lat_e[0] - proj.origin_x), float(proj.origin_y - lat_n[0])),
    )
