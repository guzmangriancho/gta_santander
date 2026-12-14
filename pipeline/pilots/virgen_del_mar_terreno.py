"""Restore the Virgen del Mar rock island before any structures are placed."""
import json
from pathlib import Path
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image
from scipy.ndimage import map_coordinates
from shapely import contains_xy, distance, points
from shapely.affinity import affine_transform
from shapely.geometry import Polygon

ROOT=Path(__file__).resolve().parents[2]
WORLD=ROOT/'data/processed/world'
REAL=ROOT/'datos_reales'
BASE='e8c1ed5c2cc2cd5991d1a21ad44233c2126aa9b4'
ORIGIN=(435192.,4812440.)
# Explicit closure from OSM and checked against north-up PNOA. No bridge fill.
feat=next(f for f in json.loads((REAL/'vectorial/costa_osm.geojson').read_text())['features']
          if f['properties'].get('osm_id')==649451322)
ISLAND=affine_transform(Polygon(feat['geometry']['coordinates']),[1,0,0,-1,-ORIGIN[0],ORIGIN[1]])
assert ISLAND.is_valid and 80000 < ISLAND.area < 85000
# Field photos and aerial confirm the emergent shelves at the two northern tips.
# Recover island elevations from MDT05. Unmeasured submerged edges are only a
# shallow in-game tie-in. This profile does not reproduce tide or bathymetry.

# East pocket of the tidal beach, mainland side. Traced in the same 750px
# PNOA reference frame as the shelves, with the west connection kept wet.
EAST_BEACH_PX=[(403,548),(423,534),(444,517),(470,514),(493,514),(516,521),
               (543,510),(568,495),(593,498),(622,492),(630,481),(611,472),
               (592,464),(568,452),(543,443),(526,445),(503,454),(480,465),
               (455,469),(433,479),(417,497),(412,519)]
EAST_BEACH=affine_transform(Polygon(EAST_BEACH_PX).buffer(4.5),[800/750,0,0,800/750,-6542.,-2250.])
assert EAST_BEACH.is_valid

# OSM way 730118979, native world x/z. Verified against the PNOA
# 130 m crop centred on (429117 E, 4814441 N). The smoother deposit
# is bounded by bare rock on both sides; the wet mouth is not extended.
CALA_ESTE=Polygon([(-6063.57,-1995.82),(-6069.97,-1998.92),(-6075.38,-1999.65),
    (-6082.83,-1998.72),(-6088.23,-2000.12),(-6092.65,-1998.15),
    (-6097.41,-1995.83),(-6099.41,-1998.90),(-6097.68,-2002.59),
    (-6092.58,-2004.56),(-6086.49,-2004.49),(-6081.42,-2004.44),
    (-6072.93,-2007.38),(-6069.85,-2009.72),(-6066.46,-2011.02),
    (-6060.71,-2010.96),(-6052.26,-2009.53),(-6055.05,-2001.13),
    (-6054.76,-1996.39)])
assert CALA_ESTE.is_valid

def baseline(p):
    return subprocess.check_output(['git','show',f'{BASE}:{p.relative_to(ROOT)}'],cwd=ROOT)


def smooth(a,b,v):
    u=np.clip((v-a)/(b-a),0.,1.);return u*u*(3.-2.*u)


def dem(x,z):
    from rasterio.windows import from_bounds
    path=REAL/'comun/mdt05_continuo.tif'
    with rasterio.open(path) as src:
        assert src.crs.to_epsg()==25830
        win=from_bounds(428730,4814100,429320,4814630,src.transform).round_offsets().round_lengths()
        a=src.read(1,window=win).astype(float)
        u,v=~src.window_transform(win)*(x+ORIGIN[0],ORIGIN[1]-z)
    return map_coordinates(a,[v-.5,u-.5],order=1,mode='constant',cval=0.)


def target(x,z,old,coarse=False):
    p=points(x,z); distance_m=distance(ISLAND.boundary,p)
    signed=np.where(contains_xy(ISLAND,x,z),distance_m,-distance_m)
    use=signed>-17.
    # Preserve a narrow wet notch in the southern channel. Keep just the
    # measured island in coarse LOD; otherwise 50 m cells imply a land bridge.
    if coarse: use=signed>=6.
    result=old.copy(); h=dem(x[use],z[use]); d=signed[use]
    floor=.11+np.clip(d,0.,10.)*.095
    inner=np.maximum(floor,h*smooth(-1.,9.,d))
    new=np.where(d>=0.,inner,-.10+np.maximum(-5.9,d*.34))
    # Do not disturb mainland within the overlap of beach and estuary.
    use_values=np.maximum(old[use],new)
    result[use]=use_values
    # A low apron, not the entire exposed intertidal photo. Feather the
    # water toe and retain the observed more elevated mainland ramp.
    if not coarse:
        beach_dist=distance(EAST_BEACH.boundary,p)
        beach_dist*=np.where(contains_xy(EAST_BEACH,x,z),1.,-1.)
        b=beach_dist>-15.
        ds=beach_dist[b]
        deck=np.where(ds>=0.,.12+.70*smooth(0.,25.,ds),-.08+np.maximum(ds*.35,-5.95))
        result[b]=np.maximum(result[b],deck)
        # Fill tiny discontinuities where this apron meets the incoming
        # mainland terrain cut. Do not fill on the sea-facing half.
        join=(x>-6120.)&(x<-5935.)&(z>-1728.)&(z<-1675.)&(beach_dist>-11.)
        result[join]=np.maximum(result[join],.42)
        # Close a small isolated low pocket landward of the apron, avoiding
        # the older parking and the main tidal channel.
        pocket=((x+6090.)/15.)**2+((z+1675.)/14.)**2
        result=np.maximum(result,np.where(pocket<1.,.52-1.55*smooth(.55,1.,pocket),-1000.))
    return result.astype('<f4')


def normals(values,spacing):
    dz,dx=np.gradient(values,spacing,spacing)
    v=np.stack((-dx,np.ones(dx.shape),-dz),-1);v/=np.linalg.norm(v,axis=-1,keepdims=True)
    return v


def halo(changed):
    c=changed.copy();c[:-1]|=changed[1:];c[1:]|=changed[:-1];c[:,:-1]|=changed[:,1:];c[:,1:]|=changed[:,:-1];return c


def unpack(raw):
    _,_,w,h=struct.unpack_from('<4sIII',raw)
    return np.frombuffer(raw,'<f4',offset=16).reshape(2,h,w,3).copy()


def material():
    # Exposed rock bands traced on the 750 px PNOA crop centred at
    # (429050 E, 4814290 N) with an 800 m width. The heath stays native.
    north=[(146,183),(219,153),(278,129),(305,136),(311,182),(349,175),(420,143),(469,128),(545,128),(532,189),(491,224),(463,247),(421,221),(389,228),(361,220),(320,232),(283,241),(261,222),(174,241)]
    west=[(178,193),(226,218),(282,240),(283,271),(258,310),(251,350),(267,393),(286,421),(231,451),(188,439),(183,377),(185,307),(222,265),(223,236)]
    east=[(472,226),(512,227),(503,271),(473,307),(478,349),(447,383),(437,427),(406,462),(386,452),(404,419),(416,384),(438,344),(448,314),(447,270)]
    axis=(np.arange(640)+.5)*750/640
    u,v=np.meshgrid(axis,axis); rock=np.zeros(u.shape)
    for ring in (north,west,east):
        g=Polygon(ring).buffer(0); d=distance(g.boundary,points(u,v))*np.where(contains_xy(g,u,v),1.,-1.)
        rock=np.maximum(rock,smooth(-4.,10.,d))
    # Mask only the island, including a handful of newly emergent toes.
    x=-6542+u*800/750.; z=-2250+v*800/750.
    rock*=1.-smooth(0.,7.,distance(ISLAND,points(x,z)))
    path=ROOT/'game/pilot_coastal_materials/atlas-virgen-del-mar.png'
    b=EAST_BEACH.buffer(9.)
    sand=smooth(-6.,8.,distance(b.boundary,points(x,z))*np.where(contains_xy(b,x,z),1.,-1.))
    # This separate pocket already has native collision. Add only its dry
    # appearance, blending inward from the mapped deposit and not the rock.
    cala_edge=distance(CALA_ESTE.boundary,points(x,z))
    cala_sand=np.where(contains_xy(CALA_ESTE,x,z),smooth(0.,2.8,cala_edge),0.)
    sand=np.maximum(sand,cala_sand)
    Image.fromarray(np.rint(255.*np.stack((rock,sand,np.zeros_like(rock)),axis=-1)).astype('uint8')).save(path,optimize=True)


def main():
    index_path=WORLD/'world_index.json'; idx=json.loads(baseline(index_path)); gx,gz,_,_=idx['world_bounds_xz']; nz=idx['grid_size_x_y'][1]
    cx0,cymax=16,16
    xx,zz=np.meshgrid(gx+cx0*500+5*np.arange(201),gz+(nz-1-cymax)*500+5*np.arange(201)); old=np.full(xx.shape,-6.,dtype='<f4')
    tiles=[]
    for cx,cy in ((16,15),(17,15),(16,16),(17,16)):
        cid=f'c_{cx:02d}_{cy:02d}'; rel=f'chunks/{cid}'; f=WORLD/rel/'terrain_mesh.bin'; active=next((r for r in idx['chunks'] if r['id']==cid),None)
        i,j=(cx-cx0)*100,(cymax-cy)*100; sl=np.s_[j:j+101,i:i+101]
        if active:
            a=unpack(baseline(f)); old[sl]=a[0,:,:,1]
        else:
            a=np.zeros((2,101,101,3),dtype='<f4'); lx,lz=np.meshgrid(np.arange(101)*5.-250.,np.arange(101)*5.-250.)
            a[0,:,:,0]=lx;a[0,:,:,2]=lz;a[1,:,:,1]=1.
            entry=dict(id=cid,cx=cx,cy=cy,dir=rel,center_world_xz=[float(xx[j+50,i+50]),float(zz[j+50,i+50])],has_terrain_mesh=True)
            entry.update({('has_'+k):False for k in ('buildings_mesh','roads_mesh','pedestrian_mesh','lane_graph','debug_logic_mesh')})
            entry.update({(k+'_count'):0 for k in ('building','part','road_edge','lane','junction','poi')})
            idx['chunks'].append(entry)
        tiles.append((f,sl,a,bool(active)))
    new=target(xx,zz,old)
    changed=new!=old; assert changed.sum()>2800 and 22. < new[changed].max()<32.
    assert not changed[0].any() and not changed[-1].any() and not changed[:,0].any() and not changed[:,-1].any()
    n=normals(new,5.); marked=halo(changed)
    for f,sl,a,existed in tiles:
        f.parent.mkdir(parents=True,exist_ok=True)
        a[0,:,:,1]=new[sl]
        a[1][marked[sl]]=n[sl][marked[sl]]
        f.write_bytes(struct.pack('<4sIII',b'GTAT',1,101,101)+a.tobytes())
        f.with_name('terrain_heightmap.bin').write_bytes(new[sl].tobytes())
        print(f.parent.name,'existing' if existed else 'new',int(changed[sl].sum()))
    # Keep previous array order and leave inland assets unchanged.
    idx['totals']['active_chunks']=len(idx['chunks']);index_path.write_text(json.dumps(idx,ensure_ascii=False,indent=2)+'\n')
    f=WORLD/'overview_terrain.bin';raw=f.read_bytes();a=unpack(raw);x,y,z=a[0].transpose(2,0,1)
    m=(x>-6360)&(x<-5920)&(z>-2130)&(z<-1760)
    old=y.copy(); y[m]=target(x[m],z[m],y[m],coarse=True); near=halo(old!=y)
    a[1][near]=normals(y,50.)[near]; f.write_bytes(raw[:16]+a.tobytes())
    print('Restored vertices:',int(changed.sum()),'high point:',round(float(new[changed].max()),2),'m')

if __name__=='__main__':
    main()
    material()
