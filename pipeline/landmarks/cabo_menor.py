"""Local viewpoint and visible rock strata, leaving native terrain and paths intact."""
from functools import lru_cache
from itertools import pairwise
import struct
import sys

import numpy as np
from PIL import Image
from shapely import Polygon, MultiPoint, LineString, Point, constrained_delaunay_triangles, union_all
from shapely.ops import nearest_points

from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, center, ground, lines, read
from mortera_iglesia import Mesh, MATS, glb, norm
from parque_vaca import forms

sys.path.insert(0, str(ROOT/'pipeline'/'materiales'))
from canon import DECK as TIMBER_TEXTURE, STONE, texture

ZONE = 'sardinero/cabo_menor'
ORIGIN = np.array([1590., -2623.])
CHUNKS = ('c_32_16', 'c_32_17')
MATS.update({
    'cm_deck': ('d3cbc1', .91, 0, 'cm_deck'),
    'cm_pier': ('989083', 1., 0, 'mat_ashlar'),
    'cm_timber': ('615648', .94, 0, None),
    'cm_wire': ('706d61', .76, .18, None),
    'cm_label': ('5e7777', .88, 0, None),
    'cm_rock': ('b2ab99', .99, 0, 'cm_rock'),
})


def trace(points):
    # IGN PNOA, ETRS89 30N, 436747,4814915,436937,4815105 at 960 px.
    return [(1555 + x * (190 / 960), -2665 + z * (190 / 960)) for x, z in points]


# The railing follows the side seen in the archived reference. Open to the trail.
RAIL = trace([(149, 204), (166, 199), (188, 190), (200, 188), (206, 192), (211, 221)])
DECK = Polygon(RAIL + trace([(198, 230), (174, 239), (168, 245), (164, 232), (156, 222), (149, 218)]))
ROCKS = [Polygon(trace(p)) for p in (
    [(0,0),(341,0),(349,76),(388,139),(421,169),(461,174),(466,194),(407,204),(348,196),(288,200),(234,177),(181,174),(132,188),(83,204),(0,219)],
    [(356,0),(960,0),(960,562),(901,563),(824,568),(770,558),(716,580),(675,570),(629,547),(608,517),(602,480),(581,449),(558,412),(532,388),(507,355),(470,350),(470,312),(485,287),(496,251),(503,211),(498,177),(458,135),(418,113),(383,77)],
    [(960,641),(960,960),(245,960),(274,924),(318,889),(370,870),(425,848),(467,809),(517,785),(548,782),(610,746),(652,715),(704,700),(749,679),(801,675),(863,653),(907,635)],
)]


def v(p, y):
    return (p[0] - ORIGIN[0], y, p[1] - ORIGIN[1])


def face(mesh, kind, coords, up=True, uv=None):
    q = np.array(coords)
    n = np.cross(q[1]-q[0], q[2]-q[0])
    if up and n[1] < 0:
        n *= -1
    mesh.face(kind, coords, uv=uv, normal=n)


def pedestrian_surface():
    chunk = 'c_32_17'
    raw = (WORLD/chunk/'pedestrian_mesh.bin').read_bytes()
    magic, version, _, num, count = struct.unpack_from('<4sIIII',raw)
    assert magic == b'GTAP' and version >= 2
    verts = np.frombuffer(raw,'<f4',3*num,20).reshape(-1,3).astype(float)
    verts[:,[0,2]] += center(chunk)
    indices = np.frombuffer(raw,'<i4',count,20+40*num).reshape(-1,3)
    out = []
    for q in verts[indices]:
        xy = q[:,[0,2]]
        if np.max(xy[:,0]) < 1580 or np.min(xy[:,0]) > 1600 or np.max(xy[:,1]) < -2632 or np.min(xy[:,1]) > -2614:
            continue
        poly = Polygon(xy)
        if poly.area > 1e-6:
            coeff = np.linalg.solve(np.column_stack((xy-ORIGIN,np.ones(3))),q[:,1])
            out.append((poly,coeff))
    return out


NATIVE = pedestrian_surface()
NATIVE_TOP = union_all([poly for poly,_ in NATIVE])
PLATFORM = DECK.difference(NATIVE_TOP)


@lru_cache(maxsize=8192)
def deck_y(p):
    # Meet the true pavement instead of overlaying it. The walkable platform
    # rises gently from each native edge; the sea edge retains its platform.
    x,z = p
    q = Point(p)
    h = max(30.30 + .045 * (z + 2625.), ground(x,z) + .025)
    # Limit the rise against all nearby native edges, not just the nearest
    # one: changing from the west to east edge must not create a ridge.
    floor = ground(x,z)+.018
    for poly, coeff in NATIVE:
        dist = q.distance(poly)
        if dist >= 7.:
            continue
        edge = nearest_points(q,poly)[1]
        h0 = float(coeff @ np.r_[np.array(edge.coords[0])-ORIGIN,1])
        h = min(h, h0 + .42 * dist)
        floor = max(floor, h0 - .49 * dist)
    h = max(h, floor) + .022 * max(0.,1. - q.distance(NATIVE_TOP)/.35)
    return h


def exact_triangles(poly, step):
    for part in forms(poly):
        coords = [p for ring in [part.exterior, *part.interiors] for p in ring.coords[:-1]]
        x0,z0,x1,z1 = part.bounds
        for x in np.arange(x0,x1,step):
            for z in np.arange(z0,z1,step):
                if part.contains(Point(x,z)): coords.append((x,z))
        from shapely import delaunay_triangles
        for t in delaunay_triangles(MultiPoint(coords)).geoms:
            for piece in forms(t.intersection(part)):
                for tri in constrained_delaunay_triangles(piece).geoms:
                    yield list(tri.exterior.coords[:3])


def build_deck(vis, col):
    for t in exact_triangles(PLATFORM, .5):
        points = [v(p, deck_y(tuple(p))) for p in t]
        face(vis, 'cm_deck', points, uv=[(p[1]/3.4, p[0]/1.3) for p in t])
        face(col, 'physics', points)
    for ring in [k.exterior for k in forms(PLATFORM)]:
        for a,b in pairwise(ring.coords):
            n = max(1, int(np.linalg.norm(np.subtract(b,a))/.4))
            for i in range(n):
                p = np.array(a) + np.subtract(b,a)*i/n
                q = np.array(a) + np.subtract(b,a)*(i+1)/n
                if NATIVE_TOP.distance(Point((p+q)*.5)) < .015: continue
                side = [v(q,ground(*q)-.15),v(p,ground(*p)-.15),v(p,deck_y(tuple(p))),v(q,deck_y(tuple(q)))]
                if ring.is_ccw: side.reverse()
                face(vis, 'cm_pier', side, up=False)
    assert PLATFORM.intersection(NATIVE_TOP).area < 1e-6
    # Continuous physics panel with spaced timber posts and three fine cables.
    rail = LineString(RAIL)
    for distance in np.linspace(0., rail.length, 1 + int(np.ceil(rail.length / 1.65))):
        q = rail.interpolate(distance).coords[0]
        y = deck_y(q)
        vis.box_outward('cm_timber', v(q,y+.525), (.115,1.08,.115))
    for a,b in pairwise(RAIL):
        ya,yb = deck_y(a),deck_y(b)
        for dy,w in ((.355,.026),(.62,.026),(.91,.026),(1.05,.095)):
            vis.beam('cm_timber' if dy > 1. else 'cm_wire', v(a, ya+dy), v(b,yb+dy), w)
        pts = [v(a,ya-.07),v(b,yb-.07),v(b,yb+1.10),v(a,ya+1.10)]
        face(col,'physics',pts,up=False)
        face(col,'physics',pts[::-1],up=False)
    # Small angled reading panel, no invented plaque copy.
    p = np.array(trace([(181,204)])[0]); y = deck_y(tuple(p))
    for dx in (-.36,.36):
        vis.box_outward('cm_timber',v(p+[dx,0],y+.45),(.08,.9,.08))
    corners = [v(p+[dx,dz],y+.92-dz*.48) for dx,dz in ((-.56,-.26),(.56,-.26),(.56,.26),(-.56,.26))]
    face(vis,'cm_label',corners)
    col.box_outward('physics', v(p,y+.45), (1.02,.9,.36))
    for a,b in pairwise(corners+[corners[0]]): vis.beam('cm_timber',a,b,.047)


def build_rock(vis):
    # Ground() is already piecewise planar on the native grid. Clip to that
    # exact triangulation and do not cross existing surfacing or water.
    path_guard = union_all([q.buffer(float(e.get('width_m',2.2))*.5+.44)
                            for ch in CHUNKS for e,q in lines(ch,'pedestrian_zones.json','walkways','points_local')
                            if q.distance(Point(1648.,-2572.)) < 150.])
    patch = union_all(ROCKS).difference(path_guard.union(DECK.buffer(.6)))
    count = 0
    for ch in CHUNKS:
        cx, cz = center(ch)
        for x in range(int(cx)-250, int(cx)+250, 5):
            if not 1550 < x < 1750: continue
            for z in range(int(cz)-250, int(cz)+250, 5):
                if not -2671 < z < -2474: continue
                a,b,c,d=(x,z),(x+5,z),(x+5,z+5),(x,z+5)
                for corners in ((a,b,c),(a,c,d)):
                    tile = Polygon(corners)
                    # Clip the plane above sea level, with a continuous edge.
                    heights = [ground(*q) for q in corners]
                    limit = -.034
                    dry = []
                    for i, a0 in enumerate(corners):
                        j = (i+1)%3; b0=corners[j]
                        ya,yb = heights[i],heights[j]
                        if ya >= limit: dry.append(a0)
                        if (ya >= limit) != (yb >= limit):
                            dry.append(np.array(a0)+np.subtract(b0,a0)*(limit-ya)/(yb-ya))
                    if len(dry)<3: continue
                    for piece in forms(Polygon(dry).intersection(patch)):
                        for t in constrained_delaunay_triangles(piece).geoms:
                            qs = list(t.exterior.coords[:3]); hs = [ground(*q)+.025 for q in qs]
                            vs = [v(p,y) for p,y in zip(qs,hs)]
                            tex = [(p[0]*.045+p[1]*.023, y*.044 + p[0]*.061 - p[1]*.039) for p,y in zip(qs,hs)]
                            # Per-vertex normals let adjoining terrain triangles share light.
                            if np.cross(np.subtract(vs[1],vs[0]),np.subtract(vs[2],vs[0]))[1] < 0:
                                qs.reverse(); vs.reverse(); tex.reverse()
                            for (x0,z0),pt,uv in zip(qs,vs,tex):
                                dx = ground(x0+3.,z0) - ground(x0-3.,z0)
                                dz = ground(x0,z0+3.) - ground(x0,z0-3.)
                                normal = norm((-dx,6.,-dz))
                                vis.b['cm_rock'].append((*pt,*normal,*uv))
                            count += 1
    print('Rock triangles:',count)


def materials():
    # The timber and stone already have canonical shared sources. This rock
    # is a deterministic site-specific export, not sampled from aerial imagery.
    imgs = {'cm_deck': texture(TIMBER_TEXTURE), 'mat_ashlar': texture(STONE)}
    rng = np.random.default_rng(250307)
    row,col=np.mgrid[:512,:512]
    fault = np.sin(row*.098+np.sin(col*.014)*.55)
    detail = np.asarray(Image.fromarray(np.uint8(rng.integers(103,153,(32,24)))).resize((512,512),Image.Resampling.BICUBIC),dtype=float) - 128
    rock = 224 + rng.normal(0,4,(512,512)) + detail*.55 + 7*np.sin(row*.049) - 18*(fault>.91)
    imgs['cm_rock'] = Image.fromarray(np.uint8(np.clip(rock,0,255))).convert('RGB')
    return imgs


def install():
    deck,collision,rock=Mesh(),Mesh(),Mesh()
    build_deck(deck,collision); build_rock(rock)
    asset=f'assets/biblioteca/local/{ZONE}/modelos'
    folder=ROOT/asset; folder.mkdir(parents=True,exist_ok=True)
    imgs=materials(); models={'cabo_menor_mirador':deck,'cabo_menor_mirador_col':collision,'cabo_menor_estratos':rock}
    for k,m in models.items(): glb(folder/f'{k}.glb',m,imgs,k)
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Cabo Menor y su mirador',activa=True,version=1))
    items=[dict(id=k,asset_id=k,pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True) for k in ('cabo_menor_mirador','cabo_menor_estratos')]
    items[0].update(collision_asset_id='cabo_menor_mirador_col',collision_layer=4)
    save(zone/'objetos.json',dict(items=items))
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; doc=read(p)
    doc['recursos']['modelos'].update({k:f'{asset}/{k}.glb' for k in models}); save(p,doc,1)
    p=ROOT/'assets/mapa/indice_zonas.json'; doc=read(p)
    if ZONE not in doc['zonas']:
        doc['zonas'].append(ZONE); save(p,doc)


if __name__ == '__main__': install()
