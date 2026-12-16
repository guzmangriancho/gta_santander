from pathlib import Path
import json,sys,numpy as np
from shapely import LineString,Point,STRtree
D,A,B=map(Path,sys.argv[1:]); plans=json.loads((D/'batch.json').read_text())['plan']; a,b=[json.loads((p/'map/map_data.json').read_text()) for p in (A,B)]; assert all(a[k]==b[k] for k in ('bounds','buildings','places','pois','names'))
def load(m):
 lines=[LineString(np.array(r[2]).reshape(-1,2)) for r in m['roads']];return lines,STRtree(lines)
l0,j0=load(b);l1,j1=load(a);C=json.loads((D/'test-rays.json').read_text());
for e,c in zip(plans,C):
 def nearby(x,z):
  q=Point(x,z);return tuple(round(t[i.nearest(q)].distance(q),2) for t,i in ((l0,j0),(l1,j1)))
 gone=[nearby(x,z) for x,_,z in c['gone']]; deck=[nearby(x,z) for x,_,z in c['deck']];
 print(e['edge'],f'deck {sum(v[1]<=2 for v in deck)}/{len(deck)}',f'clear {sum(v[1]>2.5 for v in gone)}/{len(gone)}',gone)
 assert all(v[1]<2. for v in deck),e['edge'];assert all(v[1]>(2.0 if e['full_edge'] else 2.5) for v in gone),e['edge']
print('Game map points agree with physical probe points; canonical non-road layers unchanged.')
