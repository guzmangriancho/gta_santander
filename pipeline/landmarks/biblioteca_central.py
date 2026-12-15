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
 def sloped(self,m,poly,yfn,uvscale=.35):
  """Triangulated polygon with per-vertex y from yfn(x,z)."""
  for t in constrained_delaunay_triangles(poly).geoms:
   pts=[(x,yfn(x,z),z) for x,z in list(t.exterior.coords)[:3]]
   uv=[(p[0]*uvscale,p[2]*uvscale) for p in pts]
   self.face(m,pts,uv)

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
  u0=a[0]/1.1; u1=b[0]/1.1
  uv_=[(u0,y0/1.1),(u1,y0/1.1),(u1,y1/1.1),(u0,y1/1.1)]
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
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 big=[(pid,y0,h,poly) for pid,y0,h,poly in parts if h>1]
 base=min(y0 for _,y0,_,_ in big)
 shell=union_all([p for _,_,_,p in big]).buffer(0)
 minx,miny,maxx,maxy=shell.bounds
 # 8 nave strips running N-S (z), clipped to the real footprint.
 x0=minx+1.2
 strips=[]
 for i in range(N_NAVES):
  sx0=x0+i*(NAVE_W+NAVE_GAP); sx1=sx0+NAVE_W
  strips.append((sx0,sx1,largest(rect(sx0,miny,sx1,maxy).intersection(shell))))
 ye=base+YEAVES; yr=base+YRIDGE
 for i,(sx0,sx1,nav) in enumerate(strips):
  if nav.is_empty: continue
  ring=list(orient(nav,sign=1.).exterior.coords)
  wall_with_bands(A,C,ring,base,ye)
  # gable roof: two sloped planes, ridge along nave centre x
  xc=(sx0+sx1)/2
  A.sloped('tejado',nav,lambda x,z,sx0=sx0,xc=xc: ye+(yr-ye)*(x-sx0)/(xc-sx0) if x<=xc else ye+(yr-ye)*(1-(x-xc)/(xc-sx0)))
  # ridge cap
  A.beam('tejado',(xc,yr+.08,miny+2),(xc,yr+.08,maxy-2),.34,.24)
  # gable end triangles N and S (banded)
  zmin,zmax=nav.bounds[1],nav.bounds[3]
  for zg,gn in ((zmin,(0,0,-1)),(zmax,(0,0,1))):
   A.face('ladrillo',[(sx0,ye,zg),(sx1,ye,zg),(xc,yr,zg)],normal=gn)
   # small stepped brick pediment at the apex (like the real gable tops)
   A.box('ladrillo',(xc,yr+.25,zg),(1.1,.5,.5))
   A.box('ladrillo',(xc,yr+.65,zg),(.6,.4,.4))
  # collision: simple box over nave
  C.box('physics',(xc,(base+yr)/2,(zmin+zmax)/2),(sx1-sx0,yr-base,zmax-zmin))
 # Courtyards between naves: glazed flat roofs (the covered plaza), slightly recessed.
 for i in range(N_NAVES-1):
  gx0=x0+i*(NAVE_W+NAVE_GAP)+NAVE_W; gx1=gx0+NAVE_GAP
  gap=largest(rect(gx0-.1,miny+3,gx1+.1,maxy-3).intersection(shell))
  if not gap.is_empty:
   A.sloped("vidrio_patio",gap,lambda x,z: base+5.2)
   A.beam("ladrillo",(gx0+.1,base+5.1,miny+3.2),(gx0+.1,base+5.1,maxy-3.2),.22,.3)
   A.beam("ladrillo",(gx1-.1,base+5.1,miny+3.2),(gx1-.1,base+5.1,maxy-3.2),.22,.3)
 # Flat roof at eaves level over chamfer slivers not covered by naves or courtyards.
 covered=union_all([nav for _,_,nav in strips if not nav.is_empty]+[rect(x0+i*(NAVE_W+NAVE_GAP)+NAVE_W-.1,miny+3,x0+i*(NAVE_W+NAVE_GAP)+NAVE_W+NAVE_GAP+.1,maxy-3) for i in range(N_NAVES-1)])
 leftover=shell.difference(covered.buffer(0.05))
 if not leftover.is_empty:
  for g in getattr(leftover,'geoms',[leftover]):
   if g.geom_type=='Polygon' and g.area>1: A.polygon('stone',g,ye-.02)
 # Cornice band at eaves along the exterior outline.
 oring=list(orient(shell,sign=1.).exterior.coords)
 for a,b in zip(oring,oring[1:]):
  if math.hypot(b[0]-a[0],b[1]-a[1])<.05: continue
  A.beam('stone',(a[0],ye+.06,a[1]),(b[0],ye+.06,b[1]),.3,.22)
 # Window rhythm on the two long outer faces (west of nave 1, east of nave 8).
 wx0=x0; wx1=x0+N_NAVES*(NAVE_W+NAVE_GAP)-NAVE_GAP
 windows_row(A,wx0,miny+2,maxy-2,base+2.0,-1)
 windows_row(A,wx1,miny+2,maxy-2,base+2.0,+1)
 # Brick pilaster strips between bays on the two long faces.
 for i in range(1+N_NAVES*3):
  z=miny+2+i*4.5
  for wx,sgn in ((wx0,-1),(wx1,+1)):
   A.box('ladrillo',(wx+sgn*.10,base+YEAVES/2,z),(.24,YEAVES,.7))
 # North gable ends: arched window per nave (brick arch over dark glass).
 zn=miny
 for i,(sx0,sx1,nav) in enumerate(strips):
  if nav.is_empty: continue
  xc=(sx0+sx1)/2
  A.face('glass',[(xc-1.5,base+2.6,zn+.06),(xc+1.5,base+2.6,zn+.06),(xc+1.5,base+5.2,zn+.06),(xc-1.5,base+5.2,zn+.06)],normal=(0,0,-1))
  # arch head: semicircle fan
  seg=8
  for k in range(seg):
   a0=math.pi*k/seg; a1=math.pi*(k+1)/seg
   p0=(xc-1.5*math.cos(a0),base+5.2+1.5*math.sin(a0),zn+.06)
   p1=(xc-1.5*math.cos(a1),base+5.2+1.5*math.sin(a1),zn+.06)
   A.face('glass',[(xc,base+5.2,zn+.06),p0,p1],normal=(0,0,-1))
   # brick ring around the arch
   q0=(xc-1.85*math.cos(a0),base+5.2+1.85*math.sin(a0),zn+.10)
   q1=(xc-1.85*math.cos(a1),base+5.2+1.85*math.sin(a1),zn+.10)
   A.face('ladrillo',[p0,q0,q1,p1],normal=(0,0,-1))
  # double-leaf dark door under the arch on the outermost gables
  if i in (0,N_NAVES-1):
   A.face('door',[(xc-1.1,base,zn+.05),(xc+1.1,base,zn+.05),(xc+1.1,base+2.5,zn+.05),(xc-1.1,base+2.5,zn+.05)],normal=(0,0,-1))
 # Public entrance (north face, centred between gable ends): the big curved
 # corten canopy of the 2009 rehab + corten fence wings + glass vestibule.
 ex,ez=(minx+maxx)/2,miny+1.0
 A.box('corten',(ex,base+4.9,ez-4.2),(22.0,.3,7.0))
 A.box('corten',(ex,base+5.25,ez-4.2),(22.4,.22,7.4))
 A.box('corten',(ex,base+4.45,ez-1.0),(22.0,.28,1.2))   # curved dip toward the door
 for cxx in (ex-9.5,ex-3.2,ex+3.2,ex+9.5):
  A.box('corten',(cxx,base+2.45,ez-6.8),(.5,4.9,.5))
 A.box('glass',(ex,base+2.4,ez+.55),(14.0,4.8,.4))
 A.face('door',[(ex-1.6,base,ez+.32),(ex+1.6,base,ez+.32),(ex+1.6,base+3.0,ez+.32),(ex-1.6,base+3.0,ez+.32)],normal=(0,0,-1))
 # corten fence wings flanking the entrance forecourt
 for sgn in (-1,1):
  A.box('corten',(ex+sgn*16.5,base+1.15,ez-4.5),(11.0,2.3,.25))
 return A,C,shell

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
