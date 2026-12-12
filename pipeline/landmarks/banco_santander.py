"""Build the Edificio Banco de Santander (Paseo de Pereda 9) from Catastro 5126101VP3152E.

Run at any path: python pipeline/landmarks/banco_santander.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Design: González de Riancho & Bastida, 1923. Neoclassical cream ashlar, five floors,
the giant round arch through the block on the south facade, roofline balustrade with
pinnacles and statues, the Spanish flag, iron balconettes. South facade faces the
Jardines de Pereda.
"""
from __future__ import annotations
import json, math, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, Point, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_29_11'
CHUNKS_TRIM = ['c_28_11','c_29_11']
REF = '5126101VP3152E'
ALL_PARTS = None  # every part of the ref
ANCHOR = np.array([-186.5, -3.5])           # world XZ anchor = block centre
MATS = {
 'facade':('e9dfc2',.9,0,'sillar'), 'white':('f2efe6',.88,0,None),
 'slate':('c9ced4',.85,.04,'pizarra'), 'glass':('2e3a3d',.5,.3,None),
 'door':('4a3b2c',.8,.05,None), 'hierro':('23262b',.7,.4,None),
 'stone':('cfc5ae',.92,0,'stone'), 'flagred':('c1512f',.88,0,None), 'flagyellow':('e3b73f',.88,0,None),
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

def pngs():
 out={}
 # Whitewashed ashlar with the game's kit window language: white vano, dark multi-pane glass, sill.
 im=Image.new('RGB',(256,256),(239,233,218)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(219,212,196),width=2)
  d.line((0,yy,255,yy),fill=(219,212,196),width=2)
 d.rectangle((80,52,176,214),fill=(246,243,232))
 d.rectangle((88,60,168,206),fill=(61,74,80))
 for i in range(1,4): d.line((88+i*20,60,88+i*20,206),fill=(246,243,232),width=4)
 for i in range(1,4): d.line((88,60+i*36,168,60+i*36),fill=(246,243,232),width=4)
 d.rectangle((74,214,182,226),fill=(228,222,206))
 out['sillar_blanco']=im
 # Cream sandstone ashlar with the kit window (darker, warmer than the faro's whitewash).
 im=Image.new('RGB',(256,256),(230,221,192)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(199,190,158),width=2)
  d.line((0,yy,255,yy),fill=(199,190,158),width=2)
 d.rectangle((80,52,176,214),fill=(226,219,198))
 d.rectangle((88,60,168,206),fill=(74,88,96))
 for i in range(1,4): d.line((88+i*20,60,88+i*20,206),fill=(226,219,198),width=4)
 for i in range(1,4): d.line((88,60+i*36,168,60+i*36),fill=(226,219,198),width=4)
 d.rectangle((74,214,182,226),fill=(210,201,176))
 out['sillar']=im
 g=np.uint8(np.clip(np.random.default_rng(11).normal(200,6,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.97,g*.9],2).astype('uint8'))
 g=np.uint8(np.clip(np.random.default_rng(7).normal(88,5,(256,256)),0,255)); im=Image.fromarray(np.stack([g*.98,g,g*1.06],2).astype('uint8'))
 dd=ImageDraw.Draw(im)
 for x in range(0,256,32): dd.line((x,0,x,255),fill=(66,72,80),width=3)
 for y in range(0,256,42): dd.line((0,y,255,y),fill=(66,72,80),width=2)
 out['pizarra']=im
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
  if name=='luz': mat['emissiveFactor']=[1.0,0.93,0.72]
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
  assert (magic,ver)==(b'GTAB',2) and count in (3,4)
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
 assert 20<removed<9000,removed
 print('Removed faro extrusion faces:',removed)

def walls(A,C,parts,mat='facade'):
 for pid,y0,h,poly in parts:
  y1=y0+h
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   uv=[(a[0]/3.2,y0/3.2),(b[0]/3.2,y0/3.2),(b[0]/3.2,y1/3.2),(a[0]/3.2,y1/3.2)]
   A.face(mat,pts,uv,normal=n)
   C.face('physics',pts,normal=n)

def south_segments(parts, sign=1):
 # Wall segments of the union boundary facing sign*z, as (x0,x1,y0,y1) per part ring edge.
 segs=[]
 for pid,y0,h,poly in parts:
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   dx,dz=b[0]-a[0],b[1]-a[1]
   L=math.hypot(dx,dz)
   if L<.05: continue
   n=norm(np.array([dz,0,-dx]))
   if n[2]*sign>.7:
    segs.append((min(a[0],b[0]),max(a[0],b[0]),(a[1]+b[1])/2,y0,y0+h))
 return segs

def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 byid={pid:(y0,h,p) for pid,y0,h,p in parts}
 base=min(y0 for _,y0,_,_ in parts)
 ARCH_X0,ARCH_X1=-191.8-ANCHOR[0],-182.8-ANCHOR[0]   # great arch bay, OSM passage way 361346222
 ARCH_H=11.0
 # Walls: per part, but skip the arch opening on south faces below base+ARCH_H.
 for pid,y0,h,poly in parts:
  y1=y0+h
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   uv=[(a[0]/3.2,y0/3.2),(b[0]/3.2,y0/3.2),(b[0]/3.2,y1/3.2),(a[0]/3.2,y1/3.2)]
   is_south=n[2]>.7  # arch face = south, toward Paseo de Pereda / Jardines
   ax0,ax1=min(a[0],b[0]),max(a[0],b[0])
   zmid=(a[1]+b[1])/2
   if is_south and ax1>ARCH_X0 and ax0<ARCH_X1:
    # split the wall around the arch: side pieces full height, lintel above the arch
    if ax0<ARCH_X0:
     pts2=[(ax0,y0,zmid),(ARCH_X0,y0,zmid),(ARCH_X0,y1,zmid),(ax0,y1,zmid)]
     uv2=[(ax0/3.2,y0/3.2),(ARCH_X0/3.2,y0/3.2),(ARCH_X0/3.2,y1/3.2),(ax0/3.2,y1/3.2)]
     A.face('facade',pts2,uv2,normal=n); C.face('physics',pts2,normal=n)
    if ax1>ARCH_X1:
     pts2=[(ARCH_X1,y0,zmid),(ax1,y0,zmid),(ax1,y1,zmid),(ARCH_X1,y1,zmid)]
     uv2=[(ARCH_X1/3.2,y0/3.2),(ax1/3.2,y0/3.2),(ax1/3.2,y1/3.2),(ARCH_X1/3.2,y1/3.2)]
     A.face('facade',pts2,uv2,normal=n); C.face('physics',pts2,normal=n)
    ya=y0+ARCH_H
    pts2=[(ARCH_X0,ya,zmid),(ARCH_X1,ya,zmid),(ARCH_X1,y1,zmid),(ARCH_X0,y1,zmid)]
    uv2=[(ARCH_X0/3.2,ya/3.2),(ARCH_X1/3.2,ya/3.2),(ARCH_X1/3.2,y1/3.2),(ARCH_X0/3.2,y1/3.2)]
    A.face('facade',pts2,uv2,normal=n); C.face('physics',pts2,normal=n)
    continue
   A.face('facade',pts,uv,normal=n)
   C.face('physics',pts,normal=n)
 # Flat slate cap per part + cornice + balustrade on the tall bodies.
 for pid,y0,h,poly in parts:
  if h<7.5: continue
  y1=y0+h
  A.polygon('slate',poly,y1-.05)
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   if math.hypot(b[0]-a[0],b[1]-a[1])<.05: continue
   A.beam('stone',(a[0],y1+.12,a[1]),(b[0],y1+.12,b[1]),.5,.28)     # cornice
   A.beam('white',(a[0],y1+.62,a[1]),(b[0],y1+.62,b[1]),.18)        # balustrade rail
   C.beam('physics',(a[0],y1+.35,a[1]),(b[0],y1+.35,b[1]),.3,.7)
 # Pinnacles + statues anchored to the north roofline (Jardines de Pereda facade).
 from shapely.geometry import Point as _Pt
 y_top=max(y0+h for _,y0,h,_ in parts)
 zedge=11.0-ANCHOR[1]-.5
 for x in range(int(-224-ANCHOR[0])+2,int(-149-ANCHOR[0])-2,6):
  tops=[y0+h for pid,y0,h,p in parts if p.distance(_Pt(x,zedge))<3.0]
  if not tops: continue
  ty=max(tops)
  A.box('white',(x,ty+.45,zedge),(.45,.9,.45))
  A.box('white',(x,ty+1.15,zedge),(.28,.7,.28))
 for sx in (ARCH_X0-4.5,ARCH_X1+4.5,ARCH_X0-9.5,ARCH_X1+9.5):
  tops=[y0+h for pid,y0,h,p in parts if p.distance(_Pt(sx,zedge))<3.0]
  if not tops: continue
  ty=max(tops)
  A.box('white',(sx,ty+.3,zedge),(.9,.6,.9))
  A.box('white',(sx,ty+1.6,zedge),(.6,2.0,.6))
 # Iron balconettes on the south face: one per 3.2m bay at the two piano floors.
 for sgn in (1,-1):
  for x0,x1,zmid,y0,y1 in south_segments(parts,sgn):
   if y1-y0<8: continue
   x=x0+1.8
   while x<x1-1.2:
    for yy in (y0+6.4,y0+10.0):
     if yy<y1-2.0: A.box('hierro',(x,yy,zmid+.12*sgn),(1.5,.9,.16))
    x+=3.2
 # The great arch: ring of voussoir beams + recessed passage through the block.
 axc=(ARCH_X0+ARCH_X1)/2; az=11.0-ANCHOR[1]
 r_out=(ARCH_X1-ARCH_X0)/2
 for i in range(12):
  t0=math.pi*i/12; t1=math.pi*(i+1)/12
  x0=axc+r_out*math.cos(t0); x1=axc+r_out*math.cos(t1)
  y0=base+ARCH_H-r_out+r_out*math.sin(t0); y1=base+ARCH_H-r_out+r_out*math.sin(t1)
  A.beam('stone',(x0,y0,az),(x1,y1,az),.9,.5)
  A.beam('stone',(x0,y0,az+.9),(x1,y1,az+.9),.9,.9)
 # Passage: floor, side walls, ceiling, dark end.
 A.box('stone',(axc,base+.05,az-12),(r_out*2-.4,.1,26))
 C.box('physics',(axc,base+.05,az-12),(r_out*2-.4,.1,26))
 for sx in (ARCH_X0+.15,ARCH_X1-.15):
  A.box('facade',(sx,base+ARCH_H/2,az-12),(.3,ARCH_H,26)); C.box('physics',(sx,base+ARCH_H/2,az-12),(.3,ARCH_H,26))
 A.box('white',(axc,base+ARCH_H-.3,az-12),(r_out*2,.6,26))
 C.box('physics',(axc,base+ARCH_H-.3,az-12),(r_out*2,.6,26))
 A.box('door',(axc,base+3.0,az-24.8),(3.2,6.0,.3))
 # Flag anchored on the roof above the arch (relief panel dropped per user feedback).
 tops=[y0+h for pid,y0,h,p in parts if p.distance(_Pt(axc,zedge-3.0))<4.0]
 fbase=max(tops) if tops else y_top
 A.beam('hierro',(axc,fbase,az-2.5),(axc,fbase+7.5,az-2.5),.12)
 fh=fbase+6.1
 for i,(mat,hh) in enumerate((('flagred',.35),('flagyellow',.7),('flagred',.35))):
  A.face(mat,[(axc,fh,az-2.5),(axc+2.6,fh,az-2.62),(axc+2.6,fh-hh,az-2.62),(axc,fh-hh,az-2.5)],normal=(0,0,1))
  A.face(mat,[(axc,fh,az-2.5),(axc+2.6,fh,az-2.38),(axc+2.6,fh-hh,az-2.38),(axc,fh-hh,az-2.5)],normal=(0,0,-1)); fh-=hh
 shell=union_all([p for _,_,_,p in parts]).buffer(1.2)
 return A,C,shell

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/centro/banco'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/banco","nombre":"Edificio del Banco de Santander (Paseo de Pereda 9)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"banco_santander","asset_id":"banco_santander","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"banco_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['banco_santander']='assets/biblioteca/local/centro/banco/modelos/banco_santander.glb'
 m['banco_colision']='assets/biblioteca/local/centro/banco/modelos/banco_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/banco' not in zi['zonas']: zi['zonas'].append('centro/banco')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('banco zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/banco/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 for cid in CHUNKS_TRIM:
  pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
  if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'banco_santander.glb',A,imgs,'gta_santander: Edificio Banco de Santander')
 glb(outdir/'banco_colision.glb',C,imgs,'gta_santander: Banco de Santander (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/banco_santander').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/banco_santander/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 5126101VP3152E (Paseo de Pereda 9)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
