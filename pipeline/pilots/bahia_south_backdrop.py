"""Bake visual-only southern hills from IGN's public ETRS89 / UTM 30N MDT25.

This does not create chunks, colliders, roads or play space. The near edge is
submerged and the far east/west flanks taper to water beyond the intended views.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import struct
import numpy as np
import rasterio
from scipy.ndimage import map_coordinates


def build(source: Path, output: Path, world_index: Path) -> None:
    with rasterio.open(source) as dem:
        if dem.crs.to_epsg() != 25830:
            raise ValueError("IGN DEM must be ETRS89 / UTM 30N")
        bx, by = np.meshgrid(np.arange(427550., 448451., 50.), np.arange(4809600., 4798550., -50.))
        u, v = (~dem.transform) * (bx, by)
        h = map_coordinates(dem.read(1).astype(np.float32), [v-.5,u-.5], order=1, mode="nearest")
    # Clear the entire playable rectangle, including roads and the synthetic
    # water, rather than starting the decorative MDT inside the old canal.
    # Two cells of clearance also keep triangles spanning the rim submerged.
    world = json.loads(world_index.read_text())
    north_origin = float(world['origin_e_n_m'][1])
    playable_south = north_origin - float(world['world_bounds_xz'][3])
    north = np.clip((playable_south - 100. - by) / 490., 0., 1.)
    flanks = np.minimum(np.clip((bx - 427550.) / 1350., 0., 1.), np.clip((448450. - bx) / 1350., 0., 1.))
    # Keep the natural height (including Pico Llen) in the viewing area.
    taper = np.minimum(north, flanks)
    taper = taper * taper * (3. - 2. * taper)
    h = np.where(h > 0., h * taper, -3.)
    h = np.where(taper < .001, -3., h)
    dz, dx = np.gradient(h, 50.)
    normals = np.stack([-dx, np.ones_like(h), -dz], axis=-1)
    normals /= np.linalg.norm(normals, axis=-1, keepdims=True)
    vertices = np.stack([bx-435192., h, 4812440.-by], axis=-1)
    if float(h.max()) < 550.:
        raise ValueError("The DEM does not include the summit area of Peña Cabarga")
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("wb") as f:
        f.write(struct.pack("<4sIII", b"GTAT", 1, h.shape[1], h.shape[0]))
        f.write(vertices.astype("<f4").tobytes())
        f.write(normals.astype("<f4").tobytes())
    print(f"{h.size} terrain samples, peak {h.max():.1f} m, {output}")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("--world-index", type=Path, default=Path(__file__).resolve().parents[2] / "data/processed/world/world_index.json")
    args = p.parse_args()
    build(args.source, args.output, args.world_index)
