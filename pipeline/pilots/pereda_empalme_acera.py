"""Preview a continuous seam between the baked sidewalk and the garden paths."""
import argparse
import json
import struct
from pathlib import Path
import numpy as np
from shapely import polygons, union_all, get_parts, constrained_delaunay_triangles
from shapely.geometry import box, LineString, Polygon
from scipy.spatial import cKDTree
import rocas_piquio as writer
from rocas_piquio import ROOT as R

WINDOW = box(-460, 12, -105, 114)

def road_groups():
 for ck in ['c_28_11','c_29_11']:
  path=R/'data/processed/world/chunks'/ck
  origin=json.loads((path/'road_graph.json').read_text())['chunk_center_world_xz']
  v=(path/'roads_mesh.bin').read_bytes(); j=12
  assert v[:12]==struct.pack('<4sII',b'GTAR',3,4)
  for g in range(4):
   n,m=struct.unpack_from('<II',v,j);j+=8
   vs=np.frombuffer(v,'<f4',n*3,j).reshape(n,3).copy();j+=n*40
   ids=np.frombuffer(v,'<i4',m,j).reshape(-1,3);j+=m*4
   vs[:,[0,2]]+=origin
   yield g,vs[ids]

def park_groups():
 v=(R/'assets/biblioteca/local/centro/pereda/modelos/jardines_geometria.glb').read_bytes(); j=struct.unpack_from('<I',v,12)[0]; a=json.loads(v[20:20+j]);base=28+j
 def rd(k,cols):
  z=a['accessors'][k]; b=a['bufferViews'][z['bufferView']]; dt={5126:'<f4',5125:'<u4',5123:'<u2'}[z['componentType']]; return np.frombuffer(v,dt,z['count']*cols,base+b.get('byteOffset',0)+z.get('byteOffset',0)).reshape(-1,cols)
 for node in a['nodes']:
  for t in a['meshes'][node['mesh']]['primitives']:
   vs=rd(t['attributes']['POSITION'],3).copy();vs+=(-255,4.04,194); ts=rd(t['indices'],1).reshape(-1,3); yield node['name'],vs[ts]

def assemble(t):
 e=np.asarray(t)[:,:,[0,2]]; bounds=WINDOW.bounds
 use=np.all(e.max(1)>bounds[:2],axis=1)&np.all(e.min(1)<bounds[2:],axis=1)
 return union_all(polygons(e[use]),grid_size=.005).intersection(WINDOW)




def intervals(poly,x):
    hit=poly.intersection(LineString([(x,23),(x,73)]))
    return [p.bounds[1::2] for p in get_parts(hit) if p.geom_type=='LineString' and not p.is_empty]


def create():
    roads=list(road_groups())
    sidewalks=np.concatenate([t for g,t in roads if g==2]); tops=sidewalks[np.ptp(sidewalks[:,:,1],axis=1)<.17]
    paved=np.concatenate([t for g,t in roads if g in (0,1)]); paved=paved[np.all(paved[:,:,1]>3.,axis=1)]
    walkway=next(t for name,t in park_groups() if name=='paseo_azul')
    grass=next(t for name,t in park_groups() if name=='cesped')
    road, sidewalk, path, lawn=[assemble(t) for t in (paved,tops,walkway,grass)]
    # The north front of the Pereda gardens. Preserve the junction at the west
    # and the curve past the garden boundary at the east.
    xgrid=np.arange(-367.,-142.99,.50)
    verts=[]
    for x in xgrid:
        a=max((hi for _,hi in intervals(road,x) if hi<59),default=None)
        b=min((lo for lo,hi in intervals(path,x) if lo>a and lo-a<12),default=None) if a is not None else None
        if a is None or b is None:raise ValueError((x,a,b))
        outer=max([a]+[hi for lo,hi in intervals(sidewalk,x) if lo<=a+.40 and hi<b+.48])
        verts.append((x,max(a-.005,outer-.09),b+.07))
    strip=Polygon([(x,a) for x,a,b in verts]+[(x,b) for x,a,b in verts[::-1]]).buffer(0)
    # Clip against the full deck triangle footprint, not just a road centerline.
    strip=strip.difference(road.buffer(.035)).difference(lawn)
    strip=union_all([g for g in get_parts(strip) if g.area>.019])
    assert strip.intersection(road).area<.0002 and strip.intersection(lawn).area<.0002
    print('seam footprint',strip.area,'max gap',max(b-a for _,a,b in verts), 'parts',len(list(get_parts(strip))),flush=True)
    near=tops.reshape(-1,3); near=near[(near[:,1]>3.8)&(near[:,1]<4.6)]
    native=cKDTree(near[:,[0,2]])
    path_y=cKDTree(walkway.reshape(-1,3)[:,[0,2]])
    samples=np.array(verts)
    tris=[]
    for t in get_parts(constrained_delaunay_triangles(strip)):
        ar=np.array(t.exterior.coords[:-1]);x,z=ar.T
        an=np.interp(x,samples[:,0],samples[:,1]);bn=np.interp(x,samples[:,0],samples[:,2]); f=np.clip((z-an)/np.maximum(.1,bn-an),0,1)
        by=walkway.reshape(-1,3)[path_y.query(ar)[1],1]; ay=near[native.query(ar)[1],1]; y=by*f+ay*(1-f)+.012
        v=np.column_stack((x,y,z)); v[:,0]+=255.;v[:,2]-=194.;v[:,1]-=4.04
        if np.cross(v[1]-v[0],v[2]-v[0])[1]<0: v=v[[0,2,1]]
        tris.append(v)
    return tris

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('file',type=Path,nargs='?',default=R/'assets/biblioteca/local/centro/pereda/modelos/pereda_empalme_acera.glb')
    args=p.parse_args()
    writer.MATS['base_acera']=((.74,.71,.67),.88)
    writer.glb(args.file,{'base_acera':np.stack(create())})
