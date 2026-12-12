"""Verify that GLBs embed the canonical PNGs; list duplicates in tracked assets.

python pipeline/materiales/verificar_glb.py [--inventario]
"""
from collections import defaultdict
from pathlib import Path
import argparse
import hashlib
import json
import struct
import sys

REPO = Path(__file__).resolve().parents[2]
LIB = REPO / 'assets/biblioteca'
MANIFEST = LIB / 'catalogo/texturas_glb.json'


def images(path):
    with path.open('rb') as f:
        header = f.read(20)
        magic, version, _, n, chunk_type = struct.unpack('<4sIII4s', header)
        if (magic, version, chunk_type) != (b'glTF', 2, b'JSON'):
            raise ValueError(f'GLB 2 inválido: {path}')
        g = json.loads(f.read(n))
        b0 = f.tell() + 8
        result = []
        for img in g.get('images', []):
            view = g['bufferViews'][img['bufferView']]
            f.seek(b0 + view.get('byteOffset', 0))
            result.append((img.get('name', ''), f.read(view['byteLength'])))
        return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--inventario', action='store_true')
    ns = parser.parse_args()
    if ns.inventario:
        hashes = defaultdict(list)
        for folder in (LIB, REPO / 'game/landmarks'):
            for glb in sorted(folder.rglob('*.glb')):
                for i, (name, blob) in enumerate(images(glb)):
                    hashes[hashlib.sha256(blob).hexdigest()].append((glb.relative_to(REPO).as_posix(), i, name))
        print(f'{sum(map(len, hashes.values()))} ocurrencias, {len(hashes)} PNG únicos')
        for sha, refs in hashes.items():
            if len(refs) > 1:
                print(sha[:12], *refs, sep='\n  ')
    count = 0
    failures = []
    for record in json.loads(MANIFEST.read_text())['exportaciones']:
        glb = LIB / record['glb']
        images_in_glb = images(glb)
        if len(images_in_glb) != record['numero_imagenes']:
            failures.append(f'{glb.name}: cantidad de imágenes inesperada')
        for entry in record['imagenes']:
            i = entry['indice']
            name, data = images_in_glb[i] if i < len(images_in_glb) else ('', b'')
            p = LIB / entry['archivo']
            if not p.is_file() or (p.read_bytes() != data):
                failures.append(f'{glb.name}:{i}:{name} no coincide con {entry["archivo"]}')
            count += 1
    for problem in failures:
        print(problem, file=sys.stderr)
    print(f'{count} referencias canónicas verificadas; {len(failures)} fallos')
    return bool(failures)


if __name__ == '__main__':
    raise SystemExit(main())
