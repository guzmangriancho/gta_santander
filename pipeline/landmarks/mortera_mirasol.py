"""Repeat the Mirasol paired-house style over the one verified cadastral group."""
import struct
import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block, panel
from hernan_cortes import ROOT, WORLD, read
from mortera_iglesia import MATS, Mesh, glb
from mortera_la_mar_3a import textures
from reina_victoria_127 import framed

REF='4609102VP2140N'; CH='c_07_08'; NAME='mortera_mirasol'; ZONE='pielagos/'+NAME
ASSET='assets/biblioteca/local/'+ZONE+'/modelos'; DIR=WORLD/CH
DATA=read(DIR/'buildings_and_pois.json'); CENTER=np.array(DATA['chunk_center_world_xz'])
ROW=next(i for i in DATA['buildings'] if i['ref_catastro']==REF)
PARTS=[(Polygon(np.array(p['outer_ring_local'])+CENTER),p) for p in ROW['parts']]
GROUPS=sorted(union_all([q for q,p in PARTS]).geoms,key=lambda q:(q.centroid.y,q.centroid.x))
assert len(ROW['parts'])==172 and len(GROUPS)==18 and sum(g.area>100 for g in GROUPS)==17
EXPECT=[1652,0,0,0,0,0,0,0,0,1652,0,482]
MATS.update({'mms_lime':('ddd1b5',.92,0,'lm_stucco'),'mms_dark':('c7af96',.93,0,'lm_stucco'),'mms_plinth':('8c8277',.96,0,'lm_stucco'),'mms_porch':('d9b298',.93,0,'lm_tile'),'mms_gate':('bab2a4',.94,0,'lm_stucco'),'mms_post':('aea189',.91,0,None)})


def orient(g):
 o=np.array(g.centroid.coords[0]);v=np.array(g.minimum_rotated_rectangle.exterior.coords)[:4];d=v-np.roll(v,1,axis=0);a=d[np.argmax(np.linalg.norm(d,axis=1))];a=a*np.sign(a[0])/np.linalg.norm(a);return o,np.array([a,[-a[1],a[0]]])


def roof(m,c,x0,z0,x1,z1,low,high,mat='mlm_tile',hip=False):
 z=(z0+z1)*.5; dx=min((z1-z0)*.5,(x1-x0)*.30) if hip else 0.;a=(x0,low,z0);b=(x1,low,z0);d=(x1,low,z1);e=(x0,low,z1);u=(x0+dx,high,z);v=(x1-dx,high,z)
 for pts in ((a,b,v,u),(d,e,u,v)):
  ps=[np.array(x) for x in pts[:3]];n=np.cross(ps[1]-ps[0],ps[2]-ps[0]);n*=np.sign(n[1]);m.face(mat,pts,[(p[0]*.42,p[2]*.42) for p in pts],normal=n);c.face('physics',pts,normal=(0,1,0))
 for pts in ((a,u,e),(b,d,v)):
  m.face(mat if hip else 'mms_lime',pts,[(p[0]*.42,p[1]*.42+p[2]*.42) for p in pts],normal=((1,1,0) if pts[0]==b else (-1,1,0)));c.face('physics',pts,normal=((1,1,0) if pts[0]==b else (-1,1,0)))
 for p,q in ((a,b),(d,e)):m.beam('mlm_edge',p,q,.10)
 m.beam('mlm_tile2',u,v,.103)


def house(g):
 o,r=orient(g);m,c=Mesh(),Mesh(); parts=[]
 for q,p in PARTS:
  if g.covers(q.representative_point()):parts.append((Polygon((np.array(q.exterior.coords)-o)@r.T),p['floors_cleaned'],p['base_elevation_m']))
 U=union_all([q for q,n,y in parts]);left,zlo,right,zhi=U.bounds
 zmid=(zlo+zhi)/2;yy=float(np.median([y for q,n,y in parts])); base=min(y for q,n,y in parts)-1.35
 if g.area<100:
  block(m,'mms_dark',U,base,yy+2.4);block(c,'physics',U,base,yy+2.4);roof(m,c,left-.15,zlo-.15,right+.15,zhi+.15,yy+2.4,yy+3.05,hip=True)
 else:
  h=yy+5.15;low=yy+2.55
  for q,n,y in parts:
   block(m,'mms_lime' if n>1 else 'mms_dark',q,base,h if n>1 else low)
   block(m,'mms_plinth',q.buffer(.013,join_style=2),base,min(yy+.78,y+.60));block(c,'physics',q,base,h if n>1 else low)
  core=sorted((q.bounds for q,n,y in parts if n==3),key=lambda b:b[0]);assert len(core)==2
  for x0,_,x1,_ in core:
   block(m,'mms_lime',box(x0-.105,zlo-.035,x1+.105,zhi+.035),h-.065,h+.017)
   roof(m,c,x0-.075,zlo-.27,x1+.075,zhi+.27,h+.005,h+2.08)
   mid=(x0+x1)/2; xf=mid+.16; zf=zmid+.12
   block(m,'mlm_fire',box(xf-.22,zf-.25,xf+.22,zf+.25),h+1.78,h+2.76);block(m,'mlm_edge',box(xf-.29,zf-.31,xf+.29,zf+.31),h+2.69,h+2.80)
   for z, sign in ((zlo-.047,-1),(zhi+.047,1)):
    for fx in (.24,.73):
     x=x0+(x1-x0)*fx;framed(m,(x-.51,z),(x+.51,z),(0,sign),yy+3.38,yy+4.62,2)
    framed(m,(mid-.76,z),(mid+.76,z),(0,sign),yy+.26,yy+2.26,2)
   # Narrow tiled overhangs visible on the south side of the paired houses in PNOA.
   for frac in (.29,.70):
    x=x0+(x1-x0)*frac
    roof(m,c,x-.94,zhi-.1,x+.94,zhi+1.35,yy+2.49,yy+2.84,'mms_porch',hip=True)
   for sign, x in ((-1,x0-.04),(1,x1+.04)):
    if (sign<0 and x-x0<0 and abs(x0-left)<.10) or (sign>0 and abs(x1-right)<.10):
     framed(m,(x,zmid-.44),(x,zmid+.44),(sign,0),yy+3.39,yy+4.61,2)
  u=union_all([q for q,n,y in parts if n==1 and abs(q.centroid.x)<4.]); a,b,d,e=u.bounds
  block(m,'mms_dark',box(a-.105,b-.031,d+.105,e+.031),low-.062,low+.018)
  roof(m,c,a-.08,b-.12,d+.08,e+.12,low+.005,low+1.32,'mlm_tile2')
  for z,sign in ((b-.037,-1),(e+.037,1)):
   for k in ((a+d)/2-1.48,(a+d)/2+1.48):panel(m,'mms_gate',(k-1.04,z),(k+1.04,z),yy+.10,yy+2.19,(0,sign))
  if g.area>160:
   q=next(q for q,n,y in parts if n==1 and q.centroid.x<-5);a,b,d,e=q.bounds;roof(m,c,a-.13,b-.12,d+.05,e+.13,low,low+.86,'mms_porch',hip=True)
 def tr(mesh):
  for k,lst in mesh.b.items():
   a=np.array(lst);a[:,[0,2]]=a[:,[0,2]]@r;a[:,[3,5]]=a[:,[3,5]]@r;mesh.b[k]=a.tolist()
  return mesh
 return o,tr(m),tr(c)


def trim_native(write=True):
 mask=union_all([Polygon(np.asarray(p['outer_ring_local'])) for p in ROW['parts']]).buffer(.033)
 q=DIR/'buildings_mesh.bin';data=q.read_bytes();offset=12;out=bytearray(data[:12]);removed=[]
 assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
 for _ in range(12):
  n,k=struct.unpack_from('<II',data,offset);offset+=8
  verts=np.frombuffer(data,'<f4',3*n,offset).reshape(-1,3);raw=data[offset:offset+24*n];offset+=24*n
  ix=np.frombuffer(data,'<i4',k,offset).reshape(-1,3);offset+=4*k
  rows=verts[ix];kill=intersects_xy(mask,rows[:,:,0],rows[:,:,2]).all(1)&(rows[:,:,1].min(1)>70)&(rows[:,:,1].max(1)<108)
  removed.append(int(kill.sum())); keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
 assert offset==len(data)
 if write and any(removed):
  assert removed==EXPECT,removed
  q.write_bytes(out)
 return removed


def main():
 trim_native();d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True); items=[]
 q=ROOT/'assets/biblioteca/catalogo/indice.json';j=read(q); t=textures()
 for i,g in enumerate(GROUPS):
  o,m,c=house(g);k=f'{NAME}_{i:02}';col=k+'_col'
  glb(d/f'{k}.glb',m,t,k);glb(d/f'{col}.glb',c,{},col)
  items.append(dict(id=k,asset_id=k,pos_xz=o.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=col,collision_layer=4,ref_catastro=REF))
  for key in (k,col):j['recursos']['modelos'][key]=f'{ASSET}/{key}.glb'
 save(q,j,1)
 d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
 save(d/'zona.json',dict(id=ZONE,nombre='Urbanización Mirasol, Mortera',activa=True,version=1));save(d/'objetos.json',dict(items=items))
 q=ROOT/'assets/mapa/indice_zonas.json';j=read(q)
 if ZONE not in j['zonas']:j['zonas'].append(ZONE);save(q,j)
 q=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=q.read_text();head='const CUSTOM_LANDMARK_PART_IDS := {\n'
 new=''.join(f'\t"{p["part_id"]}": true,\n' for p in ROW['parts'] if p['part_id'] not in s)
 if new:q.write_text(s.replace(head,head+new,1))

if __name__=='__main__':main()
