"""Cove access stair and shore rocks at Los Molinucos. See docs/MOLINUCOS.md."""
from itertools import pairwise

import numpy as np
from shapely import LineString, Point, Polygon, union_all

from bolera_mateo import save
from hernan_cortes import ROOT, SIDEWALK, WORLD, center, ground, lines, read
from matalenas_playa import textures
from mortera_iglesia import MATS, Mesh, glb, norm
from parque_vaca import forms, native

CHUNK = 'c_32_16'; ZONE = 'sardinero/molinucos'
ASSET = f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN = np.array([1328., -2424.])
ROUTE_IDS = ('820464430', '820464431')
# Measured sand flanks and the tidal inlet jaws from the 110 m PNOA crop
# 436472,4814802,436582,4814912 (EPSG:25830, north up), crossed with the grid.
RIDGES = (
    [(1321.0, -2413.0), (1324.5, -2416.0), (1328.0, -2419.0), (1331.5, -2421.5)],
    [(1347.0, -2408.0), (1353.0, -2410.0), (1359.0, -2413.0), (1365.0, -2417.0), (1370.0, -2421.0)],
)
# Backshore sand sheet, traced on the same PNOA crop. The game water line is
# kept; the ortho was taken at a lower tide, so the sheet stops at the back
# of the native strand instead of reaching the photographed waterline.
SAND = Polygon([(1333.4, -2423.2), (1336.5, -2423.8), (1340.0, -2424.0), (1348.0, -2423.0),
                (1355.0, -2421.0), (1361.0, -2417.0), (1364.0, -2412.0), (1365.0, -2408.0),
                (1364.0, -2405.5), (1360.5, -2406.0), (1355.0, -2405.5), (1348.0, -2405.5),
                (1343.5, -2402.5), (1339.5, -2401.5), (1335.5, -2401.5), (1332.5, -2403.5),
                (1330.0, -2408.0), (1328.5, -2413.0), (1328.5, -2419.0)])


def route(ids):
    out = []
    for i in ids:
        for e, line in lines(CHUNK, 'pedestrian_zones.json', 'walkways', 'points_local'):
            if e['osm_id'] != i:
                continue
            q = list(line.coords)
            if out and np.linalg.norm(np.array(q[0]) - out[-1]) < .01:
                q = q[1:]
            elif out and np.linalg.norm(np.array(q[-1]) - out[-1]) < .01:
                q.reverse(); q = q[1:]
            for p in q:
                if not out or np.linalg.norm(np.array(p) - out[-1]) > .15:
                    out.append(np.array(p))
    return np.asarray(out)


PATH = route(ROUTE_IDS)
AVOID = LineString([(1322.715, -2428.634), (1324.145, -2424.155), (1326.504, -2424.788),
                    (1333.245, -2424.291), (1337.0, -2420.5), (1341.0, -2416.0),
                    (1344.0, -2411.0), (1346.5, -2408.0)]).buffer(2.1)


def xyz(p, y):
    return (p[0] - ORIGIN[0], y, p[1] - ORIGIN[1])


def floor_face(mesh, key, a, b, c, d):
    mesh.face(key, [a, b, c], normal=np.cross(np.array(c) - a, np.array(b) - a) * np.sign(np.cross(np.array(c) - a, np.array(b) - a)[1]))
    n = np.cross(np.array(d) - a, np.array(c) - a)
    mesh.face(key, [a, c, d], normal=n * np.sign(n[1]))


def offsets(p, half):
    tangents = np.array([norm(b - a) for a, b in pairwise(p)])
    n = np.stack([-tangents[:, 1], tangents[:, 0]], axis=1)
    return np.array([n[0] * half, *[norm(a + b) * min(half * 1.62, half / max(.01, np.dot(norm(a + b), a))) for a, b in pairwise(n)], n[-1] * half])


def profile(p, extra):
    edge = offsets(p, .83)
    y = np.array([max(ground(*q) for q in (a, a + .75 * v, a - .75 * v)) + SIDEWALK + extra for a, v in zip(p, edge)])
    dist = np.linalg.norm(np.diff(p, axis=0), axis=1)
    for j in range(len(y) - 2, -1, -1):
        y[j] = max(y[j], y[j + 1] - .58 * dist[j])
    for j in range(1, len(y)):
        y[j] = max(y[j], y[j - 1] - .62 * dist[j - 1])
    return y


def stairs(p, y, mesh, col, count):
    # Narrow cove stair: 1.8 m clear width, ashlar side walls bedded into the
    # slope, green rails, continuous collision along the tread noses.
    ed = offsets(p, 1.) * .9
    dist = np.linalg.norm(np.diff(p, axis=0), axis=1)
    dy = abs(np.diff(y))
    flights = (dist >= .9) & (dy > .07)
    weights = np.where(flights, np.maximum(dist * .55, dy * 3.2), 0)
    target = count * weights / weights.sum()
    ns = np.floor(target).astype(int)
    for i in np.argsort(-(target - ns), kind='stable')[:count - ns.sum()]:
        ns[i] += 1
    assert ns.sum() == count
    for i, (a, b) in enumerate(pairwise(p)):
        u, v = ed[i:i + 2]; hi, lo = y[i:i + 2]
        def q(t, s, h):
            return xyz(a + (b - a) * t + (u + (v - u) * t) * s, h)
        def h(t):
            return hi + (lo - hi) * t
        floor_face(col, 'physics', q(0, -1, hi), q(1, -1, lo), q(1, 1, lo), q(0, 1, hi))
        n = int(ns[i]); prev = hi
        for step in range(max(n, 1)):
            t0, t1 = step / max(1, n), (step + 1) / max(1, n)
            if n:
                top = h(t0) if hi >= lo else h(t1)
                end = top
            else:
                top, end = h(t0), h(t1)
            floor_face(mesh, 'mat_grit', q(t0, -1, top), q(t1, -1, end), q(t1, 1, end), q(t0, 1, top))
            if n and step == 0 and hi < lo:
                mesh.face('mat_riser', [q(0, -1, hi), q(0, 1, hi), q(0, 1, top), q(0, -1, top)], normal=(a[0] - b[0], 0, a[1] - b[1]))
            if n and hi >= lo:
                mesh.face('mat_riser', [q(t1, -1, h(t1)), q(t1, 1, h(t1)), q(t1, 1, end), q(t1, -1, end)], normal=(b[0] - a[0], 0, b[1] - a[1]))
            elif n and step:
                mesh.face('mat_riser', [q(t0, -1, prev), q(t0, 1, prev), q(t0, 1, top), q(t0, -1, top)], normal=(a[0] - b[0], 0, a[1] - b[1]))
            for side in (-1, 1):
                def bed(t):
                    p0 = a + (b - a) * t + (u + (v - u) * t) * side
                    return min(ground(*p0) - .23, h(t) - .23)
                A, B = q(t0, side, top), q(t1, side, end)
                direction = norm((u + v) * side)
                mesh.face('mat_ashlar', [q(t0, side, bed(t0)), q(t1, side, bed(t1)), B, A], normal=(direction[0], 0, direction[1]))
            prev = end
        for side in (-1, 1):
            # Keep the senda junction and the sand exit open.
            if i == 0 or i == len(p) - 2:
                continue
            rail = .91 * side
            rail_line = LineString([a + u * rail, b + v * rail])
            if any(rail_line.distance(LineString([p[j], p[j + 1]])) < .53
                   for j in range(len(p) - 1) if j != i):
                continue
            upslope = ground(*(a + .87 * u * side)) + ground(*(b + .87 * v * side)) > ground(*a) + ground(*b) + .6
            plinth = .16 if upslope else .025
            if upslope:
                for s in (.86, 1.):
                    x, z = norm((u + v) * side * (1 if s == 1. else -1))
                    mesh.face('mat_ashlar', [q(0, s * side, hi - .02), q(1, s * side, lo - .02), q(1, s * side, lo + plinth), q(0, s * side, hi + plinth)], normal=(x, 0, z))
                floor_face(mesh, 'mat_cope', q(0, .86 * side, hi + plinth), q(1, .86 * side, lo + plinth), q(1, side, lo + plinth), q(0, side, hi + plinth))
            for offset, gauge in ((.30, .035), (.59, .038), (.92, .068)):
                mesh.beam('mat_green', q(0, rail, hi + plinth + offset), q(1, rail, lo + plinth + offset), gauge)
            for t in np.arange(0, 1, 1 / max(1, round(dist[i] / 1.85))):
                mesh.beam('mat_green', q(t, rail, h(t) + plinth - .04), q(t, rail, h(t) + plinth + .94), .059)
            A, B = q(0, rail, hi - .075), q(1, rail, lo - .075)
            x, z = norm(-(u + v) * side)
            col.face('physics', [A, B, q(1, rail, lo + plinth + .92), q(0, rail, hi + plinth + .92)], normal=(x, 0, z))
    return int(ns.sum())


def sand(mesh):
    # Height the sheet from each tile's own corner plane, not the bilinear
    # ground(): the engine draws every 5 m cell as two flat triangles, and
    # bilinear sags or humps mid-cell, which let grass-textured terrain poke
    # through the sheet where a polygon edge crosses a saddle cell. Cells are
    # the chunk's own grid (origin 1308,-2560, step 5 m).
    from shapely import constrained_delaunay_triangles
    for x in range(1318, 1375, 5):
        for z in range(-2425, -2395, 5):
            a, b, c, d = (x, z), (x + 5, z), (x + 5, z + 5), (x, z + 5)
            for tile in (Polygon([a, b, c]), Polygon([a, c, d])):
                (ax, az), (bx, bz), (cx, cz) = tile.exterior.coords[:3]
                m = np.array([[ax, az, 1.], [bx, bz, 1.], [cx, cz, 1.]])
                pa, pb, pc = np.linalg.solve(m, [ground(ax, az), ground(bx, bz), ground(cx, cz)])
                hplane = lambda v: pa * v[0] + pb * v[1] + pc
                for q in forms(SAND.intersection(tile)):
                    for t in constrained_delaunay_triangles(q).geoms:
                        pts = [xyz(v, hplane(v) + .025) for v in t.exterior.coords[:3]]
                        n = np.cross(np.asarray(pts[1]) - pts[0], np.asarray(pts[2]) - pts[0])
                        mesh.face('mat_sand', pts, normal=n * np.sign(n[1]))


def rocks(mesh, col):
    rng = np.random.default_rng(9103)
    guard = union_all([AVOID, LineString([(1312.131, -2419.437), (1314.475, -2423.535), (1316.815, -2425.535),
                                          (1318.869, -2427.281), (1322.715, -2428.634), (1326.039, -2429.446)]).buffer(1.35)])
    placed = 0
    for ridge in RIDGES:
        for a, b in pairwise(np.asarray(ridge, dtype=float)):
            tangent = norm(b - a); side = np.asarray([-tangent[1], tangent[0]])
            for t in np.sort(rng.uniform(0, 1, round(np.linalg.norm(b - a) / 1.1) + 1)):
                q = a + (b - a) * t + side * rng.uniform(-1.6, 2.1)
                r = rng.uniform(.55, 2.1)
                if guard.distance(Point(q)) < r + .55 or ground(*q) < .35:
                    continue
                y = ground(*q); pts = []
                for theta in np.arange(7) * np.pi * 2 / 7:
                    pos = q + r * rng.uniform(.7, 1.22) * np.array([np.cos(theta), np.sin(theta)])
                    pts.append(xyz(pos, ground(*pos) - .32))
                top = xyz(q + side * .3, y + r * rng.uniform(.15, .44))
                for j, (A, B) in enumerate(pairwise([*pts, pts[0]])):
                    d = np.cross(np.asarray(B) - A, np.asarray(top) - A)
                    key = 'mat_rock_dark' if (j % 4 == 0) else 'mat_rock'
                    mesh.face(key, [A, B, top], normal=d * np.sign(d[1]))
                    col.face('physics', [A, B, top], normal=d * np.sign(d[1]))
                placed += 1
    # A few loose boulders on the backshore, clear of the walking line.
    for q in [np.array([1336.4, -2419.2]), np.array([1340.8, -2413.6]), np.array([1343.6, -2409.8]), np.array([1333.9, -2422.3])]:
        r = rng.uniform(.45, .8)
        if guard.distance(Point(q)) < r + .55 or ground(*q) < .35:
            continue
        y = ground(*q); pts = []
        for theta in np.arange(7) * np.pi * 2 / 7:
            pos = q + r * rng.uniform(.7, 1.2) * np.array([np.cos(theta), np.sin(theta)])
            pts.append(xyz(pos, ground(*pos) - .26))
        top = xyz(q, y + r * rng.uniform(.3, .5))
        for j, (A, B) in enumerate(pairwise([*pts, pts[0]])):
            d = np.cross(np.asarray(B) - A, np.asarray(top) - A)
            key = 'mat_rock_dark' if (j % 4 == 0) else 'mat_rock'
            mesh.face(key, [A, B, top], normal=d * np.sign(d[1]))
            col.face('physics', [A, B, top], normal=d * np.sign(d[1]))
        placed += 1
    print('Rock groups:', placed)


def gtap_surface():
    # Native pedestrian ramp surface, world XZ + max Y, for clearance checks.
    import struct as _st
    src = (WORLD / CHUNK / 'pedestrian_mesh.bin').read_bytes()
    magic, ver, _, n, k = _st.unpack_from('<4sIIII', src)
    assert magic == b'GTAP' and ver >= 2
    c = center(CHUNK)
    v = np.frombuffer(src, '<f4', 3 * n, 20).reshape(-1, 3).copy()
    v[:, 0] += c[0]; v[:, 2] += c[1]
    ix = np.frombuffer(src, '<i4', k, 20 + 40 * n).reshape(-1, 3)
    def at(x, z):
        best = None
        for t in ix:
            a, b, cc = v[t]
            d = (b[2] - cc[2]) * (a[0] - cc[0]) + (cc[0] - b[0]) * (a[2] - cc[2])
            if abs(d) < 1e-12: continue
            w0 = ((b[2] - cc[2]) * (x - cc[0]) + (cc[0] - b[0]) * (z - cc[2])) / d
            w1 = ((cc[2] - a[2]) * (x - cc[0]) + (a[0] - cc[0]) * (z - cc[2])) / d
            w2 = 1 - w0 - w1
            if min(w0, w1, w2) >= -1e-6:
                h = w0 * a[1] + w1 * b[1] + w2 * cc[1]
                if best is None or h > best: best = h
        return best
    return at


def install():
    assert len(PATH) == 6, len(PATH)
    visual, physics, rock_m, rock_p = Mesh(), Mesh(), Mesh(), Mesh()
    ramp = gtap_surface()
    y = profile(PATH, .1)
    # Step-free ties: the senda at the top, the sand at the bottom. The corner
    # at index 1 stays a level landing between the two stepped legs. The exit
    # landing must clear the native ramp's end face, or the return climb from
    # the sand wedges against it.
    y[0] = ground(*PATH[0]) + SIDEWALK + .005
    exit_q = [ramp(PATH[-1][0] + dx, PATH[-1][1] + dz) for dx in (-.5, 0., .5) for dz in (-.5, 0., .5)]
    exit_ramp = max([h for h in exit_q if h is not None], default=0.)
    y[-1] = max(ground(*PATH[-1]) + .07, exit_ramp + .03)
    y[2] = y[1]
    # Feather the exit into the native sand so the return climb starts clean.
    toe = np.asarray([[1334.6, -2423.6], [1336.1, -2422.2]])
    p = np.vstack([PATH, toe])
    ys = np.r_[y, [ground(*toe[0]) + .05, ground(*toe[1]) - .02]]
    print('Stair treads', stairs(p, ys, visual, physics, 11))
    sand(rock_m)
    rocks(rock_m, rock_p)
    # c_32_16 has no GTAR file. The native pedestrian mesh already paves the
    # descent as a flat ramp; the stair recreates it stepped on purpose, as in
    # Mataleñas. Rocks, however, must stay off every native path.
    import struct
    from shapely import union_all as _union
    src = (WORLD / CHUNK / 'pedestrian_mesh.bin').read_bytes()
    magic, ver, _, n, k = struct.unpack_from('<4sIIII', src)
    assert magic == b'GTAP' and ver >= 2
    c = center(CHUNK)
    v = np.frombuffer(src, '<f4', 3 * n, 20).reshape(-1, 3)[:, [0, 2]] + c
    ix = np.frombuffer(src, '<i4', k, 20 + 40 * n).reshape(-1, 3)
    ped = _union([Polygon(q) for q in v[ix] if Polygon(q).area > 1.e-7])
    for name, m, col in [('molinucos_bajada', visual, physics), ('molinucos_cala', rock_m, rock_p)]:
        for layer, mm in ((name, m), (name + '_col', col)):
            for data in mm.b.values():
                t = np.asarray(data).reshape(-1, 3, 8)[:, :, [0, 2]] + ORIGIN
                area = sum(ped.intersection(Polygon(q)).area for q in t if ped.intersects(Polygon(q)))
                if 'cala' in layer:
                    assert area < .5, f'{layer}: {area:.2f} m2 over GTAP'
                if area:
                    print(f'{layer}: GTAP contact {area:.2f} m2')
    folder = ROOT / ASSET; folder.mkdir(parents=True, exist_ok=True)
    imgs = textures(); names = ['molinucos_bajada', 'molinucos_cala']
    for name, m, c in zip(names, [visual, rock_m], [physics, rock_p]):
        glb(folder / f'{name}.glb', m, imgs, name)
        glb(folder / f'{name}_col.glb', c, {}, name + '_col')
    site = ROOT / 'assets/mapa/zonas' / ZONE; site.mkdir(parents=True, exist_ok=True)
    save(site / 'zona.json', dict(id=ZONE, nombre='Playa de Los Molinucos', activa=True, version=1))
    save(site / 'objetos.json', dict(items=[dict(id=k, asset_id=k, pos_xz=ORIGIN.tolist(), snap_to_ground=False, is_building=True, collision_asset_id=k + '_col', collision_layer=4) for k in names]))
    p = ROOT / 'assets/biblioteca/catalogo/indice.json'; d = read(p)
    d['recursos']['modelos'].update({k: f'{ASSET}/{k}.glb' for key in names for k in (key, key + '_col')}); save(p, d, 1)
    p = ROOT / 'assets/mapa/indice_zonas.json'; d = read(p)
    if ZONE not in d['zonas']:
        d['zonas'].append(ZONE); save(p, d)


if __name__ == '__main__':
    install()
