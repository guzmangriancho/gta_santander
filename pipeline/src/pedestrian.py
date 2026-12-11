"""Pedestrian plazas with skirts, subdivided walkways/crosswalks, connected nav_graph, and GTAP binary baking."""

from __future__ import annotations

import json
import math
import struct
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree
from shapely.geometry import Polygon

from .coords import (
    Point2D,
    Ring2D,
    WorldProjection,
    bridge_polygon_holes,
    clip_polyline3d_to_rect_xz,
    normalize_ring_winding,
    point_in_polygon_xz,
    point_to_segment_dist_and_proj,
    ring_signed_area_xz,
    triangulate_polygon_xz,
)
from .island_mask import IslandMask
from .roads import _dedup_pts_utm, _emit_flat_ribbon, _subdivide_pts_2d
from .terrain import TerrainData


def _classify_area_type(props: dict[str, Any]) -> str:
    if props.get("footway") == "sidewalk":
        return "sidewalk_area"
    if props.get("highway") == "pedestrian" or props.get("place") == "square":
        return "plaza"
    leisure = props.get("leisure")
    if leisure in ("park", "garden", "playground"):
        return str(leisure)
    if props.get("landuse") in ("grass", "village_green"):
        return "garden"
    return "pedestrian_area"


def _area_rgba(ztype: str) -> tuple[float, float, float, float]:
    if ztype in ("park", "garden"):
        return (0.34, 0.64, 0.36, 1.0)
    if ztype == "playground":
        return (0.50, 0.72, 0.44, 1.0)
    return (0.84, 0.77, 0.66, 1.0)


def _fit_plaza_plane(
    outer_utm: Sequence[Sequence[float]],
    holes_utm: Sequence[Sequence[Sequence[float]]],
    outer_xz: Ring2D,
    holes_xz: list[Ring2D],
    init_terrain: TerrainData,
    origin_x: float,
    origin_y: float,
) -> tuple[tuple[float, float, float], tuple[float, float], float]:
    """
    Fit a flat or gentle planar surface `y = a*(e - e_ref) + b*(n - n_ref) + c`
    over an urban plaza (max slope clamped <= 8%).
    """
    samples_xz: list[Point2D] = list(outer_xz)
    cx = sum(p[0] for p in outer_xz) / len(outer_xz)
    cz = sum(p[1] for p in outer_xz) / len(outer_xz)
    if point_in_polygon_xz(cx, cz, outer_xz, holes_xz):
        samples_xz.append((cx, cz))
    xs = [p[0] for p in outer_xz]
    zs = [p[1] for p in outer_xz]
    xmin, xmax = min(xs), max(xs)
    zmin, zmax = min(zs), max(zs)
    for gx in (0.25, 0.5, 0.75):
        for gz in (0.25, 0.5, 0.75):
            px = xmin + gx * (xmax - xmin)
            pz = zmin + gz * (zmax - zmin)
            if point_in_polygon_xz(px, pz, outer_xz, holes_xz):
                samples_xz.append((px, pz))

    pts_arr = np.asarray(samples_xz, dtype=np.float64)
    ys = np.asarray(init_terrain.sample_xz_batch(samples_xz), dtype=np.float64)
    e_ref = float(pts_arr[:, 0].mean()) + origin_x
    n_ref = origin_y - float(pts_arr[:, 1].mean())
    z_med = float(np.median(ys)) + 0.12

    if float(ys.max() - ys.min()) <= 1.2 or len(samples_xz) < 4:
        return (0.0, 0.0, z_med), (e_ref, n_ref), z_med

    de = (pts_arr[:, 0] + origin_x) - e_ref
    dn = (origin_y - pts_arr[:, 1]) - n_ref
    A = np.column_stack([de, dn, np.ones_like(de)])
    coeffs, _, _, _ = np.linalg.lstsq(A, ys + 0.12, rcond=None)
    a, b, c_val = float(coeffs[0]), float(coeffs[1]), float(coeffs[2])
    slope = math.hypot(a, b)
    if slope > 0.08:
        scale = 0.08 / slope
        a *= scale
        b *= scale
    return (a, b, c_val), (e_ref, n_ref), z_med


def _write_ped_bin(
    path: Path,
    pos: list[list[float]],
    nrm: list[list[float]],
    col: list[list[float]],
    idx: list[int],
) -> None:
    """Write GTAP v2 indexed binary mesh (header <4sIIII -> v2, group=1, vc, ic)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        if not pos or not idx:
            f.write(struct.pack("<4sIIII", b"GTAP", 2, 1, 0, 0))
            return
        f.write(struct.pack("<4sIIII", b"GTAP", 2, 1, len(pos), len(idx)))
        f.write(np.asarray(pos, dtype=np.float32).tobytes())
        f.write(np.asarray(nrm, dtype=np.float32).tobytes())
        f.write(np.asarray(col, dtype=np.float32).tobytes())
        f.write(np.asarray(idx, dtype=np.int32).tobytes())


@dataclass
class PedestrianPreData:
    source_features: list[dict[str, Any]]
    plazas_retained: list[dict[str, Any]]
    plaza_carve_polys: list[dict[str, Any]]
    green_area_polys_xz: list[Polygon]
    dropped_plazas: int


def prepare_pedestrian_plazas(
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    init_terrain: TerrainData,
) -> PedestrianPreData:
    """
    Phase 1 (pre-terrain): Read peatonal_osm.geojson once, filter pedestrian polygons,
    fit planar surfaces to urban plazas (<= 120 m extent), and prepare plaza carve geometries.
    """
    p_cfg = params["pedestrian"]
    veh_excl = set(p_cfg.get("vehicular_exclude_highways", []))
    peat_path = repo_root / params["world"]["vector_dir"] / "peatonal_osm.geojson"
    features = json.loads(peat_path.read_text(encoding="utf-8"))["features"]

    plazas_retained: list[dict[str, Any]] = []
    plaza_carve_polys: list[dict[str, Any]] = []
    green_area_polys_xz: list[Polygon] = []
    dropped = 0

    for feat in features:
        props = feat["properties"]
        hw_p = props.get("highway")
        fw_p = props.get("footway")
        if hw_p in veh_excl:
            continue
        # Never promote crossings or parking polygons into elevated pedestrian plazas
        if hw_p == "crossing" or fw_p == "crossing" or props.get("crossing") is not None or props.get("amenity") == "parking":
            continue
        geom = feat["geometry"]
        gtype = geom["type"]
        if gtype not in ("Polygon", "MultiPolygon"):
            continue
        if props.get("leisure") == "nature_reserve":
            continue

        osm_id = str(props.get("osm_id") or feat.get("id"))
        ztype = _classify_area_type(props)
        raw_polys = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]

        for poly in raw_polys:
            if not poly or len(poly[0]) < 3:
                continue
            outer_utm = poly[0]
            ou_arr = np.asarray(outer_utm, dtype=np.float64)[:, :2]
            cu_e, cu_n = float(ou_arr[:, 0].mean()), float(ou_arr[:, 1].mean())
            if island_mask.point_island_id_exact(cu_e, cu_n) == 0:
                dropped += 1
                continue
            ids_v = island_mask.points_island_id_exact(ou_arr)
            inside_frac = sum(1 for v in ids_v if v > 0) / max(1, len(ids_v))
            if inside_frac < 0.8 or island_mask.in_fictional_envelope(ou_arr):
                dropped += 1
                continue
            d_b, _ = island_mask.brazo_tree.query(ou_arr)
            d_s, _ = island_mask.somo_ch_tree.query(ou_arr)
            if (d_b.min() < 120.0 or d_s.min() < 120.0) and (inside_frac < 1.0):
                dropped += 1
                continue

            outer_cw = normalize_ring_winding(proj.utm_ring_to_xz(outer_utm), clockwise=True)
            if len(outer_cw) < 3 or ring_signed_area_xz(outer_cw) <= 1.0:
                continue

            cx_w = sum(p[0] for p in outer_cw) / len(outer_cw)
            cz_w = sum(p[1] for p in outer_cw) / len(outer_cw)
            cx, cy = proj.xz_to_chunk(cx_w, cz_w)
            if not island_mask.active_chunk_grid[cy, cx]:
                dropped += 1
                continue

            span_x = max(p[0] for p in outer_cw) - min(p[0] for p in outer_cw)
            span_z = max(p[1] for p in outer_cw) - min(p[1] for p in outer_cw)
            extent_m = round(max(span_x, span_z), 2)

            holes_ccw: list[Ring2D] = []
            for hr in poly[1:]:
                hc = normalize_ring_winding(proj.utm_ring_to_xz(hr), clockwise=False)
                if len(hc) >= 3 and abs(ring_signed_area_xz(hc)) > 1.0:
                    holes_ccw.append(hc)

            plane_abc = None
            ref_utm = None
            if extent_m <= 120.0:
                plane_abc, ref_utm, _ = _fit_plaza_plane(
                    outer_utm, poly[1:], outer_cw, holes_ccw, init_terrain, proj.origin_x, proj.origin_y
                )
                plaza_carve_polys.append(
                    {
                        "outer_utm": outer_utm,
                        "plane_abc": plane_abc,
                        "ref_utm": ref_utm,
                    }
                )

            if ztype in ("park", "garden", "playground"):
                sh_poly = Polygon(outer_cw, holes_ccw)
                if not sh_poly.is_valid:
                    sh_poly = shapely.make_valid(sh_poly)
                if sh_poly.area > 1.0:
                    if isinstance(sh_poly, Polygon):
                        green_area_polys_xz.append(sh_poly)
                    elif hasattr(sh_poly, "geoms"):
                        for sub_g in sh_poly.geoms:
                            if isinstance(sub_g, Polygon) and sub_g.area > 1.0:
                                green_area_polys_xz.append(sub_g)

            plazas_retained.append(
                {
                    "osm_id": osm_id,
                    "zone_type": ztype,
                    "name": props.get("name"),
                    "chunk": (cx, cy),
                    "outer_cw": outer_cw,
                    "holes_ccw": holes_ccw,
                    "extent_m": extent_m,
                    "plane_abc": plane_abc,
                    "ref_utm": ref_utm,
                }
            )

    return PedestrianPreData(
        source_features=features,
        plazas_retained=plazas_retained,
        plaza_carve_polys=plaza_carve_polys,
        green_area_polys_xz=green_area_polys_xz,
        dropped_plazas=dropped,
    )


def _eval_plane_y(px: float, pz: float, plane_abc: tuple[float, float, float], ref_utm: tuple[float, float], proj: WorldProjection) -> float:
    e, n = proj.xz_to_utm(px, pz)
    a, b, c = plane_abc
    return a * (e - ref_utm[0]) + b * (n - ref_utm[1]) + c


def export_chunked_pedestrian(
    ped_pre: PedestrianPreData,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    terrain: TerrainData,
    road_osm_ids: set[str],
    chunk_world_edges: dict[tuple[int, int], list[dict[str, Any]]],
    sidewalk_segments_world: Sequence[dict[str, Any]],
    out_dir: Path,
) -> tuple[list[dict[str, Any]], dict[str, Any], dict[str, Any]]:
    """
    Phase 2 (post-terrain):
    - Export `pedestrian_zones.json` with connected `nav_graph` (sidewalks + walkways + plazas + crosswalks).
    - Preserve pedestrian bridges separately and package ground geometry inputs for 2D boolean subtraction.
    Returns (ped_points_for_shop_access, ped_boolean_inputs, stats).
    """
    p_cfg = params["pedestrian"]
    default_w = float(p_cfg["default_walkway_width_m"])
    steps_w = float(p_cfg["steps_width_m"])
    dedup_radius = float(p_cfg["crossing_dedup_radius_m"])
    crossing_w = float(p_cfg["crossing_default_width_m"])
    plaza_skirt = float(p_cfg.get("plaza_skirt_depth_m", 0.65))
    dup_sw_m = float(p_cfg.get("duplicate_sidewalk_filter_m", 3.0))
    veh_excl = set(p_cfg.get("vehicular_exclude_highways", []))
    sub_step = float(params["roads"].get("subdivide_step_m", 7.5))

    # Build fast cKDTree of procedural sidewalk points to avoid overlapping duplicate OSM footway=sidewalk
    sw_sample_pts: list[tuple[float, float]] = []
    ped_access_targets: list[dict[str, Any]] = []  # World XZ+Y targets for shop_access matching
    chunk_proc_sidewalks: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    for sw in sidewalk_segments_world:
        pts_w3d = sw["pts_world"]
        for k_p in range(len(pts_w3d) - 1):
            ax, ay, az = pts_w3d[k_p]
            bx, by, bz = pts_w3d[k_p + 1]
            sw_sample_pts.append((ax, az))
            sw_sample_pts.append((0.5 * (ax + bx), 0.5 * (az + bz)))
            ped_access_targets.append({"x": ax, "y": ay, "z": az, "street": sw["name"]})
            ped_access_targets.append({"x": 0.5 * (ax + bx), "y": 0.5 * (ay + by), "z": 0.5 * (az + bz), "street": sw["name"]})
        if pts_w3d:
            lx, ly, lz = pts_w3d[-1]
            sw_sample_pts.append((lx, lz))
            ped_access_targets.append({"x": lx, "y": ly, "z": lz, "street": sw["name"]})

        xs = [p[0] for p in pts_w3d]
        zs = [p[2] for p in pts_w3d]
        cx0, cy0 = proj.xz_to_chunk(min(xs), max(zs))
        cx1, cy1 = proj.xz_to_chunk(max(xs), min(zs))
        for cy in range(min(cy0, cy1), max(cy0, cy1) + 1):
            for cx in range(min(cx0, cx1), max(cx0, cx1) + 1):
                if not island_mask.active_chunk_grid[cy, cx]:
                    continue
                cxmin, czmin, cxmax, czmax = proj.chunk_bounds_xz(cx, cy)
                for rpts in clip_polyline3d_to_rect_xz(pts_w3d, cxmin, czmin, cxmax, czmax):
                    if len(rpts) >= 2:
                        chunk_proc_sidewalks[(cx, cy)].append(
                            {
                                "kind": "procedural_sidewalk" if sw["side"] != "shared" else "living_street",
                                "name": sw["name"],
                                "width_m": sw["width_m"],
                                "pts_world": rpts,
                            }
                        )

    proc_sw_tree = cKDTree(np.asarray(sw_sample_pts, dtype=np.float64)) if sw_sample_pts else None

    chunk_walkways: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    chunk_areas: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    chunk_elevators: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    raw_crossings: list[dict[str, Any]] = []
    ground_walkways_world: list[dict[str, Any]] = []
    bridge_walkways_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    stats = {
        "source_features": len(ped_pre.source_features),
        "dedup_road_overlaps": 0,
        "dropped_vehicular_leaks": 0,
        "dropped_duplicate_sidewalks": 0,
        "dropped_outside_islands": ped_pre.dropped_plazas,
        "walkways_clipped_runs": 0,
        "areas_retained": 0,
        "plazas_flat_with_skirt": 0,
        "crossings_deduplicated": 0,
        "elevators_retained": 0,
    }

    # 1. Process Points & Walkways from peatonal_osm
    for feat in ped_pre.source_features:
        props = feat["properties"]
        osm_id = str(props.get("osm_id") or feat.get("id"))
        hw = props.get("highway")
        fw = props.get("footway")
        geom = feat["geometry"]
        gtype = geom["type"]

        if osm_id in road_osm_ids:
            stats["dedup_road_overlaps"] += 1
            continue
        if gtype != "Point" and (hw in veh_excl or props.get("amenity") == "parking"):
            stats["dropped_vehicular_leaks"] += 1
            continue

        if gtype == "Point":
            ux, uy = float(geom["coordinates"][0]), float(geom["coordinates"][1])
            if island_mask.point_island_id_exact(ux, uy) == 0:
                stats["dropped_outside_islands"] += 1
                continue
            wx, wz = proj.utm_to_xz(ux, uy)
            wy = terrain.sample_mesh_tri_xz(wx, wz)
            cx, cy = proj.xz_to_chunk(wx, wz)
            if not island_mask.active_chunk_grid[cy, cx]:
                stats["dropped_outside_islands"] += 1
                continue
            if hw == "elevator":
                ccx, ccz = proj.chunk_center_xz(cx, cy)
                chunk_elevators[(cx, cy)].append(
                    {
                        "osm_id": osm_id,
                        "name": props.get("name"),
                        "pos_local": [round(wx - ccx, 3), round(wy, 3), round(wz - ccz, 3)],
                    }
                )
                stats["elevators_retained"] += 1
            elif hw == "crossing":
                raw_crossings.append(
                    {
                        "osm_id": osm_id,
                        "wx": wx,
                        "wy": wy,
                        "wz": wz,
                        "control": props.get("crossing") or "uncontrolled",
                        "markings": props.get("crossing:markings") or "yes",
                    }
                )
            continue

        if gtype in ("LineString", "MultiLineString"):
            lines = [geom["coordinates"]] if gtype == "LineString" else geom["coordinates"]
            is_crossing_way = (
                fw == "crossing"
                or hw == "crossing"
                or props.get("crossing") is not None
            )
            if is_crossing_way:
                for line in lines:
                    if len(line) < 2:
                        continue
                    mx_u = sum(c[0] for c in line) / len(line)
                    my_u = sum(c[1] for c in line) / len(line)
                    if island_mask.point_island_id_exact(mx_u, my_u) == 0:
                        stats["dropped_outside_islands"] += 1
                        continue
                    wx, wz = proj.utm_to_xz(mx_u, my_u)
                    wy = terrain.sample_mesh_tri_xz(wx, wz)
                    raw_crossings.append(
                        {
                            "osm_id": osm_id,
                            "wx": wx,
                            "wy": wy,
                            "wz": wz,
                            "control": props.get("crossing") or "uncontrolled",
                            "markings": props.get("crossing:markings") or "zebra",
                        }
                    )
                continue

            kind = "steps" if hw == "steps" else ("sidewalk" if fw == "sidewalk" else (hw or "footway"))
            width_m = steps_w if kind == "steps" else default_w
            is_bridge = props.get("bridge") == "yes"
            is_tunnel = props.get("tunnel") == "yes"

            kept_line = False
            for line in lines:
                runs = island_mask.clip_polyline_to_islands(line, sample_step_m=4.0)
                for _, pts_utm in runs:
                    pts_clean = _dedup_pts_utm(pts_utm, min_d=0.1)
                    if len(pts_clean) < 2:
                        continue
                    pts_w2d_raw = [proj.utm_to_xz(e, n) for e, n in pts_clean]
                    pts_w2d, _ = _subdivide_pts_2d(pts_w2d_raw, max_step=sub_step)

                    if not is_bridge and not is_tunnel:
                        ground_walkways_world.append(
                            {
                                "kind": kind,
                                "width_m": width_m,
                                "pts_w2d": list(pts_w2d),
                            }
                        )

                    # Deduplicate OSM `footway=sidewalk` for logical nav_graph (2D boolean uses all ground walkways above)
                    if kind == "sidewalk" and proc_sw_tree is not None and not is_bridge:
                        d_sw, _ = proc_sw_tree.query(np.asarray(pts_w2d, dtype=np.float64))
                        if float((d_sw <= dup_sw_m).mean()) >= 0.75:
                            stats["dropped_duplicate_sidewalks"] += 1
                            kept_line = True
                            continue

                    kept_line = True
                    # Guarantee exact terrain triangle clearance across width and segment midpoints
                    probe_pts: list[tuple[float, float]] = []
                    probe_owner: list[int] = []
                    hw_w = 0.5 * width_m
                    for i, (px, pz) in enumerate(pts_w2d):
                        probe_pts.append((px, pz))
                        probe_owner.append(i)
                        ip = max(0, i - 1)
                        inxt = min(len(pts_w2d) - 1, i + 1)
                        dx, dz = pts_w2d[inxt][0] - pts_w2d[ip][0], pts_w2d[inxt][1] - pts_w2d[ip][1]
                        dl = math.hypot(dx, dz)
                        lx, lz = (dz / dl * hw_w, -dx / dl * hw_w) if dl > 1e-4 else (0.0, -hw_w)
                        probe_pts.append((px + lx, pz + lz))
                        probe_owner.append(i)
                        probe_pts.append((px - lx, pz - lz))
                        probe_owner.append(i)
                        if i < len(pts_w2d) - 1:
                            mx = 0.5 * (px + pts_w2d[i + 1][0])
                            mz = 0.5 * (pz + pts_w2d[i + 1][1])
                            probe_pts.append((mx, mz))
                            probe_owner.append(i)
                            probe_pts.append((mx, mz))
                            probe_owner.append(i + 1)

                    tri_z = terrain.sample_mesh_tri_xz_batch(probe_pts)
                    y_floor = np.full(len(pts_w2d), -1e9, dtype=np.float64)
                    for st_i, tz in zip(probe_owner, tri_z):
                        if float(tz) > y_floor[st_i]:
                            y_floor[st_i] = float(tz)
                    y_floor += 0.08
                    if is_bridge and len(y_floor) >= 2:
                        w_arc = np.sin(np.linspace(0.0, math.pi, len(y_floor)))
                        y_fin = y_floor + 0.15 + 4.2 * w_arc
                    elif len(y_floor) >= 3:
                        y_smooth = gaussian_filter1d(y_floor.astype(np.float64), sigma=1.0, mode="nearest")
                        y_fin = np.maximum(y_smooth, y_floor)
                    else:
                        y_fin = y_floor

                    pts_w = [[round(px, 3), round(float(py), 3), round(pz, 3)] for (px, pz), py in zip(pts_w2d, y_fin)]
                    for p in pts_w:
                        ped_access_targets.append({"x": p[0], "y": p[1], "z": p[2], "street": props.get("name")})

                    xs_w = [p[0] for p in pts_w]
                    zs_w = [p[2] for p in pts_w]
                    cx0, cy0 = proj.xz_to_chunk(min(xs_w), max(zs_w))
                    cx1, cy1 = proj.xz_to_chunk(max(xs_w), min(zs_w))
                    for cy in range(min(cy0, cy1), max(cy0, cy1) + 1):
                        for cx in range(min(cx0, cx1), max(cx0, cx1) + 1):
                            if not island_mask.active_chunk_grid[cy, cx]:
                                continue
                            cxmin, czmin, cxmax, czmax = proj.chunk_bounds_xz(cx, cy)
                            c_runs = clip_polyline3d_to_rect_xz(pts_w, cxmin, czmin, cxmax, czmax)
                            ccx, ccz = proj.chunk_center_xz(cx, cy)
                            for rpts in c_runs:
                                if len(rpts) < 2:
                                    continue
                                r_loc = [[round(p[0] - ccx, 3), round(p[1], 3), round(p[2] - ccz, 3)] for p in rpts]
                                chunk_walkways[(cx, cy)].append(
                                    {
                                        "osm_id": osm_id,
                                        "kind": kind,
                                        "name": props.get("name"),
                                        "surface": props.get("surface"),
                                        "width_m": width_m,
                                        "is_bridge": is_bridge,
                                        "is_tunnel": is_tunnel,
                                        "pts_world": rpts,
                                        "points_local": r_loc,
                                    }
                                )
                                if is_bridge:
                                    bridge_walkways_by_chunk[(cx, cy)].append(
                                        {"kind": kind, "width_m": width_m, "points_local": r_loc}
                                    )
                                stats["walkways_clipped_runs"] += 1
            if not kept_line:
                stats["dropped_outside_islands"] += 1

    # 2. Finalize Plazas against carved terrain (zero penetration + vertical perimeter skirts!)
    for pz_rec in ped_pre.plazas_retained:
        cx, cy = pz_rec["chunk"]
        ccx, ccz = proj.chunk_center_xz(cx, cy)
        outer_cw: Ring2D = pz_rec["outer_cw"]
        holes_ccw: list[Ring2D] = pz_rec["holes_ccw"]
        extent_m = pz_rec["extent_m"]
        outer_loc = [[round(p[0] - ccx, 3), round(p[1] - ccz, 3)] for p in outer_cw]

        if extent_m <= 120.0 and pz_rec["plane_abc"] is not None:
            bridged, _ = bridge_polygon_holes(outer_cw, holes_ccw)
            tri_idx = triangulate_polygon_xz(bridged)
            p_abc = pz_rec["plane_abc"]
            ref_u = pz_rec["ref_utm"]

            # Sample terrain across polygon vertices & interior grid to guarantee plane sits >= tri_z + 0.08m
            check_pts: list[Point2D] = list(bridged)
            xs = [p[0] for p in outer_cw]
            zs = [p[1] for p in outer_cw]
            xmin, xmax = min(xs), max(xs)
            zmin, zmax = min(zs), max(zs)
            for gx in (0.2, 0.4, 0.6, 0.8):
                for gz in (0.2, 0.4, 0.6, 0.8):
                    px_s = xmin + gx * (xmax - xmin)
                    pz_s = zmin + gz * (zmax - zmin)
                    if point_in_polygon_xz(px_s, pz_s, outer_cw, holes_ccw):
                        check_pts.append((px_s, pz_s))

            tri_zs = terrain.sample_mesh_tri_xz_batch(check_pts)
            plane_ys = np.array([_eval_plane_y(pt[0], pt[1], p_abc, ref_u, proj) for pt in check_pts], dtype=np.float32)
            req_lift = float(np.max((tri_zs + 0.08) - plane_ys))
            lift = max(0.0, req_lift)
            p_abc_final = (p_abc[0], p_abc[1], p_abc[2] + lift)

            bridged_y = [round(_eval_plane_y(p[0], p[1], p_abc_final, ref_u, proj), 3) for p in bridged]
            outer_y = [round(_eval_plane_y(p[0], p[1], p_abc_final, ref_u, proj), 3) for p in outer_cw]
            holes_y = [[round(_eval_plane_y(p[0], p[1], p_abc_final, ref_u, proj), 3) for p in h] for h in holes_ccw]
            holes_loc = [[[round(p[0] - ccx, 3), round(p[1] - ccz, 3)] for p in h] for h in holes_ccw]
            skirt_floor = round(float(tri_zs.min()) - plaza_skirt, 3)

            bridged_loc = [[round(p[0] - ccx, 3), round(p[1] - ccz, 3)] for p in bridged]

            # Add perimeter entrance samples to ped_access_targets
            for (px, pz), py in zip(outer_cw, outer_y):
                ped_access_targets.append({"x": px, "y": py, "z": pz, "street": pz_rec["name"]})

            chunk_areas[(cx, cy)].append(
                {
                    "osm_id": pz_rec["osm_id"],
                    "zone_type": pz_rec["zone_type"],
                    "name": pz_rec["name"],
                    "outer_ring_local": outer_loc,
                    "outer_ring_y": outer_y,
                    "holes_local": holes_loc,
                    "holes_y": holes_y,
                    "bridged_ring_local": bridged_loc,
                    "bridged_ring_y": bridged_y,
                    "triangle_indices": tri_idx,
                    "skirt_bottom_y_m": skirt_floor,
                    "extent_m": extent_m,
                }
            )
            stats["plazas_flat_with_skirt"] += 1
        else:
            outer_y = [round(float(y) + 0.14, 3) for y in terrain.sample_mesh_tri_xz_batch(outer_cw)]
            chunk_areas[(cx, cy)].append(
                {
                    "osm_id": pz_rec["osm_id"],
                    "zone_type": pz_rec["zone_type"],
                    "name": pz_rec["name"],
                    "outer_ring_local": outer_loc,
                    "outer_ring_y": outer_y,
                    "holes_local": [],
                    "holes_y": [],
                    "bridged_ring_local": [],
                    "bridged_ring_y": [],
                    "triangle_indices": [],
                    "skirt_bottom_y_m": round(min(outer_y) - 0.50, 3),
                    "extent_m": extent_m,
                }
            )
        stats["areas_retained"] += 1

    # 3. Deduplicate & snap Crossings -> parallel zebra stripes + pedestrian bridge link endpoints
    crossings_by_bucket: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    dedup_crossings: list[dict[str, Any]] = []
    r2 = dedup_radius * dedup_radius
    cell = max(dedup_radius, 1.0)
    for rc in raw_crossings:
        bx = int(math.floor(rc["wx"] / cell))
        bz = int(math.floor(rc["wz"] / cell))
        dup = False
        for ox in (-1, 0, 1):
            for oz in (-1, 0, 1):
                for prev in crossings_by_bucket.get((bx + ox, bz + oz), ()):
                    if (prev["wx"] - rc["wx"]) ** 2 + (prev["wz"] - rc["wz"]) ** 2 <= r2:
                        dup = True
                        break
                if dup:
                    break
            if dup:
                break
        if not dup:
            crossings_by_bucket[(bx, bz)].append(rc)
            dedup_crossings.append(rc)

    seg_mids: list[tuple[float, float]] = []
    seg_meta: list[tuple[float, float, float, float, float, float, dict[str, Any]]] = []
    for edges_c in chunk_world_edges.values():
        for edge in edges_c:
            if edge.get("structure") == "tunnel":
                continue
            pts = edge["pts_world"]
            for i in range(len(pts) - 1):
                ax, ay, az = pts[i]
                bx_p, by_p, bz_p = pts[i + 1]
                seg_mids.append((0.5 * (ax + bx_p), 0.5 * (az + bz_p)))
                seg_meta.append((ax, ay, az, bx_p, by_p, bz_p, edge))
    seg_tree = cKDTree(np.asarray(seg_mids, dtype=np.float64)) if seg_mids else None

    chunk_crossings: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    for rc in dedup_crossings:
        wx, wy, wz = rc["wx"], rc["wy"], rc["wz"]
        cx, cy = proj.xz_to_chunk(wx, wz)
        if not island_mask.active_chunk_grid[cy, cx]:
            continue
        ccx, ccz = proj.chunk_center_xz(cx, cy)

        best_dist = float("inf")
        best_edge = None
        best_tan = (1.0, 0.0)
        best_proj = (wx, wz)
        best_y = wy

        if seg_tree is not None:
            k_q = min(12, len(seg_meta))
            _, cand_idxs = seg_tree.query([wx, wz], k=k_q, distance_upper_bound=28.0)
            if np.ndim(cand_idxs) == 0:
                cand_idxs = [int(cand_idxs)]
            for sidx in cand_idxs:
                if sidx >= len(seg_meta):
                    continue
                ax, ay, az, bx_p, by_p, bz_p, edge = seg_meta[int(sidx)]
                dist, px_p, pz_p, t_p = point_to_segment_dist_and_proj(wx, wz, ax, az, bx_p, bz_p)
                if dist < best_dist:
                    best_dist = dist
                    best_edge = edge
                    best_proj = (px_p, pz_p)
                    best_y = ay + t_p * (by_p - ay)
                    dx, dz = bx_p - ax, bz_p - az
                    dl = math.hypot(dx, dz)
                    if dl > 1e-5:
                        best_tan = (dx / dl, dz / dl)

        lx = (best_proj[0] if best_dist <= 12.0 else wx) - ccx
        lz = (best_proj[1] if best_dist <= 12.0 else wz) - ccz
        cy_road = best_y if best_dist <= 12.0 else wy
        tx, tz = best_tan
        # Left normal perpendicular to road tangent
        px_v, pz_v = tz, -tx
        stripe_span = max(crossing_w, float(best_edge["width_m"]) if best_edge and best_dist <= 12.0 else crossing_w)
        hl = 0.5 * stripe_span
        hw = 1.25
        quad_loc = [
            [round(lx - tx * hw - px_v * hl, 3), round(lz - tz * hw - pz_v * hl, 3)],
            [round(lx + tx * hw - px_v * hl, 3), round(lz + tz * hw - pz_v * hl, 3)],
            [round(lx + tx * hw + px_v * hl, 3), round(lz + tz * hw + pz_v * hl, 3)],
            [round(lx - tx * hw + px_v * hl, 3), round(lz - tz * hw + pz_v * hl, 3)],
        ]
        # Build individual zebra bar quads across `stripe_span`
        zebra_bars_local: list[list[list[float]]] = []
        bar_w = 0.48
        bar_step = 0.96
        n_bars = max(2, int(stripe_span / bar_step))
        start_s = -0.5 * ((n_bars - 1) * bar_step)
        for bi in range(n_bars):
            off = start_s + bi * bar_step
            b0 = off - 0.5 * bar_w
            b1 = off + 0.5 * bar_w
            zebra_bars_local.append(
                [
                    [round(lx - tx * hw + px_v * b0, 3), round(lz - tz * hw + pz_v * b0, 3)],
                    [round(lx + tx * hw + px_v * b0, 3), round(lz + tz * hw + pz_v * b0, 3)],
                    [round(lx + tx * hw + px_v * b1, 3), round(lz + tz * hw + pz_v * b1, 3)],
                    [round(lx - tx * hw + px_v * b1, 3), round(lz - tz * hw + pz_v * b1, 3)],
                ]
            )

        zebra_bars_world: list[list[list[float]]] = [
            [[round(ccx + p[0], 3), round(ccz + p[1], 3)] for p in bar]
            for bar in zebra_bars_local
        ]

        end_a_loc = [round(lx - px_v * (hl + 0.8), 3), round(cy_road + 0.15, 3), round(lz - pz_v * (hl + 0.8), 3)]
        end_b_loc = [round(lx + px_v * (hl + 0.8), 3), round(cy_road + 0.15, 3), round(lz + pz_v * (hl + 0.8), 3)]

        chunk_crossings[(cx, cy)].append(
            {
                "osm_id": rc["osm_id"],
                "pos_local": [round(lx, 3), round(cy_road, 3), round(lz, 3)],
                "center_world_xz": [round(ccx + lx, 3), round(ccz + lz, 3)],
                "road_osm_id": best_edge["osm_id"] if (best_edge and best_dist <= 12.0) else None,
                "road_name": best_edge["name"] if (best_edge and best_dist <= 12.0) else None,
                "road_width_m": round(stripe_span, 2),
                "control": rc["control"],
                "markings": rc["markings"],
                "polygon_local": quad_loc,
                "zebra_bars_local": zebra_bars_local,
                "zebra_bars_world": zebra_bars_world,
                "end_a_local": end_a_loc,
                "end_b_local": end_b_loc,
            }
        )
        stats["crossings_deduplicated"] += 1

    # 4. Build connected nav_graph + export pedestrian_zones.json (meshes baked via urban_boolean.py)
    total_nav_nodes = 0
    total_nav_edges = 0
    crossings_by_chunk_world: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    for cx, cy in island_mask.active_chunks:
        areas = chunk_areas.get((cx, cy), [])
        walkways = chunk_walkways.get((cx, cy), [])
        proc_sws = chunk_proc_sidewalks.get((cx, cy), [])
        crossings = chunk_crossings.get((cx, cy), [])
        elevators = chunk_elevators.get((cx, cy), [])
        ccx, ccz = proj.chunk_center_xz(cx, cy)
        chunk_dir = out_dir / "chunks" / f"c_{cx:02d}_{cy:02d}"
        chunk_dir.mkdir(parents=True, exist_ok=True)

        for cr in crossings:
            crossings_by_chunk_world[(cx, cy)].append(
                {
                    "cx": cr["center_world_xz"][0],
                    "cz": cr["center_world_xz"][1],
                    "road_width_m": cr["road_width_m"],
                    "zebra_bars_world": cr["zebra_bars_world"],
                }
            )

        # Connected Pedestrian NavGraph inside chunk (snaps endpoints within 1.2m via grid bucket)
        nav_nodes: list[dict[str, Any]] = []
        nav_buckets: dict[tuple[int, int], list[int]] = defaultdict(list)
        nav_edges: list[dict[str, Any]] = []

        def get_nav_node(p_loc: Sequence[float]) -> int:
            px, py, pz = float(p_loc[0]), float(p_loc[1]), float(p_loc[2])
            bx, bz = int(math.floor(px / 1.2)), int(math.floor(pz / 1.2))
            for ox in (-1, 0, 1):
                for oz in (-1, 0, 1):
                    for cand_id in nav_buckets.get((bx + ox, bz + oz), ()):
                        cp = nav_nodes[cand_id]["pos_local"]
                        if (cp[0] - px) ** 2 + (cp[2] - pz) ** 2 <= 1.44 and abs(cp[1] - py) <= 2.0:
                            return cand_id
            nid = len(nav_nodes)
            on_border = abs(abs(px) - 250.0) <= 0.35 or abs(abs(pz) - 250.0) <= 0.35
            nav_nodes.append({"id": nid, "pos_local": [round(px, 3), round(py, 3), round(pz, 3)], "is_chunk_border": on_border})
            nav_buckets[(bx, bz)].append(nid)
            return nid

        def add_nav_polyline(pts_l: Sequence[Sequence[float]], kind_n: str, width_n: float, name_n: str | None) -> None:
            if len(pts_l) < 2:
                return
            u = get_nav_node(pts_l[0])
            v = get_nav_node(pts_l[-1])
            length = sum(
                math.hypot(pts_l[j + 1][0] - pts_l[j][0], pts_l[j + 1][2] - pts_l[j][2])
                for j in range(len(pts_l) - 1)
            )
            if length < 0.1:
                return
            nav_edges.append(
                {
                    "id": len(nav_edges),
                    "from_node": u,
                    "to_node": v,
                    "kind": kind_n,
                    "width_m": round(width_n, 2),
                    "name": name_n,
                    "length_m": round(length, 2),
                    "points_local": [list(p) for p in pts_l],
                }
            )

        for psw in proc_sws:
            pts_l = [[round(p[0] - ccx, 3), round(p[1], 3), round(p[2] - ccz, 3)] for p in psw["pts_world"]]
            add_nav_polyline(pts_l, psw["kind"], psw["width_m"], psw["name"])
        for wk in walkways:
            add_nav_polyline(wk["points_local"], wk["kind"], wk["width_m"], wk["name"])
        for cr in crossings:
            add_nav_polyline([cr["end_a_local"], cr["pos_local"], cr["end_b_local"]], "crosswalk", crossing_w, cr["road_name"])
        for ar in areas:
            if ar["extent_m"] <= 120.0 and len(ar["outer_ring_local"]) >= 3:
                cx_a = sum(p[0] for p in ar["outer_ring_local"]) / len(ar["outer_ring_local"])
                cz_a = sum(p[1] for p in ar["outer_ring_local"]) / len(ar["outer_ring_local"])
                cy_a = sum(ar["outer_ring_y"]) / len(ar["outer_ring_y"])
                center_p = [round(cx_a, 3), round(cy_a, 3), round(cz_a, 3)]
                for ep, ey in zip(ar["outer_ring_local"][:: max(1, len(ar["outer_ring_local"]) // 4)], ar["outer_ring_y"][:: max(1, len(ar["outer_ring_y"]) // 4)]):
                    add_nav_polyline([[ep[0], ey, ep[1]], center_p], "plaza_walk", 3.0, ar["name"])

        total_nav_nodes += len(nav_nodes)
        total_nav_edges += len(nav_edges)

        # Strip temporary/internal arrays before saving JSON
        wk_json = [{k: v for k, v in wk.items() if k != "pts_world"} for wk in walkways]
        ar_json = [
            {k: v for k, v in ar.items() if k not in ("bridged_ring_local", "bridged_ring_y", "triangle_indices")}
            for ar in areas
        ]
        cr_json = [
            {k: v for k, v in cr.items() if k not in ("zebra_bars_local", "zebra_bars_world", "center_world_xz")}
            for cr in crossings
        ]

        ped_doc = {
            "chunk": [cx, cy],
            "chunk_center_world_xz": [ccx, ccz],
            "area_count": len(ar_json),
            "walkway_count": len(wk_json),
            "crossing_count": len(cr_json),
            "elevator_count": len(elevators),
            "areas": ar_json,
            "walkways": wk_json,
            "crossings": cr_json,
            "elevators": elevators,
            "nav_graph": {
                "node_count": len(nav_nodes),
                "edge_count": len(nav_edges),
                "nodes": nav_nodes,
                "edges": nav_edges,
            },
        }
        (chunk_dir / "pedestrian_zones.json").write_text(json.dumps(ped_doc, ensure_ascii=False), encoding="utf-8")

    plaza_polys_world = [
        {
            "zone_type": r["zone_type"],
            "outer_cw": r["outer_cw"],
            "holes_ccw": r["holes_ccw"],
            "extent_m": r["extent_m"],
        }
        for r in ped_pre.plazas_retained
        if r["extent_m"] <= 120.0
    ]
    ped_boolean_inputs = {
        "ground_walkways_world": ground_walkways_world,
        "bridge_walkways_by_chunk": bridge_walkways_by_chunk,
        "plaza_polys_world": plaza_polys_world,
        "crossings_by_chunk": crossings_by_chunk_world,
        "green_area_polys_xz": ped_pre.green_area_polys_xz,
    }
    stats["nav_graph_nodes_total"] = total_nav_nodes
    stats["nav_graph_edges_total"] = total_nav_edges
    return ped_access_targets, ped_boolean_inputs, stats
