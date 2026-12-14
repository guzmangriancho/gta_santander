"""Recreate the Monumento a las víctimas del Cabo Machichaco facing the Estación Marítima."""
from __future__ import annotations

import argparse
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT

BASE = '83a1e51c9b02dcfc133a6ec46436fbef498f19e8'
ASSET = 'machichaco'
ZONE = 'centro/' + ASSET
P = 'mc_'
MATS.update({P+k:(v,r,m,P+t if t else None) for k,v,r,m,t in (
    ('stone','c7c0ad',.94,0,'granite'), ('step','b3ac99',.95,0,'granite'),
    ('crest','cfc8b4',.93,0,'flute'), ('apron','c2bbab',.95,0,'paver'),
    ('bronze','333a33',.52,.42,None), ('plaque','d6cfbd',.9,0,'date'),
)})

ORIGIN = np.array((-473.0, 254.9))
YAW = 57.3          # front (local +z) faces the southwest approach
Y0 = 4.31           # apron top: probed plaza level 4.26 at origin + 0.05


def textures():
    rng = np.random.default_rng(1893); out = {}
    g = np.clip(np.array((216,210,194)) + rng.normal(0, 5, (256,256,1)), 0, 255).astype('uint8')
    im = Image.fromarray(g); d = ImageDraw.Draw(im)
    for y in range(0, 256, 42): d.line((0, y, 255, y), fill=(168,162,148))
    out[P+'granite'] = im
    f = np.clip(np.array((225,219,203)) + rng.normal(0, 3, (256,256,1)), 0, 255).astype('uint8')
    im = Image.fromarray(f); d = ImageDraw.Draw(im)
    for x in range(0, 256, 12):
        d.line((x, 0, x, 255), fill=(172,166,151), width=3)
        d.line((x+4, 0, x+4, 255), fill=(240,234,219), width=2)
    out[P+'flute'] = im
    pv = np.clip(np.array((210,204,190)) + rng.normal(0, 4, (256,256,1)), 0, 255).astype('uint8')
    im = Image.fromarray(pv); d = ImageDraw.Draw(im)
    for x in range(0, 256, 64): d.line((x, 0, x, 255), fill=(165,159,146), width=2)
    for y in range(0, 256, 64): d.line((0, y, 255, y), fill=(165,159,146), width=2)
    out[P+'paver'] = im
    pl = Image.new('RGB', (512, 128), (214, 207, 189)); d = ImageDraw.Draw(pl)
    try: font = ImageFont.truetype('DejaVuSans-Bold.ttf', 58)
    except OSError: font = ImageFont.load_default()
    d.text((256, 64), '3 · NOV · 1893', anchor='mm', font=font, fill=(74, 70, 63))
    out[P+'date'] = pl
    return out


def ring(m, c, r0: float, r1: float, y0: float, y1: float, n: int = 28):
    for i in range(n):
        a, b = 2*math.pi*i/n, 2*math.pi*(i+1)/n
        mid = (a+b)/2
        nout = (math.cos(mid), 0, math.sin(mid))
        q = [(r*math.cos(t), r*math.sin(t)) for r in (r0, r1) for t in (a, b)]
        m.face(P+'step', [(q[1][0], y1, q[1][1]), (q[3][0], y1, q[3][1]), (q[2][0], y0, q[2][1]), (q[0][0], y0, q[0][1])], normal=nout)
        m.face(P+'step', [(q[0][0], y1, q[0][1]), (q[1][0], y1, q[1][1]), (q[3][0], y1, q[3][1]), (q[2][0], y1, q[2][1])], normal=(0, 1, 0))
        c.face('physics', [(q[1][0], y1, q[1][1]), (q[3][0], y1, q[3][1]), (q[2][0], y0, q[2][1]), (q[0][0], y0, q[0][1])], normal=nout)
        c.face('physics', [(q[0][0], y1, q[0][1]), (q[1][0], y1, q[1][1]), (q[3][0], y1, q[3][1]), (q[2][0], y1, q[2][1])], normal=(0, 1, 0))


def model():
    m, c = Mesh(), Mesh()
    # Apron circle and short southwest approach, slabbed down into the native surface.
    m.cylinder(P+'apron', (0, Y0-0.46, 0), 4.15, 0.46, 32)
    c.cylinder('physics', (0, Y0-0.46, 0), 4.15, 0.46, 16)
    m.box_outward(P+'apron', (0, Y0-0.23, 8.0), (2.7, 0.46, 9.2))
    c.box_outward('physics', (0, Y0-0.23, 8.0), (2.7, 0.46, 9.2))
    # Three shallow concentric steps up to the pedestal.
    for r0, r1, h0, h1 in ((4.30, 3.55, .00, .16), (3.55, 2.85, .16, .32), (2.85, 2.20, .32, .48)):
        ring(m, c, r0, r1, Y0+h0, Y0+h1)
    # Pedestal with moulded cap; the date plaque sits on the front upper band.
    m.box_outward(P+'stone', (0, Y0+0.48+1.95, 0), (3.24, 3.90, 3.24))
    c.box_outward('physics', (0, Y0+0.48+1.95, 0), (3.24, 3.90, 3.24))
    m.box_outward(P+'stone', (0, Y0+4.59, 0), (3.55, .42, 3.55))
    m.face(P+'plaque', [(-1.24, Y0+3.55, 1.631), (1.24, Y0+3.55, 1.631), (1.18, Y0+4.15, 1.631), (-1.18, Y0+4.15, 1.631)],
           [(0, 1), (1, 1), (1, 0), (0, 0)], normal=(0, 0, 1))
    # Stepped art-deco crest over the cap, plain at the back.
    tiers = [(4.65, 4.80, 5.53), (3.85, 5.53, 6.26), (3.05, 6.26, 6.99), (2.30, 6.99, 7.72), (1.60, 7.72, 8.45), (.95, 8.45, 9.18)]
    for w, h0, h1 in tiers:
        m.box_outward(P+'crest', (0, Y0+(h0+h1)/2, -.18), (w, h1-h0, .62))
    c.box_outward('physics', (0, Y0+6.99, -.18), (4.7, 4.4, .66))
    # Bronze memorial group at the pedestal front: abstracted dark figures.
    for x, h, r in ((-0.62, 1.75, .34), (0.0, 2.30, .40), (0.60, 1.55, .30)):
        m.lathe(P+'bronze', (x, Y0+.53, 2.02), r, h, [(0, .55), (.18, 1.), (.62, .82), (.86, .5), (1., .12)], 10)
        m.beam(P+'bronze', (x, Y0+.53+h*.72, 2.02), (x+(.28 if x <= 0 else -.28), Y0+.53+h*.55, 2.18), .13)
    c.box_outward('physics', (0, Y0+2.3, 2.04), (1.75, 2.6, .72))
    return m, c


def main(base):
    m, c = model()
    dest = ROOT/'assets/biblioteca/local'/ZONE/'modelos'; dest.mkdir(parents=True, exist_ok=True)
    cp = ROOT/'assets/biblioteca/catalogo/indice.json'; cat = json.loads(cp.read_text())
    for key, mesh, images in ((ASSET, m, textures()), (ASSET+'_col', c, {})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        glb(dest/(key+'.glb'), mesh, images, key)
        cat['recursos']['modelos'][key] = str((dest/(key+'.glb')).relative_to(ROOT))
    save(cp, cat, 1)
    p = ROOT/'assets/mapa/indice_zonas.json'; index = json.loads(p.read_text())
    if ZONE not in index['zonas']: index['zonas'].append(ZONE); save(p, index)
    zone = ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True, exist_ok=True)
    save(zone/'zona.json', dict(id=ZONE, nombre='Monumento a las víctimas del Cabo Machichaco', activa=True, version=1))
    save(zone/'objetos.json', dict(items=[dict(id=ASSET, asset_id=ASSET, pos_xz=ORIGIN.tolist(), rot_deg=-YAW,
        snap_to_ground=False, collision_asset_id=ASSET+'_col', collision_layer=4)]))
    print('machichaco zone at', ORIGIN.tolist(), 'yaw', -YAW, 'apron top', Y0)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__); p.add_argument('--base', default=BASE); main(p.parse_args().base)
