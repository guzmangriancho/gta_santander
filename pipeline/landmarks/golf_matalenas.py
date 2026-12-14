"""Mataleñas golf: traced masks on native terrain and conservative shallow bunker cuts.

From the repository root: python -m pipeline.landmarks.golf_matalenas
For re-generation, use --base REF pointing at the original terrain revision.
"""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely import Polygon, Point, box, union_all
from ..terrain.conform import grid_heights, save_gtat
from ..tunnels.mesh_io import read_chunks

ROOT = Path(__file__).resolve().parents[2]
WORLD = ROOT / 'data/processed/world'
ASSET = ROOT / 'assets/biblioteca/local/sardinero/golf_matalenas/texturas/terreno/mascara'


def forms(geom):
    if geom.geom_type == 'Polygon' and not geom.is_empty:
        yield geom
    elif hasattr(geom, 'geoms'):
        for p in geom.geoms:
            yield from forms(p)


def native(chunk, extent):
    """Protect actual upward road and path triangles, including sidewalks."""
    path = WORLD / chunk['dir']
    shift = np.asarray(chunk['center_world_xz'])
    polys = []
    for name, magic in [('roads_mesh.bin', b'GTAR'), ('pedestrian_mesh.bin', b'GTAP')]:
        src = path / name
        if not src.is_file():
            continue
        for group in read_chunks(src, magic):
            for tri in group[group[:,:,4].mean(axis=1) > .25][:,:,[0,2]] + shift:
                p = Polygon(tri)
                if p.area > 1e-7 and p.intersects(extent):
                    polys.append(p)
    return polys


def geometry():
    src = json.loads(Path(__file__).with_name('golf_matalenas_layout.json').read_text())
    outline = Polygon(src['outline']).buffer(0)
    index = json.loads((WORLD/'world_index.json').read_text())
    chunks = [c for c in index['chunks'] if c['has_terrain_mesh'] and box(*(
        np.tile(c['center_world_xz'],2)+np.array([-250,-250,250,250]))).intersects(outline)]
    guard = union_all([p for c in chunks for p in native(c, outline.buffer(10))])
    allowed = outline.buffer(-2.5).difference(guard.buffer(1.15))
    areas = {}
    for key in ('green', 'bunker', 'fairway', 'approach_pnoa'):
        rows=src[key] if key != 'approach_pnoa' else dict(enumerate(src[key]))
        if key=='fairway':
            rows = rows | dict(enumerate(src['fairway_pnoa']))
        areas[key] = {i:Polygon(p).buffer(0).intersection(allowed) for i,p in rows.items()}
    assert sum(g.area > 20 for g in areas['green'].values()) == 9
    assert sum(g.area > 5 for g in areas['bunker'].values()) == 27
    return src['bounds'], chunks, guard, areas


def mask(bounds, guard, areas):
    x0,z0,w,h=bounds
    size=1536
    def pixels(r):
        return [((x-x0)*size/w,(z-z0)*size/h) for x,z in r.coords]
    def channel(shapes, feather):
        img=Image.new('L',(size,size)); draw=ImageDraw.Draw(img)
        for p in forms(shapes):
            draw.polygon(pixels(p.exterior),fill=255)
            for ring in p.interiors:
                draw.polygon(pixels(ring),fill=0)
        return img.filter(ImageFilter.GaussianBlur(feather))
    fairway=union_all([*areas['fairway'].values(),*areas['approach_pnoa'].values()])
    greens=union_all(list(areas['green'].values()))
    bunkers=union_all(list(areas['bunker'].values()))
    # A green collar is wider and softer than the boundary to the putting surface.
    R=channel(fairway.union(greens.buffer(1.15)).difference(guard.buffer(1.15)),1.45)
    G=channel(greens,.68)
    B=channel(bunkers,.42)
    # Restore an exact no-paint corridor around native hardscape after feathering.
    protection=np.asarray(channel(guard.buffer(.55),0)) == 0
    R,G,B=(Image.fromarray(np.where(protection,np.asarray(a),0).astype(np.uint8)) for a in (R,G,B))
    ASSET.mkdir(parents=True,exist_ok=True)
    Image.merge('RGB',(R,G,B)).save(ASSET/'golf_matalenas_mascara.png',optimize=True)


def carve(chunks, guard, areas, base):
    samples = []
    bunkers=areas['bunker']
    for chunk in chunks:
        directory = WORLD / chunk['dir']
        path = directory/'terrain_mesh.bin'
        source = subprocess.check_output(['git','show',f'{base}:{path.relative_to(ROOT)}'],cwd=ROOT)
        assert struct.unpack_from('<4sIII',source)==(b'GTAT',1,101,101)
        old=np.frombuffer(source,'<f4',101*101*6,16).reshape(2,101,101,3).astype(float)
        new=old.copy(); grid=new[0]; c=np.asarray(chunk['center_world_xz']); changed=np.zeros((101,101),bool)
        pts=grid[:,:,[0,2]]+c
        for name, shape in bunkers.items():
            if shape.is_empty:
                continue
            x0,z0,x1,z1=shape.bounds
            for j,i in np.argwhere((pts[:,:,0]>=x0)&(pts[:,:,0]<=x1)&(pts[:,:,1]>=z0)&(pts[:,:,1]<=z1)):
                # Keep seams and all grid cells touching pavement unchanged.
                if min(i,j,100-i,100-j)<=1:
                    continue
                x,z=pts[j,i];q=Point(x,z)
                if not shape.contains(q) or guard.intersects(box(x-5,z-5,x+5,z+5)):
                    continue
                depth=min(.40,shape.boundary.distance(q)*.16)
                if depth < .13 or grid[j,i,1] < 9:
                    continue
                grid[j,i,1]-=depth; changed[j,i]=True
                samples.append((chunk['id'],name,round(x,3),round(z,3),round(old[0,j,i,1],4),round(grid[j,i,1],4)))
        if changed.any():
            save_gtat(path,new,changed)
            rel=(directory/'terrain_canopy.bin').relative_to(ROOT)
            if (ROOT/rel).is_file():
                raw=subprocess.check_output(['git','show',f'{base}:{rel}'],cwd=ROOT)
                count=struct.unpack_from('<I',raw,4)[0]
                if count:
                    rows=np.frombuffer(raw,'<f4',count*6,8).reshape(count,6).copy()
                    xz=rows[:,[0,2]]
                    delta=grid_heights(new,xz)-grid_heights(old,xz)
                    if (delta<-.005).any():
                        changed_rows=delta<-.005
                        rows[changed_rows,1]+=delta[changed_rows]
                        rows[changed_rows,5]+=delta[changed_rows]
                        (ROOT/rel).write_bytes(raw[:8]+rows.tobytes())
    print(f'{len(samples)} terrain vertices in {len(set(s[1] for s in samples))} bunkers')
    print(json.dumps(samples))


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',default='e8c1ed5c2cc2cd5991d1a21ad44233c2126aa9b4')
    args=parser.parse_args()
    bounds,chunks,guard,areas=geometry()
    mask(bounds,guard,areas)
    carve(chunks,guard,areas,args.base)
