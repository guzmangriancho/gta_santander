"""Smooth the existing zero-height line, using PNOA for surface classes only."""
import struct
import subprocess

import contourpy
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d, label
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import LineString, Point, Polygon, box

from matalenas_continuity import ROOT, CHUNKS, MATERIALS, paving, smooth

BASE = '7866f490d4390e13fff5fc1aab6345bac2217284'
# Coordinates in the game's world plane; PNOA bbox is EPSG:25830.
ATLAS = (928, -2175, 2000, -865)
TREAT = Polygon([(1030,-2175),(1260,-2165),(1510,-1700),(1785,-1340),(1968,-1098),
    (2085,-1060),(2085,-955),(1990,-895),(1830,-935),(1800,-1005),(1570,-1090),
    (1335,-1310),(1175,-1445),(985,-1875),(995,-2000)])
PIQUIO = Polygon([(1337,-1348),(1390,-1323),(1464,-1349),(1468,-1310),(1434,-1250),(1370,-1267)])
SAND = [Polygon(q).buffer(0) for q in (
    [(1202,-2089),(1240,-2120),(1305,-2110),(1340,-2080),(1347,-1950),(1410,-1800),
     (1510,-1610),(1620,-1470),(1650,-1350),(1480,-1351),(1445,-1343),(1378,-1338),
     (1335,-1355),(1299,-1400),(1260,-1456),(1220,-1478),(1180,-1500),(1141,-1510),
     (1117,-1550),(1097,-1600),(1080,-1640),(1071,-1705),(1047,-1770),(1023,-1820),
     (1010,-1880),(1008,-1930),(1018,-1980),(1046,-2018),(1092,-2044),(1117,-2095),
     (1150,-2110)],
    [(1461,-1340),(1570,-1321),(1740,-1230),(1906,-1150),(1930,-1080),(1884,-1067),
     (1852,-1040),(1811,-1043),(1770,-1057),(1727,-1069),(1694,-1090),(1664,-1113),
     (1627,-1143),(1601,-1161),(1568,-1196),(1540,-1225),(1512,-1244),(1476,-1253),(1456,-1277)],
)]
ROCK = Polygon([(1398,-1346),(1449,-1358),(1466,-1360),(1481,-1345),(1474,-1313),
    (1459,-1295),(1452,-1273),(1438,-1266),(1430,-1288),(1436,-1314),(1442,-1331)]).buffer(0)


def previous(path):
    return subprocess.check_output(['git','show',f'{BASE}:{path.relative_to(ROOT)}'],cwd=ROOT)


def patch_terrain(bounds, chunks, region, keep, base=previous, *, cliff_rim=False, wet_toe=False):
    x0,z0,x1,z1=bounds; gx0,gy0,gx1,gy1=chunks
    xx,zz=np.meshgrid(np.arange(x0,x1+1.,5),np.arange(z0,z1+1.,5))
    old=np.full(xx.shape,np.nan,np.float32); tiles={}
    for cy in range(gy0,gy1+1):
        for cx in range(gx0,gx1+1):
            f=CHUNKS/f'c_{cx}_{cy}'/'terrain_mesh.bin'
            if not f.exists():continue
            b=base(f); assert struct.unpack_from('<4sIII',b)==(b'GTAT',1,101,101)
            v,n=np.frombuffer(b,'<f4',101*101*6,16).reshape(2,101,101,3).copy()
            sx=1308+500*(cx-32); sz=-2560+500*(16-cy)
            j,i=(sz-z0)//5,(sx-x0)//5; sl=(slice(j,j+101),slice(i,i+101)); node=old[sl]
            assert np.all(np.isnan(node)|np.isclose(node,v[:,:,1],atol=1e-6)); node[:]=v[:,:,1]
            assert np.array_equal(xx[sl],v[:,:,0]+sx+250) and np.array_equal(zz[sl],v[:,:,2]+sz+250)
            tiles[cx,cy]=f,b[:16],v,n,sl
    valid=np.isfinite(old); old[~valid]=-6
    b=region.bounds; ref=region.buffer(50).bounds
    # Extract the exact crossing on the 5 m triangles (1 m sampling), then
    # damp short-period turns along the contour rather than shifting to PNOA foam.
    u,v=np.meshgrid(np.arange(max(x0,b[0]-40),min(x1-1,b[2]+41)),np.arange(max(z0,b[1]-40),min(z1-1,b[3]+41)))
    fx=(u-x0)/5; fz=(v-z0)/5; i=fx.astype(int); j=fz.astype(int); fx-=i;fz-=j
    a,b1,c,d=old[j,i],old[j,i+1],old[j+1,i],old[j+1,i+1]
    fine=a+np.where(fx>=fz,fx*(b1-a)+fz*(d-b1),fz*(c-a)+fx*(d-c))
    contours=contourpy.contour_generator(x=u,y=v,z=fine).lines(0)
    pts=points(xx,zz); signed=np.full(xx.shape,np.inf)
    close=np.full(xx.shape,np.inf); exact=np.full(xx.shape,np.inf)
    for line in contours:
        if len(line)<34:continue
        path=LineString(line)
        if not path.intersects(region):continue
        s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
        t=np.linspace(0,s[-1],int(s[-1])+1)
        uniform=np.stack([np.interp(t,s,line[:,a]) for a in (0,1)],axis=1)
        cl=np.linalg.norm(line[0]-line[-1])<.01
        simp=gaussian_filter1d(uniform,18. if cliff_rim else 13.,axis=0,mode='wrap' if cl else 'nearest')
        diff=simp-uniform; ratio=np.maximum(1,np.linalg.norm(diff,axis=1)/(8.0 if cliff_rim else 7.0))
        simp=uniform+diff/ratio[:,None]
        if cl:simp[-1]=simp[0]
        band=(xx>=line[:,0].min()-34)&(xx<=line[:,0].max()+34)&(zz>=line[:,1].min()-34)&(zz<=line[:,1].max()+34)
        p=pts[band]; dl=distance(LineString(simp),p)
        sign=np.ones_like(dl); best=np.full(dl.shape,np.inf); xp=xx[band]; zp=zz[band]
        for a,q in zip(simp[::3],np.r_[simp[3::3],simp[-1:]],strict=False):
            dx,dz=q-a; L=dx*dx+dz*dz
            if L<1e-9:continue
            rx=xp-a[0]; rz=zp-a[1]; tt=np.clip((rx*dx+rz*dz)/L,0,1)
            ds=(rx-dx*tt)**2+(rz-dz*tt)**2; m=ds<best
            best[m]=ds[m]; sign[m]=np.where((dx*rz-dz*rx)[m]>=0,1.,-1.)
        orig=distance(path,p); near=orig<exact[band]; dest=exact[band]; dest[near]=orig[near];exact[band]=dest
        # contourpy orients each contour with higher ground on its left.
        for out,values in ((close,dl),(signed,dl*sign)):
            dest=np.array(out[band]); dest[near]=values[near];out[band]=dest
    st=paving(gx0,gy0,gx1,gy1,(ref[0]-563,ref[1]+3260,ref[2]-563,ref[3]+3260))
    # paving coordinates use the original Mataleñas reference origin.
    street=distance(st,points(xx-563,zz+3260))
    retain=distance(keep,pts) if not keep.is_empty else np.full(xx.shape,100.)
    margin=distance(region.boundary,pts)
    wet=(1-smooth(9,24,exact))*(1-smooth(2.0,4.4,np.abs(old)))
    guard=smooth(8,17,street)*smooth(9,17,retain)*smooth(0,20,margin)*contains_xy(region,xx,zz)
    goal=np.clip(np.where(np.isfinite(signed),signed,0.)*.21,-2.5,2.5)
    # Keep the MDT05-derived higher backshore. Light profile smoothing only at
    # the low shore and extend the blend inland gently to avoid a new lip.
    profile=.33*(gaussian_filter(old,1.,mode='nearest')-old)*(1-smooth(12,31,exact))*(1-smooth(3.0,6.0,old))
    if cliff_rim:
        # Widen only the toe of the steep cliff. Keep the old heights on the
        # upper face and every vertex outside the protected, traced rim.
        wet=(1-smooth(7,22,exact))*(1-smooth(2.0,5.0,np.abs(old)))
        goal=np.clip(np.where(np.isfinite(signed),signed,0.)*.33,-3.,3.)
    if wet_toe:
        # Local NW follow-up: remove square steps at the waterline while
        # retaining all verts above the lower toe and all hardscape guards.
        wet=(1-smooth(7,16,exact))*(1-smooth(.48,1.65,old))*(1-smooth(1.5,3.1,-old))
        goal=np.clip(np.where(np.isfinite(signed),signed,0.)*.29,-2.8,2.8)
        delta=np.clip((goal-old)*wet*guard,-1.2,1.2)
    else:
        delta=np.clip(((goal-old)*wet+profile*(1-wet))*guard,-2.65,2.65)
    delta[np.abs(delta)<.025]=0;delta[~valid]=0
    # Preserve exterior tile edges where data for their neighbor is absent.
    for cx,cy in tiles:
        sl=tiles[cx,cy][-1]; window=delta[sl]
        for other,idx in [((cx-1,cy),(slice(None),0)),((cx+1,cy),(slice(None),-1)),((cx,cy+1),(0,slice(None))),((cx,cy-1),(-1,slice(None)))]:
            if other not in tiles:window[idx]=0
    z=(old+delta).astype('<f4'); m=z!=old
    assert m.any() and street[m].min()>8 and retain[m].min()>9
    dz,dx=np.gradient(z,5.,5.); normal=np.stack((-dx,np.ones(z.shape),-dz),axis=-1);normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    rebuild=m.copy();rebuild[1:]|=m[:-1];rebuild[:-1]|=m[1:];rebuild[:,1:]|=m[:,:-1];rebuild[:,:-1]|=m[:,1:]
    for (cx,cy),(f,h,p,n,sl) in tiles.items():
        if not rebuild[sl].any():continue
        p[:,:,1]=z[sl]; n[rebuild[sl]]=normal[sl][rebuild[sl]]
        f.write_bytes(h+p.tobytes()+n.tobytes());f.with_name('terrain_heightmap.bin').write_bytes(p[:,:,1].tobytes())
        print(f'c_{cx}_{cy}',int(m[sl].sum()))
    print(f'{m.sum()} vertices, {np.max(np.abs(delta)):.2f} m max, {street[m].min():.2f} m from paving, {retain[m].min():.2f} m from protected objects')


def land_heights(bounds):
    x0,z0,x1,z1=bounds
    cx0=int((x0-1308)//500+32); cx1=int((x1-1308-1)//500+32)
    cy0=int(16-(z1+2560-1)//500); cy1=int(16-(z0+2560)//500)
    cxs=list(range(cx0,cx1+1)); cys=list(range(cy1,cy0-1,-1))  # z ascending
    xs=np.concatenate([1308+500*(cx-32)+5*np.arange(101) for cx in cxs])
    zs=np.concatenate([-2560+500*(16-cy)+5*np.arange(101) for cy in cys])
    h=np.full((len(zs),len(xs)),-6.,np.float32)
    for iy,cy in enumerate(cys):
        for ix,cx in enumerate(cxs):
            f=CHUNKS/f'c_{cx}_{cy}'/'terrain_heightmap.bin'
            if f.exists():
                h[iy*101:iy*101+101,ix*101:ix*101+101]=np.frombuffer(f.read_bytes(),'<f4').reshape(101,101)
    return xs,zs,h


def write_mask(file, bounds, sand, rock, protect, clip_land=True):
    x0,z0,x1,z1=bounds; x,z=np.meshgrid(np.arange(x0+.5,x1,1),np.arange(z0+.5,z1,1));p=points(x,z)
    a=np.zeros((*x.shape,3),np.uint8)
    def weight(poly):
        return smooth(-6,14,np.where(contains_xy(poly,x,z),1.,-1.)*distance(poly.boundary,p))
    g=smooth(0,8,distance(protect,p)) if not protect.is_empty else 1
    r=weight(rock); s=weight(sand)
    if clip_land:
        xs,zs,h=land_heights(bounds)
        ii=np.clip(((x-xs[0])/5).round().astype(int),0,h.shape[1]-1); jj=np.clip(((z-zs[0])/5).round().astype(int),0,h.shape[0]-1)
        hh=h[jj,ii]; land=(hh>-0.35).astype(float)
        r=r*land*(hh<10); s=s*land*(hh<7)
    s=s*g*(1-np.clip(r,0,1))
    a[:,:,0]=np.rint(255*s).astype('u1');a[:,:,1]=np.rint(255*r).astype('u1')
    Image.fromarray(a).save(file,optimize=True)


if __name__=='__main__':
    patch_terrain((808,-2560,2308,-560),(31,13,33,16),TREAT,PIQUIO)
    write_mask(MATERIALS/'atlas-piq-shore.png',ATLAS,union_all(SAND),ROCK,PIQUIO,clip_land=False)
