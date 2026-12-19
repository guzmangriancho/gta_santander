"""Rebuild the museum display replica of La Balsa, not the raft at sea.

Plan registration: PNOA MA, EPSG:25830, E 437675.35 / N 4813375.25;
centre of the separate cradle immediately east of the photograph's vessels.
Timbers, lashings, reed shelter and furled sail follow the museum photographs.
Exact sizes of individual timbers and displayed fittings are visual estimates.
"""
from math import cos, sin, pi, tau, sqrt
from pathlib import Path
import random
import numpy as np
from PIL import Image, ImageDraw
import magdalena_carabelas as common

ROOT=Path(__file__).resolve().parents[2]
OUT=ROOT/'assets/biblioteca/local/magdalena/carabelas/modelos'
MATS={
 'log0':('929082',.94,0,'grain'), 'log1':('aea18a',.94,0,'grain'), 'log2':('a4a194',.96,0,'grain'),
 'log3':('878575',.96,0,'grain'), 'end':('b8ae96',.96,0,'rings'), 'mast':('615c4f',.92,0,None),
 'darkwood':('544938',.94,0,None),'deck':('8c7456',.94,0,'grain'),'reed':('b1a178',.96,0,None),
 'reedshade':('8c7954',.96,0,None),'reedsilver':('c1b192',.96,0,None),'dark':('302c24',.95,0,None),
 'line':('514a3f',.96,0,None),'wrap':('746451',.95,0,None),'sail':('d4cbaf',.94,0,None),
 'stone':('726e63',.98,0,None),'physics':('ffffff',1.,0,None),
}

def tube(mesh,m,points,radii, sides=9,end=None,grain=False):
 pts=[np.array(p,dtype=float) for p in points]
 axis=common.norm(pts[-1]-pts[0]); u=common.norm(np.cross(axis,(0,1,0) if abs(axis[1])<.91 else (0,0,1))); v=np.cross(axis,u)
 rings=[]
 phase=.13
 for k,(p,r) in enumerate(zip(pts,radii)):
  rings.append([p+(u*cos(t)+v*sin(t))*r*(1+.042*sin(i*5.3+phase)+.024*sin(i*2.2+k*.3)) for i in range(sides) for t in [tau*i/sides]])
 for k,(a,b) in enumerate(zip(rings,rings[1:])):
  for i in range(sides):
   j=(i+1)%sides; n=(a[i]+a[j]+b[i]+b[j])*0.25-(pts[k]+pts[k+1])*.5
   uv=[(i/sides,k/2),( (i+1)/sides,k/2),((i+1)/sides,(k+1)/2),(i/sides,(k+1)/2)] if grain else None
   mesh.face(m,[a[i],a[j],b[j],b[i]],uv,normal=n)
 for ring,origin,n in ((rings[0],pts[0],-axis),(rings[-1],pts[-1],axis)):
  for i in range(sides):
   j=(i+1)%sides
   uv=[(.5,.5),(.5+.48*cos(tau*i/sides),.5+.48*sin(tau*i/sides)),(.5+.48*cos(tau*j/sides),.5+.48*sin(tau*j/sides))]
   mesh.face(end or m,[origin,ring[i],ring[j]],uv,normal=n)

def pole(A,m,a,b,r,r2=None,sides=8):tube(A,m,[a,b],[r,r if r2 is None else r2],sides)

def tie(A,x,y,z,r):
 for ofs in (-.026,.021):
  ring=[(x+r*cos(k*tau/10),y+r*sin(k*tau/10),z+ofs+.012*sin(3*k*tau/10)) for k in range(11)]
  for a,b in zip(ring,ring[1:]):pole(A,'wrap',a,b,.021,sides=5)

def lines(A,a,b,r=.021):
 a,b=np.array(a),np.array(b); d=np.linalg.norm(b-a)
 q=[a+(b-a)*t+np.array((0,-.035*d*sin(pi*t),0)) for t in (0,.28,.53,.76,1)]
 for p,e in zip(q,q[1:]):pole(A,'line',p,e,r,sides=5)

def images():
 rng=random.Random(8034006); w,h=192,224; g=Image.new('RGB',(w,h)); pix=g.load()
 bands=[rng.random() for _ in range(w)]
 for i in range(w):
  for j in range(h):
   q=round(183+28*bands[i]+15*sin(i*.45+2.1*sin(j*.044+i*.03))+10*sin(i*1.9+j*.052)+rng.gauss(0,3));q=max(128,min(242,q)); pix[i,j]=(q,q-5,q-13)
 rings=Image.new('RGB',(192,192)); pix=rings.load()
 for x in range(192):
  for y in range(192):
   X=(x-95)/95;Y=(y-96)/95;r=sqrt(X*X+Y*Y); q=round(191+13*cos(57*r+3*X+2.8*Y)+8*cos(25*r)+rng.gauss(0,3)); pix[x,y]=(q,q-4,q-12)
 d=ImageDraw.Draw(rings)
 for t,l in ((.2,.89),(2.41,.73),(4.34,.83),(5.33,.93)):
  d.line([(96+cos(t+.1*k)*j*l,96+sin(t+.1*k)*j*l) for k,j in enumerate((25,44,57,79,94))],fill=(118,110,96),width=1)
 return {'grain':g,'rings':rings}

def build():
 A,C=common.Mesh(),common.Mesh()
 lengths=[9.28,10.30,10.91,11.30,10.98,10.45,9.65]; radii=[.311,.345,.349,.358,.343,.319,.317]
 for i,(length,r) in enumerate(zip(lengths,radii)):
  x=(i-3)*.647;y=1.15+.029*cos(i*1.9);z0=-length*.52;z1=length*.48
  tube(A,'log'+str((i*3)%4),[(x,y+.17,z0),(x-.027,y+.027,z0+.62),(x+.035,y,0),(x+.032,y+.015,z1-.11),(x+.03,y-.01,z1)],[r*.84,r,r*.99,r*.95,r*.93],14,'end',True)
  for z in (-3.62,-2.05,1.79,3.64):tie(A,x,y,z,r*1.035)
 for z in (-2.8,2.72):
  for x in (-1.34,1.34):
   A.box('darkwood',(x,.29,z),(.23,1.39,.30));C.box('physics',(x,.32,z),(.25,1.36,.33))
  A.box('darkwood',(0,.87,z),(4.35,.17,.24))
  for x,k in [(-.83,-1),(1.14,1)]:
   tube(A,'stone',[(x,-.33,z-k*.12),(x+.1,.16,z),(x+.18,.61,z+k*.07)],[.46,.59,.28],7)
 for z in np.linspace(-3.95,3.86,20):
  A.box('deck',(0,1.51,float(z)),(4.22,.065,.36))
 for x in (-2.02,2.02):
  for z in (-4.0,-2.12,1.2,3.35):pole(A,'deck',(x,1.31,z),(x,1.99,z),.062,.056)
  pole(A,'deck',(x,1.88,-4.26),(x,1.88,3.8),.067,.064)
 for z in (-4.1,-2.6,-.7,1.47,3.65): pole(A,'deck',(-2.18,1.60,z),(2.18,1.61,z),.077)
 # Reed cabin at the aft end with a pitched, visibly layered roof and open window.
 hx=.17; z0=1.05; z1=3.96; w=1.49; floor=1.59; e=2.94; peak=3.46
 for x in (hx-w/2,hx+w/2):
  for z in (z0,z1):pole(A,'darkwood',(x,floor,z),(x,e,z),.052)
  pole(A,'darkwood',(x,e,z0),(x,e,z1),.061)
  for i,z in enumerate(np.linspace(z0+.04,z1-.04,43)):
   for a,b in ([(floor,2.14),(2.65,e)] if x>hx and 2.08<z<2.83 else [(floor,e)]):
    pole(A,('reed','reedsilver','reedshade')[i%3],(x,a,z),(x,b,z+.012),.033,sides=5)
  for y in (1.84,2.24,2.65,2.87):pole(A,'mast',(x,y,z0),(x,y,z1),.026)
 for z in (z0,z1):
  for i,x in enumerate(np.linspace(hx-w/2,hx+w/2,23)):
   top=peak-(peak-e)*abs(x-hx)/(w/2)
   if z==z0 and abs(x-hx)<.27: floor0=2.67
   else: floor0=floor
   pole(A,('reed','reedsilver','reedshade')[i%3],(x,floor0,z),(x,top,z),.035,sides=5)
  pole(A,'mast',(hx-.79,e,z),(hx,peak,z),.043);pole(A,'mast',(hx+.79,e,z),(hx,peak,z),.043)
 for k,z in enumerate(np.linspace(z0-.11,z1+.11,48)):
  for s in (-1,1):pole(A,('reed','reedshade','reedsilver')[k%3],(hx,peak+.035,z),(hx+s*.83,e-.02,z),.041,sides=6)
 pole(A,'deck',(hx,peak+.081,z0-.16),(hx,peak+.081,z1+.18),.056)
 C.box('physics',(hx,2.44,(z0+z1)/2),(1.48,1.73,2.9))
 # Two leaning mast legs, rolled sail, upper spar, cordage and a rope ladder.
 mast=(.03,8.90,-1.46)
 for x in (-1.2,1.16):pole(A,'mast',(x,1.49,-1.13),mast,.10,.071,10)
 pole(A,'deck',(-.88,4.68,-1.24),(.83,4.67,-1.24),.057)
 pole(A,'deck',(-2.42,6.23,-1.60),(2.45,6.30,-1.61),.065)
 for i in range(7):
  l=-2.30+i*.65; r=l+.64
  tube(A,'sail',[(l,6.22,-1.60),(l+.17,6.28,-1.62),(r-.14,6.27,-1.60),(r,6.29,-1.62)],[.082,.145,.143,.082],10)
 for i in range(8):
  x=-2.31+i*.65;pole(A,'wrap',(x,6.18,-1.59),(x,6.39,-1.59),.052,sides=6)
 pole(A,'mast',(-1.13,8.14,-1.44),(1.14,8.16,-1.47),.047)
 for side in (-1,1):
  for a in ((side*1.95,1.58,-4.29),(side*1.94,1.62,3.47),(side*1.94,1.61,.66)):
   lines(A,a,mast,.022)
  lines(A,(side*2.35,6.27,-1.6),(side*1.08,8.14,-1.45),.017)
  lines(A,(side*.24,1.57,-1.04),(side*.14,8.18,-1.39),.027)
 for k in range(15):
  t=(k+1)/16;y=1.57+6.6*t;z=-1.04-.35*t;x=.25-.11*t
  pole(A,'deck',(-x,y,z),(x,y,z),.028,sides=6)
 pole(A,'deck',(1.25,1.62,3.51),(1.19,5.74,3.51),.056,.043)
 lines(A,(1.19,5.74,3.51),mast,.017)
 # Solid low-detail shapes for the supported footprint; no crew or simulated access.
 C.box('physics',(0,1.20,-.05),(4.36,.72,10.62))
 return A,C

def main():
 OUT.mkdir(parents=True,exist_ok=True)
 common.MATS.update(MATS)
 A,C=build(); sources=images();
 common.glb(OUT/'balsa_vital_alsar_exposicion.glb',A,sources,'gta_santander: replica La Balsa expuesta en la Magdalena')
 common.glb(OUT/'balsa_vital_alsar_colision.glb',C,{},'gta_santander: colision replica La Balsa')
 common.zone_files()

if __name__=='__main__': main()
