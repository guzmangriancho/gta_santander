"""Local sand/water transition without moving the paths, stairs or sea plane."""
import io
import json
import struct
import subprocess

import numpy as np
from PIL import Image
from scipy.interpolate import PchipInterpolator
from scipy.ndimage import gaussian_filter, label
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import LineString, Polygon

from matalenas_continuity import CHUNKS, MATERIALS, ROOT, paving, smooth

BASE = 'b56e43d195d8a8de502fc84b23b9400ef82646c7'
# Low-water profile in the *game*, simplified from its existing zero contour.
# PNOA supports the shape and the sand/rock classification, not the water level.
BEACH = [(760,293),(745,311),(731,327),(724,347),(709,362),(696,377),
         (682,391),(668,404),(649,418),(630,431),(614,445),(605,464),
         (592,480),(574,499),(563,517),(548,532),(534,547),(530,568),
         (536,585),(546,604),(555,625),(566,646),(577,656),(597,647),
         (620,640),(645,632),(669,619),(695,604),(720,595),(736,590),
         (755,596),(775,594),(796,587),(812,583)]
SOUTH_COVE = [(852,875),(831,869),(810,861),(784,855),(770,858),
              (770,878),(774,893),(782,910),(773,930),(750,954),(721,979),
              (695,1002),(670,1023),(644,1046)]
DRY = Polygon([(505,470),(574,427),(615,450),(639,507),(672,552),(708,587),
               (739,585),(709,618),(653,640),(602,665),(530,693),(478,677),
               (462,639),(470,587),(488,535)]).buffer(0)
SOUTH_SAND = Polygon([(729,821),(767,824),(792,833),(807,849),(811,873),
                     (802,886),(790,909),(777,912),(766,899),(759,876),
                     (748,857)]).buffer(0)
# Keep the tree-lined path and main cove landscape out of the geomorph pass.
UPPER_PROTECT = Polygon([(487,556),(493,560),(519,607),(525,639),(527,671),
                        (524,691),(465,693),(449,650),(450,600),(460,581)])


def prior(path):
    return subprocess.check_output(['git','show',f'{BASE}:{path.relative_to(ROOT)}'],cwd=ROOT)


def update_terrain():
    x,y=np.meshgrid(245+5*np.arange(301),-300+5*np.arange(301))
    old=np.full(x.shape,np.nan,np.float32)
    tiles=[]
    for cy in (16,17,18):
        for cx in (31,32,33):
            p=CHUNKS/f'c_{cx}_{cy}'/'terrain_mesh.bin'
            if not p.exists(): continue
            b=prior(p)
            assert struct.unpack_from('<4sIII',b)==(b'GTAT',1,101,101)
            v,n=np.frombuffer(b,'<f4',101*101*6,16).reshape(2,101,101,3).copy()
            sl=(slice((18-cy)*100,(18-cy)*100+101),slice((cx-31)*100,(cx-31)*100+101))
            assert np.all(np.isnan(old[sl])|(old[sl]==v[:,:,1]));old[sl]=v[:,:,1]
            tiles.append((p,b[:16],v,n,sl))
    avail=np.isfinite(old);old[~avail]=-9
    pp=points(x,y); street=paving(31,16,33,18);clear=distance(street,pp)
    c=distance(UPPER_PROTECT,pp); protected=(clear<=8)|(c<=8)|(~avail)
    near=gaussian_filter(old,1.15,mode='nearest')
    z=old.astype(float)
    for chain,shore_sign,y0,y1 in [(BEACH,-1,300,665),(SOUTH_COVE,-1,846,1045)]:
        vxy=np.array(chain,dtype=float)
        station=np.r_[0,np.cumsum(np.linalg.norm(np.diff(vxy,axis=0),axis=1))]
        chain=PchipInterpolator(station,vxy,axis=0)(np.linspace(0,station[-1],int(station[-1]/2)+1))
        line=LineString(chain)
        d=distance(line,pp)
        # Select the land side of each oriented trace by nearest segment. A
        # constant low gradient through y=0 removes the hard ± grid classification.
        sign=np.ones_like(x); best=np.full(x.shape,np.inf)
        for a,b in zip(chain,chain[1:]):
            dx,dy=b[0]-a[0],b[1]-a[1];u=x-a[0];v=y-a[1]
            f=np.clip((u*dx+v*dy)/(dx*dx+dy*dy),0,1)
            dd=(u-f*dx)**2+(v-f*dy)**2;m=dd<best;best[m]=dd[m]
            sign[m]=np.where((u*dy-v*dx)[m]*shore_sign>0,1.,-1.)
        w=(1-smooth(11,27,d))*smooth(y0,y0+20,y)*(1-smooth(y1-14,y1+6,y))
        w*=smooth(8,16,clear)*smooth(8,14,c)*(1-smooth(2.30,4.50,np.abs(old)))
        target=np.clip(sign*d*.17,-2.0,2.0)
        fallback=.60*old+.40*near
        target=np.where(d<=12,target,target*(1-smooth(12,26,d))+fallback*smooth(12,26,d))
        z+=np.clip((target-old)*w,-2.65,2.65)
    # Cull only isolated tiny pockets in the reference-checked immediate shore,
    # leaving the exposed platforms and paths.
    structure=np.array([[1,1,0],[1,1,1],[0,1,1]])
    for dry in (True,False):
        groups,nums=label((z>0)==dry,structure=structure)
        sizes=np.bincount(groups.ravel(),minlength=nums+1)
        for k in np.flatnonzero((sizes>=1)&(sizes<=4)):
            if k==0:continue
            m=groups==k
            if np.any(protected[m]) or np.any(np.abs(old[m])>2.5):continue
            xx,yy=x[m].mean(),y[m].mean()
            if dry and ((520<xx<750 and 370<yy<652) or (705<xx<830 and 885<yy<1040)):
                z[m]=-.18
            elif not dry and (1216<xx<1234 and 642<yy<659):
                z[m]=.17
    z[protected]=old[protected]
    z[np.abs(z-old)<.025]=old[np.abs(z-old)<.025]
    z=z.astype('<f4'); m=(z!=old)
    assert m.any() and np.all(clear[m]>8) and not np.any(m&protected)
    assert np.all(np.isfinite(z[avail]))
    assert np.max(np.abs(z-old))<=2.651
    dz,dx=np.gradient(z,5.,5.); nn=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
    nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
    nmask=m.copy();nmask[1:]|=m[:-1];nmask[:-1]|=m[1:];nmask[:,1:]|=m[:,:-1];nmask[:,:-1]|=m[:,1:]
    for p,h,v,n,sl in tiles:
        if not nmask[sl].any(): continue
        v[:,:,1]=z[sl]; n[nmask[sl]]=nn[sl][nmask[sl]]
        p.write_bytes(h+v.tobytes()+n.tobytes())
        p.with_name('terrain_heightmap.bin').write_bytes(v[:,:,1].tobytes())
        print(f'{p.parent.name}: {m[sl].sum()} vertices, {((old[sl]>0)!=(z[sl]>0)).sum()} wet/dry')
    print(f'{m.sum()} vertices; max {np.max(np.abs(z-old)):.2f} m; path clearance {clear[m].min():.2f} m')
    return old,z


def interpolate(z,x,y):
    u=(x-245)/5;v=(y+300)/5;i=u.astype(int);j=v.astype(int);u-=i;v-=j
    a,b,c,d=z[j,i],z[j,i+1],z[j+1,i],z[j+1,i+1]
    return a+np.where(u>=v,u*(b-a)+v*(d-b),v*(c-a)+u*(d-c))


def fit_visual_sand(old,z):
    # Keep the glTF and embedded textures otherwise unchanged. Edit only the
    # render-only sand primitive positions and normals, never the collision GLB.
    p=ROOT/'assets/biblioteca/local/sardinero/playa_matalenas/modelos/concha_matalenas.glb'
    b=prior(p); n=struct.unpack_from('<I',b,12)[0]
    meta=json.loads(b[20:20+n]); raw=bytearray(b[28+n:]); assert b[24+n:28+n]==b'BIN\x00'
    pri=next(q for q in meta['meshes'][0]['primitives'] if meta['materials'][q['material']]['name']=='mat_sand')
    def array(key, comp, count):
        acc=meta['accessors'][key]; view=meta['bufferViews'][acc['bufferView']]
        assert 'byteStride' not in view
        return np.frombuffer(raw,comp,acc['count']*count,view.get('byteOffset',0)+acc.get('byteOffset',0)).reshape(-1,count),acc
    v,access=array(pri['attributes']['POSITION'],'<f4',3)
    normals,_=array(pri['attributes']['NORMAL'],'<f4',3)
    ia=meta['accessors'][pri['indices']]; ii,_=array(pri['indices'],{5123:'<u2',5125:'<u4'}[ia['componentType']],1)
    sx=v[:,0].astype(float)+495; sy=v[:,2].astype(float)+690
    before=interpolate(old,sx,sy); after=interpolate(z,sx,sy)
    # All other dry terrain and upper Matalenas model vertices are retained.
    changed=np.abs(after-before)>1.e-5; assert changed.any()
    v[changed,1]=after[changed]+.025
    tri=ii.reshape(-1,3); a,bv,c=v[tri].transpose((1,0,2))
    newn=np.cross(bv-a,c-a); newn*=np.where(newn[:,1]<0,-1,1)[:,None]
    areas=np.zeros_like(v)
    for j in range(3):np.add.at(areas,tri[:,j],newn)
    mask=np.zeros(len(v),bool);mask[tri[changed[tri].any(axis=1)].ravel()]=True
    scale=np.linalg.norm(areas,axis=1);mask&=scale>1.e-9
    normals[mask]=areas[mask]/scale[mask,None]
    access['min']=v.min(axis=0).tolist(); access['max']=v.max(axis=0).tolist()
    assert np.max(np.abs(v[changed,1]-after[changed]-.025))<1.e-5
    j=json.dumps(meta,ensure_ascii=False,separators=(',',':')).encode();j+=b' '*((-len(j))%4)
    p.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(j)+len(raw))+struct.pack('<I4s',len(j),b'JSON')+j+struct.pack('<I4s',len(raw),b'BIN\0')+raw)
    print(f'{changed.sum()} adjusted sand-only render vertices')


def retouch_mask():
    f=MATERIALS/'atlas-mat-coast.png'; a=np.array(Image.open(io.BytesIO(prior(f))).convert('RGB'))
    h,w=a.shape[:2]; X,Y=np.meshgrid(np.arange(w)+.5,np.arange(h)+.5); zone=(X>425)&(X<815)&(Y>130)&(Y<940)
    x,y=X[zone],Y[zone]; p=points(x,y)
    # Low lobe and streak visible in oblique view, omit the green hilltop.
    shelf=Polygon([(659,246),(679,224),(709,187),(733,156),(725,187),
       (706,204),(692,227),(677,255),(667,275),(666,296),(684,313),(689,334),
       (671,344),(651,322),(635,300),(622,281),(632,257),(642,244)])
    # Cosmetic feather from the ortho, independent of physics.
    sand=union_all([DRY,SOUTH_SAND]); sd=np.where(contains_xy(sand,x,y),1.,-1.)*distance(sand.boundary,p)
    rd=np.where(contains_xy(shelf,x,y),1.,-1.)*distance(shelf.boundary,p)
    r=smooth(-2.0,6.5,rd); s=smooth(-3,5,sd)*(1-r)
    sub=a[zone];sub[:,0]=np.maximum(np.rint(sub[:,0]*(1-r)).astype('u1'),np.rint(s*.92*255).astype('u1'))
    sub[:,1]=np.maximum(np.rint(sub[:,1]*(1-.86*s)).astype('u1'),np.rint(255*r).astype('u1'))
    sub[:,2]=np.rint(sub[:,2]*(1-np.maximum(r,s))).astype('u1'); a[zone]=sub
    Image.fromarray(a).save(f,optimize=True)


if __name__=='__main__':
    fit_visual_sand(*update_terrain())
    retouch_mask()
