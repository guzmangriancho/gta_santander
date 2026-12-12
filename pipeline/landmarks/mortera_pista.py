"""Pista multideportiva de Mortera, beside the cemetery (OSM 299931138).

Run: python pipeline/landmarks/mortera_pista.py
The Oct 2026 council gallery documents the blue coating, tall green wire
fence, grandstand drainage and renovation. Photos are references, not textures.
Goal/court marking layouts and stand details are gameplay approximations.
"""
from __future__ import annotations
import json
import math
from pathlib import Path
import struct

import numpy as np
from shapely import constrained_delaunay_triangles, distance, points
from shapely.geometry import Polygon, box

from llamas_parque import Mesh, glb

ROOT=Path(__file__).resolve().parents[2]
CH=ROOT/'data/processed/world/chunks/c_08_08'
DATA=json.loads(Path(__file__).with_name('mortera_pista_osm.json').read_text())
RING=np.array(DATA['ways']['299931138']['pts'][:-1],dtype=float)
ANCHOR=RING.mean(axis=0)
U=RING[2]-RING[1]; U=U/np.linalg.norm(U)
V=np.array([-U[1],U[0]])
AXES=np.array([U,V])
PLAN=Polygon((RING-ANCHOR)@AXES.T)
W0,D0,W1,D1=PLAN.bounds
LEVEL=70.43
SLOPE=.007
GATE=(11.8,15.05)
MATS={
 'court_blue':('3588bf',.95,0,None),'court_center':('629cba',.95,0,None),
 'apron':('b6b6ac',.98,0,None),'cement':('a5a9a1',.98,0,None),'drain':('424a4d',.95,0,None),
 'paint_main':('f0eee2',.95,0,None),'paint_basket':('f5c747',.95,0,None),
 'frame':('266451',.82,0,None),'wire':('39736a',.79,0,None),
 'white_tube':('e5e6e0',.68,0,None),'net':('bad2cc',.9,0,None),
 'rim':('d34e29',.76,0,None),'plate':('d5dae2',.86,0,None),
 'physics':('ffffff',1,0,None),
}


def y(z):
 return LEVEL+SLOPE*z


def grade_pitch():
 """Grade the local terrain mesh and heightmap to the same plane.

 Cells touching the court are set 10cm under the playing surface. The outer
 ring blends into the existing MDT, with a shorter blend at the street.
 Choose a low grade so the adjacent roads remain above terrain. No road
 or building data are changed.
 """
 p=CH/'terrain_mesh.bin'; raw=p.read_bytes(); magic,ver,n,m=struct.unpack('<4sIII',raw[:16])
 assert (magic,ver,n,m)==(b'GTAT',1,101,101)
 pos=np.frombuffer(raw,dtype='<f4',count=n*m*3,offset=16).copy().reshape(m,n,3)
 normals=np.frombuffer(raw,dtype='<f4',count=n*m*3,offset=16+n*m*12).copy().reshape(m,n,3)
 cx,cz=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 coords=np.stack((pos[:,:,0]+cx-ANCHOR[0],pos[:,:,2]+cz-ANCHOR[1]),axis=-1)@AXES.T
 ax,az=coords[:,:,0],coords[:,:,1]
 # Include all four vertices of any intersecting 5m cell. This guarantees
 # the entire overlay clears every interpolated terrain triangle.
 mask=np.zeros((m,n),dtype=bool)
 poly=Polygon(RING)
 for j in range(100):
  for i in range(100):
   X=pos[j,i,0]+cx; Z=pos[j,i,2]+cz
   if not (-10685<X<-10623 and 1806<Z<1847): continue
   if poly.intersects(box(X,Z,X+5,Z+5)): mask[j:j+2,i:i+2]=True
 dist=distance(points(coords),PLAN)
 blend=np.clip(1.-(dist-4.7)/4.1,0,1)
 blend=blend*blend*(3-2*blend);blend[mask]=1.
 final=y(az)-.10
 pos[:,:,1]=(pos[:,:,1]+np.minimum(0,final-pos[:,:,1])*blend).astype('<f4')
 influence=blend>0
 touched=influence.copy()
 touched[1:]|=influence[:-1]; touched[:-1]|=influence[1:]
 touched[:,1:]|=influence[:,:-1]; touched[:,:-1]|=influence[:,1:]
 dz,dx=np.gradient(pos[:,:,1],5.,5.); nn=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
 nn/=np.linalg.norm(nn,axis=-1,keepdims=True);normals[touched]=nn[touched]
 p.write_bytes(raw[:16]+pos.tobytes()+normals.tobytes())
 p.with_name('terrain_heightmap.bin').write_bytes(pos[:,:,1].astype('<f4').tobytes())
 # In repeat runs the core is stable. Do not reblend the already generated
 # fringe; main() gates grading on whether this exact level is already present.
 print('Terrain cells prepared:',np.count_nonzero(influence),'playing grade:',LEVEL,SLOPE)


def flat(mesh,mat,shape,bump=0.):
 for tri in constrained_delaunay_triangles(shape).geoms:
  mesh.face(mat,[(x,y(z)+bump,z) for x,z in list(tri.exterior.coords)[:3]],normal=(0,1,0))


def line(mesh,mat,a,b,width=.075,bump=.018):
 a,b=np.array(a),np.array(b); d=b-a; ln=np.linalg.norm(d)
 if ln<1.e-6:return
 perp=np.array([-d[1],d[0]])*width/(2*ln)
 mesh.face(mat,[(x,y(z)+bump,z) for x,z in (a-perp,b-perp,b+perp,a+perp)],normal=(0,1,0))


def trace(mesh,mat,poly,width=.075,bump=.018):
 for a,b in zip(poly,poly[1:]):line(mesh,mat,a,b,width,bump)


def arc(mesh,mat,x,z,r,a,b,width=.075,bump=.018):
 trace(mesh,mat,[(x+r*math.cos(t),z+r*math.sin(t)) for t in np.linspace(a,b,max(10,int((b-a)*r*8)))],width,bump)


def tube(mesh,mat,a,b,d):
 """Square 3D open section for a wire or slim rail. Ends meet other members."""
 a,b=np.array(a),np.array(b); w=b-a; w=w/np.linalg.norm(w)
 u=np.cross(w,[0,1,0] if abs(w[1])<.96 else [1,0,0]); u*=d/(2*np.linalg.norm(u))
 v=np.cross(w,u)
 offsets=[-u-v,u-v,u+v,-u+v]
 for i in range(4):
  q,p=offsets[i],offsets[(i+1)%4]
  mesh.face(mat,[a+q,b+q,b+p,a+p],normal=p+q)


def access(mesh,col):
 """A solid apron follows the graded verge from gate to existing sidewalk."""
 hm=np.fromfile(CH/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)
 cx,cz=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 def p(x,z):
  X,Z=(ANCHOR+np.array([x,z])@AXES-np.array([cx-250,cz-250]))/5
  i,j=int(X),int(Z); u,v=X-i,Z-j
  a,b,c,d=float(hm[j,i]),float(hm[j,i+1]),float(hm[j+1,i]),float(hm[j+1,i+1])
  ground=a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c))
  end=np.clip((z-10.19)/3.25,0,1)
  hh=max(ground+.06,y(z)+.012*(1-end))
  return x,hh,z
 x0,x1=GATE[0]+.05,GATE[1]-.05
 xx=np.linspace(x0,x1,8);zz=np.linspace(10.19,13.48,10)
 for x,X in zip(xx,xx[1:]):
  for z,Z in zip(zz,zz[1:]):
   q=[p(x,z),p(X,z),p(X,Z),p(x,Z)]
   for tri in ([q[0],q[1],q[2]],[q[0],q[2],q[3]]):
    mesh.face('apron',tri,normal=(0,1,0));col.face('physics',tri,normal=(0,1,0))
 for x in (x0,x1):
  for z,Z in zip(zz,zz[1:]):
   a,b=p(x,z),p(x,Z)
   mesh.face('cement',[a,b,(x,b[1]-.17,Z),(x,a[1]-.17,z)])


def make_court():
 mesh=Mesh(); col=Mesh()
 inner=box(-19.4,-8.9,19.4,8.9).intersection(PLAN)
 flat(mesh,'court_blue',PLAN.difference(inner));flat(mesh,'court_center',inner)
 flat(col,'physics',PLAN)
 # Cut edge of the slab always reaches below the ground.
 for (a,b) in zip(PLAN.exterior.coords,list(PLAN.exterior.coords)[1:]):
  x,z=a; X,Z=b
  mesh.face('cement',[(x,y(z)-.23,z),(X,y(Z)-.23,Z),(X,y(Z),Z),(x,y(z),z)])
 # 38 x 17 m small-sided layout with central spot, semicircles and spot kicks.
 p=box(-19,-8.5,19,8.5); trace(mesh,'paint_main',list(p.exterior.coords),.085)
 line(mesh,'paint_main',(0,-8.5),(0,8.5));arc(mesh,'paint_main',0,0,2.6,0,2*math.pi)
 flat(mesh,'paint_main',Polygon([(.12*math.cos(t),.12*math.sin(t)) for t in np.linspace(0,2*math.pi,14,endpoint=False)]),.02)
 for side in (-1,1):
  x=side*19; start=math.pi/2 if side>0 else -math.pi/2
  arc(mesh,'paint_main',x,0,5.3,start,start+math.pi,.075)
  line(mesh,'paint_main',(x-side*5.6,-.15),(x-side*5.6,.15),.14)
  # Basketball markings and free throw ring in contrasting yellow.
  x=side*12.9; q=side*8.0
  trace(mesh,'paint_basket',[(q,-2.4),(x,-2.4),(x,2.4),(q,2.4),(q,-2.4)],.052,.025)
  arc(mesh,'paint_basket',q,0,1.8,0,2*math.pi,.052,.025)
  arc(mesh,'paint_basket',side*11.7,0,5.35,start-.28,start+math.pi+.28,.052,.025)
  line(mesh,'paint_basket',(side*13.8,-7.25),(side*13.8,7.25),.05,.025)
 for z in (-7.25,7.25):line(mesh,'paint_basket',(-13.8,z),(13.8,z),.05,.025)
 # Grandstand side (higher side of the plot): three slim concrete tiers.
 for step in range(3):
  z=D0+.38+step*.46; h=.73-step*.23
  for m,mat in ((mesh,'cement'),(col,'physics')):
   m.box(mat,(1.8,y(z)+h*.5-.078,z),(17.3,h+.14,.456))
 z=D0+1.82
 mesh.box('drain',(1.8,y(z)+.014,z),(17.3,.023,.15))
 for x in np.arange(-6.7,10.4,.18):
  mesh.box('cement',(x,y(z)+.032,z),(.015,.016,.147))
 access(mesh,col)
 return mesh,col


def fence():
 m,c=Mesh(),Mesh()
 # Mesh is square wire, not a billboard. Main entrance on the road side,
 # location within the mapped perimeter inferred from the street approach.
 ring=list(PLAN.buffer(-.18,join_style=2).exterior.coords)
 edge_runs=[]
 for a,b in zip(ring,ring[1:]):
  a,b=np.array(a),np.array(b)
  if min(a[1],b[1])>7.:
   if a[0]>b[0]:a,b=b,a
   x0,x1=GATE
   def split(x):return a+(b-a)*(x-a[0])/(b[0]-a[0])
   edge_runs.extend([(a,split(x0)),(split(x1),b)])
   # Gate leaves left open against the fence to connect to the street apron.
   for x in (x0,x1):
    p=split(x); e=p+np.array([0.,-1.53])
    panel(m,c,p,e,2.22,gate=True)
  else:edge_runs.append((a,b))
 for a,b in edge_runs:
  n=math.ceil(np.linalg.norm(b-a)/3.15)
  for i in range(n):panel(m,c,a+(b-a)*i/n,a+(b-a)*(i+1)/n,3.32)
 return m,c


def panel(mesh,col,a,b,height,gate=False):
 d=b-a; n=max(1,math.ceil(float(np.linalg.norm(d))/.19))
 def at(f,h):
  x,z=a+f*d
  return x,y(z)+h,z
 for f in (0.,1.):tube(mesh,'frame',at(f,-.13),at(f,height),.085 if not gate else .056)
 for h in ((.1,height-.04) if gate else (.075,1.13,2.25,height-.018)):
  tube(mesh,'frame',at(0,h),at(1,h),.035)
 for i in range(1,n):tube(mesh,'wire',at(i/n,.07),at(i/n,height),.017)
 for h in np.arange(.19,height,.23):tube(mesh,'wire',at(0,h),at(1,h),.013)
 col.face('physics',[at(0,-.14),at(1,-.14),at(1,height),at(0,height)])


def goal():
 """Reusable futsal/basketball goal made in local XZ and with ground at Y=0."""
 m,c=Mesh(),Mesh()
 def pole(a,b,d,mat='white_tube'):
  tube(m,mat,a,b,d);tube(c,'physics',a,b,d)
 for z in (-1.5,1.5):
  pole((0,0,z),(0,2,z),.085)
  pole((0,2,z),(-.94,0,z),.047)
  pole((0,.045,z),(-.94,.045,z),.046)
  for u in np.linspace(.1,.94,7):tube(m,'net',(-u,.035,z),(-u,2.0*(1-u/.94),z),.011) if u<.9 else None
  for h in np.arange(.16,2.,.16):tube(m,'net',(0,h,z),(-.94*(1-h/2),h,z),.009)
 pole((0,2,-1.5),(0,2,1.5),.085)
 pole((-.94,.035,-1.5),(-.94,.035,1.5),.045)
 for z in np.linspace(-1.5,1.5,21):tube(m,'net',(0,2,z),(-.94,.04,z),.009)
 for h in np.arange(.1,2.,.15):
  x=-.94*(1-h/2);tube(m,'net',(x,h,-1.5),(x,h,1.5),.009)
 pole((-.46,0,0),(-.46,4,0),.105,'frame')
 m.box('plate',(-.33,3.55,0),(.064,1.03,1.75));c.box('physics',(-.33,3.55,0),(.064,1.03,1.75))
 m.box('frame',(-.29,3.58,0),(.025,.38,.55))
 m.box('plate',(-.274,3.58,0),(.02,.322,.49))
 pts=[(.12+.225*math.cos(a),3.23,.225*math.sin(a)) for a in np.linspace(0,2*math.pi,25)]
 for a,b in zip(pts,pts[1:]):tube(m,'rim',a,b,.023)
 for i,a in enumerate(pts[:-1]):
  if i%2==0:tube(m,'net',a,(.12+(a[0]-.12)*.68,2.94,a[2]*.68),.012)
 return m,c


def in_world(mesh):
 for rows in mesh.b.values():
  for i,p in enumerate(rows):
   x,z=np.array([p[0],p[2]])@AXES
   nx,nz=np.array([p[3],p[5]])@AXES
   rows[i]=(x,p[1],z,nx,p[4],nz,*p[6:])
 return mesh


def main():
 hm=np.fromfile(CH/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)
 # World grid center of the court (101-vertex coordinates known from CH metadata).
 cx,cz=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 ii,jj=np.rint((ANCHOR-np.array([cx-250,cz-250]))/5).astype(int)
 u,v=(np.array([cx-250+ii*5,cz-250+jj*5])-ANCHOR)@AXES.T
 if not np.isclose(hm[jj,ii],y(v)-.1,atol=.001):grade_pitch()
 assetdir=ROOT/'assets/biblioteca/local/pielagos/mortera_pista/modelos';assetdir.mkdir(parents=True,exist_ok=True)
 reusable=ROOT/'assets/biblioteca/local/pielagos/comunes/modelos/deporte';reusable.mkdir(parents=True,exist_ok=True)
 court,court_c=make_court(); mesh_f,col_f=fence()
 for mat,rows in mesh_f.b.items():court.b[mat].extend(rows)
 court_c.b['physics'].extend(col_f.b['physics'])
 goal_m,goal_c=goal()
 models={
  'mortera_pista':(assetdir,in_world(court)), 'mortera_pista_colision':(assetdir,in_world(court_c)),
  'porteria_multideporte':(reusable,goal_m),'porteria_multideporte_colision':(reusable,goal_c),
 }
 catalog=ROOT/'assets/biblioteca/catalogo/indice.json'; ct=json.loads(catalog.read_text())
 for name,(d,m) in models.items():
  path=d/f'{name}.glb';glb(path,m,{},f'GTA Santander: {name}',materials=MATS)
  ct['recursos']['modelos'][name]=path.relative_to(ROOT).as_posix()
 catalog.write_text(json.dumps(ct,ensure_ascii=False,indent=1)+'\n')
 zone='pielagos/mortera_pista';zd=ROOT/'assets/mapa/zonas'/zone;zd.mkdir(parents=True,exist_ok=True)
 def item(id,model,p,angle,h,layer=4):
  return dict(id=id,asset_id=model,pos_xz=[round(float(v),3) for v in p],rot_deg=round(angle,4),scale=1,
              y_offset=h,snap_to_ground=False,collision_asset_id=model+'_colision',collision_layer=layer)
 items=[item('mortera_pista','mortera_pista',ANCHOR,0.,0.)]
 angle=math.degrees(-math.atan2(U[1],U[0]))
 for sign,k in ((-1,'oeste'),(1,'este')):
  items.append(item('mortera_porteria_'+k,'porteria_multideporte',ANCHOR+sign*19*U,angle+(180 if sign>0 else 0),LEVEL-.019))
 (zd/'objetos.json').write_text(json.dumps({'items':items},indent=1)+'\n')
 (zd/'zona.json').write_text(json.dumps({'id':zone,'nombre':'Pista multideportiva de Mortera','activa':True,'version':1},indent=1)+'\n')
 zi=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(zi.read_text())
 if zone not in idx['zonas']:idx['zonas'].append(zone)
 zi.write_text(json.dumps(idx,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__':main()
