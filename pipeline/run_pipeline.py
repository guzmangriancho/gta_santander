"""CLI entrypoint for the continuous 1:1 Santander + Somo urban infrastructure pipeline (PoC 3)."""

from __future__ import annotations

import json
import shutil
import sys
import time
from pathlib import Path
from typing import Any

_PIPELINE_DIR = Path(__file__).resolve().parent
if str(_PIPELINE_DIR) not in sys.path:
    sys.path.insert(0, str(_PIPELINE_DIR))

from src.buildings_pois import export_chunked_buildings_and_pois, filter_whole_buildings
from src.coords import WorldProjection
from src.debug_logic import export_debug_logic_meshes
from src.island_mask import build_island_mask
from src.pedestrian import export_chunked_pedestrian, prepare_pedestrian_plazas
from src.roads import export_airport_json, finalize_and_export_roads, prepare_global_road_network
from src.terrain import build_continuous_terrain, build_initial_land_terrain, read_dem_metadata
from src.urban_boolean import bake_boolean_urban_meshes
from src.validator import write_world_index_and_report
from shapely.geometry import Polygon


def run(repo_root: Path) -> None:
    t_total_start = time.perf_counter()
    timings: dict[str, float] = {}

    params: dict[str, Any] = json.loads((repo_root / "config" / "pipeline_params.json").read_text(encoding="utf-8"))
    w_cfg = params["world"]
    out_dir = repo_root / w_cfg["output_dir"]

    if out_dir.exists():
        shutil.rmtree(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    proj = WorldProjection(
        origin_e_n_m=w_cfg["origin_e_n_m"],
        chunk_size_m=w_cfg["chunk_size_m"],
        grid_origin_e_n_m=w_cfg["grid_origin_e_n_m"],
        grid_size_x_y=w_cfg["grid_size_x_y"],
    )

    print("[1/6] Loading MDT05 continuous DEM, island mask & base pre-carve elevation...")
    t0 = time.perf_counter()
    mdt_raw, x0, y_top, px = read_dem_metadata(repo_root / w_cfg["dem_file"])
    h, w = mdt_raw.shape
    island_mask = build_island_mask(repo_root, params, proj, x0, y_top, px, w, h)
    init_terrain = build_initial_land_terrain(params, proj, island_mask, mdt_raw)
    timings["dem_and_mask"] = time.perf_counter() - t0
    print(
        f"      DEM {w}x{h} ({px} m/px), active chunks: {len(island_mask.active_chunks)}/{proj.grid_nx * proj.grid_ny} "
        f"({timings['dem_and_mask']:.2f}s)"
    )

    print("[2/6] Pre-building whole buildings, pedestrian plazas & global road topology...")
    t0 = time.perf_counter()
    filtered_bldgs = filter_whole_buildings(repo_root, params, proj, island_mask)
    building_footprints_xz = [
        Polygon(pt["outer_xz"], pt["holes_xz"])
        for b in filtered_bldgs.retained_buildings
        for pt in b["parts"]
        if not pt["is_ground_or_courtyard"] and len(pt["outer_xz"]) >= 3
    ]
    ped_pre = prepare_pedestrian_plazas(repo_root, params, proj, island_mask, init_terrain)
    road_net = prepare_global_road_network(
        repo_root,
        params,
        proj,
        island_mask,
        init_terrain,
        building_footprints_xz=building_footprints_xz,
        green_area_polys_xz=ped_pre.green_area_polys_xz,
    )
    bs = filtered_bldgs.filter_stats
    timings["pre_layers"] = time.perf_counter() - t0
    rs_pre = road_net.pre_stats
    print(
        f"      Global road edges: {len(road_net.global_edges)} ({len(road_net.carve_corridors)} carve corridors), "
        f"parking aprons: {rs_pre['parking_aprons_count']} ({rs_pre['parking_aprons_area_m2']:.0f} m2), "
        f"medians: {rs_pre['median_fills_count']}, plazas: {len(ped_pre.plaza_carve_polys)}, "
        f"whole buildings: {bs['retained_buildings']} ({timings['pre_layers']:.2f}s)"
    )

    print("[3/6] Sculpting coast/channel drops, carving plazas & streets (-10/-8 cm), baking terrain chunks...")
    t0 = time.perf_counter()
    terrain = build_continuous_terrain(
        repo_root=repo_root,
        params=params,
        proj=proj,
        island_mask=island_mask,
        mdt_raw=mdt_raw,
        building_protect_mask=filtered_bldgs.building_protect_mask,
        plaza_carve_polys=ped_pre.plaza_carve_polys,
        road_carve_lines=road_net.carve_corridors,
        out_dir=out_dir,
    )
    timings["terrain_and_chunks"] = time.perf_counter() - t0
    ts = terrain.stats
    print(
        f"      Land [{ts['land_min_m']}, {ts['land_max_m']}] m | Offshore low max={ts['offshore_low_max_m']} m | "
        f"Overview land/water=[{ts['overview_land_min_m']}, {ts['overview_water_low_max_m']}] m | "
        f"Parayas runway=[{ts['runway_min_m']}, {ts['runway_max_m']}] m ({timings['terrain_and_chunks']:.2f}s)"
    )

    print("[4/7] Finalizing road graphs, lane_graph & preparing boolean road descriptors...")
    t0 = time.perf_counter()
    export_airport_json(island_mask, terrain, proj, out_dir)
    chunk_world_edges, sidewalk_segments, debug_road_by_chunk, road_boolean_inputs, road_stats = finalize_and_export_roads(
        road_net, terrain, proj, island_mask, out_dir, params
    )
    timings["roads_and_lanes"] = time.perf_counter() - t0
    print(
        f"      Chunk road edges: {road_stats['total_chunk_clipped_edges']} | Hubs: {road_stats['junction_hubs_total']} | "
        f"Lanes: {road_stats['chunk_lanes_total']} | Connectors: {road_stats['junction_connectors_total']} "
        f"({timings['roads_and_lanes']:.2f}s)"
    )

    print("[5/7] Finalizing crossings & connected pedestrian nav_graph...")
    t0 = time.perf_counter()
    ped_access_targets, ped_boolean_inputs, ped_stats = export_chunked_pedestrian(
        ped_pre,
        params,
        proj,
        island_mask,
        terrain,
        road_net.included_osm_ids,
        chunk_world_edges,
        sidewalk_segments,
        out_dir,
    )
    timings["pedestrian"] = time.perf_counter() - t0
    print(
        f"      Plazas (pre): {ped_stats['plazas_flat_with_skirt']} | Walkways: {ped_stats['walkways_clipped_runs']} | "
        f"Crossings: {ped_stats['crossings_deduplicated']} | Nav edges: {ped_stats['nav_graph_edges_total']} "
        f"({timings['pedestrian']:.2f}s)"
    )

    print("[6/7] Running 2D Shapely boolean union/difference & baking 5m terrain-draped GTAR v3 + GTAP v2...")
    t0 = time.perf_counter()
    boolean_stats = bake_boolean_urban_meshes(
        road_boolean_inputs=road_boolean_inputs,
        ped_boolean_inputs=ped_boolean_inputs,
        params=params,
        proj=proj,
        island_mask=island_mask,
        terrain=terrain,
        out_dir=out_dir,
        building_footprints_xz=building_footprints_xz,
    )
    timings["urban_boolean"] = time.perf_counter() - t0
    print(
        f"      Road tris: {boolean_stats['total_road_tris']} ({boolean_stats['chunks_with_roads_mesh']} chunks) | "
        f"Ped tris: {boolean_stats['total_ped_tris']} | Zebras: {boolean_stats['zebra_bars_emitted']} | "
        f"Max overlap ped/asp={boolean_stats['max_ped_asphalt_overlap_m2']} m2 ({timings['urban_boolean']:.2f}s)"
    )

    print("[7/7] Seating buildings, computing sidewalk shop_access & baking GTAB v2 + GTAD v3 debug meshes...")
    t0 = time.perf_counter()
    shop_access_by_chunk, bldg_stats = export_chunked_buildings_and_pois(
        filtered_bldgs,
        repo_root,
        params,
        proj,
        island_mask,
        terrain,
        ped_access_targets,
        out_dir,
    )
    debug_stats = export_debug_logic_meshes(island_mask, debug_road_by_chunk, shop_access_by_chunk, out_dir)
    timings["buildings_and_debug"] = time.perf_counter() - t0
    timings["total"] = time.perf_counter() - t_total_start

    world_index, _ = write_world_index_and_report(
        out_dir=out_dir,
        params=params,
        proj=proj,
        island_mask=island_mask,
        terrain=terrain,
        road_stats=road_stats,
        ped_stats=ped_stats,
        bldg_stats=bldg_stats,
        debug_stats=debug_stats,
        timings_s=timings,
        boolean_stats=boolean_stats,
    )

    print(
        f"      POIs assigned: {bldg_stats['pois_assigned_to_buildings']} | Shop doors: {bldg_stats['shop_access_computed']} | "
        f"GTAD debug chunks: {debug_stats['chunks_with_debug_logic']} ({timings['buildings_and_debug']:.2f}s)"
    )
    print(
        f"DONE in {timings['total']:.2f}s -> {out_dir / 'world_index.json'} "
        f"({world_index['totals']['active_chunks']} chunks, "
        f"{world_index['totals']['buildings']} buildings, "
        f"{world_index['totals']['lanes_in_chunks']} lanes, "
        f"{world_index['totals']['ped_nav_edges']} nav edges)"
    )


if __name__ == "__main__":
    run(Path(__file__).resolve().parents[1])
