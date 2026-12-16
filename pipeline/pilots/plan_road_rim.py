"""Automatic edge-ending pass over every surveyed non-motorway candidate.

Rule (user, 2026-12-16): end each cut road at its last previous junction when
that is a real native junction and loses no frontage; otherwise end it a short
distance before the edge on firm dry ground as an ordinary street. Anything
that fails the checks is left untouched and reported for individual treatment.
"""
from pathlib import Path
import argparse,json
from collections import defaultdict,Counter
from shapely.geometry import shape,Point,LineString
from shapely.ops import substring
from PIL import Image,ImageDraw,ImageFont
import rasterio
from rasterio.windows import from_bounds
import numpy as np
R=Path(__file__).resolve().parents[2]; cli=argparse.ArgumentParser(description=__doc__)
for key in ('base','audit','survey','output'):cli.add_argument(key,type=Path)
cli.add_argument('--rejected',type=Path,help='JSON object mapping native edge IDs to QA hold reasons')
a=cli.parse_args(); W=a.base;D=a.output;D.mkdir(parents=True,exist_ok=True);S=json.loads(a.survey.read_text());audit=json.loads(a.audit.read_text())
done={p['edge'] for p in json.loads((R/'datos_reales/road_rim/canal-occidental-01.json').read_text())['plan']}
qa=json.loads(a.rejected.read_text()) if a.rejected else {}
boundary_candidates={v['edge'] for v in audit}
handled={v['edge'] for rr in S.values() for v in rr}
skipped=[(v['edge'],v['chunk'],v['name'],('Somo: separate rebuilt perimeter' if v['sector']=='Somo' else 'Pilot: separate verified cut' if v['edge'] in done else 'Main carriageway or ramp: directional routing review' if v['highway'].startswith(('motorway','trunk')) else 'Could not match source and native geometry')) for v in audit if v['edge'] not in handled or v['edge'] in done]
SETBACKS=(8,10,12,14,20,24,30,38,46,56)
fix=defaultdict(lambda:None); plans=[]
IDs={v['osm'] for q in S.values() for v in q if v['edge'] not in done}
features={str(f['properties']['osm_id']):shape(f['geometry']) for f in json.loads((R/'datos_reales/vectorial/calles_osm.geojson').read_text())['features'] if f['geometry'] and str(f['properties']['osm_id']) in IDs}
def choice_at(rec,d):
 return next((q for q in rec['choices'] if abs(q['distance']-d)<.015),None)
for k,rr in sorted(S.items()):
 G=json.loads((W/'chunks'/k/'road_graph.json').read_text());cx,cz=G['chunk_center_world_xz']
 deg=Counter()
 for e in G['edges']:
  deg[e['from_node']]+=1;deg[e['to_node']]+=1
 for rec in rr:
  edge=rec['edge']
  if edge in done:continue
  if edge in qa:skipped.append((edge,k,rec['name'],qa[edge]));continue
  e=next((x for x in G['edges'] if x['id']==edge),None)
  if e is None:skipped.append((edge,k,rec['name'],'edge missing after earlier batches'));continue
  if e['oneway']!='bidirectional':skipped.append((edge,k,rec['name'],'One-way road: verify surviving inbound and outbound connections before changing'));continue
  street=features.get(rec['osm'])
  if street is None:skipped.append((edge,k,rec['name'],'source way missing'));continue
  src,sg=rec['station'],rec['direction'];sel=None;why=''
  # Rule 1: die at the last previous junction, when that junction is real in
  # the native graph (the whole native edge goes) and keeps frontage intact.
  if rec['alts']:
   d0=rec['alts'][0]['distance'];ch=choice_at(rec,d0)
   if ch is not None and abs(d0-e['length_m'])<.6:
    old_pt=np.array(rec['endpoint']);pts=np.array(e['spline_points_local'])+[cx,0,cz]
    at_start=np.linalg.norm(pts[0]-old_pt)<np.linalg.norm(pts[-1]-old_pt)
    far=e['to_node'] if at_start else e['from_node']
    usable=[other for other in G['edges'] if far in (other['from_node'],other['to_node']) and other['id'] not in boundary_candidates and other['oneway']=='bidirectional']
    if ch['from_bank']>=max(7.5,e['width_m']*.5+5) and not ch['buildings_with_lost_frontage'] and len(usable)>=2:
     sel=('last_junction',d0,True)
    else:why=f"junction at {d0:.0f} m fails bank/frontage/usable branches (bank {ch['from_bank']}, lost {len(ch['buildings_with_lost_frontage'])}, usable branches {len(usable)})"
   elif ch is not None:why=f"junction at {d0:.0f} m is mid-edge (edge {e['length_m']:.0f} m), not a native junction"
  # Rule 2: otherwise die as an ordinary street shortly before the edge.
  if sel is None:
   for d in SETBACKS:
    ch=choice_at(rec,d)
    if ch is None or ch['is_junction']:continue
    bank_thr=10. if rec['highway'] in ('track','service') else 12.
    if ch['from_bank']>=bank_thr and abs(ch['grade_pct'])<=8 and not ch['buildings_with_lost_frontage'] and not ch['obstacles_at_turn'] and e['length_m']-d>=17.5 and rec['room']>=d-1:
     sel=('setback',float(d),False);break
  if sel is None:
   skipped.append((edge,k,rec['name'],why or 'no dry, flat, frontage-free setback fits'));continue
  treatment,d,full=sel
  # Source/native consistency: the source-planned cut must land within 2.5 m
  # of the same distance measured along the native line.
  src_cut=street.interpolate(min(max(src-sg*d,0.),street.length))
  nat=np.array(e['spline_points_local'])+[cx,0,cz];nl=LineString(nat[:,[0,2]])
  old_w=Point(rec['endpoint'][0],rec['endpoint'][2]);sa=nl.project(old_w);at_start=Point(nl.coords[0]).distance(old_w)<Point(nl.coords[-1]).distance(old_w)
  ns=sa+d if at_start else sa-d;ns=min(max(ns,0.),nl.length);ncut=nl.interpolate(ns)
  cut_world=Point(src_cut.x-435192.,4812440.-src_cut.y)
  if not full and (nl.distance(cut_world)>.6 or abs(nl.project(cut_world)-ns)>2.5):
   skipped.append((edge,k,rec['name'],f'source/native cut divergence {ncut.distance(cut_world):.1f} m'));continue
  a1,b1=sorted([src-sg*d,max(0.,min(street.length,src+sg*7.5))])
  if fix.get(rec['osm']) is None:fix[rec['osm']]={'osm_id':int(rec['osm']),'source_length_m':round(street.length,5),'remove':[]}
  fix[rec['osm']]['remove'].append(dict(stations_m=[round(a1,5),round(b1,5)],witness_e_n=[list(street.interpolate(st).coords[0]) for st in (a1,b1)],treatment=treatment,bank='Canal sur (pase automático)'))
  b=street.interpolate(min(max(src-sg*d+sg*2.,0.),street.length))
  plans.append({'edge':edge,'chunk':k,'way':rec['osm'],'highway':rec['highway'],'name':rec['name'],'full_edge':full,'cut_e_n':[src_cut.x,src_cut.y],'facing_e_n':[b.x-src_cut.x,b.y-src_cut.y],'old_endpoint_e_n':[street.interpolate(src).x,street.interpolate(src).y],'stations_m':[a1,b1],'bank_range_along_m':d,'terrain_grade_pct':choice_at(rec,d)['grade_pct'],'perpendicular_bank_clear_m':choice_at(rec,d)['from_bank'],'treatment':treatment})
(D/'batch.json').write_text(json.dumps({'schema_version':1,'ways':{k:v for k,v in fix.items() if v},'plan':plans},ensure_ascii=False,indent=2)+'\n')
assert len(plans)+len(skipped)==len(audit), (len(plans),len(skipped),len(audit))
(D/'disposition.json').write_text(json.dumps({'selected':plans,'excluded':[dict(zip(('edge','chunk','name','reason'),v)) for v in skipped]},ensure_ascii=False,indent=2)+'\n')
# PNOA overview plate of every automatic cut.
if plans:
 x=min(a['cut_e_n'][0] for a in plans)-220;y=min(a['cut_e_n'][1] for a in plans)-160;X=max(a['cut_e_n'][0] for a in plans)+220;Y=max(a['cut_e_n'][1] for a in plans)+200
 with rasterio.open(R/'datos_reales/comun/ortofoto_ref_continuo.tif') as ds:
  aa=ds.read([1,2,3],window=from_bounds(x,y,X,Y,ds.transform),out_shape=(3,860,2100),resampling=rasterio.enums.Resampling.bilinear)
 im=Image.fromarray(np.moveaxis(aa,0,2));dr=ImageDraw.Draw(im,'RGBA');pix=lambda a:((a[0]-x)/(X-x)*2100,(Y-a[1])/(Y-y)*860)
 for a in plans:
  coords=list(substring(features[a['way']],*a['stations_m']).coords);dr.line([pix(q) for q in coords],fill=(240,119,80),width=4);A,B=pix(a['cut_e_n']);dr.ellipse((A-6,B-6,A+6,B+6),fill='#f07b50',outline='white',width=2)
 f=ImageFont.truetype('/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf',26);dr.rectangle((0,0,2100,58),fill=(20,34,38,247));dr.text((22,13),f'Pase automático de bordes · {len(plans)} cortes sobre PNOA',fill='white',font=f);im.save(D/'pnoa-automatico.jpg',quality=92)
print('AUTO SELECTED',len(plans),'cuts on',len({p['way'] for p in plans}),'ways; full-edge junction removals',sum(1 for p in plans if p['full_edge']))
print('SKIPPED',len(skipped))
for s in skipped:print(' SKIP',*s)
