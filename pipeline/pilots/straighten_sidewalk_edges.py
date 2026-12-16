"""Trim proven 5 m staircase edges and remove Maura's duplicate apron overlay.

Run with python -m pipeline.pilots.straighten_sidewalk_edges. The source world
is read-only. Output contains only changed GTAR chunks, an audit and test rays.
No terrain, roads, markings, cycle paths or nav graphs are written.
"""
from __future__ import annotations

import argparse
from collections import Counter
import importlib
import json
from pathlib import Path
import sys

import numpy as np
from shapely import STRtree, box, get_parts, polygons, union_all
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import polygonize

from pipeline.pavement_blocks import contour_dry, load_boundary_locks
from pipeline.pavement_migrate import replace_sidewalk_group
from pipeline.src.urban_boolean import _sample_chunk_hm_batch
from pipeline.tunnels.geometry import orient_face
from pipeline.tunnels.mesh_io import clip_triangles, encode_chunks, read_chunks
from pipeline.pilots.sidewalk_grid_scan import scan

ROOT = Path(__file__).resolve().parents[2]
STONE = np.array([.73, .71, .67])
LIP = np.array([.57, .55, .51])


def rgb(faces, color):
    return np.isclose(faces[:, :, 6:9], color, atol=.002).all((1, 2))


def foot(faces):
    return (faces[:, :, 4] > .52).all(1)


def geo_index(faces):
    return STRtree(polygons(faces[:, :, [0, 2]]))


def road_cut_index(root):
    manifest = json.loads((root/'datos_reales/road_terminals.json').read_text())
    return STRtree([LineString([(x - 435192, 4812440 - y) for x, y in cut['witness_e_n']]).buffer(8.)
                    for way in manifest['ways'].values() for cut in way.get('remove', [])
                    if len(cut.get('witness_e_n', [])) == 2])


def nav_index(chunk):
    fn = chunk/'pedestrian_zones.json'
    if not fn.exists():
        return STRtree([])
    graph = json.loads(fn.read_text())['nav_graph']
    return STRtree([LineString(np.asarray(e['points_local'])[:, [0, 2]]).buffer(max(1.1, e['width_m']*.5 + .55))
                    for e in graph['edges'] if len(e['points_local']) >= 2])


def buildings_index(chunk):
    fn = chunk/'buildings_and_pois.json'
    if not fn.exists():
        return STRtree([])
    geoms = []
    for b in json.loads(fn.read_text())['buildings']:
        for p in b.get('parts', []):
            coords = p.get('outer_ring_local', [])
            if len(coords) >= 3:
                geom = Polygon(np.asarray(coords)[:, -2:]).buffer(0)
                if not geom.is_empty:
                    geoms.append(geom.buffer(.85))
    return STRtree(geoms)


def intersects(tree, geom):
    return bool(len(tree.query(geom, predicate='intersects')))


def skirt(chord, opening, hm, top):
    a, b = np.asarray(chord.coords)[[0, -1]]
    direction = b-a
    side = np.array([-direction[1], direction[0]])/np.linalg.norm(direction)
    midpoint = (a+b)*.5
    if not opening.covers(Point(midpoint+side*.06)):
        side *= -1
    # Split at the native cell grid and its NW–SE diagonal so the edge is seated at grade.
    t = [0., 1.]
    for axis, off in ((0, 250.), (1, 250.)):
        if abs(direction[axis]) > 1e-8:
            t.extend((k - a[axis] - off) / direction[axis] for k in np.arange(0., 505., 5.))
    diag = direction[0]-direction[1]
    if abs(diag) > 1e-8:
        t.extend((k - (a[0]-a[1]))/diag for k in np.arange(-500., 505., 5.))
    P = a + np.array(sorted({round(v, 8) for v in t if 0. <= v <= 1.}))[:, None] * direction
    H = _sample_chunk_hm_batch(hm, -250., -250., 5., P)
    U = np.c_[P[:,0],H+top,P[:,1]]
    L = np.c_[P[:,0],H-.022,P[:,1]]
    normal = np.array([side[0], 0., side[1]])
    walls = []
    for i in range(len(P)-1):
        for K in ([U[i],L[i],L[i+1]], [U[i],L[i+1],U[i+1]]):
            if np.linalg.norm(np.cross(K[1]-K[0],K[2]-K[0])) > 1e-7:
                walls.append(np.column_stack([orient_face(K,normal,godot=True), np.tile(np.r_[normal,LIP,1.],(3,1))]))
    return walls


def protect_maura(root, source, f, groups):
    # Use the exact authored glass-free quay top rather than a guessed line in the photo.
    sys.path.insert(0, str(root/'pipeline/landmarks'))
    calderon = importlib.import_module('muelle_calderon')
    orig = calderon.authored_park()
    assert np.allclose(orig[:,:,1], 4.14, atol=.002)
    mask = union_all(polygons(orig[:,:,[0,2]]), grid_size=.004).buffer(0)
    # Only the retained Maura apron west of the Calderón seam. Its working red
    # bike finish is a different GTAR color and is never removed here.
    mask = mask.intersection(box(-215.,94.,-116.,166.))
    center = np.array(source['center_world_xz']);loc=translate(mask,-center[0],-center[1]);G=groups[2]
    gray = rgb(G, STONE) & (G[:,:,1].min(1)>3.98) & (G[:,:,1].max(1)<=4.30)
    lip = rgb(G, LIP)&(G[:,:,1].max(1)>4.13)&(G[:,:,1].max(1)<=4.30)&(abs(G[:,:,4])<.18).all(1)
    edited = gray | lip
    tops = foot(G)&gray
    topplan=union_all(polygons(G[tops][:,:,[0,2]]),grid_size=.004).buffer(0)
    patch=topplan.intersection(loc)
    if patch.is_empty:
        return G,None
    keep=clip_triangles(G[edited],lambda _:loc,loc)
    return np.concatenate([G[~edited],keep]),patch


def heal_chunk(root, world, out, source, candidates, maura, top, clearance, locks):
    key=source['id'];chunk=world/source['dir'];f=chunk/'roads_mesh.bin';groups=read_chunks(f,b'GTAR');G=groups[2]
    origin=np.asarray(source['center_world_xz']); x,z=origin
    home=out/source['dir'];hm=np.fromfile(chunk/'terrain_heightmap.bin','<f4').reshape(101,101)
    ground=_sample_chunk_hm_batch(hm,-250.,-250.,5.,G[:,:,[0,2]].reshape(-1,2)).reshape(-1,3)
    target=rgb(G,STONE)&foot(G)&(abs(G[:,:,1]-ground-top)<.052).all(1)
    at_grade=geo_index(G[target])
    # Other finishes are always locked, including red cycleway and white paint.
    other=geo_index(G[foot(G)&~target]); road=geo_index(np.concatenate([r[foot(r)] for r in (groups[0],groups[1],groups[3])]));
    nav=nav_index(chunk); buildings=buildings_index(chunk)
    reject=Counter(); accepted=[]; ribbons=[]; walls=[]
    for a in candidates:
        P=np.array(a['xy'])-origin
        steps=LineString(P); chord=LineString(P[[0,-1]])
        patch=union_all(list(polygonize(union_all([steps,chord],grid_size=.001))),grid_size=.001)
        if patch.area<=4.9:
            reject['no usable chord']+=1;continue
        neighborhood=patch.envelope.buffer(6.0)
        nearby=at_grade.query(neighborhood,predicate='intersects')
        scene=union_all(at_grade.geometries[nearby],grid_size=.004).buffer(0).intersection(neighborhood)
        for earlier in ribbons:
            if earlier.intersects(neighborhood):scene=scene.difference(earlier)
        if scene.intersection(patch).area < patch.area*.997:
            reject['not just the generic at-grade edge']+=1;continue
        if intersects(road,patch.buffer(.50)) or intersects(other,patch.buffer(.135)):
            reject['road, curb or other finish']+=1;continue
        if intersects(nav,patch) or intersects(buildings,patch):
            reject['building or pedestrian access']+=1;continue
        world_p=translate(patch,x,z)
        if clearance.query(world_p,predicate='intersects').size or not world_p.disjoint(locks):
            reject['protected boundary or road end']+=1;continue
        if (chunk/'terrain_contour.bin').exists():
            dry=contour_dry(chunk,origin,world_p.envelope.buffer(.05))
            if world_p.difference(dry).area>.04:
                reject['coast or terrain cutout']+=1;continue
        B=np.array([p.coords[0] for p in (patch.representative_point(),*([chord.interpolate(s,normalized=True) for s in np.linspace(0.,1.,11)]))]);
        if _sample_chunk_hm_batch(hm,-250.,-250.,5.,B).min()<.95:
            reject['water-level ground']+=1;continue
        new=scene.difference(patch).buffer(0)
        if len([p for p in get_parts(new) if p.area>.08])!=len([p for p in get_parts(scene) if p.area>.08]):
            reject['would disconnect a paved area']+=1;continue
        ribbons.append(patch); walls.extend(skirt(chord,patch,hm,top)); accepted.append(a)
    # Existing skirt faces along the old raster edge are trimmed too, so no leftover dark ticks.
    if ribbons:
        cut=union_all(ribbons,grid_size=.001).buffer(0);lip=rgb(G,LIP)&(abs(G[:,:,4])<.18).all(1)&(abs(G[:,:,1].max(1)-(ground+top).max(1))<.31)
        chosen=target|lip
        softened=cut.buffer(.006)
        new=clip_triangles(G[chosen],lambda _:softened,softened)
        G=np.concatenate([G[~chosen],new,np.asarray(walls).reshape(-1,3,10)])
    maura_patch=None
    if maura:
        groups[2]=G;G,maura_patch=protect_maura(root,source,f,groups)
    if accepted or maura_patch is not None:
        home.mkdir(parents=True,exist_ok=True); final=home/f.name; tmp=home/'.sidewalk.tmp'
        encode_chunks(tmp,[G],b'GTAR',3,np.zeros(3));final.write_bytes(replace_sidewalk_group(f.read_bytes(),tmp.read_bytes()[12:]));tmp.unlink()
    return {'accepted':accepted,'rejected':dict(reject),'maura_m2':round(maura_patch.area,2) if maura_patch is not None else 0.},maura_patch


def main():
    P=argparse.ArgumentParser(description=__doc__)
    for name in ('world','output'):P.add_argument(name,type=Path)
    P.add_argument('--candidates',type=Path,help='Optional saved whole-world detector output')
    P.add_argument('--root',type=Path,default=ROOT)
    P.add_argument('--shard',type=int,default=0)
    P.add_argument('--shards',type=int,default=1)
    cfg=P.parse_args();root=cfg.root.resolve();world=cfg.world.resolve();out=cfg.output.resolve()
    if out==world or world in out.parents:
        P.error('Use a separate output directory')
    out.mkdir(parents=True,exist_ok=True)
    idx=json.loads((world/'world_index.json').read_text());allc={c['id']:c for c in idx['chunks']}
    top_cfg=json.loads((root/'config/pipeline_params.json').read_text())['roads'];top=top_cfg['boolean_asphalt_clearance_m']+top_cfg['sidewalk_height_m'];locks=load_boundary_locks(root);clearance=road_cut_index(root)
    raw=json.loads(cfg.candidates.read_text()) if cfg.candidates else scan(world,set());scope=sorted(set(raw)|{'c_29_11'})[cfg.shard::cfg.shards];audit={}
    for k in scope:
        audit[k],_=heal_chunk(root,world,out,allc[k],raw.get(k,[]),k=='c_29_11',top,clearance,locks)
        if audit[k]['accepted'] or audit[k]['maura_m2']:
            print(k,'trimmed',len(audit[k]['accepted']),'maura',audit[k]['maura_m2'],flush=True)
    dest=out/(f'sidewalk_audit_{cfg.shard}.json' if cfg.shards>1 else 'sidewalk_audit.json');dest.write_text(json.dumps(audit,ensure_ascii=False,indent=2)+'\n');print('saved',dest)


if __name__=='__main__':main()
