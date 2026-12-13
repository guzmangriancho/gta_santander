"""Restore Castro de Covachos from original MDT05 and a PNOA low-tide outline."""

import json
import struct
import subprocess

import numpy as np
import rasterio
from PIL import Image
from scipy.ndimage import distance_transform_edt, map_coordinates
import contourpy
from shapely import contains_xy, distance, points
from shapely.geometry import LineString, Polygon

from sardinero_shore import CHUNKS, MATERIALS, ROOT, smooth
from costa_cabo_mayor import apply_shelves, keepouts, ranges
import magdalena_rock_toe as ledge
from magdalena_foam import surface
from rocas_piquio import MATS, glb

# Same north-up coordinate frame as the verified PNOA 900 x 900 image.
ORIGIN = (-9157, -1910)
PX = 700 / 900
BASE = 'cff8e1b57c0ddbf54613bf745d8c92c64701769f'
BOUNDS = (-9157, -1910, -8457, -1210)
ZONE = 'costa_quebrada/covachos_lastras'
PREFIX = 'covachos_toe_'
ISLAND = [(423,433),(432,411),(442,383),(458,365),(461,344),(475,321),(490,307),
          (499,274),(515,251),(531,222),(550,190),(570,166),(592,151),(619,157),
          (646,176),(670,174),(688,154),(714,138),(741,148),(760,141),(786,126),
          (808,119),(828,110),(836,100),(854,97),(875,109),(866,124),(847,137),
          (823,144),(811,159),(806,182),(783,195),(771,214),(741,227),(728,243),
          (720,267),(700,264),(689,289),(668,306),(657,334),(637,354),(626,373),
          (612,395),(588,412),(557,435),(532,450),(500,458),(487,477),(468,467),
          (454,451),(441,454)]
TOMBOLO = [(493,458),(513,445),(537,447),(556,431),(578,428),(602,417),(622,406),
           (629,431),(641,460),(652,487),(673,516),(701,535),(710,554),(735,571),
           (755,582),(772,600),(767,624),(753,653),(733,674),(672,692),(634,708),
           (597,718),(568,707),(572,688),(592,660),(599,633),(605,605),(605,577),
           (600,551),(589,530),(565,511),(552,486),(525,478)]
SAND_WEST = [(244,759),(260,780),(273,792),(300,809),(332,819),(358,827),(394,831),
             (418,838),(391,858),(350,878),(317,884),(284,880),(260,862),(239,836),
             (235,810),(238,782)]
# Green core visible on top of the Castro; retain a native, non-rock material.
ISLAND_GREEN = [(547,350),(558,321),(572,291),(592,273),(593,242),(622,227),
                (658,216),(692,218),(702,240),(679,264),(655,265),(630,294),(600,315),(578,347)]
# Exposed bedrock on mainland, never sampled as an island elevation.
MAIN_ROCK = [[(0,669),(61,654),(109,634),(153,606),(178,593),(201,603),(229,589),(246,565),
              (260,566),(260,597),(239,626),(228,652),(224,680),(245,722),(249,763),
              (250,790),(233,780),(208,746),(205,720),(194,676),(173,649),(130,659),
              (91,683),(44,697),(0,720)],
             [(427,831),(445,817),(464,800),(493,781),(530,766),(558,742),(597,727),
              (647,709),(697,689),(729,674),(762,644),(789,610),(819,583),(852,554),(899,518),
              (899,551),(867,573),(841,598),(808,619),(789,644),(750,677),(709,700),
              (663,731),(616,745),(564,774),(529,787),(496,808),(458,835)]]


def poly(ring):
    return Polygon([(ORIGIN[0]+u*PX,ORIGIN[1]+v*PX) for u,v in ring]).buffer(0)


ISLE, LINK, POCKET, GREEN = map(poly,(ISLAND,TOMBOLO,SAND_WEST,ISLAND_GREEN))
MAINLAND_ROCK=poly(MAIN_ROCK[0]).union(poly(MAIN_ROCK[1]))
ROCK=ISLE.difference(GREEN).union(MAINLAND_ROCK)
# Cut the blocky fake beach at the western headland back to the photographed
# coast, preserving the actual little sandy pocket at the bottom of the bay.
FALSE_WEST = poly([(248,568),(279,568),(319,582),(319,665),(323,739),(345,778),
                  (321,809),(283,787),(246,762),(229,673),(239,615)])
LINK_CENTER = LineString([(ORIGIN[0]+u*PX,ORIGIN[1]+v*PX) for u,v in
                          [(552,423),(571,453),(573,481),(604,526),(635,570),(658,614),(668,665)]])


def reference(path):
    return subprocess.check_output(['git','show',f'{BASE}:{path.relative_to(ROOT)}'], cwd=ROOT)


def signed(geom, x, z):
    return np.where(contains_xy(geom, x, z), 1., -1.)*distance(geom.boundary,points(x,z))


def elev(x,z):
    from rasterio.windows import from_bounds
    bounds=(425950,4813500,426875,4814500)
    with rasterio.open(ROOT/'datos_reales/comun/mdt05_continuo.tif') as src:
        assert src.crs.to_epsg()==25830
        win=from_bounds(*bounds,src.transform).round_offsets().round_lengths()
        chunk=src.read(1,window=win).astype(float)
        u,v=~src.window_transform(win)*(x+435192,4812440-z)
    return map_coordinates(chunk,[v-.5,u-.5],order=1,mode='constant',cval=0.)


def target(x,z,old, *, coarse=False):
    fresh=elev(x,z)
    si=signed(ISLE,x,z); sl=signed(LINK,x,z)
    # Put the measured MDT interior back without inventing terrace heights.
    # At the leaves of the headland, the visible outline has low rock shoulders.
    toe=np.maximum(.18+np.clip(si,0,10)*.105,fresh*smooth(-2,9,si))
    # Tie new polygons into existing terrain (underwater outside); no global tide.
    island=toe
    island=np.where(si<0, np.minimum(-.055,si*.34), island)
    candidate=np.where(si>-9,island,old)
    # A low-water snapshot. PNOA is horizontal evidence only; the narrow crest
    # is put at ca. 0.65 m above game water and tapers into the low shore.
    crest=.16+np.clip(sl,0,33)*.0165
    joined=np.where(sl>=0,np.maximum(crest,np.minimum(fresh,1.15)),sl*.18)
    joined=np.where(sl>-15,joined,old)
    change=(si>-9)|(sl>-15)
    result=np.where(change,np.maximum.reduce([old,candidate,joined]),old)
    # Centreline prevents tiny holes where two low-tide outlines meet the 5 m mesh.
    center_dist=distance(LINK_CENTER,points(x,z))
    bridge=.62*(1-smooth(3,16,center_dist))-.20
    result=np.maximum(result,np.where(center_dist<12,bridge,-99.))
    # Join the two traced silhouettes under the photographed rock/sand contact.
    # The east-facing notch beyond that contact remains open to water.
    joint=signed(poly([(554,430),(575,412),(590,402),(608,397),(613,416),(591,434),(570,439)]),x,z)
    result=np.maximum(result,np.where(joint>-7,.38*smooth(-7,2,joint)-.14,-99.))
    west=signed(FALSE_WEST,x,z)
    cut=smooth(0,9,west)*smooth(0,6,distance(POCKET,points(x,z)))
    result=np.where((old>=-.5)&(old<3.3), result+(np.minimum(result,-.35)-result)*cut, result)
    if coarse:
        # A 50 m mesh can show the island, but would invent a huge causeway.
        # Keep the tombolo for the detailed LOD; distant terrain stays sparse.
        result=np.where(si>=6,np.maximum(old,toe),old)
    return result.astype('<f4')


def patch_mesh():
    # Single lattice across the 500 m cuts, to keep shared edges and normals exact.
    gx=np.arange(-9692.,-8192.+1,5.); gz=np.arange(-2060.,-1060.+1,5.)
    old=np.full((len(gz),len(gx)),-6.,dtype='<f4'); tiles=[]
    for cx in range(10,13):
        for cy in (14,15):
            f=CHUNKS/f'c_{cx:02}_{cy:02}'/'terrain_mesh.bin'
            if not f.exists():continue
            raw=reference(f); assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
            v,n=np.frombuffer(raw,'<f4',101*101*6,16).reshape(2,101,101,3).copy()
            ix=int((1308+(cx-32)*500-gx[0])/5); iz=int((-2560+(16-cy)*500-gz[0])/5)
            sl=(slice(iz,iz+101),slice(ix,ix+101))
            assert old[sl].shape==(101,101)
            old[sl]=v[:,:,1];tiles.append((f,raw[:16],v,n,sl))
    xx,zz=np.meshgrid(gx,gz); new=target(xx,zz,old); changed=(old!=new)
    assert changed.sum()>600
    assert np.all(~changed | ((xx>gx[0])&(xx<gx[-1])&(zz>gz[0])&(zz<gz[-1])))
    assert 38<new[changed].max()<55
    dy,dx=np.gradient(new,5.,5.); normal=np.stack((-dx,np.ones(new.shape),-dy),axis=-1)
    normal/=np.linalg.norm(normal,axis=-1,keepdims=True)
    grow=changed.copy();grow[1:]|=changed[:-1];grow[:-1]|=changed[1:];grow[:,1:]|=changed[:,:-1];grow[:,:-1]|=changed[:,1:]
    for f,header,verts,norm,sl in tiles:
        if grow[sl].any():
            verts[:,:,1]=new[sl];norm[grow[sl]]=normal[sl][grow[sl]]
            f.write_bytes(header+verts.tobytes()+norm.tobytes());f.with_name('terrain_heightmap.bin').write_bytes(verts[:,:,1].tobytes())
    overview=ROOT/'data/processed/world/overview_terrain.bin'; data=reference(overview)
    _,_,width,height=struct.unpack_from('<4sIII',data)
    v,n=np.frombuffer(data,'<f4',width*height*6,16).reshape(2,height,width,3).copy()
    x,z=v[:,:,0],v[:,:,2]; select=(x>-9050)&(x<-8400)&(z>-1900)&(z<-1390)
    v[:,:,1][select]=target(x[select],z[select],v[:,:,1][select],coarse=True)
    dy,dx=np.gradient(v[:,:,1],50.,50.); normals=np.stack((-dx,np.ones(dy.shape),-dy),axis=-1);normals/=np.linalg.norm(normals,axis=-1,keepdims=True)
    n[select]=normals[select]; overview.write_bytes(data[:16]+v.tobytes()+n.tobytes())
    print(f'{changed.sum()} terrain vertices, Castro high point {new[changed].max():.2f} m')


def coast_details(*, bounds, zone, prefix, title, rock, mainland, sand_polys, filename=None, bridge=None, rock_exclusion=None):
    from shapely.geometry import box
    x0,z0,x1,z1=bounds
    xx=np.arange(x0+.35,x1,.7); zz=np.arange(z0+.35,z1,.7)
    h=surface(xx,zz)
    if rock_exclusion is None:
        rock_exclusion=sand_polys.buffer(8)
    allowed=rock.difference(rock_exclusion)
    keep=keepouts(box(*bounds)).union(sand_polys.buffer(9))
    model_dir=ROOT/'assets/biblioteca/local'/zone; zone_dir=ROOT/'assets/mapa/zonas'/zone
    model_dir.mkdir(parents=True,exist_ok=True); zone_dir.mkdir(parents=True,exist_ok=True)
    idx=ROOT/'assets/biblioteca/catalogo/indice.json'; catalog=json.loads(idx.read_text()); models=catalog['recursos']['modelos']
    old={key for key in models if key.startswith(prefix)}
    MATS.update(wet=((.108,.111,.108),.51),fissure=((.155,.158,.148),.77),ash=((.192,.194,.181),.81),high=((.218,.222,.204),.85))
    cuts=contourpy.contour_generator(x=xx,y=zz,z=np.ma.masked_invalid(h)).lines(.025)
    items=[]; all_tri=[]; counts=0
    for line in cuts:
        if len(line)<18: continue
        for path,left in ranges(line,allowed,keep):
            p=path[len(path)//2]; origin=np.array([p[0],0.,p[1]])
            geom,_=ledge.mesh(path,left,keep,origin)
            if not geom: continue
            faces=np.concatenate(list(geom.values())); world=faces+origin
            if len(faces)<30 or not np.isfinite(faces).all(): continue
            if sum(y>max(.12,ledge.terrain_height(x,z)[0]+.18) for x,y,z in world.mean(axis=1))<10: continue
            ident=f'{prefix}{len(items):03d}'
            for name,data in ((ident,geom),(ident+'_colision',{'colision':faces})):
                path=model_dir/(name+'.glb'); glb(path,data,colors=ledge.damp_colors(geom,origin) if name==ident else None)
                models[name]=path.relative_to(ROOT).as_posix(); old.discard(name)
            items.append(dict(id=ident,asset_id=ident,pos_xz=p.tolist(),snap_to_ground=False,collision_asset_id=ident+'_colision',collision_layer=4))
            all_tri.extend(world); counts+=len(faces)
    assert 4<len(items)<55 and 500<counts<12500, (len(items),counts)
    for name in old: (ROOT/models.pop(name)).unlink(missing_ok=True)
    idx.write_text(json.dumps(catalog,ensure_ascii=False,indent=1)+'\n')
    (zone_dir/'zona.json').write_text(json.dumps(dict(id=zone,nombre=title,activa=True,version=1),ensure_ascii=False,indent=2)+'\n')
    (zone_dir/'objetos.json').write_text(json.dumps(dict(items=items),ensure_ascii=False,indent=1)+'\n')
    px,pz=np.meshgrid(xx,zz); pts=points(px,pz)
    sm=signed(sand_polys,px,pz)
    sand=smooth(-2.2,4.3,sm)
    if bridge is not None:
        sand=np.maximum(sand,(1-smooth(3,8,distance(bridge,pts)))*.75)
    sr=signed(rock,px,pz)
    mask=smooth(-2,4,sr)*(1-sand)*smooth(0,6,distance(keep,pts))
    # Suppress the base sand fallback on a narrow rock apron where it touches water.
    apron=(1-smooth(1,8,distance(mainland,pts)))*(1-smooth(1,5,h))
    mask=np.maximum(mask,np.nan_to_num(apron)*(1-sand)*smooth(0,6,distance(keep,pts)))
    # Outside the photographs, preserve existing terrain material exactly.
    apply_shelves(h,xx,zz,all_tri)
    wet=np.isfinite(h)&(h<0)
    d=distance_transform_edt(wet)*.7
    foam=np.zeros_like(h); sel=wet&(d<8.)
    coast=distance(allowed,pts[sel]); sandy=distance(sand_polys,pts[sel]); clear=distance(keep,pts[sel]);
    rocky_foam=(1-smooth(6,15,coast))*smooth(5,16,sandy)*smooth(0,6,clear)
    # Quieter swash below the sandy contours, never a rock/shelf mask on sand.
    sandy_swash=.58*(1-smooth(4,11,sandy))
    foam[sel]=np.maximum(rocky_foam,sandy_swash)
    img=np.rint(255*np.stack([np.minimum(1.,d/10),mask,foam,sand],axis=-1)).astype('uint8')
    if filename is not None:
        Image.fromarray(img).save(MATERIALS/filename,optimize=True)
    print(f'{len(items)} rock sections, {counts} shelf triangles; {int((foam>.1).sum())} foam cells')
    return img


def details():
    return coast_details(bounds=BOUNDS, zone=ZONE, prefix=PREFIX, title='Lastras de Covachos',
                         rock=ROCK, mainland=MAINLAND_ROCK, sand_polys=LINK.union(POCKET),
                         filename='atlas-costa-covachos.png', bridge=LINK_CENTER,
                         rock_exclusion=LINK.buffer(8).union(POCKET.buffer(9)))


if __name__=='__main__':
    patch_mesh()
    details()
