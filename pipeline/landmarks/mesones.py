"""Mesones: an existing park and paths, with a freestanding stone basin.

OSM way 68235475 (ODbL), checked against PNOA (CC BY 4.0) and ground photos.
The native terrain depression is retained. No road, marking, or path is emitted.
"""
from __future__ import annotations
import math
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.affinity import translate
from shapely.geometry import Point, Polygon, LineString
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import Mesh, MATS, glb
from parque_vaca import native, forms, triangles
from quinta_pinares import save

ZONE='sardinero/mesones'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
CHUNKS=('c_30_14','c_30_15','c_31_14','c_31_15')
ORIGIN=(974.,-1580.)
WATER_Y=4.82
LIP_Y=4.99
POND=Polygon(read(Path(__file__).with_name('mesones_layout.json'))['pond'])
MATS.update({k:(col,r,m,t) for k,col,r,m,t in [
 ('me_stone','c4bca7',.9,0,'me_blocks'),('me_sill','aaa18a',.92,0,'me_blocks'),
 ('me_wet','797c61',.88,0,'me_blocks'),('me_water','526e70',.31,.09,'me_ripples'),
 ('me_blue','456580',.84,0,None),('me_iron','51564e',.84,.13,None),
]})


def material_maps():
 rng=np.random.default_rng(68235475);xx,zz=np.meshgrid(np.arange(512),np.arange(512))
 rand=rng.normal(0,1,xx.shape)
 blocks=np.stack((162+rand*5,155+rand*5,138+rand*5),axis=-1)
 im=Image.fromarray(np.uint8(np.clip(blocks,0,255))); d=ImageDraw.Draw(im)
 for j in range(8):
  h=j*64; dx=64*(j%2)
  d.line((0,h,511,h),fill=(117,111,95),width=2)
  for x in range(dx,512,128):d.line((x,h,x,h+63),fill=(129,122,106),width=1)
 a=(1.7*np.sin((xx*3+zz)*math.tau/512+1.8*np.cos((xx-zz)*math.tau/512))+
    1.1*np.cos((xx-zz*19)*math.tau/512+1.7*np.sin((xx*4+zz*2)*math.tau/512))+.55*rand)
 water=np.array([115,144,146])+a[:,:,None]*[1.7,1.45,1.3]
 return {'me_blocks':im,'me_ripples':Image.fromarray(np.uint8(np.clip(water,0,255)))}


def local(q,y):return (float(q[0]-ORIGIN[0]),float(y),float(q[1]-ORIGIN[1]))


def horizontals(m,mat,geom,y):
 for p in forms(translate(geom,-ORIGIN[0],-ORIGIN[1])):m.polygon(mat,p,y,.15 if mat=='me_water' else .25)


def wall(mesh, mat, geom, high, low, inward):
 # Polygon is counterclockwise in the east/south plane. Point toward the
 # water on internal walls and out toward the lawn on the exterior wall.
 from shapely.geometry.polygon import orient
 for p in forms(geom):
  q=list(orient(p).exterior.coords)
  for a,b in zip(q,q[1:]):
   n=(a[1]-b[1],0,b[0]-a[0]); n=n if inward else tuple(-d for d in n)
   mesh.face(mat,[local(a,low(a)),local(b,low(b)),local(b,high(b)),local(a,high(a))],normal=n)


def basin():
 m,c=Mesh(),Mesh(); outer=POND.buffer(.50,join_style=2,mitre_limit=2)
 shoulder=POND.buffer(.095,join_style=2,mitre_limit=2)
 inner=POND.buffer(-.44,join_style=2,mitre_limit=2)
 wet=POND.buffer(-.48,join_style=2,mitre_limit=2)
 # The stone edge, inset tread and lower waterline are separate faces.
 # A single collision body has a shallow solid bottom; no swimming mechanic.
 horizontals(m,'me_stone',outer.difference(shoulder),LIP_Y)
 horizontals(m,'me_sill',shoulder.difference(inner),LIP_Y-.09)
 horizontals(m,'me_wet',inner.difference(wet),WATER_Y+.025)
 horizontals(m,'me_water',wet,WATER_Y)
 wall(m,'me_stone',outer,lambda _:LIP_Y,lambda q:ground(*q)-.055,False)
 wall(m,'me_sill',shoulder,lambda _:LIP_Y,lambda _:LIP_Y-.09,True)
 wall(m,'me_wet',inner,lambda _:LIP_Y-.09,lambda _:WATER_Y-.015,True)
 # Continuous perimeter collision prevents invisible holes at the corners.
 horizontals(c,'physics',outer.difference(wet),LIP_Y-.03)
 wall(c,'physics',outer,lambda _:LIP_Y-.03,lambda q:ground(*q)-.14,False)
 wall(c,'physics',wet,lambda _:LIP_Y-.03,lambda _:4.60,True)
 horizontals(c,'physics',wet,4.60)
 # Short, staggered stone quays along the irregular (north) bank. They are
 # part of the basin, not a second promenade or replica across the avenue.
 for a,b in zip(list(POND.exterior.coords),list(POND.exterior.coords)[1:]):
  a,b=np.asarray(a),np.asarray(b); u=b-a; length=np.linalg.norm(u)
  if length<4 or length>18 or min(a[1],b[1])>-1583:continue
  # Put the taper into the water; do not round off the rectangular inlet.
  u/=length;n=np.array([-u[1],u[0]])
  t=a+u*min(length*.2,1.5);w=b-u*min(length*.2,1.5)
  n*=1 if POND.contains(Point((t+w)/2+n*.6)) else -1
  k=Polygon([t-n*.49,t+n*.72,w+n*.72,w-n*.49]).intersection(inner)
  horizontals(m,'me_sill',k,WATER_Y+.05)
  wall(m,'me_wet',k,lambda _:WATER_Y+.05,lambda _:WATER_Y-.014,False)
 # Make sure no lawn can pierce the opaque water face, including at edges.
 maximum=max(ground(*xy) for tr in triangles(wet,.7) for xy in tr)
 assert maximum < WATER_Y-.015,(maximum,WATER_Y)
 print('Wet area',round(wet.area,1),'native ground maximum',round(maximum,3))
 return outer,m,c


def bench_collision():
 m=Mesh();m.box_outward('physics',(0,.29,.04),(1.75,.62,.62));m.box_outward('physics',(0,.71,-.18),(1.87,.44,.12));return m


def pole_collision():
 m=Mesh();m.cylinder('physics',(0,-.07,0),.18,2.62,12);return m


def main():
 rng=random.Random(26492638)
 v=[native(c) for c in CHUNKS]; R=union_all([a for a,_,_ in v]); marks=union_all([b for _,b,_ in v]); P=union_all([c for _,_,c in v]); forbidden=union_all([R,marks,P]);
 outer,m,c=basin(); dist=[outer.distance(p) for p in (R,marks,P)];assert min(dist)>.35,dist
 print('Basin clearances GTAR/marks/GTAP',*[round(d,3) for d in dist]);
 store=ROOT/ASSETS;store.mkdir(parents=True,exist_ok=True); items=[]; models={}
 def model(k,mesh,maps=None):
  glb(store/f'{k}.glb',mesh,maps or {},k);models[k]=f'{ASSETS}/{k}.glb'
 model('mesones_estanque',m,material_maps());model('mesones_estanque_col',c)
 model('mesones_banco_col',bench_collision());model('mesones_farola_col',pole_collision())
 items.append(dict(id='mesones_estanque',asset_id='mesones_estanque',pos_xz=list(ORIGIN),snap_to_ground=False,is_building=True,collision_asset_id='mesones_estanque_col',collision_layer=4))
 placed=[]; protected=union_all([outer,forbidden]); margins=[]
 def add(kind,i,asset,collider,x,z,r,scale,angle):
  x,z=round(x,3),round(z,3); fp=Point(x,z).buffer(r*scale)
  if any(fp.distance(p)<.22 for p in placed) or fp.distance(protected)<.24:return False
  q=dict(id=f'mesones_{kind}_{i:02d}',asset_id=asset,pos_xz=[x,z],snap_to_ground=True,is_building=True,scale=round(scale,4),rot_deg=round(angle%360,3))
  if collider:q.update(collision_asset_id=collider,collision_layer=4)
  items.append(q);placed.append(fp);margins.append(fp.distance(protected));return True
 # Planted shade on the east promenade; leave breaks at both beach crossings.
 # Referenced canopy does not imply a survey of individual trees.
 bands=[[(990.7,-1753),(990.4,-1741),(996.3,-1722),(999.2,-1703),(1002.3,-1692),
         (1004,-1680),(997.2,-1668),(998.7,-1653),(999.9,-1641),(1001.8,-1627),(1002.9,-1616),
         (1003.4,-1606),(1014.3,-1592),(1015.2,-1583),(1007,-1558)],
        [(983,-1749),(983,-1738),(988,-1727),(980,-1706),(985,-1687),(990,-1675),(993,-1661),
         (992,-1649),(995,-1639),(997,-1624),(997,-1611),(995,-1602),(1003,-1597),(1003,-1565)],
        [(887,-1690),(886,-1681),(889,-1669),(891,-1653),(896,-1643),(898,-1633),(903,-1621),
         (913,-1604),(926,-1598),(933,-1608),(940,-1615),(937,-1561),(951,-1555),(966,-1558),(985,-1559),(995,-1560),(984,-1546)]]
 for i,(x,z) in enumerate(q for strip in bands for q in strip):
  add('platano',i,f'alameda_platano_{1+i%4}','alameda_tronco_colision',x,z,.89,rng.uniform(.72,.98),rng.uniform(0,360))
 # Distinct pair of palm rows on the northern terrace. The campa stays open.
 for i,x in enumerate(np.arange(890,981,6.65)):
  z=-1717.5-.121*(x-890)
  for j,offset in enumerate((-1.5,4.4)):
   add('palmera',2*i+j,'palmera_piquio','alameda_tronco_colision',x+j*.9,z+offset,.54,rng.uniform(.93,1.22),rng.uniform(0,360))
 # Bench backs face the basin, then the open lawn on the east walk.
 for i,(x,z,ang) in enumerate([(953,-1565,184),(969,-1566.25,184),(982,-1567.6,184),(998,-1569,184),
      (981,-1599.4,4),(952,-1594.7,4),(1006,-1613,-90),(1004,-1633,-90),(1003,-1650,-90),(1000,-1678,-90),
      (897,-1704,188),(922,-1708,188),(951,-1710,188),(976,-1711.5,188)]):
  add('banco',i,'banco_azul_jardin','mesones_banco_col',x,z,1.18,1.,ang)
 for i,(x,z) in enumerate([(956,-1565),(977,-1568),(995,-1565),(935,-1580),(950,-1594),(993,-1601),
      (1006,-1618),(1006,-1640),(1003,-1665),(997,-1692),(875,-1706),(915,-1710),(958,-1714)]):
  add('farola',i,'farola_farol_cuadrado','mesones_farola_col',x,z,.27,1.,0.)
 print('Placements',len(items),'min clearance park furniture/trunks',round(min(margins),3))
 for label in ('platano','palmera','banco','farola'):print(label,sum(q['id'].startswith('mesones_'+label) for q in items))
 assert m.b and c.b
 d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
 save(d/'zona.json',dict(id=ZONE,nombre='Parque del Doctor González Mesones',activa=True,version=1))
 save(d/'objetos.json',dict(items=items))
 p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update(models);save(p,d,1)
 p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
 if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)


if __name__=='__main__':main()
