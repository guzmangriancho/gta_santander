"""Jardines de San Roque, Auditorium Los Carabelas and the adjacent Los Pinares court.

Run from any directory. Use --replace-base on the unmodified parent world to
replace the native auditorium shell and grade the court; a plain run only
regenerates the GLBs, placements and facade exclusion.
"""
from __future__ import annotations
import argparse, math, random, struct
import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Point, Polygon, box
from hernan_cortes import ROOT, WORLD, center, ground, grid, read
from mortera_iglesia import Mesh,MATS,glb
from parque_vaca import native
from quinta_pinares import save
from bolo_palma_kit import block, floor, maps

CHUNKS=('c_31_13','c_31_14','c_32_13','c_32_14')
STAGE_CHUNK='c_31_14'; REF='6637801VP3163F'
ZONE='sardinero/san_roque'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
AUD=(1250.25,-1085.05); ANG=.132
COURT=(1165.6,-1046.25); LEVEL=32.07
STAGE_Y=20.92
# The tree canopy obscures the edges in the ortho. The public LiDAR shows the
# long level shelf behind the former La Cabaña. Playing lines are reconstructed.
FIELD=box(COURT[0]-4.3,COURT[1]-17,COURT[0]+4.3,COURT[1]+17)
MATS.update({k:(v,.91,0,None) for k,v in {
 'sr_concrete':'9e9b8a','sr_lime':'e5dfce','sr_canopy':'faf7ec','sr_rib':'a3a29a',
 'sr_stone':'a49c86','sr_border':'8d8976','sr_iron':'5e644b','sr_door':'656958',
 'sr_crown':'897c61','sr_bark':'685342','sr_pine0':'546838','sr_pine1':'627744',
 'sr_pine2':'75844a','sr_lf0':'4c6542','sr_lf1':'617b4c','sr_lf2':'748a55','sr_clay':'ac8a61','sr_wood':'8a6d48',
}.items()})


def rotation(angle):
 return np.array(((math.cos(angle),-math.sin(angle)),(math.sin(angle),math.cos(angle))))


def apply(m,r):
 for raw in m.b.values():
  for i,(x,y,z,nx,ny,nz,u,v) in enumerate(raw):
   a,b=r@[x,z];p,q=r@[nx,nz];raw[i]=(a,y,b,p,ny,q,u,v)


def shell_mesh(m,mat,rx,depth,h,base,z0,inside=False):
 # A quarter dome open to the north, not a closed gazebo. Separate membrane
 # sits on two steel arches in front of the concrete opening.
 def at(phi,t):
  rp=math.cos(phi); z=z0+depth*rp*math.sin(t)
  return (rx*rp*math.cos(t),base+h*math.sin(phi),z)
 def norm(phi,t):
  sign=-1 if inside else 1
  return np.array((math.cos(phi)*math.cos(t)/rx,math.sin(phi)/h,math.cos(phi)*math.sin(t)/depth))*sign
 for i in range(15):
  a,b=np.linspace(0,math.pi/2,16)[i:i+2]
  for j in range(34):
   s,t=np.linspace(0,math.pi,35)[j:j+2]
   nn=norm((a+b)/2,(s+t)/2)
   quad=[at(a,s),at(a,t),at(b,t),at(b,s)]
   angles=[(a,s),(a,t),(b,t),(b,s)];start=len(m.b[mat]);nodes={u:tuple(n/np.linalg.norm(n)) for u,(p,q) in zip(quad,angles) for n in [norm(p,q)]}
   if i==14:m.face(mat,[quad[0],quad[1],quad[2]],normal=nn)
   else:m.face(mat,quad,normal=nn)
   for k in range(start,len(m.b[mat])):
    v=m.b[mat][k];m.b[mat][k]=(*v[:3],*nodes[v[:3]],*v[6:])


def auditorium():
 m,c=Mesh(),Mesh(); base=STAGE_Y; lip=-.10
 shell_mesh(m,'sr_concrete',8.25,14.05,7.65,base,lip)
 shell_mesh(m,'sr_lime',7.95,13.62,7.40,base,lip,True)
 shell_mesh(c,'physics',8.17,13.95,7.55,base,lip,True)
 shell_mesh(c,'physics',8.19,13.98,7.57,base,lip)
 def arc(radius,height,v,y):return [(radius*math.cos(t),y+height*math.sin(t),v) for t in np.linspace(0,math.pi,49)]
 for z in (-2.05,.0):
  aa=arc(8.43,7.70,z,base)
  for p,q in zip(aa,aa[1:]):m.beam('sr_rib',p,q,.146,.202)
 aa,bb=[arc(8.41,7.69,z,base) for z in (-2.06,.01)]
 for i,(p,q,r,s) in enumerate(zip(aa,aa[1:],bb[1:],bb)):
  t=(i+.5)*math.pi/48; n=(math.cos(t),math.sin(t),0)
  m.face('sr_canopy',[p,q,r,s],normal=n);m.face('sr_canopy',[p,q,r,s],normal=tuple(-v for v in n))
 aa,bb=arc(8.25,7.64,lip,base),arc(7.95,7.39,lip-.015,base)
 for p,q,r,s in zip(aa,aa[1:],bb[1:],bb):m.face('sr_concrete',[p,q,r,s],normal=(0,0,-1))
 radius=7.97; rim=[(radius*math.cos(t),13.69*math.sin(t)) for t in np.linspace(0,math.pi,63)]
 deck=Polygon([(-radius,-1.15),(radius,-1.15)]+rim)
 for mod,mat in ((m,'sr_stone'),(c,'physics')):mod.polygon(mat,deck,base)
 for a,b in zip(list(deck.exterior.coords),list(deck.exterior.coords)[1:]):
  p,q=np.array(a),np.array(b); n=(q-p); n=(n[1],0,-n[0]);
  panel=[(p[0],17.4,p[1]),(q[0],17.4,q[1]),(q[0],base,q[1]),(p[0],base,p[1])]
  m.face('sr_border',panel,normal=n)
  # Split only the front plinth around the stair so the collision never
  # closes the access. Open the rail-free front edge from the stage side.
  if not (p[1]<-1 and q[1]<-1):c.face('physics',panel,normal=n)
 for x0,x1 in [(-radius,-3.29),(3.29,radius)]:
  c.face('physics',[(x0,17.4,-1.15),(x1,17.4,-1.15),(x1,base,-1.15),(x0,base,-1.15)],normal=(0,0,-1))
 # Fan stair fits the roughly 2.3 m rise from the native esplanade to the
 # full raised deck. The capsule rides a continuous slope beneath the treads.
 low=18.72; front=-6.45; back=-1.145; n=11
 for i in range(n):
  top=low+(base-low)*(i+1)/n; z=front+i*(back-front)/n; x=3.8-i*.044
  block(m,'sr_stone',-x,x,18.45,top,z,z+(back-front)/n+.001)
 c.face('physics',[(-3.24,low,front),(3.24,low,front),(3.24,base,back),(-3.24,base,back)],normal=(0,1,-.42))
 # Small crest silhouette stands proud above the front of the concrete shell.
 crest=[(-.68,28.50),(.68,28.50),(.58,29.23),(.31,29.38),(0,29.61),(-.31,29.38),(-.58,29.23)]
 for i in range(1,len(crest)-1):m.face('sr_crown',[(x,y,-.05) for x,y in (crest[0],crest[i],crest[i+1])],normal=(0,0,-1))
 apply(m,rotation(ANG));apply(c,rotation(ANG));return m,c


def court():
 m,c=Mesh(),Mesh(); y=LEVEL
 floor(m,'bp_sand',-17,17,-4.15,4.15,y);floor(c,'physics',-17,17,-4.15,4.15,y)
 for l in (-4.15,4.15):
  for a,b in [(-17,-14.2),(-12.5,13.2),(14.9,17)]:
   block(m,'sr_wood',a,b,y-.13,y+.22,l-.09,l+.09)
   block(c,'physics',a,b,y-.13,y+.18,l-.09,l+.09)
 for x in (-17,17):
  block(m,'sr_wood',x-.10,x+.10,y-.1,y+.27,-4.23,4.23)
  block(c,'physics',x-.1,x+.10,y-.1,y+.27,-4.23,4.23)
 for x in range(-15,-6,2):m.disc('bp_white',(x,y+.017,0),.10,(0,1,0),16)
 for dx in (-.65,0,.65):
  for dz in (-.65,0,.65):
   m.disc('bp_stake',(5+dx,y+.014,dz),.046,(0,1,0),10)
   m.lathe('bp_pin',(5+dx,y+.016,dz),.075,.39,[(0,.56),(.31,.56),(.70,.85),(.89,.42),(.96,.58),(1,.24)],10)
 m.lathe('bp_pin',(5,y+.017,-1.17),.063,.25,[(0,.6),(.5,.55),(.81,.91),(1,.35)],10)
 # Short low approach shelves to clear the board gaps; no grandstands or roof.
 for x in (-13.35,14.05):
  for side in (-1,1):
   a,b=sorted((side*4.13,side*5.7));floor(m,'sr_clay',x-.84,x+.84,a,b,y-.015);floor(c,'physics',x-.84,x+.84,a,b,y-.015)
 apply(m,rotation(-math.pi/2));apply(c,rotation(-math.pi/2));return m,c


def shed():
 # The newspaper mentions an equipment hut; place the small secondary
 # detail beside the northern access, with no claim of surveyed coordinates.
 o=(1172.7,-1059.18);y=ground(*o); m,c=Mesh(),Mesh()
 for mesh,mat in [(m,'sr_wood'),(c,'physics')]:
  block(mesh,mat,-.9,.9,y-.30,y+1.88,-.83,.83)
 block(m,'sr_door',-.91,-.88,y+.02,y+1.72,-.37,.37)
 for side in (-1,1):
  zz=side*.97; n=(0,1,side*.42)
  m.face('sr_border',[(-1.02,y+2.19,0),(1.02,y+2.19,0),(1.02,y+1.88,zz),(-1.02,y+1.88,zz)],normal=n)
 return o,(m,c)


def trim_stage(write):
 d=WORLD/STAGE_CHUNK; fp=d/'buildings_mesh.bin'; raw=fp.read_bytes();out=bytearray(raw[:12]); i=12;removed=0
 assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
 doc=read(d/'buildings_and_pois.json'); b=next(b for b in doc['buildings'] if b['ref_catastro']==REF)
 assert len(b['parts'])==1
 p=Polygon(b['parts'][0]['outer_ring_local']).buffer(.028)
 for _ in range(12):
  n,k=struct.unpack_from('<II',raw,i);i+=8
  v=np.frombuffer(raw,'<f4',3*n,i).reshape(-1,3);d0=raw[i:i+n*24];i+=n*24
  a=np.frombuffer(raw,'<i4',k,i).reshape(-1,3);i+=4*k;t=v[a]
  cut=intersects_xy(p,t[:,:,0],t[:,:,2]).all(1)&(t[:,:,1].min(1)>12)&(t[:,:,1].max(1)<29)
  remain=a[~cut];removed+=int(cut.sum());out+=struct.pack('<II',n,remain.size)+d0+remain.tobytes()
 assert 25<removed<600 and i==len(raw),removed
 if write: fp.write_bytes(out)
 print('GTAB',removed,'triangles only from',REF)


def grade(write,forbidden):
 # Exact flat plane covers every 5 m cell under the court. The small fringe
 # joins the original hillside; both chunks use identical values at z=-1060.
 for key in CHUNKS[:2]:
  p=WORLD/key/'terrain_mesh.bin';raw=p.read_bytes();n=101
  assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,n,n)
  pos=np.frombuffer(raw[:16+n*n*12][16:],'<f4').copy().reshape(n,n,3)
  norms=np.frombuffer(raw[16+n*n*12:],'<f4').copy().reshape(n,n,3)
  x,z=center(key); old=pos[:,:,1].copy(); xx=pos[:,:,0]+x; zz=pos[:,:,2]+z
  for j,i in np.argwhere((abs(xx-COURT[0])<18)&(abs(zz-COURT[1])<34)):
   X,Z=xx[j,i],zz[j,i]
   # No terrain change where any triangle incident on this vertex reaches native paths.
   if forbidden.intersects(box(X-5,Z-5,X+5,Z+5)):continue
   dx=abs(X-COURT[0]); dz=abs(Z-COURT[1])
   fall=max(0,1-max(0,dx-8.6,dz-21.2)/5.5)
   if fall:pos[j,i,1]=old[j,i]+fall*(LEVEL-.11-old[j,i])
  a=abs(pos[:,:,1]-old)>.001
  dz,dx=np.gradient(pos[:,:,1],5.,5.); nn=np.stack((-dx,np.ones_like(dx),-dz),axis=-1);nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
  b=a.copy();b[:-1]|=a[1:];b[1:]|=a[:-1];b[:,:-1]|=a[:,1:];b[:,1:]|=a[:,:-1]
  # The cut crosses the chunk seam. Keep existing normals on both seam rows.
  b[0,:]=False;b[-1,:]=False
  norms[b]=nn[b]; print(key,'terrain cells',int(a.sum()))
  if write:
   p.write_bytes(raw[:16]+pos.tobytes()+norms.tobytes());p.with_name('terrain_heightmap.bin').write_bytes(pos[:,:,1].tobytes())
 grid.cache_clear()


def tree(broadleaf=False):
 m=Mesh();rand=random.Random(4602 if broadleaf else 3465)
 h=.67 if broadleaf else 1
 palette="sr_lf" if broadleaf else "sr_pine"
 m.lathe('sr_bark',(0,0,0),.43,13*h,[(0,1),(.1,.80),(.42,.68),(.75,.52),(1,.36)],9)
 for k in range(9):
  a=k*2.4;r=2.4+rand.random()*2.3;x=r*math.cos(a);z=r*math.sin(a);y=(11.6+rand.random()*2.3)*h+(rand.random()*1.6 if broadleaf else 0)
  m.beam('sr_bark',(0,(8+rand.random()*3)*h,0),(x,y,z),.23)
  for t in range(2):
   offset=(x+(t-.5)*1.1,y+(t-.5)*.8,z+(t-.5)*.9)
   r0=1.37+rand.random()*1.5; rings=[]
   for j,(dy,s) in enumerate([(-1,.39),(-.53,1),(.26,.96),(1.05,.61),(1.30,.12)]):
    rings.append([(offset[0]+math.cos(a)*s*r0*(.83+.30*rand.random()),offset[1]+dy*(1.75 if broadleaf else 1)+rand.uniform(-.13,.13),offset[2]+math.sin(a)*s*r0*(.85+.27*rand.random())) for a in np.linspace(0,math.tau,10)[:-1]])
   for j,(lo,hi) in enumerate(zip(rings,rings[1:])):
    for i in range(9):
     q=(i+1)%9;a=(i+.5)*math.tau/9;n=(math.cos(a),(-.7,-.15,.5,.85)[j],math.sin(a));m.face(f'{palette}{rand.choice([0,0,1,1,2])}',[lo[i],lo[q],hi[q],hi[i]],normal=n)
 return m


def clearance(m,o,mask):
 p=[]
 for v in m.b.values():
  for t in np.array(v).reshape(-1,3,8)[:,:,[0,2]]+o:
   g=Polygon(t)
   if g.area>1e-6:p.append(g)
 sep=union_all(p).distance(mask);assert sep > .18,sep
 return round(sep,3)


def main():
 ap=argparse.ArgumentParser();ap.add_argument('--replace-base',action='store_true');opt=ap.parse_args()
 forbidden=union_all([s for c in CHUNKS for s in native(c)]); carriage=union_all([s for c in CHUNKS for s in native(c)[:2]])
 stage=auditorium();arena=court(); print('GTAR clearance',*[clearance(mesh,o,carriage) for site,o in [(stage,AUD),(arena,COURT)] for mesh in site]);print('Court native pedestrian clearance',clearance(arena[0],COURT,forbidden))
 if opt.replace_base:trim_stage(True);grade(True,forbidden)
 shed_o,shed_geometry=shed();print('Shed pedestrian clearance',clearance(shed_geometry[0],shed_o,forbidden))
 store=ROOT/ASSET;store.mkdir(parents=True,exist_ok=True);items=[];models={}
 def model(k,m,textures):
  glb(store/f'{k}.glb',m,textures,k);models[k]=f'{ASSET}/{k}.glb'
 for k,o,(m,c),tex in [('san_roque_auditorio',AUD,stage,{}),('los_pinares_bolera',COURT,arena,maps()),('los_pinares_caseta',shed_o,shed_geometry,{})]:
  model(k,m,tex);model(k+'_col',c,{})
  items.append(dict(id=k,asset_id=k,pos_xz=o,snap_to_ground=False,is_building=True,collision_asset_id=k+'_col',collision_layer=4))
 items[0]['ref_catastro']=REF
 model('san_roque_pinonero',tree(),{})
 model('san_roque_frondoso',tree(True),{})
 trees=[(1095,-1121),(1107,-1129),(1120,-1124),(1122,-1136),(1125,-1113),(1137,-1125),(1136,-1114),(1153,-1126),(1116,-1105),(1107,-1096),(1107,-1088),(1096,-1082),(1089,-1062),(1101,-1068),(1111,-1076),(1121,-1086),(1132,-1086),(1144,-1095),(1155,-1094),(1165,-1092),(1168,-1081),(1151,-1078),(1140,-1074),(1136,-1064),(1126,-1069),(1121,-1054),(1113,-1047),(1125,-1044),(1101,-1037),(1103,-1027),(1115,-1023),(1124,-1021),(1131,-1052),(1137,-1054),(1145,-1064),(1150,-1057),(1180,-1058),(1184,-1047),(1199,-1057),(1207,-1058),(1205,-1045),(1199,-1033),(1188,-1033),(1196,-1020),(1205,-1021),(1183,-1021),(1169,-1019),(1159,-1019),(1236,-1120),(1237,-1103),(1241,-1091),(1268,-1126),(1282,-1126),(1305,-1124),(1319,-1120),(1362,-1115),(1376,-1115),(1397,-1111),(1409,-1110),(1299,-1090),(1312,-1090),(1366,-1089),(1375,-1086),(1399,-1085)]
 for i,(x,z) in enumerate(trees):
  p=Point(x,z)
  if forbidden.distance(p)<1.8 or FIELD.distance(p)<6 or p.distance(Point(AUD))<13:continue
  items.append(dict(id=f'san_roque_pino_{i:02d}',asset_id='san_roque_pinonero',pos_xz=[x,z],scale=round(.75+.052*(i%10),3),rot_deg=i*59%360,snap_to_ground=True,is_building=True))
 # Double tree rows and benches follow the reference promenade without
 # covering its GTAP. In the west park keep the tall stone-pine canopy.
 for i,x in enumerate(range(1273,1406,9)):
  z=round(-1113.24+.114*(x-1308),3)
  for j,d in enumerate((-6.3,4.15,15.4)):
   q=Point(x,z+d)
   if forbidden.distance(q)<1.48:continue
   items.append(dict(id=f'san_roque_frondoso_{i:02d}_{j}',asset_id='san_roque_frondoso',pos_xz=[q.x,q.y],scale=.82+.037*((i*11+j*7)%8),rot_deg=i*101+j*41,snap_to_ground=True,is_building=True))
  if i%2==0:
   q=Point(x+3.4,z+2.75)
   if forbidden.distance(q)>1.02:
    items.append(dict(id=f'san_roque_banco_{i:02d}',asset_id='banco_paseo_maritimo_marron',pos_xz=[q.x,q.y],rot_deg=174.0,snap_to_ground=True,is_building=True))
 print('Placements',len(items))
 d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
 save(d/'zona.json',dict(id=ZONE,nombre='Jardines de San Roque y bolera de Los Pinares',activa=True,version=1));save(d/'objetos.json',dict(items=items))
 p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update(models);save(p,d,1)
 p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
 if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
 p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text();k='const CUSTOM_LANDMARK_PART_IDS := {\n'
 if REF not in s:p.write_text(s.replace(k,k+f'\t"ES.SDGC.BU.{REF}_part1": true,\n',1))


if __name__=='__main__':main()
