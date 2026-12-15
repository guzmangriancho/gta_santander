import unittest
import numpy as np
from shapely import Polygon, box
from pipeline.marcas.existing_asphalt_aprons import choose_row, sections
from pipeline.marcas.street_pockets import clip_walk_faces


class ExistingAsphaltTest(unittest.TestCase):
    def test_depth_never_includes_adjacent_sidewalk(self):
        supported = box(0,0,30,4.4)
        self.assertAlmostEqual(max(sections(supported,0,30,-1,7)),4.4)

    def test_bays_and_sweeps_are_confined(self):
        strip = box(0,0,28,5.25)
        driveway = box(-10,0,39,11.5)
        bays, _ = choose_row(strip, driveway)
        self.assertGreaterEqual(len(bays),2)
        self.assertTrue(all(strip.covers(Polygon(cell)) for cell in bays))
        # A refuge across the aisle outside the footprint of the stalls:
        # painting would fit but the entry/exit template would cross it.
        refuge = box(-10,5.5,39,11.5)
        self.assertEqual(choose_row(strip, driveway.difference(refuge))[0], [])

    def test_vertical_curb_is_split_without_a_spanning_fragment(self):
        tri = np.zeros((1,3,10))
        tri[0,:,:3] = [[0,0,0],[6,0,0],[6,.15,0]]
        result = clip_walk_faces(tri,box(2,-1,4,1))
        self.assertGreater(len(result),0)
        self.assertTrue(any(t[:,0].max() <= 2 for t in result))
        self.assertTrue(any(t[:,0].min() >= 4 for t in result))
        self.assertTrue(all(t[:,0].max() <= 2 or t[:,0].min() >= 4 for t in result))


if __name__ == '__main__':
    unittest.main()
