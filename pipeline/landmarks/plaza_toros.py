"""Rebuild the complete Cuatro Caminos bullring where the native mass covered the arena."""
from __future__ import annotations
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import MATS, Mesh, glb

HOME=WORLD/'c_25_10'
REF='3321001VP3132A'
O=np.array([-2025.0675,541.007])
Y_ARENA=29.10
ZONE='centro/plaza_toros'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
MATS.update({
 'pt_wall':('f8f1e6',.94,0,'pt_lime'),'pt_trim':('be883b',.93,0,'pt_lime'),
 'pt_arch':('faf1d9',.91,0,'pt_lime'),'pt_soffit':('b1a392',.94,0,None),
 'pt_wood':('583524',.92,0,'pt_woodgrain'),'pt_glass':('434948',.52,.08,None),
 'pt_black':('2e2823',.78,.05,None),'pt_tile':('ffffff',.94,0,'pt_terracotta'),
 'pt_sand':('ffffff',.99,0,'pt_sandtex'),'pt_stone':('afa69b',.97,0,'pt_lime'),
 'pt_seat':('837e74',.95,0,'pt_lime'),'pt_aisle':('d0c4ae',.95,0,'pt_lime'),
 'pt_red':('a12824',.80,0,'pt_lime'),'pt_mark':('cdb184',.98,0,None),
 'pt_plaque':('ffffff',.93,0,'pt_sign'),'pt_crest':('8d5d34',.89,0,None),
})


def native_parcel():
 data=json.loads((HOME/'buildings_and_pois.json').read_bytes())
 b=next(b for b in data['buildings'] if b['ref_catastro']==REF)
 assert len(b['parts'])==3
 o=center(HOME.name)
 return b,[Polygon(np.asarray(p['outer_ring_local'])+o) for p in b['parts']]


def textures():
 rng=np.random.default_rng(3412); x,y=np.meshgrid(np.arange(256),np.arange(256))
 def gray(x):return Image.fromarray(np.clip(x,0,255).astype('uint8')).convert('RGB')
 lime=gray(241+3*np.sin(x/15)*np.cos(y/19)+rng.normal(0,5,(256,256)))
 grain=gray(220+13*np.sin((x+2*np.sin(y/14))*1.71)+rng.normal(0,8,(256,256)))
 tin=162+1.65*np.sin(x/17)*np.cos(y/17)+rng.normal(0,5,(256,256))
 sand=Image.fromarray(np.stack([tin,tin*.77,tin*.55],axis=2).clip(0,255).astype('uint8'))
 tile=Image.new('RGB',(256,256),'#53322c');d=ImageDraw.Draw(tile)
 for j in range(16):
  for i in range(-1,16):
   u=i*17+(j%2)*8; v=j*16; k=int(rng.normal(0,8));d.rectangle((u+1,v+1,u+15,v+15),fill=(155+k,99+k,72+k));d.line((u+2,v+1,u+2,v+14),fill=(192+k,132+k,97+k));d.line((u+14,v+2,u+14,v+14),fill=(113+k,70+k,53+k))
 sign=Image.new('RGB',(640,112),'#e9dfc8'); d=ImageDraw.Draw(sign)
 d.rectangle((4,4,635,107),outline='#b4844b',width=8);font=ImageFont.truetype('DejaVuSerif.ttf',50)
 d.text((320,54),'PLAZA DE TOROS',font=font,fill='#382e2a',anchor='mm')
 return {'pt_lime':lime,'pt_woodgrain':grain,'pt_terracotta':tile,'pt_sandtex':sand,'pt_sign':sign}


def xyz(xz,y):return (float(xz[0]),float(y),float(xz[1]))
def polar(r,a):return O+r*np.array([math.cos(a),math.sin(a)])
def norm(x):return x/np.linalg.norm(x)


class Elevation:
 def __init__(self,a,b):
  self.a=a;self.b=b;self.u=norm(b-a);self.n=np.array([self.u[1],-self.u[0]])
  self.w=float(np.linalg.norm(a-b));self.y0=ground(*a);self.y1=ground(*b)
 def p(self,u,y,d=0):return xyz(self.a+self.u*u+self.n*d,y)
 def base(self,u):return self.y0+(self.y1-self.y0)*np.clip(u/self.w,0,1)
 def face(self,m,mat,pts,d=0,tex=False,inside=False):
  uv=[(0,1),(1,1),(1,0),(0,0)] if tex else [(u/3,y/3) for u,y in pts]
  m.face(mat,[self.p(u,y,d) for u,y in pts],uv,xyz(self.n*(-1 if inside else 1),0))
 def quad(self,m,mat,l,r,b,t,d=0,tex=False,inside=False):
  self.face(m,mat,[(l,b),(r,b),(r,t),(l,t)],d,tex,inside)
 def slab(self,m,mat,l,r,b,t,d0,d1):
  self.quad(m,mat,l,r,b,t,d1);self.quad(m,mat,l,r,b,t,d0,inside=True)
  for h,s in [(t,1),(b,-1)]:m.face(mat,[self.p(l,h,d0),self.p(r,h,d0),self.p(r,h,d1),self.p(l,h,d1)],normal=(0,s,0))
  for u,s in [(l,-1),(r,1)]:m.face(mat,[self.p(u,b,d0),self.p(u,b,d1),self.p(u,t,d1),self.p(u,t,d0)],normal=xyz(self.u*s,0))
 def frame(self,m,u,y,w,h):
  self.slab(m,'pt_trim',u-w/2-.11,u+w/2+.11,y-.1,y+h+.11,-.04,.018)
  self.quad(m,'pt_wood',u-w/2,u+w/2,y,y+h,.022)
  for side in (-1,1):
   x=u+side*w*.235
   self.quad(m,'pt_glass',x-w*.19,x+w*.19,y+.17,y+h-.14,.025)
   self.slab(m,'pt_wood',x-w*.22,x+w*.22,y+h*.51-.025,y+h*.51+.035,.027,.055)
  self.slab(m,'pt_arch',u-w/2-.14,u+w/2+.14,y-.13,y-.04,-.035,.08)
 def portal(self,m,u,ground_y,wide,open_):
  w=wide/2; y=ground_y
  self.slab(m,'pt_trim',u-w-.27,u-w-.11,y,y+4.14,-.02,.045)
  self.slab(m,'pt_trim',u+w+.11,u+w+.27,y,y+4.14,-.02,.045)
  self.slab(m,'pt_arch',u-w-.12,u-w,y+.03,y+4.12,-.02,.065)
  self.slab(m,'pt_arch',u+w,u+w+.12,y+.03,y+4.12,-.02,.065)
  s=y+4.29
  def pt(t,d):
   a=-.24+(math.pi+.48)*t
   return (u+(w+d)*math.cos(a),s+(.94+d)*math.sin(a))
  for k in range(28):
   a,b=k/28,(k+1)/28
   self.face(m,'pt_trim',[pt(a,.31),pt(b,.31),pt(b,.092),pt(a,.092)],.055)
   self.face(m,'pt_arch',[pt(a,.092),pt(b,.092),pt(b,-.015),pt(a,-.015)],.064)
   self.face(m,'pt_arch',[(u,s),pt(a,-.016),pt(b,-.016)],.022)
  if not open_:
   self.slab(m,'pt_black',u-w,u+w,y+.022,y+3.85,-.025,.023)
   self.quad(m,'pt_wood',u-w+.055,u+w-.055,y+.055,y+3.79,.029)
   for delta in (-.73,-.50,-.26,0,.26,.50,.73):
    p=u+w*delta; self.slab(m,'pt_black',p-.008,p+.008,y+.061,y+3.73,.031,.045)
   self.slab(m,'pt_trim',u-w-.037,u+w+.037,y+3.76,y+3.86,-.045,.087)
  else:
   for sign in (-1,1):
    x=u+sign*w;pts=[self.p(x,y-.12,-1.0),self.p(x,y-.12,0),self.p(x,y+3.86,0),self.p(x,y+3.86,-1.0)]
    m.face('pt_soffit',pts,normal=xyz(-self.u*sign,0))


def exterior(m,c,shell):
 ring=np.array(orient(shell,sign=1).exterior.coords)[:-1]
 # The lowest satellite-aligned points place the three entrance pavilions.
 open_bay=None
 for i,a in enumerate(ring):
  b=ring[(i+1)%len(ring)];e=Elevation(a,b)
  top=39.58
  ground_y=e.base(e.w*.5)
  p=e.p(e.w*.5,0); r=np.linalg.norm(np.array([p[0],p[2]])-O)
  pavilion=e.w>10 and r>46.9
  is_north=pavilion and p[2]<510
  open_=is_north
  if open_:open_bay=(e,ground_y)
  if e.w<3.8: openings=[]
  elif pavilion:openings=[(e.w*.5,3.20)]
  elif e.w>13:openings=[(e.w*.5,2.15)]
  else:openings=[]
  ranges=[(0,e.w)] if not open_ else [(0,e.w/2-1.60),(e.w/2+1.60,e.w)]
  for l,rw in ranges:
   y0,y1=e.base(l),e.base(rw)
   e.face(m,'pt_wall',[(l,y0-.85),(rw,y1-.85),(rw,top),(l,top)])
   e.face(m,'pt_trim',[(l,y0-.87),(rw,y1-.87),(rw,y1+.83),(l,y0+.83)],.013)
   # Collision wall is inset a few centimetres, but extends to the foundation.
   e.face(c,'physics',[(l,y0-1.15),(rw,y1-1.15),(rw,top),(l,top)],-.045)
  if open_:
   u=e.w/2; e.quad(m,'pt_wall',u-1.6,u+1.6,ground_y+3.85,top)
   e.quad(c,'physics',u-1.6,u+1.6,ground_y+3.85,top,-.045)
  e.slab(m,'pt_wood',0,e.w,top-.14,top,-.16,.08)
  for l in [0,e.w]:
   if e.w<2.5:continue
   base=e.base(l)
   for k,y in enumerate(np.arange(base+.83,top-.35,.43)):
    reach=.24+(.16 if k%2 else 0); l0=max(0,l-reach);l1=min(e.w,l+reach)
    e.slab(m,'pt_trim',l0,l1,y,y+.37,-.045,.038)
  for u,w in openings:
   y=ground_y
   e.portal(m,u,y,w,open_)
   if pavilion and not is_north:e.quad(m,'pt_plaque',u-2.53,u+2.53,y+5.75,y+6.50,.04,True)
   for f in (-1,1):
    x=u+f*(2.6 if pavilion else 2.05)
    if not .58<x<e.w-.58:continue
    e.frame(m,x,y+1.0,1.01,.62)
    e.slab(m,'pt_trim',x-.73,x-.64,y+1.74,y+4.52,-.05,.03)
    e.slab(m,'pt_trim',x+.64,x+.73,y+1.74,y+4.52,-.05,.03)
    e.frame(m,x,y+3.18,1.18,1.31)
    if top-y>9.45:e.frame(m,x,y+6.43,1.16,1.40)
  # Annular roof, built from the irregular outer footprint instead of a solid cap.
  subdivisions=max(1,int(math.ceil(e.w/2.3)))
  for k in range(subdivisions):
   q=e.a+(e.b-e.a)*(k/subdivisions); t=e.a+(e.b-e.a)*((k+1)/subdivisions)
   qa,ta=norm(q-O),norm(t-O)
   ridge_q=O+39.35*qa;ridge_t=O+39.35*ta;in_q=O+35.72*qa;in_t=O+35.72*ta
   for x0,x1,y0,y1,h,j in [(q,t,ridge_q,ridge_t,top-.045,41.10),(ridge_q,ridge_t,in_q,in_t,41.10,39.93)]:
    f=[xyz(x0,h),xyz(x1,h),xyz(y1,j),xyz(y0,j)]
    n=norm(np.cross(np.array(f[1])-f[0],np.array(f[2])-f[0])); n=n if n[1]>0 else -n
    m.face('pt_tile',f,uv=[(v[0]/2.1,v[2]/2.1) for v in f],normal=n)
    c.face('physics',f,normal=(0,1,0))
 assert open_bay is not None
 return open_bay


def ring_segment(m,mat,a,b,r0,r1,y0,y1,mode='top'):
 poly=[xyz(polar(r0,a),y0),xyz(polar(r0,b),y0),xyz(polar(r1,b),y1),xyz(polar(r1,a),y1)]
 n=(0,1,0) if mode=='top' else xyz(norm(polar(1,(a+b)/2)-O)*(1 if mode=='out' else -1),0)
 if mode=='top':
  nv=norm(np.cross(np.array(poly[1])-poly[0],np.array(poly[2])-poly[0])); n=nv if nv[1]>0 else -nv
 m.face(mat,poly,normal=n)


def bowl(m,c,bay):
 e,street_y=bay; gate=e.a+e.u*e.w/2
 aisle_angle=math.atan2(gate[1]-O[1],gate[0]-O[0]); aisles=[aisle_angle+i*math.tau/12 for i in range(12)]
 def ang_distance(a,b):return abs((a-b+math.pi)%math.tau-math.pi)
 def angle_delta(a,b):return (a-b+math.pi)%math.tau-math.pi
 def gate_offset(a,r):return abs(r*math.sin(angle_delta(a,aisle_angle))) if ang_distance(a,aisle_angle)<.25 else 1e5
 # The native terrain is invariant. The lowest arena floor that clears the measured terrain
 # avoids a terrain hump inside the building without changing the surrounding street mesh.
 arena=Point(*O).buffer(25.58,quad_segs=48)
 m.polygon('pt_sand',arena,Y_ARENA,uvscale=.13);c.polygon('physics',arena,Y_ARENA)
 angles=np.linspace(aisle_angle-math.pi,aisle_angle+math.pi,241)
 for a,b in zip(angles,angles[1:]):
  mid=(a+b)*.5
  for r in (17.8,21.55):ring_segment(m,'pt_mark',a,b,r,r+.048,Y_ARENA+.009,Y_ARENA+.009)
  if gate_offset(mid,25.55)>1.41:
   for mat,y0,y1 in [('pt_wall',Y_ARENA,Y_ARENA+.29),('pt_red',Y_ARENA+.29,Y_ARENA+1.14)]:
    ring_segment(m,mat,a,b,25.54,25.54,y0,y1,'in');ring_segment(m,mat,a,b,25.66,25.66,y0,y1,'out')
   ring_segment(m,'pt_red',a,b,25.51,25.69,Y_ARENA+1.14,Y_ARENA+1.14)
   ring_segment(c,'physics',a,b,25.58,25.58,Y_ARENA,Y_ARENA+1.16,'in')
   ring_segment(c,'physics',a,b,25.66,25.66,Y_ARENA,Y_ARENA+1.16,'out')
  # Rows on the basin; the north gap is a playable tunnel, cut through the rows.
  if gate_offset(mid,27.0)>1.44:
   near=min(ang_distance(mid,x) for x in aisles)
   ring_segment(m,'pt_seat',a,b,25.82,36.0,29.23,35.36)
   for row in range(15):
    r=26.19+row*.647; y=29.59+row*.42
    if near<.027:
     ring_segment(m,'pt_aisle',a,b,r,r+.3235,y-.22,y-.22)
     ring_segment(m,'pt_aisle',a,b,r+.3235,r+.647,y,y)
     ring_segment(m,'pt_stone',a,b,r+.3235,r+.3235,y-.22,y,'in')
    else:
     ring_segment(m,'pt_seat',a,b,r,r+.647,y,y)
    ring_segment(m,'pt_stone',a,b,r,r,y-.42,y-(.22 if near<.027 else 0),'in')
   # Smooth collision across seating makes the steps playable while keeping visible risers.
   ring_segment(c,'physics',a,b,25.62,36.00,Y_ARENA,35.55)
  for y in (35.57,37.85):
   ring_segment(m,'pt_stone',a,b,35.72,38.87,y,y)
   ring_segment(m,'pt_arch',a,b,35.67,35.67,y-.18,y+.08,'in')
   ring_segment(c,'physics',a,b,35.74,38.82,y,y)
  if gate_offset(mid,35.9)>1.45:
   ring_segment(m,'pt_arch',a,b,35.72,35.72,37.90,39.92,'in')
  # A visible inner skirting separates the arena barrier and the first row.
  if gate_offset(mid,25.8)>1.44:ring_segment(m,'pt_stone',a,b,25.66,26.19,Y_ARENA+.08,29.37)
 for i in range(64):
  a=aisle_angle+i*math.tau/64; r=35.67
  if gate_offset(a,r)<1.45:continue
  t=np.array([-math.sin(a),math.cos(a)]); d=np.array([math.cos(a),math.sin(a)]); mid=polar(r,a)
  E=Elevation(mid+t*1.72,mid-t*1.72); u=E.w/2; h=38.36
  # Inside-facing blind arches alternate ochre and cream, with simple independent cattle brands.
  for k in range(20):
   la=k*math.pi/20;lb=(k+1)*math.pi/20
   def ar(at,off):return (u+(.99+off)*math.cos(at),h+(1.06+off)*math.sin(at))
   E.face(m,'pt_trim',[ar(la,.105),ar(lb,.105),ar(lb,0),ar(la,0)],.045)
  E.slab(m,'pt_trim',u-1.10,u-.99,37.98,h,-.02,.049)
  E.slab(m,'pt_trim',u+.99,u+1.10,37.98,h,-.02,.049)
  x,z=(mid-d*.12); stele=xyz((x,z),38.56)
  m.beam('pt_crest',(stele[0],38.23,stele[2]),(stele[0],38.82,stele[2]),.062)
  for dd in (-1,1):m.beam('pt_crest',(stele[0],38.72,stele[2]),xyz(np.array([x,z])+t*dd*.35,38.97),.060)
  # Slim uprights and rails below the crown.
  for yy in (35.57,37.85):
   u0=xyz(polar(35.83,a),yy+.95);u1=xyz(polar(35.83,a+math.tau/64),yy+.95)
   m.beam('pt_black',xyz(polar(35.83,a),yy),u0,.054)
   m.beam('pt_black',u0,u1,.041)
  m.beam('pt_wood',xyz(polar(36.15,a),35.57),xyz(polar(36.15,a),39.14),.084)
 # Recessed north aisle. Follow the terrain where the north plaza meets the ring.
 direction=norm(gate-O); perp=np.array([-direction[1],direction[0]]); rmax=np.linalg.norm(gate-O)
 radii=np.linspace(24.91,rmax-.045,45); profile=[]
 for r in radii:
  q=O+r*direction; yy=max(Y_ARENA,max(ground(*(q+d*perp)) for d in (-1.15,0,1.15))+.06)
  profile.append((q,yy))
 for i,((a,y),(b,z)) in enumerate(zip(profile,profile[1:])):
  q=[xyz(a-perp*1.30,y),xyz(b-perp*1.30,z),xyz(b+perp*1.30,z),xyz(a+perp*1.30,y)]
  m.face('pt_aisle',q,normal=(0,1,0));c.face('physics',q,normal=(0,1,0))
  for s in (-1,1):
   p=a+perp*(1.33*s);t=b+perp*(1.33*s)
   yy=max(y+.84,35.40) if i>2 and i<27 else y+.84
   zz=max(z+.84,35.40) if i>2 and i<27 else z+.84
   face=[xyz(p,y-.09),xyz(t,z-.09),xyz(t,zz),xyz(p,yy)]
   m.face('pt_arch',face,normal=xyz(-perp*s,0));c.face('physics',face,normal=xyz(-perp*s,0))
   m.face('pt_stone',face,normal=xyz(perp*s,0));c.face('physics',face,normal=xyz(perp*s,0))
 print('North passage',list(np.round(gate,3)),'floor at inlet / threshold',profile[0][1],profile[-1][1])
 return gate


def road_geometry():
 o=center(HOME.name); raw=(HOME/'roads_mesh.bin').read_bytes(); off=12; groups=[]
 assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
 for g in range(4):
  n,k=struct.unpack_from('<II',raw,off);off+=8
  v=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3)[:,[0,2]]+o;ix=np.frombuffer(raw,'<i4',k,off+40*n).reshape(-1,3)
  groups.append(union_all([p for q in v[ix] if q[:,0].max()>-2091 and q[:,0].min()<-1940 and q[:,1].max()>475 and q[:,1].min()<615 if (p:=Polygon(q)).area>1e-9]))
  off+=40*n+4*k
 assert off==len(raw)
 return union_all(groups[:2]),groups[3]


def check(models):
 road,mark=road_geometry()
 for m in models:
  fp=union_all([p for vals in m.b.values() for tri in np.asarray(vals)[:,[0,2]].reshape(-1,3,2) if (p:=Polygon(tri)).area>1e-7]);
  # Include points and edges of vertical walls as well as horizontal triangles.
  lines=union_all([LineString(t[[0,1,2,0]]) for v in m.b.values() for t in np.asarray(v)[:,[0,2]].reshape(-1,3,2) if np.ptp(t,axis=0).max()>.001]);fp=union_all([fp,lines])
  print(f'GTAR: carriageway clearance {fp.distance(road):.3f} m; marking clearance {fp.distance(mark):.3f} m')
  assert min(fp.distance(road),fp.distance(mark))>.12


def trim(b):
 p0,p1,keep=[Polygon(pt['outer_ring_local']).buffer(.012) for pt in b['parts']]
 target=union_all([p0,p1]); path=HOME/'buildings_mesh.bin';raw=path.read_bytes();off=12;out=bytearray(raw[:12]);report={}
 expected={4:820,9:820,10:410}
 assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
 for g in range(12):
  n,k=struct.unpack_from('<II',raw,off);off+=8
  v=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3);ix=np.frombuffer(raw,'<i4',k,off+24*n).reshape(-1,3)
  def inside(p):return intersects_xy(p,v[:,0],v[:,2])[ix].all(axis=1)
  cuts=inside(target)&~inside(keep); left=ix[~cuts]
  if cuts.any():report[g]=int(cuts.sum())
  out+=struct.pack('<II',n,left.size)+raw[off:off+24*n]+left.tobytes();off+=24*n+4*k
 assert off==len(raw) and report in ({},expected),report
 if report:path.write_bytes(out)
 print('Native GTAB original ring and bowl removed, annex retained:',report)


def register():
 def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
 p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
 save(p/'zona.json',dict(id=ZONE,nombre='Plaza de Toros de Cuatro Caminos',activa=True,version=1))
 save(p/'objetos.json',{'items':[dict(id='plaza_toros_edificio',asset_id='plaza_toros_edificio',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='plaza_toros_colision',collision_layer=4)]})
 q=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(q.read_bytes())
 if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(q,d)
 q=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(q.read_bytes())
 for k in ('plaza_toros_edificio','plaza_toros_colision'):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
 save(q,d,1)


def main():
 b,shapes=native_parcel()
 m,c=Mesh(),Mesh();gate=exterior(m,c,shapes[1]);bowl(m,c,gate)
 check((m,c))
 for mesh in (m,c):
  for mat,vs in mesh.b.items():mesh.b[mat]=[(x-O[0],y,z-O[1],nx,ny,nz,u,v) for x,y,z,nx,ny,nz,u,v in vs]
 p=ROOT/ASSETS;p.mkdir(parents=True,exist_ok=True)
 glb(p/'plaza_toros_edificio.glb',m,textures(),'Plaza de Toros de Cuatro Caminos')
 glb(p/'plaza_toros_colision.glb',c,{},'Plaza de Toros, colisión del anillo y tendidos')
 trim(b);register()


if __name__=='__main__':main()
