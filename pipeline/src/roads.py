"""Global topological road network, terrain-clearance assurance, overlap-free junctions, sidewalks, lane_graph, and GTAR v3."""

from __future__ import annotations

import json
import math
import struct
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

import numpy as np
import shapely
from scipy.ndimage import gaussian_filter1d, maximum_filter1d
from shapely.geometry import GeometryCollection, LineString, MultiLineString, MultiPolygon, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.ops import linemerge
from shapely.strtree import STRtree

from .coords import (
    Point2D,
    WorldProjection,
    clip_polyline3d_to_rect_xz,
    normalize_ring_winding,
    ring_signed_area_xz,
)
from .island_mask import IslandMask
from .terminal_roads import load_road_terminals, trim_road_source
from .terrain import TerrainData
try:
    from ..tunnels.portal_grade import tunnel_profiles
except ImportError:  # run_pipeline.py run as a standalone script
    from tunnels.portal_grade import tunnel_profiles


def _parse_int(val: Any) -> int | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(round(val))
    s = str(val).strip()
    if not s:
        return None
    digits = ""
    sign = ""
    for ch in s:
        if ch in "+-" and not digits and not sign:
            sign = ch
        elif ch.isdigit():
            digits += ch
        elif digits:
            break
    return int(sign + digits) if digits else None


def _parse_float(val: Any) -> float | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", ".")
    out = ""
    for ch in s:
        if ch.isdigit() or ch == ".":
            out += ch
        elif out:
            break
    try:
        return float(out) if out else None
    except ValueError:
        return None


def _sidewalk_hint(props: dict[str, Any]) -> dict[str, str]:
    sw = props.get("sidewalk")
    sw_both = props.get("sidewalk:both")
    sw_l = props.get("sidewalk:left")
    sw_r = props.get("sidewalk:right")

    left = right = "unknown"
    if sw == "both" or sw_both == "yes":
        left = right = "yes"
    elif sw_both == "separate" or sw == "separate":
        left = right = "separate"
    elif sw == "left":
        left, right = "yes", "none"
    elif sw == "right":
        left, right = "none", "yes"
    elif sw == "no":
        left = right = "none"

    if sw_l:
        left = "none" if sw_l == "no" else str(sw_l)
    if sw_r:
        right = "none" if sw_r == "no" else str(sw_r)
    return {"left": left, "right": right}


def _dedup_pts_utm(pts: Sequence[tuple[float, float]], min_d: float = 0.05) -> list[tuple[float, float]]:
    out: list[tuple[float, float]] = []
    md2 = min_d * min_d
    for x, y in pts:
        fx, fy = float(x), float(y)
        if not out:
            out.append((fx, fy))
        else:
            dx = fx - out[-1][0]
            dy = fy - out[-1][1]
            if dx * dx + dy * dy >= md2:
                out.append((fx, fy))
    return out


def _subdivide_pts_2d(pts: Sequence[Point2D], max_step: float = 6.0) -> tuple[list[Point2D], list[float]]:
    """Subdivide a 2D polyline so no segment exceeds `max_step` meters; return (pts, cumulative_arc_s)."""
    out: list[Point2D] = [pts[0]]
    arc: list[float] = [0.0]
    total = 0.0
    for i in range(len(pts) - 1):
        ax, az = pts[i]
        bx, bz = pts[i + 1]
        d = math.hypot(bx - ax, bz - az)
        if d < 1e-4:
            continue
        steps = max(1, int(math.ceil(d / max_step)))
        for s in range(1, steps + 1):
            t = s / steps
            px = ax + t * (bx - ax)
            pz = az + t * (bz - az)
            seg_d = math.hypot(px - out[-1][0], pz - out[-1][1])
            if seg_d >= 1e-4:
                total += seg_d
                out.append((px, pz))
                arc.append(total)
    return out, arc


def _extract_subpolyline_3d(pts_3d: Sequence[list[float]], s_arr: Sequence[float], s0: float, s1: float) -> list[list[float]]:
    """Slice a 3D polyline by arc-length range [s0, s1] with exact linear interpolation at ends."""
    if s1 <= s0 + 0.05 or len(pts_3d) < 2:
        return []

    def interp_at(target_s: float) -> list[float]:
        if target_s <= s_arr[0]:
            return list(pts_3d[0])
        if target_s >= s_arr[-1]:
            return list(pts_3d[-1])
        for i in range(len(s_arr) - 1):
            if s_arr[i] <= target_s <= s_arr[i + 1]:
                denom = max(s_arr[i + 1] - s_arr[i], 1e-6)
                t = (target_s - s_arr[i]) / denom
                a = pts_3d[i]
                b = pts_3d[i + 1]
                return [
                    a[0] + t * (b[0] - a[0]),
                    a[1] + t * (b[1] - a[1]),
                    a[2] + t * (b[2] - a[2]),
                ]
        return list(pts_3d[-1])

    out = [interp_at(s0)]
    for pt, sv in zip(pts_3d, s_arr):
        if s0 + 0.05 < sv < s1 - 0.05:
            out.append(list(pt))
    p_end = interp_at(s1)
    if math.hypot(p_end[0] - out[-1][0], p_end[2] - out[-1][2]) >= 0.03:
        out.append(p_end)
    return out if len(out) >= 2 else []


def _lift_clipped_run(
    run_w: list[list[float]],
    terrain: TerrainData,
    structure: str,
    clearance_m: float = 0.06,
) -> list[list[float]]:
    """Ensure chunk-border clipped polyline vertices clear terrain triangles."""
    if structure == "tunnel" or not run_w:
        return run_w
    tzs = terrain.sample_mesh_tri_xz_batch([(p[0], p[2]) for p in run_w])
    return [
        [p[0], round(max(float(p[1]), float(tz) + clearance_m), 3), p[2]]
        for p, tz in zip(run_w, tzs)
    ]


def _asphalt_rgba(hw: str, tier: str, structure: str) -> tuple[float, float, float, float]:
    if structure == "tunnel":
        return (0.28, 0.24, 0.34, 1.0)
    if hw == "track":
        return (0.42, 0.36, 0.28, 1.0)
    if tier == "major":
        return (0.20, 0.21, 0.24, 1.0)
    if hw == "living_street":
        return (0.35, 0.36, 0.39, 1.0)
    return (0.26, 0.27, 0.30, 1.0)


@dataclass
class GlobalRoadNetwork:
    global_nodes: list[dict[str, Any]]
    global_edges: list[dict[str, Any]]
    aeroway_features: list[dict[str, Any]]
    included_osm_ids: set[str]
    pre_stats: dict[str, Any]
    carve_corridors: list[dict[str, Any]]
    parking_apron_polys: list[Polygon]
    sidewalk_strip_masks: list[Polygon]
    median_fill_polys: list[Polygon]
    median_fill_is_major: list[bool]
    median_divider_lines: list[LineString]
    median_dashed_lines: list[LineString]


def _extract_polygons_simple(geom: BaseGeometry | None, min_area: float = 1.0) -> list[Polygon]:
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


def _fill_small_holes(poly: Polygon, max_hole_area: float) -> BaseGeometry:
    if not poly.interiors or max_hole_area <= 0.0:
        return poly
    kept_holes = [h for h in poly.interiors if Polygon(h).area > max_hole_area]
    if len(kept_holes) == len(poly.interiors):
        return poly
    out = Polygon(poly.exterior, kept_holes)
    return out if out.is_valid else shapely.make_valid(out)


def _subtract_polys_with_tree(
    polys: Sequence[Polygon],
    sub_tree: STRtree | None,
    sub_geoms: Sequence[Polygon],
    min_area: float = 4.0,
) -> list[Polygon]:
    if not polys:
        return []
    if sub_tree is None or not sub_geoms:
        return [p for p in polys if p.area >= min_area]
    out: list[Polygon] = []
    for p in polys:
        idxs = sub_tree.query(p, predicate="intersects")
        cur: BaseGeometry = p
        if len(idxs) > 0:
            cands = [sub_geoms[int(i)] for i in idxs]
            diff_u = shapely.unary_union(cands) if len(cands) > 1 else cands[0]
            try:
                cur = cur.difference(diff_u)
            except Exception:
                cur = shapely.make_valid(cur).difference(shapely.make_valid(diff_u))
        out.extend(_extract_polygons_simple(cur, min_area=min_area))
    return out


def _load_surface_parking_pois_xz(
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
) -> list[Point]:
    poi_path = repo_root / params["world"]["vector_dir"] / "pois_comercios_osm.geojson"
    if not poi_path.exists():
        return []
    feats = json.loads(poi_path.read_text(encoding="utf-8"))["features"]
    excl_types = {"underground", "multi-storey", "street_side", "lane", "rooftop"}
    pts: list[Point] = []
    for feat in feats:
        props = feat.get("properties") or {}
        if props.get("amenity") != "parking":
            continue
        if props.get("parking") in excl_types:
            continue
        geom = feat.get("geometry") or {}
        if geom.get("type") == "Point":
            ux, uy = float(geom["coordinates"][0]), float(geom["coordinates"][1])
            if island_mask.point_island_id_exact(ux, uy) > 0:
                wx, wz = proj.utm_to_xz(ux, uy)
                pts.append(Point(wx, wz))
    return pts


def _build_island_land_eroded_xz(island_mask: IslandMask, proj: WorldProjection, erode_m: float = 1.5) -> BaseGeometry:
    polys: list[Polygon] = []
    for ring_utm in island_mask.shoreline_rings():
        xz = normalize_ring_winding(proj.utm_ring_to_xz(ring_utm.tolist()), clockwise=True)
        if len(xz) >= 3:
            p = Polygon(xz)
            if not p.is_valid:
                p = shapely.make_valid(p)
            for sp in _extract_polygons_simple(p, min_area=100.0):
                er = sp.buffer(-erode_m, quad_segs=2) if erode_m > 0.0 else sp
                polys.extend(_extract_polygons_simple(er, min_area=100.0))
    if not polys:
        return GeometryCollection()
    return polys[0] if len(polys) == 1 else shapely.unary_union(polys)


def _identify_parking_and_build_aprons(
    global_edges: list[dict[str, Any]],
    explicit_parking_polys: list[Polygon],
    surface_poi_pts: list[Point],
    land_eroded_xz: BaseGeometry,
    sub_tree: STRtree | None,
    sub_geoms: list[Polygon],
    r_cfg: dict[str, Any],
) -> tuple[set[int], list[Polygon]]:
    """
    Detect parking-lot service edges (explicit `parking_aisle` or non-driveway service loops near
    surface parking POIs), fuse parallel aisles via morphological closing, fill internal grass islands,
    and clip cleanly to landmass / buildings / parks.
    """
    close_buf = float(r_cfg.get("parking_close_buffer_m", 11.0))
    erode_buf = float(r_cfg.get("parking_erode_buffer_m", 7.0))
    hole_max_a = float(r_cfg.get("parking_fill_hole_max_area_m2", 2500.0))
    poi_rad = float(r_cfg.get("parking_poi_match_radius_m", 22.0))
    non_parking_srv = {"driveway", "alley", "emergency_access", "slipway", "drive-through"}

    poi_tree = STRtree(surface_poi_pts) if surface_poi_pts else None
    adj_service: dict[int, list[int]] = defaultdict(list)
    seed_ids: set[int] = set()
    edge_ls: dict[int, LineString] = {}

    for e in global_edges:
        if e["structure"] != "ground" or e["highway"] != "service":
            continue
        srv = e.get("service_type")
        if srv in non_parking_srv:
            continue
        eid = e["id"]
        ls = LineString(e["pts_w2d"])
        edge_ls[eid] = ls
        adj_service[e["from_node"]].append(eid)
        adj_service[e["to_node"]].append(eid)

        if srv == "parking_aisle":
            seed_ids.add(eid)
        elif poi_tree is not None and len(poi_tree.query(ls, predicate="dwithin", distance=poi_rad)) > 0:
            seed_ids.add(eid)

    # Propagate up to 2 topological hops along untagged `service` connectors within local cluster bounds
    parking_ids = set(seed_ids)
    seed_centroids = [edge_ls[eid].centroid for eid in seed_ids]
    seed_tree = STRtree(seed_centroids) if seed_centroids else None
    frontier = set(seed_ids)
    for _ in range(2):
        nxt: set[int] = set()
        for eid in frontier:
            ed = global_edges[eid]
            for nid in (ed["from_node"], ed["to_node"]):
                for nb_eid in adj_service.get(nid, ()):
                    if nb_eid in parking_ids:
                        continue
                    nb_ls = edge_ls[nb_eid]
                    if seed_tree is not None and len(seed_tree.query(nb_ls.centroid, predicate="dwithin", distance=110.0)) > 0:
                        nxt.add(nb_eid)
        parking_ids.update(nxt)
        frontier = nxt
        if not frontier:
            break

    apron_candidates: list[Polygon] = []
    if parking_ids:
        bufs = [
            edge_ls[eid].buffer(close_buf, quad_segs=3, cap_style="round", join_style="mitre", mitre_limit=2.0)
            for eid in parking_ids
        ]
        closed = shapely.unary_union(bufs).buffer(-erode_buf, quad_segs=3, join_style="round")
        if not closed.is_valid:
            closed = shapely.make_valid(closed)
        apron_candidates.extend(_extract_polygons_simple(closed, min_area=12.0))

    for ep in explicit_parking_polys:
        ep_v = ep if ep.is_valid else shapely.make_valid(ep)
        apron_candidates.extend(_extract_polygons_simple(ep_v, min_area=12.0))

    if not apron_candidates:
        return parking_ids, []

    merged = shapely.unary_union(apron_candidates)
    if not merged.is_valid:
        merged = shapely.make_valid(merged)
    if not land_eroded_xz.is_empty:
        merged = merged.intersection(land_eroded_xz)

    filled_polys: list[Polygon] = []
    for p in _extract_polygons_simple(merged, min_area=16.0):
        filled_polys.extend(_extract_polygons_simple(_fill_small_holes(p, hole_max_a), min_area=16.0))
    clean_polys = _subtract_polys_with_tree(filled_polys, sub_tree, sub_geoms, min_area=16.0)
    return parking_ids, clean_polys


def _build_parallel_median_fills(
    global_edges: list[dict[str, Any]],
    sub_tree: STRtree | None,
    sub_geoms: list[Polygon],
    r_cfg: dict[str, Any],
) -> tuple[set[int], list[Polygon], list[Polygon], list[LineString], list[LineString]]:
    """
    Bridge narrow (< dual_carriageway_max_sep_m) untagged medians between parallel same-name oneway
    carriageways, preserving any explicit parks/gardens/buildings between them, and extract exact
    center divider polylines (double-solid for opposing directions, dashed for same-direction pairs).
    Returns (dual_edge_ids, major_median_polys, minor_median_polys, divider_lines, dashed_lines).
    """
    max_sep = float(r_cfg.get("dual_carriageway_max_sep_m", 14.0))
    dual_hw = {"primary", "secondary", "tertiary", "residential", "trunk"}

    by_name: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for e in global_edges:
        if e["structure"] != "ground" or e["is_roundabout"] or e["oneway"] == "bidirectional":
            continue
        if e["highway"] not in dual_hw:
            continue
        nm = (e.get("name") or "").strip().lower()
        if not nm:
            continue
        by_name[nm].append(e)

    dual_edge_ids: set[int] = set()
    maj_quads: list[Polygon] = []
    min_quads: list[Polygon] = []
    opp_center_segs: list[LineString] = []
    same_center_segs: list[LineString] = []

    for edges_nm in by_name.values():
        if len(edges_nm) < 2:
            continue
        lss = [LineString(e["pts_w2d"]) for e in edges_nm]
        tree = STRtree(lss)
        n_grp = len(edges_nm)
        for i in range(n_grp):
            ei = edges_nm[i]
            lsi = lss[i]
            pts_i = ei["pts_w2d"]
            travel_i = 1 if ei["oneway"] == "forward" else -1
            cand_idxs = tree.query(lsi, predicate="dwithin", distance=max_sep)
            for j_raw in cand_idxs:
                j = int(j_raw)
                if j <= i:
                    continue
                ej = edges_nm[j]
                lsj = lss[j]
                if lsi.length < 2.0 or lsj.length < 2.0:
                    continue

                is_maj = ei["tier"] == "major" or ej["tier"] == "major"
                dst_buf = maj_quads if is_maj else min_quads
                travel_j = 1 if ej["oneway"] == "forward" else -1
                matched_pair = False

                for k in range(len(pts_i) - 1):
                    a0 = pts_i[k]
                    a1 = pts_i[k + 1]
                    dx_a = a1[0] - a0[0]
                    dz_a = a1[1] - a0[1]
                    seg_len = math.hypot(dx_a, dz_a)
                    if seg_len < 0.8:
                        continue
                    tax, taz = dx_a / seg_len, dz_a / seg_len

                    s0 = lsj.project(Point(a0))
                    s1 = lsj.project(Point(a1))
                    if abs(s1 - s0) < 0.40 * seg_len:
                        continue

                    pb0 = lsj.interpolate(s0)
                    pb1 = lsj.interpolate(s1)
                    b0 = (float(pb0.x), float(pb0.y))
                    b1 = (float(pb1.x), float(pb1.y))

                    d0 = math.hypot(b0[0] - a0[0], b0[1] - a0[1])
                    d1 = math.hypot(b1[0] - a1[0], b1[1] - a1[1])
                    if not (1.5 <= d0 <= max_sep and 1.5 <= d1 <= max_sep):
                        continue

                    bdx, bdz = b1[0] - b0[0], b1[1] - b0[1]
                    blen = math.hypot(bdx, bdz)
                    if blen < 0.5 or blen > max(2.2 * seg_len, seg_len + 8.0):
                        continue
                    dot_t = abs(tax * (bdx / blen) + taz * (bdz / blen))
                    if dot_t < 0.72:
                        continue

                    lat_cross = abs(tax * ((b0[1] - a0[1]) / d0) - taz * ((b0[0] - a0[0]) / d0))
                    if lat_cross < 0.55:
                        continue

                    quad = Polygon([a0, a1, b1, b0])
                    if not quad.is_valid:
                        quad = shapely.make_valid(quad)
                    for qpoly in _extract_polygons_simple(quad, min_area=1.0):
                        if qpoly.area <= (max_sep + 2.0) * seg_len * 1.35:
                            dst_buf.append(qpoly)
                            matched_pair = True
                            m0 = (0.5 * (a0[0] + b0[0]), 0.5 * (a0[1] + b0[1]))
                            m1 = (0.5 * (a1[0] + b1[0]), 0.5 * (a1[1] + b1[1]))
                            if math.hypot(m1[0] - m0[0], m1[1] - m0[1]) >= 0.6:
                                is_opposing = (travel_i * travel_j * (1 if s1 > s0 else -1)) < 0
                                if is_opposing:
                                    opp_center_segs.append(LineString([m0, m1]))
                                else:
                                    same_center_segs.append(LineString([m0, m1]))
                            break

                if matched_pair:
                    dual_edge_ids.add(ei["id"])
                    dual_edge_ids.add(ej["id"])

    def _clean_medians(raw_list: list[Polygon]) -> list[Polygon]:
        if not raw_list:
            return []
        u = shapely.unary_union(raw_list)
        if not u.is_valid:
            u = shapely.make_valid(u)
        polys = _extract_polygons_simple(u, min_area=1.0)
        return _subtract_polys_with_tree(polys, sub_tree, sub_geoms, min_area=1.0)

    maj_clean = _clean_medians(maj_quads)
    min_clean = _clean_medians(min_quads)
    all_clean = [*maj_clean, *min_clean]

    def _clean_centerlines(segs: list[LineString]) -> list[LineString]:
        if not segs or not all_clean:
            return []
        valid_mask = shapely.unary_union(all_clean).buffer(0.8, quad_segs=2)
        u_lines = shapely.unary_union(segs).intersection(valid_mask)
        if u_lines.is_empty:
            return []
        raw_ls: list[LineString] = []
        stack: list[BaseGeometry] = [u_lines]
        while stack:
            g = stack.pop()
            if g.is_empty:
                continue
            if isinstance(g, LineString) and g.length >= 1.2:
                raw_ls.append(g)
            elif isinstance(g, (MultiLineString, GeometryCollection)):
                stack.extend(g.geoms)
        if not raw_ls:
            return []
        merged = linemerge(raw_ls)
        candidates = [merged] if isinstance(merged, LineString) else list(getattr(merged, "geoms", ()))
        return [
            ls.simplify(0.08, preserve_topology=True)
            for ls in candidates
            if isinstance(ls, LineString) and ls.length >= 2.0
        ]

    divider_lines = _clean_centerlines(opp_center_segs)
    dashed_lines = _clean_centerlines(same_center_segs)
    return dual_edge_ids, maj_clean, min_clean, divider_lines, dashed_lines


def prepare_global_road_network(
    repo_root: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    init_terrain: TerrainData,
    building_footprints_xz: Sequence[Polygon] = (),
    green_area_polys_xz: Sequence[Polygon] = (),
) -> GlobalRoadNetwork:
    """
    Phase 1 (pre-terrain): Filter calles_osm.geojson, build global topological nodes & subdivided edges,
    compute smoothed target elevations (respecting intersection continuity & arterial max grade),
    and emit widened carve corridors (asphalt + sidewalks + cell pad) for terrain carving.
    """
    r_cfg = params["roads"]
    t_cfg = params["terrain"]
    major_hw = set(r_cfg["major_highways"])
    minor_hw = set(r_cfg["minor_highways"])
    carve_hw = set(r_cfg["carve_highways"])
    allowed_hw = major_hw | minor_hw
    excluded_hw = set(r_cfg["excluded_highways"])
    urban_sw_hw = set(r_cfg.get("urban_sidewalk_highways", ["residential", "tertiary", "secondary", "primary", "living_street"]))
    primary_max_spd = int(r_cfg.get("primary_urban_maxspeed_kmh", 50))
    default_lanes = r_cfg["default_lanes_by_highway"]
    default_speeds = r_cfg["default_maxspeed_by_highway"]

    lane_width_m = float(r_cfg["lane_width_m"])
    shoulder_total_m = float(r_cfg.get("road_shoulder_total_m", 0.6))
    min_road_w = float(r_cfg.get("min_road_width_m", 3.8))
    service_width_m = float(r_cfg["service_width_m"])
    living_width_m = float(r_cfg["living_street_width_m"])
    track_width_m = float(r_cfg.get("track_width_m", 3.5))
    close_buf = float(r_cfg.get("parking_close_buffer_m", 11.0))
    sub_step = float(r_cfg.get("subdivide_step_m", 6.0))
    sw_maj_w = float(r_cfg.get("sidewalk_major_width_m", 2.0))
    sw_min_w = float(r_cfg.get("sidewalk_minor_width_m", 1.6))
    grid_pad = float(t_cfg.get("road_carve_grid_pad_m", 3.0))
    sigma_s = float(r_cfg.get("smooth_sigma_samples", 3.0))
    max_grade = float(r_cfg.get("max_arterial_grade_pct", 9.5)) / 100.0

    calles_path = repo_root / params["world"]["vector_dir"] / "calles_osm.geojson"
    features = json.loads(calles_path.read_text(encoding="utf-8"))["features"]

    road_terminals = load_road_terminals(repo_root)
    raw_ways: list[dict[str, Any]] = []
    aeroway_features: list[dict[str, Any]] = []
    explicit_parking_polys: list[Polygon] = []
    included_osm_ids: set[str] = set()

    stats = {
        "source_features": len(features),
        "aeroway_separated": 0,
        "excluded_non_vehicular": 0,
        "dropped_outside_islands": 0,
        "retained_clipped_runs": 0,
        "major_runs": 0,
        "minor_runs": 0,
        "explicit_parking_polys": 0,
    }

    excl_parking_types = {"underground", "multi-storey", "street_side", "lane", "rooftop"}

    for feat in features:
        props = feat["properties"]
        osm_id = str(props.get("osm_id") or feat.get("id"))
        if props.get("aeroway"):
            aeroway_features.append(feat)
            stats["aeroway_separated"] += 1
            continue

        hw = props.get("highway")
        geom = feat["geometry"]
        gtype = geom["type"]

        if (
            props.get("amenity") == "parking"
            and props.get("parking") not in excl_parking_types
            and gtype in ("Polygon", "MultiPolygon")
        ):
            raw_ps = [geom["coordinates"]] if gtype == "Polygon" else geom["coordinates"]
            for poly_coords in raw_ps:
                if not poly_coords or len(poly_coords[0]) < 3:
                    continue
                ou_arr = np.asarray(poly_coords[0], dtype=np.float64)[:, :2]
                cu_e, cu_n = float(ou_arr[:, 0].mean()), float(ou_arr[:, 1].mean())
                if island_mask.point_island_id_exact(cu_e, cu_n) == 0:
                    continue
                outer_cw = normalize_ring_winding(proj.utm_ring_to_xz(poly_coords[0]), clockwise=True)
                holes_ccw = [
                    normalize_ring_winding(proj.utm_ring_to_xz(h), clockwise=False)
                    for h in poly_coords[1:]
                    if len(h) >= 3
                ]
                holes_ccw = [h for h in holes_ccw if len(h) >= 3 and abs(ring_signed_area_xz(h)) > 1.0]
                if len(outer_cw) >= 3 and ring_signed_area_xz(outer_cw) > 1.0:
                    sp = Polygon(outer_cw, holes_ccw)
                    if not sp.is_valid:
                        sp = shapely.make_valid(sp)
                    for valid_p in _extract_polygons_simple(sp, min_area=12.0):
                        explicit_parking_polys.append(valid_p)
                        stats["explicit_parking_polys"] += 1
            continue

        if (
            hw is None
            or hw in excluded_hw
            or hw not in allowed_hw
            or props.get("disused:highway") is not None
            or gtype not in ("LineString", "MultiLineString")
        ):
            stats["excluded_non_vehicular"] += 1
            continue

        tier = "major" if hw in major_hw else "minor"
        raw_layer = _parse_int(props.get("layer")) or 0
        tunnel_tag = props.get("tunnel")
        bridge_tag = props.get("bridge")

        if tunnel_tag == "yes":
            structure = "tunnel"
            elev_layer = raw_layer if raw_layer < 0 else -1
        elif tunnel_tag == "building_passage":
            structure = "building_passage"
            elev_layer = 0
        elif bridge_tag == "yes":
            structure = "bridge"
            elev_layer = raw_layer if raw_layer > 0 else 1
        else:
            structure = "ground"
            elev_layer = raw_layer

        is_roundabout = props.get("junction") == "roundabout"
        oneway_raw = props.get("oneway")
        if oneway_raw == "yes" or is_roundabout or hw in ("motorway", "motorway_link", "trunk_link"):
            oneway = "forward"
        elif oneway_raw == "-1":
            oneway = "reverse"
        else:
            oneway = "bidirectional"

        lanes_parsed = _parse_int(props.get("lanes"))
        if lanes_parsed is not None and lanes_parsed > 0:
            lanes = lanes_parsed
        else:
            lanes = int(default_lanes.get(hw, 1))
            if oneway == "bidirectional" and hw in ("primary", "secondary", "tertiary", "residential") and lanes < 2:
                lanes = 2

        if oneway == "forward":
            lanes_fwd, lanes_bwd = lanes, 0
        elif oneway == "reverse":
            lanes_fwd, lanes_bwd = 0, lanes
        else:
            lanes_fwd = max(1, lanes // 2)
            lanes_bwd = max(1, lanes - lanes_fwd)

        width_parsed = _parse_float(props.get("width"))
        if hw == "service":
            calc_w = service_width_m
        elif hw == "living_street":
            calc_w = living_width_m
        elif hw == "track":
            calc_w = track_width_m
        else:
            calc_w = round(max(min_road_w, lanes * lane_width_m + shoulder_total_m), 2)
        if width_parsed is not None and width_parsed > 0.5:
            width_m = round(max(width_parsed, calc_w) if hw not in ("service", "living_street", "track") else width_parsed, 2)
        else:
            width_m = calc_w

        speed_parsed = _parse_int(props.get("maxspeed"))
        maxspeed_kmh = speed_parsed if (speed_parsed is not None and speed_parsed > 0) else int(default_speeds.get(hw, 30))
        sw_hint = _sidewalk_hint(props)

        # Automatic procedural sidewalks strictly on urban streets (omitting motorways/trunks/*_link/service/track/highway roundabouts)
        ref_str = str(props.get("ref") or "").upper()
        is_urban_primary = (hw != "primary") or (
            maxspeed_kmh <= primary_max_spd
            and not (not props.get("name") and ref_str.startswith(("A-", "S-", "N-")))
        )
        if structure != "ground" or hw not in urban_sw_hw or not is_urban_primary:
            if structure == "ground" and hw == "unclassified":
                sw_l = sw_min_w if sw_hint["left"] == "yes" else 0.0
                sw_r = sw_min_w if sw_hint["right"] == "yes" else 0.0
            else:
                sw_l = sw_r = 0.0
        elif is_roundabout:
            # Roundabouts never get interior left sidewalks; keep outer right sidewalk only on urban roundabouts
            sw_l = 0.0
            base_sw = sw_maj_w if tier == "major" else sw_min_w
            sw_r = 0.0 if sw_hint["right"] in ("none", "separate") else base_sw
        elif hw == "living_street":
            sw_l = 0.0 if sw_hint["left"] in ("none", "separate") else 1.2
            sw_r = 0.0 if sw_hint["right"] in ("none", "separate") else 1.2
        else:
            base_sw = sw_maj_w if tier == "major" else sw_min_w
            sw_l = 0.0 if sw_hint["left"] in ("none", "separate") else base_sw
            sw_r = 0.0 if sw_hint["right"] in ("none", "separate") else base_sw

        lines = [geom["coordinates"]] if gtype == "LineString" else geom["coordinates"]
        if osm_id in road_terminals:
            if gtype != "LineString":
                raise ValueError(f"Unexpected multipart source for OSM {osm_id} with road terminal")
            lines = trim_road_source(lines[0], road_terminals[osm_id])
        kept_any = False
        for line in lines:
            # Two surveyed CA-141 spans intentionally cross real water between the
            # Somo and Pedreña shores. Keep the mapped abutment connections
            # too; a few metres otherwise fall in the tidal transition mesh.
            if osm_id in {"5021614", "440470096", "78149521", "440470095"} and len(island_mask.pedrena_ring_utm):
                runs = [(2, line)]
            else:
                runs = island_mask.clip_polyline_to_islands(line, sample_step_m=4.0)
            for isl_id, pts_utm in runs:
                pts_clean = _dedup_pts_utm(pts_utm, min_d=0.1)
                if len(pts_clean) < 2:
                    continue
                pts_w2d = [proj.utm_to_xz(e, n) for e, n in pts_clean]
                kept_any = True
                stats["retained_clipped_runs"] += 1
                if tier == "major":
                    stats["major_runs"] += 1
                else:
                    stats["minor_runs"] += 1

                raw_ways.append(
                    {
                        "osm_id": osm_id,
                        "island_id": isl_id,
                        "name": props.get("name"),
                        "ref": props.get("ref"),
                        "highway": hw,
                        "service_type": props.get("service"),
                        "tier": tier,
                        "surface": props.get("surface"),
                        "oneway": oneway,
                        "is_roundabout": is_roundabout,
                        "is_shared_pedestrian": hw == "living_street",
                        "lanes": lanes,
                        "lanes_forward": lanes_fwd,
                        "lanes_backward": lanes_bwd,
                        "width_m": width_m,
                        "maxspeed_kmh": maxspeed_kmh,
                        "elevation_layer": elev_layer,
                        "structure": structure,
                        "sidewalk_hint": sw_hint,
                        "sw_left_w": sw_l,
                        "sw_right_w": sw_r,
                        "pts_w2d": pts_w2d,
                    }
                )
        if kept_any:
            included_osm_ids.add(osm_id)
        else:
            stats["dropped_outside_islands"] += 1

    # Detect topological split nodes across all retained ways (matching elevation_layer on ground)
    def _nkey(pt: Point2D, layer: int) -> tuple[float, float, int]:
        return (round(pt[0], 2), round(pt[1], 2), 0 if layer == 0 else layer)

    vert_counts: Counter[tuple[float, float, int]] = Counter()
    end_keys: set[tuple[float, float, int]] = set()
    for w in raw_ways:
        pts = w["pts_w2d"]
        lay = int(w["elevation_layer"])
        end_keys.add(_nkey(pts[0], lay))
        end_keys.add(_nkey(pts[-1], lay))
        seen_local = set()
        for p in pts:
            k = _nkey(p, lay)
            if k not in seen_local:
                seen_local.add(k)
                vert_counts[k] += 1

    node_map: dict[tuple[float, float, int], int] = {}
    global_nodes: list[dict[str, Any]] = []

    def _get_or_create_node(pt: Point2D, layer: int) -> int:
        k = _nkey(pt, layer)
        nid = node_map.get(k)
        if nid is None:
            nid = len(global_nodes)
            node_map[k] = nid
            cx, cy = proj.xz_to_chunk(pt[0], pt[1])
            global_nodes.append(
                {
                    "id": nid,
                    "x": pt[0],
                    "z": pt[1],
                    "layer": 0 if layer == 0 else layer,
                    "chunk": (cx, cy),
                    "y_node": init_terrain.sample_xz(pt[0], pt[1]),
                    "incident_ground": [],
                    "incident_all": [],
                }
            )
        return nid

    global_edges: list[dict[str, Any]] = []
    carve_corridors: list[dict[str, Any]] = []

    for w in raw_ways:
        pts = w["pts_w2d"]
        lay = int(w["elevation_layer"])
        splits = [0]
        for i in range(1, len(pts) - 1):
            k = _nkey(pts[i], lay)
            if k in end_keys or vert_counts[k] >= 2:
                splits.append(i)
        splits.append(len(pts) - 1)

        for si in range(len(splits) - 1):
            sub_raw = pts[splits[si] : splits[si + 1] + 1]
            if len(sub_raw) < 2:
                continue
            pts_sub, s_arr = _subdivide_pts_2d(sub_raw, max_step=sub_step)
            total_len = s_arr[-1]
            if len(pts_sub) < 2 or total_len < 0.25:
                continue

            u_id = _get_or_create_node(pts_sub[0], lay)
            v_id = _get_or_create_node(pts_sub[-1], lay)
            edge_id = len(global_edges)

            global_nodes[u_id]["incident_all"].append((edge_id, True))
            global_nodes[v_id]["incident_all"].append((edge_id, False))
            if w["structure"] == "ground":
                global_nodes[u_id]["incident_ground"].append((edge_id, True))
                global_nodes[v_id]["incident_ground"].append((edge_id, False))

            # Smooth target elevations along edge anchored cleanly at u_id / v_id
            z_raw = np.asarray(init_terrain.sample_xz_batch(pts_sub), dtype=np.float64)
            z_raw[0] = global_nodes[u_id]["y_node"]
            z_raw[-1] = global_nodes[v_id]["y_node"]
            z_smooth = gaussian_filter1d(z_raw, sigma=min(sigma_s, max(1.0, len(z_raw) * 0.25)), mode="nearest")

            if w["tier"] == "major" and w["structure"] == "ground" and len(z_smooth) >= 3:
                for _ in range(5):
                    for k_i in range(1, len(z_smooth) - 1):
                        prev_z = z_smooth[k_i - 1]
                        next_z = z_smooth[k_i + 1]
                        ds_a = max(s_arr[k_i] - s_arr[k_i - 1], 0.5)
                        ds_b = max(s_arr[k_i + 1] - s_arr[k_i], 0.5)
                        lo = max(prev_z - ds_a * max_grade, next_z - ds_b * max_grade)
                        hi = min(prev_z + ds_a * max_grade, next_z + ds_b * max_grade)
                        if lo <= hi:
                            z_smooth[k_i] = min(max(z_smooth[k_i], lo), hi)

            # Blend smoothly to exact node elevations within 16m of endpoints
            s_np = np.asarray(s_arr, dtype=np.float64)
            d_ends = np.minimum(s_np, total_len - s_np)
            t_end = np.clip(d_ends / min(16.0, max(0.35 * total_len, 1.0)), 0.0, 1.0)
            w_int = t_end * t_end * (3.0 - 2.0 * t_end)
            z_target = z_raw * (1.0 - w_int) + z_smooth * w_int
            z_target[0] = global_nodes[u_id]["y_node"]
            z_target[-1] = global_nodes[v_id]["y_node"]

            sw_max = max(w["sw_left_w"], w["sw_right_w"])
            corridor_hw = 0.5 * w["width_m"] + sw_max + grid_pad

            global_edges.append(
                {
                    "id": edge_id,
                    "from_node": u_id,
                    "to_node": v_id,
                    "osm_id": w["osm_id"],
                    "island_id": w["island_id"],
                    "name": w["name"],
                    "ref": w["ref"],
                    "highway": w["highway"],
                    "service_type": w["service_type"],
                    "tier": w["tier"],
                    "surface": w["surface"],
                    "oneway": w["oneway"],
                    "is_roundabout": w["is_roundabout"],
                    "is_shared_pedestrian": w["is_shared_pedestrian"],
                    "lanes": w["lanes"],
                    "lanes_forward": w["lanes_forward"],
                    "lanes_backward": w["lanes_backward"],
                    "width_m": w["width_m"],
                    "maxspeed_kmh": w["maxspeed_kmh"],
                    "elevation_layer": lay,
                    "structure": w["structure"],
                    "sidewalk_hint": w["sidewalk_hint"],
                    "sidewalk_source_hw": w["highway"],
                    "sw_left_w": w["sw_left_w"],
                    "sw_right_w": w["sw_right_w"],
                    "corridor_half_w": corridor_hw,
                    "pts_w2d": pts_sub,
                    "s_arr": s_arr,
                    "total_len": total_len,
                    "y_arr": z_target.tolist(),
                }
            )

    # Build combined subtraction index (non-courtyard buildings + explicit parks/gardens/grass)
    sub_geoms: list[Polygon] = []
    for bp in building_footprints_xz:
        bp_use = bp if bp.is_valid else shapely.make_valid(bp)
        sub_geoms.extend(_extract_polygons_simple(bp_use.buffer(0.35, quad_segs=2), min_area=1.0))
    for gp in green_area_polys_xz:
        gp_use = gp if gp.is_valid else shapely.make_valid(gp)
        sub_geoms.extend(_extract_polygons_simple(gp_use, min_area=1.0))
    sub_tree = STRtree(sub_geoms) if sub_geoms else None

    surface_poi_pts = _load_surface_parking_pois_xz(repo_root, params, proj, island_mask)
    land_eroded_xz = _build_island_land_eroded_xz(island_mask, proj, erode_m=1.5)
    parking_edge_ids, parking_apron_polys = _identify_parking_and_build_aprons(
        global_edges=global_edges,
        explicit_parking_polys=explicit_parking_polys,
        surface_poi_pts=surface_poi_pts,
        land_eroded_xz=land_eroded_xz,
        sub_tree=sub_tree,
        sub_geoms=sub_geoms,
        r_cfg=r_cfg,
    )
    dual_edge_ids, med_maj, med_min, median_divider_lines, median_dashed_lines = _build_parallel_median_fills(
        global_edges=global_edges,
        sub_tree=sub_tree,
        sub_geoms=sub_geoms,
        r_cfg=r_cfg,
    )
    median_fill_polys = [*med_maj, *med_min]
    median_fill_is_major = [True] * len(med_maj) + [False] * len(med_min)

    for e in global_edges:
        eid = e["id"]
        is_park = eid in parking_edge_ids
        is_dual = eid in dual_edge_ids
        e["is_parking"] = is_park
        e["in_dual_pair"] = is_dual
        if e["structure"] == "ground" and (e["highway"] in carve_hw or is_park):
            hw_carve = float(e["corridor_half_w"])
            if is_park:
                hw_carve = max(hw_carve, close_buf + 4.0)
            if is_dual:
                hw_carve = max(hw_carve, 0.5 * e["width_m"] + 5.5)
            e["corridor_half_w"] = hw_carve
            pts_utm = [proj.xz_to_utm(px, pz) for px, pz in e["pts_w2d"]]
            carve_corridors.append(
                {
                    "pts_utm": pts_utm,
                    "z_target_arr": np.asarray(e["y_arr"], dtype=np.float32),
                    "corridor_half_w": hw_carve,
                }
            )

    # Also carve any aisle-less explicit amenity=parking polygons
    if explicit_parking_polys:
        park_line_geoms = [LineString(global_edges[eid]["pts_w2d"]) for eid in parking_edge_ids]
        pl_tree = STRtree(park_line_geoms) if park_line_geoms else None
        for ep in explicit_parking_polys:
            rp = ep.representative_point()
            if pl_tree is not None and len(pl_tree.query(rp, predicate="dwithin", distance=12.0)) > 0:
                continue
            bx0, bz0, bx1, bz1 = ep.bounds
            span = max(bx1 - bx0, bz1 - bz0)
            pts_carve = [(bx0 + 2.0, 0.5 * (bz0 + bz1)), (bx1 - 2.0, 0.5 * (bz0 + bz1))] if (bx1 - bx0) >= (bz1 - bz0) else [(0.5 * (bx0 + bx1), bz0 + 2.0), (0.5 * (bx0 + bx1), bz1 - 2.0)]
            pts_sub_c, _ = _subdivide_pts_2d(pts_carve, max_step=5.0)
            z_c = np.asarray(init_terrain.sample_xz_batch(pts_sub_c), dtype=np.float32)
            z_c[:] = float(np.median(z_c))
            carve_corridors.append(
                {
                    "pts_utm": [proj.xz_to_utm(px, pz) for px, pz in pts_sub_c],
                    "z_target_arr": z_c,
                    "corridor_half_w": max(8.0, min(0.5 * span, 28.0)),
                }
            )

    stats["global_nodes"] = len(global_nodes)
    stats["global_edges"] = len(global_edges)
    stats["parking_edges_count"] = len(parking_edge_ids)
    stats["parking_aprons_count"] = len(parking_apron_polys)
    stats["parking_aprons_area_m2"] = round(sum(p.area for p in parking_apron_polys), 1)
    stats["median_fills_count"] = len(median_fill_polys)
    stats["median_fills_area_m2"] = round(sum(p.area for p in median_fill_polys), 1)
    stats["median_divider_lines_count"] = len(median_divider_lines)
    stats["median_dashed_lines_count"] = len(median_dashed_lines)
    # Photo-proven striped-asphalt strips inside mapped parking (precomputed
    # audit output, world XZ): bake-stage sidewalk must not cover them.
    # Absent file = pristine behavior.
    strip_masks: list[Polygon] = []
    strip_file = repo_root / "config" / "parking_sidewalk_evidence.json"
    if strip_file.exists():
        for lot in json.loads(strip_file.read_text(encoding="utf-8")).get("strip_masks", []):
            for ring in lot.get("polygons_xz", []):
                gp = Polygon(ring)
                if gp.is_valid and gp.area > 0.25:
                    strip_masks.append(gp)

    return GlobalRoadNetwork(
        global_nodes=global_nodes,
        global_edges=global_edges,
        aeroway_features=aeroway_features,
        included_osm_ids=included_osm_ids,
        pre_stats=stats,
        carve_corridors=carve_corridors,
        parking_apron_polys=parking_apron_polys,
        sidewalk_strip_masks=strip_masks,
        median_fill_polys=median_fill_polys,
        median_fill_is_major=median_fill_is_major,
        median_divider_lines=median_divider_lines,
        median_dashed_lines=median_dashed_lines,
    )


def export_airport_json(
    island_mask: IslandMask,
    terrain: TerrainData,
    proj: WorldProjection,
    out_dir: Path,
) -> dict[str, Any]:
    """Export Parayas Airport (LEXJ) geometry in world coordinates for dedicated rendering."""
    abp = island_mask.airport_blueprint
    rw_ring_xz = proj.utm_ring_to_xz(abp["runway_outline"]["coordinates"][0])
    rw_y = terrain.sample_mesh_tri_xz_batch(rw_ring_xz).astype(float).tolist()
    rw_center_xz = [proj.utm_to_xz(c[0], c[1]) for c in abp["runway_centerline"]["coordinates"]]
    rw_center_y = terrain.sample_mesh_tri_xz_batch(rw_center_xz).astype(float).tolist()

    perim_xz = proj.utm_ring_to_xz(abp["aerodrome_perimeter_reference"]["coordinates"][0])
    perim_y = terrain.sample_mesh_tri_xz_batch(perim_xz).astype(float).tolist()

    term_xz = proj.utm_ring_to_xz(abp["terminal_reference"]["coordinates"][0])
    term_y = terrain.sample_mesh_tri_xz_batch(term_xz).astype(float).tolist()

    arp_xz = proj.utm_to_xz(abp["arp"]["coordinates"][0], abp["arp"]["coordinates"][1])
    arp_y = terrain.sample_mesh_tri_xz(arp_xz[0], arp_xz[1])

    airport_data = {
        "name": abp["name"],
        "icao": abp["icao"],
        "designator": abp["runway_designator"],
        "length_m": abp["published_runway_length_m"],
        "width_m": abp["published_runway_width_m"],
        "arp_world": [arp_xz[0], round(arp_y, 3), arp_xz[1]],
        "runway_outline": [[p[0], round(y, 3), p[1]] for p, y in zip(rw_ring_xz, rw_y)],
        "runway_centerline": [[p[0], round(y, 3), p[1]] for p, y in zip(rw_center_xz, rw_center_y)],
        "aerodrome_perimeter": [[p[0], round(y, 3), p[1]] for p, y in zip(perim_xz, perim_y)],
        "terminal_outline": [[p[0], round(y, 3), p[1]] for p, y in zip(term_xz, term_y)],
        "terminal_base_y_m": round(max(term_y) if term_y else arp_y, 3),
        "terminal_height_m": 13.5,
    }
    (out_dir / "airport.json").write_text(json.dumps(airport_data, ensure_ascii=False, indent=2), encoding="utf-8")
    return airport_data


def _emit_flat_ribbon(
    pts_local: Sequence[Sequence[float]],
    offset_left: float,
    offset_right: float,
    y_top_bias: float,
    rgba_top: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
    skirt_depth_left: float = 0.0,
    skirt_depth_right: float = 0.0,
    rgba_skirt: tuple[float, float, float, float] | None = None,
    cap_ends: bool = False,
    cap_depth: float = 0.20,
    rgba_cap: tuple[float, float, float, float] | None = None,
) -> None:
    """
    Emit an indexed ribbon strip from lateral offset `offset_right` to `offset_left` along `pts_local`.
    Uses shared vertices per station across quad strips, skirts, and end caps (CW winding from +Y).
    """
    n = len(pts_local)
    if n < 2 or offset_left <= offset_right + 1e-4:
        return

    l_pts: list[tuple[float, float, float]] = []
    r_pts: list[tuple[float, float, float]] = []
    l_vecs: list[tuple[float, float]] = []
    for i in range(n):
        cx, cy, cz = pts_local[i][0], pts_local[i][1] + y_top_bias, pts_local[i][2]
        dx = dz = 0.0
        if i > 0:
            vx, vz = cx - pts_local[i - 1][0], cz - pts_local[i - 1][2]
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        if i < n - 1:
            vx, vz = pts_local[i + 1][0] - cx, pts_local[i + 1][2] - cz
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        dl = math.hypot(dx, dz)
        tx, tz = (dx / dl, dz / dl) if dl > 1e-4 else (1.0, 0.0)
        lx_u, lz_u = tz, -tx
        l_vecs.append((lx_u, lz_u))
        l_pts.append((cx + lx_u * offset_left, cy, cz + lz_u * offset_left))
        r_pts.append((cx + lx_u * offset_right, cy, cz + lz_u * offset_right))

    # Smooth station vertex normals from adjacent quad normals
    q_nrms: list[tuple[float, float, float]] = []
    for i in range(n - 1):
        l0, r0, l1, r1 = l_pts[i], r_pts[i], l_pts[i + 1], r_pts[i + 1]
        ux, uy, uz = r1[0] - l0[0], r1[1] - l0[1], r1[2] - l0[2]
        vx, vy, vz = l1[0] - l0[0], l1[1] - l0[1], l1[2] - l0[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        if ny < 0.0:
            nx, ny, nz = -nx, -ny, -nz
        nl = math.sqrt(nx * nx + ny * ny + nz * nz)
        q_nrms.append((nx / nl, ny / nl, nz / nl) if nl > 1e-6 else (0.0, 1.0, 0.0))

    c_top = [rgba_top[0], rgba_top[1], rgba_top[2], rgba_top[3]]
    c_sk = [rgba_skirt[0], rgba_skirt[1], rgba_skirt[2], rgba_skirt[3]] if rgba_skirt else c_top
    c_cp = [rgba_cap[0], rgba_cap[1], rgba_cap[2], rgba_cap[3]] if rgba_cap else c_sk

    top_base = len(pos_buf)
    for i in range(n):
        ax = ay = az = 0.0
        if i > 0:
            ax += q_nrms[i - 1][0]
            ay += q_nrms[i - 1][1]
            az += q_nrms[i - 1][2]
        if i < n - 1:
            ax += q_nrms[i][0]
            ay += q_nrms[i][1]
            az += q_nrms[i][2]
        al = math.sqrt(ax * ax + ay * ay + az * az)
        vn = [ax / al, ay / al, az / al] if al > 1e-6 else [0.0, 1.0, 0.0]
        pos_buf.extend([[l_pts[i][0], l_pts[i][1], l_pts[i][2]], [r_pts[i][0], r_pts[i][1], r_pts[i][2]]])
        nrm_buf.extend([vn, vn])
        col_buf.extend([c_top, c_top])

    for i in range(n - 1):
        a0 = top_base + 2 * i
        b0 = a0 + 1
        a1 = a0 + 2
        b1 = a0 + 3
        idx_buf.extend([a0, a1, b1, a0, b1, b0])

    if skirt_depth_left > 0.01:
        lsk_base = len(pos_buf)
        for i in range(n):
            lp = l_pts[i]
            snrm = [l_vecs[i][0], 0.0, l_vecs[i][1]]
            pos_buf.extend([[lp[0], lp[1], lp[2]], [lp[0], lp[1] - skirt_depth_left, lp[2]]])
            nrm_buf.extend([snrm, snrm])
            col_buf.extend([c_sk, c_sk])
        for i in range(n - 1):
            dx_s = l_pts[i + 1][0] - l_pts[i][0]
            dz_s = l_pts[i + 1][2] - l_pts[i][2]
            if dx_s * dx_s + dz_s * dz_s <= 1e-8:
                continue
            at = lsk_base + 2 * i
            ab = at + 1
            bt = at + 2
            bb = at + 3
            idx_buf.extend([ab, bt, at, ab, bb, bt])

    if skirt_depth_right > 0.01:
        rsk_base = len(pos_buf)
        for i in range(n):
            rp = r_pts[i]
            snrm = [-l_vecs[i][0], 0.0, -l_vecs[i][1]]
            pos_buf.extend([[rp[0], rp[1], rp[2]], [rp[0], rp[1] - skirt_depth_right, rp[2]]])
            nrm_buf.extend([snrm, snrm])
            col_buf.extend([c_sk, c_sk])
        for i in range(n - 1):
            dx_s = r_pts[i][0] - r_pts[i + 1][0]
            dz_s = r_pts[i][2] - r_pts[i + 1][2]
            if dx_s * dx_s + dz_s * dz_s <= 1e-8:
                continue
            bt = rsk_base + 2 * i
            bb = bt + 1
            at = bt + 2
            ab = bt + 3
            idx_buf.extend([ab, bt, at, ab, bb, bt])

    if cap_ends and cap_depth > 0.01:
        for a_pt, b_pt in ((r_pts[0], l_pts[0]), (l_pts[-1], r_pts[-1])):
            dx_c, dz_c = b_pt[0] - a_pt[0], b_pt[2] - a_pt[2]
            cl = math.hypot(dx_c, dz_c)
            if cl > 1e-4:
                cnrm = [dz_c / cl, 0.0, -dx_c / cl]
                cb = len(pos_buf)
                pos_buf.extend(
                    [
                        [a_pt[0], a_pt[1], a_pt[2]],
                        [a_pt[0], a_pt[1] - cap_depth, a_pt[2]],
                        [b_pt[0], b_pt[1], b_pt[2]],
                        [b_pt[0], b_pt[1] - cap_depth, b_pt[2]],
                    ]
                )
                nrm_buf.extend([cnrm] * 4)
                col_buf.extend([c_cp] * 4)
                idx_buf.extend([cb + 1, cb + 2, cb, cb + 1, cb + 3, cb + 2])


def _emit_dashed_centerline(
    pts_local: Sequence[Sequence[float]],
    dash_len: float,
    gap_len: float,
    half_w: float,
    y_bias: float,
    rgba: tuple[float, float, float, float],
    pos_buf: list[list[float]],
    nrm_buf: list[list[float]],
    col_buf: list[list[float]],
    idx_buf: list[int],
) -> None:
    """Emit indexed dashed center road stripes following road elevation."""
    c_list = [rgba[0], rgba[1], rgba[2], rgba[3]]
    up = [0.0, 1.0, 0.0]
    period = dash_len + gap_len
    acc_s = 0.0
    for i in range(len(pts_local) - 1):
        ax, ay, az = pts_local[i]
        bx, by, bz = pts_local[i + 1]
        dx, dz = bx - ax, bz - az
        seg_len = math.hypot(dx, dz)
        if seg_len < 0.2:
            continue
        tx, tz = dx / seg_len, dz / seg_len
        lx, lz = tz * half_w, -tx * half_w
        pos_in_seg = 0.0
        while pos_in_seg < seg_len - 1e-6:
            mod = acc_s % period
            if mod >= period - 1e-6:
                mod = 0.0
            if mod < dash_len - 1e-6:
                take = min(dash_len - mod, seg_len - pos_in_seg)
                if take >= 0.4:
                    t0 = pos_in_seg / seg_len
                    t1 = (pos_in_seg + take) / seg_len
                    x0, y0, z0 = ax + t0 * dx, ay + t0 * (by - ay) + y_bias, az + t0 * dz
                    x1, y1, z1 = ax + t1 * dx, ay + t1 * (by - ay) + y_bias, az + t1 * dz
                    l0 = [x0 + lx, y0, z0 + lz]
                    r0 = [x0 - lx, y0, z0 - lz]
                    l1 = [x1 + lx, y1, z1 + lz]
                    r1 = [x1 - lx, y1, z1 - lz]
                    db = len(pos_buf)
                    pos_buf.extend([l0, l1, r1, r0])
                    nrm_buf.extend([up] * 4)
                    col_buf.extend([c_list] * 4)
                    idx_buf.extend([db, db + 1, db + 2, db, db + 2, db + 3])
            else:
                take = min(period - mod, seg_len - pos_in_seg)
            if take <= 1e-6:
                take = min(1e-3, seg_len - pos_in_seg)
            pos_in_seg += take
            acc_s += take


def _write_roads_bin_v3(
    path: Path,
    groups: list[tuple[list[list[float]], list[list[float]], list[list[float]], list[int]]],
) -> None:
    """Write GTAR v3 indexed binary mesh (4 groups: major_asphalt, minor_asphalt, sidewalks, markings)."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "wb") as f:
        f.write(struct.pack("<4sII", b"GTAR", 3, len(groups)))
        for pos, nrm, col, idx in groups:
            if not pos or not idx:
                f.write(struct.pack("<II", 0, 0))
                continue
            vc = len(pos)
            ic = len(idx)
            f.write(struct.pack("<II", vc, ic))
            f.write(np.asarray(pos, dtype=np.float32).tobytes())
            f.write(np.asarray(nrm, dtype=np.float32).tobytes())
            f.write(np.asarray(col, dtype=np.float32).tobytes())
            f.write(np.asarray(idx, dtype=np.int32).tobytes())


def _sample_point_and_tangent_at_s(
    pts_w2d: Sequence[Point2D],
    y_arr: Sequence[float],
    s_arr: Sequence[float],
    target_s: float,
) -> tuple[float, float, float, float, float]:
    """Return (x, y, z, tx, tz) along polyline at arc-length `target_s`."""
    total = s_arr[-1]
    ts = min(max(target_s, 0.0), total)
    for i in range(len(s_arr) - 1):
        if s_arr[i] <= ts <= s_arr[i + 1] or i == len(s_arr) - 2:
            ds = max(s_arr[i + 1] - s_arr[i], 1e-6)
            t = min(max((ts - s_arr[i]) / ds, 0.0), 1.0)
            ax, az = pts_w2d[i]
            bx, bz = pts_w2d[i + 1]
            dx, dz = bx - ax, bz - az
            dl = math.hypot(dx, dz)
            tx, tz = (dx / dl, dz / dl) if dl > 1e-6 else (1.0, 0.0)
            return (
                ax + t * dx,
                y_arr[i] + t * (y_arr[i + 1] - y_arr[i]),
                az + t * dz,
                tx,
                tz,
            )
    ax, az = pts_w2d[0]
    return ax, y_arr[0], az, 1.0, 0.0


def _offset_polyline_3d(pts_3d: Sequence[Sequence[float]], right_offset_m: float) -> list[list[float]]:
    """Offset a 3D polyline laterally by `right_offset_m` along right-hand normal (-tz, +tx)."""
    n = len(pts_3d)
    if n < 2:
        return []
    out: list[list[float]] = []
    for i in range(n):
        cx, cy, cz = pts_3d[i]
        dx = dz = 0.0
        if i > 0:
            vx, vz = cx - pts_3d[i - 1][0], cz - pts_3d[i - 1][2]
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        if i < n - 1:
            vx, vz = pts_3d[i + 1][0] - cx, pts_3d[i + 1][2] - cz
            vl = math.hypot(vx, vz)
            if vl > 1e-4:
                dx += vx / vl
                dz += vz / vl
        dl = math.hypot(dx, dz)
        tx, tz = (dx / dl, dz / dl) if dl > 1e-4 else (1.0, 0.0)
        rx, rz = -tz, tx
        out.append([round(cx + rx * right_offset_m, 4), round(cy, 4), round(cz + rz * right_offset_m, 4)])
    return out


def _eval_quad_bezier_3d(p0: Sequence[float], pc: Sequence[float], p2: Sequence[float], steps: int = 4) -> list[list[float]]:
    pts: list[list[float]] = []
    for k in range(steps + 1):
        t = k / steps
        omt = 1.0 - t
        x = omt * omt * p0[0] + 2.0 * omt * t * pc[0] + t * t * p2[0]
        y = omt * omt * p0[1] + 2.0 * omt * t * pc[1] + t * t * p2[1]
        z = omt * omt * p0[2] + 2.0 * omt * t * pc[2] + t * t * p2[2]
        pts.append([round(x, 4), round(y, 4), round(z, 4)])
    return pts


def finalize_and_export_roads(
    road_net: GlobalRoadNetwork,
    terrain: TerrainData,
    proj: WorldProjection,
    island_mask: IslandMask,
    out_dir: Path,
    params: dict[str, Any],
) -> tuple[
    dict[tuple[int, int], list[dict[str, Any]]],
    list[dict[str, Any]],
    dict[tuple[int, int], dict[str, Any]],
    dict[str, Any],
    dict[str, Any],
]:
    """
    Phase 2 (post-terrain):
    1. Enforce exact barycentric triangle clearance (>= boolean_asphalt_clearance_m) across every road cross-section.
    2. Compute overlap-free junction hub rings (also used to clip centerlines cleanly outside intersections).
    3. Export per-chunk `road_graph.json`, `lane_graph.json`, logical sidewalk centerlines,
       and decoupled boolean input descriptors for `urban_boolean.py`.
    Returns (chunk_world_edges, global_sidewalk_segments, debug_road_by_chunk, road_boolean_inputs, summary).
    """
    r_cfg = params["roads"]
    sw_h = float(r_cfg.get("sidewalk_height_m", 0.15))
    asphalt_clr = float(r_cfg.get("boolean_asphalt_clearance_m", 0.085))
    tunnel_off = float(r_cfg.get("tunnel_layer_offset_m", 4.5))
    bridge_off = float(r_cfg.get("bridge_layer_offset_m", 4.0))

    nodes = road_net.global_nodes
    edges = road_net.global_edges

    # 1. Exact node clearance check over terrain mesh triangles (including junction hub footprint)
    node_probe_pts: list[tuple[float, float]] = []
    node_probe_owner: list[int] = []
    for nid, nd in enumerate(nodes):
        inc_non_tunnel = [(ei, st) for ei, st in nd["incident_all"] if edges[ei]["structure"] != "tunnel"]
        if not inc_non_tunnel:
            node_probe_pts.append((nd["x"], nd["z"]))
            node_probe_owner.append(nid)
            continue
        max_w = max(edges[ei]["width_m"] for ei, _ in inc_non_tunnel)
        rad = min(max(0.65 * max_w, 2.8), 9.5) if len(nd["incident_ground"]) >= 3 else 0.5 * max_w + 2.0
        vx, vz = nd["x"], nd["z"]
        node_probe_pts.append((vx, vz))
        node_probe_owner.append(nid)
        for ox, oz in ((rad, 0.0), (-rad, 0.0), (0.0, rad), (0.0, -rad), (0.7 * rad, 0.7 * rad), (-0.7 * rad, -0.7 * rad)):
            node_probe_pts.append((vx + ox, vz + oz))
            node_probe_owner.append(nid)

    tri_node_z = terrain.sample_mesh_tri_xz_batch(node_probe_pts)
    node_max_tri: dict[int, float] = defaultdict(lambda: -1e9)
    for nid, tz in zip(node_probe_owner, tri_node_z):
        if float(tz) > node_max_tri[nid]:
            node_max_tri[nid] = float(tz)
    for nid, nd in enumerate(nodes):
        if any(edges[ei]["structure"] != "tunnel" for ei, _ in nd["incident_all"]):
            nd["y_node"] = max(float(nd["y_node"]), node_max_tri[nid] + asphalt_clr)

    # 2. Vectorized edge cross-section + segment-midpoint clearance check against actual 5m terrain triangles
    edge_probe_pts: list[tuple[float, float]] = []
    edge_probe_map: list[tuple[int, int]] = []  # (edge_id, station_idx)

    for e in edges:
        pts = e["pts_w2d"]
        m = len(pts)
        hw = 0.5 * e["width_m"] + max(e["sw_left_w"], e["sw_right_w"])
        is_surface = e["structure"] != "tunnel"
        for i in range(m):
            cx, cz = pts[i]
            edge_probe_pts.append((cx, cz))
            edge_probe_map.append((e["id"], i))
            if is_surface and hw > 0.5:
                i_prev = max(0, i - 1)
                i_next = min(m - 1, i + 1)
                dx = pts[i_next][0] - pts[i_prev][0]
                dz = pts[i_next][1] - pts[i_prev][1]
                dl = math.hypot(dx, dz)
                lx, lz = (dz / dl, -dx / dl) if dl > 1e-4 else (0.0, -1.0)
                edge_probe_pts.append((cx + lx * hw, cz + lz * hw))
                edge_probe_map.append((e["id"], i))
                edge_probe_pts.append((cx - lx * hw, cz - lz * hw))
                edge_probe_map.append((e["id"], i))
            if e["structure"] != "tunnel" and i < m - 1:
                mx = 0.5 * (cx + pts[i + 1][0])
                mz = 0.5 * (cz + pts[i + 1][1])
                edge_probe_pts.append((mx, mz))
                edge_probe_map.append((e["id"], i))
                edge_probe_pts.append((mx, mz))
                edge_probe_map.append((e["id"], i + 1))

    tri_edge_z = terrain.sample_mesh_tri_xz_batch(edge_probe_pts)
    station_max_tri: list[list[float]] = [[-1e9] * len(e["pts_w2d"]) for e in edges]
    for (eid, si), tz in zip(edge_probe_map, tri_edge_z):
        if float(tz) > station_max_tri[eid][si]:
            station_max_tri[eid][si] = float(tz)

    portal_profiles = tunnel_profiles(nodes, edges, station_max_tri, terrain, asphalt_clr,
                                       tunnel_off, float(r_cfg.get("tunnel_portal_transition_m",72.)))

    for e in edges:
        eid = e["id"]
        m = len(e["pts_w2d"])
        st_arr = np.asarray(station_max_tri[eid], dtype=np.float64)
        if e["structure"] == "tunnel":
            y_fin = portal_profiles[eid]
        elif e["structure"] == "bridge":
            y_base = st_arr + 0.50
            w_b = np.sin(np.linspace(0.0, math.pi, m)) if m >= 3 else np.full(m, 0.5)
            y_fin = y_base + bridge_off * (0.20 + 0.80 * w_b)
            # Connect bridge ends cleanly if anchored at ground layer
            if nodes[e["from_node"]]["incident_ground"]:
                y_fin[0] = max(float(nodes[e["from_node"]]["y_node"]), float(st_arr[0] + asphalt_clr))
            if nodes[e["to_node"]]["incident_ground"]:
                y_fin[-1] = max(float(nodes[e["to_node"]]["y_node"]), float(st_arr[-1] + asphalt_clr))
        else:
            y_prev = np.asarray(e["y_arr"], dtype=np.float64)
            y_nu = float(nodes[e["from_node"]]["y_node"])
            y_nv = float(nodes[e["to_node"]]["y_node"])
            s_np = np.asarray(e["s_arr"], dtype=np.float64)
            L = max(e["total_len"], 1.0)
            t_end = np.clip(np.minimum(s_np, L - s_np) / min(14.0, max(0.35 * L, 1.0)), 0.0, 1.0)
            # Smoothly anchor ends at intersection node heights while preserving slope continuity
            y_lin = y_nu + (s_np / L) * (y_nv - y_nu)
            y_base = y_lin * (1.0 - t_end) + y_prev * t_end
            needed = st_arr + asphalt_clr
            lift = np.maximum(0.0, needed - y_base)
            if m >= 3 and lift.max() > 0.0:
                lift_s = maximum_filter1d(lift, size=3, mode="nearest")
                lift_s = gaussian_filter1d(lift_s, sigma=1.0, mode="nearest")
                y_fin = np.maximum(y_base + lift_s, needed)
            else:
                y_fin = np.maximum(y_base, needed)
            y_fin[0] = max(y_nu, float(needed[0]))
            y_fin[-1] = max(y_nv, float(needed[-1]))

        if len(island_mask.pedrena_ring_utm) and e["osm_id"] in {"5021614", "440470096", "78149521", "440470095"}:
            # One continuous hand-authored grade through both mapped bridge
            # ways. Do not restart the sinusoidal generic profile at the OSM
            # split in mid-channel. Ends blend into the native road approaches.
            west = np.array(proj.utm_to_xz(438846.296, 4810856.822))
            east = np.array(proj.utm_to_xz(439145.055, 4810965.330))
            axis = (east - west) / np.linalg.norm(east - west)
            station = (np.asarray(e["pts_w2d"]) - west) @ axis
            span = np.linalg.norm(east - west)
            if e["structure"] == "bridge":
                y_fin = np.interp(station, [0., 64., 124., 208., 258., span], [3.98, 4.86, 5.58, 6.31, 6.56, 6.58])
            else:
                is_west = e["osm_id"] == "78149521"
                other = -station if is_west else station - span
                weight = np.clip(1. - other / (32. if is_west else 24.), 0., 1.)
                weight = weight * weight * (3.-2.*weight)
                profile = 3.98 + station * 0.01375 if is_west else 6.58 + (station - span) * 0.00033
                y_fin = np.maximum(y_fin * (1.-weight) + profile * weight, st_arr + asphalt_clr)

        e["pts_world_3d"] = [
            [round(px, 3), round(float(py), 3), round(pz, 3)]
            for (px, pz), py in zip(e["pts_w2d"], y_fin)
        ]
        e["y_arr"] = y_fin.tolist()
        e["trim_start_m"] = 0.0
        e["trim_end_m"] = 0.0

    # 3. Compute trimmed junction hubs on ground intersections (degree >= 3)
    junction_hubs_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    junction_hubs_world: list[tuple[float, float, float]] = []
    debug_junctions_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    for nd in nodes:
        inc_g = nd["incident_ground"]
        if len(inc_g) < 3:
            continue
        nid = nd["id"]
        vx, vy, vz = nd["x"], float(nd["y_node"]), nd["z"]
        max_w = max(edges[ei]["width_m"] for ei, _ in inc_g)
        hub_r = min(max(0.65 * max_w, 2.8), 9.5)
        junction_hubs_world.append((vx, vz, hub_r))

        arm_corners: list[tuple[float, float, float]] = []  # (angle, x, z)
        has_major = False
        for ei, at_start in inc_g:
            e = edges[ei]
            if e["tier"] == "major":
                has_major = True
            trim = min(hub_r, 0.42 * e["total_len"])
            if at_start:
                e["trim_start_m"] = max(e["trim_start_m"], trim)
                cx, _, cz, tx, tz = _sample_point_and_tangent_at_s(e["pts_w2d"], e["y_arr"], e["s_arr"], trim)
                ux, uz = tx, tz  # outward from v
            else:
                e["trim_end_m"] = max(e["trim_end_m"], trim)
                cx, _, cz, tx, tz = _sample_point_and_tangent_at_s(
                    e["pts_w2d"], e["y_arr"], e["s_arr"], e["total_len"] - trim
                )
                ux, uz = -tx, -tz  # outward from v

            hw = 0.5 * e["width_m"]
            lx, lz = uz * hw, -ux * hw
            for px, pz in ((cx + lx, cz + lz), (cx - lx, cz - lz)):
                ang = math.atan2(pz - vz, px - vx)
                arm_corners.append((ang, px, pz))

        # Raise hub to clear all trimmed stations AND hub arm corners so flattening never lowers onto uphill tris
        hub_min_y = vy
        for ei, at_start in inc_g:
            e = edges[ei]
            s_arr = e["s_arr"]
            L = e["total_len"]
            t_cut = e["trim_start_m"] if at_start else e["trim_end_m"]
            for i_s, sv in enumerate(s_arr):
                dist_v = sv if at_start else (L - sv)
                if dist_v <= t_cut + 0.5:
                    hub_min_y = max(hub_min_y, station_max_tri[ei][i_s] + asphalt_clr)
        if arm_corners:
            c_tri = terrain.sample_mesh_tri_xz_batch([(px, pz) for _, px, pz in arm_corners])
            hub_min_y = max(hub_min_y, float(c_tri.max()) + asphalt_clr)
        vy = hub_min_y
        nd["y_node"] = vy

        # Flatten edge stations inside hub radius cleanly onto `vy` so cuts butt seamlessly
        for ei, at_start in inc_g:
            e = edges[ei]
            s_arr = e["s_arr"]
            L = e["total_len"]
            t_cut = e["trim_start_m"] if at_start else e["trim_end_m"]
            for i_s, sv in enumerate(s_arr):
                dist_v = sv if at_start else (L - sv)
                if dist_v <= t_cut + 0.5:
                    e["y_arr"][i_s] = vy
                    e["pts_world_3d"][i_s][1] = round(vy, 3)

        # Sort corners strictly CW around v -> star-convex guaranteed non-self-intersecting
        arm_corners.sort(key=lambda item: item[0])
        ring_xz: list[Point2D] = []
        for _, px, pz in arm_corners:
            if not ring_xz or math.hypot(px - ring_xz[-1][0], pz - ring_xz[-1][1]) > 0.08:
                ring_xz.append((px, pz))
        if len(ring_xz) > 1 and math.hypot(ring_xz[0][0] - ring_xz[-1][0], ring_xz[0][1] - ring_xz[-1][1]) <= 0.08:
            ring_xz.pop()

        if len(ring_xz) >= 3:
            cx_c, cy_c = nd["chunk"]
            if island_mask.active_chunk_grid[cy_c, cx_c]:
                junction_hubs_by_chunk[(cx_c, cy_c)].append(
                    {
                        "node_id": nid,
                        "center": [vx, vy, vz],
                        "ring_xz": ring_xz,
                        "has_major": has_major,
                        "radius_m": round(hub_r, 2),
                        "degree": len(inc_g),
                    }
                )
                debug_junctions_by_chunk[(cx_c, cy_c)].append(
                    {"node_id": nid, "pos_world": [vx, vy, vz], "radius_m": round(hub_r, 2), "degree": len(inc_g)}
                )

    # 4. Clip edges to 500m chunks + build per-lane world splines + intersection Bezier connectors + sidewalk lines
    chunk_edges_raw: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    chunk_world_edges: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    chunk_lanes_raw: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    chunk_connectors_raw: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)
    sidewalk_segments_world: list[dict[str, Any]] = []

    edge_lane_refs: dict[int, dict[str, list[dict[str, Any]]]] = {}  # eid -> {"forward": [...], "backward": [...]}

    for e in edges:
        pts_w3d = e["pts_world_3d"]
        s_arr = e["s_arr"]
        L = e["total_len"]
        s0 = e["trim_start_m"]
        s1 = L - e["trim_end_m"]
        trimmed_w3d = _extract_subpolyline_3d(pts_w3d, s_arr, s0, s1)

        xs = [p[0] for p in pts_w3d]
        zs_w = [p[2] for p in pts_w3d]
        cx0, cy0 = proj.xz_to_chunk(min(xs), max(zs_w))
        cx1, cy1 = proj.xz_to_chunk(max(xs), min(zs_w))

        # Procedural sidewalk logical centerlines (for pedestrian nav_graph & shop access)
        hw_road = 0.5 * e["width_m"]
        base_walk_src = trimmed_w3d if len(trimmed_w3d) >= 2 else pts_w3d
        if e["sw_left_w"] > 0.0:
            sw_pts = _offset_polyline_3d(base_walk_src, -(hw_road + 0.5 * e["sw_left_w"]))
            for sp in sw_pts:
                sp[1] = round(sp[1] + sw_h, 3)
            sidewalk_segments_world.append(
                {
                    "edge_id": e["id"],
                    "osm_id": e["osm_id"],
                    "name": e["name"],
                    "side": "left",
                    "width_m": e["sw_left_w"],
                    "pts_world": sw_pts,
                }
            )
        if e["sw_right_w"] > 0.0:
            sw_pts = _offset_polyline_3d(base_walk_src, +(hw_road + 0.5 * e["sw_right_w"]))
            for sp in sw_pts:
                sp[1] = round(sp[1] + sw_h, 3)
            sidewalk_segments_world.append(
                {
                    "edge_id": e["id"],
                    "osm_id": e["osm_id"],
                    "name": e["name"],
                    "side": "right",
                    "width_m": e["sw_right_w"],
                    "pts_world": sw_pts,
                }
            )
        if e["is_shared_pedestrian"]:
            sidewalk_segments_world.append(
                {
                    "edge_id": e["id"],
                    "osm_id": e["osm_id"],
                    "name": e["name"],
                    "side": "shared",
                    "width_m": e["width_m"],
                    "pts_world": [list(p) for p in base_walk_src],
                }
            )

        # Build independent directional lane splines (right-hand drive Spain!)
        f_cnt = int(e["lanes_forward"])
        b_cnt = int(e["lanes_backward"])
        tot_lanes = max(1, f_cnt + b_cnt)
        lw_single = e["width_m"] / tot_lanes
        lane_src = trimmed_w3d if len(trimmed_w3d) >= 2 else pts_w3d
        fwd_recs: list[dict[str, Any]] = []
        bwd_recs: list[dict[str, Any]] = []

        # Slots from left (-tot/2) to right (+tot/2)
        for slot_idx in range(tot_lanes):
            right_off = (-0.5 * tot_lanes + slot_idx + 0.5) * lw_single
            l_pts = _offset_polyline_3d(lane_src, right_off)
            if len(l_pts) < 2:
                continue
            if slot_idx < b_cnt:
                # Backward lane travels to_node -> from_node
                l_pts_dir = list(reversed(l_pts))
                rec = {
                    "lane_id": f"ln_{e['id']}_b{slot_idx}",
                    "edge_id": e["id"],
                    "osm_id": e["osm_id"],
                    "highway": e["highway"],
                    "name": e["name"],
                    "direction": "backward",
                    "lane_index": slot_idx,
                    "width_m": round(lw_single, 2),
                    "maxspeed_kmh": e["maxspeed_kmh"],
                    "from_node_global": e["to_node"],
                    "to_node_global": e["from_node"],
                    "pts_world": l_pts_dir,
                }
                bwd_recs.append(rec)
            else:
                f_i = slot_idx - b_cnt
                rec = {
                    "lane_id": f"ln_{e['id']}_f{f_i}",
                    "edge_id": e["id"],
                    "osm_id": e["osm_id"],
                    "highway": e["highway"],
                    "name": e["name"],
                    "direction": "forward",
                    "lane_index": f_i,
                    "width_m": round(lw_single, 2),
                    "maxspeed_kmh": e["maxspeed_kmh"],
                    "from_node_global": e["from_node"],
                    "to_node_global": e["to_node"],
                    "pts_world": l_pts,
                }
                fwd_recs.append(rec)
        edge_lane_refs[e["id"]] = {"forward": fwd_recs, "backward": bwd_recs}

        # Clip topological road edge + trimmed visual geometry + lanes per overlapped chunk
        for cy in range(min(cy0, cy1), max(cy0, cy1) + 1):
            for cx in range(min(cx0, cx1), max(cx0, cx1) + 1):
                if not island_mask.active_chunk_grid[cy, cx]:
                    continue
                cxmin, czmin, cxmax, czmax = proj.chunk_bounds_xz(cx, cy)
                ccx, ccz = proj.chunk_center_xz(cx, cy)

                # Full topological runs for road_graph.json + crosswalk snapping
                full_runs = clip_polyline3d_to_rect_xz(pts_w3d, cxmin, czmin, cxmax, czmax)
                for run_w_raw in full_runs:
                    run_w = _lift_clipped_run(run_w_raw, terrain, e["structure"], clearance_m=asphalt_clr)
                    len_m = sum(
                        math.hypot(run_w[j + 1][0] - run_w[j][0], run_w[j + 1][2] - run_w[j][2])
                        for j in range(len(run_w) - 1)
                    )
                    if len_m < 0.05:
                        continue
                    run_loc = [[round(p[0] - ccx, 3), round(p[1], 3), round(p[2] - ccz, 3)] for p in run_w]
                    chunk_edges_raw[(cx, cy)].append(
                        {
                            "global_edge_id": e["id"],
                            "osm_id": e["osm_id"],
                            "name": e["name"],
                            "ref": e["ref"],
                            "highway": e["highway"],
                            "tier": e["tier"],
                            "oneway": e["oneway"],
                            "lanes": e["lanes"],
                            "lanes_forward": e["lanes_forward"],
                            "lanes_backward": e["lanes_backward"],
                            "width_m": e["width_m"],
                            "maxspeed_kmh": e["maxspeed_kmh"],
                            "structure": e["structure"],
                            "surface": e["surface"],
                            "is_roundabout": e["is_roundabout"],
                            "is_shared_pedestrian": e["is_shared_pedestrian"],
                            "sw_left_w": e["sw_left_w"],
                            "sw_right_w": e["sw_right_w"],
                            "length_m": round(len_m, 2),
                            "points_local": run_loc,
                            "mesh_runs_local": [],
                        }
                    )
                    chunk_world_edges[(cx, cy)].append(
                        {
                            "edge_idx": len(chunk_edges_raw[(cx, cy)]) - 1,
                            "osm_id": e["osm_id"],
                            "name": e["name"],
                            "structure": e["structure"],
                            "width_m": e["width_m"],
                            "pts_world": run_w,
                        }
                    )

                # Trimmed runs for overlap-free road asphalt + sidewalk geometry
                if len(trimmed_w3d) >= 2:
                    vis_runs = clip_polyline3d_to_rect_xz(trimmed_w3d, cxmin, czmin, cxmax, czmax)
                    if vis_runs and chunk_edges_raw[(cx, cy)]:
                        # Store visual runs attached to same metadata via separate render list
                        for v_run_raw in vis_runs:
                            v_run = _lift_clipped_run(v_run_raw, terrain, e["structure"], clearance_m=asphalt_clr)
                            v_loc = [[round(p[0] - ccx, 3), round(p[1], 3), round(p[2] - ccz, 3)] for p in v_run]
                            chunk_edges_raw[(cx, cy)][-1]["mesh_runs_local"].append(v_loc)

                # Directional lane splines clipped to chunk
                for ln in (*fwd_recs, *bwd_recs):
                    l_runs = clip_polyline3d_to_rect_xz(ln["pts_world"], cxmin, czmin, cxmax, czmax)
                    for l_run in l_runs:
                        if len(l_run) < 2:
                            continue
                        l_loc = [[round(p[0] - ccx, 3), round(p[1], 3), round(p[2] - ccz, 3)] for p in l_run]
                        chunk_lanes_raw[(cx, cy)].append(
                            {
                                "lane_id": ln["lane_id"],
                                "edge_id": ln["edge_id"],
                                "osm_id": ln["osm_id"],
                                "highway": ln["highway"],
                                "name": ln["name"],
                                "direction": ln["direction"],
                                "lane_index": ln["lane_index"],
                                "width_m": ln["width_m"],
                                "maxspeed_kmh": ln["maxspeed_kmh"],
                                "from_node_global": ln["from_node_global"],
                                "to_node_global": ln["to_node_global"],
                                "points_local": l_loc,
                                "pts_world": l_run,
                            }
                        )

    # 5. Build intersection lane-to-lane Bezier connectors at every junction node (degree >= 2)
    total_connectors = 0
    for nd in nodes:
        inc_all = nd["incident_all"]
        if len(inc_all) < 2:
            continue
        nid = nd["id"]
        cx_c, cy_c = nd["chunk"]
        if not island_mask.active_chunk_grid[cy_c, cx_c]:
            continue
        ccx, ccz = proj.chunk_center_xz(cx_c, cy_c)

        in_lanes: list[dict[str, Any]] = []
        out_lanes: list[dict[str, Any]] = []
        for ei, _ in inc_all:
            refs = edge_lane_refs.get(ei)
            if not refs:
                continue
            for ln in (*refs["forward"], *refs["backward"]):
                if ln["to_node_global"] == nid:
                    in_lanes.append(ln)
                if ln["from_node_global"] == nid:
                    out_lanes.append(ln)

        for iln in in_lanes:
            p0 = iln["pts_world"][-1]
            p_prev = iln["pts_world"][-2]
            in_dx, in_dz = p0[0] - p_prev[0], p0[2] - p_prev[2]
            in_l = math.hypot(in_dx, in_dz)
            if in_l < 1e-4:
                continue
            in_ux, in_uz = in_dx / in_l, in_dz / in_l

            for oln in out_lanes:
                p2 = oln["pts_world"][0]
                p_next = oln["pts_world"][1]
                out_dx, out_dz = p_next[0] - p2[0], p_next[2] - p2[2]
                out_l = math.hypot(out_dx, out_dz)
                if out_l < 1e-4:
                    continue
                out_ux, out_uz = out_dx / out_l, out_dz / out_l

                dot = in_ux * out_ux + in_uz * out_uz
                # Skip strict U-turn back onto exact opposite direction on same road edge
                if iln["edge_id"] == oln["edge_id"] and dot < -0.80:
                    continue
                if dot < -0.94 and len(out_lanes) > 1:
                    continue

                cross_y = in_ux * out_uz - in_uz * out_ux
                if dot > 0.72:
                    ttype = "straight"
                elif cross_y > 0.0:
                    ttype = "right"
                else:
                    ttype = "left"

                pc = [nd["x"], 0.5 * (p0[1] + p2[1]), nd["z"]]
                bez_w = _eval_quad_bezier_3d(p0, pc, p2, steps=4)
                bez_loc = [[round(p[0] - ccx, 3), round(p[1], 3), round(p[2] - ccz, 3)] for p in bez_w]
                chunk_connectors_raw[(cx_c, cy_c)].append(
                    {
                        "junction_node_id": nid,
                        "junction_degree": len(inc_all),
                        "from_lane_id": iln["lane_id"],
                        "to_lane_id": oln["lane_id"],
                        "turn_type": ttype,
                        "points_local": bez_loc,
                        "pts_world": bez_w,
                    }
                )
                total_connectors += 1

    # 6. Export per-chunk road_graph.json, lane_graph.json, and collect decoupled boolean/bridge descriptors
    total_chunk_edges = 0
    total_lanes_emitted = 0
    chunks_with_roads = 0
    debug_road_by_chunk: dict[tuple[int, int], dict[str, Any]] = {}
    bridge_tunnel_edges_by_chunk: dict[tuple[int, int], list[dict[str, Any]]] = defaultdict(list)

    for cx, cy in island_mask.active_chunks:
        edges_raw = chunk_edges_raw.get((cx, cy), [])
        lanes_c = chunk_lanes_raw.get((cx, cy), [])
        conns_c = chunk_connectors_raw.get((cx, cy), [])
        junc_dbg = debug_junctions_by_chunk.get((cx, cy), [])
        ccx, ccz = proj.chunk_center_xz(cx, cy)

        chunk_dir = out_dir / "chunks" / f"c_{cx:02d}_{cy:02d}"
        chunk_dir.mkdir(parents=True, exist_ok=True)

        nodes_dict: dict[tuple[float, float], int] = {}
        nodes_list: list[dict[str, Any]] = []
        node_degree: Counter[int] = Counter()
        edges_json: list[dict[str, Any]] = []

        def get_node(p_loc: list[float]) -> int:
            k = (round(p_loc[0], 2), round(p_loc[2], 2))
            idx = nodes_dict.get(k)
            if idx is None:
                idx = len(nodes_list)
                nodes_dict[k] = idx
                on_border = abs(abs(p_loc[0]) - 250.0) <= 0.25 or abs(abs(p_loc[2]) - 250.0) <= 0.25
                nodes_list.append({"id": idx, "pos_local": p_loc, "is_chunk_border": on_border})
            return idx

        for e_idx, er in enumerate(edges_raw):
            pts_l = er["points_local"]
            u_id = get_node(pts_l[0])
            v_id = get_node(pts_l[-1])
            node_degree[u_id] += 1
            node_degree[v_id] += 1

            edges_json.append(
                {
                    "id": f"e_{cx:02d}_{cy:02d}_{e_idx:04d}",
                    "global_edge_id": er["global_edge_id"],
                    "from_node": u_id,
                    "to_node": v_id,
                    "osm_id": er["osm_id"],
                    "name": er["name"],
                    "ref": er["ref"],
                    "highway": er["highway"],
                    "tier": er["tier"],
                    "oneway": er["oneway"],
                    "lanes": er["lanes"],
                    "lanes_forward": er["lanes_forward"],
                    "lanes_backward": er["lanes_backward"],
                    "width_m": er["width_m"],
                    "maxspeed_kmh": er["maxspeed_kmh"],
                    "structure": er["structure"],
                    "surface": er["surface"],
                    "is_roundabout": er["is_roundabout"],
                    "is_shared_pedestrian": er["is_shared_pedestrian"],
                    "length_m": er["length_m"],
                    "spline_points_local": pts_l,
                }
            )

            if er["structure"] in ("bridge", "tunnel") and er["mesh_runs_local"]:
                bridge_tunnel_edges_by_chunk[(cx, cy)].append(
                    {
                        "tier": er["tier"],
                        "highway": er["highway"],
                        "structure": er["structure"],
                        "width_m": er["width_m"],
                        "runs_local": er["mesh_runs_local"],
                    }
                )

        for nd in nodes_list:
            nd["degree"] = int(node_degree[nd["id"]])
            nd["is_intersection"] = nd["degree"] >= 3

        total_chunk_edges += len(edges_json)
        if edges_json:
            chunks_with_roads += 1

        rg_doc = {
            "chunk": [cx, cy],
            "chunk_center_world_xz": [ccx, ccz],
            "node_count": len(nodes_list),
            "edge_count": len(edges_json),
            "nodes": nodes_list,
            "edges": edges_json,
        }
        (chunk_dir / "road_graph.json").write_text(json.dumps(rg_doc, ensure_ascii=False), encoding="utf-8")

        lanes_json = [{k: v for k, v in l.items() if k != "pts_world"} for l in lanes_c]
        conns_json = [{k: v for k, v in c.items() if k != "pts_world"} for c in conns_c]
        total_lanes_emitted += len(lanes_json)
        lg_doc = {
            "chunk": [cx, cy],
            "chunk_center_world_xz": [ccx, ccz],
            "lane_count": len(lanes_json),
            "junction_count": len(junc_dbg),
            "connector_count": len(conns_json),
            "lanes": lanes_json,
            "junction_nodes": [
                {
                    "node_id": j["node_id"],
                    "pos_local": [round(j["pos_world"][0] - ccx, 3), round(j["pos_world"][1], 3), round(j["pos_world"][2] - ccz, 3)],
                    "radius_m": j["radius_m"],
                    "degree": j["degree"],
                }
                for j in junc_dbg
            ],
            "connectors": conns_json,
        }
        (chunk_dir / "lane_graph.json").write_text(json.dumps(lg_doc, ensure_ascii=False), encoding="utf-8")

        debug_road_by_chunk[(cx, cy)] = {
            "lanes": lanes_json,
            "connectors": conns_json,
            "junction_nodes": lg_doc["junction_nodes"],
        }

    road_boolean_inputs = {
        "global_edges": edges,
        "sidewalk_strip_masks": road_net.sidewalk_strip_masks,
        "junction_hubs_world": junction_hubs_world,
        "bridge_tunnel_edges_by_chunk": bridge_tunnel_edges_by_chunk,
        "parking_apron_polys": road_net.parking_apron_polys,
        "median_fill_polys": road_net.median_fill_polys,
        "median_fill_is_major": road_net.median_fill_is_major,
        "median_divider_lines": road_net.median_divider_lines,
        "median_dashed_lines": road_net.median_dashed_lines,
    }
    summary = {
        **road_net.pre_stats,
        "total_chunk_clipped_edges": total_chunk_edges,
        "chunks_with_roads": chunks_with_roads,
        "junction_hubs_total": sum(len(v) for v in junction_hubs_by_chunk.values()),
        "chunk_lanes_total": total_lanes_emitted,
        "junction_connectors_total": total_connectors,
        "sidewalk_segments_world_count": len(sidewalk_segments_world),
    }
    return chunk_world_edges, sidewalk_segments_world, debug_road_by_chunk, road_boolean_inputs, summary

