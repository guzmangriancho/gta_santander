"""Geometry and evidence regressions for the local traffic pilot."""
import unittest
from types import SimpleNamespace
import numpy as np
from shapely import Polygon, Point, box
from .traffic import (agrees_oneway, arrow_shape, board_triangles, exact_turn_tags, glyphs,
                      ground_shape, is_rightmost, osm_dir_at, paint_priority_approaches,
                      painted_priority_evidence, priority_evidence, RoadEdge, world_from_pnoa)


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


class ProceduralPriorityCases(unittest.TestCase):
    def scenario(self, kind='stop', side='backward', marked=True, lanes_too=False, broken_link=False,
                 restricted=False, obstacle=None, conflicting=False, oneway='bidirectional'):
        nodes={'a':{'p':np.array([0.,0.])}, 'b':{'p':np.array([30.,0.])},
               's':{'p':np.array([6. if side=='backward' else 24.,0.]),'tags':{
                    'highway':kind,'direction':side,**({'traffic_sign':'ES:R2' if kind=='stop' else 'ES:R1'} if marked else {})}}}
        ways={'123':{'nodes':['a','s','b'],'tags':{'highway':'residential',**({'access':'private'} if restricted else {})}}}
        linked={'s':[('123',1)]}
        if conflicting:
            nodes['s2']={'p':np.array([7.,0.]),'tags':{'highway':'give_way','direction':side,'traffic_sign':'ES:R1'}}
            ways['123']['nodes'].insert(2,'s2'); linked['s2']=[('123',2)]
        p=np.array([[0.,0.,0.],[30.,0.,0.]]); j={'is_intersection':True,'is_chunk_border':False}
        e=RoadEdge('tile',dict(osm_id='123',global_edge_id=121,oneway=oneway,id='main'),p,j,j)
        k=RoadEdge('tile',dict(osm_id='456',global_edge_id=122,oneway='bidirectional',id='cross'),p,j,j)
        y=3.8
        lanes=[{'lane_id':'forward','edge_id':121,'direction':'forward','width_m':y,'from_node_global':100,'to_node_global':101,
                'points_local':[[3.,.0,+1.9],[27.,.0,+1.9]]},
               {'lane_id':'backward','edge_id':121,'direction':'backward','width_m':y,'from_node_global':101,'to_node_global':100,
                'points_local':[[27.,.0,-1.9],[3.,.0,-1.9]]},
               {'lane_id':'other','edge_id':122,'direction':'forward','width_m':y,'from_node_global':100 if side=='backward' else 101,
                'to_node_global':102,'points_local':[[0.,.0,0.],[17.,.0,13.]]}]
        e.record['is_roundabout']=False
        if lanes_too: lanes.append({**lanes[0 if side=='forward' else 1],'lane_id':'parallel'})
        link=dict(from_lane_id=side,to_lane_id='other',junction_degree=3,
                  junction_node_id=100 if side=='backward' else 101,turn_type='right')
        lane_data={'lanes':lanes,'connectors':[] if broken_link else [link]}
        pen=SimpleNamespace(marks=[],y=lambda _,z:0.015)
        out,audit=paint_priority_approaches(np.zeros(3),[e,k],lane_data,ways,nodes,linked,
                 box(-50,-50,50,50),box(0,-5,30,5),Polygon() if obstacle is None else obstacle,pen)
        return out,audit,pen.marks

    def test_procedure_puts_backward_stop_on_backwards_lane_only(self):
        work,audit,mesh=self.scenario()
        self.assertEqual([(p['type'],p['lane'],p['direction']) for p in work],[('M-6.3','backward','backward')])
        self.assertLess(work[0]['facing'][0],-.99)
        self.assertLess(np.asarray(mesh)[:,:,2].max(),0.)
        self.assertEqual(audit[0]['status'],'placed')

    def test_procedure_puts_yield_only_in_verified_forward_lane(self):
        work,audit,mesh=self.scenario(kind='give_way',side='forward')
        self.assertEqual([(p['type'],p['lane']) for p in work],[('M-6.5','forward')])
        self.assertGreater(np.asarray(mesh)[:,:,2].min(),0.)
        self.assertEqual(audit[0]['status'],'placed')

    def test_ambiguous_or_unsupported_has_no_paint(self):
        cases=[(dict(marked=False),'control_not_explicit_and_directed'),(dict(lanes_too=True),'multiple_lanes_no_lane_level_evidence'),
               (dict(broken_link=True),'no_legal_matching_approach'),(dict(restricted=True),'service_or_restricted_road_not_in_public_pilot'),
               (dict(obstacle=box(1,-4,12,-.1)),'no_safe_stamp_fit'),
               (dict(conflicting=True),'multiple_controls_same_lane_and_junction'),
               (dict(oneway='forward'),'no_legal_matching_approach')]
        for params,expected in cases:
            with self.subTest(params=params):
                out,audit,mesh=self.scenario(**params)
                self.assertEqual(out,[]); self.assertEqual(mesh,[])
                self.assertEqual({a['status'] for a in audit},{expected})

    def test_priority_clearance_keeps_zebra_gap_out_of_symbol(self):
        from shapely.affinity import translate
        from shapely.ops import unary_union
        zebra = unary_union([box(20.55, 1.25, 20.64, 1.60),
                             box(20.55, 2.18, 20.64, 2.55)])
        old, _, _ = self.scenario(kind='give_way', side='forward')
        original = translate(ground_shape('M-6.5').convex_hull, *np.asarray(old[0]['position'])[[0, 2]])
        self.assertTrue(original.disjoint(zebra))
        self.assertLess(original.distance(zebra), .30)
        moved, _, _ = self.scenario(kind='give_way', side='forward', obstacle=zebra)
        self.assertEqual(moved[0]['lane'], old[0]['lane'])
        shift = np.asarray(moved[0]['position'])[[0, 2]]
        self.assertGreater(translate(ground_shape('M-6.5').convex_hull, *shift).distance(zebra), .30)

    def test_paint_needs_no_side_but_refuses_unknown_direction_or_mismatched_sign(self):
        d={'highway':'stop','direction':'backward','traffic_sign':'ES:R2'}
        self.assertEqual(painted_priority_evidence(d),('M-6.3','backward'))
        for edit in ({'direction':'both'},{'traffic_sign':'ES:R1'},{'access:conditional':'yes @ (Sa)'},{'stop:all':'yes'}):
            self.assertIsNone(painted_priority_evidence({**d,**edit}))


if __name__=='__main__':unittest.main()
