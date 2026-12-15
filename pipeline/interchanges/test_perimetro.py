from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import numpy as np
from shapely import LineString, STRtree, box
from shapely.prepared import prep

from .arcen import mesh_parts
from .build import ASPHALT, deck_triangles
from .perimetro import decision, border_strip, group_bytes
from ..marcas.parkings import RoadDeck, read_chunks
from ..tunnels.mesh_io import encode_chunks


def deck(z0, z1):
    return np.array(list(deck_triangles([[0.,2.,z0],[100.,2.,z0]], [[0.,2.,z1],[100.,2.,z1]], ASPHALT)))


class PerimeterTest(unittest.TestCase):
    def test_only_detail_appended(self):
        with TemporaryDirectory() as folder:
            src=Path(folder)/'base.bin'; dst=Path(folder)/'edited.bin'; c=np.array([42.,0.,58.]); paving=deck(-3.8,3.8)
            extra=deck(3.,3.1);encode_chunks(src,[paving]*4,b'GTAR',3,c)
            dst.write_bytes(group_bytes(src,extra,c));self.assertEqual(mesh_parts(src.read_bytes())[:3],mesh_parts(dst.read_bytes())[:3]);
            prev=read_chunks(src,b'GTAR');final=read_chunks(dst,b'GTAR')
            np.testing.assert_array_equal(prev[3],final[3][:len(prev[3])]);self.assertEqual(len(final[3])-len(prev[3]),len(extra))

    def test_paint_refuses_contiguous_pavement_and_unsupported_edge(self):
        region=box(-5,-15,106,15); p=np.array([[x,2.,0.] for x in np.arange(5.,96.)]); n=np.tile([0.,0.,1.],(len(p),1));
        risk=prep(box(-5,-15,-4,-14));old=(STRtree([]),[]); e={'width_m':7.6}
        f,g,_=border_strip(e,1,p,n,RoadDeck([deck(-3.8,3.8)],region),old,risk)
        self.assertTrue(f and g); self.assertAlmostEqual(sum(x['m'] for x in g),90.)
        for outer, status in [(5.5,'continues_into_adjoining_pavement'),(3.3,'no_reliable_deck_at_edge')]:
            f,g,r=border_strip(e,1,p,n,RoadDeck([deck(-3.8,outer)],region),old,risk)
            self.assertEqual((f,g),([],[])); self.assertEqual(r[status],90)

    def test_protected_areas_take_precedence(self):
        l=LineString([(0,0),(90,0)]); island=prep(box(-1,-1,100,1)); e=dict(highway='motorway_link',structure='ground',ref='S-20',lanes=2,oneway='forward',width_m=7.6,length_m=90.)
        self.assertEqual(decision(e,'c_16_09',l,island),'protected_pilot_or_tunnel')
        self.assertEqual(decision(e,'c_15_09',l,island),'link_review')
        e.update(highway='motorway',structure='bridge');self.assertEqual(decision(e,'c_15_09',l,island),'bridge_or_tunnel')
        e.update(structure='ground');self.assertEqual(decision(e,'c_15_09',l,island),'candidate')
