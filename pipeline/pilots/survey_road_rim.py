from pathlib import Path
import argparse, json
from collections import defaultdict
import numpy as np
from shapely.geometry import shape,LineString,Polygon,Point,box
from shapely.ops import substring
from shapely.strtree import STRtree
R=Path(__file__).resolve().parents[2]; cli=argparse.ArgumentParser(); cli.add_argument('base',type=Path); cli.add_argument('audit',type=Path); cli.add_argument('output',type=Path); args=cli.parse_args(); W=args.base; bp=json.loads((R/'datos_reales/island_blueprint.json').read_text()); base=shape(bp['island']['outline']); L=base.boundary;target=json.loads(args.audit.read_text());
target=[i for i in target if i['sector']!='Somo' and not i['highway'].startswith(('motorway','trunk'))]
ids=set(x['osm'] for x in target); src={}; vertex=defaultdict(list); road=[]; opts=defaultdict(list)
for f in json.loads((R/'datos_reales/vectorial/calles_osm.geojson').read_text())['features']:
 if not f['geometry']:continue
 p=f['properties'];g=shape(f['geometry']); eid=str(p['osm_id'])
 if g.geom_type!='LineString':continue
 road.append((eid,p,g));
 if eid in ids:src[eid]=(p,g)
 for v in g.coords:vertex[tuple(round(x,2) for x in v)].append(len(road)-1)
bld=[shape(f['geometry']) for f in json.loads((R/'datos_reales/vectorial/edificios_catastro.geojson').read_text())['features'] if f.get('geometry')]; b=STRtree(bld);h={}
def ground(p):
 e,n=p.coords[0];cx=int((e-420500)//500);cy=int((n-4806500)//500);k=(cx,cy)
 if k not in h:
  f=W/'chunks'/f'c_{cx:02d}_{cy:02d}'/'terrain_heightmap.bin';h[k]=np.fromfile(f,'<f4').reshape(101,101) if f.exists() else None
 H=h[k]
 if H is None:return -6.
 x=(e-(420500+cx*500))/5; z=((4806500+(cy+1)*500)-n)/5;i,j=np.clip(np.floor([z,x]).astype(int),0,99); a=x-j;t=z-i
 return float(H[i,j]*(1-a)*(1-t)+H[i,j+1]*a*(1-t)+H[i+1,j]*(1-a)*t+H[i+1,j+1]*a*t)
for r in target:
 if r['osm'] not in src:continue
 p,s=src[r['osm']];x,y,z=r['endpoint'];q=Point(x+435192.,4812440.-z);m=s.project(q); v=np.asarray(r['towards_edge']); world=np.array([x,z]);
 def orient(st):
  e,n=s.interpolate(st).coords[0]; return (np.array([e-435192.,4812440.-n])-world)@v
 sig=1 if orient(m+4)>orient(m-4) else -1
 wet=s.intersection(base); parts=[p for p in getattr(wet,'geoms',[wet]) if p.geom_type=='LineString']; near=min(parts,key=lambda p:p.distance(q)) if parts else None
 if near is None:continue
 room=round(near.length,1); j=[]
 for c in s.coords:
  a=s.project(Point(c)); dist=(m-a)*sig
  if not 0.<dist<240 or dist>room+.15:continue
  ns=vertex[tuple(round(z,2) for z in c)]; alt=[]
  for i in ns:
   n,p2,g=road[i]
   if n!=r['osm'] and p2['highway'] in ('motorway','motorway_link','trunk','trunk_link','primary','primary_link','secondary','secondary_link','tertiary','tertiary_link','residential','unclassified','living_street','track','service') and not p2.get('bridge') and not p2.get('tunnel') and base.intersection(g).length>7:
    alt.append((n,p2['highway'],p2.get('name')))
  if alt:j.append(dict(distance=round(dist,2),xy=c,alternatives=alt))
 j.sort(key=lambda n:n['distance']); w=3.5 if r['highway']=='track' else 5. if r['highway']=='service' else 7. if r['highway']=='residential' else 9.0
 choices=[]
 for dist in sorted(set([8,10,12,14,20,24,30,38,46,56,64]+[c['distance'] for c in j if c['distance']<70])):
  a=m-sig*dist
  if not 0<=a<=s.length or dist>room+.12:continue
  A=s.interpolate(a);F=s.interpolate(a+sig*5);B=s.interpolate(a-sig*8);tail=substring(s,min(m,a),max(m,a)); pgrade=(ground(F)-ground(B))/13.;
  buildings_in_tail=[]
  for n in b.query(tail.buffer(13),predicate='intersects'):
   c=bld[n].centroid; a2=s.project(c); d=(m-a2)*sig; after=-.9<d<dist-1.; roof_offset=s.distance(c)
   if after:buildings_in_tail.append([round(d,1),round(roof_offset,1),round(c.x,1),round(c.y,1)])
  dir_=np.sign(sig);shortA=s.interpolate(a+dir_*1.7);safeR=shortA.buffer(w*.51+1);
  choices.append({'distance':dist,'from_bank':round(A.distance(L),1),'ground':round(ground(A),2),'grade_pct':round(pgrade*100,1),'buildings_with_lost_frontage':sorted(buildings_in_tail),'obstacles_at_turn':len(b.query(safeR,predicate='intersects')),'station':round(a,5),'xy':[round(A.x,2),round(A.y,2)],'is_junction':any(abs(dist-c['distance'])<.008 for c in j)})
 opts[r['chunk']].append(dict(r,source_length=s.length,station=m,direction=sig,room=room,alts=j,choices=choices,match_dist=round(s.distance(q),2)))
for k,v in opts.items():
 for rec in v:
  joint=[(c['distance'],c['from_bank'],len(c['buildings_with_lost_frontage'])) for c in rec['choices'] if c['is_junction']]; ends=[(c['distance'],c['from_bank'],c['grade_pct'],len(c['buildings_with_lost_frontage']),c['obstacles_at_turn']) for c in rec['choices'] if not c['is_junction']];
  if int(k[2:4])<=10:print(k,rec['osm'],rec['name'],rec['room'],'J',joint,'ends',ends)
args.output.write_text(json.dumps(opts,indent=2,ensure_ascii=False))
print('chunks',len(opts),'separate candidates',sum(map(len,opts.values())))
