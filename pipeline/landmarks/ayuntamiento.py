"""Build the Casa Consistorial (Ayuntamiento de Santander) from Catastro 4627501VP3142F.

Run at any path: python pipeline/landmarks/ayuntamiento.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Design per reference photo (Commons, Santander.Ayuntamiento.jpg, 2005): cream ornate
modernista facade facing the plaza (SOUTH - the Plaza del Ayuntamiento lies south of the
building, per PNOA orthophoto), rusticated ground floor with round arches,
grand central portal + balcony + Spanish flag, clock gable with the coat of arms,
side gables with oculi, balustrade with pinnacles.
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
CH = ROOT/'data/processed/world/chunks/c_27_11'
CHUNKS_TRIM = ['c_27_11']
REF = '4627501VP3142F'
ALL_PARTS = None
ANCHOR = np.array([-716.0, -38.0])          # world XZ anchor = building centre
MATS = {
 'facade':('e9dfc2',.9,0,'sillar'), 'liso':('e9dfc2',.9,0,'sillar_liso'),
 'white':('f2efe6',.88,0,None),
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
 print('Removed ayuntamiento extrusion faces:',removed)

def front_edge(parts):
 # The plaza facade = the south-facing edge chain of the tallest part: the real
 # Casa Consistorial's monumental front faces the Plaza del Ayuntamiento, which
 # lies SOUTH of the building (PNOA orthophoto). The chain is split into ~6-10m
 # segments where the lower parts meet, so keep short edges. Returns
 # (span, a, b, outward_normal, boundary) with a..b along the facade direction.
 pid,y0,h,poly=max(parts,key=lambda q:q[1]+q[2])
 ring=list(orient(poly,sign=1.).exterior.coords)
 edges=[]
 for a,b in zip(ring,ring[1:]):
  dx,dz=b[0]-a[0],b[1]-a[1]; L=math.hypot(dx,dz)
  if L<4: continue
  n=norm(np.array([dz,0,-dx]))
  if n[2]>.5: edges.append((np.array(a),np.array(b),L,n))
 Lmax=max(e[2] for e in edges)
 d=next(norm(e[1]-e[0]) for e in edges if e[2]==Lmax)
 pts=[p for e in edges for p in (e[0],e[1])]
 pr=[float(np.dot(p,d)) for p in pts]
 a=pts[int(np.argmin(pr))]; b=pts[int(np.argmax(pr))]
 span=float(np.dot(b,d)-np.dot(a,d))
 n_out=norm(np.array([d[1],0,-d[0]]))
 if n_out[2]<0: n_out=-n_out
 return span,a,b,n_out,poly.boundary,y0+h

def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 for pid,y0,h,poly in parts:
  y1=y0+h
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   uv=[(a[0]/3.2,y0/3.2),(b[0]/3.2,y0/3.2),(b[0]/3.2,y1/3.2),(a[0]/3.2,y1/3.2)]
   A.face('facade',pts,uv,normal=n)
   C.face('physics',pts,normal=n)
  A.polygon('slate',poly,y1-.05)
  for a,b in zip(ring,ring[1:]):
   if math.hypot(b[0]-a[0],b[1]-a[1])<.05: continue
   A.beam('white',(a[0],y1+.25,a[1]),(b[0],y1+.25,b[1]),.35,.25)
 fl,ea,eb,fn,bnd,ftop_front=front_edge(parts)
 el=norm(eb-ea)
 base=min(y0 for _,y0,_,_ in parts)
 ftop=ftop_front
 from shapely.geometry import Point as _Pt
 def at(t,off=0.):
  p=ea+el*(fl*t)
  q=bnd.interpolate(bnd.project(_Pt(p[0],p[1])))
  return np.array([q.x+fn[0]*off,q.y+fn[2]*off])
 dy=math.atan2(el[1],el[0])
 # Ground floor round arches along the front (recess + ring), skipping the portal bay.
 t=0.07
 while t<0.93:
  if abs(t-0.5)>0.07:
   c=at(t,0.45)
   A.box('glass',(c[0],base+2.0,c[1]),(2.6,4.0,.25),dy=dy)
   arch_ring(A,C,(at(t,0.5)[0],base+2.6,at(t,0.5)[1]),1.5,base+2.6,fn)
  t+=4.4/fl
 # Grand central portal: tall dark recess + big arch + balcony + flag.
 pc=at(0.5,0.5)
 A.box('door',(pc[0],base+3.4,pc[1]),(4.6,6.8,.4),dy=dy)
 arch_ring(A,C,(pc[0],base+4.2,pc[1]),2.7,base+4.2,fn,depth=1.1)
 bc=at(0.5,1.15)
 A.box('stone',(bc[0],base+7.6,bc[1]),(5.4,.4,1.6),dy=dy)
 C.box('physics',(bc[0],base+7.6,bc[1]),(5.4,.4,1.6),dy=dy)
 A.beam('white',(bc[0]-el[0]*2.6,base+8.35,bc[1]-el[1]*2.6),(bc[0]+el[0]*2.6,base+8.35,bc[1]+el[1]*2.6),.18)
 A.beam('hierro',(bc[0],base+7.8,bc[1]),(bc[0],base+12.6,bc[1]),.1)
 fh=base+11.3
 for i,(mat,hh) in enumerate((('flagred',.35),('flagyellow',.7),('flagred',.35))):
  q0=(bc[0],fh,bc[1]); q1=(bc[0]+el[0]*2.4,fh,bc[1]+el[1]*2.4)
  A.face(mat,[q0,q1,(q1[0],fh-hh,q1[1]),(q0[0],fh-hh,q0[1])],normal=tuple(fn))
  A.face(mat,[q0,q1,(q1[0],fh-hh,q1[1]),(q0[0],fh-hh,q0[1])],normal=tuple(-fn)); fh-=hh
 # Clock gable at the centre top: stepped baroque gable + clock + coat of arms + pinnacles.
 gc=at(0.5,0.25)
 A.box('white',(gc[0],ftop+1.2,gc[1]),(7.4,2.4,.9),dy=dy)   # base panel
 A.box('white',(gc[0],ftop+2.9,gc[1]),(5.2,1.0,.85),dy=dy)  # stepped crown
 A.box('white',(gc[0],ftop+3.9,gc[1]),(3.4,1.0,.85),dy=dy)
 A.box('white',(gc[0],ftop+5.0,gc[1]),(2.0,1.2,.85),dy=dy)
 A.box('white',(gc[0],ftop+0.0,gc[1]),(10.0,.8,.5),dy=dy)   # CASA CONSISTORIAL band
 A.disc('white',(gc[0]+fn[0]*.55,ftop+1.3,gc[1]+fn[2]*.55),1.05,tuple(fn))  # clock face
 A.beam('hierro',(gc[0]+fn[0]*.62,ftop+1.3,gc[1]+fn[2]*.62),(gc[0]+fn[0]*.62,ftop+2.0,gc[1]+fn[2]*.62),.07)
 A.beam('hierro',(gc[0]+fn[0]*.62,ftop+1.3,gc[1]+fn[2]*.62),(gc[0]+fn[0]*.62+el[0]*.55,ftop+1.15,gc[1]+fn[2]*.62+el[1]*.55),.07)
 A.box('stone',(gc[0],ftop+6.3,gc[1]),(1.6,1.2,.7),dy=dy)   # coat of arms block
 A.box('white',(gc[0],ftop+7.2,gc[1]),(.8,.7,.6),dy=dy)     # crown
 for sx in (-3.4,3.4):
  A.box('white',(gc[0]+el[0]*sx,ftop+3.1,gc[1]+el[1]*sx),(.5,1.1,.5))
 # Side gables with oculi near the front corners.
 for t in (0.1,0.9):
  sc=at(t,0.25)
  A.box('white',(sc[0],ftop+.9,sc[1]),(5.0,1.8,.8),dy=dy)
  A.face('white',[(sc[0]-el[0]*2.5,ftop+1.8,sc[1]-el[1]*2.5),(sc[0]+el[0]*2.5,ftop+1.8,sc[1]+el[1]*2.5),(sc[0],ftop+3.0,sc[1])],normal=tuple(fn))
  A.disc('glass',(sc[0]+fn[0]*.45,ftop+1.0,sc[1]+fn[2]*.45),.75,tuple(fn))
  for sx in (-2.6,2.6):
   A.box('white',(sc[0]+el[0]*sx,ftop+2.2,sc[1]+el[1]*sx),(.45,.9,.45))
 # Balustrade + pinnacles along the front roofline.
 _pp=None
 for _t in [i/50 for i in range(1,50)]:
  _c=at(_t,0.3)
  if _pp is not None: A.beam('white',(float(_pp[0]),ftop+.55,float(_pp[1])),(float(_c[0]),ftop+.55,float(_c[1])),.3,.4)
  _pp=_c
 t=0.05
 while t<0.96:
  c=at(t,0.3)
  A.box('white',(c[0],ftop+.8,c[1]),(.4,.7,.4))
  t+=6.8/fl
 shell=union_all([p for _,_,_,p in parts]).buffer(1.0)
 return A,C,shell

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/centro/ayuntamiento'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/ayuntamiento","nombre":"Casa Consistorial (Ayuntamiento de Santander)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"ayuntamiento","asset_id":"ayuntamiento","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"ayuntamiento_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['ayuntamiento']='assets/biblioteca/local/centro/ayuntamiento/modelos/ayuntamiento.glb'
 m['ayuntamiento_colision']='assets/biblioteca/local/centro/ayuntamiento/modelos/ayuntamiento_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/ayuntamiento' not in zi['zonas']: zi['zonas'].append('centro/ayuntamiento')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('ayuntamiento zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/ayuntamiento/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 if not os.environ.get('NO_RESTORE'):
  for cid in CHUNKS_TRIM:
   pr=Path(f'/tmp/piq0/data/processed/world/chunks/{cid}/buildings_mesh.bin')
   if pr.exists(): (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(pr.read_bytes())
 A,C,shell=build()
 trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'ayuntamiento.glb',A,imgs,'gta_santander: Casa Consistorial (Ayuntamiento de Santander)')
 glb(outdir/'ayuntamiento_colision.glb',C,imgs,'gta_santander: Ayuntamiento (colision)')
 zone_files(shell)
 (ROOT/'game/landmarks/ayuntamiento').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/ayuntamiento/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 4627501VP3142F (Casa Consistorial, Plaza del Ayuntamiento)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
