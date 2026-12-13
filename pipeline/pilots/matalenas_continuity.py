"""Second local pilot: trace the exposed-rock edge on PNOA, keep elevations on MDT05.

The points are in the one-metre PNOA crop described in the pilot docs. They are
not a tide datum or bathymetry. Reproducible from the first local relief commit.
"""
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image
from scipy.ndimage import label, map_coordinates
from shapely import contains_xy, distance, points, union_all
from shapely.geometry import LineString, Polygon

from matalenas_coast import CHUNKS, E0, MATERIALS, N0, ROOT, smooth

BASE = '0d4f34ccd2777db50bc6acc6bd8691bb58c4d34f'
# Walk the edge north to south. Leave the central beach to its existing model.
NORTH_EDGE = [(752,65),(732,91),(712,113),(707,132),(722,144),(730,150),
 (730,165),(718,188),(703,202),(692,217),(683,231),(676,247),(673,260),
 (663,276),(648,280),(654,294),(667,303),(681,298),(702,290),(722,282),
 (748,276),(765,276),(775,282),(766,295),(754,307),(742,321),(726,336),
 (713,349),(705,361),(687,378),(669,391),(651,407),(633,421),(612,437),
 (596,451),(572,473)]
SOUTH_EDGE = [(653,625),(685,606),(718,590),(751,572),(740,590),(754,598),
 (782,592),(807,582),(827,587),(850,576),(875,569),(892,574),(923,565),
 (948,565),(960,568),(989,568),(1015,567),(1038,571),(1050,565),(1065,576),
 (1088,575),(1106,582),(1105,611),(1117,620),(1138,615),(1154,617),(1166,627),
 (1166,639),(1154,657),(1163,654),(1193,642),(1214,633),(1233,626),(1237,637),
 (1223,651),(1240,645),(1272,632),(1288,637),(1285,645),(1270,653),(1270,659),
 (1303,651),(1312,657),(1305,671),(1283,687),(1255,704),(1229,721),(1200,733),
 (1171,744),(1145,755),(1117,775),(1086,793),(1054,810),(1026,821),(999,835),
 (974,846),(952,854),(930,863),(904,871),(880,877),(856,882),(832,887),
 (820,885),(805,906),(795,922),(777,937),(753,952),(731,969),(700,982)]
# Rock to grass at the upper edge, independently traced from the image. No sand
# at the custom Mataleñas beach or the small Molinucos cove in this layer.
UPPER_SOUTH = [(706,639),(755,629),(795,621),(833,610),(870,608),(904,621),
 (946,621),(983,623),(1016,636),(1062,641),(1084,658),(1104,685),
 (1112,705),(1095,726),(1067,747),(1037,768),(1009,787),(976,807),
 (943,822),(905,836),(874,844),(845,849),(818,852),(795,845)]
# Entire area of the bespoke cove plus its adjacent modeled rock bands/plaza.
COVE = Polygon([(420,385),(533,389),(592,430),(600,466),(620,513),(652,549),
 (685,565),(709,569),(736,577),(723,601),(667,635),(594,665),(489,703),
 (452,681),(437,616),(442,566),(426,498)])
MOLINUCOS = Polygon([(738,824),(767,825),(805,835),(817,850),(826,871),(815,889),
 (795,913),(768,922),(741,904)])


def previous(path):
    return subprocess.check_output(['git','show',f'{BASE}:{path.relative_to(ROOT)}'],cwd=ROOT)


def rock_mask():
    # Copy the pre-existing colours; unpaint the dry-sand fallback only where
    # the ortho supports continuous rocky shelves. Avoid repainting the grass top.
    f = MATERIALS/'atlas-mat-coast.png'
    import io
    a = np.array(Image.open(io.BytesIO(previous(f))).convert('RGB'))
    rows, cols = a.shape[:2]
    xx, yy = np.meshgrid(np.arange(cols)+.5,np.arange(rows)+.5)
    m = (xx >= 490) & (yy >= 64) & (xx <= 1325) & (yy <= 990)
    x, y = xx[m], yy[m]
    pp = points(x,y)
    north_inner=[(586,415),(624,385),(648,352),(651,328),(650,309),(625,288),
                 (624,266),(634,235),(649,210),(665,194),(682,155),(683,135),
                 (694,103),(706,81)]
    north = Polygon(NORTH_EDGE + north_inner).buffer(0)
    south = Polygon(SOUTH_EDGE[:63]+list(reversed(UPPER_SOUTH))).buffer(0)
    # Outside the narrow sheltered cove use the directly visible carbonate band.
    lower = Polygon([(798,909),(790,929),(774,940),(752,956),(727,972),(706,984),
                     (676,998),(695,973),(718,961),(738,949),(760,931),(787,910)]).buffer(0)
    rock = union_all([north,south,lower])
    d = np.where(contains_xy(rock,x,y),1.,-1.)*distance(rock.boundary,pp)
    edge = np.minimum(y-66,981-y)
    protected = smooth(0,9,distance(COVE,pp))*smooth(0,6,distance(MOLINUCOS,pp))
    rr = smooth(-8,2,d)*smooth(0,18,edge)*protected
    values = a[m]
    values[:,1] = np.maximum(values[:,1],np.rint(rr*255).astype('u1'))
    for ch in (0,2):
        values[:,ch] = np.rint(values[:,ch]*(1-rr)).astype('u1')
    a[m] = values
    Image.fromarray(a).save(f,optimize=True)


def paving(gx0, gy0, gx1, gy1, bounds=(510,58,1360,1000)):
    polys=[]
    xmin,ymin,xmax,ymax=bounds
    for cy in range(gy0-1,gy1+2):
        for cx in range(gx0-1,gx1+2):
            folder=CHUNKS/f'c_{cx}_{cy}'
            off=np.array([245+(cx-31)*500,200-(cy-17)*500])+250
            for name in ('pedestrian_mesh.bin','roads_mesh.bin'):
                f=folder/name
                if not f.exists(): continue
                b=f.read_bytes()
                if name.startswith('pedestrian'):
                    magic,version,_,nv,ni=struct.unpack_from('<4sIIII',b)
                    assert magic == b'GTAP' and version>=2
                    v=np.frombuffer(b,'<f4',nv*3,20).reshape(-1,3)
                    ix=np.frombuffer(b,'<i4',ni,20+40*nv)
                    groups=[(v,ix)]
                else:
                    magic,version,ng=struct.unpack_from('<4sII',b)
                    assert magic == b'GTAR' and version==3
                    ptr=12;groups=[]
                    for _ in range(ng):
                        nv,ni=struct.unpack_from('<II',b,ptr);ptr+=8
                        if not nv or not ni: continue
                        v=np.frombuffer(b,'<f4',nv*3,ptr).reshape(-1,3)
                        ix=np.frombuffer(b,'<i4',ni,ptr+40*nv)
                        ptr+=40*nv+4*ni;groups.append((v,ix))
                    assert ptr==len(b)
                for v,ix in groups:
                    xy=v[:,[0,2]]+off
                    tri=xy[ix.reshape(-1,3)]
                    low=tri.min(axis=1);high=tri.max(axis=1)
                    near=(high[:,0]>=xmin-20)&(low[:,0]<=xmax+20)&(high[:,1]>=ymin-20)&(low[:,1]<=ymax+20)
                    polys.extend(q for t in tri[near] if (q:=Polygon(t)).area>1.e-6)
    return union_all(polys)


def terrain():
    # 3x3 lattice; absent offshore tiles may remain absent, and no change is
    # allowed near a tile edge where the neighboring tile is missing.
    x0,x1,y0,y1=31,33,16,18
    x,y=np.meshgrid(245+5*np.arange(301),-300+5*np.arange(301))
    old=np.full(x.shape,np.nan,np.float32); chunks={}
    for cy in range(y0,y1+1):
        for cx in range(x0,x1+1):
            f=CHUNKS/f'c_{cx}_{cy}'/'terrain_mesh.bin'
            if not f.exists(): continue
            b=previous(f)
            assert struct.unpack_from('<4sIII',b)==(b'GTAT',1,101,101)
            a=np.frombuffer(b,'<f4',101*101*3,16).reshape(101,101,3).copy()
            n=np.frombuffer(b,'<f4',101*101*3,16+101*101*12).reshape(101,101,3).copy()
            sl=(slice((y1-cy)*100,(y1-cy)*100+101),slice((cx-x0)*100,(cx-x0)*100+101))
            assert np.array_equal(x[sl],a[:,:,0]+245+500*(cx-31)+250)
            assert np.array_equal(y[sl],a[:,:,2]+200-500*(cy-17)+250)
            dest=old[sl]; assert np.all((dest==a[:,:,1])|~np.isfinite(dest)); dest[:]=a[:,:,1]
            chunks[cx,cy]=f,b[:16],a,n,sl
    avail=np.isfinite(old); old[~avail]=-20.
    p=points(x,y)
    outline=Polygon(NORTH_EDGE+SOUTH_EDGE+[(675,1030),(500,1040),(460,812),(455,595),
                                           (475,416),(501,222),(558,67),(675,32)])
    assert outline.is_valid
    zn = distance(LineString(NORTH_EDGE),p); zs = distance(LineString(SOUTH_EDGE),p)
    d=np.minimum(zn,zs)
    signed=np.where(contains_xy(outline,x,y),d,-d)
    with rasterio.open(ROOT/'datos_reales/comun/mdt05_continuo.tif') as ds:
        assert ds.crs.to_epsg()==25830
        window=rasterio.windows.from_bounds(435985,4814670,437180,4815725,ds.transform).round_offsets().round_lengths()
        src=ds.read(1,window=window).astype(float)
        xx,yy=~ds.window_transform(window)*(x+E0,N0-y)
        mdt=map_coordinates(src,[yy-.5,xx-.5],order=1,mode='constant',cval=np.nan)
    street=paving(x0,y0,x1,y1)
    street_d=distance(street,p)
    # Reuse the first pass in its tested core and feather in the new trace either side.
    first=smooth(248,276,y)*(1-smooth(352,385,y))*smooth(627,654,x)*(1-smooth(775,807,x))
    w=smooth(75,116,y)*(1-smooth(933,974,y))*(1-smooth(24,48,d))*(1-.88*first)
    w*=smooth(8,17,street_d)*smooth(8,21,distance(COVE,p))*smooth(8,22,distance(MOLINUCOS,p))*avail
    w[:,[0,1,-2,-1]]=0; w[[0,1,-2,-1],:]=0
    # Interpolate one continuous zero crossing through the old hard wet/dry edge;
    # only pull the cliff face towards measured land elevations where they exist.
    target=old.copy()
    edge=(d<20)&(np.abs(old)<6)&(w>0)
    blend=(1-smooth(8,20,d))*(1-smooth(3.5,6,np.abs(old)))
    shelf=np.clip(signed*.28,-2.7,2.7)
    target[edge]=old[edge]+(shelf[edge]-old[edge])*blend[edge]
    core=(signed>=6)&(signed<46)&(mdt>=2.5)&(w>0)
    measured=old+np.clip(mdt-old,-3.,3.)
    alpha=smooth(6,16,signed)*(1-smooth(30,46,signed))*.65
    target[core]+=(measured[core]-target[core])*alpha[core]
    alt=(old+np.clip((target-old)*w,-3,3)).astype('f4')
    alt[np.abs(alt-old)<.035]=old[np.abs(alt-old)<.035]
    neighbors=np.array([[1,1,0],[1,1,1],[0,1,1]])
    # Small enclosed wrong-side holes/islets are a lattice artifact. Do not erase
    # observed detached rocks or close real gaps of the traced headland.
    cove_d=distance(COVE,p)
    molinucos_d=distance(MOLINUCOS,p)
    for dry in (True,False):
        groups,n=label((alt>0)==dry,structure=neighbors)
        sizes=np.bincount(groups.ravel(),minlength=n+1)
        for k in np.flatnonzero((sizes>0)&(sizes<=(5 if dry else 21))):
            if k == 0: continue
            comp=groups==k
            if (street_d[comp].min()<=8 or cove_d[comp].min()<=8 or molinucos_d[comp].min()<=8
                    or np.max(w[comp])<.12 or np.any(d[comp]>48)): continue
            # Fill only isolated pockets entirely within a continuous rock shelf.
            # A tiny dry speck is removed only if the trace puts all of it offshore.
            confirmed= np.all(signed[comp]<-6) if dry else np.mean(signed[comp]>6)>=.80
            if confirmed and np.all(np.abs(old[comp])<2.80):
                alt[comp]=-.17 if dry else .19
    alt=(old+np.clip(alt-old,-3,3)).astype('f4')
    changed=alt!=old
    assert np.any(changed) and np.all(street_d[changed]>8)
    assert np.all(cove_d[changed]>8) and np.all(molinucos_d[changed]>8)
    assert not np.any(changed & ~avail)
    dz,dx=np.gradient(alt,5.,5.)
    nn=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
    nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
    rec=changed.copy();rec[1:]|=changed[:-1];rec[:-1]|=changed[1:];rec[:,1:]|=changed[:,:-1];rec[:,:-1]|=changed[:,1:]
    for (cx,cy), (f,h,a,n,sl) in chunks.items():
        if not rec[sl].any(): continue
        # Chunk positions and shared height vertices are unchanged except for Y.
        a[:,:,1]=alt[sl]
        n[rec[sl]]=nn[sl][rec[sl]]
        f.write_bytes(h+a.tobytes()+n.tobytes())
        f.with_name('terrain_heightmap.bin').write_bytes(a[:,:,1].tobytes())
        print(f'c_{cx}_{cy}: {changed[sl].sum()} vertices, {np.count_nonzero((old[sl]>0)!=(alt[sl]>0))} wet/dry')
    assert np.max(np.abs(alt-old))<=3.001
    print(f'{changed.sum()} unique vertices; max Δ {np.max(np.abs(alt-old)):.2f} m; closest native paving {street_d[changed].min():.2f} m')


if __name__=='__main__':
    terrain()
    rock_mask()
