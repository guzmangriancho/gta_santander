"""Remove duplicate at-grade GTAP only where an existing sidewalk owns the same plane."""
import argparse
import json
from pathlib import Path
import numpy as np
from shapely import union_all
from shapely.affinity import translate
from shapely.geometry import Polygon, box
from shapely.strtree import STRtree
from pipeline.pilots.cycle_finish import load_corridors, deck_footprint, whole_parts, partition, replace_group
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import read_chunks, encode_chunks, subface


def run(root, chunk, write=False):
    from shapely.geometry import Point
    w=root/'data/processed/world'; ix=json.loads((w/'world_index.json').read_text()); areas,ids,_=load_corridors(root,ix['origin_e_n_m']); t=STRtree(areas)
    for c in ix['chunks']:
     if c['id'] != chunk: continue
     x,z=c['center_world_xz']; win=box(x-250,z-250,x+250,z+250); scope=translate(union_all([areas[i] for i in t.query(win.buffer(5),predicate='intersects')]).buffer(.047).buffer(-.047).intersection(win),-x,-z)
     d=w/c['dir']; r=read_chunks(d/'roads_mesh.bin',b'GTAR'); p=read_chunks(d/'pedestrian_mesh.bin',b'GTAP')[0]; s=r[2]
     base=deck_footprint(np.concatenate(r[:2]),scope)
     protected=deck_footprint(r[3],scope)
     scope=scope.difference(union_all([base, protected.buffer(.10)]))
     if chunk == "c_30_12":
         scope=scope.intersection(translate(box(541.,-424.,570.,-397.),-x,-z))
     def select(fs,col=None):
      coords=fs[:,:,[0,2]]; lo,hi=coords.min(1),coords.max(1); a,b,A,B=scope.bounds; keep=(hi[:,0]>=a)&(lo[:,0]<=A)&(hi[:,1]>=b)&(lo[:,1]<=B)&(fs[:,:,4].min(1)>.6)
      if col is not None: keep &= np.all(np.isclose(fs[:,:,6:9],col,atol=.001),axis=(1,2))
      keys=np.flatnonzero(keep); pp=[Polygon(u) for u in coords[keys]]; return keys,pp
     def plane(f):
      xz=f[:,[0,2]]; m=(xz[1:]-xz[0]); return np.linalg.solve(m,f[1:,1]-f[0,1]),xz[0],f[0,1]
     sk,sp=select(s,[.73,.71,.67]); pk,pp=select(p,[.85,.77,.66]); st=STRtree(sp); edits={}; dem=[]; non=0
     for k,g in zip(pk,pp):
      if g.area<1e-8 or not scope.intersects(g):continue
      match=[]
      for j in st.query(g,predicate='intersects'):
       q=g.intersection(sp[j]).intersection(scope)
       if q.area<1e-7:continue
       ped=plane(p[k]); walk=plane(s[sk[j]]);
       maxdif=max((max(abs((np.asarray(part.exterior.coords)-ped[1])@ped[0]+ped[2]-(np.asarray(part.exterior.coords)-walk[1])@walk[0]-walk[2])) for part in whole_parts(q)), default=100)
       if maxdif<.0003: match.append(q)
       else: non+=q.area
      if match:
       g=union_all(match).buffer(0); edits[k]=g; dem.append(g)
     report=dict(chunk=chunk, duplicate_union_m2=round(union_all(dem).area,5), retained_height_conflict_m2=round(non,5), faces_split=len(edits))
     if not write or report["duplicate_union_m2"] < .001: return report
     changed=[]
     for i,f in enumerate(p):
      if i not in edits:changed.append(f);continue
      assert edits[i].area>0
      g=Polygon(f[:,[0,2]]); rem=g.difference(edits[i]); old=g.area; new=rem.area
      assert abs(old-new-edits[i].area)<1e-5
      changed.extend(subface(f,j) for j in triangles(rem))
     tmp=d/'pedestrian_mesh.ownership-tmp'; encode_chunks(tmp,[np.asarray(changed)],b'GTAP',2,np.zeros(3)); tmp.replace(d/'pedestrian_mesh.bin'); return report
    raise ValueError(f'unknown tile: {chunk}')


def finish_confirmed_segment(root, write=False):
    world=root/'data/processed/world'; idx=json.loads((world/'world_index.json').read_text())
    c=next(row for row in idx['chunks'] if row['id']=='c_30_12'); x,z=c['center_world_xz']; at=np.array([x,z]); d=world/c['dir']
    win=box(x-250,z-250,x+250,z+250); areas,_,_=load_corridors(root,idx['origin_e_n_m']); t=STRtree(areas)
    net=union_all([areas[i] for i in t.query(win.buffer(5),predicate='intersects')]).buffer(.047).buffer(-.047)
    local=translate(net.intersection(box(541.,-424.,570.,-397.)),-x,-z)
    stripes=translate(net.buffer(-.055).difference(net.buffer(-.161)),-x,-z)
    path=d/'roads_mesh.bin'; r=read_chunks(path,b'GTAR'); p=read_chunks(d/'pedestrian_mesh.bin',b'GTAP')[0]
    vehicle=deck_footprint(np.concatenate(r[:2]),local); pedestrian=deck_footprint(p,local)
    # The known remaining height-separated area is outside this box. Do not paint
    # existing special markings even at the edge of the selected approach.
    safe=local.difference(union_all([vehicle,pedestrian,deck_footprint(r[3],local).buffer(.10)]))
    eligible=np.isclose(r[2][:,:,6:10],[.73,.71,.67,1],atol=.001).all((1,2))
    tinted,_,areas=partition(r[2][eligible],safe,stripes)
    if write and areas[1]+areas[2]>1.e-5:
        replace_group(path,2,np.concatenate([r[2][~eligible],tinted]),path)
    return {'red_m2':round(areas[1],4),'white_m2':round(areas[2],4)}


if __name__=='__main__':
    cli=argparse.ArgumentParser(description=__doc__)
    cli.add_argument('--root', type=Path, required=True)
    cli.add_argument('--chunk', required=True, choices=["c_30_12"])
    cli.add_argument('--write', action='store_true')
    cli.add_argument('--finish', action='store_true')
    args=cli.parse_args()
    print(json.dumps(finish_confirmed_segment(args.root,args.write) if args.finish else run(args.root,args.chunk,args.write)))
