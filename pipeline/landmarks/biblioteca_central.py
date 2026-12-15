"""Build the Biblioteca Central de Cantabria (antiguo Deposito de Tabaco de Tabacalera,
calle Ruiz de Alda 19) from Catastro 4218301VP3141G.

Eight parallel neomudejar naves (1910) running N-S, banded stone-and-brick walls,
gabled metal roofs, glazed courtyards between naves (the 2009 covered plaza) and a
corten + glass public entrance canopy on the north-west.
References: Red de Patrimonio Industrial de Cantabria, Ministerio de Cultura GIEC,
PNOA orthophoto. Building: 1910, rehab 2002-2007 (De la Torre / Moreno Feu / Urech).
"""
from __future__ import annotations
import json, math, os, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_27_10'
CHUNKS_TRIM = ['c_27_10']
REF = '4218301VP3141G'
ANCHOR = np.array([-1058.0, 843.0])          # world XZ anchor = complex centre
MATS = {
 'bandas':('b8a58e',.92,0,'bandas'),      # banded masonry texture (stone + brick courses)
 'ladrillo':('7a4c39',.92,0,'ladrillo'),  # pilasters / arches / window surrounds
 'tejado':('46525c',.6,.15,None),        # dark charcoal metal roof
 'glass':('26333a',.45,.35,None),
 'vidrio_patio':('3a4a50',.4,.3,None),
 'corten':('6b4632',.75,.12,None),
 'door':('1e2429',.6,.3,None),
 'stone':('cfc5ae',.92,0,None),
 'physics':('ffffff',1.0,0,None),
 'cubiertaplana':('b9bfc2',.7,.1,None),
 'verde':('1f5c46',.5,.3,None),
}
YEAVES = 5.6      # eaves height above base (real building is low: two levels)
YRIDGE = 9.0      # ridge height above base (shallow pitch, per photos)
NAVE_W = 12.5     # nave strip width
NAVE_GAP = 2.5    # courtyard gap between naves
N_NAVES = 8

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
 def sloped(self,m,poly,yfn,uvscale=.35,up=True):
  """Triangulated polygon with per-vertex y from yfn(x,z)."""
  for t in constrained_delaunay_triangles(poly).geoms:
   pts=[(x,yfn(x,z),z) for x,z in list(t.exterior.coords)[:3]]
   uv=[(p[0]*uvscale,p[2]*uvscale) for p in pts]
   self.face(m,pts,uv,normal=(0,1,0) if up else None)

def pngs():
 out={}
 # Banded masonry: alternating courses of light stone rubble and red brick,
 # the signature of the 1910 neomudejar tobacco depot.
 im=Image.new('RGB',(128,128),(184,164,142)); d=ImageDraw.Draw(im)
 import random; random.seed(11)
 # stone band 0..89 (1.7 m), brick band 90..127 (0.7 m): 128 px = 2.4 m
 for yy in range(0,90,18):
  d.line((0,yy,127,yy),fill=(150,130,112),width=2)
  off=(yy//18%2)*16
  for xx in range(-32,128,32): d.line((xx+off,yy,xx+off,yy+18),fill=(160,140,120),width=1)
 for _ in range(700):
  x=random.randint(0,127); y=random.randint(0,89); v=random.randint(-14,14)
  d.point((x,y),fill=(184+v,164+v,142+v))
 d.rectangle((0,90,127,127),fill=(122,72,52))
 for yy in (99,118): d.line((0,yy,127,yy),fill=(96,56,40),width=2)
 for i,xx in enumerate(range(-16,128,16)):
  off=(i%2)*0
 for yy in (90,99,118):
  off=((yy//9)%2)*8
  for xx in range(-16,128,16): d.line((xx+off,yy,xx+off,min(yy+9,127)),fill=(96,56,40),width=1)
 out['bandas']=im
 # Caravista brick (pilasters, arches): dark red-brown stretcher bond.
 im=Image.new('RGB',(256,256),(122,76,57)); d=ImageDraw.Draw(im)
 bh=8; bw=32
 for yy in range(0,256,bh):
  off=(yy//bh%2)*(bw//2)
  for xx in range(-bw,256,bw): d.line((xx+off,yy,xx+off,yy+bh),fill=(94,58,44),width=1)
  d.line((0,yy,255,yy),fill=(94,58,44),width=1)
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

def largest(geom):
 if geom.is_empty: return geom
 if geom.geom_type=='Polygon': return geom
 polys=[g for g in getattr(geom,'geoms',[]) if g.geom_type=='Polygon']
 return max(polys,key=lambda g:g.area) if polys else geom

def cad_parts():
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cxz=d['chunk_center_world_xz']
 b=next(b for b in d['buildings'] if b['ref_catastro']==REF)
 parts=[]
 for p in b['parts']:
  pid=p['part_id'].split('_')[-1]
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
 assert removed==0 or 100<removed<30000,removed
 print('Removed biblioteca extrusion faces:',removed)

def wall_with_bands(A,C,ring,y0,y1):
 """Exterior wall ring with banded texture (u along wall, v = height/2.4)."""
 for a,b in zip(ring,ring[1:]):
  a,b=np.array(a),np.array(b)
  if np.linalg.norm(b-a)<.05: continue
  n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
  pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
  u1=float(np.linalg.norm(b-a))/1.1
  uv_=[(0,y0/1.1),(u1,y0/1.1),(u1,y1/1.1),(0,y1/1.1)]
  A.face('bandas',pts,uv_,normal=n)
  C.face('physics',pts,normal=n)

def windows_row(A,axis_x,z_from,z_to,y0,face_sign):
 """Recessed dark windows with brick headers along an E-W-facing long facade."""
 step=4.5; z=z_from+2.6
 while z<z_to-1.6:
  A.face('glass',[(axis_x+face_sign*.06,y0,z-.7),(axis_x+face_sign*.06,y0,z+.7),
                  (axis_x+face_sign*.06,y0+1.7,z+.7),(axis_x+face_sign*.06,y0+1.7,z-.7)],
         normal=(face_sign,0,0))
  A.beam('ladrillo',(axis_x+face_sign*.10,y0+1.85,z-.9),(axis_x+face_sign*.10,y0+1.85,z+.9),.16,.28)
  z+=step

def build():
 """Rebuild in the building's own rotated frame. The real complex (PNOA ortho +
 Catastro ring) is rotated ~20 deg off the world axes, so the previous
 axis-aligned naves crossed the real walls and the roofs/window rows missed the
 facade. u runs along the long axis (north entrance end -> south end,
 0..~165 m), v across it (west edge -> east edge, 0..~69 m). Everything is
 generated in (u,v) local coords and rotated into world at the end.
 Roofscape per PNOA ortho: gabled west strip (ridge 9.0), wide flat covered
 plaza (8.2) with open patio cuts, big asymmetric east gable (ridge 11.0).
 Defects fixed vs v4: gable roofs split at the ridge so delaunay triangles can
 never flatten or invert them; all roof normals forced up; windows/pilasters
 anchored to the real wall line (shapely probes) so none float; entrance moved
 to the real north end between the two brick gable pavilions."""
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 big=[(pid,y0,h,poly) for pid,y0,h,poly in parts if h>1]
 base=min(y0 for _,y0,_,_ in big)
 shell_w=union_all([p for _,_,_,p in big]).buffer(0)

 # --- rotated local frame -------------------------------------------------
 import numpy.linalg as la
 nw=np.array([-1118.3-ANCHOR[0],777.5-ANCHOR[1]])   # NW corner, anchor-relative
 sc=np.array([-1062.8-ANCHOR[0],932.0-ANCHOR[1]])   # S corner of the west edge
 U=(sc-nw)/la.norm(sc-nw)          # long axis in world xz (points SSE)
 V=np.array([U[1],-U[0]])
 if V[0]<0: V=-V                   # across, west -> east
 O=nw
 def wl(p):
  r=np.asarray(p,float)-O; return (float(r@U),float(r@V))
 ring_w=list(orient(shell_w,sign=1.).exterior.coords)
 shell=Polygon([wl(p) for p in ring_w]).buffer(0)
 u0,v0,u1,v1=shell.bounds
 L=u1; W=v1
 YE=6.0; YRW=9.0; YRE=11.0; YF=8.2

 # --- exterior walls from the real outline (skip entrance glass zone) -----
 ENT0,ENT1=24.0,46.0              # vestibule span in v on the north face
 ring_l=list(orient(shell,sign=1.).exterior.coords)
 def skip_seg(a,b):
  mu=(a[0]+b[0])/2; mv=(a[1]+b[1])/2
  return mu<1.5 and ENT0-0.5<mv<ENT1+0.5     # entrance recess: glass, not wall
 for a,b in zip(ring_l,ring_l[1:]):
  Lseg=math.hypot(b[0]-a[0],b[1]-a[1])
  if Lseg<.05: continue
  n=max(1,int(Lseg/2.0))                     # subdivide so a long edge can keep
  pts=[(a[0]+(b[0]-a[0])*k/n,a[1]+(b[1]-a[1])*k/n) for k in range(n+1)]  # its ends
  for p,q in zip(pts,pts[1:]):
   if skip_seg(p,q): continue
   wall_with_bands(A,C,[p,q],base,base+YE)
 for a,b in zip(ring_l,ring_l[1:]):
  if math.hypot(b[0]-a[0],b[1]-a[1])<.05: continue
  A.beam('stone',(a[0],base+YE+.06,a[1]),(b[0],base+YE+.06,b[1]),.3,.22)

 # --- roof zones across the width -----------------------------------------
 W1=12.0          # west gabled strip
 F1=42.0          # central covered plaza end
 VR=52.0          # east gable ridge v
 west=shell.intersection(rect(-2,-2,L+2,W1))
 flat=shell.intersection(rect(-2,W1,L+2,F1))
 east=shell.intersection(rect(-2,F1,L+2,W+2))

 def gable_roof(poly,vlo,vhi,vridge,ye,yhi):
  """Two sloped planes meeting at v=vridge, split at the ridge so delaunay
  triangles never cross it (that flattened/inverted the old roofs)."""
  if poly.is_empty: return
  A.sloped('tejado',poly.intersection(rect(-2,vlo-.01,L+2,vridge)),
           lambda u,v,vl=vlo,vr=vridge: base+ye+(yhi-ye)*(v-vl)/(vr-vl))
  A.sloped('tejado',poly.intersection(rect(-2,vridge,L+2,vhi+.01)),
           lambda u,v,vr=vridge,vh=vhi: base+yhi-(yhi-ye)*(v-vr)/(vh-vr))
  ub=poly.bounds
  A.beam('tejado',(ub[0]+1.5,base+yhi+.08,vridge),(ub[2]-1.5,base+yhi+.08,vridge),.34,.24)
  for ue,gn in ((ub[0],(-1,0,0)),(ub[2],(1,0,0))):
   if ue<-1 or ue>L+1: continue
   A.face('ladrillo',[(ue,base+ye,vlo),(ue,base+ye,vhi),(ue,base+yhi,vridge)],normal=gn)
   A.box('ladrillo',(ue,base+yhi+.25,vridge),(.5,.5,1.1))
   A.box('ladrillo',(ue,base+yhi+.65,vridge),(.4,.4,.6))

 gable_roof(west,0.0,W1,W1/2,YE,YRW)
 gable_roof(east,F1,W,VR,YE,YRE)

 # --- central covered plaza: flat roof with open patio cuts ---------------
 patios=[(18,14,36,25),(18,27,34,39),
         (52,13.5,60,17),(52,19.5,60,23),(52,25.5,60,29),
         (88,20,102,34),(125,16,142,30)]
 flatr=flat
 for px0,pz0,px1,pz1 in patios:
  flatr=flatr.difference(rect(px0,pz0,px1,pz1))
 if not flatr.is_empty:
  for g in getattr(flatr,'geoms',[flatr]):
   if g.geom_type=='Polygon' and g.area>1:
    A.polygon('cubiertaplana',g,base+YF,uvscale=.25)
 for px0,pz0,px1,pz1 in patios:
  pit=rect(px0,pz0,px1,pz1).intersection(shell)
  if pit.is_empty: continue
  for g in getattr(pit,'geoms',[pit]):
   if g.geom_type!='Polygon': continue
   A.polygon('stone',g,base+.12,uvscale=.4)
   wall_with_bands(A,C,list(orient(g,sign=-1.).exterior.coords),base,base+YF)

 # ridge skylight boxes (seen on the real roofs)
 for uu in (30,60,90,120):
  A.box('glass',(uu,base+YRW+.35,W1/2),(6.0,.7,2.2))
  A.box('glass',(uu,base+YRE+.35,VR),(7.0,.7,2.6))

 # --- windows + pilasters anchored to the real wall line -------------------
 import shapely.geometry as _sg
 prepare(shell)
 def wall_at(u,side):
  po=(u,-0.45) if side<0 else (u,W+0.45)
  pi=(u,0.55) if side<0 else (u,W-0.55)
  return (not shell.contains(_sg.Point(*po))) and shell.contains(_sg.Point(*pi))
 for side in (-1,1):
  vw=-0.02 if side<0 else W+0.02
  u=5.0
  while u<L-3.0:
   if wall_at(u,side):
    for wy,wh in ((1.9,1.5),(3.9,1.2)):
     A.box('ladrillo',(u,base+wy+wh/2,vw+side*.03),(1.7,wh+.35,.16))
     A.box('glass',(u,base+wy+wh/2,vw+side*.09),(1.35,wh,.12))
   u+=4.5
  u=7.25
  while u<L-2.0:
   if wall_at(u,side):
    A.box('ladrillo',(u,base+YE/2,vw+side*.10),(.75,YE,.22))
   u+=4.5

 # --- north end: brick gable pavilions + corten entrance (2009 rehab) ------
 def arch(vc,uf,y0,y1,r):
  n=(-1,0,0)
  A.face('glass',[(uf,y0,vc-r),(uf,y0,vc+r),(uf,y1,vc+r),(uf,y1,vc-r)],normal=n)
  seg=8
  for k in range(seg):
   a0=math.pi*k/seg; a1=math.pi*(k+1)/seg
   p0=(uf,y1+r*math.sin(a0),vc-r*math.cos(a0))
   p1=(uf,y1+r*math.sin(a1),vc-r*math.cos(a1))
   A.face('glass',[(uf,y1,vc),p0,p1],normal=n)
   q0=(uf+.06,y1+(r+.35)*math.sin(a0),vc-(r+.35)*math.cos(a0))
   q1=(uf+.06,y1+(r+.35)*math.sin(a1),vc-(r+.35)*math.cos(a1))
   A.face('ladrillo',[p0,q0,q1,p1],normal=n)
 arch(6.0,-.06,base+2.2,base+4.6,1.5)
 arch(56.0,-.06,base+2.2,base+4.8,1.9)
 for vc in (6.0,56.0):
  for dv in (-3.2,3.2):
   A.box('ladrillo',(-.03,base+2.9,vc+dv),(.16,1.3,1.1))
   A.box('glass',(-.09,base+2.9,vc+dv),(.12,1.0,.8))
 # vestibule: green-framed glass between the pavilions, two levels + fascia
 A.box('glass',(.15,base+3.7,(ENT0+ENT1)/2),(.3,7.4,ENT1-ENT0))
 for vv in [ENT0+k*2.75 for k in range(9)]:
  A.box('verde',(.0,base+3.7,vv),(.34,7.4,.18))
 A.box('verde',(.0,base+2.6,(ENT0+ENT1)/2),(.34,.18,ENT1-ENT0))
 A.box('verde',(.0,base+5.2,(ENT0+ENT1)/2),(.34,.18,ENT1-ENT0))
 A.box('corten',(.02,base+7.75,(ENT0+ENT1)/2),(.35,.7,ENT1-ENT0+4))
 A.face('door',[(-.18,base,33.4),(-.18,base,36.6),(-.18,base+3.0,36.6),(-.18,base+3.0,33.4)],normal=(-1,0,0))
 # corten porch canopy: flat slab + upturned front lip, two columns
 A.box('corten',(-3.4,base+4.9,(ENT0+ENT1)/2-1),(6.8,.3,ENT1-ENT0+8))
 A.box('corten',(-3.4,base+5.22,(ENT0+ENT1)/2-1),(7.2,.22,ENT1-ENT0+8.4))
 A.face('corten',[(-6.8,base+4.95,ENT0-5),(-6.8,base+4.95,ENT1+3),(-8.1,base+5.8,ENT1+3),(-8.1,base+5.8,ENT0-5)],normal=(0,1,0))
 for cv in (ENT0+1.0,ENT1-1.0):
  A.box('corten',(-5.8,base+2.45,cv),(.55,4.9,.55))
 # corten fence wings flanking the forecourt
 for sgn in (-1,1):
  fv=(ENT0-6.5) if sgn<0 else (ENT1+6.5)
  A.box('corten',(-3.0,base+1.15,fv),(6.0,2.3,.25))

 # --- collision: one block per roof zone ------------------------------------
 C.box('physics',(L/2,base+YF/2,W/2),(L,YF,W))
 C.box('physics',(L/2,base+(YE+YRW)/2-.5,W1/2),(L,YRW-YE+1,W1))
 C.box('physics',(L/2,base+(YE+YRE)/2-.5,(F1+W)/2),(L,YRE-YE+1,W-F1))

 # --- rotate everything into the world frame --------------------------------
 def rot_mesh(M):
  # (U,V) is a reflection (det -1), so positions map correctly but every
  # triangle's winding mirrors: reverse each triple after transforming or all
  # faces point the wrong way (this was the 'polygons al reves' defect).
  for m in list(M.b):
   t=[(p[0]*U[0]+p[2]*V[0]+O[0], p[1], p[0]*U[1]+p[2]*V[1]+O[1],
       p[3]*U[0]+p[5]*V[0], p[4], p[3]*U[1]+p[5]*V[1], p[6], p[7])
      for p in M.b[m]]
   M.b[m]=[v for k in range(0,len(t),3) for v in (t[k],t[k+2],t[k+1])]
 rot_mesh(A); rot_mesh(C)
 return A,C,shell_w

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/centro/biblioteca_central'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/biblioteca_central","nombre":"Biblioteca Central de Cantabria (antiguo Depósito de Tabaco)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"biblioteca_central","asset_id":"biblioteca_central","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"biblioteca_central_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['biblioteca_central']='assets/biblioteca/local/centro/biblioteca_central/modelos/biblioteca_central.glb'
 m['biblioteca_central_colision']='assets/biblioteca/local/centro/biblioteca_central/modelos/biblioteca_central_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/biblioteca_central' not in zi['zonas']: zi['zonas'].append('centro/biblioteca_central')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('biblioteca_central zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/biblioteca_central/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'biblioteca_central.glb',A,imgs,'gta_santander: Biblioteca Central de Cantabria (antiguo Depósito de Tabaco)')
 glb(outdir/'biblioteca_central_colision.glb',C,imgs,'gta_santander: Biblioteca Central (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/biblioteca_central').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/biblioteca_central/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 4218301VP3141G (Biblioteca Central de Cantabria / antiguo Depósito de Tabaco de Tabacalera, calle Ruiz de Alda 19)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
