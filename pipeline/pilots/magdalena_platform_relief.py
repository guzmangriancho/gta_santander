"""Low solid ledges in broad bare-rock platforms, with the 5 m grid intact."""
import json
import struct
import subprocess

import numpy as np
from scipy.ndimage import minimum_filter
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import Point

from magdalena_cliffs import GUIDE
from magdalena_rock_toe import exposed_sections
from magdalena_shore import COVE, PROTECT, ROCK
from matalenas_continuity import smooth
from rocas_magdalena import clearance_features
from rocas_piquio import ROOT
from sardinero_shore import CHUNKS

BASE='02c926fef25c4128d9bd4641ebfd6a4202bb8db1'


def main():
    x0,z0=1808,-1560
    x,z=np.meshgrid(np.arange(x0,3309,5),np.arange(z0,441,5))
    old=np.full(x.shape,np.nan,np.float32); tiles={}
    for cx in range(33,36):
        for cy in range(11,15):
            f=CHUNKS/f'c_{cx}_{cy}'/'terrain_mesh.bin'
            if not f.exists(): continue
            b=subprocess.check_output(['git','show',f'{BASE}:{f.relative_to(ROOT)}'],cwd=ROOT)
            assert struct.unpack_from('<4sIII',b)==(b'GTAT',1,101,101)
            p,n=np.frombuffer(b,'<f4',101*101*6,16).reshape(2,101,101,3).copy()
            i=(1308+500*(cx-32)-x0)//5; j=(-2560+500*(16-cy)-z0)//5
            sl=(slice(j,j+101),slice(i,i+101)); h=old[sl]
            assert np.all(np.isnan(h)|(h==p[:,:,1])); h[:]=p[:,:,1]
            tiles[cx,cy]=f,b[:16],p,n,sl
    h=np.nan_to_num(old,nan=-10.0); pts=points(x,z)
    pavement,props,buildings=clearance_features()
    keep=np.full(x.shape,np.inf)
    for obj in [pavement,buildings,COVE,PROTECT,*props]:
        if not obj.is_empty: keep=np.minimum(keep,distance(obj,pts))
    # Leave the existing collision shapes, their terrain anchors and the actual
    # wave contact fixed. The relief is for broad stretches without boulders.
    shelves=union_all([union_all(fp) for _,_,_,_,fp,_ in exposed_sections()])
    keep=np.minimum(keep,distance(shelves,pts)+4)
    drops=json.loads((ROOT/'assets/mapa/zonas/magdalena/derrumbe_piloto/objetos.json').read_text())['items']
    for item in drops:
        center=Point(*item['pos_xz']); size=29 if 'banco' in item['id'] else 6.5*max(item.get('scale',[1]) if isinstance(item.get('scale'),list) else [item.get('scale',1)])
        keep=np.minimum(keep,distance(center,pts)-size+10)
    dz,dx=np.gradient(h,5.,5.); grade=np.hypot(dx,dz)
    adj=minimum_filter(h,size=3,mode='constant',cval=-10.)
    inland=distance(ROCK.boundary,pts)
    env=contains_xy(ROCK,x,z)*smooth(5.,14.,inland)*smooth(10.,18.,keep)
    env*=smooth(1.25,3.1,adj)*smooth(2.8,4.3,h)*(1-smooth(13,20,h))*(1-smooth(.39,.68,grade))
    env*=1-smooth(35.,75.,distance(GUIDE,pts))
    # Axes follow the oblique bedding. Interference breaks up the ledges and
    # avoids regular rows of faceted bumps on the original 5 m triangulation.
    u=.82*x-.57*z; v=.57*x+.82*z
    fold=np.sin(.31*v+.11*u+1.05*np.sin(.10*u+.046*v))
    breaks=.61+.39*np.sin(.174*u-.079*v+.5*np.sin(v*.081))
    delta=env*(.53*np.tanh(2.0*fold)*breaks + .14*np.sin(.17*u+.24*v)*np.cos(.093*u-.18*v))
    delta[np.abs(delta)<.025]=0
    for cx,cy in tiles:
        w=delta[tiles[cx,cy][-1]]
        for adj_tile,edge in [((cx-1,cy),np.s_[:,0]),((cx+1,cy),np.s_[:,-1]),((cx,cy+1),np.s_[0,:]),((cx,cy-1),np.s_[-1,:])]:
            if adj_tile not in tiles: w[edge]=0
    new=(h+delta).astype('<f4'); m=delta!=0
    assert m.any() and keep[m].min()>10 and h[m].min()>2.8
    gz,gx=np.gradient(new,5.,5.); normals=np.stack((-gx,np.ones(h.shape),-gz),axis=-1)
    normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    rebuild=m.copy(); rebuild[1:]|=m[:-1]; rebuild[:-1]|=m[1:]; rebuild[:,1:]|=m[:,:-1]; rebuild[:,:-1]|=m[:,1:]
    for f,b,p,n,sl in tiles.values():
        if not rebuild[sl].any(): continue
        p[:,:,1]=new[sl]; n[rebuild[sl]]=normals[sl][rebuild[sl]]
        f.write_bytes(b+p.tobytes()+n.tobytes()); f.with_name('terrain_heightmap.bin').write_bytes(p[:,:,1].tobytes())
    for score in np.argsort(np.abs(delta).ravel())[-8:][::-1]:
        j,i=np.unravel_index(score,delta.shape); print('sample x,z,height,delta',x[j,i],z[j,i],h[j,i],round(delta[j,i],2))
    print('changed vertices:',int(m.sum()),'max delta:',round(np.max(np.abs(delta)),3),
          'guarded feature min:',round(keep[m].min(),2),'old height bounds:',h[m].min(),h[m].max())


if __name__=='__main__': main()
