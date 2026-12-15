"""Run: python -m unittest pipeline.tunnels.test_portal_grade"""
import unittest

import numpy as np
from shapely import box

from .portal_grade import RoadDeck, fit_row, provisional_portal_profile

UP = (0., 1., 0.)


def face(a, b, c):
    v = np.array([a, b, c], float)
    n = np.cross(v[1]-v[0], v[2]-v[0]); n /= np.linalg.norm(n)
    if n[1] < 0: n = -n   # test faces model upward deck surfaces
    rgba = (.24, .245, .255, 1.)
    return np.c_[v, [n]*3, [rgba]*3]


def flat_deck(y0, slope_x=0., slope_z=0.):
    # Two 40x40 m triangles centered on the origin, all with asphalt alpha.
    s = 20.
    a = face((-s, y0 - s*slope_x - s*slope_z, -s), (s, y0 + s*slope_x - s*slope_z, -s), (s, y0 + s*slope_x + s*slope_z, s))
    b = face((-s, y0 - s*slope_x - s*slope_z, -s), (s, y0 + s*slope_x + s*slope_z, s), (-s, y0 - s*slope_x + s*slope_z, s))
    return RoadDeck([np.stack([a, b])], box(-s, -s, s, s))


class RoadDeckTest(unittest.TestCase):
    def test_barycentric_height_and_gradient(self):
        deck = flat_deck(12.0, slope_x=0.04)
        hit = deck.at(np.array([3.0, -2.0]), 12.12)
        self.assertAlmostEqual(hit.y, 12.12, places=6)
        self.assertAlmostEqual(hit.gradient_xz[0], 0.04, places=6)
        self.assertAlmostEqual(hit.gradient_xz[1], 0.0, places=6)

    def test_rejects_height_mismatch_and_far_geometry(self):
        deck = flat_deck(12.0)
        self.assertIsNone(deck.at(np.array([0.0, 0.0]), 16.4))
        self.assertIsNone(deck.at(np.array([45.0, 0.0]), 12.0))

    def test_ignores_vertical_and_steep_faces(self):
        # Retaining walls and cut slopes are not receiving asphalt.
        wall = face((-20, 8., -20), (20, 8., -20), (20, 16., -20))
        wall[:, 4] = 0.02  # nearly horizontal normal component: vertical quad
        deck = RoadDeck([np.stack([wall])], box(-25, -25, 25, 25))
        self.assertIsNone(deck.at(np.array([0.0, -20.0]), 12.0, max_distance=2.0))


class FitRowTest(unittest.TestCase):
    def test_exact_height_and_tangent_at_both_ties(self):
        # Ramp descends northward; receiving decks have their own grades.
        q = np.arange(0., 80., .5)
        xz = np.c_[q * 0.0, q]           # straight along +z
        y = 12.0 - 0.06 * q              # -6% ramp
        row = np.c_[xz[:, :1], y, xz[:, 1:]]
        faces = []
        for sign, s0 in ((0, -20.), (1, 60.)):
            s = 20.
            g = 0.02 if sign == 0 else -0.015   # receiving gradient along z
            base_y = 12.8 if sign == 0 else 12.0 - .06*79.5 + .35
            def pt(x, z): return (x, base_y + g*(z - (s0 + 20.*sign)), z)
            faces.append(face(pt(-s, s0), pt(s, s0), pt(s, s0 + 40.*(1 if sign==0 else 1))))
            faces.append(face(pt(-s, s0), pt(s, s0), pt(-s, s0 + 40.)))
        deck = RoadDeck([np.stack(faces)], box(-25, -25, 25, 125))
        fitted = fit_row(q, row, deck, blend=18., required=True, tolerance=.9)
        for end, near, dq_grade in ((0, 1, 0.02), (-1, -2, -0.015)):
            self.assertLess(abs(fitted[end,1] - deck.at(row[end,[0,2]], row[end,1]).y), 1e-9)
            slope_q = (fitted[near,1]-fitted[end,1]) / (q[near]-q[end])
            # tangent at the tie equals the receiving plane gradient along the row
            self.assertAlmostEqual(slope_q, dq_grade, delta=.01)
        # Blend dies out inboard: centre of the row keeps the design grade.
        mid = np.s_[50:110]
        self.assertLess(np.max(np.abs(fitted[mid,1] - row[mid,1])), .02)

    def test_required_tie_fails_loud_without_receiver(self):
        q = np.arange(0., 30., 1.)
        row = np.c_[np.zeros_like(q), 8.0 - .05*q, q]
        deck = flat_deck(20.0)  # far above the ramp: no valid receiver
        with self.assertRaises(ValueError):
            fit_row(q, row, deck, blend=10., required=True)

    def test_crossfall_row_offsets_fit_independently(self):
        q = np.arange(0., 19., .5)
        row = np.c_[np.full_like(q, 3.0), 10.0 - .04*q, q]
        deck = flat_deck(9.2, slope_x=0.03)
        fitted = fit_row(q, row, deck, blend=12., required=True, tolerance=4.0, height_window=2.5)
        hit = deck.at(row[0,[0,2]], row[0,1], max_distance=4.0, max_height_delta=2.5)
        self.assertAlmostEqual(fitted[0,1], hit.y, places=8)


class ProvisionalProfileTest(unittest.TestCase):
    def test_no_anchor_keeps_raw_offset_profile(self):
        s = np.linspace(0, 100, 21); raw = np.full_like(s, 30.)
        out = provisional_portal_profile(s, raw, None, None, offset=4.5)
        np.testing.assert_allclose(out, raw - 4.5)

    def test_single_anchor_rises_from_design_floor(self):
        s = np.linspace(0, 100, 101); raw = np.full_like(s, 30.)
        out = provisional_portal_profile(s, raw, (29.6, 0.01), None, transition=40., offset=4.5)
        self.assertAlmostEqual(out[0], 29.6, places=8)
        self.assertAlmostEqual(out[-1], 25.5, places=6)   # far end keeps offset
        d = np.gradient(out, s)
        self.assertLess(np.max(np.abs(np.diff(d))), .02)  # no kink: no ramp jerk

    def test_two_anchors_meet_both_ends(self):
        s = np.linspace(0, 120, 241); raw = 28. + .02*s
        out = provisional_portal_profile(s, raw, (30.1, -.03), (26.4, .05), transition=50., offset=4.5)
        self.assertAlmostEqual(out[0], 30.1, places=8)
        self.assertAlmostEqual(out[-1], 26.4, places=8)
        self.assertGreater(out[60] , raw[60] - 4.5 - 1e-6)  # middle rises toward the ties
        np.testing.assert_array_less(np.abs(np.diff(np.gradient(out, s))), .02)


if __name__ == '__main__':
    unittest.main()
