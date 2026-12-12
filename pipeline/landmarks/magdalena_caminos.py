"""Dress the Magdalena peninsula ring path (Calle de la Familia Real) with lamps and benches.

Reuses existing catalogued library assets (farola_globo, banco_piedra). Placement follows
the real road geometry from the project lane graphs. Run: python pipeline/landmarks/magdalena_caminos.py
"""
from __future__ import annotations
import json, math
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
CHUNKS = ['c_34_12','c_34_13','c_35_12','c_35_13']

def ring_points():
 pts=[]
 for cid in CHUNKS:
  p=ROOT/'data/processed/world/chunks'/cid/'lane_graph.json'
  if not p.exists(): continue
  d=json.loads(p.read_text()); c=d['chunk_center_world_xz']
  for l in d['lanes']:
   if l.get('name')!='Calle de la Familia Real': continue
   key='points_local' if 'points_local' in l else 'points'
   for pt in l[key]:
    pts.append((pt[0]+c[0], pt[1]+c[1] if False else pt[2]+c[1] if len(pt)>2 else pt[1]+c[1]))
 # dedupe + greedy chain
 P=[]
 for p in pts:
  if not P or min((p[0]-q[0])**2+(p[1]-q[1])**2 for q in P)>4: P.append(p)
 chain=[P.pop(0)]
 while P:
  x,z=chain[-1]
  i=min(range(len(P)),key=lambda i:(P[i][0]-x)**2+(P[i][1]-z)**2)
  chain.append(P.pop(i))
 return chain

def resample(chain,step):
 out=[];acc=0.0
 for a,b in zip(chain,chain[1:]):
  d=math.hypot(b[0]-a[0],b[1]-a[1])
  if d<1e-6: continue
  t=step-acc
  while t<d:
   f=t/d; out.append((a[0]+(b[0]-a[0])*f,a[1]+(b[1]-a[1])*f,math.atan2(-(b[1]-a[1]),b[0]-a[0])))
   t+=step
  acc=d
 return out

def main():
 chain=ring_points()
 print('ring pts:',len(chain),'len ~',round(sum(math.hypot(b[0]-a[0],b[1]-a[1]) for a,b in zip(chain,chain[1:]))))
 items=[];pid=0
 for i,(x,z,ang) in enumerate(resample(chain,42.0)):
  side=1 if i%2 else -1
  lx,lz=x+math.sin(ang)*side*4.6, z+math.cos(ang)*side*4.6
  items.append({"id":f"camino_farola_{pid:02d}","asset_id":"farola_globo","pos_xz":[round(lx,2),round(lz,2)],"rot_deg":0.0,"scale":1,"snap_to_ground":True}); pid+=1
 for i,(x,z,ang) in enumerate(resample(chain,110.0)):
  bx,bz=x+math.sin(ang)*5.4, z+math.cos(ang)*5.4
  items.append({"id":f"camino_banco_{i:02d}","asset_id":"banco_piedra","pos_xz":[round(bx,2),round(bz,2)],"rot_deg":round(math.degrees(ang),1),"scale":1,"snap_to_ground":True})
 zdir=ROOT/'assets/mapa/zonas/magdalena/caminos'; zdir.mkdir(parents=True,exist_ok=True)
 (zdir/'zona.json').write_text(json.dumps({"id":"magdalena/caminos","nombre":"Caminos de la península de la Magdalena","activa":True,"version":1},ensure_ascii=False,indent=2)+"\n")
 (zdir/'objetos.json').write_text(json.dumps({"items":items},ensure_ascii=False,indent=1)+"\n")
 zpath=ROOT/'assets/mapa/indice_zonas.json'; zi=json.loads(zpath.read_text())
 if 'magdalena/caminos' not in zi['zonas']: zi['zonas'].append('magdalena/caminos')
 zpath.write_text(json.dumps(zi,ensure_ascii=False,indent=2)+"\n")
 print('caminos zone items:',len(items))

if __name__=='__main__':main()
