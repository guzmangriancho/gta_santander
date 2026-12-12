"""Build the Gran Casino del Sardinero + Plaza de Italia from Catastro 6837001VP3163F.

Run at any path: python pipeline/landmarks/casino_sardinero.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
"""
from __future__ import annotations
import argparse, json, math, random, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare, distance, points
from shapely.geometry import box as rect
from shapely.geometry import Polygon, Point, MultiPolygon
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_32_14'
REF = '6837001VP3163F'
MATS = {
 'facade':('f5f3ec',.9,0,'fachada'), 'white':('eef0e6',.88,0,None),
 'stone':('d8d2c2',.92,0,'stone'), 'roofred':('cfc4ba',.9,0,'teja'),
 'slate':('a8adb3',.92,.03,'pizarra'), 'glass':('2e3a3d',.5,.3,None),
 'gold':('c9a44a',.6,.4,None), 'sign':('ffffff',.85,0,'signo'),
 'plaza':('b9b5ac',.92,0,'granito'), 'plazaband':('8f8b83',.94,0,None),
 'door':('4a3b2c',.8,.05,None), 'under':('8c877d',.94,0,None),
 'flagred':('c1512f',.88,0,None), 'flagyellow':('e3b73f',.88,0,None),
 'flagblue':('2a3f8f',.88,0,None), 'physics':('ffffff',1.0,0,None),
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
 def sphere(self,m,c,r,n=12,flat=1.0):
  x,y,z=c
  for i in range(n//2):
   t0,t1=math.pi*i/(n//2),math.pi*(i+1)/(n//2)
   for j in range(n):
    a0,a1=2*math.pi*j/n,2*math.pi*(j+1)/n
    def P(t,a): return (x+r*math.sin(t)*math.cos(a),y+r*flat*math.cos(t),z+r*math.sin(t)*math.sin(a))
    self.face(m,[P(t0,a1),P(t0,a0),P(t1,a0),P(t1,a1)])

def walls_with_texture(A,C,parts,base):
 """Extrude each cadastral part; facade texture v in meters (3.2 m floors)."""
 for hid,poly in parts:
  y0,y1=base,base+hid
  ring=list(orient(poly,sign=1.).exterior.coords)
  for a,b in zip(ring,ring[1:]):
   a,b=np.array(a),np.array(b)
   if np.linalg.norm(b-a)<.05: continue
   n=norm(np.array([b[1]-a[1],0,-(b[0]-a[0])]))
   pts=[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])]
   # Use wall distance, not world X (which collapses north/south walls).
   repeat=max(1,round(float(np.linalg.norm(b-a))/3.2))
   uv=[(0.,y0/3.2),(repeat,y0/3.2),(repeat,y1/3.2),(0.,y1/3.2)]
   A.face('facade',pts,uv,normal=n)
   C.face('physics',pts,normal=n)
  A.polygon('roofred' if hid<17 else 'slate',poly,y1,uvscale=.35)
  C.polygon('physics',poly,y1)

def pngs():
 rng=np.random.default_rng(311)
 out={}
 im=Image.new('RGB',(256,256),(242,237,226)); d=ImageDraw.Draw(im)
 # One 3.2 m floor per 256px tile, same language as the game's facade kit:
 # warm revoco wall, rectangular vano with white frame, sill and small railing.
 d.rectangle((0,0,255,255),fill=(242,237,226))
 d.rectangle((0,0,255,10),fill=(228,222,208))
 d.rectangle((86,58,170,214),fill=(247,244,234))
 d.rectangle((94,66,162,206),fill=(61,74,80))
 d.rectangle((94,130,162,138),fill=(247,244,234))
 d.rectangle((122,66,130,206),fill=(247,244,234))
 d.rectangle((80,214,176,226),fill=(238,233,220))
 for x in range(84,177,12): d.line((x,196,x,226),fill=(247,244,234),width=3)
 d.line((80,196,176,196),fill=(247,244,234),width=3)
 out['fachada']=im
 g=np.uint8(np.clip(rng.normal(185,7,(256,256)),0,255)); out['stone']=Image.fromarray(np.stack([g,g*.98,g*.92],2).astype('uint8'))
 im=Image.new('RGB',(256,256),(156,79,61)); d=ImageDraw.Draw(im)
 for row in range(8):
  y=row*32
  for x in range(16):
   xx=x*16-(row%2)*8; d.arc((xx,y,xx+16,y+36),0,180,fill=(140,68,52),width=3)
 out['teja']=im
 g=np.uint8(np.clip(rng.normal(152,5,(256,256)),0,255)); im=Image.fromarray(np.stack([g*.96,g,g*1.04],2).astype('uint8'))
 dd=ImageDraw.Draw(im)
 for x in range(0,256,32): dd.line((x,0,x,255),fill=(128,134,140),width=3)
 out['pizarra']=im
 g=np.uint8(np.clip(rng.normal(178,4,(256,256)),0,255)); im=Image.fromarray(np.stack([g,g,g*.985],2).astype('uint8'))
 dd=ImageDraw.Draw(im)
 for x in range(0,257,64): dd.line((x,0,x,255),fill=(150,147,140),width=2)
 for y in range(0,257,64): dd.line((0,y,255,y),fill=(150,147,140),width=2)
 out['granito']=im
 im=Image.new('RGB',(512,128),(245,243,236)); d=ImageDraw.Draw(im)
 d.rectangle((0,96,511,127),fill=(228,222,208))
 try: f=ImageFont.truetype('DejaVuSans-Bold.ttf',64)
 except: f=ImageFont.load_default()
 d.text((256,66),'CASINO',font=f,anchor='mm',fill=(150,110,40),stroke_width=1,stroke_fill=(120,90,30))
 out['signo']=im
 return out

def glb(path,mesh,images):
 import io
 blob=bytearray(); g={'asset':{'version':'2.0','generator':'gta_santander: Casino landmark'},'scene':0,'scenes':[{'nodes':[0]}],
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
 parts=[(float(p['height_m']),Polygon(p['outer_ring_local']).buffer(0)) for p in b['parts']]
 return parts,float(b['base_elevation_m']),np.array(cxz),d

def trim_merged_buildings(shell_world):
 path=CH/'buildings_mesh.bin';src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src);at=12
 assert (magic,ver)==(b'GTAB',2) and count in (3,4,12)
 out=bytearray(src[:12]); zone=Polygon(shell_world.exterior).buffer(.055);prepare(zone); removed=0
 for _ in range(count):
  nv,ni=struct.unpack_from('<II',src,at);at+=8
  vs=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
  xyz=src[at:at+24*nv];at+=24*nv
  ind=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3);at+=ni*4
  flag=intersects_xy(zone,vs[:,0],vs[:,2]); filt=flag[ind].all(axis=1); removed+=int(filt.sum()); clean=ind[~filt]
  out+=struct.pack('<II',nv,clean.size)+xyz+clean.astype('<i4').tobytes()
 assert at==len(src) and 100<removed<6000,removed
 print('Removed casino extrusion faces:',removed);path.write_bytes(out)

def build():
 A=Mesh(); C=Mesh()
 parts,base,cxz,d=cad_parts()
 # Move part geometry into world XZ.
 wparts=[(h,p if False else Polygon([(x+cxz[0],z+cxz[1]) for x,z in p.exterior.coords])) for h,p in parts]
 walls_with_texture(A,C,wparts,base)
 union=union_all([p.buffer(.006) for _,p in wparts]).buffer(.006)
 # Towers: merge 17.5 m parts into tower footprints, add slate domes and lanterns.
 towers=[p for h,p in wparts if h>=17.4]
 tw=union_all([t.buffer(.05) for t in towers]).buffer(.05)
 for g in getattr(tw,'geoms',[tw]):
  gb=g.bounds; c=Point((gb[0]+gb[2])/2,(gb[1]+gb[3])/2); r=min(gb[2]-gb[0],gb[3]-gb[1])*.5; top=base+17.5
  A.cylinder('white',(c.x,top,c.y),r*.8,.5,16)
  A.cylinder('white',(c.x,top+.5,c.y),r*.68,1.2,16)
  bulb_h=r*1.05
  A.lathe('slate',(c.x,top+1.68,c.y),r*.62,bulb_h,[(0.0,1.0),(0.18,1.05),(0.42,1.0),(0.66,0.8),(0.86,0.5),(0.97,0.16),(1.0,0.05)],16)
  A.cylinder('white',(c.x,top+1.68+bulb_h-.05,c.y),.28,.8,10)
  A.lathe('slate',(c.x,top+2.4+bulb_h,c.y),.34,.5,[(0.0,1.0),(0.6,0.7),(1.0,0.05)],10)
  A.polygon('white', g, top-.015)
  C.cylinder('physics',(c.x,top,c.y),r+.3,5.0,12)
 # Tie the pediment to the main hall rather than stopping at a shallow facade plane.
 bb=union.bounds; cx=(bb[0]+bb[2])/2; front=bb[1]; y0=base
 front_face=front-1.85; back=-1060.0
 assert union.intersection(rect(cx-6.75,front_face,cx+6.75,back)).area>50
 ped_top=y0+15.4
 for obj,mat in ((A,'facade'),(C,'physics')):
  obj.box(mat,(cx,(y0+ped_top)/2,(front_face+back)/2),(13.5,ped_top-y0,back-front_face))
 # Closed pediment volume with visible flanks at both oblique angles.
 w=7.0; roof_front=front_face-.18
 for obj,mat in ((A,'white'),(C,'physics')):
  obj.face(mat,[(cx-w,ped_top,roof_front),(cx+w,ped_top,roof_front),(cx,ped_top+2.6,roof_front)],normal=(0,0,-1))
  obj.face(mat,[(cx-w,ped_top,back),(cx,ped_top+2.6,back),(cx+w,ped_top,back)],normal=(0,0,1))
  for sgn in (-1,1):
   obj.face(mat,[(cx,ped_top+2.6,roof_front),(cx+sgn*w,ped_top,roof_front),(cx+sgn*w,ped_top,back),(cx,ped_top+2.6,back)],normal=(sgn*2.6,w,0))
 A.box('white',(cx,ped_top-.03,front_face),(2*w+.35,.30,.48))
 # CASINO sign + rose window + coat of arms
 A.face('sign',[(cx-4.4,ped_top-2.9,front_face-.03),(cx+4.4,ped_top-2.9,front_face-.03),(cx+4.4,ped_top-.7,front_face-.03),(cx-4.4,ped_top-.7,front_face-.03)],[(1,1),(0,1),(0,0),(1,0)],normal=(0,0,-1))
 A.box('glass',(cx,ped_top-4.4,front_face-.07),(1.9,2.7,.12))
 A.box('white',(cx,ped_top-2.9,front_face-.05),(2.3,.3,.14))
 # Entrance: double stair to a landing, arched door.
 for s in (-1,1):
  for i in range(6):
   y=y0+ .28*(i+1); z=front-2.2-i*.42
   A.box('stone',(cx+s*2.6,(y0+y)/2,z),(4.2,y-y0,.44))
  C.face('physics',[(cx+s*4.7,y0,front-2.2),(cx+s*.5,y0,front-2.2),(cx+s*.5,y0+1.68,front-4.9),(cx+s*4.7,y0+1.68,front-4.9)],normal=(0,.86,-.5))
 A.box('stone',(cx,y0+.84,front-5.6),(10.6,1.68,1.9)); C.box('physics',(cx,y0+.84,front-5.6),(10.6,1.68,1.9))
 A.box('door',(cx,y0+2.6,front_face-.05),(3.4,3.4,.2))
 A.face('glass',[(cx-1.5,y0+1.0,front_face-.07),(cx+1.5,y0+1.0,front_face-.07),(cx+1.5,y0+3.9,front_face-.07),(cx-1.5,y0+3.9,front_face-.07)],normal=(0,0,-1))
 # Three flags on the pediment roof.
 for i,(m0,m1) in enumerate([('flagred','flagyellow'),('flagblue','flagblue'),('flagred','flagyellow')]):
  fx=cx-2.2+i*2.2
  A.beam('white',(fx,ped_top+2.6-2.6*abs(fx-cx)/w-.06,front-.2),(fx,ped_top+5.6,front-.2),.05)
  for k in range(4):
   z0=front-.2
   A.face(m0 if not(i==0 and k==1) else m1,[(fx,ped_top+5.5-k*.35,z0),(fx,ped_top+5.5-(k+1)*.35,z0),(fx+1.15,ped_top+5.35-(k+1)*.35,z0-.2),(fx+1.15,ped_top+5.35-k*.35,z0-.2)])
 # Each balustrade has its own slab and short returns into the corresponding wing.
 # Find real front-wall intersections so supports don't stop in front of the walls.
 from shapely.geometry import LineString
 body=union_all([p for h,p in wparts if h>=7.9])
 y_deck=y0+5.40
 for lo,hi in ((cx-30.,cx-7.25),(cx+7.25,cx+31.)):
  for xa,xb in zip(np.linspace(lo,hi,8)[:-1],np.linspace(lo,hi,8)[1:]):
   links=[]
   for x in (xa,xb):
    cut=body.intersection(LineString([(x,front-3),(x,front+40)]))
    if cut.is_empty: break
    links.append(cut.bounds[1])
   if len(links)<2: continue
   za,zb=links
   if abs(za-zb)>2.5: continue
   inset=1.15; lip=[(xa,y_deck,za-inset),(xb,y_deck,zb-inset)]
   back_pts=[(xa,y_deck,za+.35),(xb,y_deck,zb+.35)]
   for obj,mat in ((A,'white'),(C,'physics')):
    obj.face(mat,[*lip,*reversed(back_pts)],normal=(0,1,0))
    obj.face(mat,[tuple(np.subtract(a,(0,.27,0))) for a in [*lip,*reversed(back_pts)]],normal=(0,-1,0))
    obj.face(mat,[lip[0],lip[1],tuple(np.subtract(lip[1],(0,.27,0))),tuple(np.subtract(lip[0],(0,.27,0)))],normal=(0,0,-1))
    for q,r,sgn in ((lip[0],back_pts[0],-1),(lip[1],back_pts[1],1)):
     obj.face(mat,[q,r,tuple(np.subtract(r,(0,.27,0))),tuple(np.subtract(q,(0,.27,0)))],normal=(sgn,0,0))
   a,b=map(np.array,lip)
   A.beam('white',a+(0,.84,.065),b+(0,.84,.065),.14)
   for t in np.linspace(0,1,max(3,round((xb-xa)/.43)),endpoint=False):
    x,y,z=a*(1-t)+b*t; A.box('white',(x,y+.37,z+.065),(.115,.74,.115))
   A.box('white',(xb,y_deck+.37,zb-inset+.065),(.13,.74,.13))
 return A,C,union,base,cxz,union_all([p.buffer(.006) for _,p in parts]).buffer(.006)

PLAZA_RING=[[1569.0,-1059.6],[1567.1,-1066.1],[1526.9,-1113.9],[1522.3,-1119.2],[1515.7,-1126.6],[1509.4,-1134.8],[1506.9,-1138.3],[1501.5,-1145.2],[1498.3,-1143.8],[1496.6,-1140.3],[1495.7,-1136.7],[1494.8,-1132.6],[1493.6,-1125.3],[1491.7,-1117.7],[1490.3,-1114.3],[1485.1,-1112.4],[1480.6,-1112.4],[1475.9,-1112.6],[1468.1,-1113.0],[1460.5,-1113.2],[1447.5,-1113.7],[1443.6,-1113.8],[1443.0,-1103.5],[1441.9,-1089.8],[1445.2,-1085.8],[1446.7,-1083.7],[1446.6,-1077.2],[1446.7,-1070.6],[1446.7,-1069.0],[1447.8,-1069.0],[1447.7,-1070.4],[1447.8,-1071.4],[1447.9,-1072.4],[1448.2,-1073.3],[1448.5,-1074.3],[1448.9,-1075.2],[1449.3,-1076.1],[1449.9,-1076.9],[1450.5,-1077.7],[1451.2,-1078.4],[1451.9,-1079.1],[1452.7,-1079.7],[1453.5,-1080.2],[1454.4,-1080.7],[1455.4,-1081.0],[1456.3,-1081.3],[1457.3,-1081.5],[1458.3,-1081.6],[1459.3,-1081.7],[1477.6,-1080.6],[1477.3,-1075.7],[1481.6,-1075.5],[1481.9,-1080.3],[1489.9,-1079.8],[1496.6,-1075.2],[1494.7,-1074.9],[1494.8,-1076.6],[1498.5,-1076.4],[1498.6,-1079.3],[1501.2,-1079.1],[1503.9,-1079.0],[1503.7,-1076.1],[1506.7,-1075.9],[1506.6,-1073.9],[1524.6,-1072.8],[1524.7,-1075.8],[1531.0,-1075.5],[1530.8,-1072.5],[1534.6,-1072.2],[1535.3,-1072.1],[1536.0,-1071.9],[1536.7,-1071.7],[1537.3,-1071.4],[1538.0,-1071.0],[1538.5,-1070.6],[1539.1,-1070.1],[1539.6,-1069.6],[1540.1,-1069.0],[1540.5,-1068.5],[1540.9,-1067.8],[1541.2,-1067.2],[1541.4,-1066.5],[1541.6,-1065.8],[1541.7,-1065.1],[1541.8,-1064.4],[1541.8,-1063.6],[1541.3,-1053.1],[1536.2,-1045.0],[1538.1,-1044.0],[1539.9,-1042.6],[1549.9,-1035.0],[1554.9,-1040.7],[1559.0,-1038.0],[1561.7,-1041.4],[1563.7,-1044.1],[1565.1,-1045.7],[1567.7,-1050.3],[1568.5,-1052.6],[1568.9,-1055.4],[1569.0,-1059.6]]

def plaza(A,C,union):
 ring=Polygon(PLAZA_RING).buffer(0)
 # Keep the restored shoulders/paths and asphalt. Only close the gaps inside
 # the existing Casino plaza footprint, at the same height as the new bake.
 covered=[]
 for cid in ('c_32_13','c_32_14'):
  chunk=CH.with_name(cid)
  center=json.loads((chunk/'road_graph.json').read_text())['chunk_center_world_xz']
  def collect(raw,off,nv,ni):
   pos=np.frombuffer(raw,'<f4',offset=off,count=3*nv).reshape(-1,3)
   normal=np.frombuffer(raw,'<f4',offset=off+12*nv,count=3*nv).reshape(-1,3)
   ix=np.frombuffer(raw,'<i4',offset=off+40*nv,count=ni).reshape(-1,3)
   xz=pos[:,[0,2]]+center
   lo_x,lo_z,hi_x,hi_z=ring.bounds
   xyz=xz[ix]
   sel=(normal[ix,1].min(1)>.5)&(xyz[:,:,0].max(1)>=lo_x)&(xyz[:,:,0].min(1)<=hi_x)&(xyz[:,:,1].max(1)>=lo_z)&(xyz[:,:,1].min(1)<=hi_z)
   for tri in xyz[sel]:
    polygon=Polygon(tri)
    if polygon.area>1e-7: covered.append(polygon)
  raw=(chunk/'pedestrian_mesh.bin').read_bytes()
  _,_,_,nv,ni=struct.unpack_from('<4s4I',raw)
  collect(raw,20,nv,ni)
  raw=(chunk/'roads_mesh.bin').read_bytes(); off=12
  for _ in range(3):
   nv,ni=struct.unpack_from('<II',raw,off); off+=8
   collect(raw,off,nv,ni); off+=nv*40+ni*4
 paved=ring.difference(union.buffer(.05)).difference(union_all(covered))
 roads=json.loads((ROOT/'config/pipeline_params.json').read_text())['roads']
 bias=float(roads['boolean_asphalt_clearance_m'])+float(roads['sidewalk_height_m'])
 for cid in ('c_32_13','c_32_14'):
  chunk=CH.with_name(cid)
  cx,cz=json.loads((chunk/'road_graph.json').read_text())['chunk_center_world_xz']
  gx,gz=cx-250,cz-250
  patch=paved.intersection(rect(gx,gz,gx+500,gz+500))
  if patch.is_empty: continue
  x0,z0,x1,z1=patch.bounds
  grid=np.fromfile(chunk/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)
  for iz in range(max(0,int((z0-gz)//5)),min(100,int((z1-gz)//5)+1)):
   for ix in range(max(0,int((x0-gx)//5)),min(100,int((x1-gx)//5)+1)):
    x,z=gx+5*ix,gz+5*iz
    a,b,c,d=grid[iz,ix],grid[iz,ix+1],grid[iz+1,ix],grid[iz+1,ix+1]
    tri_cells=[(Polygon([(x,z),(x+5,z),(x+5,z+5)]),lambda X,Z:a+(b-a)*(X-x)/5+(d-b)*(Z-z)/5),
               (Polygon([(x,z),(x+5,z+5),(x,z+5)]),lambda X,Z:a+(d-c)*(X-x)/5+(c-a)*(Z-z)/5)]
    for cell,sample in tri_cells:
     region=patch.intersection(cell)
     for poly in getattr(region,'geoms',[region]):
      if poly.geom_type!='Polygon' or poly.area<1.e-4: continue
      for t in constrained_delaunay_triangles(poly).geoms:
       uv=list(t.exterior.coords)[:3]
       pts=[(X,sample(X,Z)+bias,Z) for X,Z in uv]
       n=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0])); n*=1 if n[1]>0 else -1
       A.face('plaza',pts,[(X*.25,Z*.25) for X,Z in uv],normal=n)
       C.face('physics',pts,normal=n)
 return ring

def zone_files(ring):
 zdir=ROOT/'assets/mapa/zonas/sardinero/casino'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"sardinero/casino","nombre":"Gran Casino del Sardinero y Plaza de Italia","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 items=[{"id":"casino_plaza","asset_id":"casino_plaza","pos_xz":[1494.0,-1058.0],"snap_to_ground":False},
        {"id":"casino_sardinero","asset_id":"casino_sardinero","pos_xz":[1494.0,-1058.0],"y_offset":0.0,"rot_deg":0.0,"scale":1,"snap_to_ground":False,"collision_asset_id":"casino_colision","collision_layer":4}]
 rng=random.Random(210); pid=0
 # Pollarded plane trees framing the plaza, along its northern edge
 for x in np.arange(1468,1556,11.0):
  items.append({"id":f"casino_platano_{pid:02d}","asset_id":"pollard","pos_xz":[round(float(x),2),-1089.5],"rot_deg":round(rng.uniform(0,360),1),"scale":round(rng.uniform(.9,1.1),2),"snap_to_ground":True}); pid+=1
 # Benches and lamps around the plaza
 for i,x in enumerate(np.arange(1472,1552,16.0)):
  items.append({"id":f"casino_banco_{i:02d}","asset_id":"banco_piedra","pos_xz":[round(float(x),2),-1094.0],"rot_deg":0.0,"snap_to_ground":True})
 for i,x in enumerate(np.arange(1466,1558,23.0)):
  items.append({"id":f"casino_farola_{i:02d}","asset_id":"farola_globo","pos_xz":[round(float(x),2),-1091.8],"rot_deg":0.0,"snap_to_ground":True})
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 ipath=ROOT/'assets/biblioteca/catalogo/indice.json'; idx=json.loads(ipath.read_text())
 m=idx['recursos']['modelos']
 m['casino_sardinero']='assets/biblioteca/local/sardinero/casino/modelos/casino_sardinero.glb'
 m['casino_plaza']='assets/biblioteca/local/sardinero/casino/modelos/casino_plaza.glb'
 m['casino_colision']='assets/biblioteca/local/sardinero/casino/modelos/casino_colision.glb'
 ipath.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'sardinero/casino' not in zi['zonas']: zi['zonas'].append('sardinero/casino')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('casino zone items:',len(items))

ANCHOR=(1494.0,-1058.0)

def _shift(mesh,ax,az):
 for k in list(mesh.b):
  mesh.b[k]=[(x-ax,y,z-az,*rest) for (x,y,z,*rest) in mesh.b[k]]

def main():
 mdir=ROOT/'assets/biblioteca/local/sardinero/casino/modelos'; mdir.mkdir(parents=True,exist_ok=True)
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--trim-pristine',action='store_true',help='Trim the Catastro building from an original chunk mesh')
 args=parser.parse_args()
 A,C,union,base,cxz,union_local=build()
 paving=Mesh()
 ring=plaza(paving,C,union)
 _shift(A,*ANCHOR); _shift(C,*ANCHOR); _shift(paving,*ANCHOR)
 images=pngs()
 glb(mdir/'casino_sardinero.glb',A,images)
 glb(mdir/'casino_plaza.glb',paving,images)
 glb(mdir/'casino_colision.glb',C,{})
 if args.trim_pristine: trim_merged_buildings(union_local)
 zone_files(ring)

if __name__=='__main__':main()
