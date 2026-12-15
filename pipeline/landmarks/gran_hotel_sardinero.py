"""Exterior of Gran Hotel Sardinero, cadastral parcel 6838701VP3163H."""
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import union_all, intersects_xy, constrained_delaunay_triangles
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, raw_group, reference
from monumento_incendio import texture
from los_reginas import save

A='gran_hotel_sardinero';ZONE='sardinero/'+A;CH=ROOT/'data/processed/world/chunks/c_32_14';BASE='ac699efb988d4f5c1fa2e98b3b9f31f601e89253'
D=json.loads((CH/'buildings_and_pois.json').read_text());B=next(b for b in D['buildings'] if b['ref_catastro']=='6838701VP3163H');C=np.array(B['centroid_local_xz']);O=C+np.array(D['chunk_center_world_xz'])
U=np.array([.24565,-.96935]);V=np.array([.96935,.24565]);P=[Polygon(p['outer_ring_local']).buffer(0) for p in B['parts']]
MATS.update({'gh_'+k:(c,r,m,t) for k,c,r,m,t in (
 ('wall','f9f7ef',.94,0,None),('trim','fefdf6',.89,0,None),('shadow','dbd8cd',.95,0,None),('plinth','ccc8ba',.96,0,None),('glass','35454a',.40,.18,None),('iron','393837',.76,.15,None),('slate','847f7a',.94,0,'gh_slate'),('top','626666',.94,0,'gh_slate'),('door','393f3a',.74,0,None),('clock','ffffff',.95,0,'gh_clock'),('sign','ffffff',.93,0,'gh_sign'),('canvas','3e4242',.97,0,None))})

def tri(p):
 for q in constrained_delaunay_triangles(p).geoms:
  if q.area>1e-7:yield list(q.exterior.coords)[:3]

def disk(x,y,rx,ry,n=28):
 return Polygon([(x+rx*math.cos(j*math.tau/n),y+ry*math.sin(j*math.tau/n)) for j in range(n)])

def arch(x,y,w,h):
 s=y+h-w/2
 return Polygon([(x-w/2,y),(x+w/2,y)]+[(x+w/2*math.cos(t),s+w/2*math.sin(t)) for t in np.linspace(0,math.pi,18)])

def roof(m,xy,h,tag='gh_top'):
 for q in tri(xy):m.face(tag,[(u,h,v) for u,v in q],normal=(0,1,0))

def side(m,c,a,b,T,kind):
 a,b=np.asarray(a),np.asarray(b);L=np.linalg.norm(b-a)
 if L<.035:return
 u=(b-a)/L;n=np.array([u[1],-u[0]])
 def pt(x,y,d=0):
  p=a+x*u+n*d;return(p[0],y,p[1])
 def poly(p,tag,d=0,mesh=m):
  for q in tri(p):mesh.face(tag,[pt(x,y,d) for x,y in q],normal=(n[0],0,n[1]))
 def z(mat,x,y,X,Y,d,w,depth=None):m.beam('gh_'+mat,pt(x,y,d),pt(X,Y,d),w,depth)
 front=kind in ('plaza','lateral','tower');rear=kind=='panama';long=L>8.8
 count=max(1,round(L/(2.96 if front and long else 2.48)))
 if L<1.55:count=0
 pitch=L/max(1,count); cut=[]; balcony=[]
 for j in range(count):
  x=(j+.5)*pitch
  for i,(y,h) in enumerate(((10.55,3.62),(15.46,2.57),(19.06,2.51),(22.66,2.03),(25.24,2.10),(28.35,2.02))):
   if (kind=='tower' and i<5) or y+h>T-.20 or rear and i==0 and long and (j%3!=1):continue
   if i==0 and abs(y-10.55)<.1 and a[1]<-10 and b[1]<-10:y=11.26;h=2.91
   w=min(pitch-.42,1.58 if i<=2 else 1.44); roundtop=front and long and i in (0,2) and not (i==0 and j in (0,count-1))
   if w<.45:continue
   p=arch(x,y,w,h) if roundtop else box(x-w/2,y,x+w/2,y+h)
   frame=arch(x,y-.105,w+.22,h+.22) if roundtop else box(x-w/2-.11,y-.11,x+w/2+.11,y+h+.11)
   cut.append(p);poly(frame.difference(p),'gh_trim',.077);poly(p,'gh_glass' if i>0 else 'gh_door',-.029)
   z('trim',x-w/2-.09,y-.083,x+w/2+.09,y-.083,.129,.088,.184)
   z('trim',x,y+.04,x,y+h-(w*.32 if roundtop else .02),.020,.044)
   if i>0:z('trim',x-w/2,y+h*.57,x+w/2,y+h*.57,.022,.045)
   if front and (i in (1,2) or (i==5 and not long)):
    balcony.append((x,y,w,not long))
 low=min(10.06 if front else 10.18,10.0 if rear else 20)
 poly(box(0,26.93 if kind=='tower' else 5.,L,T).difference(union_all(cut)),'gh_wall')
 if kind!='tower':poly(box(0,5.0,L,low),'gh_plinth',.015)
 poly(box(0,26.93 if kind=='tower' else 5.,L,T),'physics',mesh=c)
 for h,w,d in ((14.75,.18,.158),(18.62,.099,.117),(22.20,.24,.205),(22.42,.095,.22),(25.05,.15,.114),(T-.185,.24,.22),(T-.055,.095,.31)):
  if h<T-.03 and (kind!='tower' or h>26.9):z('trim',0,h,L,h,.08,w,d)
 for e in (.105,L-.105):
  if front or L<5.5:z('trim',e,26.93 if kind=='tower' else 10.17,e,T-.10,.08,.17,.15)
 if rear and L>8.5:
  for h in np.arange(10.62,14.27,.28):z('shadow',0,h,L,h,.041,.033)
 for x,y,w,deep in balcony:
  d=.68 if deep else .31;w+=.20
  poly(box(x-w/2,y-.125,x+w/2,y+.024),'gh_trim',d)
  for i in (-1,1):
   for lo,hi in ((.12,d),):z('iron',x+i*w/2,y+.83,x+i*w/2,y+.83,hi,.055)
   m.beam('gh_iron',pt(x+i*w/2,y+.83,.10),pt(x+i*w/2,y+.83,d),.042)
  z('iron',x-w/2,y+.84,x+w/2,y+.84,d,.043)
  for j in range(10):
   t=x-w/2+w*j/9; z('iron',t,y+.05,t,y+.83,d,.026)
  for j in range(4):
   t=x-w/2+w*j/4;s=t+w/4
   for m1,m2 in ((t,s),(s,t)):z('iron',m1,y+.28,m2,y+.65,d,.017)
 # True parapet rhythm on the lateral and principal five-storey wings.
 if front and T<27.7 and L>6:
  for h in (T+.08,T+.65):z('trim',0,h,L,h,.03,.12,.18)
  for x in np.linspace(.12,L-.12,round(L/.36)+1):z('trim',x,T+.11,x,T+.62,.032,.102)

def crown(m,c,x0,x1,z0,z1,y,main=True):
 A=([(x0,z0),(x1,z0),(x1,z1),(x0,z1)]);cx=(x0+x1)/2;cz=(z0+z1)/2
 B=[(cx+(x-cx)*.66,cz+(z-cz)*.64) for x,z in A];H=2.75
 for j,(a,b) in enumerate(zip(A,A[1:]+A[:1])):
  aa=np.array(a);bb=np.array(b);a2=np.array(B[j]);b2=np.array(B[(j+1)%4]);v=bb-aa;n=np.array([v[1],-v[0]]);n/=np.linalg.norm(n)
  pts=[(*a[:1],y,a[1]),(*b[:1],y,b[1]),(b2[0],y+H,b2[1]),(a2[0],y+H,a2[1])]; uv=[(0,0),(1,0),(1,1),(0,1)]
  m.face('gh_slate',pts,uv,normal=(n[0],.42,n[1]));c.face('physics',pts,normal=(n[0],.42,n[1]))
  v/=np.linalg.norm(v);mid=(aa+bb+a2+b2)/4+n*.050
  for mat,rx,ry,offset in (('trim',.49,.59,0),('glass',.382,.470,.046)):
   src=disk(0,y+H*.48,rx,ry)
   for q in tri(src):
    t=[(mid[0]+x*v[0]+n[0]*offset+(yy-y-H*.48)*n[0]*-.29,yy,mid[1]+x*v[1]+n[1]*offset+(yy-y-H*.48)*n[1]*-.29) for x,yy in q];m.face('gh_'+mat,t,normal=(n[0],.30,n[1]))
 roof(m,Polygon(B),y+H);roof(c,Polygon(B),y+H,'physics')
 for j,((x,z),(X,Z)) in enumerate(zip(B,B[1:]+B[:1])):
  for hh in (.05,.69):m.beam('gh_iron',(x,y+H+hh,z),(X,y+H+hh,Z),.046)
  for i in range(12):
   t=i/12;s=(i+1)/12;a=(x+(X-x)*t,z+(Z-z)*t);b=(x+(X-x)*s,z+(Z-z)*s)
   for h,k in ((.19,.56),(.56,.19)):m.beam('gh_iron',(a[0],y+H+h,a[1]),(b[0],y+H+k,b[1]),.024)
  m.cylinder('gh_iron',(x,y+H,z),.078,1.14,10)

def model():
 m,c=Mesh(),Mesh()
 # Keep the cadastral perimeter, simplifying only sub-centimetre zigzags.
 ps=[Polygon(np.round(np.column_stack([(np.array(p.exterior.coords)-C)@U,(np.array(p.exterior.coords)-C)@V]),1)).buffer(0) for p in P]
 outline=union_all(ps).buffer(.04,join_style=2).buffer(-.04,join_style=2);outline=orient(max(getattr(outline,'geoms',[outline]),key=lambda p:p.area),1)
 ring=list(outline.exterior.coords)
 for a,b in zip(ring,ring[1:]):
  x,z=(np.array(a)+b)*.5
  tall=(z>10.9 and (x<-19.0 or -8.95<x<-4.35 or 3.15<x<7.95 or x>17.85)) or (z<-14.6 and (x<-19.0 or x>17.85)) or ((x<-23.75 or x>22.65) and (z<-9.65 or z>5.68))
  side(m,c,a,b,30.64 if tall else 26.96,'plaza' if z>5.65 and abs(z-12)<1.5 else 'panama' if z<-13 else 'lateral')
 roof(m,outline,26.96);roof(c,outline,26.96,'physics')
 for x,X,z,Z in [(-23.97,-19.04,5.93,11.98),(-8.94,-4.38,5.92,11.98),(3.25,7.81,5.92,11.98),(17.91,22.86,5.93,11.98),(-23.97,-19.04,-15.99,-9.93),(17.92,22.85,-16,-9.89)]:
  for u,v,U1,V1 in ((x,z,X,z),(X,z,X,Z),(X,Z,x,Z),(x,Z,x,z)):
   nn=np.array((V1-v,0,u-U1)); nn=nn/np.linalg.norm(nn)
   side(m,c,(u-nn[0]*.035,v-nn[2]*.035),(U1-nn[0]*.035,V1-nn[2]*.035),30.64,'tower')
   for h in (27.08,28.18,30.47):m.beam('gh_trim',(u,h,v),(U1,h,V1),.17,.22)
  roof(m,box(x,z,X,Z),30.64,'gh_trim');crown(m,c,x-.09,X+.09,z-.09,Z+.09,30.70)
 # Slightly inset, lower slate deck from the actual long rear volume.
 roof(m,box(-18.7,-12.90,17.62,5.52),27.13)
 m.box_outward('gh_top',(9.92,28.34,-2.0),(11.70,2.43,14.54))
 m.box_outward('gh_shadow',(-.56,27.42,11.90),(7.64,1.10,.30))
 clock_y=28.92; m.box_outward('gh_wall',(-.56,28.27,11.91),(2.19,1.79,.34));clock=disk(-.56,clock_y,1.12,1.20)
 for q in tri(clock):m.face('gh_trim',[(x,y,12.14) for x,y in q],normal=(0,0,1))
 m.face('gh_clock',[(-1.34,clock_y-.80,12.17),(.22,clock_y-.80,12.17),(.22,clock_y+.80,12.17),(-1.34,clock_y+.8,12.17)],[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
 return m,c

def cut():
 p=CH/'buildings_mesh.bin';s=reference(p,BASE);out=bytearray(s[:12]);off=12;counts={};cut=union_all(P).buffer(.026)
 assert struct.unpack_from('<4sII',s)==(b'GTAB',2,12)
 for j in range(12):
  v,ix,end=raw_group(s,off,(3,3));n=intersects_xy(cut,*v[0][:,[0,2]].T)[ix].sum(1);assert not np.any((n>0)&(n<3)),j
  if (n==3).any():
   counts[j]=int((n==3).sum());keep=ix[n==0];out+=struct.pack('<II',len(v[0]),keep.size)+b''.join(a.tobytes() for a in v)+keep.tobytes()
  else:out+=s[off:end]
  off=end
 assert counts=={6:210,9:210,11:77} and off==len(s),counts
 return p,out

def main():
 p,b=cut();m,c=model();mats={'gh_slate':texture((151,151,149),8,5,51)}
 clock=Image.new('RGB',(256,256),'#f2efe3');d=ImageDraw.Draw(clock);d.ellipse((12,12,244,244),fill='#d3cbb2',outline='#a09885',width=6);d.ellipse((29,29,227,227),fill='#e9e4d5',outline='#8c8271',width=3)
 for i in range(12):
  t=i*math.tau/12;d.line([(128+r*math.cos(t),128+r*math.sin(t)) for r in (83,91)],fill='#514943',width=4)
 d.line((128,128,94,99),fill='#4f4942',width=6);d.line((128,128,163,83),fill='#4f4942',width=4);mats['gh_clock']=clock
 catp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(catp.read_text());out=ROOT/'assets/biblioteca/local'/ZONE/'modelos';out.mkdir(parents=True,exist_ok=True)
 for id,g,t in ((A,m,mats),(A+'_col',c,{})):
  f=out/(id+'.glb');glb(f,g,t,id);cat['recursos']['modelos'][id]=str(f.relative_to(ROOT))
 save(catp,cat,1);ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
 if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
 zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
 save(zp/'zona.json',dict(id=ZONE,nombre='Gran Hotel Sardinero',activa=True,version=1))
 save(zp/'objetos.json',dict(items=[dict(id=A,asset_id=A,pos_xz=O.tolist(),rot_deg=math.degrees(math.atan2(-U[1],U[0])),snap_to_ground=False,is_building=True,collision_asset_id=A+'_col',collision_layer=4)]))
 p.write_bytes(b)
if __name__=='__main__':main()
