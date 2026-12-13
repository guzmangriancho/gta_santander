"""Map-wide pavement candidate, from playable cells, closed urban blocks and real imagery."""
from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import struct

from affine import Affine
import numpy as np
from PIL import Image
from rasterio.features import rasterize
from scipy import ndimage as ndi
from shapely import STRtree, box, covers, distance, get_parts, points, polygonize, polygons, union_all
from shapely.geometry import LineString, Polygon

from costa_procedural import Raster, layer
from suelo_urbano_manzanas import BOUNDS as CENTRO, BANK_GARDEN, STREETS, ROOT, MATERIALS
from suelo_urbano_oeste import LAWNS
from suelo_urbano_pielagos import SITES, geometry
from suelo_urbano_pielagos_bordes import plaza_floor

WORLD = ROOT / 'data/processed/world'
OLD = MATERIALS / 'manzanas-mapa'
SIZE, HALO, CONTEXT = 500, 6, 56
GREEN = {'park','garden','playground','nature_reserve','grass','village_green','meadow',
         'forest','orchard','greenfield','recreation_ground','allotments','cemetery',
         'wood','scrub','wetland','beach','golf_course','pitch'}
IGNORED_SURFACES = {'grass','earth','ground','dirt','gravel','sand','unpaved','grass_paver'}


def draw(geoms, shape, tf):
    if not len(geoms):
        return np.zeros(shape, bool)
    return rasterize(((g, 1) for g in geoms), out_shape=shape, transform=tf,
                     dtype='uint8').astype(bool)


def filter_components(data, threshold):
    flags, _ = ndi.label(data)
    count = np.bincount(flags.ravel())
    return (flags > 0) & (count[flags] >= threshold)


def selected(tree, area):
    return tree.geometries[tree.query(area, predicate='intersects')]


def index():
    idx = json.loads((WORLD / 'world_index.json').read_text())
    assert idx['chunk_size_m'] == SIZE
    cells = {(c['cx'], idx['grid_size_x_y'][1] - 1 - c['cy']): c for c in idx['chunks']}
    x0, z0, *_ = idx['world_bounds_xz']
    return cells, x0, z0


def condes_native_deck(floor, planters):
    """Author override only in the known plaza, from finished GTAR deck faces."""
    chunk = WORLD / 'chunks/c_08_08'
    metadata = json.loads((chunk / 'road_graph.json').read_text())
    x, z = metadata['chunk_center_world_xz']
    data = (chunk / 'roads_mesh.bin').read_bytes()
    assert struct.unpack_from('<4sII', data) == (b'GTAR', 3, 4)
    pos = 12
    plazas = floor.union(planters)
    corridor = plazas.buffer(36.)
    parts = {0: [], 1: [], 2: []}
    for group in range(4):
        nv, ni = struct.unpack_from('<II', data, pos)
        pos += 8
        if group in parts and ni:
            vert = np.frombuffer(data, '<f4', nv * 3, pos).reshape(nv, 3)
            colors = np.frombuffer(data, '<f4', nv * 4, pos + nv * 24).reshape(nv, 4)
            idx = np.frombuffer(data, '<i4', ni, pos + nv * 40).reshape(-1, 3)
            colors_rgb = colors[:, :3]
            wanted = ([.73,.71,.67],) if group == 2 else ([.26,.27,.30], [.20,.21,.24])
            finished = np.any([np.isclose(colors_rgb, color, atol=.004).all(axis=1)
                               for color in wanted], axis=0)
            tri = vert[idx[np.all(finished[idx], axis=1)]]
            xz = tri[:, :, [0,2]] + np.array([x,z])
            lowx, lowz, highx, highz = corridor.bounds
            near = (xz[:,:,0].max(1)>lowx) & (xz[:,:,0].min(1)<highx)
            near &= (xz[:,:,1].max(1)>lowz) & (xz[:,:,1].min(1)<highz)
            parts[group].extend(polygons(xz[near]))
        pos += nv * 40 + ni * 4
    assert pos == len(data)
    deck = union_all(parts[0] + parts[1], grid_size=.002).intersection(corridor).difference(plazas.buffer(.20))
    assert not deck.is_empty and deck.area > 420.
    sidewalks=union_all(parts[2], grid_size=.002).intersection(corridor).difference(deck).difference(plazas)
    assert sidewalks.area > 85.
    return deck, sidewalks


def raster_coverage(g, size, transform):
    """Four samples per axis for authentic narrow deck edges and bends."""
    hi = draw([g], (size * 4,size * 4), transform * Affine.scale(.25))
    return hi.reshape(size,4,size,4).mean(axis=(1,3),dtype=np.float32)


def gather(cells):
    cat = STRtree([g.buffer(0) for g, _ in layer('edificios_catastro')])
    roads, buildings = [], []
    for c in cells.values():
        x, z = c['center_world_xz']
        folder = WORLD / c['dir']
        if c['road_edge_count']:
            for r in json.loads((folder / 'road_graph.json').read_text())['edges']:
                if r['structure'] != 'ground' or r['highway'] not in STREETS or r.get('surface') in IGNORED_SURFACES:
                    continue
                pts = [(x + a[0], z + a[2]) for a in r['spline_points_local']]
                if len(pts) >= 2:
                    roads.append(LineString(pts).buffer(float(r['width_m']) / 2, quad_segs=3))
        if c['building_count']:
            for b in json.loads((folder / 'buildings_and_pois.json').read_text())['buildings']:
                for p in b['parts']:
                    ring = p.get('outer_ring_local', [])
                    if len(ring) >= 3 and not p['is_ground_or_courtyard']:
                        buildings.append(Polygon([(x+a,z+d) for a,d in ring]).buffer(0))
    lines, plazas, preserves = [], [], []
    for g, t in layer('calles_osm'):
        if t.get('highway') in STREETS and t.get('tunnel') in (None,'','no') and t.get('bridge') in (None,'','no'):
            if g.geom_type in ('LineString','MultiLineString'):
                lines.append(g)
            elif t.get('highway') == 'pedestrian' and t.get('surface') not in IGNORED_SURFACES:
                plazas.append(g.buffer(0))
    for g, t in layer('peatonal_osm'):
        if g.geom_type not in ('Polygon','MultiPolygon'):
            continue
        protected = any(t.get(k) in GREEN for k in ('leisure','landuse','natural')) or t.get('surface') in IGNORED_SURFACES
        if protected:
            preserves.append(g.buffer(0))
        elif t.get('highway') == 'pedestrian' or t.get('place') == 'square':
            plazas.append(g.buffer(0))
    preserves += [Polygon([(-488+x/8,88+z/8) for x,z in ring]) for ring in BANK_GARDEN]
    preserves += [Polygon([(u-2250,v-70) for u,v in ring]) for ring in LAWNS]
    for site in SITES:
        _, grass, *_ = geometry(site)
        preserves += list(get_parts(grass))
        preserves += [box(*b) for b in SITES[site].get('curated', ())]
    # Authored landscape at Pereda, and airport airfield and runway.
    # Pereda polygon avoids blocking the northern building frontages.
    preserves += [Polygon([(-430,70),(-388,56),(-118,31),(-69,51),(-99,223),(-452,224)]),
                  Polygon([(x,z) for x,_,z in json.loads((WORLD/"airport.json").read_text())["aerodrome_perimeter"]]).buffer(5)]
    floor, planters = plaza_floor()
    assembled = union_all(lines)
    blocks = []
    for block in get_parts(polygonize(list(get_parts(assembled)))):
        if not 90 <= block.area <= 64000:
            continue
        hits = selected(cat, block)
        if not len(hits):
            continue
        fraction = union_all(hits).intersection(block).area / block.area
        if fraction >= .18 and fraction * block.area >= 110.:
            blocks.append(block)
    print('source',len(roads),'compiled roads',len(buildings),'compiled building parts',len(blocks),'dense enclosed blocks',flush=True)
    return tuple(STRtree(g) for g in (roads,buildings,blocks,plazas,preserves)), floor, planters, condes_native_deck(floor, planters)



# Barrio Monte-Somo at El Mazuco, IGN PNOA August 2023. Trace in
# orthophoto pixels (EPSG:25830, bbox 440670,4811472,440749,4811544,
# 0.1 m/sample). Only the paved roadside strip is restored. The ground
# layer stays a simple base: vegetation silhouettes in the photo (the
# hedge) are objects placed on top, never a reason to cut ground material.
SOMO_VERGE = [(158,380),(193,358),(241,338),(282,318),(311,312),(314,324),
              (291,338),(270,350),(240,363),(215,376),(177,393)]

# Overlap the native sidewalk edge with the paved access on the parcel side.
# This is the narrow gap between both surfaces, not a change to the parcel.
SOMO_SIDEWALK_JOIN = Polygon([(177,351),(324,272),(347,265),(346,293),(181,372)])


def somo_pavement(proposed, asphalt, x, z):
    u, v = (x-5478.)*10., (z-896.)*10.
    near = (u>=153)&(u<=352)&(v>=260)&(v<=402)
    if not near.any():
        return
    sample = points(u[near], v[near])

    def weight(trace):
        shape = Polygon(trace)
        return np.where(covers(shape,sample),1.,np.clip(1.-distance(shape,sample)/5.,0.,1.))

    add = weight(SOMO_VERGE) * (1.-asphalt[near]/255.)
    join = np.clip(1.-distance(SOMO_SIDEWALK_JOIN,sample)/5.,0.,1.)
    proposed[near] = np.rint(np.maximum.reduce([proposed[near],230.*add,255.*join])).astype(np.uint8)



# Somo town centre: the open paved courtyard between two apartment blocks.
# Georeferenced PNOA crop, EPSG:25830 bbox 439683.55,4811324,440196.45,4811674;
# 850 x 580 pixels. Stop at the planted area east of the courtyard.
SOMO_COURT = Polygon([(337,397),(352,377),(369,371),(401,354),
                      (412,352),(443,377),(425,384),(395,395),(365,410),(334,420)])


def somo_courtyard(proposed, protect, asphalt, x, z):
    u, v = (x-4748.)*(580./350.)+425., (z-941.)*(580./350.)+290.
    near = (u>=331)&(u<=446)&(v>=349)&(v<=423)&~protect
    if not near.any():
        return
    sample = points(u[near], v[near])
    cover = np.clip(1.-distance(SOMO_COURT,sample)/2.,0.,1.)
    proposed[near] = np.rint(np.maximum(proposed[near],255.*cover*(1.-asphalt[near]/255.))).astype(np.uint8)


def generate(cells, x0, z0, trees, floor, planters, condes, out, selected_cells):
    pnoa = Raster('ortofoto_ref_continuo.tif')
    height = Raster('mdt05_continuo.tif')
    p = CONTEXT
    n = SIZE + 2*p
    step = np.arange(n,dtype=np.float32)+.5
    outputs, metrics = {}, Counter()
    for ix, iz in selected_cells:
        a,b=x0+ix*SIZE,z0+iz*SIZE
        work=box(a-p,b-p,a+SIZE+p,b+SIZE+p)
        features=[selected(tree,work) for tree in trees]
        if not any(len(features[i]) for i in (1,2,3)):
            metrics['cells_without_buildings_or_plazas'] += 1
            continue
        tf=Affine(1,0,a-p,0,1,b-p)
        road,roof,block,plaza,protect=(draw(g,(n,n),tf) for g in features)
        x,z=np.meshgrid(a-p+step,b-p+step)
        world=np.stack((x,z),axis=-1); rgb=pnoa.read(world)
        elev=height.read(world)[...,0]
        red,green,blue=rgb.transpose(2,0,1)
        bright=rgb.mean(axis=2); chroma=rgb.max(axis=2)-rgb.min(axis=2)
        photo_valid=(bright>38.)&(bright<245.)
        planted=((green-red>3)&(green-blue>7))|((green-blue>12)&(green>red*.95)&(bright<142))
        gray=(bright>62)&(bright<228)&(chroma<24)&(green-red<7)&~roof
        vegetation=ndi.gaussian_filter(planted.astype('f4'),2.9)
        ground_gray=ndi.gaussian_filter(gray.astype('f4'),2.1)
        d_roof=ndi.distance_transform_edt(~roof) if roof.any() else np.full(roof.shape,1000.)
        d_road=ndi.distance_transform_edt(~road) if road.any() else np.full(road.shape,1000.)
        density=ndi.uniform_filter(roof.astype('f4'),size=49)
        near_urban=(d_roof<26)&(d_road<25)&(density>.075)
        # For open blocks, require either an actual continuous building edge
        # or positive orthophoto evidence next to both streets and buildings.
        apron=near_urban&((ground_gray>.23)&(vegetation<.48)|((d_roof<4)&(density>.15)&(vegetation<.44)))
        street_shoulder=(d_road<4.4)&(d_roof<25)&(density>.08)&(vegetation<.56)
        confirmed_green=(vegetation>.59)&(ground_gray<.24)&(d_roof>2.0)&(d_road>2.2)
        confirmed_green=filter_components(confirmed_green,30)
        seed=(block|apron|street_shoulder|plaza)&~protect&~confirmed_green
        patch=ndi.gaussian_filter(seed.astype('f4'),1.05)
        cover=np.clip((patch-.20)/.59,0.,1.)
        cap=photo_valid&(elev>.95)&~protect&~confirmed_green
        cover*=cap
        # Roads use their own ground finish, including the intermediate LOD.
        road_ground=road&(block|(ndi.maximum_filter(cover,size=21)>.55))&(elev>1.2)&~protect
        cover[road_ground]=0.
        road_alpha=np.clip((ndi.gaussian_filter(road_ground.astype('f4'),.63)-.12)/.76,0.,1.)
        # Retain checked pilot polygons on the play areas of the two controls.
        # New coverage is evaluated by the same rule outside these reserves.
        for spec in SITES.values():
            hx0,hz0,hx1,hz1=spec['bounds']
            if not work.intersects(box(*spec['bounds'])):
                continue
            reserve=(x>=hx0)&(x<hx1)&(z>=hz0)&(z<hz1)
            cover[reserve]=0.
        if work.intersects(floor):
            beds=draw([planters],(n,n),tf)
            hard_floor=draw([floor],(n,n),tf)
            cover=np.maximum(cover,ndi.gaussian_filter(hard_floor.astype('f4'),.78))
            cover[beds]=0.
            condes_deck, condes_walk = condes
            actual_deck=raster_coverage(condes_deck,n,tf)
            actual_walk=raster_coverage(condes_walk,n,tf)
            # Stay opaque next to the island. Fade the exact-mesh supplement only
            # beyond it to avoid introducing a hard artificial road endpoint.
            plaza_distance=ndi.distance_transform_edt(~draw([floor.union(planters)],(n,n),tf))
            blend=np.clip((35.-plaza_distance)/12.,0.,1.)
            cover=np.maximum(cover,actual_walk*blend)
            cover[beds]=0.
            road_alpha=np.maximum(road_alpha,actual_deck*blend)
            road_alpha[hard_floor|beds]=0.
        # Do not carry masks across into map cells without a playable surface.
        for dz, span_z in ((-1,z<b),(0,(z>=b)&(z<b+SIZE)),(1,z>=b+SIZE)):
            for dx, span_x in ((-1,x<a),(0,(x>=a)&(x<a+SIZE)),(1,x>=a+SIZE)):
                if (ix+dx,iz+dz) not in cells:
                    cut=span_x&span_z
                    cover[cut]=0.
                    road_alpha[cut]=0.
        src=OLD/f'{ix:02}_{iz:02}.png'
        prior=np.zeros((512,512),dtype=np.uint8)
        if src.exists(): prior=np.array(Image.open(src).convert('L'))
        mask=slice(p-HALO,p+SIZE+HALO)
        proposed=np.rint(cover[mask,mask]*255).astype(np.uint8)
        yy,xx=z[mask,mask],x[mask,mask]
        # Evaluate shared world samples in both pages so the halo stays seamless.
        if ix == 40 and iz in (9, 10):
            asphalt = np.rint(road_alpha[mask,mask]*255).astype(np.uint8)
            somo_pavement(proposed, asphalt, xx, yy)
        if (ix, iz) == (38, 10):
            asphalt = np.rint(road_alpha[mask,mask]*255).astype(np.uint8)
            somo_courtyard(proposed, protect[mask,mask], asphalt, xx, yy)
        old_area=(prior>127)
        u0,v0,u1,v1=CENTRO
        center=(xx>=u0)&(xx<u1)&(yy>=v0)&(yy<v1)
        if center.any():
            center_atlas=np.array(Image.open(MATERIALS/'atlas-centro-manzanas.png').convert('L'))
            rr,cc=center_atlas.shape
            i=np.clip(((xx-u0)*cc/(u1-u0)).astype(int),0,cc-1)
            j=np.clip(((yy-v0)*rr/(v1-v0)).astype(int),0,rr-1)
            old_area=np.where(center,center_atlas[j,i]>127,old_area)
        edge=slice(HALO,-HALO)
        # Baseline remains visible on the comparison; do not silently count it as new coverage.
        active=(proposed>127)[edge,edge]; existing=old_area[edge,edge]
        stats={'paved_before':int(existing.sum()),'candidate':int(active.sum()),'candidate_added':int((active&~existing).sum()),
               'old_not_in_candidate':int((existing&~active).sum()),'known_green_m2':int(protect[p:p+SIZE,p:p+SIZE].sum()),
               'visible_road_footprint':int((road_alpha[p:p+SIZE,p:p+SIZE]>.5).sum())}
        metrics.update(stats)
        outputs[f'{ix:02}_{iz:02}']=stats
        if proposed.any() or road_alpha[mask,mask].any():
            Image.fromarray(proposed).save(out/f'{ix:02}_{iz:02}.png')
            Image.fromarray(np.rint(road_alpha[mask,mask]*255).astype('uint8')).save(out/f'{ix:02}_{iz:02}-road.png')
            Image.fromarray(np.stack((proposed,np.rint(road_alpha[mask,mask]*255).astype('uint8'),np.zeros_like(proposed)),axis=-1),mode='RGB').save(out/f'{ix:02}_{iz:02}-packed.png',optimize=True)
        if (ix,iz) in {(8,8),(8,11),(28,8),(29,8),(25,7),(26,8),(31,6),(42,13)}:
            im=rgb[mask,mask].astype('uint8')
            on=proposed>127; added=on&~old_area; overlap=on&old_area; dropped=old_area&~on
            im[added]=(im[added]*.65+[150*.35,65*.35,210*.35]).astype('uint8')
            im[overlap]=(im[overlap]*.65+[20*.35,190*.35,205*.35]).astype('uint8')
            im[dropped]=(im[dropped]*.7+[240*.3,154*.3,30*.3]).astype('uint8')
            Image.fromarray(im).save(out/f'{ix:02}_{iz:02}-overlay.png')
        if len(outputs)%40==0: print('evaluated',len(outputs),dict(metrics),flush=True)
    metrics['playable_total']=len(cells)
    metrics['cells_with_source_evaluated']=len(outputs)
    metrics['cells_with_candidate']=sum(s['candidate']>0 for s in outputs.values())
    (out/'report.json').write_text(json.dumps({'total':metrics,'cells':outputs},indent=2)+'\n')
    print('RESULT',dict(metrics),flush=True)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('out',type=Path)
    parser.add_argument('--sample',action='store_true')
    parser.add_argument('--offset',type=int,default=0)
    parser.add_argument('--count',type=int,default=429)
    args=parser.parse_args()
    args.out.mkdir(parents=True,exist_ok=True)
    cells,x0,z0=index()
    trees,floor,planters,condes=gather(cells)
    brief = [(8,8),(8,11),(28,8),(29,8),(25,7),(26,8),(31,6),(42,13)]
    choices = sorted(cells)[args.offset:args.offset + args.count] if not args.sample else [c for c in brief if c in cells]
    generate(cells,x0,z0,trees,floor,planters,condes,args.out,choices)


if __name__=='__main__':
    main()
