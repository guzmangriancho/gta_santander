"""Measure output coverage, not the input classification (after --audit --bake)."""
import argparse
import json
from pathlib import Path

import numpy as np
from PIL import Image
from scipy.ndimage import map_coordinates

from costa_procedural import AUTHORED_GEOM, BOUNDS, GUTTER, IMMUTABLE, INDEX, LABELS, MATERIALS, SIZE, native_samples


def check(audit: Path):
    folder = MATERIALS / 'costa-mapa'
    manifest = json.loads((folder / 'procedural.json').read_text())
    generated = {tuple(map(int, Path(p).stem.split('_'))): np.asarray(Image.open(folder / p))
                 for p in manifest['pages']}
    packed = {**generated, **{tuple(map(int, Path(p).stem.split('_'))): np.asarray(Image.open(folder / p))
                              for p in IMMUTABLE}}
    assert all(a.shape == (512, 512, 4) for a in packed.values())

    seam_pairs = reserved_pairs = 0
    for (x, z), page in generated.items():
        for dx, dz in ((1, 0), (0, 1), (-1, 0), (0, -1)):
            key = (x + dx, z + dz)
            near = packed.get(key)
            if dx:
                here = page[:, -12:] if dx > 0 else page[:, :12]
                there = None if near is None else near[:, :12] if dx > 0 else near[:, -12:]
            else:
                here = page[-12:, :] if dz > 0 else page[:12, :]
                there = None if near is None else near[:12, :] if dz > 0 else near[-12:, :]
            if key in generated:
                assert np.array_equal(here, there), ('gutter drift', (x, z), key)
                seam_pairs += int(dx > 0 or dz > 0)
            elif near is not None:
                assert not here.any(), ('new treatment across protected tile', (x, z), key)
                reserved_pairs += 1
            else:
                assert not here.any(), ('missing adjacent gutter', (x, z), key)

    native = np.load(audit / 'native.npz')
    p, n, w, labels = (native[k] for k in ('points', 'normal', 'weight', 'class_id'))
    offsets = np.array([-8., -5., -3., -1.5, -.7, 0., .7, 1.5, 3., 5., 8., 12., 17., 21.])
    q = p[:, None, :] + n[:, None, :] * offsets[None, :, None]
    samples = q.reshape(-1, 2)
    base = np.array(BOUNDS[:2]); tiles = np.floor((samples - base) / SIZE).astype(int)
    values = np.zeros((len(samples), 4))
    for cell, image in generated.items():
        use = (tiles == cell).all(axis=1)
        ix, iz = (samples[use] - base - np.array(cell) * SIZE + GUTTER - .5).T
        values[use] = np.stack([map_coordinates(c, [iz, ix], order=1, mode='constant', output=float)
                                for c in image.transpose(2, 0, 1)], axis=-1) / 255.
    heights = native_samples(samples).reshape(q.shape[:-1]); vals = values.reshape((*q.shape[:-1], 4))
    r, rock, foam, sand = vals.transpose(2, 0, 1)
    metrics = {'stone_material': ((rock >= .37) & (heights >= -.08)).any(axis=1),
               'sand_material': ((sand >= .32) & (heights >= -.08) & (heights < 7)).any(axis=1),
               'swash_mask': ((foam >= .045) & (r >= .04) & (r <= .6) & (heights < .04)).any(axis=1),
               'quay_material': ((r >= .62) & (foam < .008) & (heights >= .10) & (heights < 3.6)).any(axis=1)}
    any_material = np.logical_or.reduce(list(metrics.values()))
    metrics['any_probe'] = any_material
    records = {}
    for i, name in enumerate(LABELS):
        sub = labels == i
        records[name] = {'candidate_m': round(float(w[sub].sum()), 1)}
        records[name].update({key + '_m': round(float(w[v & sub].sum()), 1) for key, v in metrics.items()})
    assert not any_material[labels == 5].any()
    assert records['rocky']['stone_material_m'] > 4000
    assert records['sand']['sand_material_m'] > 8000
    assert records['sheltered']['stone_material_m'] < 250
    assert records['artificial']['swash_mask_m'] < 350
    assert records['artificial']['quay_material_m'] > 2000
    assert records['no_native_edge']['any_probe_m'] < 200

    real = np.load(audit / 'audit.npz')
    nx, nz = INDEX['grid_size_x_y']
    chunk_cells = {(item['cx'], nz - 1 - item['cy']) for item in INDEX['chunks']}
    cells = np.floor((real['points'] - base) / SIZE).astype(int)
    unloaded = np.array([tuple(cell) not in chunk_cells for cell in cells])
    no_match = real['class_id'] == LABELS.index('no_native_edge')
    src_weight = real['weight']
    data = {'coast_probe_m': records, 'native_matched_with_any_probe_m': round(float(w[any_material & (native['dist'] <= 70.)].sum()), 1),
            'source_without_game_edge_m': {'no_active_chunk': round(float(src_weight[no_match & unloaded].sum()), 1),
                                            'inside_active_chunk': round(float(src_weight[no_match & ~unloaded].sum()), 1)},
            'equal_generated_gutter_pairs': seam_pairs, 'feathered_reserved_neighbours': reserved_pairs}
    (audit / 'coverage.json').write_text(json.dumps(data, indent=2) + '\n')
    print(json.dumps(data, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit', type=Path, required=True)
    check(parser.parse_args().audit)
