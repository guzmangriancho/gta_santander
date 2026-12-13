"""Bake a local offshore distance atlas, including the visible rock shelves."""
import json

import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from shapely import distance, points, union_all

from magdalena_cliffs import GUIDE, WEST_TOE
from magdalena_rock_toe import exposed_sections
from magdalena_shore import ATLAS, COVE, MATERIALS
from rocas_magdalena import tile_heights
from rocas_piquio import ROOT

STEP=.5


def surface(xx,zz):
    """Evaluate the exact diagonal-split terrain triangles on the atlas grid."""
    out=np.full((len(zz),len(xx)),np.nan)
    cx=((xx-1308)//500+32).astype(int)
    cy=(16-(zz+2560)//500).astype(int)
    for i in np.unique(cx):
        cols=np.flatnonzero(cx==i)
        a=(xx[cols]-1308-500*(i-32))/5
        ai=a.astype(int); u=a-ai
        for j in np.unique(cy):
            rows=np.flatnonzero(cy==j)
            h=tile_heights(i,j)
            if h is None: continue
            b=(zz[rows]+2560-500*(16-j))/5
            bi=b.astype(int); v=b-bi
            ai2,bi2=np.meshgrid(ai,bi); uu,vv=np.meshgrid(u,v)
            q,r,s,t=(h[bi2+dz,ai2+dx] for dx,dz in ((0,0),(1,0),(0,1),(1,1)))
            out[np.ix_(rows,cols)]=q+np.where(uu>=vv,uu*(r-q)+vv*(t-r),vv*(s-q)+uu*(t-s))
    return out


def add_shelves(h,xx,zz,sea):
    for _,_,origin,geom,_,_ in exposed_sections():
        faces=np.concatenate(list(geom.values()))+origin
        for face in faces:
            if face[:,1].max()<sea: continue
            a,b,c=face
            ix=np.searchsorted(xx,[face[:,0].min(),face[:,0].max()],side='left')
            iz=np.searchsorted(zz,[face[:,2].min(),face[:,2].max()],side='left')
            cell=h[iz[0]:iz[1],ix[0]:ix[1]]
            if not cell.size: continue
            x,z=np.meshgrid(xx[ix[0]:ix[1]]-a[0],zz[iz[0]:iz[1]]-a[2]); b=b-a; c=c-a
            det=b[0]*c[2]-b[2]*c[0]
            if abs(det)<1e-8: continue
            u=(x*c[2]-z*c[0])/det; v=(z*b[0]-x*b[2])/det
            depth=a[1]+u*b[1]+v*c[1]
            inside=(u>=0)&(v>=0)&(u+v<=1)
            cell[inside]=np.maximum(cell[inside],depth[inside])


def main():
    sea=json.loads((ROOT/'data/processed/world/world_index.json').read_text())['sea_level_m']
    x0,z0,x1,z1=ATLAS
    xx=np.arange(x0+STEP/2,x1,STEP); zz=np.arange(z0+STEP/2,z1,STEP)
    h=surface(xx,zz); add_shelves(h,xx,zz,sea)
    wet=h<sea
    d=distance_transform_edt(wet)*STEP
    sel=wet&(d<=9)
    iz,ix=np.where(sel)
    p=points(xx[ix],zz[iz]); coast=distance(union_all([GUIDE,WEST_TOE]),p)
    sand=distance(COVE,p)
    # Scope only the photographed rocky coast; falloff outside the traced rim.
    mask=np.clip((29-coast)/10,0,1)*np.clip((sand-5)/10,0,1)
    # R is the distance in metres divided by 10. G is the rock shore mask.
    atlas=np.zeros((*h.shape,3),np.uint8)
    atlas[:,:,0]=np.minimum(255,np.rint(d*25.5)).astype(np.uint8)
    atlas[iz,ix,1]=np.rint(mask*255).astype(np.uint8)
    assert (atlas[:,:,1]>0).sum()>5000
    Image.fromarray(atlas).save(MATERIALS/'atlas-mag-foam.png',optimize=True)
    print('foam cells:',(atlas[:,:,1]>0).sum(),'resolution:',STEP,'m')


if __name__=='__main__': main()
