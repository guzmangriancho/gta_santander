"""Paint dry sand on La Concha cove (OSM 961525275), material only."""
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
OSM = Path('/tmp/cabo-qa/961525275.json')
T = Transformer.from_crs(4326, 25830, always_xy=True)

def main():
    d = json.loads(OSM.read_text())['elements']
    xy = {n['id']: T.transform(n['lon'], n['lat']) for n in d if n['type'] == 'node'}
    ring = [xy[n] for n in next(n for n in d if n['type'] == 'way')['nodes']]
    region = Polygon([(x - 435192, -(y - 4812440)) for x, y in ring]).buffer(0)
    mask = np.asarray(Image.open(P).convert('L')).copy()
    x, z = np.meshgrid(928 + np.arange(mask.shape[1]) + .5, -2175 + np.arange(mask.shape[0]) + .5)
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
