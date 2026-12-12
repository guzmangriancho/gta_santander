"""Build the Edificio Banco de Santander (Paseo de Pereda 9) from Catastro 5126101VP3152E.

Run at any path: python pipeline/landmarks/banco_santander.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Design: González de Riancho & Bastida, 1923. Neoclassical cream ashlar, five floors,
the giant round arch through the block on the south facade, roofline balustrade with
pinnacles and statues, the Spanish flag, iron balconettes. South facade faces the
Jardines de Pereda.
"""
from __future__ import annotations
import argparse, json, math, struct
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

def passage():
 # Use the processed OSM through-way and its sampled street elevations.
 data=json.loads((CH/'pedestrian_zones.json').read_text())
 walk=next(w for w in data['walkways'] if w['osm_id']=='361346222' and w['is_tunnel'])
 ends=np.asarray(walk['points_local'],float)[[0,-1]]
 xz=ends[:,[0,2]]+np.asarray(data['chunk_center_world_xz'])-ANCHOR
 axis=norm(xz[0]-xz[1]); cross=np.array([axis[1],-axis[0]])
 return xz[1],cross,axis,float(np.linalg.norm(xz[0]-xz[1])),ends[:,1]


def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 north,cross,axis,length,levels=passage()
 axc=float((north+axis*length)[0]); ARCH_X0,ARCH_X1=axc-4.1,axc+4.1
 az=float((north+axis*length)[1]); radius=4.1
 spring,wye=10.2,1.05
 # A barrel vault following the passage instead of a rectangular cutout with a floating ring.
 us=[radius*math.cos(math.pi*i/24) for i in range(25)][::-1]
 ys=[spring+math.sqrt(max(0.,radius*radius-u*u)) for u in us]
 clear=Polygon([(us[0],-50),(us[-1],-50),*reversed(list(zip(us,ys)))])
 def section(u,v,y):
  x,z=north+cross*u+axis*v
  return (x,y,z)
 def solid(mat,pts,n):
  A.face(mat,pts,normal=n); C.face('physics',pts,normal=n)
 # Subtract the same, tessellated vault profile from every Catastro wall in the tunnel.
 # UVs continue to follow the original Catastro walls outside the opening.
 for _,y0,h,poly in parts:
  y1=y0+h
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b); d=b-a
   if np.linalg.norm(d)<.05: continue
   n=norm(np.array([d[1],0,-d[0]]))
   u0,u1=float((a-north)@cross),float((b-north)@cross)
   v0,v1=float((a-north)@axis),float((b-north)@axis)
   def face(points):
    pts=[]
    for t,y in points:
     x,z=a+t*d; pts.append((x,y,z))
    uv=[(x/3.2,y/3.2) for x,y,z in pts]
    A.face('facade',pts,uv,normal=n); C.face('physics',pts,normal=n)
   if max(v0,v1)<-1.2 or min(v0,v1)>length+1.2 or min(u0,u1)>=radius or max(u0,u1)<=-radius:
    face([(0,y0),(1,y0),(1,y1),(0,y1)]); continue
   u_span=u1-u0
   if abs(u_span)<1e-7:
    top=float(np.interp(u0,us,ys))
    if y1>max(y0,top): face([(0,max(y0,top)),(1,max(y0,top)),(1,y1),(0,y1)])
    continue
   cut=Polygon([((u-u0)/u_span,y) for u,y in clear.exterior.coords])
   wall=rect(0,y0,1,y1).difference(cut)
   for tri in constrained_delaunay_triangles(wall).geoms:
    face(list(tri.exterior.coords)[:3])
 # The two ends are on the OSM-mapped axis. The small extension joins the Catastro reveal.
 vn,vs=-.25,length+.25
 for u0,u1,y0,y1 in zip(us,us[1:],ys,ys[1:]):
  inner=[section(u0,vn,y0),section(u1,vn,y1),section(u1,vs,y1),section(u0,vs,y0)]
  solid('stone',inner,(-float(cross[0])*(u1+u0)/2,-(y0+y1)/2+spring,-float(cross[1])*(u1+u0)/2))
 for side in (-1,1):
  n=(-side*cross[0],0,-side*cross[1])
  u=side*radius
  solid('stone',[section(u,vn,levels[1]-.12),section(u,vs,levels[0]-.12),section(u,vs,spring),section(u,vn,spring)],n)
 # The original ground-level Catastro parts omit the full-height connecting
 # span above the way. Complete it between the two mapped towers.
 width=6.35
 roof=24.66
 shell=Polygon([(q[0],q[2]) for q in (section(-width,vn,0),section(width,vn,0),section(width,vs,0),section(-width,vs,0))])
 A.polygon('slate',shell,roof); C.polygon('physics',shell,roof)
 for side in (-1,1):
  u=side*width
  solid('facade',[section(u,vn,4.03),section(u,vs,4.03),section(u,vs,roof),section(u,vn,roof)],(side*cross[0],0,side*cross[1]))
 for v,sgn in ((vn,-1),(vs,1)):
  n=(sgn*axis[0],0,sgn*axis[1])
  mouth=rect(-width,4.03,width,roof).difference(clear)
  for tri in constrained_delaunay_triangles(mouth).geoms:
   A.face('facade',[section(u,v,y) for u,y in list(tri.exterior.coords)[:3]],normal=n)
   C.face('physics',[section(u,v,y) for u,y in list(tri.exterior.coords)[:3]],normal=n)
  vv=v+sgn*.08
  for i in range(24):
   angles=[math.pi*j/24 for j in (i,i+1)]
   def archpoint(r,t,v0): return section(r*math.cos(t),v0,spring+r*math.sin(t))
   p0,p1=[archpoint(radius,t,vv) for t in angles]
   q0,q1=[archpoint(radius+wye,t,vv) for t in angles]
   A.face('stone',[p0,p1,q1,q0],normal=n)
   # Join the trim to the vault, instead of leaving visible facing-only edges.
   A.face('stone',[p0,archpoint(radius,angles[0],v),archpoint(radius,angles[1],v),p1])
   A.face('stone',[q0,q1,archpoint(radius+wye,angles[1],v),archpoint(radius+wye,angles[0],v)])
  for side in (-1,1):
   A.face('stone',[section(side*radius,vv,4.03),section(side*(radius+wye),vv,4.03),section(side*(radius+wye),vv,spring),section(side*radius,vv,spring)],normal=n)
  A.beam('stone',section(-width,vv,roof-.10),section(width,vv,roof-.10),.46,.36)
 # A level paved passage follows the OSM grade and meets the existing sidewalks.
 floor_pts=[section(-radius,vn,levels[1]+.025),section(radius,vn,levels[1]+.025),section(radius,vs,levels[0]+.025),section(-radius,vs,levels[0]+.025)]
 solid('stone',floor_pts,(0,1,0))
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
     u=float((np.array([x,zmid])-north)@cross)
     if abs(u)<radius+1.5 and yy<spring+radius+2.0: continue
     if yy<y1-2.0: A.box('hierro',(x,yy,zmid+.12*sgn),(1.5,.9,.16))
    x+=3.2
 # Flag anchored on the roof above the arch (relief panel dropped per user feedback).
 tops=[y0+h for pid,y0,h,p in parts if p.distance(_Pt(axc,zedge-3.0))<4.0]
 fbase=max([roof,*tops])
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
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--trim-pristine',type=Path,help='Directory with original, untrimmed chunk folders')
 args=parser.parse_args()
 A,C,shell=build()
 if args.trim_pristine is not None:
  original={cid:(args.trim_pristine/cid/'buildings_mesh.bin').read_bytes() for cid in CHUNKS_TRIM}
  for cid,contents in original.items():
   (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(contents)
  trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'banco_santander.glb',A,imgs,'gta_santander: Edificio Banco de Santander')
 glb(outdir/'banco_colision.glb',C,imgs,'gta_santander: Banco de Santander (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/banco_santander').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/banco_santander/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 5126101VP3152E (Paseo de Pereda 9)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
