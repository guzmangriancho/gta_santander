"""Build the Estacion Maritima de Santander from Catastro 4923101VP3142D.

Run at any path: python pipeline/landmarks/estacion_maritima.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Design per COACAN/UPM documentation + Commons photo + PNOA orthophoto: Ricardo Lorenzo's
1971 expressionist terminal - dark caravista brick base on the organic footprint, two
undulating concrete roof plates like waves hovering over a high glazing band, flat
transitable terrace, two cylindrical volumes with glazed drums and copper domes at the
west end wrapped by curved access ramps, sculptural signal mast on the harbour side, and
the light steel/glass pasarela toward the berth. No ferry (vehicles rule).
"""
from __future__ import annotations
import json, math, os, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, Point, box as rect
from shapely.geometry.polygon import orient

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materiales"))
from canon import texture, STONE, SLATE

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_28_11'
CHUNKS_TRIM = ['c_28_11']
REF = '4923101VP3142D'
ALL_PARTS = None
ANCHOR = np.array([-422.0, 321.0])          # world XZ anchor = building centre
MATS = {
 'ladrillo':('7a4c39',.92,0,'ladrillo'), 'hormigon':('c8c3b8',.9,0,None),
 'white':('f0ece2',.85,0,None),
 'cobre':('8a5f49',.55,.25,None), 'glass':('26333a',.45,.35,None),
 'door':('1e2429',.6,.3,None), 'hierro':('2a2d33',.6,.5,None),
 'stone':('cfc5ae',.92,0,None), 'flagred':('c1512f',.88,0,None), 'flagyellow':('e3b73f',.88,0,None),
 'physics':('ffffff',1.0,0,None),
}

def norm(v):
 a=np.asarray(v,float); return a/max(1e-12,np.linalg.norm(a))
def rgb(s):
 def lin(c): return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
 return [lin(int(s[i:i+2],16)/255) for i in (0,2,4)]+[1.]

class Mesh:
 def __init__(self): self.b=defaultdict(list)
 def face(self,m,pts,uv=None,normal=None):
  a,b,c=map(np.array,pts[:3]); n=norm(np.cross(b-a,c-a)) if normal is None else norm(normal)
  if abs(np.dot(np.cross(b-a,c-a),n))<1e-9:return
  if uv is None:
   axis=int(np.argmax(np.abs(n)))
   uv=[((p[0] if axis!=0 else p[2])/4,(p[2] if axis==1 else p[1])/4) for p in pts]
  ix=(0,1,2) if len(pts)==3 else (0,1,2,0,2,3)
  if np.dot(np.cross(b-a,c-a),n)<0: ix=tuple(i for k in range(0,len(ix),3) for i in (ix[k],ix[k+2],ix[k+1]))
  self.b[m].extend((*pts[i],*n,*uv[i]) for i in ix)
 def box(self,m,p,s,dy=0.):
  x,y,z=p; a,b,c=np.asarray(s)/2.; co,si=math.cos(dy),math.sin(dy)
  def pt(ix,iy,iz): return (x+co*ix*a+si*iz*c,y+iy*b,z-si*ix*a+co*iz*c)
  q=[pt(-1,-1,-1),pt(1,-1,-1),pt(1,-1,1),pt(-1,1,1),pt(-1,1,-1),pt(1,1,-1),pt(1,1,1),pt(-1,1,1)]
  for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
   self.face(m,[q[i] for i in f])
 def beam(self,m,a,b,w,d=None):
  a,b=np.array(a),np.array(b); d=d or w; v=norm(b-a)
  if np.linalg.norm(b-a)<1e-5:return
  u=norm(np.cross(v,(0,1,0) if abs(v[1])<.94 else (1,0,0)))*w*.5
  k=norm(np.cross(v,u))*d*.5
  q=[ap+off for ap in (a,b) for off in (-u-k,u-k,u+k,-u+k)]
  for f in ((0,3,2,1),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)):
   self.face(m,[q[i] for i in f])
 def polygon(self,m,poly,y,uvscale=.25):
  for t in constrained_delaunay_triangles(poly).geoms:
   pts=[(x,y,z) for x,z in list(t.exterior.coords)[:3]]
   uv=[(p[0]*uvscale,p[2]*uvscale) for p in pts]
   self.face(m,pts,uv,normal=(0,1,0))
 def cylinder(self,m,c,r,h,n=16):
  x,y,z=c
  for i in range(n):
   a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
   pa,pb=(x+r*math.cos(a),z+r*math.sin(a)),(x+r*math.cos(b),z+r*math.sin(b))
   self.face(m,[(pb[0],y,pb[1]),(pa[0],y,pa[1]),(pa[0],y+h,pa[1]),(pb[0],y+h,pb[1])])
   self.face(m,[(x,y+h,z),(pa[0],y+h,pa[1]),(pb[0],y+h,pb[1])],normal=(0,1,0))
 def lathe(self,m,c,r,h,profile,n=16):
  x,y,z=c
  rings=[(y+tt*h, rr*r) for tt,rr in profile]
  for i in range(n):
   a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
   for (y0,r0),(y1,r1) in zip(rings,rings[1:]):
    p00=(x+r0*math.cos(a),y0,z+r0*math.sin(a)); p01=(x+r0*math.cos(b),y0,z+r0*math.sin(b))
    p10=(x+r1*math.cos(a),y1,z+r1*math.sin(a)); p11=(x+r1*math.cos(b),y1,z+r1*math.sin(b))
    self.face(m,[p00,p10,p11,p01])
 def disc(self,m,c,r,nrm,n=14):
  x,y,z=c; nrm=norm(nrm)
  u=norm(np.cross(nrm,(0,1,0) if abs(nrm[1])<.94 else (1,0,0)))
  v=norm(np.cross(nrm,u))
  ring=[(x+r*(math.cos(2*math.pi*i/n)*u[0]+math.sin(2*math.pi*i/n)*v[0]),
         y+r*(math.cos(2*math.pi*i/n)*u[1]+math.sin(2*math.pi*i/n)*v[1]),
         z+r*(math.cos(2*math.pi*i/n)*u[2]+math.sin(2*math.pi*i/n)*v[2])) for i in range(n)]
  for i in range(n):
   self.face(m,[(x,y,z),ring[i],ring[(i+1)%n]],normal=nrm)

def pngs():
 out={}
 # Caravista brick: dark red-brown stretcher bond with thin mortar joints.
 im=Image.new('RGB',(256,256),(122,76,57)); d=ImageDraw.Draw(im)
 bh=8; bw=32
 for yy in range(0,256,bh):
  off=(yy//bh%2)*(bw//2)
  for xx in range(-bw,256,bw): d.line((xx+off,yy,xx+off,yy+bh),fill=(94,58,44),width=1)
  d.line((0,yy,255,yy),fill=(94,58,44),width=1)
 # Slight tone variation brick to brick
 import random; random.seed(7)
 for yy in range(0,256,bh):
  off=(yy//bh%2)*(bw//2)
  for xx in range(-bw,256,bw):
   v=random.randint(-9,9)
   d.rectangle((xx+off+1,yy+1,xx+off+bw-1,yy+bh-1),fill=(122+v,76+v,57+v))
 out['ladrillo']=im
 return out

def glb(path,mesh,images,label):
 import io
 blob=bytearray(); g={'asset':{'version':'2.0','generator':label},'scene':0,'scenes':[{'nodes':[0]}],
  'nodes':[{'mesh':0}], 'meshes':[{'primitives':[]}],'materials':[],'bufferViews':[],'accessors':[],'buffers':[]}
 def view(content,target=None):
  blob.extend(b'\0'*((-len(blob))%4)); v={'buffer':0,'byteOffset':len(blob),'byteLength':len(content)}
  if target:v['target']=target
  g['bufferViews'].append(v);blob.extend(content);return len(g['bufferViews'])-1
 def attr(arr,ctype,t,target,minmax=False):
  arr=np.ascontiguousarray(arr); ac={'bufferView':view(arr.tobytes(),target),'componentType':ctype,'count':len(arr),'type':t}
  if minmax:ac.update(min=arr.min(axis=0).tolist(),max=arr.max(axis=0).tolist())
  g['accessors'].append(ac);return len(g['accessors'])-1
 imap={}
 for name in sorted(mesh.b):
  entries=mesh.b[name]
  if not entries:continue
  c,r,m,tex=MATS[name]; attrs={'baseColorFactor':rgb(c),'metallicFactor':m,'roughnessFactor':r}
  if tex:
   if tex not in imap:
    f=io.BytesIO();images[tex].save(f,format='PNG',optimize=True)
    g.setdefault('images',[]).append({'bufferView':view(f.getvalue()),'mimeType':'image/png','name':tex})
    g.setdefault('textures',[]).append({'source':len(g['images'])-1});imap[tex]=len(g['textures'])-1
   attrs['baseColorTexture']={'index':imap[tex]}
  mat={'name':name,'pbrMetallicRoughness':attrs,'doubleSided':False}
  g['materials'].append(mat)
  vs,idx=np.unique(np.round(np.asarray(entries,dtype=np.float32),5),axis=0,return_inverse=True)
  p=attr(np.ascontiguousarray(vs[:,:3]),5126,'VEC3',34962,True)
  n=attr(np.ascontiguousarray(vs[:,3:6]),5126,'VEC3',34962)
  t=attr(np.ascontiguousarray(vs[:,6:]),5126,'VEC2',34962)
  idx=idx.astype('<u2' if len(vs)<65536 else '<u4'); ix=attr(idx,5123 if idx.itemsize==2 else 5125,'SCALAR',34963)
  g['meshes'][0]['primitives'].append({'attributes':{'POSITION':p,'NORMAL':n,'TEXCOORD_0':t},'indices':ix,'material':len(g['materials'])-1})
  print(f'{path.stem}: {name:9} {len(vs):6} verts {len(idx)//3:6} tris')
 blob.extend(b'\0'*((-len(blob))%4));g['buffers']=[{'byteLength':len(blob)}]
 text=json.dumps(g,separators=(',',':')).encode();text+=b' '*((-len(text))%4)
 path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(text)+len(blob))+struct.pack('<I4s',len(text),b'JSON')+text+struct.pack('<I4s',len(blob),b'BIN\0')+blob)

def arch_ring(A,C,cx,half_w,ybase,nrm,depth=.9,mat='stone'):
 # Semicircular arch ring in the plane perpendicular to nrm.
 nrm=norm(nrm); u=norm(np.cross((0,1,0),nrm))
 seg=12; prev=None
 for i in range(seg+1):
  th=math.pi*i/seg
  pt=(cx[0]+u[0]*half_w*math.cos(th), ybase+half_w*math.sin(th), cx[2]+u[2]*half_w*math.cos(th))
  if prev: A.beam(mat,prev,pt,.8,depth)
  prev=pt


def cad_parts():
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cxz=d['chunk_center_world_xz']
 b=next(b for b in d['buildings'] if b['ref_catastro']==REF)
 parts=[]
 for p in b['parts']:
  pid=p['part_id'].split('_')[-1]
  if ALL_PARTS is not None and pid not in ALL_PARTS: continue
  poly=Polygon([(x+cxz[0]-ANCHOR[0],z+cxz[1]-ANCHOR[1]) for x,z in p['outer_ring_local']]).buffer(0)
  parts.append((pid,float(p['base_elevation_m']),float(p['height_m']),poly))
 return parts,d

def trim_merged_buildings(shell_local):
 from shapely import affinity
 cc=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 shell_chunk=affinity.translate(shell_local,xoff=float(ANCHOR[0]-cc[0]),yoff=float(ANCHOR[1]-cc[1]))
 zone=shell_chunk.buffer(.055);prepare(zone); removed=0
 for cid in CHUNKS_TRIM:
  path=ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin'
  if not path.exists(): continue
  src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src);at=12
  assert (magic,ver)==(b'GTAB',2) and count in (3,4,12)
  out=bytearray(src[:12])
  for _ in range(count):
   nv,ni=struct.unpack_from('<II',src,at);at+=8
   vs=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
   xyz=src[at:at+24*nv];at+=24*nv
   ind=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3);at+=ni*4
   flag=intersects_xy(zone,vs[:,0],vs[:,2]); filt=flag[ind].all(axis=1); removed+=int(filt.sum()); clean=ind[~filt]
   out+=struct.pack('<II',nv,clean.size)+xyz+clean.astype('<i4').tobytes()
  assert at==len(src)
  path.write_bytes(out)
 assert removed==0 or 20<removed<9000,removed
 print('Removed estacion maritima extrusion faces:',removed)

RT2=math.sqrt(.5)   # cos/sin 45deg
U=(RT2,-RT2)          # building long axis: 45deg, east end slightly north
V=(RT2,RT2)           # across, +v toward the harbour (SE)
C0=(-1.4,3.4)         # local origin of the uv frame (MRR centre)
DY=math.pi/4          # box rotation aligning +x with U

def uv(uu,vv,y=0.):
 return (C0[0]+U[0]*uu+V[0]*vv, y, C0[1]+U[1]*uu+V[1]*vv)

def wave_plate(A,C,u0,u1,v0,v1,ylo,yhi,th=.7,seg=16,camber=.45):
 # Curved concrete plate: parabolic section rising at both ends, slight transverse camber.
 def y(uu):
  t=2*(uu-u0)/(u1-u0)-1
  return ylo+(yhi-ylo)*t*t
 vm=(v0+v1)/2
 for i in range(seg):
  a=u0+(u1-u0)*i/seg; b=u0+(u1-u0)*(i+1)/seg
  ya,yb=y(a),y(b)
  for va,vb,ca,cb in ((v0,vm,0,camber),(vm,v1,camber,0)):
   p=[uv(a,va,ya+ca),uv(a,vb,ya+cb),uv(b,vb,yb+cb),uv(b,va,yb+ca)]
   A.face('cobre',p)
   A.face('cobre',[ (x,y-th,z) for x,y,z in p ][::-1])
  for va,ca in ((v0,0),(v1,0)):  # side rims
   p=[uv(a,va,ya+ca),uv(b,va,yb+ca)]
   A.face('cobre',[p[0],p[1],(p[1][0],p[1][1]-th,p[1][2]),(p[0][0],p[0][1]-th,p[0][2])])
 # end caps
 for uu in (u0,u1):
  yy=y(uu)
  A.face('cobre',[uv(uu,v0,yy),uv(uu,vm,yy+camber),uv(uu,vm,yy+camber-th),uv(uu,v0,yy-th)])
  A.face('cobre',[uv(uu,vm,yy+camber),uv(uu,v1,yy),uv(uu,v1,yy-th),uv(uu,vm,yy+camber-th)])

def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 base=min(y0 for _,y0,_,_ in parts)
 for pid,y0,h,poly in parts:
  y1=y0+h
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   uv_=[(a[0]/3.2,y0/3.2),(b[0]/3.2,y0/3.2),(b[0]/3.2,y1/3.2),(a[0]/3.2,y1/3.2)]
   A.face('ladrillo',pts,uv_,normal=n)
   C.face('physics',pts,normal=n)
  A.polygon('hormigon',poly,y1-.02)
  C.polygon('physics',poly,y1-.02)
  for a,b in zip(ring,ring[1:]):
   if math.hypot(b[0]-a[0],b[1]-a[1])<.05: continue
   A.beam('white',(a[0],y1+.12,a[1]),(b[0],y1+.12,b[1]),.28,.2)
 # High-level glazing band under the floating plates, along both long facades.
 for vv in (-19.3,19.3):
  A.box('glass',uv(-2,vv*1.0,8.15),(76,1.5,.35),dy=DY)
 # Two undulating roof plates (the waves), hovering over the terrace.
 wave_plate(A,C,-40,0,-19.5,19.5,9.2,12.4)
 wave_plate(A,C,-1,37,-19.5,19.5,9.2,12.4)
 # North entrance (city side): dark recess + white canopy band.
 A.box('door',uv(-5,-19.55,6.0),(7.0,3.6,.4),dy=DY)
 A.box('white',uv(-5,-20.2,8.15),(9.0,.45,2.6),dy=DY)
 # Cylindrical volumes (cafeteria + restaurant) with glazed drums and copper domes.
 for cx,cz,r in ((-31.2,12.7,4.3),(-31.5,28.5,4.5)):
  A.cylinder('ladrillo',(cx,base,cz),r,7.0,n=18)
  C.cylinder('physics',(cx,base,cz),r,12.4,n=18)
  A.cylinder('glass',(cx,base+7.0,cz),r,1.7,n=18)
  A.lathe('cobre',(cx,base+8.6,cz),r+.35,2.6,[(0,1),(0.55,1),(1,.12)],n=18)
 # Signal mast on the harbour side (part4 position): tapered pylon + curved horn + yardarms.
 mx,_,mz=uv(-21.4,17.6)
 A.box('white',(mx,17.7,mz),(2.0,3.6,2.0),dy=DY)
 A.box('white',(mx,21.2,mz),(1.4,3.4,1.4),dy=DY)
 A.box('white',(mx,24.6,mz),(.9,3.4,.9),dy=DY)
 A.beam('white',(mx,26.3,mz),(mx,29.2,mz),.22)
 C.box('physics',(mx,21.0,mz),(2.2,11.0,2.2),dy=DY)
 # curved horn sweeping toward -v
 horn=[]; 
 for i in range(9):
  th=math.radians(-84+i*10.5)
  horn.append((mx-V[0]*(5+5*math.sin(th)),16.6+5*math.cos(th)+5.2,mz-V[1]*(5+5*math.sin(th))))
 for i in range(len(horn)-1): A.beam('white',horn[i],horn[i+1],.5)
 # yardarms + flags
 for yy,hw in ((22.4,3.4),(25.2,2.4)):
  A.beam('hierro',(mx-U[0]*hw,yy,mz-U[1]*hw),(mx+U[0]*hw,yy,mz+U[1]*hw),.12)
 for sgn in (-1,1):
  q0=(mx+U[0]*3.4*sgn,22.4,mz+U[1]*3.4*sgn)
  q1=(q0[0]+U[0]*1.2*sgn,q0[1],q0[2]+U[1]*1.2*sgn)
  A.face('flagred',[q0,q1,(q1[0],q0[1]-.4,q1[2]),(q0[0],q0[1]-.4,q0[2])])
  A.face('flagyellow',[(q0[0],q0[1]-.4,q0[2]),(q1[0],q0[1]-.4,q1[2]),(q1[0],q0[1]-1.2,q1[2]),(q0[0],q0[1]-1.2,q0[2])])
  A.face('flagred',[(q0[0],q0[1]-1.2,q0[2]),(q1[0],q0[1]-1.2,q1[2]),(q1[0],q0[1]-1.6,q1[2]),(q0[0],q0[1]-1.6,q0[2])])
 # Pasarela: light steel/glass tube from the harbour facade toward the berth apron.
 pu,pv=-21.4,20.0
 L=22.0
 a=np.array(uv(pu,pv)); b=np.array(uv(pu,pv+L))
 fy=8.3  # floor of the walkway
 A.box('glass',( (a[0]+b[0])/2, fy+1.5, (a[2]+b[2])/2 ),(2.8,2.6,L),dy=-DY)
 A.box('hierro',( (a[0]+b[0])/2, fy+2.95, (a[2]+b[2])/2 ),(3.1,.3,L+.4),dy=-DY)
 A.box('hierro',( (a[0]+b[0])/2, fy-.15, (a[2]+b[2])/2 ),(3.1,.3,L+.4),dy=-DY)
 C.box('physics',( (a[0]+b[0])/2, fy+1.5, (a[2]+b[2])/2 ),(2.9,3.1,L),dy=-DY)
 for tt in (.35,.7):
  q=a+(b-a)*tt
  A.box('hierro',(q[0],(base+fy)/2,q[2]),(.4,fy-base,.4),dy=-DY)
 # stairs down at the far end
 A.box('hierro',(b[0]+V[0]*2.2,(base+fy)/2,b[2]+V[1]*2.2),(3.0,fy-base,3.0),dy=-DY)
 shell=union_all([p for _,_,_,p in parts]).buffer(1.0)
 from shapely.geometry import box as _box
 pas=_box(min(a[0],b[0])-2,min(a[2],b[2])-2,max(a[0],b[0])+2,max(a[2],b[2])+2)
 shell=union_all([shell,pas]).buffer(0)
 return A,C,shell

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/centro/estacion_maritima'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/estacion_maritima","nombre":"Estación Marítima de Santander","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"estacion_maritima","asset_id":"estacion_maritima","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"is_building":True,"collision_asset_id":"estacion_maritima_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['estacion_maritima']='assets/biblioteca/local/centro/estacion_maritima/modelos/estacion_maritima.glb'
 m['estacion_maritima_colision']='assets/biblioteca/local/centro/estacion_maritima/modelos/estacion_maritima_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/estacion_maritima' not in zi['zonas']: zi['zonas'].append('centro/estacion_maritima')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('estacion_maritima zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/estacion_maritima/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'estacion_maritima.glb',A,imgs,'gta_santander: Estación Marítima de Santander')
 glb(outdir/'estacion_maritima_colision.glb',C,imgs,'gta_santander: Estación Marítima (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/estacion_maritima').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/estacion_maritima/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 4923101VP3142D (Estación Marítima, Muelle de Calderón)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
