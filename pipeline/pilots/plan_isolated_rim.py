"""Plan cleanup of graph-isolated scraps that do not serve playable buildings."""
from pathlib import Path
from collections import defaultdict
import argparse,json,numpy as np
from shapely.geometry import Point,LineString,shape
from scipy.spatial import cKDTree
R=Path(__file__).resolve().parents[2]
parser=argparse.ArgumentParser(description=__doc__)
for k in ('world','candidates','output'):parser.add_argument(k,type=Path)
args=parser.parse_args();W=args.world;D=args.output;D.mkdir(parents=True,exist_ok=True)
A=json.loads(args.candidates.read_text());pending={r['edge']:r for r in A};targetways={r['osm'] for r in A}
S={str(f['properties']['osm_id']):shape(f['geometry']) for f in json.loads((R/'datos_reales/vectorial/calles_osm.geojson').read_text())['features'] if f['geometry'] and str(f['properties']['osm_id']) in targetways};
all=[];ps=[]; roofs=[]
for f in (W/'chunks').glob('*/road_graph.json'):
 G=json.loads(f.read_text());x,z=G['chunk_center_world_xz'];
 for e in G['edges']:
  ip=np.array(e['spline_points_local'])+[x,0,z];
  if len(ip)<2:continue
  all.append((f.parent.name,e,ip));ps.extend((ip[0],ip[-1]));
 k=f.parent/'buildings_and_pois.json'
 if k.exists():
  raw=json.loads(k.read_text());roofs.extend((x+r['centroid_local_xz'][0],z+r['centroid_local_xz'][1]) for r in raw['buildings'] if r.get('centroid_local_xz'))
P=np.array(ps); T=cKDTree(P[:,[0,2]]);H=cKDTree(np.array(roofs));add={};plans=[]
for i,(c,e,xyz) in enumerate(all):
 rec=pending.get(e['id']);s=S.get(e['osm_id']);
 if not rec or e['structure']!='ground' or not 4<e['length_m']<18 or s is None or s.geom_type!='LineString' or rec['legacy_barrier_within_m']>2:continue
 near=[j for a in xyz[[0,-1]] for j in T.query_ball_point(a[[0,2]],2.0) if j//2!=i and abs(P[j,1]-a[1])<1.8];
 if near:continue
 if min(H.query(xyz[:,[0,2]])[0])<25:continue
 ll=xyz[:,[0,2]]*[1,-1]+[435192,4812440];a,b=map(Point,ll[[0,-1]]);lo,hi=sorted((s.project(a),s.project(b)));assert max(s.distance(Point(p)) for p in ll)<.1 and abs(hi-lo-e['length_m'])<.12
 x,_,z=rec['endpoint']; old=Point(x+435192.,4812440.-z);other=a if a.distance(old)>b.distance(old) else b;
 add[e['osm_id']]=dict(osm_id=int(e['osm_id']),source_length_m=round(s.length,5),remove=[dict(stations_m=[round(lo,5),round(hi,5)],witness_e_n=[list(s.interpolate(k).coords[0]) for k in (lo,hi)],treatment='orphan',bank='Isolated fragment at artificial shore')]);
 plans.append(dict(edge=e['id'],way=e['osm_id'],chunk=c,name=e['name'],highway=e['highway'],full_edge=True,cut_e_n=list(other.coords[0]),old_endpoint_e_n=list(old.coords[0]),facing_e_n=(np.asarray(old.coords[0])-np.asarray(other.coords[0])).tolist(),bank_range_along_m=e['length_m'],stations_m=[lo,hi],treatment='orphan'));print(e['id'],e['length_m'])
(D/'batch.json').write_text(json.dumps(dict(schema_version=1,ways=add,plan=plans),ensure_ascii=False,indent=2))
