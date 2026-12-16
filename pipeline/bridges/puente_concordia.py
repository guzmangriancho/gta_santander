"""Replace the native Avenida de la Concordia deck in an isolated output.

The single public north sidewalk and the fenced south curb follow site photos.
Vertical dimensions are game approximations, not surveyed bridge clearances.
Run once against the original bake (pre-Concordia GTAR and GTAP); never overlay
or apply this generator twice to an already rebuilt chunk.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import shapely as sh

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipeline.tunnels.mesh_io import read_chunks
from pipeline.pilots.add_missing_sidewalks import read_ped
from pipeline.tunnels.mesh_io import encode_chunks,clip_triangles
from shapely.geometry import Polygon,LineString
from scipy.interpolate import PchipInterpolator
from scipy.spatial import cKDTree
from scipy.ndimage import gaussian_filter1d
from collections import Counter

def geom(a):
 a=a[a[:,:,4].mean(1)>.6]; p=sh.polygons(a[:,:,[0,2]]); mask=sh.area(p)>1e-7; return a[mask],sh.STRtree(p[mask])
def surfaces(xz,group):
 a,tr=group; ii=tr.query(sh.Point(*xz),predicate='intersects'); out=[]
 for tri in a[ii]:
  x,y,z=tri[:,:3];u,v=np.linalg.solve(np.column_stack(((y-x)[[0,2]],(z-x)[[0,2]])),xz-x[[0,2]]); out.append(x[1]+u*(y[1]-x[1])+v*(z[1]-x[1]));
 return out
def profile(P):
 L=np.r_[0.,np.linalg.norm(np.diff(P[:,[0,2]],axis=0),axis=1).cumsum()];
 def at(t):
  i=int(np.clip(np.searchsorted(L,t,side='right')-1,0,len(L)-2)); return P[i]+(P[i+1]-P[i])*(t-L[i])/(L[i+1]-L[i]);
 def at_offset(t,off):
  a=at(t); v=(at(t+.03)-at(t-.03))[[0,2]]; a[[0,2]]+=np.array([-v[1],v[0]])*off/np.linalg.norm(v);return a
 return L,at,at_offset
def bake(src: Path, dst: Path, qa: Path) -> None:
 if dst.is_symlink() or src.resolve()==dst.resolve():
  raise ValueError("Output must be an independent directory")
 dst.mkdir(parents=True,exist_ok=True)
 qa.mkdir(parents=True,exist_ok=True)
 for name in ('roads_mesh.bin','pedestrian_mesh.bin','road_graph.json','lane_graph.json'):
  if (dst/name).is_symlink():raise ValueError(f"Output file is a symlink: {name}")
 g=json.loads((src/'road_graph.json').read_text()); G=read_chunks(src/'roads_mesh.bin',b'GTAR'); A=geom(G[0]); B=geom(G[1]); S=geom(G[2]); ped=read_ped(src/'pedestrian_mesh.bin'); Q=geom(ped)
 e=next(x for x in g['edges'] if x['osm_id']=='27375969'); pp=np.array(e['spline_points_local']); L,at,offset=profile(pp); span=L[-1];
 # Match the physical road and the two pedestrian edges, not the road graph's original raised endpoints.
 def ax(t):return at(t)[[0,2]]
 def probe(t,l,group,y=None):
  p=offset(t,l); h=surfaces(p[[0,2]],group); return min(h,key=lambda q:abs(q-(p[1] if y is None else y)),default=None)
 cutL,cutR=0.,span
 ys=[probe(-.10,0,A),probe(span+.10,0,A)]; assert all(y is not None for y in ys),ys
 mid=np.linspace(.3,span-.3,160); old=[]
 for t in mid:
  p=at(t); y=probe(t,0,A); old.append(y if y is not None else p[1]);
 old=gaussian_filter1d(old,4.,mode='nearest'); before=PchipInterpolator(mid,old,extrapolate=True)
 def smooth(a):a=np.clip(a,0,1);return a*a*(3-2*a)
 from scipy.interpolate import CubicHermiteSpline
 lead_grade=(probe(-.08,0,A,ys[0])-probe(-1.2,0,A,ys[0]))/1.12
 end_grade=(probe(span+1.3,0,A,ys[1])-probe(span+.08,0,A,ys[1]))/1.22
 tt=[0.,3.,12.72,48.,72.,103.,116.,134.,147.,153.,span]
 # Preserve underpass clearance at both mapped crossing roads as the upper
 # approaches return to their actual junction surfaces. Do not follow DEM dips
 # over the two rail corridors or lower adjoining streets.
 hh=[ys[0],ys[0]+.05,10.69,10.70,10.79,11.46,11.91,10.73,8.92,8.64,ys[1]]
 frame=PchipInterpolator(tt,hh);mm=frame.derivative()(tt);mm[0]=max(0.,lead_grade);mm[-1]=end_grade
 vertical=CubicHermiteSpline(tt,hh,mm)
 def y0(t):return float(vertical(np.clip(t,0,span)))
 w=e['width_m']/2; outer=5.48; thickness=.72;
 ends=[]
 for i,t in enumerate([-0.15,span+0.15]):
  edge=[]
  for sg in (-1,1):
   vals=[z for gp in (S,Q) for dx in (4.3,4.7,5.1) if (z:=probe(t,sg*dx,gp,ys[i])) is not None and abs(z-ys[i])<.35]; edge.append(float(np.median(vals))-ys[i] if vals else .10)
  ends.append(edge)
 print('section ties',ys,ends,'replacement Y range',[round(y0(t),2) for t in np.linspace(0,span,9)])
 def curb(t,sg):
  i=0 if sg<0 else 1; l=smooth(t/8); r=smooth((span-t)/8);return r*(l*.14+(1-l)*ends[0][i])+(1-r)*ends[1][i]
 edge_asphalt=[]
 for i,t in enumerate([-.10,span+.10]):
  ash=[]
  for sg in (-1,1):
   y=probe(t,sg*(w-.10),A,ys[i]); ash.append(float(y-ys[i]) if y is not None else 0.)
  edge_asphalt.append(ash)
 for i,t in enumerate([-.10,span+.10]):
  for j,sg in enumerate((-1,1)):
   ws0=[z for gp in (S,Q) for l in (4.45,4.7,5.0) if (z:=probe(t,sg*l,gp,ys[i]+edge_asphalt[i][j])) is not None]
   h=min(ws0,key=lambda z:abs(z-ys[i]-edge_asphalt[i][j]),default=probe(t,sg*4.55,A,ys[i]))
   if h is None:h=probe(t,sg*4.55,B,ys[i]+edge_asphalt[i][j])
   if h is not None:ends[i][j]=max(.005,min(.19,float(h-ys[i]-edge_asphalt[i][j])))
 print('endpoint crossfall',edge_asphalt,'curb',ends)
 ss=np.unique(np.r_[0.,span,L,np.linspace(0,span,int(span/.75)+1)]); sample=np.linspace(-12,span+12,950); xy=np.array([ax(t) for t in sample]); tree=cKDTree(xy)
 # Select the old deck or the misgraded bridge footway, never an unrelated lower road or path.
 roadpoly=LineString(xy).buffer(w+.16,cap_style='flat');
 path=Polygon([offset(t,outer)[[0,2]] for t in ss]+[offset(t,-outer)[[0,2]] for t in ss[::-1]]).buffer(0)
 if path.is_empty:raise RuntimeError('broken path')
 edgepoly=path.difference(LineString([ax(t) for t in np.r_[-2.,ss,span+2.]]).buffer(w-.02,cap_style='flat'))
 # Clip at the full section on the outer corners; leave approach fans beyond the transverse cut.
 full_window=Polygon([offset(t,10)[[0,2]] for t in ss]+[offset(t,-10)[[0,2]] for t in ss[::-1]]).buffer(0)
 report=Counter()
 def cut(f,k):
  p=f[:,:3].mean(0); xy0=p[[0,2]]; d,q=tree.query(xy0); t=float(sample[q]); target=float(before(np.clip(t,.3,span-.3))); inside=-7<t<span+7
  if not inside:return None
  if k==0:
   if d<w+3 and (abs(p[1]-target)<.8 or abs(p[1]-y0(t))<.65):
    report['asphalt']+=1
    if abs(f[:,4].mean())<.45:return full_window.buffer(.04).intersection(roadpoly)
    return full_window.intersection(roadpoly)
  if k==1:
   if d<8.5 and target-2.4<p[1]<target+1.4:report['deck']+=1;return full_window.buffer(.025)
  if k==2:
   if d<outer+4 and p[1]>target-2.2 and (abs(p[1]-y0(t))<.92 or d>w-1.2):report['sw']+=1;return full_window.intersection(LineString(xy).buffer(outer+.8,cap_style="flat"))
  if k==4:
   if d<outer+4 and target-2.3<p[1]<target+1.4 and (abs(p[1]-y0(t))<.75 or d>w-1.2):report['ped']+=1;return full_window.intersection(LineString(xy).buffer(outer+.8,cap_style="flat"))
  return None
 for k in (0,1,2): G[k]=clip_triangles(G[k],lambda f:cut(f,k),full_window)
 ped=clip_triangles(ped,lambda f:cut(f,4),full_window)
 # New build is a continuous curb, top, side and soffit; adjacent polygons meet at shared vertices.
 up=np.array([0.,1.,0.]); new=[[],[],[],[]]; asphalt=(.20,.21,.24,1.); walk=(.62,.60,.56,1.); concrete=(.47,.45,.42,1.); beam=(.39,.39,.37,1.); rail=(.27,.28,.27,1.)
 def point(t,l,h=0.):
  p=offset(t,l);i=0 if l<0 else 1
  fall=(edge_asphalt[0][i]*(1-smooth(t/14))+edge_asphalt[1][i]*(1-smooth((span-t)/14)))*min(1.,abs(l)/w)
  p[1]=y0(t)+h+fall;return p
 def emit(k,seq,col,normal):
  for a,b,c in (seq[:3],(seq[0],seq[2],seq[3])):
   n=-np.cross(b-a,c-a);ln=np.linalg.norm(n)
   if ln<1e-8:continue
   if n@normal<0:b,c=c,b;n=-n
   new[k].append(np.array([np.r_[p,n/ln,col] for p in [a,b,c]]))
 def box(t0,t1,l0,l1,h0,h1,col, start=True, end=True):
  a,b,c,d=[point(t,l,h0) for t,l in [(t0,l0),(t0,l1),(t1,l1),(t1,l0)]]
  shift_h=up*(h1-h0); A1,B1,C1,D1=[p+shift_h for p in (a,b,c,d)]
  emit(1,[A1,B1,C1,D1],col,up);emit(1,[a,b,c,d],col,-up)
  for seq,away in [([b,B1,C1,c],b-a),([d,D1,A1,a],a-b)]:emit(1,seq,col,away)
  if start:emit(1,[a,A1,B1,b],col,a-d)
  if end:emit(1,[c,C1,D1,d],col,d-a)
 for a,b in zip(ss,ss[1:]):
  for l,r in [(-w,0.),(0.,w)]:emit(0,[point(a,l),point(a,r),point(b,r),point(b,l)],asphalt,up)
  emit(1,[point(a,-(w+.44),-thickness),point(a,outer,-thickness),point(b,outer,-thickness),point(b,-(w+.44),-thickness)],beam,-up)
  for sg in (-1,1):
   oside=outer if sg>0 else w+.44
   ca,cb=curb(a,sg),curb(b,sg); ca=max(ca,.015); cb=max(cb,.015); rax=point(a,sg*oside)-point(a,sg*w);ra=point(a,sg*oside,ca);rb=point(b,sg*oside,cb)
   emit(2,[point(a,sg*w,ca),ra,rb,point(b,sg*w,cb)],walk,up)
   emit(1,[point(a,sg*w),point(a,sg*w,ca),point(b,sg*w,cb),point(b,sg*w)],concrete,-rax)
   emit(1,[ra,point(a,sg*oside,-thickness),point(b,sg*oside,-thickness),rb],concrete,rax)
 # Match the railing joints to the primary spline and use longer rail panels
 # than the road surface. Internal panel joins have no coincident end faces.
 rails=np.unique(np.r_[1.5, span-1.5, L[(L>1.5)&(L<span-1.5)], np.arange(1.5,span-1.5,2.25)])
 for k,(a,b) in enumerate(zip(rails,rails[1:])):
  caps=(k==0,k==len(rails)-2)
  for sg in (-1,1):
   # The narrow curb on the south is not a pedestrian route.
   oside=outer if sg>0 else w+.44
   edge=sg*(oside-.04); inside=sg*(w+.075)
   for height in (.12,.24,.36,.48,.6,.94):
    box(a,b,edge-.025,edge+.025,height+.11,height+.15,rail,*caps)
   box(a,b,inside-.065,inside+.065,.58,.73,(.085,.19,.34,1.),*caps)
 for ss0 in np.arange(1.5,span-2.,2.25):
  for sg in (-1,1):
   edge=sg*((outer if sg>0 else w+.44)-.04); inside=sg*(w+.075)
   box(ss0,ss0+.075,edge-.032,edge+.032,.07,1.08,rail)
   box(ss0,ss0+.06,inside-.035,inside+.035,.08,.6,(.085,.19,.34,1.))
 for k in range(4): G[k]=np.concatenate((G[k],np.asarray(new[k]).reshape(-1,3,10)))
 encode_chunks(dst/'roads_mesh.bin',G,b'GTAR',3,np.zeros(3));encode_chunks(dst/'pedestrian_mesh.bin',[ped],b'GTAP',2,np.zeros(3));print('cut rule invocations',dict(report));
 lg=json.loads((src/'lane_graph.json').read_text())
 axis=LineString(pp[:,[0,2]])
 for p in e['spline_points_local']:
  t=axis.project(sh.Point(p[0],p[2])); p[1]=round(y0(t),4)
 # Refit matching road nodes and only their incident approach endpoints. Don't
 # let the nearby, lower Calle del Norte or either underpass set the deck height.
 joins={e['from_node']:(0.,ys[0]),e['to_node']:(span,ys[1])}
 for n in g['nodes']:
  if n['id'] in joins:n['pos_local'][1]=round(joins[n['id']][1],4)
 approach={}
 for other in g['edges']:
  if other is e:continue
  for ref,pts in ((other['from_node'],other['spline_points_local']), (other['to_node'],other['spline_points_local'][::-1])):
   if ref in joins:
    _,height=joins[ref]; old=pts[0][1]; origin=np.array(pts[0])[[0,2]]
    for p in pts:
     dist=np.linalg.norm(np.array(p)[[0,2]]-origin)
     if dist>12:break
     p[1]=round(p[1]+(height-old)*(1-smooth(dist/12)),4)
    approach[(other['global_edge_id'],ref)]=height-old
 node_xy={n['id']:np.array(n['pos_local'])[[0,2]] for n in g['nodes'] if n['id'] in joins}
 refit={}
 for ln in lg['lanes']:
  points=ln['points_local']
  if str(ln.get('osm_id'))=='27375969':
   for idx,p in enumerate(points):
    xy0=np.array([p[0],p[2]]); t=axis.project(sh.Point(*xy0))
    if idx in (0,len(points)-1):t=0. if np.linalg.norm(xy0-pp[0,[0,2]])<np.linalg.norm(xy0-pp[-1,[0,2]]) else span
    q=at(t)[[0,2]]; v=(at(t+.03)-at(t-.03))[[0,2]]; d=np.dot(xy0-q,[-v[1],v[0]])/np.linalg.norm(v)
    p[1]=round(point(t,d)[1],4)
   continue
  for (edge_id,ref),delta in approach.items():
   if ln['edge_id']!=edge_id:continue
   for glob,pts in ((ln['from_node_global'],points),(ln['to_node_global'],points[::-1])):
    origin=np.array(pts[0])[[0,2]]
    if np.linalg.norm(origin-node_xy[ref])>4:continue
    for p in pts:
     dist=np.linalg.norm(np.array(p)[[0,2]]-origin)
     if dist>12:break
     p[1]=round(p[1]+delta*(1-smooth(dist/12)),4)
    refit[glob]=delta
 # The pre-existing lane graph uses different global IDs for the raised edge
 # and approaching junctions. Refit their heights without changing turns/IDs.
 for j in lg['junction_nodes']:
  if j['node_id'] in refit:j['pos_local'][1]=round(j['pos_local'][1]+refit[j['node_id']],4)
 for connector in lg['connectors']:
  if connector['junction_node_id'] in refit:
   for p in connector['points_local']:p[1]=round(p[1]+refit[connector['junction_node_id']],4)
 (dst/'road_graph.json').write_text(json.dumps(g,ensure_ascii=False))
 (dst/'lane_graph.json').write_text(json.dumps(lg,ensure_ascii=False))
 shift=np.array([g['chunk_center_world_xz'][0],0.,g['chunk_center_world_xz'][1]])
 for lane,l in enumerate((-1.85,1.85)):
  def point_drive(t):
   if 0<=t<=span:return point(t,l)
   p=offset(t,l);p[1]=probe(t,l,A,ys[0 if t<0 else 1]);return p
  P=[(point_drive(t)+shift).tolist() for t in np.linspace(-9,span+10,82)];
  for suffix,a in [('forward',P),('reverse',P[::-1])]: (qa/f'concordia-{lane}-{suffix}.json').write_text(json.dumps({'id':f'concordia-{lane}-{suffix}','points':a}))
 walk=[]
 for sg in (1,):
  def point_ped(t):
   if 0<=t<=span:return point(t,sg*4.55,max(curb(t,sg),.015))
   p=offset(t,sg*4.55); goal=ys[0 if t<0 else 1]+edge_asphalt[0 if t<0 else 1][0 if sg<0 else 1]; opts=[h for grp in (S,Q,A,B) if (h:=probe(t,sg*4.55,grp,goal)) is not None]; p[1]=min(opts,key=lambda h:abs(h-goal)) if opts else goal;return p
  walk.append([(point_ped(t)+shift).tolist() for t in np.linspace(-4,span+4,85)])
 (qa/'concordia-walk.json').write_text(json.dumps({'routes':walk,'focus':(at(span/2)+shift).tolist()}))


if __name__ == '__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--source-chunk',type=Path,required=True)
 parser.add_argument('--output-chunk',type=Path,required=True)
 parser.add_argument('--qa-dir',type=Path,required=True)
 args=parser.parse_args()
 bake(args.source_chunk,args.output_chunk,args.qa_dir)
