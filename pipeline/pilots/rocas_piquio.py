"""Procedural shore rocks in the Costa Quebrada style. Pilot: Piquio point and
the adjoining rocky rim. Flat-shaded low-poly GLBs, limestone palette,
fixed anchors sampled from the actual terrain triangles. Deterministic."""
import json, math, struct

import numpy as np
from shapely import distance
from shapely.geometry import Point, MultiPoint

from PIL import Image
from matalenas_continuity import paving
from sardinero_shore import CHUNKS, MATERIALS, ROOT

_MASK = np.asarray(Image.open(MATERIALS / 'atlas-piq-shore.png').convert('RGB'))
def mask_rock(x, z):
    px = int((x - 928) / 1072 * _MASK.shape[1]); py = int((z + 2175) / 1310 * _MASK.shape[0])
    if not (0 <= px < _MASK.shape[1] and 0 <= py < _MASK.shape[0]): return 0.0
    return float(_MASK[py, px, 1]) / 255.0

OUT = ROOT / 'assets/biblioteca/local/sardinero/rocas_piloto'
ZONE = ROOT / 'assets/mapa/zonas/sardinero/rocas_piloto'

# Palette shared with the Costa Quebrada rocks (cal/sillar/crema/mortero/musgo).
MATS = {
 'cal':     ((0.356, 0.340, 0.295), 0.92),
 'sillar':  ((0.413, 0.387, 0.322), 0.90),
 'crema':   ((0.495, 0.457, 0.375), 0.88),
 'mortero': ((0.254, 0.239, 0.202), 0.95),
 'musgo':   ((0.125, 0.165, 0.076), 0.97),
 'oliva':   ((0.138, 0.184, 0.058), 0.97),
 'colision':((0.5, 0.5, 0.5), 1.0),
}


def glb(path, groups, normals=None, colors=None):
    """groups: {material: (n,9) float array of triangles (3 verts xyz each)}."""
    blob = bytearray()
    g = {'asset': {'version': '2.0', 'generator': 'gta_santander: rocas piloto'},
         'scene': 0, 'scenes': [{'nodes': [0]}], 'nodes': [{'mesh': 0}],
         'meshes': [{'primitives': []}], 'materials': [], 'bufferViews': [],
         'accessors': [], 'buffers': []}
    def view(content, target=None):
        blob.extend(b'\0' * ((-len(blob)) % 4))
        v = {'buffer': 0, 'byteOffset': len(blob), 'byteLength': len(content)}
        if target: v['target'] = target
        g['bufferViews'].append(v); blob.extend(content)
        return len(g['bufferViews']) - 1
    def attr(arr, ctype, t, target, minmax=False):
        ac = {'bufferView': view(arr.tobytes(), target), 'componentType': ctype,
              'count': len(arr), 'type': t}
        if minmax: ac.update(min=arr.min(axis=0).tolist(), max=arr.max(axis=0).tolist())
        g['accessors'].append(ac); return len(g['accessors']) - 1
    for name in sorted(groups):
        tris = np.asarray(groups[name], dtype=np.float32).reshape(-1, 3, 3)
        if not len(tris): continue
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0])
        n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12
        vs = tris.reshape(-1, 3)
        ns = np.ascontiguousarray(normals[name], dtype=np.float32).reshape(-1, 3) if normals else np.repeat(n, 3, axis=0)
        uv = np.zeros((len(vs), 2), np.float32)
        c, r = MATS[name]
        g['materials'].append({'name': name, 'pbrMetallicRoughness': {
            'baseColorFactor': [*c, 1.0], 'metallicFactor': 0.0, 'roughnessFactor': r},
            'doubleSided': False})
        p = attr(np.ascontiguousarray(vs), 5126, 'VEC3', 34962, True)
        nn = attr(np.ascontiguousarray(ns), 5126, 'VEC3', 34962)
        tt = attr(uv, 5126, 'VEC2', 34962)
        ix = attr(np.arange(len(vs), dtype='<u4'), 5125, 'SCALAR', 34963)
        attributes = {'POSITION': p, 'NORMAL': nn, 'TEXCOORD_0': tt}
        if colors is not None:
            rgba = np.ascontiguousarray(colors[name], dtype='<f4').reshape(-1, 4)
            assert len(rgba) == len(vs)
            attributes['COLOR_0'] = attr(rgba, 5126, 'VEC4', 34962)
        g['meshes'][0]['primitives'].append(
            {'attributes': attributes,
             'indices': ix, 'material': len(g['materials']) - 1})
    blob.extend(b'\0' * ((-len(blob)) % 4)); g['buffers'] = [{'byteLength': len(blob)}]
    text = json.dumps(g, separators=(',', ':')).encode(); text += b' ' * ((-len(text)) % 4)
    path.write_bytes(struct.pack('<4sII', b'glTF', 2, 28 + len(text) + len(blob))
        + struct.pack('<I4s', len(text), b'JSON') + text
        + struct.pack('<I4s', len(blob), b'BIN\0') + blob)


# Shared with the in-place outcrop. The bands are material layers on rocks
# with actual fractured faces, not substitutes for mesh relief.
FALL_PALETTE = dict(cal=((.284,.259,.217),.96),sillar=((.279,.251,.210),.96),
                    crema=((.330,.303,.252),.95),mortero=((.237,.215,.179),.97),
                    musgo=((.230,.250,.161),.98))


def fragment(rng, w, d, height, lean):
    outline = np.array([[-.53,-.14],[-.36,-.48],[.12,-.52],[.45,-.29],
                        [.54,.15],[.24,.51],[-.18,.43],[-.44,.26]])
    outline += rng.uniform(-.08,.08,outline.shape)
    levels = [(-.60,.79,0.,0.),(.25,1.,0.,0.),
              (.58,.87,.06,-.04),(1.04,.46,lean,.07)]
    rings=[]
    for y,scale,dx,dz in levels:
        rings.append(np.array([[w*(x*scale+dx),height*(y+.31*x-.20*z+rng.uniform(-.10,.10)),
                                d*(z*scale+dz)] for x,z in outline]))
    center = np.mean(np.concatenate(rings),axis=0)
    groups={}
    def face(tri, mat):
        tri=np.asarray(tri)
        if np.dot(np.cross(tri[1]-tri[0],tri[2]-tri[0]),tri.mean(axis=0)-center)<0:
            tri=tri[[0,2,1]]
        groups.setdefault(mat,[]).append(tri)
    for k,(lower,upper) in enumerate(zip(rings,rings[1:])):
        for i in range(8):
            j=(i+1)%8
            mat=('mortero' if k==0 and i%3==0 else 'sillar' if k==1 and i not in (1,5) else 'cal')
            face([lower[i],lower[j],upper[j]],mat)
            face([lower[i],upper[j],upper[i]],mat if k<2 or i%3 else 'crema')
    for top,ring in enumerate((rings[0],rings[-1])):
        cap=ring.mean(axis=0)+[0,.09*height if top else 0,0]
        for i in range(8):
            mat=('musgo' if i in (4,5) else 'crema' if i==2 else 'cal') if top else 'mortero'
            face([ring[i],ring[(i+1)%8],cap],mat)
    return groups


def variants():
    rng = np.random.default_rng(20261213)
    v = {}
    v['roca_piloto_losa_a'] = fragment(rng, 4.35, 3.25, 2.2, .13)
    v['roca_piloto_losa_b'] = fragment(rng, 3.05, 2.35, 1.45, -.14)
    v['roca_piloto_losa_c'] = fragment(rng, 1.65, 1.35, .83, .18)
    for name, groups in list(v.items()):
        v[name + '_colision'] = {'colision': np.concatenate(list(groups.values()))}
    return v


def terrain_height(x, z):
    cx = int((x - 1308) // 500 + 32); cy = int(16 - (z + 2560) // 500)
    f = CHUNKS / f'c_{cx}_{cy}' / 'terrain_mesh.bin'
    if not f.exists(): return math.nan, 0.0
    b = f.read_bytes(); v = np.frombuffer(b, '<f4', 101 * 101 * 3, 16).reshape(101, 101, 3)
    sx = 1308 + 500 * (cx - 32); sz = -2560 + 500 * (16 - cy)
    i = math.floor((x - sx) / 5); j = math.floor((z - sz) / 5)
    if not (0 <= i < 101 and 0 <= j < 101): return math.nan, 0.0
    i0, j0 = min(i, 99), min(j, 99)
    h = v[j0:j0 + 2, i0:i0 + 2, 1]
    fx, fz = (x - sx) / 5 - i0, (z - sz) / 5 - j0
    h00, h10, h01, h11 = h.ravel()
    hb = (h00 + (h10-h00)*fx + (h11-h10)*fz if fx >= fz
          else h00 + (h11-h01)*fx + (h01-h00)*fz)
    return float(hb), 0.0


def place(assets):
    from shapely.affinity import translate
    pav = translate(paving(31,13,33,16,(807,1850,957,2010)),563,-3260)
    assert not pav.is_empty
    objects=ROOT/'assets/mapa/zonas/sardinero/playas/objetos.json'
    props=[Point(*o['pos_xz']) for o in json.loads(objects.read_text())['items'] if 'pos_xz' in o]
    # Main fall at the toe of the steep face, and a smaller inherited fall.
    candidates=[(1464.55,-1330.5,'a',-39,1.00),(1466.2,-1328.2,'b',-61,.98),
                (1466.6,-1331.5,'c',19,1.00),(1464.8,-1326.6,'c',-8,.90),
                (1465.2,-1339.6,'b',-29,1.06),(1467.3,-1338.0,'c',-17,.92),
                (1466.3,-1341.1,'c',39,.80)]
    items=[]
    for x,z,key,yaw,scale in candidates:
        aid='roca_piloto_losa_'+key
        a=math.radians(yaw); c,d=math.cos(a),math.sin(a)
        pts=np.concatenate(list(assets[aid].values())).reshape(-1,3)*scale
        px=x+pts[:,0]*c+pts[:,2]*d; pz=z-pts[:,0]*d+pts[:,2]*c
        fp=MultiPoint(np.c_[px,pz]).convex_hull
        assert distance(fp,pav)>=2.56 and min(distance(fp,p) for p in props)>=3.20
        assert mask_rock(x,z)>=.55
        hb=terrain_height(x,z)[0]
        h=np.array([terrain_height(xx,zz)[0] for xx,zz in zip(px,pz)])
        assert np.isfinite(h).all() and min(h)>.02
        low=pts[:,1] < -.12
        y=min(hb-.30,float(np.min(h[low]-pts[low,1]))-.13)
        assert np.max(y+pts[:,1]-h)>.17
        print(key,x,z,'exposed',round(float(np.max(y+pts[:,1]-h)),2),'paving',round(distance(fp,pav),2),'prop',round(min(distance(fp,p) for p in props),2))
        items.append({'id':f'piquio_laja_{len(items):02d}','asset_id':aid,
                      'pos_xz':[x,z],'rot_deg':yaw,'scale':scale,'snap_to_ground':False,
                      'y_offset':round(y,4),'collision_asset_id':aid+'_colision','collision_layer':4})
    return items


def main():
    OUT.mkdir(parents=True, exist_ok=True); ZONE.mkdir(parents=True, exist_ok=True)
    vs = variants()
    items = place(vs)
    if len(items) != 7:
        raise ValueError(f"Expected seven anchored rocks, got {len(items)}")
    MATS.update(FALL_PALETTE)
    for name, groups in vs.items():
        glb(OUT / f'{name}.glb', groups)
        print(name, sum(len(np.asarray(g).reshape(-1, 3, 3)) for g in groups.values()), 'tris')
    idx_p = ROOT / 'assets/biblioteca/catalogo/indice.json'
    idx = json.loads(idx_p.read_text())
    for name in vs:
        idx['recursos']['modelos'][name] = f'assets/biblioteca/local/sardinero/rocas_piloto/{name}.glb'
    idx_p.write_text(json.dumps(idx, ensure_ascii=False, indent=1) + '\n')
    (ZONE / 'zona.json').write_text(json.dumps({'id': 'sardinero/rocas_piloto',
        'nombre': 'Rocas piloto de costa en Piquío', 'activa': True, 'version': 1},
        ensure_ascii=False, indent=2) + '\n')
    (ZONE / 'objetos.json').write_text(json.dumps({'items': items}, ensure_ascii=False, indent=1) + '\n')
    zi_p = ROOT / 'assets/mapa/indice_zonas.json'; zi = json.loads(zi_p.read_text())
    if 'sardinero/rocas_piloto' not in zi['zonas']: zi['zonas'].append('sardinero/rocas_piloto')
    zi_p.write_text(json.dumps(zi, ensure_ascii=False, indent=2) + '\n')
    print('placed', len(items), 'rocks')


if __name__ == '__main__':
    main()
