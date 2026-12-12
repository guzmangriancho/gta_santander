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
from shapely.geometry import LineString, Polygon, Point, box as rect
from shapely.geometry.polygon import orient

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materiales"))
from canon import texture, STONE, SLATE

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
 out['stone']=texture(STONE)
 out['pizarra']=texture(SLATE)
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
 removed=0
 for cid in CHUNKS_TRIM:
  chunk=ROOT/'data/processed/world/chunks'/cid
  path=chunk/'buildings_mesh.bin'
  if not path.exists(): continue
  cc=json.loads((chunk/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
  zone=affinity.translate(shell_local,xoff=float(ANCHOR[0]-cc[0]),yoff=float(ANCHOR[1]-cc[1])).buffer(.055)
  prepare(zone)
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
 walk=next(w for w in data['walkways'] if w['osm_id']=='361346222')
 ends=np.asarray(walk['points_local'],float)[[0,-1]]
 xz=ends[:,[0,2]]+np.asarray(data['chunk_center_world_xz'])-ANCHOR
 axis=norm(xz[0]-xz[1]); cross=np.array([axis[1],-axis[0]])
 return xz[1],cross,axis,float(np.linalg.norm(xz[0]-xz[1])),ends[:,1]


def roofline(A,C,footprint,north,cross,axis,y):
 # A single outer eave for the union, instead of cornices on all cadastral faces.
 edge=footprint.simplify(.16,preserve_topology=True)
 rim=edge.buffer(.15,join_style=2)
 band=rim.difference(edge.buffer(-.27,join_style=2))
 A.polygon('stone',band,y+.20)
 for tri in constrained_delaunay_triangles(rim.difference(edge)).geoms:
  A.face('stone',[(x,y,z) for x,z in list(tri.exterior.coords)[:3]],normal=(0,-1,0))
 for ring in [rim.exterior, *rim.interiors]:
  for a,b in zip(ring.coords,list(ring.coords)[1:]):
   A.face('stone',[(a[0],y,a[1]),(b[0],y,b[1]),(b[0],y+.20,b[1]),(a[0],y+.20,a[1])])
 def pt(u,v,yy):
  x,z=north+cross*u+axis*v
  return x,yy,z
 def plan(points): return Polygon([(pt(u,v,0)[0],pt(u,v,0)[2]) for u,v in points])
 # The 2017 IGN ortho shows two slate hipped wings and a narrower flat link.
 # Keep the eaves inset and both wings independent of the central façade crown.
 v0,v1=1.45,18.8
 hips=[(-32.8,-8.4), (6.5,36.9)]
 zones=[]
 for l,r in hips:
  hull=[(l,v0),(r,v0),(r,v1),(l,v1)]
  p=plan(hull)
  assert edge.buffer(.02).covers(p), 'hip escaped inherited footprint'
  zones.append(p)
  ra,rb=l+7.4,r-7.4
  mid=(v0+v1)/2
  a,b,c,d=[pt(u,v,y) for u,v in hull]
  g,h=pt(ra,mid,y+2.35),pt(rb,mid,y+2.35)
  for pts in [[a,b,h,g],[b,c,h],[c,d,g,h],[d,a,g]]:
   n=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0]))
   if n[1]<0: n=-n
   A.face('slate',pts,normal=n); C.face('physics',pts,normal=n)
 # Parapet over the front arch: compact and connected to the façade, with
 # the original four statue positions and flag simplified as silhouettes.
 u0,u1=-6.25,6.25
 # Follow the exact outer bank perimeter where the arch crosses the eave.
 q=plan([(u0,17.6),(u1,17.6),(u1,22),(u0,22)]).intersection(edge)
 assert q.geom_type=='Polygon' and not q.interiors
 zones.append(q)
 crown_y=y+2.0
 # One joined cap with a shallow overhang, set on the crown.
 cap=q.buffer(.13,join_style=2)
 A.polygon('stone',cap,crown_y+.19); C.polygon('physics',cap,crown_y+.19)
 for tri in constrained_delaunay_triangles(cap.difference(q)).geoms:
  A.face('stone',[(x,crown_y-.02,z) for x,z in list(tri.exterior.coords)[:3]],normal=(0,-1,0))
 for a,b in zip(orient(cap,sign=1.).exterior.coords,list(orient(cap,sign=1.).exterior.coords)[1:]):
  A.face('stone',[(a[0],crown_y-.02,a[1]),(b[0],crown_y-.02,b[1]),(b[0],crown_y+.19,b[1]),(a[0],crown_y+.19,a[1])],normal=(b[1]-a[1],0,a[0]-b[0]))
 for a,b in zip(orient(q,sign=1.).exterior.coords,list(orient(q,sign=1.).exterior.coords)[1:]):
  dx,dz=b[0]-a[0],b[1]-a[1]
  pts=[(a[0],y,a[1]),(b[0],y,b[1]),(b[0],crown_y,b[1]),(a[0],crown_y,a[1])]
  A.face('stone',pts,normal=(dz,0,-dx)); C.face('physics',pts,normal=(dz,0,-dx))
 cover=edge.difference(union_all(zones))
 A.polygon('slate',cover,y); C.polygon('physics',cover,y)
 # Pedestals and silhouettes sit on the slab, not on a guessed global z edge.
 for u in [-5.25,-3.8,3.8,5.25]:
  xyz=pt(u,19.35,crown_y+.19)
  assert q.covers(Point(xyz[0],xyz[2]))
  A.lathe('white',xyz,.37,1.45,[(0,1),(.15,1),(.15,.50),(.43,.44),(.65,.49),(.77,.33),(.82,.15),(.86,.32),(.98,.30),(1,0)],10)
 for u in [-30.,-25.,-20.,-15.,12.,17.,22.,27.,32.]:
  xyz=pt(u,19.4,y)
  if cover.covers(Point(xyz[0],xyz[2])):
   A.lathe('white',xyz,.33,1.1,[(0,1),(.18,1),(.18,.5),(.35,.45),(.50,.68),(.72,.44),(.82,.23),(.86,.4),(.98,.32),(1,0)],10)
 x,_,z=pt(0,19.35,crown_y+.19)
 A.beam('hierro',(x,crown_y+.19,z),(x,crown_y+5.5,z),.12)
 yy=crown_y+5.1
 for mat,h in [('flagred',.32),('flagyellow',.64),('flagred',.32)]:
  points=[(x,yy,z),(x+2.36,yy-.10,z+.32),(x+2.36,yy-h-.10,z+.32),(x,yy-h,z)]
  A.face(mat,points,normal=(0,0,1)); A.face(mat,points,normal=(0,0,-1)); yy-=h


def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 north,cross,axis,length,levels=passage()
 radius=4.1
 roof=24.66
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
 # Survey partitions describe interior changes in height. Use only the
 # footprint exterior as the wall skin and cut the existing vault out of it.
 outline=union_all([p for _,_,_,p in parts]).simplify(.16,preserve_topology=True)
 assert outline.geom_type=='Polygon'
 y0,y1=4.0,roof
 ring=list(orient(outline,sign=1.).exterior.coords)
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
 # Intersect the through-route section with the envelope so both ends
 # of the vault meet the actual facade, not the OSM path's endpoints.
 vn,vs=-.25,length+.25
 def wall_v(u,sgn):
  line=LineString([(x,z) for x,_,z in (section(u,vn-2,0),section(u,vs+2,0))])
  cuts=outline.boundary.intersection(line)
  coords=[pt.coords[0] for pt in cuts.geoms]
  return (max if sgn==1 else min)(float((np.array(p)-north)@axis) for p in coords)
 def end(u,y,sgn,depth=0):
  return section(u,wall_v(u,sgn)+sgn*depth,y)
 for u0,u1,y0,y1 in zip(us,us[1:],ys,ys[1:]):
  inner=[end(u0,y0,-1,.11),end(u1,y1,-1,.11),end(u1,y1,1,.11),end(u0,y0,1,.11)]
  solid('stone',inner,(-float(cross[0])*(u1+u0)/2,-(y0+y1)/2+spring,-float(cross[1])*(u1+u0)/2))
 for side in (-1,1):
  n=(-side*cross[0],0,-side*cross[1])
  u=side*radius
  solid('stone',[end(u,levels[1]-.12,-1,.11),end(u,levels[0]-.12,1,.11),end(u,spring,1,.11),end(u,spring,-1,.11)],n)
 # Project the surround onto each actual wall, keeping it attached to the vault.
 for sgn in (-1,1):
  n=(sgn*axis[0],0,sgn*axis[1])
  for i in range(24):
   angles=[math.pi*j/24 for j in (i,i+1)]
   def archpoint(r,t,d): return end(r*math.cos(t),spring+r*math.sin(t),sgn,d)
   p0,p1=[archpoint(radius,t,.11) for t in angles]
   q0,q1=[archpoint(radius+wye,t,.11) for t in angles]
   A.face('stone',[p0,p1,q1,q0],normal=n)
   A.face('stone',[p0,archpoint(radius,angles[0],-.04),archpoint(radius,angles[1],-.04),p1])
   A.face('stone',[q0,q1,archpoint(radius+wye,angles[1],-.04),archpoint(radius+wye,angles[0],-.04)])
  for side in (-1,1):
   a,b=side*radius,side*(radius+wye)
   A.face('stone',[end(u,y,sgn,.11) for u,y in [(a,4.03),(b,4.03),(b,spring),(a,spring)]],normal=n)
 # A level paved passage follows the OSM grade and meets the existing sidewalks.
 floor_pts=[section(-radius,vn,levels[1]+.025),section(radius,vn,levels[1]+.025),section(radius,vs,levels[0]+.025),section(-radius,vs,levels[0]+.025)]
 solid('stone',floor_pts,(0,1,0))
 roofline(A,C,outline,north,cross,axis,roof)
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
 parser.add_argument('--models-only',action='store_true',help='Rebuild the two GLBs without changing zone or chunk data')
 args=parser.parse_args()
 if args.models_only and args.trim_pristine is not None:
  parser.error('--models-only cannot be combined with --trim-pristine')
 A,C,shell=build()
 if args.trim_pristine is not None:
  original={cid:(args.trim_pristine/cid/'buildings_mesh.bin').read_bytes() for cid in CHUNKS_TRIM}
  for cid,contents in original.items():
   (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(contents)
  trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'banco_santander.glb',A,imgs,'gta_santander: Edificio Banco de Santander')
 glb(outdir/'banco_colision.glb',C,imgs,'gta_santander: Banco de Santander (colision)')
 if args.models_only: return
 zone_files(shell)
 (ROOT/'game/landmarks/banco_santander').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/banco_santander/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 5126101VP3152E (Paseo de Pereda 9)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
