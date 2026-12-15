"""Regression cases at the pipeline's graph-to-road profile boundary."""
import unittest

import numpy as np

from pipeline.tunnels.portal_grade import tunnel_profiles


class Terrain:
    def sample_mesh_tri_xz_batch(self, pts):
        return np.asarray([26. + .01*x for x,_ in pts])


def fixture(xz, specs):
    nodes=[dict(x=x,z=z,layer=layer,incident_all=[],incident_ground=[]) for x,z,layer in xz]
    edges=[]; stations=[]
    for k,(a,b,structure) in enumerate(specs):
        v=np.asarray(xz[a][:2],float); w=np.asarray(xz[b][:2],float)
        s=np.linspace(0,np.linalg.norm(w-v),max(3,int(np.linalg.norm(w-v)*2)+1))
        pts=np.linspace(v,w,len(s))
        nodes[a]['incident_all'].append((k,True)); nodes[b]['incident_all'].append((k,False))
        if structure=='ground': nodes[a]['incident_ground'].append((k,True)); nodes[b]['incident_ground'].append((k,False))
        edges.append(dict(id=k,from_node=a,to_node=b,structure=structure,s_arr=s,pts_w2d=pts,oneway=True))
        stations.append(Terrain().sample_mesh_tri_xz_batch(pts))
    return tunnel_profiles(nodes,edges,stations,Terrain(),.085,4.5,72.)


class PortalTopologyTest(unittest.TestCase):
    def test_chain_spans_short_split_without_new_drop(self):
        r=fixture([(-40,0,0),(0,0,0),(0,0,-1),(8,0,-1),(180,0,-1),(180,0,0),(220,0,0)],
                  [(0,1,'ground'),(2,3,'tunnel'),(3,4,'tunnel'),(5,6,'ground')])
        self.assertAlmostEqual(r[1][0],26.085)
        self.assertAlmostEqual(r[2][-1],27.885)
        self.assertAlmostEqual(r[1][-1],r[2][0])
        self.assertLess(abs(r[2][1]-r[1][-2]),.22)
        self.assertLess(np.diff(r[1]).max(),.1)
        self.assertAlmostEqual(r[2][150],26+.01*(8+75)-4.5)

    def test_crossing_and_wrong_way_are_not_receivers(self):
        r=fixture([(0,-5,0),(0,0,0),(0,5,0),(-30,0,0),(0,0,-1),(130,0,-1)],
                  [(0,1,'ground'),(1,2,'ground'),(1,3,'ground'),(4,5,'tunnel')])
        self.assertAlmostEqual(r[3][0],21.5)
        self.assertAlmostEqual(r[3][-1],22.8)

    def test_short_path_does_not_create_abrupt_dip(self):
        r=fixture([(-30,0,0),(0,0,0),(0,0,-1),(19,0,-1),(19,0,0),(40,0,0)],
                  [(0,1,'ground'),(2,3,'tunnel'),(4,5,'ground')])
        self.assertAlmostEqual(r[1][0],26.085)
        self.assertAlmostEqual(r[1][-1],26.275)
        self.assertLess(np.max(abs(np.diff(r[1])))/.5,.13)
        self.assertLess(r[1][len(r[1])//2], 25.6)


if __name__=='__main__':unittest.main()
