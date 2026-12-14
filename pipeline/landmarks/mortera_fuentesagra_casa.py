"""Second requested Mortera pin: La Valleja 32(A), in the modern rustic style requested for pin 2."""
import struct
from PIL import Image, ImageDraw, ImageFilter
import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block, panel
from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import MATS, Mesh, glb
from reina_victoria_127 import framed

REF='4508813VP2140N'; CH='c_07_08'; NAME='mortera_fuentesagra_casa'; ZONE='pielagos/'+NAME
ASSET='assets/biblioteca/local/'+ZONE+'/modelos'; O=np.array([-10805.6,1733.3]); DELTA=.372
R=np.array([[np.cos(DELTA),np.sin(DELTA)],[-np.sin(DELTA),np.cos(DELTA)]])
ROW=next(i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro']==REF)
P={int(p['part_id'].split('part')[-1]):Polygon((np.array(p['outer_ring_local'])+center(CH)-O)@R.T) for p in ROW['parts']}
MATS.update({'mfu_stone':('aaaba4',.97,0,'fu_stone'),'mfu_concrete':('7b7f80',.98,0,None),'mfu_cap':('737678',.96,0,None),'mfu_gravel':('959695',.98,0,'fu_gravel'),'mfu_steel':('333b3d',.93,0,None),'mfu_wood':('645b4d',.97,0,'fu_gravel')})

EXPECT=[0,0,0,0,0,0,0,62,0,62,0,23]


def transform(m):
 out=Mesh()
 for k,arr in m.b.items():
  a=np.asarray(arr).copy();a[:,[0,2]]=a[:,[0,2]]@R;a[:,[3,5]]=a[:,[3,5]]@R;out.b[k]=a.tolist()
 return out


def textures():
 rng=np.random.default_rng(4508813);im=Image.new('RGB',(512,512),(114,117,116));dr=ImageDraw.Draw(im)
 for y in range(-45,512,49):
  x=-87 if y%2 else -40
  while x<512:
   w=int(rng.integers(50,124));v=int(rng.integers(163,229));r=int(rng.integers(2,7));
   dr.polygon([(x+3,y+r),(x+w-6,y+3),(x+w-2,y+13),(x+w-5,y+44),(x+7,y+46),(x+2,y+32)],fill=(v-2,v,v-2))
   dr.line([(x+5,y+r+2),(x+w-6,y+5),(x+w-4,y+14)],fill=(min(v+18,248),)*3,width=3)
   dr.line([(x+7,y+45),(x+w-5,y+43),(x+w-3,y+15)],fill=(v-25,)*3,width=2);x+=w
 def noise(pic,s):
  a=np.array(pic,dtype=float)+rng.normal(0,s,(512,512,1));return Image.fromarray(np.uint8(np.clip(a,0,255)))
 return {'fu_stone':noise(im,7),'fu_gravel':noise(Image.new('RGB',(512,512),(209,209,209)),10)}


def roof(m,c,p,y):
 block(m,'mfu_cap',p.buffer(.07,join_style=2),y-.18,y+.075)
 block(c,'physics',p.buffer(.07,join_style=2),y-.18,y+.075)
 block(m,'mfu_gravel',p,y+.074,y+.09)
 rim=p.buffer(.065,join_style=2).difference(p.buffer(-.14,join_style=2));block(m,'mfu_concrete',rim,y+.075,y+.30)


def build():
 m,c=Mesh(),Mesh();tops={1:86.76,2:86.09,3:86.09,4:88.62};bases={1:82.64,2:80.65,3:79.55,4:78.97}
 for i,q in P.items():
  block(m,'mfu_stone',q,bases[i],tops[i]);block(c,'physics',q,bases[i],tops[i]);roof(m,c,q,tops[i])
 # One recessed upper block and lower terraces. Openings are approximate; the pin and footprint are unchanged.
 high=box(-5.67,1.36,5.73,4.56);block(m,'mfu_stone',high,88.60,89.72);block(c,'physics',high,88.60,89.72);roof(m,c,high,89.72)
 for x0,x1,lo,hi in [(-6.14,-3.0,82.75,85.02),(-2.54,1.31,82.35,85.00),(1.92,5.55,81.84,84.78),(-5.97,-2.91,85.62,87.81),(-2.44,1.39,85.67,87.85),(1.96,5.78,85.56,87.78)]:
  framed(m,(x0,4.76),(x1,4.76),(0,1),lo,hi,3)
 framed(m,(-4.53,4.59),(4.78,4.59),(0,1),88.85,89.47,8)
 for x0,x1 in ((-6.17,-3.96),(-3.35,-.7),(-.18,1.06),(2.29,5.31)):
  z=-4.56 if x1<1.65 else -3.31;framed(m,(x0,z),(x1,z),(0,-1),84.28,85.62,3)
 for x,y0,y1,z0,z1,n in [(7.20,82.42,85.45,-2.48,-.6,1),(7.17,84.44,87.48,1.67,4.03,1),(-6.89,83.48,85.93,1.76,3.73,-1)]:
  framed(m,(x,z0),(x,z1),(n,0),y0,y1,3)
 for z0,z1 in [(-2.42,-.86)]:
  panel(m,'mfu_wood',(7.194,z0),(7.194,z1),82.35,84.62,(1,0))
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
