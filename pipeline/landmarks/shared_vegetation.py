"""Reuse Pereda bark and leaf detail in commonly reused tree models.

The common palms keep their original metre dimensions. The broadleaf models keep their masses, planter (where used) and trunk.
Run from the repo root. ``--base`` reads the original shared GLBs from git,
so rerunning the generator on an already generated checkout is deterministic.
"""
from __future__ import annotations

import argparse
import copy
import io
import json
import struct
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.sparse import csr_matrix
from scipy.sparse.csgraph import connected_components

LIB = Path('assets/biblioteca')
PEREDA = LIB / 'local/centro/pereda/modelos'
PALM = LIB / 'comun/modelos/paisaje/palmera_piquio.glb'
BROADLEAVES = (
    (LIB / 'comun/modelos/v1/arbol_pereda.glb', (2,), 3, 3),
    (LIB / 'comun/modelos/vegetacion_rural/castano_copa_extensa.glb', (0,1), 2, 3),
    (LIB / 'comun/modelos/bosque/tamarix.glb', (0,1), 2, 4),
    (LIB / 'comun/modelos/paseo/pollard.glb', (0,1,2), 3, 4),
)


class Model:
    def __init__(self, raw):
        size = struct.unpack_from('<I', raw, 12)[0]
        self.doc = json.loads(raw[20:20+size]); self.bin = raw[28+size:]
        self.parts = [p for m in self.doc['meshes'] for p in m['primitives']]

    def get(self, index):
        a = self.doc['accessors'][index]; v = self.doc['bufferViews'][a['bufferView']]
        dtype = np.dtype({5123:'<u2', 5125:'<u4', 5126:'<f4'}[a['componentType']]); n = {'SCALAR':1,'VEC2':2,'VEC3':3}[a['type']]
        return np.ndarray((a['count'],n), dtype, self.bin, a.get('byteOffset',0)+v.get('byteOffset',0), (v.get('byteStride',n*dtype.itemsize),dtype.itemsize)).copy()

    def material(self, part):
        return copy.deepcopy(self.doc['materials'][part['material']])

    def geom(self, part):
        a = {k:self.get(v) for k,v in part['attributes'].items()}
        f = self.get(part['indices']).reshape(-1,3) if 'indices' in part else np.arange(len(a['POSITION'])).reshape(-1,3)
        return a, f

    def image(self, index, limit=256):
        v = self.doc['bufferViews'][self.doc['images'][index]['bufferView']]
        off = v.get('byteOffset',0); im = Image.open(io.BytesIO(self.bin[off:off+v['byteLength']]))
        im.thumbnail((limit,limit),Image.Resampling.LANCZOS)
        dst = io.BytesIO(); im.save(dst,format='PNG',optimize=True)
        return dst.getvalue()


def pack(path, parts, images):
    doc = {'asset':{'version':'2.0','generator':'gta_santander: shared vegetation'},'scene':0,
           'scenes':[{'nodes':[0]}], 'nodes':[{'name':path.stem,'mesh':0}], 'meshes':[{'primitives':[]}],
           'materials':[], 'accessors':[], 'bufferViews':[], 'buffers':[]}
    blob = bytearray()
    def view(data, target=None):
        blob.extend(b'\0'*(-len(blob)%4)); v = {'buffer':0,'byteOffset':len(blob),'byteLength':len(data)}
        if target: v['target'] = target
        blob.extend(data); doc['bufferViews'].append(v); return len(doc['bufferViews'])-1
    def accessor(data, kind, target, bounds=False):
        data = np.ascontiguousarray(data)
        a = {'bufferView':view(data.tobytes(),target),'componentType':5123 if data.dtype.itemsize==2 else 5126,
             'count':len(data),'type':kind}
        if bounds: a.update(min=data.min(0).tolist(),max=data.max(0).tolist())
        doc['accessors'].append(a); return len(doc['accessors'])-1
    if images:
        doc['images'] = [{'bufferView':view(img),'mimeType':'image/png'} for img in images]
        doc['textures'] = [{'source':i} for i in range(len(images))]
    total = 0
    for attrs, faces, material in parts:
        use, remap = np.unique(faces,return_inverse=True); faces = remap.reshape(-1)
        assert len(use) < 65536
        p = {'material':len(doc['materials']), 'indices':accessor(faces.astype('<u2'),'SCALAR',34963), 'attributes':{}}
        for k,a in attrs.items():
            p['attributes'][k] = accessor(a[use].astype('<f4'),'VEC2' if a.shape[1]==2 else 'VEC3',34962,k=='POSITION')
        doc['materials'].append(material); doc['meshes'][0]['primitives'].append(p)
        total += len(faces)//3
    blob.extend(b'\0'*(-len(blob)%4)); doc['buffers'].append({'byteLength':len(blob)})
    text = json.dumps(doc,separators=(',',':')).encode(); text += b' '*(-len(text)%4)
    path.write_bytes(struct.pack('<4sII',b'glTF',2,28+len(text)+len(blob))+struct.pack('<I4s',len(text),b'JSON')+text+struct.pack('<I4s',len(blob),b'BIN\0')+blob)
    print(f'{path.stem}: {total} triangles, {path.stat().st_size} bytes')


def fit(attrs, scale, offset):
    attrs['POSITION'] = attrs['POSITION']*scale+offset
    normal = attrs['NORMAL']/scale
    attrs['NORMAL'] = normal/np.maximum(np.linalg.norm(normal,axis=1,keepdims=True),1.e-9)


def bounds(parts):
    a = np.concatenate([p[0]['POSITION'] for p in parts]); return a.min(0),a.max(0)


def components(p, faces):
    _, v = np.unique(p.round(4),axis=0,return_inverse=True)
    welded = v[faces]; src = welded.reshape(-1); dst = np.roll(welded,1,axis=1).reshape(-1)
    _, labels = connected_components(csr_matrix((np.ones(len(src)), (src,dst)),shape=(v.max()+1,v.max()+1)),directed=False)
    return labels[welded[:,0]]


def palm(old):
    src = Model((PEREDA/'pereda_palmera.glb').read_bytes())
    old_parts = [old.geom(p) for p in old.parts]; parts = [(*src.geom(p),src.material(p)) for p in src.parts]
    lo,hi = bounds(old_parts); a,b = bounds(parts); scale = (hi-lo)/(b-a)
    for attrs,_,_ in parts: fit(attrs,scale,lo-a*scale)
    # The dense layer of sheath fragments can be reduced without cutting any
    # frond in half. Keep all the separately authored leaf blades.
    attr,faces,mat = parts[1]; c = components(attr['POSITION'],faces)
    assert len(np.unique(c)) > 300
    keep = (np.unique(c)[::6]); parts[1] = (attr,faces[np.isin(c,keep)],mat)
    pack(PALM,parts,[src.image(0)])


def tree(old, path, bark_parts, crown, interval):
    src = Model((PEREDA/'pereda_copa_ancha.glb').read_bytes())
    parts = [(*old.geom(p),old.material(p)) for p in old.parts]
    for i in bark_parts:
        attrs,faces,material = parts[i]
        ver = attrs['POSITION']; pbr = material['pbrMetallicRoughness']
        pbr['baseColorTexture'] = {'index':0}
        pbr['baseColorFactor'] = [min(.7,c*1.8+.1) for c in pbr['baseColorFactor'][:3]]+[1.]
        uv = np.column_stack((np.arctan2(ver[:,2],ver[:,0])/(2*np.pi)+.5, ver[:,1]*.83))
        # The old trunk is unindexed. Unwrap each triangle at the bark seam.
        for f in faces:
            if np.ptp(uv[f,0])>.5: uv[f,0] += (uv[f,0]<.5)
        attrs['TEXCOORD_0'] = uv
    mean = np.mean([mat['pbrMetallicRoughness']['baseColorFactor'][:3] for _,_,mat in parts[crown:]],axis=0)
    for _,_,material in parts[crown:]:
        pbr = material['pbrMetallicRoughness']
        pbr['baseColorFactor'] = (np.asarray(pbr['baseColorFactor'][:3])*.9+np.array([.025,.037,.017])).tolist()+[1.]
    src_part = src.parts[2]; attrs,faces = src.geom(src_part)
    assert len(faces)%2==0 and len(np.unique(faces))==len(faces)*2
    # Whole two-triangle leaf cards: add a small distributed layer without
    # duplicating the much denser Pereda crown at hundreds of placements.
    cards = faces.reshape(-1,6)[::interval]; pos = attrs['POSITION']
    lo,hi = bounds(parts[crown:]); lo[1]+=.08
    samples = pos[cards].reshape(-1,3); a,b = samples.min(0),samples.max(0)
    scale = (hi-lo)/(b-a); fit(attrs,scale,lo-a*scale)
    m = src.material(src_part)
    m['pbrMetallicRoughness']['baseColorFactor'] = np.clip(mean/np.array([.23,.32,.15]),.58,.94).tolist()+[1.]
    parts.append((attrs,cards.reshape(-1,3),m))
    pack(path,parts,[src.image(0),src.image(1)])


if __name__ == '__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--base',required=True,help='revision containing the original shared vegetation GLBs')
    args=parser.parse_args()
    def load(path):
        return Model(subprocess.check_output(['git','show',f'{args.base}:{path.as_posix()}']))
    palm(load(PALM))
    for path,bark,crown,interval in BROADLEAVES:
        tree(load(path),path,bark,crown,interval)
