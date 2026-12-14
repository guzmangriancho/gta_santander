"""Repair mapped Virgen del Mar footbridge, via the existing GTAP layer.

The peninsula, beach and chapel are explicitly out of scope here. Width and
appearance are estimated from orthophoto and ground photos. This is a game
asset, not a surveyed or structural reconstruction.
"""
from pathlib import Path
import json
import struct
import subprocess

import numpy as np
from scipy.sparse import coo_matrix
from scipy.sparse.csgraph import connected_components
from shapely.geometry import LineString

ROOT=Path(__file__).resolve().parents[2]
WORLD=ROOT/'data/processed/world'
CHUNK='c_17_15'
SRC='23c193e6e90e86f52ba959a99818f418857a4cc4'
CENTER=np.array(next(r['center_world_xz'] for r in json.loads((WORLD/'world_index.json').read_text())['chunks'] if r['id']==CHUNK))
FILE=WORLD/'chunks'/CHUNK/'pedestrian_mesh.bin'
# Mainland approach and island landing extend the unrounded OSM centerline.
MAPPED=[(-6124.,-1713.),(-6117.429,-1718.6),(-6115.578,-1721.535),
                 (-6111.101,-1726.475),(-6103.296,-1733.379),(-6105.64,-1778.854),
                 (-6107.79,-1785.174),(-6108.70,-1790.05)]

def rounded_axis(arr):
    pts=np.array(arr); out=[pts[0]]
    for a,b,c in zip(pts[:-2],pts[1:-1],pts[2:]):
        ba,bc=a-b,c-b; da,dc=np.linalg.norm(ba),np.linalg.norm(bc)
        u=b+ba*min(2.1,da*.32)/da; v=b+bc*min(2.1,dc*.32)/dc
        for t in np.linspace(0,1,16):
            out.append((1-t)**2*u+2*t*(1-t)*b+t*t*v)
    return LineString(out+[pts[-1]])

AXIS=rounded_axis(MAPPED)
STONE=(.51,.469,.407,1.)
DECK=(.62,.582,.525,1.)
IRON=(.235,.244,.25,1.)


def build():
    raw=subprocess.check_output(['git','show',f'{SRC}:{FILE.relative_to(ROOT)}'],cwd=ROOT)
    magic,version,groups,n,k=struct.unpack_from('<4s4I',raw)
    assert (magic,version)==(b'GTAP',2)
    verts=np.frombuffer(raw,'<f4',n*3,20).reshape(n,3).copy()
    norms=np.frombuffer(raw,'<f4',n*3,20+n*12).reshape(n,3).copy()
    cols=np.frombuffer(raw,'<f4',n*4,20+n*24).reshape(n,4).copy()
    tris=np.frombuffer(raw,'<u4',k,20+n*40).reshape(-1,3).copy()
    edges=tris[:,[0,1,1,2,2,0]].reshape(-1,2)
    _,g=connected_components(coo_matrix((np.ones(len(edges)),(edges[:,0],edges[:,1])),shape=(n,n)),directed=False)
    # Only the original broken deck and its duplicated railing sides.
    bad=np.isin(g[tris[:,0]], [20,21,22]); assert bad.sum()==30
    keep_tri=tris[~bad]; keep=np.unique(keep_tri); mapping=np.full(n,-1); mapping[keep]=np.arange(len(keep))
    vp,nm,cl,tri=list(verts[keep]),list(norms[keep]),list(cols[keep]),list(mapping[keep_tri])

    def quad(a,b,c,d,color,up=None):
        # Godot's front face is clockwise. Flip only when a reference is given.
        ps=np.array([a,b,c,d]); normal=np.cross(ps[2]-ps[0],ps[1]-ps[0]); normal/=np.linalg.norm(normal)
        if up is not None and np.dot(up,normal)<0:
            ps=ps[[0,3,2,1]]; normal=-normal
        i=len(vp)
        ps[:,[0,2]]-=CENTER
        vp.extend(ps);nm.extend([normal]*4);cl.extend([color]*4);tri.extend(([i,i+1,i+2],[i,i+2,i+3]))

    def box(x0,x1,y0,y1,z0,z1,color):
        a=np.array((x0,y0,z0));b=np.array((x1,y0,z0));c=np.array((x1,y0,z1));d=np.array((x0,y0,z1));u=np.array([0,y1-y0,0]);
        quad(a+u,b+u,c+u,d+u,color,[0,1,0]);quad(a,b,c,d,color,[0,-1,0]);
        quad(a,a+u,b+u,b,color,[0,0,-1]);quad(c,c+u,d+u,d,color,[0,0,1]);quad(d,d+u,a+u,a,color,[-1,0,0]);quad(b,b+u,c+u,c,color,[1,0,0]);

    def pos(s,l=0.,h=0.):
        a=AXIS.interpolate(s); before=AXIS.interpolate(max(0.,s-.7)); after=AXIS.interpolate(min(AXIS.length,s+.7))
        dx,dz=after.x-before.x,after.y-before.y; norm=np.hypot(dx,dz)
        alt=np.interp(s,[0,8,15,28,56,74,81,AXIS.length],[6.62,6.71,6.78,6.91,6.87,6.66,6.61,6.93])
        return np.array([a.x-dz*l/norm,alt+h,a.y+dx*l/norm])

    section=np.linspace(0,AXIS.length,181)
    for aa,bb in zip(section[:-1],section[1:]):
        quad(pos(aa,-1.65),pos(bb,-1.65),pos(bb,1.65),pos(aa,1.65),DECK,[0,1,0]);
        quad(pos(aa,-1.65,-.42),pos(bb,-1.65,-.42),pos(bb,1.65,-.42),pos(aa,1.65,-.42),STONE,[0,-1,0]);
        for w in [-1.65,1.65]:
            outward=pos(aa,w)-pos(aa)
            quad(pos(aa,w,-.42),pos(bb,w,-.42),pos(bb,w),pos(aa,w),STONE,outward)
            # Double-sided narrow rails with gaps below for the water view.
            if 5.<aa<AXIS.length-4.:
                for h in [.96, .19]:
                    points=[pos(aa,w,h),pos(bb,w,h),pos(bb,w,h+.05),pos(aa,w,h+.05)]
                    quad(*points,IRON,outward);quad(*points,IRON,-outward)
    for s in np.arange(6.,AXIS.length-5.,.32):
        for w in [-1.65,1.65]:
            x,y,z=pos(s,w); box(x-.024,x+.024,y+.02,y+1.0,z-.024,z+.024,IRON)
    for s,d in [(35.,1.60),(70.,1.25)]:
        x,y,z=pos(s); box(x-2.,x+2.,-1.15,y-.39,z-d*.5,z+d*.5,STONE)
    FILE.write_bytes(struct.pack('<4s4I',magic,version,groups,len(vp),len(tri)*3)+
                     b''.join(np.asarray(a,d).tobytes() for a,d in [(vp,'<f4'),(nm,'<f4'),(cl,'<f4'),(tri,'<u4')]))
    print(f'Preserved {len(keep_tri)} native triangles; bridge route {AXIS.length:.1f} m')

if __name__=='__main__':
    build()
