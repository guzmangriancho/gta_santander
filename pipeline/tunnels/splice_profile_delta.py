"""Splice an authored profile revision onto current GTAR without replacing unrelated edits.

Inputs are two outputs of the same generator and clean authoring base. Abort
if each exact old triangle that must be removed is not present in the live
mesh. Unchanged binary groups remain byte for byte; only write to a preview.
"""
import argparse
from collections import Counter
from pathlib import Path
import numpy as np
from pipeline.tunnels.mesh_io import read_chunks,encode_chunks
from pipeline.interchanges.arcen import mesh_parts
parser = argparse.ArgumentParser(description=__doc__)
parser.add_argument('--reference', type=Path, required=True)
parser.add_argument('--modified', type=Path, required=True)
parser.add_argument('--root', type=Path, required=True)
parser.add_argument('--out', type=Path, required=True)
parser.add_argument('chunks', nargs='+')
args = parser.parse_args()
A, B, root, C = (getattr(args,k).resolve() for k in ('reference','modified','root','out'))
if C.is_relative_to(root) or C.is_relative_to(A) or C.is_relative_to(B):
 parser.error('write to a separate preview directory')
import re
if any(not re.fullmatch(r'c_[0-9]{2}_[0-9]{2}', c) for c in args.chunks):
 parser.error('invalid chunk')
C.mkdir(exist_ok=False,parents=True)
for name in args.chunks:
 p=Path('data/processed/world/chunks')/name/'roads_mesh.bin'
 aa,bb,cc=[read_chunks(path,b'GTAR') for path in (A/p,B/p,root/p)]
 base=mesh_parts((root/p).read_bytes()); merged=[]; flags=[]
 for i,(a,b,c) in enumerate(zip(aa,bb,cc)):
  if np.array_equal(a,b): merged.append(c);flags.append(False);continue
  # GTAR triangles can be reindexed by later paint-only commits. Match exact
  # oriented per-vertex XYZ, normals, and material values, not file indices.
  keys=lambda f:[t.tobytes() for t in f.astype('<f4')]
  ka,kb,kc=map(keys,(a,b,c)); ca,cb,ccount=map(Counter,(ka,kb,kc)); remove,add=ca-cb,cb-ca
  absent=remove-ccount
  print(name,i,'remove',sum(remove.values()),'add',sum(add.values()),'absent',sum(absent.values()))
  assert not absent, 'Do not replace intervening authored road work where old exact geometry differs'
  keep=[]; extra=[]
  for j,k in enumerate(kc):
   if remove[k]:remove[k]-=1
   else: keep.append(j)
  for j,k in enumerate(kb):
   if add[k]:add[k]-=1;extra.append(j)
  merged.append(np.concatenate((c[keep],b[extra]))); flags.append(True)
 tmp=C/(name+'-tmp'); encode_chunks(tmp,merged,b'GTAR',3,np.zeros(3)); enc=mesh_parts(tmp.read_bytes())
 out=C/p;out.parent.mkdir(parents=True,exist_ok=True);out.write_bytes((root/p).read_bytes()[:12]+b''.join(enc[i] if f else base[i] for i,f in enumerate(flags)))
 for new,keep,expected in zip(mesh_parts(out.read_bytes()),flags,base):
  if not keep:assert new==expected
