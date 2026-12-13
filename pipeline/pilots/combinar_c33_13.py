"""Combine both shore passes in the shared tile c_33_13.

Each pass rewrites whole tiles from the common parent, so running one
after the other would keep only the last delta in this tile. This script
re-runs both from BASE and writes the union of their deltas. Safe to run
on any working-tree state; reproduces the committed bytes exactly.
"""
import subprocess

import numpy as np
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BASE = '7866f490d4390e13fff5fc1aab6345bac2217284'
rel = 'data/processed/world/chunks/c_33_13/terrain_mesh.bin'
f = ROOT / rel

def split(b):
    v = np.frombuffer(b, '<f4', 101*101*3, 16).reshape(101, 101, 3).copy()
    n = np.frombuffer(b, '<f4', 101*101*3, 16+101*101*12).reshape(101, 101, 3).copy()
    return b[:16], v, n

hb, vb, nb = split(subprocess.check_output(['git', 'show', f'{BASE}:{rel}'], cwd=ROOT))
subprocess.run(['python', 'pipeline/pilots/sardinero_shore.py'], cwd=ROOT, check=True, capture_output=True)
hs, vs, ns = split(f.read_bytes())          # base + Sardinero
subprocess.run(['python', 'pipeline/pilots/magdalena_shore.py'], cwd=ROOT, check=True, capture_output=True)
hm, vm, nm = split(f.read_bytes())          # base + Magdalena
ms = np.abs(vs[:, :, 1] - vb[:, :, 1]) > 1e-5
mm = np.abs(vm[:, :, 1] - vb[:, :, 1]) > 1e-5
print('Sardinero verts', int(ms.sum()), 'Magdalena verts', int(mm.sum()), 'height overlap', int((ms & mm).sum()))
assert not (ms & mm).any(), 'height overlap between passes'
vc = vb.copy(); vc[:, :, 1][ms] = vs[:, :, 1][ms]; vc[:, :, 1][mm] = vm[:, :, 1][mm]
os_ = np.abs(ns - nb).max(axis=-1) > 1e-6
om = np.abs(nm - nb).max(axis=-1) > 1e-6
print('normal overlap', int((os_ & om).sum()))
assert not (os_ & om).any(), 'normal overlap between passes'
nc = nb.copy(); nc[os_] = ns[os_]; nc[om] = nm[om]
f.write_bytes(hb + vc.astype('<f4').tobytes() + nc.astype('<f4').tobytes())
f.with_name('terrain_heightmap.bin').write_bytes(vc[:, :, 1].astype('<f4').tobytes())
print('combined c_33_13 written: total changed verts', int((vc[:, :, 1] != vb[:, :, 1]).sum()))
