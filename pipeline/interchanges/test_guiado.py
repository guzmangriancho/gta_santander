import unittest
from types import SimpleNamespace
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np
from shapely import STRtree

from .build import Axis
from .guiado import deck_support, edge_sections, gantry, marking_arrow, raster_rects, render, wide_dashes


class Deck:
    def at(self,p,y,max_distance,max_height_delta):
        if -1<=p[0]<=110 and -3.8<=p[1]<=6.1 and abs(y-2.)<=max_height_delta:
            return SimpleNamespace(y=2.)
        return None


class GuideTest(unittest.TestCase):
    def setUp(self):
        self.axis=Axis([[0,2,0],[110,2,0]])
        self.deck=Deck()

    def test_dashes_are_short_and_reject_missing_support(self):
        faces, stations, n = wide_dashes(self.axis,1,52,self.deck)
        self.assertEqual(len(stations),n)
        self.assertTrue(np.allclose(np.diff(stations),3.1))
        self.assertAlmostEqual(np.ptp(np.asarray(faces)[:,:,2]),.34)
        lost = SimpleNamespace(at=lambda *a,**kw: None)
        self.assertEqual(wide_dashes(self.axis,1,52,lost)[:2],([],[]))

    def test_wrong_level_not_marked(self):
        self.assertIsNone(deck_support(self.deck, np.array([[1,7,1],[2,7,1],[1,7,2]])))

    def test_arrows_do_not_change_lanes(self):
        a = marking_arrow(self.axis,40,1,1.63,False,self.deck)
        b = marking_arrow(self.axis,40,1,1.63,True,self.deck)
        self.assertTrue(a and b)
        self.assertGreater(np.ptp(np.asarray(b)[:,:,2]),np.ptp(np.asarray(a)[:,:,2]))
        width=np.abs(np.asarray(b)[:,:,2])
        self.assertLess(width.max(),3.3);self.assertGreater(width.min(),0)

    def test_edge_preserves_open_auxiliary_lane(self):
        f,r=edge_sections(self.axis,1,50,self.deck,(STRtree([]),[]))
        self.assertTrue(f)
        self.assertEqual({a['edge'] for a in r},{'outer','median'})
        self.assertTrue(all(a['start_m']>=40 for a in r if a['edge']=='outer'))

    def test_raster_rects_reproduce_mask(self):
        m=np.random.default_rng(8).integers(0,2,(13,11),dtype=bool)
        out=np.zeros_like(m,dtype=int)
        for a,b,c,d in raster_rects(m):out[b:d,a:c]+=1
        np.testing.assert_array_equal(out,m)

    def test_gantry_on_ground_and_beyond_firm(self):
        faces,r=gantry(self.axis,25,1,lambda _:1.8,self.deck,['R','X'],['2','Y'])
        self.assertGreater(len(faces),50)
        self.assertGreater(r['under_board_clearance_m'],5.2)
        self.assertLess(r['post_offsets_m'][0],-3.8)
        self.assertGreater(r['post_offsets_m'][1],6.1)

    def test_output_cannot_be_inside_an_input(self):
        with TemporaryDirectory() as t:
            p=Path(t);base=p/'base';paint=p/'paint';out=base/'preview'
            with self.assertRaises(ValueError):render(base,paint,out,{}, {})
