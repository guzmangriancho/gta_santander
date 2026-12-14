"""Site-specific changes to native coastal terrain, for the 5 m mesh and collision."""
import argparse
import json
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image

from madero import ROOT, WORLD, signed
from playas_liencres import smooth, write_terrain


def baseline(base,p):
    return subprocess.check_output(['git','show',f'{base}:{p.relative_to(ROOT)}'],cwd=ROOT)


def terrain(base,origin,size,transform):
    index=json.loads((WORLD/'world_index.json').read_text())
    rows=[r for r in index['chunks'] if all(a+size+18>=c-250 and a-18<=c+250 for a,c in zip(origin,r['center_world_xz']))]
    lo=np.min([r['center_world_xz'] for r in rows],axis=0)-250
    hi=np.max([r['center_world_xz'] for r in rows],axis=0)+250
    X,Z=np.meshgrid(np.arange(lo[0],hi[0]+5,5),np.arange(lo[1],hi[1]+5,5));H=np.full(X.shape,np.nan,dtype='<f4');tiles=[]
    for row in rows:
        p=WORLD/row['dir']/'terrain_mesh.bin';raw=baseline(base,p)
        assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        a=np.frombuffer(raw,'<f4',offset=16).reshape(2,101,101,3).copy();x,z=(np.asarray(row['center_world_xz'])-250-lo).astype(int)//5
        sl=np.s_[z:z+101,x:x+101];shared=np.isfinite(H[sl]);assert np.allclose(a[0,:,:,1][shared],H[sl][shared],atol=.001)
        H[sl]=a[0,:,:,1];tiles.append((p,raw[:16],sl,a))
    new=transform(X,Z,H.copy())
    change=np.isfinite(H)&(abs(new-H)>.009);new[~change]=H[~change]
    assert change.any() and not np.any(change[[0,-1]]) and not np.any(change[:,[0,-1]])
    write_terrain(tiles,H,new)
    print('Native terrain nodes adjusted:',change.sum())


def restore_outcrop(X,Z,H,sd,fade=1.):
    """Restore exposed rock only where a traced ortho polygon agrees with MDT05."""
    keep=(sd>-8.)&np.isfinite(H); idx=np.where(keep)
    with rasterio.open(ROOT/'datos_reales/comun/mdt05_continuo.tif') as dtm:
        dtm_heights=np.array([r[0] for r in dtm.sample(zip(435192.+X[idx],4812440.-Z[idx]))])
    toe=np.where(dtm_heights>0,dtm_heights,-.3+sd[idx]*.33)
    H[idx]+=np.maximum(0.,toe-H[idx])*(fade if np.isscalar(fade) else fade[idx])


def canopy(base,origin,size,polys):
    index=json.loads((WORLD/'world_index.json').read_text());removed=0
    for row in index['chunks']:
        cx,cz=row['center_world_xz']
        if not all(k+size>=c-250 and k<=c+250 for k,c in zip(origin,(cx,cz))):continue
        p=WORLD/row['dir']/'terrain_canopy.bin'
        if not p.is_file():continue
        raw=baseline(base,p);magic,n=struct.unpack_from('<4sI',raw);assert magic==b'GTAV'
        old=np.frombuffer(raw,'<f4',offset=8).reshape(n,6); u=(cx+old[:,0]-origin[0])*700/size;v=(cz+old[:,2]-origin[1])*700/size
        gone=np.maximum.reduce([signed(r,u,v) for r in polys])>0
        if gone.any():
            p.write_bytes(struct.pack('<4sI',magic,n-int(gone.sum()))+old[~gone].tobytes());removed+=int(gone.sum())
    print('Removed unsubstantiated canopy records:',removed)


def paint(base,origin,size,masks):
    """Add local sand/rock/foam to the existing shared atlas. Preserve untouched texels."""
    path=ROOT/'game/pilot_coastal_materials/costa-mapa'; origin_x,origin_z=origin
    for row in range(int((origin_z+4060-6)//500),int((origin_z+size+4066)//500)+1):
        for col in range(int((origin_x+14692-6)//500),int((origin_x+size+14698)//500)+1):
            x=-14692+col*500+np.arange(512)-5.5;z=-4060+row*500+np.arange(512)-5.5
            u,v=np.meshgrid((x-origin_x)*700/size,(z-origin_z)*700/size)
            rock,sand,foam=masks(u,v)
            changed=np.maximum.reduce([rock,sand,foam])>.002
            if not changed.any(): continue
            file=path/f'{col:02d}_{row:02d}.png'
            if file.is_file():
                from io import BytesIO
                old=np.array(Image.open(BytesIO(baseline(base,file))).convert('RGBA'))
            else:
                old=np.zeros((512,512,4),dtype='uint8')
            add=np.rint(np.stack([rock,foam,sand],axis=-1)*255).astype('uint8')
            old[:,:,1:]=np.maximum(old[:,:,1:],add)
            Image.fromarray(old).save(file,optimize=True)


def cerrias(base):
    o=(-11302.,-1300.); w=785.
    uv=lambda rings:[(u*740/785,(v*740+31500)/785) for u,v in rings]
    west=uv([(93,2),(104,-8),(123,-12),(134,-3),(137,15),(131,27),(112,33),(98,25)])
    east=uv([(164,76),(176,69),(189,71),(199,79),(202,92),(194,103),(180,110),(172,99)])
    def changes(x,z,h):
        u=(x-o[0])*700/w;v=(z-o[1])*700/w
        restore_outcrop(x,z,h,np.maximum(signed(west,u,v),signed(east,u,v)))
        return h
    terrain(base,o,w,changes)
    def masks(u,v):
        sd=np.maximum(signed(west,u,v),signed(east,u,v))
        return smooth(-6,5,sd),np.zeros_like(u),smooth(-10,-4,sd)*(1-smooth(1,5,sd))*.66
    paint(base,o,w,masks)
    canopy(base,o,w,[uv([(334,240),(366,234),(377,254),(371,282),(341,285),(328,265)])])


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('site',choices=['cerrias']);p.add_argument('--base',required=True);a=p.parse_args()
    globals()[a.site](a.base)
