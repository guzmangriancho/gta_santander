"""Source-led inventory and strict parking site screen."""
from collections import Counter,defaultdict
from hashlib import sha256
from pathlib import Path
import argparse,xml.etree.ElementTree as ET
import numpy as np
from pyproj import Transformer
from shapely import Point,Polygon,LineString,STRtree,box,union_all
from pipeline.marcas.border_first import polygons
import json
from shapely.geometry import shape
from shapely.ops import transform
from pipeline.marcas.parkings import WORLD,read,read_chunks,RoadDeck
from pipeline.marcas.traffic import valtags
from pipeline.marcas.border_first import generate
from gates_stitch import graph_paths as merged_paths
import pipeline.marcas.border_first as bf
bf.graph_paths=lambda c,o:[xy for _,xy in merged_paths(c,o)]
from pipeline.interchanges.perimetro import get,mesh,group_bytes,output_path,write_json
cli=argparse.ArgumentParser(description='Find and test candidate surface car parks for the existing border-first planner')
for field in ('base','out','osm'):cli.add_argument('--'+field,type=Path,required=True)
cli.add_argument('--previous-inventory',type=Path,help='Keep placements already accepted in this output base')
cli.add_argument('--retry-perimeter-of',type=Path,help='Retry only perimeter/seed failures recorded by a prior run')
args=cli.parse_args(); retry=({r['id'] for r in json.loads(args.retry_perimeter_of.read_text()) if r.get('status')=='planner_rejected' and r.get('reason') in ('site seed is not on one wide paved body','no single supported perimeter aisle')} if args.retry_perimeter_of else None)
if retry is not None:
 from pipeline.marcas.parking_spines import generate
previous={r['id'] for r in json.loads(args.previous_inventory.read_text()) if r['status']=='preview'} if args.previous_inventory else set(); B=args.base.resolve(); O=args.out.resolve()
if O.is_relative_to(B):cli.error('choose a new output outside the base')
O.mkdir(parents=True,exist_ok=True); t=ET.parse(args.osm).getroot(); conv=Transformer.from_crs('epsg:4326','epsg:25830',always_xy=True); ref=read(B/'datos_reales/island_blueprint.json'); orx,orz=ref['coordinate_reference_system']['source_origin_e_n_m'];land=transform(lambda x,z,*_:(np.asarray(x)-orx,orz-np.asarray(z)),shape(ref['island']['outline']));
trial={r['id']:r for r in json.loads((O.parent/'revision1/inventory.json').read_text()) if r.get('status')=='no_mapped_connection_into_lot'}
nodes={e.get('id'):e for e in t.findall('node')};K=sorted(read(B/WORLD/'world_index.json')['chunks'],key=lambda e:e['id']); rb=STRtree([box(m['center_world_xz'][0]-250,m['center_world_xz'][1]-250,m['center_world_xz'][0]+250,m['center_world_xz'][1]+250) for m in K]); rows=[]; found=[]; pending=defaultdict(list); segments_by_tile={}
def split_faces(a, bounds):
 # Clip each original painted triangle to its owner tile. Interpolate its full
 # vertex attributes on cut edges; never duplicate a positive-area fragment.
 minx,minz,maxx,maxz=bounds.bounds
 area=0.; faces=[]
 for tri in a:
  xy=tri[:,[0,2]]
  if (xy[:,0].max()<minx or xy[:,0].min()>maxx or xy[:,1].max()<minz or xy[:,1].min()>maxz):continue
  shape=Polygon(xy)
  if shape.area<1e-10:continue
  if np.all((xy[:,0]>=minx)&(xy[:,0]<=maxx)&(xy[:,1]>=minz)&(xy[:,1]<=maxz)):
   faces.append(tri);area+=shape.area; continue
  uv=xy[1:]-xy[0]; inverse=np.linalg.inv(uv)
  for part in polygons(shape.intersection(bounds)):
   if part.area<1e-10:continue
   coords=np.asarray(part.exterior.coords[:-1]); transformed=tri[0]+((coords-xy[0])@inverse)@(tri[1:]-tri[0]); transformed[:,[0,2]]=coords
   for i in range(1,len(coords)-1):
    row=transformed[[0,i,i+1]]; u,v=row[1:,[0,2]]-row[0,[0,2]]; cross=u[0]*v[1]-u[1]*v[0]
    if abs(cross)<1e-10:continue
    if cross*np.linalg.det(uv)<0:row=row[[0,2,1]]
    faces.append(row); area+=abs(cross)*.5
 return np.asarray(faces).reshape(-1,3,10),area

def world(e):
 a,b=conv.transform(float(e.get('lon')),float(e.get('lat')));return a-orx,orz-b
for e in list(t.findall('node'))+list(t.findall('way'))+list(t.findall('relation')):
 tags=valtags(e)
 if tags.get('amenity')!='parking' or e.get('id') not in trial or (retry is not None and e.get('id') not in retry):continue
 q=dict(id=e.get('id'),osm_type=e.tag,type=tags.get('parking'),name=tags.get('name'),access=tags.get('access')); rows.append(q)
 if e.tag=='node':
  q.update(status='point_without_parking_extent' if land.covers(Point(*world(e))) else 'outside_main_island');continue
 if e.tag=='relation':q['status']='relation_needs_ring_assembly';continue
 refs=[n.get('ref') for n in e.findall('nd')];
 if len(refs)<4 or refs[0]!=refs[-1] or any(k not in nodes for k in refs):q['status']='unclosed_outline';continue
 poly=Polygon([world(nodes[k]) for k in refs]);
 if not poly.is_valid or not land.covers(poly):q['status']='outside_main_island_or_invalid_outline';continue
 q['area_m2']=round(poly.area,1); q['world_xz']=list(poly.representative_point().coords[0]); ids=rb.query(poly,predicate='intersects'); cks=[K[i]['id'] for i in ids]; q['chunks']=cks
 if any((Point(*a).distance(poly)<8.) for a in ((1955,-885),(804,-1634),(1059,-2864))):q['status']='existing_approved_parking';continue
 if tags.get('access') in ('private','customers','destination','no','permit','delivery','residents') or tags.get('motor_vehicle') in ('no','private') or 'access:conditional' in tags:q['status']='restricted_or_uncertain_access';continue
 if tags.get('parking') not in (None,'surface') or tags.get('location') in ('underground','roof') or tags.get('surface') in ('grass','gravel','dirt','ground','unpaved','grass_paver'):q['status']='not_eligible_surface_lot';continue
 if q['id'] in previous:q['status']='retained_verified_candidate';continue
 surface_tag=tags.get('parking')=='surface' or tags.get('surface') in ('asphalt','paved','concrete','paving_stones')
 if tags.get('access') not in (None,'yes','public','permissive'):q['status']='restricted_or_uncertain_access';continue
 # No rectangularity or total-area proxy. Screen the actual supported shape.
 if poly.area<85:q['status']='insufficient_area_for_vehicle_manoeuvre';continue
 cks=[k for k in cks if (B/WORLD/'chunks'/k/'roads_mesh.bin').is_file()]
 if not cks:q['status']='no_baked_road_mesh';continue
 choices=set(); cache={}; gs={}; rel=box(*poly.buffer(24).bounds)
 for ck in cks:
  if ck not in segments_by_tile:
   _,g,c=get(B,ck); seg=[(e,LineString((np.asarray(e['spline_points_local'])+c)[:,[0,2]])) for e in g['edges'] if e['highway'] in ('service','residential','unclassified','living_street') and e['structure']=='ground' and not e['is_shared_pedestrian'] and e['length_m']>3];segments_by_tile[ck]=(seg,STRtree([ss for _,ss in seg]),g,c)
  seg,tree,g,c=segments_by_tile[ck]; cache[ck]=(c,g)
  for i in tree.query(poly,predicate='dwithin',distance=1.8):
   e,line=seg[i]
   if line.intersection(poly).length>2.5 and (line.difference(poly).length>1.5 or line.distance(poly.boundary)<.10):choices.add(str(e['osm_id']))
  gs[ck]=mesh(B,ck)
 paths=set(str(e['osm_id']) for _,g in cache.values() for e in g['edges'] if e['highway'] in ('service','living_street','residential','unclassified'))
 for wid,xy in merged_paths(cache,paths):
  route=LineString(xy[:,[0,2]])
  if route.intersection(poly).length>2.5 and route.difference(poly).length>1.5:choices.add(wid)
 fs=np.concatenate([a for g in gs.values() for a in g[:2]]); good=(np.abs(fs[:,0,6:9]-[.26,.27,.30]).max(1)<.005)&(fs[:,:,4].min(1)>.55); fs=fs[good];
 if not len(fs):q['status']='no_baked_parking_material';continue
 deck=RoadDeck((fs,),rel); asphalt=union_all(deck.polys,grid_size=.002); f=asphalt.intersection(poly); support=f.area/poly.area
 q['baked_parking_support_ratio']=round(support,4)
 if not choices:q['status']='no_mapped_connection_into_lot';continue
 # No 80% lot-wide requirement: clipping + ray / turn validation govern each bay.
 # Without the OSM surface tag need strong physical evidence, and keep layer on ground.
 if not surface_tag and (support<.80 or tags.get('layer','0')!='0' or tags.get('covered')=='yes' or tags.get('tunnel') not in (None,'no')):q['status']='surface_type_not_confirmed';continue
 pp=polygons(f); f=max(pp,key=lambda v:v.area) if pp else None
 if f is None or f.area<85:q['status']='no_continuous_parking_surface';continue
 cores=polygons(f.buffer(-5.25)) if retry is not None else []
 if retry is not None:q['seed_trial_core_count']=len(cores)
 seed=(max(cores,key=lambda c:c.area) if cores else f).representative_point(); x,z=seed.x,seed.y; a0,b0,a1,b1=poly.bounds; radius=max(x-a0,z-b0,a1-x,b1-z)+13
 occupied=[]; near_lot=poly.buffer(.5)
 for g in gs.values():
  old=g[3]; idx=np.abs(old[:,0,6:9]-[.9,.9,.9]).max(1)<.24
  for o in old[idx]:
   r=Polygon(o[:,[0,2]])
   if r.is_valid and r.area>.00005 and r.intersects(near_lot):occupied.append(r)
 occupied=union_all(occupied)
 cfg=dict(asphalt_rgb=[.26,.27,.30],border_first=True,seed_world=[x,z],search_radius_m=radius,entry_ways=sorted(choices),verified_outline_world=[list(p) for p in poly.exterior.coords]);
 spec=dict(id='osm_parking_'+q['id'],chunks=cks,stall_depth_m=5.0,stall_width_m=2.5,aisle_width_m=6.05,apron_fill=cfg)
 found.append((q,spec,poly,cache,gs,occupied)); q['status']='eligible_for_geometry_planner'
write_json(O/'inventory.json',rows); print('inventory',Counter(r['status'] for r in rows),flush=True)
accepted=[]
for q,spec,poly,cache,gs,occupied in found:
 try:
  # Explicitly preserve all drive aisles in the campus graph, not just mouths.
  road_keep=union_all([LineString((np.asarray(e['spline_points_local'])+c)[:,[0,2]]).buffer(max(1.25,float(e['width_m'])/2+.075),cap_style='round') for c,g in cache.values() for e in g['edges'] if e['structure']=='ground' and not e['is_shared_pedestrian'] and LineString((np.asarray(e['spline_points_local'])+c)[:,[0,2]]).intersects(poly.buffer(3))]);
  original_draw=bf.draw_bay_marks; proof_bays=[]
  def only_clear(paint, bays, xyz, color):
   proof_bays.extend(r for r in bays if Polygon(r).intersection(road_keep).area<.001)
   if len(proof_bays)<2:raise ValueError('mapped travel aisles preclude complete rows')
   original_draw(paint, proof_bays, xyz, color)
  bf.draw_bay_marks=only_clear
  try:p,_,aisles,initial=generate(spec,cache,gs)
  finally:bf.draw_bay_marks=original_draw
  bays=len(proof_bays); q['reserved_existing_native_aisles_removed_bays']=initial-bays; a=np.asarray(p.marks)
  if not len(a) or not all(poly.covers(Point(*v)) for v in a[:,:,[0,2]].reshape(-1,2)):raise ValueError('output exceeds proven lot outline')
  if any(poly.distance(oldpoly)<.40 for oldpoly in accepted):raise ValueError('parking input duplicates nearby lot')
  if not occupied.is_empty and any(occupied.intersection(Polygon(tri[:,[0,2]])).area>.00005 for tri in a):raise ValueError('proposed strokes overlap existing marking')
  area=sum(Polygon(t[:,[0,2]]).area for t in a)
  pieces=[]; checked=0.
  for ck,(c,_) in cache.items():
   x,z=c[[0,2]]; part,ar=split_faces(a,box(x-250,z-250,x+250,z+250)); checked+=ar
   if len(part):pieces.append((ck,part))
  if not pieces or abs(checked-area)>max(.00002,area*1e-6):raise ValueError('cannot assign all strokes to exactly one streaming tile')
 except ValueError as ex:q.update(status='planner_rejected',reason=str(ex)); print('rejected',q['id'],ex,flush=True); continue
 accepted.append(poly)
 if retry is not None:q['trial_layout']=spec['apron_fill']['trial_layout']
 q.update(status='preview',bays=bays,interior_aisles=aisles,source_ways=spec['apron_fill']['entry_ways'],paint_tiles=[ck for ck,_ in pieces]); print('preview',q['id'],bays,flush=True)
 for ck,part in pieces:pending[ck].append((part,spec,cache[ck][0]))
for ck,items in pending.items():
 dest=output_path(O/'preview',ck); dest.parent.mkdir(parents=True,exist_ok=True); source=output_path(B,ck);c=items[0][2]; arr=np.concatenate([a for a,_,_ in items]); dest.write_bytes(group_bytes(source,arr,c));
 patch=O/f'{ck}.npz';np.savez_compressed(patch,faces=arr,center=c);write_json(O/f'{ck}-sites.json',[sp for _,sp,_ in items])
write_json(O/'inventory.json',rows); print('final',Counter(r['status'] for r in rows),sum(q.get('bays',0) for q in rows),flush=True)
