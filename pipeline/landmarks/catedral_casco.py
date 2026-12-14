"""Build the Catedral de la Asuncion (casco viejo) + Plaza Porticada dressing.

Run at any path: python pipeline/landmarks/catedral_casco.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Base: Catastro 4825003VP3142F masses (19 parts). Real design from reference photos:
fortress-gothic cream ashlar, crenellated parapets, monumental east front with three
pointed portal arches on a podium with stairs, octagonal belfry + slate spire on the
north-west tower, a three-bell espadana on the front's south end, gabled slate roofs.
Plaza Porticada (Plaza de Pedro Velarde): porticoed square, round-arch colonnade.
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
REF = '4825003VP3142F'
ALL_PARTS = None
ANCHOR = np.array([-498.0, 150.0])          # world XZ anchor = cathedral block centre
PLAZA = np.array([-448.0, -56.0])           # Plaza Porticada POI (world XZ)
MATS = {
 'facade':('e9dfc2',.9,0,'sillar'), 'liso':('e9dfc2',.9,0,'sillar_liso'),
 'white':('f2efe6',.88,0,None),
 'slate':('c9ced4',.85,.04,'pizarra'), 'glass':('2e3a3d',.5,.3,None),
 'door':('4a3b2c',.8,.05,None), 'hierro':('23262b',.7,.4,None),
 'stone':('cfc5ae',.92,0,'stone'),
 'physics':('ffffff',1.0,0,None),
}
CHURCH_PLAIN = {'part1','part2'}  # windowless ashlar on the main bodies
TALL_H = 7.5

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
 # Same ashlar, no window: gothic church walls.
 im=Image.new('RGB',(256,256),(230,221,192)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(199,190,158),width=2)
  d.line((0,yy,255,yy),fill=(199,190,158),width=2)
 out['sillar_liso']=im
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

def trim_merged_buildings(shell_local, extra_world=None):
 from shapely import affinity
 cc=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 shell=shell_local if extra_world is None else union_all([shell_local, affinity.translate(extra_world,xoff=-float(ANCHOR[0]),yoff=-float(ANCHOR[1]))])
 shell_chunk=affinity.translate(shell,xoff=float(ANCHOR[0]-cc[0]),yoff=float(ANCHOR[1]-cc[1]))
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
 assert removed==0 or 20<removed<9000,removed  # 0 = chunk already trimmed (idempotent rebuild)
 print('Removed catedral extrusion faces:',removed)

def arch_ring(A,C,cx,half_w,ybase,nrm,depth=.9,mat='stone'):
 # Semicircular arch ring in the plane perpendicular to nrm.
 nrm=norm(nrm); u=norm(np.cross((0,1,0),nrm))
 seg=12; prev=None
 for i in range(seg+1):
  th=math.pi*i/seg
  pt=(cx[0]+u[0]*half_w*math.cos(th), ybase+half_w*math.sin(th), cx[2]+u[2]*half_w*math.cos(th))
  if prev: A.beam(mat,prev,pt,.8,depth)
  prev=pt

def build():
 from shapely.geometry import Point as _Pt
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 byid={pid:(y0,h,p) for pid,y0,h,p in parts}
 # Walls: windowed kit ashlar on low annexes, plain ashlar on the church bodies.
 for pid,y0,h,poly in parts:
  y1=y0+h; mat='liso' if (pid in CHURCH_PLAIN or h>=TALL_H) else 'facade'
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   uv=[(a[0]/3.2,y0/3.2),(b[0]/3.2,y0/3.2),(b[0]/3.2,y1/3.2),(a[0]/3.2,y1/3.2)]
   A.face(mat,pts,uv,normal=n)
   C.face('physics',pts,normal=n)
 # Flat caps on low parts; crenellated parapets on the tall east band + tower.
 for pid,y0,h,poly in parts:
  y1=y0+h
  if pid!='part2':
   A.polygon('slate',poly,y1-.05)
  ring=list(orient(poly,sign=1.).exterior.coords)
  if h>=TALL_H or pid=='part1':
   for a,b in zip(ring,ring[1:]):
    L=math.hypot(b[0]-a[0],b[1]-a[1])
    if L<.05: continue
    dx,dz=(b[0]-a[0])/L,(b[1]-a[1])/L
    d=.6
    while d<L-.4:
     A.box('liso',(a[0]+dx*d,y1+.55,a[1]+dz*d),(.95,.9,.5),dy=math.atan2(dz,dx))
     d+=1.9
 # Gabled slate roof over the nave body (part2), ridge E-W.
 y0,h,p2=byid['part2']; top=y0+h
 bx=p2.bounds; x0,x1=bx[0],bx[2]; z0,z1=bx[1],bx[3]; zr=(z0+z1)/2; ry=top+3.6
 A.face('slate',[(x0,top,z1),(x1,top,z1),(x1,ry,zr),(x0,ry,zr)])
 A.face('slate',[(x0,ry,zr),(x1,ry,zr),(x1,top,z0),(x0,top,z0)])
 A.beam('stone',(x0,ry+.1,zr),(x1,ry+.1,zr),.4,.3)
 # West gable end walls (triangle caps) for part2 roofline.
 for xx,sgn in ((x0,-1),(x1,1)):
  A.face('liso',[(xx,top,z0),(xx,top,z1),(xx,ry,zr)],normal=(sgn,0,0))
 # Lancet windows on the nave south flank (z = z1) and north flank. The south
 # flank hosts the monumental porch, so its lancets skip the porch bay.
 PORCH_X0,PORCH_X1=-23.0,15.0
 for zz,nz in ((z1+.08,1),(z0-.08,-1)):
  x=x0+5
  while x<x1-4:
   if zz>0 and PORCH_X0-1.0<x<PORCH_X1+1.0:
    x+=6.0; continue
   A.box('glass',(x,top-2.6,zz),(1.0,3.6,.18))
   A.beam('white',(x-.7,top-4.4,zz),(x-.7,top-.9,zz),.22)
   A.beam('white',(x+.7,top-4.4,zz),(x+.7,top-.9,zz),.22)
   A.beam('white',(x-.7,top-.9,zz),(x,top-.35,zz),.22)
   A.beam('white',(x+.7,top-.9,zz),(x,top-.35,zz),.22)
   x+=6.0
 # Buttresses on the south flank, flanking the monumental porch.
 x=x0+2.5
 while x<x1-2:
  if PORCH_X0-1.5<x<PORCH_X1+1.5:
   x+=6.0; continue
  A.box('liso',(x,(9.7+top)/2,z1+.8),(1.1,top-9.7,1.7))
  A.box('liso',(x,top+.3,z1+.55),(1.1,.7,1.2))
  C.box('physics',(x,(9.7+top)/2,z1+.8),(1.1,top-9.7,1.7))
  x+=6.0
 # Tower (part1): square bell stage with stacked openings, pyramid cap, cross (per ref photo).
 y0,h,p1=byid['part1']; tt=y0+h; b=p1.bounds
 tcx,tcz=(b[0]+b[2])/2,(b[1]+b[3])/2; tw=(b[2]-b[0])/2
 A.box('liso',(tcx,tt+3.0,tcz),(tw*2+.6,6.0,tw*2+.6))
 C.box('physics',(tcx,tt+3.0,tcz),(tw*2+.6,6.0,tw*2+.6))
 for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
  for k in (-2.2,0.,2.2):
   px=tcx+dx*(tw+.31)-dz*k; pz=tcz+dz*(tw+.31)+dx*k
   A.box('glass',(px,tt+2.1,pz),(.18 if dx else 1.0,2.4,1.0 if dx else .18))
  for k in (-1.2,1.2):
   px=tcx+dx*(tw+.31)-dz*k; pz=tcz+dz*(tw+.31)+dx*k
   A.box('glass',(px,tt+4.9,pz),(.18 if dx else .9,1.8,.9 if dx else .18))
 A.box('stone',(tcx,tt+6.15,tcz),(tw*2+1.2,.5,tw*2+1.2))
 A.lathe('slate',(tcx,tt+6.4,tcz),tw+.9,3.0,[(0,1.),(1.,.03)],n=4)
 A.beam('hierro',(tcx,tt+9.4,tcz),(tcx,tt+11.2,tcz),.1)
 A.beam('hierro',(tcx-.6,tt+10.4,tcz),(tcx+.6,tt+10.4,tcz),.1)
 # Crossing drum: octagonal white linterna + slate dome rising through the nave roof.
 y0p2,hp2,_=byid['part2']; dby=y0p2+hp2
 dcx,dcz=-490.0-ANCHOR[0],164.0-ANCHOR[1]
 A.cylinder('white',(dcx,dby,dcz),4.3,4.4,n=8)
 C.cylinder('physics',(dcx,dby,dcz),4.3,4.4,n=8)
 for dx,dz in ((1,0),(-1,0),(0,1),(0,-1)):
  A.box('glass',(dcx+dx*4.15,dby+2.2,dcz+dz*4.15),(.2 if dx else 1.1,2.2,1.1 if dx else .2))
 A.lathe('slate',(dcx,dby+4.4,dcz),4.5,2.8,[(0,1.),(.6,.72),(1.,.04)],n=8)
 A.beam('hierro',(dcx,dby+7.2,dcz),(dcx,dby+8.8,dcz),.08)
 # South front (z = z1 of the nave, facing Somorrostro and the atrio): monumental
 # podium + stairs up to the church floor, porch with three round arches, per the
 # reference photos (the earlier build misplaced this front on the east end).
 py=y0p2  # church floor level = nave part base
 ybase=4.2; POD_H=py-ybase
 fz=z1; fxc=(PORCH_X0+PORCH_X1)/2; fw=PORCH_X1-PORCH_X0
 A.box('stone',(fxc,ybase+POD_H/2-.05,fz+3.5),(fw+4.0,POD_H,7.0))
 C.box('physics',(fxc,ybase+POD_H/2-.05,fz+3.5),(fw+4.0,POD_H,7.0))
 for i in range(8):
  sz=fz+7.0+i*.9; sh=POD_H-i*POD_H/8
  A.box('stone',(fxc,ybase+sh/2-.05,sz),(12.0,sh,0.9))
  C.box('physics',(fxc,ybase+sh/2-.05,sz),(12.0,max(.1,sh),0.9))
 # Porch: 4 piers, 3 round arches, flat porch roof, recessed doors.
 for dx in (-13.5,-4.5,4.5,13.5):
  A.box('liso',(fxc+dx,py+3.0,fz+1.6),(1.4,6.0,1.4)); C.box('physics',(fxc+dx,py+3.0,fz+1.6),(1.4,6.0,1.4))
 for dx in (-9.,0.,9.):
  arch_ring(A,C,(fxc+dx,py+2.6,fz+1.6),3.4,py+2.6,(0,0,1))
  A.box('door',(fxc+dx,py+2.5,fz+.15),(3.4,5.0,.3))
 A.box('liso',(fxc,py+5.35,fz+1.0),(30.0,1.75,0.8))
 A.box('stone',(fxc,py+0.12,fz+1.4),(30.0,.3,4.6))
 A.box('stone',(fxc,py+6.35,fz+1.4),(30.0,.5,4.6))
 C.box('physics',(fxc,py+6.35,fz+1.4),(30.0,.5,4.6))
 shell=union_all([p for _,_,_,p in parts]).buffer(1.2)
 podium=rect(PORCH_X0-2.0,fz-1.0,PORCH_X1+2.0,fz+15.5)
 shell=union_all([shell,podium]).buffer(0)
 return A,C,shell

def plaza_porticada():
 # Porticoed square at PLAZA: round-arch colonnade ring + repave. Returns meshes + world shell.
 A=Mesh(); C=Mesh()
 cx,cz=float(PLAZA[0]-ANCHOR[0]),float(PLAZA[1]-ANCHOR[1])  # cathedral-local frame (unused for zone 2)
 return A,C,None

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/centro/catedral'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/catedral","nombre":"Catedral de la Asuncion y casco viejo","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"catedral_casco","asset_id":"catedral_casco","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"catedral_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['catedral_casco']='assets/biblioteca/local/centro/catedral/modelos/catedral_casco.glb'
 m['catedral_colision']='assets/biblioteca/local/centro/catedral/modelos/catedral_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/catedral' not in zi['zonas']: zi['zonas'].append('centro/catedral')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('catedral zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/catedral/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'catedral_casco.glb',A,imgs,'gta_santander: Catedral de la Asuncion (Santander)')
 glb(outdir/'catedral_colision.glb',C,imgs,'gta_santander: Catedral (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/catedral_casco').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/catedral_casco/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 4825003VP3142F (Catedral de la Asuncion)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
