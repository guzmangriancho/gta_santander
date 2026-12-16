"""Surgical first-batch pilot; operates on a fresh disposable copy, not base."""
from pathlib import Path
from collections import defaultdict,Counter
import argparse,json,sys,shutil,struct
import numpy as np
from shapely.geometry import LineString,Point,Polygon,box,mapping
from shapely import contains_xy
from shapely.ops import substring,unary_union,triangulate
from shapely.affinity import translate
from shapely.strtree import STRtree
R=Path(__file__).resolve().parents[2];sys.path.insert(0,str(R))
cli=argparse.ArgumentParser(description="Apply checked closures on a disposable world; preserves non-target geometry")
cli.add_argument('base_world',type=Path);cli.add_argument('plan',type=Path);cli.add_argument('preview',type=Path);a=cli.parse_args()
BASE=a.base_world.resolve(); W=a.preview.resolve();D=W.parent;P=json.loads(a.plan.read_text())
if BASE==W or BASE in W.parents or R in W.parents:cli.error('Use a separate disposable preview outside the repository')

from pipeline.tunnels.mesh_io import read_chunks,encode_chunks,clip_triangles
from pipeline.pilots.somo_shore_structures import Bake

def load(p):return json.loads(p.read_text())
def write(p,d):p.write_text(json.dumps(d,ensure_ascii=False,separators=(',',':'))+'\n')
def world(e,n):return np.array([e-435192.,4812440.-n]);
def utm(a):return a[0]+435192.,4812440.-a[1]

idx=load(BASE/'world_index.json'); probe_locations=[world(*r['old_endpoint_e_n']) for r in P['plan']]; pByKey={(r['chunk'],r['edge']):r for r in P['plan']}; registry={}; all_lines=[]; all_records=[]
for C in idx['chunks']:
 c=C['id'];cx,cz=C['center_world_xz'];f=BASE/C['dir']/'road_graph.json'
 if not f.is_file() or not any(max(abs(cx-x),abs(cz-z))<850 for x,z in probe_locations):continue
 G=load(f);registry[c]=(G,np.array([cx,0.,cz]));
 for e in G['edges']:
  xyz=np.array(e['spline_points_local'])+[cx,0.,cz];line=LineString(xyz[:,[0,2]]);
  if line.length<.09:continue
  all_lines.append(line);all_records.append((c,e,xyz))
T=STRtree(all_lines); edits=defaultdict(dict); clips=[]; layered=[]; layouts=[]; caps=[]; legacy_bars=defaultdict(list); label=lambda m:(m['chunk'],m['edge'])
for m in P['plan']:
 k=m['chunk'];g,base=registry[k];e=next(h for h in g['edges'] if h['id']==m['edge']);xyz=np.array(e['spline_points_local'])+base; ls=LineString(xyz[:,[0,2]]);p=Point(*world(*m['cut_e_n']));f=Point(*world(*m['old_endpoint_e_n'])); s=ls.project(p); start=Point(ls.coords[0]).distance(f)<Point(ls.coords[-1]).distance(f); w=float(e['width_m']);
 assert ls.distance(f)<.045 and (m["full_edge"] or ls.distance(p)<2.5),(m,p,ls.distance(p));
 if m['full_edge']:
  dropped=ls
  if m.get('treatment')=='seam_tail':
   anchor=xyz[0 if start else -1];delta=anchor[[0,2]]-np.array(ls.interpolate(3. if start else ls.length-3.).coords[0]);delta/=np.linalg.norm(delta)
   legacy_bars[k].append((anchor,delta,w))
  clipping=dropped.buffer(w/2+2.2,cap_style='round',quad_segs=6)
  edits[k][e['id']]=dict(mask=None,full=True,e=e)
 else:
  removed=substring(ls,0.,s) if start else substring(ls,s,ls.length);dropped=removed if removed.geom_type=='LineString' else ls
  endpoint=np.array(ls.interpolate(s).coords[0])
  for reach in (5.,12.,25.,50.):
   other=np.array(ls.interpolate(s+(-1 if start else 1)*min(reach,s if start else ls.length-s)).coords[0]);vec0=endpoint-other
   if np.linalg.norm(vec0)>1e-6:break
  vec0/=np.linalg.norm(vec0)
  ext=[tuple(endpoint+10.*vec0)]+list(dropped.coords) if start else list(dropped.coords)+[tuple(endpoint+10.*vec0)];
  clipping=LineString(ext).buffer(w/2+2.60,cap_style='flat',join_style='round',quad_segs=5)
  retained=substring(ls,s,ls.length) if start else substring(ls,0.,s)
  clipping=clipping.difference(retained.buffer(w/2+0.8,cap_style='flat',join_style='round',quad_segs=4)); clipping_raw=clipping
  # Exact terminal section for the actual native centerline and offset lanes.
  p=np.array(ls.interpolate(s).coords[0]);p0=p+ (endpoint-p)*0+np.array([0.,0.])
  for reach in (3.,12.,25.,50.):
   p0=np.array(ls.interpolate(s+(-1 if start else 1)*min(reach,s if start else ls.length-s)).coords[0]);u=p0-p
   if np.linalg.norm(u)>1e-6:break
  u/=np.linalg.norm(u); across=np.array([-u[1],u[0]]);
  if not np.isfinite(u).all() or np.linalg.norm(u)<1e-6:
   pts_distinct=[np.array(c) for c in ls.coords];vec=np.array(pts_distinct[-1])-np.array(pts_distinct[0]);u=vec/np.linalg.norm(vec);across=np.array([-u[1],u[0]])
  cap=Polygon([p-55*across,p+55*across,p+55*across+180*u,p-55*across+180*u]);
  if m.get('terminal_plane'):
   # A tile can contain an offset lane much longer or shorter than its
   # centerline. Cut that lane by the terminal plane, not the curved mask.
   # The mesh erosion follows the removed road and continues outward at the tip.
   tail=np.array(ls.coords[0 if start else -1]);toward=np.asarray(dropped.coords[1 if start else -2]);v=tail-toward;v/=np.linalg.norm(v)
   coords=list(dropped.coords); coords=([tuple(tail+5*v)]+coords if start else coords+[tuple(tail+5*v)])
   clipping=LineString(coords).buffer(w/2+2.60,cap_style='round',quad_segs=5).intersection(cap)
   clipping_raw=cap
  edits[k][e['id']]=dict(mask=clipping_raw,full=False,e=e)
  if m.get('treatment','setback')!='last_junction':caps.append((m,p,u,w))
 protect=[]
 for j in T.query(clipping,predicate='intersects'):
  kc,n,points=all_records[j]
  if (kc,n['id'])==(k,e['id']) or pByKey.get((kc,n['id']),{}).get('full_edge'):continue
  other=all_lines[j];w0=float(n['width_m']);keep=other.buffer(w0/2+(.10 if n['highway'] in ('track','service') else 1.55),cap_style='round',quad_segs=4)
  protect.append(keep)
  # Where another road crosses at a different height, its 2D protection
  # also covers the removed pavement above/below it. Keep the other deck,
  # but clip target-height triangles in the overlapping patch separately.
  if m.get('treatment')=='real_exit' and e['structure']!=n['structure'] and {'bridge','tunnel'}.intersection((e['structure'],n['structure'])):
   footprint=clipping.intersection(keep)
   if footprint.area<.002:continue
   target_s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(xyz[:,[0,2]],axis=0),axis=1))]
   other_s=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(points[:,[0,2]],axis=0),axis=1))]
   anchor=footprint.representative_point()
   dy=abs(float(np.interp(ls.project(anchor),target_s,xyz[:,1])-np.interp(other.project(anchor),other_s,points[:,1])))
   if dy>=2.65:layered.append((footprint,ls,target_s,xyz[:,1],other,other_s,points[:,1]))
 if protect:clipping=clipping.difference(unary_union(protect))
 if clipping.area>1.:clips.append(clipping); layouts.append((label(m),clipping.area))
cut_union=unary_union(clips); touched=set(edits)
for c in idx['chunks']:
 x,z=c['center_world_xz']; Q=box(x-250,z-250,x+250,z+250)
 if cut_union.intersection(Q).area>.001:touched.add(c['id'])
for path in W.iterdir() if W.exists() else []:
 if path.is_symlink():path.unlink()
W.mkdir(exist_ok=True);(W/'chunks').mkdir(exist_ok=True);(W/'map').mkdir(exist_ok=True)
for p in BASE.iterdir():
 if p.name not in ('world_index.json','chunks','map','road_end_erasure.bin'):(W/p.name).symlink_to(p,target_is_directory=p.is_dir())
for C in idx['chunks']:
 K=C['id'];f=W/C['dir'];old=BASE/C['dir']
 if f.is_symlink():f.unlink()
 if f.exists():shutil.rmtree(f)
 if K in touched:shutil.copytree(old,f)
 else:f.symlink_to(old,target_is_directory=True)

def sub3(xyz,geom):
 orig=LineString(xyz[:,[0,2]]); result=orig.difference(geom);parts=[g for g in getattr(result,'geoms',[result]) if g.geom_type=='LineString' and g.length>.075];
 if not parts:return []
 assert len(parts)==1,('split road fragment needs manual review',list(orig.coords),[(p.length,p.bounds) for p in parts]);
 proj=[orig.project(Point(v)) for v in xyz[:,[0,2]]]; s=max(0.,orig.project(Point(parts[0].coords[0])));t=min(orig.length,orig.project(Point(parts[0].coords[-1]))); s,t=sorted([s,t]);
 if s<.003 and abs(t-orig.length)<.003:return xyz
 nodes=[s]+[k for k in proj if s+.015<k<t-.015]+[t];verts=np.array([np.interp(nodes,proj,xyz[:,i]) for i in range(3)]).T
 return verts

def clip_street_faces(faces,geom):
 """Also notch vertical wall/skirt triangles where their projected segment crosses a cut."""
 if not len(faces) or geom.is_empty:return faces
 xy=faces[:,:,[0,2]];b=geom.bounds
 maybe=np.flatnonzero((xy[:,:,0].max(1)>=b[0])&(xy[:,:,0].min(1)<=b[2])&(xy[:,:,1].max(1)>=b[1])&(xy[:,:,1].min(1)<=b[3])); remaining=np.ones(len(faces),bool); pieces=[]
 for i in maybe:
  a,b,c=xy[i];ar=abs(np.linalg.det(np.stack([b-a,c-a])))*.5
  if ar>1.e-9:continue
  v=xy[i];dist=np.linalg.norm(v[: ,None]-v[None,:],axis=2);p,q=np.unravel_index(dist.argmax(),dist.shape); a=v[p];vec=v[q]-a;ll=dist[p,q]
  if ll<1e-9:
   if geom.covers(Point(v[0])):remaining[i]=False
   continue
  base=LineString([a,a+vec]); hit=base.intersection(geom)
  intervals=[g for g in getattr(hit,'geoms',[hit]) if g.geom_type=='LineString' and g.length>1e-7]
  if not intervals:continue
  u=((v-a)@vec)/ll**2; py=faces[i,:,1]; ty=np.c_[u,py]; orig=Polygon(ty); rem=orig
  if orig.area<1e-10:continue
  for item in intervals:
   vals=[base.project(Point(x))/ll for x in item.coords];rem=rem.difference(box(min(vals),min(py)-1.,max(vals),max(py)+1.))
  remaining[i]=False
  A=(ty[1:]-ty[0]).T
  for poly in getattr(rem,'geoms',[rem]):
   if poly.geom_type!='Polygon' or poly.area<1.e-10:continue
   k=np.asarray(poly.exterior.coords[:-1]); z=(np.linalg.inv(A)@(k-ty[0]).T).T;bary=np.c_[1-z.sum(1),z]; v3=bary@faces[i]
   orig_n=-np.cross(faces[i,1,:3]-faces[i,0,:3],faces[i,2,:3]-faces[i,0,:3])
   for j in range(1,len(v3)-1):
    out=v3[[0,j,j+1]];vis=-np.cross(out[1,:3]-out[0,:3],out[2,:3]-out[0,:3]);
    if np.linalg.norm(vis)<1.e-9:continue
    if vis@orig_n<0:out=out[[0,2,1]]
    pieces.append(out)
 base=clip_triangles(faces[remaining],lambda _:geom,geom)
 return np.concatenate([base,np.asarray(pieces).reshape(-1,3,10)])

def clip_layered(faces,cx,cz):
 if not len(faces):return faces
 Q=box(cx-250,cz-250,cx+250,cz+250)
 for mask,target,ts,hy,other,os,oy in layered:
  if not Q.intersects(mask):continue
  local=translate(mask,-cx,-cz);a,b,c,d=local.bounds
  ext=faces[:,:,[0,2]];cand=np.flatnonzero((ext[:,:,0].max(1)>=a)&(ext[:,:,0].min(1)<=c)&(ext[:,:,1].max(1)>=b)&(ext[:,:,1].min(1)<=d));ids=[]
  for i in cand:
   face=faces[i]; mean=face[:,:3].mean(axis=0);p=Point(mean[0]+cx,mean[2]+cz)
   y0=float(np.interp(target.project(p),ts,hy));y1=float(np.interp(other.project(p),os,oy))
   if abs(mean[1]-y0)<1.55 and abs(mean[1]-y0)+.65<abs(mean[1]-y1):ids.append(i)
  if ids:
   keep=np.ones(len(faces),dtype=bool);keep[ids]=False
   faces=np.concatenate([faces[keep],clip_street_faces(faces[ids],local)])
 return faces

def maps_for_chunk(C):
 K=C['id'];p=W/C['dir'];cx,cz=C['center_world_xz'];offset=np.array([cx,0.,cz]);clip=translate(cut_union,-cx,-cz)
 f_pz=p/'pedestrian_zones.json'; pz=load(f_pz) if f_pz.exists() else {}; protected=[]
 for e in pz.get('nav_graph',{}).get('edges',[]):
  if e['kind'] in ('path','footway','cycleway','steps','track'):
   q=LineString([(x,z) for x,y,z in e['points_local']]);
   if q.intersects(clip):protected.append(q.buffer(e.get('width_m',2.)*.5+.24,cap_style='round'))
 pedclip=clip.difference(unary_union(protected)) if protected else clip
 for name,magic in [('roads_mesh.bin',b'GTAR'),('pedestrian_mesh.bin',b'GTAP')]:
  f=p/name
  if not f.is_file():continue
  groups=read_chunks(f,magic)
  gclip=pedclip if magic==b'GTAP' else clip
  groups=[clip_street_faces(group,gclip) for group in groups]
  if magic==b'GTAP' and legacy_bars.get(K):
   # These narrowly matched red/white closure panels were built into GTAP,
   # sometimes overlapping a protected path. Remove the panels, not the path.
   col0=np.array([.86,.12,.10]);col1=np.array([.93,.93,.90]);clean=[]
   for group in groups:
    rgb=group[:,:,6:9];red=(np.abs(rgb-col0)<.005).all(axis=(1,2));white=(np.abs(rgb-col1)<.005).all(axis=(1,2));drop=np.zeros(len(group),bool)
    for anchor,v0,w in legacy_bars[K]:
     vv=group[:,:,[0,2]]+[cx,cz]-anchor[[0,2]];along=vv@v0;cross=vv@np.array([-v0[1],v0[0]])
     drop|=(red|white)&(np.abs(along)<=2.2).all(axis=1)&(np.abs(cross)<=w*.60+.25).all(axis=1)&(np.abs(group[:,:,1]-anchor[1])<=1.7).all(axis=1)
    print(K,'removed old closure panel faces',int(drop.sum()));clean.append(group[~drop])
   groups=clean
  if magic==b'GTAR':groups=[clip_layered(group,cx,cz) for group in groups]
  encode_chunks(f,groups,magic,3 if magic==b'GTAR' else 2,np.zeros(3))
 f=p/'debug_logic_mesh.bin'
 if f.exists():
  raw=f.read_bytes(); h,ver,group,n,m=struct.unpack_from('<4sIIII',raw); assert (h,ver,group)==(b'GTAD',3,1);x=np.frombuffer(raw,'<f4',n*3,20).reshape(-1,3); col=np.frombuffer(raw,'<f4',n*4,20+n*12).reshape(-1,4);tri=np.frombuffer(raw,'<u4',m,20+n*28).reshape(-1,3);face=np.c_[x,np.zeros_like(x),col][tri]; new=clip_triangles(face,lambda _:clip,clip).reshape(-1,10);vs,ix=np.unique(np.round(new,5),axis=0,return_inverse=True);f.write_bytes(struct.pack('<4sIIII',b'GTAD',3,1,len(vs),ix.size)+np.asarray(vs[:,:3],'<f4').tobytes()+np.asarray(vs[:,6:],'<f4').tobytes()+np.asarray(ix,'<u4').tobytes())
 # Remove local walkway/nav fragments overlapping the removed street, retaining
 # unrelated roads, access, objects and paths outside the swept footprint.
 f=p/'pedestrian_zones.json'
 if f.is_file():
  PZ=load(f);ng=PZ['nav_graph']; l_nodes={a['id']:a for a in ng['nodes']}; newe=[]; next_id=1+max(l_nodes,default=-1)
  for e in ng['edges']:
   pts=np.array(e['points_local']);ln=LineString(pts[:,[0,2]]);
   if ln.length<.05 or ln.intersection(pedclip).length<.10:newe.append(e);continue
   if e['kind']=='crosswalk' and pedclip.covers(ln.interpolate(.5,normalized=True)):continue
   if e['kind'] not in ('procedural_sidewalk','sidewalk','crossing','crosswalk','procedural_crossing','shared_street','plaza_walk','living_street','pedestrian','corridor'):
    raise ValueError((K,'validate independent pedestrian path',e['kind'],e['id']))
   orig=LineString(pts[:,[0,2]]); result=orig.difference(pedclip); parts=[g for g in getattr(result,'geoms',[result]) if g.geom_type=='LineString' and g.length>.075]
   if not parts:continue
   proj=[orig.project(Point(v)) for v in pts[:,[0,2]]]
   first=True
   for piece in parts:
    if not first:e=dict(e);e['id']=next_id*10+len(newe);e['from_node']=None;e['to_node']=None
    ss=max(0.,orig.project(Point(piece.coords[0])));tt=min(orig.length,orig.project(Point(piece.coords[-1])));ss,tt=sorted([ss,tt])
    nodes=[ss]+[q for q in proj if ss+.015<q<tt-.015]+[tt];pp=np.array([np.interp(nodes,proj,pts[:,i]) for i in range(3)]).T
    for t,node in ((0,'from_node'),(-1,'to_node')):
     l_nodes[next_id]=dict(id=next_id,pos_local=pp[t].round(3).tolist(),is_chunk_border=False);e[node]=next_id;next_id+=1
    e['points_local']=pp.round(3).tolist();e['length_m']=round(LineString(pp[:,[0,2]]).length,2);newe.append(e);first=False
  connected={n for e in newe for n in (e['from_node'],e['to_node'])}; old=ng['edge_count'],ng['node_count'];ng['nodes']=[p for j,p in l_nodes.items() if j in connected];ng['edges']=newe;ng['node_count']=len(ng['nodes']);ng['edge_count']=len(newe)
  idx['totals']['ped_nav_edges']+=ng['edge_count']-old[0];idx['totals']['ped_nav_nodes']+=ng['node_count']-old[1]
  cuts_orient={r['way'] for r in P['plan'] if r['chunk']==K}; PZ['crossings']=[q for q in PZ['crossings'] if str(q.get('road_osm_id')) not in cuts_orient or not clip.covers(Point(q['pos_local'][0],q['pos_local'][2]))];PZ['crossing_count']=len(PZ['crossings'])
  write(f,PZ)
 if K not in edits:return
 f=p/'road_graph.json';road=load(f); n_nodes={n['id']:n for n in road['nodes']};max_id=max(n_nodes)+1;upd=[]; changed_local={};
 for e in road['edges']:
  if e['id'] not in edits[K]:upd.append(e);continue
  how=edits[K][e['id']];changed_local[(e['global_edge_id'],e['osm_id'])]=how
  if how['full']:continue
  vv=np.array(e['spline_points_local']);
  try:new=sub3(vv,translate(how['mask'],-cx,-cz))
  except AssertionError as ex:raise AssertionError((K,e['id'],'road',ex))
  if not len(new):continue
  for i2,node in ((0,'from_node'),(-1,'to_node')):
   if np.linalg.norm(new[i2]-vv[i2])>.01:
    n_nodes[max_id]=dict(id=max_id,pos_local=new[i2].round(3).tolist(),is_chunk_border=False,degree=1,is_intersection=False);e[node]=max_id;max_id+=1;
  e['spline_points_local']=new.round(3).tolist();e['length_m']=round(LineString(new[:,[0,2]]).length,2);upd.append(e)
 deg=Counter(i for e in upd for i in (e['from_node'],e['to_node']));new_nodes=[]
 for k,n in n_nodes.items():
  if k not in deg:continue
  n['degree']=deg[k];n['is_intersection']=deg[k]>=3;new_nodes.append(n)
 old_e=road['edge_count'];road['nodes']=new_nodes;road['edges']=upd;road['node_count']=len(new_nodes);road['edge_count']=len(upd);write(f,road);idx['totals']['road_edges_in_chunks']+=len(upd)-old_e;C['road_edge_count']=len(upd)
 f=p/'lane_graph.json';lane=load(f); new_lanes=[]; drop_lane=set(); edited_lane=set(); new_endpoints={};
 for e in lane['lanes']:
  how=changed_local.get((e['edge_id'],e['osm_id']));
  if not how:new_lanes.append(e);continue
  if how['full']:drop_lane.add(e['lane_id']);continue
  edited_lane.add(e['lane_id']);vv=np.array(e['points_local']);
  try:new=sub3(vv,translate(how['mask'],-cx,-cz))
  except AssertionError as ex:raise AssertionError((K,e['lane_id'],e['edge_id'],'lane',ex))
  if not len(new):drop_lane.add(e['lane_id']);continue
  for ii,k2 in [(0,'from_node_global'),(-1,'to_node_global')]:
   if np.linalg.norm(new[ii]-vv[ii])>.015:
    id=(e['edge_id'],e[k2]);e[k2]=new_endpoints.setdefault(id,300000+1000*C['cx']+9*len(new_endpoints)+C['cy']);
  e['points_local']=new.round(3).tolist();new_lanes.append(e)
 original=lane['lane_count'];old_j=lane['junction_count'];lane['lanes']=new_lanes;lane['lane_count']=len(new_lanes);ln={e['lane_id']:e for e in new_lanes}
 lane['connectors']=[v for v in lane['connectors'] if v['from_lane_id'] not in drop_lane and v['to_lane_id'] not in drop_lane and (v['from_lane_id'] not in edited_lane or ln[v['from_lane_id']]['to_node_global']==v['junction_node_id']) and (v['to_lane_id'] not in edited_lane or ln[v['to_lane_id']]['from_node_global']==v['junction_node_id'])];
 lane['connector_count']=len(lane['connectors']);write(f,lane);idx['totals']['lanes_in_chunks']+=len(new_lanes)-original;C['lane_count']=len(new_lanes)
for c in idx['chunks']:
 if c['id'] in touched:maps_for_chunk(c)
B=Bake(W)
def retained_deck_sampler(chunk,anchor):
 C=next(c for c in idx['chunks'] if c['id']==chunk);cx,cz=C['center_world_xz'];f=BASE/C['dir']/'roads_mesh.bin';
 groups=read_chunks(f,b'GTAR');faces=np.concatenate(groups[:2]); P=faces[:,:,[0,2]]+[cx,cz];near=(np.linalg.norm(P.mean(axis=1)-anchor,axis=1)<22.);P=P[near];ys=faces[near,:,1];
 a=P[:,0];v=P[:,1]-a;w=P[:,2]-a;det=v[:,0]*w[:,1]-v[:,1]*w[:,0];good=abs(det)>1.e-7;a,v,w,det,ys=a[good],v[good],w[good],det[good],ys[good];
 def height(point):
  q=point-a;u=(q[:,0]*w[:,1]-q[:,1]*w[:,0])/det+tolerance;t=(v[:,0]*q[:,1]-v[:,1]*q[:,0])/det+tolerance;hit=(u>=0)&(t>=0)&(u+t<=1.+3*tolerance);
  assert np.any(hit),(chunk,point,'no retained road deck at fence footing');return float(np.max((ys[:,0]+(u-tolerance)*(ys[:,1]-ys[:,0])+(t-tolerance)*(ys[:,2]-ys[:,0]))[hit]))
 tolerance=1.e-6
 return height
for m,p,u,w in caps:
 d=np.array([-u[1],u[0]]);q=p+max(2.9,w*.66)*u
 if m.get('treatment')=='compact_stop':
  # Existing approaches with frontage do not have room for a full pad.
  # Use a fence seated on dry ground just past the retained asphalt lip.
  seat=m.get('deck_seat_m');q=p+(seat if seat is not None else .60)*u
  height=retained_deck_sampler(m['chunk'],q) if seat is not None else lambda point:B.ground(*utm(point));width=.42 if seat is not None else .47; rail=.44 if seat is not None else .50
  for k in (-width,0.,width):
   x=q+w*k*d;e0=utm(x-.13*d);e1=utm(x+.13*d);y=height(x)
   B.box(*e0,*e1,.22,y+.94,y+.94,1.0,'timber')
  a,b=q-w*rail*d,q+w*rail*d
  for h in (.40,.72):B.box(*utm(a),*utm(b),.15,height(a)+h,height(b)+h,.16,'timber')
  continue
 # Terrain-tessellated turnaround seats onto steep native approaches, rather
 # than floating a single flat polygon across a sloping road.
 s0=max(2.9,w*.66); cap_len=s0+.65; across=np.linspace(-1.,1.,9)
 stations=[-.24,.2,.65,1.3,2.05,s0,cap_len]
 def surf(a,l):
  width=np.interp(a,[-.24,.42,1.5,s0,cap_len],[w*.5,w*.51,w*.76,w*.75,w*.53]);e,n=utm(p+a*u+l*width*d)
  return B.pos(e,n,B.ground(e,n)+.096)
 for a,b1 in zip(stations,stations[1:]):
  for l,h in zip(across,across[1:]):
   B.quad(surf(a,l),surf(a,h),surf(b1,h),surf(b1,l),'sand_gravel',1,[0.,1.,0.])
 for k in np.linspace(-w*.47,w*.47,3):
  x=q+d*k;e0=utm(x-.13*d);e1=utm(x+.13*d); y=B.ground(*utm(x)); B.box(*e0,*e1,.24,y+.86,y+.86,1.02,'timber')
 a,b=utm(q-w*.49*d),utm(q+w*.49*d)
 for h in (.43,.74):B.box(*a,*b,.13,B.ground(*a)+h,B.ground(*b)+h,.13,'timber')
B.apply();write(W/'world_index.json',idx)
# Sparse 2 m paint suppression pages. It clears underlying road colour only;
# the native grass, sand, rock, geometry and neighbouring street stay put.
paint=cut_union.buffer(.46); pages={}; step=2.; side=256; pad=6.
base_paint=BASE/'road_end_erasure.bin'
if base_paint.exists():
 raw=base_paint.read_bytes(); h,ver,seq,n=struct.unpack_from('<4sIII',raw); assert (h,ver,seq)==(b'GTPX',1,side) and (16+n*(8+side*side))==len(raw)
 for i in range(n):
  pos=16+i*(8+side*side);x,z=struct.unpack_from('<II',raw,pos);pages[x,z]=np.frombuffer(raw,'uint8',side*side,pos+8).reshape(side,side)
for c in idx['chunks']:
 x,z=c['center_world_xz']; q=box(x-250-pad,z-250-pad,x+250+pad,z+250+pad)
 if q.intersection(paint).area<.1:continue
 A,B=np.meshgrid(x-250-pad+(np.arange(side)+.5)*step,z-250-pad+(np.arange(side)+.5)*step)
 vals=np.mean([contains_xy(paint,A+dx,B+dz) for dx,dz in [(-.45,-.45),(.45,-.45),(-.45,.45),(.45,.45)]],axis=0)
 key=(c['cx'],idx['grid_size_x_y'][1]-1-c['cy']); v=np.round(vals*255).astype('uint8');pages[key]=np.maximum(v,pages[key]) if key in pages else v
raw=struct.pack('<4sIII',b'GTPX',1,side,len(pages))+b''.join(struct.pack('<II',cx,cy)+im.tobytes() for (cx,cy),im in sorted(pages.items()))
(W/'road_end_erasure.bin').write_bytes(raw)
print('affected',sorted(touched),'clip area',layouts)
