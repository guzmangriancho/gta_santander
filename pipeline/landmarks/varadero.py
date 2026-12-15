"""Varadero and Nave Sotoliva. Ground plan from PNOA and Catastro, exterior from APS.

Sala Naos: 4117004VP3141E. Office tower next door: 4117001VP3141E.
Coordinates are georeferenced in the local grid (east, south) of the parcel.
The already built Barrio Pesquero is not touched. No boats or vehicles.
"""
from __future__ import annotations
import json, math, random, struct, sys
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all, prepare
from shapely.geometry import Polygon, box
from shapely import affinity
from biblioteca_central import Mesh, glb, norm

ROOT=Path(__file__).resolve().parents[2]
WORLD=ROOT/'data/processed/world/chunks'
ASSET='varadero'
ORIGIN=np.array([-1259.06,939.076])
U=norm([11.85,-4.26]); V=np.array([-U[1],U[0]])
BASIS=np.column_stack([U,V])
M={
 'cal':('f7f5eb',.92,0,'cal'), 'grafito':('23302c',.89,0,'cal'),
 'mampuesto':('b5aa90',.92,0,'mampuesto'), 'blanco':('e8e8dd',.9,0,None),
 'marco_claro':('c6c4b8',.86,0,None), 'techo':('aeafb0',.82,.08,'chapa'),
 'techo_anexo':('7e8181',.82,.08,'chapa'), 'junta':('a19e91',.86,0,None),
 'letras':('ffffff',.86,0,'letras'), 'placa':('ffffff',.85,0,'placa'), 'logo':('ffffff',.9,0,'logo'),
 'acero':('384144',.66,.21,None), 'cemento':('9b9586',.9,0,'cal'),
 'cristal_bloque':('c5bfaa',.9,0,'vitro'), 'paso':('afa896',.91,0,'loseta'),
 'chapa_torre':('3c4440',.83,.12,'chapa'), 'hormigon':('a9a89d',.92,0,'cal'),
 'taller':('ded0a1',.91,0,'cal'), 'taller_porton':('395954',.89,0,None),
 'taller_chapa':('8f7764',.90,0,'chapa'), 'taller_teja':('897569',.91,0,'chapa'),
 'rampa':('b9b1a0',.91,0,'solera'), 'hierro_rampa':('74655c',.84,.12,None),
 'physics':('ffffff',1,0,None),
}
for i,c in enumerate(('6e8183','828d85','8c9894','667b85','a4a699','56666a','78878d','9b9e8b')):
 M[f'vidrio{i}']=(c,.36,.16,None)


def textures():
 rng=random.Random(41)
 out={}
 im=Image.new('RGB',(128,128)); im.putdata([(n,n,n) for n in (rng.randint(241,255) for _ in range(128**2))]); out['cal']=im
 im=Image.new('RGB',(128,128)); im.putdata([(max(0,n-1),n,n) for n in (round((225 if x%32 in (0,1) else 244)+rng.uniform(-5,5)) for _ in range(128) for x in range(128))]); out['chapa']=im
 im=Image.new('RGB',(256,128),(181,173,153)); d=ImageDraw.Draw(im)
 for j in range(7):
  x=-22*(j%2)
  while x<256:
   w=rng.randint(23,59); n=rng.randint(-30,25); y=j*19
   d.polygon([(x+1,y+4),(x+w-4,y+1),(x+w-1,y+11),(x+w-5,y+17),(x+1,y+17)],fill=(205+n,194+n,176+n)); x+=w
 out['mampuesto']=im
 im=Image.new('RGB',(512,384),(209,207,200)); d=ImageDraw.Draw(im)
 for row in range(4):
  for col in range(5):
   x=col*110-(row%2)*35; z=row*101; n=rng.randint(-10,8)
   d.rectangle((x+1,z+1,x+108,z+99),fill=(218+n,214+n,202+n))
   for _ in range(95):
    a=x+rng.randrange(1,105);b=z+rng.randrange(3,95);q=rng.randint(-15,4)
    d.ellipse((a,b,a+2,b+1),fill=(212+n+q,206+n+q,195+n+q))
 out['solera']=im
 for name,c in [('vitro','#c6c6bf'),('loseta','#d2cbc0')]:
  im=Image.new('RGB',(128,128),c); d=ImageDraw.Draw(im)
  for i in range(0,128,32): d.line((i,0,i,128),fill='#aaa399');d.line((0,i,128,i),fill='#aaa399')
  out[name]=im
 im=Image.new('RGBA',(512,220),(255,255,255,0)); d=ImageDraw.Draw(im)
 for i,line in enumerate(('NAVE','SOTOLIVA')):
  f=ImageFont.truetype('DejaVuSans.ttf',73); y=12+86*i
  d.text((11,y+4),line,font=f,fill='#bbb9ae');d.text((8,y),line,font=f,fill='#fffefc')
 out['letras']=im
 im=Image.new('RGB',(180,245),'#19302c');d=ImageDraw.Draw(im)
 for y,s in [(30,'PUERTO DE'),(57,'SANTANDER'),(145,'NAVE'),(174,'SOTOLIVA')]:
  d.text((90,y),s,anchor='mm',font=ImageFont.truetype('DejaVuSans-Bold.ttf',18),fill='#f4f2e9')
 out['placa']=im
 im=Image.new('RGBA',(180,220),(0,0,0,0)); d=ImageDraw.Draw(im)
 d.polygon([(90,8),(137,58),(91,108),(44,58)],fill='#33413d');d.polygon([(52,54),(119,49),(137,59),(53,64)],fill='#dfdfd5')
 d.text((90,130),'Puerto de Santander',font=ImageFont.truetype('DejaVuSans-Bold.ttf',14),fill='#3c4541',anchor='mm')
 out['logo']=im
 return out


def span(A,mat,a,b,y0,y1,normal,uv=None):
 if math.dist(a,b)<.003 or y1-y0<.002:return
 A.face(mat,[(a[0],y0,a[1]),(b[0],y0,b[1]),(b[0],y1,b[1]),(a[0],y1,a[1])],uv,normal)


def pbox(A,m,u0,v0,u1,v1,y0,y1):
 if min(u1-u0,v1-v0,y1-y0)<.002:return
 A.box(m,((u0+u1)/2,(y0+y1)/2,(v0+v1)/2),(u1-u0,y1-y0,v1-v0))


def shell(A,C,poly,height,base,foundation,material):
 from shapely.geometry.polygon import orient
 ring=list(orient(poly,sign=1).exterior.coords)
 for a,b in zip(ring,ring[1:]):
  n=norm([b[1]-a[1],0,a[0]-b[0]])
  span(A,'mampuesto',a,b,foundation,base+.37,n)
  span(A,material,a,b,base+.37,height,n)
  span(C,'physics',a,b,foundation,height,n)


def west(A,mat,v0,v1,y0,y1,u=-.012,uv=None):
 span(A,mat,(u,v1),(u,v0),y0,y1,(-1,0,0),uv)


def naos(A,C):
 y=3.98; e=9.20; r=10.22; x1=12.61; x2=19.64; L=28.18; xm=6.42
 poly=Polygon([(0,0),(x1,0),(x1,10.98),(x2,10.98),(x2,L),(0,L)])
 # West wall: plaster, blind window band, stone base and rounded door.
 # The north wall is dark, and its stepped parapet conceals the shallow pitch.
 shell(A,C,poly,e,y,2.70,'cal')
 span(A,'grafito',(0,-.018),(x1,-.018),y+.37,e,(0,0,-1))
 steps=[(0,1.68,9.45),(1.68,4.8,9.82),(4.8,7.9,10.37),(7.9,10.68,9.84),(10.68,x1,9.53)]
 for i,(a,b,h) in enumerate(steps):
  pbox(A,'grafito',a,-.15,b,.21,e,h)
  pbox(C,'physics',a,-.15,b,.21,e,h)
  pbox(A,'acero',a,-.18,b,.24,h,h+.055)
 # Long light-gauge roof and the lower, eastern service wing, joined at the break.
 # Keep the ridge split: a single triangulated L flattens the pitch.
 for a,b,ya,yb,ma in [(-.13,xm,e+.10,r,'techo'),(xm,x1+.09,r,e+.10,'techo')]:
  f=box(a,.17,b,L+.16)
  yl=lambda u,v:ya+(yb-ya)*(u-a)/(b-a)
  A.sloped(ma,f,yl,.35); C.sloped('physics',f,yl,.35)
  for v0,v1 in [(.17,.17),(L+.16,L+.16)]:
   pts=[(a,e,v0),(b,e,v1),(b,yb,v1),(a,ya,v0)]; A.face('marco_claro',pts,normal=(0,0,-1 if v0<1 else 1)); C.face('physics',pts,normal=(0,0,-1 if v0<1 else 1))
 # Stepped dark north finish is a parapet rather than an invented second roof.
 A.sloped('techo_anexo',box(x1,10.89,x2+.14,L+.13),lambda u,v:e+.6-.53*(u-x1)/(x2+.14-x1),.34)
 C.sloped('physics',box(x1,10.89,x2+.14,L+.13),lambda u,v:e+.6-.53*(u-x1)/(x2+.14-x1),.34)
 for face,z in ((-1,10.968),(1,L+.011)):
  q=[(x1,e,z),(x2,e,z),(x2,e+.081,z),(x1,e+.6,z)]
  A.face('cal',q,normal=(0,0,face)); C.face('physics',q,normal=(0,0,face))
 span(A,'cal',(x2,10.98),(x2,L),e,e+.078,(1,0,0))
 span(C,'physics',(x2,10.98),(x2,L),e,e+.078,(1,0,0))
 pbox(A,'acero',-.147,.19,.035,L+.15,e-.12,e+.14)
 west(A,'letras',1.28,4.94,y+3.33,y+4.77,-.025,[(1,1),(0,1),(0,0),(1,0)])
 west(A,'logo',25.9,27.67,y+2.66,y+4.49,-.028,[(1,1),(0,1),(0,0),(1,0)])
 # Banded, blocked original industrial apertures, not shiny glazing.
 for v0,v1 in ((9.20,12.64),(12.77,16.22),(16.35,19.80),(19.93,23.38)):
  west(A,'junta',v0,v1,y+2.24,y+3.87,-.029)
  west(A,'cal',v0+.1,v1-.105,y+2.35,y+3.76,-.044)
  pbox(A,'blanco',-.09,.0+v0,-.021,v1,y+3.84,y+3.99)
  pbox(A,'marco_claro',-.12,v0-.045,-.013,v1+.045,y+2.18,y+2.28)
  for v in (v0,v1-.09): pbox(A,'marco_claro',-.074,v,-.025,v+.09,y+2.25,y+3.92)
 # White half-round double door at the southern end of the west wall.
 mid=26.80; rad=1.02; spring=y+1.64; foot=y+.12
 for j in range(24):
  t0,t1=math.pi*j/24,math.pi*(j+1)/24
  vn=mid+rad*math.cos(t0); vm=mid+rad*math.cos(t1)
  A.face('blanco',[(-.037,foot,vn),(-.037,foot,vm),(-.037,spring+rad*math.sin(t1),vm),(-.037,spring+rad*math.sin(t0),vn)],normal=(-1,0,0))
  A.face('marco_claro',[(-.041,spring+rad*math.sin(t0),vn),(-.041,spring+rad*math.sin(t1),vm),(-.041,spring+(rad+.098)*math.sin(t1),mid+(rad+.098)*math.cos(t1)),(-.041,spring+(rad+.098)*math.sin(t0),mid+(rad+.098)*math.cos(t0))],normal=(-1,0,0))
 pbox(A,'junta',-.056,mid-.012,-.038,mid+.014,foot,spring+rad)
 for v in (mid-rad-.1,mid+rad): pbox(A,'marco_claro',-.073,v,-.037,v+.1,foot,spring)
 pbox(A,'paso',-.31,mid-rad-.17,-.001,mid+rad+.16,y-.073,foot)
 pbox(C,'physics',-.31,mid-rad-.17,-.001,mid+rad+.16,y-.073,foot)
 # Sign near the entrance, and downpipes visible in the street photograph.
 west(A,'placa',24.99,25.47,y+1.07,y+1.78,-.037,[(0,1),(1,1),(1,0),(0,0)])
 for p in (6.26,16.28,23.63): A.beam('marco_claro',(-.11,y+.15,p),(-.11,e-.19,p),.083)
 # Paved passage between both buildings; do not overlap the street road mesh.
 A.polygon('paso',box(-2.27,.12,-.03,28.18),y+.06,1.12)
 A.polygon('paso',box(-2.09,28.186,19.63,32.58),y+.06,1.12)
 return poly


def blockline(A,C,a,b,normal,base,top,rng,foundation=None):
 """Masonry foundation and continuous glass grid of the APS office."""
 dist=math.dist(a,b); a,b=np.array(a),np.array(b); f=base-1.4 if foundation is None else foundation; span(C,'physics',a,b,f,top,normal)
 span(A,'hormigon',a,b,f,base+1.15,normal)
 h=base+1.15
 n=max(1,round(dist/1.17)); levels=round((top-h)/3.02)
 for lev in range(levels):
  bot=h+(top-h)*lev/levels; t=h+(top-h)*(lev+1)/levels
  span(A,'chapa_torre',a,b,t-.38,t,normal)
  for j in range(n):
   p=a+(b-a)*j/n; q=a+(b-a)*(j+1)/n
   k=p+(q-p)*.11
   m=f'vidrio{rng.randrange(8)}'
   span(A,'acero',p,k,bot,t-.38,normal)
   span(A,m,k,q,bot,bot+.77,normal)
   span(A,'acero',k,q,bot+.77,bot+.94,normal)
   span(A,m,k,q,bot+.94,t-.38,normal)


def tower(A,C):
 rng=random.Random(71)
 base=3.96; u0,u1,u2=.10,18.4,34.80; v0,v1,v2=32.70,45.21,46.27
 main,top=15.95,22.93
 def lines(aa,bb,cc,dd,y0,y1):
  for a,b,n in [((aa,bb),(cc,bb),(0,0,-1)),((cc,bb),(cc,dd),(1,0,0)),((cc,dd),(aa,dd),(0,0,1)),((aa,dd),(aa,bb),(-1,0,0))]:
   blockline(A,C,a,b,n,y0,y1,rng)
 lines(u0,v0,u2,v1,base,main)
 for a,b,n in [((u1,v0),(u2,v0),(0,0,-1)),((u2,v0),(u2,v1),(1,0,0)),((u2,v1),(u1,v1),(0,0,1)),((u1,v1),(u1,v0),(-1,0,0))]:
  # Upper glass starts directly at the slab, whereas the street has a concrete base.
  blockline(A,C,a,b,n,main-1.15,top,rng,foundation=main)
 for a,b,c,d,h in [(u0,v0,u1,v1,main),(u1,v0,u2,v1,top)]:
  A.polygon('techo_anexo',box(a,b,c,d),h); C.polygon('physics',box(a,b,c,d),h)
  pbox(A,'chapa_torre',a,b,c,b+.12,h,h+.27)
  pbox(A,'chapa_torre',a,d-.12,c,d,h,h+.27)
  pbox(A,'chapa_torre',a,b+.12,a+.12,d-.12,h,h+.27)
  pbox(A,'chapa_torre',c-.12,b+.12,c,d-.12,h,h+.27)
 # Low service plinth along the south elevation, tracked as a separate cadastral part.
 pbox(A,'hormigon',3.72,v1,u2,v2,base-.35,12.46)
 pbox(C,'physics',3.72,v1,u2,v2,base-.40,12.46)
 A.polygon('paso',box(3.72,v1,u2,v2),12.471)
 # Approximate housings in the rooftop plant, confined to the western roof as seen in PNOA.
 for u,v,du,dv in [(4.2,36.4,1.7,2.3),(8.5,37.2,2.8,2.05),(11.6,40.2,1.8,1.8),(5.7,41.5,2.45,1.22)]:
  pbox(A,'marco_claro',u,v,u+du,v+dv,main,main+.81)


def fence(A,C):
 # Steel verticals on the open frontage, split at the two visible gate ends.
 y=3.91
 for v0,v1 in ((-.14,1.0),(2.64,12.55),(15.24,23.78)):
  u=-2.12; spanlen=v1-v0
  for i in range(round(spanlen/.19)+1):
   v=v0+spanlen*i/round(spanlen/.19)
   top=y+1.55+(i%4)*.035
   pbox(A,'blanco',u-.03,v-.019,u+.027,v+.019,y-.12,top)
  for t in (y+.34,y+1.22): pbox(A,'marco_claro',u-.044,v0,u-.025,v1,t,t+.042)
  span(C,'physics',(u,v0),(u,v1),y-.12,y+1.55,(-1,0,0))
  span(C,'physics',(u+.032,v1),(u+.032,v0),y-.12,y+1.55,(1,0,0))


def sheds(A,C):
 # Two workshops in 3917501, and a smaller tiled hip-roof building north of them.
 # Roofs and outlines from PNOA, long fronts and grilles from December 2025 photo.
 for a,b,c,d,y,hip in [(-118.60,-39.86,-111.18,-12.68,3.86,False),
                        (-118.82,-.51,-111.42,26.75,3.88,False),
                        (-118.66,-73.79,-108.75,-51.70,3.97,True)]:
  e=y+3.66 if not hip else y+3.75
  if hip:
   # Validate the separate street corner from its own footprint, not the twins' origin.
   cw=np.array([-1387.52,924.37])-ORIGIN; uc,vc=BASIS.T@cw
   a,c,b,d=uc-4.94,uc+4.94,vc-11.05,vc+11.05
  shell(A,C,box(a,b,c,d),e,y,y-.80,'taller')
  if hip:
   am=(a+c)/2
   w=(c-a)*.52; rr=e+1.43
   for points in [((a,e,b),(c,e,b),(am,rr,b+w)),
                  ((a,e,d),(am,rr,d-w),(c,e,d)),
                  ((a,e,b),(a,e,d),(am,rr,d-w),(am,rr,b+w)),
                  ((c,e,b),(am,rr,b+w),(am,rr,d-w),(c,e,d))]:
    normal=np.cross(np.subtract(points[1],points[0]),np.subtract(points[2],points[0]));normal=normal if normal[1]>0 else -normal
    A.face('taller_teja',points,normal=normal);C.face('physics',points,normal=normal)
  else:
   h=e+1.06
   for w,n in ((b,-1),(d,1)):
    A.face('taller',[(a,e,w),(c,e,w),(c,h,w)],normal=(0,0,n))
    C.face('physics',[(a,e,w),(c,e,w),(c,h,w)],normal=(0,0,n))
   span(A,'taller',(c,b),(c,d),e,h,(1,0,0));span(C,'physics',(c,b),(c,d),e,h,(1,0,0))
   umin,umax=a-.24,c+.23
   def high(u,v): return e+(h-e)*(u-a)/(c-a)+.055
   sh=box(umin,b-.16,umax,d+.16)
   A.sloped('taller_chapa',sh,high,.32);C.sloped('physics',sh,high,.32)
  for u,sgn in ((a,-1),(c,1)):
   n=(sgn,0,0); uu=u+sgn*.016
   dv=d-b
   doors=(b+.28*dv,b+.74*dv) if not hip else (b+.40*dv,)
   for mid in doors:
    span(A,'taller_porton',(uu,mid-.89),(uu,mid+.89),y+.04,y+2.12,n)
    for v in (mid-.91,mid+.88): span(A,'marco_claro',(uu+sgn*.018,v),(uu+sgn*.018,v+.052),y+.04,y+2.17,n)
    span(A,'acero',(uu+sgn*.02,mid),(uu+sgn*.02,mid+.026),y+.07,y+2.10,n)
   for rel in (.10,.22,.41,.52,.66,.83,.94):
    mid=b+dv*rel
    v0,v1=mid-.57,mid+.57
    yy=y+2.65 if rel in (.41,.52) else y+1.20
    if any(abs(mid-p)<1.48 for p in doors): continue
    span(A,'cristal_bloque',(uu,v0),(uu,v1),yy,yy+.60,n)
    for i in range(5):
     v=v0+i*(v1-v0)/4
     span(A,'taller',(uu+sgn*.018,v),(uu+sgn*.018,v+.047),yy,yy+.62,n)
    for i in range(4):
     yi=yy+i*.19
     span(A,'taller',(uu+sgn*.019,v0),(uu+sgn*.019,v1+.047),yi,yi+.036,n)


@lru_cache(maxsize=4)
def heightgrid(cid):
 p=WORLD/cid
 center=np.array(json.loads((p/'buildings_and_pois.json').read_text())['chunk_center_world_xz'])
 return center-250,np.fromfile(p/'terrain_heightmap.bin',dtype='<f4').reshape(101,101)


def terrain(e,s):
 start,t=heightgrid('c_26_09' if s>=940 else 'c_26_10')
 x,z=(np.array([e,s])-start)/5
 i,j=int(np.clip(math.floor(x),0,99)),int(np.clip(math.floor(z),0,99)); u,v=x-i,z-j
 if u>=v:return float(t[j,i]+u*(t[j,i+1]-t[j,i])+v*(t[j+1,i+1]-t[j,i+1]))
 return float(t[j,i]+v*(t[j+1,i]-t[j,i])+u*(t[j+1,i+1]-t[j+1,i]))


def pnoa_pixel(px,py):
 return np.array([-1499+px/6,881.5+(py+200)/6])


APRON=Polygon([pnoa_pixel(*p) for p in [(12,235),(614,21),(773,308),(748,352),(824,489),(816,644),(151,647),(84,512),(49,398)]])


def drape(A,outline,material,offset):
 def uv(e,s):return BASIS.T@(np.array([e,s])-ORIGIN)
 x0,z0,x1,z1=outline.bounds
 for x in range(-1692+math.floor((x0+1692)/5)*5,math.ceil(x1),5):
  for z in range(math.floor(z0/5)*5,math.ceil(z1),5):
   for base in (Polygon([(x,z),(x+5,z),(x+5,z+5)]),Polygon([(x,z),(x+5,z+5),(x,z+5)])):
    cell=outline.intersection(base)
    for part in getattr(cell,'geoms',[cell]):
     if part.geom_type!='Polygon' or part.area<.002:continue
     for t in constrained_delaunay_triangles(part).geoms:
      es=list(t.exterior.coords)[:3]; pts=[]; tx=[]
      for e,s in es:
       u,v=uv(e,s);pts.append((u,terrain(e,s)+offset,v));tx.append((u*.092,v*.089))
      n=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0]));A.face(material,pts,tx,n if n[1]>0 else -n)


def rampa(A):
 # No mobile slipway cradles: only the fixed concrete apron and rails.
 en=pnoa_pixel
 def uv(e,s):return BASIS.T@(np.array([e,s])-ORIGIN)
 drape(A,APRON,'rampa',.055)
 for p,q in [((56,382),(677,218)),((102,512),(704,300)),((148,635),(757,434)),((469,643),(794,527))]:
  start,end=en(*p),en(*q); tangent=norm(end-start); normal=np.array([-tangent[1],tangent[0]])
  for shift in (-.53,.53):
   for i in range(36):
    a=start+(end-start)*i/36+normal*shift; b=start+(end-start)*(i+1)/36+normal*shift
    if min(terrain(*a),terrain(*b))<.25: continue
    def p0(g):
     u,v=uv(*g);return (u,terrain(*g)+.087,v)
    A.beam('hierro_rampa',p0(a),p0(b),.065,.055)



def trim_apron_roads(chunk):
 # The importer interprets rail corridors as asphalt lanes. Clip only those
 # material groups inside the ortho-traced slipway; leave road graph data intact.
 sys.path.insert(0,str(ROOT))
 from pipeline.tunnels.mesh_io import subface
 from pipeline.tunnels.geometry import triangles
 path=WORLD/chunk/'roads_mesh.bin'; raw=path.read_bytes()
 assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
 center=json.loads((path.parent/'buildings_and_pois.json').read_text())['chunk_center_world_xz']
 cut=affinity.translate(APRON,xoff=-center[0],yoff=-center[1]); off=12; out=bytearray(raw[:12]); changed=0
 for group in range(4):
  start=off; nv,ni=struct.unpack_from('<II',raw,off);off+=8
  vals=[]
  for width in (3,3,4):
   vals.append(np.frombuffer(raw,'<f4',width*nv,off).reshape(nv,width));off+=4*width*nv
  ind=np.frombuffer(raw,'<u4',ni,off).reshape(-1,3);off+=4*ni
  if group not in (1,2) or not len(ind):out.extend(raw[start:off]);continue
  faces=np.column_stack(vals)[ind].astype(float)
  pts=faces[:,:,[0,2]]; lo,hi=pts.min(axis=1),pts.max(axis=1)
  x0,z0,x1,z1=cut.bounds
  pick=(hi[:,0]>=x0)&(hi[:,1]>=z0)&(lo[:,0]<=x1)&(lo[:,1]<=z1)
  keep=np.ones(len(faces),bool); extra=[]
  for i in np.flatnonzero(pick):
   poly=Polygon(pts[i]); area=poly.area
   if area<1e-8:continue
   rem=poly.difference(cut)
   # A 0.01 m² tolerance avoids recutting floating-point slivers at the seam.
   if area-rem.area<.01:continue
   keep[i]=False; extra.extend(subface(faces[i],q) for q in triangles(rem))
  if keep.all():out.extend(raw[start:off]);continue
  if extra:
   v,ix=np.unique(np.round(np.asarray(extra,dtype='<f4').reshape(-1,10),6),axis=0,return_inverse=True)
  else:
   v=np.empty((0,10),'<f4'); ix=np.empty(0,'<u4')
  ids=np.concatenate([ind[keep].reshape(-1),(ix+nv).astype('<u4')]);out.extend(struct.pack('<II',nv+len(v),len(ids)))
  for old,a,b in zip(vals,(0,3,6),(3,6,10)):out.extend(old.tobytes()+v[:,a:b].tobytes())
  out.extend(ids.astype('<u4').tobytes());changed+=1
 assert off==len(raw)
 if changed:path.write_bytes(out)
 print('Adjusted slipway road surface groups:',chunk,changed)

def emit_mesh(A):
 # Positive determinant; do not flip the index order.
 assert np.linalg.det(BASIS)>.99999
 for mat,rows in A.b.items():
  A.b[mat]=[(U[0]*u+V[0]*v,y,U[1]*u+V[1]*v,U[0]*nu+V[0]*nv,ny,U[1]*nu+V[1]*nv,s,t)
            for u,y,v,nu,ny,nv,s,t in rows]


def register():
 def change(path,f,indent):
  j=json.loads(path.read_text());f(j);path.write_text(json.dumps(j,ensure_ascii=False,indent=indent)+'\n')
 def add_idx(j):
  for name in (ASSET,ASSET+'_colision'):
   j['recursos']['modelos'][name]=f'assets/biblioteca/local/centro/{ASSET}/modelos/{name}.glb'
 def add_zone(j):
  key=f'centro/{ASSET}'
  if key not in j['zonas']:j['zonas'].append(key)
 change(ROOT/'assets/biblioteca/catalogo/indice.json',add_idx,1)
 change(ROOT/'assets/mapa/indice_zonas.json',add_zone,2)
 d=ROOT/f'assets/mapa/zonas/centro/{ASSET}';d.mkdir(parents=True,exist_ok=True)
 def write(p,j): p.write_text(json.dumps(j,ensure_ascii=False,indent=2)+'\n')
 write(d/'zona.json',{'id':f'centro/{ASSET}','nombre':'Varadero y Sala Naos (Nave Sotoliva)','activa':True,'version':1})
 write(d/'objetos.json',{'items':[{'id':ASSET,'asset_id':ASSET,'pos_xz':ORIGIN.tolist(),'y_offset':0.,'rot_deg':0.,'scale':1,'snap_to_ground':False,'is_building':True,'collision_asset_id':ASSET+'_colision','collision_layer':4}]})


def trim(refs,chunk):
 p=WORLD/chunk/'buildings_and_pois.json'; data=json.loads(p.read_text())
 polys=[]
 for b in data['buildings']:
  if b['ref_catastro'] in refs: polys.extend(Polygon(v['outer_ring_local']).buffer(0) for v in b['parts'])
 assert all(any(b['ref_catastro']==r for b in data['buildings']) for r in refs)
 zone=union_all(polys).buffer(.055); prepare(zone)
 p=WORLD/chunk/'buildings_mesh.bin'; raw=p.read_bytes();magic,version,count=struct.unpack_from('<4sII',raw); assert (magic,version)==(b'GTAB',2)
 off=12; out=bytearray(raw[:12]);ct=0
 for _ in range(count):
  nv,ni=struct.unpack_from('<II',raw,off);off+=8
  xyz=np.frombuffer(raw,'<f4',count=nv*3,offset=off).reshape(nv,3);vb=raw[off:off+24*nv];off+=24*nv
  idx=np.frombuffer(raw,'<i4',count=ni,offset=off).reshape(-1,3); off+=4*ni
  cut=intersects_xy(zone,xyz[:,0],xyz[:,2])[idx].all(axis=1); ct+=int(cut.sum()); t=idx[~cut]
  out.extend(struct.pack('<II',nv,t.size)+vb+t.tobytes())
 assert off==len(raw) and 0<=ct<1500,(off,len(raw),ct)
 if ct:p.write_bytes(out)
 print('Trim',chunk,ct)


def main():
 A,C=Mesh(),Mesh()
 naos(A,C); tower(A,C); fence(A,C); sheds(A,C); rampa(A)
 emit_mesh(A);emit_mesh(C)
 dst=ROOT/f'assets/biblioteca/local/centro/{ASSET}/modelos';dst.mkdir(parents=True,exist_ok=True)
 imgs=textures()
 glb(dst/(ASSET+'.glb'),A,imgs,'gta_santander: Varadero y Sala Naos',materials=M)
 glb(dst/(ASSET+'_colision.glb'),C,{},'gta_santander: Varadero y Sala Naos (colisión)',materials=M)
 trim({'4117004VP3141E','4117001VP3141E','3917501VP3131F'},'c_26_09')
 trim({'3917502VP3131F'},'c_26_10')
 if '--rebuild-ramps' in sys.argv:
  for chunk in ('c_26_09','c_26_10'): trim_apron_roads(chunk)
 register()

if __name__=='__main__':main()
