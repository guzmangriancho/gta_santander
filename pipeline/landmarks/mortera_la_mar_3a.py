"""Mortera, La Mar 3(A): narrow longitudinal house, aligned to PNOA and Catastro."""
import math
import struct
import numpy as np
from PIL import Image, ImageDraw
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block, panel
from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import MATS, Mesh, glb
from reina_victoria_127 import framed

REF='4507215VP2140N';CH='c_08_07';NAME='mortera_la_mar_3a';ZONE='pielagos/'+NAME
ASSET='assets/biblioteca/local/'+ZONE+'/modelos';O=np.array([-10505.5,1951.5]);DELTA=.063
R=np.array([[math.cos(DELTA),math.sin(DELTA)],[-math.sin(DELTA),math.cos(DELTA)]])
ROW=next(i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro']==REF)
P={int(p['part_id'][-1]):Polygon((np.array(p['outer_ring_local'])+center(CH)-O)@R.T) for p in ROW['parts']}
MATS.update({f'mlm_{k}':(rgb,r,0,tex) for k,rgb,r,tex in (
 ('brick','a3634b',.96,'lm_brick'),('brick_d','87513b',.96,'lm_brick'),('wood','664530',.95,'lm_wood'),('wood_e','452d20',.96,'lm_wood'),
 ('lime','d9bea0',.94,'lm_stucco'),('pink','b18c6b',.94,'lm_stucco'),('trim','998171',.91,None),
 ('plinth','867c6e',.96,'lm_stucco'),('tile','bd8567',.93,'lm_tile'),('tile2','9f664c',.94,'lm_tile'),
 ('edge','8d5742',.95,None),('steel','52544b',.89,None),('gate','827963',.95,None),('fire','a39078',.92,None))})


def textures():
 rng=np.random.default_rng(45072)
 a=np.uint8(np.clip(222+rng.normal(0,7,(256,256)),0,255));stucco=Image.fromarray(a).convert('RGB')
 b=216+rng.normal(0,5,(256,256))+6*np.sin(np.arange(256)[None,:]*math.tau/16)
 tile=Image.fromarray(np.uint8(np.clip(b,0,255))).convert('RGB');d=ImageDraw.Draw(tile)
 for y in range(0,256,24):
  d.line((0,y,255,y),fill=(174,167,161),width=2)
  for x in range(-16,256,16):
   u=x+(y//24%2)*8;d.line((u,y,u,y+23),fill=(190,185,177),width=1)
 brick=Image.new('RGB',(256,256),(149,139,127));d=ImageDraw.Draw(brick)
 for y in range(0,256,15):
  for x in range(-32,256,32):
   a=x+(y//15%2)*16;v=int(rng.integers(188,232));d.rectangle((a,y,a+30,y+13),fill=(v,v,v))
 wood=Image.fromarray(np.uint8(np.clip(221+rng.normal(0,5,(256,256))+9*np.sin(np.arange(256)[None,:]/2.15),0,255))).convert('RGB')
 return {'lm_stucco':stucco,'lm_tile':tile,'lm_brick':brick,'lm_wood':wood}


def transform(m):
 out=Mesh()
 for k,arr in m.b.items():
  a=np.asarray(arr).copy();a[:,[0,2]]=a[:,[0,2]]@R;a[:,[3,5]]=a[:,[3,5]]@R;out.b[k]=a.tolist()
 return out


def hipped(m,c,x0,x1,z0,z1,eave,top,k='mlm_tile',ridge0=None,ridge1=None):
 x=(x0+x1)/2;h=(x1-x0)*.43;rr=[z0+h if ridge0 is None else ridge0,z1-h if ridge1 is None else ridge1]
 a=(x0,eave,z0);b=(x1,eave,z0);d=(x0,eave,z1);e=(x1,eave,z1);p=(x,top,rr[0]);q=(x,top,rr[1]);out=np.array([0.,1.,0.]);
 for pts in [(a,b,p),(b,e,q,p),(e,d,q),(d,a,p,q)]:
  aa,bb,cc=(np.asarray(v) for v in pts[:3]);n=np.cross(bb-aa,cc-aa);n=n if n@y_up()>0 else -n
  m.face(k,pts,[(v[2]*.42,(v[0]+v[1])*.42) for v in pts],normal=n);c.face('physics',pts,normal=out)
 for u,v in [(a,b),(b,e),(e,d),(d,a)]:m.beam('mlm_edge',u,v,.085)
 m.beam('mlm_tile2',p,q,.14)


def y_up():return np.array([0.,1.,0.])


def pane(m,k,a,b,n,lo,hi):
 a,b,n=np.asarray(a),np.asarray(b),np.asarray(n);panel(m,k,a+n*.018,b+n*.018,lo,hi,n)


def build():
 m,c=Mesh(),Mesh()
 for i,p in P.items():
  top={1:68.82,2:68.8,3:69.02,4:69.02,5:71.65,6:68.92}[i]
  block(m,'mlm_brick' if i in (3,5) else 'mlm_brick_d',p,65.64,top)
  block(m,'mlm_plinth',p.buffer(.025,join_style=2),65.35,66.31)
  block(c,'physics',p,65.28,top)
 block(m,'mlm_brick',box(-5.32,-10.20,3.31,9.03),71.35,71.66)
 block(c,'physics',box(-5.32,-10.20,3.31,9.03),71.35,71.66)
 hipped(m,c,-5.49,3.48,-10.46,9.24,71.65,73.35,ridge0=-7.87,ridge1=6.43)
 hipped(m,c,-5.67,5.59,5.96,12.89,68.80,70.15,'mlm_tile2',ridge0=8.96,ridge1=9.93)
 hipped(m,c,-5.78,3.86,-14.63,-9.5,69.02,70.05,'mlm_tile2',ridge0=-12.4,ridge1=-11.05)
 # Side eaves, slimmer than the main roof and dropped to the original single-storey wings.
 for xx in [(-5.51,-2.54,1.06,10.78),(2.5,5.44,-10.47,11.89)]:
  x0,x1,z0,z1=xx;m.face('mlm_tile',[(x0,69.52,z0),(x1,68.92,z0),(x1,68.92,z1),(x0,69.52,z1)],normal=y_up())
  c.face('physics',[(x0,69.52,z0),(x1,68.92,z0),(x1,68.92,z1),(x0,69.52,z1)],normal=y_up())
  m.beam('mlm_edge',(x1,68.92,z0),(x1,68.92,z1),.11)
 # Porch follows the drive-facing short end. The walking surface stays native.
 porch0,porch1=-4.87,3.09
 def back(x):return -13.78-.079*(x+4.87)
 def front(x):return back(x)-2.37
 for mesh,k in ((m,'mlm_tile2'),(c,'physics')):
  mesh.face(k,[(porch0,68.13,front(porch0)-.18),(porch1,68.13,front(porch1)-.18),(porch1,68.81,back(porch1)+.36),(porch0,68.81,back(porch0)+.36)],normal=y_up())
 m.beam('mlm_wood_e',(porch0,68.02,front(porch0)),(porch1,68.02,front(porch1)),.21,.24)
 for x in np.linspace(porch0+.28,porch1-.28,12):
  m.beam('mlm_wood',(x,68.06,front(x)-.11),(x,68.65,back(x)+.15),.132,.133)
 for x in (porch0+.34,porch1-.35):
  z=front(x)+.08
  for mesh,mat in ((m,'mlm_wood'),(c,'physics')):mesh.beam(mat,(x,65.55,z),(x,68.05,z),.237,.237)
  m.beam('mlm_wood_e',(x,67.49,z),(x+(.62 if x<0 else -.62),68.02,front(x+(.62 if x<0 else -.62))+.08),.142)
  block(m,'mlm_plinth',box(x-.17,z-.17,x+.17,z+.17),65.53,66.34)
 # Front lower doors and upper windows are restrained approximations, not copied from a street photo.
 framed(m,(-3.47,-14.00),(-.44,-14.23),(0,-1),66.33,68.34,2)
 pane(m,'mlm_gate',(.38,-14.30),(2.55,-14.47),(0,-1),66.33,68.36)
 for z in [-7.03,-3.80,1.58,5.14]:
  x=-4.99+(z+8.38)*.077 if z<-1.65 else -2.82+(z+1.73)*.077
  framed(m,(x-.10,z-.59),(x,z+.59),(-.996,.078),69.56,70.69,2)
 for z in [-6.62,-2.96,1.58]:
  x=1.89+(z+10.12)*.078
  framed(m,(x,z-.57),(x+.089,z+.57),(.996,-.078),69.56,70.76,2)
 for z in [-7.75,-3.67,.79,5.45,9.2]:
  x=3.59+(z+10.25)*.078
  framed(m,(x,z-.64),(x+.10,z+.64),(.996,-.078),66.78,68.16,2)
 for x,z,y in [(-.31,-5.5,72.80),(.21,5.25,73.03)]:
  block(m,'mlm_fire',box(x-.28,z-.31,x+.28,z+.31),y,y+.74)
  block(m,'mlm_edge',box(x-.37,z-.39,x+.37,z+.39),y+.66,y+.78)
 return transform(m),transform(c)


def trim_native(write=True):
 mask=union_all([Polygon(np.asarray(p['outer_ring_local'])) for p in ROW['parts']]).buffer(.033)
 q=WORLD/CH/'buildings_mesh.bin';data=q.read_bytes();offset=12;out=bytearray(data[:12]);removed=[]
 assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
 for _ in range(12):
  n,k=struct.unpack_from('<II',data,offset);offset+=8
  verts=np.frombuffer(data,'<f4',3*n,offset).reshape(-1,3);raw=data[offset:offset+24*n];offset+=24*n
  ix=np.frombuffer(data,'<i4',k,offset).reshape(-1,3);offset+=4*k
  rows=verts[ix];kill=intersects_xy(mask,rows[:,:,0],rows[:,:,2]).all(1)&(rows[:,:,1].min(1)>59.5)&(rows[:,:,1].max(1)<74.)
  removed.append(int(kill.sum()));keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
 assert offset==len(data)
 if write and any(removed):
  assert removed==[88,0,0,0,0,0,0,0,0,88,0,32],removed
  q.write_bytes(out)
 return removed



def main():
 trim_native();m,c=build();d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True)
 glb(d/f'{NAME}.glb',m,textures(),NAME);glb(d/f'{NAME}_col.glb',c,{},NAME+'_col')
 d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
 save(d/'zona.json',dict(id=ZONE,nombre='La Mar 3(A), Mortera',activa=True,version=1))
 save(d/'objetos.json',dict(items=[dict(id=NAME,asset_id=NAME,pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=NAME+'_col',collision_layer=4,ref_catastro=REF)]))
 q=ROOT/'assets/biblioteca/catalogo/indice.json';j=read(q)
 for k in (NAME,NAME+'_col'):j['recursos']['modelos'][k]=f'{ASSET}/{k}.glb'
 save(q,j,1)
 q=ROOT/'assets/mapa/indice_zonas.json';j=read(q)
 if ZONE not in j['zonas']:j['zonas'].append(ZONE);save(q,j)
 q=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=q.read_text();head='const CUSTOM_LANDMARK_PART_IDS := {\n'
 new=''.join(f'\t"{p["part_id"]}": true,\n' for p in ROW['parts'] if p['part_id'] not in s)
 if new:q.write_text(s.replace(head,head+new,1))

if __name__=='__main__':main()
