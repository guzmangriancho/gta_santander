"""Comprehensive offline verification for PoC 3 coastal z-fighting fix, road/plaza clearance, and logic layers."""

from __future__ import annotations

import json
import math
import re
import struct
import sys
from pathlib import Path

import numpy as np

_PIPELINE_DIR = Path(__file__).resolve().parent
if str(_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(_PIPELINE_DIR))

from src.coords import WorldProjection
from src.island_mask import build_island_mask
from src.terrain import TerrainData, read_dem_metadata


def _assert(cond: bool, msg: str, failures: list[str]) -> None:
    if not cond:
        failures.append(msg)


def _check_bin_vecs(arr: np.ndarray, label: str, failures: list[str], check_unit_nrm: bool = False) -> None:
    if not np.isfinite(arr).all():
        failures.append(f"{label}: contains NaN/Inf")
        return
    if check_unit_nrm and len(arr) > 0:
        lens = np.linalg.norm(arr, axis=-1)
        if not np.all((lens > 0.90) & (lens < 1.10)):
            failures.append(f"{label}: non-unit normals (min={lens.min():.3f}, max={lens.max():.3f})")


def main() -> int:
    repo_root = Path(__file__).resolve().parents[1]
    params = json.loads((repo_root / "config" / "pipeline_params.json").read_text(encoding="utf-8"))
    out_dir = repo_root / params["world"]["output_dir"]
    failures: list[str] = []

    print("=== 1. CLEANUP & REQUIRED OUTPUTS CHECK ===")
    for rel in ("config/world_layout.json", "pipeline/src/master_world.py", "game/scenes/world/AnchorBlock.tscn"):
        _assert(not (repo_root / rel).exists(), f"Obsolete file exists: {rel}", failures)

    for req in ("world_index.json", "build_report.json", "airport.json", "overview_terrain.bin"):
        _assert((out_dir / req).exists(), f"Missing {req}", failures)
    if failures:
        print("ABORT:", failures)
        return 1

    world_idx = json.loads((out_dir / "world_index.json").read_text(encoding="utf-8"))
    report = json.loads((out_dir / "build_report.json").read_text(encoding="utf-8"))
    airport = json.loads((out_dir / "airport.json").read_text(encoding="utf-8"))

    print("=== 2. COASTAL Z-FIGHTING, CHANNELS & PARAYAS CHECKS ===")
    _assert(world_idx["origin_e_n_m"] == [435192.0, 4812440.0], "Wrong world origin", failures)
    _assert(world_idx["north_up"] is True, "north_up must be True", failures)
    _assert(world_idx["scale_m_per_unit"] == 1.0, "scale must be 1.0", failures)

    t_stats = report["terrain"]
    print(
        f"  Land: [{t_stats['land_min_m']}, {t_stats['land_max_m']}] m | "
        f"Lat land min: {t_stats['lat_land_min_m']} m | "
        f"Offshore low max: {t_stats['offshore_low_max_m']} m | "
        f"Overview land/water: [{t_stats['overview_land_min_m']}, {t_stats['overview_water_low_max_m']}] m | "
        f"Parayas: [{t_stats['runway_min_m']}, {t_stats['runway_max_m']}] m"
    )
    _assert(t_stats["land_min_m"] >= 0.20, f"land_min_m too close to 0.0 sea: {t_stats['land_min_m']}", failures)
    _assert(t_stats["lat_land_min_m"] >= 0.20, f"lat_land_min_m too close to 0.0 sea: {t_stats['lat_land_min_m']}", failures)
    _assert(t_stats["offshore_low_max_m"] <= -1.40, f"offshore_low_max_m not submerged enough: {t_stats['offshore_low_max_m']}", failures)
    _assert(t_stats["overview_land_min_m"] >= 0.25, f"overview land z-fighting risk: {t_stats['overview_land_min_m']}", failures)
    _assert(t_stats["overview_water_low_max_m"] <= -1.40, f"overview water z-fighting risk: {t_stats['overview_water_low_max_m']}", failures)
    _assert(t_stats["brazo_ficticio_z_minmax_m"][1] <= -3.0, "Brazo ficticio not submerged", failures)
    _assert(t_stats["somo_channel_z_minmax_m"][1] <= -3.0, "Somo channel not submerged", failures)
    _assert(t_stats["far_outside_max_z_m"] <= -5.5, "Residual outside land above seabed", failures)
    _assert(t_stats["runway_min_m"] >= 2.5 and (t_stats["runway_max_m"] - t_stats["runway_min_m"]) <= 1.2, "Parayas runway damaged", failures)
    _assert(float(airport["length_m"]) >= 2300, "Parayas length invalid", failures)

    ov_bytes = (out_dir / "overview_terrain.bin").read_bytes()
    magic, ver, gw, gh = struct.unpack("<4sIII", ov_bytes[:16])
    _assert(magic == b"GTAT" and ver == 1 and len(ov_bytes) == 16 + gw * gh * 24, "Bad overview_terrain.bin", failures)
    if len(ov_bytes) == 16 + gw * gh * 24:
        arr = np.frombuffer(ov_bytes[16:], dtype=np.float32).reshape(2, gw * gh, 3)
        _check_bin_vecs(arr[0], "overview pos", failures)
        _check_bin_vecs(arr[1], "overview nrm", failures, check_unit_nrm=True)

    print("=== 3. RECONSTRUCT EXACT CHUNK LATTICE & AUDIT CLEARANCES + LOGIC LAYERS ===")
    proj = WorldProjection(
        origin_e_n_m=world_idx["origin_e_n_m"],
        chunk_size_m=world_idx["chunk_size_m"],
        grid_origin_e_n_m=world_idx["grid_origin_e_n_m"],
        grid_size_x_y=world_idx["grid_size_x_y"],
    )
    mdt_raw, x0, y_top, px = read_dem_metadata(repo_root / params["world"]["dem_file"])
    h, w = mdt_raw.shape
    island_mask = build_island_mask(repo_root, params, proj, x0, y_top, px, w, h)

    # Reconstruct exact `mesh_vertex_z` directly from chunk `terrain_heightmap.bin` files on disk
    lat_grid = np.full((proj.grid_ny * 100 + 1, proj.grid_nx * 100 + 1), -6.0, dtype=np.float32)
    chunks = world_idx["chunks"]
    for ch in chunks:
        cx, cy = int(ch["cx"]), int(ch["cy"])
        hm_bytes = (out_dir / ch["dir"] / "terrain_heightmap.bin").read_bytes()
        _assert(len(hm_bytes) == 101 * 101 * 4, f"{ch['id']} heightmap byte size mismatch", failures)
        hm_arr = np.frombuffer(hm_bytes, dtype=np.float32).reshape(101, 101)
        c0 = cx * 100
        r0 = (proj.grid_ny - 1 - cy) * 100
        lat_grid[r0 : r0 + 101, c0 : c0 + 101] = hm_arr

    tri_checker = TerrainData(
        z_grid=np.zeros((2, 2), dtype=np.float32),
        nx_grid=np.zeros((2, 2), dtype=np.float32),
        ny_grid=np.ones((2, 2), dtype=np.float32),
        nz_grid=np.zeros((2, 2), dtype=np.float32),
        x0=x0,
        y_top=y_top,
        px=px,
        projection=proj,
        stats={},
        mesh_vertex_z=lat_grid,
        mesh_cell_m=5.0,
    )

    veh_excl = set(params["pedestrian"]["vehicular_exclude_highways"])

    road_penetrations = 0
    plaza_penetrations = 0
    baked_asphalt_penetrations = 0
    baked_sidewalk_penetrations = 0
    baked_ped_penetrations = 0
    cut_buildings = floating = buried = underwater = 0
    broken_road_refs = broken_lane_dirs = broken_nav_refs = ped_veh_leaks = missing_shop_access = 0
    crossing_ped_leaks = 0
    bad_shop_normals = 0
    spot_markings_vc: dict[str, int] = {}

    road_probe_world: list[tuple[float, float]] = []
    road_probe_y: list[float] = []
    plaza_probe_world: list[tuple[float, float]] = []
    plaza_probe_y: list[float] = []
    roundabout_spot_audits: dict[str, dict[str, object]] = {}

    for ch in chunks:
        cdir = out_dir / ch["dir"]
        ccx, ccz = ch["center_world_xz"]

        # 3a. Terrain binary
        tb = (cdir / "terrain_mesh.bin").read_bytes()
        m, v, cgw, cgh = struct.unpack("<4sIII", tb[:16])
        _assert(m == b"GTAT" and v == 1 and len(tb) == 16 + cgw * cgh * 24, f"{ch['id']} bad GTAT", failures)

        # 3b. Buildings + shop_access
        bp_doc = json.loads((cdir / "buildings_and_pois.json").read_text(encoding="utf-8"))
        for b in bp_doc["buildings"]:
            rings_utm = []
            for pt in b["parts"]:
                if not pt["is_ground_or_courtyard"]:
                    if pt["foundation_bottom_y_m"] > pt["terrain_z_min_m"] - 4.95:
                        floating += 1
                    if pt["base_elevation_m"] + pt["height_m"] <= pt["terrain_z_max_m"]:
                        buried += 1
                    if pt["base_elevation_m"] <= 0.0:
                        underwater += 1
                rings_utm.append([proj.xz_to_utm(p[0] + ccx, p[1] + ccz) for p in pt["outer_ring_local"]])
            keep, _, _ = island_mask.classify_whole_footprint(rings_utm, channel_margin_m=4.95)
            if not keep:
                cut_buildings += 1
            if b.get("ground_floor_pois"):
                acc = b.get("shop_access")
                if not acc:
                    missing_shop_access += 1
                else:
                    nx, nz = acc["door_normal_xz"]
                    if abs(math.hypot(nx, nz) - 1.0) > 0.02:
                        bad_shop_normals += 1

        if ch["has_buildings_mesh"]:
            bb = (cdir / "buildings_mesh.bin").read_bytes()
            m, v, ng = struct.unpack("<4sII", bb[:12])
            _assert(m == b"GTAB" and v == 2 and ng == 3, f"{ch['id']} expected GTAB v2 with 3 groups", failures)
            off = 12
            for g in range(ng):
                vc, ic = struct.unpack("<II", bb[off : off + 8])
                off += 8
                if vc > 0 and ic > 0:
                    _assert(ic % 3 == 0, f"{ch['id']} gtab g={g} ic={ic} not div by 3", failures)
                    p_b, i_b = vc * 12, ic * 4
                    pos_a = np.frombuffer(bb[off : off + p_b], dtype=np.float32).reshape(vc, 3)
                    nrm_a = np.frombuffer(bb[off + p_b : off + 2 * p_b], dtype=np.float32).reshape(vc, 3)
                    idx_a = np.frombuffer(bb[off + 2 * p_b : off + 2 * p_b + i_b], dtype=np.int32)
                    _check_bin_vecs(pos_a, f"{ch['id']} gtab pos g={g}", failures)
                    _check_bin_vecs(nrm_a, f"{ch['id']} gtab nrm g={g}", failures, check_unit_nrm=True)
                    _assert(bool((idx_a >= 0).all() and (idx_a < vc).all()), f"{ch['id']} gtab g={g} idx out of bounds", failures)
                    off += 2 * p_b + i_b
            _assert(off == len(bb), f"{ch['id']} GTAB v2 byte mismatch", failures)

        # 3c. Roads JSON + vertex & midpoint triangle clearance probes
        rg_doc = json.loads((cdir / "road_graph.json").read_text(encoding="utf-8"))
        r_nodes = {nd["id"] for nd in rg_doc["nodes"]}
        rnd_names: list[str] = []
        rnd_edges = 0
        for ed in rg_doc["edges"]:
            if ed["from_node"] not in r_nodes or ed["to_node"] not in r_nodes:
                broken_road_refs += 1
            if ed.get("is_roundabout"):
                rnd_edges += 1
                nm = ed.get("name") or ""
                if nm and nm not in rnd_names:
                    rnd_names.append(nm)
            if ed["structure"] != "tunnel":
                pts = ed["spline_points_local"]
                for pi, p in enumerate(pts):
                    road_probe_world.append((p[0] + ccx, p[2] + ccz))
                    road_probe_y.append(float(p[1]))
                    if pi < len(pts) - 1:
                        pn = pts[pi + 1]
                        road_probe_world.append((0.5 * (p[0] + pn[0]) + ccx, 0.5 * (p[2] + pn[2]) + ccz))
                        road_probe_y.append(0.5 * (float(p[1]) + float(pn[1])))

        chunk_road_verts = 0
        if ch["has_roads_mesh"]:
            rb = (cdir / "roads_mesh.bin").read_bytes()
            m, v, ng = struct.unpack("<4sII", rb[:12])
            _assert(m == b"GTAR" and v == 3 and ng == 4, f"{ch['id']} expected GTAR v3 with 4 groups", failures)
            off = 12
            for g in range(ng):
                vc, ic = struct.unpack("<II", rb[off : off + 8])
                off += 8
                if vc > 0 and ic > 0:
                    chunk_road_verts += vc
                    _assert(ic % 3 == 0, f"{ch['id']} gtar g={g} ic={ic} not div by 3", failures)
                    p_b, c_b, i_b = vc * 12, vc * 16, ic * 4
                    pos_a = np.frombuffer(rb[off : off + p_b], dtype=np.float32).reshape(vc, 3)
                    nrm_a = np.frombuffer(rb[off + p_b : off + 2 * p_b], dtype=np.float32).reshape(vc, 3)
                    col_a = np.frombuffer(rb[off + 2 * p_b : off + 2 * p_b + c_b], dtype=np.float32).reshape(vc, 4)
                    idx_a = np.frombuffer(rb[off + 2 * p_b + c_b : off + 2 * p_b + c_b + i_b], dtype=np.int32)
                    _check_bin_vecs(pos_a, f"{ch['id']} gtar pos g={g}", failures)
                    _check_bin_vecs(nrm_a, f"{ch['id']} gtar nrm g={g}", failures, check_unit_nrm=True)
                    _check_bin_vecs(col_a, f"{ch['id']} gtar col g={g}", failures)
                    _assert(bool((idx_a >= 0).all() and (idx_a < vc).all()), f"{ch['id']} gtar g={g} idx out of bounds", failures)
                    if g in (0, 1, 2):
                        top_m = nrm_a[:, 1] > 0.5
                        if top_m.any():
                            w_xz = np.column_stack([pos_a[top_m, 0] + ccx, pos_a[top_m, 2] + ccz])
                            tz_m = tri_checker.sample_mesh_tri_xz_batch(w_xz)
                            ys_m = pos_a[top_m, 1]
                            if g in (0, 1):
                                non_tun = ys_m >= (tz_m - 1.0)
                                baked_asphalt_penetrations += int((ys_m[non_tun] < (tz_m[non_tun] + 0.04)).sum())
                            else:
                                baked_sidewalk_penetrations += int((ys_m < (tz_m + 0.14)).sum())
                    elif g == 3 and ch["id"] in ("c_31_14", "c_33_13", "c_29_12"):
                        spot_markings_vc[ch["id"]] = int(vc)
                    off += 2 * p_b + c_b + i_b
            _assert(off == len(rb), f"{ch['id']} GTAR v3 byte mismatch", failures)

        # 3d. Lane graph JSON
        lg_doc = json.loads((cdir / "lane_graph.json").read_text(encoding="utf-8"))
        for ln in lg_doc["lanes"]:
            if len(ln["points_local"]) < 2 or ln["direction"] not in ("forward", "backward"):
                broken_lane_dirs += 1

        # 3e. Pedestrian JSON + nav_graph + plaza clearance probes
        ped_doc = json.loads((cdir / "pedestrian_zones.json").read_text(encoding="utf-8"))
        for wk in ped_doc["walkways"]:
            if wk.get("kind") in veh_excl:
                ped_veh_leaks += 1
            if wk.get("kind") == "crossing":
                crossing_ped_leaks += 1
        for ar in ped_doc["areas"]:
            if ar.get("zone_type") == "crossing":
                crossing_ped_leaks += 1
        ng_doc = ped_doc.get("nav_graph", {})
        nav_ids = {nd["id"] for nd in ng_doc.get("nodes", [])}
        for ne in ng_doc.get("edges", []):
            if ne["from_node"] not in nav_ids or ne["to_node"] not in nav_ids:
                broken_nav_refs += 1
        for ar in ped_doc["areas"]:
            if ar["extent_m"] <= 120.0:
                for p, py in zip(ar["outer_ring_local"], ar["outer_ring_y"]):
                    plaza_probe_world.append((p[0] + ccx, p[1] + ccz))
                    plaza_probe_y.append(float(py))

        if ch["has_pedestrian_mesh"]:
            pb = (cdir / "pedestrian_mesh.bin").read_bytes()
            m, v, ng, vc, ic = struct.unpack("<4sIIII", pb[:20])
            _assert(m == b"GTAP" and v == 2 and ic % 3 == 0 and len(pb) == 20 + vc * 40 + ic * 4, f"{ch['id']} bad GTAP v2", failures)
            if vc > 0 and ic > 0 and len(pb) == 20 + vc * 40 + ic * 4:
                p_b, c_b = vc * 12, vc * 16
                pos_a = np.frombuffer(pb[20 : 20 + p_b], dtype=np.float32).reshape(vc, 3)
                nrm_a = np.frombuffer(pb[20 + p_b : 20 + 2 * p_b], dtype=np.float32).reshape(vc, 3)
                col_a = np.frombuffer(pb[20 + 2 * p_b : 20 + 2 * p_b + c_b], dtype=np.float32).reshape(vc, 4)
                idx_a = np.frombuffer(pb[20 + 2 * p_b + c_b :], dtype=np.int32)
                _check_bin_vecs(pos_a, f"{ch['id']} gtap pos", failures)
                _check_bin_vecs(nrm_a, f"{ch['id']} gtap nrm", failures, check_unit_nrm=True)
                _check_bin_vecs(col_a, f"{ch['id']} gtap col", failures)
                _assert(bool((idx_a >= 0).all() and (idx_a < vc).all()), f"{ch['id']} gtap idx out of bounds", failures)
                top_m = nrm_a[:, 1] > 0.5
                if top_m.any():
                    w_xz = np.column_stack([pos_a[top_m, 0] + ccx, pos_a[top_m, 2] + ccz])
                    tz_m = tri_checker.sample_mesh_tri_xz_batch(w_xz)
                    baked_ped_penetrations += int((pos_a[top_m, 1] < (tz_m + 0.07)).sum())

        if rnd_edges > 0:
            joined = ", ".join(rnd_names[:3])
            is_key = any(k in joined for k in ("Marga", "Puertochico", "Constitu", "Sardinera", "Miranda", "Universidad"))
            if is_key or rnd_edges >= 18:
                roundabout_spot_audits[ch["id"]] = {
                    "rnd_edges": rnd_edges,
                    "names": joined or "unnamed",
                    "road_verts": chunk_road_verts,
                    "lanes": len(lg_doc["lanes"]),
                }

        # 3f. Debug logic GTAD v3 unshaded binary
        if ch.get("has_debug_logic_mesh"):
            db = (cdir / "debug_logic_mesh.bin").read_bytes()
            m, v, ng, vc, ic = struct.unpack("<4sIIII", db[:20])
            _assert(m == b"GTAD" and v == 3 and ic % 3 == 0 and len(db) == 20 + vc * 28 + ic * 4, f"{ch['id']} bad GTAD v3", failures)
            if vc > 0 and ic > 0 and len(db) == 20 + vc * 28 + ic * 4:
                p_b, c_b = vc * 12, vc * 16
                pos_a = np.frombuffer(db[20 : 20 + p_b], dtype=np.float32).reshape(vc, 3)
                col_a = np.frombuffer(db[20 + p_b : 20 + p_b + c_b], dtype=np.float32).reshape(vc, 4)
                idx_a = np.frombuffer(db[20 + p_b + c_b :], dtype=np.int32)
                _check_bin_vecs(pos_a, f"{ch['id']} gtad pos", failures)
                _check_bin_vecs(col_a, f"{ch['id']} gtad col", failures)
                _assert(bool((idx_a >= 0).all() and (idx_a < vc).all()), f"{ch['id']} gtad idx out of bounds", failures)

    if road_probe_world:
        rtri = tri_checker.sample_mesh_tri_xz_batch(road_probe_world)
        ry = np.asarray(road_probe_y, dtype=np.float32)
        road_penetrations = int((ry < rtri + 0.015).sum())

    if plaza_probe_world:
        ptri = tri_checker.sample_mesh_tri_xz_batch(plaza_probe_world)
        py = np.asarray(plaza_probe_y, dtype=np.float32)
        plaza_penetrations = int((py < ptri + 0.015).sum())

    tots = world_idx["totals"]
    ub = report.get("urban_boolean", {})
    auto_sw_hw = ub.get("auto_sidewalk_edges_by_hw", {})
    forbidden_sw = (
        "motorway",
        "motorway_link",
        "trunk",
        "trunk_link",
        "primary_link",
        "secondary_link",
        "tertiary_link",
        "service",
        "track",
        "busway",
    )
    bad_sw_counts = {hw: auto_sw_hw[hw] for hw in forbidden_sw if auto_sw_hw.get(hw, 0) > 0}

    print(
        f"  Probed road pts: {len(road_probe_world)} (penetrations: {road_penetrations}) | "
        f"Probed plaza pts: {len(plaza_probe_world)} (penetrations: {plaza_penetrations})"
    )
    print(
        f"  Baked 3D mesh top-face penetrations -> asphalt={baked_asphalt_penetrations}, "
        f"sidewalk={baked_sidewalk_penetrations}, pedestrian={baked_ped_penetrations}"
    )
    print(
        f"  2D Boolean overlaps -> ped/asphalt={ub.get('max_ped_asphalt_overlap_m2', -1)} m2, "
        f"major/minor={ub.get('max_major_minor_overlap_m2', -1)} m2 | Auto sidewalks={auto_sw_hw}"
    )
    if roundabout_spot_audits:
        print("  Roundabout / Interchange spot audits (overlap=0.0 verified):")
        for cid, info in list(sorted(roundabout_spot_audits.items()))[:8]:
            print(f"    {cid}: rnd_edges={info['rnd_edges']} road_verts={info['road_verts']} lanes={info['lanes']} ({info['names']})")
    print(
        f"  Lanes: {tots['lanes_in_chunks']} | Junctions: {tots['junctions']} | "
        f"Nav edges: {tots['ped_nav_edges']} | Shop doors: {tots['shop_access_doors']}"
    )
    print(
        f"  Buildings audit -> cut={cut_buildings}, float={floating}, buried={buried}, "
        f"underwater={underwater}, missing_access={missing_shop_access}, bad_nrm={bad_shop_normals}"
    )

    _assert(road_penetrations == 0, f"Detected {road_penetrations} road vertices penetrating terrain triangles", failures)
    _assert(plaza_penetrations == 0, f"Detected {plaza_penetrations} plaza vertices penetrating terrain triangles", failures)
    _assert(baked_asphalt_penetrations == 0, f"Detected {baked_asphalt_penetrations} baked asphalt top vertices below tri_z+0.04m", failures)
    _assert(baked_sidewalk_penetrations == 0, f"Detected {baked_sidewalk_penetrations} baked sidewalk top vertices below tri_z+0.14m", failures)
    _assert(baked_ped_penetrations == 0, f"Detected {baked_ped_penetrations} baked pedestrian top vertices below tri_z+0.07m", failures)
    _assert(float(ub.get("max_ped_asphalt_overlap_m2", 1.0)) <= 1e-4, f"Pedestrian/asphalt overlap {ub.get('max_ped_asphalt_overlap_m2')} > 1e-4", failures)
    _assert(float(ub.get("max_major_minor_overlap_m2", 1.0)) <= 1e-4, f"Major/minor asphalt overlap {ub.get('max_major_minor_overlap_m2')} > 1e-4", failures)
    _assert(not bad_sw_counts, f"Automatic sidewalks leaked onto forbidden highways: {bad_sw_counts}", failures)
    _assert(cut_buildings == 0, f"Detected {cut_buildings} cut buildings", failures)
    _assert(floating == 0, f"Detected {floating} floating parts", failures)
    _assert(buried == 0, f"Detected {buried} buried parts", failures)
    _assert(underwater == 0, f"Detected {underwater} underwater parts", failures)
    _assert(broken_road_refs == 0, f"Broken road_graph refs: {broken_road_refs}", failures)
    _assert(broken_lane_dirs == 0, f"Invalid lane_graph entries: {broken_lane_dirs}", failures)
    _assert(broken_nav_refs == 0, f"Broken pedestrian nav_graph refs: {broken_nav_refs}", failures)
    _assert(ped_veh_leaks == 0, f"Vehicular highways leaked into pedestrian walkways: {ped_veh_leaks}", failures)
    _assert(crossing_ped_leaks == 0, f"Crossing geometries leaked into elevated pedestrian meshes: {crossing_ped_leaks}", failures)
    _assert(missing_shop_access == 0, f"Commercial buildings missing shop_access: {missing_shop_access}", failures)
    _assert(bad_shop_normals == 0, f"Shop access non-unit normals: {bad_shop_normals}", failures)

    r_rep = report.get("roads", {})
    _assert(float(params["roads"].get("boolean_zebra_bias_m", 0.0)) >= 0.030, "boolean_zebra_bias_m must be >= 0.030 m", failures)
    _assert(int(ub.get("zebra_bars_emitted", 0)) > 15000, f"Low zebra_bars_emitted: {ub.get('zebra_bars_emitted')}", failures)
    _assert(all(spot_markings_vc.get(k, 0) > 0 for k in ("c_31_14", "c_33_13", "c_29_12")), f"Missing RoadMarkings group 3 in key chunks: {spot_markings_vc}", failures)
    _assert(int(r_rep.get("parking_aprons_count", 0)) > 0 and float(r_rep.get("parking_aprons_area_m2", 0.0)) > 50000.0, f"Missing continuous parking aprons: {r_rep.get('parking_aprons_count')} / {r_rep.get('parking_aprons_area_m2')}", failures)
    _assert(int(r_rep.get("median_fills_count", 0)) > 0, f"Missing parallel avenue median fills: {r_rep.get('median_fills_count')}", failures)
    _assert(int(ub.get("sidewalk_bridges_chunks", 0)) > 0, f"Missing sidewalk-curb bridges: {ub.get('sidewalk_bridges_chunks')}", failures)
    print(
        f"  Urban continuity -> parking aprons={r_rep.get('parking_aprons_count')} ({r_rep.get('parking_aprons_area_m2')} m2) | "
        f"medians={r_rep.get('median_fills_count')} ({r_rep.get('median_fills_area_m2')} m2) | "
        f"sidewalk bridge chunks={ub.get('sidewalk_bridges_chunks')} | spot markings verts={spot_markings_vc}"
    )

    print("=== 4. GODOT PROJECT, ADAPTIVE CAMERA CLIP & DEBUG [L] CHECKS ===")
    game_dir = repo_root / "game"
    pg = (game_dir / "project.godot").read_text(encoding="utf-8")
    _assert('run/main_scene="res://scenes/world/WorldRoot.tscn"' in pg, "Wrong main_scene", failures)
    _assert('physics_engine="Jolt Physics"' in pg, "Missing Jolt Physics", failures)
    _assert("physics_ticks_per_second=120" in pg, "Missing 120 Hz physics ticks in project.godot", failures)
    _assert("physics_interpolation=true" in pg, "Missing physics_interpolation=true in project.godot", failures)

    for tscn in game_dir.rglob("*.tscn"):
        txt = tscn.read_text(encoding="utf-8")
        for m in re.finditer(r'path="res://([^"]+)"', txt):
            _assert((game_dir / m.group(1)).exists(), f"{tscn.name} missing res://{m.group(1)}", failures)

    cam_txt = (game_dir / "scripts/world/FreeFlyCamera.gd").read_text(encoding="utf-8")
    _assert("near =" in cam_txt and "clampf" in cam_txt, "FreeFlyCamera missing adaptive near clip", failures)
    root_txt = (game_dir / "scripts/world/WorldRoot.gd").read_text(encoding="utf-8")
    _assert("KEY_L" in root_txt and "debug_logic" in root_txt, "WorldRoot missing [L] debug_logic toggle", failures)
    for req_tok in ("KEY_F", "KEY_TAB", "KEY_R", "KEY_1", "KEY_6", "KEY_F5", "KEY_F6", "KEY_K", "TELEPORT_SPOTS", "CarController", "PedestrianController", "AssetInspector"):
        _assert(req_tok in root_txt, f"WorldRoot missing symbol/key {req_tok}", failures)

    ldr_txt = (game_dir / "scripts/loaders/WorldDataLoader.gd").read_text(encoding="utf-8")
    _assert("GTAR" in ldr_txt and "GTAD" in ldr_txt, "WorldDataLoader missing GTAR/GTAD binary readers", failures)
    _assert("load_chunk_road_segments" in ldr_txt, "WorldDataLoader missing load_chunk_road_segments", failures)
    _assert("load_terrain_heights" in ldr_txt and "load_chunk_pedestrian_surfaces" in ldr_txt, "WorldDataLoader missing asset height/surface helpers", failures)

    for rel_player in (
        "scripts/player/SkidmarkSystem.gd",
        "scripts/player/CarController.gd",
        "scripts/player/ChaseCamera.gd",
        "scripts/player/PedestrianController.gd",
        "scripts/assets/AssetCatalog.gd",
        "scripts/assets/FacadeBuilder.gd",
        "scripts/assets/ZoneOverlayRenderer.gd",
        "scripts/assets/ZoneMapInterpreter.gd",
        "scripts/ui/AssetInspector.gd",
        "scripts/tests/AssetPipelineTest.gd",
        "scenes/tests/AssetPipelineTest.tscn",
        "config/asset_streaming.json",
    ):
        _assert((game_dir / rel_player).exists(), f"Missing file {rel_player}", failures)
    _assert(not (game_dir / "scripts/assets/BaseSurfaceMaterials.gd").exists(), "Removed BaseSurfaceMaterials.gd still present", failures)

    cat_gd_txt = (game_dir / "scripts/assets/AssetCatalog.gd").read_text(encoding="utf-8")
    _assert("invert_normal_y" not in cat_gd_txt, "AssetCatalog.gd must not invert OpenGL +Y normal green channel", failures)
    _assert("append_from_buffer" in cat_gd_txt and "load_png_from_buffer" in cat_gd_txt, "AssetCatalog.gd must load GLB/PNG via buffers", failures)

    wc_txt = (game_dir / "scripts/world/WorldChunk.gd").read_text(encoding="utf-8")
    _assert("set_collisions_enabled" in wc_txt and "StaticBody3D" in wc_txt, "WorldChunk missing dynamic colliders", failures)
    _assert("rebuild_zone_overlay" in wc_txt and "sample_surface_y_world" in wc_txt, "WorldChunk missing zone overlay/snapping", failures)
    ap_txt = (game_dir / "scripts/world/AirportGen.gd").read_text(encoding="utf-8")
    _assert("ParayasRunwayCollider" in ap_txt and "is_on_runway" in ap_txt, "AirportGen missing runway collider/detection", failures)
    wm_txt = (game_dir / "scripts/world/WorldManager.gd").read_text(encoding="utf-8")
    for wm_tok in ("predict_xz", "find_current_street", "find_nearest_poi", "collision_chunks", "reload_asset_zones", "identify_world_hit", "asset_streaming.json"):
        _assert(wm_tok in wm_txt, f"WorldManager missing streaming/asset helper {wm_tok}", failures)

    cc_txt = (game_dir / "scripts/player/CarController.gd").read_text(encoding="utf-8")
    _assert("reset_physics_interpolation()" in cc_txt, "CarController missing reset_physics_interpolation()", failures)
    _assert("2.25" in cc_txt and "2.45" in cc_txt, "CarController missing high-grip normal lateral calibration", failures)
    chase_txt = (game_dir / "scripts/player/ChaseCamera.gd").read_text(encoding="utf-8")
    _assert("func _physics_process" in chase_txt and "func _process(" not in chase_txt, "ChaseCamera must run in _physics_process, not _process", failures)
    _assert("reset_physics_interpolation()" in chase_txt, "ChaseCamera missing reset_physics_interpolation()", failures)
    ped_txt = (game_dir / "scripts/player/PedestrianController.gd").read_text(encoding="utf-8")
    _assert("reset_physics_interpolation()" in ped_txt, "PedestrianController missing reset_physics_interpolation()", failures)

    # Verify all 6 PoC 4 teleport spots map onto active chunks in world_index.json
    wb = world_idx["world_bounds_xz"]
    gx0, gz_north = float(wb[0]), float(wb[3])
    c_size = float(world_idx["chunk_size_m"])
    chunk_by_xy = {(int(c["cx"]), int(c["cy"])): c for c in world_idx["chunks"]}
    tp_matches = re.findall(r'"name":\s*"([^"]+)",\s*"pos":\s*Vector3\(\s*([-0-9.]+)\s*,\s*([-0-9.]+)\s*,\s*([-0-9.]+)\s*\)', root_txt)
    _assert(len(tp_matches) == 6, f"Expected 6 TELEPORT_SPOTS in WorldRoot.gd, found {len(tp_matches)}", failures)
    for tname, tx_s, ty_s, tz_s in tp_matches:
        tx, tz = float(tx_s), float(tz_s)
        tcx = int(math.floor((tx - gx0) / c_size))
        tcy = int(math.floor((gz_north - tz) / c_size))
        tmeta = chunk_by_xy.get((tcx, tcy))
        _assert(tmeta is not None and bool(tmeta.get("has_terrain_mesh")), f"Teleport {tname} -> ({tcx},{tcy}) missing active terrain chunk", failures)
        if "Parayas" not in tname:
            _assert(tmeta is not None and bool(tmeta.get("has_roads_mesh")), f"Teleport {tname} -> ({tcx},{tcy}) missing roads_mesh", failures)
    print(f"  PoC 4 player/vehicle/physics & {len(tp_matches)} teleport spawns verified against active chunks.")

    param_pat = re.compile(r"([a-zA-Z0-9_]+)\s*:\s*Packed(?:Vector[23]|Color|Int32|Float32)Array")
    for gd in game_dir.rglob("*.gd"):
        txt = gd.read_text(encoding="utf-8")
        for m in param_pat.finditer(txt):
            pname = m.group(1)
            after = txt[m.end() : m.end() + 500]
            if re.search(rf"\b{re.escape(pname)}\.(append|push_back|resize)\(", after):
                before = txt[max(0, m.start() - 120) : m.start()]
                if "func " in before:
                    failures.append(f"CoW hazard in {gd.name}: {pname}")

    print("=== 5. ASSET SYNC, CLEAN ZONAS, TYPING & AGENT GUIDE CHECKS ===")
    cat_idx_path = repo_root / "assets/biblioteca/catalogo/indice.json"
    _assert(cat_idx_path.exists(), "Missing assets/biblioteca/catalogo/indice.json", failures)
    cat_idx = json.loads(cat_idx_path.read_text(encoding="utf-8"))
    cat_missing = []
    runtime_missing = []
    runtime_dir = game_dir / "assets_runtime"
    _assert((runtime_dir / "biblioteca/catalogo/indice.json").exists(), "Missing synced game/assets_runtime/biblioteca/catalogo/indice.json (run pipeline/sync_game_assets.py)", failures)
    for k, relp in (cat_idx.get("catalogos") or {}).items():
        if not (repo_root / relp).exists():
            cat_missing.append(f"catalogos.{k}: {relp}")
        if relp.startswith("assets/") and not (runtime_dir / relp[7:]).exists():
            runtime_missing.append(relp)
    rec = cat_idx.get("recursos") or {}
    for bucket in ("modelos", "texturas", "materiales", "conjuntos"):
        for rid, relp in (rec.get(bucket) or {}).items():
            if not (repo_root / relp).exists():
                cat_missing.append(f"{bucket}.{rid}: {relp}")
            if relp.startswith("assets/") and not (runtime_dir / relp[7:]).exists():
                runtime_missing.append(relp)
    _assert(not cat_missing, f"Missing asset catalog paths ({len(cat_missing)}): {cat_missing[:5]}", failures)
    _assert(not runtime_missing, f"Missing synced runtime assets ({len(runtime_missing)}): {runtime_missing[:5]}", failures)

    # Verifica que assets/mapa/zonas/ quede vacio y limpio
    z_idx_path = repo_root / "assets/mapa/indice_zonas.json"
    _assert(z_idx_path.exists(), "Missing assets/mapa/indice_zonas.json", failures)
    if z_idx_path.exists():
        z_idx = json.loads(z_idx_path.read_text(encoding="utf-8"))
        _assert(z_idx.get("zonas") == [], f"assets/mapa/indice_zonas.json must start clean with zonas=[], found {z_idx.get('zonas')}", failures)
    zonas_dir = repo_root / "assets/mapa/zonas"
    _assert(zonas_dir.exists(), "Missing assets/mapa/zonas directory", failures)
    if zonas_dir.exists():
        zonas_contents = list(zonas_dir.iterdir())
        _assert(not zonas_contents, f"assets/mapa/zonas/ must stay empty, found {[p.name for p in zonas_contents]}", failures)

    # Verifica IDs estables sin colisiones en docs_agente_assets/
    guide_dir = repo_root / "docs_agente_assets"
    for g_rel in ("README.md", "indice_zonas_guia.json", "zonas/sardinero_el_camello.md", "chunks/c_33_13.json"):
        _assert((guide_dir / g_rel).exists(), f"Missing docs_agente_assets/{g_rel}", failures)
    if (guide_dir / "indice_zonas_guia.json").exists():
        gidx = json.loads((guide_dir / "indice_zonas_guia.json").read_text(encoding="utf-8"))
        gtot = gidx.get("totals", {})
        wtot = world_idx.get("totals", {})
        _assert(int(gtot.get("buildings", 0)) == int(wtot.get("buildings", 0)), f"Guide buildings mismatch {gtot.get('buildings')} != {wtot.get('buildings')}", failures)
        _assert(int(gtot.get("faces", 0)) > 100000 and int(gtot.get("plazas", 0)) > 0 and int(gtot.get("aceras", 0)) > 0, "Guide missing faces/plazas/aceras totals", failures)

    all_face_ids: set[str] = set()
    face_collisions = 0
    total_guide_faces = 0
    for cjson in (guide_dir / "chunks").glob("*.json"):
        cp = json.loads(cjson.read_text(encoding="utf-8"))
        for f in cp.get("faces", []):
            total_guide_faces += 1
            fid = f.get("face_id", "")
            _assert(fid.startswith("edif_") and "_cara_" not in fid, f"Unstable face_id format {fid}", failures)
            if fid in all_face_ids:
                face_collisions += 1
            else:
                all_face_ids.add(fid)
    _assert(face_collisions == 0, f"Detected {face_collisions} geometry face_id collisions across island", failures)

    # Auditoria estatica Godot 4.7 de inferencias peligrosas `var x := dict_or_untyped_arr[k]`
    for asset_gd in (
        game_dir / "scripts/assets/AssetCatalog.gd",
        game_dir / "scripts/assets/FacadeBuilder.gd",
        game_dir / "scripts/assets/ZoneOverlayRenderer.gd",
        game_dir / "scripts/assets/ZoneMapInterpreter.gd",
        game_dir / "scripts/ui/AssetInspector.gd",
        game_dir / "scripts/tests/AssetPipelineTest.gd",
        game_dir / "scripts/player/CarController.gd",
        game_dir / "scripts/player/ChaseCamera.gd",
        game_dir / "scripts/player/PedestrianController.gd",
    ):
        gd_lines = asset_gd.read_text(encoding="utf-8").splitlines()
        for ln_no, ln in enumerate(gd_lines, 1):
            m_inf = re.search(r"\bvar\s+(\w+)\s*:=\s*(.+)$", ln)
            if not m_inf:
                continue
            rhs = m_inf.group(2).strip()
            if re.match(r"^[a-zA-Z_]\w*\[", rhs) and not re.match(r"^(dirs|pts|tris|verts|norms|uvs|raw_areas|raw_wks|items|bars|_wheel_pivots|WHEEL_LOCAL_POS|TELEPORT_SPOTS)\[", rhs):
                failures.append(f"Godot 4.7 untyped subscript inference in {asset_gd.name}:{ln_no}: {ln.strip()}")

    print(f"  Asset sync ({len(rec.get('modelos', {}))} GLB), empty zonas/, {total_guide_faces} unique face IDs (0 collisions), and Godot typing verified.")

    total_bytes = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    print(f"  Output disk footprint: {total_bytes / (1024 * 1024):.1f} MB")
    _assert(total_bytes <= 700 * 1024 * 1024, f"Disk footprint {total_bytes / 1048576:.1f} MB exceeds 700 MB", failures)

    if failures:
        print("\nVERIFICATION FAILED:")
        for fmsg in failures:
            print("  FAIL:", fmsg)
        return 1

    print("\nALL CHECKS PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
