import unittest

import numpy as np
from shapely import Polygon, box, polygons

from pipeline.pavement_blocks import SIDEWALK, cut, meet, transfer_cycle_faces


class SidewalkDeckTest(unittest.TestCase):
    def test_polygon_overlay_discards_zero_width_boundary(self):
        a, b = box(0., 0., 5., 5.), box(5., 0., 8., 5.)
        self.assertTrue(meet(a, b).is_empty)
        self.assertEqual(cut(a, b).area, 25.)

    def test_cycle_transfer_preserves_plane_and_partition(self):
        face = np.array([[[0., 3., 0., 0., 1., 0., .85, .77, .66, 1.],
                          [0., 3.2, 2., 0., 1., 0., .85, .77, .66, 1.],
                          [2., 3.4, 0., 0., 1., 0., .85, .77, .66, 1.]]])
        moved, rest = transfer_cycle_faces(face, box(.4,-1.,3.,3.))
        self.assertGreater(len(moved), 0)
        self.assertGreater(len(rest), 0)
        result = np.concatenate([moved, rest])
        q = result[:, :, :3]
        np.testing.assert_allclose(q[:,:,1], 3.+.20*q[:,:,0]+.10*q[:,:,2])
        self.assertAlmostEqual(sum(p.area for p in polygons(q[:,:,[0,2]])), 2., places=5)
        self.assertTrue(np.allclose(moved[:,:,6:10], SIDEWALK))
        self.assertTrue(np.allclose(rest[:,:,6:10], [.85,.77,.66,1.]))


if __name__ == '__main__':
    unittest.main()
