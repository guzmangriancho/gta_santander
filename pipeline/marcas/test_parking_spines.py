import unittest

from shapely import Point, box
from shapely.affinity import scale

from .parking_spines import reversal


class ParkingSpineTest(unittest.TestCase):
    def test_three_point_turn_has_both_endpoint_vehicle_footprints(self):
        swept = reversal(4.15, 4.6, 1.85)
        self.assertTrue(swept.is_valid)
        self.assertTrue(swept.covers(box(-3.6, -.925, 3.6, .925)))
        self.assertTrue(scale(swept, yfact=-1, origin=(0, 0)).covers(Point(0, 0)))
        self.assertFalse(box(-2, -2, 2, 2).covers(swept))


if __name__ == '__main__':
    unittest.main()
