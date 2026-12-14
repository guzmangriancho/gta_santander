"""Extend the Sardinero dry-sand atlas east/south to paint El Camello beach.

Keeps the 1 px/m mapping and origin (928,-2175): the old canvas is pasted
unchanged at (0,0) of the new 1272x1475 canvas, so every committed patch keeps
working. Only the shader's uv size changes to vec2(1272.,1475.).
Paint limited to OSM way 28422652 (Playa del Camello) where the native terrain
is dry (0.4-7 m), the PNOA reads as pale sand, and no road/path/building is near.
"""
import json
from pathlib import Path

import numpy as np
from PIL import Image
from pyproj import Transformer
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import Polygon

from costa_procedural import Raster, layer, native_samples
from playas_liencres import smooth

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / 'game/pilot_coastal_materials/atlas-sardinero-arena-seca.png'
OSM = Path('/tmp/cabo-qa/28422652.json')
T = Transformer.from_crs(4326, 25830, always_xy=True)
ORIGIN = (928, -2175)
NEW_SIZE = (1272, 1475)  # x 928..2200, z -2175..-700

def main():
    d = json.loads(OSM.read_text())['elements']
    xy = {n['id']: T.transform(n['lon'], n['lat']) for n in d if n['type'] == 'node'}
    ring = [xy[n] for n in next(n for n in d if n['type'] == 'way')['nodes']]
    region = Polygon([(x - 435192, -(y - 4812440)) for x, y in ring]).buffer(0)
    old = np.asarray(Image.open(P).convert('L'))
    mask = np.zeros((NEW_SIZE[1], NEW_SIZE[0]), 'uint8')
    mask[:old.shape[0], :old.shape[1]] = old
    x, z = np.meshgrid(ORIGIN[0] + np.arange(NEW_SIZE[0]) + .5, ORIGIN[1] + np.arange(NEW_SIZE[1]) + .5)
    sel = contains_xy(region, x, z)
    pts = np.column_stack((x[sel], z[sel]))
    near = []
    for name in ['calles_osm', 'peatonal_osm', 'edificios_catastro']:
        for g, t in layer(name):
            if g.intersects(region.buffer(8)):
                if name == 'calles_osm' and (t.get('bridge') not in (None, '', 'no') or t.get('tunnel') not in (None, '', 'no')):
                    continue
                radius = 4.5 if name == 'calles_osm' and t.get('highway') not in ('footway', 'path', 'steps', 'cycleway') else 3.
                near.append(g.buffer(radius))
    hard = contains_xy(union_all(near), pts[:, 0], pts[:, 1]) if near else np.zeros(len(pts), bool)
    r, g, b = Raster('ortofoto_ref_continuo.tif').read(pts).T
    pale = (r > 114) & (g > 105) & (r - b > 13) & (r - b < 73) & (r - g > 0) & (r - g < 33) & (g - b > 5) & (g - b < 54)
    h = native_samples(pts)
    good = (h > .4) & (h < 7.) & ~hard & pale
    detail = smooth(0., 4., distance(region.boundary, points(pts)))
    new = np.maximum(mask[sel], np.rint(np.where(good, detail * 255, 0)).astype('uint8'))
    print('Texels reforzados:', np.count_nonzero(new > mask[sel]))
    mask[sel] = new
    Image.fromarray(mask).save(P, optimize=True)

if __name__ == '__main__':
    main()
