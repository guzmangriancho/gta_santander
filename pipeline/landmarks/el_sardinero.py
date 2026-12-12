"""Build the match bowl from Catastro 5542090VP3154D, plus its local GTAB/GTAT edits.

Run at any path: python pipeline/landmarks/el_sardinero.py
Build-only requirements: numpy, shapely>=2.1, Pillow + DejaVu Sans Bold.
No network access or downloaded artwork is needed.
"""
from __future__ import annotations
import json, math, random, struct
from collections import defaultdict
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, constrained_delaunay_triangles, intersects_xy, prepare, distance, points
from shapely.geometry import Polygon, Point, LineString
from shapely.geometry.polygon import orient

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT/'game/landmarks/el_sardinero'
CH = ROOT/'data/processed/world/chunks/c_30_15'
ANGLE = math.radians(-21.19)
AXES = np.array([[math.cos(ANGLE),math.sin(ANGLE)],[-math.sin(ANGLE),math.cos(ANGLE)]])
PITCH_Y = 8.10
# Separate small meshes by material, sorted for deterministic outputs.
MATS = {
 'turf0':('678247',.97,0,'grass'), 'turf1':('728f50',.97,0,'grass'),
 'turfEdge':('648645',.97,0,'grass'), 'white':('e9eee1',.89,0,None),
 'pave':('a49d8e',.92,0,'stone'), 'concrete':('afa99a',.92,0,'stone'),
 'rib':('c2beb0',.92,0,'stone'), 'step':('92948e',.94,0,'stone'),
 'plinth':('8c877d',.94,0,'brick'), 'asphalt':('666767',.95,0,'stone'),
 'aluminum':('8c9090',.71,.30,'metal'), 'roof':('93958f',.79,.17,'metal'),
 'under':('555b55',.91,.15,'metal'), 'beam':('686f67',.84,.2,'stone'),
 'glass':('405556',.25,.39,None), 'glass2':('5d777c',.29,.31,None),
 'dark':('202828',.87,.05,None), 'door':('283a33',.76,.05,'metal'),
 'frame':('bbc4bf',.45,.45,None), 'green':('135c38',.78,.03,None),
 'lightgreen':('5a8851',.8,.03,None), 'accent':('398453',.76,.03,None), 'warmPave':('9c7d70',.92,0,'brick'), 'warmLime':('b7af9b',.93,0,'stone'),
 'score':('273431',.88,.05,'screen'), 'flagred':('8d302a',.88,0,None),
 'flagwhite':('dddbce',.88,0,None), 'flagnavy':('26375e',.88,0,None),
 'flagyellow':('d8a83a',.88,0,None), 'sign':('ffffff',.8,0,'sign'),
 'led':('ffffff',.8,0,'led'), 'net':('c7d5c4',.96,0,None),
 'seat':('ffffff',.64,.02,None), 'physics':('ffffff',1.0,0,None),
}
RNG = random.Random(3921)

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
  # A repeated projection is fine for tiny surface texture; custom signs use their own UVs.
  if uv is None:
   axis=int(np.argmax(np.abs(n)))
   uv=[((p[0] if axis!=0 else p[2])/4,(p[2] if axis==1 else p[1])/4) for p in pts]
  ix=(0,1,2) if len(pts)==3 else (0,1,2,0,2,3)
  if np.dot(np.cross(b-a,c-a),n)<0: ix=tuple(i for k in range(0,len(ix),3) for i in (ix[k],ix[k+2],ix[k+1]))
  self.b[m].extend((*pts[i],*n,*uv[i]) for i in ix)
 def ground(self,m,x0,x1,z0,z1,y):
  self.face(m,[(x0,y,z0),(x0,y,z1),(x1,y,z1),(x1,y,z0)],normal=(0,1,0))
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
 def polygon(self,m,poly,y):
  for t in constrained_delaunay_triangles(poly).geoms:
   self.face(m,[(x,y,z) for x,z in list(t.exterior.coords)[:3]],normal=(0,1,0))


def pngs():
 rng=np.random.default_rng(341)
 out={}
 specs={'grass':(228,6,14),'stone':(224,9,15),'metal':(223,4,10),'brick':(221,9,19),'screen':(205,4,8)}
 for name,(base,noise,shade) in specs.items():
  w=256; yy,xx=np.indices((w,w)); pix=rng.normal(base,noise,(w,w));
  pix+=np.repeat(np.repeat(rng.normal(0,shade*.3,(16,16)),16,axis=0),16,axis=1)
  if name=='grass': pix+=10*np.sin(2*math.pi*(xx*9+yy*3)/w)*rng.random((w,w))
  if name=='metal': pix-=shade*((xx%8==0)|(xx%8==1)); pix+=8*(xx%8==2)
  if name=='brick': pix-=shade*((yy%16<2)|((xx+yy//16%2*16)%32<2)); pix+=((yy%16)>=2)*5
  if name=='screen': pix-=shade*((xx%4==0)|(yy%4==0))
  g=np.uint8(np.clip(pix,0,255)); out[name]=Image.fromarray(np.stack((g,g,g),2))
 # Draw the sign lettering and a deliberately hand-drawn simplified club badge, no photo embeds.
 im=Image.new('RGB',(1536,336),'#343a39'); d=ImageDraw.Draw(im)
 for y in range(0,336,6): d.line((0,y,1536,y),fill='#414946')
 for x in range(0,1536,6): d.line((x,0,x,336),fill='#303735')
 d.rectangle((5,8,1530,328),outline='#8d9690',width=5)
 def font(sz): return ImageFont.truetype('DejaVuSans-Bold.ttf',sz)
 d.text((50,160),'REAL RACING CLUB',font=font(104),anchor='ls',fill='#eeeee4',stroke_width=1,stroke_fill='#23302a')
 d.text((52,244),'CAMPOS DE SPORT DE EL SARDINERO',font=font(45),anchor='ls',fill='#e4e8df')
 cx,cy=1328,185; d.ellipse((cx-105,cy-106,cx+105,cy+106),fill='#f5edd3',outline='#8aaa6d',width=5)
 d.ellipse((cx-65,cy-66,cx+65,cy+66),fill='#214736',outline='#202924',width=4)
 d.polygon([(cx-47,cy-40),(cx-4,cy-48),(cx+47,cy-29),(cx+34,cy+14),(cx-15,cy+2),(cx-47,cy+15)],fill='#3a9652')
 d.polygon([(cx-47,cy-40),(cx-20,cy-44),(cx-15,cy+2),(cx-47,cy+15)],fill='#f3f1d9')
 d.line((cx-44,cy-48,cx-44,cy+40),width=4,fill='#efdb99')
 d.ellipse((cx-23,cy+14,cx+23,cy+55),fill='#9a5943',outline='#563a36',width=4)
 d.arc((cx-18,cy+18,cx+17,cy+56),60,300,fill='#653b32',width=3)
 d.text((cx,cy-82),'RACING',font=font(20),anchor='mm',fill='#22392d');d.text((cx,cy+81),'SANTANDER',font=font(17),anchor='mm',fill='#22392d')
 d.polygon([(cx-43,cy-104),(cx-58,cy-139),(cx-30,cy-125),(cx-17,cy-144),(cx,cy-131),(cx+17,cy-144),(cx+30,cy-125),(cx+58,cy-139),(cx+43,cy-104)], fill='#b4533f',outline='#eac76d',width=5)
 d.line((cx-45,cy-106,cx+45,cy-106),fill='#eac76d',width=8)
 out['sign']=im
 im=Image.new('RGB',(1024,80),'#155734'); d=ImageDraw.Draw(im); d.rectangle((0,0,1023,79),outline='#618a6a',width=2)
 for col,t in [(128,'RACING'),(384,'SANTANDER'),(640,'REAL RACING CLUB'),(896,'EL SARDINERO')]:
  d.text((col,40),t,font=font(25),anchor='mm',fill='#e1ebdf')
 out['led']=im
 return out


def glb(path,mesh,images):
 """Write a deterministic, indexed glTF. Geometry is in meters, Y up."""
 import io
 blob=bytearray(); g={'asset':{'version':'2.0','generator':'gta_santander: Catastro landmark'},'scene':0,'scenes':[{'nodes':[0]}],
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
  mat={'name':name,'pbrMetallicRoughness':attrs, 'doubleSided':name in {'net','green','flagred','flagnavy','flagwhite','flagyellow','white'}}
  g['materials'].append(mat)
  vs,idx=np.unique(np.round(np.asarray(entries,dtype=np.float32),5),axis=0,return_inverse=True)
  p=attr(np.ascontiguousarray(vs[:,:3]),5126,'VEC3',34962,True)
  n=attr(np.ascontiguousarray(vs[:,3:6]),5126,'VEC3',34962)
  t=attr(np.ascontiguousarray(vs[:,6:]),5126,'VEC2',34962)
  idx=idx.astype('<u2' if len(vs)<65536 else '<u4'); ix=attr(idx,5123 if idx.itemsize==2 else 5125,'SCALAR',34963)
  g['meshes'][0]['primitives'].append({'attributes':{'POSITION':p,'NORMAL':n,'TEXCOORD_0':t},'indices':ix,'material':len(g['materials'])-1})
  print(f'{path.stem}: {name:11} {len(vs):6} verts {len(idx)//3:6} tris')
 blob.extend(b'\0'*((-len(blob))%4));g['buffers']=[{'byteLength':len(blob)}]
 text=json.dumps(g,separators=(',',':')).encode();text+=b' '*((-len(text))%4)
 path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(text)+len(blob))+struct.pack('<I4s',len(text),b'JSON')+text+struct.pack('<I4s',len(blob),b'BIN\0')+blob)


def cad_frame():
 d=json.loads((CH/'buildings_and_pois.json').read_text()); b=next(b for b in d['buildings'] if b['ref_catastro']=='5542090VP3154D');
 # Only the contiguous stadium parts. Three detached structures share this building reference.
 parts={int(p['part_id'].rsplit('part',1)[1]):Polygon(p['outer_ring_local']).buffer(0) for p in b['parts']}
 assert set(parts)==set(range(1,21)); shape=union_all([parts[n].buffer(.006) for n in range(3,20)]).buffer(.006)
 assert shape.geom_type=='Polygon' and len(shape.interiors)==1 and 10600<shape.area<10800
 center=np.array(Polygon(shape.interiors[0]).centroid.coords[0]); center=np.round(center,3)
 def in_frame(pts): return (np.asarray(pts)-center)@AXES.T
 p=orient(Polygon(in_frame(shape.exterior.coords),[in_frame(shape.interiors[0].coords)]).simplify(.16),sign=1.)
 return p,shape,center,d['chunk_center_world_xz']


def trim_merged_buildings(shell):
 """Remove only GTAB triangles on the aligned parcel, retaining all other indices and source records."""
 path=CH/'buildings_mesh.bin';src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src);at=12
 assert (magic,ver)==(b'GTAB',2) and count in (3,4,12)
 out=bytearray(src[:12]); zone=Polygon(shell.exterior).buffer(.055);prepare(zone); removed=0
 for _ in range(count):
  nv,ni=struct.unpack_from('<II',src,at);at+=8
  if nv==0 or ni==0:
   out+=struct.pack('<II',0,0)
   continue
  vs=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
  xyz=src[at:at+24*nv];at+=24*nv
  ind=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3);at+=ni*4
  flag=intersects_xy(zone,vs[:,0],vs[:,2]); filt=flag[ind].all(axis=1); removed+=int(filt.sum()); clean=ind[~filt]
  if clean.size==0:
   out+=struct.pack('<II',0,0)
  else:
   out+=struct.pack('<II',nv,clean.size)+xyz+clean.astype('<i4').tobytes()
 assert at==len(src) and (removed==0 or 1750<removed<12000),removed
 print('Removed stadium extrusion faces:',removed);path.write_bytes(out)


def terrace_terrain(shell, owner_center):
 """Lower the 5 m MDT mesh beneath the bowl, with an outer blend. Keep parcel surroundings."""
 for chunk in [CH, CH.with_name('c_30_14')]:
  center=json.loads((chunk/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
  offset=np.asarray(center)-owner_center
  _terrace_chunk(chunk/'terrain_mesh.bin',shell,offset)

def _terrace_chunk(path, shell, offset):
 src=path.read_bytes(); magic,ver,w,h=struct.unpack_from('<4sIII',src);assert (magic,w,h)==(b'GTAT',101,101)
 grid=np.frombuffer(src,dtype='<f4',offset=16,count=w*h*3).copy().reshape(h,w,3)
 core=Polygon(shell.exterior).buffer(-4.5); s=distance(core,points(grid[:,:,0]+offset[0],grid[:,:,2]+offset[1])); fall=np.clip(1-s/6.5,0,1)
 old=grid[:,:,1].copy(); grid[:,:,1]=np.minimum(grid[:,:,1], 7.07 + (1-fall)*3.6)
 grid[:,:,1][fall<=0]=old[fall<=0]
 normals=np.frombuffer(src,dtype='<f4',offset=16+w*h*12,count=w*h*3).copy().reshape(h,w,3)
 gz,gx=np.gradient(grid[:,:,1],5.,5.); norm=np.stack((-gx,np.ones_like(gx),-gz),axis=-1);norm/=np.linalg.norm(norm,axis=-1,keepdims=True)
 affect=fall>0
 affect[1:,:]|=fall[:-1,:]>0; affect[:-1,:]|=fall[1:,:]>0
 affect[:,1:]|=fall[:,:-1]>0; affect[:,:-1]|=fall[:,1:]>0
 normals[affect]=norm[affect]
 path.write_bytes(src[:16]+grid.astype('<f4').tobytes()+normals.astype('<f4').tobytes())
 path.with_name('terrain_heightmap.bin').write_bytes(grid[:,:,1].astype('<f4').tobytes())
 print(path.parent.name, 'local blend samples:',int((fall>0).sum()))

def bowl(shell,mesh,phys):
 A=mesh; C=phys; y=PITCH_Y
 def ln(a,b,width=.115,m='white',dy=.017):
  a,b=np.array(a,float),np.array(b,float);du=norm(b-a);n=np.array([-du[1],du[0]])*width/2
  A.face(m,[(u,y+dy,v) for u,v in (a+n,b+n,b-n,a-n)],normal=(0,1,0))
 def arc(center,r,lo,hi,n=64):
  v=[np.array(center)+r*np.array([math.cos(t),math.sin(t)]) for t in np.linspace(lo,hi,n+1)]
  for a,b in zip(v,v[1:]):ln(a,b)
 C.ground('physics',-36.55,36.55,-56.25,56.25,y)
 for z0,z1 in zip(np.linspace(-56.25,56.25,17)[:-1],np.linspace(-56.25,56.25,17)[1:]):
  A.ground('turf'+str(round((z0+56.25)/7.03125)%2),-36.55,36.55,z0,z1,y)
 for s in (-1,1):
  ln((s*34,-52.5),(s*34,52.5));ln((-34,s*52.5),(34,s*52.5))
  for w,d in ((20.16,16.5),(9.16,5.5)):
   for x in (-w,w):ln((x,s*52.5),(x,s*(52.5-d)))
   ln((-w,s*(52.5-d)),(w,s*(52.5-d)))
  for xs in (-1,1):
   hd=math.atan2(-s,-xs);arc((xs*34,s*52.5),1,hd-math.pi/4,hd+math.pi/4,12)
  theta=math.asin(5.5/9.15)
  if s<0: arc((0,-41.5),9.15,theta,math.pi-theta,40)
  else: arc((0,41.5),9.15,math.pi+theta,2*math.pi-theta,40)
  arc((0,s*41.5),.12,0,math.tau,20);ln((-.11,s*41.5),(.11,s*41.5),.12)
  # White 7.32m x 2.44m goal, with a modeled box net and shallower upper run.
  z=s*52.52; far=z+s*2.18; back=z+s*1.43; low=y+.055; high=y+2.49
  for x in (-3.72,3.72):
   A.beam('white',(x,y,z),(x,high,z),.12)
   A.beam('frame',(x,y,far),(x,high,back),.045)
   A.beam('net',(x,low,z),(x,low,far),.03)
  A.beam('white',(-3.72,high,z),(3.72,high,z),.12)
  A.beam('frame',(-3.72,high,back),(3.72,high,back),.047)
  for x in np.linspace(-3.72,3.72,45):
   A.beam('net',(x,high-.06,z),(x,high-.06,back),.009)
   A.beam('net',(x,high-.06,back),(x,low,far),.009)
  for zz in np.linspace(z,back,10): A.beam('net',(-3.72,high-.06,zz),(3.72,high-.06,zz),.009)
  for t in np.linspace(0,1,16):
   yy=low+t*(high-.06-low);zz=far+(back-far)*t
   A.beam('net',(-3.72,yy,zz),(3.72,yy,zz),.009)
   for x in (-3.72,3.72): A.beam('net',(x,yy,z),(x,yy,zz),.009)
  for x0 in (-3.72,3.72):
   for r in np.linspace(0,1,12): A.beam('net',(x0,low,z+r*(far-z)),(x0,high-.06,z+r*(back-z)),.009)
  for u in (-34.15,34.15):
   zc=s*52.64; A.beam('white',(u,y,zc),(u,y+1.54,zc),.034)
   A.face('green',[(u,y+1.5,zc),(u+.47,y+1.5,zc+s*.13),(u+.44,y+1.18,zc+s*.18),(u,y+1.2,zc)])
 ln((-34,0),(34,0));arc((0,0),9.15,0,math.tau,92);ln((-.105,0),(.105,0),.13)
 # Sideline moats and exterior set dressing. Leave a deck across each moat.
 for sign in (-1,1):
  x0,x1=sorted((sign*36.55,sign*40.5)); C.ground('physics',x0,x1,-55,55,7.23); A.ground('dark',x0,x1,-55,55,7.24)
  for xc in (x0,x1):
   A.box('step',(xc,7.68,0),(.19,.86,110)); C.box('physics',(xc,7.68,0),(.15,.86,110))
  for z in (-47,0,47):
   A.box('pave',((x0+x1)/2,8.035,z),(x1-x0,.13,4.6)); C.box('physics',((x0+x1)/2,8.035,z),(x1-x0,.13,4.6))
  xa,xb=sorted((sign*40.5,sign*43.2));A.ground('pave',xa,xb,-61,61,y);C.ground('physics',xa,xb,-61,61,y)
 for sign in (-1,1):
  aa,bb=sorted((sign*56.25,sign*63.1));A.ground('turfEdge',-42.97,42.97,aa,bb,y);C.ground('physics',-42.97,42.97,aa,bb,y)
 # Stadium boards and strips bordering the pitch; discontinuities at the tunnel crossings.
 def panel_box(p,s,angle=0): A.box('dark',p,s,angle)
 for x in (-40.2,40.2):
  for a,b in ((-54.6,-49.5),(-44.6,-2.6),(2.6,44.6),(49.5,54.6)):
   panel_box((x,y+.46,(a+b)/2),(.28,.93,b-a));C.box('physics',(x,y+.46,(a+b)/2),(.28,.93,b-a))
   nx=1 if x<0 else -1; xx=x+nx*.145
   uv=[(0,1),(0,0),((b-a)/30,0),((b-a)/30,1)]; zz=(b,a) if x<0 else (a,b)
   A.face('led',[(xx,y+.13,zz[0]),(xx,y+.81,zz[0]),(xx,y+.81,zz[1]),(xx,y+.13,zz[1])],uv,normal=(nx,0,0))
 for sg in (-1,1):
  z=sg*60.75; panel_box((0,y+.47,z),(81,.94,.25));C.box('physics',(0,y+.47,z),(81,.94,.25))
  zz=z-sg*.13; xx=(40.5,-40.5) if sg==1 else (-40.5,40.5)
  A.face('led',[(xx[0],y+.12,zz),(xx[0],y+.85,zz),(xx[1],y+.85,zz),(xx[1],y+.12,zz)],[(0,1),(0,0),(2.7,0),(2.7,1)],normal=(0,0,-sg))
 # Technical areas: curved dugout shells, translucent-looking muted panels and benches.
 for zc in (-13.4,13.4):
  for i in range(6):
   a=math.radians(12+i*14);b=math.radians(12+(i+1)*14)
   def pt(t,z):return (-42.8+1.65*math.cos(t),y+.36+1.82*math.sin(t),z)
   for z in np.linspace(zc-4.9,zc+4.9,8): A.beam('frame',pt(a,z),pt(b,z),.046)
   for z0,z1 in zip(np.linspace(zc-4.9,zc+4.9,8)[:-1],np.linspace(zc-4.9,zc+4.9,8)[1:]):
    p=[pt(a,z0),pt(b,z0),pt(b,z1),pt(a,z1)]; A.face('glass2',p,normal=(.2,1,0));A.face('glass',p,normal=(-.2,-1,0))
  A.box('green',(-42.5,y+.55,zc),(.46,.13,9.25))
  A.box('green',(-42.68,y+.75,zc),(.13,.45,9.25))


def stands(A,C):
 # Mapping: along = left-to-right from the pitch, depth = outward from first row.
 sides=[('east',42.4,59.4,17.15),('west',42.8,59.4,24.8),('north',63.0,41.9,19.0),('south',63.0,41.9,19.0)]
 chairs=[]
 font=ImageFont.truetype('DejaVuSans-Bold.ttf',128); title=Image.new('L',(640,160)); d=ImageDraw.Draw(title);d.text((320,80),'RACING',font=font,anchor='mm',fill=255)
 L=title.crop(title.getbbox()).resize((int(79/.52),9),Image.Resampling.LANCZOS)
 for name,outer,half,budget in sides:
  y0=PITCH_Y+.64
  def P(a,h,d):
   if name=='east':return (outer+d,h,a)
   if name=='west':return (-outer-d,h,-a)
   if name=='north':return (a,h,-outer-d)
   return (-a,h,outer+d)
  def strip(m,a0,a1,d0,d1,h0,h1=None,n=(0,1,0),M=A):
   h1=h0 if h1 is None else h1
   M.face(m,[P(a0,h0,d0),P(a0,h1,d1),P(a1,h1,d1),P(a1,h0,d0)],normal=n)
  def wall(m,a0,a1,d,h0,h1,inward=True,M=A):
   pn=np.array(P(0,0,0))-P(0,0,1); normal=pn if inward else -pn
   M.face(m,[P(a0,h0,d),P(a0,h1,d),P(a1,h1,d),P(a1,h0,d)],normal=normal)
  def rail(a0,a1,d,h):
   A.beam('frame',P(a0,h,d),P(a1,h,d),.069)
   A.beam('frame',P(a0,h-.48,d),P(a1,h-.48,d),.047)
   for ia in np.linspace(a0,a1,max(2,round((a1-a0)/2.5)+1)):A.beam('frame',P(ia,h-.92,d),P(ia,h,d),.046)
  blks=[(-half+i*(2*half)/8,-half+(i+1)*(2*half)/8) for i in range(8)]
  lower_n=9; lower_depth=.665; lower_rise=.38
  upper_n=13 if name in ('east','west') else 13
  upper0=lower_n*lower_depth+2.7; upper_h=y0+lower_n*lower_rise+1.05+(1.4 if name=='west' else 0)
  upper_depth=.61 if name=='east' else .675
  upper_rise=.405 if name=='west' else .40
  for tier,(nrows,first,first_h,tread,rise) in enumerate(((lower_n,0,y0,lower_depth,lower_rise),(upper_n,upper0,upper_h,upper_depth,upper_rise))):
   for row in range(nrows):
    h=first_h+row*rise; df=first+row*tread; back=df+tread
    for j,(a0,a1) in enumerate(blks):
     stair=0.58; at=a0+stair; bt=a1-stair
     # A real opening through the middle of the west lower tier and a series of visual vomitories.
     split=(name=='west' and tier==0 and j in (3,4) and row<7)
     void=(tier==1 and row<3 and j in (1,3,4,6))
     if split:
      if j==3:bt=min(bt,-2.55)
      else:at=max(at,2.55)
     center=(at+bt)/2; ranges=[(at,center-1.12),(center+1.12,bt)] if void else [(at,bt)]
     for left,right in ranges:
      strip('step',left,right,df,back,h)
      wall('step',left,right,df,h-rise,h)
      strip('physics',left,right,df,back,h,M=C)
      wall('physics',left,right,df,h-rise,h,M=C)
      count=max(1,int((right-left)/.50)); step=(right-left)/count
      for k in range(count):
       a=left+(k+.5)*step; name_c=''
       if name=='east' and tier==1 and 2<=row<11 and abs(a)<39.5:
        ix=min(L.width-1,max(0,int((a+39.5)/79*L.width))); iz=10-row
        if L.getpixel((ix,iz))>115:name_c='e7ebe4'
        elif iz>0 and ix>1 and L.getpixel((ix-2,iz-1))>145:name_c='14241d'
       if name in ('north','south') and tier==0 and abs(a)>37 and row<6 and (row+int(a))%6<4:name_c='c6d1c4'
       if not name_c:
        pool=('4e7956','4b7650','456f47','527a52','577f55') if tier else ('538451','577f4d','638a53','58814d','59834e')
        name_c=RNG.choice(pool)
       degree={'north':0,'south':math.pi,'east':-math.pi/2,'west':math.pi/2}[name]
       chairs.append([*P(a,h+.009,df+tread*.68),degree,*rgb(name_c)[:3]])
     if void:
      wall('dark',center-1.10,center+1.10,back-.035,first_h-.85,first_h+1.4)
    for j in range(1,len(blks)):
     if name=='west' and tier==0 and j==4:continue
     a=blks[j][0]
     # Two walkable substeps per row instead of a full height seat riser.
     for x0,x1,hh in ((df,(df+back)*.5,h-rise*.5),((df+back)*.5,back,h)):
      strip('step',a-.58,a+.58,x0,x1,hh);strip('physics',a-.58,a+.58,x0,x1,hh,M=C)
      wall('step',a-.58,a+.58,x0,hh-rise*.5,hh)
   back=first+nrows*tread; h=first_h+(nrows-1)*rise
   next_depth=upper0-.09 if tier==0 else budget-.8
   strip('pave',-half,half,back,next_depth,h)
   strip('physics',-half,half,back,next_depth,h,M=C)
   if tier==0:
    wall('green',-half,half,upper0-.03,h,upper_h-.14)
    # Lounge glazing only on western main stand.
    if name=='west':
     for i in range(16):
      a=-half+.73+i*(2*half-1.46)/16
      ab=a+(2*half-1.46)/16-.37
      wall('glass2' if i%3==0 else 'glass',a,ab,upper0-.07,h+.37,upper_h-.43)
      A.beam('frame',P((a+ab)/2,h+.37,upper0-.083),P((a+ab)/2,upper_h-.43,upper0-.083),.05)
     A.beam('frame',P(-half,h+.33,upper0-.085),P(half,h+.33,upper0-.085),.09)
    rail(-half+.6,half-.6,upper0-.22,h+1.12)
   if tier==1: rail(-half+.6,half-.6,back+.68,h+1.10)
  roofbase=21.45 if name=='west' else 19.0
  dw=budget-.42 if name in ('north','south') else (16.0 if name=='east' else 23.35)
  wall('beam',-half,half,dw,h+1.14,roofbase-.75)
  for a,b in zip(np.linspace(-half,half,17)[:-1],np.linspace(-half,half,17)[1:]):
   wall('plinth',a,min(a+.46,b),dw-.09,roofbase-.75,roofbase+.74)
   wall('glass2',a+.46,b,dw+.04,roofbase-.72,roofbase+.32)
  if name=='east':
   for idx,(a,b) in enumerate(zip(np.linspace(-half,half,10)[:-1],np.linspace(-half,half,10)[1:])):
    pa,pb=P(b,20.58,-1.0),P(a,20.58,-1.0);pc,pd=P(a,19.91,-1.0),P(b,19.91,-1.0)
    A.face('led',[pa,pb,pc,pd],[(0,0),(1,0),(1,1),(0,1)],normal=(-1,0,0))
  # The concrete west seating is open over the passage, with a paved floor from street to pitch.
  if name=='west':
   strip('pave',-2.45,2.45,-2.3,28.9,8.10,8.27)
   strip('physics',-2.45,2.45,-2.3,28.9,8.10,8.27,M=C)
   for edge in (-2.47,2.47):
    A.beam('concrete',P(edge,9.38,0),P(edge,9.38,26.5),.24,2.58)
    C.beam('physics',P(edge,9.38,0),P(edge,9.38,26.5),.24,2.58)
   strip('dark',-2.49,2.49,4.7,26.5,10.95,n=(0,-1,0))
   wall('green',-2.50,2.50,.06,10.33,11.01)
 return chairs

def exterior(shell,A,C):
 # Build the slab and facade from the actual outer cadastral boundary, including western entrance offsets.
 # Cut away just the central west opening below the weather band. Upper facade is continuous.
 from shapely.geometry import box as rect
 S=Polygon(shell.exterior); outline=orient(S,sign=1.); inner=rect(-41.4,-63.9,41.4,63.9).buffer(2.7,quad_segs=8)
 belt=outline.difference(inner); A.polygon('pave',belt,8.13); C.polygon('physics',belt,8.13)
 curb=outline.buffer(1.25,quad_segs=4).difference(outline); A.polygon('pave',curb,8.09); C.polygon('physics',curb,8.09)
 # Paved western apron with a brick band and a straight connection to the map's crossing.
 for xa,xb,mat in [(-74.5,-73.2,'warmPave'),(-73.2,-69.0,'warmLime'),(-69.0,-64.4,'pave')]:
  slab=rect(xa,-56.2,xb,56.2).difference(outline.buffer(1.245))
  A.polygon(mat,slab,8.11); C.polygon('physics',slab,8.11)
 for st in range(-55,56,5):
  A.ground('step',-74.43,-69.90,st,st+.027,8.124)
 for z in (-49.0,-24.0,0,24.0,49.0):
  A.ground('warmLime',-79.4,-73.8,z-1.22,z+1.22,8.12); C.ground('physics',-79.4,-73.8,z-1.22,z+1.22,8.12)
 floor=outline.difference(rect(-44,-64,44,64)); A.polygon('concrete',floor,8.10)
 def e_y(x,z):return 20.9+2.15*np.clip((-x-34)/24,0,1)
 def o_y(x,z):return e_y(x,z)-.74
 def roof_pair(theta):
  v=np.array((math.cos(theta),math.sin(theta))); far=LineString([(0,0),v*160]);
  # The farthest intersection handles the small re-entrant facade edges without covering adjacent land.
  def edge(p):
   h=p.boundary.intersection(far); pts=list(getattr(h,'geoms',[h])); pt=max(pts,key=lambda p:p.distance(Point(0,0)))
   return np.array(pt.coords[0])
  i=edge(inner); o=edge(outline.buffer(-.75,quad_segs=3)); return i,o
 polys=list(outline.exterior.coords)
 for a,b in zip(polys,polys[1:]):
  a,b=np.array(a),np.array(b); tangent=norm(b-a); n=np.array((tangent[1],-tangent[0])); n3=(n[0],0,n[1]); length=np.linalg.norm(b-a)
  if length<.12:continue
  def surf(m,p,q,y0,y1):
   Y=lambda r,y:float(y(*r) if callable(y) else y); A.face(m,[(p[0],Y(p,y0),p[1]),(p[0],Y(p,y1),p[1]),(q[0],Y(q,y1),q[1]),(q[0],Y(q,y0),q[1])],normal=n3)
  # Dark masonry under the folded concrete wall, followed by glazing band and ribbed sheet cladding.
  west=a[0]<-62 and b[0]<-62
  if west and min(a[1],b[1])<2.56 and max(a[1],b[1])>-2.56 and length>5 and abs(b[1]-a[1])>5:
   t0,t1=sorted(((-2.55-a[1])/(b[1]-a[1]),(2.55-a[1])/(b[1]-a[1]))); segments=[(a,a+np.clip(t0,0,1)*(b-a)),(a+np.clip(t1,0,1)*(b-a),b)]
  else:segments=[(a,b)]
  for p,q in segments:
   if np.linalg.norm(q-p)<.03:continue
   surf('plinth',p,q,6.75,11.80)
   C.face('physics',[(p[0],6.8,p[1]),(p[0],11.78,p[1]),(q[0],11.78,q[1]),(q[0],6.8,q[1])],normal=n3)
  if west:
   for j in range(max(1,int(length//10))):
    w0,w1=j/max(1,int(length//10)),(j+1)/max(1,int(length//10)); ap=a+(b-a)*w0; bp=a+(b-a)*w1; m0=ap+(bp-ap)*.19; m1=ap+(bp-ap)*.81
    def q(p,h):return (p[0]+n[0]*.39,h,p[1]+n[1]*.39)
    A.face('concrete',[q(ap,11.48),q(ap,15.54),q(m0,15.54),q(m0,12.48)],normal=n3)
    A.face('concrete',[q(m0,12.48),q(m0,15.54),q(m1,15.54),q(m1,12.48)],normal=n3)
    A.face('concrete',[q(m1,12.48),q(m1,15.54),q(bp,15.54),q(bp,11.48)],normal=n3)
    A.face('plinth',[tuple((q(ap,11.48)[0]-n[0]*.43,11.48,q(ap,11.48)[2]-n[1]*.43)),q(ap,11.48),q(m0,12.48),tuple((q(m0,12.48)[0]-n[0]*.43,12.48,q(m0,12.48)[2]-n[1]*.43))],normal=(0,-1,0))
   surf('plinth',a,b,11.8,12.5)
  else:surf('concrete',a,b,11.80,15.54)
  surf('glass2',a+n*.016,b+n*.016,15.54,16.24)
  surf('concrete',a,b,16.24,16.63)
  surf('under',a,b,16.63,17.10)
  surf('aluminum',a,b,17.10,lambda x,z:o_y(x,z)-.37)
  surf('dark',a+n*.01,b+n*.01,lambda x,z:o_y(x,z)-.37,lambda x,z:o_y(x,z)+.20)
  surf('aluminum',a,b,lambda x,z:o_y(x,z)+.20,lambda x,z:o_y(x,z)+.58)
  if length>=5:
   count=max(1,int(length//8));
   for j in range(count):
    c=a+((j+.5)/count)*(b-a)
    if west and abs(c[1])<6:continue
    run=1.18 if j%3 else 2.17; cp=c+n*.05
    p=cp-tangent*run; q=cp+tangent*run
    surf('door',p,q,8.13,11.21); surf('green',p,q,10.66,11.21)
    for t in (-1,0,1):
     at=cp+tangent*run*t+n*.06
     A.beam('frame',(at[0],8.16,at[1]),(at[0],10.64,at[1]),.045)
    pp=p+n*.07;qq=q+n*.07
    A.beam('frame',(pp[0],10.63,pp[1]),(qq[0],10.63,qq[1]),.055)
 # Ring of sloping roof canopies. All eaves follow the cadastral perimeter; no big single roof slab.
 rays=list(np.linspace(0,math.tau,216,endpoint=False))
 rays.extend(math.atan2(z,x)%math.tau for x,z in polys[:-1]);rays=sorted(set(round(r,8) for r in rays)); pairs=[roof_pair(t) for t in rays]
 for (a,b),(c,d) in zip(pairs,pairs[1:]+pairs[:1]):
  def P(pt,outer=False,offset=0):return (pt[0],(o_y if outer else e_y)(*pt)+offset,pt[1])
  A.face('roof',[P(a),P(b,True),P(d,True),P(c)],normal=(0,1,0))
  A.face('under',[P(a,offset=-.19),P(b,True,-.19),P(d,True,-.19),P(c,offset=-.19)],normal=(0,-1,0))
  n=norm(((a+c)*.5))
  A.face('aluminum',[P(a),P(c),P(c,offset=-.55),P(a,offset=-.55)],normal=(-n[0],0,-n[1]))
 # Structural concrete ribs at about 6 m, exposed above the roof and tapering under the cantilever.
 for i,t in enumerate(np.linspace(0,math.tau,77,endpoint=False)):
  a,b=roof_pair(t); n=norm(b-a); ea=e_y(*a);ob=o_y(*b); ext=b+n*1.09
  A.beam('beam',(a[0],ea-.38,a[1]),(b[0],ob-1.15,b[1]),.45,.49)
  A.beam('rib',(b[0],16.05,b[1]),(ext[0],ob+2.75,ext[1]),.65,1.23)
  p=b*.38+a*.62
  A.beam('rib',(p[0],e_y(*p)+.28,p[1]),(ext[0],ob+1.65,ext[1]),.36,.62)
  if i%2==0:
   k=a+n*.83; A.box('dark',(k[0],ea-.69,k[1]),(.64,.37,.40));A.box('white',(k[0],ea-.87,k[1]),(.44,.018,.23))
  if i%2==1:
   h=a+(b-a)*.43; k=a+(b-a)*.83
   A.beam('beam',(h[0],e_y(*h)-.65,h[1]),(k[0],o_y(*k)-.93,k[1]),.19)
 # West stadium name and three stories of entrance glazing. Use wing glass beside the pitch access.
 x=-69.56
 A.box('dark',(x,18.16,0),(.21,3.70,18.80))
 A.face('sign',[(x-.12,16.34,-9.40),(x-.12,20.03,-9.40),(x-.12,20.03,9.40),(x-.12,16.34,9.40)],[(0,1),(0,0),(1,0),(1,1)],normal=(-1,0,0))
 # Upper central glazing reads as the vertical window stack of the real west frontage.
 for i in range(9):
  z=-4.9+(i+.5)*9.8/9
  A.box('glass2' if i%3 else 'glass',(x-.10,13.18,z),(.079,5.24,.99))
 for yy in (10.53,11.85,13.12,14.42,15.84): A.beam('frame',(x-.17,yy,-5.02),(x-.17,yy,5.02),.083)
 for z in np.linspace(-5.01,5.01,10):A.beam('frame',(x-.17,10.53,z),(x-.17,15.84,z),.082)
 A.box('door',(x-.035,9.30,-4.1),(.10,2.42,2.52));A.box('door',(x-.035,9.30,4.1),(.10,2.42,2.52))
 for z in (-5.3,-4.1,-2.9,2.9,4.1,5.3): A.beam('frame',(x-.10,8.17,z),(x-.10,10.48,z),.092)
 for z,col in [(-3.8,'green'),(-2.0,'flagred'),(-.4,'flagred'),(1.3,'flagnavy'),(3.0,'flagwhite')]:
  a=(x+.22,13.33,z);b=(x-1.99,16.83,z);A.beam('frame',a,b,.054)
  px=np.array(b)
  for k in range(8):
   zz=z+k*.16; zz1=zz+.16
   def Q(zf,t):
    w=math.sin((zf-z)*8+t*1.5)*.11; return (px[0]+w+t*.76,px[1]-t*1.02-(zf-z)*.26,zf)
   A.face('flagyellow' if col=='flagred' and z==-.4 and k in (2,3,4) else col,[Q(zz,0),Q(zz1,0),Q(zz1,1),Q(zz,1)])
 # Concentrate small site detail along the outside west frontage: panel seams, grated entries, bollards.
 for z in [-54,-46,-37,-29,-21,-13,-9,-6,6,9,13,21,29,37,46,54]:
  A.box('dark',(-71.3,8.52,z),(.14,.86,.14)); A.box('frame',(-71.3,8.97,z),(.17,.055,.17))
 for z in [-54,-47,-32,-24,-17,17,24,31,45,52]:
  A.box('frame',(-68.03,11.48,z),(.12,.20,.39));A.box('white',(-68.11,11.47,z),(.08,.10,.26))
 # Both scoreboards and four corner floodlight masts, original stadium rather than proposed revamp.
 for sg in (-1,1):
  z=sg*65.25; A.box('dark',(0,21.82,z),(20.18,3.90,.72)); A.box('score',(0,21.84,z-sg*.40),(19.84,3.57,.09));
  for xx in (-9,0,9):A.beam('frame',(xx,20.02,z+.5*sg),(xx,24.30,z+.8*sg),.12)
  for jt in (-1,1):
   x=jt*59.2; z=sg*68.9; A.box('concrete',(x,8.14,z),(2.15,1.08,2.15))
   # Faceted tapered pole and canted masthead. Not an actual light source during daylight.
   for j in range(14):
    a,b=tuple(np.linspace(0,math.tau,15)[j:j+2]); A.face('frame',[(x+.47*math.cos(a),8.40,z+.47*math.sin(a)),(x+.47*math.cos(b),8.40,z+.47*math.sin(b)),(x+.255*math.cos(b),35.15,z+.255*math.sin(b)),(x+.255*math.cos(a),35.15,z+.255*math.sin(a))],normal=(math.cos((a+b)/2),0,math.sin((a+b)/2)))
   nx=-jt; nz=-sg; A.beam('frame',(x,34.7,z),(x+nx*1.64,38.26,z+nz*.82),.43)
   broad=norm((nx*.52,0,-nz)); head=np.array([x+nx*1.8,38.6,z+nz*1.02]);
   for col in range(8):
    for row in range(4):
     p=head+broad*(col-3.5)*.56+np.array((nx*(row-1.5)*.19,(row-1.5)*.42,nz*(row-1.5)*.13));A.box('under',p,(.51,.39,.36));A.box('white',p+(nx*.046,-.077,nz*.17),(.39,.29,.08))
   for tt in (-1.0,1.0): A.beam('frame',head+broad*2.2+(0,tt,0),head-broad*2.2+(0,tt,0),.074)


def corners(A,C):
 # Transition into the narrow corner stands so the bowl is not four disconnected grandstands.
 for sx in (-1,1):
  for sz in (-1,1):
   ctr=np.array((sx*42.30,sz*60.15)); ang=[math.radians(t) for t in range(0,91,5)]
   def P(t,r,h):return (ctr[0]+sx*r*math.cos(t),h,ctr[1]+sz*r*math.sin(t))
   for tier,(offset,first,nrow,tread) in enumerate(((1.80,8.75,9,.63),(9.5,13.0,10,.62))):
    for row in range(nrow):
     r=offset+row*tread;h=first+row*.39
     for a,b in zip(ang,ang[1:]):
      pts=[P(a,r,h),P(b,r,h),P(b,r+tread,h),P(a,r+tread,h)]
      A.face('step' if (row+1)%4==0 else 'concrete',pts,normal=(0,1,0)); C.face('physics',pts,normal=(0,1,0))
      face=[P(a,r,h-.39),P(b,r,h-.39),P(b,r,h),P(a,r,h)]
      A.face('step',face,normal=(-sx*math.cos((a+b)/2),0,-sz*math.sin((a+b)/2)))
      if tier==1 and row==nrow-1:
       A.face('green',[P(a,r+tread,h),P(b,r+tread,h),P(b,r+tread,19.2),P(a,r+tread,19.2)],normal=(-sx*math.cos((a+b)/2),0,-sz*math.sin((a+b)/2)))
  # Concrete aisle transitions against the side stands, tucked behind aisle rails.
  for j in range(9):
   h=8.74+j*.38; x=sx*(44+j*.62); z=sz*59.8
   A.box('step',(x,h-.13,z),( .65,.26,2.1))
  for i in range(5):
   t=math.radians(8+i*18);p=P(t,8.0,12.8); A.beam('frame',p,(p[0],p[1]+1.06,p[2]),.062)
  for a,b in zip(ang,ang[1:]):
   A.beam('frame',P(a,8.,13.88),P(b,8.,13.88),.066)


def main():
 OUT.mkdir(parents=True,exist_ok=True)
 footprint,chunk_poly,origin,cxz=cad_frame(); A=Mesh(); C=Mesh()
 bowl(footprint,A,C); seats=stands(A,C); corners(A,C); exterior(footprint,A,C)
 print('Seats:',len(seats),'world XZ:',origin+cxz)
 glb(OUT/'estadio.glb',A,pngs());glb(OUT/'colision.glb',C,{})
 pos=np.array(seats,dtype='<f4'); (OUT/'butacas.bin').write_bytes(struct.pack('<I',len(seats))+pos.tobytes())
 conf={'origen_local_xz':origin.tolist(),'giro_y_grados':21.19,'cota_cesped':PITCH_Y,'ref_catastro':'5542090VP3154D'}
 (OUT/'origen.json').write_text(json.dumps(conf,ensure_ascii=False,indent=2)+'\n')
 trim_merged_buildings(chunk_poly);terrace_terrain(chunk_poly,cxz)

if __name__=='__main__':main()
