"""Run: python -m unittest pipeline.tunnels.test_geometry"""
import copy
import json
from pathlib import Path
import unittest

import numpy as np

from .build import Tunnel
from .geometry import Track


class TunnelGeometryTest(unittest.TestCase):
    def test_profile_continuous_at_each_anchor(self):
        west = np.array([[-130., 5., 2.], [0., 4., 0.]])
        under = np.array([[0., 0., 0.], [100., 0., 8.]])
        east = np.array([[100., 4., 8.], [231., 4., 7.]])
        p = {'ramp_lengths_m':[68,75], 'floor_estimate_m':-1.1}
        t = Track(west,under,east,p,{'id':'synthetic'})
        for s in (t.wtop,t.w,t.e,t.etop):
            self.assertLess(abs(t.at(s+1.e-5)[1]-t.at(s-1.e-5)[1]),.0001)
        self.assertAlmostEqual(t.at((t.w+t.e)*.5)[1],-1.1)

    def test_site_parameters_alone_change_portal_rim_and_profile(self):
        site = Path(__file__).parent/'sites/centro_botin.json'
        params = json.loads(site.read_text())
        base = Path(__file__).resolve().parents[2]
        standard = Tunnel(params,base)
        adjusted = copy.deepcopy(params)
        adjusted['portal_rim_pixels'][0]['cap_depth_m']+=1.
        adjusted['floor_estimate_m']-=.2
        tuned = Tunnel(adjusted,base)
        self.assertGreater(tuned.rims[0][3].area-standard.rims[0][3].area,5.)
        self.assertLess(tuned.rims[1][3].symmetric_difference(standard.rims[1][3]).area,.0001)
        s=(standard.tracks[0].w+standard.tracks[0].e)*.5
        self.assertAlmostEqual(standard.tracks[0].at(s)[1]-.2,tuned.tracks[0].at(s)[1])


if __name__=='__main__':
    unittest.main()
