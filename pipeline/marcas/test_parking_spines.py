import unittest

import numpy as np
import shapely as sh
from shapely import Point, box
from shapely.affinity import scale

from .parking_spines import connected_aisles, detect_ortho_rows, exterior_runs, reversal


class ParkingSpineTest(unittest.TestCase):
    def test_three_point_turn_has_both_endpoint_vehicle_footprints(self):
        swept = reversal(4.15, 4.6, 1.85)
        self.assertTrue(swept.is_valid)
        self.assertTrue(swept.covers(box(-3.6, -.925, 3.6, .925)))
        self.assertTrue(scale(swept, yfact=-1, origin=(0, 0)).covers(Point(0, 0)))
        self.assertFalse(box(-2, -2, 2, 2).covers(swept))


class NativeParkingGraphTest(unittest.TestCase):
    def state(self, edges):
        nodes={}
        for eid,((i,x,z),(j,u,v),direction,level) in enumerate(edges):
            for k,a,b in ((i,x,z),(j,u,v)):
                nodes[k]={'id':k,'is_chunk_border':False,'pos_local':[a,0,b]}
        edges=[dict(id=str(eid),global_edge_id=eid, osm_id=str(eid),structure=level,highway='service',is_shared_pedestrian=False,width_m=4.2,oneway=direction,from_node=i,to_node=j,spline_points_local=[[x,0,z],[u,0,v]]) for eid,((i,x,z),(j,u,v),direction,level) in enumerate(edges)]
        return {'synthetic':(np.zeros(3),dict(nodes=list(nodes.values()),edges=edges))}
    def measure(self,edges,paved=None):
        lot=sh.box(0,-8,30,8); paved=sh.box(-9,-8,38,8) if paved is None else paved
        return connected_aisles(self.state(edges),lot,paved)[1]
    def test_short_exit_fragment_is_connected(self):
        sg=[((0,-4,0),(1,8,0),'forward','ground'),((1,8,0),(2,29.1,0),'forward','ground'),((2,29.1,0),(3,35,0),'forward','ground')]
        self.assertEqual(self.measure(sg),dict(entrances=1,exits=1,native_route_edges=3))
    def test_no_reverse_in_one_way_or_overpass(self):
        en=((0,-4,0),(1,8,0),'forward','ground'); ex=((2,29,0),(3,35,0),'forward','ground')
        for direction,level in [('reverse','ground'),('forward','bridge')]:
            with self.subTest(direction=direction,level=level):self.assertEqual(self.measure([en,((1,8,0),(2,29,0),direction,level),ex])['native_route_edges'],0)
    def test_no_gap_or_geometric_crossing_merge(self):
        en=((0,-4,0),(1,17,0),'forward','ground'); ex=((2,17,0),(3,35,0),'forward','ground')
        self.assertEqual(self.measure([en,ex])['native_route_edges'],0)
    def test_no_unsupported_passage(self):
        road=[((0,-4,0),(1,8,0),'forward','ground'),((1,8,0),(2,29.1,0),'forward','ground'),((2,29.1,0),(3,35,0),'forward','ground')]
        self.assertEqual(self.measure(road,sh.union_all([sh.box(-8,-8,14,8),sh.box(15,-8,38,8)]))['native_route_edges'],0)


class OrthophotoRowTest(unittest.TestCase):
    def test_repeated_dividers_detected_but_blank_surface_not_guessed(self):
        from PIL import Image, ImageDraw
        photo=Image.new('RGB',(600,600),(101,101,101))
        routes=[dict(edge='native',way='osm-way',width=4.2,oneway='forward',coords=[[-20,0,0],[20,0,0]])]
        self.assertEqual(detect_ortho_rows(photo,(0,0),60,routes),[])
        d=ImageDraw.Draw(photo)
        for x in np.arange(-14.,15.,2.6):
            k=round(300+x*10)
            d.line((k,323,k,372),fill=(219,219,219),width=2)
        observed=detect_ortho_rows(photo,(0,0),60,routes)
        self.assertTrue(any(r['side']==1 and abs(r['pitch']-2.6)<.11 for r in observed))
        self.assertFalse(any(r['side']==-1 for r in observed))

    def test_exterior_row_cannot_bridge_undetected_divider(self):
        lot=sh.box(0,0,25,12)
        records=[dict(way='axis',why='candidate_full_native_sweep',corners=[[x,6.7],[x+2.6,6.7],[x+2.6,11.7],[x,11.7]]) for x in (2.6,5.2,7.8,10.4)]
        self.assertEqual([len(g) for g in exterior_runs(lot,records)],[4])
        self.assertEqual(exterior_runs(lot,[records[0],*records[2:]]),[])
        for r in records:
            r['corners']=(np.asarray(r['corners'])-[0,3.]).tolist()
        self.assertEqual(exterior_runs(lot,records),[])

if __name__ == '__main__':
    unittest.main()
