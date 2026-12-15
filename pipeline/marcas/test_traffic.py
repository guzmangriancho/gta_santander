"""Geometry and evidence regressions for the local traffic pilot."""
import unittest
from types import SimpleNamespace
import numpy as np
from shapely import Polygon, Point
from .traffic import agrees_oneway, arrow_shape, board_triangles, exact_turn_tags, osm_dir_at


class TrafficCases(unittest.TestCase):
    def test_explicit_direction_required_and_no_contraflow_override(self):
        e=SimpleNamespace(way='142',direction='forward')
        self.assertFalse(agrees_oneway(e,{'142':{'tags':{}}}))
        self.assertTrue(agrees_oneway(e,{'142':{'tags':{'oneway':'yes'}}}))
        self.assertFalse(agrees_oneway(e,{'142':{'tags':{'oneway':'yes','oneway:conditional':'no @ (Mo-Fr)'}}}))
        self.assertFalse(agrees_oneway(e,{'142':{'tags':{'oneway':'yes','oneway:bicycle':'no'}}}))
        self.assertFalse(agrees_oneway(e,{'142':{'tags':{'oneway':'-1'}}}))

    def test_marked_lanes_not_inferred_from_street_class(self):
        self.assertIsNone(exact_turn_tags({'highway':'primary'},'forward','bidirectional'))
        self.assertIsNone(exact_turn_tags({'turn:lanes':'left|through'},'forward','bidirectional'))
        self.assertEqual(exact_turn_tags({'turn:lanes:forward':'left|through;right'},'forward','bidirectional'),
                         [('left',),('through','right')])

    def test_osm_way_direction_is_geometric(self):
        w={'nodes':['a','b','c']}
        nodes={k:{'p':np.asarray(p,float)} for k,p in [('a',(0,0)),('b',(12,0)),('c',(12,15))]}
        np.testing.assert_array_equal(osm_dir_at(w,nodes,np.array([8.,.4])),[1.,0.])
        np.testing.assert_array_equal(osm_dir_at(w,nodes,np.array([12.4,8.])),[0.,1.])
        self.assertIsNone(osm_dir_at(w,nodes,np.array([4.,9.])))

    def test_filled_arrows_not_mirrored_or_outside_lane(self):
        left,right=arrow_shape({'left'}),arrow_shape({'right'})
        self.assertTrue(left.covers(Point(.57,-1.15)))
        self.assertFalse(left.covers(Point(.57,1.15)))
        self.assertTrue(right.covers(Point(.57,1.15)))
        self.assertLess(right.bounds[3],1.22)
        self.assertTrue(arrow_shape({'through'}).covers(Point(1.65,0)))
        self.assertGreater(arrow_shape({'left','through'}).area,left.area)

    def test_design_facing_and_stem_stays_behind_board(self):
        for kind in ('R-101','R-1'):
            mesh=np.asarray(board_triangles(np.array([0.,0.,0.]),np.array([1.,0.]),kind))
            pole,board=mesh[:16],mesh[16:]
            self.assertLess(pole[:,:,0].max(),board[:,:,0].min())
            painted=board[board[:,0,3]>.5]
            self.assertEqual(len(painted)>0,True)
            self.assertTrue(((painted[:,:,1]>1.95)&(painted[:,:,1]<2.72)).all())


if __name__=='__main__':unittest.main()
