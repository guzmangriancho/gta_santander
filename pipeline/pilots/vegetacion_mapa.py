"""Review canopy supported by both historical PNOA-LiDAR and recent imagery.

Scene models represent masses and approximate height, not measured species,
trunks, or an inventory of trees. Missing data and uncertain cases stay empty.
"""
from __future__ import annotations

import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import struct

import numpy as np
import rasterio
from affine import Affine
from rasterio.enums import Resampling
from rasterio.warp import reproject
from scipy import ndimage as ndi
from shapely import Point, STRtree, box
from PIL import Image

from costa_procedural import ROOT, WORLD, ORIGIN, Raster, layer
from suelo_urbano_mapa import index, gather, draw, selected, IGNORED_SURFACES

STEP, SIDE, HALO = 2.5, 200, 12
VEG_ASSET = re.compile(r'arbol|palmera|pino|maple|linden|roble|casta[ñn]|veget|tilo|olivo|cipres|seto|arbusto|shrub|abedul|haya|eucalipto|aliso|avellano|pinonero')
# La Magdalena uses the same geometry, paving, and existing-tree guards as
# the rest of the map. A coarse historic exclusion masked valid canopy.
CURATED = ((-452,31,-65,228), (-10533,1774,-10453,1850))


def exclusions():
    trees = []
    roads_width = {'trunk':8.,'primary':7.,'secondary':6.,'tertiary':5.5,'residential':4.,'service':3.1,
        'unclassified':3.5,'living_street':3.5,'footway':1.55,'steps':2.,'path':1.4,'track':2.7,'cycleway':1.8}
    for g, t in layer('calles_osm'):
        if t.get('tunnel') not in (None,'','no') or t.get('bridge') not in (None,'','no'):
            continue
        width = roads_width.get(t.get('highway'))
        if width is None:
            continue
        trees.append(g.buffer(width,quad_segs=3))
    for g,t in layer('peatonal_osm'):
        if t.get('natural') in {'beach','water','wetland','sand'} or t.get('leisure') in {'pitch','playground'}:
            trees.append(g.buffer(3,quad_segs=2))
        if t.get('highway') in ('pedestrian','steps') and t.get('surface') not in IGNORED_SURFACES:
            trees.append(g.buffer(1.4,quad_segs=2))
    trees += [g.buffer(7,quad_segs=3) for g,_ in layer('costa_osm')]
    trees += [box(*b) for b in CURATED]
    perim = json.loads((WORLD/'airport.json').read_text())['aerodrome_perimeter']
    from shapely import Polygon
    trees.append(Polygon([(x,z) for x,_,z in perim]).buffer(8.))
    count = 0
    for path in sorted((ROOT/'assets/mapa/zonas').rglob('objetos.json')):
        for item in json.loads(path.read_text()).get('items',[]):
            pos = item.get('pos_xz')
            if isinstance(pos,list) and len(pos)==2 and VEG_ASSET.search(str(item.get('asset_id','')).lower()):
                value = item.get('scale',1.)
                scale=max(map(float,value)) if isinstance(value,list) else float(value)
                radius = np.clip(scale*4.8,3.5,10.)
                trees.append(Point(*pos).buffer(radius,quad_segs=4)); count += 1
    print('existing trees explicitly excluded',count,flush=True)
    return STRtree(trees)


def full_heights(path, x0, z0, nx, nz):
    # Native unmerged windows can be passed independently; warp exactly once
    # into the 2.5 m EPSG:25830 analysis grid, respecting metadata end to end.
    tf = Affine(STEP,0,x0+ORIGIN[0],0,-STEP,ORIGIN[1]-z0)
    dest = np.full((nz*SIDE,nx*SIDE),-9999,np.int16)
    extents = []
    for source in path:
        with rasterio.open(source) as r:
            assert r.crs.to_epsg() in (3042,25830)
            assert r.count==1 and all(2.45<abs(d)<2.60 for d in r.res)
            reproject(rasterio.band(r,1),dest,dst_transform=tf,dst_crs='EPSG:25830',dst_nodata=-9999,
                      init_dest_nodata=False,resampling=Resampling.nearest)
            extents.append({'filename':source.name,'bounds':list(r.bounds),'sha256':sha256(source.read_bytes()).hexdigest()})
    return np.pad(dest,HALO,constant_values=-9999),extents


def terrain_cache(chunk):
    data=(WORLD/chunk['dir']/'terrain_mesh.bin').read_bytes()
    return np.frombuffer(data,'<f4',101*101*3,16).reshape(101,101,3)[...,1]


def triangle(h,x,z,step):
    ax,az=x/step,z/step; i,j=min(int(ax),h.shape[1]-2),min(int(az),h.shape[0]-2)
    u,v=ax-i,az-j; a,b,c,d=h[j:j+2,i:i+2].ravel()
    return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))


def point_ground(h,x,z):
    i,j=min(int(x/5),99),min(int(z/5),99)
    g=np.ptp(h[max(0,j-1):j+3,max(0,i-1):i+3])
    return triangle(h,x,z,5),triangle(h[::2,::2],x,z,10),float(g)


def safe_coverage(raw, rgb, terrain, forbidden):
    red, green, blue = rgb.transpose(2,0,1)
    bright=rgb.mean(axis=2)
    usable=(bright>18)&(bright<236)
    vegetation=usable&((green>red+1.)&(green>blue+4.) | (green>blue+8.)&(green>red*.96)&(bright<138.))
    greenness=ndi.gaussian_filter(vegetation.astype(np.float32),1.1)
    plausible=(raw>=3)&(raw<=41)&(terrain>2.6)
    support=ndi.uniform_filter(plausible.astype(np.float32),size=3)
    direct=(raw>=4)&plausible&(support>.43)&(greenness>.47)&~forbidden
    # Dark cores may survive only inside a cluster with real height and green
    # corroboration on the edges. Require two local clues; do not seed isolated shadows.
    compact=ndi.uniform_filter((raw>=5).astype(np.float32),size=5)
    within_green=ndi.gaussian_filter(greenness,3.0)
    enclosed=ndi.distance_transform_edt(~direct)<=5.0 if direct.any() else np.zeros_like(direct)
    shaded=(bright>18)&(bright<111)&(blue<=green+5.)&(red<=green+9.)
    canopy=direct|((raw>=5)&plausible&(compact>.57)&(within_green>.17)&enclosed&shaded&~forbidden)
    dense=ndi.uniform_filter(canopy.astype(np.float32),size=9)
    return plausible,usable,canopy,dense,greenness


def forest_surface(raw, rgb, terrain, forbidden, forest):
    # Polygon is a search window, never a paint bucket. Dark rough continuous
    # crowns can corroborate woodland at sites with missing modeled heights.
    from scipy.ndimage import uniform_filter, distance_transform_edt
    r,g,b=rgb.transpose(2,0,1)
    shade=(rgb.mean(2)>18)&(rgb.mean(2)<96)&(r<g+12)&(b<g+9)
    brightness=rgb.mean(2).astype(np.float32)
    local=uniform_filter(brightness,5)
    rough=np.sqrt(np.maximum(0,uniform_filter(brightness**2,5)-local**2))
    crown=shade & (uniform_filter(shade.astype(np.float32),9)>.61) & (uniform_filter((rough>4).astype(np.float32),7)>.34)
    # Exclude mapped open ground plus an extra metre from visible light gaps.
    visible_clear=(brightness>126)&(uniform_filter((brightness>126).astype(np.float32),5)>.44)
    interior=distance_transform_edt(forest)>=2 if forest.any() else forest
    ok=interior & crown & ~visible_clear & (terrain>2.8) & ~forbidden
    # Sparse measured corroboration locates a woodland patch, not individual trees.
    # The ortho-only interior uses the height typical of the supported patch; it
    # is separately counted in the manifest as inferred canopy, never a survey.
    good=forest&(raw>=5)&(raw<=30)&crown
    sample=raw[good]
    if sample.size<25:return np.zeros_like(ok),np.zeros_like(brightness)
    typical=float(np.clip(np.median(sample),8.,16.))
    return ok,np.where((raw>=5)&(raw<=30),raw,typical)


def main():
    parse=argparse.ArgumentParser(description=__doc__)
    parse.add_argument('output',type=Path);parse.add_argument('rasters',nargs='+',type=Path)
    parse.add_argument('--forest',type=Path)
    args=parse.parse_args(); out=args.output; out.mkdir(parents=True,exist_ok=True)
    cells,x0,z0=index(); width=max(x for x,z in cells)+1; depth=max(z for x,z in cells)+1
    windows,extents=full_heights(args.rasters,x0,z0,width,depth)
    orth,mdt=Raster('ortofoto_ref_continuo.tif'),Raster('mdt05_continuo.tif')
    (roads,roofs,*_),*__=gather(cells)
    no_tree=exclusions()
    if args.forest:
        from shapely.geometry import shape
        forest_tree=STRtree([shape(f['geometry']) for f in json.loads(args.forest.read_text())['features']])
        dune_tree=STRtree([shape(f['geometry']).buffer(0.5) for f in json.loads((ROOT/'datos_reales/vectorial/liencres_arena_osm.geojson').read_text())['features']])
    else:
        forest_tree, dune_tree = STRtree([]), STRtree([])
    records,totals,pages={},Counter(),{}
    candidate=[]; n=SIDE+2*HALO; core=(slice(HALO,-HALO),)*2
    step=(np.arange(n,dtype=np.float32)-HALO+.5)*STEP
    for (cx,cz),chunk in sorted(cells.items()):
        a,b=x0+cx*500,z0+cz*500
        raw=windows[cz*SIDE:cz*SIDE+n,cx*SIDE:cx*SIDE+n]
        nx,nz=np.meshgrid(a+step,b+step); where=np.stack((nx,nz),axis=-1)
        source=raw[core]; terrain=mdt.read(where)[...,0]
        valid_land=terrain[core]>2.6
        cover=(source!=-9999)&valid_land
        t=Counter(land_samples=int(valid_land.sum()),height_covered=int(cover.sum()))
        if not (cover&(source>=4)).any() and len(forest_tree.query(box(a,b,a+500,b+500),predicate='intersects'))==0:
            records[cx,cz]=t; totals.update(t)
            continue
        tf=Affine(STEP,0,a-HALO*STEP,0,STEP,b-HALO*STEP)
        area=box(a-HALO*STEP,b-HALO*STEP,a+500+HALO*STEP,b+500+HALO*STEP)
        planted=orth.read(where)
        block=draw(selected(no_tree,area),(n,n),tf)
        hard=draw(selected(roofs,area),(n,n),tf)|draw(selected(roads,area),(n,n),tf)
        block |= ndi.maximum_filter(hard,size=3)
        dune=draw(selected(dune_tree,area),(n,n),tf)
        forest=draw(selected(forest_tree,area),(n,n),tf)
        # Dune forest can abut the beach, but the mapped exposed dune stays clear.
        block |= dune
        plausible,usable,canopy,dense,green=safe_coverage(raw,planted,terrain,block)
        normalized=ndi.gaussian_filter(np.where(canopy,raw,0).astype(np.float32),.7) / np.maximum(ndi.gaussian_filter(canopy.astype(np.float32),.7),.05)
        idx=f'{cx:02}_{cz:02}'; maskfile=ROOT/'game/pilot_coastal_materials/pavimento-mapa'/f'{idx}.png'
        paved=np.zeros((SIDE,SIDE),dtype=bool)
        if maskfile.exists():
            render_mask=np.array(Image.open(maskfile))[...,0]
            paved=render_mask[np.ix_((np.arange(SIDE)*STEP+7).astype(int),(np.arange(SIDE)*STEP+7).astype(int))]
            paved=paved >= 180
            canopy[core] &= ~paved
        t.update(photo_height_overlap=int((cover&usable[core]).sum()), lidar_high=int(plausible[core].sum()), supported=int(canopy[core].sum()))
        records[cx,cz]=t; totals.update(t)
        yy,xx=np.where(canopy[core])
        for j,i in zip(yy,xx):
            jh,ih=j+HALO,i+HALO
            h=float(normalized[jh,ih]); d=float(dense[jh,ih]); g=float(green[jh,ih]);
            if h<4.1 or not (d>.20 or raw[jh,ih]>=np.max(raw[jh-1:jh+2,ih-1:ih+2])):
                continue
            candidate.append((cx,cz,int(i),int(j),round(h,3),round(d,3),round(g,3),False))
        if forest.any():
            filled, estimated=forest_surface(raw,planted,terrain,ndi.maximum_filter(block,size=3),forest)
            added=filled[core]&~paved&~canopy[core]
            density=ndi.uniform_filter(filled.astype(np.float32),size=11)
            for j,i in zip(*np.where(added)):
                jh,ih=j+HALO,i+HALO
                candidate.append((cx,cz,int(i),int(j),float(estimated[jh,ih]),float(density[jh,ih]),float(green[jh,ih]),True))
        if (cx,cz) in ((8,11),(11,8),(15,10),(31,3),(40,10),(30,8)):
            rgb=planted[core].astype('uint8'); rgb[canopy[core]]=(rgb[canopy[core]]*.60+(24,98,36)).clip(0,255)
            Image.fromarray(rgb).save(out/f'{idx}-cross-check.jpg',quality=92)
    # Strongest supported positions win. This step is only a proximity
    # filter; scene placement will vary orientation and model footprint.
    grid={}; ordered=sorted(candidate,key=lambda t: (t[7],-float(t[4])-.9*t[5]-.45*t[6],t[1],t[0],t[3],t[2]))
    physical={}; totalrows=0
    for cx,cz,i,j,h,d,g,inferred in ordered:
        u,v=cx*SIDE+i,cz*SIDE+j
        # Woodland spacing is a visual proxy for continuous canopy rather than a stem count.
        if inferred and len(pages.get((cx,cz),()))>=1100:
            continue
        interval=float(np.clip(10.4+.10*h+.5*d,11.0,13.5) if inferred else np.clip(4.4+.19*h+1.8*d,5.5,11.))
        is_close=any((du*STEP)**2+(dv*STEP)**2 < max(interval,other)**2
          for dv in range(-5,6) for du in range(-5,6) if (other:=grid.get((u+du,v+dv))) is not None)
        if is_close:
            continue
        a,b=(i+.5)*STEP,(j+.5)*STEP
        key=(cx,cz); heights=physical.get(key)
        if heights is None:
            heights=terrain_cache(cells[key]); physical[key]=heights
        y,ymid,slope=point_ground(heights,a,b)
        if y<=2.6 or ymid<=2.6 or abs(ymid-y)>.65 or slope>9.5:
            continue
        grid[u,v]=interval
        row=(round(a-250,2),round(y,2),round(b-250,2),round(min(26.,h),1),round(-(.05+d) if inferred else d,2),round(ymid,2))
        pages.setdefault(key,[]).append(row);totalrows+=1
        if inferred:
            totals['forest_inferred_instances']+=1
            records[key]['forest_inferred_instances']+=1
    for key,rows in sorted(pages.items()):
        cx,cz=key; path=out/f'{cx:02}_{cz:02}.bin'
        rows.sort()
        with path.open('wb') as f:
            f.write(struct.pack('<4sI',b'GTAV',len(rows)))
            for row in rows:
                f.write(struct.pack('<6f',*row))
        records[key]['instances']=len(rows)
    report={'totals':dict(totals,playable_tiles=len(cells),candidate_tiles=len(pages),candidate_instances=totalrows,
        tiles_height_raster_incomplete=int(sum(t['land_samples']>0 and t['height_covered']<t['land_samples']*.95 for t in records.values())),
        tiles_with_land_no_candidate=int(sum(t['land_samples']>0 and t['instances']==0 for t in records.values())),
        tiles_without_high_land=int(sum(t['land_samples']==0 for t in records.values()))),
        'raster_windows':extents,'cells':{f'{x:02}_{z:02}':row for (x,z),row in records.items()}}
    (out/'canopy-coverage.json').write_text(json.dumps(report,indent=2)+'\n')
    print('RESULT',report['totals'],flush=True)


if __name__=='__main__':
    main()
