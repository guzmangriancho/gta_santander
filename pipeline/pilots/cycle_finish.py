"""Partition existing surface faces into cycleway red and white edge stripes.

No overlay, vertical shift or collision layer is added. Run on a clean source
checkout and a separate output checkout. Do not rebake or stack over a prior run.
"""
import argparse
import json
import struct
from collections import Counter
from pathlib import Path

import numpy as np
from shapely import get_parts, union_all
from shapely.affinity import affine_transform, translate
from shapely.geometry import Polygon, box, shape
from shapely.strtree import STRtree

from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import encode_chunks, read_chunks, subface

RED = [0.51, 0.105, 0.085, 1.0]
WHITE = [0.91, 0.92, 0.89, 1.0]
OFFROAD = {'sand', 'gravel', 'ground', 'dirt', 'mud', 'grass', 'fine_gravel', 'unpaved', 'earth', 'wood'}


def load_corridors(root, origin):
    src = root / 'datos_reales/vectorial/peatonal_osm.geojson'
    areas, ids, held = [], [], Counter()
    for feature in json.loads(src.read_text())['features']:
        p = feature['properties']
        if not (p.get('highway') == 'cycleway' or p.get('highway') in {'path','footway'} and p.get('bicycle') == 'designated' and p.get('segregated') == 'yes'):
            continue
        if any(p.get(k) not in (None, 'no', '') for k in ('bridge', 'tunnel')) or str(p.get('layer', '0')) not in ('0','None',''):
            held['grade_separated'] += 1
            continue
        if p.get('surface') in OFFROAD or p.get('segregated') == 'no' or p.get('cycleway') == 'crossing' or p.get('footway') == 'crossing':
            held['unpaved_shared_crossing'] += 1
            continue
        geom = affine_transform(shape(feature['geometry']), [1,0,0,-1,-origin[0],origin[1]])
        if geom.geom_type == 'LineString':
            try: width = float(str(p.get('width','2')).replace(',','.'))
            except ValueError: width = 2.
            width = max(.9,min(4.,width))
            geom = geom.buffer(width*.5,cap_style='flat',join_style='round',quad_segs=5)
        elif geom.geom_type not in ('Polygon','MultiPolygon'):
            held['unknown_geometry'] += 1
            continue
        if not geom.is_valid: geom=geom.buffer(0)
        if geom.area > .01:
            areas.append(geom); ids.append(p['osm_id'])
    return areas, ids, held


def whole_parts(g):
    return [s for s in get_parts(g) if s.geom_type=='Polygon' and s.area > 1.e-8]


def partition(faces, corridor, stripe):
    if not len(faces) or corridor.is_empty: return faces, Polygon(), [0.,0.,0.]
    coords = faces[:,:,[0,2]]
    lo,hi = coords.min(1),coords.max(1)
    x,z,X,Z = corridor.bounds
    ids = np.flatnonzero((hi[:,0]>=x)&(hi[:,1]>=z)&(lo[:,0]<=X)&(lo[:,1]<=Z)&(faces[:,:,4].min(1)>.60))
    keep = np.ones(len(faces),dtype=bool); add=[]; covered=[]; area=np.zeros(3)
    patches = [Polygon(xy) for xy in coords[ids]]
    keys = STRtree(patches).query(corridor, predicate='intersects') if patches else []
    for k in np.sort(keys):
        i = ids[k]
        face = faces[i]
        # Preserve zebra bars, special markings and non-deck surfaces.
        rgb = face[:,6:9]
        if float(rgb.max()) - float(rgb.min()) > .27: continue
        p=patches[k]
        if p.area <= 1.e-8 or not corridor.intersects(p): continue
        hit = p.intersection(corridor)
        if hit.area <= 1.e-8: continue
        # Existing vehicle decks are excluded upstream. Inside an already
        # accepted sidewalk deck the secondary GTAP is retired only if coplanar;
        # the caller prepares disjoint owned geometry for this mixed group.
        white = hit.intersection(stripe)
        red = hit.difference(white)
        rem = p.difference(hit)
        parts=[rem, red, white]
        if abs(sum(g.area for g in parts)-p.area) > 1.e-7: raise AssertionError('surface partition lost area')
        for gi,g in enumerate(parts):
            for pg in whole_parts(g):
                for tri in triangles(pg):
                    row=subface(face,tri)
                    if gi: row[:,6:10]= WHITE if gi==2 else RED
                    add.append(row)
                area[gi] += pg.area
        covered.append(hit); keep[i]=False
    if keep.all(): return faces,Polygon(),[0.,0.,0.]
    return np.concatenate([faces[keep],np.asarray(add).reshape(-1,3,10)]),union_all(covered, grid_size=.0001).buffer(0),area.tolist()


def deck_footprint(faces, corridor):
    if not len(faces) or corridor.is_empty:return Polygon()
    co=faces[:,:,[0,2]]; lo,hi=co.min(1),co.max(1); x,z,X,Z=corridor.bounds
    sel=(hi[:,0]>=x)&(hi[:,1]>=z)&(lo[:,0]<=X)&(lo[:,1]<=Z)&(faces[:,:,4].min(1)>.6)
    hits=[]
    for c in co[sel]:
        p=Polygon(c)
        if p.area>1.e-8 and p.intersects(corridor): hits.extend(whole_parts(p.intersection(corridor)))
    return union_all(hits, grid_size=.0001).buffer(0)


def replace_group(path, group, faces, source):
    raw=source.read_bytes(); off=12
    for i in range(4):
        start=off
        v,n=struct.unpack_from('<II',raw,off)
        off+=8+v*40+n*4
        if i==group:break
    tmp=path.with_suffix('.cycle-tmp')
    encode_chunks(tmp,[faces],b'GTAP',2,np.zeros(3))
    out=tmp.read_bytes()[12:]
    tmp.write_bytes(raw[:start]+out+raw[off:]); tmp.replace(path)


def run(base, out, selected):
    w='data/processed/world'; idx=json.loads((base/w/'world_index.json').read_text())
    areas, ids, held=load_corridors(base,idx['origin_e_n_m']); tree=STRtree(areas); report={}
    for c in idx['chunks']:
        if selected and c['id'] not in selected: continue
        x,z=c['center_world_xz']; win=box(x-250,z-250,x+250,z+250)
        candidates=tree.query(win.buffer(5),predicate='intersects')
        if not len(candidates): continue
        # Union before clipping to a tile. Do not create a white transverse
        # line at a cell boundary or across a seam between adjacent OSM ways.
        net=union_all([areas[i] for i in candidates]).buffer(.047).buffer(-.047)
        stripe=net.buffer(-.055).difference(net.buffer(-.161))
        # At a cycle junction the union removes internal edge lines.
        axis_by_id={ids[i]:areas[i] for i in candidates}
        local=translate(net.intersection(win),-x,-z)
        ls=translate(stripe.intersection(win),-x,-z)
        src=base/w/c['dir']; dst=out/w/c['dir']; rsrc=src/'roads_mesh.bin'; psrc=src/'pedestrian_mesh.bin';
        roads=read_chunks(rsrc,b'GTAR') if rsrc.exists() else [np.empty((0,3,10))]*4
        ped=read_chunks(psrc,b'GTAP')[0] if psrc.exists() else np.empty((0,3,10))
        vehicle=deck_footprint(np.concatenate(roads[:2]),local)
        # Preserve road paint and crossings. A bike track on a vehicle deck
        # needs separately verified offset and lane width; never infer it here.
        # When GTAP and sidewalk already overlap, do not introduce red there
        # until their vertical relationship has been verified and resolved.
        pdeck=deck_footprint(ped,local)
        sdeck=deck_footprint(roads[2],local)
        conflict=pdeck.intersection(sdeck)
        safe=local.difference(union_all([vehicle, conflict]))
        r,cov_r,ar=partition(roads[2],safe,ls)
        p,cov_p,ap=partition(ped,safe,ls)
        if out != base:
            if ar[1]+ar[2]>0: replace_group(dst/'roads_mesh.bin',2,r,rsrc)
            if ap[1]+ap[2]>0:
                tmp=dst/'pedestrian_mesh.cycle-tmp'; encode_chunks(tmp,[p],b'GTAP',2,np.zeros(3)); tmp.replace(dst/'pedestrian_mesh.bin')
        report[c['id']]={'ways':sorted(map(int,axis_by_id)), 'corridor_m2':round(local.area,2), 'red_m2':round(ar[1]+ap[1],2), 'white_m2':round(ar[2]+ap[2],2), 'vehicle_m2':round(vehicle.area,2), 'overlap_review_m2':round(conflict.area,2), 'no_surface_m2':round(safe.difference(union_all([cov_r,cov_p], grid_size=.0001).buffer(0)).area,2)}
    return {'source_eligible_ways':len(ids),'held':dict(held),'tiles':report}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--base',type=Path,required=True)
    cli.add_argument('--out',type=Path,required=True)
    cli.add_argument('--chunk',action='append')
    args=cli.parse_args()
    print(json.dumps(run(args.base.resolve(),args.out.resolve(),args.chunk),indent=2))
