"""Audit/trim generated sidewalk tops where they cover a native same-grade road.

Only process known physical-pavement outputs over their pristine pre-expansion
base. The road and markings groups are byte-identical on output. Height tests
are made over the entire overlap polygon, not just its centroid.
"""
import argparse
from collections import Counter
import json
from pathlib import Path

import numpy as np
from shapely import STRtree, get_parts, union_all
from shapely.geometry import Polygon

from pipeline.pilots.cycle_finish import replace_group
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import read_chunks, subface


def key(a):
    return np.around(a, decimals=4).astype('<f4').tobytes()


def height_plane(face):
    return np.linalg.solve(np.c_[face[:,0],face[:,2],np.ones(3)],face[:,1])


def trim(road_faces, sidewalk, prior):
    indexes, polys, planes = [], [], []
    for i,f in enumerate(road_faces):
        if min(f[:,4]) < .60: continue
        xy=f[:,[0,2]]; p=Polygon(xy)
        if not p.is_valid or p.area < 1.e-8: continue
        indexes.append(i); polys.append(p); planes.append(height_plane(f))
    tree=STRtree(polys); original=Counter(key(a) for a in prior); keep=[]; edited=0; removed=0.; grade_separated=0.
    for f in sidewalk:
        k=key(f)
        if original[k] > 0:
            original[k] -= 1; keep.append(f); continue
        # Exclude the vertical walls and different finishes. This is a cap
        # removal, not a recipe to rewrite the older curb or a cycle deck.
        if min(f[:,4]) < .60 or not np.allclose(f[:,6:9],[.73,.71,.67],atol=.005):
            keep.append(f); continue
        p=Polygon(f[:,[0,2]])
        if not p.is_valid or p.area < 1.e-8: keep.append(f); continue
        covered=[]; plane=height_plane(f)
        for i in tree.query(p,predicate='intersects'):
            for patch in get_parts(p.intersection(polys[i])):
                if patch.geom_type!='Polygon' or patch.area<1.e-7: continue
                xy=np.asarray(patch.exterior.coords)
                dh=np.c_[xy,np.ones(len(xy))]@(plane-planes[i])
                if dh.min()>=.095 and dh.max()<=.205: covered.append(patch)
                elif dh.min()>.45: grade_separated+=patch.area
        if covered:
            rem=p.difference(union_all(covered,grid_size=.00001).buffer(0))
            removed+=p.area-rem.area; edited+=1
            keep.extend(subface(f,t) for t in triangles(rem))
        else: keep.append(f)
    return np.asarray(keep).reshape(-1,3,10),dict(edited_faces=edited,removed_m2=round(removed,4),kept_grade_separated_intersection_m2=round(grade_separated,4))


def main():
    a=argparse.ArgumentParser(__doc__); a.add_argument('--root',type=Path,required=True); a.add_argument('--pre-expansion',type=Path,required=True);a.add_argument('--chunk',action='append',required=True);a.add_argument('--write',action='store_true'); opt=a.parse_args()
    result={}
    for c in opt.chunk:
        d=Path('data/processed/world/chunks')/c/'roads_mesh.bin'; path=opt.root/d
        roads=read_chunks(path,b'GTAR'); previous=read_chunks(opt.pre_expansion/d,b'GTAR')
        f,m=trim(np.concatenate(roads[:2]), roads[2], previous[2]); result[c]=m
        if opt.write and m['edited_faces']: replace_group(path,2,f,path)
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
