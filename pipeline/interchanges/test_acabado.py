import unittest
from types import SimpleNamespace

import numpy as np
from shapely import LineString, STRtree, box

from .acabado import PAINT_RISE, guardrail, runs, sample_strip, strip_faces
from .build import Axis


class SyntheticDeck:
    def at(self,p,y,max_distance,max_height_delta):
        if not (0 <= p[0] <= 110 and -3.8 <= p[1] <= 3.8):
            return None
        return SimpleNamespace(y=2.) if abs(y-2.)<max_height_delta else None


class MotorwayFinishTest(unittest.TestCase):
    def setUp(self):
        self.axis = Axis([[0,2,0],[110,2,0]])
        self.other = Axis([[110,2,16],[0,2,16]])
        self.bounds = box(-5,-12,120,25)
        self.terrain = SimpleNamespace(point=lambda p: 1.8)

    def test_sampling_uses_native_height_and_rejects_another_level(self):
        deck=SyntheticDeck()
        a,b=np.array([[5,2.55,3.4],[5,2.55,3.56]])
        np.testing.assert_allclose(sample_strip(deck,a,b)[:,1],2.+PAINT_RISE)
        self.assertIsNone(sample_strip(deck,a+[0,4,0],b+[0,4,0]))
        self.assertIsNone(sample_strip(deck,a+[0,0,.7],b+[0,0,.7]))

    def test_runs_separate_unsafe_gaps(self):
        self.assertEqual(list(runs([True,True,False,True,False,False,True])),[(0,2),(3,4),(6,7)])

    def test_strip_does_not_cross_native_paint_but_allows_a_different_level(self):
        p=box(39,3.4,43,3.65)
        for height,expected in [(2.,True),(8.2,False)]:
            _,_,why,accepted=strip_faces(self.axis,10,105,-3.53,.15,SyntheticDeck(),self.bounds,(STRtree([p]),[height]))
            self.assertEqual('existing_paint' in why,expected)
            self.assertEqual(any(a<41<b for a,b in accepted),not expected)

    def test_guardrail_occurs_only_in_separated_median(self):
        bridge=LineString([(55,-15),(55,25)])
        tris,length,posts,why,interval=guardrail(self.axis,self.other,7,103,self.terrain,SyntheticDeck(),self.bounds,bridge)
        self.assertGreater(length,50);self.assertGreater(posts,10);self.assertEqual(len(interval),2)
        self.assertTrue(all(not (a<55<b) for a,b in interval))
        self.assertTrue(np.asarray(tris)[:,:,2].min()>4.5)
        near=Axis([[110,2,9],[0,2,9]])
        self.assertEqual(guardrail(self.axis,near,7,103,self.terrain,SyntheticDeck(),self.bounds,bridge)[1],0)
