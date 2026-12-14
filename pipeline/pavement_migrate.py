"""Migrate existing playable GTAP surfaces without regenerating terrain or roads.

Compatible with the existing GTAR/GTAP formats. A surface path tagged hard in OSM
becomes part of the existing sidewalk deck, so it gets the same world UV, material
and collider at the original common sidewalk grade. Other GTAP faces retain their
coordinates and attributes, including plazas, greens and grade-separated walks.
"""
from __future__ import annotations

import argparse
import json
import struct
from pathlib import Path
import tempfile

import numpy as np
from shapely import (area, box, constrained_delaunay_triangles, difference, get_parts,
                     intersection, polygons, union_all)
from shapely.affinity import affine_transform
from shapely.geometry import LineString, Point
from PIL import Image
from functools import lru_cache
from shapely.geometry import shape
from shapely.strtree import STRtree

from .src.pavement import connector_candidates, is_paved_surface_path
from .src.urban_boolean import _sample_chunk_hm_batch, _emit_boolean_surface
from .tunnels.mesh_io import read_chunks, encode_chunks, subface

BASE = Path(__file__).resolve().parents[1]


def source_features(root, origin):
    e, n = origin
    data = json.loads((root / 'datos_reales/vectorial/peatonal_osm.geojson').read_text())
    hard, special, axes = [], [], []
    for feature in data['features']:
        tags = feature['properties']
        geom = feature.get('geometry')
        if not geom or geom['type'] not in ('LineString', 'MultiLineString'):
            continue
        if tags.get('footway') == 'crossing' or tags.get('crossing'):
            continue
        kind = 'sidewalk' if tags.get('footway') == 'sidewalk' else tags.get('highway')
        separate = str(tags.get('layer') or '0') not in ('0', '0.0') or any(
            tags.get(key) not in (None, '', 'no') for key in ('bridge', 'tunnel', 'covered', 'indoor'))
        xz = affine_transform(shape(geom), [1, 0, 0, -1, -e, n])
        if is_paved_surface_path(kind, tags.get('surface'), separate):
            for line in get_parts(xz):
                axes.append(line)
                hard.append(line.buffer(1.10, cap_style='flat', join_style='mitre', mitre_limit=2.0))
        elif separate or kind == 'steps':
            special.append(xz.buffer(1.25, cap_style='flat'))
    return STRtree(hard), STRtree(special), axes


def make_connectors(root, index, axes, local, roads, ped, grade, heightmap):
    """Extend existing mapped paths only into visually confirmed gaps at grade."""
    cx, cz = local
    xmin, zmin = cx - 250, cz - 250
    at = np.array([cx,cz])
    xmin_w,zmin_w,*_ = index['world_bounds_xz']
    bounds = box(xmin, zmin, cx+250, cz+250)
    inner = bounds.buffer(-3.0)
    origin = np.array([xmin_w,zmin_w])
    folder = root/'game/pilot_coastal_materials'

    @lru_cache(maxsize=8)
    def page(ix, iz):
        f=folder/'pavimento-mapa'/f'{ix:02}_{iz:02}.png'
        return np.asarray(Image.open(f).convert('RGB'))[:,:,0] if f.exists() else None

    def field(q):
        a = (np.asarray(q)-origin)/500
        i,j = np.floor(a).astype(int)
        img=page(i,j)
        if img is None:
            return False
        col,row=np.floor((a-[i,j])*500+6).astype(int)
        return img[row,col]>=205

    selected=[]
    for line in axes:
        for i,j in ((0,1),(-1,-2)):
            q=line.coords[i]
            if inner.covers(Point(q)) and field(q):
                selected.append((q,line.coords[j]))
    if not selected:
        return np.empty((0,3,10)), 0.
    # Keep only nearby source faces for endpoint matching. Scattered paths do
    # not need a union of the entire 500 m chunk's road network.
    scope = union_all([Point(q).buffer(4.2,quad_segs=3) for q,_ in selected],grid_size=.001)

    def plan(t, rgb=None):
        if not len(t):
            return union_all([])
        keep = (t[:,:,4]>.65).all(axis=1)
        if rgb is not None:
            keep &= np.logical_or.reduce([np.isclose(t[:,:,6:9], c, atol=.002).all(axis=(1,2)) for c in rgb])
        shapes = polygons(t[keep][:,:,[0,2]]+at)
        ids = STRtree(shapes).query(scope,predicate='intersects')
        return union_all(shapes[ids],grid_size=.001)

    walks = plan(roads[2],[[.73,.71,.67]])
    if walks.is_empty:
        return np.empty((0,3,10)), 0.
    road = plan(np.concatenate(roads[:2]),[[.20,.21,.24],[.26,.27,.30]])
    ped_plan = plan(ped,[[.85,.77,.66]])
    green = plan(ped,[[.35,.65,.37]])
    existing=union_all([walks,road,ped_plan],grid_size=.001)
    # Join only branches whose endpoint itself already lies on mapped sidewalk
    # mesh. Never generate a surface in an empty strip solely from a tag.
    decks=[*get_parts(walks),*get_parts(road)]
    tree=STRtree(decks)
    expected_joins=[]
    for q, back in selected:
        tip=Point(q)
        if walks.distance(tip)>.09:
            continue
        seg=LineString([back,q])
        # Skip the path's current deck as a destination. Test forward from
        # its end; both gap and neighboring edge must be independently paved.
        candidates=[decks[i] for i in sorted(tree.query(tip,predicate='dwithin',distance=2.5))
                    if decks[i].distance(tip) >= .10]
        if not candidates:
            continue
        def approve(a,b,shape):
            if a.distance(tip)>.001 or not bounds.covers(shape):
                return False
            patch=shape.difference(existing)
            if patch.area < .05:
                return False
            x1,z1,x2,z2=patch.bounds
            samples=[(x,z) for x in np.arange(x1+.1,x2,.35) for z in np.arange(z1+.1,z2,.35)
                     if patch.covers(Point(x,z))]
            if len(samples)<2 or not all(field(k) for k in samples):
                return False
            h=_sample_chunk_hm_batch(heightmap,xmin,zmin,5.,[(a.x,a.y),(b.x,b.y),*samples])
            return h.min()>1.25 and abs(h[1]-h[0])<.10*a.distance(b) and np.ptp(h)<.40
        joined=connector_candidates([(seg,2.2)],candidates,bounds,green,2.5,approve)
        if not joined.is_empty:
            expected_joins.append(joined)
    join = union_all(expected_joins,grid_size=.001).difference(existing)
    if join.is_empty or join.area < .05:
        return np.empty((0,3,10)), 0.
    v,n,c,i = [],[],[],[]
    _emit_boolean_surface(join,xmin,zmin,cx+250,cz+250,cx,cz,heightmap,5.,grade,(.73,.71,.67,1.),v,n,c,i,
                          force_5m_all=True)
    return np.c_[v,n,c][np.asarray(i).reshape(-1,3)] if i else np.empty((0,3,10)), float(join.area)


def replace_sidewalk_group(raw: bytes, payload: bytes) -> bytes:
    """Retain major, minor and marking groups verbatim."""
    if struct.unpack_from('<4sII', raw) != (b'GTAR', 3, 4):
        raise ValueError('expected four GTAR v3 groups')
    off = 12
    for group in range(3):
        vc, ic = struct.unpack_from('<II', raw, off)
        end = off + 8 + 40 * vc + 4 * ic
        if group < 2:
            off = end
    return raw[:off] + payload + raw[end:]


def migrate(root: Path, write: bool, only: set[str] | None = None, *, connect: bool = False):
    world = root / 'data/processed/world'
    index = json.loads((world / 'world_index.json').read_text())
    cfg = json.loads((root / 'config/pipeline_params.json').read_text())['roads']
    grade = cfg['boolean_asphalt_clearance_m'] + cfg['sidewalk_height_m']
    hard, special, axes = source_features(root, index['origin_e_n_m'])
    curated = set()
    for file in (root / 'assets/mapa/zonas').rglob('superficies.json'):
        for rule in json.loads(file.read_text()).get('items', []):
            if rule.get('aplicacion') == 'malla_peatonal' and rule.get('chunk'):
                curated.add(rule['chunk'])
    report = {"base_chunks": len(index['chunks']), "authored_contours": [],
              "curated": sorted(curated), "source_lines": len(hard.geometries), "migrated": {}}
    for cell in index['chunks']:
        cid = cell['id']
        if (only is not None and cid not in only) or cid in curated:
            continue
        folder = world / cell['dir']
        authored=(folder / 'terrain_contour.bin').exists()
        if authored:
            report['authored_contours'].append(cid)
            # Work only on surviving pedestrian faces. Do not regenerate them
            # from the uncut terrain grid or add any footprint over a cut.
        files = folder / 'roads_mesh.bin', folder / 'pedestrian_mesh.bin'
        if not all(f.exists() for f in files):
            continue
        cx, cz = cell['center_world_xz']; xmin, zmin = cx - 250, cz - 250
        where = box(xmin-2, zmin-2, cx+252, cz+252)
        near = hard.query(where, predicate='intersects')
        if not len(near):
            continue
        base = read_chunks(files[1], b'GTAP')[0]
        if not len(base):
            continue
        xz = base[:, :, [0, 2]]
        normals = base[:, :, 4]
        # Existing GTAP ordinary plaza/walk color is distinct from stairs, elevated
        # bridges, curb skirts and greens. Confirm alignment with the terrain grade.
        beige = np.isclose(base[:, :, 6:10], [.85,.77,.66,1], atol=.001).all(axis=(1,2))
        ground = np.fromfile(folder/'terrain_heightmap.bin','<f4').reshape(101,101)
        y = _sample_chunk_hm_batch(ground,xmin,zmin,5.,xz.reshape(-1,2)+[cx,cz]).reshape(-1,3)
        ordinary = np.flatnonzero(beige & (normals.min(axis=1) > .55) & (np.abs(base[:,:,1]-y-grade).max(axis=1)<.035))
        if not len(ordinary):
            continue
        roads = read_chunks(files[0], b'GTAR')
        sw = roads[2]
        certified = union_all(hard.geometries[near], grid_size=.001)
        sep = special.query(where, predicate='intersects')
        if len(sep):
            certified = certified.difference(union_all(special.geometries[sep], grid_size=.001))
        # The original build already clips against road/sidewalk surfaces. This
        # check also covers edits made to a GTAR deck after the original bake.
        certified = affine_transform(certified, [1,0,0,1,-cx,-cz])
        sw_xz = sw[(sw[:,:,4]>.55).all(axis=1)][:,:,[0,2]]
        if len(sw_xz):
            certified = certified.difference(union_all(polygons(sw_xz), grid_size=.001).buffer(.002))
        candidates = base[ordinary]
        tri_polys = polygons(candidates[:,:,[0,2]])
        true_hits = STRtree(tri_polys).query(certified, predicate='intersects')
        if not len(true_hits):
            continue
        # Split each face directly against the mapped footprint. Do not snap
        # the source triangles: the transferred and retained halves must exactly
        # reproduce the original 3D surface, including across cell boundaries.
        src = candidates[true_hits]
        tri_polys = tri_polys[true_hits]
        inside = intersection(tri_polys, certified)
        coverage = area(inside)
        valid = coverage > 1.e-8
        moved_rows, kept = [], []
        for j in np.flatnonzero(valid):
            if coverage[j] >= tri_polys[j].area - 1.e-8:
                moved_rows.append(src[j]); continue
            outside = difference(tri_polys[j], inside[j])
            for poly, out in ((inside[j], moved_rows), (outside, kept)):
                for part in get_parts(poly):
                    if part.geom_type != 'Polygon' or part.area <= 1.e-8:
                        continue
                    for t in get_parts(constrained_delaunay_triangles(part)):
                        if t.area > 1.e-9:
                            out.append(subface(src[j],np.asarray(t.exterior.coords)[:3]))
        moved = np.asarray(moved_rows).reshape(-1,3,10)
        kept = np.asarray(kept).reshape(-1,3,10)
        if not len(moved):
            continue
        moved[:,:,6:10] = [.73,.71,.67,1.]
        mask = np.ones(len(base),bool); mask[ordinary[true_hits[valid]]]=False
        sidewalk = np.concatenate([sw, moved])
        retained = np.concatenate([base[mask],kept])
        extensions, ext_area = (np.empty((0,3,10)), 0.)
        if connect and not authored:
            extensions, ext_area = make_connectors(root,index,[axes[i] for i in near],(cx,cz),
                                                    [roads[0],roads[1],sidewalk],retained,grade,ground)
        report['migrated'][cid] = {'faces': len(moved), 'm2': round(float(coverage[valid].sum()),3),
                                  'connectors_m2': round(ext_area,3), 'connector_faces': len(extensions)}
        if write:
            sidewalk = np.concatenate([sidewalk, extensions])
            with tempfile.TemporaryDirectory(dir=folder) as stage:
                a,b = [Path(stage) / f.name for f in files]
                # Copy the on-disk carriageway/markings groups verbatim.
                encode_chunks(a,[sidewalk],b'GTAR',3,np.zeros(3))
                payload = a.read_bytes()[12:]
                raw = files[0].read_bytes()
                a.write_bytes(replace_sidewalk_group(raw, payload))
                encode_chunks(b,[retained],b'GTAP',2,np.zeros(3))
                a.replace(files[0]); b.replace(files[1])
    return report


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--root', type=Path, default=BASE)
    p.add_argument('--write', action='store_true')
    p.add_argument('--chunk', action='append')
    p.add_argument('--connect', action='store_true', help='Also derive short links at verified at-grade seams.')
    args=p.parse_args()
    print(json.dumps(migrate(args.root,args.write,set(args.chunk) if args.chunk else None,connect=args.connect), indent=2, sort_keys=True))
