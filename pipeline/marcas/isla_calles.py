"""Batch installation candidate for native street signs and ground road markings."""
from pathlib import Path
from collections import Counter
import argparse
from shapely import box, Point
from shapely.geometry import shape, LineString
from shapely.ops import transform
import numpy as np
from pipeline.marcas.parkings import WORLD,read
from pipeline.marcas import traffic
from pipeline.interchanges.perimetro import get,write_json
cli=argparse.ArgumentParser(description='Apply evidenced street operation to each native tile of the main island')
for name in ('base','out','osm','previous'):cli.add_argument('--'+name,type=Path,required=True)
args=cli.parse_args(); B=args.base.resolve();O=args.out.resolve();SRC=args.osm
if O.is_relative_to(B):cli.error('choose a new output outside the base')
O.mkdir(parents=True,exist_ok=True); W,N,A=traffic.osm_evidence([SRC]);
outline=read(B/'datos_reales/island_blueprint.json'); x0,z0=outline['coordinate_reference_system']['source_origin_e_n_m']; island=transform(lambda x,z,*_:(np.asarray(x)-x0,z0-np.asarray(z)),shape(outline['island']['outline']));
old=read(args.previous)
activity=Counter(); act={}; tiles=[]
for meta in read(B/WORLD/'world_index.json')['chunks']:
 ck=meta['id'];x,z=meta['center_world_xz']; d=B/WORLD/'chunks'/ck;clip=box(x-250,z-250,x+250,z+250)
 if not (island.intersection(clip).area>1e-3):activity['outside_main_land']+=1;continue
 if not all((d/s).is_file() for s in ('roads_mesh.bin','road_graph.json','lane_graph.json')):activity['no_native_road_and_lane_mesh']+=1;continue
 g=read(d/'road_graph.json'); has_source=False; c=np.array([x,0,z]);
 for e in g['edges']:
  if e['structure']!='ground' or e['highway'] not in traffic.ROAD or e['is_shared_pedestrian']:continue
  if not island.intersects(LineString((np.asarray(e['spline_points_local'])+c)[:,[0,2]])):continue
  activity['eligible_native_piece']+=1
  if str(e['osm_id']) in W:activity['piece_with_candidate_tags']+=1;has_source=True
 covers_control=any(clip.covers(Point(*N[n]['p'])) and island.covers(Point(*N[n]['p'])) for n in A)
 if not has_source and not covers_control:activity['no_relevant_osm_evidence_in_chunk']+=1;continue
 tiles.append(ck)
write_json(O/'inventory.json',dict(counts=activity,scan_chunks=tiles,osm_priority_nodes_with_way_in_island=sum(island.covers(Point(*N[n]['p'])) for n in A)));print('inventory',activity,'queued',len(tiles),flush=True)
for j in range(0,len(tiles),5):
 out=O/f'lote-{j:03d}';
 if (out/'priority-review.json').is_file():continue
 traffic.build(B,out,tiles[j:j+5],[SRC],mode=('arrows','r1','r101','r2','priority'),island=island,previous=old,evidence=(W,N,A));print('done',j,flush=True)
