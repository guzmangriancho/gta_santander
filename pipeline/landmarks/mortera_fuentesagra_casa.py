"""Second requested Mortera pin: isolated tile-roof house by Fuentesagra."""
import struct
import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block
from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import MATS, Mesh, glb
from reina_victoria_127 import framed
from mortera_la_mar_3a import textures

REF='4508813VP2140N'; CH='c_07_08'; NAME='mortera_fuentesagra_casa'; ZONE='pielagos/'+NAME
ASSET='assets/biblioteca/local/'+ZONE+'/modelos'; O=np.array([-10805.6,1733.3]); DELTA=.372
R=np.array([[np.cos(DELTA),np.sin(DELTA)],[-np.sin(DELTA),np.cos(DELTA)]])
ROW=next(i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro']==REF)
P={int(p['part_id'].split('part')[-1]):Polygon((np.array(p['outer_ring_local'])+center(CH)-O)@R.T) for p in ROW['parts']}
MATS.update({'mfu_light':('cbb8a2',.96,0,'lm_stucco'),'mfu_side':('a69983',.94,0,'lm_stucco'),'mfu_zocalo':('7b776c',.98,0,'lm_stucco')})
EXPECT=[0,0,0,0,0,0,0,62,0,62,0,23]


def transform(m):
 out=Mesh()
 for k,arr in m.b.items():
  a=np.asarray(arr).copy();a[:,[0,2]]=a[:,[0,2]]@R;a[:,[3,5]]=a[:,[3,5]]@R;out.b[k]=a.tolist()
 return out


def build():
 m,c=Mesh(),Mesh()
 for i,q in P.items():
  y={1:85.72,2:87.26,3:87.27,4:87.29}[i];base={1:82.64,2:80.65,3:79.55,4:78.97}[i]
  block(m,'mfu_light' if i!=1 else 'mfu_side',q,base,y)
  block(m,'mfu_zocalo',q.buffer(.023,join_style=2),base,max(base+.24,{1:83.3,2:81.88,3:81.61,4:81.15}[i]))
  block(c,'physics',q,base,y)
 e=[(-7.22,87.27,-3.65),(7.52,87.27,-3.65),(7.52,87.27,5.12),(-7.22,87.27,5.12)]
 u=(-3.19,89.53,.69);v=(3.6,89.53,.69)
 for face in ((e[0],e[1],v,u),(e[1],e[2],v),(e[2],e[3],u,v),(e[3],e[0],u)):
  for mesh,k in ((m,'mlm_tile'),(c,'physics')):mesh.face(k,face,normal=(0,1,0))
 for u0,v0 in zip(e,e[1:]+e[:1]):m.beam('mlm_edge',u0,v0,.12)
 m.beam('mlm_tile2',u,v,.12)
 for mesh,k in ((m,'mlm_tile'),(c,'physics')):
  mesh.face(k,((-8.26,85.72,-4.69),(1.8,85.72,-4.69),(1.8,86.2,-3.52),(-8.26,86.2,-3.52)),normal=(0,1,0))
  mesh.face(k,((-8.26,85.68,-4.69),(-7.10,86.12,-3.52),(-7.10,86.12,-1.43),(-8.26,85.68,-1.43)),normal=(0,1,0))
 m.beam('mlm_edge',(-8.26,85.70,-4.69),(1.80,85.70,-4.69),.10)
 m.beam('mlm_edge',(-8.26,85.70,-4.69),(-8.26,85.70,-1.43),.10)
 for x in [-4.30,-1.49,1.57,4.63]:
  framed(m,(x-.54,4.756),(x+.54,4.756),(0,1),85.32,86.59,2)
  if x>.0:framed(m,(x-.61,4.759),(x+.61,4.759),(0,1),82.36,83.81,2)
 for x in [-5.07,-1.93,1.25,4.52]:
  framed(m,(x-.60,-3.31),(x+.60,-3.31),(0,-1),85.30,86.56,2)
 for z in [-1.3,2.54]:
  framed(m,(7.17,z-.6),(7.17,z+.6),(1,0),84.86,86.22,2)
 for z in [.6,3.65]:
  framed(m,(-6.89,z-.46),(-6.89,z+.46),(-1,0),85.12,86.40,2)
 block(m,'mlm_fire',box(2.05,1.28,2.55,1.88),89.05,90.17)
 block(m,'mlm_edge',box(1.96,1.20,2.64,1.96),90.08,90.23)
 return transform(m),transform(c)

def trim_native(write=True):
 mask=union_all([Polygon(np.asarray(p['outer_ring_local'])) for p in ROW['parts']]).buffer(.033)
 q=WORLD/CH/'buildings_mesh.bin';data=q.read_bytes();offset=12;out=bytearray(data[:12]);removed=[]
 assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
 for _ in range(12):
  n,k=struct.unpack_from('<II',data,offset);offset+=8
  verts=np.frombuffer(data,'<f4',3*n,offset).reshape(-1,3);raw=data[offset:offset+24*n];offset+=24*n
  ix=np.frombuffer(data,'<i4',k,offset).reshape(-1,3);offset+=4*k
  rows=verts[ix];kill=intersects_xy(mask,rows[:,:,0],rows[:,:,2]).all(1)&(rows[:,:,1].min(1)>74.0)&(rows[:,:,1].max(1)<93.2)
  removed.append(int(kill.sum()));keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
 assert offset==len(data)
 if write and any(removed):
  assert removed==EXPECT,removed
  q.write_bytes(out)
 return removed



def main():
 trim_native();m,c=build();d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True)
 glb(d/f'{NAME}.glb',m,textures(),NAME);glb(d/f'{NAME}_col.glb',c,{},NAME+'_col')
 d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
 save(d/'zona.json',dict(id=ZONE,nombre='Casa junto a Fuentesagra, Mortera',activa=True,version=1))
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
