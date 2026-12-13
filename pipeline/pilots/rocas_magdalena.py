"""Generate rockfall clusters along the limestone perimeter, using the Piquío kit.

Outline and cluster direction are site inputs from PNOA, not custom meshes.
"""
import json
import math
from functools import lru_cache

import numpy as np
from shapely.affinity import translate
from shapely.geometry import MultiPoint, Point, Polygon

from magdalena_shore import PROTECT, ROCK, footprint
from magdalena_cliffs import GUIDE, native_buildings
from rocas_piquio_pared import smooth
from rocas_piquio import FALL_PALETTE, MATS, ROOT, fragment, glb, paving
from sardinero_shore import CHUNKS

OUT=ROOT/'assets/biblioteca/local/magdalena/derrumbe_piloto'
ZONE=ROOT/'assets/mapa/zonas/magdalena/derrumbe_piloto'
# Northern fractured shelves outside the terrace and headland park. PNOA shows
# large fractured plates beside smaller debris, but cannot date a rockfall.
PATCHES = [
    (footprint([(422,272),(478,271),(535,276),(571,268),(583,287),(561,328),(519,336),(470,332),(425,326)]), (2600,-966), -19,
     [(0,0,'mayor',1.03),(-8,-5,'fractura',1.05),(9,-7,'fractura',.94),(2,-9,'reborde',.94),(-11,-10,'fragmento',.92),
      (-1,-14,'fragmento',1.1),(8,-13,'fractura',.78),(12,-11,'fragmento',.85),(-4,-8,'fragmento',.74),(5,-3,'reborde',.80)]),
    (footprint([(580,276),(625,273),(675,288),(690,306),(681,328),(626,336),(591,330),(577,309)]), (2737,-966), 13,
     [(0,0,'reborde',1.12),(-8,-4,'fractura',1.17),(5,-9,'mayor',.82),(0,-13,'fragmento',.91),
      (-5,-10,'fragmento',.88),(11,-5,'fractura',.83),(9,-13,'fragmento',.73)]),
]
SIZES=[('mayor',13.5,8.4,4.7,.16),('reborde',10.7,5.1,2.5,-.25),
       ('fractura',7.5,4.7,3.0,-.14),('fragmento',3.6,2.6,1.60,.16)]


@lru_cache(maxsize=32)
def tile_heights(cx,cy):
    f=CHUNKS/f'c_{cx:02d}_{cy:02d}'/'terrain_heightmap.bin'
    return np.frombuffer(f.read_bytes(),'<f4').reshape(101,101) if f.exists() else None


def terrain_height(x,z):
    cx=int((x-1308)//500+32); cy=16-int((z+2560)//500)
    h=tile_heights(cx,cy)
    if h is None: return math.nan,0.
    i=(x-(1308+500*(cx-32)))/5; j=(z-(-2560+500*(16-cy)))/5
    a,b=min(99,int(i)),min(99,int(j)); u,v=i-a,j-b
    q,r,s,t=h[b:b+2,a:a+2].ravel()
    return float(q+(u*(r-q)+v*(t-r) if u>=v else v*(s-q)+u*(t-s))),0.


def clearance_features():
    pavement=translate(paving(33,12,35,14,(1537,1980,2527,2930)),563,-3260)
    assert not pavement.is_empty
    props=[Point(*it['pos_xz']) for folder in (ZONE.parent, ZONE.parent.parent/'sardinero')
           for path in folder.glob('*/objetos.json') if path.parent.name not in (ZONE.name, 'lastras_orilla')
           for it in json.loads(path.read_text())['items'] if 'pos_xz' in it]
    return pavement,props,native_buildings()


def rim_patches(rng):
    # Irregularly spaced groups following the actual trace: blocks near the
    # toe, with several neighbouring fragments, never a row at fixed offsets.
    along=7.
    while along < GUIDE.length-6:
        center=np.array(GUIDE.interpolate(along).coords[0]); near=GUIDE.interpolate(along-6); far=GUIDE.interpolate(along+6)
        t=np.array([far.x-near.x,far.y-near.y]); t/=np.linalg.norm(t); inward=np.array([-t[1],t[0]])
        strike=-math.degrees(math.atan2(t[1],t[0]))
        for k in range(int(rng.integers(8,13))):
            side=float(rng.uniform(-13,13)); front=float(rng.uniform(5,26))
            x,z=center+side*t+front*inward
            key=str(rng.choice(('mayor','reborde','fractura','fragmento'),p=(.07,.21,.40,.32)))
            yield x,z,strike,key,float(rng.uniform(.65,1.10))
        along+=float(rng.uniform(16,28))


def build():
    rng=np.random.default_rng(7603)
    assets={key:fragment(rng,w,d,h,lean) for key,w,d,h,lean in SIZES}
    pavement,props,buildings=clearance_features()
    items=[]; used=[]; measurements=[]
    allowed=ROCK.buffer(1.)

    def place(x,z,yaw,key,scale,area,min_clearance):
        x,z,yaw,scale=round(x,2),round(z,2),round(yaw,2),round(scale,3)
        c,s=math.cos(math.radians(yaw)),math.sin(math.radians(yaw))
        xyz=np.concatenate(list(assets[key].values())).reshape(-1,3)*scale
        xx=x+xyz[:,0]*c+xyz[:,2]*s; zz=z-xyz[:,0]*s+xyz[:,2]*c
        fp=MultiPoint(np.c_[xx,zz]).convex_hull
        if not area.covers(fp): return False
        ped=pavement.distance(fp); obj=min(p.distance(fp) for p in props); cur=PROTECT.distance(fp)
        bldg=buildings.distance(fp)
        if min(ped,obj,cur,bldg)<min_clearance: return False
        if any(fp.distance(old)<.35 for old in used) and min_clearance < 12: return False
        if any(fp.intersection(old).area > .25*min(fp.area,old.area) for old in used): return False
        ht=np.array([terrain_height(a,b)[0] for a,b in zip(xx,zz)])
        if not np.isfinite(ht).all() or ht.min()<.25: return False
        low=xyz[:,1]<-.45*scale
        support=min(terrain_height(x,z)[0]-.67, float((ht[low]-xyz[low,1]).min())-.16)
        exposed=float((support+xyz[:,1]-ht).max())
        if exposed < (.51 if key=='fragmento' else 1.18): return False
        aid='mag_derrumbe_'+key
        items.append(dict(id=f'mag_derrumbe_{len(items):03d}',asset_id=aid,pos_xz=[x,z],rot_deg=yaw,scale=scale,
                          snap_to_ground=False,y_offset=round(support,4),collision_asset_id=aid+'_colision',collision_layer=4))
        measurements.append((key,x,z,round(exposed,2),round(ped,2),round(obj,2),round(cur,2),round(bldg,2)))
        used.append(fp)
        return True

    for area,(x0,z0),strike,sites in PATCHES:
        for slot,(dx,dz,key,scale) in enumerate(sites):
            for u,v in [(0,0),(1.1,0),(-1.2,.6),(0,2),(1.0,2.1),(-1.6,2.5)]:
                if place(x0+dx+u,z0+dz+v,strike+(slot%3-1)*17+rng.uniform(-6,6),key,scale,area.intersection(allowed),12.):
                    break
    rim=GUIDE.buffer(30).difference(PROTECT.buffer(7.))
    for x,z,strike,key,scale in rim_patches(rng):
        place(x,z,strike+rng.uniform(-24.,24.),key,scale,rim,8.)
    assert len(items)>=65 and sum(i[0] in ('mayor','reborde') for i in measurements)>=12
    return assets,items,measurements


def fractured_shelf(area, origin, strike):
    """Eroded, fractured limestone bench under rockfall; fitted to real triangles."""
    x0,z0=origin
    lobes = [(-31,-4),(-25,-10),(-16,-10),(-10,-15),(-3,-12),(5,-17),
             (12,-13),(20,-15),(26,-8),(24,-3),(29,3),(20,8),(13,6),(6,13),
             (-2,8),(-13,10),(-20,6),(-32,4),(-27,0)]
    # Asymmetric, tapered footprint; the two exposures are not duplicates.
    k = 1 if strike < 0 else -1
    area=area.intersection(Polygon([(x0+k*u,z0+v+.09*u*k) for u,v in lobes]))
    xs=np.arange(x0-36,x0+36,1.16); zs=np.arange(z0-23,z0+19,1.16)
    c,s=math.cos(math.radians(strike)),math.sin(math.radians(strike))
    points={}; groups={}; norms={}
    for j,z in enumerate(zs):
        for i,x in enumerate(xs):
            x+=.23*math.sin(j*2.18+i*1.84); z1=z+.19*math.cos(i*2.23+j*1.7)
            p=Point(x,z1); h=terrain_height(x,z1)[0]
            if not area.covers(p) or h<.45: continue
            dx,dz=x-x0,z1-z0; u,v=dx*c+dz*s,-dx*s+dz*c
            edge=smooth(.2,5.1,p.distance(area.boundary))
            env=edge*(1-smooth(.32,1.,((dz+3-.11*dx)/16)**2))
            # Broad staggered ledges split by transverse fractures.
            phase=(v+.70*math.sin(u*.21)+.021*u*u/2)%7.4
            ledge=smooth(.10,1.28,phase)*(1-smooth(2.6,6.55,phase))
            split=(.49+.51*smooth(.1,1.4,(u+.43*v+.8*math.sin(v*.7))%10.9))*(.69+.31*math.cos(.20*u+.16*v))
            height=(.10+1.22*ledge*split)*env-.09
            points[i,j]=(np.array([x,h+height,z1]),height)
    for j in range(len(zs)-1):
        for i in range(len(xs)-1):
            for ks in (((i,j),(i,j+1),(i+1,j+1)),((i,j),(i+1,j+1),(i+1,j))):
                if not all(k in points for k in ks): continue
                tri=np.array([points[k][0] for k in ks]); delta=np.array([points[k][1] for k in ks])
                if max(delta)<-.01: continue
                n=np.cross(tri[1]-tri[0],tri[2]-tri[0]); n/=np.linalg.norm(n)
                u,y,v=tri.mean(axis=0); variation=math.sin(u*.47+v*.94)
                mat='mortero' if n[1]<.58 else 'crema' if variation>.62 and max(delta)>.4 else 'cal'
                if variation<-.85 and n[1]>.76 and v>z0+1: mat='musgo'
                ns=[]
                for (x,_,z),dh in zip(tri,delta):
                    g=np.array([terrain_height(x-.5,z)[0]-terrain_height(x+.5,z)[0],1.,terrain_height(x,z-.5)[0]-terrain_height(x,z+.5)[0]])
                    g/=np.linalg.norm(g); w=.72*smooth(.03,.75,dh); mix=g*(1-w)+n*w
                    ns.append(mix/np.linalg.norm(mix))
                groups.setdefault(mat,[]).append(tri-[x0,0,z0]); norms.setdefault(mat,[]).append(ns)
    return groups,norms


def main():
    assets,items,measurements=build()
    OUT.mkdir(parents=True,exist_ok=True); ZONE.mkdir(parents=True,exist_ok=True)
    MATS.update(FALL_PALETTE)
    # Match nearby limestone rather than lifting Piquío's darker palette wholesale.
    for key in ('cal','sillar','crema','mortero','musgo'):
        col,rough=MATS[key]; gray=sum(col)/3
        amount=.78 if key!='musgo' else .25
        MATS[key]=(tuple(min(1.,(c*(1-amount)+gray*amount)*1.21) for c in col),rough)
    index=ROOT/'assets/biblioteca/catalogo/indice.json'; catalog=json.loads(index.read_text())
    for key,mesh in assets.items():
        name='mag_derrumbe_'+key
        for ident,geometry in ((name,mesh),(name+'_colision',{'colision':np.concatenate(list(mesh.values()))})):
            path=OUT/(ident+'.glb'); glb(path,geometry)
            catalog['recursos']['modelos'][ident]=path.relative_to(ROOT).as_posix()
    pavement,props,buildings=clearance_features()
    for i,(area,(x,z),strike,_) in enumerate(PATCHES):
        MATS.update(crema=((.300,.270,.222),.96),cal=((.278,.251,.205),.96))
        groups,normals=fractured_shelf(area,(x,z),strike)
        collision=np.concatenate(list(groups.values()))
        shore=MultiPoint((collision.reshape(-1,3)+[x,0,z])[:,[0,2]]).convex_hull
        separation=[pavement.distance(shore),min(pt.distance(shore) for pt in props),PROTECT.distance(shore),buildings.distance(shore)]
        assert min(separation)>12
        name=f'mag_derrumbe_banco_{i}'
        for ident,geo,ns in ((name,groups,normals),(name+'_colision',{'colision':collision},None)):
            path=OUT/(ident+'.glb'); glb(path,geo,ns)
            catalog['recursos']['modelos'][ident]=path.relative_to(ROOT).as_posix()
        items.append(dict(id=name,asset_id=name,pos_xz=[x,z],snap_to_ground=False,collision_asset_id=name+'_colision',collision_layer=4))
        print(name,'tris',len(collision),'clearances',*[round(v,2) for v in separation])
    index.write_text(json.dumps(catalog,ensure_ascii=False,indent=1)+'\n')
    (ZONE/'zona.json').write_text(json.dumps(dict(id='magdalena/derrumbe_piloto',nombre='Derrumbes de la costa rocosa de La Magdalena',activa=True,version=1),ensure_ascii=False,indent=2)+'\n')
    (ZONE/'objetos.json').write_text(json.dumps(dict(items=items),ensure_ascii=False,indent=1)+'\n')
    # ZoneMapInterpreter discovers new subzones from disk without editing the shared index.
    print('model, x, z, exposed, from paths, from curated prop centers, from reserved footprints, from native buildings')
    for row in measurements: print(*row)


if __name__=='__main__': main()
