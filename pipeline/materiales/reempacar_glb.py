"""Replace only mapped PNG buffer views of legacy Pereda/Botín GLBs.

Without --aplicar, no files are written. Run verificar_glb.py afterward.
"""
from pathlib import Path
import argparse
import json
import struct

from verificar_glb import LIB, MANIFEST


def updated(glb, rows):
    data = glb.read_bytes()
    n = struct.unpack_from('<I', data, 12)[0]
    if data[:8] != b'glTF\x02\0\0\0' or data[16:20] != b'JSON' or data[24+n:28+n] != b'BIN\0':
        raise ValueError(f'GLB 2 JSON/BIN esperado: {glb}')
    doc = json.loads(data[20:20+n])
    blob = data[28+n:]
    if len(doc['buffers']) != 1 or 'uri' in doc['buffers'][0]:
        raise ValueError(f'Se esperaba un solo buffer interno: {glb}')
    replacements = {}
    for row in rows:
        image = doc['images'][row['indice']]
        if image.get('mimeType') != 'image/png':
            raise ValueError(f'La imagen a reemplazar no era PNG: {glb}')
        vi = image['bufferView']
        if any(a.get('bufferView') == vi for a in doc['accessors']):
            raise ValueError(f'Buffer compartido con geometría: {glb}')
        png = (LIB / row['archivo']).read_bytes()
        if png[:8] != b'\x89PNG\r\n\x1a\n':
            raise ValueError(f'PNG inválido: {row["archivo"]}')
        replacements[vi] = png
    views = doc['bufferViews']
    if all(blob[v.get('byteOffset', 0):v.get('byteOffset', 0)+v['byteLength']] == replacements[i] for i, v in enumerate(views) if i in replacements):
        return data
    # Traverse the original offsets to preserve every non-image buffer and index.
    out = bytearray()
    prev = 0
    for i, v in sorted(enumerate(views), key=lambda row: row[1].get('byteOffset', 0)):
        start = v.get('byteOffset', 0)
        stop = start + v['byteLength']
        if start < prev or stop > len(blob) or v['buffer'] != 0:
            raise ValueError(f'Vistas de buffer solapadas o inválidas: {glb}')
        out.extend(blob[prev:start])
        out.extend(bytes(-len(out) % 4))
        content = replacements[i] if i in replacements else blob[start:stop]
        v['byteOffset'], v['byteLength'] = len(out), len(content)
        out.extend(content)
        prev = stop
    out.extend(bytes(-len(out) % 4))
    doc['buffers'][0]['byteLength'] = len(out)
    text = json.dumps(doc, ensure_ascii=False, separators=(',', ':')).encode()
    text += b' ' * (-len(text) % 4)
    return struct.pack('<4sIII4s', b'glTF', 2, 28+len(text)+len(out), len(text), b'JSON') + text + struct.pack('<I4s', len(out), b'BIN\0') + out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--aplicar', action='store_true')
    ns = parser.parse_args()
    for record in json.loads(MANIFEST.read_text())['exportaciones']:
        if record['estado'] != 'legado_con_copia_verificada_sin_generador':
            continue
        glb = LIB / record['glb']
        baked = updated(glb, record['imagenes'])
        if baked == glb.read_bytes():
            print(f'{glb.name}: sin cambios')
        elif ns.aplicar:
            temp = glb.with_suffix('.glb.tmp')
            temp.write_bytes(baked)
            temp.replace(glb)
            print(f'{glb.name}: actualizado')
        else:
            print(f'{glb.name}: cambiaría (sin escribir)')


if __name__ == '__main__':
    main()
