"""Rebuild an approved parking increment into a staging directory, not the live world."""
import argparse
import hashlib
import json
import struct
from pathlib import Path

import numpy as np

from pipeline.interchanges.arcen import mesh_parts
from pipeline.interchanges.perimetro import get, group_bytes
from pipeline.marcas.parkings import WORLD
from pipeline.marcas.street_pockets import build


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def payload(group):
    v, i = struct.unpack_from('<II', group)
    if len(group) != 8 + v * 40 + i * 4 or i % 3:
        raise ValueError('invalid GTAR detail group')
    fields = []
    pos = 8
    for width in (12, 12, 16):
        fields.append(group[pos:pos + v * width])
        pos += v * width
    return v, i, fields, group[pos:]


def verify_mesh(old, new, pocket):
    if old[:12] != new[:12]:
        raise ValueError('GTAR header changed')
    prior, final = mesh_parts(old), mesh_parts(new)
    for k in ((0,) if pocket else (0, 1, 2)):
        if prior[k] != final[k]:
            raise ValueError(f'existing GTAR geometry group {k} changed')
    v0, i0, fields0, ix0 = payload(prior[3])
    v, i, fields, ix = payload(final[3])
    all_indices = np.frombuffer(ix, '<u4')
    if not (v > v0 and i > i0 and all_indices.max() < v and all_indices[i0:].min() >= v0
            and ix.startswith(ix0) and all(b.startswith(a) for a, b in zip(fields0, fields))):
        raise ValueError('existing markings were not preserved as an exact prefix')
    return dict(verts=v, indices=i, extra_triangles=(i - i0) // 3)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base', type=Path, required=True, help='clean mesh source')
    p.add_argument('--manifest', type=Path, required=True)
    p.add_argument('--out', type=Path, help='new directory outside the source tree')
    args = p.parse_args()
    base, manifest = args.base.resolve(), args.manifest.resolve()
    record = json.loads(manifest.read_text())
    approved = [r for r in record['sites'] if r['status'] == 'approved']
    if not args.out:
        for row in record['sites']:
            print(row['way'], row['status'], row.get('bays', row.get('reason', '')))
        return
    out = args.out.resolve()
    if out == base or out.is_relative_to(base):
        p.error('output must be outside the source tree')
    if set(record['tiles']) != {k for r in approved for k in r['chunks']}:
        p.error('tile inventory differs from approved sites')
    out.mkdir(parents=True, exist_ok=False)
    work, summary = manifest.parent, []
    for ck, expected in sorted(record['tiles'].items()):
        entries = [r for r in approved if ck in r['chunks']]
        dir_, _, center = get(base, ck)
        src = dir_ / 'roads_mesh.bin'
        old = src.read_bytes()
        if digest(old) != expected['base_sha256']:
            raise ValueError(f'{ck}: base mesh differs from reviewed version')
        pockets = [r for r in entries if r['mode'] == 'street_pocket']
        if len(pockets) == len(entries) == 1:
            row = pockets[0]
            site = json.loads((work / row['site']).read_text())
            if (str(site['way']), site['chunk']) != (row['way'], ck):
                raise ValueError('site evidence refers to a different place')
            dest = out / 'runs' / ck
            result = build(base, dest, site)
            if result['bays'] != row['bays']:
                raise ValueError('generated bay count differs from approved count')
            new = (dest / 'roads_mesh.bin').read_bytes()
        elif not pockets and all(r['mode'] == 'recinto' for r in entries):
            with np.load(work / 'approved_faces' / f'{ck}.npz', allow_pickle=False) as a:
                if not np.array_equal(a['center'], center):
                    raise ValueError('approved parking paint belongs to a different tile')
                new = group_bytes(src, a['faces'], center)
        else:
            raise ValueError('overlapping interventions require separate validation')
        if digest(new) != expected['target_sha256']:
            raise ValueError(f'{ck}: result differs byte for byte from reviewed mesh')
        info = verify_mesh(old, new, bool(pockets))
        dest = out / WORLD / 'chunks' / ck / 'roads_mesh.bin'
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(new)
        summary.append(dict(chunk=ck, **info))
    (out / 'loader-fixture.json').write_text(json.dumps(summary, indent=2) + '\n')
    print(f'Verified {len(summary)} tiles; {sum(r["bays"] for r in approved)} approved bays')


if __name__ == '__main__':
    main()
