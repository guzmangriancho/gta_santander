"""Conservative narrow links, anchored by a mapped hard path and a paved deck.

The caller supplies a verified survey window around a mismatch. Other cells,
water, marked roads, trees supplied from the survey and structural patches
are outside the operation. Uses native triangulated terrain, not a plane.
"""
import argparse
import json
from pathlib import Path

import numpy as np
from shapely import union_all, segmentize
from shapely.geometry import LineString, Point, box

from pipeline.pavement_blocks import layer, meet, cut, top_plan, contour_dry, SIDEWALK
from pipeline.pilots.cycle_finish import replace_group
from pipeline.src.urban_boolean import _emit_boolean_surface
from pipeline.tunnels.mesh_io import read_chunks

HARD = {'paving_stones','sett','concrete','cobblestone','concrete:plates','asphalt'}


def run(root, window, anchors, trees, observed_links, apply):
    wd=root/'data/processed/world'; idx=json.loads((wd/'world_index.json').read_text()); report={}
    paths=[]; protection=[]
    for g,p in layer(root,'peatonal_osm',idx):
        if not g.intersects(window):continue
        if p.get('highway')=='steps' or any(p.get(k) not in ('',None,'no') for k in ('tunnel','bridge')):
            protection.append(g.buffer(1.4)); continue
        if p.get('surface') not in HARD or p.get('highway') not in {'footway','path','pedestrian'} or g.geom_type not in {'LineString','MultiLineString'}:continue
        try: width=float(p.get('width',2.))
        except (ValueError,TypeError): width=2.
        paths.append(g.buffer(max(.6,min(1.4,width*.5)),cap_style='round'))
    # Surveyed connectors are short additions joining mapped paths through
    # a verified apron, never a licence to fill the entire ortho polygon.
    mapped=union_all(paths,grid_size=.004)
    for item in observed_links:
        trace=LineString(item['points_xz'])
        if trace.length>9. or not mapped.buffer(.6).covers(Point(trace.coords[0])):
            raise ValueError('link must start on a mapped hard path and be <=9m')
        paths.append(trace.buffer(float(item['width_m'])*.5,cap_style='round'))
    trace=meet(union_all(paths,grid_size=.004),window)
    if trace.is_empty:return report
    reject=union_all(protection+[Point(x,z).buffer(radius) for x,z,radius in trees],grid_size=.004)
    for c in idx['chunks']:
        x,z=c['center_world_xz']; at=np.array([x,z]); core=box(x-250,z-250,x+250,z+250)
        patch=meet(trace,core)
        if patch.is_empty:continue
        d=wd/c['dir']; file=d/'roads_mesh.bin'; pf=d/'pedestrian_mesh.bin';
        if not file.exists(): continue
        roads=read_chunks(file,b'GTAR'); ped=read_chunks(pf,b'GTAP')[0] if pf.exists() else np.empty((0,3,10))
        sidewalk=top_plan(roads[2],at,window)
        if sidewalk.is_empty:continue
        mask=union_all([top_plan(np.concatenate([roads[0],roads[1],roads[3],ped]),at,window),sidewalk,reject],grid_size=.004)
        # Reference links must remain close to an existing sidewalk and to
        # an independently confirmed endpoint. Do not fill the rest of a block.
        allowed=meet(sidewalk.buffer(4.5),union_all([Point(a).buffer(5.) for a in anchors],grid_size=.004))
        patch=cut(meet(patch,allowed),mask)
        if (d/'terrain_contour.bin').exists():patch=meet(patch,contour_dry(d,at,core))
        if patch.area<.02:continue
        hm=np.fromfile(d/'terrain_heightmap.bin','<f4').reshape(101,101)
        v,n,colors,ids=[],[],[],[]
        _emit_boolean_surface(segmentize(patch,1.),x-250,z-250,x+250,z+250,x,z,hm,5.,.235,SIDEWALK,v,n,colors,ids,force_5m_all=True)
        if not ids:continue
        ext=np.c_[v,n,colors][np.asarray(ids).reshape(-1,3)]
        if min(ext[:,:,1].ravel())<1.:continue
        if apply:replace_group(file,2,np.concatenate([roads[2],ext]),file)
        report[c['id']]={'m2':round(patch.area,3),'faces':len(ext)}
    return report


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--survey',type=Path,required=True);p.add_argument('--write',action='store_true');a=p.parse_args();r=json.loads(a.survey.read_text());print(json.dumps(run(a.root,box(*r['bounds_xz']),r['anchors_xz'],r['protected_trees_xz_radius'],r.get('observed_links',[]),a.write),indent=2))
