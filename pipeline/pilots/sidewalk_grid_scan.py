"""Find monotone dry-cell stair steps in installed sidewalk polygons.

Only exact 5 m terrain-grid runs, with a straight chord inside the present
stone, qualify. Detection is not permission to cut: the apply step checks
physical supports, navigation, crossings, buildings and authored edges.
"""
from pathlib import Path
import argparse,json,sys
import numpy as np
from shapely import polygons,union_all,get_parts
from shapely.geometry import LineString,Polygon
from shapely.ops import polygonize
from shapely.affinity import translate
from pipeline.tunnels.mesh_io import read_chunks

def reduced(coords):
 p=np.asarray(coords)[:-1];d=p-np.roll(p,1,axis=0);e=np.roll(p,-1,axis=0)-p;den=np.maximum(1.e-7,np.linalg.norm(d,axis=1)*np.linalg.norm(e,axis=1));cross=d[:,0]*e[:,1]-d[:,1]*e[:,0];dot=(d*e).sum(axis=1);return p[(abs(cross)>den*.007)|(dot<=0)]

def stepped_runs(coords,shift, owner):
 p=reduced(coords)+shift;N=len(p)
 if N<7:return
 arr=np.r_[p,p[:min(N,24)]]; diff=np.diff(arr,axis=0); sz=np.linalg.norm(diff,axis=1); grid=(abs((arr-shift+250.)/5.-np.round((arr-shift+250.)/5.))<=.010).all(axis=1);kind=np.where(abs(diff[:,0])<.028,1,np.where(abs(diff[:,1])<.028,0,2));potential=grid[:-1]&grid[1:]&(kind<2)&(sz>4.90)&(sz<20.1); picks=[]
 for i in np.flatnonzero(potential[:N]):
  if not potential[i+1:i+4].all() or i+4>=len(diff):continue
  for j in range(i+4,min(i+21,len(diff))):
   if not potential[j-1]:break
   dirs=diff[i:j];P=arr[i:j+1];v=P[-1]-P[0];s=np.linalg.norm(v)
   if s>60.:break
   if s<14. or min(abs(v))<4.95 or min(np.bincount(kind[i:j],minlength=2))<2:continue
   if (((dirs*v)<-.028)&(abs(dirs)>.028)).any():break
   edge=np.abs((P[:,0]-P[0,0])*v[1]-(P[:,1]-P[0,1])*v[0])/s
   tol=float(edge.max());mean=float(edge.mean());
   if not (1.1<tol<4.05 and mean<2.5):continue
   if np.max(abs(P-shift))>247.:continue
   rise=LineString(P);flat=LineString((P[0],P[-1]));parts=list(polygonize(union_all([rise,flat],grid_size=.001)));patch=union_all(parts,grid_size=.001)
   if patch.is_empty or not 5.<patch.area<90. or patch.area>s*2.2:continue
   q=translate(patch,-shift[0],-shift[1]);l=translate(flat,-shift[0],-shift[1]);
   if owner.intersection(q).area<q.area*.997 or owner.buffer(.025).intersection(l).length<l.length-.04:continue
   picks.append((s,i,j,tol,patch,rise))
 # Longest non-overlapping verified raster runs; leave real horizontal/vertical corners intact.
 seen=set()
 for s,i,j,tol,patch,rise in sorted(picks,key=lambda q:-q[0]):
  ids=set(k%N for k in range(i,j));
  if seen&ids:continue
  seen|=ids
  yield dict(m=round(s,2),dev=round(tol,3),xy=list(rise.coords),area=round(patch.area,3))

def scan(world,keys):
 idx=json.loads((world/'world_index.json').read_text());result={};checked=0
 for c in idx['chunks']:
  k=c['id'];f=world/c['dir']/'roads_mesh.bin';
  if keys and k not in keys:continue
  checked+=1
  if not f.exists():continue
  r=read_chunks(f,b'GTAR')[2];use=(r[:,:,4]>.52).all(1)&np.isclose(r[:,:,6:9],[.73,.71,.67],atol=.002).all((1,2));xy=r[use][:,:,[0,2]];
  if len(xy)<15:continue
  origin=np.asarray(c['center_world_xz']); N=xy+origin
  if np.count_nonzero((abs((xy+250.)/5.-np.round((xy+250.)/5.))<.01).all(axis=2))<12:continue
  P=union_all(polygons(xy),grid_size=.004).buffer(0);st=[]
  for p in get_parts(P):
   if p.geom_type!='Polygon' or p.area<5:continue
   for ring in [p.exterior,*p.interiors]: st.extend(stepped_runs(ring.coords,origin,p) or [])
  if st:result[k]=st
 print('chunks scanned',checked,'candidate chunks',len(result),'segments',sum(map(len,result.values())),flush=True);return result
if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('world',type=Path);p.add_argument('out',type=Path);p.add_argument('--chunk',action='append');p.add_argument('--shard',type=int,default=0); p.add_argument('--total',type=int,default=1); a=p.parse_args(); keys=[v['id'] for v in json.loads((a.world/'world_index.json').read_text())['chunks']]; keys=set(sorted(keys)[a.shard::a.total]) if a.total>1 else set(a.chunk or []); a.out.write_text(json.dumps(scan(a.world,keys),separators=(',',':'))+'\n')
