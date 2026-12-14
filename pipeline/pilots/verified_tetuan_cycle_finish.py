"""Remove the duplicate pedestrian surface and finish the mapped Tetuán approach.

Run from repo root on the validated pre-Tetuán meshes. No road-crossing paint
or elevation source is used. OSM supplies alignment; the existing sidewalk
supplies the deck. Verified on the original cell with an affine-plane audit.
"""
from pathlib import Path
import argparse
import hashlib
import json
import numpy as np
from shapely import union_all
from shapely.affinity import translate
from shapely.geometry import LineString, Polygon, box
from shapely.strtree import STRtree
from pipeline.pilots.cycle_finish import load_corridors, deck_footprint, whole_parts, partition, replace_group
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import read_chunks, encode_chunks, subface

parser=argparse.ArgumentParser(description=__doc__)
parser.add_argument('--write',action='store_true')
opt=parser.parse_args()
root=Path('.'); world=root/'data/processed/world'; idx=json.loads((world/'world_index.json').read_text())
chunk=next(c for c in idx['chunks'] if c['id']=='c_30_12'); center=np.array(chunk['center_world_xz']); d=world/chunk['dir']
road_path = d / 'roads_mesh.bin'
ped_path = d / 'pedestrian_mesh.bin'
expected = {
    road_path: '1c150d87302a933501ff0515d705811f64a19d5a36a40e3e5bcccd8c1aa3e0a1',
    ped_path: '6c7794751646fd5a082419f85230b6220d7158db76baf1dc8f3f04c499031f3f',
}
for path, digest in expected.items():
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        parser.error(f'{path} does not match the verified input; leave meshes unchanged')
roads = read_chunks(road_path, b'GTAR')
ped = read_chunks(ped_path, b'GTAP')[0]
areas,ids,_=load_corridors(root,idx['origin_e_n_m']); tree=STRtree(areas)
world_window=box(717.5,-446.25,728.5,-440.2)
# OSM way 1372492194 is the mapped cycleway; 1130957739 is a distinct footway.
corridor=union_all([areas[i] for i in tree.query(world_window.buffer(5),predicate='intersects') if ids[i]==1372492194]).buffer(.047).buffer(-.047).intersection(world_window)
local=translate(corridor,-center[0],-center[1])
# Keep the cut on the mapped cycle corridor and outside vehicle decks or existing markings.
exclude=union_all([deck_footprint(np.concatenate(roads[:2]),local),deck_footprint(roads[3],local).buffer(.10)])
scope=local.difference(exclude)
sidewalk=[]
for f in roads[2]:
 if f[:,4].min()<.60 or not np.allclose(f[:,6:9],[.73,.71,.67],atol=.005): continue
 p=Polygon(f[:,[0,2]])
 if p.area>1.e-8 and p.intersects(scope): sidewalk.extend(whole_parts(p.intersection(scope)))
owner=union_all(sidewalk,grid_size=.0001).buffer(0)
out=[]; removed=[]; split=0
for f in ped:
 p=Polygon(f[:,[0,2]])
 if p.area<1.e-8 or not p.intersects(owner) or f[:,4].min()<.60 or not np.allclose(f[:,6:9],[.85,.77,.66],atol=.005):
  out.append(f); continue
 cut=p.intersection(owner)
 if cut.area<1.e-7:
  out.append(f); continue
 rem=p.difference(cut); removed.append(cut); split+=1
 out.extend(subface(f,t) for t in triangles(rem))
report={'faces_split':split,'removed_union_m2':round(union_all(removed,grid_size=.0001).area,5),'scope_m2':round(scope.area,5),'owner_m2':round(owner.area,5)}
print(json.dumps(report))

# Split the existing deck in place, rather than painting a mesh on top of it.
path=d/'roads_mesh.bin'; r=roads; x,z=center
ped=np.asarray(out)
net=union_all([g for i,g in zip(ids,areas) if i==1372492194]); assert not net.is_empty
scope = translate(net.intersection(world_window), -x, -z)
stripes = translate(net.buffer(-.055).difference(net.buffer(-.161)), -x, -z)
eligible = np.isclose(r[2][:, :, 6:10], [.73, .71, .67, 1], atol=.001).all((1, 2))
exclude = union_all([
    deck_footprint(np.concatenate(r[:2]), scope),
    deck_footprint(r[3], scope.buffer(.10)).buffer(.10),
    deck_footprint(ped, scope),
    deck_footprint(r[2][~eligible], scope),
])
safe = scope.difference(exclude)
# Restore the road-side edge where a retained polygon clips the mapped stripe.
# Keep the full mapped outer limits and use the existing remaining cycle deck.
owned = safe.intersection(deck_footprint(r[2][eligible], scope)).buffer(.0002).buffer(-.0002)
# Follow the outer edge of the main continuous strip, not the tiny fragments
# outside it. Sections are clipped to the existing mapped and supported deck.
edge = []
for sx in np.linspace(725.94, 727.98, 52):
    dx = sx - x
    cut = owned.intersection(LineString([(dx, -445.06-z), (dx, -442.18-z)]))
    lines = [g for g in getattr(cut, 'geoms', [cut]) if g.geom_type == 'LineString']
    main = max(lines, key=lambda g: g.length)
    assert main.length > 1.2
    edge.append((dx, main.bounds[1]))
edge_band = Polygon(edge + [(xx, zz + .102) for xx, zz in reversed(edge)])
stripes = union_all([stripes, edge_band])
out, covered, counts = partition(r[2][eligible], safe, stripes)
print(f'cycle footprint: {covered.area:.5f} m²; red: {counts[1]:.5f}; white: {counts[2]:.5f}')
if opt.write:
    assert 20.24 < report['removed_union_m2'] < 20.29
    assert 19.90 < covered.area < 19.96
    assert abs(counts[1] + counts[2] - covered.area) < .001
    tmp = ped_path.with_suffix('.tetuan-tmp')
    encode_chunks(tmp, [ped], b'GTAP', 2, np.zeros(3))
    replace_group(road_path, 2, np.concatenate([r[2][~eligible], out]), road_path)
    tmp.replace(ped_path)
