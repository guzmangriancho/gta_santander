"""Local PNOA-verified paving masks, without replacing GTAP or collision."""
import numpy as np
from PIL import Image
from shapely import contains_xy, distance, points
from shapely.geometry import Polygon

from magdalena_shore import MATERIALS

# PNOA pixel coordinates, BBOX 434704,4812252,434818,4812352 at 8 px/m.
# Exclude the lawns, planting beds and the road. The east esplanade is
# visible under the trees and ends before the planted curb strip.
PAVED=[[(534,185),(615,148),(633,178),(620,294),(623,360),(639,447),(615,477),
        (576,493),(568,448),(554,356),(543,278)],
       [(220,166),(262,163),(266,337),(278,507),(279,567),(241,563),(239,394),
        (220,346),(220,251)]]


def main():
    x,z=np.meshgrid(np.arange(912)+.5,np.arange(800)+.5); px=points(x,z); mask=np.zeros(x.shape)
    for ring in PAVED:
        poly=Polygon(ring).buffer(0)
        mask=np.maximum(mask,contains_xy(poly,x,z)*np.clip(distance(poly.boundary,px)/5.,0,1))
    assert .04<(mask>.5).mean()<.23
    Image.fromarray(np.rint(mask*255).astype('u1')).save(MATERIALS/'atlas-centro-pavimento.png',optimize=True)
    print('paving m²:',round((mask>.5).sum()/64,1))

if __name__=='__main__': main()
