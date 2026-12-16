"""Plan ends at actual directionally usable junctions, never invent a turnaround.

Requires a pre-change world, the frozen shoreline audit and an explicit group
selected for the preview. Its plan is a proposal; validate the retained exits
by driving the native lane connectors, checking rays and rendering the result.
"""
import argparse,heapq,json
from pathlib import Path
from collections import defaultdict
import numpy as np
from scipy.spatial import cKDTree
from shapely.geometry import Point,shape
cli=argparse.ArgumentParser(description=__doc__)
cli.add_argument('base',type=Path);cli.add_argument('audit',type=Path);cli.add_argument('output',type=Path)
cli.add_argument('--target-prefix',action='append',required=True)
args=cli.parse_args()
R=Path(__file__).resolve().parents[2];W=args.base;D=args.output;D.mkdir(parents=True,exist_ok=True)
idx=json.loads((W/'world_index.json').read_text()); priority=[t for t in json.loads(args.audit.read_text()) if t['sector']!='Somo'];targets=[t for t in priority if t['highway'].startswith('motorway') and t['edge'].startswith(tuple(args.target_prefix))]; ends=[];rows=[];names={}
for c in idx['chunks']:
 rf=W/c['dir']/'road_graph.json'
 if not rf.exists():continue
 k=json.loads(rf.read_text()); x,z=k['chunk_center_world_xz'];
 for e in k['edges']:
  if e['is_shared_pedestrian'] or e['highway'] not in {'living_street','motorway','motorway_link','trunk','trunk_link','primary','primary_link','secondary','secondary_link','tertiary','tertiary_link','residential','unclassified','track','service'}:continue
  a=np.asarray(e['spline_points_local'])+[x,0,z];
  if len(a)<2:continue
  names[(c['id'],e['id'])]=len(rows);ends.extend([a[0],a[-1]]);rows.append((c['id'],e,a))
P=np.array(ends); pairs=np.array([ab for ab in cKDTree(P[:,[0,2]]).query_pairs(.20,output_type='ndarray') if abs(P[ab[0],1]-P[ab[1],1])<=1.8]);par=np.arange(len(P));
def root(i):
 while par[i]!=i:i=par[i]
 return i
for a,b in pairs:
 u,v=root(a),root(b)
 if u!=v:par[v]=u
snap=[int(root(i)) for i in range(len(P))]; out=defaultdict(list); rev=defaultdict(list); edges={}
for i,(c,e,p) in enumerate(rows):
 for sign in [1,-1]:
  if sign==1 and e['oneway']=='backward' or sign==-1 and e['oneway']=='forward':continue
  a,b=(2*i,2*i+1) if sign==1 else (2*i+1,2*i)
  k=(i,sign);edges[k]=(snap[a],snap[b]);out[snap[a]].append(k);rev[snap[b]].append(k)
priority={names[(r['chunk'],r['edge'])]:r for r in priority if (r['chunk'],r['edge']) in names};
def label(k):
 c,e,p=rows[k[0]];return dict(chunk=c,edge=e['id'],way=e['osm_id'],type=e['highway'],name=e['name'],ref=e['ref'],length=e['length_m'],direction=k[1])

def kind(k):return rows[k[0]][1]['highway']
def is_mw(k):return kind(k).startswith('motorway')
def local(k):return kind(k) in ('trunk','trunk_link','primary','primary_link','secondary','secondary_link','tertiary','unclassified','residential','living_street')

def path_to_anchor(start, backward, removed):
 along=rev if backward else out; side=0 if backward else 1;Q=[(0.,start,())];seen=set()
 while Q:
  dist,k,trace=heapq.heappop(Q)
  if k in seen or k in removed or dist>4000 or kind(k) in ('track','service'):continue
  seen.add(k); e=rows[k[0]][1]; dist+=e['length_m']; trace=trace+(k,); u=edges[k][side];
  if local(k) and any(a[0]!=k[0] and a not in removed and local(a) for a in along[u]):return trace
  for j in along[u]:
   if j[0]!=k[0] and j not in seen:heapq.heappush(Q,(dist,j,trace))
 return ()

T={}
for r in targets:
 i=names[r['chunk'],r['edge']];e=rows[i][1];p=rows[i][2];k=(i,-1 if e['oneway']=='backward' else 1); s=np.linalg.norm(p[0]-r['endpoint'])<np.linalg.norm(p[-1]-r['endpoint']); T[k]=(s==(k[1]==1),r['edge']);
removed=set(T); sources={k:{v[1]} for k,v in T.items()}; frontier={}; gaps=[]; todo=list((k,not inbound) for k,(inbound,_) in T.items()); seen=set()
while todo:
 k,back=todo.pop(); net=rev if back else out; rebut=out if back else rev; n=edges[k][0 if back else 1];
 if (k,back) in seen:continue
 seen.add((k,back));
 alternatives={i:path_to_anchor(i,not back,removed) for i in rebut[n] if i[0]!=k[0] and i not in removed};good={j:p for j,p in alternatives.items() if p};
 if good:frontier[(k,back)] = good;continue
 feed=[j for j in net[n] if j[0]!=k[0]]
 if not feed:gaps.append((k,back,'no joined continuation'));continue
 for j in feed:
  if not is_mw(j):gaps.append((k,back,'encountered non-motorway predecessor: '+str(label(j))));continue
  if j not in removed:removed.add(j);sources[j]=sources[k].copy()
  else:sources[j].update(sources[k])
  todo.append((j,back))
 # A second sweep below catches cut routes that only looked usable through a
 # different limb, which was trimmed later in the same pass.
 if not todo:
  for (f,back),fs in list(frontier.items()):
   if all(any(j in removed for j in path) for path in fs.values()):frontier.pop((f,back));seen.discard((f,back));todo.append((f,back))

for k,(back,eid) in T.items():
 ar=[e for e,s in sources.items() if eid in s];print(eid,len(ar),round(sum(rows[j[0]][1]['length_m'] for j in ar)))
for (k,back),f in frontier.items():print('FRONTIER',label(k), 'out' if back else 'in', [[(label(j)['way'],label(j)['name'],label(j)['type']) for j in pp] for pp in f.values()]);
for k,b,s in gaps:print('GAP',label(k),b,s)
out_json=dict(removed=[dict(label(k),candidate_ids=sorted(sources[k])) for k in sorted(removed)],frontier=[dict(removed=label(k),sense='out' if b else 'in',retained_paths=[list(map(label,x)) for x in f.values()]) for (k,b),f in frontier.items()],gaps=[dict(edge=label(k),sense='out' if b else 'in',reason=s) for k,b,s in gaps]);(D/'frontier.json').write_text(json.dumps(out_json,indent=2,ensure_ascii=False))

sel=out_json['removed']
ids={x['way'] for x in sel}; feats={str(f['properties']['osm_id']):shape(f['geometry']) for f in json.loads((R/'datos_reales/vectorial/calles_osm.geojson').read_text())['features'] if f['geometry'] and str(f['properties']['osm_id']) in ids};
plan=[];intervals=defaultdict(list)
for r in sel:
 G=json.loads((W/'chunks'/r['chunk']/'road_graph.json').read_text());e=next(e for e in G['edges'] if e['id']==r['edge']);cx,cz=G['chunk_center_world_xz'];p=np.array(e['spline_points_local'])+[cx,0,cz];points=[Point(x+435192.,4812440.-z) for x,_,z in p];src=feats[r['way']];a,b,u=src.project(points[0]),src.project(points[-1]),src.project(points[len(points)//2]);
 assert abs(a-b)<e['length_m']+1 and abs(a-b)>max(.15,e['length_m']-1.) and min(a,b)-.05<=u<=max(a,b)+.05,(r,a,b,u)
 assert max(src.distance(x) for x in points)<.25,(r['edge'],'source offsets diverge')
 lo,hi=sorted((a,b)); intervals[r['way']].append((lo,hi)); first,last=points[0],points[-1]; vx,vy=last.x-first.x,last.y-first.y
 plan.append(dict(edge=r['edge'],chunk=r['chunk'],way=r['way'],highway=r['type'],name=r['name'],full_edge=True,cut_e_n=[first.x,first.y],facing_e_n=[vx,vy],old_endpoint_e_n=[last.x,last.y],stations_m=[lo,hi],bank_range_along_m=e['length_m'],terrain_grade_pct=None,perpendicular_bank_clear_m=None,treatment='real_exit'))
ways={}
for eid,t in intervals.items():
 src=feats[eid];m=[]
 for lo,hi in sorted(t):
  if m and lo<=m[-1][1]+.025:m[-1][1]=max(m[-1][1],hi)
  else:m.append([lo,hi])
 ways[eid]=dict(osm_id=int(eid),source_length_m=round(src.length,5),remove=[dict(stations_m=[round(a,5),round(b,5)],witness_e_n=[list(src.interpolate(k).coords[0]) for k in (a,b)],treatment='real_exit',bank='Autovía, enlace real') for a,b in m])
(D/'batch.json').write_text(json.dumps(dict(schema_version=1,plan=plan,ways=ways),ensure_ascii=False,indent=2));print(len(plan),len(ways))
