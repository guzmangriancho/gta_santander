"""Build the Jardines de Piquío landmark from the OSM park polygon and the 1925/2026 design.

Run at any path: python pipeline/landmarks/jardines_piquio.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
No network access or downloaded artwork is needed.
"""
from __future__ import annotations
import json, math, random, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles
from shapely.geometry import Polygon, Point, LineString, box as rect
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'game/landmarks/jardines_piquio'
CHUNKS = [ROOT/'data/processed/world/chunks/c_31_14', ROOT/'data/processed/world/chunks/c_32_14']
# +u is perpendicular to Av. de Fernández de Castañeda, through the bow mirador.
# The OSM snapshot is already projected into Godot XZ in the processed chunk.
def surveyed_layout():
 chunk=CHUNKS[1]
 ped=json.loads((chunk/'pedestrian_zones.json').read_text())
 road=json.loads((chunk/'road_graph.json').read_text())
 def points(record,key,offset): return np.array(record[key])[:,[0,2]]+offset
 avenue=next(e for e in road['edges'] if e['osm_id']=='1192475893')
 av=points(avenue,'spline_points_local',road['chunk_center_world_xz'])
 along=av[0]-av[-1]; along/=np.linalg.norm(along)
 axis=np.array([along[1],-along[0]])
 walks={w['osm_id']:w for w in ped['walkways']}
 def walk(oid): return points(walks[oid],'points_local',ped['chunk_center_world_xz'])
 bow=walk('180098880'); tip=bow[np.argmax(bow@axis)]
 rotunda=np.asarray(Polygon(walk('121447000')).centroid.coords[0])
 origin=tip+((rotunda-tip)@axis+2.)*axis
 axes=np.array([axis,along])
 centerline=LineString([origin-90*axis,origin+75*axis])
 crossing=centerline.intersection(LineString(walk('924753413')))
 entry=float((np.asarray(crossing.coords[0])-origin)@axis)
 # The mapped sidewalk's level at the intersection, plus slight clearance.
 sidewalk=np.asarray(walks['924753413']['points_local'])
 pts=(walk('924753413')-origin)@axes.T
 j=np.where(pts[:-1,1]*pts[1:,1]<=0)[0][0]
 t=-pts[j,1]/(pts[j+1,1]-pts[j,1]); y=float(sidewalk[j,1]+t*(sidewalk[j+1,1]-sidewalk[j,1]))+.07
 return origin,axes,entry,y

ORIGIN,AXES,ENTRY_U,ENTRY_Y=surveyed_layout()
ANGLE=math.atan2(AXES[0,1],AXES[0,0])

LEVELS = [(-60.0, 8.0, 15.8), (8.0, 28.0, 14.2), (28.0, 60.0, 12.6)]
STAIR_RUN = 3.24
STAIR_HALF_WIDTH = 4.0
def level_y(u: float, v: float = 100.) -> float:
    if abs(v) <= STAIR_HALF_WIDTH + .6:
        for i in range(2):
            edge = LEVELS[i][1]
            if edge-STAIR_RUN <= u < edge:
                return LEVELS[i][2] + (LEVELS[i+1][2]-LEVELS[i][2])*(u-edge+STAIR_RUN)/STAIR_RUN
    for u0, u1, y in LEVELS:
        if u0 <= u < u1:
            return y
    return LEVELS[-1][2]

MATS = {
 'blue':('9fb4c6',.93,0,'paveblue'), 'brick':('9c5a4a',.9,0,'espina'),
 'band':('8f5244',.9,0,'ladrillo'), 'grass':('6d8a4f',.97,0,'grass'),
 'white':('eef0e6',.88,0,None), 'stone':('b3ab9a',.92,0,'stone'),
 'bola':('c9b78f',.85,0,'bola'), 'zodiac':('dec796',.9,0,'zodiac'),
 'zblue':('2e4a6b',.88,0,None), 'dark':('3a4144',.87,.05,None),
 'soil':('6b5b47',.97,0,None), 'physics':('ffffff',1.0,0,None),
}
RNG = random.Random(7741)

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
 def cylinder(self,m,c,r,h,n=20,dy=0.):
  x,y,z=c
  for i in range(n):
   a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
   pa,pb=(x+r*math.cos(a),z+r*math.sin(a)),(x+r*math.cos(b),z+r*math.sin(b))
   self.face(m,[(pb[0],y,pb[1]),(pa[0],y,pa[1]),(pa[0],y+h,pa[1]),(pb[0],y+h,pb[1])])
   self.face(m,[(x,y+h,z),(pa[0],y+h,pa[1]),(pb[0],y+h,pb[1])],normal=(0,1,0))
 def sphere(self,m,c,r,n=12):
  x,y,z=c
  for i in range(n//2):
   t0,t1=math.pi*i/(n//2),math.pi*(i+1)/(n//2)
   for j in range(n):
    a0,a1=2*math.pi*j/n,2*math.pi*(j+1)/n
    def P(t,a): return (x+r*math.sin(t)*math.cos(a),y+r*math.cos(t),z+r*math.sin(t)*math.sin(a))
    q=[P(t0,a0),P(t0,a1),P(t1,a1),P(t1,a0)]
    uv=[(a0/6.2832,t0/3.1416),(a1/6.2832,t0/3.1416),(a1/6.2832,t1/3.1416),(a0/6.2832,t1/3.1416)]
    for ids in ((0,1,2),(0,2,3)):
     pts=[q[k] for k in ids]
     normal=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0]))
     if np.dot(normal,np.mean(pts,axis=0)-c)<0: normal=-normal
     self.face(m,pts,[uv[k] for k in ids],normal=normal)
 def ring(self,m,c,r0,r1,y,n=36,uv='radial'):
  x,z=c
  for i in range(n):
   a,b=2*math.pi*i/n,2*math.pi*(i+1)/n
   pts=[(x+r0*math.cos(a),y,z+r0*math.sin(a)),(x+r1*math.cos(a),y,z+r1*math.sin(a)),(x+r1*math.cos(b),y,z+r1*math.sin(b)),(x+r0*math.cos(b),y,z+r0*math.sin(b))]
   if uv=='radial': uvs=[(0,0),(1,0),(1,(b-a)/6.2832*4),(0,(b-a)/6.2832*4)]
   else: uvs=None
   self.face(m,pts,uvs,normal=(0,1,0))

def scallop_border(A,C,polyline,y,closed=False):
 """White canto-rodado scallops along a border; low physics curb."""
 pts=[np.array(p,float) for p in polyline]
 if closed: pts=pts+pts[:1]
 for a,b in zip(pts,pts[1:]):
  L=np.linalg.norm(b-a)
  if L<.05: continue
  d=(b-a)/L; n=int(L/.29)
  C.beam('physics',(a[0],y,a[1]),(b[0],y,b[1]),.16,.2)
  for i in range(n):
   p=a+d*(i+.5)*L/n
   A.sphere('white',(p[0],y+.05,p[1]),.14,8)

def pngs():
 rng=np.random.default_rng(917)
 out={}
 def noise(base,n,shade=0):
  w=256; yy,xx=np.indices((w,w)); pix=rng.normal(base,n,(w,w))
  pix+=np.repeat(np.repeat(rng.normal(0,shade*.4,(16,16)),16,axis=0),16,axis=1)
  return np.uint8(np.clip(pix,0,255))
 g=noise(172,7,6); out['paveblue']=Image.fromarray(np.stack([g*.88,g*.94,g],2).astype('uint8'))
 # Herringbone brick for the bow mirador.
 im=Image.new('RGB',(256,256)); d=ImageDraw.Draw(im)
 d.rectangle((0,0,255,255),fill='#8a4f42')
 bw,bh=32,10
 for row in range(-2,30):
  for col in range(-2,10):
   x=col*bw+(row%2)*(bw//2); y=row*bh
   horiz=(row+col)%2==0
   if horiz: d.rectangle((x,y,x+bw-2,y+bh-2),fill='#9c5a4a',outline='#7c4238')
   else: d.rectangle((x,y,x+bh-2,y+bw-2),fill='#965647',outline='#7c4238')
 out['espina']=im
 im=Image.new('RGB',(256,256),'#8f5244'); d=ImageDraw.Draw(im)
 for row in range(16):
  y=row*16; off=(row%2)*32
  for x in range(-1,5): d.rectangle((x*64+off,y,x*64+off+62,y+14),fill='#97584a',outline='#7c4238')
 out['ladrillo']=im
 g=noise(105,10,14); gg=np.stack([g*.55,g,g*.45],2).astype('uint8'); out['grass']=Image.fromarray(gg)
 g=noise(178,8,7); out['stone']=Image.fromarray(np.stack([g,g*.97,g*.9],2).astype('uint8'))
 # Bola del Mundo: sandy stone with simplified continents.
 im=Image.new('RGB',(256,128),'#c9b78f'); d=ImageDraw.Draw(im)
 for _ in range(26):
  x,y=rng.integers(0,256),rng.integers(10,118); r=rng.integers(6,22)
  d.ellipse((x-r,y-r//2,x+r,y+r//2),fill=('#5d7d55' if rng.random()<.62 else '#b7a578'))
 for y in range(0,128,3): d.line((0,y,256,y),fill='#bda982',width=1)
 out['bola']=im
 # Mesa Zodiacal ring: 12 warm segments with simple glyphs.
 im=Image.new('RGB',(256,64),'#dec796'); d=ImageDraw.Draw(im)
 glyphs='123456789XYZ'
 try: f=ImageFont.truetype('DejaVuSans-Bold.ttf',26)
 except: f=ImageFont.load_default()
 for i in range(12):
  x0=i*256//12
  d.rectangle((x0,0,x0+256//12-1,63),fill='#e2cd9e' if i%2 else '#d8c08c',outline='#a5905e')
  d.text((x0+256//24,32),glyphs[i],font=f,anchor='mm',fill='#6b4a86')
 out['zodiac']=im
 return out

def glb(path,mesh,images):
 import io
 blob=bytearray(); g={'asset':{'version':'2.0','generator':'gta_santander: Piquio landmark'},'scene':0,'scenes':[{'nodes':[0]}],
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

def park_polygon_local():
 """OSM leisure=park 'Jardines de Piquío' ring, in local frame coords."""
 ring=[[1444.2,-1302.5],[1444.7,-1306.6],[1445.3,-1307.9],[1443.1,-1309.6],[1443.6,-1310.8],[1443.1,-1311.4],[1444.5,-1312.9],[1446.9,-1315.9],[1448.7,-1318.6],[1449.5,-1318.5],[1450.5,-1319.9],[1450.7,-1321.6],[1452.1,-1322.6],[1452.7,-1323.7],[1452.5,-1325.4],[1451.6,-1326.9],[1450.4,-1327.7],[1447.2,-1327.7],[1446.9,-1331.4],[1445.3,-1331.7],[1446.9,-1333.5],[1447.6,-1334.8],[1447.9,-1336.4],[1447.7,-1338.3],[1447.2,-1339.8],[1446.0,-1341.3],[1444.9,-1342.3],[1443.6,-1342.9],[1441.8,-1343.3],[1440.4,-1343.1],[1438.7,-1342.4],[1436.4,-1340.8],[1435.7,-1341.8],[1403.4,-1334.6],[1402.9,-1337.4],[1398.7,-1337.6],[1394.9,-1337.6],[1391.6,-1337.5],[1387.9,-1336.3],[1382.5,-1334.0],[1378.3,-1331.9],[1378.4,-1335.2],[1369.4,-1335.2],[1367.1,-1338.2],[1365.9,-1338.5],[1364.7,-1338.3],[1361.8,-1342.5],[1358.4,-1340.2],[1330.0,-1324.7],[1333.8,-1317.1],[1340.0,-1306.9],[1344.4,-1302.1],[1358.2,-1290.0],[1369.7,-1280.5],[1371.7,-1279.0],[1373.3,-1277.7],[1407.4,-1249.5],[1422.5,-1268.2],[1425.2,-1271.7],[1442.0,-1296.7],[1444.2,-1302.5]]
 # Preserve the built promontory footprint, not the adjoining sloped OSM park.
 old_origin=np.array([1421.,-1297.5]); old_u=np.array([34.,-85.]); old_u/=np.linalg.norm(old_u)
 old_axes=np.array([old_u,[-old_u[1],old_u[0]]])
 old=Polygon((np.array(ring)-old_origin)@old_axes.T).buffer(0).intersection(rect(-60,-40,60,40))
 world=np.asarray(old.exterior.coords)@old_axes+old_origin
 return orient(Polygon((world-ORIGIN)@AXES.T),sign=1.)

def build_layout():
 """All geometry in the local frame; returns (visual Mesh, physics Mesh, park poly)."""
 A=Mesh(); C=Mesh()
 park=park_polygon_local()
 parterres=[]  # (poly, level_y) grass beds for zone planting exclusion/reference
 def lvl_poly(u0,u1): return park.intersection(rect(u0,-100,u1,100))
 slots=[rect(edge-STAIR_RUN,-4.6,edge,4.6) for _,edge,_ in LEVELS[:2]]
 def ellipse(cu,cv,ru,rv,n=40):
  t=np.linspace(0,2*math.pi,n,endpoint=False)
  return Polygon([(cu+ru*math.cos(a),cv+rv*math.sin(a)) for a in t])

 # --- Pavement and parterres per level
 beds={
  'upper':[ellipse(-23,11,10,6.5),ellipse(-23,-11,10,6.5)],
  'mid':[ellipse(9,9.5,9,5.5),ellipse(9,-9.5,9,5.5)],
  'bow':[ellipse(29,8,4,2.5),ellipse(29,-8,4,2.5)],
 }
 for i,(u0,u1,y) in enumerate(LEVELS):
  lp=lvl_poly(u0,u1)
  if i<2: lp=lp.difference(slots[i])
  if lp.is_empty: continue
  key='upper' if y==15.8 else ('mid' if y==14.2 else 'bow')
  beds_here=[b.intersection(lp) for b in beds[key]]
  beds_here=[b for b in beds_here if not b.is_empty and b.area>2]
  paved=lp
  for b in beds_here: paved=paved.difference(b.buffer(.34))
  mat='brick' if key=='bow' else 'blue'
  for g in getattr(paved,'geoms',[paved]):
   A.polygon(mat,g,y); C.polygon('physics',g,y)
  for b in beds_here:
   for g in getattr(b,'geoms',[b]):
    A.polygon('grass',g,y+.14); C.polygon('physics',g,y+.14)
    # low soil wall under the grass lip + scalloped white border
    ring=list(g.exterior.coords)
    for a,bb in zip(ring,ring[1:]):
     A.face('soil',[(a[0],y,a[1]),(bb[0],y,bb[1]),(bb[0],y+.14,bb[1]),(a[0],y+.14,a[1])])
    scallop_border(A,C,ring,y+.14)
    parterres.append((g,y))

 # --- Brick accent bands on the upper plaza
 for u in (-35,-16):
  band=rect(u-.55,-16,u+.55,16).intersection(lvl_poly(-60,-8))
  for g in getattr(band,'geoms',[band]):
   if g.area>1: A.polygon('band',g,LEVELS[0][2]+.02)

 # --- Landward entrance: link the central walk to the actual OSM sidewalk.
 # The rail break is centred on this connection; the sidewalk stays in the base map.
 def landward(v):
  return park.intersection(LineString([(-90,v),(0,v)])).bounds[0]
 left,right=landward(-2.5),landward(2.5)
 # Extend onto the width of the baked sidewalk, not just its OSM centreline.
 # Its outer edge can be shifted after the road/sidewalk boolean pass.
 entry_u=ENTRY_U-1.65
 def sidewalk_height(v):
  chunk=CHUNKS[1]
  raw=(chunk/'roads_mesh.bin').read_bytes(); off=12
  for _ in range(2):
   nv,ni=struct.unpack_from('<II',raw,off); off+=8+nv*40+ni*4
  nv,ni=struct.unpack_from('<II',raw,off); off+=8
  xyz=np.frombuffer(raw,'<f4',count=nv*3,offset=off).reshape(-1,3)
  nrm=np.frombuffer(raw,'<f4',count=nv*3,offset=off+12*nv).reshape(-1,3)
  idx=np.frombuffer(raw,'<i4',count=ni,offset=off+40*nv).reshape(-1,3)
  center=json.loads((chunk/'road_graph.json').read_text())['chunk_center_world_xz']
  local=(xyz[:,[0,2]]+center-ORIGIN)@AXES.T; ends=local[idx]
  overlap=(nrm[idx,1].min(1)>.5)&(ends[:,:,0].min(1)<=entry_u)&(ends[:,:,0].max(1)>=entry_u)&(ends[:,:,1].min(1)<=v)&(ends[:,:,1].max(1)>=v)
  heights=[]
  for tri in idx[overlap]:
   if Polygon(local[tri]).buffer(1e-6).covers(Point(entry_u,v)):
    w=np.linalg.solve(np.vstack((local[tri].T,np.ones(3))),[entry_u,v,1])
    heights.append(float(w@xyz[tri,1]))
  return max(heights)+.018 if heights else ENTRY_Y-.12
 ramp=[(entry_u,sidewalk_height(-2.5),-2.5),(entry_u,sidewalk_height(2.5),2.5),
       (right,15.8,2.5),(left,15.8,-2.5)]
 for tri in ([ramp[0],ramp[1],ramp[2]],[ramp[0],ramp[2],ramp[3]]):
  n=norm(np.cross(np.subtract(tri[1],tri[0]),np.subtract(tri[2],tri[0])))
  if n[1]<0: n=-n
  A.face('blue',tri,normal=n); C.face('physics',tri,normal=n)
 for a,b,side in ((ramp[0],ramp[3],-1),(ramp[1],ramp[2],1)):
  wall=[a,b,(b[0],b[1]-2,b[2]),(a[0],a[1]-2,a[2])]
  A.face('stone',wall,normal=(0,0,side)); C.face('physics',wall,normal=(0,0,side))

 # --- Round plaza with the Bola del Mundo (u=-2, v=0, upper level)
 cy=15.8
 accent=Point(-2,0).buffer(9.).difference(Point(-2,0).buffer(7.6)).difference(slots[0])
 for g in getattr(accent,'geoms',[accent]):
  A.polygon('band',g,cy+.02)
 grass=Point(-2,0).buffer(5.2,resolution=40)
 A.polygon('grass',grass,cy+.14); C.polygon('physics',grass,cy+.14)
 rr=list(grass.exterior.coords)
 for a,bb in zip(rr,rr[1:]): A.face('soil',[(a[0],cy,a[1]),(bb[0],cy,bb[1]),(bb[0],cy+.14,bb[1]),(a[0],cy+.14,a[1])])
 scallop_border(A,C,rr,cy+.14)
 # Bola del Mundo placed as the reusable asset bola_mundo (see build_assets).

 # --- Grand stairs between levels (axis, 9.2 m wide, brick treads, white cheeks)
 def stairs(u_start,y_high,y_low,width=9.2):
  drop=y_high-y_low; n=max(2,round(drop/.178)); run=STAIR_RUN/n
  for i in range(n):
   y=y_high-(i+1)*drop/n; u0=u_start+i*run; u1=u0+run+.02
   A.box('brick',((u0+u1)/2,y-.14,0),(u1-u0,.28,width))
   A.face('white',[(u1-.075,y+.002,-width/2),(u1,y+.002,-width/2),(u1,y+.002,width/2),(u1-.075,y+.002,width/2)],normal=(0,1,0))
  total=n*run
  C.face('physics',[(u_start,y_high,-width/2),(u_start+total,y_low,-width/2),(u_start+total,y_low,width/2),(u_start,y_high,width/2)],normal=(drop,total,0))
  # Sloping faces close the sides. The high terrace outside the slot
  # meets solid retaining walls, with no floating ledges.
  for side in (-1,1):
   v=side*4.6
   cheek=[(u_start,y_high-.05,v),(u_start+total,y_low-.05,v),(u_start+total,y_high,v),(u_start,y_high+.05,v)]
   for obj,mat in ((A,'stone'),(C,'physics')): obj.face(mat,cheek,normal=(0,0,-side))
   A.beam('white',(u_start,y_high+.075,v),(u_start+total,y_high+.075,v),.14)
 for i,(lo,edge,y_high) in enumerate(LEVELS[:2]):
  y_low=LEVELS[i+1][2]
  stairs(edge-STAIR_RUN,y_high,y_low)
  cuts=park.intersection(LineString([(edge,-40),(edge,-4.60)])).union(park.intersection(LineString([(edge,4.60),(edge,40)])))
  for segment in getattr(cuts,'geoms',[cuts]):
   if segment.geom_type!='LineString' or segment.length<.05: continue
   a,b=segment.coords[0],segment.coords[-1]
   wall=[(edge,y_low,a[1]),(edge,y_low,b[1]),(edge,y_high,b[1]),(edge,y_high,a[1])]
   A.face('stone',wall,normal=(1,0,0)); C.face('physics',wall,normal=(1,0,0))

 # --- Mesa Zodiacal at the bow terrace (u=36, v=0, bow level)
 by=12.6
 A.cylinder('zblue',(36,by,0),1.05,.5,24); C.cylinder('physics',(36,by,0),1.15,.55,16)
 A.ring('zodiac',(36,0),1.05,2.15,by+.13)
 scallop_border(A,C,list(Point(36,0).buffer(2.55,resolution=44).exterior.coords),by+.02)
 gr=Point(36,0).buffer(3.5,resolution=44).difference(Point(36,0).buffer(2.62,resolution=44))
 for g in getattr(gr,'geoms',[gr]): A.polygon('grass',g,by+.1)
 scallop_border(A,C,list(Point(36,0).buffer(3.56,resolution=44).exterior.coords),by+.02)
 C.ring('physics',(36,0),3.5,3.62,by+.12)

 # --- Pergola placed as the reusable asset pergola_blanca (see build_assets).

 # --- White railings along terrace outer edges (simple metal railing)
 def railing(polyline,y):
  pts=[np.array(p,float) for p in polyline]
  for a,b in zip(pts,pts[1:]):
   L=np.linalg.norm(b-a)
   if L<.3: continue
   d=(b-a)/L; nrm=np.array([-d[1],d[0]])
   for h in (1.02,.62,.3):
    A.beam('white',(a[0],y+h,a[1]),(b[0],y+h,b[1]),.055)
   C.beam('physics',(a[0],y+.55,a[1]),(b[0],y+.55,b[1]),.1,1.1)
   n=max(1,int(L/.24))
   for i in range(n+1):
    p=a+d*min(i*L/n,L)
    A.beam('white',(p[0],y+.04,p[1]),(p[0],y+1.0,p[1]),.028)
   n2=max(1,int(L/2.4))
   for i in range(n2+1):
    p=a+d*min(i*L/n2,L)
    A.box('white',(p[0],y+.5,p[1]),(.14,1.06,.14))
    A.box('white',(p[0],y+1.06,p[1]),(.2,.06,.2))
 # bow tip arc and side edges: walk the park boundary in the u ranges
 bp=list(park.exterior.coords)
 def boundary_rail(u_lo,u_hi,y,vmin=0.):
  edge=LineString(bp).intersection(rect(u_lo,-100,u_hi,100))
  if vmin: edge=edge.difference(rect(-100,-vmin,-34,vmin))
  seg=[(a,b) for line in getattr(edge,'geoms',[edge]) if line.geom_type=='LineString'
       for a,b in zip(line.coords,list(line.coords)[1:])]
  # The deck is a retaining structure, not a slab suspended over the slope.
  for a,b in seg:
   d=norm(np.subtract(b,a)); n=(d[1],0,-d[0])
   wall=[(a[0],y-5,a[1]),(b[0],y-5,b[1]),(b[0],y,b[1]),(a[0],y,a[1])]
   A.face('stone',wall,normal=n); C.face('physics',wall,normal=n)
  # join consecutive segments into polylines
  cur=[]
  for a,b in seg:
   if not cur or np.linalg.norm(np.array(cur[-1])-np.array(a))>.4:
    if len(cur)>1: railing(cur,y)
    cur=[a,b]
   else: cur.append(b)
  if len(cur)>1: railing(cur,y)
 boundary_rail(28,62,12.6)         # bow terrace edges (sea sides + tip)
 boundary_rail(8,28,14.2,7.0)     # mid level side edges
 boundary_rail(-62,8,15.8,2.5)    # upper level side edges; entrance stays open
 return A,C,park,parterres

def terrace_terrain(park):
 """Lower 5 m MDT samples only where they would rise through the terraces."""
 # park.exterior is local; convert back to world
 ringw=[tuple(ORIGIN+np.array(p)@AXES) for p in park.exterior.coords]
 parkw=Polygon(ringw)
 for chunk in CHUNKS:
  path=chunk/'terrain_mesh.bin'
  if not path.exists(): continue
  center=json.loads((chunk/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
  src=path.read_bytes(); magic,ver,w,h=struct.unpack_from('<4sIII',src);assert (magic,w,h)==(b'GTAT',101,101)
  grid=np.frombuffer(src,dtype='<f4',offset=16,count=w*h*3).copy().reshape(h,w,3)
  off=np.asarray(center)
  pts=grid[:,:,0:3:2].reshape(-1,2)+off  # world x,z
  changed=0
  newy=grid[:,:,1].copy()
  shelf=parkw.intersection(Polygon([ORIGIN+np.array(uv)@AXES for uv in [(-60.,-40.),(60.,-40.),(60.,40.),(-60.,40.)]])).buffer(1.2)
  for idx,(wx,wz) in enumerate(pts):
   p=Point(wx,wz)
   if not shelf.contains(p): continue
   u,v=(np.array([wx,wz])-ORIGIN)@AXES.T
   tgt=min(level_y(float(u+du),float(v+dv)) for du in (-3.55,0.,3.55) for dv in (-3.55,0.,3.55))-.26
   # Blended exterior skirt is still terrain, not a horizontal overhang.
   if not parkw.contains(p): tgt=.7*tgt+.3*float(grid[:,:,1].flat[idx])
   # Avoid terrain poking through the overlay or collision ramp; do not raise it.
   newy.flat[idx]=min(float(grid[:,:,1].flat[idx]),tgt)
   changed+=1
  old=grid[:,:,1].copy(); grid[:,:,1]=newy
  normals=np.frombuffer(src,dtype='<f4',offset=16+w*h*12,count=w*h*3).copy().reshape(h,w,3)
  gz,gx=np.gradient(grid[:,:,1],5.,5.); nn=np.stack((-gx,np.ones_like(gx),-gz),axis=-1);nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
  mask=(np.abs(newy-old)>1e-4)
  mask[1:,:]|=mask[:-1,:]; mask[:,1:]|=mask[:,:-1]
  m2=mask.copy(); m2[1:,:]|=mask[:-1,:]; m2[:-1,:]|=mask[1:,:]; m2[:,1:]|=mask[:,:-1]; m2[:,:-1]|=mask[:,1:]
  normals[m2]=nn[m2]
  path.write_bytes(src[:16]+grid.astype('<f4').tobytes()+normals.astype('<f4').tobytes())
  path.with_name('terrain_heightmap.bin').write_bytes(grid[:,:,1].astype('<f4').tobytes())
  print(chunk.name,'terraced samples:',changed)

def clip_legacy_paving(park):
 """Keep the original sidewalks up to the new garden, with no overlapping faces."""
 patch=park
 for chunk in CHUNKS:
  path=chunk/'pedestrian_mesh.bin'
  if not path.exists(): continue
  raw=path.read_bytes(); magic,ver,groups,nv,ni=struct.unpack_from('<4s4I',raw)
  assert (magic,ver)==(b'GTAP',2) and len(raw)==20+nv*40+ni*4
  xyz=np.frombuffer(raw,dtype='<f4',offset=20,count=nv*3).reshape(-1,3)
  normals=np.frombuffer(raw,dtype='<f4',offset=20+nv*12,count=nv*3).reshape(-1,3)
  colors=np.frombuffer(raw,dtype='<f4',offset=20+nv*24,count=nv*4).reshape(-1,4)
  indices=np.frombuffer(raw,dtype='<i4',offset=20+nv*40,count=ni).reshape(-1,3)
  offset=np.asarray(json.loads((chunk/'buildings_and_pois.json').read_text())['chunk_center_world_xz'])
  loc=(xyz[:,[0,2]]+offset-ORIGIN)@AXES.T
  corners=loc[indices]; a,b,c,d=patch.bounds
  picked=(corners[:,:,0].max(axis=1)>=a)&(corners[:,:,0].min(axis=1)<=c)&(corners[:,:,1].max(axis=1)>=b)&(corners[:,:,1].min(axis=1)<=d)
  keep=np.ones(len(indices),dtype=bool); new_xyz=[]; new_normal=[]; new_col=[]
  for ix in np.flatnonzero(picked):
   tri=indices[ix]; xy=loc[tri]; poly=Polygon(xy)
   if poly.area<1e-6:
    # OSM pedestrian retaining walls are vertical. Their plan-view area is
    # zero; preserve the portions outside our surveyed replacement footprint.
    vdist=np.sum((xy[:,None,:]-xy[None,:,:])**2,axis=2)
    ai,bi=np.unravel_index(np.argmax(vdist),vdist.shape)
    if vdist[ai,bi]<1e-10: continue
    base,span=xy[ai],xy[bi]-xy[ai]
    line=LineString([base,base+span]); remainder=line.difference(patch)
    if line.length-remainder.length<1e-5: continue
    keep[ix]=False
    t=(xy-base)@span/(span@span)
    def cut_at(points, edge, sign):
     out=[]
     for p,q in zip(points,points[1:]+points[:1]):
      dp,dq=(p@t-edge)*sign,(q@t-edge)*sign
      if dp>=-1e-8: out.append(p)
      if dp*dq< -1e-16: out.append(p+(q-p)*dp/(dp-dq))
     return out
    for part in getattr(remainder,'geoms',[remainder]):
     if part.is_empty or part.geom_type!='LineString' or part.length<1e-5: continue
     lo,hi=sorted((np.asarray(part.coords)[[0,-1]]-base)@span/(span@span))
     w=cut_at(cut_at(list(np.eye(3)),lo,1),hi,-1)
     for j in range(1,len(w)-1):
      m=np.asarray([w[0],w[j],w[j+1]])
      new_xyz.extend(m@xyz[tri]); new_normal.extend(m@normals[tri]); new_col.extend(m@colors[tri])
    continue
   if not poly.intersects(patch): continue
   remainder=poly.difference(patch)
   if poly.area-remainder.area<1e-5: continue
   keep[ix]=False
   if remainder.is_empty: continue
   src=np.row_stack([xy.T,np.ones(3)]); inv=np.linalg.inv(src)
   for face in constrained_delaunay_triangles(remainder).geoms:
    if face.area<1e-5: continue
    points=list(face.exterior.coords)[:3]
    if face.exterior.is_ccw!=poly.exterior.is_ccw: points.reverse()
    w=(inv@np.column_stack((points,np.ones(3))).T).T
    new_xyz.extend(w@xyz[tri]); new_normal.extend(w@normals[tri]); new_col.extend(w@colors[tri])
  if keep.all(): continue
  n=len(new_xyz)
  normal_array=np.array(new_normal,dtype='<f4').reshape(-1,3)
  normal_array/=np.maximum(1e-9,np.linalg.norm(normal_array,axis=1,keepdims=True))
  remaining=np.concatenate((indices[keep].ravel(),np.arange(nv,nv+n,dtype='<i4')))
  used, remapped=np.unique(remaining,return_inverse=True)
  path.write_bytes(struct.pack('<4s4I',magic,ver,groups,len(used),len(remapped))+
      np.vstack((xyz,np.asarray(new_xyz,dtype='<f4').reshape(-1,3)))[used].tobytes()+
      np.vstack((normals,normal_array))[used].tobytes()+
      np.vstack((colors,np.asarray(new_col,dtype='<f4').reshape(-1,4)))[used].tobytes()+
      remapped.astype('<i4').tobytes())
  print(chunk.name,'legacy paving triangles clipped:',int((~keep).sum()))

def zone_files(park, build_beds):
 """Emit assets/mapa/zonas/sardinero/piquio/{zona,objetos}.json and register catalog+index."""
 def W(u,v):
  w=ORIGIN+np.array([u,v])@AXES
  return [round(float(w[0]),2),round(float(w[1]),2)]
 zdir=ROOT/'assets/mapa/zonas/sardinero/piquio'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"sardinero/piquio","nombre":"Jardines de Piquío","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"piquio_jardines","asset_id":"piquio_jardines","pos_xz":W(0,0),"y_offset":0.0,"rot_deg":round(-math.degrees(ANGLE),2),"scale":1,"snap_to_ground":False,"collision_asset_id":"piquio_colision","collision_layer":2},
 {"id":"piquio_pergola","asset_id":"pergola_blanca","pos_xz":W(13.5,11.75),"y_offset":14.2,"rot_deg":round(-math.degrees(ANGLE),2),"scale":1,"snap_to_ground":False,"collision_asset_id":"pergola_blanca_colision","collision_layer":2},
 {"id":"piquio_bola","asset_id":"bola_mundo","pos_xz":W(-2,0),"y_offset":15.8,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"bola_mundo_colision","collision_layer":2}]
 rng=random.Random(5150)
 # Canary palms flanking the upper plaza axis and in the parterres
 pid=0
 for u in (-36,-29,-14,-6):
  for v in (-4.6,4.6):
   items.append({"id":f"piquio_palmera_{pid:02d}","asset_id":"palmera_piquio","pos_xz":W(u,v),"rot_deg":round(rng.uniform(0,360),1),"scale":round(rng.uniform(.9,1.15),2),"snap_to_ground":True}); pid+=1
 for (u,v) in [(-23,11),(-23,-11),(9,9.5),(9,-9.5)]:
  items.append({"id":f"piquio_palmera_{pid:02d}","asset_id":"palmera_piquio","pos_xz":W(u,v),"rot_deg":round(rng.uniform(0,360),1),"scale":round(rng.uniform(.95,1.2),2),"snap_to_ground":True}); pid+=1
 # Tamarisks leaning on the outer slopes, just outside the garden railings
 for (u,v) in [(-16,17),(4,17.5),(18,16),(34,10),(-16,-17),(4,-17.5),(18,-16),(34,-10),(-34,16),(-34,-16)]:
  items.append({"id":f"piquio_taray_{pid:02d}","asset_id":"tamarix","pos_xz":W(u,v),"rot_deg":round(rng.uniform(0,360),1),"scale":round(rng.uniform(.85,1.2),2),"snap_to_ground":True}); pid+=1
 # Blue benches facing the axis parterres and at the bow
 bid=0
 for u in (-33,-21,-9):
  for v in (-6.4,6.4):
   items.append({"id":f"piquio_banco_{bid:02d}","asset_id":"banco_azul_jardin","pos_xz":W(u,v),"rot_deg":round(-math.degrees(ANGLE)+(90 if v<0 else -90),1),"snap_to_ground":True}); bid+=1
 for v in (-3.4,3.4):
   items.append({"id":f"piquio_banco_{bid:02d}","asset_id":"banco_azul_jardin","pos_xz":W(42,v),"rot_deg":round(-math.degrees(ANGLE)+180,1),"snap_to_ground":True}); bid+=1
 # Historic globe lamps along the axis, alternating sides, plus two at the bow
 lid=0
 for i,u in enumerate(range(-36,46,10)):
  v=3.2 if i%2 else -3.2
  items.append({"id":f"piquio_farola_{lid:02d}","asset_id":"farola_globo","pos_xz":W(u,v),"rot_deg":0.0,"snap_to_ground":True}); lid+=1
 for v in (-2.6,2.6):
  items.append({"id":f"piquio_farola_{lid:02d}","asset_id":"farola_globo","pos_xz":W(38.5,v),"rot_deg":0.0,"snap_to_ground":True}); lid+=1
 # Use the actual deck height for fixtures in the park, instead of the soil under it.
 for item in items:
  if not item.get('snap_to_ground'): continue
  u,v=(np.asarray(item['pos_xz'])-ORIGIN)@AXES.T
  if park.contains(Point(u,v)):
   raised_bed=any(g.covers(Point(u,v)) for g,_ in build_beds)
   item.update(snap_to_ground=False,y_offset=round(level_y(u,v)+(.14 if raised_bed else 0),3))
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 # Register models in the catalog index
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['piquio_jardines']='assets/biblioteca/local/sardinero/piquio/modelos/piquio_jardines.glb'
 m['piquio_colision']='assets/biblioteca/local/sardinero/piquio/modelos/piquio_colision.glb'
 m['pergola_blanca']='assets/biblioteca/comun/modelos/jardin/pergola_blanca.glb'
 m['pergola_blanca_colision']='assets/biblioteca/comun/modelos/jardin/pergola_blanca_colision.glb'
 m['bola_mundo']='assets/biblioteca/comun/modelos/jardin/bola_mundo.glb'
 m['bola_mundo_colision']='assets/biblioteca/comun/modelos/jardin/bola_mundo_colision.glb'
 m['banco_azul_jardin']='assets/biblioteca/comun/modelos/banco/banco_azul_jardin.glb'
 m.pop('banco_azul_piquio',None)
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 # Register the zone in the master index
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'sardinero/piquio' not in zi['zonas']: zi['zonas'].append('sardinero/piquio')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('zone items:',len(items))

def build_assets():
 """Reusable garden pieces in the shared library: pergola_blanca and bola_mundo (+ colliders)."""
 jdir=ROOT/'assets/biblioteca/comun/modelos/jardin'; jdir.mkdir(parents=True,exist_ok=True)
 P=Mesh(); Pc=Mesh()
 for i in range(6):
  u=6+i*3.0-13.5
  for v in (10.5-11.75,13.0-11.75):
   P.cylinder('white',(u,0,v),.17,2.6,10); Pc.cylinder('physics',(u,0,v),.2,2.6,8)
 for v in (10.5-11.75,13.0-11.75): P.beam('white',(5.6-13.5,2.66,v),(21.4-13.5,2.66,v),.22,.3)
 for i in range(6):
  u=6+i*3.0-13.5; P.beam('white',(u,2.86,10.1-11.75),(u,2.86,13.4-11.75),.14,.18)
 glb(jdir/'pergola_blanca.glb',P,{}); glb(jdir/'pergola_blanca_colision.glb',Pc,{})
 B=Mesh(); Bc=Mesh(); images=pngs()
 B.cylinder('stone',(0,0,0),.62,1.05,16); Bc.cylinder('physics',(0,0,0),.66,1.05,12)
 B.cylinder('stone',(0,1.05,0),.34,.42,12)
 B.sphere('bola',(0,2.14,0),.86,14)
 Bc.cylinder('physics',(0,0,0),.8,2.9,12)
 glb(jdir/'bola_mundo.glb',B,images); glb(jdir/'bola_mundo_colision.glb',Bc,{})

def main():
 OUT.mkdir(parents=True,exist_ok=True)
 mdir=ROOT/'assets/biblioteca/local/sardinero/piquio/modelos'; mdir.mkdir(parents=True,exist_ok=True)
 build_assets()
 A,C,park,parterres=build_layout()
 images=pngs()
 glb(mdir/'piquio_jardines.glb',A,images)
 glb(mdir/'piquio_colision.glb',C,{})
 conf={'origen_local_xz':[round(float(ORIGIN[0]),3),round(float(ORIGIN[1]),3)],'giro_y_grados':round(-math.degrees(ANGLE),2),'ref':'OSM 619485268; avenida 1192475893; punta 180098880; rotonda 121447000; acera 924753413'}
 OUT.mkdir(parents=True,exist_ok=True); (OUT/'origen.json').write_text(json.dumps(conf,ensure_ascii=False,indent=2)+"\n")
 terrace_terrain(park)
 clip_legacy_paving(park)
 zone_files(park, parterres)

if __name__=='__main__':main()
