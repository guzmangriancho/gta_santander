"""Fast re-baker for 12-group textured GTAB v2 buildings meshes and landmark cutouts/terracing."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))
if str(ROOT / "pipeline") not in sys.path:
    sys.path.insert(0, str(ROOT / "pipeline"))

from src.buildings_pois import (
    _polygons_utm_to_xz,
    _write_buildings_bin,
    build_chunk_buildings_gtab_groups,
)
from src.coords import Ring2D, WorldProjection


def _feature_has_holes(geom: dict[str, Any]) -> bool:
    gtype = geom.get("type", "")
    coords = geom.get("coordinates")
    if not coords:
        return False
    if gtype == "Polygon":
        return len(coords) > 1
    if gtype == "MultiPolygon":
        return any(len(poly) > 1 for poly in coords)
    return False


def _collect_world_holes_by_part_id(
    vec_dir: Path,
    proj: WorldProjection,
) -> dict[str, list[Ring2D]]:
    holes_by_pid: dict[str, list[Ring2D]] = {}

    pt_path = vec_dir / "partes_edificios_catastro.geojson"
    if pt_path.exists():
        pt_feats = json.loads(pt_path.read_text(encoding="utf-8")).get("features", [])
        for pf in pt_feats:
            geom = pf.get("geometry") or {}
            if not _feature_has_holes(geom):
                continue
            pid = str((pf.get("properties") or {}).get("inspire_id", ""))
            if not pid:
                continue
            p_polys_xz = _polygons_utm_to_xz(geom, proj)
            for s_idx, (_p_outer, p_holes) in enumerate(p_polys_xz):
                if p_holes:
                    emit_pid = pid if len(p_polys_xz) == 1 else f"{pid}__mp{s_idx}"
                    holes_by_pid[emit_pid] = p_holes

    ed_path = vec_dir / "edificios_catastro.geojson"
    if ed_path.exists():
        ed_feats = json.loads(ed_path.read_text(encoding="utf-8")).get("features", [])
        for bf in ed_feats:
            geom = bf.get("geometry") or {}
            if not _feature_has_holes(geom):
                continue
            bid = str((bf.get("properties") or {}).get("inspire_id", ""))
            if not bid:
                continue
            p_polys_xz = _polygons_utm_to_xz(geom, proj)
            for s_idx, (_p_outer, p_holes) in enumerate(p_polys_xz):
                if p_holes:
                    fb_pid = f"{bid}_fallback"
                    emit_pid = fb_pid if len(p_polys_xz) == 1 else f"{fb_pid}__mp{s_idx}"
                    holes_by_pid[emit_pid] = p_holes

    return holes_by_pid


def main() -> int:
    t0 = time.perf_counter()
    landmarks_only = "--landmarks-only" in sys.argv[1:]
    params = json.loads((ROOT / "config" / "pipeline_params.json").read_text(encoding="utf-8"))
    w_cfg = params["world"]
    out_dir = ROOT / w_cfg["output_dir"]

    if not landmarks_only:
        proj = WorldProjection(
            origin_e_n_m=w_cfg["origin_e_n_m"],
            chunk_size_m=float(w_cfg["chunk_size_m"]),
            grid_origin_e_n_m=w_cfg["grid_origin_e_n_m"],
            grid_size_x_y=w_cfg["grid_size_x_y"],
        )
        vec_dir = ROOT / w_cfg["vector_dir"]

        print("[1/3] Collecting courtyard holes from Catastro vectors...")
        holes_world = _collect_world_holes_by_part_id(vec_dir, proj)
        print(f"  Indexed {len(holes_world)} courtyard part hole sets in {time.perf_counter() - t0:.2f} s.")

        print("[2/3] Re-baking 12-group GTAB v2 buildings_mesh.bin across active chunks...")
        world_idx = json.loads((out_dir / "world_index.json").read_text(encoding="utf-8"))
        chunks = world_idx.get("chunks", [])
        rebaked = 0
        total_verts = 0
        total_tris = 0
        total_holes = 0
        total_hole_fails = 0
        group_vert_counts = [0] * 12

        for ch in chunks:
            if not ch.get("has_buildings_mesh"):
                continue
            cdir = out_dir / ch["dir"]
            bp_path = cdir / "buildings_and_pois.json"
            if not bp_path.exists():
                continue
            bp_doc = json.loads(bp_path.read_text(encoding="utf-8"))
            cc = bp_doc.get("chunk_center_world_xz", ch.get("center_world_xz", [0.0, 0.0]))
            ccx, ccz = float(cc[0]), float(cc[1])

            holes_local: dict[str, list[Ring2D]] = {}
            for b in bp_doc.get("buildings", []):
                for pt in b.get("parts", []):
                    pid = str(pt.get("part_id", ""))
                    wh = holes_world.get(pid)
                    if wh:
                        holes_local[pid] = [
                            [(round(x - ccx, 3), round(z - ccz, 3)) for x, z in h]
                            for h in wh
                        ]

            groups, c_holes, c_fails = build_chunk_buildings_gtab_groups(
                bp_doc.get("buildings", []), ccx, ccz, holes_local
            )
            total_holes += c_holes
            total_hole_fails += c_fails
            _write_buildings_bin(cdir / "buildings_mesh.bin", groups)
            rebaked += 1
            for gi, (g_pos, _g_nrm, g_idx) in enumerate(groups):
                vc = len(g_pos)
                group_vert_counts[gi] += vc
                total_verts += vc
                total_tris += len(g_idx) // 3

        print(
            f"  Re-baked {rebaked} chunks: {total_verts:,} verts, {total_tris:,} tris, "
            f"{total_holes} courtyard parts ({total_hole_fails} bridge fallbacks)."
        )
        print(f"  Group vertex distribution: {group_vert_counts}")

    print("[3/3] Applying landmark Catastro trims and terrain terracing...")
    import shapely

    if not hasattr(shapely, "constrained_delaunay_triangles"):
        setattr(shapely, "constrained_delaunay_triangles", None)

    from landmarks import cabo_mayor as cm
    from landmarks import casino_sardinero as cs
    from landmarks import el_sardinero as es
    from landmarks import jardines_piquio as jp
    from landmarks import magdalena_palacio as mp

    _, s_poly, _, s_cxz = es.cad_frame()
    es.trim_merged_buildings(s_poly)
    es.terrace_terrain(s_poly, s_cxz)

    p_park = jp.park_polygon_local()
    jp.terrace_terrain(p_park)

    c_parts, _, _, _ = cs.cad_parts()
    c_union = cs.union_all([p.buffer(0.006) for _, p in c_parts]).buffer(0.006)
    cs.trim_merged_buildings(c_union)

    m_parts, _ = mp.cad_parts()
    m_shell = mp.union_all([p.buffer(0.006) for *_, p in m_parts]).buffer(0.006)
    mp.trim_merged_buildings(m_shell)

    f_parts, _ = cm.cad_parts()
    f_shell = cm.union_all([p for _, _, _, p in f_parts]).buffer(1.2)
    cm.trim_merged_buildings(f_shell)

    total_bytes = sum(f.stat().st_size for f in out_dir.rglob("*") if f.is_file())
    print(f"Done in {time.perf_counter() - t0:.2f} s. Output footprint: {total_bytes / 1048576:.2f} MB")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
