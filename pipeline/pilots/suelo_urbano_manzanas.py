"""Paved city blocks from closed OSM streets + Catastro, minus known green areas."""
import json

import numpy as np
from PIL import Image
from rasterio.features import rasterize
from affine import Affine
from shapely import get_parts, polygonize, union_all
from shapely.affinity import affine_transform
from shapely.geometry import Point, Polygon, box, shape
from shapely.strtree import STRtree

from magdalena_shore import MATERIALS
from rocas_piquio import ROOT

BOUNDS=(-900.0,-350.0,630.0,260.0)
STEP=.75
STREETS={'primary','primary_link','secondary','secondary_link','tertiary','tertiary_link',
         'residential','living_street','pedestrian','unclassified','service'}
PARK={'park','garden','playground','nature_reserve'}
GREEN={'grass','village_green','meadow','forest','orchard','greenfield','recreation_ground'}
# Small true lawns around the former Banco de España, confirmed on PNOA.
# Same ortho extent as the original strips; preserve south bank garden and
# the planted curb strip on the east, not the falsely green central margin.
BANK_GARDEN=[[(285,522),(318,513),(379,529),(432,514),(489,502),(529,504),(538,520),
              (502,547),(400,606),(337,642),(292,652),(283,588)],
             [(640,191),(665,185),(680,231),(686,315),(692,400),(697,480),(676,489),
              (655,462),(644,410),(633,340),(631,262)],
             [(328,122),(371,94),(456,81),(543,78),(567,91),(579,107),(558,129),
              (475,165),(363,194),(334,182),(320,149)]]


def geometry_layer(name,bounds):
    data=json.loads((ROOT/'datos_reales/vectorial'/f'{name}.geojson').read_text())
    for item in data['features']:
        geom=affine_transform(shape(item['geometry']),[1,0,0,-1,-435192,4812440])
        if geom.intersects(bounds): yield geom,item['properties']


def compute(bounds=BOUNDS, extra_green=(), *, dense_checks=True, settlement=None):
    domain=box(*bounds)
    work=domain.buffer(130)
    segments=[]; plazas=[]
    for g,tags in geometry_layer('calles_osm',work):
        h=tags.get('highway')
        if h not in STREETS or tags.get('tunnel') not in (None,'','no') or tags.get('bridge') not in (None,'','no'): continue
        if g.geom_type in ('LineString','MultiLineString'):
            segments.append(g.intersection(work))
        elif h=='pedestrian': plazas.append(g.buffer(0))
    green=[]
    for g,tags in geometry_layer('peatonal_osm',work):
        if g.geom_type not in ('Polygon','MultiPolygon'): continue
        if tags.get('leisure') in PARK or tags.get('landuse') in GREEN:
            green.append(g.buffer(0))
        elif tags.get('highway')=='pedestrian' or tags.get('place')=='square':
            plazas.append(g.buffer(0))
    green.extend(Polygon([(-488+x/8,88+z/8) for x,z in ring]).buffer(0) for ring in BANK_GARDEN)
    green.extend(extra_green)
    blocks=list(get_parts(polygonize(list(get_parts(union_all(segments))))))
    footprints=list(geom.buffer(0) for geom,_ in geometry_layer('edificios_catastro',work))
    index=STRtree(footprints); accepted=[]
    for block in blocks:
        if block.area<120 or block.area>43000: continue
        hits=index.query(block,predicate='intersects')
        built=sum(block.intersection(footprints[i]).area for i in hits)
        if built<160 or built/block.area<.20: continue
        accepted.append(block)
    lawn=union_all(green)
    # In small settlements the continuous built envelope is confirmed from
    # orthophotos, not inferred by promoting the surrounding farmland.
    if settlement is not None:
        accepted=[b for b in accepted if b.intersection(settlement).area>=.83*b.area]
        plazas=[plaza.intersection(settlement) for plaza in plazas]
    paving=union_all(accepted+plazas).intersection(domain).difference(lawn)
    if dense_checks:
        assert len(accepted)>30 and paving.area>85000 and lawn.area>4000
    return paving,lawn,len(accepted)


def main():
    paved,green,num=compute()
    x0,z0,x1,z1=BOUNDS
    width,height=round((x1-x0)/STEP),round((z1-z0)/STEP)
    arr=rasterize([(paved,255)],out_shape=(height,width),transform=Affine((x1-x0)/width,0,x0,0,(z1-z0)/height,z0),dtype='uint8')
    # Regression probes: Banco wall, two points north of Paseo de Pereda,
    # then the photographic Banco garden and two beds in Pereda.
    for x,z,expected in [(-420,132,255),(-273,18,255),(-310,19,255),
                         (-438,155,0),(-276,104,0),(-222,160,0)]:
        point=Point(x,z)
        assert (paved if expected else green).contains(point), (x,z,expected)
        sampled=arr[int((z-z0)/(z1-z0)*height),int((x-x0)/(x1-x0)*width)]
        assert sampled==expected, (x,z,expected,sampled)
    Image.fromarray(arr).save(MATERIALS/'atlas-centro-manzanas.png',optimize=True)
    print(f'{num} closed urban blocks; {paved.area:.0f} m2 paved, {green.intersection(box(*BOUNDS)).area:.0f} m2 protected green')

if __name__=='__main__': main()
