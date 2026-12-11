"""Exporta docs_agente_assets/ con IDs estables basados en referencia + geometria.

Mantiene una paridad 1:1 con FacadeBuilder.gd y WorldDataLoader.gd para que el agente
de arte/Street View pueda referenciar cualquier cara (`edif_<ref>_<card>_<hash8>`),
plaza (`plaza_<osm>_<hash6>`) o tramo peatonal (`acera_<osm>_<hash6>`) de forma estable
ante reordenacion de vertices o regeneracion de chunks.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[1]
WORLD_DIR = REPO_ROOT / "data" / "processed" / "world"
OUT_DIR = REPO_ROOT / "docs_agente_assets"
CATALOG_IDX_PATH = REPO_ROOT / "assets" / "biblioteca" / "catalogo" / "indice.json"

MIN_FACE_WIDTH_M = 1.5
MIN_FACE_HEIGHT_M = 2.0

HIGHLIGHT_ZONES: list[dict[str, Any]] = [
    {
        "slug": "sardinero_el_camello",
        "title": "Sardinero · Paseo de El Camello y Reina Victoria",
        "chunks": ["c_33_13", "c_33_14", "c_32_13"],
    },
    {
        "slug": "sardinero_piquio",
        "title": "El Sardinero · Jardines de Piquio y Plaza de Italia",
        "chunks": ["c_32_14", "c_32_15", "c_31_14"],
    },
    {
        "slug": "centro_pereda_canadio",
        "title": "Centro · Paseo de Pereda, Canadio e Isabel II",
        "chunks": ["c_29_11", "c_29_12", "c_28_11"],
    },
]


def _r2(val: float) -> float:
    return round(float(val), 2)


def _r4(val: float) -> float:
    return round(float(val), 4)


def _clean_key(raw: str) -> str:
    return (
        str(raw)
        .strip()
        .replace(" ", "_")
        .replace("/", "_")
        .replace("\\", "_")
    )


def _q10(val: float) -> int:
    return int(math.floor(float(val) * 10.0 + 0.5))


def _fnv1a_32(text: str) -> int:
    h = 0x811C9DC5
    for b in text.encode("ascii", "replace"):
        h ^= b
        h = (h * 0x01000193) & 0xFFFFFFFF
    return h


def _azimuth_deg(nx: float, nz: float) -> int:
    deg = math.degrees(math.atan2(nx, -nz)) % 360.0
    return int(math.floor(deg + 0.5)) % 360


def _cardinal_from_normal(nx: float, nz: float) -> str:
    # Norte geografico apunta hacia -Z; Este hacia +X.
    deg = math.degrees(math.atan2(nx, -nz)) % 360.0
    dirs = ("N", "NE", "E", "SE", "S", "SO", "O", "NO")
    idx = int((deg + 22.5) // 45.0) % 8
    return dirs[idx]


def _dist_pt_to_seg_sq(
    px: float, pz: float, ax: float, az: float, bx: float, bz: float
) -> float:
    vx = bx - ax
    vz = bz - az
    len2 = vx * vx + vz * vz
    if len2 <= 1e-9:
        return (px - ax) ** 2 + (pz - az) ** 2
    t = max(0.0, min(1.0, ((px - ax) * vx + (pz - az) * vz) / len2))
    qx = ax + t * vx
    qz = az + t * vz
    return (px - qx) ** 2 + (pz - qz) ** 2


def extract_chunk_buildings_and_faces(
    b_data: dict[str, Any], chunk_id: str
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Replica exactamente la enumeracion de fachadas de FacadeBuilder.gd."""
    cx, cz = b_data.get("chunk_center_world_xz", [0.0, 0.0])
    buildings_out: list[dict[str, Any]] = []
    faces_out: list[dict[str, Any]] = []

    for b in b_data.get("buildings", []):
        raw_key = b.get("ref_catastro") or b.get("id") or ""
        b_key = _clean_key(raw_key)
        if not b_key:
            continue

        ground_pois = b.get("ground_floor_pois", []) or []
        raw_candidates: list[dict[str, Any]] = []

        for part_idx, part in enumerate(b.get("parts", [])):
            if part.get("is_ground_or_courtyard", False):
                continue
            height_m = float(part.get("height_m", 0.0))
            if height_m < MIN_FACE_HEIGHT_M:
                continue
            ring = list(part.get("outer_ring_local", []) or [])
            if len(ring) >= 2 and ring[0] == ring[-1]:
                ring = ring[:-1]
            n = len(ring)
            if n < 3:
                continue

            area2 = 0.0
            for i in range(n):
                x0, z0 = ring[i]
                x1, z1 = ring[(i + 1) % n]
                area2 += x0 * z1 - x1 * z0
            if abs(area2) < 1e-4:
                continue
            is_cw = area2 > 0.0

            floors = max(1, int(part.get("floors_cleaned") or 1))
            base_y = float(part.get("base_elevation_m", 0.0))
            t_min_y = float(part.get("terrain_z_min_m", base_y))
            t_max_y = float(part.get("terrain_z_max_m", base_y))
            found_y = float(part.get("foundation_bottom_y_m", base_y - 5.0))

            for i in range(n):
                ax, az = ring[i]
                bx, bz = ring[(i + 1) % n]
                dx = bx - ax
                dz = bz - az
                width = math.hypot(dx, dz)
                if width < MIN_FACE_WIDTH_M:
                    continue

                if is_cw:
                    nx, nz = dz / width, -dx / width
                else:
                    nx, nz = -dz / width, dx / width

                mx = 0.5 * (ax + bx)
                mz = 0.5 * (az + bz)
                mw_x = mx + cx
                mw_z = mz + cz
                card = _cardinal_from_normal(nx, nz)
                az_i = _azimuth_deg(nx, nz)
                sig = f"{b_key}|{_q10(mw_x)}|{_q10(mw_z)}|{_q10(base_y)}|{_q10(height_m)}|{_q10(width)}|{az_i}"
                face_id = f"edif_{b_key}_{card}_{_fnv1a_32(sig):08x}"

                raw_candidates.append(
                    {
                        "face_id": face_id,
                        "building_key": b_key,
                        "building_id": b.get("id", b_key),
                        "part_index": part_idx,
                        "a_world_xz": [_r2(ax + cx), _r2(az + cz)],
                        "b_world_xz": [_r2(bx + cx), _r2(bz + cz)],
                        "mid_world_xyz": [_r2(mw_x), _r2(base_y), _r2(mw_z)],
                        "normal_xz": [_r4(nx), _r4(nz)],
                        "cardinal": card,
                        "width_m": _r2(width),
                        "height_m": _r2(height_m),
                        "floors": floors,
                        "base_y_m": _r2(base_y),
                        "terrain_min_y_m": _r2(t_min_y),
                        "terrain_max_y_m": _r2(t_max_y),
                        "foundation_bottom_y_m": _r2(found_y),
                        "pois": [],
                        "_sort_key": (
                            -floors,
                            -_q10(height_m),
                            az_i,
                            _q10(mw_x),
                            _q10(mw_z),
                            _q10(width),
                            face_id,
                        ),
                        "_local_seg": (ax, az, bx, bz),
                    }
                )

        # Deduplicacion canonica independiente del orden de partes o rotacion de vertices.
        raw_candidates.sort(key=lambda f: f["_sort_key"])
        raw_faces: list[dict[str, Any]] = []
        seen_face_ids: set[str] = set()
        building_face_ids: list[str] = []
        for f in raw_candidates:
            fid = f["face_id"]
            if fid in seen_face_ids:
                continue
            seen_face_ids.add(fid)
            del f["_sort_key"]
            raw_faces.append(f)
            building_face_ids.append(fid)

        # Asigna cada POI comercial a su cara mas cercana dentro del edificio.
        for poi in ground_pois:
            p_loc = poi.get("door_pos_local") or poi.get("pos_local")
            if not p_loc or len(p_loc) < 3 or not raw_faces:
                continue
            px, pz = float(p_loc[0]), float(p_loc[2])
            best_f = None
            best_d2 = 1e12
            for f in raw_faces:
                ax, az, bx, bz = f["_local_seg"]
                d2 = _dist_pt_to_seg_sq(px, pz, ax, az, bx, bz)
                if d2 < best_d2:
                    best_d2 = d2
                    best_f = f
            if best_f is not None and best_d2 <= 64.0:
                best_f["pois"].append(
                    {
                        "name": poi.get("name", ""),
                        "category": poi.get("category", "comercio"),
                    }
                )

        for f in raw_faces:
            del f["_local_seg"]
            faces_out.append(f)

        cent_loc = b.get("centroid_local_xz", [0.0, 0.0])
        buildings_out.append(
            {
                "building_key": b_key,
                "building_id": b.get("id", b_key),
                "chunk_id": chunk_id,
                "municipality": b.get("municipality", ""),
                "usage": b.get("usage_catastro", ""),
                "is_commercial": bool(b.get("is_commercial", False)),
                "centroid_world_xyz": [
                    _r2(float(cent_loc[0]) + cx),
                    _r2(float(b.get("base_elevation_m", 0.0))),
                    _r2(float(cent_loc[1]) + cz),
                ],
                "height_m": _r2(float(b.get("estimated_height_m", 0.0))),
                "pois": [
                    {"name": p.get("name", ""), "category": p.get("category", "")}
                    for p in ground_pois
                ],
                "face_count": len(building_face_ids),
                "face_ids": building_face_ids,
            }
        )

    return buildings_out, faces_out


def extract_chunk_pedestrian(
    p_data: dict[str, Any], chunk_id: str, center_xz: list[float]
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Extrae IDs estables basados en OSM/geometria para plazas (`plaza_*`) y aceras (`acera_*`)."""
    cx, cz = center_xz
    plazas_out: list[dict[str, Any]] = []
    aceras_out: list[dict[str, Any]] = []

    for area in p_data.get("areas", []) or []:
        ring = area.get("outer_ring_local", []) or []
        if len(ring) < 3:
            continue
        ys = area.get("outer_ring_y", []) or []
        avg_y = sum(float(v) for v in ys) / len(ys) if ys else 0.0
        n = len(ring)
        area2 = 0.0
        sx = sz = 0.0
        for i in range(n):
            x0, z0 = ring[i]
            x1, z1 = ring[(i + 1) % n]
            area2 += x0 * z1 - x1 * z0
            sx += x0
            sz += z0
        cw_x = sx / n + cx
        cw_z = sz / n + cz
        area_m2 = abs(area2) * 0.5
        osm_key = _clean_key(area.get("osm_id", "") or "sinosm")
        sig = f"{osm_key}|{_q10(cw_x)}|{_q10(cw_z)}|{_q10(area_m2)}|{n}"
        surface_id = f"plaza_{osm_key}_{(_fnv1a_32(sig) & 0xFFFFFF):06x}"
        plazas_out.append(
            {
                "surface_id": surface_id,
                "osm_id": area.get("osm_id", ""),
                "zone_type": area.get("zone_type", "plaza"),
                "name": area.get("name", ""),
                "area_m2": _r2(area_m2),
                "center_world_xyz": [_r2(cw_x), _r2(avg_y), _r2(cw_z)],
                "outer_ring_world_xz": [[_r2(pt[0] + cx), _r2(pt[1] + cz)] for pt in ring],
            }
        )

    for wk in p_data.get("walkways", []) or []:
        pts = wk.get("points_local", []) or []
        if len(pts) < 2:
            continue
        length_m = 0.0
        pts_world = []
        sum_x = sum_z = 0.0
        for i, p in enumerate(pts):
            wx = float(p[0]) + cx
            wz = float(p[2]) + cz
            pts_world.append([_r2(wx), _r2(p[1]), _r2(wz)])
            sum_x += wx
            sum_z += wz
            if i > 0:
                dx = pts[i][0] - pts[i - 1][0]
                dz = pts[i][2] - pts[i - 1][2]
                length_m += math.hypot(dx, dz)
        mid_x = sum_x / len(pts)
        mid_z = sum_z / len(pts)
        osm_key = _clean_key(wk.get("osm_id", "") or "sinosm")
        sig = f"{osm_key}|{_q10(mid_x)}|{_q10(mid_z)}|{_q10(length_m)}|{len(pts)}"
        walkway_id = f"acera_{osm_key}_{(_fnv1a_32(sig) & 0xFFFFFF):06x}"
        aceras_out.append(
            {
                "walkway_id": walkway_id,
                "osm_id": str(wk.get("osm_id", "")),
                "kind": wk.get("kind", "footway"),
                "name": wk.get("name", ""),
                "surface": wk.get("surface", ""),
                "width_m": _r2(float(wk.get("width_m", 2.0))),
                "length_m": _r2(length_m),
                "is_bridge": bool(wk.get("is_bridge", False)),
                "is_tunnel": bool(wk.get("is_tunnel", False)),
                "start_world_xyz": pts_world[0],
                "end_world_xyz": pts_world[-1],
                "points_world_xz": [[p[0], p[2]] for p in pts_world],
            }
        )

    return plazas_out, aceras_out


def _write_zone_markdown(
    zone_cfg: dict[str, Any], chunk_payloads: dict[str, dict[str, Any]]
) -> Path:
    zonas_dir = OUT_DIR / "zonas"
    zonas_dir.mkdir(parents=True, exist_ok=True)
    md_path = zonas_dir / f"{zone_cfg['slug']}.md"
    lines: list[str] = [
        f"# {zone_cfg['title']}",
        "",
        f"Chunks cubiertos: {', '.join(f'`{c}`' for c in zone_cfg['chunks'])}",
        "",
    ]

    for cid in zone_cfg["chunks"]:
        payload = chunk_payloads.get(cid)
        if not payload:
            lines.append(f"## Chunk `{cid}` (sin datos vectoriales activos)")
            lines.append("")
            continue
        lines.extend(
            [
                f"## Chunk `{cid}` (centro mundo XZ: `{payload['center_world_xz']}`)",
                "",
                f"- Edificios: **{len(payload['buildings'])}** | Fachadas: **{len(payload['faces'])}** | Plazas: **{len(payload['plazas'])}** | Aceras/caminos: **{len(payload['aceras'])}**",
                f"- Detalle JSON completo: [chunks/{cid}.json](../chunks/{cid}.json)",
                "",
            ]
        )

        # Comercios reales destacados y sus fachadas
        poi_bldgs = [b for b in payload["buildings"] if b["pois"]]
        if poi_bldgs:
            lines.append("### Edificios con comercio/POI real")
            lines.append("")
            lines.append("| Edificio (`building_key`) | Comercios/POI | Centro mundo `(x, z)` | Altura | Caras principales (ancho x alto, orientacion) |")
            lines.append("|---|---|---|---|---|")
            face_map = {f["face_id"]: f for f in payload["faces"]}
            for b in poi_bldgs[:25]:
                poi_txt = ", ".join(f"{p['name']} ({p['category']})" for p in b["pois"][:3])
                # Prioriza caras con POI o mas anchas
                b_faces = [face_map[fid] for fid in b["face_ids"] if fid in face_map]
                b_faces.sort(key=lambda f: (len(f["pois"]) > 0, f["width_m"]), reverse=True)
                caras_txt = "<br>".join(
                    f"`{f['face_id']}` ({f['width_m']}x{f['height_m']}m, {f['cardinal']})"
                    for f in b_faces[:4]
                )
                cx_w, _, cz_w = b["centroid_world_xyz"]
                lines.append(
                    f"| `{b['building_key']}` | {poi_txt} | `({cx_w}, {cz_w})` | {b['height_m']} m | {caras_txt} |"
                )
            lines.append("")

        # Plazas y aceras principales
        if payload["plazas"]:
            lines.append("### Plazas y superficies peatonales (`superficies.json`)")
            lines.append("")
            lines.append("| `surface_id` | Tipo | Nombre OSM | Area (`m2`) | Centro `(x, z)` |")
            lines.append("|---|---|---|---|---|")
            for pl in sorted(payload["plazas"], key=lambda x: x["area_m2"], reverse=True)[:15]:
                cx_w, _, cz_w = pl["center_world_xyz"]
                lines.append(
                    f"| `{pl['surface_id']}` | {pl['zone_type']} | {pl['name'] or '-'} | {pl['area_m2']} | `({cx_w}, {cz_w})` |"
                )
            lines.append("")

        if payload["aceras"]:
            lines.append("### Tramos peatonales y paseos (`tramos.json`)")
            lines.append("")
            lines.append("| `walkway_id` | OSM | Nombre / Tipo | Longitud | Ancho | Inicio `(x, z)` -> Fin `(x, z)` |")
            lines.append("|---|---|---|---|---|---|")
            for wk in sorted(payload["aceras"], key=lambda x: x["length_m"], reverse=True)[:15]:
                sx, _, sz = wk["start_world_xyz"]
                ex, _, ez = wk["end_world_xyz"]
                lbl = wk["name"] or wk["kind"]
                lines.append(
                    f"| `{wk['walkway_id']}` | `{wk['osm_id']}` | {lbl} | {wk['length_m']} m | {wk['width_m']} m | `({sx}, {sz})` -> `({ex}, {ez})` |"
                )
            lines.append("")

    md_path.write_text("\n".join(lines), encoding="utf-8")
    return md_path


def main() -> None:
    if not WORLD_DIR.exists():
        raise FileNotFoundError(f"No existe {WORLD_DIR}")

    world_idx = json.loads((WORLD_DIR / "world_index.json").read_text(encoding="utf-8"))
    catalog = json.loads(CATALOG_IDX_PATH.read_text(encoding="utf-8"))["recursos"]

    chunks_out_dir = OUT_DIR / "chunks"
    chunks_out_dir.mkdir(parents=True, exist_ok=True)
    (OUT_DIR / "zonas").mkdir(parents=True, exist_ok=True)

    guide_chunks: list[dict[str, Any]] = []
    cached_highlights: dict[str, dict[str, Any]] = {}
    highlight_ids = {cid for z in HIGHLIGHT_ZONES for cid in z["chunks"]}

    tot_buildings = 0
    tot_faces = 0
    tot_plazas = 0
    tot_aceras = 0
    tot_poi_faces = 0

    for ch in world_idx.get("chunks", []):
        cid = ch["id"]
        ch_dir = WORLD_DIR / ch["dir"]
        center_xz = ch.get("center_world_xz", [0.0, 0.0])

        b_path = ch_dir / "buildings_and_pois.json"
        p_path = ch_dir / "pedestrian_zones.json"

        buildings: list[dict[str, Any]] = []
        faces: list[dict[str, Any]] = []
        plazas: list[dict[str, Any]] = []
        aceras: list[dict[str, Any]] = []

        if b_path.exists():
            b_data = json.loads(b_path.read_text(encoding="utf-8"))
            buildings, faces = extract_chunk_buildings_and_faces(b_data, cid)

        if p_path.exists():
            p_data = json.loads(p_path.read_text(encoding="utf-8"))
            plazas, aceras = extract_chunk_pedestrian(p_data, cid, center_xz)

        if not (buildings or faces or plazas or aceras):
            continue

        poi_faces = sum(1 for f in faces if f["pois"])
        tot_buildings += len(buildings)
        tot_faces += len(faces)
        tot_plazas += len(plazas)
        tot_aceras += len(aceras)
        tot_poi_faces += poi_faces

        payload = {
            "chunk_id": cid,
            "cx": ch["cx"],
            "cy": ch["cy"],
            "center_world_xz": [_r2(center_xz[0]), _r2(center_xz[1])],
            "buildings": buildings,
            "faces": faces,
            "plazas": plazas,
            "aceras": aceras,
        }
        (chunks_out_dir / f"{cid}.json").write_text(
            json.dumps(payload, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )
        if cid in highlight_ids:
            cached_highlights[cid] = payload

        guide_chunks.append(
            {
                "chunk_id": cid,
                "cx": ch["cx"],
                "cy": ch["cy"],
                "center_world_xz": [_r2(center_xz[0]), _r2(center_xz[1])],
                "guide_json": f"chunks/{cid}.json",
                "buildings": len(buildings),
                "faces": len(faces),
                "faces_with_poi": poi_faces,
                "plazas": len(plazas),
                "aceras": len(aceras),
            }
        )

    zone_docs = []
    for z in HIGHLIGHT_ZONES:
        md_path = _write_zone_markdown(z, cached_highlights)
        zone_docs.append({"slug": z["slug"], "title": z["title"], "doc": f"zonas/{md_path.name}"})

    index_payload = {
        "schema_version": 1,
        "coordinate_system": {
            "scale": "1 unidad = 1 metro",
            "axes": "+X = Este, -Z = Norte, +Y = arriba",
            "face_id_rule": "edif_<ref_catastro|id>_<cardinal>_<fnv1a_8hex> basado en ref + orientacion/centroide/dimensiones (invariante ante orden de vertices y chunks)",
            "plaza_id_rule": "plaza_<osm_id>_<fnv1a_6hex> basado en osm_id + centroide/area",
            "walkway_id_rule": "acera_<osm_id>_<fnv1a_6hex> basado en osm_id + centroide/longitud",
        },
        "totals": {
            "chunks_with_entities": len(guide_chunks),
            "buildings": tot_buildings,
            "faces": tot_faces,
            "faces_with_poi": tot_poi_faces,
            "plazas": tot_plazas,
            "aceras": tot_aceras,
        },
        "catalog_summary": {
            "modelos": len(catalog.get("modelos", {})),
            "texturas": len(catalog.get("texturas", {})),
            "materiales": len(catalog.get("materiales", {})),
            "conjuntos": len(catalog.get("conjuntos", {})),
        },
        "highlight_zones": zone_docs,
        "chunks": guide_chunks,
    }
    (OUT_DIR / "indice_zonas_guia.json").write_text(
        json.dumps(index_payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    readme_lines = [
        "# Guia Espacial para Agente de Assets / Street View",
        "",
        "Este directorio (`docs_agente_assets/`) se regenera automaticamente con `python pipeline/export_agent_guide.py` y **nunca modifica `assets/biblioteca/`**.",
        "",
        "## Totales indexados en la isla",
        "",
        f"- Chunks con geometria urbana: **{len(guide_chunks)}**",
        f"- Edificios del Catastro: **{tot_buildings}**",
        f"- Caras de fachada estables (`edif_*_<card>_<hash>`): **{tot_faces}** ({tot_poi_faces} con POI comercial asignado)",
        f"- Plazas peatonales (`plaza_*`): **{tot_plazas}**",
        f"- Tramos/paseos peatonales (`acera_*`): **{tot_aceras}**",
        f"- Biblioteca enlazada: **{len(catalog.get('modelos', {}))}** modelos GLB, **{len(catalog.get('texturas', {}))}** carpetas de texturas, **{len(catalog.get('materiales', {}))}** materiales, **{len(catalog.get('conjuntos', {}))}** conjuntos de referencia",
        "",
        "## Coordenadas, sincronizacion e IDs estables",
        "",
        "- **Sistema de ejes:** `1 unidad = 1 m`, `+X` = Este, `-Z` = Norte, `+Y` = arriba.",
        "- **Caras (`edif_<ref_catastro>_<cardinal>_<fnv1a8>`):** derivadas unicamente de referencia catastral, centroide de cara, alto, ancho y acimut (no cambian al reordenar vertices ni regenerar chunks).",
        "- **Plazas (`plaza_<osm>_<fnv1a6>`) y Aceras (`acera_<osm>_<fnv1a6>`):** basadas en `osm_id` + centroide/area/longitud geometrica.",
        "- **Estado limpio:** `assets/mapa/zonas/` se entrega vacio para poblar modularmente por subzonas.",
        "- **Sincronizacion hacia `game/`:** ejecutar `python pipeline/sync_game_assets.py` (o `--mode export` antes de empaquetar) para enlazar/copiar `assets/` a `game/assets_runtime/` sin alterar `assets/biblioteca/`.",
        "- **Validacion aislada:** abrir `game/scenes/tests/AssetPipelineTest.tscn` para probar barandilla en pendiente, cenefa en U, ventana en centro inferior del vano, `F5` y `F6`/`K` sin tocar `assets/mapa/zonas/`.",
        "- **Inspeccion en mapa completo:** Pulsa `F6` para apuntar a cualquier fachada/plaza/acera en `WorldRoot.tscn` y `K` para copiar el snippet JSON listo para pegar en `assets/mapa/zonas/`. Pulsa `F5` para recargar al instante sin duplicados.",
        "",
        "## Estructura de `assets/mapa/zonas/<zona>/<subzona>/`",
        "",
        "- `zona.json`: metadata opcional (`nombre`, `activa`).",
        "- `objetos.json`: array/objeto `items` con `{id, asset_id, pos_xz, y_offset, rot_deg, scale, snap_to_ground}`.",
        "- `tramos.json`: array/objeto `items` con `{id, tipo|conjunto, puntos_xz, y_offset, snap_to_ground, pretil}`.",
        "- `fachadas.json`: array/objeto `items` con `{face_id, material, pisos_material, ventanas, contraventanas, balcón, balcon_cada_pisos, planta_baja: {tipo, puerta_id, rotulo}, zocalo_material}`.",
        "- `superficies.json`: array/objeto `items` con `{id, tipo, surface_id|walkway_id|poligono_xz, franja_puntos_xz, material, textura_id, ancho_m, uv_offset, uv_scale, y_offset}`.",
        "- `areas.json`: array/objeto `items` con `{id, poligono_xz, assets, densidad_por_100m2, semilla, evitar_calzadas, evitar_edificios, escala_rango}`.",
        "",
        "## Zonas de arranque rapido",
        "",
    ]
    for z in zone_docs:
        readme_lines.append(f"- [{z['title']}]({z['doc']})")
    readme_lines.append("")
    (OUT_DIR / "README.md").write_text("\n".join(readme_lines), encoding="utf-8")

    print(
        f"Guide exported: {len(guide_chunks)} chunks, {tot_buildings} buildings, "
        f"{tot_faces} faces ({tot_poi_faces} POI), {tot_plazas} plazas, {tot_aceras} walkways."
    )


if __name__ == "__main__":
    main()
