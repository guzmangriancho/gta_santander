"""Plaza del Príncipe and exterior entrance of the Mariana Pineda shelter."""
from __future__ import annotations
import json, math, struct
import numpy as np
from PIL import Image,ImageDraw
from shapely import intersects_xy, union_all
from shapely.geometry import LineString, Polygon, box
from arrabal_medio import ROOT, read, write
from filmoteca import font
from hernan_cortes import WORLD, SIDEWALK, ground
from mortera_iglesia import MATS, Mesh as SharedMesh, glb

REL='centro/principe_refugio'
ASSETS=f'assets/biblioteca/local/{REL}/modelos'
CH=WORLD/'c_28_11'
O=np.array([-365.40,-35.23])
T=np.array([.9962,-.0872]); N=np.array([.0872,.9962]); YAW=math.atan2(-T[1],T[0])
KIOSK='5127802VP3152E'
SHELTER_SHIFT=-1.28
KIOSK_SHIFT=-.65
MATS.update({f'pr_{k}':(v,r,0,tx) for k,v,r,tx in (
 ('edge','8d9390',.94,None),
 ('roof','374951',.53,None),('steel','565b59',.48,None),('silver','acaaa0',.43,None),
 ('glass','647574',.22,None),('glass2','547172',.23,None),('inner','313d37',.81,None),('lamp','ffdda5',.54,None),
 ('kerb','b5b1a2',.91,None),('iron','2e3838',.69,None),('plaque','ffffff',.81,'plaque'),
 ('kiosk','535953',.74,None),('kioskbase','c1c6be',.86,None),('papers','ffffff',.90,'papers'),
 ('bark','716955',.92,None),('leaf','506447',.95,None),('leaf2','648154',.95,None),
)})

class Mesh(SharedMesh):
 def box(self,m,p,s,dy=0.):
  x,y,z=p; a,b,c=np.asarray(s)/2.; co,si=math.cos(dy),math.sin(dy)
  q=[(x+co*u*a+si*w*c,y+v*b,z-si*u*a+co*w*c) for u,v,w in ((-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1),(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1))]
  for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
   self.face(m,[q[i] for i in f])

def xy(u,v):return O+T*u+N*v

def floor(u,v):return ground(*xy(u,v))+SIDEWALK+.036

def xyz(u,h,v):
 x,z=xy(u,v)-O; return (x,floor(u,v)+h,z)

def block(m,k,u,h,v,w,height,depth):m.box(k,xyz(u,h,v),(w,height,depth),YAW)

def beam(m,k,a,b,w,d=None):m.beam(k,xyz(*a),xyz(*b),w,d)

def face(m,k,points,uv=None,n=None):m.face(k,[xyz(*p) for p in points],uv,n)

def artwork():
 p=Image.new('RGB',(540,650),'#253f56');d=ImageDraw.Draw(p);d.rectangle((14,14,525,635),outline='#a1b7bc',width=5)
 for y,s,n in [(57,'REFUGIO',60),(130,'ANTIAÉREO',60),(258,'MARIANA PINEDA',43),(342,'PLAZA DEL PRÍNCIPE',32),(504,'ANILLO CULTURAL',30),(555,'SANTANDER',33)]:d.text((270,y),s,font=font(n,True),anchor='mt',fill='#e4e8df')
 d.line((60,218,480,218),fill='#a1b7bc',width=4)
 p2=Image.new('RGB',(512,384),'#bfc6ba');d=ImageDraw.Draw(p2);rng=np.random.default_rng(504)
 for i in range(5):
  for j in range(3):
   x,y=i*99+10,j*124+8; c=['#b5b197','#6c8b84','#a28e65','#b29787','#d1c5a3','#94aeb2'][int(rng.integers(0,6))]
   d.rectangle((x,y,x+91,y+112),fill=c);d.rectangle((x+6,y+7,x+84,y+20),fill='#efe9d7')
   for a in (31,48,81,89):d.line((x+7,y+a,x+73,y+a),fill='#4d5b56',width=2)
 return {'plaque':p,'papers':p2}

def transparent(path):
 """Make the custom glass translucent without changing the common GLB encoder."""
 raw=path.read_bytes(); n=struct.unpack_from('<I',raw,12)[0]; doc=json.loads(raw[20:20+n]); tail=raw[20+n:]
 for obj in doc['materials']:
  if obj['name'] in ('pr_glass','pr_glass2'):
   obj['alphaMode']='BLEND'; obj['pbrMetallicRoughness']['baseColorFactor'][3]=.52
  if obj['name']=='pr_lamp':obj['emissiveFactor']=[.45,.23,.08]
 s=json.dumps(doc,separators=(',',':')).encode();s+=b' '*((-len(s))%4)
 path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(s)+len(tail),len(s),b'JSON')+s+tail)

def shelter():
 m,c=Mesh(),Mesh()
 # Curved, sheet-metal roof, flat canopy extending west past the gated door.
 width=2.23; h=2.55; length=7.28
 roof=lambda x: .26+(h-.26)*math.sqrt(max(0.,1.-(max(0.,x)/length)**2.1))
 xs=np.r_[[-.95,0.],np.linspace(.15,length,32)]
 for a,b in zip(xs,xs[1:]):
  ya,yb=roof(a),roof(b)
  face(m,'pr_roof',[(a,ya,-.16),(b,yb,-.16),(b,yb,width+.16),(a,ya,width+.16)],n=(0,1,0))
  face(m,'pr_steel',[(a,ya-.10,-.14),(b,yb-.10,-.14),(b,yb-.10,width+.14),(a,ya-.10,width+.14)],n=(0,-1,0))
  for v in (-.15,width+.15):beam(m,'pr_roof',(a,ya-.055,v),(b,yb-.055,v),.135,.13)
 for x in (-.95,.04,1.43,2.92,4.46,5.89,6.85):
  beam(m,'pr_steel',(x,roof(x)-.11,-.18),(x,roof(x)-.11,width+.18),.085)
 for v in (0,width):
  nv=(-N[0],0,-N[1]) if not v else (N[0],0,N[1])
  beam(m,'pr_kerb',(0,.085,v),(length,.085,v),.15,.175)
  beam(m,'pr_steel',(0,.185,v),(length,.185,v),.055)
  for i,x in enumerate((.02,1.43,2.92,4.46,5.89,6.85,length-.02)):
   beam(m,'pr_steel',(x,.175,v),(x,roof(x)-.075,v),.065)
   if i==0:continue
   a=[.02,1.43,2.92,4.46,5.89,6.85][i-1]+.042;b=x-.042
   for aa,bb in zip(np.linspace(a,b,6)[:-1],np.linspace(a,b,6)[1:]):
    points=[(aa,.19,v),(bb,.19,v),(bb,roof(bb)-.085,v),(aa,roof(aa)-.085,v)]
    face(m,'pr_glass' if i%3 else 'pr_glass2',points,n=nv)
 # Dark shallow recess and handrails visible through the glazing, no loaded interior.
 for v in (.24,width-.24):
  for x in (1.2,2.95,4.44):beam(m,'pr_silver',(x,.02,v),(x,.91-(x-1.2)*.18,v),.035)
  beam(m,'pr_silver',(.65,1.01,v),(5.4,.19,v),.055)
 for x in (.47,2.21,4.18):block(m,'pr_lamp',x,roof(x)-.12,width*.49,.27,.026,.12)
 block(m,'pr_inner',length*.54,.02,width*.5,length*.92,.12,width-.18)
 # Closed west gate, shallow arched center leaf and diagonal cross-grille.
 mid=width/2; gate_x=.04
 for v in (0,width,mid-.62,mid+.62):beam(m,'pr_steel',(gate_x,.15,v),(gate_x,h-.12,v),.075)
 beam(m,'pr_steel',(gate_x,h-.15,0),(gate_x,h-.15,width),.09)
 beam(m,'pr_steel',(gate_x,.15,0),(gate_x,.15,width),.09)
 path=[(gate_x-.026,1.63+.59*math.sin(t),mid+.62*math.cos(t)) for t in np.linspace(0,math.pi,19)]
 for a,b in zip(path,path[1:]):beam(m,'pr_silver',a,b,.044)
 for v in (mid-.62,mid+.62):beam(m,'pr_silver',(gate_x-.026,.16,v),(gate_x-.026,1.65,v),.043)
 g=box(.09,.18,width-.09,2.36)
 for sign in (-1,1):
  for off in np.arange(-2.40,4.2,.131):
   cut=g.intersection(LineString([(-2.,sign*(-2.)+off),(4.,sign*4.+off)]))
   if cut.geom_type=='LineString' and cut.length>.012:
    (a,b),(d,e)=cut.coords;beam(m,'pr_iron',(gate_x-.034+sign*.012,b,a),(gate_x-.034+sign*.012,e,d),.023)
 for v in (mid-.075,mid+.075):beam(m,'pr_silver',(-.027,.98,v),(-.027,1.16,v),.032)
 for v in (.10,width-.10):
  beam(m,'pr_silver',(-1.20,.08,v),(-1.20,.91,v),.041)
  beam(m,'pr_silver',(-.04,.08,v),(-.04,.92,v),.041)
  beam(m,'pr_silver',(-1.20,.91,v),(-.04,.92,v),.041)
 # Collision covers the full footprint; walkable paving remains on both sides.
 # Low curved shell rather than a hidden shoulder-height box over the tapered end.
 for a,b in zip(xs[1:],xs[2:]):
  face(c,'physics',[(a,roof(a),0),(b,roof(b),0),(b,roof(b),width),(a,roof(a),width)],n=(0,1,0))
  for v in (0,width):face(c,'physics',[(a,-.08,v),(b,-.08,v),(b,roof(b),v),(a,roof(a),v)],n=(N[0],0,N[1]) if v else (-N[0],0,-N[1]))
 for x,sign in ((0,-1),(length,1)):
  face(c,'physics',[(x,-.08,0),(x,-.08,width),(x,roof(x),width),(x,roof(x),0)],n=(sign*T[0],0,sign*T[1]))
 for v in (.10,width-.10):block(c,'physics',-.59,.47,v,1.19,.98,.085)
 # A low interpretation sign next to the threshold, facing west.
 for v in (-.57,-.11):beam(m,'pr_steel',(-.39,.04,v),(-.39,1.42,v),.052)
 block(m,'pr_steel',-.39,1.09,-.34,.07,.78,.57)
 face(m,'pr_plaque',[(-.432,.71,-.07),(-.432,.71,-.61),(-.432,1.47,-.61),(-.432,1.47,-.07)],[(0,1),(1,1),(1,0),(0,0)],(-T[0],0,-T[1]))
 shift(m,SHELTER_SHIFT); shift(c,SHELTER_SHIFT)
 # Simplified news kiosk immediately behind the glazed entry, not part of the refuge.
 u,v=11.6,.21+KIOSK_SHIFT; kl,kw=4.22,2.36
 block(m,'pr_kiosk',u,1.32,v,kl,2.64,kw)
 block(m,'pr_kioskbase',u,.38,v,kl+.02,.76,kw+.025)
 for sign in (-1,1):
  vv=v+sign*kw/2+sign*.008
  face(m,'pr_papers',[(u-kl/2+.15,.72,vv),(u+kl/2-.15,.72,vv),(u+kl/2-.15,2.30,vv),(u-kl/2+.15,2.30,vv)],[(0,1),(1,1),(1,0),(0,0)],(sign*N[0],0,sign*N[1]))
  beam(m,'pr_iron',(u-kl/2,.72,vv),(u+kl/2,.72,vv),.055)
  beam(m,'pr_iron',(u-kl/2,2.24,vv),(u+kl/2,2.24,vv),.055)
 for side in (-1,1):
  for a,b in [((u-kl/2-.23,v+side*(kw/2+.21)),(u+kl/2+.23,v+side*(kw/2+.21)))]:
   f=[(*a,),(*b,)]; r=[(u+kl/2-.62,v),(u-kl/2+.62,v)]
   face(m,'pr_roof',[(x,2.64,z) for x,z in f]+[(x,2.94,z) for x,z in r],n=(0,1,0))
  xx=u+side*(kl/2+.23)
  face(m,'pr_roof',[(xx,2.64,v-kw/2-.21),(xx,2.64,v+kw/2+.21),(u+side*(kl/2-.62),2.94,v)],n=(0,1,0))
 block(m,'pr_iron',u,2.61,v,kl+.51,.095,kw+.48)
 block(c,'physics',u,1.45,v,kl,2.9,kw)
 return m,c


def shift(mesh,distance):
 for entries in mesh.b.values():
  for i,(x,y,z,nx,ny,nz,u,v) in enumerate(entries):
   dx,dz=N*distance
   dy=ground(O[0]+x+dx,O[1]+z+dz)-ground(O[0]+x,O[1]+z)
   entries[i]=(x+dx,y+dy,z+dz,nx,ny,nz,u,v)


def verify_road_clearance():
 """Use the real carriageway footprint, including the junction polygons."""
 src=(CH/'roads_mesh.bin').read_bytes(); assert struct.unpack_from('<4sII',src)==(b'GTAR',3,4)
 center=np.array(read(CH/'buildings_and_pois.json')['chunk_center_world_xz']); at=12; polys=[]
 for group in range(4):
  n,m=struct.unpack_from('<II',src,at);at+=8
  if group<2:
   v=np.frombuffer(src,'<f4',3*n,at).reshape(n,3)[:,[0,2]]+center
   ids=np.frombuffer(src,'<i4',m,at+40*n).reshape(-1,3)
   for tri in v[ids]:
    if np.all(tri.min(axis=0)<[-330,-22]) and np.all(tri.max(axis=0)>[-377,-51]):
     p=Polygon(tri)
     if p.area>1e-6: polys.append(p)
  at+=40*n+4*m
 assert at==len(src) and polys
 road=union_all(polys)
 for name,a,b,c,d in [('refugio',-1.23,-.63+SHELTER_SHIFT,7.46,2.40+SHELTER_SHIFT),('quiosco',9.2,-1.19+KIOSK_SHIFT,14.0,1.62+KIOSK_SHIFT)]:
  outline=Polygon([xy(u,v) for u,v in [(a,b),(c,b),(c,d),(a,d)]])
  gap=outline.distance(road)
  assert gap>.20,(name,gap)
  print(name,'minimum conservative carriageway clearance:',round(gap,3),'m')
 return road


def furniture(road):
 m=Mesh()
 for x,z in [(-372.8,-33.05),(-369.65,-33.4),(-366.5,-33.6),(-363.0,-33.84),(-359.4,-34.2),(-355.9,-34.47),(-352.8,-34.74),(-349.7,-35.02),(-346.9,-35.4)]:
  z-=.46
  if road.distance(Polygon([(x-.082,z-.082),(x+.082,z-.082),(x+.082,z+.082),(x-.082,z+.082)]))<.03: continue
  # Do not put a separate bollard through the shelter or kiosk.
  u,v=(np.array([x,z])-O)@np.array([T,N]).T
  if -1.3<u<7.55 and SHELTER_SHIFT-.72<v<SHELTER_SHIFT+2.50: continue
  if 9.12<u<14.05 and KIOSK_SHIFT-1.27<v<KIOSK_SHIFT+1.70: continue
  xx,zz=np.array([x,z])-O; y=ground(x,z)+SIDEWALK+.032
  m.lathe('pr_iron',(xx,y,zz),.082,.74,[(0,1),(.06,1),(.105,.73),(.9,.67),(.97,.63),(1,.31)],10)
 for u,v in [(-5.85,7.1),(21.8,-.35)]:
  m.lathe('pr_iron',xyz(u,.0,v),.123,4.06,[(0,1.48),(.055,1.48),(.11,1),(.80,.70),(.98,.53),(1,.46)],10)
  for side in (-1,1):
   arm=[(u,3.69,v),(u+side*.26,3.95,v),(u+side*.56,4.00,v),(u+side*.71,3.94,v)]
   for a,b in zip(arm,arm[1:]):beam(m,'pr_iron',a,b,.063)
   block(m,'pr_iron',u+side*.76,3.90,v,.26,.15,.32)
   block(m,'pr_lamp',u+side*.76,3.815,v,.17,.043,.22)
 for u,v in [(-3.43,-1.0),(18.0,-1.0),(24.7,-.91)]:
  m.cylinder('pr_iron',xyz(u,.004,v),.43,.019,18)
  beam(m,'pr_bark',(u,0,v),(u+.06,2.91,v),.16,.19)
  for i,(a,h,b) in enumerate(((0,3.2,0),(-.51,2.98,.11),(.58,3.14,-.11),(.04,3.52,-.39),(.11,2.86,.47))):
   x,y,z=xyz(u+a,h,v+b)
   # Faceted spherical clusters with alternating shaded faces.
   theta=np.linspace(0,2*math.pi,9)
   ring1=[(x+.81*math.cos(t),y-.20,z+.66*math.sin(t)) for t in theta];ring2=[(x+.62*math.cos(t+.20),y+.31,z+.52*math.sin(t+.20)) for t in theta]
   for j in range(8):
    k='pr_leaf2' if (i+j)%3==0 else 'pr_leaf'
    m.face(k,[(x,y-.72,z),ring1[j],ring1[j+1]])
    m.face(k,[ring1[j+1],ring1[j],ring2[j],ring2[j+1]])
    m.face(k,[ring2[j+1],ring2[j],(x,y+.76,z)])
 return m


def trim_stock():
 """Remove only the cadastral kiosk. Porticada owns the adjoining arcade."""
 b=read(CH/'buildings_and_pois.json'); row=next(r for r in b['buildings'] if r['ref_catastro']==KIOSK)
 assert len(row['parts'])==1 and row['parts'][0]['height_m']==4.7
 mask=Polygon(row['parts'][0]['outer_ring_local']).buffer(.06)
 path=CH/'buildings_mesh.bin'; src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src)
 assert (magic,ver)==(b'GTAB',2); at=12; out=bytearray(src[:12]); removed=0
 for _ in range(count):
  nv,ni=struct.unpack_from('<II',src,at);at+=8
  vs=np.frombuffer(src,'<f4',nv*3,at).reshape(-1,3)
  attrs=src[at:at+24*nv]; at+=24*nv
  tris=np.frombuffer(src,'<i4',ni,at).reshape(-1,3); at+=ni*4
  keep=~intersects_xy(mask,vs[:,0],vs[:,2])[tris].all(axis=1); removed+=int((~keep).sum())
  new=tris[keep];out+=struct.pack('<II',nv,new.size)+attrs+new.astype('<i4').tobytes()
 assert at==len(src) and removed in (0,18),removed
 if removed: path.write_bytes(out)
 print('Generic kiosk triangles removed:',removed)


def main():
 trim_stock(); out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True); q=ROOT/'assets/mapa/zonas'/REL;q.mkdir(parents=True,exist_ok=True)
 a,b=shelter(); assets={'principe_refugio':(a,artwork()),'principe_refugio_colision':(b,{}),'principe_mobiliario':(furniture(verify_road_clearance()),{})}
 cat=ROOT/'assets/biblioteca/catalogo/indice.json';ci=read(cat)
 for key,(mesh,tx) in assets.items():
  p=out/f'{key}.glb';glb(p,mesh,tx,key)
  if key=='principe_refugio':transparent(p)
  ci['recursos']['modelos'][key]=f'{ASSETS}/{key}.glb'
 write(cat,ci)
 def item(key,**kw):return dict(id=key,asset_id=key,pos_xz=O.tolist(),snap_to_ground=False,**kw)
 write(q/'zona.json',dict(id=REL,nombre='Plaza del Príncipe y refugio Mariana Pineda',activa=True,version=1))
 write(q/'objetos.json',dict(items=[item('principe_refugio',collision_asset_id='principe_refugio_colision',collision_layer=4,is_building=True),item('principe_mobiliario')]))
 zi=ROOT/'assets/mapa/indice_zonas.json';idx=read(zi)
 if REL not in idx['zonas']:idx['zonas'].append(REL);zi.write_text(json.dumps(idx,indent=2,ensure_ascii=False)+'\n')

if __name__=='__main__':main()
