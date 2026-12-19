"""Build the Palacio de la Magdalena landmark from Catastro 8034006VP3183C (parts 13-17).

Run at any path: python pipeline/landmarks/magdalena_palacio.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
Design: Gonzalez Riancho & Bringas, 1909-1911. Masonry with ashlar quoins, steep slate
roofs, two crenellated towers on the south facade, half-timbered gables and red dormers,
central gable with oval attic window, double-flight south staircase, flags on the main tower.
"""
from __future__ import annotations
import argparse, json, math, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import split
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_35_13'
CHUNKS_TRIM = ['c_34_13','c_35_13']
REF = '8034006VP3183C'
PALACE_PARTS = {'part13', 'part14', 'part15', 'part16', 'part17'}
ANCHOR = np.array([2827.0, -763.0])          # world XZ anchor for the GLB local frame
MATS = {
 'facade':('cfc5ae',.9,0,'sillar'), 'white':('f0ede2',.88,0,None),
 'stone':('d8d2c2',.92,0,'stone'), 'slate':('c9ced4',.85,.04,'pizarra'),
 'glass':('2e3a3d',.5,.3,None), 'madera':('7a2e25',.85,0,None),
 'entramado':('f2ede2',.9,0,'entramado'), 'door':('4a3b2c',.8,.05,None),
 'flagred':('c1512f',.88,0,None), 'flagyellow':('e3b73f',.88,0,None),
 'flagblue':('2a3f8f',.88,0,None), 'flagwhite':('eef0e6',.88,0,None),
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

def gable_roof(A,C,poly,y0,rise,mat='slate',over=.28,gable_mat='facade'):
 """Clip both roof pitches to the actual footprint and close the eaves."""
 co=list(poly.minimum_rotated_rectangle.exterior.coords)[:4]
 edges=[np.subtract(co[(i+1)%4],co[i]) for i in range(4)]
 axis=norm(max(edges,key=np.linalg.norm)); cross=np.array([-axis[1],axis[0]])
 center=np.mean(co,axis=0)
 shell=poly.buffer(over,join_style=2) if over else poly
 width=max(abs(np.dot(np.subtract(q,center),cross)) for q in shell.exterior.coords)
 length=max(np.linalg.norm(np.subtract(q,center)) for q in shell.exterior.coords)+5
 ridge=LineString([center-axis*length,center+axis*length])
 def top(x,z): return y0+rise*max(0.,1.-abs(np.dot(np.subtract((x,z),center),cross))/width)
 for shard in split(shell,ridge).geoms:
  for tri in constrained_delaunay_triangles(shard).geoms:
   roof=[(x,top(x,z),z) for x,z in list(tri.exterior.coords)[:3]]
   n=np.cross(np.subtract(roof[1],roof[0]),np.subtract(roof[2],roof[0])); n*=1 if n[1]>0 else -1
   A.face(mat,roof,normal=n); C.face('physics',roof,normal=n)
 ring=list(orient(poly,sign=1.).exterior.coords)
 for a,b in zip(ring,ring[1:]):
  d=np.subtract(b,a); n=(d[1],0,-d[0]); sa=np.dot(np.subtract(a,center),cross); sb=np.dot(np.subtract(b,center),cross)
  seg=[a,b] if sa*sb>=0 else [a,np.asarray(a)+d*sa/(sa-sb),b]
  for (x,z),(xx,zz) in zip(seg,seg[1:]):
   lower=[(x,y0-.035,z),(xx,y0-.035,zz)]; upper=[(xx,top(xx,zz),zz),(x,top(x,z),z)]
   A.face(gable_mat,lower+upper,normal=n); C.face('physics',lower+upper,normal=n)
 return top

def hip_roof(A,C,poly,y0,rise,mat='slate',over=.6):
 """Steep hip roof over a polygon: ridge along the long axis of its rotated bbox."""
 r=poly.minimum_rotated_rectangle
 co=list(orient(r,sign=1.).exterior.coords)[:4]
 e=[(np.array(co[i]),np.array(co[(i+1)%4])) for i in range(4)]
 l=[(np.linalg.norm(b-a),a,b) for a,b in e]
 l.sort(key=lambda t:-t[0]); L=l[0][0]; W=l[2][0]
 dirv=norm(l[0][2]-l[0][1]); c=Point(poly.centroid); cx,cz=c.x,c.y
 half_r=max(0.0,(L-W)/2)
 p1=np.array([cx,cz])-dirv*half_r; p2=np.array([cx,cz])+dirv*half_r
 yr=y0+rise
 A.beam(mat,(p1[0],yr,p1[1]),(p2[0],yr,p2[1]),.3)
 # two slopes + two hip triangles from the rotated-rect edges
 rect=[np.array(p) for p in co]
 def ridge_t(p):
  d=np.array([cx,cz])+dirv*np.clip(np.dot(p-np.array([cx,cz]),dirv),-half_r,half_r)
  return (d[0],yr,d[1])
 for a,b in e:
  a3=(a[0],y0,a[1]); b3=(b[0],y0,b[1])
  ra=ridge_t(a); rb=ridge_t(b)
  for tri in ([a3,b3,rb],[a3,rb,ra]):
   n=np.cross(np.subtract(tri[1],tri[0]),np.subtract(tri[2],tri[0]))
   if n[1]<0: n=-n
   A.face(mat,tri,normal=n); C.face('physics',tri,normal=n)
 # eaves: small overhang skirt
 for a,b in e:
  v=norm(b-a); n2=np.array([v[1],-v[0]])
  a2=a+n2*over; b2=b+n2*over
  A.face(mat,[(a[0],y0,a[1]),(a2[0],y0-.12,a2[1]),(b2[0],y0-.12,b2[1]),(b[0],y0,b[1])])

def crenellate(A,poly,y,mat='white'):
 ring=list(poly.exterior.coords)
 for a,b in zip(ring,ring[1:]):
  a,b=np.array(a),np.array(b); L=np.linalg.norm(b-a)
  if L<.5: continue
  v=norm(b-a)
  n=max(2,int(L/1.1))
  for i in range(n):
   p=a+v*(i+.5)*L/n
   A.box(mat,(p[0],y+.3,p[1]),(L/n*.55,.6,.3),dy=math.atan2(-v[1],v[0]))

def dormer(A,C,p,w,dy=0.):
 x,y,z=p
 A.box('madera',(x,y+1.1,z),(w,2.2,1.7),dy=dy)
 A.face('entramado',[(x-w/2-.02,y+2.2,z+.86),(x+w/2+.02,y+2.2,z+.86),(x,y+3.3,z+.86)],normal=(0,0,1))
 A.face('slate',[(x-w/2-.1,y+2.25,z+.9),(x,y+3.35,z+.9),(x,y+3.35,z-.9)],normal=(-1,.45,0))
 A.face('slate',[(x+w/2+.1,y+2.25,z+.9),(x,y+3.35,z-.9),(x,y+3.35,z+.9)],normal=(1,.45,0))
 A.box('glass',(x,y+1.15,z+.88),(w*.55,1.5,.07))

def pngs():
 rng=np.random.default_rng(417)
 out={}
 # Sandstone ashlar wall with the game's kit window language: white multi-pane vano, sill.
 im=Image.new('RGB',(256,256),(217,208,188)); d=ImageDraw.Draw(im)
 for yy in range(0,256,20):
  off=(yy//20%2)*32
  for xx in range(-64,256,64): d.line((xx+off,yy,xx+off,yy+20),fill=(199,190,168),width=2)
  d.line((0,yy,255,yy),fill=(199,190,168),width=2)
 d.rectangle((0,0,255,10),fill=(180,171,150))
 d.rectangle((80,52,176,214),fill=(240,237,226))
 d.rectangle((88,60,168,206),fill=(61,74,80))
 for i in range(1,4): d.line((88+i*20,60,88+i*20,206),fill=(240,237,226),width=4)
 for i in range(1,4): d.line((88,60+i*36,168,60+i*36),fill=(240,237,226),width=4)
 d.rectangle((74,214,182,226),fill=(226,220,204))
 out['sillar']=im
 # Half-timbered gable: white plaster with red-brown lattice.
 im=Image.new('RGB',(256,256),(242,237,226)); d=ImageDraw.Draw(im)
 for x in range(0,257,32): d.line((x,0,x,255),fill=(122,46,37),width=8)
 for y in range(0,257,42): d.line((0,y,255,y),fill=(122,46,37),width=8)
 for x in range(-256,256,64): d.line((x,0,x+256,255),fill=(122,46,37),width=4)
 out['entramado']=im
 g=np.uint8(np.clip(rng.normal(185,7,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.98,g*.92],2).astype('uint8'))
 g=np.uint8(np.clip(rng.normal(88,5,(256,256)),0,255)); im=Image.fromarray(np.stack([g*.98,g,g*1.06],2).astype('uint8'))
 dd=ImageDraw.Draw(im)
 for x in range(0,256,32): dd.line((x,0,x,255),fill=(66,72,80),width=3)
 for y in range(0,256,42): dd.line((0,y,255,y),fill=(66,72,80),width=2)
 out['pizarra']=im
 return out

def glb(path,mesh,images):
 import io
 blob=bytearray(); g={'asset':{'version':'2.0','generator':'gta_santander: Palacio de la Magdalena'},'scene':0,'scenes':[{'nodes':[0]}],
  'nodes':[{'mesh':0}], 'meshes':[{'primitives':[]}],'materials':[],'bufferViews':[],'accessors':[],'buffers':[]}
 def view(content,target=None):
  blob.extend(b'\0'*((-len(blob))%4)); v={'buffer':0,'byteOffset':len(blob),'byteLength':len(content)}
  if target:v['target']=target
  g['bufferViews'].append(v);blob.extend(content);return len(g['bufferViews'])-1
 def attr(arr,ctype,t,target,minmax=False):
  ac={'bufferView':view(arr.tobytes(),target),'componentType':ctype,'count':len(arr),'type':t}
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
  mat={'name':name,'pbrMetallicRoughness':attrs,'doubleSided':name.startswith('flag')}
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
  if pid not in PALACE_PARTS: continue
  poly=Polygon([(x+cxz[0]-ANCHOR[0],z+cxz[1]-ANCHOR[1]) for x,z in p['outer_ring_local']]).buffer(0)
  parts.append((pid,float(p['base_elevation_m']),float(p['height_m']),poly))
 return parts,d

def trim_merged_buildings(shell_local):
 from shapely import affinity
 # buildings_mesh.bin vertices are chunk-local: world minus chunk_center_world_xz.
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
 assert 50<removed<6000,removed
 print('Removed palace extrusion faces:',removed)

def walls(A,C,parts):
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

def south_rail(A, C, a, b, *, width=.23, end_posts=True, plinth=0.0):
 """Stone sill, perforated X panels and cap, following the existing levels."""
 a,b=np.asarray(a,dtype=float),np.asarray(b,dtype=float)
 L=float(np.linalg.norm((b-a)[[0,2]]))
 if L<1e-4:return
 direction=(b-a)/L
 slant=np.array((direction[0],0.,direction[2]))
 ang=math.atan2(-slant[2],slant[0]); up=np.array((0.,1.,0.))
 def point(t,h): return a+(b-a)*t+up*h
 if plinth:
  A.beam('stone',point(0,-plinth*.49),point(1,-plinth*.49),width+.17,plinth)
 A.beam('stone',point(0,.105),point(1,.105),width+.045,.21)
 A.beam('stone',point(0,.86),point(1,.86),width+.08,.12)
 A.beam('white',point(0,.923),point(1,.923),width+.105,.035)
 count=max(1,round(L/.66))
 for j in range(count):
  lo=(j+.12)/count; hi=(j+.88)/count
  A.beam('stone',point(lo,.23),point(hi,.79),width-.045,.105)
  A.beam('stone',point(lo,.79),point(hi,.23),width-.045,.105)
  if j: A.box('stone',point(j/count,.49),(.105,.68,width),dy=ang)
 if end_posts:
  for t in (0,1):
   A.box('stone',point(t,.47),(.37,.94,width+.22),dy=ang)
   A.box('stone',point(t,.97),(.43,.11,width+.28),dy=ang)
 # Thin solid collider around the rail, not across any entrance or step.
 perp=np.array((-slant[2],0.,slant[0]))*(width/2.)
 for side in (-1.,1.):
  C.face('physics',[point(0,.04)+perp*side,point(1,.04)+perp*side,point(1,.96)+perp*side,point(0,.96)+perp*side],normal=perp*side)
 C.face('physics',[point(0,.96)-perp,point(1,.96)-perp,point(1,.96)+perp,point(0,.96)+perp],normal=(0,1,0))


def build():
 A=Mesh(); C=Mesh()
 parts,_=cad_parts()
 byid={pid:(y0,h,p) for pid,y0,h,p in parts}
 walls(A,C,parts)
 # Roof rises above the real part13 outline, including its offset rear wing
 # and lightwell, rather than bridging those voids with a rectangular sheet.
 y13,h13,p13=byid['part13']
 b13=p13.bounds
 roof_y=gable_roof(A,C,p13,y13+h13,8.0)
 # Chimney bases follow the slate elevations, including where the ridge steps.
 for xc in (-34,-12,14,36):
  z=(b13[1]+b13[3])/2
  if not p13.contains(Point(xc,z)): continue
  y=roof_y(xc,z)
  A.box('facade',(xc,y+1.3,z),(1.4,3.1,1.4))
  A.box('slate',(xc,y+2.9,z),(1.8,.4,1.8))
 for pid in ('part14','part15'):
  y0,h,p=byid[pid]; hip_roof(A,C,p,y0+h,min(3.0,h*.7))
 # Towers: steep slate spires behind a crenellated parapet (no flat cap visible).
 RAISE={'part16':2.6,'part17':1.4}
 for pid in ('part16','part17'):
  y0,h,p=byid[pid]
  ring=list(orient(p,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0+h,a[1]),(b[0],y0+h,b[1]),(b[0],y0+h+RAISE[pid],b[1]),(a[0],y0+h+RAISE[pid],a[1])]
   uv=[(a[0]/3.2,(y0+h)/3.2),(b[0]/3.2,(y0+h)/3.2),(b[0]/3.2,(y0+h+RAISE[pid])/3.2),(a[0]/3.2,(y0+h+RAISE[pid])/3.2)]
   A.face('facade',pts,uv,normal=n); C.face('physics',pts,normal=n)
  top=y0+h+RAISE[pid]
  gable_roof(A,C,p,top,1.6,mat='slate',over=.12,gable_mat='facade')
  crenellate(A,p.buffer(.12),top)
 y16,h16,p16=byid['part16']; top16=y16+h16+RAISE['part16']
 c=p16.centroid; r=min(p16.bounds[2]-p16.bounds[0],p16.bounds[3]-p16.bounds[1])*.5
 for ang in (math.radians(45),math.radians(135),math.radians(225),math.radians(315)):
  tx,tz=c.x+r*.92*math.cos(ang),c.y+r*.92*math.sin(ang)
  A.cylinder('facade',(tx,top16-1.6,tz),.72,3.4,10)
  A.lathe('slate',(tx,top16+1.75,tz),.88,1.3,[(0.0,1.0),(0.7,.55),(1.0,0.06)],10)
 # The east tower also carries small corbelled corner tourelles.
 y17,h17,p17=byid['part17']; top17=y17+h17+RAISE['part17']
 c17=p17.centroid; r17=min(p17.bounds[2]-p17.bounds[0],p17.bounds[3]-p17.bounds[1])*.5
 for ang in (math.radians(45),math.radians(135),math.radians(225),math.radians(315)):
  tx,tz=c17.x+r17*.95*math.cos(ang),c17.y+r17*.95*math.sin(ang)
  A.cylinder('facade',(tx,top17-1.2,tz),.48,2.4,8)
  A.lathe('slate',(tx,top17+1.15,tz),.58,.95,[(0.0,1.0),(0.7,.55),(1.0,0.06)],8)
 for i,(m0,m1) in enumerate([('flagred','flagyellow'),('flagwhite','flagred'),('flagblue','flagblue')]):
  fx=c.x-1.6+i*1.6
  A.beam('white',(fx,top16+.9,c.y),(fx,top16+4.1,c.y),.05)
  for k in range(4):
   t0=k/4
   A.face(m0 if not(i==0 and k==1) else m1,[(fx,top16+4.0-k*.32,c.y),(fx,top16+4.0-(k+1)*.32,c.y),(fx+1.05,top16+3.86-(k+1)*.32,c.y-.18),(fx+1.05,top16+3.86-k*.32,c.y-.18)])
 # Red timbered dormers along the show-front (south) roof slope of the north bar
 # and the north slope of the main block.
 for zd,skip in ((13.0,True),(-22.0,False)):
  for i in range(8):
   x=b13[0]+(b13[2]-b13[0])*(i+.5)/8
   if skip and abs(x)<7: continue  # central gable bay on the show front
   if p13.buffer(-1.0).contains(Point(x,zd)):
    dormer(A,C,(x,roof_y(x,zd)-.48,zd),1.7)
 # Solid half-timbered frontons: continue both roof slopes inwards until
 # they intersect the main slate roof, instead of using single front faces.
 south=b13[3]
 gy=y13+h13
 for xc,w,h,bottom in ((7.5,8.,5.0,gy),):
  front=south+.12; back=south-9.4
  lo=(xc-w,bottom,front); hi=(xc+w,bottom,front); peak=(xc,bottom+h,front)
  lo_b=(xc-w,bottom,back); hi_b=(xc+w,bottom,back); peak_b=(xc,bottom+h,back)
  for obj,roof,wall in ((A,'slate','entramado'),(C,'physics','physics')):
   obj.face(wall,[lo,hi,peak],normal=(0,0,1))
   obj.face(wall,[lo_b,hi_b,peak_b],normal=(0,0,-1))
   obj.face(roof,[lo,peak,peak_b,lo_b],normal=(-h,w,0))
   obj.face(roof,[peak,hi,hi_b,peak_b],normal=(h,w,0))
 A.box('glass',(7.5,gy+1.7,south+.16),(2.0,2.4,.14))
 # Baroque curved gable between the show gable and the east tower: stepped
 # scroll profile in pale stone with a small round-arched attic window.
 gx=17.5; gz=10.9; gb=roof_y(gx,gz)-.5
 for i,(ww,hh) in enumerate(((7.0,1.0),(5.6,1.0),(4.0,1.1),(2.6,1.1),(1.4,1.0))):
  A.box('white',(gx,gb+i*1.05+hh/2,gz),(ww,hh,1.2))
 A.box('white',(gx,gb+5.35+0.45,gz),(.5,.9,.5))
 A.box('white',(gx,gb+2.7,gz+.64),(1.5,1.5,.18))
 A.box('glass',(gx,gb+2.7,gz+.70),(1.0,1.0,.2))
 # South grand staircase: the signature double flight. A wide central flight
 # drops from the esplanade (37.4) to a landing (36.4), then two side flights
 # angle outwards down to the garden parterre (35.3).
 yT,yL,yG=37.42,36.40,35.30; z0=south+2.0; zL0,zL1=z0+4.0,z0+7.2; z1=south+12.6
 n=5
 for i in range(n):
  yy=yT-(i+.5)*(yT-yL)/n; zz=z0+(i+.5)*(zL0-z0)/n
  A.box('stone',(0,yy-.14,zz),(8.4,.28,(zL0-z0)/n+.06))
 A.face('stone',[(-4.2,yL-.05,zL0),(4.2,yL-.05,zL0),(4.2,yT,z0),(-4.2,yT,z0)],normal=(0,.98,-.25))
 C.face('physics',[(-4.2,yL,zL0),(4.2,yL,zL0),(4.2,yT,z0),(-4.2,yT,z0)],normal=(0,.98,-.25))
 # landing
 A.box('stone',(0,yL-.15,(zL0+zL1)/2),(10.4,.3,zL1-zL0))
 C.face('physics',[(-5.2,yL,zL0),(5.2,yL,zL0),(5.2,yL,zL1),(-5.2,yL,zL1)],normal=(0,1,0))
 # side flights, angled outwards
 for sgn in (-1,1):
  fx0,fz0=sgn*2.6,zL1; fx1,fz1=sgn*8.2,z1
  dx,dz=fx1-fx0,fz1-fz0; L=math.hypot(dx,dz); dy=math.atan2(dx,dz)
  for i in range(n):
   t=(i+.5)/n; xx=fx0+dx*t; zz=fz0+dz*t; yy=yL-(i+.5)*(yL-yG)/n
   A.box('stone',(xx,yy-.14,zz),(4.6,.28,L/n+.1),dy=dy)
  px,pz=dz/L*2.3,-dx/L*2.3
  q=[(fx0-px,yL,fz0-pz),(fx1-px,yG,fz1-pz),(fx1+px,yG,fz1+pz),(fx0+px,yL,fz0+pz)]
  C.face('physics',q)
  A.face('stone',[(x,yy-.05,z) for x,yy,z in q[::-1]])
  # Keep both existing runs and stair collision. Replace the floating
  # bars with the solid stone pattern seen on the south stairs.
  for so in (-1,1):
   ox,oz=px*so,pz*so
   start=.43 if so==-1 else 0.
   south_rail(A,C,(fx0+ox+dx*start,yL-.02+(yG-yL)*start,fz0+oz+dz*start),
              (fx1+ox,yG-.05,fz1+oz))
 # Short returns join the stair with the supported front edge. Do not
 # extend the terrace rail across the garden frontage or the stair opening.
 for sgn in (-1,1):
  x=sgn*4.31
  south_rail(A,C,(x,yT-.035,z0),(x,yL-.025,zL0))
  end=(sgn*5.12,yL-.025,zL1)
  south_rail(A,C,(x,yL-.025,zL0),end,end_posts=False)
  south_rail(A,C,(x,yT-.035,z0),(sgn*4.84,yT-.035,south+1.40),end_posts=False)
  outer=-11.7 if sgn<0 else 14.3
  south_rail(A,C,(sgn*4.84,yT-.035,south+1.40),(outer,yT-.035,south+1.40),width=.27,plinth=.72)
 # North carriage portico on the rear wing: triple arcade on columns with a
 # balustraded balcony over the canopy (it was floating mid-courtyard before).
 rw=b13[1]; pcx=3.3
 A.box('white',(pcx,y13+3.95,rw-2.2),(11.0,.5,4.4))
 for i in range(4):
  cxx=pcx-4.2+i*2.8
  A.box('stone',(cxx,y13+1.85,rw-4.0),(.5,3.7,.5))
  A.box('stone',(cxx,y13+.15,rw-4.0),(.8,.3,.8))
  A.box('stone',(cxx,y13+3.55,rw-4.0),(.8,.3,.8))
 for i in range(3):
  ax=pcx-2.8+i*2.8
  A.box('stone',(ax,y13+3.1,rw-4.0),(2.3,.5,.5))
  A.box('stone',(ax,y13+3.45,rw-4.0),(1.5,.35,.5))
 A.box('door',(pcx,y13+1.7,rw-.12),(3.2,3.4,.25))
 A.box('glass',(pcx,y13+3.9,rw-.12),(2.2,1.4,.2))
 # balcony balustrade on the canopy, three sides
 for x0,x1,zline in ((pcx-5.4,pcx+5.4,rw-4.35),):
  A.beam('white',(x0,y13+5.15,zline),(x1,y13+5.15,zline),.2)
  for x in np.arange(x0,x1,.75): A.box('white',(x,y13+4.65,zline),(.13,1.0,.13))
 for sgn in (-1,1):
  A.beam('white',(pcx+sgn*5.4,y13+5.15,rw-4.35),(pcx+sgn*5.4,y13+5.15,rw-.1),.2)
  for z in np.arange(rw-4.35,rw-.1,.75): A.box('white',(pcx+sgn*5.4,y13+4.65,z),(.13,1.0,.13))
 return A,C,union_all([p.buffer(.006) for *_,p in parts]).buffer(.006)

def zone_files(shell):
 zdir=ROOT/'assets/mapa/zonas/magdalena/palacio'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"magdalena/palacio","nombre":"Palacio de la Magdalena","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"palacio_magdalena","asset_id":"palacio_magdalena","pos_xz":[float(ANCHOR[0]),float(ANCHOR[1])],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"palacio_colision","collision_layer":4}]
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['palacio_magdalena']='assets/biblioteca/local/magdalena/palacio/modelos/palacio_magdalena.glb'
 m['palacio_colision']='assets/biblioteca/local/magdalena/palacio/modelos/palacio_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'magdalena/palacio' not in zi['zonas']: zi['zonas'].append('magdalena/palacio')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('palacio zone items:',len(items))

def main():
 outdir=ROOT/'assets/biblioteca/local/magdalena/palacio/modelos'; outdir.mkdir(parents=True,exist_ok=True)
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--trim-pristine',type=Path,help='Directory with original, untrimmed chunk folders')
 args=parser.parse_args()
 A,C,shell=build()
 if args.trim_pristine is not None:
  original={cid:(args.trim_pristine/cid/'buildings_mesh.bin').read_bytes() for cid in CHUNKS_TRIM}
  for cid,contents in original.items():
   (ROOT/'data/processed/world/chunks'/cid/'buildings_mesh.bin').write_bytes(contents)
  trim_merged_buildings(shell)
 imgs=pngs()
 glb(outdir/'palacio_magdalena.glb',A,imgs)
 glb(outdir/'palacio_colision.glb',C,imgs)
 zone_files(shell)
 (ROOT/'game/landmarks/magdalena_palacio').mkdir(parents=True,exist_ok=True)
 (ROOT/'game/landmarks/magdalena_palacio/origen.json').write_text(json.dumps({'origen_local_xz':[float(ANCHOR[0]),float(ANCHOR[1])],'giro_y_grados':0.0,'ref':'Catastro 8034006VP3183C partes 13-17'},ensure_ascii=False,indent=1)+"\n")

if __name__=='__main__':main()
