import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from shapely import Polygon, box, union_all

from .arcen import append_major, make_shoulder, mesh_parts, probes
from .build import ASPHALT, Axis, deck_triangles
from ..marcas.parkings import RoadDeck, read_chunks
from ..tunnels.mesh_io import clip_triangles, encode_chunks


class ShoulderTest(unittest.TestCase):
    def test_appends_without_changing_original_faces(self):
        with TemporaryDirectory() as d:
            src=Path(d)/'a.bin';dst=Path(d)/'b.bin';c=np.array([500.,0.,-1000.]);
            deck=np.array(list(deck_triangles(c+[[0,2,0],[1,2,0]],c+[[0,2,2],[1,2,2]],ASPHALT)))
            extra=deck.copy();extra[:,:,0]+=1.
            encode_chunks(src,[deck,deck,deck,deck],b'GTAR',3,c)
            append_major(src,dst,extra,c)
            self.assertEqual(mesh_parts(src.read_bytes())[1:],mesh_parts(dst.read_bytes())[1:])
            prev=read_chunks(src,b'GTAR')[0];final=read_chunks(dst,b'GTAR')[0];
            self.assertTrue(np.array_equal(final[:len(prev)],prev));self.assertEqual(len(final),len(prev)+len(extra))

    def test_shoulder_seats_and_fades_outside_lane(self):
        r=Axis([[0.,2.,0.],[140.,2.,0.]]);t=Axis([[0.,2.,-10.],[140.,2.,-10.]])
        d=np.array(list(deck_triangles(np.array([[0.,2.,-3.8],[140.,2.,-3.8]]),np.array([[0.,2.,3.8],[140.,2.,3.8]]),ASPHALT)))
        dk=RoadDeck([d],box(-1,-10,141,10)); f,q,_,_,o=make_shoulder(dk,r,t)
        self.assertTrue(np.allclose(o[[0,-1],2],3.804));self.assertGreater(o[len(o)//2,2],5.4)
        region=box(0,-3.8,140,3.8); ext=clip_triangles(f,lambda _:region,region)
        u=union_all([Polygon(x[:,[0,2]]) for x in ext]); self.assertLess(region.intersection(u).area,1e-8)
        self.assertGreater(u.area,150)
        self.assertTrue(np.allclose(probes(ext[0][:,:3])[:,1],2.,atol=.022))
