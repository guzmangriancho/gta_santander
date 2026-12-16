"""Rebuild the Ricardo León deck and its two existing crosswalk ties.

Reference: PNOA orthophoto plus street photos. This replaces native GTAR/GTAP
triangles at the bridge grade; the approaches' unrelated streets stay in place.
Use an independent output directory and a pre-Ricardo source bake, once.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import shapely as sh

sys.path.insert(0,str(Path(__file__).resolve().parents[2]))
from pipeline.tunnels.mesh_io import read_chunks
from pipeline.pilots.add_missing_sidewalks import read_ped
from pipeline.bridges.ricardo_leon_crossings import (
    refit_crossing, clip_vertical_faces, lower_nw_sidewalk, regrade_zebra,
)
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
def bake(src: Path, dst: Path) -> None:
 if dst.is_symlink() or src.resolve()==dst.resolve():
  raise ValueError('Output must be independent of the source')
 dst.mkdir(parents=True,exist_ok=True)
 for path in ('roads_mesh.bin','pedestrian_mesh.bin','road_graph.json','lane_graph.json'):
  if (dst/path).is_symlink():raise ValueError(f'Output file is a symlink: {path}')
 g=json.loads((src/'road_graph.json').read_text()); G=read_chunks(src/'roads_mesh.bin',b'GTAR'); A=geom(G[0]); B=geom(G[1]); S=geom(G[2]); ped=read_ped(src/'pedestrian_mesh.bin'); Q=geom(ped)
 e=next(x for x in g['edges'] if x['osm_id']=='31910007'); pp=np.array(e['spline_points_local']); L,at,offset=profile(pp); span=L[-1];
 # Match the physical road and the two pedestrian edges, not the road graph's original raised endpoints.
 def ax(t):return at(t)[[0,2]]
 def probe(t,l,group,y=None):
  p=offset(t,l); h=surfaces(p[[0,2]],group); return min(h,key=lambda q:abs(q-(p[1] if y is None else y)),default=None)
 ys=[probe(-.10,0,A),probe(span+.10,0,A)]; assert all(y is not None for y in ys),ys
 mid=np.linspace(.3,span-.3,160); old=[]
 for t in mid:
  p=at(t); y=probe(t,0,A); old.append(y if y is not None else p[1]);
 old=gaussian_filter1d(old,4.,mode='nearest'); before=PchipInterpolator(mid,old,extrapolate=True)
 def smooth(a):a=np.clip(a,0,1);return a*a*(3-2*a)
 from scipy.interpolate import CubicHermiteSpline
 lead_grade=(probe(-.08,0,A,ys[0])-probe(-1.2,0,A,ys[0]))/1.12
 end_grade=(probe(span+1.3,0,A,ys[1])-probe(span+.08,0,A,ys[1]))/1.22
 tt=[0.,11.,23.,38.,64.,89.,111.,span]
 # Upper curve retains the bridge crest above the railway, then descends into
 # the real crossroads and crossing without keeping the old generated step.
 hh=[ys[0],31.77,32.72,31.82,28.02,24.11,19.13,ys[1]]
 frame=PchipInterpolator(tt,hh);mm=frame.derivative()(tt);mm[0]=max(-.12,lead_grade);mm[-1]=end_grade
 vertical=CubicHermiteSpline(tt,hh,mm)
 def y0(t):return float(vertical(np.clip(t,0,span)))
 w=e['width_m']/2; outer=9.16; thickness=.72;
 ends=[]
 for i,t in enumerate([-0.15,span+0.15]):
  edge=[]
  for sg in (-1,1):
   vals=[z for gp in (S,Q) for dx in (7.85,8.30,8.75) if (z:=probe(t,sg*dx,gp,ys[i])) is not None and abs(z-ys[i])<.35]; edge.append(float(np.median(vals))-ys[i] if vals else .10)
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
   ws0=[z for gp in (S,Q) for l in (7.85,8.30,8.75) if (z:=probe(t,sg*l,gp,ys[i]+edge_asphalt[i][j])) is not None]
   h=min(ws0,key=lambda z:abs(z-ys[i]-edge_asphalt[i][j]),default=probe(t,sg*8.3,A,ys[i]))
   if h is None:h=probe(t,sg*8.3,B,ys[i]+edge_asphalt[i][j])
   if h is not None:ends[i][j]=max(.005,min(.19,float(h-ys[i]-edge_asphalt[i][j])))
 # No asphalt triangles reach the nominal outside lane at the southeast cut.
 # Recover the shared curb height from the actual adjoining footway instead of
 # extending the crossfall of the old floating bridge.
 for j,sg in enumerate((-1,1)):
  h=probe(span+.12,sg*8.30,S)
  if h is not None:edge_asphalt[1][j]=max(-.42,min(.10,h-ys[1]-.025));ends[1][j]=.025
 print('endpoint crossfall',edge_asphalt,'curb',ends)
 ss=np.unique(np.r_[0.,span,L,np.linspace(0,span,int(span/.75)+1)]); sample=np.linspace(-12,span+12,950); xy=np.array([ax(t) for t in sample]); tree=cKDTree(xy)
 # Select the old deck or the misgraded bridge footway, never an unrelated lower road or path.
 roadpoly=LineString(xy).buffer(w+.16,cap_style='flat');
 path=Polygon([offset(t,outer)[[0,2]] for t in ss]+[offset(t,-outer)[[0,2]] for t in ss[::-1]]).buffer(0)
 if path.is_empty:raise RuntimeError('broken path')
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
   if d<outer+1.6 and target-2.4<p[1]<target+1.4:report['deck']+=1;return full_window.buffer(.025)
  if k==2:
   if d<outer+3 and p[1]>target-2.2 and (abs(p[1]-y0(t))<.92 or d>w-1.2):report['sw']+=1;return full_window.intersection(LineString(xy).buffer(outer+.8,cap_style="flat"))
  if k==4:
   if d<outer+3 and target-2.3<p[1]<target+1.4 and (abs(p[1]-y0(t))<.75 or d>w-1.2):report['ped']+=1;return full_window.intersection(LineString(xy).buffer(outer+.8,cap_style="flat"))
  return None
 for k in (0,1,2): G[k]=clip_triangles(G[k],lambda f:cut(f,k),full_window)
 ped=clip_triangles(ped,lambda f:cut(f,4),full_window)
 # New build is a continuous curb, top, side and soffit; adjacent polygons meet at shared vertices.
 up=np.array([0.,1.,0.]); new=[[],[],[],[]]; asphalt=(.20,.21,.24,1.); walk=(.52,.38,.33,1.); concrete=(.47,.45,.42,1.); beam=(.39,.39,.37,1.); rail=(.27,.28,.27,1.)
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
 def rail_section(t0,t1,l0,l1,h0,h1,col, start=True, end=True):
  a,b,c,d=[point(t,l,h0) for t,l in [(t0,l0),(t0,l1),(t1,l1),(t1,l0)]]
  shift_h=up*(h1-h0); A1,B1,C1,D1=[p+shift_h for p in (a,b,c,d)]
  emit(1,[A1,B1,C1,D1],col,up);emit(1,[a,b,c,d],col,-up)
  for seq,away in [([b,B1,C1,c],b-a),([d,D1,A1,a],a-b)]:emit(1,seq,col,away)
  if start:emit(1,[a,A1,B1,b],col,a-d)
  if end:emit(1,[c,C1,D1,d],col,d-a)
 from functools import lru_cache
 @lru_cache(maxsize=None)
 def walktop(t,l):
  sg=1 if l>0 else -1
  ss0=point(t,l,max(curb(t,sg),.015))
  # Match each outside footway independently. The southeast approach has
  # different slopes on the two sides and is not parallel to the deck.
  h0=probe(-.12,l,S); h1=probe(span+.12,l,S)
  if h0 is None:h0=probe(-.12,sg*8.30,S)
  if h1 is None:h1=probe(span+.12,sg*8.30,S)
  if h0 is not None:ss0[1]+=(h0-point(0,l,max(curb(0,sg),.015))[1])*(1-smooth(t/10))
  if h1 is not None:ss0[1]+=(h1-point(span,l,max(curb(span,sg),.015))[1])*(1-smooth((span-t)/10))
  ss0[1]=max(ss0[1],point(t,sg*w)[1]+.005)
  return ss0
 for a,b in zip(ss,ss[1:]):
  for l,r in [(-w,0.),(0.,w)]:emit(0,[point(a,l),point(a,r),point(b,r),point(b,l)],asphalt,up)
  emit(1,[point(a,-outer,-thickness),point(a,outer,-thickness),point(b,outer,-thickness),point(b,-outer,-thickness)],beam,-up)
  for sg in (-1,1):
   oside=outer
   ca,cb=curb(a,sg),curb(b,sg); ca=max(ca,.015); cb=max(cb,.015); rax=point(a,sg*oside)-point(a,sg*w);ra=walktop(a,sg*oside);rb=walktop(b,sg*oside)
   emit(2,[walktop(a,sg*w),ra,rb,walktop(b,sg*w)],walk,up)
   emit(1,[point(a,sg*w),walktop(a,sg*w),walktop(b,sg*w),point(b,sg*w)],concrete,-rax)
   emit(1,[ra,point(a,sg*oside,-thickness),point(b,sg*oside,-thickness),rb],concrete,rax)
 # The blue deck rails follow the primary profile with no interior end caps.
 rails=np.unique(np.r_[3.,span-3.,L[(L>3.)&(L<span-3.)],np.arange(3.,span-3.,2.40)])
 for j,(a,b) in enumerate(zip(rails,rails[1:])):
  for sg in (-1,1):
   edge=sg*(outer-.06)
   for height in (.29,.51,.73,.99):rail_section(a,b,edge-.032,edge+.032,height,height+.055,(.10,.20,.35,1.),j==0,j==len(rails)-2)
 for t in np.arange(3.25,span-3.,2.4):
  for sg in (-1,1):
   edge=sg*(outer-.06)
   rail_section(t,t+.085,edge-.042,edge+.042,.08,1.04,(.10,.20,.35,1.))
 for k in range(4): G[k]=np.concatenate((G[k],np.asarray(new[k]).reshape(-1,3,10)))
 sha=np.r_[g['chunk_center_world_xz'][0],0.,g['chunk_center_world_xz'][1]]
 ped=refit_crossing(G,ped,sha)
 from shapely.geometry import box
 deck_footprint=path
 # A retained nearly vertical pedestrian wall was still intersecting the outer
 # vehicle lane; clip its occupied deck projection, keeping its lower continuation.
 def old_wall(f):
  p=f[:,:3].mean(0);d,i=tree.query(p[[0,2]]);t=float(sample[i]); top=f[:,1].max()
  return abs(f[:,4].mean())<.23 and np.ptp(f[:,1])>.22 and d<outer+1.1 and -3<t<span+4 and y0(t)-.20<top<y0(t)+2.1
 north_remainder=Polygon([offset(t,l)[[0,2]] for t,l in [(-1.0,-7.15),(-1.0,7.35),(.06,7.35),(.06,-7.15)]])
 ped=clip_vertical_faces(ped,deck_footprint.union(north_remainder),old_wall)
 # Cut the generated curb island where it intrudes into the southeast zebra.
 # Keep the splitter beyond the crossing and do not cut beyond actual asphalt.
 p0=np.array([offset(span+t,l)[[0,2]] for t,l in [(-.04,-7.35),(-.04,.60),(1.65,.60),(2.65,-7.35)]]); zcut=Polygon(p0)
 cover=[]
 for F in G[0]:
  p=F[:,:3].mean(0)
  if not (16.9<p[1]<18.23 and F[:,4].mean()>.6):continue
  if (np.ptp(F[:,0])<15 and np.ptp(F[:,2])<15 and np.linalg.norm(p[[0,2]]-at(span)[[0,2]])>17):continue
  H=Polygon(F[:,[0,2]])
  if H.area>1e-7 and H.intersects(zcut):cover.append(H)
 zcut=zcut.intersection(sh.union_all(cover)).buffer(0)
 def iscurb(f):
  p=f[:,:3].mean(0)
  return 17.22<p[1]<18.23 and np.linalg.norm(p[[0,2]]-at(span)[[0,2]])<14 and np.max(np.abs(f[:,6:9].mean(0)-[.52,.38,.33]))>.025
 G[2]=clip_triangles(G[2],lambda f:zcut if iscurb(f) and f[:,4].mean()>.45 else None,zcut)
 G[2]=clip_vertical_faces(G[2],zcut,lambda f:iscurb(f) and abs(f[:,4].mean())<.35)
 # A short wedge outside the new span carried the painted crossing up its old
 # GTAP wall; remove the wall only inside the original crossing plane.
 xz=box(-3726.08-sha[0],834.85-sha[2],-3721.82-sha[0],839.24-sha[2]);
 ped=clip_vertical_faces(ped,xz,lambda f:abs(f[:,4].mean())<.3 and 17.05<f[:,1].mean()<18.53 and np.linalg.norm(f[:,:3].mean(0)[[0,2]]-at(span)[[0,2]])<12)

 rebuilt_A=geom(G[0]);
 G[2]=lower_nw_sidewalk(G[2],offset,lambda t,l:probe(t,l,rebuilt_A,ys[0]))
 def ground_paint_height(xz,guess):
  vals=[h for h in surfaces(xz,rebuilt_A) if abs(h-guess)<.40]
  return max(vals,default=None)
 G[3]=regrade_zebra(G[3],ground_paint_height,offset,span)
 encode_chunks(dst/'roads_mesh.bin',G,b'GTAR',3,np.zeros(3));encode_chunks(dst/'pedestrian_mesh.bin',[ped],b'GTAP',2,np.zeros(3));print('cut rule invocations',dict(report));
 lg=json.loads((src/'lane_graph.json').read_text())
 axis=LineString(pp[:,[0,2]])
 for p in e['spline_points_local']:
  t=axis.project(sh.Point(p[0],p[2]));p[1]=round(y0(t),4)
 # Only the road nodes that genuinely share the two existing deck endpoints
 # are moved. Lane junction IDs and turns in the original graph are preserved.
 joins={e['from_node']:ys[0],e['to_node']:ys[1]}; origins={}; refit={}
 for n in g['nodes']:
  if n['id'] in joins:
   n['pos_local'][1]=round(joins[n['id']],4)
   origins[n['id']]=np.array(n['pos_local'])[[0,2]]
 for other in g['edges']:
  if other is e:continue
  for ref,pts in ((other['from_node'],other['spline_points_local']),(other['to_node'],other['spline_points_local'][::-1])):
   if ref not in joins:continue
   origin=origins[ref]; diff=joins[ref]-pts[0][1]
   for p in pts:
    d=np.linalg.norm(np.array(p)[[0,2]]-origin)
    if d>10.0:break
    p[1]=round(p[1]+diff*(1-smooth(d/10.)),4)
   refit[other['global_edge_id']]=(origin,diff)
 for lane in lg['lanes']:
  ps=lane['points_local']
  if str(lane.get('osm_id'))=='31910007':
   for i,p in enumerate(ps):
    xz=np.array(p)[[0,2]];t=axis.project(sh.Point(*xz))
    if i in (0,len(ps)-1):t=0. if np.linalg.norm(xz-pp[0,[0,2]])<np.linalg.norm(xz-pp[-1,[0,2]]) else span
    v=(at(t+.03)-at(t-.03))[[0,2]]
    l=np.dot(xz-at(t)[[0,2]],[-v[1],v[0]])/np.linalg.norm(v)
    p[1]=round(point(t,l)[1],4)
  elif lane['edge_id'] in refit:
   origin,diff=refit[lane['edge_id']]
   for p in ps:
    d=np.linalg.norm(np.array(p)[[0,2]]-origin)
    if d<13.5:p[1]=round(p[1]+diff*(1-smooth(max(d-3.5,0.)/10.)),4)
 (dst/'road_graph.json').write_text(json.dumps(g,ensure_ascii=False))
 (dst/'lane_graph.json').write_text(json.dumps(lg,ensure_ascii=False))

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--source-chunk',type=Path,required=True)
 parser.add_argument('--output-chunk',type=Path,required=True)
 args=parser.parse_args()
 bake(args.source_chunk,args.output_chunk)
