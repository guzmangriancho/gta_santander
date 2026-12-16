"""Paint the recognizable golf rough/greens and seed mapped woodland.

Features traced from IGN PNOA imagery, EPSG:25830. Tree positions represent
canopy cover, not surveyed individual trees. Avoid Catastro and mapped paths.
Run against fresh scoped terrain before merging into the gameplay world.
"""
import argparse
from collections import defaultdict
from pathlib import Path
import json, struct
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from shapely.geometry import LineString, Point, Polygon, shape, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

ROOT=Path(__file__).resolve().parents[2]
GOLF=(437990,4809900,438850,4810870)
# Centerlines, width (fairway) and bunker positions traced on the local PNOA.
FAIRWAYS=[(21,[(438040,4810390),(438102,4810260),(438180,4810175)]),(22,[(438126,4810340),(438198,4810500),(438235,4810575)]),(19,[(438304,4810434),(438350,4810555),(438389,4810620)]),(21,[(438273,4810237),(438236,4810340),(438226,4810410)]),(24,[(438407,4810567),(438473,4810430),(438486,4810387)]),(23,[(438650,4810739),(438595,4810586),(438574,4810525)]),(23,[(438527,4810360),(438485,4810230),(438424,4810137)]),(25,[(438700,4810433),(438661,4810280),(438664,4810192)]),(26,[(438780,4810377),(438741,4810257),(438730,4810180)]),(18,[(438410,4810095),(438544,4810103),(438609,4810159)]),(21,[(438010,4810130),(438127,4810119),(438216,4810105)])]
BUNKERS=[(438082,4810431,8,12),(438138,4810360,9,11),(438232,4810411,9,11),(438240,4810390,5,12),(438368,4810579,7,6),(438536,4810417,9,9),(438586,4810698,7,13),(438616,4810695,8,13),(438632,4810497,11,7),(438672,4810492,8,10),(438752,4810425,9,12),(438688,4810156,8,8),(438646,4810172,8,17),(438482,4810147,9,10),(438460,4810135,6,5),(438362,4810140,7,14),(438345,4810157,8,12),(438369,4810159,5,11),(438616,4810132,10,8),(438398,4810188,10,8),(438274,4810372,9,12),(438214,4810094,8,8),(438245,4810090,5,6)]
POND=Polygon([(438410,4810470),(438428,4810510),(438440,4810553),(438449,4810583),(438463,4810598),(438476,4810588),(438480,4810560),(438474,4810524),(438450,4810474),(438414,4810455)])
WOODS=[('loredo',[(441360,4812840),(441364,4812932),(441293,4812992),(441294,4813052),(441357,4813114),(441408,4813110),(441449,4813061),(441478,4813038),(441518,4813022),(441564,4812984),(441592,4812918),(441670,4812850),(441735,4812829),(441742,4812732),(441696,4812690),(441634,4812670),(441604,4812650),(441547,4812635),(441505,4812677),(441468,4812730),(441408,4812743),(441370,4812786)]),('loredo',[(441731,4812900),(441798,4812907),(441881,4812947),(441942,4812911),(441923,4812831),(441840,4812782),(441753,4812751)]),('pedrena',[(438411,4810818),(438489,4810850),(438615,4810866),(438758,4810835),(438848,4810781),(438828,4810732),(438743,4810739),(438688,4810778),(438604,4810798),(438522,4810765),(438476,4810751),(438444,4810780)]),('pedrena',[(438347,4810694),(438391,4810732),(438457,4810702),(438512,4810667),(438532,4810600),(438505,4810550),(438483,4810619),(438407,4810630),(438352,4810640)]),('pedrena',[(438325,4810442),(438382,4810478),(438403,4810442),(438374,4810380),(438388,4810337),(438392,4810280),(438347,4810270),(438319,4810309),(438304,4810344),(438321,4810390)]),('pedrena',[(438560,4810212),(438595,4810264),(438608,4810321),(438633,4810345),(438650,4810394),(438641,4810456),(438616,4810470),(438597,4810415),(438579,4810366),(438578,4810308),(438530,4810255),(438521,4810210),(438484,4810156),(438516,4810142)])]

def atlas():
    w,h=430,485; x0,y0,x1,y1=GOLF
    broad,greens,sand,water=(Image.new('L',(w,h)) for _ in range(4)); pix=lambda p:((p[0]-x0)/2,(y1-p[1])/2)
    def draw(im,g):ImageDraw.Draw(im).polygon([pix(p) for p in g.exterior.coords],fill=255)
    for width,pts in FAIRWAYS:
        draw(broad,LineString(pts).buffer(width,quad_segs=12))
        draw(greens,Point(pts[-1]).buffer(width*.78,quad_segs=14))
    for e,n,a,b in BUNKERS:
        u,v=pix((e,n));ImageDraw.Draw(sand).ellipse((u-a/2,v-b/2,u+a/2,v+b/2),fill=255)
    draw(water,POND)
    p=ROOT/'game/pilot_coastal_materials/atlas-pedrena-golf.png'
    sediment=np.maximum(np.asarray(sand.filter(ImageFilter.GaussianBlur(.5))),np.round(np.asarray(water.filter(ImageFilter.GaussianBlur(.6)))*.43).astype('uint8'))
    Image.merge('RGB',[broad.filter(ImageFilter.GaussianBlur(1.7)),greens.filter(ImageFilter.GaussianBlur(1.05)),Image.fromarray(sediment)]).save(p,optimize=True)

def canopy(world):
    b=json.loads((ROOT/'datos_reales/island_blueprint.json').read_text())['somo_island']; land=shape(b['outline']).union(shape(b['pedrena_outline'])).buffer(-4.)
    masks=[(tag,Polygon(poly).intersection(land)) for tag,poly in WOODS]; roi=unary_union([p for _,p in masks]); blockers=[]
    for fn,d in [('edificios_catastro',3.5),('calles_osm',6.),('peatonal_osm',2.5)]:
        for f in json.loads((ROOT/f'datos_reales/vectorial/{fn}.geojson').read_text())['features']:
            if f['geometry'] and (g:=shape(f['geometry'])).intersects(roi):blockers.append(g.buffer(d))
    for u, p in FAIRWAYS:
        blockers.append(LineString(p).buffer(u+5.5))
    blockers.append(POND.buffer(5.)); index=STRtree(blockers)
    rows=defaultdict(list); H={}; rng=np.random.default_rng(20261216)
    for tag,poly in masks:
        m=poly.bounds
        for e0 in np.arange(m[0],m[2],10 if tag=='loredo' else 11):
            for n0 in np.arange(m[1],m[3],10 if tag=='loredo' else 11):
                e,n=np.array([e0,n0])+rng.uniform(-3.4,3.4,2);p=Point(e,n)
                if not poly.contains(p) or len(index.query(p,predicate='intersects')):continue
                cx=int((e-420500)//500);cy=int((n-4806500)//500);k=(cx,cy)
                f=world/'chunks'/f'c_{cx:02d}_{cy:02d}'/'terrain_heightmap.bin'
                if not f.exists():continue
                if k not in H:H[k]=np.fromfile(f,'<f4').reshape(101,101)
                x=e-(420500+cx*500);z=(4806500+(cy+1)*500)-n
                i,j=int(z/5),int(x/5);a,t=x/5-j,z/5-i;h=H[k][i:i+2,j:j+2];y=(1-t)*(h[0,0]*(1-a)+h[0,1]*a)+t*(h[1,0]*(1-a)+h[1,1]*a)
                if y<2.6 or np.ptp(h)>3.:continue
                rows[k].append((x-250,y,z-250,rng.uniform(7,12.5) if tag=='loredo' else rng.uniform(6.5,10.),-.77,float(np.mean(h))))
    for (cx,cy),rr in rows.items():
        f=world/'chunks'/f'c_{cx:02d}_{cy:02d}'/'terrain_canopy.bin'
        f.write_bytes(struct.pack('<4sI',b'GTAV',len(rr))+np.asarray(rr,'<f4').tobytes())
    print('Somo/Pedreña terrain canopy:',sum(map(len,rows.values())),'trees in',len(rows),'chunks')

if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('world',type=Path);a=cli.parse_args();atlas();canopy(a.world)
