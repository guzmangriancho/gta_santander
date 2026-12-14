"""Fill only the surveyed walking platform between two marked crossings."""
import argparse
import json
from pathlib import Path
import numpy as np
from shapely import segmentize, union_all
from shapely.geometry import Polygon, box
from pipeline.pavement_blocks import top_plan, cut, SIDEWALK
from pipeline.pilots.cycle_finish import replace_group
from pipeline.tunnels.mesh_io import read_chunks
from pipeline.src.urban_boolean import _emit_boolean_surface


def run(root, survey, write=False):
    s=json.loads(survey.read_text()); world=root/'data/processed/world'
    idx=json.loads((world/'world_index.json').read_text()); e0,n0,e1,n1=s['bbox_epsg25830']
    oe,on=idx['origin_e_n_m']; width,height=s['image_size']
    deck=Polygon([(e0+u*(e1-e0)/width-oe,on-n1+v*(n1-n0)/height) for u,v in s['paved_pixels']])
    tile=next(c for c in idx['chunks'] if c['id']==s['chunk']); x,z=tile['center_world_xz']
    assert box(x-250,z-250,x+250,z+250).covers(deck) and deck.is_valid
    d=world/tile['dir']; fn=d/'roads_mesh.bin'; roads=read_chunks(fn,b'GTAR')
    ped=read_chunks(d/'pedestrian_mesh.bin',b'GTAP')[0]; at=np.array([x,z]); view=deck.envelope.buffer(1)
    keepout=union_all([top_plan(f,at,view) for f in [*roads,ped]],grid_size=.004)
    patch=cut(deck,keepout)
    assert patch.area<35 and patch.intersection(keepout).area<.001
    if patch.area<.01: return {'m2': 0, 'triangles': 0}
    ground=np.fromfile(d/'terrain_heightmap.bin','<f4').reshape(101,101)
    v,n,c,i=[],[],[],[]
    _emit_boolean_surface(segmentize(patch,1),x-250,z-250,x+250,z+250,x,z,ground,5.,s['top_m'],SIDEWALK,v,n,c,i,force_5m_all=True)
    faces=np.c_[v,n,c][np.array(i).reshape(-1,3)]; assert len(faces)>0
    if write: replace_group(fn,2,np.concatenate([roads[2],faces]),fn)
    return {'m2':round(patch.area,3),'triangles':len(faces)}


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__); p.add_argument('--root',type=Path,required=True); p.add_argument('--survey',type=Path,required=True); p.add_argument('--write',action='store_true'); a=p.parse_args()
    print(json.dumps(run(a.root,a.survey,a.write)))
