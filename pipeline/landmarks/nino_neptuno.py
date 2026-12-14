"""Neptuno Niño and its specific north-El Camello sea stack, not the namesake rock."""
from pathlib import Path
import json, math, struct
import numpy as np
from PIL import Image
from mortera_iglesia import MATS, Mesh, glb
from monumento_incendio import spin, skin, limb, texture
from los_reginas import save
from naves_gamazo import ROOT

ASSET='nino_neptuno'; ZONE='sardinero/'+ASSET; ORIGIN=(2040.,-941.)
MATS.update({f'nt_{k}':(c,r,m,t) for k,c,r,m,t in (
 ('rock','ffffff',.96,0,'nt_bed'),('wet','b9b3a0',.99,0,'nt_bed'),('seam','bcb2a0',.98,0,'nt_bed'),('grass','ffffff',.99,0,'nt_veg'),('foliage','67734a',.99,0,None),('trunk','665843',.99,0,None),('bronze','5d6962',.68,.27,'nt_patina'))})

def model():
 m,c=Mesh(),Mesh();n=48
 profile=np.array([(-1,-.4,-.1,16,10),(2.85,-.4,0,14.5,8.2),(3.32,-.42,0,13.1,7.35),(3.85,-.47,-.4,11.3,6.8),(4.65,.8,-1.2,8.7,5.4),(5.4,1.3,-1.25,7.45,5.1),(6.3,1.66,-1.4,7.0,4.92),(7.4,1.92,-1.55,6.68,4.72),(8.5,2.1,-1.8,6.56,4.55),(9.4,2.20,-1.8,6.22,4.21),(9.85,2.2,-1.8,5.42,3.57),(10.25,2.25,-1.9,4.25,2.91),(10.68,2.57,-2.1,2.96,2.13),(10.83,2.8,-2.25,1.27,.94),(10.91,2.85,-2.28,.30,.23)])
 def row(level,j):
  y,x,z,a,b=[np.interp(level,profile[:,0],profile[:,k]) for k in range(5)];t=math.tau*j/n
  s=1+.144*math.sin(t*3+1.2)+.062*math.sin(t*7+.3)+.052*math.sin(t*13+level*.96)
  x1,z1=a*math.cos(t)*s,b*math.sin(t)*s; X,_,Z=spin((x1,0,z1),-.31)
  tilt=max(0,min(1,(level+1)/4,(10.85-level)/1.2))
  return x+X,y+tilt*(.092*X-.085*Z+.10*math.sin(t*9)),z+Z
 levels=sorted(set(profile[:,0].tolist()+[round(3.08+i*.21,2) for i in range(33)]))
 def shell(dest,rows,physics=False):
  for i,(a,b) in enumerate(zip(rows,rows[1:])):
   for j in range(n):
    k=(j+1)%n;t=math.tau*(j+.5)/n; x,_,z=spin((math.cos(t),0,math.sin(t)),-.31)
    p=[row(a,j),row(a,k),row(b,k),row(b,j)]; f='physics' if physics else 'nt_grass' if a>=9.85 else 'nt_wet' if a<=3 else 'nt_seam' if (i+int(math.sin(t*3)))%11==0 else 'nt_rock'
    uvs=[(v[0]*.19+v[2]*.14,(v[1]-.093*v[0]+.081*v[2])*.46) for v in p]
    dest.face(f,p[:3],uvs[:3],normal=(x,.24,z));dest.face(f,[p[t] for t in (0,2,3)],[uvs[t] for t in (0,2,3)],normal=(x,.24,z))
  for j in range(n):dest.face('physics' if physics else 'nt_grass',[(2.85,10.92,-2.28),row(rows[-1],j),row(rows[-1],(j+1)%n)],normal=(0,1,0))
 shell(m,levels);shell(c,profile[:,0],True)
 rng=np.random.default_rng(1248)
 for i in range(21):
  t=float(rng.uniform(0,math.tau));a=float(rng.uniform(.1,1)); u,v=-.93+1.9*a*math.cos(t),-1.4+1.8*a*math.sin(t); h=float(9.45+rng.uniform(0,.46)); q=tuple(float(z) for z in (u,h,v))
  m.beam('nt_trunk',q,(u-.46,h+.68,v+.10),.06,.055)
  skin(m,'nt_foliage',[(u,h+.22,v,.23,.17),(u-.42,h+.65,v+.13,.30,.27),(u-.48,h+.83,v+.14,.035,.035)],lambda q:q,n=7,ripple=.21,phase=t)
 # The cast is under life-size visually. Approximate scale and turn toward open water.
 def xf(p):
  x,y,z=spin(p,2.07);return (2.86+1.52*x,10.91+1.52*y,-2.28+1.52*z)
 f='nt_bronze'
 skin(m,f,[(.01,.40,0,.087,.058),(.01,.48,0,.092,.065),(0,.57,0,.077,.048),(-.01,.71,-.01,.103,.060),(0,.78,0,.107,.057),(0,.83,.005,.032,.043)],xf,n=15)
 for s in (-1,1):
  limb(m,f,[((s*.066,.015,.034),.035),((s*.06,.066,.008),.027),((s*.068,.20,0),.036),((s*.056,.32,.011),.052),((s*.049,.445,0),.050)],xf,n=13)
 for path in [((-.098,.759,0),(-.146,.61,0),(-.216,.538,.026),(-.295,.507,.033)),((.094,.766,0),(.132,.607,0),(.156,.487,.01),(.170,.439,.026))]:
  limb(m,f,list(zip(path,(.034,.025,.017,.012))),xf,n=12)
 skin(m,f,[(0,.811,0,.03,.031),(0,.866,.008,.035,.041),(0,.92,.003,.051,.050),(0,.964,-.003,.058,.055),(0,.99,-.005,.029,.033)],xf,n=17,ripple=.10)
 for i in range(20):
  t=i*2.39996; u,z=.052*math.cos(t),.052*math.sin(t); h=.969+.025*math.sin(i*1.91)
  limb(m,f,[((u,h,z),.012),((u*1.17,h+.019,z*1.13),.005)],xf,n=6)
 pole=(-.307,.038)
 def rod(x,y,z,X,Y,Z,r):limb(m,f,[((x,y,z),r),((X,Y,Z),r)],xf,n=10)
 rod(pole[0],0,pole[1],pole[0],1.214,pole[1],.012)
 rod(-.44,.945,.038,-.174,.945,.038,.012)
 for x,d,top in [(-.44,-.026,1.19),(-.307,0,1.285),(-.174,.026,1.19)]:
  rod(x,.945,.038,x+d,top-.026,.038,.008)
  for dz in (-.007,.007):
   p=[xf((x+d+w,top+h,.038+dz)) for w,h in [(-.024,-.048),(.024,-.048),(0,0)]]
   m.face(f,p,normal=spin((0,0,dz),2.07))
 return m,c

def tex():
 rng=np.random.default_rng(681); y,x=np.indices((512,512))/512
 yy=y+.010*np.sin(x*math.tau*3)+.005*np.sin(x*math.tau*13)
 b=15*np.sin(yy*math.tau*13)+9*np.sin(yy*math.tau*43)+5*np.cos(yy*math.tau*93)+7*np.sin(x*math.tau*6+y*math.tau*2)+rng.normal(0,4,(512,512))
 return {'nt_bed':Image.fromarray(np.clip(np.array([161,142,113])+b[...,None],0,255).astype('uint8')),'nt_veg':texture((103,117,67),12,14,32),'nt_patina':texture((221,227,221),27,16,19)}

def main():
 m,c=model(); catp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(catp.read_text())
 out=ROOT/'assets/biblioteca/local'/ZONE/'modelos';out.mkdir(parents=True,exist_ok=True)
 for key,mesh,tx in ((ASSET,m,tex()),(ASSET+'_col',c,{})):
  path=out/(key+'.glb');glb(path,mesh,tx,key);cat['recursos']['modelos'][key]=str(path.relative_to(ROOT))
 save(catp,cat,1); ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
 if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
 zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
 save(zp/'zona.json',dict(id=ZONE,nombre='Neptuno Niño y farallón de El Camello',activa=True,version=1))
 save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=list(ORIGIN),rot_deg=0,snap_to_ground=False,collision_asset_id=ASSET+'_col',collision_layer=4)]))
 p=ROOT/'data/processed/world/chunks/c_33_13/terrain_canopy.bin'; s=p.read_bytes();magic,n=struct.unpack('<4sI',s[:8]);assert magic==b'GTAV' and len(s)==8+24*n
 anchors={(2031.75,-936.25),(2034.25,-928.75),(2039.25,-941.25),(2039.25,-933.75)}
 rows=[s[8+i*24:8+(i+1)*24] for i in range(n)]
 keep=[]
 for row in rows:
  x,_,z,*_=struct.unpack('<6f',row)
  if (round(x+2058,2),round(z-810,2)) not in anchors:keep.append(row)
 assert n-len(keep) in (0,4)
 p.write_bytes(struct.pack('<4sI',b'GTAV',len(keep))+b''.join(keep))

if __name__=='__main__':main()
