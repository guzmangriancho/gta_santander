"""Synthetic shape regressions; the two game sites are separate visual pilots."""
import unittest
import numpy as np
import shapely as sh
from shapely.geometry import Polygon, LineString
from .apron import plan_apron, bay_exit_template, edge_cells_on_loop


class ApronCases(unittest.TestCase):
    def setUp(self):
        self.connectors = [[LineString([(x,-32),(x,32)])] for x in (-23,23)]
        self.seeds = [-23.,-7.5,8.,23.5]

    def plan(self, lot, car=None):
        return plan_apron(lot,self.connectors,self.seeds,5.,2.5,6.05,car or {})

    def test_full_rectangle(self):
        lot=sh.box(-30,-32,30,32)
        lanes,bays,_=self.plan(lot)
        self.assertEqual(len(lanes),4)
        self.assertGreater(len(bays),60)
        quads=[Polygon(q) for q in bays]
        self.assertTrue(all(lot.covers(q) for q in quads))
        self.assertAlmostEqual(sh.union_all(quads).area,sum(q.area for q in quads),places=5)

    def test_wedge_rejects_end_turns_off_deck(self):
        lot=Polygon([(-30,-32),(30,-32),(18,32),(-30,32)])
        lanes,bays,_=self.plan(lot)
        self.assertTrue(0<len(lanes)<4)
        self.assertTrue(bays)
        self.assertTrue(all(lot.covers(Polygon(q)) for q in bays))

    def test_hole_splits_aisle_and_cannot_be_painted(self):
        hole=sh.box(-3,-9,3,-6)
        lanes,bays,_=self.plan(sh.box(-30,-32,30,32).difference(hole))
        self.assertEqual(len(lanes),3)
        self.assertTrue(all(not Polygon(q).intersects(hole) for q in bays))

    def test_disconnected_deck_cannot_get_a_through_aisle(self):
        gap=sh.box(-3,-40,3,40)
        lanes,bays,_=self.plan(sh.box(-30,-32,30,32).difference(gap))
        self.assertEqual((lanes,bays),([],[]))

    def test_perimeter_rows_follow_edge_and_leave_gate_free(self):
        corners=np.array([[-22.,-19.],[22.,-19.],[22.,19.],[-22.,19.],[-22.,-19.]])
        gate=LineString([(0.,-33.),(0.,-19.)])
        lot=sh.box(-35.,-32.,35.,32.)
        outer=edge_cells_on_loop(lot,corners,gate,6.05,2.5,5.)
        self.assertGreater(len(outer),8)
        self.assertTrue(all(lot.covers(Polygon(q)) and not Polygon(q).intersects(gate.buffer(10.)) for q in outer))
        self.assertTrue(any(abs(q[2,0]-34.9)<.12 for q in outer))
        self.assertFalse(edge_cells_on_loop(sh.box(-26.,-23.,26.,23.),corners,gate,6.05,2.5,5.))

    def test_no_stalls_for_car_that_does_not_fit(self):
        _,bays,_=self.plan(sh.box(-30,-32,30,32),{'car_length_m':5.5})
        self.assertEqual(bays,[])

    def test_narrow_aisle_rejects_occupied_neighbor_turn(self):
        self.assertIsNone(bay_exit_template(5.5,2.5,5.,4.6,1.85,4.16))
        self.assertIsNotNone(bay_exit_template(6.05,2.5,4.665,4.6,1.85,4.16))


if __name__=='__main__':
    unittest.main()
