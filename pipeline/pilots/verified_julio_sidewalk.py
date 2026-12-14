"""Trim the surveyed same-grade sidewalk over Julio de Pablo; never edit road paint."""
from pathlib import Path
import argparse,json,numpy as np
from shapely.geometry import box,Polygon

# PNOA survey: EPSG:25830 bbox 432022,4808003,432066,4808047.
# The edit box is only a search limit; existing asphalt and elevation define the cut.
from shapely.ops import unary_union
from shapely.strtree import STRtree
from pipeline.pilots.cycle_finish import replace_group
from pipeline.pilots.trim_same_level_sidewalk import height_plane
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import read_chunks,subface
from shapely import get_parts
p=argparse.ArgumentParser();p.add_argument('--write',action='store_true');a=p.parse_args()
w=Path('data/processed/world'); c=next(c for c in json.loads((w/'world_index.json').read_text())['chunks'] if c['id']=='c_23_03'); x,z=c['center_world_xz']; window=box(-3157-x,4405-z,-3144-x,4425-z)
f=w/c['dir']/'roads_mesh.bin'; r=read_chunks(f,b'GTAR'); roads=[]
for face in np.concatenate(r[:2]):
 if face[:,4].min()<.6: continue
 g=Polygon(face[:,[0,2]]);
 if g.area>1e-8 and g.intersects(window):roads.append((g.intersection(window),height_plane(face)))
t=STRtree([g for g,_ in roads]); removed=[]; out=[]; hit=0
for face in r[2]:
 g=Polygon(face[:,[0,2]]); patch=[]
 if g.area>1e-8 and g.intersects(window) and face[:,4].min()>.60 and np.allclose(face[:,6:9],[.73,.71,.67],atol=.005):
  plane=height_plane(face)
  for j in t.query(g,predicate='intersects'):
   for sub in get_parts(g.intersection(roads[j][0])):
    if sub.geom_type!='Polygon' or sub.area<1e-7:continue
    coords=np.asarray(sub.exterior.coords); diff=np.c_[coords,np.ones(len(coords))]@(plane-roads[j][1]);
    if np.min(diff)>.095 and np.max(diff)<.205:patch.append(sub)
 if patch:
  k=unary_union(patch); removed.append(k); rem=g.difference(k); hit+=1; out.extend(subface(face,v) for v in triangles(rem))
 else:out.append(face)
print('faces',hit,'unique m2',unary_union(removed).area)
if a.write and unary_union(removed).area > .001:replace_group(f,2,np.asarray(out),f)
