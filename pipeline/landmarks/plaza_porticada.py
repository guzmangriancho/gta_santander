"""Build the Plaza Porticada (Plaza de Pedro Velarde) colonnade square.

Run at any path: python pipeline/landmarks/plaza_porticada.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Real plaza: OSM relation 16328474 (porticoed square, 1940s herreriano). The in-game
open court follows the surveyed pedestrian polygon and the adjacent Catastro blocks.
The continuous plaza paving covers the central routing line without changing terrain or navigation.
"""
from __future__ import annotations
import json, math, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import Polygon, Point, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_28_11'
ANCHOR = np.array([-419.0, -23.0])          # world XZ anchor = plaza centre
X0,X1,Z0,Z1 = -437.0,-401.0,-40.0,-6.0      # the open void (world)
LEVEL = 5.10                                # terrace design level
MATS = {
 'facade':('e9dfc2',.9,0,'sillar'), 'liso':('e9dfc2',.9,0,'sillar_liso'),
 'white':('f2efe6',.88,0,None),
 'slate':('c9ced4',.85,.04,'pizarra'), 'glass':('2e3a3d',.5,.3,None),
 'door':('4a3b2c',.8,.05,None), 'hierro':('23262b',.7,.4,None),
 'stone':('cfc5ae',.92,0,'stone'),
 'oca':('dcbf8f',.9,0,'sillar_oca'), 'tan':('d6c4a0',.95,0,'sillar_liso'),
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
 # Ochre kit ashlar with window (Plaza Porticada ring blocks).
 im=Image.new('RGB',(256,256),(226,203,157)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(196,172,128),width=2)
  d.line((0,yy,255,yy),fill=(196,172,128),width=2)
 d.rectangle((80,52,176,214),fill=(232,214,172))
 d.rectangle((88,60,168,206),fill=(74,88,96))
 for i in range(1,4): d.line((88+i*20,60,88+i*20,206),fill=(232,214,172),width=4)
 for i in range(1,4): d.line((88,60+i*36,168,60+i*36),fill=(232,214,172),width=4)
 d.rectangle((74,214,182,226),fill=(206,182,140))
 out['sillar_oca']=im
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

def terrace():
 arr=np.frombuffer((CH/'terrain_heightmap.bin').read_bytes(),dtype='<f4').reshape(101,101).copy()
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cx,cz=d['chunk_center_world_xz']
 ix0=int(round((X0-(cx-250))/5)); ix1=int(round((X1-(cx-250))/5))
 iz0=int(round((Z0-(cz-250))/5)); iz1=int(round((Z1-(cz-250))/5))
 arr[iz0:iz1+1,ix0:ix1+1]=LEVEL
 (CH/'terrain_heightmap.bin').write_bytes(arr.astype('<f4').tobytes())
 print('terraced',ix0,ix1,iz0,iz1)

def surveyed_courtyard():
 # OSM 16328474 includes the southern entrance apron. Use the inner court's
 # five wall runs (north/east/west plus either side of the open south entrance).
 data=json.loads((CH/'pedestrian_zones.json').read_text())
 center=np.asarray(data['chunk_center_world_xz'])-ANCHOR
 site=max((a for a in data['areas'] if a['osm_id']=='16328474'),key=lambda a: Polygon(a['outer_ring_local']).area)
 outline=orient(Polygon(np.asarray(site['outer_ring_local'])+center).simplify(1.0),sign=1.)
 return outline

def build():
 A=Mesh(); C=Mesh()
 site=surveyed_courtyard()
 # Render the inner court as continuous paving, as in the Cantabrian ortho.
 # Its OSM living_street is a routable line across the square, not an asphalt strip.
 # Cover only the courtyard portion at the actual road level. Do not alter routing.
 road=json.loads((CH/'road_graph.json').read_text())
 c=np.asarray(road['chunk_center_world_xz'])-ANCHOR
 from shapely.geometry import LineString
 for r in road['edges']:
  if str(r.get('osm_id'))!='4340007': continue
  pts=r['spline_points_local']
  line=LineString([(x+c[0],z+c[1]) for x,y,z in pts]); strip=line.buffer(3.9).intersection(site)
  for poly in getattr(strip,'geoms',[strip]):
   if not isinstance(poly,Polygon) or poly.area<.1: continue
   A.polygon('stone',poly,max(p[1] for p in pts)+.18)
 # Put covered arcades against the inner facades, never across the access.

 ring=list(site.exterior.coords)
 for a,b in zip(ring,ring[1:]):
  a=np.asarray(a); b=np.asarray(b); v=b-a; L=float(np.linalg.norm(v)); dx,dz=v/L
  # The southern spur is the open passage out to the street, not a building face.
  if L>18.5 and min(a[1],b[1])>30.: continue
  nrm=(-dz,0.,dx); nx,nz=nrm[0],nrm[2]
  n=max(2,int(round(L/4.4))); ex,ez=(a+b)/2; yaw=math.atan2(-dz,dx)
  A.box('slate',(ex+nx*.8,LEVEL+6.05,ez+nz*.8),(L,.18,2.1),dy=yaw)
  A.box('facade',(ex+nx*1.6,LEVEL+5.2,ez+nz*1.6),(L,1.5,.5),dy=yaw)
  C.box('physics',(ex+nx*1.6,LEVEL+5.2,ez+nz*1.6),(L,1.5,.5),dy=yaw)
  pts=[a+v*i/n+np.array([nx,nz])*1.6 for i in range(n+1)]
  for px,pz in pts:
   A.box('facade',(px,LEVEL+2.25,pz),(1.1,4.5,1.1)); C.box('physics',(px,LEVEL+2.25,pz),(1.1,4.5,1.1))
  for (p0,p1) in zip(pts,pts[1:]):
   mx,mz=(p0+p1)/2
   arch_ring(A,C,(mx,LEVEL+2.85,mz),(L/n-1.1)/2,LEVEL+2.85,nrm)
  A.beam('white',(pts[0][0],LEVEL+6.0,pts[0][1]),(pts[-1][0],LEVEL+6.0,pts[-1][1]),.5,.3)
 return A,C

def ring_blocks():
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cx,cz=d['chunk_center_world_xz']
 void=rect(X0-ANCHOR[0],Z0-ANCHOR[1],X1-ANCHOR[0],Z1-ANCHOR[1]).buffer(1.5)
 out=[]
 for b in d['buildings']:
  parts=[]
  for pt in b['parts']:
   poly=Polygon([(x+cx-ANCHOR[0],z+cz-ANCHOR[1]) for x,z in pt['outer_ring_local']]).buffer(0)
   if poly.intersects(void):
    parts.append((float(pt['base_elevation_m']),float(pt['height_m']),poly))
  if parts: out.append((b['ref_catastro'],parts))
 return out

def build_blocks(A,C):
 from shapely.geometry import Point as _Pt
 void=rect(X0-ANCHOR[0],Z0-ANCHOR[1],X1-ANCHOR[0],Z1-ANCHOR[1])
 shells=[]
 for ref,parts in ring_blocks():
  for y0,h,poly in parts:
   y1=y0+h
   ring=list(orient(poly,sign=1.).exterior.coords)
   for a,b in zip(ring,ring[1:]):
    a,b=np.array(a),np.array(b)
    if np.linalg.norm(b-a)<.05: continue
    n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
    mxz=_Pt((a[0]+b[0])/2+n[0]*2.0,(a[1]+b[1])/2+n[2]*2.0)
    mat='oca' if void.buffer(12).contains(mxz) else 'tan'
    pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
    uv=[(a[0]/3.2,y0/3.2),(b[0]/3.2,y0/3.2),(b[0]/3.2,y1/3.2),(a[0]/3.2,y1/3.2)]
    A.face(mat,pts,uv,normal=n)
    C.face('physics',pts,normal=n)
   A.polygon('tan',poly,y1-.05)
  shells.append(union_all([p for _,_,p in parts]).buffer(.6))
 return shells

def trim_blocks(shells_local):
 from shapely import affinity
 cc=json.loads((CH/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 zone=union_all([affinity.translate(s,xoff=float(ANCHOR[0]-cc[0]),yoff=float(ANCHOR[1]-cc[1])) for s in shells_local]).buffer(.055)
 prepare(zone); removed=0
 path=CH/'buildings_mesh.bin'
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
 assert removed>100,removed
 print('Removed ring-block faces:',removed)

def zone_files():
 zdir=ROOT/'assets/mapa/zonas/centro/plaza_porticada'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/plaza_porticada","nombre":"Plaza Porticada (Plaza de Pedro Velarde)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"plaza_porticada","asset_id":"plaza_porticada","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"plaza_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['plaza_porticada']='assets/biblioteca/local/centro/plaza_porticada/modelos/plaza_porticada.glb'
 m['plaza_colision']='assets/biblioteca/local/centro/plaza_porticada/modelos/plaza_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/plaza_porticada' not in zi['zonas']: zi['zonas'].append('centro/plaza_porticada')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('plaza zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/centro/plaza_porticada/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 A,C=build()
 # Adjacent custom shells continue replacing the original cadastral duplicate.
 build_blocks(A,C)
 imgs=pngs()
 glb(outdir/'plaza_porticada.glb',A,imgs,'gta_santander: Plaza Porticada')
 glb(outdir/'plaza_colision.glb',C,imgs,'gta_santander: Plaza Porticada (colision)')
 zone_files()
 (ROOT/'game/landmarks/plaza_porticada').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/plaza_porticada/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'OSM relation 16328474 (Plaza de Pedro Velarde)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
