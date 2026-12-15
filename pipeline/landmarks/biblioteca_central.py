"""Build the Biblioteca Central de Cantabria (antiguo Deposito de Tabaco de Tabacalera,
calle Ruiz de Alda 19) from Catastro 4218301VP3141G.

Neomudejar masonry around open courts, zinc roofs with transverse end ranges, the raised
covered plaza, and the recessed west entrance on Calle de Juan de Santander
(formerly Ruiz de Alda). Plan and roof traces are based on Catastro and PNOA;
the entrance profile and materials follow photographs from the Red de
Patrimonio Industrial de Cantabria.
"""
from __future__ import annotations
import json, math, os, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_27_10'
CHUNKS_TRIM = ['c_27_10']
REF = '4218301VP3141G'
ANCHOR = np.array([-1058.0, 843.0])          # world XZ anchor = complex centre
MATS = {
 'bandas':('ffffff',.92,0,'bandas'),      # banded masonry texture (stone + brick courses)
 'ladrillo':('f6c2a6',.92,0,'ladrillo'),  # pilasters / arches / window surrounds
 'tejado':('687481',.78,.12,None),        # dark charcoal metal roof
 'glass':('26333a',.45,.35,None),
 'vidrio_patio':('3a4a50',.4,.3,None),
 'corten':('8a4e32',.82,.12,None),
 'rotulo':('ffffff',.8,0,'rotulo'),
 'pavimento':('9e9384',.94,0,None),
 'door':('1e2429',.6,.3,None),
 'stone':('cfc5ae',.92,0,None),
 'physics':('ffffff',1.0,0,None),
 'cubiertaplana':('766258',.76,.1,None),
 'verde':('1f5c46',.5,.3,None),
 'vidrio':('48735f',.35,.25,None),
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
  q=[pt(-1,-1,-1),pt(1,-1,-1),pt(1,-1,1),pt(-1,-1,1),pt(-1,1,-1),pt(1,1,-1),pt(1,1,1),pt(-1,1,1)]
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
   n=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0]))
   self.face(m,pts,uv,normal=n if not up or n[1]>=0 else -n)

def pngs():
 out={}
 # Rubble limestone with thin horizontal brick courses, from the south photo.
 im=Image.new('RGB',(160,132),(196,186,172)); d=ImageDraw.Draw(im)
 import random; random.seed(11)
 for row,y in enumerate(range(-12,114,20)):
  x=-16*(row%2)
  while x<160:
   w=random.randint(10,30); m=random.randint(-18,17)
   d.polygon([(x+1,y+3),(x+w-3,y+1),(x+w-1,y+8),(x+w-3,y+18),(x+3,y+19),(x,y+12)],fill=(183+m,176+m,162+m))
   x+=w
 d.rectangle((0,112,159,131),fill=(153,87,64))
 for y in (119,126):
  d.line((0,y,159,y),fill=(134,87,66),width=1)
  for x in range(-20,160,21):
   k=x+(y%2)*10; d.line((k,y,k,y+5),fill=(136,90,70),width=1)
 out['bandas']=im
 # Caravista brick (pilasters, arches): dark red-brown stretcher bond.
 im=Image.new('RGB',(256,256),(167,95,67)); d=ImageDraw.Draw(im)
 bh=8; bw=32
 for yy in range(0,256,bh):
  off=(yy//bh%2)*(bw//2)
  for xx in range(-bw,256,bw): d.line((xx+off,yy,xx+off,yy+bh),fill=(94,58,44),width=1)
  d.line((0,yy,255,yy),fill=(94,58,44),width=1)
 for yy in range(0,256,bh):
  off=(yy//bh%2)*(bw//2)
  for xx in range(-bw,256,bw):
   v=random.randint(-9,9)
   d.rectangle((xx+off+1,yy+1,xx+off+bw-1,yy+bh-1),fill=(167+v,95+v,67+v))
 out['ladrillo']=im
 im=Image.new('RGB',(768,80),(50,43,43))
 ImageDraw.Draw(im).text((384,39),'Los Arenales',font=ImageFont.load_default(size=57),fill=(221,218,214),anchor='mm')
 out['rotulo']=im
 return out

def glb(path,mesh,images,label,materials=None,*,filter_collapsed=False):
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
  # Do not export coincident caps where two same-material closed parts meet.
  # Keep one copy of same-facing triangles; opposite-facing pairs are internal.
  tri=np.round(np.asarray(entries,dtype=np.float32),5).reshape(-1,3,8)
  if filter_collapsed:
   # One facade can contain very short cadastral edges. Rounding may collapse them.
   edge0=tri[:,1,:3].astype(float)-tri[:,0,:3]
   edge1=tri[:,2,:3].astype(float)-tri[:,0,:3]
   tri=tri[np.linalg.norm(np.cross(edge0,edge1),axis=1)>1e-8]
  groups={}
  for t in tri:
   key=tuple(sorted(map(tuple,t[:,:3])))
   normal=t[0,3:6]
   candidates=groups.setdefault(key,[])
   if not any(np.dot(normal,c[0,3:6])>.999 for c in candidates): candidates.append(t)
  tri=[item for candidates in groups.values() for item in candidates
       if not any(np.dot(item[0,3:6],other[0,3:6])<-.999 for other in candidates)]
  if not tri: continue
  entries=np.asarray(tri).reshape(-1,8)
  c,r,m,tex=(MATS if materials is None else materials)[name]; attrs={'baseColorFactor':rgb(c),'metallicFactor':m,'roughnessFactor':r}
  if tex:
   if tex not in imap:
    f=io.BytesIO();images[tex].save(f,format='PNG',optimize=True)
    g.setdefault('images',[]).append({'bufferView':view(f.getvalue()),'mimeType':'image/png','name':tex})
    g.setdefault('textures',[]).append({'source':len(g['images'])-1});imap[tex]=len(g['textures'])-1
   attrs['baseColorTexture']={'index':imap[tex]}
  mat={'name':name,'pbrMetallicRoughness':attrs,'doubleSided':False}
  if tex and images[tex].mode=='RGBA':
   mat.update(alphaMode='MASK',alphaCutoff=.45)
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
 """Build in the rectified parcel frame, then map into game coordinates.
 u runs from the northern short end to the southern short end. v runs
 from the west entrance street across to the east side.
 """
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
 # Layout traced in the rotated UTM frame from the PNOA image. The west and
 # east recesses are in the middle of the long elevations, not at a testero.
 L,W=164.2,69.45
 N,S=76.6,87.6
 VW,VE=15.98,53.45
 EY=7.35
 shell=Polygon([(0,0),(N,0),(N,VW),(S,VW),(S,0),(L,0),(L,W),(S,W),(S,VE),(N,VE),(N,W),(0,W)])
 shell=orient(shell,sign=1.)
 def polys(g):
  if g.geom_type=='Polygon' and g.area>1e-6: yield g
  elif hasattr(g,'geoms'):
   for p in g.geoms: yield from polys(p)
 def upright(m,a,b,y0,y1a,y1b=None):
  # Exterior to the right of a positively oriented ring.
  if y1b is None: y1b=y1a
  n=(b[1]-a[1],0,a[0]-b[0]); d=math.dist(a,b)
  p=[(a[0],base+y0,a[1]),(b[0],base+y0,b[1]),(b[0],base+y1b,b[1]),(a[0],base+y1a,a[1])]
  A.face(m,p,[(0,y0/1.1),(d/1.35,y0/1.1),(d/1.35,y1b/1.1),(0,y1a/1.1)],normal=n)
  C.face('physics',p,normal=n)
 def lerp(a,b,t): return a+(b-a)*t
 # Main naves run lengthwise. Each short end has its own full-width
 # transverse nave and gabled returns on the long walls (Ministry elevation).
 END=16.2; K=END/2; RIDGE=4.65
 zones=[(0,17.,8.0,4.42),(17.,31.5,24.8,3.8),(31.5,44.,34.,3.82),(44.,54.2,52.4,3.75),(54.2,W,60.1,4.42)]
 def roof_y(u,v):
  end=max(0.,0. if END<u<L-END else
          min(u,END-u) if u<=END else min(L-u,u-(L-END))) * RIDGE/K
  if u<=K or u>=L-K: return EY+end
  for l,r,k,h in zones:
   if l-1e-6<=v<=r+1e-6:
    pitch=h*((v-l)/(k-l) if v<=k else (r-v)/(r-k))
    edge=.85*min(u,L-u)
    return EY+min(max(pitch,end),edge)
  return EY+end
 def clip(g,a,b,c):
  # Keep the half-plane a*u+b*v+c >= 0, intersected with a bounding square.
  p=[(-10,-10),(L+10,-10),(L+10,W+10),(-10,W+10)]; out=[]
  for q,r in zip(p,p[1:]+p[:1]):
   x=a*q[0]+b*q[1]+c; z=a*r[0]+b*r[1]+c
   if x>=-1e-9: out.append(q)
   if (x<0<z) or (z<0<x): out.append(tuple(lerp(q[i],r[i],x/(x-z)) for i in (0,1)))
  return g.intersection(Polygon(out)) if len(out)>=3 else Polygon()
 # Trace the distinct open courts and raised plaza roof from the rectified ortho.
 courts=[(17.4,16.1,44.5,25.7),(17.4,43.0,44.5,52.7),(53.4,43.,67.2,52.8),(99.8,43.,117.6,52.8),(128.,16.2,150.3,25.8)]
 court=union_all([rect(*p) for p in courts]);
 # Three separate shallow curved additions, visible edge-on in the
 # Ministry aerial. Use the ortho for plan and the elevations for height order.
 spans=[(51.8,15.0,128.,27.2,11.8,.7),(68.4,22.8,100.,54.9,13.1,1.25),(118.,27.2,151.5,54.2,11.45,.78)]
 additions=[rect(a,b,c,d).intersection(shell).difference(court) for a,b,c,d,_,_ in spans]
 roof_plan=shell.difference(union_all(additions+[court]))
 # Across the end naves, choose whichever gable plane is above the other
 # where the longitudinal roofs join it. Their intersection is an exact valley.
 uplanes=[(0.,K,RIDGE/K,0.),(K,END,-RIDGE/K,2*RIDGE),(END,L-END,0.,0.),(L-END,L-K,RIDGE/K,-(L-END)*RIDGE/K),(L-K,L,-RIDGE/K,L*RIDGE/K)]
 for l,r,k,h in zones:
  for v0,v1,b,c in ((l,k,h/(k-l),-l*h/(k-l)),(k,r,-h/(r-k),r*h/(r-k))):
   for u0,u1,a,end_c in uplanes:
    tile_plan=roof_plan.intersection(rect(u0,v0,u1,v1))
    choices=(((a,0.,end_c),(0.,0.,0.)),) if u1<=K or u0>=L-K else (((a,0.,end_c),(0.,b,c)),((0.,b,c),(a,0.,end_c)))
    for top,other in choices:
     at,bt,ct=top; ao,bo,co=other
     p=clip(tile_plan,at-ao,bt-bo,ct-co)
     for aj,bj,cj in [top,(.85,0.,0.),(-.85,0.,.85*L)]:
      q=p
      for am,bm,cm in (top,(.85,0.,0.),(-.85,0.,.85*L)):
       if (am,bm,cm)!=(aj,bj,cj): q=clip(q,am-aj,bm-bj,cm-cj)
      for pp in polys(q):
       def pitch(u,v): return base+EY+aj*u+bj*v+cj
       A.sloped('tejado',pp,pitch); C.sloped('physics',pp,pitch)
 YF=12.00
 for idx in (0,1,2):
  u0,v0,u1,v1,y,h=spans[idx]
  area=additions[idx].difference(additions[1]) if idx!=1 else additions[idx]
  def curved(v):
   t=max(0.,min(1.,(v-v0)/(v1-v0))); return y+4.*h*t*(1-t)
  prev=v0
  for nxt in np.linspace(v0,v1,22)[1:]:
   for pp in polys(area.intersection(rect(u0,prev,u1,nxt))):
    A.sloped('cubiertaplana',pp,lambda u,v:base+curved(v)); C.sloped('physics',pp,lambda u,v:base+curved(v))
   prev=nxt
  for pp in polys(area):
   pp=orient(pp,sign=1.)
   for p,q in zip(pp.exterior.coords,list(pp.exterior.coords)[1:]):
    if abs(p[1]-VW)<.01 and abs(q[1]-VW)<.01: continue
    steps=max(1,math.ceil(math.dist(p,q)/1.58))
    for i in range(steps):
     a=tuple(lerp(x,z,i/steps) for x,z in zip(p,q)); b=tuple(lerp(x,z,(i+1)/steps) for x,z in zip(p,q))
     ya,yb=curved(a[1]),curved(b[1]); upright(('vidrio','vidrio_patio','vidrio')[i%3],a,b,EY-.02,ya,yb)
     A.beam('verde',(a[0],base+EY,a[1]),(a[0],base+ya,a[1]),.09,.09)
     A.beam('corten',(a[0],base+ya-.07,a[1]),(b[0],base+yb-.07,b[1]),.20,.18)
 # Low continuous south clerestory, visible along the ridge in the oblique.
 for pa,pb in ((EY+3.40,EY+5.47),):
  a,b,c,d=L-10.9,L-7.55,15.3,56.4
  A.box('vidrio_patio',((a+b)/2,base+(pa+pb)/2,(c+d)/2),(b-a,pb-pa,d-c))
  A.box('tejado',((a+b)/2,base+pb,(c+d)/2),(b-a+.4,.21,d-c+.44))
  C.box('physics',((a+b)/2,base+(pa+pb)/2,(c+d)/2),(b-a,pb-pa,d-c))
 for pp in polys(court):
  pp=orient(pp,sign=-1.)
  A.polygon('stone',pp,base+.06)
  for p,q in zip(pp.exterior.coords,list(pp.exterior.coords)[1:]):
   cuts=max(1,math.ceil(math.dist(p,q)/1.0))
   for i in range(cuts):
    a=tuple(lerp(x,z,i/cuts) for x,z in zip(p,q)); b=tuple(lerp(x,z,(i+1)/cuts) for x,z in zip(p,q))
    upright('bandas',a,b,0,roof_y(*a),roof_y(*b))
 # Historic walls; skip only the actual west recess back where the glazing is.
 for p,q in zip(shell.exterior.coords,list(shell.exterior.coords)[1:]):
  if abs(p[1]-VW)<.01 and abs(q[1]-VW)<.01: continue
  if abs(p[0]-q[0])<.01 and (abs(p[0]-N)<.01 or abs(p[0]-S)<.01):
   vs=sorted({p[1],q[1],*(v for z in zones for v in z[:3] if min(p[1],q[1])<v<max(p[1],q[1]))},reverse=p[1]>q[1]); ps=[(p[0],v) for v in vs]
  elif abs(p[1]-q[1])<.01:
   us=sorted({p[0],q[0],*(u for u in (K,END,L-END,L-K) if min(p[0],q[0])<u<max(p[0],q[0]))},reverse=p[0]>q[0]); ps=[(u,p[1]) for u in us]
  else: ps=[p,q]
  for a,b in zip(ps,ps[1:]): upright('bandas',a,b,-.34,roof_y(*a),roof_y(*b))
  # The cornice is continuous around masonry only, never through the glazing.
  if abs(p[1]-q[1])<.01 and (min(p[1],q[1])<.01 or max(p[1],q[1])>W-.01) or max(p[0],q[0])<.01 or min(p[0],q[0])>L-.01:
   for a,b in zip(ps,ps[1:]):
    A.beam('stone',(a[0],base+roof_y(*a)-.09,a[1]),(b[0],base+roof_y(*b)-.09,b[1]),.27,.32)
 def tile(m,u0,u1,y0,y1,v,n=(0,0,-1)):
  A.face(m,[(u0,base+y0,v),(u1,base+y0,v),(u1,base+y1,v),(u0,base+y1,v)],normal=n)
 # Upper openings and lower bays are different, per the historic elevations.
 def openings(c,side,perp,m,s,bot,top,w):
  points=[(s-w,bot),(s+w,bot),(s+w,top),(s-w,top)]
  xyz=[(c,base+y,x) if perp else (x,base+y,c) for x,y in points]
  A.face(m,xyz,normal=(side,0,0) if perp else (0,0,side))
 def bay(c,side,perp,s,bot,top,w):
  openings(c+side*.025,side,perp,'ladrillo',s,bot-.13,top+.20,w+.18)
  openings(c+side*.040,side,perp,'glass',s,bot,top,w)
  pos=(c+side*.09,base+bot-.10,s) if perp else (s,base+bot-.10,c+side*.09)
  A.box('stone',pos,(.22,.16,2*w+.29) if perp else (2*w+.29,.16,.22))
 for v,side in ((0,-1),(W,1)):
  for first,last in ((END,N),(S,L-END)):
   centers=np.linspace(first+2.0,last-2.0,15)
   for i,u in enumerate(centers):
    A.box('ladrillo',(u-1.97,base+(EY-.18)/2,v+side*.07),(.55,EY-.18,.23))
    bay(v,side,False,u,4.04,5.52,.67)
    if i in ((2,7,11) if side<0 else (2,5,8,11)):
     bay(v,side,False,u,.46,1.68,.46)
   door_u=float(centers[(6 if first==END else 3)])
   bay(v,side,False,door_u,.04,2.56,.45)
  for center in (K,L-K):
   for u in (center-2.8,center,center+2.8): bay(v,side,False,u,4.18,5.53,.51)
   openings(v+side*.038,side,False,'ladrillo',center,6.84,9.70,1.64)
   for u in (center-.8,center,center+.8): openings(v+side*.044,side,False,'glass',u,7.49,8.85+(.35 if u==center else 0),.25)
 for u,side in ((0,-1),(L,1)):
  centers=np.linspace(2.0,W-2.0,18)
  for i,v in enumerate(centers):
   bay(u,side,True,v,4.15,5.58,.62)
   A.box('ladrillo',(u+side*.065,base+(EY-.21)/2,v-1.78),(.22,EY-.21,.52))
   if i in (6,13): bay(u,side,True,v,.04,2.35,.55)
  A.box('stone',(u+side*.046,base+.32,W/2),(.18,.55,W))
 # Inward-facing gables flank the side entrance, per the street photos.
 def arch(u,v,y0,ys,r,direction):
  def face(m,uv): A.face(m,[(u,base+y,x) for x,y in uv],normal=(direction,0,0))
  face('glass',[(v-r,y0),(v+r,y0),(v+r,ys),(v-r,ys)])
  for t in range(12):
   aa,bb=(t/12*math.pi,(t+1)/12*math.pi)
   def point(theta,rr): return (v+rr*math.cos(theta),ys+rr*math.sin(theta))
   face('glass',[(v,ys),point(aa,r),point(bb,r)])
   face('ladrillo',[point(aa,r),point(aa,r+.15),point(bb,r+.15),point(bb,r)])
 for u,sg in ((N,1),(S,-1)):
  wall=u+sg*.014
  pts=[(wall,base+EY+.04,5.76),(wall,base+EY+.04,10.25),(wall,base+roof_y(u,10.25)-.04,10.25),(wall,base+roof_y(u,8)-.07,8),(wall,base+roof_y(u,5.76)-.04,5.76)]
  for index in (1,2,3): A.face('ladrillo',[pts[0],pts[index],pts[index+1]],normal=(sg,0,0))
  for v,w in ((0.,8.),(8.,VW)):
   A.beam('stone',(wall,base+roof_y(u,v)-.12,v),(wall,base+roof_y(u,w)-.12,w),.15,.18)
  for v in (6.96,8.0,9.04): arch(u+sg*.028,v,EY+.18,EY+1.75,.41,sg)
 # Recessed curtain wall. The glazing and narrow clerestory are divided by a
 # brick spandrel, with distinct panes and a visible door bay (no floating rails).
 ua,ub=N,S; vg=VW-.03
 breaks=[ua,ua+2.1,ua+4.05,ub-4.05,ub-2.1,ub]
 rows=[(0.,2.73),(2.73,4.6),(4.6,6.33),(6.33,8.02),(8.02,9.63),(10.35,11.60)]
 for i,(a,b) in enumerate(zip(breaks,breaks[1:])):
  for j,(c,d) in enumerate(rows):
   tile(('door' if j==0 and i==2 else 'vidrio' if (i+j)%3 else 'vidrio_patio'),a,b,c,d,vg)
 for uu in breaks:
  for c,d in ((0,9.63),(10.35,11.60)):
   A.box('verde',(uu,base+(c+d)/2,vg-.025),(.10,d-c,.13))
 for h in (0.07,2.73,4.60,6.33,8.02,9.63,10.35,11.60):
  A.box('verde',((ua+ub)/2,base+h,vg-.025),(ub-ua,.09,.13))
 for c,d in ((9.63,10.35),(11.60,YF)):
  tile('ladrillo',ua,ub,c,d,vg-.005)
 # Canopy: one closed swept sheet with a curved profile and two columns capped
 # exactly against its underside. All of it sits in the cadastral recess.
 mid=(ua+ub)/2; a,b=mid-3.8,mid+3.8
 front,back=.28,10.7
 def sheet_h(v):
  t=(v-front)/(back-front)
  return 4.48+1.12*math.exp(-7*t)+.22*t
 vv=np.linspace(front,back,19)
 def cap(v,y,u): return (u,base+y,v)
 for v,w in zip(vv,vv[1:]):
  y,z=sheet_h(v),sheet_h(w); t=.20
  n=(0,w-v,y-z)
  A.face('corten',[cap(v,y,a),cap(w,z,a),cap(w,z,b),cap(v,y,b)],normal=n)
  A.face('corten',[cap(v,y-t,a),cap(v,y-t,b),cap(w,z-t,b),cap(w,z-t,a)],normal=tuple(-x for x in n))
  for u,side in ((a,-1),(b,1)):
   A.face('corten',[cap(v,y-t,u),cap(w,z-t,u),cap(w,z,u),cap(v,y,u)],normal=(side,0,0))
 for v,sg in ((front,-1),(back,1)):
  y=sheet_h(v)
  A.face('corten',[cap(v,y-.20,a),cap(v,y-.20,b),cap(v,y,b),cap(v,y,a)],normal=(0,0,sg))
 # Downstand and side ribs below the curved sheet. Front photo shows round posts.
 y=sheet_h(front)
 A.box('corten',(mid,base+y-.45,front+.25),(b-a-.46,.52,.42))
 for u in (a+.30,b-.30):
  for v,w in zip(vv,vv[1:]):
   A.beam('corten',cap(v,sheet_h(v)-.26,u),cap(w,sheet_h(w)-.26,u),.22,.28)
 for u in (a+.48,b-.48):
  v=1.05; h=max(sheet_h(v+.30),sheet_h(v-.30))-.27
  for i in range(16):
   t0,t1=i*math.tau/16,(i+1)*math.tau/16
   x0,z0=u+.30*math.cos(t0),v+.30*math.sin(t0)
   x1,z1=u+.30*math.cos(t1),v+.30*math.sin(t1)
   A.face('corten',[(x0,base-.16,z0),(x1,base-.16,z1),(x1,base+sheet_h(z1)-.19,z1),(x0,base+sheet_h(z0)-.19,z0)],normal=(math.cos((t0+t1)/2),0,math.sin((t0+t1)/2)))
  C.box('physics',(u,base+(h-.4)/2,v),(.52,h+.4,.52))
 # The actual recessed approach is a paved pedestrian forecourt.
 A.polygon('pavimento',rect(N+.01,.11,S-.01,VW+.09),base+.08)
 C.polygon('physics',rect(N+.01,.11,S-.01,VW+.09),base+.08)
 # Flush lettering on the front fascia, not an independent beam.
 y=sheet_h(front)
 A.face('rotulo',[cap(front+.035,y-.668,mid-2.62),cap(front+.035,y-.668,mid+2.62),cap(front+.035,y-.220,mid+2.62),cap(front+.035,y-.220,mid-2.62)],[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,-1))
 for u in (a+.31,b-.31):
  v=back-.46; h=sheet_h(v)-.30
  A.box('corten',(u,base+(h-.29)/2,v),(.24,h+.31,.24))
  C.box('physics',(u,base+(h-.30)/2,v),(.24,h+.30,.24))
 for a,b in ((N+.06,mid-2.8),(mid+2.8,S-.06)):
  A.box('corten',((a+b)/2,base+1.15,.435),(b-a,2.46,.175))
  for k in range(3):
   for i in range(3):
    w=(b-a)/3; A.box('corten',(a+(i+.5)*w,base+.353+k*.83,.34+(i+k)%2*.018),(w-.026,.804,.18))
  C.box('physics',((a+b)/2,base+1.05,.38),(b-a,2.5,.19))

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
 items=[{"id":"biblioteca_central","asset_id":"biblioteca_central","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"is_building":True,"collision_asset_id":"biblioteca_central_colision","collision_layer":4}]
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
