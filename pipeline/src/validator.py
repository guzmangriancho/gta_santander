"""World index assembly, milestone landmarks, and build_report.json generation."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .coords import WorldProjection
from .island_mask import IslandMask
from .terrain import TerrainData


def build_landmarks(proj: WorldProjection, terrain: TerrainData) -> list[dict[str, Any]]:
    """Build verified preset landmarks in world meters for Godot HUD / FreeFlyCamera."""
    raw_targets = [
        ("Centro / Paseo de Pereda", 435226.338, 4812448.153, (0.0, 260.0, 320.0)),
        ("El Sardinero / Jardines de Piquio", 436589.095, 4813733.350, (240.0, 240.0, 320.0)),
        ("Aeropuerto de Parayas", 433627.648, 4808554.532, (-500.0, 340.0, 620.0)),
        ("Isla de Somo / El Puntal", 438800.0, 4811800.0, (0.0, 360.0, 750.0)),
        ("Mortera / Canal Sur", 424850.715, 4810521.468, (180.0, 380.0, 680.0)),
        ("Liencres / Dunas de Valdearenas", 423150.0, 4811450.0, (-350.0, 360.0, 650.0)),
        ("Cabo Mayor / Costa Norte", 436076.949, 4815570.422, (-260.0, 320.0, 520.0)),
    ]

    landmarks: list[dict[str, Any]] = []
    for name, ue, un, cam_off in raw_targets:
        wx, wz = proj.utm_to_xz(ue, un)
        wy = terrain.sample_mesh_tri_xz(wx, wz)
        cx, cy = proj.utm_to_chunk(ue, un)
        landmarks.append(
            {
                "name": name,
                "target_world": [round(wx, 1), round(max(wy, 0.0) + 10.0, 1), round(wz, 1)],
                "camera_pos_world": [
                    round(wx + cam_off[0], 1),
                    round(max(wy, 0.0) + cam_off[1], 1),
                    round(wz + cam_off[2], 1),
                ],
                "chunk": [cx, cy],
            }
        )

    landmarks.append(
        {
            "name": "Vista Panoramica (Isla Completa)",
            "target_world": [-2800.0, 20.0, 600.0],
            "camera_pos_world": [3500.0, 4800.0, 7200.0],
            "chunk": list(proj.xz_to_chunk(-2800.0, 600.0)),
        }
    )
    return landmarks


def write_world_index_and_report(
    out_dir: Path,
    params: dict[str, Any],
    proj: WorldProjection,
    island_mask: IslandMask,
    terrain: TerrainData,
    road_stats: dict[str, Any],
    ped_stats: dict[str, Any],
    bldg_stats: dict[str, Any],
    debug_stats: dict[str, Any],
    timings_s: dict[str, float],
    boolean_stats: dict[str, Any] | None = None,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """Aggregate per-chunk manifests into world_index.json and write build_report.json."""
    bldg_chunk_counts: dict[tuple[int, int], dict[str, int]] = bldg_stats.get("chunk_counts", {})

    chunks_meta: list[dict[str, Any]] = []
    total_roads = 0
    total_lanes = 0
    total_junctions = 0
    total_bldgs = 0
    total_parts = 0
    total_pois = 0

    for cx, cy in island_mask.active_chunks:
        chunk_rel = f"chunks/c_{cx:02d}_{cy:02d}"
        cdir = out_dir / chunk_rel
        ccx, ccz = proj.chunk_center_xz(cx, cy)

        road_edge_cnt = 0
        rg_path = cdir / "road_graph.json"
        if rg_path.exists():
            road_edge_cnt = int(json.loads(rg_path.read_text(encoding="utf-8")).get("edge_count", 0))

        lane_cnt = 0
        junc_cnt = 0
        lg_path = cdir / "lane_graph.json"
        if lg_path.exists():
            lg_head = json.loads(lg_path.read_text(encoding="utf-8"))
            lane_cnt = int(lg_head.get("lane_count", 0))
            junc_cnt = int(lg_head.get("junction_count", 0))

        bc = bldg_chunk_counts.get((cx, cy), {})
        b_cnt = int(bc.get("buildings", 0))
        p_cnt = int(bc.get("parts", 0))
        poi_cnt = int(bc.get("pois", 0))

        total_roads += road_edge_cnt
        total_lanes += lane_cnt
        total_junctions += junc_cnt
        total_bldgs += b_cnt
        total_parts += p_cnt
        total_pois += poi_cnt

        chunks_meta.append(
            {
                "id": f"c_{cx:02d}_{cy:02d}",
                "cx": cx,
                "cy": cy,
                "dir": chunk_rel,
                "center_world_xz": [ccx, ccz],
                "has_terrain_mesh": (cdir / "terrain_mesh.bin").exists(),
                "has_buildings_mesh": (cdir / "buildings_mesh.bin").exists(),
                "has_roads_mesh": (cdir / "roads_mesh.bin").exists(),
                "has_pedestrian_mesh": (cdir / "pedestrian_mesh.bin").exists(),
                "has_lane_graph": lg_path.exists(),
                "has_debug_logic_mesh": (cdir / "debug_logic_mesh.bin").exists(),
                "building_count": b_cnt,
                "part_count": p_cnt,
                "road_edge_count": road_edge_cnt,
                "lane_count": lane_cnt,
                "junction_count": junc_cnt,
                "poi_count": poi_cnt,
            }
        )

    landmarks = build_landmarks(proj, terrain)

    world_index = {
        "schema_version": "3.0",
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "crs_source": "EPSG:25830",
        "north_up": True,
        "scale_m_per_unit": 1.0,
        "origin_e_n_m": [proj.origin_x, proj.origin_y],
        "chunk_size_m": proj.chunk_size_m,
        "grid_origin_e_n_m": [proj.grid_origin_e, proj.grid_origin_n],
        "grid_size_x_y": [proj.grid_nx, proj.grid_ny],
        "world_bounds_xz": [proj.world_xmin, proj.world_zmin, proj.world_xmax, proj.world_zmax],
        "sea_level_m": float(params["terrain"]["sea_level_m"]),
        "streaming": params["streaming"],
        "attributions": {
            "osm": "© colaboradores de OpenStreetMap (ODbL 1.0)",
            "catastro": "Dirección General del Catastro, Ministerio de Hacienda (ES.SDGC)",
            "ign": "IGN / SCNE (CC BY 4.0) - MDT05 Continuo",
        },
        "totals": {
            "active_chunks": len(chunks_meta),
            "buildings": total_bldgs,
            "building_parts": total_parts,
            "road_edges_in_chunks": total_roads,
            "lanes_in_chunks": total_lanes,
            "junctions": total_junctions,
            "commercial_pois": total_pois,
            "shop_access_doors": int(bldg_stats.get("shop_access_computed", 0)),
            "ped_nav_nodes": int(ped_stats.get("nav_graph_nodes_total", 0)),
            "ped_nav_edges": int(ped_stats.get("nav_graph_edges_total", 0)),
        },
        "landmarks": landmarks,
        "chunks": chunks_meta,
    }
    (out_dir / "world_index.json").write_text(json.dumps(world_index, ensure_ascii=False, indent=2), encoding="utf-8")

    bldg_report_stats = {k: v for k, v in bldg_stats.items() if k != "chunk_counts"}
    build_report = {
        "schema_version": "3.0",
        "generated_at_utc": world_index["generated_at_utc"],
        "origin_e_n_m": world_index["origin_e_n_m"],
        "chunk_grid": {
            "size_m": proj.chunk_size_m,
            "grid_nx": proj.grid_nx,
            "grid_ny": proj.grid_ny,
            "active_chunks": len(chunks_meta),
            "total_grid_cells": proj.grid_nx * proj.grid_ny,
        },
        "terrain": terrain.stats,
        "roads": road_stats,
        "pedestrian": ped_stats,
        "urban_boolean": boolean_stats or {},
        "buildings_and_pois": bldg_report_stats,
        "debug_logic": debug_stats,
        "timings_seconds": {k: round(v, 2) for k, v in timings_s.items()},
    }
    (out_dir / "build_report.json").write_text(json.dumps(build_report, ensure_ascii=False, indent=2), encoding="utf-8")
    return world_index, build_report
