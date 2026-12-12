"""Plaza de Pombo: quiosco de música, casetas del parking y mobiliario.

Run from any path: PYTHONPATH=/tmp/cangeo python pipeline/landmarks/pombo.py
Replaces Catastro 5227302VP3152E (chunk c_29_11), the octagonal kiosk parcel,
with a landmark GLB. Also builds the two glazed parking access pavilions.
Design per PNOA overhead and Street View Aug 2025: octagonal blue cast-iron
music kiosk on a stone plinth, two-tier dark pagoda roof with finial.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import constrained_delaunay_triangles, intersects_xy
from shapely.geometry import Polygon
from PIL import Image, ImageDraw

from mortera_iglesia import Mesh, MATS, glb

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_29_11'
ASSETS = ROOT / 'assets/biblioteca/local/centro/pombo/modelos'
REF = '5227302VP3152E'
# Catastro octagon (world XZ) around the kiosk.
RING = np.array([[-83.56,-52.73],[-84.03,-56.33],[-81.82,-59.2],[-78.23,-59.67],
                 [-75.36,-57.46],[-74.89,-53.86],[-77.1,-50.98],[-80.69,-50.52]])
CENTER = RING.mean(axis=0)
BASE_Y = 5.32
MATS.update({
    'p_stone': ('cdc4b2', .92, 0., None),
    'p_blue': ('2e4a63', .72, .25, None),
    'p_roof': ('3d4348', .8, .18, None),
    'p_glass': ('9fb9bd', .25, .05, None),
    'p_frame': ('37413f', .6, .3, None),
    'p_deck': ('ffffff', .96, 0., 'pombo_grid'),
    'p_floor': ('b6ac99', .93, 0., None),
})


def scaled(factor, y):
    return [(CENTER[0]+(x-CENTER[0])*factor, y, CENTER[1]+(z-CENTER[1])*factor) for x, z in RING]


def outward(p, q):
    edge = np.subtract(q, p)
    nrm = np.array([edge[2], 0., -edge[0]])
    mid = np.array([(p[0]+q[0])/2, 0., (p[2]+q[2])/2])
    if np.dot(nrm, mid - np.array([CENTER[0], 0., CENTER[1]])) < 0:
        nrm = -nrm
    return nrm/np.linalg.norm(nrm)


def build_quiosco():
    a, c = Mesh(), Mesh()
    n = 8
    base = [(x, BASE_Y-.30, z) for x, z in RING]
    top = [(x, BASE_Y+1.02, z) for x, z in RING]
    for i in range(n):
        p, q = base[i], base[(i+1) % n]
        u, v = top[i], top[(i+1) % n]
        nrm = outward(p, q)
        a.face('p_stone', [p, q, v, u], normal=nrm)
        c.face('physics', [p, q, v, u], normal=nrm)
    a.polygon('p_floor', Polygon(RING), BASE_Y+1.02)
    c.polygon('physics', Polygon(RING), BASE_Y+1.02)
    # Wide five-tread stair on the southeast edge. Continuous ramp for the player.
    left, right = np.array(top[3]), np.array(top[4]); mid=(left+right)/2
    left, right = mid+(left-mid)*.7, mid+(right-mid)*.7
    d = outward(left, right)
    reach = 2.5
    foot = float(deck_y(*(mid + d*reach)[[0,2]]))+.01
    def at(v, k, y):
        return (v[0]+d[0]*k, y, v[2]+d[2]*k)
    c.face('physics', [at(left,0,6.34),at(right,0,6.34),at(right,reach,foot),at(left,reach,foot)], normal=(0,1,0))
    for i in range(5):
        x0,x1=i*reach/5,(i+1)*reach/5
        y0,y1=6.34-i*(6.34-foot)/5,6.34-(i+1)*(6.34-foot)/5
        a.face('p_stone',[at(left,x0,y1),at(right,x0,y1),at(right,x1,y1),at(left,x1,y1)],normal=(0,1,0))
        a.face('p_stone',[at(left,x0,y0),at(right,x0,y0),at(right,x0,y1),at(left,x0,y1)],normal=d)
        for v,normal in ((left,-np.cross((0,1,0),d)),(right,np.cross((0,1,0),d))):
            a.face('p_stone',[at(v,x0,y1),at(v,x1,y1),at(v,x1,foot-.1),at(v,x0,foot-.1)],normal=normal)
    # Blue cast-iron columns at the vertices; railing on alternate flats.
    col_top = BASE_Y+1.02+2.55
    for i in range(n):
        vx, vz = RING[i]
        a.cylinder('p_blue', (vx, BASE_Y+1.02, vz), .075, 2.55, 8)
        c.cylinder('physics', (vx, BASE_Y+1.02, vz), .085, 2.55, 8)
        if i % 2 == 1:  # open every other flat so the kiosk can be entered
            continue
        ux, uz = RING[(i+1) % n]
        A = np.array([vx, 0., vz])*.88 + np.array([CENTER[0], 0., CENTER[1]])*.12
        B = np.array([ux, 0., uz])*.88 + np.array([CENTER[0], 0., CENTER[1]])*.12
        for ya, w in ((BASE_Y+1.96, .075), (BASE_Y+1.10, .06)):
            a.beam('p_blue', (A[0], ya, A[2]), (B[0], ya, B[2]), w)
        for t in np.linspace(.06, .94, 7):
            x = A[0]*(1-t)+B[0]*t; z = A[2]*(1-t)+B[2]*t
            a.beam('p_blue', (x, BASE_Y+1.13, z), (x, BASE_Y+1.92, z), .032)
        c.beam('physics', (A[0], BASE_Y+1.5, A[2]), (B[0], BASE_Y+1.5, B[2]), .3, 1.0)
    # Decorative open arches between column heads.
    for i in range(n):
        j = (i+1) % n
        A = np.array([RING[i][0], col_top-.02, RING[i][1]])
        B = np.array([RING[j][0], col_top-.02, RING[j][1]])
        mid2 = (A+B)/2; mid2[1] += .42
        prev = A
        for t in np.linspace(.08, 1., 10):
            p = (1-t)**2*A + 2*(1-t)*t*mid2 + t*t*B
            a.beam('p_blue', prev, p, .07)
            prev = p
    # Two-tier pagoda roof with eaves and finial.
    eave = scaled(1.22, col_top+.18)
    shoulder = scaled(.46, col_top+1.30)
    hi0 = scaled(.40, col_top+1.55)
    soffit = scaled(1.22, col_top+.16)
    apex = (CENTER[0], col_top+2.55, CENTER[1])
    for i in range(n):
        j = (i+1) % n
        a.face('p_roof', [eave[i], eave[j], shoulder[j], shoulder[i]], normal=(0, 1, 0))
        a.face('p_roof', [eave[i],eave[j],soffit[j],soffit[i]],normal=outward(eave[i],eave[j]))
        c.face('physics', [scaled(1.10, col_top+.30)[i], scaled(1.10, col_top+.30)[j], shoulder[j], shoulder[i]], normal=(0, 1, 0))
        a.face('p_roof', [hi0[i], hi0[j], apex], normal=(0, 1, 0))
        a.face('p_roof', [shoulder[i],shoulder[j],hi0[j],hi0[i]], normal=outward(shoulder[i],shoulder[j]))
        a.face('p_roof',[soffit[i],soffit[j],(CENTER[0],col_top+.17,CENTER[1])],normal=(0,-1,0))
        a.beam('p_roof', eave[i], shoulder[i], .06)
    a.cylinder('p_blue', (CENTER[0], col_top+2.5, CENTER[1]), .10, .8, 8)
    a.lathe('p_roof', (CENTER[0], col_top+3.2, CENTER[1]), .16, .5, [(0, 1), (.6, .6), (1, .12)], 8)
    return a, c


def build_caseta(center, rot_deg, sx=6.2, sz=3.0, h=2.9):
    a, c = Mesh(), Mesh()
    co, si = math.cos(math.radians(rot_deg)), math.sin(math.radians(rot_deg))
    cx, cz = center
    def pt(x, y, z):
        return (cx+co*x+si*z, y, cz-si*x+co*z)
    y0 = deck_y(cx,cz)-.27
    for m, mat in ((a, 'p_glass'), (c, 'physics')):
        for (x0, z0, x1, z1) in ((-sx/2,-sz/2,sx/2,-sz/2), (sx/2,-sz/2,sx/2,sz/2), (sx/2,sz/2,-sx/2,sz/2), (-sx/2,sz/2,-sx/2,-sz/2)):
            a0,a1,b1,b0=pt(x0,y0,z0),pt(x1,y0,z1),pt(x1,y0+h,z1),pt(x0,y0+h,z0)
            n=((a0[0]+a1[0])/2-cx,0,(a0[2]+a1[2])/2-cz)
            m.face(mat,[a0,a1,b1,b0],normal=n)
        m.face(mat, [pt(-sx/2-.15,y0+h,-sz/2-.15), pt(sx/2+.15,y0+h,-sz/2-.15),
                     pt(sx/2+.15,y0+h,sz/2+.15), pt(-sx/2-.15,y0+h,sz/2+.15)], normal=(0, 1, 0))
    for x in (-sx/2, 0., sx/2):
        for z in (-sz/2, sz/2):
            a.beam('p_frame', pt(x, y0, z), pt(x, y0+h, z), .07)
    return a, c


def trim_native():
    data = json.loads((CHUNK/'buildings_and_pois.json').read_text())
    zones = [Polygon(part['outer_ring_local']).buffer(.06)
             for building in data['buildings'] if building['ref_catastro'] in (REF, '5227301VP3152E')
             for part in building['parts']]
    file = CHUNK/'buildings_mesh.bin'; raw = file.read_bytes()
    magic, ver, count = struct.unpack_from('<4sII', raw)
    assert (magic, ver, count) == (b'GTAB', 2, 12)
    cursor = 12; out = bytearray(raw[:cursor]); n = 0
    for _ in range(count):
        nv, ni = struct.unpack_from('<II', raw, cursor); cursor += 8
        v = np.frombuffer(raw, '<f4', nv*3, cursor).reshape(-1, 3)
        vertices = raw[cursor:cursor+24*nv]; cursor += 24*nv
        indices = np.frombuffer(raw, '<i4', ni, cursor).reshape(-1, 3); cursor += 4*ni
        remove = np.logical_or.reduce([intersects_xy(zone, v[:, 0], v[:, 2])[indices].all(axis=1) for zone in zones])
        keep = indices[~remove]; n += int(remove.sum())
        out += struct.pack('<II', nv, keep.size)+vertices+keep.tobytes()
    if cursor != len(raw) or n != 84:
        raise ValueError(f'Expected untrimmed Pombo kiosk parcel, found {n} triangles; no mesh written')
    print(f'Trimmed {n} original kiosk and parking pavilion triangles')
    file.write_bytes(out)


# Same terrain diagonal and .235 m pedestrian surface bias as the baked world.
# The 2.5 cm cap keeps the original disconnected walk strips below the new slab.
_HEIGHTS = {}
def deck_y(x, z):
    cy, cz = (11,190) if z >= -60 else (12,-310)
    if cy not in _HEIGHTS:
        path = CHUNK.parent/f'c_29_{cy}'/'terrain_heightmap.bin'
        _HEIGHTS[cy] = np.fromfile(path, '<f4').reshape(101,101)
    h = _HEIGHTS[cy]
    u,v = np.clip([(x+192)/5,(z-cz+250)/5],0,99.999999)
    i,j = int(u),int(v); u-=i; v-=j
    a,b,c,d = h[j,i],h[j,i+1],h[j+1,i],h[j+1,i+1]
    # Grade directly into the north sidewalk in the Cañadío passage.
    bias = .285
    if -60 < x < -51 and z < -76:
        blend = min(1., max(0., (z+85)/9))
        edge = min(1., (x+60)/1.25, (-51-x)/1.25)
        bias -= .295*(1-blend)*edge
    return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))+bias


def build_deck():
    data = json.loads((CHUNK/'pedestrian_zones.json').read_text())
    ring = next(a['outer_ring_local'] for a in data['areas'] if a['osm_id']=='5182292')
    area = Polygon(np.array(ring)+data['chunk_center_world_xz'])
    # Leave the real parking ramps outside the new walking surface.
    area = area.intersection(Polygon([(-147,-28),(-149,-68),(-12,-86),(-8,-44)]))
    area = area.union(Polygon([(-59.4,-85.2),(-52.0,-86.1),(-51.5,-77.0),(-60,-76.0)]))
    tex = Image.new('RGB',(128,128),(108,103,97)); draw = ImageDraw.Draw(tex)
    draw.rectangle((0,0,127,127),outline=(145,138,126),width=3)
    draw.line((64,4,64,123),fill=(103,102,100),width=1)
    draw.line((4,64,123,64),fill=(103,102,100),width=1)
    a, c = Mesh(), Mesh()
    theta = math.radians(-7.1); co,si = math.cos(theta),math.sin(theta)
    # Clip to terrain cells including the c_29_11/12 line at z=-60.
    for x in range(-152,-6,5):
        for z in range(-90,-24,5):
            for cell in (Polygon([(x,z),(x+5,z),(x+5,z+5)]),Polygon([(x,z),(x+5,z+5),(x,z+5)])):
                part = area.intersection(cell)
                if part.is_empty:
                    continue
                for t in constrained_delaunay_triangles(part).geoms:
                    v = [(x,deck_y(x,z),z) for x,z in list(t.exterior.coords)[:3]]
                    uv = [((co*(x+80)+si*(z+55))/2.05,(-si*(x+80)+co*(z+55))/2.05) for x,y,z in v]
                    a.face('p_deck',v,uv,normal=(0,1,0))
                    c.face('physics',v,normal=(0,1,0))
    return a,c,tex


def zone():
    def write(path, payload, indent=1):
        path.write_text(json.dumps(payload, ensure_ascii=False, indent=indent)+'\n')
    z = ROOT/'assets/mapa/zonas/centro/pombo'; z.mkdir(parents=True, exist_ok=True)
    write(z/'zona.json', {'id': 'centro/pombo', 'nombre': 'Plaza de Pombo', 'activa': True, 'version': 1}, 2)
    items = [{'id': 'pombo_quiosco', 'asset_id': 'pombo_quiosco', 'pos_xz': CENTER.tolist(),
              'snap_to_ground': False, 'is_building': True, 'collision_asset_id': 'pombo_quiosco_colision', 'collision_layer': 4}]
    for i, (x, zz) in enumerate([(-142.2, -59.9), (-45.9, -72.1)]):
        items.append({'id': f'pombo_caseta_{i+1}', 'asset_id': f'pombo_caseta_{i+1}', 'pos_xz': [x, zz],
                      'snap_to_ground': False, 'is_building': True, 'collision_asset_id': f'pombo_caseta_{i+1}_colision', 'collision_layer': 4})
    # PNOA 900x900 north-up controls, matched to PomboCapture's 180m square.
    # Canopy centers are approximate where crowns conceal the trunks. The two
    # south groups are separated by the visible passage at the eastern gap.
    crown_groups = (
        ((145,305),(179,297),(213,287),(252,286),(280,289),(173,347),(267,334),(368,281),(544,280)),
        ((144,459),(209,464),(248,463),(294,480)),
        ((358,478),(398,472),(439,466),(479,458),(519,452),(559,445),(594,439)),
        ((643,440),(677,437),(709,430),(744,422),(782,415)),
        ((741,320),(784,331),(807,366),(779,388)),
    )
    for n, group in enumerate(crown_groups):
        for i, (px, py) in enumerate(group):
            x, zz = -172. + px/5., -130. + py/5.
            items.append({'id': f'pombo_arbol_{n+1}_{i+1:02d}', 'asset_id': 'arbol_pereda', 'pos_xz': [x, zz],
                          'rot_deg': (i*53+n*23) % 360, 'scale': 1.48 if n in (2,3) else 1.75,
                          'snap_to_ground': True})
    for i, x in enumerate((-128, -110, -92, -74, -56, -38)):
        items.append({'id': f'pombo_banco_s_{i+1}', 'asset_id': 'banco_azul_moderno', 'pos_xz': [x, -41.5],
                      'rot_deg': 183, 'snap_to_ground': True})
    for i, (x, zz, r) in enumerate([(-98,-66,95), (-60,-66,85), (-98,-48,275), (-60,-48,265)]):
        items.append({'id': f'pombo_banco_p_{i+1}', 'asset_id': 'banco_azul_moderno', 'pos_xz': [x, zz],
                      'rot_deg': r, 'snap_to_ground': True})
    for i, (x, zz) in enumerate([(-112,-44), (-46,-44), (-112,-70), (-46,-70), (-79,-36.5), (-18,-57)]):
        items.append({'id': f'pombo_farola_{i+1}', 'asset_id': 'farola_globos_pareja', 'pos_xz': [x, zz],
                      'rot_deg': (i*40) % 360, 'snap_to_ground': True})
    for i, (x, zz) in enumerate([(-120,-41.5), (-70,-41.5), (-20,-41.2), (-86,-36.2)]):
        items.append({'id': f'pombo_papelera_{i+1}', 'asset_id': 'papelera_listones', 'pos_xz': [x, zz],
                      'rot_deg': 183, 'snap_to_ground': True})
    spots = [(-24,-66), (-24,-71), (-24,-61), (-59,-31.5), (-64,-31.5), (-69,-31.5)]
    for i, (x, zz) in enumerate(spots):
        items.append({'id': f'pombo_terraza_mesa_{i+1}', 'asset_id': 'mesa_terraza_cuadrada', 'pos_xz': [x, zz], 'rot_deg': i*25, 'snap_to_ground': True})
        items.append({'id': f'pombo_terraza_somb_{i+1}', 'asset_id': 'parasol_terraza_marfil', 'pos_xz': [x, zz], 'rot_deg': i*25, 'snap_to_ground': True})
        for k, (dx, dz) in enumerate(((1.1, 0.), (-1.1, 0.))):
            items.append({'id': f'pombo_terraza_silla_{i+1}_{k+1}', 'asset_id': 'silla_terraza_listones',
                          'pos_xz': [x+dx, zz+dz], 'rot_deg': 90+180*k, 'snap_to_ground': True})
    for item in items[3:]:
        x,zz = item['pos_xz']
        item.update(snap_to_ground=False, y_offset=round(deck_y(x,zz),3))
    items.append({'id':'pombo_pavimento','asset_id':'pombo_pavimento','pos_xz':CENTER.tolist(),
                  'snap_to_ground':False,'collision_asset_id':'pombo_pavimento_colision','collision_layer':2})
    write(z/'objetos.json', {'items': items})
    index = ROOT/'assets/mapa/indice_zonas.json'; zi = json.loads(index.read_text())
    if 'centro/pombo' not in zi['zonas']:
        zi['zonas'].append('centro/pombo'); write(index, zi, 2)
    index = ROOT/'assets/biblioteca/catalogo/indice.json'; zi = json.loads(index.read_text())
    models = zi['recursos']['modelos']
    for name in ('pombo_quiosco', 'pombo_quiosco_colision', 'pombo_caseta_1', 'pombo_caseta_1_colision', 'pombo_caseta_2', 'pombo_caseta_2_colision', 'pombo_pavimento', 'pombo_pavimento_colision'):
        models[name] = f'assets/biblioteca/local/centro/pombo/modelos/{name}.glb'
    write(index, zi)


def exclusions():
    for f, suffix in (('game/scripts/world/WorldChunk.gd', ': true'), ('game/scripts/assets/AutoFacadeSystem.gd', '')):
        p = ROOT/f; s = p.read_text()
        if '5227301VP3152E' in s:
            continue
        i = s.index('\t"5009022VP2150N"')
        s=s.replace(f'\t"{REF}"{suffix},\n',''); i=s.index('\t"5009022VP2150N"'); p.write_text(s[:i]+f'\t"{REF}"{suffix},\n\t"5227301VP3152E"{suffix},\n'+s[i:])


def localize(mesh, center):
    for buf in mesh.b.values():
        for i,(x,y,z,*rest) in enumerate(buf):
            buf[i]=(x-center[0],y,z-center[1],*rest)


def main():
    p = argparse.ArgumentParser(); p.add_argument('--trim-native', action='store_true'); args = p.parse_args()
    if args.trim_native:
        trim_native()
    ASSETS.mkdir(parents=True, exist_ok=True)
    a, c = build_quiosco()
    for m, suffix in ((a, ''), (c, '_colision')):
        localize(m, CENTER)
        glb(ASSETS/f'pombo_quiosco{suffix}.glb', m, {}, 'Quiosco de Pombo')
    for i, (center, rot) in enumerate([((-142.2, -59.9), 7.1), ((-45.9, -72.1), 7.1)]):
        a2, c2 = build_caseta(center, rot)
        for m, suffix in ((a2, ''), (c2, '_colision')):
            localize(m, center)
            glb(ASSETS/f'pombo_caseta_{i+1}{suffix}.glb', m, {}, 'Caseta parking Pombo')
    a3,c3,tex=build_deck()
    for m,suffix in ((a3,''),(c3,'_colision')):
        localize(m,CENTER)
        glb(ASSETS/f'pombo_pavimento{suffix}.glb', m, {'pombo_grid':tex}, 'Pavimento de Pombo')
    zone()
    exclusions()


if __name__ == '__main__':
    main()
