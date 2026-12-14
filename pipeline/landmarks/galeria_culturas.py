"""Plaza de Agustín de Colosía, cancha y parque de Primero de Mayo.

PNOA fixes the two enclosures and their equipment positions. The 2018 park
photograph fixes the blue rubber, alternating timber guard, swings and slide.
The layout of the pitch markings and joinery is modelled for play, not surveyed.
"""
import math,json,struct
import numpy as np
from shapely.geometry import Polygon,box,Point
from shapely import constrained_delaunay_triangles, union_all
from shapely.affinity import affine_transform
from mortera_iglesia import MATS,Mesh,glb
from naves_gamazo import ROOT, patch, raw_group, reference
from los_reginas import save
from monumento_incendio import texture

ASSET='plaza_culturas';ZONE='penacastillo/'+ASSET
ORIGIN=np.array((-4581.,1992.)); U=np.array((.824,.566)); U/=np.linalg.norm(U); V=np.array((-U[1],U[0])); AX=np.array([U,V]); CH=ROOT/'data/processed/world/chunks/c_20_07'
DATA=json.loads((CH/'pedestrian_zones.json').read_text()); MID=np.array(DATA['chunk_center_world_xz'])
MATS.update({'cul_'+k:(rgb,.9,0,'cul_'+tex if tex else None) for k,rgb,tex in (
 ('rubber','ffffff','rubber'),('pitch','ffffff','pitch'),('paint','e9ebe1',None),('apron','b6b3a3',None),('border','aaa294',None),('metal','355454',None),('wire','6a7e6b',None),('goal','f4eee1',None),('net','d1d5c1',None),('wood','b18c48',None),('dark','4b483b',None),('red','ce3a2d',None),('yellow','efb922',None),('green','65a23d',None),('blue','488ec2',None),('sun','d99d65',None),('sand','cfba84',None),('steel','939696',None),('violet','a57698',None),('physics','ffffff',None))})

def local(xz):return (np.asarray(xz)-ORIGIN)@AX.T
PARK=Polygon(local(np.array(next(a for a in DATA['areas'] if a['osm_id']=='297525755')['outer_ring_local'])+MID))
COURT=Polygon(local([(-4588.26,1989.03),(-4569.04,2002.14),(-4573.83,2008.43),(-4593.10,1995.34)]))
CX,CZ=COURT.centroid.coords[0]; PX,PZ=PARK.centroid.coords[0]

def y(x,z,park):
 X,Z=np.array((x,z))@AX
 return (14.50+.055*X-.042*(Z+4.0)) if park else (14.00+.017*(x-CX)-.032*(z-CZ))
def pos(x,z,park,h=0):return (x,y(x,z,park)+h,z)
def tag(k):return 'cul_'+k

def deck(m,k,p,park,h=0):
 if p.is_empty:return
 geoms=[p] if p.geom_type=='Polygon' else p.geoms
 for g in geoms:
  for t in constrained_delaunay_triangles(g).geoms:m.face(tag(k),[pos(x,z,park,h) for x,z in list(t.exterior.coords)[:3]],normal=(0,1,0))

def skirt(m,p,park,height=.31):
 a=list(p.exterior.coords)
 for u,v in zip(a,a[1:]):m.face(tag('border'),[pos(*v,park,-height),pos(*u,park,-height),pos(*u,park),pos(*v,park)])

def line(m,k,a,b,park,h=.014,w=.052):
 a,b=np.array(a),np.array(b); d=b-a; n=np.array((-d[1],d[0]))*w/max(np.linalg.norm(d)*2,1e-7)
 m.face(tag(k),[pos(*q,park,h) for q in (a-n,b-n,b+n,a+n)],normal=(0,1,0))

def trace(m,k,pts,park,h=.014,w=.052):
 for a,b in zip(pts,pts[1:]):line(m,k,a,b,park,h,w)

def arc(m,k,x,z,r,lo,hi,park):trace(m,k,[(x+r*math.cos(t),z+r*math.sin(t)) for t in np.linspace(lo,hi,55)],park)

def tube(m,k,a,b,w,d=None):m.beam(tag(k),a,b,w,d)
def solid(m,k,p,s):m.box_outward(tag(k),p,s)

def wall(c,a,b,park,low,high):
 q=[pos(*a,park,low),pos(*b,park,low),pos(*b,park,high),pos(*a,park,high)]
 c.face(tag('physics'),q);c.face(tag('physics'),list(reversed(q)))

def court(m,c):
 deck(m,'pitch',COURT,False);deck(c,'physics',COURT,False);skirt(m,COURT,False,.65)
 x,z=CX,CZ
 outline=list(box(x-10.7,z-3.3,x+10.7,z+3.3).exterior.coords)
 trace(m,'paint',outline,False,w=.059);line(m,'paint',(x,z-3.3),(x,z+3.3),False,w=.059);arc(m,'paint',x,z,1.40,0,math.tau,False)
 m.disc(tag('paint'),pos(x,z,False,.015),.074,(0,1,0),12)
 for side in (-1,1):
  a=x+side*10.7; b=a+side*.78
  trace(m,'paint',[(a,z-2.48),(a-side*2.18,z-2.48),(a-side*2.18,z+2.48),(a,z+2.48)],False,w=.059)
  m.disc(tag('paint'),pos(a-side*3.05,z,False,.015),.064,(0,1,0),12)
  for zz in (z-1.21,z+1.21):
   tube(m,'goal',pos(a,zz,False),pos(a,zz,False,1.87),.073);tube(m,'goal',pos(a,zz,False,1.87),pos(b,zz,False,1.56),.049);tube(m,'goal',pos(b,zz,False,1.56),pos(b,zz,False,.04),.039)
   for h in np.arange(.12,1.63,.155):tube(m,'net',pos(a,zz,False,h),pos(b,zz,False,h*.83),.007)
  tube(m,'goal',pos(a,z-1.21,False,1.87),pos(a,z+1.21,False,1.87),.073)
  tube(m,'goal',pos(b,z-1.21,False,1.56),pos(b,z+1.21,False,1.56),.039)
  for zz in np.linspace(z-1.21,z+1.21,17):
   tube(m,'net',pos(a,zz,False,1.87),pos(b,zz,False,1.56),.007);tube(m,'net',pos(b,zz,False,1.56),pos(b,zz,False,.06),.007)
  for h in np.arange(.12,1.56,.155):tube(m,'net',pos(b,z-1.21,False,h),pos(b,z+1.21,False,h),.007)
  wall(c,(b,z-1.22),(b,z+1.22),False,.0,1.62)
  for zz in (z-1.22,z+1.22):wall(c,(a,zz),(b,zz),False,.0,1.62)
 # North touchline has a clear gate to the promenade between both enclosures.
 pts=np.array(COURT.exterior.coords); a,b=pts[0],pts[1]; width=np.linalg.norm(b-a); gate=(.455,.552)
 for j,(a,b) in enumerate(zip(pts,pts[1:])):
  length=np.linalg.norm(b-a); h=3.63 if j%2 else 3.15
  for lo,hi in ([(0,gate[0]),(gate[1],1)] if j==0 else [(0,1)]):
   xs=np.linspace(lo,hi,max(2,math.ceil(length*(hi-lo)/2.8)+1)); r=a+(b-a)*lo;s=a+(b-a)*hi; wall(c,r,s,False,0,h)
   for t in xs:
    q=a+(b-a)*t;tube(m,'metal',pos(*q,False,-.04),pos(*q,False,h+.06),.079)
   for yy in (.08,1.08,2.07,h):tube(m,'metal',pos(*r,False,yy),pos(*s,False,yy),.040)
   for t in np.linspace(lo,hi,max(2,int(length*(hi-lo)/.17)+1)):
    q=a+(b-a)*t;tube(m,'wire',pos(*q,False,.09),pos(*q,False,h),.009)
   for yy in np.arange(.24,h,.17):tube(m,'wire',pos(*r,False,yy),pos(*s,False,yy),.009)
 a,b=pts[:2]; q=a+(b-a)*gate[0]; r=a+(b-a)*gate[1]; off=np.array((0,-1.5));
 # Ramp to the original space, without editing terrain or nearby kerbs.
 p=[pos(*q,False),pos(*r,False),pos(*(r+off),True,.005),pos(*(q+off),True,.005)]
 for j in (1,2):
  m.face(tag('apron'),[p[k] for k in (0,j,j+1)],normal=(0,1,0));c.face(tag('physics'),[p[k] for k in (0,j,j+1)],normal=(0,1,0))

COLS=['red','yellow','green','blue']
def park(m,c):
 deck(m,'rubber',PARK,True);deck(c,'physics',PARK,True);skirt(m,PARK,True)
 # Small inserts in the blue rubber, drawn independently from the source photo.
 for x,z,r,k in ((PX-.9,PZ+.09,.99,'sun'),(PX-.78,PZ+.15,.57,'sand'),(PX-4.75,PZ+.3,.65,'red'),(PX+4.6,PZ-.3,.82,'blue')):
  deck(m,k,Point(x,z).buffer(r,quad_segs=16).intersection(PARK),True,.012)
 ring=np.array(PARK.exterior.coords)
 n=0
 for j,(a,b) in enumerate(zip(ring,ring[1:])):
  ln=np.linalg.norm(b-a)
  # Open towards the interior walkway and the paved west approach.
  missing=(.33,.67) if j==3 else ((.19,.82) if j==8 else None)
  intervals=[(0,1)] if not missing else [(0,missing[0]),(missing[1],1)]
  for lo,hi in intervals:
   for f,t in zip(np.linspace(lo,hi,max(2,math.ceil(ln*(hi-lo)/1.82)+1)),np.linspace(lo,hi,max(2,math.ceil(ln*(hi-lo)/1.82)+1))[1:]):
    s=a+(b-a)*f; q=a+(b-a)*t; col=COLS[n%4];n+=1
    if np.linalg.norm(s-q)<.29:continue
    wall(c,s,q,True,-.06,.88)
    for r in (s,q):tube(m,'wood',pos(*r,True,-.04),pos(*r,True,.96),.081)
    for yy in (.19,.78):tube(m,col,pos(*s,True,yy),pos(*q,True,yy),.058,.076)
    for p in np.linspace(.075,.925,max(2,int(np.linalg.norm(q-s)/.12))):
     r=s+(q-s)*p;tube(m,col,pos(*r,True,.13),pos(*r,True,.84),.048,.036)
 def beam(k,a,b,w,d=None):tube(m,k,pos(*a[:2],True,a[2]),pos(*b[:2],True,b[2]),w,d)
 def obj(k,x,z,h,s):solid(m,k,pos(x,z,True,h),s)
 # Two-seat swing, timber A-frame and suspended seats.
 sx,sz=PX+4.95,PZ+.14
 for a in (-1.61,1.61):
  for b in (-.84,.84):beam('wood',(sx+a,sz+b,0),(sx+a,sz,2.30),.14)
  beam('wood',(sx+a,sz-.63,.58),(sx+a,sz+.63,.58),.107)
 beam('wood',(sx-1.77,sz,2.31),(sx+1.77,sz,2.31),.16,.18)
 for a,k in ((-.76,'red'),(.70,'green')):
  for d in (-.22,.22):beam('steel',(sx+a+d,sz,2.22),(sx+a+d*.83,sz,.52),.013)
  obj(k,sx+a,sz,.50,(.45,.075,.22))
 # Main timber multijuego, two towers, little bridge, rails, slide, sensory panel.
 for b,roof in ((PX-2.56,'blue'),(PX-.67,'green')):
  zz=PZ-.20
  for dx in (-.51,.51):
   for dz in (-.49,.49):beam('wood',(b+dx,zz+dz,.02),(b+dx,zz+dz,2.10),.09)
  obj('dark',b,zz,1.07,(1.16,.105,1.06));obj(roof,b,zz-.52,1.43,(.94,.62,.075))
  for side in (-1,1):
   u=b+side*.66
   m.face(tag(roof),[pos(u,zz+t,True,h) for t,h in ((-.63,2.06),(.63,2.06),(0,2.62))],normal=(side,0,0))
   for t in (-.64,.64):beam(roof,(b+side*.67,zz+t,2.06),(b+side*.67,zz,2.62),.095)
  for a,t in ((-.64,0),(0,.64)):
   m.face(tag(roof),[pos(b+dx,zz+dz,True,2.62-abs(dz)*.875) for dx,dz in ((-.68,a),(.68,a),(.68,t),(-.68,t))],normal=(0,1,0))
 obj('dark',PX-1.615,PZ-.2,1.07,(.92,.10,.63));obj('green',PX-1.615,PZ+.12,1.38,(.91,.47,.066));obj('yellow',PX-1.615,PZ-.52,1.38,(.91,.47,.066))
 x=PX-2.56; z=PZ+.25
 path=[(z,1.12),(z+.26,1.10),(z+.56,.90),(z+1.30,.30),(z+1.61,.16),(z+1.99,.15)]
 for (a,h),(b,j) in zip(path,path[1:]):
  m.face(tag('yellow'),[pos(x+dx,t,True,f) for dx,t,f in ((-.29,a,h),(.29,a,h),(.29,b,j),(-.29,b,j))],normal=(0,1,0))
  for dd in (-.31,.31):beam('yellow',(x+dd,a,h+.07),(x+dd,b,j+.07),.09)
 wall(c,(x-.29,z),(x+.29,z),True,.0,1.21)
 for j in range(7):obj('wood',PX-.69,PZ+.25+j*.095,.97-j*.125,(.60,.055,.14))
 for xx in (PX-.99,PX-.39):beam('wood',(xx,PZ+.22,1.12),(xx,PZ+1.0,.12),.065)
 for j in range(12):
  x=PX-.96+(j%4)*.17; zz=PZ-.75
  m.disc(tag(COLS[j%4]),pos(x,zz,True,1.20+(j//4)*.12),.037,(0,0,-1),10)
 # Spring rider and a low timber bench on the west end.
 for x,z,k in ((PX-5.5,PZ-.08,'red'),(PX+2.15,PZ-1.05,'green')):
  pts=[(x+.093*math.cos(t),z+.093*math.sin(t),.06+i*.017) for i,t in enumerate(np.linspace(0,6*math.pi,43))]
  for a,b in zip(pts,pts[1:]):beam('steel',a,b,.025)
  obj(k,x,z,.40,(.52,.155,.19));obj(k,x-.23,z,.51,(.17,.24,.16));beam('metal',(x-.21,z-.20,.535),(x-.21,z+.20,.535),.029)
 for x,z in ((PX-5.0,PZ-2.27),(PX+2.81,PZ-2.38)):
  if not PARK.buffer(.12).contains(Point(x,z)):continue
  for a in (-.62,.62):obj('metal',x+a,z,.225,(.073,.45,.37))
  for b in (-.15,-.05,.05,.15):obj('wood',x,z+b,.45,(1.58,.052,.074))
  for yy in (.67,.80):obj('wood',x,z-.17,yy,(1.58,.097,.052))
  wall(c,(x-.78,z),(x+.78,z),True,0,.81)

def publish(asset,name,m,c,images,origin,angle,building=False):
 d=ROOT/'assets/biblioteca/local'/ZONE/'modelos';d.mkdir(parents=True,exist_ok=True);cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
 for k,mesh,t in ((asset,m,images),(asset+'_col',c,{})):
  assert all(np.isfinite(v).all() for v in mesh.b.values());f=d/(k+'.glb');glb(f,mesh,t,k); cat['recursos']['modelos'][k]=str(f.relative_to(ROOT))
 save(cp,cat,1);ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
 if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
 zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
 save(zp/'zona.json',dict(id=ZONE,nombre='Galería Culturas y Primero de Mayo',activa=True,version=1)); fp=zp/'objetos.json'
 items=json.loads(fp.read_text())['items'] if fp.is_file() else []
 items=[i for i in items if i['id']!=asset]+[dict(id=asset,asset_id=asset,pos_xz=list(origin),rot_deg=angle,snap_to_ground=False,is_building=building,collision_asset_id=asset+'_col',collision_layer=4)]
 save(fp,dict(items=items))

BASE='88e4126695be6c668b8208f08f8006179d2f86e8'

def remove_buried_faces():
 # Both native surfaces reach across parts of the insets. Clip only the
 # two interiors. The entire road deck, markings and outer plaza stay native.
 cut=affine_transform(union_all([PARK,COURT]).buffer(.012),[*AX[:,0],*AX[:,1],*(ORIGIN-MID)])
 result=[]
 for name,magic,count,target,expected in [('pedestrian',b'GTAP',1,0,(53,8)),('roads',b'GTAR',4,2,(53,104))]:
  path=CH/(name+'_mesh.bin'); raw=reference(path,BASE);out=bytearray(raw[:12]);off=12
  assert struct.unpack_from('<4sII',raw)==(magic,2 if count==1 else 3,count)
  for i in range(count):
   if i==target:
    blob,off,removed,added=patch(raw,off,(3,3,4),cut);assert (removed,added)==expected
   else:
    _,_,end=raw_group(raw,off,(3,3,4));blob=raw[off:end];off=end
   out+=blob
  assert off==len(raw);result.append((path,out))
 return result

def main():
 cuts=remove_buried_faces()
 m,c=Mesh(),Mesh();court(m,c);park(m,c)
 publish(ASSET,'Parque y pista de Primero de Mayo',m,c,{'cul_rubber':texture((78,137,177),17,9,1184),'cul_pitch':texture((122,147,110),13,8,618)},ORIGIN,-math.degrees(math.atan2(U[1],U[0])))
 for path,raw in cuts:path.write_bytes(raw)
 print('PARQUE',PARK.bounds,'PISTA',COURT.bounds)
if __name__=='__main__':main()
