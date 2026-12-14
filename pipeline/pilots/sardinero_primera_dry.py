"""Patch two visually verified dry beach gaps at the ends of Sardinero I."""
from pathlib import Path

import numpy as np
from PIL import Image
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import Polygon

from costa_procedural import Raster, layer, native_samples
from playas_liencres import smooth

ROOT = Path(__file__).resolve().parents[2]
P = ROOT / 'game/pilot_coastal_materials/atlas-sardinero-arena-seca.png'
# Trace from the matched 550 m PNOA frame and limit to the OSM dry beach.
# Frame origin = (1290,-1475); one px = 550/700 m. Excludes the promenade.
RINGS = [
    [(177,282),(193,252),(205,224),(215,210),(241,240),(269,263),(285,294),
     (291,323),(275,338),(247,317),(225,338),(213,323),(202,307)],
    [(417,511),(438,499),(460,490),(481,471),(507,457),(528,463),
     (529,480),(519,495),(510,507),(473,511),(449,524),(433,528)],
]


def main():
    mask=np.asarray(Image.open(P).convert('L')).copy()
    shapes=[Polygon([(1290+x*550/700,-1475+z*550/700) for x,z in ring]) for ring in RINGS]
    regions=union_all(shapes)
    x,z=np.meshgrid(928+np.arange(mask.shape[1])+.5,-2175+np.arange(mask.shape[0])+.5)
    sel=contains_xy(regions,x,z)
    pts=np.column_stack((x[sel],z[sel]))
    near=[]
    for name in ['calles_osm','peatonal_osm','edificios_catastro']:
        for g,t in layer(name):
            if g.intersects(regions.buffer(8)):
                if name=='calles_osm' and (t.get('bridge') not in (None,'','no') or t.get('tunnel') not in (None,'','no')):
                    continue
                radius=4.5 if name=='calles_osm' and t.get('highway') not in ('footway','path','steps','cycleway') else 3.
                near.append(g.buffer(radius))
    hard=contains_xy(union_all(near),pts[:,0],pts[:,1])
    r,g,b=Raster('ortofoto_ref_continuo.tif').read(pts).T
    pale=(r>114)&(g>105)&(r-b>13)&(r-b<73)&(r-g>0)&(r-g<33)&(g-b>5)&(g-b<54)
    h=native_samples(pts)
    good=(h>.4)&(h<7.)&~hard&pale
    detail=smooth(0.,4.,distance(regions.boundary,points(pts)))
    new=np.maximum(mask[sel],np.rint(np.where(good,detail*255,0)).astype('uint8'))
    print('Texels reforzados:',np.count_nonzero(new>mask[sel]))
    mask[sel]=new
    Image.fromarray(mask).save(P,optimize=True)


if __name__=='__main__':
    main()
