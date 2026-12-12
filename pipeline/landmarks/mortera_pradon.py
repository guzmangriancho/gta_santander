"""Parque del Pradon de los Condes (OSM 1387872582), Mortera.

Mapped park/playground polygons and footways stay as the game's own data.
This file adds the documented equipment and the new cubierta:
- 2023 climbing playground (geometric blocks, net climber, ground jumper):
  https://www.ifomo.es/articulo/arco-de-la-bahia/cantabria-abierto-publico-nuevo-parque-infantil-mortera/20230523152652261048.html
- Cubierta de 600 m2 (official Oct 2026 construction gallery):
  https://www.pielagos.es/noticias/noticia/la-construccion-de-la-cubierta-del-parque-del-pradon-de-los-condes-que-dotara-a-mortera-de-un-nuevo-espacio-de-encuentro-de-600-m2-entra-en-su-fase-final
Exact siting of the cubierta and furniture layout are approximations.
References: https://www.openstreetmap.org/way/1387872582 (plus 729505457,
1387854187, 1387854188). Run: python pipeline/landmarks/mortera_pradon.py
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Polygon, box

from llamas_parque import Mesh, glb
from mortera_pista import tube

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_09_07'
ZONE = 'pielagos/mortera_pradon'
MATERIALS = {k: (c, .9, .0, None) for k, c in {
    'rubber_purple': '6b5a8e', 'rubber_grey': '7d8288', 'rubber_tan': 'b3a58c',
    'block_grey': '8f969e', 'block_blue': '37528c', 'block_green': '7da34c',
    'hold': '2c3438', 'rope': '3d4442', 'steel': '9aa4a8', 'tramp': '22282b',
    'madera': '9c6b3f', 'madera_os': '7c4f2a', 'poly': '9fb98f', 'concrete': 'b8b8b0',
    'gravel': 'b9a887', 'seat': '293537', 'physics': 'ffffff',
}.items()}
MATERIALS['poly'] = ('9fb98f', .55, .0, None)
MATERIALS['steel'] = ('9aa4a8', .45, .5, None)


def json_out(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=1) + '\n')


def surface_sampler():
    raw = (CHUNK / 'pedestrian_mesh.bin').read_bytes()
    magic, version, _, nv, ni = struct.unpack_from('<4s4I', raw)
    assert (magic, version) == (b'GTAP', 2)
    xyz = np.frombuffer(raw, '<f4', nv*3, 20).reshape(-1, 3)
    idx = np.frombuffer(raw, '<i4', ni, 20+nv*40).reshape(-1, 3)
    tri = xyz[idx]; xy = tri[:, :, [0, 2]]
    pick = ((xy[:, :, 0].max(1) >= -175) & (xy[:, :, 0].min(1) <= -35)
            & (xy[:, :, 1].max(1) >= -220) & (xy[:, :, 1].min(1) <= -105))
    tri = tri[pick]; xy = xy[pick]
    basis = np.concatenate((xy.transpose(0, 2, 1), np.ones((len(xy), 1, 3))), axis=1)
    keep = np.abs(np.linalg.det(basis)) > 1.e-6
    inv = np.linalg.inv(basis[keep]); yy = tri[keep, :, 1]
    raw_t = (CHUNK/'terrain_mesh.bin').read_bytes()
    tv = np.frombuffer(raw_t, dtype='<f4', count=101*101*3, offset=16).reshape(101, 101, 3)
    hm = tv[:, :, 1].copy()  # exact rendered terrain heights (grid vertices)

    def sample(x, z):
        X, Z = (x + 250)/5, (z + 250)/5
        i, j = int(X), int(Z); u, v = X-i, Z-j
        a, b, c, d = hm[j, i], hm[j, i+1], hm[j+1, i], hm[j+1, i+1]
        y = a + (u*(b-a)+v*(d-b) if u >= v else v*(c-a)+u*(d-c))
        w = inv @ np.array([x, z, 1.])
        hit = (w >= -1.e-7).all(axis=1)
        return max(float(y), float((w[hit]*yy[hit]).sum(1).max())) if hit.any() else float(y)
    return sample


def icosa(vis, col, c, r, mats):
    t = (1+5**.5)/2
    vs = [(-1,t,0),(1,t,0),(-1,-t,0),(1,-t,0),(0,-1,t),(0,1,t),(0,-1,-t),(0,1,-t),(t,0,-1),(t,0,1),(-t,0,-1),(-t,0,1)]
    fs = [(0,11,5),(0,5,1),(0,1,7),(0,7,10),(0,10,11),(1,5,9),(5,11,4),(11,10,2),(10,7,6),(7,1,8),
          (3,9,4),(3,4,2),(3,2,6),(3,6,8),(3,8,9),(4,9,5),(2,4,11),(6,2,10),(8,6,7),(9,8,1)]
    c = np.array(c, float)
    pts = [c + np.array(v)/np.linalg.norm(v)*r for v in vs]
    for i, f in enumerate(fs):
        m = mats[i % len(mats)]
        vis.face(m, [pts[j] for j in f])
        col.face('physics', [pts[j] for j in f])
        if i % 2 == 0:  # climbing holds on alternating faces
            ctr = (pts[f[0]]+pts[f[1]]+pts[f[2]])/3
            n = np.cross(pts[f[1]]-pts[f[0]], pts[f[2]]-pts[f[0]]); n /= np.linalg.norm(n)
            vis.box('hold', ctr+n*(r*.04), (.16,.16,.10))


def build():
    data = json.loads((CHUNK/'pedestrian_zones.json').read_text())
    areas = {a['osm_id']: Polygon(a['outer_ring_local']) for a in data['areas']}
    park = areas['1387872582']
    anchor = np.array([park.centroid.x, park.centroid.y])
    sample = surface_sampler()
    vis, col = Mesh(), Mesh()
    raw_t = (CHUNK/'terrain_mesh.bin').read_bytes()
    tv = np.frombuffer(raw_t, dtype='<f4', count=101*101*3, offset=16).reshape(101, 101, 3)
    hm = tv[:, :, 1].copy()  # exact rendered terrain heights (grid vertices)

    def sample_mdt(x, z):
        X, Z = (x + 250)/5, (z + 250)/5
        i, j = int(X), int(Z); u, v = X-i, Z-j
        a, b, c, d = hm[j, i], hm[j, i+1], hm[j+1, i], hm[j+1, i+1]
        return float(a + (u*(b-a)+v*(d-b) if u >= v else v*(c-a)+u*(d-c)))

    def drape_mdt(poly, mat, lift):
        x0, z0, x1, z1 = poly.bounds
        for x in range(int(x0)-1, int(x1)+1):
            for z in range(int(z0)-1, int(z1)+1):
                for tri in constrained_delaunay_triangles(poly.intersection(box(x, z, x+1, z+1))).geoms:
                    q = [np.array([a-anchor[0], sample_mdt(a, b)+lift, b-anchor[1]]) for a, b in list(tri.exterior.coords)[:3]]
                    vis.face(mat, q, normal=(0, 1, 0))

    walk_union = None
    for w in data['walkways']:
        line = LineString([(q[0], q[2]) for q in w['points_local']]).buffer(1.4)
        walk_union = line if walk_union is None else walk_union.union(line)

    def P(x, z, lift=0.):
        return np.array([x-anchor[0], sample(x, z)+lift, z-anchor[1]])

    def member(mat, a, b, d, solid=False):
        tube(vis, mat, a, b, d)
        if solid: tube(col, 'physics', a, b, d)

    def drape(poly, mat, lift=.03, collide=True):
        if walk_union is not None:
            poly = poly.difference(walk_union)
        x0, z0, x1, z1 = poly.bounds
        for x in range(int(x0)-1, int(x1)+1):
            for z in range(int(z0)-1, int(z1)+1):
                for tri in constrained_delaunay_triangles(poly.intersection(box(x, z, x+1, z+1))).geoms:
                    q = [P(a, b, lift) for a, b in list(tri.exterior.coords)[:3]]
                    vis.face(mat, q, normal=(0, 1, 0))
                    if collide: col.face('physics', q, normal=(0, 1, 0))

    # --- 2023 playground (729505457): two-tone rubber, blocks, net, jumper
    play = areas['729505457']
    split = play.intersection(box(-135.5, -191, -122, -170.4))
    drape(play.difference(split), 'rubber_purple')
    drape(split, 'rubber_grey')
    cx, cz = -127.5, -185.5
    y0 = sample(cx, cz)
    icosa(vis, col, P(cx, cz, 1.05), 1.15, ['block_grey', 'block_blue'])
    icosa(vis, col, P(cx, cz, 2.85), .92, ['block_grey', 'block_blue', 'block_green'])
    member('steel', P(cx, cz), P(cx, cz, 1.0), .10, True)
    nx, nz = -116.5, -176.5
    top = sample(nx, nz)+2.6
    for dx in (-1.7, 1.7):
        q = P(nx+dx, nz); q[1] = top
        for dz in (-.8, .8): member('steel', P(nx+dx, nz+dz), q, .09, True)
    a, b = P(nx-1.85, nz), P(nx+1.85, nz); a[1] = b[1] = top
    member('steel', a, b, .09, True)
    for i in range(1, 7):  # rope grid between the A-frames
        h = top - i*.36
        u, v = P(nx-1.7, nz), P(nx+1.7, nz); u[1] = v[1] = h
        member('rope', u, v, .022)
    for i in range(1, 5):
        for sgn in (-1, 1):
            u, v = P(nx+sgn*1.7*i/5, nz), P(nx+sgn*1.7*i/5, nz)
            u[1] = top-.3; v[1] = top-2.3
            member('rope', u, v, .022)
    tx, tz = -112.2, -185.2  # ground-level jumper, rim flush with the rubber
    ty = sample(tx, tz)
    ring = [(tx+1.25*math.cos(a), tz+1.25*math.sin(a)) for a in np.linspace(0, 2*math.pi, 25)]
    for i in range(24):
        p1, p2 = ring[i], ring[i+1]
        q = [P(*p1, .06), P(*p2, .06), P(p2[0]*0.995+tx*0.005, p2[1]*0.995+tz*0.005, .02), P(p1[0]*0.995+tx*0.005, p1[1]*0.995+tz*0.005, .02)]
        vis.face('tramp', q, normal=(0, 1, 0))
    vis.face('tramp', [P(tx-1, tz, .02), P(tx+1, tz, .02), P(tx, tz+1, .02)], normal=(0, 1, 0))
    vis.face('tramp', [P(tx-1, tz, .02), P(tx, tz-1, .02), P(tx+1, tz, .02)], normal=(0, 1, 0))

    # --- small kids playground (1387854188): tan rubber, swing + mini slide
    kids = areas['1387854188']
    drape(kids, 'rubber_tan')
    kx, kz = -82.9, -165.5
    top = sample(kx, kz)+2.35
    for dx in (-1.6, 1.6):
        q = P(kx+dx, kz); q[1] = top
        for dz in (-.75, .75): member('steel', P(kx+dx, kz+dz), q, .11, True)
    a, b = P(kx-1.7, kz), P(kx+1.7, kz); a[1] = b[1] = top
    member('steel', a, b, .11, True)
    for dx in (-.8, .8):
        seat = P(kx+dx, kz, .62); vis.box('seat', seat, (.5, .08, .26))
        for off in (-.2, .2):
            q = seat+[off, .02, 0]; t = q.copy(); t[1] = top; member('rope', q, t, .024)
    sx, sz = kx+5.2, kz+2.0
    deck = P(sx, sz, 1.05); vis.box('madera', deck, (1.1, .12, 1.0)); col.box('physics', deck, (1.1, .12, 1.0))
    for dx, dz in [(-.45, -.4), (.45, -.4), (.45, .4), (-.45, .4)]:
        member('madera_os', P(sx+dx, sz+dz), P(sx+dx, sz+dz, 1.05), .09, True)
    q0, q1 = P(sx-.55, sz, 1.0), P(sx-2.4, sz, .06)
    vis.face('poly', [q0+[0, 0, -.3], q1+[0, 0, -.3], q1+[0, 0, .3], q0+[0, 0, .3]], normal=(0, 1, 0))
    col.face('physics', [q0+[0, 0, -.3], q1+[0, 0, -.3], q1+[0, 0, .3], q0+[0, 0, .3]], normal=(0, 1, 0))

    # --- calistenia area (1387854187): pull-up frame + parallel bars on grass
    gx, gz = -143.7, -152.3
    for dx in (-1.4, 1.4):
        member('steel', P(gx+dx, gz), P(gx+dx, gz, 2.45), .09, True)
    member('steel', P(gx-1.4, gz, 2.45), P(gx+1.4, gz, 2.45), .07, True)
    for dz in (-2.6, 2.6):
        member('steel', P(gx-1.1, gz+dz), P(gx-1.1, gz+dz, 1.15), .07, True)
        member('steel', P(gx+1.1, gz+dz), P(gx+1.1, gz+dz, 1.15), .07, True)
        member('steel', P(gx-1.1, gz+dz, 1.15), P(gx+1.1, gz+dz, 1.15), .06, True)

    # --- cubierta del Pradon (600 m2, glulam portal frames, open sides)
    ccx, ccz = -63.0, -183.0
    W2, L2, H = 10.0, 15.0, 4.7
    drape(box(ccx-W2-1.2, ccz-L2-1.2, ccx+W2+1.2, ccz+L2+1.2), 'gravel', .20, False)
    ybase = max(sample(ccx+dx, ccz+dz) for dx in (-W2, W2) for dz in (-L2, L2)) + .20
    ry = ybase + H
    frames = [ccz-L2 + i*(2*L2/6) for i in range(7)]
    for fz in frames:  # portal frame: columns on concrete plinths + glulam beam
        for dx in (-W2, W2):
            foot = P(ccx+dx, fz, .20)
            vis.box('concrete', foot+[0, .25, 0], (.7, .7, .7))
            member('madera', foot+[0, .6, 0], np.array([foot[0], ry, foot[2]]), .42, True)
        member('madera', np.array([P(ccx-W2, fz)[0], ry, P(ccx-W2, fz)[2]]),
               np.array([P(ccx+W2, fz)[0], ry, P(ccx+W2, fz)[2]]), .46, True)
    for dx in np.linspace(-W2, W2, 9):  # purlins
        a, b = P(ccx+dx, ccz-L2-.3), P(ccx+dx, ccz+L2+.3); a[1] = b[1] = ry+.24
        member('madera_os', a, b, .16)
    # roof: timber deck with two translucent strips, as in the works gallery
    roof = Polygon([(ccx-W2-.5, ccz-L2-.5), (ccx+W2+.5, ccz-L2-.5), (ccx+W2+.5, ccz+L2+.5), (ccx-W2-.5, ccz+L2+.5)])
    for tri in constrained_delaunay_triangles(roof).geoms:
        pts = list(tri.exterior.coords)[:3]
        midx = sum(p[0] for p in pts)/3
        mat = 'poly' if abs(abs(midx-ccx)-5.4) < 1.35 else 'madera'
        q = [(x-ccx+ccx-anchor[0], ry+.42, z-anchor[1]) for x, z in pts]
        vis.face(mat, q, normal=(0, 1, 0)); col.face('physics', q, normal=(0, 1, 0))
    return vis, col, anchor + data['chunk_center_world_xz']


def main():
    vis, col, anchor = build()
    folder = ROOT/'assets/biblioteca/local'/ZONE/'modelos'; folder.mkdir(parents=True, exist_ok=True)
    cat_path = ROOT/'assets/biblioteca/catalogo/indice.json'; cat = json.loads(cat_path.read_text())
    for label, mesh in [('mortera_pradon', vis), ('mortera_pradon_colision', col)]:
        path = folder/f'{label}.glb'; glb(path, mesh, {}, label, materials=MATERIALS)
        cat['recursos']['modelos'][label] = path.relative_to(ROOT).as_posix()
    json_out(cat_path, cat)
    items = [dict(id='mortera_pradon', asset_id='mortera_pradon',
                  pos_xz=[round(float(v), 4) for v in anchor], y_offset=0, rot_deg=0, scale=1,
                  snap_to_ground=False, collision_asset_id='mortera_pradon_colision', collision_layer=2)]
    zone = ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True, exist_ok=True)
    json_out(zone/'objetos.json', {'items': items})
    json_out(zone/'zona.json', {'id': ZONE, 'nombre': 'Parque del Pradon de los Condes', 'activa': True, 'version': 1})
    idx_path = ROOT/'assets/mapa/indice_zonas.json'; idx = json.loads(idx_path.read_text())
    if ZONE not in idx['zonas']:
        idx['zonas'].append(ZONE)
        idx_path.write_text(json.dumps(idx, ensure_ascii=False, indent=2)+'\n')


if __name__ == '__main__':
    main()
