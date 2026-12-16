"""Build QA routes across the actual Ricardo León bridge approaches and zebras."""
import argparse
import json
from pathlib import Path
import sys

import numpy as np

sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline.bridges.puente_ricardo_leon import read_chunks, read_ped, geom, surfaces, profile
from scipy.interpolate import PchipInterpolator
def prepare(src: Path, dst: Path, out: Path) -> None:
 out.mkdir(parents=True,exist_ok=True)
 original=json.loads((src/'road_graph.json').read_text()); g=json.loads((dst/'road_graph.json').read_text())
 shift=np.r_[g['chunk_center_world_xz'][0],0.,g['chunk_center_world_xz'][1]]
 e=next(e for e in g['edges'] if e['osm_id']=='31910007'); B=np.array(e['spline_points_local']); L,at,off=profile(B); span=L[-1]
 P=read_chunks(dst/'roads_mesh.bin',b'GTAR'); A,K,S,Q=list(map(geom,P[:3]+[read_ped(dst/'pedestrian_mesh.bin')]));

 def fit(rows):
  original_pts = np.vstack(rows)
  n=np.r_[True,np.linalg.norm(np.diff(original_pts[:,[0,2]],axis=0),axis=1)>.03]; pts=original_pts[n]
  lengths=np.r_[0.,np.linalg.norm(np.diff(pts[:,[0,2]],axis=0),axis=1).cumsum()]; return lengths, PchipInterpolator(lengths,pts,axis=0)

 nw=np.array(next(e for e in original['edges'] if e['osm_id']=='4337050' and e['from_node']==2)['spline_points_local']);
 se=np.array(next(e for e in original['edges'] if e['osm_id']=='1581998687' and e['from_node']==51)['spline_points_local']);
 nw[0]=B[0];se[0]=B[-1];
 L0,p0=fit([nw]); L1,p1=fit([se]);

 def location(t,l):
  if t<0.: m=p0(-t); direction=-p0.derivative()(-t)
  elif t>span:m=p1(t-span); direction=p1.derivative()(t-span)
  else:return off(t,l)
  v=direction[[0,2]];m[[0,2]]+=np.array([-v[1],v[0]])*l/np.linalg.norm(v);return m

 def surface(q,groups,match=None):
  z=q if match is None else np.r_[q[0],match,q[2]]
  vals=[(float(y),k) for k,grp in enumerate(groups) for y in surfaces(q[[0,2]],grp) if abs(y-z[1])<1.8];return min(vals,default=None,key=lambda y:abs(y[0]-z[1]))

 def hits(t,l,groups):
  q=location(t,l); y=surface(q,groups)
  if y is None:return None
  q[1]=y[0];return q,y[1]

 for l in (-5.2,-1.82,1.82,5.2):
  result=[]
  for t in np.linspace(-min(12,L0[-1]-.1),span+min(12,L1[-1]-.1),163):
   loc=hits(t,l,[A]);result.append((round(t,2),loc))
  print('drive',l,'missing asphalt',[(t,location(t,l).round(2).tolist()) for t,x in result if x is None]);
  assert all(x is not None for _,x in result), (l, 'route leaves asphalt')
  if all(x is not None for _,x in result):
   pts=[(q+shift).tolist() for _,(q,k) in result]; tag=str(l).replace('-','n').replace('.','');
   for suf,r in [('nw-se',pts),('se-nw',pts[::-1])]:
    name=f'ricardo-tie-{tag}-{suf}'; (out/f'{name}.json').write_text(json.dumps({'id':name,'points':r},allow_nan=False))
 # Preserve the tested red footways and extend on measured native walk mesh to the
 # crossings and split. On the short south branch the positive sidewalk narrows.
 walk=[]
 for sign in (-1,1):
  pts=[]; bad=[]
  for t in np.linspace(-10,span+(7.5 if sign<0 else 2.8),94):
   q=off(t,sign*(8.3 if t<=span or sign<0 else 8.3-.16*(t-span)));
   hit=surface(q,[S,Q]);
   if hit is None:bad.append((round(t,2),q.round(2).tolist()));continue
   q[1]=hit[0];pts.append((q+shift).tolist())
  print('walk',sign,'missing',bad)
  assert not bad, ("Missing walking support", bad)
  walk.append(pts)
 for label,t0,dt in [('nw',-.68,0.),('se',span+.45,-.075)]:
  pts=[];bad=[]
  for l in np.linspace(-8.3,8.3,28):
   q=off(t0+dt*l,l); h=surface(q,[A,K,S,Q],31.27 if label=='nw' else 17.66)
   if h is None:bad.append((l,q));continue
   q[1]=h[0];pts.append((q+shift).tolist())
  print('zebra',label,'missing',len(bad),'ends',pts[0],pts[-1]);
  assert not bad, ("Missing walking support", bad)
  walk.append(pts)
 (out/'ricardo-walk-ties.json').write_text(json.dumps({'routes':walk,'focus':(at(span/2)+shift).tolist()},allow_nan=False))

if __name__=='__main__':
 parser=argparse.ArgumentParser(description=__doc__)
 parser.add_argument('--source-chunk',type=Path,required=True)
 parser.add_argument('--built-chunk',type=Path,required=True)
 parser.add_argument('--qa-dir',type=Path,required=True)
 args=parser.parse_args()
 prepare(args.source_chunk,args.built_chunk,args.qa_dir)
