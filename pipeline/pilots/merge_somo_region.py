from pathlib import Path
from collections import Counter
import argparse,json,os,shutil,struct
from shapely.geometry import shape,box
import numpy as np
R=Path(__file__).resolve().parents[2]
cli=argparse.ArgumentParser(description="Patch only the verified eastern bay chunks into a disposable preview.")
cli.add_argument('base_world',type=Path);cli.add_argument('original_blueprint',type=Path);cli.add_argument('stage_world',type=Path);cli.add_argument('preview',type=Path)
args=cli.parse_args();BASE=args.base_world.resolve();NEW=args.stage_world.resolve();OUT=args.preview.resolve();D=OUT.parent
if OUT in (BASE,NEW) or BASE in OUT.parents or NEW in OUT.parents:cli.error('Use a separate disposable preview path')
OUT.mkdir(exist_ok=True,parents=True);(OUT/'chunks').mkdir(exist_ok=True)
M=json.loads((BASE/'world_index.json').read_text());N=json.loads((NEW/'world_index.json').read_text());bp=json.loads((R/'datos_reales/island_blueprint.json').read_text());old=json.loads(args.original_blueprint.read_text());A=shape(old['somo_island']['outline']);B=shape(bp['somo_island']['outline']).union(shape(bp['somo_island']['pedrena_outline']));waterways=shape(bp['somo_island']['estuary']['outer']).union(shape(bp['somo_island']['estuary']['intertidal']));
# Wet weather changes only within the real ría and the new/removed terrestrial area.
zone=A.symmetric_difference(B).union(waterways).buffer(66.0); changed=set(); chunks={c['id']:c for c in M['chunks']};
for c in N['chunks']:
 x=420500+c['cx']*500; y=4806500+c['cy']*500; q=box(x,y,x+500,y+500)
 if (zone.intersection(q).area>10. or c["id"]=="c_39_11" or (q.intersection(A.union(B)).area>1000 and x>=438500 and y>=4811000)) and x>=436500 and y<4814050:
  changed.add(c['id']);chunks[c['id']]=c
for p in OUT.iterdir():
 if p.is_symlink():p.unlink()
for a in BASE.iterdir():
 if a.name in ('chunks','world_index.json','overview_terrain.bin','map','bahia_south_backdrop.bin'):continue
 p=OUT/a.name
 if p.exists():p.unlink()
 p.symlink_to(a,target_is_directory=a.is_dir())
for p in (OUT/'chunks').iterdir():
 if p.is_symlink():p.unlink()
for k,c in chunks.items():
 old_dir=BASE/c['dir']; new_dir=NEW/c['dir']; dest=OUT/c['dir'];
 if dest.exists() and not dest.is_symlink():shutil.rmtree(dest)
 if k not in changed:
  dest.symlink_to(old_dir,target_is_directory=True);continue
 dest.mkdir(exist_ok=True)
 for f in new_dir.iterdir():(dest/f.name).symlink_to(f)
 # Preserve canopy tints and authored decoration sidecars from the original;
 # new wet chunks have no inherited foliage. Compare terrain before finalizing existing canopy.
 if old_dir.exists():
  for f in old_dir.iterdir():
   if f.name in {'terrain_canopy.bin','pavement_blocks.json','terrain_layer_overrides.json','terrain_shading.json'} and not (dest/f.name).exists():(dest/f.name).symlink_to(f)
M['chunks']=sorted(chunks.values(),key=lambda c:(c['cy'],c['cx'])); M['totals']['active_chunks']=len(chunks)
for k,m in [('building_count','buildings'),('part_count','building_parts'),('road_edge_count','road_edges_in_chunks'),('lane_count','lanes_in_chunks'),('junction_count','junctions'),('poi_count','commercial_pois')]:
 tally=sum(c.get(k,0) for c in chunks.values());M['totals'][m]=tally
 if k in M['totals']:M['totals'][k]=tally
backdrop=R/'data/processed/world/bahia_south_backdrop.bin'
if backdrop.exists():(OUT/backdrop.name).symlink_to(backdrop)
for path in (OUT/'chunks').iterdir():
 c=chunks.get(path.name)
 if c is not None and path.joinpath('roads_mesh.bin').exists():c['has_roads_mesh']=True
for json_name,key,field in [('pedestrian_zones.json','nav_graph','ped_nav_nodes'),('pedestrian_zones.json','nav_graph','ped_nav_edges')]:
 k='nodes' if field.endswith('nodes') else 'edges'; total=0
 for c in chunks.values():
  p=OUT/c['dir']/json_name
  if p.exists():total+=len(json.loads(p.read_text()).get(key,{}).get(k,[]))
 M['totals'][field]=total
M['totals']['shop_access_doors']=sum(sum(bool(b.get('shop_access')) for b in json.loads(p.read_text()).get('buildings',[])) for c in chunks.values() if (p:=OUT/c['dir']/'buildings_and_pois.json').exists())
M['somo_bay_skyline_chunks']=['c_34_06','c_34_07','c_34_08','c_35_07','c_38_09','c_38_10','c_39_09','c_39_10','c_40_09','c_40_10','c_41_10','c_42_11']; M['totals']['chunks_with_buildings']=sum(c.get('has_buildings_mesh',False) for c in chunks.values());(OUT/'world_index.json').write_text(json.dumps(M,ensure_ascii=False,indent=2)+'\n');
# Retain untouched overview vertices; a region bake must never overwrite Santander.
OLD=(BASE/'overview_terrain.bin').read_bytes(); NEWD=(NEW/'overview_terrain.bin').read_bytes(); _,_,w,h=struct.unpack_from('<4sIII',OLD); q=np.frombuffer(OLD,'<f4',offset=16).reshape(2,h,w,3).copy(); b=np.frombuffer(NEWD,'<f4',offset=16).reshape(2,h,w,3);use=np.zeros((h,w),bool)
for k in changed:
 c=chunks[k];x,z=c['center_world_xz'];use|=(abs(q[0,:,:,0]-x)<=250.)&(abs(q[0,:,:,2]-z)<=250.)
q[:,use]=b[:,use];(OUT/'overview_terrain.bin').write_bytes(OLD[:16]+q.tobytes());
(D/'changed-chunks.json').write_text(json.dumps(sorted(changed))); print('preview replaced',len(changed),'total',len(chunks),'new buildings',M['totals']['buildings'])
# Check real mismatches along the boundary of kept ground, excluding submerged mesh.
def hmap(k):return np.fromfile(OUT/'chunks'/k/'terrain_heightmap.bin','<f4').reshape(101,101)
q=[]
for k in changed:
 c=chunks[k]; a=hmap(k)
 for u,v,l in [(1,0,0),(-1,0,1),(0,1,2),(0,-1,3)]:
  j=f"c_{c['cx']+u:02d}_{c['cy']+v:02d}"
  if j in chunks and j not in changed:
   b=hmap(j); A0,B0=[(a[:,-1],b[:,0]),(a[:,0],b[:,-1]),(a[0,:],b[-1,:]),(a[-1,:],b[0,:])][l]; m=np.maximum(A0,B0)>.03
   if m.any():q.append((round(float(np.max(abs(A0-B0)[m])),2),k,j,int(m.sum())))
print('wet/dry seams with kept chunks, largest',sorted(q,reverse=True)[:15])
