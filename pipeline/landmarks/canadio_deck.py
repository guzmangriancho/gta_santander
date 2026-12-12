"""Stitch the original Cañadío GTAP deck in place, without lifting a vertex.

The neighboring 5 m and 10 m bake cells meet in T-junctions. In Cañadío
some mid-edge samples differ in height by up to 10.4 cm. Split only the
coarse polygons that straddle those samples, using the existing fine
vertices. Refuse to apply the repair to an unrecognized bake.
"""
from __future__ import annotations

import argparse
import hashlib
from pathlib import Path
import struct

DECK = Path(__file__).resolve().parents[2] / 'data/processed/world/chunks/c_29_12/pedestrian_mesh.bin'
# Face number, each edge (indices in the unmodified triangle), existing fine vertex.
SEAMS = {
    28: ((0, 1, 13), (1, 2, 30)),
    29: ((2, 0, 26),),
    38: ((0, 1, 27),),
    42: ((0, 1, 33), (1, 2, 2644)),
    43: ((1, 2, 2681),),
    57: ((2, 0, 53),),
    2823: ((0, 1, 2607),),
    2826: ((1, 2, 32),),
    2851: ((2, 0, 23),),
    2888: ((1, 2, 51),),
}
ORIGINAL = '31256c5dd2d39bd86dbf0db30ad13748642dbaceb43d7b4a1f12e45ddc106fa9'
REPAIRED = '0110260e8c2b9b61da1253ee440017bbcc827bf7c655472c4fbe030c14f64244'


def repaired(raw: bytes) -> bytes:
    assert hashlib.sha256(raw).hexdigest() == ORIGINAL, 'Bake distinto: volver a identificar las juntas.'
    magic, version, group, nvert, nindex = struct.unpack_from('<4sIIII', raw)
    assert (magic, version) == (b'GTAP', 2) and len(raw) == 20 + nvert * 40 + nindex * 4
    offset = 20 + nvert * 40
    out: list[tuple[int, int, int]] = []
    for num, original in enumerate(struct.iter_unpack('<iii', raw[offset:])):
        tris = [original]
        for ai, bi, mid in SEAMS.get(num, ()):
            a, b = original[ai], original[bi]
            for ti, tri in enumerate(tris):
                if a in tri and b in tri:
                    j = tri.index(a)
                    assert tri[(j + 1) % 3] == b
                    c = tri[(j + 2) % 3]
                    assert mid not in (a, b, c)
                    tris[ti:ti+1] = [(a, mid, c), (mid, b, c)]
                    break
            else:
                raise AssertionError((num, original, a, b))
        out.extend(tris)
    return struct.pack('<4sIIII', magic, version, group, nvert, 3 * len(out)) + raw[20:offset] + b''.join(struct.pack('<iii', *f) for f in out)


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--write', action='store_true', help='escribir la reparación si el fichero es el original')
    args = p.parse_args()
    raw = DECK.read_bytes()
    if hashlib.sha256(raw).hexdigest() == REPAIRED:
        print('Cañadío: juntas del pavimento ya cosidas.')
        return
    result = repaired(raw)
    digest = hashlib.sha256(result).hexdigest()
    assert digest == REPAIRED, f'Unexpected output: {digest}'
    if args.write:
        DECK.write_bytes(result)
    print('Cañadío: reparadas 12 uniones; vértices originales sin cambios.')


if __name__ == '__main__':
    main()
