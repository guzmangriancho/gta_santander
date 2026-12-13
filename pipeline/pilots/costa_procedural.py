"""Classify the full in-game edge from OSM, MDT05, PNOA and native triangles.

OSM says where the edge is; it does not by itself say what to build. Real
imagery and elevation classify the material. The exact game triangles locate
wet/dry strips and support the few robust, collision-bearing rock benches.
"""
from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from pathlib import Path

import numpy as np
from PIL import Image
import rasterio
from scipy.ndimage import distance_transform_edt, map_coordinates, gaussian_filter1d
from scipy.spatial import cKDTree
from shapely import get_parts, line_merge, union_all
from shapely.affinity import affine_transform
from shapely.geometry import LineString, box, shape
from shapely import contains_xy, distance, points
from shapely.strtree import STRtree

from magdalena_foam import surface
from rocas_piquio import ROOT, MATS, glb
import magdalena_rock_toe as ledge
from costa_cabo_mayor import apply_shelves
from sardinero_shore import MATERIALS
from costa_cabo_mayor import BOUNDS as CABO
from costa_covachos import BOUNDS as COVACHOS
from costa_cerrias import BOUNDS as CERRIAS

ORIGIN=np.array([435192.,4812440.]); SIZE=500; GUTTER=6; PX=512
BASE=ROOT/'datos_reales'; WORLD=ROOT/'data/processed/world'
INDEX=json.loads((WORLD/'world_index.json').read_text()); BOUNDS=INDEX['world_bounds_xz']
DOMAIN=box(*BOUNDS)
# Preserve authored projects exactly. Larger hand-authored zone material priority
# also remains in the shader. The margin keeps generated meshes outside them.
AUTHORED=[CERRIAS,COVACHOS,CABO,(2100,-1280,3090,-330),
          (320,-2920,1720,-2240),(1020,-2230,2200,-1100)]
AUTHORED_GEOM=union_all([box(*a).buffer(9) for a in AUTHORED])
LABELS=['uncertain','rocky','sand','sheltered','artificial','preserved','no_native_edge']
IMMUTABLE={'06_06.png','07_06.png','08_06.png'}
PINNED=union_all([box(BOUNDS[0]+x*SIZE,BOUNDS[1]+z*SIZE,BOUNDS[0]+(x+1)*SIZE,BOUNDS[1]+(z+1)*SIZE)
                  for x,z in (tuple(map(int,Path(n).stem.split('_'))) for n in sorted(IMMUTABLE))])


def layer(name):
    d=json.loads((BASE/'vectorial'/f'{name}.geojson').read_text())
    for row in d['features']:
        if row['geometry']:
            g=affine_transform(shape(row['geometry']),[1,0,0,-1,-ORIGIN[0],ORIGIN[1]])
            if g.intersects(DOMAIN.buffer(100)):
                yield g,row['properties']


class Raster:
    def __init__(self,name):
        with rasterio.open(BASE/'comun'/name) as r:
            assert r.crs.to_epsg()==25830
            self.xy=~r.transform
            self.a=r.read()
    def read(self,world):
        a,b=self.xy*(world[...,0]+ORIGIN[0],ORIGIN[1]-world[...,1]);
        return np.stack([map_coordinates(band,[b-.5,a-.5],order=1,mode='constant',cval=255 if len(self.a)==3 else 0,output=np.float32) for band in self.a],axis=-1)


def coastal_lines():
    edge=union_all([g.intersection(DOMAIN) for g,_ in layer('costa_osm')]);
    return sorted((g for g in get_parts(line_merge(edge)) if g.geom_type=='LineString' and g.length>1),
                  key=lambda g: (g.bounds[0],g.bounds[1],g.length))


def distances(array, geoms):
    if not len(geoms): return np.full(len(array),np.inf)
    tree=STRtree(geoms)
    from shapely import points
    _, d=tree.query_nearest(points(array),return_distance=True,all_matches=False)
    return d


def native_samples(positions):
    # Evaluate arbitrary pairwise X/Z samples on the exact triangle split.
    from rocas_magdalena import terrain_height
    p=positions.reshape(-1,2)
    return np.fromiter((terrain_height(x,z)[0] for x,z in p),dtype=float,count=len(p)).reshape(positions.shape[:-1])


def classify():
    lines=coastal_lines(); points=[]; inward=[]; weights=[]; ids=[]; normals=[]; links=[]
    for key,line in enumerate(lines):
        n=max(1,math.ceil(line.length/8.0)); step=line.length/n
        dm=(np.arange(n)+.5)*step
        p=np.array([line.interpolate(v).coords[0] for v in dm]);
        a=np.array([line.interpolate(max(0,v-5)).coords[0] for v in dm]);
        b=np.array([line.interpolate(min(line.length,v+5)).coords[0] for v in dm]);
        t=b-a;t/=np.maximum(np.linalg.norm(t,axis=1,keepdims=True),.00001)
        points.extend(p); normals.extend(np.column_stack((-t[:,1],t[:,0]))); weights.extend([step]*n); ids.extend([key]*n); links.append(n)
    p=np.array(points); normal=np.array(normals); weights=np.array(weights); ids=np.array(ids)
    mdt=Raster('mdt05_continuo.tif'); ortho=Raster('ortofoto_ref_continuo.tif')
    offsets=np.array([3.,7.,12.,20.,32.,48.]);
    right=mdt.read(p[:,None,:]+normal[:,None,:]*offsets[None,:,None])[...,0]
    left=mdt.read(p[:,None,:]-normal[:,None,:]*offsets[None,:,None])[...,0]
    normal*=np.where(np.median(right,axis=1)>=np.median(left,axis=1),1,-1)[:,None]
    transect=p[:,None,:]+normal[:,None,:]*offsets[None,:,None]
    h=mdt.read(transect)[...,0]
    native_near=native_samples(p[:,None,:]+normal[:,None,:]*np.arange(-65,66,5)[None,:,None])
    has_native=(np.nan_to_num(native_near,nan=-99).max(1)>.08)&(np.nan_to_num(native_near,nan=99).min(1)<0.)
    rgb=ortho.read(transect)
    r,green,b=rgb.transpose(2,0,1)
    valid=(rgb.max(axis=-1)<246)&(rgb.mean(2)>40)&(b<green+5)
    pale=valid&(r>=98)&(green>=89)&((r-b)>8)&((r-b)<70)&((r-green)>1)&((r-green)<34)&((green-b)>2)
    gray=valid&(rgb.mean(2)>75)&((r-b)<27)&((green-r)<13)
    good_color=np.maximum(1,valid[:,:5].sum(1)); v_sand=pale[:,:5].sum(1)/good_color; v_rock=gray[:,:5].sum(1)/good_color
    relief=np.ptp(h[:,:5],axis=1); incline=np.maximum(0,h[:,3]-h[:,1])/13.; steep=np.maximum(relief/25.,incline)
    shore_h=np.mean(h[:,:2],axis=1)
    poi=list(layer('pois_comercios_osm'))
    beach=[q for q,t in poi if t.get('natural')=='beach' and t.get('surface') not in ('gravel','paved','concrete')]
    ports=[q for q,t in poi if t.get('seamark:type')=='harbour' or t.get('leisure')=='marina' or t.get('man_made') in ('pier','breakwater') or t.get('landuse')=='industrial']
    roads=[q for q,t in layer('calles_osm') if t.get('highway') in ('primary','secondary','tertiary','residential','service','unclassified') and t.get('bridge') in ('','no',None) and t.get('tunnel') in ('','no',None)]
    buildings=[q for q,t in layer('edificios_catastro')]
    d_beach=distances(p,beach); d_port=distances(p,ports); d_roads=distances(p,roads); d_bldg=distances(p,buildings)
    x,z=p.T
    # Bay mouth: derive the line through known game-visible headlands; the
    # geography is used for exposure, not as a substitute for substrate evidence.
    # Treat the outer Somo–Loredo face as ocean-facing, and shield the
    # commercial quays and the interior marshes from breaking surf.
    bay=(x>-3420)&(x<5960)&(z>np.interp(x,[-3400,2050,4300,5900],[900,-1020,620,860]))
    west_estuary=(x<-12400)&(z>1850)
    exposure=~(bay|west_estuary)
    sand=((d_beach<145)&(steep<.50)&(v_sand>=.32)&(shore_h<12.5))|((d_beach<390)&(steep<.24)&(v_sand>=.67)&(shore_h<8.0))
    port_basin=(x>-2950)&(x<200)&(z>180)&(z<3850)
    artificial=((d_port<210)&(d_roads<50)&(steep<.62))|((d_bldg<25)&(d_roads<28)&(v_sand<.5)&(steep<.26))|((d_roads<34)&port_basin&(steep<.62))
    rocky=((steep>.48)&(v_rock>.18))|((steep>.35)&(v_rock>.54)&(v_sand<.6))|((steep>.79)&valid[:,:4].any(1))
    # Pale, low-gradient runs by a named beach can continue beyond the POI
    # centroid. Keep the match limited to the traced sea-facing segments.
    sand |= (d_beach<650)&(steep<.17)&(v_sand>=.82)&(shore_h<7.)&exposure
    rocky |= (steep>.38)&(v_rock>.75)&(d_beach>92)&(v_sand<.35)
    rocky &= exposure | (steep>.72)
    label=np.where(rocky,1,0); label=np.where(~exposure&~rocky,3,label)
    label=np.where(sand,2,label); label=np.where(artificial&(d_beach>80),4,label)
    # X and Z are local metre coordinates. Broad estuary flats are not
    # ocean cliffs; require real exposed gradient before adding hard rock.
    label=np.where(west_estuary&(label==0),3,label)
    # Stabilize isolated one-sample noise along each trace, not across water.
    start=0
    for n in links:
        block=label[start:start+n].copy()
        for i in range(1,n-1):
            if block[i-1]==block[i+1] and block[i]!=block[i-1]:label[start+i]=block[i-1]
        start+=n
    label=np.where(contains_xy(AUTHORED_GEOM,x,z),5,label)
    # Keep apparent source substrate regardless of native data so renderable
    # adjacent edges can inherit it; track missing terrain independently.
    source_label=label.copy()
    label=np.where(has_native | (label==5),label,6)
    evidence=np.column_stack((steep,v_sand,v_rock,d_beach,d_port,d_roads,d_bldg,has_native,exposure))
    return lines,p,normal,ids,weights,label,evidence,source_label


def write_report(output, lines,p,ids,weights,label,evidence,source_label):
    summary={name:{'samples':int((label==i).sum()), 'm':round(float(weights[label==i].sum()),1)} for i,name in enumerate(LABELS)}
    report={'coast_length_m':round(float(weights.sum()),1),'components':len(lines),'points':len(p),
            'sources':{'edge':'repo OSM','imagery':'PNOA 2 m','height':'MDT05 5 m','placement':'game native 5 m'},'classes':summary}
    (output/'audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n');
    np.savez_compressed(output/'audit.npz',points=p,class_id=label,trace_id=ids,weight=weights,evidence=evidence,source_label=source_label)
    print(json.dumps(report,ensure_ascii=False),flush=True)



def game_contours():
    """Whole native waterfront on its real lattice, avoiding missing chunks."""
    import contourpy
    nx,nz=INDEX['grid_size_x_y']; x0,z0,_,_=BOUNDS
    values=np.full((nz*100+1,nx*100+1),np.nan,np.float32)
    for chunk in INDEX['chunks']:
        i,j=chunk['cx'],nz-1-chunk['cy']
        path=WORLD/chunk['dir']/'terrain_heightmap.bin'
        if path.exists():
            y=np.fromfile(path,'<f4').reshape(101,101)
            values[j*100:j*100+101,i*100:i*100+101]=y
    xx=x0+5*np.arange(values.shape[1]); zz=z0+5*np.arange(values.shape[0]);
    return [a for a in contourpy.contour_generator(x=xx,y=zz,z=values,corner_mask=False).lines(.035)
            if len(a)>1]


def native_classification(p,source_label,lines):
    tree=cKDTree(p)
    near=[]; normals=[]; weights=[]; classes=[]; trace_ids=[]; dists=[]
    for i,a in enumerate(lines):
        s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(a,axis=0),axis=1))]
        if s[-1]<6: continue
        n=math.ceil(s[-1]/5); step=s[-1]/n; d=(.5+np.arange(n))*step
        def interp(q):return np.column_stack((np.interp(q,s,a[:,0]),np.interp(q,s,a[:,1])))
        site=interp(d); t=interp(d+3)-interp(d-3);t/=np.maximum(1e-7,np.linalg.norm(t,axis=1,keepdims=True));normal=t[:,[1,0]]*[-1,1]
        plus=native_samples(site+normal*5); minus=native_samples(site-normal*5)
        normal*=np.where(np.nan_to_num(plus,nan=-99)>=np.nan_to_num(minus,nan=-99),1,-1)[:,None]
        dist,j=tree.query(site); cls=source_label[j].copy()
        cls[dist>70]=6
        preserved=contains_xy(AUTHORED_GEOM,site[:,0],site[:,1]);cls[preserved]=5
        near.extend(site);normals.extend(normal);weights.extend([step]*n);classes.extend(cls);trace_ids.extend([i]*n);dists.extend(dist)
    return tuple(np.array(b) for b in (near,normals,weights,classes,trace_ids,dists))


def write_native_report(output, native):
    sites,normals,weight,label,trace,dist=native
    stats={name:round(float(weight[label==i].sum()),1) for i,name in enumerate(LABELS)}
    near=dist<=70.;
    data=dict(native_candidate_total_m=round(float(weight.sum()),1),native_near_osm_m=round(float(weight[near].sum()),1),
              native_unmatched_m=round(float(weight[~near].sum()),1),native_classes_m=stats)
    print(json.dumps(data),flush=True)
    (output/'audit-native.json').write_text(json.dumps(data,indent=2)+'\n')
    np.savez_compressed(output/'native.npz',points=sites,normal=normals,weight=weight,class_id=label,trace_id=trace,dist=dist)


def keepouts():
    p=[]
    for layer_name in ('calles_osm','peatonal_osm','edificios_catastro'):
        for geom,t in layer(layer_name):
            h=t.get('highway')
            if layer_name=='edificios_catastro': p.append(geom.buffer(7))
            elif h and h not in ('crossing','traffic_signals','stop'):
                p.append(geom.buffer(6 if h in ('footway','path','steps','track','cycleway') else 10))
    # Respect authored props outside the project boxes, too.
    from shapely.geometry import Point
    for f in (ROOT/'assets/mapa/zonas').glob('**/objetos.json'):
        if 'costa_procedural' in str(f):continue
        for a in json.loads(f.read_text()).get('items',[]):
            q=a.get('pos_xz');
            if isinstance(q,list) and len(q)==2: p.append(Point(*q).buffer(8))
    return STRtree(p)


def build_rocks(native, protected):
    sites,normals,weight,label,tid,dist=native
    # Complete treatment is classified first. No geometry on beaches, harbours,
    # protected sites or samples with weak/conflicting source data.
    zone='costa_quebrada/costa_procedural'; prefix='costa_proc_'
    folder=ROOT/'assets/biblioteca/local'/zone; bundle=ROOT/'assets/mapa/zonas'/zone
    folder.mkdir(exist_ok=True,parents=True);bundle.mkdir(exist_ok=True,parents=True)
    index=ROOT/'assets/biblioteca/catalogo/indice.json';catalog=json.loads(index.read_text());models=catalog['recursos']['modelos'];old={k for k in models if k.startswith(prefix)}
    MATS.update(wet=((.108,.111,.108),.51),fissure=((.155,.158,.148),.77),ash=((.192,.194,.181),.81),high=((.218,.222,.204),.85))
    items=[]; bodies=[]; covered=0.; triangles=0; rejected=Counter()
    x0,z0,_,_=BOUNDS
    safe=(label==1)&(dist<=31)
    # Treat each continuous trace, scaled to its sampled length, never crossing
    # a break, class boundary or native chunk ownership edge.
    ids=np.flatnonzero(safe)
    groups=np.split(ids,np.flatnonzero((np.diff(ids)!=1)|(np.diff(tid[ids])!=0))+1)
    for indices in groups:
        if len(indices)<3:
            rejected['too_short']+=float(weight[indices].sum());continue
        for seq in np.array_split(indices,math.ceil(len(indices)/8)):
            pp=sites[seq]
            if len(seq)<3 or np.linalg.norm(pp[0]-pp[-1])<9:
                rejected['too_short']+=float(weight[seq].sum());continue
            s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(pp,axis=0),axis=1))]
            samples=np.arange(0,s[-1]+.01,1.65)
            center=np.column_stack([np.interp(samples,s,pp[:,axis]) for axis in range(2)])
            center=gaussian_filter1d(center,.68,axis=0,mode='nearest')
            n=np.column_stack([np.interp(samples,s,normals[seq,axis]) for axis in range(2)])
            n/=np.maximum(1e-6,np.linalg.norm(n,axis=1,keepdims=True))
            pos=center[len(center)//2]; origin=np.array([pos[0],0,pos[1]])
            # Prevent overlays from streaming with the wrong tile.
            tile=np.floor((pos-np.array([x0,z0]))/SIZE)*SIZE+np.array([x0,z0]);
            if np.any(center.min(0)<tile+4) or np.any(center.max(0)>tile+SIZE-4):
                rejected['tile_border']+=float(weight[seq].sum());continue
            query=LineString(center).buffer(12)
            close=protected.query(query,predicate='intersects')
            keep=union_all([AUTHORED_GEOM,*protected.geometries[close]])
            geom,fps=ledge.mesh(center,n,keep,origin)
            if not geom:rejected['protected_or_no_relief']+=float(weight[seq].sum());continue
            faces=np.concatenate(list(geom.values())); world=faces+origin
            x,z=world[:,:,[0,2]].reshape(-1,2).T
            if not np.all(np.isfinite(world)) or len(faces)<28 or np.any(x<tile[0]) or np.any(x>tile[0]+SIZE) or np.any(z<tile[1]) or np.any(z>tile[1]+SIZE):
                rejected['protected_or_no_relief']+=float(weight[seq].sum());continue
            m=world.mean(1); y=native_samples(m[:,[0,2]])
            if ((m[:,1]>np.maximum(.12,y+.16))&np.isfinite(y)).sum()<10:
                rejected['protected_or_no_relief']+=float(weight[seq].sum());continue
            ident=f'{prefix}{len(items):04d}'
            for name,data in ((ident,geom),(ident+'_colision',{'colision':faces})):
                path=folder/f'{name}.glb';glb(path,data,colors=ledge.damp_colors(geom,origin) if name==ident else None)
                models[name]=path.relative_to(ROOT).as_posix();old.discard(name)
            item=dict(id=ident,asset_id=ident,pos_xz=pos.tolist(),snap_to_ground=False,collision_asset_id=ident+'_colision',collision_layer=4)
            items.append(item); bodies.append(world);covered+=float(weight[seq].sum());triangles+=len(faces)
    for name in old:(ROOT/models.pop(name)).unlink(missing_ok=True)
    index.write_text(json.dumps(catalog,ensure_ascii=False,indent=1)+'\n')
    (bundle/'zona.json').write_text(json.dumps(dict(id=zone,nombre='Lastras de la costa',activa=True,version=1),ensure_ascii=False,indent=2)+'\n')
    (bundle/'objetos.json').write_text(json.dumps(dict(items=items),ensure_ascii=False,indent=1)+'\n')
    stats={'groups':len(items),'tris':triangles,'m_candidates_with_mesh':round(covered,1),'rejected_m':{k:round(v,1) for k,v in sorted(rejected.items())}}
    print('Rocks:',stats,flush=True)
    return bodies,stats


def bake_pages(native,bodies):
    sites,normals,weights,cls,trace,dist=native; x0,z0,_,_=BOUNDS
    # Keep two scopes: all edge samples vote for boundaries, while only
    # evidenced natural shores can receive a dated geographic treatment.
    tree=cKDTree(sites); nx,nz=INDEX['grid_size_x_y']
    folder=MATERIALS/'costa-mapa'; ortho=Raster('ortofoto_ref_continuo.tif')
    meta=folder/'procedural.json'; old=json.loads(meta.read_text())['pages'] if meta.exists() else []
    counts={}; names=[]; parts=0; mesh_index=STRtree([box(g[:,:,0].min(),g[:,:,2].min(),g[:,:,0].max(),g[:,:,2].max()) for g in bodies]);
    for iz in range(nz):
        for ix in range(nx):
            x,z=x0+SIZE*ix,z0+SIZE*iz
            name=f'{ix:02d}_{iz:02d}.png'
            if name in IMMUTABLE:continue
            near=tree.query_ball_point([x+250,z+250],400)
            if not any(cls[n] in (0,1,2,3,4) for n in near):continue
            margin=64; xx=x+np.arange(-margin,SIZE+margin)+.5; zz=z+np.arange(-margin,SIZE+margin)+.5
            h=surface(xx,zz); dry=np.isfinite(h)&(h>=0); wet=np.isfinite(h)&(h<0)
            if not wet.any() or not dry.any():continue
            dland=distance_transform_edt(wet); dsea=distance_transform_edt(dry)
            # The distance transform uses an added 64 m halo; adjacent page
            # gutters see identical data for every active treatment band.
            area=np.s_[margin-GUTTER:margin+SIZE+GUTTER,margin-GUTTER:margin+SIZE+GUTTER]
            padx,padz=np.meshgrid(xx[area[1]],zz[area[0]])
            preserve=contains_xy(AUTHORED_GEOM,padx,padz)
            values=np.zeros((PX,PX,4),np.float32)
            hh=h[area]; inland=dsea[area]; offshore=dland[area];
            sel=np.isfinite(hh)&(inland<53)&(offshore<14)&~preserve
            q=np.column_stack((padx[sel],padz[sel])); d,j=tree.query(q,k=4)
            strengths=1/(1+(d/7)**2); strength=strengths.sum(axis=1)
            def vote(c): return (strengths*(cls[j]==c)).sum(1)/strength
            rock=vote(1); sand=vote(2); calm=vote(3); open_unsure=vote(0)
            hard=vote(4)
            active=(d[:,0]<28)&(hard+vote(5)+vote(6)<.45)
            hhere=hh[sel]; land=inland[sel]; ocean=offshore[sel]
            rr=rock*np.clip((52-land)/19,0,1)*np.clip((53-hhere)/15,0,1)*active
            ss=sand*np.clip((32-land)/12,0,1)*np.clip((9-hhere)/4.5,0,1)*active
            # Not every shoreline is a break: sheltered edges get a much
            # weaker swash; artificial walls keep their native materials.
            for k in mesh_index.query(box(x-margin,z-margin,x+SIZE+margin,z+SIZE+margin),predicate='intersects'):
                apply_shelves(h,xx,zz,bodies[k])
            wet2=np.isfinite(h)&(h<0)
            d2=distance_transform_edt(wet2)[area][sel]
            foam=(rock*.94+sand*.61+calm*.15+open_unsure*.22)*active*(d2>0)*np.clip((9-d2)/4.,0,1)
            # A tagged harbour may be many metres from its mapped OSM POI.
            # Within the port district only, recover surveyed neutral hardscape
            # on the native dry quay. Water, grass and coloured sand cannot
            # pass. Require a matched calm or artificial waterfront to seed it.
            rgb=ortho.read(q)
            port=(q[:,0]>-2950)&(q[:,0]<200)&(q[:,1]>180)&(q[:,1]<3850)
            photo_quay=port&(rgb.mean(axis=1)>108)&(rgb.max(axis=1)<246)&(np.ptp(rgb,axis=1)<=15)&(calm+hard>.83)
            # R is distance offshore. On dry port land only, ratio >=.5 is a
            # quay marker, consumed by the terrain (the water sees zero foam).
            # Leave old harbour meshes, levels and foundations where they are.
            quay=(hhere>=0)&(hhere<4.0)&((hard>.74)&(land<15)|(photo_quay&(land<30)))
            quay &= d[:,0]<33
            red=np.where(quay,.69+.31*np.maximum(hard,photo_quay*.84),np.minimum(1,d2/10))
            foam[quay]=0.
            # Never write across the edge of an authored source page. Feather
            # the procedural treatment before its 6 m shared halo, so pinned
            # neighbours cannot cause a straight hard edge in fresh limestone.
            if PINNED.distance(box(x-GUTTER,z-GUTTER,x+SIZE+GUTTER,z+SIZE+GUTTER))<41:
                blend=np.clip((distance(PINNED,points(q))-6.)/29.,0.,1.)
                rr*=blend; ss*=blend; foam*=blend
                red=np.where(quay,red*blend,red)
            values[sel]=np.stack((red,rr,foam,ss),axis=1)
            px=np.rint(np.clip(values,0,1)*255).astype(np.uint8)
            # Drop empty pages; strip the unused distance field in empty areas.
            quay=((values[:,:,0]>.65)&(values[:,:,2]==0)&(h[area]>=0))
            if not np.any(px[:,:,1:]) and not quay.any():continue
            px[:,:,0][~np.any(px[:,:,1:],axis=2)&~quay]=0
            Image.fromarray(px).save(folder/name,optimize=True)
            parts+=sum(bool(np.any(px[z:z+137,x:x+137])) for z in range(0,SIZE,125) for x in range(0,SIZE,125))
            counts[name]=[int((px[:,:,c]>20).sum()) for c in (1,2,3)]+[int(quay.sum())];names.append(name)
    for name in old:
        if name not in names and name not in IMMUTABLE:
            (folder/name).unlink(missing_ok=True)
            (folder/(name+'.import')).unlink(missing_ok=True)
    for name in sorted(IMMUTABLE):
        a=np.asarray(Image.open(folder/name))
        parts+=sum(bool(np.any(a[z:z+137,x:x+137])) for z in range(0,SIZE,125) for x in range(0,SIZE,125))
    assert parts<=1024, 'one GL minimum array depth exceeded'
    meta.write_text(json.dumps(dict(pages=names,texel_counts=['rock','foam','sand','quay'],counts=counts),indent=2)+'\n')
    result=dict(pages=len(names),authored_pages=len(IMMUTABLE),packed_parts=parts,packed_layers=math.ceil(parts/4),rgba_gpu_mib=round(math.ceil(parts/4)*274*274*4/2**20,2))
    print('Pages:',result,flush=True)
    return result

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--audit',type=Path,required=True);ap.add_argument('--bake',action='store_true'); a=ap.parse_args()
    a.audit.mkdir(parents=True,exist_ok=True)
    lines,p,normal,ids,weights,label,evidence,source_label=classify()
    write_report(a.audit,lines,p,ids,weights,label,evidence,source_label)
    native=native_classification(p,source_label,game_contours());write_native_report(a.audit,native)
    if a.bake:
        b,r=build_rocks(native,keepouts());render=bake_pages(native,b)
        (a.audit/'bake.json').write_text(json.dumps(dict(geometry=r,render=render),indent=2)+'\n')


if __name__=='__main__':
    main()
