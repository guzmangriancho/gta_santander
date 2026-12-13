"""Shared plan/grade geometry for authored road tunnels. Coordinates X east, Z south."""
import numpy as np
from shapely import constrained_delaunay_triangles, get_parts
from shapely.geometry import Polygon


def span(points):
    return np.r_[0., np.cumsum(np.linalg.norm(np.diff(points[:, [0, 2]], axis=0), axis=1))]


def smoothstep(t):
    t = np.clip(t, 0, 1)
    return t*t*(3-2*t)


class Track:
    def __init__(self, west, under, east, params, spec):
        self.spec = spec
        self.points = np.vstack([west[:-1], under[:-1], east])
        self.s = span(self.points)
        self.w = self.s[len(west)-1]
        self.e = self.s[len(west)+len(under)-2]
        self.wtop = self.w - params['ramp_lengths_m'][0]
        self.etop = self.e + params['ramp_lengths_m'][1]
        assert 12 < self.wtop < self.w < self.e < self.etop < self.s[-1]-12, spec['id']
        self.floor = params['floor_estimate_m']
        self.base_w = np.interp(self.wtop, self.s, self.points[:, 1])
        self.base_e = np.interp(self.etop, self.s, self.points[:, 1])

    def at(self, q):
        q = np.asarray(q)
        v = np.stack([np.interp(q, self.s, self.points[:, j]) for j in range(3)], axis=-1)
        west = self.base_w + (self.floor-self.base_w)*smoothstep((q-self.wtop)/(self.w-self.wtop))
        east = self.floor + (self.base_e-self.floor)*smoothstep((q-self.e)/(self.etop-self.e))
        v[..., 1] = np.where((q>=self.wtop)&(q<=self.etop),np.where(q<=self.w,west,np.where(q<self.e,self.floor,east)),v[..., 1])
        return v

    def sample(self, step=1.35, apron=0.):
        a,b=self.wtop-apron,self.etop+apron
        q=np.unique(np.r_[np.linspace(a,b,int(np.ceil((b-a)/step))+1), self.wtop,self.w,self.e,self.etop])
        return q,self.at(q)

    def projected_station(self, xz):
        v=self.points[:, [0,2]]; d=np.diff(v,axis=0)
        f=np.clip(np.sum((np.asarray(xz)-v[:-1])*d,axis=1)/np.maximum(np.sum(d*d,axis=1),1.e-12),0.,1.)
        near=v[:-1]+d*f[:,None]; i=np.argmin(np.sum((near-xz)**2,axis=1))
        return self.s[i]+f[i]*(self.s[i+1]-self.s[i])

    def surface(self, xz):
        s=self.projected_station(xz)
        return self.at(s)[1]


def lateral(track):
    grad=np.gradient(track[:, [0,2]],axis=0)
    grad/=np.maximum(np.linalg.norm(grad,axis=1)[:,None],1.e-12)
    return np.c_[grad[:,1], np.zeros(len(grad)), -grad[:,0]]


def strip(plan, left, right, rise=0.):
    side=lateral(plan)
    a,b=plan+side*left,plan+side*right
    a[:,1]+=rise; b[:,1]+=rise
    return a,b


def footprint(a,b):
    poly=Polygon(np.vstack([a[:, [0,2]], b[::-1, [0,2]]]))
    if not poly.is_valid:
        poly=poly.buffer(0)
    assert poly.area>0
    return poly


def triangles(poly):
    if poly.is_empty:
        return
    if poly.geom_type=='Polygon':
        for p in get_parts(constrained_delaunay_triangles(poly)):
            if p.area>1.e-10:
                yield np.asarray(p.exterior.coords)[:3]
    elif hasattr(poly,'geoms'):
        for part in poly.geoms:
            yield from triangles(part)


def orient_face(q, desired, godot=False):
    """GLTF outward winding; Godot native arrays use the opposite winding."""
    q=np.asarray(q)
    return q if (np.dot(np.cross(q[1]-q[0], q[2]-q[0]),desired)>0) != godot else q[[0,2,1]]
