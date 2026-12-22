#!/usr/bin/env python3
"""Materializa las entradas del zoom de ciudad desde un commit concreto de GTA Santander."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import tarfile
import tempfile

WORLD = 'data/processed/world'
GLOBAL = ('world_index.json', 'overview_terrain.bin', 'overview_terrain_meta.json')


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--repo', type=Path, required=True, help='Clon git con la revisión del mapa')
    ap.add_argument('--ref', required=True, help='SHA de la revisión exacta del mapa')
    ap.add_argument('--dest', type=Path, required=True, help='Raíz de un checkout de rodaje o carpeta vacía')
    ap.add_argument('--remote', default='origin', help='Remoto del clon parcial que provee los blobs')
    args = ap.parse_args()
    if not re.fullmatch(r'[a-fA-F0-9]{40}', args.ref):
        ap.error('--ref debe ser un SHA completo de commit')
    if not re.fullmatch(r'[a-zA-Z0-9][a-zA-Z0-9._/-]*', args.remote):
        ap.error('nombre de remoto no válido')
    repo = args.repo.resolve()
    dest = args.dest.resolve()

    def git(*argv, **kw):
        return subprocess.run(['git', '-C', str(repo), *argv], check=True, **kw)

    def read(*argv, **kw):
        return git(*argv, stdout=subprocess.PIPE, **kw).stdout

    commit = read('rev-parse', '--verify', args.ref + '^{commit}').decode().strip()
    tree = {}
    for row in read('ls-tree', '-r', '-z', commit, '--', WORLD).split(b'\0'):
        if row:
            spec, name = row.decode().split('\t', 1)
            mode, kind, oid = spec.split()
            if kind == 'blob' and mode in {'100644', '100755'}:
                tree[name] = oid
    index_path = f'{WORLD}/world_index.json'
    index = json.loads(read('show', f'{commit}:{index_path}'))
    indexed = {f'{WORLD}/{c["dir"]}/buildings_mesh.bin' for c in index['chunks'] if c.get('has_buildings_mesh')}
    if any(not re.fullmatch(re.escape(WORLD) + r'/chunks/c_\d+_\d+/buildings_mesh\.bin', p) for p in indexed):
        raise RuntimeError('ruta de tesela no válida en world_index.json')
    tree_meshes = {p for p in tree if p.endswith('/buildings_mesh.bin')}
    expected = index['totals']['chunks_with_buildings']
    if len(indexed) != expected or indexed != tree_meshes:
        raise RuntimeError(f'índice y árbol no coinciden: total={expected}, índice={len(indexed)}, árbol={len(tree_meshes)}')
    footprints = {p.rsplit('/', 1)[0] + '/buildings_and_pois.json' for p in indexed}
    members = sorted(indexed | footprints | {f'{WORLD}/{p}' for p in GLOBAL})
    missing_tree = [p for p in members if p not in tree]
    if missing_tree:
        raise RuntimeError('faltan entradas en el commit: ' + ', '.join(missing_tree[:8]))
    oids = sorted({tree[p] for p in members})
    opts = dict(input=('\n'.join(oids)+'\n').encode(), env={**os.environ, 'GIT_NO_LAZY_FETCH':'1'})
    prop = ('cat-file', '--batch-check=%(objectname) %(objecttype) %(objectsize)')
    rows = read(*prop, **opts).decode().splitlines()
    missing = [r.split()[0] for r in rows if r.endswith(' missing')]
    if missing:
        # Fetch authorized objects from this same repository in batches, not one request per file.
        for start in range(0, len(missing), 150):
            git('-c', 'gc.auto=0', '-c', 'fetch.negotiationAlgorithm=noop', 'fetch', '--no-tags', '--no-write-fetch-head',
                '--recurse-submodules=no', '--filter=blob:none', args.remote, '--stdin',
                input=('\n'.join(missing[start:start+150])+'\n').encode())
        rows = read(*prop, **opts).decode().splitlines()
    if len(rows) != len(oids) or any(len(r.split()) != 3 or r.split()[1] != 'blob' for r in rows):
        raise RuntimeError('faltan blobs; usa un clon completo que contenga ese commit')
    sizes = {r.split()[0]: int(r.split()[2]) for r in rows}
    fmt = read('rev-parse', '--show-object-format').decode().strip()

    def path_for(file):
        q = dest / file
        if not q.resolve().is_relative_to(dest) or any(p.is_symlink() for p in (q, q.parent, q.parent.parent)):
            raise RuntimeError(f'ruta no escribible de forma segura: {file}')
        return q

    def check(p, name):
        oid = tree[name]
        if p.stat().st_size != sizes[oid]:
            return False
        blob = hashlib.new(fmt)
        blob.update(f'blob {sizes[oid]}\0'.encode())
        with p.open('rb') as f:
            if name in indexed and f.read(4) != b'GTAB':
                return False
            f.seek(0)
            for block in iter(lambda: f.read(1024*1024), b''):
                blob.update(block)
        return blob.hexdigest() == oid

    missing = []
    for name in members:
        p = path_for(name)
        if not p.exists():
            missing.append(name)
        elif not p.is_file() or not check(p, name):
            raise RuntimeError(f'{name} existe pero no coincide con {commit}; no se ha sobrescrito nada. Usa otra carpeta.')
    if missing:
        # Read a single tar stream, stage adjacent to each destination, check contents before moving.
        wanted = set(missing)
        process = subprocess.Popen(['git','-C',str(repo),'archive','--format=tar',commit,'--',*missing],stdout=subprocess.PIPE)
        try:
            with tarfile.open(fileobj=process.stdout, mode='r|') as tar:
                for record in tar:
                    if record.name not in wanted:
                        continue
                    if not record.isfile():
                        raise RuntimeError(f'entrada inesperada: {record.name}')
                    q = path_for(record.name)
                    q.parent.mkdir(parents=True, exist_ok=True)
                    with tempfile.NamedTemporaryFile(prefix='.zoom-', dir=q.parent, delete=False) as tmp:
                        stage = Path(tmp.name)
                        with tar.extractfile(record) as src:
                            shutil.copyfileobj(src, tmp)
                    try:
                        if not check(stage, record.name):
                            raise RuntimeError(f'verificación fallida: {record.name}')
                        os.link(stage, q)  # No sustituir trabajo que entró entre la comprobación y esta copia.
                    finally:
                        stage.unlink(missing_ok=True)
                    wanted.remove(record.name)
            if process.wait() or wanted:
                raise RuntimeError(f'exportación incompleta ({len(wanted)} faltantes); se puede volver a ejecutar')
        finally:
            process.stdout.close()
            if process.poll() is None:
                process.kill()
                process.wait()
    print(f'ZOOM_CITY_OK commit={commit} GTAB={len(indexed)} metadata={len(footprints)} total_files={len(members)} total_bytes={sum(sizes[tree[p]] for p in members)}')


if __name__ == '__main__':
    main()
