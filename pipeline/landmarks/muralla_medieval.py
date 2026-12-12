"""Surface fixtures of the archaeology centre under Plaza Porticada's south arcade."""
from __future__ import annotations
import json,math
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw
from arrabal_medio import ROOT,read,write
from filmoteca import font
from mortera_iglesia import MATS,glb,Mesh as SharedMesh


class Mesh(SharedMesh):
 def box(self,m,p,s,dy=0.):
  x,y,z=p; a,b,c=np.asarray(s)/2.; co,si=math.cos(dy),math.sin(dy)
  q=[(x+co*u*a+si*w*c,y+v*b,z-si*u*a+co*w*c) for u,v,w in ((-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1),(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1))]
  for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
   self.face(m,[q[i] for i in f])


REL='centro/muralla_medieval'; ASSETS=f'assets/biblioteca/local/{REL}/modelos'
O=np.array([-393.24,8.54]); T=np.array([.99582,-.09132]); N=np.array([.09132,.99582]); ANG=math.atan2(-T[1],T[0]); BASE=5.175
MATS.update({f'mm_{k}':(c,r,m,tx) for k,c,r,m,tx in (
 ('steel','777e77',.47,.25,None),('silver','aeb5ab',.37,.32,None),('dark','303638',.70,0,None),
 ('frost','567b80',.41,.03,None),('glass','66877e',.23,0,None),('threshold','a8a79a',.88,0,None),
 ('blue','21465d',.85,0,None),('light','c8e5df',.40,0,None),('panel','ffffff',.87,0,'panel'),
 ('stair_glass','607d72',.29,0,'rails'),('facing','ffffff',.84,0,'facing'),('step','535653',.89,0,None),
)})

def q(u,y,d):
 x,z=T*u+N*d;return float(x),float(BASE+y),float(z)

def block(m,k,u,y,d,w,h,v):m.box(k,q(u,y,d),(w,h,v),ANG)

def beam(m,k,a,b,w,v=None):m.beam(k,q(*a),q(*b),w,v)

def face(m,k,pts,uv=None,normal=None):
 if normal:
  dx,dy,dz=normal; nx,nz=T*dx+N*dz;normal=(nx,dy,nz)
 m.face(k,[q(*a) for a in pts],uv,normal)


def artwork():
 def text(d,lines,color):
  for x,y,v,n in lines:d.text((x,y),v,font=font(n,True),fill=color)
 p=Image.new('RGB',(360,800),'#254c64');d=ImageDraw.Draw(p)
 d.rectangle((16,16,343,780),outline='#9ab9c0',width=3)
 text(d,[(31,62,'CENTRO',47),(31,118,'ARQUEOLÓGICO',33),(31,245,'MURALLA',55),(31,305,'MEDIEVAL',56),(31,682,'PLAZA PORTICADA',28),(31,728,'SANTANDER',35)],'#ebebe2')
 d.line((32,198,326,198),fill='#a1b6af',width=4)
 d.polygon([(49,533),(71,440),(157,448),(189,417),(262,469),(304,464),(314,526),(274,553),(223,537),(173,601),(92,577)],outline='#b9cfbf',width=4)
 for a in (468,500,532,562):d.line((90,a,258,a-25),fill='#648b8c',width=3)
 d.ellipse((215,470,237,492),fill='#e2bd81')
 g=Image.new('RGBA',(520,240),(160,194,179,84));d=ImageDraw.Draw(g)
 d.rounded_rectangle((19,18,500,221),radius=8,outline=(198,219,205,180),width=4)
 text(d,[(47,56,'SANTANDER',49),(47,129,'VILLA MEDIEVAL',40)],(223,236,222,230))
 f=Image.new('RGB',(400,420),'#314d5b');d=ImageDraw.Draw(f);d.rectangle((13,13,386,406),outline='#9bb1b1',width=3)
 text(d,[(22,56,'MURALLA',74),(22,149,'MEDIEVAL',74),(22,307,'ANILLO CULTURAL',32)],'#e1e8df')
 return {'panel':p,'rails':g,'facing':f}


def add_glass(path):
 import struct
 raw=path.read_bytes(); n=struct.unpack_from('<I',raw,12)[0]; j=json.loads(raw[20:20+n]); b=raw[20+n:]
 for mat in j['materials']:
  k=mat['name']; v=mat['pbrMetallicRoughness']['baseColorFactor']
  if k in ('mm_glass','mm_stair_glass'):
   mat['alphaMode']='BLEND';v[3]=.52 if k=='mm_glass' else .90
  if k=='mm_light':mat['emissiveFactor']=[.18,.35,.36]
 s=json.dumps(j,separators=(',',':')).encode();s+=b' '*((-len(s))%4)
 path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(s)+len(b),len(s),b'JSON')+s+b)


def museum():
 m,c=Mesh(),Mesh(); uv=[(0,1),(1,1),(1,0),(0,0)]
 # Lift enclosure under one arch with separate sliding doors and frosted glass above.
 W=1.83; D=1.30; H=4.02
 for u in (-W/2,W/2):
  for d in (0,D):beam(m,'mm_steel',(u,.015,d),(u,H,d),.092)
 for y in (.08,2.08,3.29,H):
  for d in (0,D):beam(m,'mm_silver',(-W/2,y,d),(W/2,y,d),.062)
  for u in (-W/2,W/2):beam(m,'mm_silver',(u,y,0),(u,y,D),.060)
 block(m,'mm_threshold',0,.032,.63,W+.09,.062,D+.13)
 block(m,'mm_steel',0,4.04,.65,W+.11,.105,D+.13)
 block(m,'mm_dark',0,3.675,.65,W-.05,.68,D-.058)
 for y in np.arange(3.36,4.01,.075):
  for d in (-.020,D+.020):beam(m,'mm_steel',(-.86,y,d),(.86,y,d),.025)
  for u in (-W/2-.015,W/2+.015):beam(m,'mm_steel',(u,y,.035),(u,y,D-.035),.025)
 for sign in (-1,1):
  u=sign*W/2
  face(m,'mm_frost',[(u,2.10,.044),(u,2.10,D-.044),(u,3.25,D-.044),(u,3.25,.044)],uv,(sign,0,0))
  face(m,'mm_glass',[(u,.14,.044),(u,.14,D-.044),(u,2.01,D-.044),(u,2.01,.044)],uv,(sign,0,0))
 for d,sgn in ((-.005,-1),(D,1)):
  face(m,'mm_frost',[(-.87,2.11,d),(.87,2.11,d),(.87,3.23,d),(-.87,3.23,d)],uv,(0,0,sgn))
 for u in (-.88,-.51,0,.51,.88):beam(m,'mm_steel',(u,.08,-.033),(u,2.08,-.033),.055)
 for a,b in ((-.85,-.55),(-.48,-.043),(.043,.48),(.55,.85)):
  face(m,'mm_glass',[(a,.16,-.019),(b,.16,-.019),(b,1.96,-.019),(a,1.96,-.019)],uv,(0,0,-1))
 block(m,'mm_dark',0,.83,1.22,1.72,1.60,.12)
 block(m,'mm_light',0,1.6,1.149,.78,.95,.024)
 block(m,'mm_blue',-.76,1.78,-.06,.17,.20,.04)
 block(c,'physics',0,H/2,.65,W,H,D)
 # Blue totem beside the lift at the arcade line, never across the open square.
 u=1.28;d=-.16
 block(m,'mm_blue',u,1.05,d,.43,2.10,.15)
 face(m,'mm_panel',[(u-.196,.139,d-.081),(u+.196,.139,d-.081),(u+.196,1.984,d-.081),(u-.196,1.984,d-.081)],uv,(0,0,-1))
 block(c,'physics',u,1.05,d,.43,2.10,.15)
 # Surface-only access. Do not cut the shared courtyard floor. Glazed balustrade, a few
 # steps indicated inside its closed fixture, and an opaque historic display at the end.
 start,end,v0,v1=2.95,5.56,-.21,1.19
 block(m,'mm_threshold',(start+end)/2,.032,(v0+v1)/2,end-start+.13,.067,v1-v0+.12)
 for i in range(7):
  block(m,'mm_step',start+.17+i*.263,.070+(6-i)*.030,(v0+v1)/2,.267,.071,v1-v0-.13)
 for p in ((start,.10,v0),(end,.10,v0),(end,.10,v1),(start,.10,v1)):
  beam(m,'mm_steel',p,(p[0],1.08,p[2]),.056)
 for a,b in (((start,v0),(end,v0)),((start,v1),(end,v1)),((end,v0),(end,v1)),((start,v0),(start,v1))):
  beam(m,'mm_silver',(a[0],1.07,a[1]),(b[0],1.07,b[1]),.055)
  beam(m,'mm_steel',(a[0],.15,a[1]),(b[0],.15,b[1]),.055)
  pts=[(a[0],.18,a[1]),(b[0],.18,b[1]),(b[0],1.02,b[1]),(a[0],1.02,a[1])]
  if a[0]!=b[0] and a[1]==v0:face(m,'mm_stair_glass',pts,uv,(0,0,-1))
  else:
   face(m,'mm_glass',pts,uv);face(m,'mm_glass',pts[::-1],uv)
 block(c,'physics',(start+end)/2,.53,(v0+v1)/2,end-start,1.06,v1-v0)
 block(m,'mm_dark',4.0,.61,1.155,1.55,.91,.061)
 face(m,'mm_facing',[(3.29,.20,1.113),(4.71,.20,1.113),(4.71,1.03,1.113),(3.29,1.03,1.113)],uv,(0,0,-1))
 return m,c


def main():
 out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True); zone=ROOT/'assets/mapa/zonas'/REL;zone.mkdir(parents=True,exist_ok=True)
 m,c=museum();cat=ROOT/'assets/biblioteca/catalogo/indice.json';cd=read(cat)
 for n,g,t in [('muralla_acceso',m,artwork()),('muralla_acceso_colision',c,{})]:
  asset=out/(n+'.glb');glb(asset,g,t,n)
  if n=='muralla_acceso':add_glass(asset)
  cd['recursos']['modelos'][n]=f'{ASSETS}/{n}.glb'
 write(cat,cd)
 write(zone/'zona.json',dict(id=REL,nombre='Acceso al Centro Arqueológico de la Muralla Medieval',activa=True,version=1))
 write(zone/'objetos.json',dict(items=[dict(id='muralla_acceso',asset_id='muralla_acceso',pos_xz=O.tolist(),snap_to_ground=False,collision_asset_id='muralla_acceso_colision',collision_layer=4)]))
 zi=ROOT/'assets/mapa/indice_zonas.json';idx=read(zi)
 if REL not in idx['zonas']:idx['zonas'].append(REL);zi.write_text(json.dumps(idx,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':main()
