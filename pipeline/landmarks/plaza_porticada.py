"""Build the Plaza Porticada (Plaza de Pedro Velarde) colonnade square.

Run at any path: python pipeline/landmarks/plaza_porticada.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Real plaza: OSM relation 16328474 (porticoed square, 1940s herreriano). The in-game
open court follows the surveyed pedestrian polygon and the adjacent Catastro blocks.
The plaza keeps its original ground and routes; the arcade meshes contain only architecture.
"""
from __future__ import annotations
import json, math, struct
from collections import defaultdict
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare, dwithin, points
from shapely.geometry import LineString, Polygon, Point, box as rect
from shapely.geometry.polygon import orient

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "materiales"))
from canon import texture, STONE, SLATE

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
 'roof_dark':('7e8a98',.92,0,'pizarra'), 'roof_edge':('424a55',.89,0,None),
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

def terrace():
 arr=np.frombuffer((CH/'terrain_heightmap.bin').read_bytes(),dtype='<f4').reshape(101,101).copy()
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cx,cz=d['chunk_center_world_xz']
 ix0=int(round((X0-(cx-250))/5)); ix1=int(round((X1-(cx-250))/5))
 iz0=int(round((Z0-(cz-250))/5)); iz1=int(round((Z1-(cz-250))/5))
 arr[iz0:iz1+1,ix0:ix1+1]=LEVEL
 (CH/'terrain_heightmap.bin').write_bytes(arr.astype('<f4').tobytes())
 print('terraced',ix0,ix1,iz0,iz1)

@lru_cache(maxsize=1)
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
 # Keep the native ground and road. The old raised strip was detached from both.
 # Arcades are architectural geometry; no replacement carriageway is generated.
 ring=list(site.exterior.coords)
 for a,b in zip(ring,ring[1:]):
  a=np.asarray(a); b=np.asarray(b); v=b-a; L=float(np.linalg.norm(v)); dx,dz=v/L
  # The southern spur is the open passage out to the street, not a building face.
  if L>18.5 and min(a[1],b[1])>30.: continue
  nrm=(-dz,0.,dx); nx,nz=nrm[0],nrm[2]
  n=max(2,int(round(L/4.4))); ex,ez=(a+b)/2; yaw=math.atan2(-dz,dx)
  A.box('slate',(ex+nx*.8,LEVEL+6.20,ez+nz*.8),(L,.18,2.1),dy=yaw)
  A.box('liso',(ex+nx*1.6,LEVEL+5.2,ez+nz*1.6),(L,1.5,.5),dy=yaw)
  C.box('physics',(ex+nx*1.6,LEVEL+5.2,ez+nz*1.6),(L,1.5,.5),dy=yaw)
  pts=[a+v*i/n+np.array([nx,nz])*1.6 for i in range(n+1)]
  ens=ensemble_parts()
  portal_segs=[LineString([np.asarray(st)-ANCHOR,np.asarray(en)-ANCHOR]) for _,st,en,_,_ in PORTALS.values()]
  tx,tz=v/L
  for (p0,p1) in zip(pts,pts[1:]):
   mx,mz=(p0+p1)/2
   arch_ring(A,C,(mx,LEVEL+2.85,mz),(L/n-1.1)/2,LEVEL+2.85,nrm)
   behind=Point(float(mx-nx*2.8),float(mz-nz*2.8))
   if any(poly.distance(behind)<0.5 for _,_,_,poly in ens): continue
   if any(seg.distance(Point(mx,mz))<3.0 for seg in portal_segs): continue
   bx,bz=mx-nx*1.6,mz-nz*1.6
   ring_pt=Point(float(bx),float(bz))
   depth=3.0
   for npoly in non_ensemble_parts():
    depth=min(depth,float(npoly.distance(ring_pt))-0.35)
   depth=max(0.0,depth)
   r0=(bx-tx*(L/n)/2,bz-tz*(L/n)/2); r1=(bx+tx*(L/n)/2,bz+tz*(L/n)/2)
   w0=(r0[0]-nx*depth,LEVEL,r0[1]-nz*depth); w1=(r1[0]-nx*depth,LEVEL,r1[1]-nz*depth)
   A.face('tan',[w0,w1,(w1[0],LEVEL+5.2,w1[2]),(w0[0],LEVEL+5.2,w0[2])],normal=nrm)
   C.face('physics',[w0,w1,(w1[0],LEVEL+5.2,w1[2]),(w0[0],LEVEL+5.2,w0[2])],normal=nrm)
   A.face('liso',[(r0[0],LEVEL+5.15,r0[1]),(r1[0],LEVEL+5.15,r1[1]),w1[:1]+(LEVEL+5.15,)+w1[2:],w0[:1]+(LEVEL+5.15,)+w0[2:]],normal=(0,-1,0))
   if depth>1.0:
    gx,gz=bx-nx*(depth-0.03),bz-nz*(depth-0.03)
    A.face('glass',[(gx-tx*.95,LEVEL+.15,gz-tz*.95),(gx+tx*.95,LEVEL+.15,gz+tz*.95),(gx+tx*.95,LEVEL+3.4,gz+tz*.95),(gx-tx*.95,LEVEL+3.4,gz-tz*.95)],normal=nrm)
  for px,pz in pts:
   A.box('liso',(px,LEVEL+2.25,pz),(1.1,4.5,1.1)); C.box('physics',(px,LEVEL+2.25,pz),(1.1,4.5,1.1))
  A.beam('white',(pts[0][0],LEVEL+6.0,pts[0][1]),(pts[-1][0],LEVEL+6.0,pts[-1][1]),.62,.3)
 return A,C

WEST_FLANK_REF = "4827308VP3142F"


@lru_cache(maxsize=1)
def non_ensemble_parts():
 """Later infill (post-1950 or undated) that native facades still draw."""
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cx,cz=d['chunk_center_world_xz']
 out=[]
 for b in d['buildings']:
  year=str(b.get('year_built') or '')
  if b['ref_catastro']==WEST_FLANK_REF or (year.isdigit() and 1940<=int(year)<=1950): continue
  for pt in b['parts']:
   if pt['is_ground_or_courtyard']: continue
   poly=Polygon([(x+cx-ANCHOR[0],z+cz-ANCHOR[1]) for x,z in pt['outer_ring_local']]).buffer(0)
   out.append(poly)
 return out

@lru_cache(maxsize=1)
def ensemble_parts():
 """Post-fire ensemble parts plus the explicitly rebuilt west flank parcel."""
 d=json.loads((CH/'buildings_and_pois.json').read_text()); cx,cz=d['chunk_center_world_xz']
 out=[]
 for b in d['buildings']:
  year=str(b.get('year_built') or '')
  if b['ref_catastro']!=WEST_FLANK_REF and (not year.isdigit() or not 1940<=int(year)<=1950): continue
  for pt in b['parts']:
   if pt['is_ground_or_courtyard']: continue
   poly=Polygon([(x+cx-ANCHOR[0],z+cz-ANCHOR[1]) for x,z in pt['outer_ring_local']]).buffer(0)
   out.append((b['ref_catastro'],float(pt['base_elevation_m']),float(pt['height_m']),poly))
 return out


def ring_blocks():
 edge=surveyed_courtyard().exterior.buffer(3.0)
 grouped={}
 for ref,y0,h,poly in ensemble_parts():
  grouped.setdefault(ref,[]).append((y0,h,poly,edge.intersects(poly)))
 # A building with any part on the courtyard edge is a perimeter building: rebuild it whole.
 return [(ref,[(y0,h,poly) for y0,h,poly,_ in parts]) for ref,parts in grouped.items() if any(t for *_,t in parts)]

def open_arch(a, c, left, right, base, span, spring, depth, direction, height):
 # A capped arch profile, with paired fronts and vault. No geometry on the road.
 normal = norm(direction)
 t = norm(np.subtract(right,left))
 middle = (np.asarray(left) + right) / 2.
 outer = np.linalg.norm(np.subtract(right,left)) / 2.
 def vertex(u,h,d):
  x,z = middle + t*u + normal*d
  return (x,base+h,z)
 def emit(mat,v,n):
  a.face(mat,v,normal=n); c.face('physics',v,normal=n)
 ticks = np.linspace(-span, span, 25)
 levels = [spring + min(span,2.6)*math.sqrt(max(0.,1-(u/span)**2)) for u in ticks]
 for d,sg in ((0,-1),(depth,1)):
  n = (sg*normal[0],0,sg*normal[1])
  for u0,u1 in ((-outer,-span),(span,outer)):
   emit('liso',[vertex(u0,-.5,d),vertex(u1,-.5,d),vertex(u1,height,d),vertex(u0,height,d)],n)
  for u,v,y,z in zip(ticks,ticks[1:],levels,levels[1:]):
   emit('liso',[vertex(u,y,d),vertex(v,z,d),vertex(v,height,d),vertex(u,height,d)],n)
 for u,v,y,z in zip(ticks,ticks[1:],levels,levels[1:]):
  emit('liso',[vertex(u,y,0),vertex(v,z,0),vertex(v,z,depth),vertex(u,y,depth)],(0,-1,0))


PORTALS = {
 '4827325VP3142F': ('359817689', (-439.44,-23.61), (-450.38,-22.37), 2.38, 4.45),
 '4827314VP3142F': ('705232926', (-386.61,-29.54), (-375.26,-30.33), 1.97, 2.15),
}


# PNOA orthophoto + photographs from the courtyard and south entrance. Catastro
# supplies XZ only; its stepped attic collations are not measured eaves.
PORTICADA_SLOPES = {
 '08': ((3,4,6),20.8),
 '09': ((0,2,4),22.5),
 '14': ((1,2,4,5,7,8),20.8),
 '15': ((1,2,7,9),21.4),
 '17': ((1,6,10,13),21.6),
 '25': ((0,1,2,4,5,6),20.8),
}

def shell_top(ref,i,y):
 group,eave=PORTICADA_SLOPES[ref[5:7]]
 return eave if i in group else min(y,eave+1.5)

def faces_at_distance(poly):
 from py_straight_skeleton import compute_skeleton
 shell=orient(poly,1)
 try:
  sk=compute_skeleton(list(shell.exterior.coords)[:-1],[list(h.coords)[:-1] for h in shell.interiors])
  fs=[]
  for ids in sk.get_faces():
   coord=[(sk.nodes[i].position.x,sk.nodes[i].position.y) for i in ids[:-1]]
   t={v:sk.nodes[i].time for v,i in zip(coord,ids[:-1])}
   face=Polygon(coord)
   if not face.is_valid: raise ValueError('degenerate facet')
   for tri in constrained_delaunay_triangles(face).geoms:
    fs.append([(x,z,t[(x,z)]) for x,z in list(tri.exterior.coords)[:3]])
  total=sum(Polygon([(x,z) for x,z,_ in q]).area for q in fs)
  if abs(total-poly.area)>max(.1,poly.area*.001): raise ValueError('incomplete skeleton')
  return fs
 except (RuntimeError,ValueError,AssertionError,KeyError,ZeroDivisionError) as e:
  # Robust secondary form: triangulate concentric roof bands with the same
  # slope function. Works on residual slivers and complex light-well outlines.
  def tri(geom):
   out=[]
   for a in getattr(geom,'geoms',[geom]):
    if a.geom_type!='Polygon' or a.area<1e-5:continue
    for t in constrained_delaunay_triangles(a).geoms:
     out.append([(x,z,shell.boundary.distance(Point(x,z))) for x,z in list(t.exterior.coords)[:3]])
   return out
  print('Roof bands:',type(e).__name__,round(poly.area,2),str(e)[:100])
  fs=[]; last=shell
  for depth in (1.4,2.8,4.2,5.5,6.8):
   inner=shell.buffer(-depth,join_style='mitre')
   if inner.is_empty:break
   fs+=tri(last.difference(inner));last=inner
  fs+=tri(last)
  return fs

def pediment_bay(A,p,t,n,eave,w=1.8,central=False):
 # On the real building, little gabled stone dormers break the slate rim;
 # the centre bay is taller, with a stone relief and a triangular top.
 h=2.08 if central else 1.05; apex=3.03 if central else 1.56
 depth=3.9 if central else 2.35
 def v(x,y,d):
  X,Z=p+t*x+n*d; return (X,eave+y,Z)
 normout=(-n[0],0,-n[1]); half=w*.5
 A.face('liso',[v(-half,.02,0),v(half,.02,0),v(half,h,0),v(-half,h,0)],normal=normout)
 A.face('liso',[v(-half,h,0),v(half,h,0),v(0,apex,0)],normal=normout)
 for i in (-1,1):
  m=(i*t[0],0,i*t[1]); x=i*half
  A.face('liso',[v(x,.02,0),v(x,.02,depth),v(x,h+.05,depth),v(x,h,0)],normal=m)
  A.face('roof_dark',[v(x,h+.06,-.12),v(x,h+.06,depth),v(0,apex+.06,depth),v(0,apex+.06,-.12)],normal=(i*t[0]*.57,.83,i*t[1]*.57))
  A.beam('liso',v(x*1.08,h+.045,-.18),v(0,apex+.065,-.18),.11,.13)
 if central:
  A.disc('stone',v(0,1.33,-.035),.45,normout)
  A.beam('stone',v(-half,.44,-.08),v(half,.44,-.08),.15,.23)
 else:
  a=half*.57
  A.face('glass',[v(-a,.27,-.023),v(a,.27,-.023),v(a,h-.15,-.023),v(-a,h-.15,-.023)],normal=normout)
  A.beam('liso',v(0,.27,-.052),v(0,h-.15,-.052),.07,.09)

def roof_set(A,ref,parts):
 key=ref[5:7]; indices,eave=PORTICADA_SLOPES[key]
 group=[q for i,(_,_,q) in enumerate(parts) if i in indices]
 # Join centimetre-scale cadastral seams, leaving verified internal courts open.
 territory=union_all(group).buffer(.105,join_style='mitre').simplify(.24,preserve_topology=True)
 regions=[p for p in getattr(territory,'geoms',[territory]) if p.area>5]
 court=surveyed_courtyard(); nfaces=0; dormers=0
 for p in regions:
  for i,tr in enumerate(faces_at_distance(p)):
   v=[(x,eave+.035+min(5.35,d*.72),z) for x,z,d in tr]
   normal=np.cross(np.subtract(v[1],v[0]),np.subtract(v[2],v[0])); normal=normal if normal[1]>=0 else -normal
   if normal[1]<1e-8:continue
   dx,dz=normal[0],normal[2]; ll=math.hypot(dx,dz)
   uv=[((x*dz-z*dx)/(ll*2.25),(z*dz+x*dx)/(ll*2.25)) if ll>.001 else (x/2.25,z/2.25) for x,y,z in v]
   A.face('roof_dark',v,uv=uv,normal=normal); nfaces+=1
  for ring in [orient(p,1).exterior,*orient(p,1).interiors]:
   for a,b in zip(ring.coords,list(ring.coords)[1:]):
    a,b=np.array(a),np.array(b); d=b-a; L=np.linalg.norm(d)
    if L<.32:continue
    t=d/L; n=np.array([-t[1],t[0]]); m=(a+b)*.5
    A.beam('stone',(*a[:1],eave-.12,a[1]),(*b[:1],eave-.12,b[1]),.30,.27)
    A.beam('roof_edge',(*a[:1],eave+.028,a[1]),(*b[:1],eave+.028,b[1]),.12,.14)
    courtyard=abs(court.exterior.distance(Point(m)))<2.7 and court.buffer(2.7).covers(Point(m-n))
    southern=key in ('15','17') and m[1]>48 and n[1]<-.6
    if not (courtyard or southern) or L<7.3:continue
    count=max(1,round(L/4.7)); ticks=[(j+.5)*L/count for j in range(count)]
    main=key=='09' and m[1]>-24 and L>20
    if main:
     ticks=[L*.25,L*.35,L*.65,L*.75]
     c=a+t*L*.5+n*.33; pediment_bay(A,c,t,n,eave+.23,2.65,True)
    for u in ticks:
     q=a+t*u+n*.55
     if not p.covers(Point(q+n*1.35)):continue
     pediment_bay(A,q,t,n,eave+.33,1.8 if main else 1.45)
     dormers+=1
 print('Roof',ref,nfaces,'facets;',dormers,'dormers')

def build_blocks(A,C,correction=True):
 # Rebuild the post-fire perimeter parcels from their complete part footprints.
 # The gallery and upper window bays are modeled as architectural geometry.
 court=surveyed_courtyard()
 gallery_buffer=court.buffer(2.5); internal_buffer=court.buffer(4.5)
 shells=[]
 for ref,parts in ring_blocks():
  for idx,(y0,h,poly) in enumerate(parts):
   y1=shell_top(ref,idx,y0+h) if correction else y0+h
   ring=list(orient(poly,sign=1.).exterior.coords)
   for a,b in zip(ring,ring[1:]):
    a,b=np.array(a),np.array(b); length=np.linalg.norm(b-a)
    if length<.05: continue
    t=(b-a)/length; n=np.array([t[1],0,-t[0]])
    def vert(u,y,offset=0.):
     x,z=a+t*u+n[[0,2]]*(offset+.055)
     return (x,y,z)
    def wall(u,v,y,z,off=0.):
     if v-u<.015 or z-y<.015: return
     pts=[vert(u,y,off),vert(v,y,off),vert(v,z,off),vert(u,z,off)]
     A.face('tan',pts,normal=n);C.face('physics',pts,normal=n)
    # Inner light-well faces inside the gallery zone duplicate a neighbouring
    # part's recessed gallery wall on the same line: open the ground floor so
    # the corridor runs continuous to that recessed wall.
    if np.dot(n[[0,2]], -(a+b)/2)<=0 and internal_buffer.covers(Point((a+b)/2)):
     behind_pt=Point(float((a[0]+b[0])/2+n[0]*4.0),float((a[1]+b[1])/2+n[2]*4.0))
     if any(opoly is not poly and opoly.distance(behind_pt)<0.5 for _,_,opoly in parts):
      wall(0,length,y0+5.2,y1)
      continue
    cut=None
    if ref in PORTALS:
     _,start,end,half,spring=PORTALS[ref]
     axis=norm(np.subtract(end,start)); local_start=np.asarray(start)-ANCHOR
     crossing=abs(float(np.dot(axis,t)))<.52
     if crossing and abs(np.dot((a+b)*.5-local_start,axis)-5.5)<6.1:
      # The perpendicular projection stays stable on subdivided jambs.
      perp=np.array([-axis[1],axis[0]]); denom=float(np.dot(t,perp))
      if abs(denom)>.5:
       u0=(-half-np.dot(a-local_start,perp))/denom
       u1=(half-np.dot(a-local_start,perp))/denom
       lo,hi=max(0.,min(u0,u1)),min(length,max(u0,u1))
       if hi-lo>.015: cut=(lo,hi)
    if cut:
     lo,hi=cut;wall(0,lo,y0,y1);wall(hi,length,y0,y1);wall(lo,hi,11.90,y1)
    else:
     q=(a+b)/2+n[[0,2]]*1.3
     gallery=length>=1.0 and np.dot(n[[0,2]], -(a+b)/2)>0 and gallery_buffer.covers(Point(q)) and y1-y0>6.5
     if gallery:
      wall(0,length,y0+5.2,y1)
      # The taller base of this parcel would leave a gap at the rear of the arcade.
      back_base=min(y0,LEVEL-.4) if ref==WEST_FLANK_REF else y0
      wall(0,length,back_base,y0+5.2,-3.06)
      A.face('liso',[vert(0,y0+5.2,-.06),vert(length,y0+5.2,-.06),vert(length,y0+5.2,-3.06),vert(0,y0+5.2,-3.06)],normal=(0,-1,0))
      for u in ((np.arange(max(1,round(length/3.1)))+.5)*length/max(1,round(length/3.1))):
       if ref==WEST_FLANK_REF and length<1.5: continue
       half=min(.95,u-.08,length-u-.08)
       A.face('glass',[vert(u-half,y0+.15,-3.03),vert(u+half,y0+.15,-3.03),vert(u+half,y0+3.4,-3.03),vert(u-half,y0+3.4,-3.03)],normal=n)
       A.beam('liso',vert(u-half,y0+3.45,-3.05),vert(u+half,y0+3.45,-3.05),.12)
     else:
      wall(0,length,y0,y1)
     if length>=(2.0 if ref==WEST_FLANK_REF else 2.35) and np.dot(n[[0,2]], -(a+b)/2)>0 and gallery_buffer.covers(Point(q)):
      for height in (y0+6.45,y0+9.65,y0+12.85,y0+16.05):
       if height+1.1>y1: break
       for u in ((np.arange(max(1,round(length/3.1)))+.5)*length/max(1,round(length/3.1))):
        A.face('glass',[vert(u-.47,height-.72,.03),vert(u+.47,height-.72,.03),vert(u+.47,height+.72,.03),vert(u-.47,height+.72,.03)],normal=n)
        A.beam('liso',vert(u-.61,height-.75,.075),vert(u+.61,height-.75,.075),.12)
   # A light-well keeps its lower service deck; slate replaces the old flat cap.
   if not correction or idx not in PORTICADA_SLOPES[ref[5:7]][0]: A.polygon('tan',poly,y1-.05)
  if correction: roof_set(A,ref,parts)
  shells.append(union_all([p for _,_,p in parts]).buffer(.6))
 return shells


def connecting_portals(A,C):
 for _,start,end,half,spring in PORTALS.values():
  t=norm(np.subtract(end,start)); u=np.array([-t[1],t[0]])
  depth=np.linalg.norm(np.subtract(end,start)); start=np.asarray(start)-ANCHOR
  # Minor slope between the sidewalk and the two mouths is the native road's.
  y=5.40 if half>2 else 5.02
  left,right=start-u*(half+.69), start+u*(half+.69)
  open_arch(A,C,left,right,y,half,spring,depth,t,spring+min(half,2.6)+1.08 if half>2 else 11.5)


def trim_east_portal():
 # Remove only the two transverse end walls of the mapped eastern passage.
 # This keeps the stock roof, jambs and every other building intact.
 data=json.loads((CH/'buildings_and_pois.json').read_text())
 row=next(b for b in data['buildings'] if b['ref_catastro']=='4827314VP3142F')
 ring=np.asarray(next(q for q in row['parts'] if q['part_id'].endswith('_part9'))['outer_ring_local'])
 assert len(ring)==11
 ends=[LineString([ring[a],ring[b]]).buffer(.064,cap_style='square') for a,b in ((0,5),(6,8))]
 sides=[LineString([ring[a],ring[b]]).buffer(.064,cap_style='square') for a,b in ((0,6),(5,8))]
 path=CH/'buildings_mesh.bin'; src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src)
 assert (magic,ver)==(b'GTAB',2)
 at=12; out=bytearray(src[:12]); removed=0
 for group in range(count):
  nv,ni=struct.unpack_from('<II',src,at); at+=8
  vs=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
  xyz=src[at:at+24*nv]; at+=24*nv
  ind=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3); at+=ni*4
  cut=np.zeros(len(ind),dtype=bool)
  if group in (5,9):
   for line in ends: cut|=intersects_xy(line,vs[:,0],vs[:,2])[ind].all(axis=1)
   for line in sides: cut&=~intersects_xy(line,vs[:,0],vs[:,2])[ind].all(axis=1)
  clean=ind[~cut]; removed+=int(cut.sum())
  out+=struct.pack('<II',nv,clean.size)+xyz+clean.astype('<i4').tobytes()
 assert at==len(src) and removed in (0,28),removed
 if removed: path.write_bytes(out)
 print('East portal end-wall triangles removed:',removed)

def trim_replaced_buildings():
 """Remove attributable native triangles only; preserve touching parcels' geometry."""
 data=json.loads((CH/'buildings_and_pois.json').read_text())
 refs={ref for ref,_ in ring_blocks()}
 parts=[]
 for b in data['buildings']:
  for part in b['parts']:
   if not part['is_ground_or_courtyard']:
    outline=Polygon(part['outer_ring_local']).buffer(0).boundary
    parts.append((b['ref_catastro'] in refs,outline,part['foundation_bottom_y_m'],part['base_elevation_m']+part['height_m']))
 path=CH/'buildings_mesh.bin'; src=path.read_bytes()
 assert struct.unpack_from('<4sII',src)==(b'GTAB',2,12)
 at=12; out=bytearray(src[:12]); removed=0
 for _ in range(12):
  nv,ni=struct.unpack_from('<II',src,at); at+=8
  vertices=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
  attrs=src[at:at+24*nv]; at+=24*nv
  tris=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3); at+=ni*4
  pos=vertices[tris]; lo=pos[:,:,1].min(axis=1); hi=pos[:,:,1].max(axis=1)
  xz=points(pos[:,:,[0,2]])
  owned=np.zeros(len(tris),dtype=bool); other=owned.copy()
  # Each native wall triangle includes either the top or foundation bottom.
  # Roof triangles have all vertices on the footprint boundary at the top.
  eps=.002
  for replaced,boundary,bottom,top in sorted(parts,key=lambda item:not item[0]):
   possible=(lo>=bottom-eps)&(hi<=top+eps)&((abs(hi-top)<eps)|(abs(lo-bottom)<eps))
   if not replaced: possible&=owned
   ids=np.flatnonzero(possible)
   (owned if replaced else other)[ids[dwithin(boundary,xz[ids],eps).all(axis=1)]]=True
  cut=owned&~other; clean=tris[~cut]; removed+=int(cut.sum())
  out+=struct.pack('<II',nv,clean.size)+attrs+clean.tobytes()
 assert at==len(src) and removed in (0,275,2864),removed
 if removed: path.write_bytes(out)
 print('Native Porticada triangles removed:',removed)

def repair_west_gallery_paving():
 """Extend the existing west paving to its gallery wall, replacing its inner skirts."""
 import hashlib
 path=CH/'pedestrian_mesh.bin'; src=path.read_bytes()
 digest=hashlib.sha256(src).hexdigest()
 if digest=='f85d0578d883dc383c2cdf704e760f4061b2547560289f06438da30995686ef2': return
 assert digest=='a208e05ac19e3a96a1a7bb5b121122b9e0f2d41215b4c6389974f1d35142b035', 'Unexpected Porticada pedestrian mesh'
 magic,ver,groups,n,m=struct.unpack_from('<4sIIII',src)
 assert (magic,ver,groups)==(b'GTAP',2,1)
 pos=np.frombuffer(src,'<f4',3*n,20).reshape(n,3)
 normals=np.frombuffer(src,'<f4',3*n,20+12*n).reshape(n,3)
 colors=np.frombuffer(src,'<f4',4*n,20+24*n).reshape(n,4)
 tris=np.frombuffer(src,'<i4',m,20+40*n).reshape(-1,3)
 assert 20+40*n+4*m==len(src)
 add_pos=[]; add_normal=[]; add_color=[]; add_tris=[]; removed=set()
 def face(a,b,c,color,up=False):
  normal=np.cross(c-a,b-a); mag=np.linalg.norm(normal)
  if mag<1e-6: return
  if up and normal[1]<0: b,c=c,b; normal=-normal
  k=n+len(add_pos)
  add_pos.extend((a,b,c)); add_normal.extend([normal/mag]*3); add_color.extend([color]*3)
  add_tris.append((k,k+1,k+2))
 terrain=(CH/'terrain_mesh.bin').read_bytes()
 _,_,gw,gh=struct.unpack_from('<4sIII',terrain)
 grid=np.frombuffer(terrain,'<f4',3*gw*gh,16).reshape(gh,gw,3)
 def ground(x,z):
  u,v=(x+250.)/5.,(z+250.)/5.
  i,j=int(u),int(v); u-=i; v-=j
  a,b=grid[j,i:i+2,1]; c,d=grid[j+1,i:i+2,1]
  return a+(b-a)*u+(d-b)*v if u>=v else a+(c-a)*v+(d-c)*u
 # These are the exact upper boundary vertices, not the coarser skirt vertices.
 # Use them at the seam so the original height variations and tessellation match.
 runs=(
  ([661,565,460,461,462,463,464,459,318,319], range(3095,3109)),
  ([358,292,290,291], range(2877,2881)),
 )
 for ids,skirts in runs:
  left=pos[ids]
  removed.update(skirts)
  # Both strips terminate behind their rear wall; neither crosses the street.
  right=left+np.array([-3.85,0.,.372],dtype=np.float32)
  for q in right: q[1]=max(q[1],ground(q[0],q[2])+.045)
  top_color=np.array([.85,.77,.66,1.],dtype=np.float32)
  edge_color=np.array([.61,.55,.47,1.],dtype=np.float32)
  down=np.array([0.,.65,0.],dtype=np.float32)
  for a,b,c,d in zip(left,left[1:],right,right[1:]):
   face(a,b,d,top_color,True); face(a,d,c,top_color,True)
   face(c,d,c-down,edge_color); face(d,d-down,c-down,edge_color)
  for a,c in ((left[0],right[0]),(right[-1],left[-1])):
   face(a,c,a-down,edge_color); face(c,c-down,a-down,edge_color)
 keep=np.ones(len(tris),dtype=bool); keep[list(removed)]=False
 out_tris=np.concatenate((tris[keep],add_tris)).astype('<i4')
 out=(struct.pack('<4sIIII',magic,ver,groups,n+len(add_pos),out_tris.size)
      +np.concatenate((pos,add_pos)).astype('<f4').tobytes()
      +np.concatenate((normals,add_normal)).astype('<f4').tobytes()
      +np.concatenate((colors,add_color)).astype('<f4').tobytes()+out_tris.tobytes())
 assert len(removed)==18
 path.write_bytes(out)
 print('West gallery paving:',len(removed),'old skirt faces removed,',len(add_tris),'replacement faces')

def zone_files():
 zdir=ROOT/'assets/mapa/zonas/centro/plaza_porticada'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"centro/plaza_porticada","nombre":"Plaza Porticada (Plaza de Pedro Velarde)","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"plaza_porticada","asset_id":"plaza_porticada","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"is_building":True,"collision_asset_id":"plaza_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['plaza_porticada']='assets/biblioteca/local/centro/plaza_porticada/modelos/plaza_porticada.glb'
 m['plaza_colision']='assets/biblioteca/local/centro/plaza_porticada/modelos/plaza_colision.glb'
 if idx!=json.loads(ipath.read_text()): ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'centro/plaza_porticada' not in zi['zonas']: zi['zonas'].append('centro/plaza_porticada')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('plaza zone items:',len(items))

def main():
 import argparse
 parser=argparse.ArgumentParser(); parser.add_argument('--trim-east-portal',action='store_true'); parser.add_argument('--trim-replaced-buildings',action='store_true'); parser.add_argument('--repair-west-gallery-paving',action='store_true'); opts=parser.parse_args()
 if opts.repair_west_gallery_paving: repair_west_gallery_paving()
 if opts.trim_east_portal: trim_east_portal()
 if opts.trim_replaced_buildings: trim_replaced_buildings()
 outdir=ROOT/'assets/biblioteca/local/centro/plaza_porticada/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 A,C=build()
 # Adjacent custom shells continue replacing the original cadastral duplicate.
 # Roof revisions only affect the visual model; physics remains as previously tested.
 build_blocks(A,Mesh())
 build_blocks(Mesh(),C,correction=False)
 connecting_portals(A,C)
 imgs=pngs()
 glb(outdir/'plaza_porticada.glb',A,imgs,'gta_santander: Plaza Porticada')
 glb(outdir/'plaza_colision.glb',C,imgs,'gta_santander: Plaza Porticada (colision)')
 zone_files()
 (ROOT/'game/landmarks/plaza_porticada').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/plaza_porticada/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'OSM relation 16328474 (Plaza de Pedro Velarde)'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
