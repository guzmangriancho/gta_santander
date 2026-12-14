"""Rebuild only the grey-hipped chalet hit by Mortera pin 4."""
import struct
import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block
from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import MATS, Mesh, glb
from mortera_mirasol import orient, roof
from mortera_la_mar_3a import textures as base_textures
from reina_victoria_127 import framed

CH='c_08_08'; NAME='mortera_atalaya_chalet'; ZONE='pielagos/'+NAME
ASSET='assets/biblioteca/local/'+ZONE+'/modelos'; REF='4910804VP2141S'
MATS.update({'m4_wall':('ddd9c9',.93,0,'lm_stucco'),'m4_base':('948e80',.95,0,'lm_stucco'),'m4_roof':('646b70',.93,0,'lm_slate'),'m4_cap':('777b7a',.95,0,None)})


def trim(polys,lo,hi,expected=None):
 mask=union_all(polys).buffer(.038);q=WORLD/CH/'buildings_mesh.bin';raw=q.read_bytes();offset=12;out=bytearray(raw[:12]);removed=[]
 assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
 for _ in range(12):
  n,k=struct.unpack_from('<II',raw,offset);offset+=8
  vs=np.frombuffer(raw,'<f4',3*n,offset).reshape(-1,3);buf=raw[offset:offset+24*n];offset+=24*n
  ix=np.frombuffer(raw,'<i4',k,offset).reshape(-1,3);offset+=4*k;v=vs[ix]
  kill=intersects_xy(mask,v[:,:,0],v[:,:,2]).all(axis=1)&(v[:,:,1].min(axis=1)>lo)&(v[:,:,1].max(axis=1)<hi)
  keep=ix[~kill];removed.append(int(kill.sum()));out+=struct.pack('<II',n,keep.size)+buf+keep.tobytes()
 assert offset==len(raw)
 if any(removed) and expected is not None:
  assert removed==expected,removed;q.write_bytes(out)
 return removed


def localize(m,r):
 for k,lst in m.b.items():
  a=np.array(lst);a[:,[0,2]]=a[:,[0,2]]@r;a[:,[3,5]]=a[:,[3,5]]@r;m.b[k]=a.tolist()
 return m


def chalet(polys):
 ctr=center(CH);u=union_all(polys);o,r=orient(Polygon(np.asarray(u.convex_hull.exterior.coords)+ctr));m,c=Mesh(),Mesh()
 qs=[Polygon((np.asarray(q.exterior.coords)+ctr-o)@r.T) for q in polys];g=union_all(qs);x0,z0,x1,z1=g.bounds
 a,b,d,e=qs[3].bounds;h=97.32
 block(m,'m4_wall',g,89.2,h);block(m,'m4_base',g.buffer(.014,join_style=2),89.2,92.65);block(c,'physics',g,89.2,h)
 # Low hipped wings tuck under the main slate roof without masking the facade.
 eave=h+.044
 block(m,'m4_cap',box(a-.20,b-.20,d+.20,e+.20),h-.09,eave+.012)
 roof(m,c,a-.20,b-.20,d+.20,e+.20,eave,100.51,'m4_roof',hip=True)
 for q in [qs[0],qs[5]]:
  l,k,u,v=q.bounds
  block(m,'m4_cap',box(l-.225,k-.255,u+.235,v+.255),h-.08,eave+.011)
  roof(m,c,l-.23,k-.26,u+.24,v+.26,eave,98.32,'m4_roof',hip=True)
 for H in g.geoms if g.geom_type=='MultiPolygon' else [g]:
  coords=list(H.exterior.coords)
  for a0,b0 in zip(coords,coords[1:]):
   a0,b0=np.array(a0),np.array(b0);d=b0-a0;L=np.linalg.norm(d)
   if L<2.4:continue
   k=d/L;n=np.array([k[1],-k[0]])*(1 if H.exterior.is_ccw else -1);off=n*.022
   for f in (.30,.70) if L>5.2 else (.5,):
    p=a0+d*f+off;w=k*min(.56,L*.16)
    framed(m,p-w,p+w,n,94.94,96.49,2);framed(m,p-w,p+w,n,92.81,94.13,2)
 block(m,'m4_cap',box(-.48,-.85,.05,-.21),99.7,101.13)
 return o,localize(m,r),localize(c,r)


def write_assets(name,zone,records,refs):
 asset='assets/biblioteca/local/'+zone+'/modelos';dest=ROOT/asset;dest.mkdir(parents=True,exist_ok=True)
 idx=ROOT/'assets/biblioteca/catalogo/indice.json';j=read(idx);items=[]
 for slug,(o,m,c),ref in zip([name+('_'+str(i+1) if len(records)>1 else '') for i in range(len(records))],records,refs):
  textures=base_textures();textures['lm_slate']=textures['lm_tile'].convert('L').convert('RGB')
  for n,mesh,tex in ((slug,m,textures),(slug+'_col',c,{})):
   glb(dest/(n+'.glb'),mesh,tex,n);j['recursos']['modelos'][n]=asset+'/'+n+'.glb'
  items.append(dict(id=slug,asset_id=slug,pos_xz=o.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=slug+'_col',collision_layer=4,ref_catastro=ref))
 save(idx,j,1);d=ROOT/'assets/mapa/zonas'/zone;d.mkdir(parents=True,exist_ok=True)
 save(d/'zona.json',dict(id=zone,nombre=name,activa=True,version=1));save(d/'objetos.json',dict(items=items))
 idx=ROOT/'assets/mapa/indice_zonas.json';j=read(idx)
 if zone not in j['zonas']:j['zonas'].append(zone);save(idx,j)


def main():
 row=next(i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro']==REF)
 parts=[Polygon(p['outer_ring_local']) for p in row['parts'] if int(p['part_id'].split('part')[-1]) in {1,2,3,4,5,8}]
 print('trim',trim(parts,85,106,[0,0,74,0,0,0,0,0,0,74,0,25]));write_assets(NAME,ZONE,[chalet(parts)],[REF])

if __name__=='__main__':main()
