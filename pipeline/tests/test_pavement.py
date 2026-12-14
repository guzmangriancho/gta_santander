import unittest

from shapely import GeometryCollection, box
from shapely.geometry import LineString

from pipeline.src.pavement import connector_candidates, is_paved_surface_path, partition_pavement


class PavementTopologyTest(unittest.TestCase):
    def setUp(self):
        self.line = LineString([(0, 0), (3, 0)])
        self.road = box(5, -10, 8, 10)
        self.allowed = box(-1, -2, 8, 2)
        self.empty = GeometryCollection()

    def test_material_and_grade_selection(self):
        self.assertTrue(is_paved_surface_path("footway", "paving_stones", False))
        for record in [("steps", "paving_stones", False), ("footway", "paved", True),
                       ("path", "dirt", False), ("path", None, False), ("cycleway", "asphalt", False)]:
            self.assertFalse(is_paved_surface_path(*record))

    def test_join_owns_shared_boundary_without_double_deck(self):
        links = connector_candidates([(self.line, 2.0)], [self.road], self.allowed, self.empty)
        deck = box(0, -1, 3, 1)
        real, other = partition_pavement(deck, links, self.road, box(2, -2, 6, 2), self.empty)
        self.assertAlmostEqual(real.area, 10.0)
        self.assertAlmostEqual(real.intersection(other).area, 0.0)
        self.assertAlmostEqual(real.intersection(self.road).area, 0.0)
        self.assertAlmostEqual(real.boundary.intersection(self.road.boundary).length, 2.0)

    def test_refuses_park_or_unconfirmed_ground_and_oblique_detour(self):
        for road, allowed, forbidden in [(self.road, self.allowed, box(4, -.5, 4.3, .5)),
            (self.road, box(-1, -2, 3.9, 2), self.empty),
            (box(0, 2, 5, 8), self.allowed, self.empty),
            (box(7, -10, 9, 10), self.allowed, self.empty)]:
            self.assertTrue(connector_candidates([(self.line, 2.0)], [road], allowed, forbidden).is_empty)


if __name__ == "__main__":
    unittest.main()
