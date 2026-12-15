from types import SimpleNamespace
import unittest

from shapely import STRtree

from .bifurcacion import fork_gantry,rim
from .build import Axis


class ForkTest(unittest.TestCase):
    def setUp(self):
        self.axis=Axis([[0.,2.,0.],[270.,2.,0.]])
        self.occupancy=(STRtree([]),[])

    @staticmethod
    def flat_deck(w=3.8):
        return SimpleNamespace(at=lambda p,y,*_,**__: SimpleNamespace(y=2.) if abs(p[1])<=w else None)

    def test_exterior_and_internal_edge_of_overlapping_firm(self):
        f,report=rim(self.axis,10,55.,1,3.8,self.flat_deck(),self.occupancy)
        self.assertTrue(f);self.assertAlmostEqual(report['metres'],45.)
        blocked,note=rim(self.axis,10,55.,1,3.8,self.flat_deck(6.1),self.occupancy)
        self.assertFalse(blocked);self.assertGreater(note['station_segments']['another paved branch continues beyond the line'],60)

    def test_fork_rejects_wrong_handed_sign(self):
        l=Axis([[270.,2.,0.],[570.,2.,-10.]])
        r=Axis([[270.,2.,0.],[570.,2.,10.]])
        faces,stats=fork_gantry(self.axis,l,r,{'left':'S-20','right':'S-30'},SimpleNamespace(point=lambda _:1.85),self.flat_deck())
        self.assertTrue(faces);self.assertGreater(stats['branch_separation_right_m'],3.)
        with self.assertRaises(ValueError):fork_gantry(self.axis,r,l,{},SimpleNamespace(point=lambda _:1.85),self.flat_deck())
