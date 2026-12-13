"""Copy checked GTAV files into matching existing playable chunks."""
from pathlib import Path
from shutil import copyfile
import argparse
import struct

from suelo_urbano_mapa import WORLD, index


def run(data):
    cells, _, _ = index()
    pages = {}
    for path in sorted(data.glob('*.bin')):
        key = tuple(map(int, path.stem.split('_')))
        if key not in cells:
            raise ValueError('Canopy page outside playable map: '+path.name)
        raw = path.read_bytes()
        if len(raw)<8 or raw[:4]!=b'GTAV' or len(raw)!=8+24*struct.unpack_from('<I',raw,4)[0]:
            raise ValueError('Invalid canopy page: '+path.name)
        pages[key]=path
    if not pages:
        raise ValueError('Expected one or more checked canopy pages')
    for key,cell in cells.items():
        dest=WORLD/cell['dir']/'terrain_canopy.bin'
        if key in pages:
            copyfile(pages[key],dest)
        elif dest.exists():
            dest.unlink()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('data',type=Path)
    run(p.parse_args().data)
