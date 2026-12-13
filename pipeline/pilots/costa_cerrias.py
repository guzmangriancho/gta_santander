"""Cerrías: classify sand and limestone separately on the existing terrain."""
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates
from shapely.geometry import Polygon
from shapely import union_all

from costa_covachos import coast_details, MATERIALS

# PNOA/IGN, EPSG:25830 BBOX 423890,4812955,424630,4813695; north up.
X0,Z0,PX=-11302,-1255,740/900
# No new shoreline elevation: leave the existing cove, streets and paths intact.
BOUNDS=(-11302,-1280,-10560,-650)
ZONE='costa_quebrada/cerrias_lastras'


def region(ring):
    return Polygon([(X0+u*PX,Z0+v*PX) for u,v in ring]).buffer(0)


LIMESTONE=union_all([region(r) for r in [
    [(0,360),(54,351),(97,335),(150,313),(211,321),(253,302),(317,306),(364,295),
     (409,288),(450,299),(479,284),(506,298),(519,331),(522,365),(498,369),(463,338),
     (437,346),(414,361),(395,357),(382,381),(354,389),(324,370),(281,356),(227,381),
     (191,376),(155,379),(110,395),(65,403),(0,422)],
    [(367,382),(403,351),(439,334),(478,331),(514,337),(523,365),(510,414),
     (525,443),(511,465),(523,494),(490,505),(437,493),(421,513),(394,512),
     (399,474),(411,453),(408,427),(419,406),(393,398)],
    [(481,520),(532,496),(553,506),(547,524),(592,524),(594,547),(629,550),(665,540),(699,541),(728,548),
     (736,561),(762,542),(799,518),(832,488),(870,470),(899,452),(899,511),(882,535),
     (866,571),(833,596),(787,635),(742,650),(708,630),(674,621),(615,604),(568,613),
     (539,601),(511,583),(486,571),(473,550),(451,542)],
]])
SAND=region([(395,523),(400,515),(431,502),(455,493),(487,490),(512,496),(525,507),
             (514,516),(482,520),(453,537),(415,539),(398,534)])


def page_masks(img: np.ndarray, folder: Path):
    # Independent sparse coast atlas. Sample at texel centres, including gutters
    # from adjacent tiles. Texture format and channel meanings match Covachos.
    x0,z0,x1,z1=BOUNDS
    dx,dz=(x1-x0)/img.shape[1],(z1-z0)/img.shape[0]
    offsets=np.arange(512)+.5-6
    folder.mkdir(exist_ok=True,parents=True)
    saved=[]
    for iz in range(20):
        z=-4060+500*iz
        if not z-6<z1 or not z+506>z0:
            continue
        for ix in range(44):
            x=-14692+500*ix
            if not x-6<x1 or not x+506>x0:
                continue
            u,v=np.meshgrid((x+offsets-x0)/dx-.5,(z+offsets-z0)/dz-.5)
            pixels=np.stack([map_coordinates(ch,[v,u],order=1,mode='constant',cval=0)
                             for ch in img.transpose(2,0,1)],axis=-1)
            if not np.any(pixels[:,:,1:]):
                continue
            path=folder/f'{ix:02d}_{iz:02d}.png'
            Image.fromarray(pixels).save(path,optimize=True)
            saved.append(path.name)
    print(f'{len(saved)} coastal atlas pages:', ', '.join(saved))


if __name__=='__main__':
    # Multiple of the 0.7 m source-mask step, to retain exact texel centres.
    assert (BOUNDS[2]-BOUNDS[0]) % 7 == 0 and (BOUNDS[3]-BOUNDS[1]) % 7 == 0
    img=coast_details(bounds=BOUNDS,zone=ZONE,prefix='cerrias_toe_',title='Lastras de Cerrías',
                      rock=LIMESTONE,mainland=LIMESTONE,sand_polys=SAND)
    # Feather the artificial crop at the two ends of the photographed coast.
    ramp=np.clip((np.minimum(np.arange(img.shape[1]),np.arange(img.shape[1])[::-1]))/16,0,1)
    img[:,:,1:]=np.rint(img[:,:,1:]*ramp[None,:,None]).astype(np.uint8)
    page_masks(img,MATERIALS/'costa-mapa')
