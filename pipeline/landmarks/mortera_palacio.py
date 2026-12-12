"""Palacio de Mortera (condes de la Mortera, Pielagos) - casa principal + portalada + finca.

Run at any path: python pipeline/landmarks/mortera_palacio.py
Uses Catastro 39052A03500547 (chunk c_08_07) for the main house and four
attached/detached outbuildings. Outbuildings are a simple volume recreation.
Design per reference photo (Palacio Condal de Mortera) + descriptions
(BIL 24-abr-2001; forodinastias.es t3830; Hispania Nostra lista roja 2023):
late-XIX rectangular casona, 2 storeys + bajo cubierta, hipped tile roof with
wide eaves, wooden gallery on the south facade, iron balconies, walled estate
with palm garden, and the portalada (round arch + pilasters + big heraldic
shield + triangular pediment + herrerian balls, by Valentin Lavin Casalis).
"""
from __future__ import annotations
import json, math, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, Point, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_08_07'
CHUNKS_TRIM = ['c_08_07']
REF = '39052A03500547'
HOUSE_PART = 3
ANCHOR = np.array([-10428.74, 2167.48])      # world XZ anchor = Catastro main-house centroid
BASE_Y = 58.2                                # baked ground level (Catastro base 58.48, plinth sinks 0.3)
GATE_X = -10425.0
WALL_RECT = (-10455.0, 2125.0, -10410.0, 2218.0)   # estate wall, world xz min/max
MATS = {
 'facade':('c9bfa0',.9,0,'sillar_liso'), 'liso':('c9bfa0',.9,0,'sillar_liso'),
 'stone':('d8d2c2',.92,0,'stone'), 'teja':('a35540',.92,0,'teja'),
 'ventana':('c9bfa0',.9,0,'ventana_palacio'), 'galeria':('7a5c38',.85,0,'galeria'),
 'madera':('6b4f30',.85,0,'madera'), 'balcon':('2c2c30',.7,.4,'balcon'),
 'tapial':('b8a888',.95,0,'tapial'), 'escudo':('cfc5ae',.9,0,'escudo'),
 'door':('3a2e22',.85,0,'puerta'), 'hierro':('23262b',.7,.4,None),
 'physics':('ffffff',1.0,0,None),
}

def norm(v):
 a=np.asarray(v,float); return a/max(1e-12,np.linalg.norm(a))
def rgb(s):
 def lin(c): return c/12.92 if c<=.04045 else ((c+.055)/1.055)**2.4
 c=int(s,16); r,g,b=(c>>16)&255,(c>>8)&255,c&255
 return [lin(r/255),lin(g/255),lin(b/255),1.0]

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
 # Golden-grey sandstone ashlar, plain (windows are separate quads).
 im=Image.new('RGB',(256,256),(201,191,160)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(174,164,134),width=2)
  d.line((0,yy,255,yy),fill=(174,164,134),width=2)
 out['sillar_liso']=im
 # Palace window: stone surround, dark shutters half-open, little iron balcony rail.
 im=im.copy(); d=ImageDraw.Draw(im)
 d.rectangle((78,46,178,224),fill=(216,208,186))
 d.rectangle((88,58,132,206),fill=(58,72,60)); d.rectangle((124,58,168,206),fill=(52,64,54))
 d.line((88,58,168,58),fill=(110,120,104),width=3)
 for yy in range(228,244,5): d.line((70,yy,186,yy),fill=(34,34,38),width=2)
 for xx in range(72,186,8): d.line((xx,224,xx,244),fill=(34,34,38),width=2)
 out['ventana_palacio']=im
 # Wooden gallery band: timber posts + glass panes + base rail.
 im=Image.new('RGB',(256,256),(150,112,66)); d=ImageDraw.Draw(im)
 for xx in range(0,257,42):
  d.rectangle((xx+6,10,xx+36,220),fill=(96,112,110))
  d.line((xx+6,60,xx+36,60),fill=(150,112,66),width=4); d.line((xx+6,140,xx+36,140),fill=(150,112,66),width=4)
 for xx in range(0,256,42): d.rectangle((xx,0,xx+8,256),fill=(122,90,50))
 d.rectangle((0,220,255,256),fill=(122,90,50))
 out['galeria']=im
 # Plain timber (corbels, eaves canes).
 im=Image.new('RGB',(128,128),(107,79,48)); d=ImageDraw.Draw(im)
 for xx in range(0,128,10): d.line((xx,0,xx,127),fill=(88,64,38),width=2)
 out['madera']=im
 # Iron railing.
 im=Image.new('RGB',(128,128),(44,44,48)); d=ImageDraw.Draw(im)
 for xx in range(4,128,10): d.line((xx,10,xx,118),fill=(20,20,24),width=3)
 d.line((0,12,127,12),fill=(20,20,24),width=4); d.line((0,116,127,116),fill=(20,20,24),width=4)
 out['balcon']=im
 # Rough masonry estate wall.
 g=np.uint8(np.clip(np.random.default_rng(3).normal(176,10,(256,256)),0,255))
 im=Image.fromarray(np.stack([g,g*.95,g*.82],2).astype('uint8')); d=ImageDraw.Draw(im)
 for yy in range(0,256,26): d.line((0,yy,255,yy),fill=(146,136,110),width=3)
 out['tapial']=im
 # Heraldic shield on a stone cartouche.
 im=Image.new('RGB',(256,256),(207,197,174)); d=ImageDraw.Draw(im)
 d.polygon([(128,30),(200,60),(200,140),(128,224),(56,140),(56,60)],fill=(170,60,44),outline=(120,112,96),width=6)
 d.polygon([(128,52),(182,74),(182,136),(128,200),(74,136),(74,74)],fill=(196,170,80))
 d.rectangle((108,90,148,170),fill=(120,60,40))
 out['escudo']=im
 # Dressed light stone.
 g=np.uint8(np.clip(np.random.default_rng(11).normal(214,5,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.985,g*.94],2).astype('uint8'))
 # Red barrel tile.
 g=np.uint8(np.clip(np.random.default_rng(5).normal(150,7,(256,256)),0,255))
 im=Image.fromarray(np.stack([g,g*.55,g*.4],2).astype('uint8')); dd=ImageDraw.Draw(im)
 for yy in range(0,256,18): dd.line((0,yy,255,yy),fill=(110,52,36),width=3)
 for xx in range(0,256,22): dd.line((xx,0,xx,255),fill=(126,60,42),width=2)
 out['teja']=im
 # Door: dark timber.
 im=Image.new('RGB',(128,256),(52,40,28)); d=ImageDraw.Draw(im)
 d.line((64,0,64,255),fill=(30,22,15),width=4)
 for yy in range(20,250,40):
  for xx in (30,98): d.ellipse((xx-4,yy-4,xx+4,yy+4),fill=(24,18,12))
 out['puerta']=im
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

# ---- world-anchored local frame --------------------------------------------
# GLB zone convention: XZ relative to ANCHOR, Y absolute (snap_to_ground=False).
class LocalMesh:
 def __init__(self): self.m=Mesh(); self.c=Mesh()
 def _emit(self,m,pts,uv=None,normal=None):
  w=[(float(q[0]-ANCHOR[0]),float(q[1])+BASE_Y,float(q[2]-ANCHOR[1])) for q in pts]
  (self.c if m=='physics' else self.m).face(m,w,uv,normal)
 def box(self,m,cx,cz,y0,y1,sx,sz,dy=0.):
  q=Mesh(); q.box(m,(cx,(y0+y1)/2,cz),(sx,y1-y0,sz),dy)
  self._merge(q)
 def _merge(self,q):
  for mat,rows in q.b.items():
   tgt=self.c if mat=='physics' else self.m
   for r in rows:
    x,y,z=r[:3]
    tgt.b[mat].append((x-ANCHOR[0],y+BASE_Y,z-ANCHOR[1],*r[3:]))
 def mesh(self): return self.m

def terrain_sampler(cx,cz):
 # 5 m grid exported by pipeline/src/terrain.py, indexed Z then X.
 hm=np.fromfile(CH/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)
 def sample(x,z):
  X=(x-cx+250)/5; Z=(z-cz+250)/5
  i,j=int(X),int(Z)
  assert 0<=i<100 and 0<=j<100,(x,z)
  u,v=X-i,Z-j
  return float(hm[j,i]*(1-u)*(1-v)+hm[j,i+1]*u*(1-v)+hm[j+1,i]*(1-u)*v+hm[j+1,i+1]*u*v)-BASE_Y
 return sample

def house_part():
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cxz=d['chunk_center_world_xz']
 b=next(b for b in d['buildings'] if b['ref_catastro']==REF)
 p=b['parts'][HOUSE_PART]
 return Polygon([(x+cxz[0],z+cxz[1]) for x,z in p['outer_ring_local']]).buffer(0), d

def trim_merged_buildings(shell_world):
 cc=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 from shapely.affinity import translate
 shell_chunk=translate(shell_world,xoff=-cc[0],yoff=-cc[1])
 zone=shell_chunk.buffer(.3);prepare(zone); removed=0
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
 assert removed==0 or 10<removed<9000,removed
 print('Removed palacio extrusion faces:',removed)

def wall_panel(L,mat,cx,cz,y0,y1,w,nrm):
 nrm=norm((nrm[0],0,nrm[1])); u=norm(np.cross((0,1,0),nrm))
 p0=(cx-u[0]*w/2,y0,cz-u[2]*w/2); p1=(cx+u[0]*w/2,y0,cz+u[2]*w/2)
 p2=(cx+u[0]*w/2,y1,cz+u[2]*w/2); p3=(cx-u[0]*w/2,y1,cz-u[2]*w/2)
 L._emit(mat,[p0,p1,p2,p3],uv=[(0,1),(1,1),(1,0),(0,0)],normal=nrm)

def extrude(L,ring,h,mat,bottom=-.55):
 pts=list(ring.exterior.coords)[:-1]; n=len(pts)
 for i in range(n):
  a=pts[i]; b=pts[(i+1)%n]
  ex,ez=b[0]-a[0],b[1]-a[1]; Ln=max(1e-9,math.hypot(ex,ez))
  cand=np.array([ez/Ln,-ex/Ln])
  mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
  if ring.contains(Point(mid[0]+cand[0]*.05,mid[1]+cand[1]*.05)): cand=-cand
  nrm=(float(cand[0]),0.0,float(cand[1]))
  L._emit(mat,[(a[0],bottom,a[1]),(b[0],bottom,b[1]),(b[0],h,b[1]),(a[0],h,a[1])],normal=nrm)
  L._emit('physics',[(a[0],bottom,a[1]),(b[0],bottom,b[1]),(b[0],h,b[1]),(a[0],h,a[1])],normal=nrm)

def hip_roof(L,ring,ye,yrise,overhang=0.65):
 """Four hipped slopes aligned to the rotated cadastral walls."""
 corners=np.asarray(list(ring.minimum_rotated_rectangle.exterior.coords)[:4]); center=corners.mean(axis=0)
 e=np.roll(corners,-1,axis=0)-corners
 u=norm(e[np.argmax(np.linalg.norm(e,axis=1))]); v=np.array([-u[1],u[0]])
 frame=np.stack([u,v],axis=1)
 coords=(corners-center)@frame
 dx,dz=np.max(np.abs(coords),axis=0)+overhang
 ridge=max(.45,dx-dz)
 def pt(x,y,z):
  a=center+frame@np.array([x,z]);return (a[0],y,a[1])
 for sign in (-1,1):
  z=sign*dz
  roof=[pt(-dx,ye,z),pt(dx,ye,z),pt(ridge,ye+yrise,0),pt(-ridge,ye+yrise,0)]
  end=[pt(sign*dx,ye,-dz),pt(sign*dx,ye,dz),pt(sign*ridge,ye+yrise,0)]
  for geo in (roof,end):
   xyz=np.asarray(geo); n=np.cross(xyz[1]-xyz[0],xyz[2]-xyz[0]);n*=1 if n[1]>0 else -1
   uv=[((np.array([p[0],p[2]])-center)@u*.22, (np.array([p[0],p[2]])-center)@v*.22) for p in geo]
   for m in ('teja','physics'): L._emit(m,geo,uv=uv,normal=n)
  for a,b in [(pt(-dx,ye-.07,z),pt(dx,ye-.07,z)),(pt(sign*dx,ye-.07,-dz),pt(sign*dx,ye-.07,dz))]:
   q=Mesh();q.beam('madera',a,b,.14,.21);L._merge(q)
 # Closed dark soffit prevents the roof slope from vanishing from underneath.
 L._emit('madera',[pt(-dx,ye-.11,-dz),pt(dx,ye-.11,-dz),pt(dx,ye-.11,dz),pt(-dx,ye-.11,dz)],normal=(0,-1,0))

def build():
 ring,data=house_part()
 L=LocalMesh()
 cx,cz=data['chunk_center_world_xz']
 src=next(b for b in data['buildings'] if b['ref_catastro']==REF)
 footprint=[ring]
 for i,p in enumerate(src['parts']):
  if i==HOUSE_PART: continue
  aux=Polygon([(x+cx,z+cz) for x,z in p['outer_ring_local']]).buffer(0)
  footprint.append(aux)
  floor=p['base_elevation_m']-BASE_Y-.55
  top=floor+p['height_m']-(.25 if i==2 else 1.4)
  extrude(L,aux,top,'facade',bottom=min(floor-.7,-.8))
  if i==2:
   for tri in constrained_delaunay_triangles(aux).geoms:
    coords=[(x,top,z) for x,z in list(tri.exterior.coords)[:3]]
    for mat in ('stone','physics'):L._emit(mat,coords,normal=(0,1,0))
  else: hip_roof(L,aux,top,1.4,overhang=.36)
 # Main house: ring extruded to the wall top (2 storeys).
 extrude(L,ring,7.0,'facade')
 hip_roof(L,ring,7.0,3.4)
 # South-facade wooden gallery (bajo cubierta level, upper floor): the ring edge
 # whose outward normal points most to world +z (south).
 pts=list(ring.exterior.coords)[:-1]; n=len(pts)
 best=None
 for i in range(n):
  a=pts[i]; b=pts[(i+1)%n]
  ex,ez=b[0]-a[0],b[1]-a[1]; Ln=max(1e-9,math.hypot(ex,ez))
  cand=np.array([ez/Ln,-ex/Ln]); mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
  if ring.contains(Point(mid[0]+cand[0]*.05,mid[1]+cand[1]*.05)): cand=-cand
  score=cand[1]*Ln
  if best is None or score>best[0]: best=(score,a,b,cand,Ln)
 _,ga,gb,gn,gn_l=best
 ga=np.array(ga); gb=np.array(gb)
 t=(gb-ga)/gn_l
 gmid=(ga+gb)/2
 width=gn_l*.72
 depth=.85
 gmid=gmid+gn*depth*.48
 angle=math.atan2(-t[1],t[0])
 L.box('madera',*gmid,3.58,3.85,width+.14,depth,dy=angle)
 L.box('physics',*gmid,3.58,3.85,width+.14,depth,dy=angle)
 L.box('madera',*gmid,6.55,6.82,width+.13,depth+.12,dy=angle)
 for sign in (-1,1):
  side=gmid+t*(width/2*sign)
  L.box('madera',*side,3.82,6.57,.12,depth,dy=angle)
 spans=max(2,round(width/1.8))
 for k in range(spans):
  c0=gmid+t*(width*((k+.5)/spans-.5))+gn*depth*.5
  wall_panel(L,'galeria',*c0,3.84,6.57,width/spans+.005,(float(gn[0]),float(gn[1])))
 for k in range(spans+1):
  p=gmid+t*(width*(k/spans-.5))+gn*depth*.5
  q=Mesh();q.beam('madera',(p[0],3.83,p[1]),(p[0],6.61,p[1]),.11,.11);L._merge(q)
 for k in range(4):
  p=gmid+t*(width*(k/3-.5))
  q=Mesh();q.beam('madera',(p[0]-gn[0]*.4,3.21,p[1]-gn[1]*.4),(p[0]+gn[0]*.3,3.58,p[1]+gn[1]*.3),.20,.22);L._merge(q)
 # Windows: on every long edge (except the gallery edge), two rows.
 for i in range(n):
  a=np.array(pts[i]); b=np.array(pts[(i+1)%n])
  ex,ez=b[0]-a[0],b[1]-a[1]; Ln=max(1e-9,math.hypot(ex,ez))
  if Ln<3.4: continue
  cand=np.array([ez/Ln,-ex/Ln]); mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
  if ring.contains(Point(mid[0]+cand[0]*.05,mid[1]+cand[1]*.05)): cand=-cand
  t=(b-a)/Ln
  nwin=max(1,int(Ln//3.4))
  for k in range(nwin):
   for y0,y1 in ((1.1,2.9),(4.1,5.9)):
    c0=a+t*(Ln*(k+.5)/nwin)+cand*0.07
    wall_panel(L,'ventana',float(c0[0]),float(c0[1]),y0,y1,1.5,(float(cand[0]),float(cand[1])))
 # Portalada: round arch + pilasters + shield + triangular pediment + balls,
 # on the estate's village-facing (north) wall, aligned with the house axis.
 PX,PZ=GATE_X,WALL_RECT[1]
 gate_ground=terrain_sampler(cx,cz)(PX,PZ)
 L.box('tapial',PX-1.9,PZ,gate_ground-.35,4.6,1.5,1.0); L.box('physics',PX-1.9,PZ,gate_ground-.35,4.6,1.5,1.0)
 L.box('tapial',PX+1.9,PZ,gate_ground-.35,4.6,1.5,1.0); L.box('physics',PX+1.9,PZ,gate_ground-.35,4.6,1.5,1.0)
 # arch ring over the opening (opening ~2.3 wide)
 prev=None
 for i in range(13):
  th=math.pi*i/12
  pt=(PX-1.15*math.cos(th),3.4+1.15*math.sin(th),PZ)
  if prev:
   q=Mesh(); q.beam('stone',prev,pt,.55,.9); L._merge(q)
  prev=pt
 L.box('stone',PX,PZ,4.6,5.3,5.4,1.1)                       # entablature band
 # Triangular pediment closed on both sides, with sloped cap.
 for zg,nz in ((PZ-.55,-1),(PZ+.55,1)):
  L._emit('stone',[(PX-2.7,5.3,zg),(PX+2.7,5.3,zg),(PX,6.4,zg)],normal=(0,0,nz))
 for a,b in ((PX-2.7,PX),(PX+2.7,PX)):
  q=Mesh();q.beam('stone',(a,5.33,PZ),(b,6.44,PZ),1.14,.13);L._merge(q)
 # shield on the north face between arch and entablature
 wall_panel(L,'escudo',PX,PZ-0.56,3.9,5.15,1.25,(0,-1))
 # herrerian balls on the pylons and pediment
 for bx in (PX-1.9,PX+1.9,PX):
  q=Mesh(); q.lathe('stone',(bx,5.3 if bx!=PX else 6.35,PZ),0.34,0.5,[(0,0.01),(0.25,1),(0.8,0.9),(1,0.01)],n=10); L._merge(q)
 # gate: dark timber leaves in the opening
 for mat in ('madera','physics'):
  L.box(mat,PX,PZ,gate_ground-.24,3.32,2.32,.14)
 for nz in (-1,1):
  wall_panel(L,'door',PX,PZ+nz*.084,gate_ground-.21,3.3,2.3,(0,nz))
 return L, union_all(footprint), terrain_sampler(cx,cz)

def estate_wall(L,ground):
 """Level sections on the north; side walls follow the terrain by station."""
 x0,z0,x1,z1=WALL_RECT
 # Exact butt joints with the gate pillars, no accidental second opening.
 segs=[((x0,z0),(GATE_X-2.25,z0)),((GATE_X+2.25,z0),(x1,z0)),
       ((x1,z0),(x1,z1)),((x1,z1),(x0,z1)),((x0,z1),(x0,z0))]
 for a,b in segs:
  a,b=np.array(a),np.array(b); d=b-a; ln=float(np.linalg.norm(d)); t=d/ln
  n=max(1,math.ceil(ln/3)); u=np.array([t[1],-t[0]])
  stations=[a+d*(k/n) for k in range(n+1)]
  ys=[ground(*p) for p in stations]
  for k,(p,q) in enumerate(zip(stations,stations[1:])):
   h0,h1=ys[k],ys[k+1]
   def prism(mat,width,bottom,top):
    def v(P,sign,y):
     x,z=P+sign*u*width/2
     return (x,y,z)
    a0,b0,c0,d0=v(p,-1,h0+bottom),v(q,-1,h1+bottom),v(q,1,h1+bottom),v(p,1,h0+bottom)
    a1,b1,c1,d1=v(p,-1,h0+top),v(q,-1,h1+top),v(q,1,h1+top),v(p,1,h0+top)
    L._emit(mat,[a1,b1,c1,d1],normal=(0,1,0) if h0==h1 else None)
    L._emit(mat,[a0,b0,b1,a1]); L._emit(mat,[d0,d1,c1,c0]);
    if k==0: L._emit(mat,[a0,a1,d1,d0]);
    if k==n-1: L._emit(mat,[b0,c0,c1,b1]);
   prism('tapial',.40,-.40,2.13); prism('physics',.40,-.40,2.32); prism('stone',.50,2.12,2.32)

def zone_files():
 zdir=ROOT/'assets/mapa/zonas/pielagos/mortera_palacio'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"pielagos/mortera_palacio","nombre":"Palacio de Mortera y su finca","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"mortera_palacio","asset_id":"mortera_palacio","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"mortera_palacio_colision","collision_layer":4}]
 # Palm garden inside the estate (per the descriptions: jardin de palmeras).
 palms=[(-10440,2150),(-10436,2190),(-10418,2152),(-10414,2195),(-10433,2140),(-10420,2183),(-10444,2168)]
 for i,(px,pz) in enumerate(palms):
  items.append({"id":f"palacio_palmera_{i+1}","asset_id":"palmera_piquio","pos_xz":[px,pz],"y_offset":0.0,"rot_deg":float((i*63)%360),"scale":1.15,"snap_to_ground":True,"collision_layer":0})
 for i,(px,pz) in enumerate([(-10447,2142),(-10413,2162),(-10440,2210)]):
  items.append({"id":f"palacio_arbol_{i+1}","asset_id":"arbol_pereda","pos_xz":[px,pz],"y_offset":0.0,"rot_deg":float((i*97)%360),"scale":1.2,"snap_to_ground":True,"collision_layer":0})
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['mortera_palacio']='assets/biblioteca/local/pielagos/mortera_palacio/modelos/mortera_palacio.glb'
 m['mortera_palacio_colision']='assets/biblioteca/local/pielagos/mortera_palacio/modelos/mortera_palacio_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'pielagos/mortera_palacio' not in zi['zonas']: zi['zonas'].append('pielagos/mortera_palacio')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('mortera_palacio zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/pielagos/mortera_palacio/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 L,ring,ground=build()
 estate_wall(L,ground)
 trim_merged_buildings(ring)
 imgs=pngs()
 glb(outdir/'mortera_palacio.glb',L.m,imgs,'gta_santander: Palacio de Mortera')
 glb(outdir/'mortera_palacio_colision.glb',L.c,imgs,'gta_santander: Palacio de Mortera (colision)')
 zone_files()
 (ROOT/'game/landmarks/mortera_palacio').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/mortera_palacio/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 39052A03500547 (Palacio de Mortera) + portalada de Valentin Lavin Casalis'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
