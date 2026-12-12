"""Iglesia de la Inmaculada Concepcion y San Julian de Mortera (Pielagos).

Run at any path: python pipeline/landmarks/mortera_iglesia.py
Replaces Catastro 5009022VP2150N (chunk c_08_08) with a landmark GLB built
from the OSM way 1297476804 footprint, rotated to its real axis (apse east,
tower at the feet west). Design per reference photos (Commons category
"Iglesia de la Inmaculada Concepcion y San Julian, Mortera" + 1997 photo):
slender 2-body sillar tower with arched louvered bell openings and a small
gabled crown with cross, 3-nave body with clerestory oculi, side aisle
arcades, polygonal apse, big north porch, red tile roofs.
Also builds the Monolito a los Condes de la Mortera (white pylon with
crowned plaque, plaza facing the church) and plants the campa trees.
"""
from __future__ import annotations
import json, math, os, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, Point, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_08_08'
CHUNKS_TRIM = ['c_08_08']
REF = '5009022VP2150N'
ALL_PARTS = None
ANCHOR = np.array([-10420.1, 1783.7])       # world XZ anchor = OSM church centroid
AXIS_DEG = 167.8                            # PCA axis of the OSM ring; local +x = west (tower end)
BASE_Y = 68.6                               # baked ground level (terrain ~69.1-69.5, plinth sinks 0.5)
MATS = {
 'facade':('c9bfa0',.9,0,'sillar_liso'), 'liso':('c9bfa0',.9,0,'sillar_liso'),
 'stone':('d8d2c2',.92,0,'stone'), 'teja':('a35540',.92,0,'teja'),
 'ventana':('c9bfa0',.9,0,'ventana'), 'arco':('c9bfa0',.9,0,'arco'),
 'campana':('b5aa8e',.9,0,'campana'), 'oculo':('c9bfa0',.9,0,'oculo'),
 'door':('3a2e22',.85,0,'puerta'), 'hierro':('23262b',.7,.4,None),
 'blanco':('f0ede4',.9,0,None), 'placa_blanca':('f0ede4',.9,0,'placa'),
 'placa_negra':('1c1c1e',.6,.1,'placa_negra'),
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
 # Golden-grey sandstone ashlar (Mortera church), with coursing.
 im=Image.new('RGB',(256,256),(201,191,160)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(174,164,134),width=2)
  d.line((0,yy,255,yy),fill=(174,164,134),width=2)
 out['sillar_liso']=im
 # Same ashlar carrying a tall arched window with dark glass and a cross mullion.
 im=im.copy(); d=ImageDraw.Draw(im)
 d.rectangle((92,40,164,232),fill=(214,204,176))
 d.pieslice((92,16,164,96),180,360,fill=(214,204,176))
 d.rectangle((100,48,156,224),fill=(38,46,52))
 d.pieslice((100,24,156,88),180,360,fill=(38,46,52))
 d.line((128,40,128,224),fill=(201,191,160),width=5)
 d.line((100,120,156,120),fill=(201,191,160),width=4)
 out['sillar']=im; out['ventana']=im
 # Arcade panel for the porch: open dark arch, slimmer.
 im=im.copy(); d=ImageDraw.Draw(im)
 d.rectangle((72,60,184,236),fill=(30,34,38))
 d.pieslice((72,10,184,120),180,360,fill=(30,34,38))
 d.rectangle((64,50,76,244),fill=(160,150,122)); d.rectangle((180,50,192,244),fill=(160,150,122))
 out['arco']=im
 # Bell opening: tall arch, louvers and a bell silhouette.
 im=Image.new('RGB',(256,256),(181,170,142)); d=ImageDraw.Draw(im)
 d.rectangle((88,52,168,238),fill=(26,30,34))
 d.pieslice((88,10,168,110),180,360,fill=(26,30,34))
 for yy in range(96,230,18): d.line((92,yy,164,yy),fill=(96,102,106),width=6)
 d.pieslice((112,150,144,196),180,360,fill=(70,66,58)); d.rectangle((112,172,144,196),fill=(70,66,58))
 out['campana']=im
 # Rose window: stone ring with 8 spokes on dark glass.
 im=Image.new('RGB',(256,256),(201,191,160)); d=ImageDraw.Draw(im)
 d.ellipse((18,18,238,238),fill=(36,42,48),outline=(226,218,192),width=16)
 d.ellipse((108,108,148,148),fill=(36,42,48),outline=(226,218,192),width=10)
 for k in range(8):
  a=math.radians(k*45+22); d.line((128+34*math.cos(a),128+34*math.sin(a),128+98*math.cos(a),128+98*math.sin(a)),fill=(226,218,192),width=9)
 out['oculo']=im
 # Dressed light stone (cornices, plinths).
 g=np.uint8(np.clip(np.random.default_rng(11).normal(214,5,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.985,g*.94],2).astype('uint8'))
 # Red barrel tile.
 g=np.uint8(np.clip(np.random.default_rng(5).normal(150,7,(256,256)),0,255))
 im=Image.fromarray(np.stack([g,g*.55,g*.4],2).astype('uint8')); dd=ImageDraw.Draw(im)
 for yy in range(0,256,18): dd.line((0,yy,255,yy),fill=(110,52,36),width=3)
 for xx in range(0,256,22): dd.line((xx,0,xx,255),fill=(126,60,42),width=2)
 out['teja']=im
 # Door: stone arch surround over dark timber leaves.
 im=Image.new('RGB',(128,256),(208,198,170)); d=ImageDraw.Draw(im)
 d.pieslice((14,10,114,120),180,360,fill=(188,178,150))
 d.rectangle((20,64,108,250),fill=(188,178,150))
 d.pieslice((26,22,102,110),180,360,fill=(46,36,26))
 d.rectangle((32,66,96,244),fill=(46,36,26))
 d.line((64,66,64,244),fill=(28,20,14),width=3)
 for yy in range(90,240,36):
  for xx in (46,82): d.ellipse((xx-3,yy-3,xx+3,yy+3),fill=(22,16,11))
 out['puerta']=im
 # Monolith plaque: white marble with an engraved count's crown + letters.
 im=Image.new('RGB',(256,256),(240,237,228)); d=ImageDraw.Draw(im)
 try: f1=ImageFont.truetype('DejaVuSans-Bold.ttf',40); f2=ImageFont.truetype('DejaVuSans-Bold.ttf',30)
 except: f1=f2=ImageFont.load_default()
 d.arc((78,26,178,86),180,360,fill=(120,116,104),width=6)
 for k in range(5):
  xx=88+k*20; d.line((xx,64,xx,40),fill=(120,116,104),width=5); d.ellipse((xx-5,32,xx+5,42),outline=(120,116,104),width=4)
 d.line((78,66,178,66),fill=(120,116,104),width=6); d.line((82,74,174,74),fill=(120,116,104),width=4)
 d.text((128,140),'CONDES',font=f1,anchor='mm',fill=(96,92,82))
 d.text((128,180),'DE LA',font=f2,anchor='mm',fill=(96,92,82))
 d.text((128,218),'MORTERA',font=f1,anchor='mm',fill=(96,92,82))
 out['placa']=im
 # Black dedicatory plaque with gold letters.
 im=Image.new('RGB',(256,256),(24,24,26)); d=ImageDraw.Draw(im)
 try: f3=ImageFont.truetype('DejaVuSans-Bold.ttf',26); f4=ImageFont.truetype('DejaVuSans-Bold.ttf',22)
 except: f3=f4=ImageFont.load_default()
 d.text((128,60),'PLAZA',font=f3,anchor='mm',fill=(212,178,90))
 d.text((128,100),'DE LOS CONDES',font=f4,anchor='mm',fill=(212,178,90))
 d.text((128,130),'DE LA MORTERA',font=f4,anchor='mm',fill=(212,178,90))
 d.line((48,160,208,160),fill=(212,178,90),width=3)
 d.text((128,200),'R.H',font=f3,anchor='mm',fill=(212,178,90))
 out['placa_negra']=im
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

# ---- coordinate plumbing: OSM ring -> local rotated frame -----------------
def osm_ring():
 feats=json.loads(Path('/tmp/mortera_features.json').read_text())
 ch=next(f for f in feats if f['id']=='1297476804')
 return np.array(ch['pts'][:-1],dtype=float)   # world xz, closing dup dropped

def rotm(deg):
 a=math.radians(deg); return np.array([[math.cos(a),-math.sin(a)],[math.sin(a),math.cos(a)]])
R2W = rotm(AXIS_DEG)          # local -> world
R2L = rotm(-AXIS_DEG)         # world -> local

def w2l(p): return (np.asarray(p)-ANCHOR)@R2W
def l2w(p): return (np.asarray(p)@R2L)+ANCHOR

class LocalMesh:
 """Accumulates faces in the rotated local frame, then bakes world coords.
 Visual faces land in .m, 'physics' faces in .c (separate collision mesh)."""
 def __init__(self): self.m=Mesh(); self.c=Mesh()
 def _emit(self,m,pts,uv=None,normal=None):
  w=[]
  for q in pts:
   wx,wz=l2w((q[0],q[2])); w.append((float(wx-ANCHOR[0]),float(q[1])+BASE_Y,float(wz-ANCHOR[1])))
  if normal is not None:
   nx,nz=np.array([normal[0],normal[2]])@R2L
   normal=(float(nx),float(normal[1]),float(nz))
  (self.c if m=='physics' else self.m).face(m,w,uv,normal)
 def box(self,m,cx,cz,y0,y1,sx,sz):
  q=Mesh(); q.box(m,(cx,(y0+y1)/2,cz),(sx,y1-y0,sz))
  self._merge(q)
 def _merge(self,q):
  for mat,rows in q.b.items():
   tgt=self.c if mat=='physics' else self.m
   for r in rows:
    x,y,z=r[:3]; wx,wz=l2w((x,z))
    nx,ny,nz=r[3:6]; nwx,nwz=(np.array([nx,nz])@R2L)+np.zeros(2)
    tgt.b[mat].append((wx-ANCHOR[0],y+BASE_Y,wz-ANCHOR[1],nwx,ny,nwz,*r[6:]))

def cad_shell():
 ring=osm_ring()
 local=np.array([w2l(p) for p in ring])
 return Polygon(local).buffer(0), ring

def trim_merged_buildings(shell_local):
 cc=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 shell_world=Polygon(l2w(np.array(shell_local.exterior.coords)))
 # Union with the Catastro footprint so no shard of the old extrusion survives.
 d=json.loads((CH/'buildings_and_pois.json').read_text())
 cat=next(b for b in d['buildings'] if b['ref_catastro']==REF)
 for p in cat['parts']:
  poly=Polygon([(x+cc[0],z+cc[1]) for x,z in p['outer_ring_local']]).buffer(0)
  shell_world=shell_world.union(poly)
 shell_chunk=Polygon([(x-cc[0],z-cc[1]) for x,z in shell_world.exterior.coords])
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
 assert 20<removed<9000,removed
 print('Removed iglesia extrusion faces:',removed)

# ---- geometry builders (local frame, y from 0 at BASE_Y) -------------------
def extrude(L,ring,h,mat):
 pts=list(ring.exterior.coords)[:-1]
 n=len(pts)
 for i in range(n):
  a=pts[i]; b=pts[(i+1)%n]
  ex,ez=b[0]-a[0],b[1]-a[1]; Ln=max(1e-9,math.hypot(ex,ez))
  cand=np.array([ez/Ln,-ex/Ln])
  mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
  if ring.contains(Point(mid[0]+cand[0]*.05,mid[1]+cand[1]*.05)): cand=-cand
  nrm=(float(cand[0]),0.0,float(cand[1]))
  L._emit(mat,[(a[0],0,a[1]),(b[0],0,b[1]),(b[0],h,b[1]),(a[0],h,a[1])],normal=nrm)
  L._emit('physics',[(a[0],0,a[1]),(b[0],0,b[1]),(b[0],h,b[1]),(a[0],h,a[1])],normal=nrm)

def gable(L,x0,x1,zlo,zhi,ye,zridge,yr):
 """Gable roof: eaves at ye over zlo/zhi, ridge at (zridge,yr); slabs + end triangles."""
 for (za,zb) in ((zlo,zridge),(zridge,zhi)):
  ya=ye if za==zlo else yr; yb=yr if zb==zridge else ye
  L._emit('teja',[(x0,ya,za),(x1,ya,za),(x1,yb,zb),(x0,yb,zb)],normal=(0,1,0))
  L._emit('physics',[(x0,ya,za),(x1,ya,za),(x1,yb,zb),(x0,yb,zb)],normal=(0,1,0))

def lean(L,x0,x1,z0,y0,z1,y1):
 L._emit('teja',[(x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)],normal=(0,1,0))
 L._emit('physics',[(x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)],normal=(0,1,0))

def wall_panel(L,mat,cx,cz,y0,y1,w,nrm):
 """Textured quad centred (cx,cz), vertical, w wide, facing nrm (local)."""
 nrm=norm((nrm[0],0,nrm[1])); u=norm(np.cross((0,1,0),nrm))
 p0=(cx-u[0]*w/2,y0,cz-u[2]*w/2); p1=(cx+u[0]*w/2,y0,cz+u[2]*w/2)
 p2=(cx+u[0]*w/2,y1,cz+u[2]*w/2); p3=(cx-u[0]*w/2,y1,cz-u[2]*w/2)
 L._emit(mat,[p0,p1,p2,p3],uv=[(0,1),(1,1),(1,0),(0,0)],normal=nrm)

def build():
 shell,ring_w=cad_shell()
 L=LocalMesh()  # .m visual, .c collision
 # Nave shell: the OSM ring extruded to the aisle wall top.
 extrude(L,shell,9.0,'facade')
 # Nave upper (clerestory) walls and main gable roof.
 for zc,nz in ((-2.5,(0,0,-1)),(4.5,(0,0,1))):
  L._emit('liso',[(-17.5,10.0,zc),(10.8,10.0,zc),(10.8,12.0,zc),(-17.5,12.0,zc)],normal=(nz[0],0,nz[2]))
 # clerestory band between aisle roof (10.0) and eaves (12.0)
 gable(L,-17.5,10.8,-2.5,4.5,12.0,1.0,13.4)
 # East gable triangle (above the apse, facing east)
 L._emit('liso',[(-17.5,10.0,-2.5),(-17.5,10.0,4.5),(-17.5,13.4,1.0)])
 # Aisle lean-to roofs.
 lean(L,-17.5,10.8,-2.5,10.0,-6.2,9.0)          # south aisle down to wall
 lean(L,-17.5,7.5,4.5,10.0,8.4,9.0)             # north aisle down to wall
 # South chapel lean-to (the small transept arm around x -3..4.5, z to -8.1)
 lean(L,-2.9,4.5,-5.6,9.0,-8.3,7.6)
 # North porch roof: sloped slab over the wing (z 8.3 -> 13.4, x -20.3..0)
 porch_poly=shell.intersection(rect(-20.6,8.2,0.2,13.6))
 for t in constrained_delaunay_triangles(porch_poly).geoms:
  tri=list(t.exterior.coords)[:3]
  def py(z): return 9.0-(z-8.3)*(2.9/5.1)
  L._emit('teja',[(x,py(z),z) for x,z in tri],normal=(0,1,0))
  L._emit('physics',[(x,py(z),z) for x,z in tri],normal=(0,1,0))
 # Apse roof: fan from the east-end ring edges to an apex.
 east=[tuple(p) for p in np.array(shell.exterior.coords)[:-1]]
 idx=[i for i,p in enumerate(east)]
 seq=[(-17.8,-3.0),(-18.3,-5.8),(-23.2,-5.1),(-20.3,13.1),(-17.5,8.4)]
 apex=(-21.0,11.4,2.5)
 for a,b in zip(seq,seq[1:]):
  L._emit('teja',[(a[0],9.0,a[1]),(b[0],9.0,b[1]),apex],normal=(0,1,0))
 # Tower: 6.8m square at the feet (local x 7.4..14.2, z -3.4..3.4).
 L.box('facade',10.8,0.0,0.0,13.6,6.9,6.9); L.box('physics',10.8,0.0,0.0,13.6,6.9,6.9)
 L.box('stone',10.8,0.0,13.6,14.1,7.7,7.7)      # cornice 1
 L.box('facade',10.8,0.0,14.1,19.4,6.3,6.3); L.box('physics',10.8,0.0,14.1,19.4,6.3,6.3)
 L.box('stone',10.8,0.0,19.4,19.9,7.3,7.3)      # cornice 2
 # Bell panels, one per face.
 wall_panel(L,'campana',10.8,-3.19-0.0,14.6,19.0,3.0,(0,-1))
 wall_panel(L,'campana',10.8,3.19,14.6,19.0,3.0,(0,1))
 wall_panel(L,'campana',14.21,0.0,14.6,19.0,3.0,(1,0))
 wall_panel(L,'campana',7.39,0.0,14.6,19.0,3.0,(-1,0))
 # Crown: 4 small gablets, low red pyramid and iron cross.
 for (gx,gz,dx,dz) in ((10.8,-3.1,0,1),(10.8,3.1,0,-1),(14.1,0.0,-1,0),(7.5,0.0,1,0)):
  L._emit('liso',[(gx-1.5*abs(dz)-0*dx,19.9,gz-1.5*abs(dx)),(gx+1.5*abs(dz),19.9,gz+1.5*abs(dx)),(gx,20.9,gz)])
 L._emit('teja',[(7.9,19.9,-2.9),(13.7,19.9,-2.9),(10.8,21.1,0.0)])
 L._emit('teja',[(13.7,19.9,-2.9),(13.7,19.9,2.9),(10.8,21.1,0.0)])
 L._emit('teja',[(13.7,19.9,2.9),(7.9,19.9,2.9),(10.8,21.1,0.0)])
 L._emit('teja',[(7.9,19.9,2.9),(7.9,19.9,-2.9),(10.8,21.1,0.0)])
 L._emit('physics',[(7.9,19.9,-2.9),(13.7,19.9,-2.9),(13.7,19.9,2.9),(7.9,19.9,2.9)])
 q=Mesh(); q.beam('hierro',(10.8,21.0,0.0),(10.8,22.6,0.0),.12); q.beam('hierro',(10.8,21.9,-0.5),(10.8,21.9,0.5),.1)
 L._merge(q)
 # Portal in the tower west face (+x): stone jambs + arched door panel.
 L.box('stone',14.30,-1.95,0.0,5.0,0.55,0.7)
 L.box('stone',14.30,1.95,0.0,5.0,0.55,0.7)
 L.box('stone',14.30,0.0,5.0,5.6,0.55,4.4)
 wall_panel(L,'door',14.28,0.0,0.0,5.0,3.2,(1,0))
 # Windows: auto-place arched panels on the long ring edges (skip tower edges).
 pts=list(shell.exterior.coords)[:-1]  # noqa - orientation-independent (explicit normals)
 for i in range(len(pts)):
  a=np.array(pts[i]); b=np.array(pts[(i+1)%len(pts)])
  Ln=float(np.linalg.norm(b-a))
  if Ln<4.5: continue
  mid=(a+b)/2
  if mid[0]>7.0: continue                     # tower edges
  t=(b-a)/Ln; nrm=np.array([t[1],-t[0]])
  c=np.array(shell.centroid.coords[0])
  if np.dot(nrm,mid-c)<0: nrm=-nrm
  mat='arco' if mid[1]>9.0 else 'ventana'
  n=max(1,int(Ln//4.6))
  for k in range(n):
   c0=a+t*(Ln*(k+.5)/n)+nrm*0.07
   wall_panel(L,mat,float(c0[0]),float(c0[1]),2.4,6.6,1.7,(float(nrm[0]),float(nrm[1])))
 # Clerestory oculi, 4 per side.
 for xc in (-15.0,-10.5,-6.0,-1.5):
  for zc,nz in ((-2.56,(0,-1)),(4.56,(0,1))):
   L._emit('oculo',[(xc-1.3,10.6,zc),(xc+1.3,10.6,zc),(xc+1.3,12.4,zc),(xc-1.3,12.4,zc)],uv=[(0,1),(1,1),(1,0),(0,0)],normal=(nz[0],0,nz[1]))
 # Rose window over the portal on the tower base upper face.
 L._emit('oculo',[(14.28-0.0,7.6,-1.5),(14.28,7.6,1.5),(14.28,10.6,1.5),(14.28,10.6,-1.5)],uv=[(0,1),(1,1),(1,0),(0,0)],normal=(1,0,0))
 # Buttresses along the south and north walls.
 for bx in (-16.0,-11.5,-7.0,1.5,6.0):
  L.box('facade',bx,-5.9,0.0,8.2,0.9,0.9)
 for bx in (-16.0,-11.5,-7.0,3.0):
  L.box('facade',bx,8.2,0.0,8.2,0.9,0.9)
 return L, shell

def monolito():
 """White pylon on Plaza de los Condes facing the church (snap-to-ground asset)."""
 L=Mesh()
 def square(m,p,s):
  # Closed box with counterclockwise outward faces. Keep the church builder unchanged.
  x,y,z=p; a,b,c=np.asarray(s)/2
  q=[(x+u*a,y+v*b,z+w*c) for u,v,w in
     [(-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1),(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1)]]
  for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
   L.face(m,[q[i] for i in f])
 square('stone',(0,0.14,0),(2.0,0.28,2.0))
 square('blanco',(0,0.55,0),(1.6,0.55,1.6))
 square('blanco',(0,1.9,0),(0.95,2.4,0.95))
 square('blanco',(0,3.25,0),(1.25,0.32,1.25))
 square('blanco',(0,3.48,0),(1.05,0.14,1.05))
 # Black dedicatory plaque on the main (-Z) face, crowned relief on the adjacent (+X).
 L.face('placa_negra',[(-0.32,2.25,-0.495),(0.32,2.25,-0.495),(0.32,3.02,-0.495),(-0.32,3.02,-0.495)],uv=[(1,1),(0,1),(0,0),(1,0)],normal=(0,0,-1))
 L.face('placa_blanca',[(0.495,1.55,-0.35),(0.495,1.55,0.35),(0.495,2.55,0.35),(0.495,2.55,-0.35)],uv=[(1,1),(0,1),(0,0),(1,0)],normal=(1,0,0))
 return L

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/pielagos/mortera_iglesia'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"pielagos/mortera_iglesia","nombre":"Iglesia de Mortera y Plaza de los Condes","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"mortera_iglesia","asset_id":"mortera_iglesia","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"mortera_iglesia_colision","collision_layer":4}]
 # Plaza de los Condes = bulevar frente a la iglesia (entre la calle Barrio La
 # Puntania, x~-10447.7, y el muro oeste de la iglesia, x~-10434.8).
 items.append({"id":"monolito_condes","asset_id":"monolito_condes","pos_xz":[-10440.0,1790.0],"y_offset":0.0,"rot_deg":90.0,"scale":1,"snap_to_ground":True,"collision_layer":0})
 # Campa trees (local spots -> world), leafy plaza trees around the church.
 spots=[(-12,-9.5),(-4,-9.8),(4,-9.5),(-8,12.5),(-14,13.5),(6,11.5),(-18,12.5)]
 for i,sp in enumerate(spots):
  w=l2w(sp)
  items.append({"id":f"campa_arbol_{i+1}","asset_id":"arbol_pereda","pos_xz":[round(float(w[0]),1),round(float(w[1]),1)],"y_offset":0.0,"rot_deg":float((i*47)%360),"scale":1.1,"snap_to_ground":True,"collision_layer":0})
 items.append({"id":"campa_banco_1","asset_id":"banco_piedra","pos_xz":[-10441.8,1796.0],"rot_deg":250.0,"scale":1,"snap_to_ground":True,"collision_layer":0})
 items.append({"id":"campa_banco_2","asset_id":"banco_piedra","pos_xz":[-10441.8,1785.0],"rot_deg":290.0,"scale":1,"snap_to_ground":True,"collision_layer":0})
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['mortera_iglesia']='assets/biblioteca/local/pielagos/mortera_iglesia/modelos/mortera_iglesia.glb'
 m['mortera_iglesia_colision']='assets/biblioteca/local/pielagos/mortera_iglesia/modelos/mortera_iglesia_colision.glb'
 m['monolito_condes']='assets/biblioteca/local/pielagos/mortera_iglesia/modelos/monolito_condes.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'pielagos/mortera_iglesia' not in zi['zonas']: zi['zonas'].append('pielagos/mortera_iglesia')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('mortera_iglesia zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/pielagos/mortera_iglesia/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/f'data/processed/world/chunks/{cid}/buildings_mesh.bin').write_bytes(pr.read_bytes())
 mesh,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'mortera_iglesia.glb',mesh.m,imgs,'gta_santander: Iglesia de Mortera')
 glb(outdir/'mortera_iglesia_colision.glb',mesh.c,imgs,'gta_santander: Iglesia de Mortera (colision)')
 glb(outdir/'monolito_condes.glb',monolito(),imgs,'gta_santander: Monolito Condes de la Mortera')
 zone_files(shell)
 (ROOT/'game/landmarks/mortera_iglesia').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/mortera_iglesia/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'OSM way 1297476804 + Catastro 5009022VP2150N (Iglesia de la Inmaculada Concepcion y San Julian, Mortera)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
