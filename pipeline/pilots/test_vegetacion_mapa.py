"""Small deterministic tests for real-evidence gates and actual terrain triangles."""
import unittest
import numpy as np
from vegetacion_mapa import safe_coverage, triangle


class CanopyEvidence(unittest.TestCase):
    def test_wooded_shadow_needs_surrounding_evidence(self):
        h=np.full((40,40),9,dtype=np.int16)
        surface=np.full_like(h,12)
        colors=np.empty((40,40,3),dtype=np.float32)
        colors[:]=[70,88,50]
        colors[12:25,12:25]=[47,45,43]
        forbidden=np.zeros(h.shape,bool)
        forbidden[13,13]=True
        _,_,result,_,_=safe_coverage(h,colors,surface,forbidden)
        self.assertTrue(result[15,15])
        self.assertFalse(result[18,18])
        self.assertFalse(result[13,13])

    def test_empty_water_no_data_and_shadow_only_do_not_seed(self):
        a=np.zeros((30,30),np.int16)
        expected=np.full((30,30),15,np.int16)
        color=np.tile([[61.,84.,52.]],(30,30,1))
        no=np.zeros(a.shape,bool)
        for height,ground,rgb in [(a,expected,color),(expected,a,color),(-9999+0*a,expected,color),
                (expected,expected,np.tile([[56.,56.,56.]],(30,30,1)))]:
            self.assertFalse(safe_coverage(height,rgb,ground,no)[2].any())

    def test_split_is_not_bilinear(self):
        h=np.array([[3.,3.],[3.,11.]])
        self.assertEqual(triangle(h,2.5,2.5,5.),7.)
        self.assertEqual(triangle(h,3.75,1.25,5.),5.)
        self.assertEqual(triangle(h,1.25,3.75,5.),5.)


if __name__=='__main__':
    unittest.main()
