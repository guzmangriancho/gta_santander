"""Build the Barrio Pesquero harbour front: marisqueria signs + awnings, quay
norays, and moored fishing boats (boniteros).

Run at any path: python pipeline/landmarks/barrio_pesquero.py
The restaurant door positions come from the chunk's ground-floor OSM POIs (Los
Peñucas, Los Trasmayos, La Cueva, La Gaviota, El Muelle, La Chulilla, Bodega
Chiqui, Casa Jose) on Catastro refs of chunk c_26_09; the darsena water line is
read from the terrain heightmap (sea level y=0).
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
CH = ROOT/'data/processed/world/chunks/c_26_09'
CHUNKS_TRIM = []
REF = ''
ALL_PARTS = None
ANCHOR = np.array([-1530.0, 1140.0])        # world XZ anchor = pesquero front
MATS = {
 'facade':('e9dfc2',.9,0,'sillar'), 'liso':('e9dfc2',.9,0,'sillar_liso'),
 'white':('f2efe6',.88,0,None),
 'slate':('c9ced4',.85,.04,'pizarra'), 'glass':('2e3a3d',.5,.3,None),
 'door':('4a3b2c',.8,.05,None), 'hierro':('23262b',.7,.4,None),
 'stone':('cfc5ae',.92,0,'stone'), 'taco':('9a5b40',.92,0,None),
 'lona_azul':('2b4a6f',.85,0,None), 'lona_verde':('2f5d40',.85,0,None),
 'lona_burdeos':('6e3138',.85,0,None), 'poste':('3a3f45',.7,.3,None),
 'casco':('f0ede4',.7,0,None), 'linea':('26518c',.7,0,None),
 'cabina':('f0ede4',.7,0,None), 'mastil':('8a7a5a',.8,0,None),
 'noray':('2e3236',.8,.2,None), 'physics':('ffffff',1.0,0,None),
}

SIGNOS=[
 ('sg_penucas','LOS PEÑUCAS',(43,58,85),(245,243,236)),
 ('sg_trasmayos','LOS TRASMAYOS',(43,58,85),(245,243,236)),
 ('sg_cueva','LA CUEVA',(110,49,56),(245,243,236)),
 ('sg_gaviota','LA GAVIOTA',(43,74,111),(245,243,236)),
 ('sg_muelle','EL MUELLE',(47,93,64),(245,243,236)),
 ('sg_chulilla','LA CHULILLA',(110,49,56),(245,243,236)),
 ('sg_chiqui','BODEGA CHIQUI',(43,58,85),(245,243,236)),
 ('sg_jose','CASA JOSÉ',(43,74,111),(245,243,236)),
]
for key,nombre,bg,fg in SIGNOS: MATS[key]=(('ffffff',.85,0,key))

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
 g=np.uint8(np.clip(np.random.default_rng(11).normal(200,6,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.97,g*.9],2).astype('uint8'))
 g=np.uint8(np.clip(np.random.default_rng(7).normal(88,5,(256,256)),0,255)); im=Image.fromarray(np.stack([g*.98,g,g*1.06],2).astype('uint8'))
 dd=ImageDraw.Draw(im)
 for x in range(0,256,32): dd.line((x,0,x,255),fill=(66,72,80),width=3)
 for y in range(0,256,42): dd.line((0,y,255,y),fill=(66,72,80),width=2)
 out['pizarra']=im
 # Marisqueria signs: one small canvas texture per restaurant name.
 try: fs=ImageFont.truetype('DejaVuSans-Bold.ttf',44)
 except: fs=ImageFont.load_default()
 for key,nombre,bg,fg in SIGNOS:
  im=Image.new('RGB',(512,96),bg); d=ImageDraw.Draw(im)
  d.rectangle((0,80,511,95),fill=tuple(max(0,c-25) for c in bg))
  d.text((256,44),nombre,font=fs,anchor='mm',fill=fg)
  out[key]=im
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
 print('Removed museo extrusion faces:',removed)

def curtain(A,C,a,b,y0,y1,n):
 # Stone plinth, terracotta band, iron-glass curtain with mullions, per wall edge.
 L=math.hypot(b[0]-a[0],b[1]-a[1])
 yp=y0+3.2
 for (ya,yb,mat) in ((y0,yp,'liso'),(yp,yp+.7,'taco'),(yp+.7,y1-.4,'glass'),(y1-.4,y1,'hierro')):
  pts=[(a[0],ya,a[1]),(b[0],ya,b[1]),(b[0],yb,b[1]),(a[0],yb,a[1])]
  A.face(mat,pts,normal=n); C.face('physics',pts,normal=n)
 d=1.1
 while d<L-.5:
  px=a[0]+(b[0]-a[0])/L*d; pz=a[1]+(b[1]-a[1])/L*d
  A.beam('hierro',(px,yp+.7,pz),(px,y1-.4,pz),.12,.18)
  d+=2.2

DOORS=[  # (sign key, world door x, z, awning canvas, y offset of the sign)
 ('sg_penucas',-1551.,1159.,'lona_azul',0.),
 ('sg_trasmayos',-1561.,1163.,'lona_verde',0.),
 ('sg_cueva',-1537.,1154.,'lona_burdeos',0.),
 ('sg_gaviota',-1517.,1147.,'lona_azul',0.),
 ('sg_muelle',-1525.,1220.,'lona_verde',0.),
 ('sg_chulilla',-1525.,1220.,'lona_burdeos',.7),
 ('sg_chiqui',-1495.,1208.,'lona_verde',0.),
 ('sg_jose',-1495.,1184.,'lona_azul',0.),
]
BOATS=[(-1610.,1099.5,14.),(-1570.,1089.5,14.),(-1530.,1079.5,14.),(-1490.,1069.5,14.)]

def boat():
 A=Mesh(); C=Mesh()
 # Bonitero ~12 m: hull from sections (white with a blue waterline band).
 secs=[(0.0,0.0,0.9),(0.15,1.6,1.15),(0.5,1.85,1.25),(0.85,1.5,1.15),(1.0,0.15,0.95)]
 L=12.0
 ring_prev=None
 for i in range(len(secs)-1):
  s0,w0,d0=secs[i]; s1,w1,d1=secs[i+1]
  r0=[(s0*L-L/2,d0,-w0),(s0*L-L/2,d0,w0),(s0*L-L/2,-.9,w0*.7),(s0*L-L/2,-.9,-w0*.7)]
  r1=[(s1*L-L/2,d1,-w1),(s1*L-L/2,d1,w1),(s1*L-L/2,-.9,w1*.7),(s1*L-L/2,-.9,-w1*.7)]
  for j in range(4):
   A.face('casco',[r0[j],r0[(j+1)%4],r1[(j+1)%4],r1[j]])
   C.face('physics',[r0[j],r0[(j+1)%4],r1[(j+1)%4],r1[j]])
  ring_prev=r1
 A.face('casco',list(reversed(ring_prev)),normal=(1,0,0))
 # deck + blue waterline band
 A.face('linea',[(-6.,.55,-1.5),(6.,.55,-1.55),(6.,-.2,-1.3),(-6.,-.2,-1.25)],normal=(0,0,-1))
 A.face('linea',[(-6.,.55,1.5),(-6.,-.2,1.25),(6.,-.2,1.3),(6.,.55,1.55)],normal=(0,0,1))
 A.box('casco',(0,1.05,0),(9.5,.3,2.6))          # deck
 A.box('cabina',(1.2,2.2,0),(2.6,2.0,2.0)); C.box('physics',(1.2,2.2,0),(2.6,2.0,2.0))
 A.face('glass',[(0.55,2.6,-1.01),(0.55,2.6,1.01),(0.55,3.0,1.01),(0.55,3.0,-1.01)],normal=(-1,0,0))
 A.box('casco',(1.2,3.3,0),(3.0,.25,2.2))
 A.beam('mastil',(-1.2,1.2,0),(-1.2,6.2,0),.14,.14); C.beam('physics',(-1.2,1.2,0),(-1.2,6.2,0),.14,.14)
 A.beam('mastil',(-1.2,5.9,0),(2.8,3.6,0),.1,.1)
 return A,C

def build():
 A=Mesh(); C=Mesh()
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cxz=d['chunk_center_world_xz']
 def edge_normal(pt):
  best=None
  for b in d['buildings']:
   for p in b['parts']:
    ring=[(x+cxz[0]-ANCHOR[0],z+cxz[1]-ANCHOR[1]) for x,z in p['outer_ring_local']]
    for a,b_ in zip(ring,ring[1:]+ring[:1]):
     a,b_=np.array(a),np.array(b_); dd=b_-a; L=np.linalg.norm(dd)
     if L<.05: continue
     t=float(np.clip((pt-a)@dd/(L*L),0,1)); proj=a+dd*t; dist=float(np.linalg.norm(proj-pt))
     if best is None or dist<best[0]:
      n=norm(np.array([dd[1],-dd[0]]))
      best=(dist,n)
  return best[1] if best else np.array([0.,0.,-1.])
 g=3.9  # terrain height along the restaurant row (sampled from the heightmap)
 for key,xw,zw,lona,dy in DOORS:
  pt=np.array([xw-ANCHOR[0],zw-ANCHOR[1]])
  n=edge_normal(pt)
  u=norm(np.array([n[1],-n[0]]))
  c=pt+n*.06
  # sign quad above the door (reads outward)
  n3=(n[0],0.,n[1])
  A.face(key,[(c[0]-u[0]*2.4,g+3.1+dy,c[1]-u[1]*2.4),(c[0]+u[0]*2.4,g+3.1+dy,c[1]+u[1]*2.4),
              (c[0]+u[0]*2.4,g+4.0+dy,c[1]+u[1]*2.4),(c[0]-u[0]*2.4,g+4.0+dy,c[1]-u[1]*2.4)],
         uv=[(0,1),(1,1),(1,0),(0,0)],normal=n3)
  # awning: sloped canvas + two posts
  ca=pt+n*.9
  A.face(lona,[(ca[0]-u[0]*2.6,g+2.35,ca[1]-u[1]*2.6),(ca[0]+u[0]*2.6,g+2.35,ca[1]+u[1]*2.6),
               (pt[0]+u[0]*2.6+n[0]*.15,g+3.05,pt[1]+u[1]*2.6+n[1]*.15),(pt[0]-u[0]*2.6+n[0]*.15,g+3.05,pt[1]-u[1]*2.6+n[1]*.15)],normal=n3)
  for sgn in (-1,1):
   px=ca[0]+u[0]*2.5*sgn; pz=ca[1]+u[1]*2.5*sgn
   A.cylinder('poste',(px,g,pz),.05,2.4,n=6); C.cylinder('physics',(px,g,pz),.07,2.4,n=6)
 # norays along the real quay lip (+1m contour of the darsena pocket, sampled)
 hm=np.fromfile(CH/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)
 def th(x,z):
  cxz2=d['chunk_center_world_xz']
  return float(hm[int(round((z-(cxz2[1]-250))/5)),int(round((x-(cxz2[0]-250))/5))])
 for i,xw in enumerate(np.arange(-1612.,-1483.,8.)):
  zw=1116.-(xw+1620.)*.25
  y0=th(xw,zw)
  A.cylinder('noray',(xw-ANCHOR[0],y0-.1,zw-ANCHOR[1]),.32,.85,n=10)
  C.cylinder('physics',(xw-ANCHOR[0],y0-.1,zw-ANCHOR[1]),.36,.9,n=10)
  A.cylinder('noray',(xw-ANCHOR[0],y0+.72,zw-ANCHOR[1]),.4,.18,n=10)
 shell=None
 return A,C,shell

def boat_files():
 outdir=ROOT/'assets/biblioteca/local/puerto/pesquero/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 A,C=boat(); imgs=pngs()
 glb(outdir/'barco_pesquero.glb',A,imgs,'gta_santander: barco pesquero (bonitero)')
 glb(outdir/'barco_colision.glb',C,imgs,'gta_santander: barco pesquero (colision)')

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/puerto/pesquero'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"puerto/pesquero","nombre":"Barrio Pesquero: marisquerias y darsena","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"pesquero_frente","asset_id":"pesquero_frente","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"pesquero_colision","collision_layer":4}]
 for i,(xw,zw,rot) in enumerate(BOATS):
  items.append({"id":f"barco_{i:02d}","asset_id":"barco_pesquero","pos_xz":[xw,zw],"y_offset":0.0,"rot_deg":rot,"scale":1,"snap_to_ground":False,"collision_asset_id":"barco_colision","collision_layer":4})
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 # paved quay apron over the grass fringe between the waterside road and the lip
 E=lambda xw:1116.-(xw+1620.)*.25
 xs=list(np.arange(-1613.,-1481.,16.75))
 outer=[[float(x),float(E(x)-0.5)] for x in xs]
 inner=[[float(x),float(E(x)+17.)] for x in reversed(xs)]
 sup={"items":[{"id":"muelle_pesquero","tipo":"poligono","poligono_xz":outer+inner,"material":"tex_baldosa","color":"#CFC8BD","y_offset":0.14,"repetir_u":None,"repetir_v":None}]}
 (zdir/'superficies.json').write_text(json.dumps(sup,ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['pesquero_frente']='assets/biblioteca/local/puerto/pesquero/modelos/pesquero_frente.glb'
 m['pesquero_colision']='assets/biblioteca/local/puerto/pesquero/modelos/pesquero_colision.glb'
 m['barco_pesquero']='assets/biblioteca/local/puerto/pesquero/modelos/barco_pesquero.glb'
 m['barco_colision']='assets/biblioteca/local/puerto/pesquero/modelos/barco_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'puerto/pesquero' not in zi['zonas']: zi['zonas'].append('puerto/pesquero')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('pesquero zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/puerto/pesquero/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 A,C,shell=build()
 imgs=pngs()
 glb(outdir/'pesquero_frente.glb',A,imgs,'gta_santander: Barrio Pesquero (frente marisquerias)')
 glb(outdir/'pesquero_colision.glb',C,imgs,'gta_santander: Barrio Pesquero (colision)')
 boat_files()
 zone_files(shell)
 (ROOT/'game/landmarks/barrio_pesquero').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/barrio_pesquero/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Barrio Pesquero: puerta OSM + darsena (sin recorte de extrusion)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
