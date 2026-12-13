"""Bake sparse urban extension pages with 6 m of padding around each 500 m cell."""
import json

import numpy as np
from affine import Affine
from PIL import Image
from rasterio.features import rasterize
from shapely.geometry import Point, Polygon, box

from suelo_urbano_manzanas import BOUNDS as CENTRO, MATERIALS, ROOT, compute

BOUNDS=(-2650,-370,-830,1100)
PAGE_M=500
GUTTER=6
N=512
DEST=MATERIALS/'manzanas-mapa'
# E/N 432942,4811860,434082,4812510 PNOA crop, 1 m/px. The straight
# tree-lined Alameda walkway itself is paved; only verified green beds subtract.
LAWNS=[[(234,481),(260,485),(282,493),(277,515),(267,525),(253,548),(221,544),(212,527),(227,508)],
       [(331,497),(352,488),(362,496),(367,528),(363,542),(352,558),(329,543),(317,529),(324,515)],
       [(815,548),(831,544),(835,559),(836,578),(823,585),(808,574)],
       [(968,487),(985,466),(1020,440),(1058,427),(1107,427),(1140,414),(1140,431),(1103,451),(1084,452),(1027,477),(1008,497),(976,515),(961,512)],
       [(89,71),(150,55),(165,58),(171,67),(140,75),(107,85),(85,85)],
       [(93,300),(117,293),(135,278),(150,282),(151,298),(128,306),(109,318),(97,316)],
       [(1002,388),(1012,380),(1032,383),(1054,396),(1041,417),(1024,425),(1008,418)]]


def build():
    info=json.loads((ROOT/'data/processed/world/world_index.json').read_text())
    size=info['chunk_size_m']
    assert size==PAGE_M
    xmin,zmin,_,_=info['world_bounds_xz']
    nx,nz=info['grid_size_x_y']
    green= [Polygon([(u-2250,v-70) for u,v in ring]).buffer(0) for ring in LAWNS]
    paved,green_all,num=compute(BOUNDS,extra_green=green)
    # Preserve the published centre, including exclusions, in every overlap.
    # A two-metre overlap under the existing centre avoids bilinear seams.
    center_core=box(CENTRO[0]+2,CENTRO[1]+2,CENTRO[2]-2,CENTRO[3]-2)
    new=paved.difference(center_core)
    for pos,want in [((-1666,344), True),((-1640,326),True),((-2005,449),False),((-1898,450),False)]:
        assert new.covers(Point(*pos))==want, (pos,want)
    DEST.mkdir(exist_ok=True)
    used=[]
    for iz in range(nz):
        z=zmin+iz*size
        for ix in range(nx):
            x=xmin+ix*size
            cell=box(x-GUTTER,z-GUTTER,x+size+GUTTER,z+size+GUTTER)
            if not cell.intersects(new):
                continue
            g=new.intersection(cell)
            if g.is_empty or g.area <= 0: continue
            step=(size+2*GUTTER)/N
            image=rasterize([(g,255)],out_shape=(N,N),transform=Affine(step,0,x-GUTTER,0,step,z-GUTTER),dtype='uint8')
            if not np.any(image): continue
            name=f'{ix:02}_{iz:02}.png'
            Image.fromarray(image).save(DEST/name,optimize=True)
            used.append(name)
    manifest = DEST/'oeste.json'
    if manifest.exists():
        old = json.loads(manifest.read_text())['pages']
        for name in old:
            if name not in used:
                (DEST/name).unlink(missing_ok=True)
    manifest.write_text(json.dumps({'cell_m':size,'gutter_m':GUTTER,'pages':used},indent=2)+'\n')
    print(f'{num} candidate blocks, {new.area:,.0f} m2 paved outside centre, {green_all.intersection(box(*BOUNDS)).area:,.0f} m2 of protected greens, {len(used)} pages')


if __name__=='__main__':
    build()
