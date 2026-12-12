"""Whole-building Catastro ingestion, terrain seating with 5m skirts, OSM commercial POI matching, and GTAB merged meshes."""

from __future__ import annotations

import json
import math
import statistics
import struct
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from scipy.spatial import cKDTree

from .coords import (
    Point2D,
    Ring2D,
    WorldProjection,
    bridge_polygon_holes,
    normalize_ring_winding,
    point_in_polygon_xz,
    point_to_ring_distance_and_edge,
    ring_signed_area_xz,
    triangulate_polygon_xz,
)
from .island_mask import IslandMask, _fill_poly_subpixel
from .terrain import TerrainData


def _extract_polygons_utm_with_holes(geom: dict[str, Any]) -> list[tuple[list[tuple[float, float]], list[list[tuple[float, float]]]]]:
    gtype = geom["type"]
    raw_polys = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]
    out = []
    for poly in raw_polys:
        if not poly:
            continue
        outer = [(float(c[0]), float(c[1])) for c in poly[0]]
        if len(outer) < 3:
            continue
        holes = [[(float(c[0]), float(c[1])) for c in h] for h in poly[1:] if len(h) >= 3]
        out.append((outer, holes))
    return out


def _polygons_utm_to_xz(
    geom: dict[str, Any],
    proj: WorldProjection,
) -> list[tuple[Ring2D, list[Ring2D]]]:
    gtype = geom["type"]
    raw_polys = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]
    result: list[tuple[Ring2D, list[Ring2D]]] = []
    for raw_poly in raw_polys:
        if not raw_poly:
            continue
        outer = normalize_ring_winding(proj.utm_ring_to_xz(raw_poly[0]), clockwise=True)
        if len(outer) < 3 or ring_signed_area_xz(outer) <= 1e-4:
            continue
        holes: list[Ring2D] = []
        for raw_hole in raw_poly[1:]:
            h = normalize_ring_winding(proj.utm_ring_to_xz(raw_hole), clockwise=False)
            if len(h) >= 3 and abs(ring_signed_area_xz(h)) > 1e-4:
                holes.append(h)
        result.append((outer, holes))
    return result


def _ring_bbox(ring: list[Point2D]) -> tuple[float, float, float, float]:
    xs = [p[0] for p in ring]
    zs = [p[1] for p in ring]
    return min(xs), min(zs), max(xs), max(zs)


def _ring_centroid(ring: list[Point2D]) -> Point2D:
    return (
        round(sum(p[0] for p in ring) / len(ring), 4),
        round(sum(p[1] for p in ring) / len(ring), 4),
    )


def _estimate_height_m(floors: int, usage: str | None, b_cfg: dict[str, Any]) -> float:
    if floors <= 0:
        return 0.0
    rules = b_cfg.get("usage_height_rules", {})
    rule = rules.get(usage or "", b_cfg["default_height_rule"])
    return round(float(rule["ground_m"]) + (floors - 1) * float(rule["upper_m"]) + float(rule["parapet_m"]), 3)


def _classify_commercial_poi(props: dict[str, Any], p_cfg: dict[str, Any]) -> tuple[bool, str, str]:
    """
    Filter real commercial/civic/tourism POIs and exclude street furniture noise
    (parking_space, bench, recycling, waste_basket, etc.).
    Returns (keep, normalized_category, osm_tag).
    """
    excluded_amen = set(p_cfg.get("excluded_amenities", []))
    allowed_amen = set(p_cfg.get("allowed_amenities", []))
    allowed_tour = set(p_cfg.get("allowed_tourisms", []))
    allowed_leis = set(p_cfg.get("allowed_leisures", []))

    shop = props.get("shop")
    if shop:
        return True, "shop", f"shop:{shop}"

    amenity = props.get("amenity")
    if amenity:
        if amenity in excluded_amen:
            return False, "", ""
        if amenity not in allowed_amen and not props.get("name"):
            return False, "", ""
        if amenity in ("bar", "pub", "cafe", "restaurant", "fast_food", "ice_cream", "biergarten"):
            return True, "bar_restaurant", f"amenity:{amenity}"
        if amenity == "nightclub":
            return True, "nightlife", f"amenity:{amenity}"
        if amenity in ("theatre", "cinema", "arts_centre", "library", "marketplace", "place_of_worship"):
            return True, "culture_landmark", f"amenity:{amenity}"
        if amenity == "fountain":
            return True, "landmark_feature", "amenity:fountain"
        return True, "service", f"amenity:{amenity}"

    tourism = props.get("tourism")
    if tourism and tourism in allowed_tour:
        if tourism in ("hotel", "hostel", "guest_house", "apartment", "motel"):
            return True, "hotel", f"tourism:{tourism}"
        return True, "culture_landmark", f"tourism:{tourism}"

    leisure = props.get("leisure")
    if leisure and leisure in allowed_leis:
        if leisure == "marina":
            return True, "landmark_feature", "leisure:marina"
        return True, "sport", f"leisure:{leisure}"

    for key in ("craft", "office", "healthcare"):
        val = props.get(key)
        if val and props.get("name"):
            return True, "service", f"{key}:{val}"

    return False, "", ""


@dataclass
class FilteredBuildingsData:
    """Whole buildings pre-filtered cleanly inside the two island landmasses."""

    retained_buildings: list[dict[str, Any]]
    building_protect_mask: np.ndarray
    filter_stats: dict[str, Any]


def filter_whole_buildings(
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
) -> FilteredBuildingsData:
    """
    Filter Catastro buildings using strict whole-building containment (zero split/clipped buildings)
    with >=5 m safety margin from synthetic channels, clamp outlier floor counts, and produce
    terrain protection mask under all retained footprints.
    """
    b_cfg = params["buildings"]
    vec_dir = repo_root / params["world"]["vector_dir"]
    channel_margin = float(b_cfg.get("channel_safety_margin_m", 5.0))
    abs_max_floors = int(b_cfg.get("outlier_abs_max_floors", 18))
    rel_min_floors = int(b_cfg.get("outlier_rel_min_floors", 14))
    rel_mult = float(b_cfg.get("outlier_rel_multiplier", 2.5))

    excluded_refs: set[str] = set()
    pereda_cut_path = repo_root / "config" / "pereda_cutout.json"
    if pereda_cut_path.exists() and (repo_root / "assets" / "mapa" / "zonas" / "centro" / "pereda").exists():
        excluded_refs = set(json.loads(pereda_cut_path.read_text(encoding="utf-8")).get("exclude_catastro_refs", []))

    ed_feats = json.loads((vec_dir / "edificios_catastro.geojson").read_text(encoding="utf-8"))["features"]
    pt_feats = json.loads((vec_dir / "partes_edificios_catastro.geojson").read_text(encoding="utf-8"))["features"]

    # Group parts by (municipality_code, inspire_id_edificio)
    parts_by_parent: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for pf in pt_feats:
        pp = pf["properties"]
        key = (str(pp.get("codigo_catastro_municipio", "")), str(pp.get("inspire_id_edificio", "")))
        parts_by_parent[key].append(pf)

    protect_u8 = np.zeros((island_mask.dem_height, island_mask.dem_width), dtype=np.uint8)
    retained: list[dict[str, Any]] = []

    stats = {
        "source_buildings": len(ed_feats),
        "source_parts": len(pt_feats),
        "retained_buildings": 0,
        "retained_main_island": 0,
        "retained_somo_island": 0,
        "retained_parts": 0,
        "rejected_buildings": 0,
        "rejection_reasons": defaultdict(int),
        "fallback_used_buildings": 0,
        "outlier_floors_clamped": 0,
    }

    for bf in ed_feats:
        bp = bf["properties"]
        muni = str(bp.get("codigo_catastro_municipio", ""))
        bid = str(bp.get("inspire_id", ""))
        ref_edif = str(bp.get("referencia_edificio", bid))
        if ref_edif in excluded_refs:
            stats["rejected_buildings"] += 1
            stats["rejection_reasons"]["custom_zone_replaced"] += 1
            continue
        raw_parts = parts_by_parent.get((muni, bid), [])

        parent_polys_utm = _extract_polygons_utm_with_holes(bf["geometry"])
        if not parent_polys_utm:
            stats["rejected_buildings"] += 1
            stats["rejection_reasons"]["empty_geometry"] += 1
            continue

        rings_to_check: list[list[tuple[float, float]]] = [o for o, _ in parent_polys_utm]
        for pf in raw_parts:
            for po, _ in _extract_polygons_utm_with_holes(pf["geometry"]):
                rings_to_check.append(po)

        keep, island_id, reason = island_mask.classify_whole_footprint(
            rings_to_check, channel_margin_m=channel_margin
        )
        if not keep:
            stats["rejected_buildings"] += 1
            stats["rejection_reasons"][reason] += 1
            continue

        # Rasterize parent polygons onto building protection mask
        for o_utm, _ in parent_polys_utm:
            _fill_poly_subpixel(
                protect_u8,
                np.asarray(o_utm, dtype=np.float64),
                1,
                island_mask.dem_x0,
                island_mask.dem_y_top,
                island_mask.dem_px,
            )

        usos = bp.get("usos") or []
        usage = str(usos[0]) if isinstance(usos, list) and usos else None

        if not raw_parts:
            stats["fallback_used_buildings"] += 1
            fb_floors = int(bp.get("numberOfFloorsAboveGround") or 1)
            raw_parts = [
                {
                    "properties": {
                        "inspire_id": f"{bid}_fallback",
                        "numberOfFloorsAboveGround": fb_floors,
                    },
                    "geometry": bf["geometry"],
                    "_is_fallback": True,
                }
            ]

        plausible = [
            int(p["properties"].get("numberOfFloorsAboveGround") or 0)
            for p in raw_parts
            if p["properties"].get("numberOfFloorsAboveGround") is not None
            and 0 < int(p["properties"]["numberOfFloorsAboveGround"]) <= abs_max_floors
        ]
        if not plausible:
            plausible = [
                int(p["properties"].get("numberOfFloorsAboveGround") or 0)
                for p in raw_parts
                if (p["properties"].get("numberOfFloorsAboveGround") or 0) > 0
            ]
        sibling_med = float(statistics.median(plausible)) if plausible else 1.0

        parent_xz = _polygons_utm_to_xz(bf["geometry"], proj)
        if not parent_xz:
            stats["rejected_buildings"] += 1
            stats["rejection_reasons"]["degenerate_xz"] += 1
            continue
        primary_outer_xz, _ = max(parent_xz, key=lambda item: ring_signed_area_xz(item[0]))
        cx_w, cz_w = _ring_centroid(primary_outer_xz)

        parts_clean: list[dict[str, Any]] = []
        for pf in raw_parts:
            pp = pf["properties"]
            pid = str(pp.get("inspire_id", f"{bid}_part"))
            fl_raw = int(pp.get("numberOfFloorsAboveGround") or 0)
            fl_clean = fl_raw
            if fl_raw > abs_max_floors or (fl_raw >= rel_min_floors and fl_raw > rel_mult * sibling_med):
                fl_clean = min(abs_max_floors, max(1, int(round(sibling_med))))
                stats["outlier_floors_clamped"] += 1

            p_polys_xz = _polygons_utm_to_xz(pf["geometry"], proj)
            for s_idx, (p_outer, p_holes) in enumerate(p_polys_xz):
                emit_pid = pid if len(p_polys_xz) == 1 else f"{pid}__mp{s_idx}"
                height_m = _estimate_height_m(fl_clean, usage, b_cfg)
                parts_clean.append(
                    {
                        "part_id": emit_pid,
                        "floors_raw": fl_raw,
                        "floors_cleaned": fl_clean,
                        "height_m": height_m,
                        "is_ground_or_courtyard": fl_clean <= 0,
                        "outer_xz": p_outer,
                        "holes_xz": p_holes,
                    }
                )
                stats["retained_parts"] += 1

        if not parts_clean:
            stats["rejected_buildings"] += 1
            stats["rejection_reasons"]["no_valid_parts"] += 1
            continue

        stats["retained_buildings"] += 1
        if island_id == 1:
            stats["retained_main_island"] += 1
        else:
            stats["retained_somo_island"] += 1

        retained.append(
            {
                "id": bid,
                "ref_catastro": ref_edif,
                "municipality_code": muni,
                "municipality": bp.get("municipio"),
                "usage_catastro": usage,
                "year_built": bp.get("anio_construccion"),
                "island_id": island_id,
                "centroid_world_xz": [cx_w, cz_w],
                "outer_footprint_xz": primary_outer_xz,
                "parts": parts_clean,
            }
        )

    stats["rejection_reasons"] = dict(stats["rejection_reasons"])
    return FilteredBuildingsData(
        retained_buildings=retained,
        building_protect_mask=protect_u8 > 0,
        filter_stats=stats,
    )


def _collect_part_probe_points(outer: Ring2D, holes: list[Ring2D]) -> list[Point2D]:
    samples: list[Point2D] = list(outer)
    n = len(outer)
    for i in range(n):
        a = outer[i]
        b = outer[(i + 1) % n]
        samples.append((0.5 * (a[0] + b[0]), 0.5 * (a[1] + b[1])))
    c = _ring_centroid(outer)
    if point_in_polygon_xz(c[0], c[1], outer, holes):
        samples.append(c)
    xmin, zmin, xmax, zmax = _ring_bbox(outer)
    if (xmax - xmin) > 15.0 or (zmax - zmin) > 15.0:
        for gx in (0.25, 0.5, 0.75):
            for gz in (0.25, 0.5, 0.75):
                px = xmin + gx * (xmax - xmin)
                pz = zmin + gz * (zmax - zmin)
                if point_in_polygon_xz(px, pz, outer, holes):
                    samples.append((px, pz))
    return samples


def _append_ring_walls(
    ring: Sequence[Point2D],
    y_bot: float,
    y_top: float,
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    n = len(ring)
    if n < 3 or y_top <= y_bot + 1e-3:
        return
    for i in range(n):
        ax, az = ring[i]
        bx, bz = ring[(i + 1) % n]
        dx = bx - ax
        dz = bz - az
        l2 = dx * dx + dz * dz
        if l2 < 1e-6:
            continue
        inv_l = 1.0 / math.sqrt(l2)
        nrm = [dz * inv_l, 0.0, -dx * inv_l]
        at = [ax, y_top, az]
        ab = [ax, y_bot, az]
        bt = [bx, y_top, bz]
        bb = [bx, y_bot, bz]
        wb = len(pos_buf)
        pos_buf.extend([at, ab, bt, bb])
        nrm_buf.extend([nrm] * 4)
        idx_buf.extend([wb + 1, wb + 2, wb, wb + 1, wb + 3, wb + 2])


def _append_roof_tris(
    tri_ring: Sequence[Point2D],
    tri_indices: Sequence[int],
    top_y: float,
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    if not tri_indices:
        return
    up = [0.0, 1.0, 0.0]
    rb = len(pos_buf)
    for px, pz in tri_ring:
        pos_buf.append([px, top_y, pz])
        nrm_buf.append(up)
    for k in range(0, len(tri_indices), 3):
        i0, i1, i2 = tri_indices[k], tri_indices[k + 1], tri_indices[k + 2]
        x0, z0 = tri_ring[i0]
        x1, z1 = tri_ring[i1]
        x2, z2 = tri_ring[i2]
        if (x1 - x0) * (z2 - z0) - (z1 - z0) * (x2 - x0) < 0.0:
            i1, i2 = i2, i1
        idx_buf.extend([rb + i0, rb + i1, rb + i2])


def _write_buildings_bin(
    path: Path,
    groups: list[tuple[list[list[float]], list[list[float]], list[int]]],
) -> None:
    """Write GTAB v2 indexed binary merged buildings mesh (12 architectural material groups)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"GTAB", 2, len(groups)))
        for pos, nrm, idx in groups:
            if not pos or not idx:
                f.write(struct.pack("<II", 0, 0))
                continue
            vc = len(pos)
            ic = len(idx)
            f.write(struct.pack("<II", vc, ic))
            f.write(np.asarray(pos, dtype=np.float32).tobytes())
            f.write(np.asarray(nrm, dtype=np.float32).tobytes())
            f.write(np.asarray(idx, dtype=np.int32).tobytes())


BUILDING_MATERIAL_GROUP_COUNT = 12


def fnv1a_32(text: str) -> int:
    """Canonical 32-bit FNV-1a hash matching GDScript FacadeBuilder.fnv1a_32."""
    h = 0x811C9DC5
    for b in text.encode("ascii", errors="ignore"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def _weighted_group_pick(seed: int, weights: list[tuple[int, int]]) -> int:
    total = sum(w for _, w in weights)
    pick = seed % max(1, total)
    acc = 0
    for grp, w in weights:
        acc += w
        if pick < acc:
            return grp
    return weights[-1][0]


def classify_building_groups(
    b_key: str,
    max_floors: int,
    year_built: Any,
    usage: str | None,
    is_commercial: bool = False,
) -> tuple[int, int]:
    """
    Deterministically pick (wall_group_idx in 0..8, roof_group_idx in {10, 11})
    for a building matching Cantabrian architectural archetypes.
    """
    u = str(usage or "").strip().lower()
    if (
        "industr" in u
        or "agricul" in u
        or "almacen" in u
        or "agrario" in u
        or "transporte" in u
        or "estacionamiento" in u
    ):
        return 8, 11

    try:
        yr = int(year_built) if year_built is not None else 0
    except (TypeError, ValueError):
        yr = 0

    b_seed = fnv1a_32(b_key)
    is_civic = ("public" in u) or ("cultur" in u) or ("hotel" in u)
    is_office = ("office" in u) or ("oficina" in u)

    if (0 < yr <= 1955) or is_civic:
        wall_g = _weighted_group_pick(b_seed, [(4, 24), (5, 16), (0, 22), (1, 18), (3, 12), (2, 8)])
        roof_g = 10 if (max_floors <= 8 and not is_office) else 11
        return wall_g, roof_g

    if 1950 <= yr <= 1995 and max_floors >= 3:
        wall_g = _weighted_group_pick(b_seed, [(6, 26), (7, 16), (0, 20), (1, 16), (2, 14), (4, 8)])
        roof_g = 10 if max_floors <= 6 else 11
        return wall_g, roof_g

    if yr >= 1985 or max_floors >= 8 or is_office:
        wall_g = _weighted_group_pick(b_seed, [(2, 30), (0, 20), (6, 16), (7, 12), (4, 12), (1, 10)])
        roof_g = 10 if (max_floors <= 5 and ((b_seed >> 6) & 3) == 0 and not is_office) else 11
        return wall_g, roof_g

    if max_floors <= 3:
        wall_g = _weighted_group_pick(b_seed, [(0, 26), (1, 20), (5, 18), (4, 14), (3, 12), (6, 10)])
        return wall_g, 10

    if is_commercial:
        wall_g = _weighted_group_pick(b_seed, [(0, 24), (1, 20), (4, 18), (6, 16), (2, 12), (3, 10)])
    else:
        wall_g = _weighted_group_pick(b_seed, [(0, 24), (1, 18), (6, 16), (4, 14), (3, 10), (2, 10), (7, 8)])
    roof_g = 10 if max_floors <= 6 else 11
    return wall_g, roof_g


def compute_zocalo_top_y(base_y: float, top_y: float, tz_max: float) -> float:
    """Compute top elevation of the stone zocalo/foundation band without adding extra triangles."""
    if top_y - base_y <= 1.2:
        return base_y
    target = max(base_y + 0.55, min(tz_max + 0.35, base_y + 2.40))
    return min(top_y - 0.45, target)


def build_chunk_buildings_gtab_groups(
    c_bldgs: list[dict[str, Any]],
    ccx: float,
    ccz: float,
    holes_local_by_part_id: dict[str, list[Ring2D]] | None = None,
) -> tuple[list[tuple[list[list[float]], list[list[float]], list[int]]], int, int]:
    """
    Build 12-group GTAB v2 geometry for all buildings in one chunk.
    Groups 0..8 = wall archetypes, 9 = stone zocalo/skirt, 10 = terracotta roof, 11 = slate/gravel roof.
    Returns (groups, parts_with_holes_cnt, hole_bridge_failures_cnt).
    """
    groups: list[tuple[list[list[float]], list[list[float]], list[int]]] = [
        ([], [], []) for _ in range(BUILDING_MATERIAL_GROUP_COUNT)
    ]
    parts_with_holes_cnt = 0
    hole_bridge_failures_cnt = 0

    for b in c_bldgs:
        parts = b.get("parts", [])
        if not parts:
            continue
        raw_k = str(b.get("ref_catastro") or b.get("id") or "").strip()
        b_key = raw_k.replace(" ", "_").replace("/", "_").replace("\\", "_")
        max_floors = max(1, max(int(pt.get("floors_cleaned", 1) or 1) for pt in parts))
        wall_g, roof_g = classify_building_groups(
            b_key,
            max_floors,
            b.get("year_built"),
            b.get("usage_catastro"),
            bool(b.get("is_commercial", False)),
        )
        w_pos, w_nrm, w_idx = groups[wall_g]
        s_pos, s_nrm, s_idx = groups[9]
        r_pos, r_nrm, r_idx = groups[roof_g]

        for pt in parts:
            if pt.get("is_ground_or_courtyard"):
                continue

            if "outer_ring_local" in pt:
                outer_loc = [(float(p[0]), float(p[1])) for p in pt["outer_ring_local"]]
            else:
                outer_loc = [(round(p[0] - ccx, 3), round(p[1] - ccz, 3)) for p in pt["outer_xz"]]

            if "holes_xz" in pt:
                holes_loc = [
                    [(round(p[0] - ccx, 3), round(p[1] - ccz, 3)) for p in h]
                    for h in pt["holes_xz"]
                ]
            elif holes_local_by_part_id is not None:
                holes_loc = holes_local_by_part_id.get(str(pt.get("part_id", "")), [])
            else:
                holes_loc = []

            base_y = float(pt["base_elevation_m"])
            hm = float(pt["height_m"])
            top_y = base_y + hm
            sk_bot = float(pt["foundation_bottom_y_m"])
            tz_max = float(pt.get("terrain_z_max_m", base_y))
            zoc_top = compute_zocalo_top_y(base_y, top_y, tz_max)

            _append_ring_walls(outer_loc, sk_bot, zoc_top, s_pos, s_nrm, s_idx)
            _append_ring_walls(outer_loc, zoc_top, top_y, w_pos, w_nrm, w_idx)
            for h_loc in holes_loc:
                _append_ring_walls(h_loc, sk_bot, zoc_top, s_pos, s_nrm, s_idx)
                _append_ring_walls(h_loc, zoc_top, top_y, w_pos, w_nrm, w_idx)

            if holes_loc:
                parts_with_holes_cnt += 1
                bridged, ok = bridge_polygon_holes(outer_loc, holes_loc, area_tol=0.5)
                if not ok:
                    hole_bridge_failures_cnt += 1
                tri_idx = triangulate_polygon_xz(bridged)
                _append_roof_tris(bridged, tri_idx, top_y, r_pos, r_nrm, r_idx)
            else:
                tri_idx = triangulate_polygon_xz(outer_loc)
                _append_roof_tris(outer_loc, tri_idx, top_y, r_pos, r_nrm, r_idx)

    return groups, parts_with_holes_cnt, hole_bridge_failures_cnt


def export_chunked_buildings_and_pois(
    filtered: FilteredBuildingsData,
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    terrain: TerrainData,
    ped_access_targets: list[dict[str, Any]],
    out_dir: Path,
) -> tuple[dict[tuple[int, int], list[dict[str, Any]]], dict[str, Any]]:
    """
    Seat retained buildings onto exact terrain triangles with >=5 m foundation skirts,
    match filtered commercial POIs via cKDTree, compute facade `shop_access` points
    facing nearest sidewalks, export buildings_and_pois.json, and bake GTAB merged chunk meshes.
    Returns (shop_access_by_chunk, stats).
    """
    b_cfg = params["buildings"]
    p_cfg = params["pois"]
    min_skirt = float(b_cfg.get("min_foundation_depth_m", 5.0))
    hill_clearance = float(b_cfg.get("hill_clearance_m", 0.8))
    snap_max_m = float(p_cfg.get("snap_max_m", 6.0))

    buildings = filtered.retained_buildings
    stats = {
        **filtered.filter_stats,
        "parts_extruded": 0,
        "parts_zero_floor": 0,
        "parts_with_holes": 0,
        "hole_bridge_failures": 0,
        "floating_parts": 0,
        "buried_parts": 0,
        "underwater_parts": 0,
        "pois_source": 0,
        "pois_filtered_out_noise_or_water": 0,
        "pois_assigned_to_buildings": 0,
        "pois_standalone": 0,
        "buildings_commercial_total": 0,
        "shop_access_computed": 0,
        "chunks_with_buildings": 0,
        "total_mesh_vertices": 0,
    }

    # 1. Batch-sample terrain heights for all parts in one vectorized call
    all_probe_pts: list[Point2D] = []
    part_slices: list[tuple[int, int]] = []
    for b in buildings:
        for pt in b["parts"]:
            pts_p = _collect_part_probe_points(pt["outer_xz"], pt["holes_xz"])
            s0 = len(all_probe_pts)
            all_probe_pts.extend(pts_p)
            part_slices.append((s0, len(all_probe_pts)))

    all_probe_z = terrain.sample_mesh_tri_xz_batch(all_probe_pts) if all_probe_pts else np.zeros((0,), dtype=np.float32)

    bldg_centroids = np.zeros((len(buildings), 2), dtype=np.float64)
    bldg_bboxes: list[tuple[float, float, float, float]] = []
    slice_cursor = 0

    for bi, b in enumerate(buildings):
        b_cx, b_cz = b["centroid_world_xz"]
        bldg_centroids[bi, 0] = b_cx
        bldg_centroids[bi, 1] = b_cz

        bx0, bz0, bx1, bz1 = float("inf"), float("inf"), float("-inf"), float("-inf")
        extruded_bases: list[float] = []
        max_h = 0.0

        for pt in b["parts"]:
            p_outer = pt["outer_xz"]
            px0, pz0, px1, pz1 = _ring_bbox(p_outer)
            bx0, bz0 = min(bx0, px0), min(bz0, pz0)
            bx1, bz1 = max(bx1, px1), max(bz1, pz1)

            s0, s1 = part_slices[slice_cursor]
            slice_cursor += 1
            sub_z = all_probe_z[s0:s1]
            tz_min = float(sub_z.min())
            tz_max = float(sub_z.max())
            tz_med = float(np.median(sub_z))

            is_zero = pt["is_ground_or_courtyard"]
            hm = pt["height_m"]

            base_y = tz_med
            if not is_zero and (base_y + hm) < (tz_max + hill_clearance):
                base_y = tz_max + hill_clearance - hm
            base_y = max(base_y, 0.05)
            skirt_bot = min(base_y - min_skirt, tz_min - min_skirt)

            pt["terrain_z_min_m"] = round(tz_min, 3)
            pt["terrain_z_median_m"] = round(tz_med, 3)
            pt["terrain_z_max_m"] = round(tz_max, 3)
            pt["base_elevation_m"] = round(base_y, 3)
            pt["foundation_bottom_y_m"] = round(skirt_bot, 3)
            pt["foundation_depth_m"] = round(base_y - skirt_bot, 3)

            if is_zero:
                stats["parts_zero_floor"] += 1
            else:
                stats["parts_extruded"] += 1
                extruded_bases.append(base_y)
                max_h = max(max_h, hm)
                if skirt_bot > tz_min - (min_skirt - 0.05):
                    stats["floating_parts"] += 1
                if base_y + hm <= tz_max + 0.01:
                    stats["buried_parts"] += 1
                if base_y <= 0.0:
                    stats["underwater_parts"] += 1

        bldg_bboxes.append((bx0 - 8.0, bz0 - 8.0, bx1 + 8.0, bz1 + 8.0))
        b["base_elevation_m"] = round(float(statistics.median(extruded_bases)) if extruded_bases else b["parts"][0]["base_elevation_m"], 3)
        b["foundation_bottom_y_m"] = round(min(pt["foundation_bottom_y_m"] for pt in b["parts"]), 3)
        b["estimated_height_m"] = round(max_h, 3)
        b["ground_floor_pois"] = []

    # 2. Match commercial POIs to buildings in O(P log B)
    poi_path = repo_root / params["world"]["vector_dir"] / "pois_comercios_osm.geojson"
    poi_feats = json.loads(poi_path.read_text(encoding="utf-8"))["features"]
    stats["pois_source"] = len(poi_feats)

    standalone_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    bldg_tree = cKDTree(bldg_centroids) if buildings else None

    for pf in poi_feats:
        pp = pf["properties"]
        keep_poi, norm_cat, osm_tag = _classify_commercial_poi(pp, p_cfg)
        if not keep_poi:
            stats["pois_filtered_out_noise_or_water"] += 1
            continue

        ue, un = float(pf["geometry"]["coordinates"][0]), float(pf["geometry"]["coordinates"][1])
        if island_mask.point_island_id_exact(ue, un) == 0:
            stats["pois_filtered_out_noise_or_water"] += 1
            continue

        wx, wz = proj.utm_to_xz(ue, un)
        wy = terrain.sample_mesh_tri_xz(wx, wz)
        poi_name = pp.get("name") or osm_tag.split(":", 1)[-1].replace("_", " ").title()
        osm_id = f"{pp.get('osm_type', 'node')}/{pp.get('osm_id', '')}"

        matched_bi: int | None = None
        matched_dist = float("inf")
        match_method = "standalone"

        if bldg_tree is not None:
            dists, idxs = bldg_tree.query([wx, wz], k=min(16, len(buildings)), distance_upper_bound=120.0)
            if np.ndim(idxs) == 0:
                idxs = [int(idxs)]
            for idx in idxs:
                if idx >= len(buildings):
                    continue
                bx0, bz0, bx1, bz1 = bldg_bboxes[idx]
                if not (bx0 <= wx <= bx1 and bz0 <= wz <= bz1):
                    continue
                b = buildings[idx]
                inside = False
                for pt in b["parts"]:
                    if point_in_polygon_xz(wx, wz, pt["outer_xz"], pt["holes_xz"]):
                        inside = True
                        break
                if not inside and point_in_polygon_xz(wx, wz, b["outer_footprint_xz"], []):
                    inside = True
                if inside:
                    matched_bi = idx
                    matched_dist = 0.0
                    match_method = "contains"
                    break

                d_edge, _, _, _ = point_to_ring_distance_and_edge(wx, wz, b["outer_footprint_xz"])
                if d_edge <= snap_max_m and d_edge < matched_dist:
                    matched_bi = idx
                    matched_dist = d_edge
                    match_method = f"snapped_{d_edge:.1f}m"

        poi_record_world = {
            "osm_id": osm_id,
            "name": poi_name,
            "category": norm_cat,
            "osm_tag": osm_tag,
            "pos_world": [round(wx, 3), round(wy, 3), round(wz, 3)],
            "match_method": match_method,
        }

        if matched_bi is not None:
            buildings[matched_bi]["ground_floor_pois"].append(poi_record_world)
            stats["pois_assigned_to_buildings"] += 1
        else:
            pcx, pcy = proj.xz_to_chunk(wx, wz)
            if island_mask.active_chunk_grid[pcy, pcx]:
                ccx, ccz = proj.chunk_center_xz(pcx, pcy)
                standalone_by_chunk[(pcx, pcy)].append(
                    {
                        **poi_record_world,
                        "pos_local": [round(wx - ccx, 3), round(wy, 3), round(wz - ccz, 3)],
                    }
                )
                stats["pois_standalone"] += 1

    # 3. Compute facade shop_access points oriented toward nearest sidewalk / walkway
    ped_tree = (
        cKDTree(np.asarray([(t["x"], t["z"]) for t in ped_access_targets], dtype=np.float64))
        if ped_access_targets
        else None
    )

    def _compute_door_access(ref_x: float, ref_z: float, b_obj: dict[str, Any]) -> dict[str, Any]:
        outer_cw = b_obj["outer_footprint_xz"]
        sw_x, sw_y, sw_z, street_n = ref_x, b_obj["base_elevation_m"], ref_z, None
        found_sw = False
        if ped_tree is not None:
            d_sw, idx_sw = ped_tree.query([ref_x, ref_z], distance_upper_bound=120.0)
            if idx_sw < len(ped_access_targets):
                tgt = ped_access_targets[int(idx_sw)]
                sw_x, sw_y, sw_z, street_n = tgt["x"], tgt["y"], tgt["z"], tgt["street"]
                found_sw = True

        if found_sw:
            _, door_xz, ea, eb = point_to_ring_distance_and_edge(sw_x, sw_z, outer_cw)
        else:
            _, door_xz, ea, eb = point_to_ring_distance_and_edge(ref_x, ref_z, outer_cw)

        dx_e = eb[0] - ea[0]
        dz_e = eb[1] - ea[1]
        el = math.hypot(dx_e, dz_e)
        if el > 1e-5:
            nx, nz = dz_e / el, -dx_e / el
        else:
            vx_f, vz_f = sw_x - door_xz[0], sw_z - door_xz[1]
            vl = math.hypot(vx_f, vz_f)
            nx, nz = (vx_f / vl, vz_f / vl) if vl > 1e-4 else (0.0, 1.0)

        if not found_sw:
            sw_x = door_xz[0] + nx * 2.5
            sw_z = door_xz[1] + nz * 2.5
            sw_y = terrain.sample_mesh_tri_xz(sw_x, sw_z) + 0.15

        door_ground_y = terrain.sample_mesh_tri_xz(door_xz[0], door_xz[1])
        door_y = round(max(b_obj["base_elevation_m"], min(sw_y, door_ground_y + 1.2)), 3)
        if door_y < door_ground_y:
            door_y = round(door_ground_y, 3)

        return {
            "door_pos_world": [round(door_xz[0], 3), door_y, round(door_xz[1], 3)],
            "door_normal_xz": [round(nx, 4), round(nz, 4)],
            "sidewalk_pos_world": [round(sw_x, 3), round(sw_y, 3), round(sw_z, 3)],
            "street_name": street_n,
            "distance_to_sidewalk_m": round(math.hypot(sw_x - door_xz[0], sw_z - door_xz[1]), 2),
        }

    # 4. Assign buildings to centroid chunks & export chunk JSON + GTAB merged binary meshes
    bldgs_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for b in buildings:
        is_comm = bool(b["ground_floor_pois"]) or (b["usage_catastro"] == "4_2_retail")
        b["is_commercial"] = is_comm
        if is_comm:
            stats["buildings_commercial_total"] += 1
        cx, cy = proj.xz_to_chunk(b["centroid_world_xz"][0], b["centroid_world_xz"][1])
        bldgs_by_chunk[(cx, cy)].append(b)

    chunk_counts_out: dict[tuple[int, int], dict[str, int]] = {}
    shop_access_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    for cx, cy in island_mask.active_chunks:
        c_bldgs = bldgs_by_chunk.get((cx, cy), [])
        c_stand = standalone_by_chunk.get((cx, cy), [])
        ccx, ccz = proj.chunk_center_xz(cx, cy)
        chunk_dir = out_dir / "chunks" / f"c_{cx:02d}_{cy:02d}"
        chunk_dir.mkdir(parents=True, exist_ok=True)

        bldgs_json: list[dict[str, Any]] = []
        chunk_parts_cnt = 0
        chunk_pois_cnt = len(c_stand)

        for b in c_bldgs:
            is_comm = b["is_commercial"]
            pois_loc = []
            b_shop_access = None
            for p in b["ground_floor_pois"]:
                pw = p["pos_world"]
                acc = _compute_door_access(pw[0], pw[2], b)
                dw = acc["door_pos_world"]
                sw_w = acc["sidewalk_pos_world"]
                acc_loc = {
                    "door_pos_local": [round(dw[0] - ccx, 3), dw[1], round(dw[2] - ccz, 3)],
                    "door_normal_xz": acc["door_normal_xz"],
                    "sidewalk_pos_local": [round(sw_w[0] - ccx, 3), sw_w[1], round(sw_w[2] - ccz, 3)],
                    "street_name": acc["street_name"],
                    "distance_to_sidewalk_m": acc["distance_to_sidewalk_m"],
                }
                if b_shop_access is None or acc_loc["distance_to_sidewalk_m"] < b_shop_access["distance_to_sidewalk_m"]:
                    b_shop_access = acc_loc

                pois_loc.append(
                    {
                        "osm_id": p["osm_id"],
                        "name": p["name"],
                        "category": p["category"],
                        "osm_tag": p["osm_tag"],
                        "pos_local": [round(pw[0] - ccx, 3), pw[1], round(pw[2] - ccz, 3)],
                        "match_method": p["match_method"],
                        "door_pos_local": acc_loc["door_pos_local"],
                        "door_normal_xz": acc_loc["door_normal_xz"],
                        "sidewalk_pos_local": acc_loc["sidewalk_pos_local"],
                    }
                )
            if b_shop_access is not None:
                stats["shop_access_computed"] += 1
                shop_access_by_chunk[(cx, cy)].append(b_shop_access)

            chunk_pois_cnt += len(pois_loc)

            parts_json: list[dict[str, Any]] = []
            for pt in b["parts"]:
                outer_loc = [(round(p[0] - ccx, 3), round(p[1] - ccz, 3)) for p in pt["outer_xz"]]
                base_y = float(pt["base_elevation_m"])
                hm = float(pt["height_m"])
                sk_bot = float(pt["foundation_bottom_y_m"])

                chunk_parts_cnt += 1
                parts_json.append(
                    {
                        "part_id": pt["part_id"],
                        "floors_raw": pt["floors_raw"],
                        "floors_cleaned": pt["floors_cleaned"],
                        "height_m": hm,
                        "is_ground_or_courtyard": pt["is_ground_or_courtyard"],
                        "terrain_z_min_m": pt["terrain_z_min_m"],
                        "terrain_z_max_m": pt["terrain_z_max_m"],
                        "base_elevation_m": base_y,
                        "foundation_bottom_y_m": sk_bot,
                        "outer_ring_local": outer_loc,
                    }
                )

            bldg_entry: dict[str, Any] = {
                "id": b["id"],
                "ref_catastro": b["ref_catastro"],
                "municipality": b["municipality"],
                "usage_catastro": b["usage_catastro"],
                "year_built": b["year_built"],
                "island_id": b["island_id"],
                "is_commercial": is_comm,
                "centroid_local_xz": [round(b["centroid_world_xz"][0] - ccx, 3), round(b["centroid_world_xz"][1] - ccz, 3)],
                "base_elevation_m": b["base_elevation_m"],
                "foundation_bottom_y_m": b["foundation_bottom_y_m"],
                "estimated_height_m": b["estimated_height_m"],
                "ground_floor_pois": pois_loc,
                "parts": parts_json,
            }
            if b_shop_access is not None:
                bldg_entry["shop_access"] = b_shop_access
            bldgs_json.append(bldg_entry)

        groups, c_holes, c_hole_fails = build_chunk_buildings_gtab_groups(c_bldgs, ccx, ccz)
        stats["parts_with_holes"] += c_holes
        stats["hole_bridge_failures"] += c_hole_fails

        bp_doc = {
            "chunk": [cx, cy],
            "chunk_center_world_xz": [ccx, ccz],
            "building_count": len(bldgs_json),
            "part_count": chunk_parts_cnt,
            "poi_count": chunk_pois_cnt,
            "buildings": bldgs_json,
            "standalone_pois": c_stand,
        }
        (chunk_dir / "buildings_and_pois.json").write_text(json.dumps(bp_doc, ensure_ascii=False), encoding="utf-8")

        has_b_mesh = any(bool(g_idx) for _, _, g_idx in groups)
        if has_b_mesh:
            stats["chunks_with_buildings"] += 1
            stats["total_mesh_vertices"] += sum(len(g_pos) for g_pos, _, _ in groups)
            _write_buildings_bin(chunk_dir / "buildings_mesh.bin", groups)

        chunk_counts_out[(cx, cy)] = {
            "buildings": len(bldgs_json),
            "parts": chunk_parts_cnt,
            "pois": chunk_pois_cnt,
            "has_buildings_mesh": has_b_mesh,
        }

    stats["chunk_counts"] = chunk_counts_out
    return shop_access_by_chunk, stats
