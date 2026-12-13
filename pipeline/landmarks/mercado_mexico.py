"""Rebuild the Mercado de Mexico hall, undercroft and Plaza de Mexico fixtures.

The native GTAB mass for ref 3422601VP3132A (c_25_10) is replaced by the real
market: pale stone hall with rounded glazed-arch bays, brick Calle Alta portal,
open pillared undercroft over the southern slope, and the Monumento a Mexico
with plaza lamps and benches on the native plaza terrain (no new surfaces).
"""
from __future__ import annotations
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import STRtree, constrained_delaunay_triangles, get_coordinates, intersects_xy, union_all
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient
from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import MATS, Mesh, glb

HOME = WORLD / 'c_25_10'
REF = '3422601VP3132A'
# Building frame: +u across the hall (eastward), +v along the hall (southward).
O = np.array([-1955.8, 428.3])
U = np.array([.96654, .25652])
V = np.array([-.25652, .96654])
ZONE = 'centro/mercado_mexico'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
FLOOR = 38.20          # hall floor, clears the interior terrain hump (38.1)
BAND = 41.00           # top of the solid base band / arch springing
TOP = 44.60            # perimeter wall top
MON = np.array([-2001.2, 434.0])   # Monumento a Mexico, plaza centre-west
MATS.update({
    'mx_stone': ('ddd6c6', .95, 0, 'mx_score'), 'mx_trim': ('ece7da', .93, 0, 'mx_score'),
    'mx_brick': ('96503c', .93, 0, 'mx_bricktex'), 'mx_glass': ('39424a', .48, .10, None),
    'mx_roof': ('6d6f72', .82, .06, 'mx_seam'), 'mx_conc': ('a9a49a', .96, 0, 'mx_score'),
    'mx_floor': ('cfc8b8', .94, 0, 'mx_terrazzo'), 'mx_black': ('26262a', .72, .25, None),
    'mx_bronze': ('4c4438', .62, .35, None), 'mx_granite': ('aba79b', .95, 0, 'mx_grain'),
    'mx_blue': ('2e4d7a', .78, .12, None), 'mx_sign': ('ffffff', .90, 0, 'mx_signtex'),
    'mx_clock': ('e9e1ce', .92, 0, None), 'mx_plaque': ('8a7a52', .80, .20, None),
})


def W(u, v):
    return O + u * U + v * V


def xyz(xz, y):
    return (float(xz[0]), float(y), float(xz[1]))


def native_parcel():
    data = json.loads((HOME / 'buildings_and_pois.json').read_bytes())
    b = next(b for b in data['buildings'] if b['ref_catastro'] == REF)
    assert len(b['parts']) == 3
    o = center(HOME.name)
    return b, [Polygon(np.asarray(p['outer_ring_local']) + o) for p in b['parts']]


def textures():
    rng = np.random.default_rng(9862)
    x, y = np.meshgrid(np.arange(256), np.arange(256))

    def gray(a):
        return Image.fromarray(np.clip(a, 0, 255).astype('uint8')).convert('RGB')
    score = gray(231 + 2.2 * np.sin(x / 9.5) + rng.normal(0, 4, (256, 256)))
    seam = gray(150 + rng.normal(0, 3, (256, 256)))
    d = ImageDraw.Draw(seam)
    for i in range(0, 256, 6):
        d.line((i, 0, i, 255), fill=(104, 104, 106))
    brick = Image.new('RGB', (256, 256), '#8f4a38')
    d = ImageDraw.Draw(brick)
    for j in range(32):
        for i in range(-1, 8):
            k = int(rng.normal(0, 9))
            u0 = i * 37 + (j % 2) * 18
            d.rectangle((u0 + 1, j * 8 + 1, u0 + 35, j * 8 + 7), fill=(143 + k, 74 + k, 56 + k))
    terrazzo = gray(204 + 6 * np.sin(x / 3.1) * np.cos(y / 2.7) + rng.normal(0, 7, (256, 256)))
    grain = gray(209 + 2 * np.sin(x/12) * np.cos(y/19) + rng.normal(0, 8, (256, 256)))
    sign = Image.new('RGB', (1024, 128), '#20304a')
    d = ImageDraw.Draw(sign)
    font = ImageFont.truetype('DejaVuSerif.ttf', 76)
    d.text((512, 64), 'MERCADO DE MEXICO', font=font, fill='#e8dfc4', anchor='mm')
    return {'mx_score': score, 'mx_seam': seam, 'mx_bricktex': brick,
            'mx_terrazzo': terrazzo, 'mx_grain': grain, 'mx_signtex': sign}


class Elev:
    """One facade edge in world space, as in plaza_toros."""
    def __init__(self, a, b):
        self.a = a; self.b = b
        self.u = (b - a) / np.linalg.norm(b - a)
        self.n = np.array([self.u[1], -self.u[0]])
        self.w = float(np.linalg.norm(b - a))
        self.y0 = ground(*a); self.y1 = ground(*b)

    def p(self, u, y, d=0):
        return xyz(self.a + self.u * u + self.n * d, y)

    def face(self, m, mat, pts, d=0, tex=False, normal=None):
        uv = [(0, 1), (1, 1), (1, 0), (0, 0)] if tex else [(u / 3, y / 3) for u, y in pts]
        n = normal if normal is not None else self.n
        m.face(mat, [self.p(u, y, d) for u, y in pts], uv, xyz(n, 0))

    def quad(self, m, mat, l, r, b, t, d=0, tex=False):
        self.face(m, mat, [(l, b), (r, b), (r, t), (l, t)], d, tex)

    def slab(self, m, mat, l, r, b, t, d0, d1):
        self.quad(m, mat, l, r, b, t, d1)
        self.face(m, mat, [(l, b), (r, b), (r, t), (l, t)], d0, normal=-self.n)
        for h, s in [(t, 1), (b, -1)]:
            m.face(mat, [self.p(l, h, d0), self.p(r, h, d0), self.p(r, h, d1), self.p(l, h, d1)], normal=(0, s, 0))
        for u, s in [(l, -1), (r, 1)]:
            m.face(mat, [self.p(u, b, d0), self.p(u, b, d1), self.p(u, t, d1), self.p(u, t, d0)], normal=xyz(self.u * s, 0))


def arch(e, m, u, y_spr, r, open_bottom=None):
    """Glazed semicircular fanlight with a stone arch ring on elevation e."""
    def pt(t, d):
        a = math.pi * t
        return (u + (r + d) * math.cos(a), y_spr + (r + d) * math.sin(a))
    for k in range(20):
        a, b = k / 20, (k + 1) / 20
        e.face(m, 'mx_trim', [pt(a, .30), pt(b, .30), pt(b, 0), pt(a, 0)], .135)
        e.face(m, 'mx_glass', [(u, y_spr), pt(a, -.06), pt(b, -.06)], .095)
    bottom = y_spr - 2.9 if open_bottom is None else open_bottom
    e.quad(m, 'mx_glass', u - r + .06, u + r - .06, bottom, y_spr, .095)
    e.slab(m, 'mx_trim', u - r - .28, u - r, y_spr - 3.0 if open_bottom is None else open_bottom, y_spr + .05, -.02, .05)
    e.slab(m, 'mx_trim', u + r, u + r + .28, y_spr - 3.0 if open_bottom is None else open_bottom, y_spr + .05, -.02, .05)
    for f in (-.5, 0, .5):
        e.slab(m, 'mx_black', u + f * r - .05, u + f * r + .05, bottom, y_spr + r * (1 - abs(f) * .55), .102, .125)


def stairs(m, c, mat, a, b, y0, y1, width):
    """Visible steps with a smooth collision ramp, from point a (y0) to b (y1)."""
    a = np.asarray(a, float); b = np.asarray(b, float)
    d = b - a; L = np.linalg.norm(d); u = d / L; n = np.array([-u[1], u[0]])
    steps = max(2, int(round(abs(y1 - y0) / .19)))
    for k in range(steps):
        t0, t1 = k / steps, (k + 1) / steps
        yy0 = y0 + (y1 - y0) * t0; yy1 = y0 + (y1 - y0) * t1
        p0, p1 = a + d * t0, a + d * t1
        m.face(mat, [xyz(p0 - n * width / 2, yy1), xyz(p0 + n * width / 2, yy1),
                     xyz(p1 + n * width / 2, yy1), xyz(p1 - n * width / 2, yy1)], normal=(0, 1, 0))
        m.face(mat, [xyz(p0 - n * width / 2, yy0), xyz(p0 + n * width / 2, yy0),
                     xyz(p0 + n * width / 2, yy1), xyz(p0 - n * width / 2, yy1)], normal=xyz(-u, 0))
    q = [xyz(a - n * width / 2, y0), xyz(a + n * width / 2, y0),
         xyz(b + n * width / 2, y1), xyz(b - n * width / 2, y1)]
    c.face('physics', q, normal=(0, 1, 0))
    for s in (-1, 1):
        side = [xyz(a + n * s * (width / 2 + .06), y0), xyz(a + n * s * (width / 2 - .02), y0),
                xyz(b + n * s * (width / 2 - .02), y1), xyz(b + n * s * (width / 2 + .06), y1)]
        m.face(mat, side, normal=xyz(n * s, 0))


def hall_shell(m, c, shell):
    """Perimeter walls following the cadastral ring; undercroft stays open."""
    ring = np.array(orient(shell, sign=1).exterior.coords)[:-1]
    for i, a in enumerate(ring):
        b = ring[(i + 1) % len(ring)]
        e = Elev(a, b)
        mid = (a + b) / 2
        uv = (mid - O) @ np.array([U, V]).T
        base = min(e.y0, e.y1)
        open_south = max(e.y0, e.y1) < 35.3      # undercroft edges
        north_portal = uv[1] < 0.6 and 8.6 < uv[0] < 19.8 and e.n @ -V > .5
        if north_portal:
            continue                          # brick portal built separately
        plaza_entry = e.w > 4 and e.n @ -U > .9 and 26.2 < uv[1] < 31.5
        y_lo = FLOOR - .30 if open_south else base - .85
        if plaza_entry:
            for l, r in [(0, e.w/2-1.26), (e.w/2+1.26, e.w)]:
                e.quad(m, 'mx_stone', l, r, y_lo, TOP)
                e.quad(c, 'physics', l, r, y_lo, TOP, -.035)
            e.quad(m, 'mx_stone', e.w/2-1.26, e.w/2+1.26, FLOOR+2.30, TOP)
            e.quad(c, 'physics', e.w/2-1.26, e.w/2+1.26, FLOOR+2.30, TOP, -.035)
        else:
            e.quad(m, 'mx_stone', 0, e.w, y_lo, TOP)
            e.quad(c, 'physics', 0, e.w, y_lo, TOP, -.035)
        if not open_south and not plaza_entry:
            e.quad(m, 'mx_trim', 0, e.w, y_lo, base + .55, .018)
        if e.w > 4 and not plaza_entry:
            e.quad(m, 'mx_trim', 0, e.w, BAND - .20, BAND + .02, .025)
        e.slab(m, 'mx_trim', 0, e.w, TOP - .12, TOP + .06, -.10, .10)
        e.face(c, 'physics', [(0, TOP), (e.w, TOP), (e.w, TOP + .1), (0, TOP + .1)])
    return ring


def bays(m):
    for u_at, nrm, south in [(-3.40, -U, 50.9), (34.80, U, 50.9)]:
        for v_c in (6.7, 17.7, 28.9, 40.1, south):
            p = W(u_at, v_c)
            t = np.array([-nrm[1], nrm[0]])
            e = Elev(p - t * 3.1, p + t * 3.1)
            west_entry = u_at < 0 and 28 < v_c < 30
            arch(e, m, 3.1, BAND, 2.45, open_bottom=40.56 if west_entry else FLOOR + .30)
            if west_entry:
                m.face('mx_sign', [e.p(1.48,40.49,.16),e.p(4.72,40.49,.16),e.p(4.72,40.99,.16),e.p(1.48,40.99,.16)],
                       [(1,1),(0,1),(0,0),(1,0)], xyz(e.n,0))
    for u_c, v_at, nrm in [(4.55,-1.30,-V),(26.72,-1.30,-V), (4.7,59.30,V),(15.8,59.30,V),(26.6,59.30,V)]:
        p = W(u_c,v_at); t = np.array([-nrm[1], nrm[0]])
        arch(Elev(p-t*2.5,p+t*2.5), m, 2.5, BAND, 2.04, open_bottom=FLOOR+.36)


def roof(m, c, shell):
    """Close the entire cadastral shell; sample seams along a single ridge."""
    from shapely.geometry import box
    uv = np.array([[(p-np.asarray(O))@U,(p-np.asarray(O))@V] for p in np.array(shell.exterior.coords)])
    footprint = Polygon(uv).buffer(.055)
    u0,v0,u1,v1=footprint.bounds
    mid=(u0+u1)/2
    def yy(u):return TOP+.057+1.30*(1-abs(u-mid)/((u1-u0)/2))
    for a,b in [(u0,mid),(mid,u1)]:
        part=footprint.intersection(box(a,v0-1,b,v1+1))
        for tri in constrained_delaunay_triangles(part).geoms:
            q=[xyz(W(u,v),yy(u)) for u,v in np.asarray(tri.exterior.coords)[:3]]
            m.face('mx_roof',q,[(u*.24,v*.24) for u,v in np.asarray(tri.exterior.coords)[:3]],normal=(0,1,0))
            c.face('physics',q,normal=(0,1,0))
    p=np.asarray(orient(footprint,sign=1).exterior.coords)
    for (u,v),(r,z) in zip(p,p[1:]):
        q=[xyz(W(u,v),TOP),xyz(W(r,z),TOP),xyz(W(r,z),yy(r)),xyz(W(u,v),yy(u))]
        n=np.array([z-v,u-r])
        m.face('mx_stone',q,normal=xyz(U*n[0]+V*n[1],0))
    for v in (16,22.8,29.6,36.4,43.2,50):
        p=W(mid,v)
        m.box_outward('mx_trim',xyz(p,yy(mid)+.055),(2.3,.22,1.75))
        m.box_outward('mx_glass',xyz(p,yy(mid)+.18),(1.97,.07,1.45))


def portal(m, c):
    """Calle Alta brick entrance: open doorway, arch recess, curved parapet, clock."""
    u0, u1 = 10.55, 20.85          # brick panel across
    v_face = -1.27                  # proud of the hall north line
    v_street = -5.27                # part2 street face
    e = Elev(W(u0, v_street), W(u1, v_street))
    st = min(ground(*W(u0, v_street)), ground(*W(u1, v_street)))
    # Side piers down to street; centre open to the hall.
    du0, du1 = 13.05 - u0, 17.35 - u0
    e.quad(m, 'mx_brick', 0, du0, st - .6, 43.0)
    e.quad(m, 'mx_brick', du1, e.w, st - .6, 43.0)
    e.quad(m, 'mx_brick', du0, du1, 39.9, 43.0)
    e.face(c, 'physics', [(0, st - .8), (du0, st - .8), (du0, 43.0), (0, 43.0)], -.05)
    e.quad(c, 'physics', du1, e.w, st - .8, 43.0, -.05)
    e.face(c, 'physics', [(du0, 39.9), (du1, 39.9), (du1, 43.0), (du0, 43.0)], -.05)
    e.quad(m, 'mx_trim', 0, e.w, 42.85, 43.25, .10)
    # Entrance arch recess with fanlight above the open doorway.
    uc = (du0 + du1) / 2
    arch(e, m, uc, 39.9, 2.15, open_bottom=39.9)
    e.quad(m, 'mx_trim', du0 - .25, du0, st - .3, 40.1, .06)
    e.quad(m, 'mx_trim', du1, du1 + .25, st - .3, 40.1, .06)
    # Lettering band (uv mirrored so it reads correctly from the street).
    m.face('mx_sign', [e.p(uc - 2.6, 38.9, .075), e.p(uc + 2.6, 38.9, .075),
                       e.p(uc + 2.6, 39.55, .075), e.p(uc - 2.6, 39.55, .075)],
           [(1, 1), (0, 1), (0, 0), (1, 0)], xyz(e.n, 0))
    # Serpentine parapet: brick curve rising to a stone crest and clock.
    for k in range(16):
        t0, t1 = k / 16, (k + 1) / 16
        x0, x1 = u0 + (u1 - u0) * t0, u0 + (u1 - u0) * t1
        y1 = 43.0 + 2.7 * (1 - (2 * t1 - 1) ** 2)
        f = [xyz(W(x0, v_street), 42.9), xyz(W(x1, v_street), 42.9), xyz(W(x1, v_street), y1), xyz(W(x0, v_street), 43.0 + 2.7 * (1 - (2 * t0 - 1) ** 2))]
        m.face('mx_brick', f, normal=xyz(-V, 0))
        m.face('mx_trim', [f[3], f[2], xyz(W(x1, v_street), y1 + .14), xyz(W(x0, v_street), 43.0 + 2.7 * (1 - (2 * t0 - 1) ** 2) + .14)], normal=xyz(-V, 0))
        c.face('physics', f, normal=xyz(-V, 0))
    c.face('physics', [xyz(W(u0, v_street), 42.9), xyz(W(u1, v_street), 42.9), xyz(W(u1, v_street), 46.0), xyz(W(u0, v_street), 46.0)], normal=xyz(-V, 0))
    crest = W((u0 + u1) / 2, v_street)
    clock_at = crest - V * .16
    m.disc('mx_clock', (clock_at[0], 44.85, clock_at[1]), .72, (-V[0], 0, -V[1]))
    m.box_outward('mx_trim', (crest[0], 45.72, crest[1]), (1.5, .5, .5))
    # Close the portal volume at its corners and under its curved brick crown.
    for a,b in [(W(u0,v_street),W(8.95,.54)),(W(u1,v_street),W(22.36,.54))]:
        d=b-a; n=np.array([d[1],-d[0]])
        q=[xyz(a,36.10),xyz(b,36.30),xyz(b,TOP+.1),xyz(a,43.0)]
        m.face('mx_stone',q,normal=xyz(n,0));m.face('mx_stone',q,normal=xyz(-n,0))
        c.face('physics',q,normal=xyz(n,0))
    q=[xyz(W(u,v),43.0) for u,v in [(u0,v_street),(u1,v_street),(22.36,.54),(8.95,.54)]]
    m.face('mx_roof',q,normal=(0,1,0));m.face('mx_conc',q,normal=(0,-1,0))
    c.face('physics',q,normal=(0,1,0));c.face('physics',q,normal=(0,-1,0))
    # The real north elevation has a continuous brick-and-glass bridge from
    # each portal pier to the pale bay. This return has depth and a cap.
    for u0_join,u1_join in [(7.45,11.06),(20.49,24.37)]:
        vj=-1.30
        je=Elev(W(u0_join,vj),W(u1_join,vj))
        lo=min(je.y0,je.y1)-.33
        for mesh,mat in [(m,'mx_brick'),(c,'physics')]:
            je.slab(mesh,mat,0,je.w,lo,TOP+.07,-.23,.11)
        je.quad(m,'mx_glass',.12,je.w-.12,38.68,41.95,.14)
        for x in np.linspace(.2,je.w-.2,5):
            je.slab(m,'mx_black',x-.025,x+.025,38.68,41.96,.15,.18)
        for y in (39.25,40.16,41.02):
            je.slab(m,'mx_black',.12,je.w-.12,y-.022,y+.022,.15,.18)
        je.slab(m,'mx_trim',0,je.w,TOP-.05,TOP+.15,-.25,.17)
    # The stone cap is sculpted into a simple crest, rather than a flat decal.
    for side in (-1,1):
        m.beam('mx_plaque',xyz(clock_at+U*.33*side,44.67),xyz(clock_at+U*.45*side,44.94),.10)
    m.beam('mx_plaque',xyz(clock_at,44.48),xyz(clock_at,45.22),.10)
    for u,stop in [(u0,9.12),(u1,22.28)]:
        y=ground(*W(stop,-1.23))-.35
        q=[xyz(W(stop,-1.23),y),xyz(W(u,-1.23),y),xyz(W(u,-1.23),TOP+.1),xyz(W(stop,-1.23),TOP+.1)]
        m.face('mx_stone',q,normal=xyz(-V,0));c.face('physics',q,normal=xyz(-V,0))
    # Curved stone side wings stepping down to the hall wall top.
    for sgn, xs in [(-1, (u0 - 3.4, u0)), (1, (u1, u1 + 3.4))]:
        for k in range(6):
            t0, t1 = k / 6, (k + 1) / 6
            x0 = xs[0] + (xs[1] - xs[0]) * t0; x1 = xs[0] + (xs[1] - xs[0]) * t1
            yy0 = TOP + (43.0 - TOP + 2.7) * (1 - t0) if sgn < 0 else TOP + (43.0 - TOP + 2.7) * t0
            yy1 = TOP + (43.0 - TOP + 2.7) * (1 - t1) if sgn < 0 else TOP + (43.0 - TOP + 2.7) * t1
            f = [xyz(W(x0, v_face), TOP - .1), xyz(W(x1, v_face), TOP - .1), xyz(W(x1, v_face), yy1), xyz(W(x0, v_face), yy0)]
            m.face('mx_stone', f, normal=xyz(-V, 0))
            c.face('physics', f, normal=xyz(-V, 0))
    # Street-level vestibule inside the portal tower (as built: the ground floor
    # opens on Alta and an internal flight rises to the market floor).
    pts = [W(9.3, -5.27), W(19.1, -5.27), W(19.1, -1.0), W(9.3, -1.0)]
    m.face('mx_floor', [xyz(p, 36.25) for p in pts], normal=(0, 1, 0))
    c.face('physics', [xyz(p, 36.25) for p in pts], normal=(0, 1, 0))
    # Internal stair along the east side, 36.25 up to the hall floor.
    stairs(m, c, 'mx_trim', W(17.2, -4.85), W(17.2, -1.60), 36.29, FLOOR, 1.6)
    q=[xyz(W(u,v),FLOOR) for u,v in [(16.4,-1.605),(18.0,-1.605),(18.0,.70),(16.4,.70)]]
    m.face('mx_floor',q,normal=(0,1,0)); c.face('physics',q,normal=(0,1,0))
    # Floor-edge fascia and guard rail across the rest of the vestibule opening.
    f = [xyz(W(9.3, -1.30), 36.25), xyz(W(16.4, -1.30), 36.25), xyz(W(16.4, -1.30), FLOOR), xyz(W(9.3, -1.30), FLOOR)]
    m.face('mx_conc', f, normal=xyz(-V, 0)); c.face('physics', f, normal=xyz(-V, 0))
    f2 = [xyz(W(18.0, -1.30), 36.25), xyz(W(19.1, -1.30), 36.25), xyz(W(19.1, -1.30), FLOOR), xyz(W(18.0, -1.30), FLOOR)]
    m.face('mx_conc', f2, normal=xyz(-V, 0)); c.face('physics', f2, normal=xyz(-V, 0))
    for x0, x1 in [(9.35, 16.35), (18.05, 19.05)]:
        pa, pb = W(x0, -1.34), W(x1, -1.34)
        m.beam('mx_black', xyz(pa, FLOOR), xyz(pb, FLOOR), .05)
        m.beam('mx_black', xyz(pa, FLOOR + .92), xyz(pb, FLOOR + .92), .05)
        c.face('physics', [xyz(pa, FLOOR), xyz(pb, FLOOR), xyz(pb, FLOOR + .95), xyz(pa, FLOOR + .95)], normal=xyz(-V, 0))
    # Stair guard on its open west side.
    pa, pb = W(16.32, -4.85), W(16.32, -1.35)
    c.face('physics', [xyz(pa, 36.29), xyz(pb, FLOOR), xyz(pb, FLOOR + .95), xyz(pa, 36.29 + .95)], normal=xyz(-U, 0))
    m.beam('mx_black', xyz(pa, 36.29 + .9), xyz(pb, FLOOR + .9), .05)
    # Inner face above the vestibule keeps the hall's north band continuous.
    g = [xyz(W(9.3, -1.24), 40.80), xyz(W(19.1, -1.24), 40.80), xyz(W(19.1, -1.24), TOP), xyz(W(9.3, -1.24), TOP)]
    m.face('mx_brick', g, normal=xyz(V, 0)); m.face('mx_brick', g, normal=xyz(-V, 0))
    c.face('physics', g, normal=xyz(V, 0))
    # Portal side walls closing part2 flanks.
    for uu, s in [(u0, -1), (u1, 1)]:
        pa, pb = W(uu, v_street), W(uu, -1.0)
        g2 = min(ground(*pa), ground(*pb))
        f = [xyz(pa, g2 - .5), xyz(pb, g2 - .5), xyz(pb, 43.0), xyz(pa, 43.0)]
        m.face('mx_brick', f, normal=xyz(U * s, 0))
        c.face('physics', f, normal=xyz(U * s, 0))


def floor_and_undercroft(m, c, shell):
    """Hall floor slab, visible soffit over the undercroft, and pillar grid."""
    m.polygon('mx_floor', shell, FLOOR, uvscale=.12)
    c.polygon('physics', shell, FLOOR)
    # The full underside closes the building volume while leaving the southern
    # lower level open between pillars and the market ceiling.
    for t in constrained_delaunay_triangles(shell).geoms:
        pts=[xyz(q,FLOOR-.30) for q in np.asarray(t.exterior.coords)[:3]]
        m.face('mx_conc',pts,normal=(0,-1,0))
        c.face('physics',pts,normal=(0,-1,0))
    # Pillar grid where the terrain drops away.
    for uu in np.arange(.6, 34.2, 7.85):
        for vv in np.arange(2.0, 59.0, 7.35):
            p = W(uu, vv)
            g = ground(*p)
            if g < 35.0 and shell.contains(Point(p)):
                top = FLOOR - .30
                m.box('mx_conc', (p[0], (g - .3 + top) / 2, p[1]), (.6, top - g + .3, .6))
                c.box('physics', (p[0], (g - .3 + top) / 2, p[1]), (.6, top - g + .3, .6))
                m.box('mx_conc', (p[0], top - .12, p[1]), (1.15, .25, 1.15))


def west_access(m, c):
    """Plaza-side doorways with steps and the rising access ramp."""
    # Form a contiguous diagonal ramp with clean end planes and no vanishing
    # collision at the kink: the final quad and landing share an exact edge.
    portal_west=-3.35
    profiles=[(-11.45,22.1),(-9.7,23.7),(-8.25,25.4),(-6.70,26.9),(-5.35,28.9)]
    spans=[]
    for i,(u,v) in enumerate(profiles):
        a,b=W(u,v+1.33),W(u,v-1.33)
        h=max(ground(*a),ground(*b),ground(*W(u,v)))+.07
        h=max(h,FLOOR-.24*(len(profiles)-i-1)) if i else h
        spans.append((a,b,min(FLOOR,h)))
    a,b,h=spans[-1]
    spans.append((W(portal_west,30.23),W(portal_west,27.57),FLOOR))
    for (a,b,y),(q,r,z) in zip(spans,spans[1:]):
        pts=[xyz(a,y),xyz(b,y),xyz(r,z),xyz(q,z)]
        m.face('mx_trim',pts,normal=(0,1,0))
        c.face('physics',pts,normal=(0,1,0))
        for p0,p1 in [(a,q),(b,r)]:
            m.beam('mx_black',xyz(p0,y+.75),xyz(p1,z+.75),.048)
            m.beam('mx_black',xyz(p0,y),xyz(p0,y+.75),.046)
    stairs(m,c,'mx_trim',W(-5.0,33.1),W(-5.0,30.23),ground(*W(-5.0,33.1))+.04,FLOOR,1.55)


def plaza(m, c):
    """Monumento a Mexico, branching lamps and benches on native terrain."""
    g0 = 36.97  # native pedestrian collider at monument centre, 36.988 m
    def hull(mat,low,high,y0,y1):
        def corners(t):
            w,l=t
            return [MON+U*u*w*.5+V*v*l*.5 for u,v in [(-1,-1),(1,-1),(1,1),(-1,1)]]
        lower,upper=corners(low),corners(high)
        for mesh,q in [(m,mat),(c,'physics')]:
            mesh.face(q,[xyz(p,y1) for p in upper],normal=(0,1,0))
            for i in range(4):
                j=(i+1)%4;n=lower[j]-lower[i]
                mesh.face(q,[xyz(lower[i],y0),xyz(lower[j],y0),xyz(upper[j],y1),xyz(upper[i],y1)],normal=(n[1],0,-n[0]))
    hull('mx_granite',(7.15,6.60),(7.15,6.60),g0-.35,g0+.17)
    hull('mx_granite',(7.02,6.43),(5.50,5.20),g0+.17,g0+.66)
    for i in range(4):
        w=5.50-.42*i;l=5.20-.41*i
        hull('mx_trim',(w,l),(w,l),g0+.66+i*.18,g0+.84+i*.18)
    hull('mx_granite',(3.65,3.2),(3.05,2.72),g0+1.38,g0+3.41)
    hull('mx_trim',(3.30,2.94),(3.30,2.94),g0+3.41,g0+3.62)
    top=g0+3.62
    # Bronze medallion and plaque on the face toward the centre of the plaza.
    at=MON-U*1.60
    m.disc('mx_plaque',xyz(at,g0+2.54),.27,xyz(-U,0),n=24)
    m.box_outward('mx_plaque',xyz(MON-U*1.70,g0+2.03),(.075,.24,.62))
    def spheroid(center, scales, mat='mx_bronze'):
        cp=np.asarray(center);sc=np.asarray(scales)
        def p(a,b):return cp+sc*np.array([math.cos(a)*math.sin(b),math.cos(b),math.sin(a)*math.sin(b)])
        for j in range(8):
            b,d=j*math.pi/8,(j+1)*math.pi/8
            for i in range(12):
                a,e=i*math.tau/12,(i+1)*math.tau/12
                q=[p(a,b),p(a,d),p(e,d),p(e,b)]
                nn=(np.mean(q,axis=0)-cp)/(sc*sc)
                # Explicit triangles retain both pole caps.
                m.face(mat,q[:3],normal=nn);m.face(mat,[q[0],q[2],q[3]],normal=nn)
    def cast(q):return np.array(xyz(MON+q[0]*U+q[2]*V,top+q[1]))
    def limb(a,b,w):
        pa,pb=cast(a),cast(b)
        m.beam('mx_bronze',pa,pb,w)
        spheroid(pb,(w*.54,w*.55,w*.54))
    for feet,hips,shoulder,hand,other in [
      (((-.7,.06,.55),(-.82,.15,-.42)),(-.62,.86,.19),(-.29,1.67,.08),(-.19,2.73,-.13),(-.92,2.28,.48)),
      (((.97,.07,.29),(.93,.22,-.54)),(.77,.53,.16),(.44,1.19,.16),(.13,2.66,.03),(.02,1.67,.55)),
      (((.18,.12,.89),(-.63,.02,1.04)),(.21,.54,.72),(.22,1.21,.63),(.02,2.14,.42),(.54,1.72,.87))]:
        for f in feet:
            knee=tuple(np.array(f)*.56+np.array(hips)*.44+np.array([-.25,.08,0]))
            limb(f,knee,.19);limb(knee,hips,.22)
        limb(hips,shoulder,.36)
        spheroid(cast((shoulder[0],shoulder[1]+.24,shoulder[2])),(.13,.19,.14))
        for h in (hand,other):
            elbow=tuple((np.array(h)+np.array(shoulder))*.5+np.array([.06,-.13,.09]))
            limb(shoulder,elbow,.13);limb(elbow,h,.105)
    spheroid(cast((0,2.79,.02)),(.22,.44,.25))
    spheroid(cast((-.17,3.09,-.10)),(.16,.18,.15))
    limb((-.23,3.08,-.15),(-.39,3.07,-.16),.12)
    for k in (-1,1):
        q0=cast((0,2.89,0));q1=cast((.10,3.37,.68*k));q2=cast((.12,4.07,1.13*k))
        q3=cast((.50,3.79,.98*k));q4=cast((.42,3.20,.49*k))
        for i,j in [(q1,q2),(q2,q3),(q3,q4),(q4,q1)]:
            for n in [(0,1,0),(0,-1,0)]:m.face('mx_bronze',[q0,i,j],normal=n)
        for t in np.linspace(.13,.91,9):
            tip=q2+t*(q4-q2)
            m.beam('mx_bronze',q0+t*.5*(q1-q0),tip,.062)
    # Black branching lamps (three-arm farolas) around the plaza.
    for pos,gy in [((-1987.0,420.5),36.29),((-2011.5,449.0),37.26),((-1989.5,452.5),37.23)]:
        m.cylinder('mx_black', (pos[0], gy, pos[1]), .12, 4.1, n=8)
        c.cylinder('physics', (pos[0], gy, pos[1]), .14, 4.1, n=8)
        m.cylinder('mx_black', (pos[0], gy + 4.1, pos[1]), .07, .8, n=8)
        for a in (math.radians(90), math.radians(210), math.radians(330)):
            d = np.array([math.cos(a), math.sin(a)])
            m.beam('mx_black', (pos[0], gy + 4.35, pos[1]),
                   (pos[0] + d[0] * .85, gy + 4.75, pos[1] + d[1] * .85), .05)
            m.lathe('mx_black', (pos[0] + d[0] * .95, gy + 4.42, pos[1] + d[1] * .95),
                    .26, .42, [(0, .6), (.5, 1), (1, .35)], n=8)
            m.disc('mx_glass', (pos[0] + d[0] * .95, gy + 4.55, pos[1] + d[1] * .95), .13, (0, -1, 0), n=8)
    # Blue slat benches facing the market.
    for pos,yaw,gy in [((-1992.5,441.5),.2,37.10),((-1995.0,426.5),-.35,36.65),((-2007.5,441.8),.5,37.21)]:
        seat = np.array([math.cos(yaw), math.sin(yaw)])
        nrm = np.array([-seat[1], seat[0]])
        for k in range(3):
            p0=pos+nrm*(-.21+k*.21)
            m.box('mx_blue',(p0[0],gy+.46,p0[1]),(1.92,.07,.19),-yaw)
        for k in range(3):
            p0=pos+nrm*.28
            m.box('mx_blue',(p0[0],gy+.59+k*.115,p0[1]),(1.92,.095,.06),-yaw)
        for s in (-1,1):
            p0=pos+seat*s*.72
            m.box('mx_black',(p0[0],gy+.20,p0[1]),(.09,.47,.48),-yaw)
        c.box('physics',(pos[0],gy+.29,pos[1]),(1.92,.58,.62),-yaw)


def road_geometry():
    """Native carriageway triangles around the site in both chunks."""
    rows = []
    for cid in ('c_25_10', 'c_25_11'):
        o = center(cid)
        for name, head in [('roads', (b'GTAR', 3, 4)), ('pedestrian', (b'GTAP', 2, 1))]:
            raw = (WORLD / cid / (name + '_mesh.bin')).read_bytes()
            assert struct.unpack_from('<4sII', raw) == head
            off = 12
            for g in range(head[2]):
                n, k = struct.unpack_from('<II', raw, off); off += 8
                v = np.frombuffer(raw, '<f4', 3*n, off).reshape(-1,3) + (o[0],0,o[1])
                ix = np.frombuffer(raw, '<i4', k, off+40*n).reshape(-1,3)
                off += 40*n + 4*k
                for t in v[ix]:
                    if t[:,0].max() > -2090 and t[:,0].min() < -1860 and t[:,2].max() > 390 and t[:,2].min() < 530:
                        q = Polygon(t[:,[0,2]])
                        if q.area > 1e-7:
                            rows.append((5 if name == 'pedestrian' else g, q, np.linalg.solve(np.c_[t[:,[0,2]],np.ones(3)],t[:,1])))
            assert off == len(raw)
    return rows


def check(models):
    rows=road_geometry(); tree=STRtree([r[1] for r in rows])
    for label,md in zip(('edificio','colision','plaza','plaza_colision'),models):
        margin=np.inf; overlaps=[]; marked=0; walk_overlap=0
        for v in md.b.values():
            for t in np.asarray(v)[:,:3].reshape(-1,3,3):
                xz=t[:,[0,2]]; p=Polygon(xz)
                q=p if p.area>1e-8 else LineString(xz)
                for i in tree.query(q.buffer(.15),predicate='intersects'):
                    g,native,plane=rows[i]
                    dist=q.distance(native)
                    if g==5:
                        walk_overlap+=dist<1e-7
                        continue
                    if g==2:
                        continue
                    if dist>1e-7:
                        if g<2 and t[:,1].min()<36.6: margin=min(margin,dist)
                        continue
                    xy=get_coordinates(q.intersection(native))
                    if not len(xy): continue
                    yy=np.c_[xy,np.ones(len(xy))]
                    h=(yy@np.linalg.solve(np.c_[xz,np.ones(3)],t[:,1])) if p.area>1e-8 else t[:,1].min()
                    separation=float(np.min(h-yy@plane))
                    if g==3: marked+=1
                    else: overlaps.append((separation,np.round(t,2).tolist()))
        print(label, 'native sidewalks intersecting elements:',walk_overlap, 'native markings intersecting:',marked,
              'carriageway near-edge distance:',round(margin,3), 'min overhead:',round(min((d for d,_ in overlaps),default=np.inf),3))
        assert marked==0 and all(d>4.0 for d,_ in overlaps), sorted(overlaps)[:4]


def trim(b):
    keep = union_all([Polygon(pt['outer_ring_local']).buffer(.012) for pt in b['parts']])
    path = HOME / 'buildings_mesh.bin'
    raw = path.read_bytes(); off = 12; out = bytearray(raw[:12]); report = {}
    expected = {6: 972, 9: 972, 11: 480}
    assert struct.unpack_from('<4sII', raw) == (b'GTAB', 2, 12)
    for g in range(12):
        n, k = struct.unpack_from('<II', raw, off); off += 8
        v = np.frombuffer(raw, '<f4', 3 * n, off).reshape(-1, 3)
        ix = np.frombuffer(raw, '<i4', k, off + 24 * n).reshape(-1, 3)
        cuts = intersects_xy(keep, v[:, 0], v[:, 2])[ix].all(axis=1)
        left = ix[~cuts]
        if cuts.any():
            report[g] = int(cuts.sum())
        out += struct.pack('<II', n, left.size) + raw[off:off + 24 * n] + left.tobytes()
        off += 24 * n + 4 * k
    assert off == len(raw)
    assert report in ({}, expected), report
    if report:
        path.write_bytes(out)
    print('Native Mercado de Mexico GTAB removed:', report)


def open_plaza_attachment():
    """Open only the native plaza-platform east wall segment at the building ramp."""
    chunk = WORLD / 'c_25_11'
    cut = Polygon([W(-8.18,22.95),W(-7.75,22.95),W(-7.75,28.35),W(-8.18,28.35)])
    cut = Polygon(np.asarray(cut.exterior.coords)-center(chunk.name))
    path=chunk/'buildings_mesh.bin'
    raw=path.read_bytes(); off=12; out=bytearray(raw[:12]); report={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for g in range(12):
        n,k=struct.unpack_from('<II',raw,off);off+=8
        v=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3)
        ix=np.frombuffer(raw,'<i4',k,off+24*n).reshape(-1,3)
        rm=intersects_xy(cut,v[:,0],v[:,2])[ix].all(axis=1) if g in (3,9) else np.zeros(len(ix),dtype=bool)
        if rm.any():report[g]=int(rm.sum())
        left=ix[~rm]
        out+=struct.pack('<II',n,left.size)+raw[off:off+24*n]+left.tobytes(); off+=24*n+4*k
    assert off==len(raw) and report in ({},{3:4,9:4}),report
    if report:path.write_bytes(out)
    print('Native wall/foundation opened under ramp:',report)


def register():
    def save(p, d, n=2):
        p.write_text(json.dumps(d, ensure_ascii=False, indent=n) + '\n')
    p = ROOT / 'assets/mapa/zonas' / ZONE
    p.mkdir(parents=True, exist_ok=True)
    save(p / 'zona.json', dict(id=ZONE, nombre='Mercado y Plaza de Mexico', activa=True, version=1))
    save(p / 'objetos.json', {'items': [
        dict(id='mercado_mexico_edificio', asset_id='mercado_mexico_edificio', pos_xz=O.tolist(),
             snap_to_ground=False, is_building=True,
             collision_asset_id='mercado_mexico_colision', collision_layer=4),
        dict(id='mercado_mexico_plaza', asset_id='mercado_mexico_plaza', pos_xz=MON.tolist(),
             snap_to_ground=False, is_building=True,
             collision_asset_id='mercado_mexico_plaza_colision', collision_layer=4),
    ]})
    q = ROOT / 'assets/mapa/indice_zonas.json'
    d = json.loads(q.read_bytes())
    if ZONE not in d['zonas']:
        d['zonas'].append(ZONE)
        save(q, d)
    q = ROOT / 'assets/biblioteca/catalogo/indice.json'
    d = json.loads(q.read_bytes())
    for k in ('mercado_mexico_edificio', 'mercado_mexico_colision',
              'mercado_mexico_plaza', 'mercado_mexico_plaza_colision'):
        d['recursos']['modelos'][k] = f'{ASSETS}/{k}.glb'
    save(q, d, 1)


def main():
    b, shapes = native_parcel()
    shell = union_all([shapes[0], shapes[2]])
    m, c = Mesh(), Mesh()
    hall_shell(m, c, shell)
    bays(m)
    roof(m, c, shell)
    portal(m, c)
    floor_and_undercroft(m, c, shell)
    west_access(m, c)
    pm, pc = Mesh(), Mesh()
    plaza(pm, pc)
    check((m, c, pm, pc))
    for mesh, org in ((m, O), (c, O), (pm, MON), (pc, MON)):
        for mat, vs in mesh.b.items():
            mesh.b[mat] = [(x - org[0], y, z - org[1], nx, ny, nz, u, v) for x, y, z, nx, ny, nz, u, v in vs]
    p = ROOT / ASSETS
    p.mkdir(parents=True, exist_ok=True)
    tex = textures()
    glb(p / 'mercado_mexico_edificio.glb', m, tex, 'Mercado de Mexico, Santander')
    glb(p / 'mercado_mexico_colision.glb', c, {}, 'Mercado de Mexico, colision')
    glb(p / 'mercado_mexico_plaza.glb', pm, tex, 'Plaza de Mexico, monumento y mobiliario')
    glb(p / 'mercado_mexico_plaza_colision.glb', pc, {}, 'Plaza de Mexico, colision')
    trim(b)
    open_plaza_attachment()
    register()


if __name__ == '__main__':
    main()
