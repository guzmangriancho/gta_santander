"""Parque infantil de La Atalaya (OSM 729514145 / 729514144).

The footprint, approaches and south fence follow the mapped geometries. Play
structures are approximations of the November 2025 site photo, not a survey.
References:
https://www.openstreetmap.org/way/729514145
https://www.openstreetmap.org/way/729514144
https://carloscarames.es/noticias/pielagos-acondicionara-el-parque-infantil-de-la-atalaya-en-mortera/
Run from any directory: python pipeline/landmarks/mortera_atalaya.py
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon, box

from llamas_parque import Mesh, glb
from mortera_pista import tube

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_08_08'
ZONE = 'pielagos/mortera_atalaya'
MATERIALS = {key: (color, .9, .0, None) for key, color in {
    'rubber': '633c38', 'rubber_green': '538a82', 'wood': '63482e',
    'orange': 'd78a35', 'green': '577552', 'yellow': 'dabc55',
    'chain': '8b9390', 'seat': '293537', 'base': '758177', 'physics': 'ffffff',
}.items()}


def json_out(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def surface_sampler():
    raw = (CHUNK / 'pedestrian_mesh.bin').read_bytes()
    magic, version, _, nv, ni = struct.unpack_from('<4s4I', raw)
    assert (magic, version) == (b'GTAP', 2) and len(raw) == 20 + nv*40 + ni*4
    xyz = np.frombuffer(raw, '<f4', nv*3, 20).reshape(-1, 3)
    idx = np.frombuffer(raw, '<i4', ni, 20+nv*40).reshape(-1, 3)
    tri = xyz[idx]
    xy = tri[:, :, [0, 2]]
    pick = ((xy[:, :, 0].max(1) >= 112) & (xy[:, :, 0].min(1) <= 201)
            & (xy[:, :, 1].max(1) >= -50) & (xy[:, :, 1].min(1) <= -17))
    tri = tri[pick]; xy = xy[pick]
    basis = np.concatenate((xy.transpose(0, 2, 1), np.ones((len(xy), 1, 3))), axis=1)
    pick = np.abs(np.linalg.det(basis)) > 1.e-6
    inv = np.linalg.inv(basis[pick]); yy = tri[pick, :, 1]
    hm = np.fromfile(CHUNK/'terrain_heightmap.bin', dtype='<f4').reshape(101, 101)

    def sample(x, z):
        X, Z = (x + 250)/5, (z + 250)/5
        i, j = int(X), int(Z); u, v = X-i, Z-j
        a, b, c, d = hm[j, i], hm[j, i+1], hm[j+1, i], hm[j+1, i+1]
        y = a + (u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c))
        w = inv @ np.array([x,z,1.])
        hit = (w >= -1.e-7).all(axis=1)
        return max(float(y), float((w[hit]*yy[hit]).sum(1).max())) if hit.any() else float(y)
    return sample


def build():
    data = json.loads((CHUNK/'pedestrian_zones.json').read_text())
    outer, play = [Polygon(next(a['outer_ring_local'] for a in data['areas'] if a['osm_id']==key))
                   for key in ('729514145','729514144')]
    anchor = np.array([play.centroid.x, play.centroid.y])
    sample = surface_sampler()
    floor = play.buffer(-.16)
    visual, collision = Mesh(), Mesh()

    def p(x, z, lift=0.):
        return np.array([x-anchor[0], sample(x,z)+lift, z-anchor[1]])

    # Fine mesh follows both the unchanged MDT and the existing mapped park
    # polygon. The green inset approximates the two-tone rubber from the photo.
    strip = floor.intersection(box(157.9,-40,166,-22))
    for mat, poly in [('rubber',floor.difference(strip)),('rubber_green',strip)]:
        x0,z0,x1,z1=poly.bounds
        for x in range(int(x0)-1,int(x1)+1):
            for z in range(int(z0)-1,int(z1)+1):
                for tri in constrained_delaunay_triangles(poly.intersection(box(x,z,x+1,z+1))).geoms:
                    q = [p(a,b,.028) for a,b in list(tri.exterior.coords)[:3]]
                    visual.face(mat,q,normal=(0,1,0)); collision.face('physics',q,normal=(0,1,0))

    def member(mat,a,b,d,solid=False):
        tube(visual,mat,a,b,d)
        if solid: tube(collision,'physics',a,b,d)

    # The dark timber climbing platform has set-in orange panels and rungs.
    x,z=154.9,-28.2
    top=sample(x,z)+1.55
    posts=[(x+dx,z+dz) for dx,dz in [(-1.05,-.85),(1.05,-.85),(1.05,.85),(-1.05,.85)]]
    for a,b in posts:
        q=p(a,b); t=q.copy();t[1]=top+1.4; member('wood',q,t,.14,True)
    mid=p(x,z); mid[1]=top
    visual.box('wood',mid,(2.22,.16,1.82));collision.box('physics',mid,(2.22,.16,1.82))
    for z2 in (z-.85,z+.85):
        q=p(x,z2);q[1]=top+.53; visual.box('orange',q,(1.8,.88,.08))
        q[1]=top+1.06; visual.box('wood',q,(2.2,.12,.13))
    for i in range(6):
        q=p(x+1.05,z-.79); q[1]=top-1.29+i*.32; t=q.copy();t[2]+=1.58
        member('wood',q,t,.086,True)
    # Slide joins the deck with two curved-height sections and integral sides.
    coords=[(x-1.06,top),(x-1.62,top-.08),(x-2.36,top-.58),(x-3.,top-1.02)]
    k=p(x-3.65,z,.1);coords.append((x-3.65,float(k[1])))
    for (a,ha),(b,hb) in zip(coords,coords[1:]):
        q=[np.array([u-anchor[0],y,z+v-anchor[1]]) for u,y,v in ((a,ha,-.35),(b,hb,-.35),(b,hb,.35),(a,ha,.35))]
        visual.face('yellow',q,normal=(0,1,0)); collision.face('physics',q,normal=(0,1,0))
        for i,j in ((0,1),(3,2)):member('yellow',q[i]+[0,.07,0],q[j]+[0,.07,0],.12)

    # Twin swing, with individual feet on the sloping rubber surface.
    x,z=160.5,-28.8; y=sample(x,z)+2.52
    for dx in (-1.9,1.9):
        q=p(x+dx,z);q[1]=y
        for dz in (-.87,.87):
            a=p(x+dx,z+dz); member('yellow',a,q,.13,True)
            visual.box('base',a+[0,.045,0],(.21,.1,.21))
    a,b=p(x-2.02,z),p(x+2.02,z); a[1]=b[1]=y; member('green',a,b,.13,True)
    for dx in (-.95,.95):
        seat=p(x+dx,z,.72); visual.box('seat',seat,(.58,.09,.31))
        for off in (-.25,.25):
            q=seat+[off,.025,0]; t=q.copy();t[1]=y; member('chain',q,t,.026)

    # OSM 1389534235 is the mapped straight fence on the downhill boundary.
    # Other borders stay open, preserving both mapped footway entrances.
    line=LineString([(116.352,-19.939),(185.481,-46.270)])
    pts=[line.interpolate(i/max(1,int(line.length/2)),normalized=True) for i in range(int(line.length/2)+1)]
    for q in pts:
        a=p(q.x,q.y,-.08); member('green',a,a+[0,1.10,0],.072,True)
    for a,b in zip(pts,pts[1:]):
        u,v=p(a.x,a.y),p(b.x,b.y)
        for h in (.14,.53,.99): member('green',u+[0,h,0],v+[0,h,0],.028)
    # Added benches are approximate, kept clear of the mapped approaches.
    items=[]
    for idx,(x,z) in enumerate([(151.6,-23.45),(165.2,-25.2)]):
        if outer.contains(Polygon([(x-.9,z-.35),(x+.9,z-.35),(x+.9,z+.35),(x-.9,z+.35)])):
            items.append(dict(id=f'atalaya_banco_{idx}',asset_id='banco_rural_tablon',
                pos_xz=[round(a+b,3) for a,b in zip((x,z),data['chunk_center_world_xz'])],
                y_offset=sample(x,z)-.04, snap_to_ground=False,rot_deg=171,scale=1.0))
    return visual, collision, anchor + data['chunk_center_world_xz'], items


def main():
    vis,col,anchor,items=build()
    folder=ROOT/'assets/biblioteca/local'/ZONE/'modelos';folder.mkdir(parents=True,exist_ok=True)
    cat_path=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cat_path.read_text())
    for label, mesh in [('mortera_atalaya',vis),('mortera_atalaya_colision',col)]:
        path=folder/f'{label}.glb';glb(path,mesh,{},label,materials=MATERIALS)
        cat['recursos']['modelos'][label]=path.relative_to(ROOT).as_posix()
    json_out(cat_path,cat)
    items.insert(0,dict(id='mortera_atalaya',asset_id='mortera_atalaya',pos_xz=[round(float(v),4) for v in anchor],
                        y_offset=0,rot_deg=0,scale=1,snap_to_ground=False,
                        collision_asset_id='mortera_atalaya_colision',collision_layer=2))
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    json_out(zone/'objetos.json',{'items':items})
    json_out(zone/'zona.json',{'id':ZONE,'nombre':'Parque infantil de La Atalaya','activa':True,'version':1})
    idx_path=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(idx_path.read_text())
    if ZONE not in idx['zonas']:
        idx['zonas'].append(ZONE)
        idx_path.write_text(json.dumps(idx,ensure_ascii=False,indent=2)+'\n')


if __name__ == '__main__':
    main()
