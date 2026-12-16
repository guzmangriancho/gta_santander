"""Remove a tiny graph-isolated shore component only when it serves no playable building."""
import argparse,json
from collections import defaultdict
from pathlib import Path
import numpy as np
from shapely.geometry import Point,LineString,shape
from shapely.strtree import STRtree
from scipy.spatial import cKDTree
P=argparse.ArgumentParser(description=__doc__)
for key in ('repo','world','candidates','output'):P.add_argument(key,type=Path)
a=P.parse_args(); D=a.output;D.mkdir(parents=True,exist_ok=True); C=a.world/'chunks'; records=[]; ends=[]; roofs=[]; ways=defaultdict(list); plan=[]
for f in sorted(C.glob('*/road_graph.json')):
 g=json.loads(f.read_text());x,z=g['chunk_center_world_xz'];
 for e in g['edges']:
  v=np.asarray(e['spline_points_local'])+[x,0,z];l=LineString(v[:,[0,2]]);records.append((e,f.parent.name,v,l));ends.extend((v[0],v[-1]))
 d=json.loads((f.parent/'buildings_and_pois.json').read_text());roofs.extend((x+b['centroid_local_xz'][0], z+b['centroid_local_xz'][1]) for b in d['buildings'] if b.get('centroid_local_xz'))
E=np.asarray(ends);T=cKDTree(E[:,[0,2]]);H=cKDTree(np.asarray(roofs));L=STRtree([r[3] for r in records]);byid={e['id']:i for i,(e,*_) in enumerate(records)};S={str(f['properties']['osm_id']):shape(f['geometry']) for f in json.loads((a.repo/'datos_reales/vectorial/calles_osm.geojson').read_text())['features'] if f['geometry']}
for r in json.loads(a.candidates.read_text()):
 todo=[byid[r['edge']]];seen=set();N=0
 while todo and len(seen)<5 and N<64:
  i=todo.pop();
  if i in seen:continue
  seen.add(i);e,k,v,l=records[i];N+=l.length
  for p in v[[0,-1]]:
   todo.extend(j//2 for j in T.query_ball_point(p[[0,2]],2.) if abs(E[j,1]-p[1])<1.8 and j//2 not in seen)
 if todo or N>58 or not 1<len(seen)<=4:continue
 print(r['edge'],'tiny component',round(N,2),[records[i][0]['id'] for i in sorted(seen)]); temp=[]
 for i in sorted(seen):
  e,k,v,l=records[i];pos=[l.interpolate(s) for s in np.linspace(0,l.length,20)];d=min(H.query([[p.x,p.y] for p in pos])[0]);
  if d<25 or e['highway'] not in ('service','unclassified') or e['structure']!='ground':temp=[];break
  if any(j not in seen for j in L.query(l.buffer(e['width_m']/2+3.5),predicate='intersects')):temp=[];break
  g=S.get(e['osm_id']);ll=v[:,[0,2]]*[1,-1]+[435192,4812440];a0,b0=map(Point,ll[[0,-1]]);lo,hi=sorted((g.project(a0),g.project(b0)));assert g.geom_type=='LineString' and max(g.distance(Point(p)) for p in ll)<.08 and abs(hi-lo-l.length)<.13
  print('accepted fragment',e['id'],'nearest playable building',round(float(d),1));
  temp.append(dict(edge=e['id'],way=e['osm_id'],chunk=k,name=e['name'],highway=e['highway'],full_edge=True,cut_e_n=list(a0.coords[0]),old_endpoint_e_n=list(b0.coords[0]),facing_e_n=(np.asarray(b0.coords[0])-np.asarray(a0.coords[0])).tolist(),bank_range_along_m=l.length,stations_m=[lo,hi],treatment='orphan'))
 for q in temp:
  ways[q['way']].append(q['stations_m']);plan.append(q)
W={k:dict(osm_id=int(k),source_length_m=round(S[k].length,5),remove=[dict(stations_m=[round(lo,5),round(hi,5)],witness_e_n=[list(S[k].interpolate(s).coords[0]) for s in (lo,hi)],treatment='orphan',bank='Isolated unconnected shore service component') for lo,hi in V]) for k,V in ways.items()}
(D/'batch.json').write_text(json.dumps(dict(schema_version=1,ways=W,plan=plan),indent=2))
