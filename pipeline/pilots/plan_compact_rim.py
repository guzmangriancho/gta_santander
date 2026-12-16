from pathlib import Path
import argparse,json,numpy as np
from collections import defaultdict
from shapely.geometry import Point,LineString,shape
from shapely.strtree import STRtree
from shapely import make_valid
R=Path(__file__).resolve().parents[2]
p=argparse.ArgumentParser(description="Find small dry road stops that retain existing building frontage")
for key in ('base','candidates','output'):p.add_argument(key,type=Path)
p.add_argument('--qa-holds',type=Path)
p.add_argument('--cross-chunk',action='store_true',help='Check short edge runs with a continuous same-way approach across a chunk seam')
p.add_argument('--march-seam',action='store_true',help='Permit a dry gate on the continuing tile when the edge tile has no safe footprint')
p.add_argument('--deck-stop',action='store_true',help='Seat a small fence on retained asphalt where access cannot move farther inland')
p.add_argument('--terminal-plane',action='store_true',help='Use a perpendicular clipping plane for offset lanes')
args=p.parse_args();
if args.march_seam and not args.cross_chunk:p.error('--march-seam requires --cross-chunk')
W=args.base;D=args.output;D.mkdir(parents=True,exist_ok=True)
holds=json.loads(args.qa_holds.read_text()) if args.qa_holds else {}
cand=[e for e in json.loads(args.candidates.read_text()) if e['edge'] not in holds];bp=json.loads((R/'datos_reales/island_blueprint.json').read_text());land=make_valid(shape(bp['island']['outline'])).buffer(-.5)
from sys import path
path.insert(0,str(R));from pipeline.pilots.somo_shore_structures import Bake
B=Bake(W); roofs=[shape(f['geometry']) for f in json.loads((R/'datos_reales/vectorial/edificios_catastro.geojson').read_text())['features'] if f.get('geometry')]; bt=STRtree(roofs); ids={x['osm'] for x in cand}; ways={str(f['properties']['osm_id']):shape(f['geometry']) for f in json.loads((R/'datos_reales/vectorial/calles_osm.geojson').read_text())['features'] if f['geometry'] and str(f['properties']['osm_id']) in ids}; plan=[]; remove=defaultdict(list)
from scipy.spatial import cKDTree
if args.cross_chunk:
 ends=[]; rows=[]
 for f in (W/'chunks').glob('*/road_graph.json'):
  G=json.loads(f.read_text());x,z=G['chunk_center_world_xz']
  for e in G['edges']:
   p0=np.array(e['spline_points_local'])+[x,0,z]; rows.append((e,p0,f.parent.name));ends.extend((p0[0],p0[-1]))
 ends=np.asarray(ends);tree=cKDTree(ends[:,[0,2]])
for r in cand:
 k=r['chunk'];G=json.loads((W/'chunks'/k/'road_graph.json').read_text());cx,cz=G['chunk_center_world_xz'];e=next((e for e in G['edges'] if e['id']==r['edge']),None);g=ways.get(r['osm']);
 if e is None or e['oneway']!='bidirectional' or e['structure']!='ground' or not g or g.geom_type!='LineString' :continue
 if not (7<e['length_m']<23. if args.cross_chunk else e['length_m']>=23.):continue
 a=np.array(e['spline_points_local'])+[cx,0,cz];old_w=np.array(r['endpoint']);at_end=np.linalg.norm(a[-1]-old_w)<np.linalg.norm(a[0]-old_w);a=a[::-1,:] if at_end else a
 edge_len=float('inf');peer=None
 if args.cross_chunk:
  join=a[-1]; edge_len=LineString(a[:,[0,2]]).length; neighbors=[]
  for j in tree.query_ball_point(join[[0,2]],.12):
   ee,v,kk=rows[j//2]
   if ee['id']==e['id'] or abs(ends[j,1]-join[1])>.4:continue
   if ee['osm_id']==e['osm_id'] and ee['oneway']=='bidirectional' and ee['structure']=='ground':neighbors.append((ee,v if j%2==0 else v[::-1],kk))
  if len(neighbors)!=1:continue
  peer,b,peer_chunk=neighbors[0];a=np.vstack([a,b[1:]])
 utm=a[:,[0,2]]*[1,-1]+[435192.,4812440.];L=LineString(utm);Y=a[:,1];S=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(utm,axis=0),axis=1))]; old=Point(utm[0]);m=g.project(old); w=e['width_m'];
 if g.distance(old)>.04:continue
 # For existing homes, stop past the last projected frontage and never occupy a roof.
 limit=min(27,edge_len-2.8,L.length-18)
 if args.march_seam and peer and peer_chunk!=k and abs(peer['width_m']-w)<.1:limit=min(27,L.length-8)
 for h in np.arange(2.5,limit,.25 if args.deck_stop else .5):
  if args.march_seam and edge_len-2.8<h<edge_len+1.5:continue
  q=L.interpolate(h);d=(np.array(L.interpolate(max(0,h-2)).coords[0])-np.array(L.interpolate(h+2).coords[0]));d/=np.linalg.norm(d);st=g.project(q);sg=1 if m>st else -1;
  if abs(abs(m-st)-h)>.12 or g.distance(q)>.06:continue
  uv=np.array(q.coords[0]);left=np.array([-d[1],d[0]]);seat=(-1.35 if args.deck_stop else .6); half=(.45 if args.deck_stop else .48)*w;gate=LineString([uv+seat*d-left*half,uv+seat*d+left*half]); pad=gate.buffer(.30 if args.deck_stop else .53);tail=LineString([old,L.interpolate(h-seat if args.deck_stop else h)]);
  if not land.covers(pad) or len(bt.query(pad,predicate='intersects')):continue
  if any(.4<L.project(roofs[j].centroid)<h-(seat if args.deck_stop else 0)-.9 and L.distance(roofs[j])<14. for j in bt.query(tail.buffer(20),predicate='intersects')):continue
  ph=[B.ground(*(uv+.6*d+left*s)) for s in (0,w*.45,-w*.45)];h0=float(np.interp(h,S,Y));slope=abs(float((np.interp(h+5,S,Y)-np.interp(max(.5,h-2),S,Y))/7));
  if args.deck_stop:
   if slope>.18 or h0<1.8:continue
  elif slope>.115 or min(ph)<.8 or max(ph)-min(ph)>1.15 or abs(max(ph)-h0)>1.2:continue
  u,v=sorted((st,min(g.length,max(0,m+sg*2)))); rec=dict(edge=e['id'],chunk=k,way=r['osm'],name=e['name'],highway=e['highway'],full_edge=False,cut_e_n=list(q.coords[0]),facing_e_n=d.tolist(),old_endpoint_e_n=list(old.coords[0]),stations_m=[u,v],bank_range_along_m=float(h),treatment='compact_stop');
  if h>edge_len and args.march_seam:
   seam=L.interpolate(edge_len);a0,a1=sorted((m,g.project(seam)))
   plan.append(dict(rec,full_edge=True,cut_e_n=list(seam.coords[0]),stations_m=[a0,a1],bank_range_along_m=edge_len,treatment='seam_tail'))
   rec.update(edge=peer['id'],chunk=peer_chunk,old_endpoint_e_n=list(seam.coords[0]),bank_range_along_m=h-edge_len,terminal_plane=True)
  elif peer:
   rec['approach_edge']=peer['id']
   if args.terminal_plane:rec['terminal_plane']=True
  if args.deck_stop:rec.update(deck_seat_m=seat,terminal_plane=True)
  plan.append(rec);remove[r['osm']].append((u,v));print(r['edge'],r['name'],peer['id'] if peer else '',h,round(slope*100,1),ph);break
manifest={};
for k,rs in remove.items():
 g=ways[k];manifest[k]=dict(osm_id=int(k),source_length_m=round(g.length,5),remove=[dict(stations_m=[round(u,5),round(v,5)],witness_e_n=[list(g.interpolate(t).coords[0]) for t in (u,v)],treatment='compact_stop',bank='Canal sur, acceso conservado') for u,v in rs]);
(D/'batch.json').write_text(json.dumps(dict(schema_version=1,ways=manifest,plan=plan),ensure_ascii=False,indent=2))
