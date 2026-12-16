"""Builds compact 2D map data for the in-game minimap / full map.

Outputs (data/processed/world/map/):
  map_data.json  - roads (by class), street names, building footprints, places, POIs
  map_base.png   - land/sea base image with soft hillshade, covering world_bounds_xz
"""

from __future__ import annotations

import json
import os
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from src.terminal_roads import RELATIVE_PATH, trim_road_parts
from shapely.geometry import LineString, Polygon, box, shape

ROOT = Path(__file__).resolve().parents[1]
VEC = ROOT / "datos_reales" / "vectorial"
WORLD = Path(os.environ.get("MAP_WORLD", ROOT / "data" / "processed" / "world"))
OUT = WORLD / "map"

idx = json.loads((WORLD / "world_index.json").read_text(encoding="utf8"))

# Allow over-water lines only where the exported world has a bridge deck.
from collections import defaultdict
from shapely import make_valid
from shapely.ops import unary_union

OE, ON = idx["origin_e_n_m"]
BX0, BZ0, BX1, BZ1 = idx["world_bounds_xz"]
BOUNDS = box(BX0, BZ0, BX1, BZ1)
bp = json.loads((ROOT / "datos_reales" / "island_blueprint.json").read_text(encoding="utf8"))
outlines = [bp[key]["outline"] for key in ("island", "somo_island")]
if "pedrena_outline" in bp["somo_island"]:
    outlines.append(bp["somo_island"]["pedrena_outline"])
LAND = unary_union([
    make_valid(Polygon([(e-OE, ON-n) for e, n in outline["coordinates"][0]]))
    for outline in outlines
]).intersection(BOUNDS)
# Conservatively inset by one metre to account for integer coordinate encoding.
ROAD_LAND = LAND.buffer(-0.8)


def baked_bridge_masks():
    spans = defaultdict(list)
    for chunk in idx["chunks"]:
        path = WORLD / chunk["dir"] / "road_graph.json"
        if not path.is_file() or not path.with_name("roads_mesh.bin").is_file():
            continue
        graph = json.loads(path.read_text(encoding="utf8"))
        x0, z0 = graph["chunk_center_world_xz"]
        for edge in graph["edges"]:
            if edge["structure"] != "bridge" or len(edge["spline_points_local"]) < 2:
                continue
            xy = [(x+x0, z+z0) for x, _, z in edge["spline_points_local"]]
            spans[str(edge["osm_id"])].append(LineString(xy).buffer(max(2.0, edge["width_m"]*0.5)))
    return {osm_id: unary_union(parts).intersection(BOUNDS) for osm_id, parts in spans.items()}


def xz(e: float, n: float) -> tuple[float, float]:
    return (e - OE, -(n - ON))


def inside(x: float, z: float, m: float = 200.0) -> bool:
    return BX0 - m <= x <= BX1 + m and BZ0 - m <= z <= BZ1 + m


# Road classes: 0 motorway/trunk, 1 primary, 2 secondary/tertiary, 3 residential,
# 4 service/track, 5 pedestrian/footway/path
ROAD_CLASS = {
    "motorway": 0, "motorway_link": 0, "trunk": 0, "trunk_link": 0,
    "primary": 1, "primary_link": 1,
    "secondary": 2, "secondary_link": 2, "tertiary": 2, "tertiary_link": 2,
    "residential": 3, "unclassified": 3, "living_street": 3, "busway": 3,
    "service": 4, "track": 4, "raceway": 4,
    "pedestrian": 5, "footway": 5, "path": 5, "steps": 5, "cycleway": 5,
}
SIMPLIFY = {0: 2.0, 1: 1.5, 2: 1.5, 3: 1.0, 4: 1.5, 5: 1.5}


def flat(coords) -> list[int]:
    out: list[int] = []
    for x, z in coords:
        out += [int(round(x)), int(round(z))]
    return out


def build_roads() -> tuple[list, list[str]]:
    data = json.loads((VEC / "calles_osm.geojson").read_text(encoding="utf8"))
    names: list[str] = []
    name_idx: dict[str, int] = {}
    roads = []
    bridge_masks = baked_bridge_masks()
    preview_manifest = os.environ.get("MAP_ROAD_TERMINALS")
    manifest_path = Path(preview_manifest) if preview_manifest else ROOT / RELATIVE_PATH
    manifest = json.loads(manifest_path.read_text(encoding="utf8")) if manifest_path.exists() else {}
    road_terminals = manifest.get("ways", {})
    for f in data["features"]:
        p = f["properties"]
        cls = ROAD_CLASS.get(p.get("highway") or "")
        if cls is None:
            continue
        g = f["geometry"]
        if g["type"] == "LineString":
            lines = [g["coordinates"]]
        elif g["type"] == "MultiLineString":
            lines = g["coordinates"]
        elif g["type"] == "Polygon":
            lines = [g["coordinates"][0]]
        else:
            continue
        nm = (p.get("name") or "").strip()
        ni = -1
        if nm:
            if nm not in name_idx:
                name_idx[nm] = len(names)
                names.append(nm)
            ni = name_idx[nm]
        osm_id = str(p.get("osm_id"))
        bridge = bridge_masks.get(osm_id)
        if osm_id in road_terminals:
            lines = trim_road_parts(lines, road_terminals[osm_id])
        for line in lines:
            pts = [xz(c[0], c[1]) for c in line]
            if len(pts) < 2 or not any(inside(x, z) for x, z in pts):
                continue
            # Clip after simplification so a chord cannot cut across a bay.
            ls = LineString(pts).simplify(SIMPLIFY[cls], preserve_topology=False)
            cut = ls.intersection(ROAD_LAND)
            if bridge is not None:
                wet_deck = ls.intersection(bridge).difference(ROAD_LAND)
                if not wet_deck.is_empty:
                    cut = cut.union(wet_deck)
            if cut.geom_type == "LineString" and not cut.is_empty:
                parts = [cut]
            elif cut.geom_type in ("MultiLineString", "GeometryCollection"):
                parts = [g for g in cut.geoms if g.geom_type == "LineString"]
            else:
                parts = []
            for part in parts:
                fl = flat(part.coords)
                if len({tuple(fl[i:i+2]) for i in range(0, len(fl), 2)}) >= 2:
                    roads.append([cls, ni, fl])
    # A surveyed, baked local deck may deliberately span a gap in the map's
    # separate dry-land mask. Fail if either named source endpoint has moved.
    for tie in manifest.get("map_ties", []):
        points = tie["points_xz"]
        if LineString(points).length > 12 or len(points) < 2:
            raise ValueError(f"Expected a short map tie: {tie['name']}")
        classes = []
        for name, endpoint in ((tie["left_name"], points[0]), (tie["right_name"], points[-1])):
            idx = name_idx[name]
            styles = {cls for cls, ni, coords in roads if ni == idx and endpoint in (coords[:2], coords[-2:])}
            if len(styles) != 1:
                raise ValueError(f"Map tie endpoint moved: {name}, {endpoint}")
            classes.extend(styles)
        roads.append([min(classes), name_idx[tie["name"]], flat(points)])
    # Draw order: minor first so major roads overlay them
    roads.sort(key=lambda r: -r[0])
    return roads, names


def build_buildings() -> list:
    data = json.loads((VEC / "edificios_catastro.geojson").read_text(encoding="utf8"))
    out = []
    for f in data["features"]:
        geom = shape(f["geometry"])
        polys = list(geom.geoms) if geom.geom_type == "MultiPolygon" else [geom]
        for poly in polys:
            ring = [xz(e, n) for e, n in poly.exterior.coords]
            pg = Polygon(ring)
            if pg.area < 12.0:
                continue
            pg = pg.simplify(0.8, preserve_topology=True)
            if pg.is_empty or pg.geom_type != "Polygon":
                continue
            fl = flat(list(pg.exterior.coords)[:-1])
            if len(fl) >= 6:
                out.append(fl)
    return out


PLACE_TIER = {"city": 0, "town": 1, "suburb": 1, "village": 2, "neighbourhood": 2,
              "hamlet": 3, "locality": 3, "square": 3, "islet": 3, "island": 2}


def poi_category(p: dict) -> tuple[str, int] | None:
    am, sh, tu, le = p.get("amenity"), p.get("shop"), p.get("tourism"), p.get("leisure")
    nat, hist = p.get("natural"), p.get("historic")
    if tu in ("museum", "attraction", "viewpoint", "gallery") or hist in ("castle", "monument", "building", "church", "fort", "lighthouse"):
        return "culture", 1
    if nat == "beach":
        return "beach", 1
    if le in ("park", "garden", "nature_reserve"):
        return "park", 1
    if le in ("stadium", "sports_centre"):
        return "sport", 2
    if tu in ("hotel", "hostel", "guest_house", "apartment"):
        return "hotel", 2
    if am in ("restaurant", "cafe", "bar", "pub", "fast_food", "ice_cream", "biergarten"):
        return "food", 3
    if am in ("hospital", "clinic", "pharmacy", "doctors"):
        return "health", 2 if am == "hospital" else 3
    if am == "fuel":
        return "fuel", 2
    if am in ("school", "university", "college"):
        return "edu", 2 if am != "school" else 3
    if am in ("place_of_worship",):
        return "culture", 2
    if am in ("bank", "post_office", "police", "townhall", "library", "theatre", "cinema", "arts_centre"):
        return "service", 2
    if am in ("ferry_terminal", "bus_station") or p.get("railway") == "station":
        return "transport", 1
    if sh:
        return "shop", 3
    return None


def build_points() -> tuple[list, list]:
    data = json.loads((VEC / "pois_comercios_osm.geojson").read_text(encoding="utf8"))
    places, pois = [], []
    for f in data["features"]:
        p = f["properties"]
        nm = (p.get("name") or "").strip()
        if not nm:
            continue
        x, z = xz(*f["geometry"]["coordinates"][:2])
        if not inside(x, z, 0):
            continue
        pl = p.get("place")
        if pl in PLACE_TIER:
            places.append([nm, PLACE_TIER[pl], int(x), int(z)])
            continue
        cat = poi_category(p)
        if cat:
            pois.append([nm, cat[0], cat[1], int(x), int(z)])
    for lm in idx.get("landmarks", []):
        tg = lm.get("target_world")
        if tg:
            pois.append([str(lm["name"]), "landmark", 0, int(tg[0]), int(tg[2])])
    return places, pois


def build_base_image() -> None:
    meta = json.loads((WORLD / "overview_terrain_meta.json").read_text(encoding="utf8"))
    gw, gh = meta["grid_w"], meta["grid_h"]
    raw = (WORLD / "overview_terrain.bin").read_bytes()
    assert raw[:4] == b"GTAT"
    verts = np.frombuffer(raw, dtype="<f4", count=gw * gh * 3, offset=16).reshape(gh, gw, 3)
    xs, ys, zs = verts[..., 0], verts[..., 1], verts[..., 2]
    # Order grid so row 0 = min z (north), col 0 = min x (west)
    if xs[0, 0] > xs[0, -1]:
        ys = ys[:, ::-1]
    if zs[0, 0] > zs[-1, 0]:
        ys = ys[::-1, :]
    up = 4
    img = Image.fromarray(ys.astype(np.float32), mode="F").resize((gw * up, gh * up), Image.Resampling.BICUBIC)
    h = np.asarray(img)
    # The overview DEM supplies shade, not shoreline: at 50 m it can erase
    # narrow banks or make a dry road appear to float on the map.
    iw, ih = img.size
    aa = 2
    coast = Image.new("L", (iw * aa, ih * aa))
    draw = ImageDraw.Draw(coast)
    scale_x, scale_z = iw * aa / (BX1 - BX0), ih * aa / (BZ1 - BZ0)
    def pixels(ring):
        return [((x - BX0) * scale_x, (z - BZ0) * scale_z) for x, z in ring.coords]
    for poly in (LAND.geoms if hasattr(LAND, "geoms") else [LAND]):
        if poly.geom_type != "Polygon":
            continue
        draw.polygon(pixels(poly.exterior), fill=255)
        for hole in poly.interiors:
            draw.polygon(pixels(hole), fill=0)
    land = np.asarray(coast.resize((iw, ih), Image.Resampling.BOX), dtype=np.float32)[..., None] / 255.0
    gy, gx = np.gradient(h)
    shade = np.clip(1.0 + (-gx - gy) * 0.035, 0.82, 1.12)[..., None]
    elev = np.clip(h / 250.0, 0.0, 1.0)[..., None]
    land_lo = np.array([0.19, 0.21, 0.23])
    land_hi = np.array([0.24, 0.27, 0.25])
    land_col = (land_lo * (1 - elev) + land_hi * elev) * shade
    sea_col = np.array([0.08, 0.16, 0.24])
    col = sea_col * (1 - land) + land_col * land
    Image.fromarray((np.clip(col, 0, 1) * 255).astype(np.uint8), "RGB").save(OUT / "map_base.png")


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    build_base_image()
    roads, names = build_roads()
    buildings = build_buildings()
    places, pois = build_points()
    data = {
        "version": 1,
        "bounds": [BX0, BZ0, BX1, BZ1],
        "names": names,
        "roads": roads,
        "buildings": buildings,
        "places": places,
        "pois": pois,
    }
    (OUT / "map_data.json").write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf8")
    print(f"roads={len(roads)} names={len(names)} buildings={len(buildings)} places={len(places)} pois={len(pois)}")


if __name__ == "__main__":
    main()
