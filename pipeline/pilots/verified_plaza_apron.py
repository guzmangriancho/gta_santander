"""Install a surveyed paved apron without touching terrain, beach or stairs."""
import argparse
import json
from pathlib import Path
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt
from shapely import contains_xy
from shapely import segmentize, union_all
from shapely.geometry import Polygon
from pipeline.pavement_blocks import top_plan, cut, SIDEWALK
from pipeline.pilots.cycle_finish import replace_group
from pipeline.tunnels.mesh_io import read_chunks
from pipeline.src.urban_boolean import _emit_boolean_surface


def run(root, survey, write=False):
    wd=root/'data/processed/world'; idx=json.loads((wd/'world_index.json').read_text()); s=json.loads(survey.read_text())
    c=next(c for c in idx['chunks'] if c['id']==s['chunk']); at=np.asarray(c['center_world_xz']); x,z=at
    apron=Polygon(np.asarray(s['paved_apron_pixels'])*s['meters_per_pixel']+s['ortho_xz'])
    uv=np.asarray(s['landmark_stair_exclusion_u_v']); stair=Polygon(uv@np.asarray([[.7141,.7001],[.7001,-.7141]])+[1584.,-1112.])
    d=wd/c['dir']; fn=d/'roads_mesh.bin'; r=read_chunks(fn,b'GTAR'); p=read_chunks(d/'pedestrian_mesh.bin',b'GTAP')[0]
    block=union_all([top_plan(np.concatenate([*r,p]),at,apron.envelope.buffer(1.)),stair],grid_size=.004)
    build=cut(apron,block)
    hm=np.fromfile(d/'terrain_heightmap.bin','<f4').reshape(101,101)
    v,n,col,ix=[],[],[],[]
    _emit_boolean_surface(segmentize(build,1.),x-250,z-250,x+250,z+250,x,z,hm,5.,.09,SIDEWALK,v,n,col,ix,force_5m_all=True)
    ext=np.c_[v,n,col][np.asarray(ix).reshape(-1,3)]; assert len(ext) and ext[:,:,1].min()>=s['minimum_terrain_y']
    if write:
        replace_group(fn,2,np.concatenate([r[2],ext]),fn)
        # Where the same survey shows bare beach, repair only the old grass
        # material. Keep the terrain triangles and all player collision intact.
        sand=Polygon(np.asarray(s['dry_sand_pixels'])*s['meters_per_pixel']+s['ortho_xz'])
        mask_file=root/'game/pilot_coastal_materials/atlas-sardinero-arena-seca.png'
        cur=np.array(Image.open(mask_file).convert('L'))
        x,z=np.meshgrid(np.arange(928.5,2000.),np.arange(-2174.5,-865.))
        binary=contains_xy(sand,x,z)
        fade=np.rint(np.minimum(distance_transform_edt(binary)/3.0,1.)*255).astype('uint8')
        Image.fromarray(np.maximum(cur,fade)).save(mask_file,optimize=True)
    return dict(m2=round(build.area,3),triangles=len(ext), stair_overlap=round(build.intersection(stair).area,6))


if __name__=='__main__':
    p=argparse.ArgumentParser(__doc__);p.add_argument('--root',type=Path,required=True);p.add_argument('--survey',type=Path,required=True);p.add_argument('--write',action='store_true');a=p.parse_args();print(json.dumps(run(a.root,a.survey,a.write),indent=2))
