"""Tests that the perimeter and its access take priority over central packing."""
import unittest
import numpy as np
from shapely import box, Polygon, union_all
from .border_first import find_gate_ties, fit_center, prioritize_edges, wide_body, separate_asymmetric_banks


class BorderFirstCases(unittest.TestCase):
    def setUp(self):
        self.paved=union_all([box(0,0,74,65),box(8,-22,15,1)])
        self.body=wide_body(self.paved,np.array([37.,31.]))
        self.inset=self.body.buffer(-8.325).buffer(-4.3).buffer(4.3)
        self.loop=self.inset.exterior
        self.route=np.array([[11,0,-19],[11,0,18]])

    def test_perimeter_before_center_and_gate_clear(self):
        gates, anchors=find_gate_ties(self.paved,self.body,self.loop,[self.route],6.05,1.85)
        self.assertEqual(len(gates),1)
        outer,sweeps=prioritize_edges(self.paved,self.body,self.loop,gates,6.05,2.5,5.,{})
        self.assertGreater(len(outer),35)
        before=np.asarray(outer).copy()
        lanes,center=fit_center(self.body,self.paved,self.inset,self.loop,outer,gates,sweeps,2.5,5.,6.05,{})
        self.assertEqual(len(lanes),3)
        self.assertTrue(center)
        np.testing.assert_array_equal(before,np.asarray(outer))
        outer_region=union_all([Polygon(q) for q in outer]); inner_region=union_all([Polygon(q) for q in center])
        self.assertLess(outer_region.intersection(inner_region).area,.005)
        self.assertTrue(all(self.paved.buffer(.05).covers(Polygon(q)) for q in outer+center))
        self.assertTrue(all(Polygon(q).distance(anchors[0])>6.0 for q in outer))
        self.assertTrue(any(abs(q[2,0]-73.84)<.20 for q in outer))

    def test_short_opposing_bank_has_a_clear_seam(self):
        bay=lambda u,a,b:np.array([[u,a],[u+2.5,a],[u+2.5,b],[u,b]])
        long=[bay(2.5*i,5.,0.) for i in range(11)]
        short=[bay(2.5*i,-5.,0.) for i in range(4)]
        both=separate_asymmetric_banks(long+short,2.5,4.665)
        np.testing.assert_array_equal(both[:11],long)
        self.assertTrue(all(b[2,1]<-.31 and b[2,1]-b[1,1]>=4.665 for b in both[11:]))
        self.assertTrue(all(Polygon(a).distance(Polygon(b))>=.31 for a in both[:11] for b in both[11:]))

    def test_does_not_assume_unpaved_gate(self):
        paths,anchors=find_gate_ties(box(0,0,74,65),self.body,self.loop,[self.route],6.05,1.85)
        self.assertEqual((paths,anchors),([],[]))


if __name__=='__main__':unittest.main()
