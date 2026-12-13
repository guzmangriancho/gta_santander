"""Continuous limestone rim traced on the 1 m IGN PNOA crop, not used for elevations."""
import json
import subprocess

import numpy as np
from PIL import Image
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import LineString, Point, Polygon

from magdalena_shore import ATLAS, COVE, PROTECT, ROCK, MATERIALS
from matalenas_continuity import smooth
from sardinero_shore import CHUNKS, ROOT, patch_terrain

# Shore guide from the aquarium/headland to the southeast rocky point. Trace
# the exposed edge, not the tide. Stop at the Bikinis sandy side.
RIM = [(130,474),(149,471),(164,451),(171,433),(168,420),(183,398),(209,370),(252,333),(295,306),(330,287),
       (385,281),(430,286),(477,273),(506,276),(536,253),(558,273),
       (574,291),(611,278),(658,287),(692,300),(715,310),(704,345),
       (722,368),(731,395),(744,424),(770,411),(797,422),(821,442),
       (838,467),(852,497),(870,518),(880,547),(881,582),(893,609),
       (924,616),(945,641),(948,665),(938,694),(927,723),(922,740),
       (948,744),(959,766),(945,794),(925,807),(900,821),(871,836),
       (847,851),(822,858),(796,856),(766,860)]
GUIDE = LineString([(x+2100,z-1280) for x,z in RIM])
WEST_TOE = LineString([(2214,-812),(2252,-816),(2274,-824),(2278,-861),
                      (2306,-890),(2312,-906),(2332,-929),(2374,-958),(2415,-989)])


def native_buildings():
    """Native cadastral footprints are not in the curated zone object list."""
    polys=[]
    for cx in range(33,36):
        for cy in range(12,15):
            path=CHUNKS/f'c_{cx}_{cy}'/'buildings_and_pois.json'
            if not path.exists(): continue
            data=json.loads(path.read_text())
            x,z=data['chunk_center_world_xz']
            for b in data['buildings']:
                for part in b['parts']:
                    ring=part.get('outer_ring_local',[])
                    if len(ring)>2:
                        poly=Polygon([(x+u,z+v) for u,v in ring]).buffer(0)
                        if not poly.is_empty and GUIDE.distance(poly)<85:
                            polys.append(poly)
    return union_all(polys)


def write_atlas():
    x0,z0,x1,z1 = ATLAS
    x,z=np.meshgrid(np.arange(x0+.5,x1),np.arange(z0+.5,z1)); p=points(x,z)
    def sd(poly):
        return np.where(contains_xy(poly,x,z),1.,-1.)*distance(poly.boundary,p)
    # A signed feather over the height-independent surveyed swaths. The
    # actual GPU raster already restricts it to the visible terrain triangles.
    # On the exposed coast the rock paint reaches into the water by design:
    # it eliminates the fallback sand fringe without moving the shoreline.
    guard=smooth(0,10,distance(PROTECT,p))
    rim=distance(GUIDE,p)
    # Only surface paint on the immediate seaward fringe of the protected
    # rim; never extend the new material into the aquarium/palace platform.
    rocky=np.maximum(smooth(-7,13,sd(ROCK))*guard,
                     (1-smooth(14,29,rim))*np.maximum(guard,1-smooth(9,22,rim)))
    rocky*=smooth(.5,6,distance(native_buildings(),p))
    exposed_bank=(1-smooth(8,31,distance(WEST_TOE,p)))*smooth(.5,6,distance(native_buildings(),p))
    rocky=np.maximum(rocky,exposed_bank)
    sand=smooth(-7,15,sd(COVE))*guard
    # Region mask for the grass palette only: fade its OUTER atlas bounds,
    # not the grass/rock or grass/sand contact itself.
    peninsula=smooth(2210,2385,x)*(1-smooth(-432,-381,z))
    a=np.zeros((*x.shape,3),np.uint8)
    a[:,:,0]=np.rint(255*sand).astype('u1')
    a[:,:,1]=np.rint(255*rocky).astype('u1')
    a[:,:,2]=np.rint(255*peninsula).astype('u1')
    Image.fromarray(a).save(MATERIALS/'atlas-mag-cliffs.png',optimize=True)


def accepted(path):
    rel=path.relative_to(ROOT)
    # Published terrain base, byte-identical to the old local pilot tip.
    return subprocess.check_output(['git','show',f'c9ff60184d75e6728c8237d96995ffce4d50d6ee:{rel}'],cwd=ROOT)


if __name__ == '__main__':
    patch_terrain((1808,-1560,3808,940),(33,10,36,14),GUIDE.buffer(42),union_all([PROTECT,native_buildings()]),
                  base=accepted,cliff_rim=True)
    # The broad aquarium reservation also covers water. On this second,
    # lower-only pass use real paths, cadastral footprints and placed objects
    # as keep-outs, rather than forbidding the whole seaward edge of that box.
    curated=[]
    for path in (ROOT/'assets/mapa/zonas/magdalena').glob('*/objetos.json'):
        if path.parent.name in ('derrumbe_piloto', 'lastras_orilla'): continue
        for item in json.loads(path.read_text())['items']:
            if 'pos_xz' in item: curated.append(Point(*item['pos_xz']).buffer(5))
    patch_terrain((1808,-1560,3808,440),(33,11,35,14),WEST_TOE.buffer(33),
                  union_all([native_buildings(),*curated]),base=lambda p:p.read_bytes(),
                  cliff_rim=True,wet_toe=True)
    write_atlas()
