"""Geometry and evidence regressions for the local traffic pilot."""
import unittest
from types import SimpleNamespace
import numpy as np
from shapely import Polygon, Point
from .traffic import (agrees_oneway, arrow_shape, board_triangles, exact_turn_tags, glyphs,
                      ground_shape, is_rightmost, osm_dir_at, priority_evidence, world_from_pnoa)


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

    def test_stop_evidence_cannot_be_a_generic_stop_node(self):
        self.assertIsNone(priority_evidence({'highway':'stop','direction':'forward'}))
        stop=dict(highway='stop',direction='backward',side='right',traffic_sign='ES:R2')
        self.assertEqual(priority_evidence(stop),('R-2','backward','left'))
        self.assertIsNone(priority_evidence({**stop,'side':'down'}))
        self.assertIsNone(priority_evidence({**stop,'traffic_sign':'ES:R1'}))
        letters=glyphs('STOP')
        self.assertTrue(letters.is_valid)
        self.assertEqual(len(letters.geoms),4)

    def test_measured_ground_shapes(self):
        triangle=ground_shape('M-6.5')
        self.assertTrue(triangle.covers(Point(-1.55,0.)))
        self.assertFalse(triangle.covers(Point(0.,0.)))
        self.assertEqual(len(ground_shape('M-6.3').geoms),4)
        self.assertGreater(ground_shape('BUS-PSV').area,ground_shape('M-6.3').area)
        self.assertIsNotNone(world_from_pnoa([435100,4812000,435200,4812100],[500,500],[250,250]))
        np.testing.assert_array_equal(world_from_pnoa([435100,4812000,435200,4812100],
                                                        [500,500],[250,250]),[-42.,390.])
        with self.assertRaises(ValueError): world_from_pnoa([0,0,1,1],[1,1],[2,2])

    def test_bus_rightmost_is_geometric_not_lane_index(self):
        lanes=[dict(lane_id=k,points_local=[[0.,0.,z],[11.,0.,z]]) for k,z in (('l',-3.),('r',3.))]
        self.assertFalse(is_rightmost(lanes[0],lanes,np.zeros(3),np.array([5.,0.,-3.]),np.array([1.,0.])))
        self.assertTrue(is_rightmost(lanes[1],lanes,np.zeros(3),np.array([5.,0.,3.]),np.array([1.,0.])))

    def test_design_facing_and_stem_stays_behind_board(self):
        for kind in ('R-101','R-1','R-2'):
            mesh=np.asarray(board_triangles(np.array([0.,0.,0.]),np.array([1.,0.]),kind))
            pole,board=mesh[:16],mesh[16:]
            self.assertLess(pole[:,:,0].max(),board[:,:,0].min())
            painted=board[board[:,0,3]>.5]
            self.assertEqual(len(painted)>0,True)
            self.assertTrue(((painted[:,:,1]>1.95)&(painted[:,:,1]<2.75)).all())


if __name__=='__main__':unittest.main()
