"""Author the two banks and dry dune belt of El Puntal from a PNOA trace.

The atlas contains authored weights, not any imagery. This pass does not
lift submerged terrain or modify the waterline, buildings or piers.
"""
import json
from pathlib import Path
import struct

import numpy as np
from PIL import Image
from shapely import contains_xy, distance, points
from shapely.geometry import Polygon

ROOT = Path(__file__).resolve().parents[2]
# Reference frame: UTM E 436600..440250, N 4810950..4812400,
# sampled north-up at 1095x435 to trace the two banks separately.
BOUNDS = (1408., 40., 3650., 1450.)
BANKS = [(115,125),(145,115),(183,96),(205,82),(249,85),(297,81),(336,72),
         (367,73),(417,83),(455,97),(491,106),(543,116),(578,123),(630,127),
         (694,133),(744,134),(806,130),(846,126),(889,126),(932,114),(966,107),(996,103),(1019,103),(1020,124),
         (996,133),(966,145),(943,157),(925,173),
         (918,180),(899,207),(879,232),(872,258),(846,260),(832,267),(791,263),
         (754,272),(710,277),(656,274),(602,264),(549,248),(511,232),(465,216),
         (414,207),(376,194),(351,184),(321,169),(288,158),(257,148),(224,151),
         (189,157),(149,164),(116,155)]
DUNES = [(180,133),(217,111),(252,106),(287,118),(324,123),(361,140),(395,152),
         (421,157),(456,174),(490,181),(532,191),(569,195),(617,203),(661,215),
         (713,218),(754,218),(791,212),(816,207),(835,217),(854,211),(860,232),
         (848,248),(822,252),(777,251),(747,252),(713,251),(679,253),(642,249),
         (610,242),(567,230),(542,219),(508,211),(479,204),(456,194),(427,183),
         (402,172),(375,164),(346,150),(313,139),(283,133),(248,124),(219,133),
         (195,142)]


def ease(x, a, b):
    t = np.clip((x-a)/(b-a), 0., 1.)
    return t*t*(3.-2.*t)


def signed(ring, x, z):
    p = Polygon(ring)
    assert p.is_valid
    return np.where(contains_xy(p,x,z),1.,-1.)*distance(p.boundary,points(x,z))


def seed_grass():
    """Sample native ground triangles so the grass has no extra floor/collider."""
    terrain = ROOT/'data/processed/world'
    idx = json.loads((terrain/'world_index.json').read_text())
    dune = Polygon(DUNES)
    rng = np.random.default_rng(26435)
    batches = []
    for tile in idx['chunks']:
        cx,cy = tile['center_world_xz']
        ox,oz = cx-250.,cy-250.
        if not (1900<cx<4420 and 0<cy<900):
            continue
        y = np.fromfile(terrain/tile['dir']/'terrain_heightmap.bin','<f4').reshape(101,101)
        for offz in (0,125.,250.,375.):
            for offx in (0,125.,250.,375.):
                x,z = rng.uniform([ox+offx,oz+offz],[ox+offx+125.,oz+offz+125.],(1950,2)).T
                a,b = (x-1408.)*.3,(z-40.)*.3
                ds = np.where(contains_xy(dune,a,b),distance(dune.boundary,points(a,b)),-1.)
                r,c=np.floor((z-oz)/5.).astype(int),np.floor((x-ox)/5.).astype(int)
                u,v=(x-ox)/5.-c,(z-oz)/5.-r
                ll,lr,ul,ur=y[r,c],y[r,c+1],y[r+1,c],y[r+1,c+1]
                h=np.where(u>=v,ll*(1.-u)+lr*(u-v)+ur*v,ll*(1.-v)+ur*u+ul*(v-u))
                # More stems on the dune saddle, with irregular open runs of sand.
                pattern=np.clip(.52+.3*np.sin(.065*x+.044*z)+.22*np.sin(.089*z-.025*x),.09,.96)
                ok=(h>1.05)&(h<9.5)&(rng.random(len(h))<ease(ds,-.25,5.)*pattern)
                n=int(ok.sum())
                if n:
                    batches.append(np.stack((x[ok],h[ok]-.02,z[ok],rng.uniform(.62,1.26,n),rng.uniform(0.,2.*np.pi,n),rng.uniform(.82,1.07,n)),axis=1).astype('<f4'))
    dest=ROOT/'game/pilot_coastal_materials/puntal-dry-grass.bin'
    dest.write_bytes(struct.pack('<4sI',b'PGRA',len(batches))+b''.join(struct.pack('<I',len(a))+a.tobytes() for a in batches))
    print('Dune grass:',sum(map(len,batches)),'tussocks in',len(batches),'patches')


def main():
    xx = (np.arange(1460)+.5)*1095/1460
    zz = (np.arange(580)+.5)*435/580
    x,z = np.meshgrid(xx,zz)
    sand = ease(signed(BANKS,x,z),-5.,5.)
    dune = ease(signed(DUNES,x,z),-3.,6.)*sand
    rgb = np.rint(255.*np.stack((sand,dune,np.zeros_like(sand)),axis=-1)).astype(np.uint8)
    Image.fromarray(rgb).save(ROOT/'game/pilot_coastal_materials/atlas-puntal.png', optimize=True)
    seed_grass()
    print('Coast sand and dry dune mask pixels:', (rgb[:,:,:2]>127).sum(axis=(0,1)))


if __name__=='__main__':
    main()
