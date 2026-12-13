"""Shared exact terrain cut and mesh encoding. Surface interpolation stays on the source triangle."""
import json
import struct
import numpy as np
from shapely.geometry import Point
from shapely.geometry import Polygon
try:
    from .geometry import orient_face, triangles
except ImportError:
    from geometry import orient_face, triangles


def encode_chunks(path, paths, magic, version, center):
    groups=[]
    for faces in paths:
        rows=np.asarray(faces,dtype=np.float64).reshape(-1,10)
        rows[:,:3]-=center
        v, ix=np.unique(np.round(rows,5),axis=0,return_inverse=True)
        groups.append(struct.pack('<II',len(v),ix.size)+np.asarray(v[:,:3],'<f4').tobytes()+np.asarray(v[:,3:6],'<f4').tobytes()+np.asarray(v[:,6:10],'<f4').tobytes()+np.asarray(ix,'<u4').tobytes())
    path.write_bytes(struct.pack('<4sII',magic,version,len(groups))+b''.join(groups))


def read_chunks(path, magic):
    raw=path.read_bytes(); h, ver, n=struct.unpack_from('<4sII',raw)
    assert h==magic and (h,ver,n) in [(b'GTAR',3,4),(b'GTAP',2,1)], (path,h,ver,n)
    groups=[]; off=12
    for _ in range(n):
        vc,ic=struct.unpack_from('<II',raw,off); off+=8
        v=np.frombuffer(raw,'<f4',3*vc,off).reshape(-1,3); off+=12*vc
        n=np.frombuffer(raw,'<f4',3*vc,off).reshape(-1,3); off+=12*vc
        c=np.frombuffer(raw,'<f4',4*vc,off).reshape(-1,4); off+=16*vc
        i=np.frombuffer(raw,'<u4',ic,off).reshape(-1,3); off+=4*ic
        groups.append(np.c_[v,n,c][i].astype(float))
    assert off==len(raw)
    return groups


def subface(tri, xz):
    a=tri[:,[0,2]]
    m=(a[1:]-a[0]).T
    uv=(np.linalg.inv(m) @ (xz-a[0]).T).T
    weights=np.c_[1.-uv.sum(axis=1),uv]
    if np.linalg.det((a[1:]-a[0]).T)*np.linalg.det((xz[1:]-xz[0]).T)<0:
        weights=weights[[0,2,1]]
    return weights @ tri


def clip_triangles(faces, cut_for, prefilter):
    """Clip only intersecting faces; keep untouched coordinates, normals and attributes."""
    if not len(faces):
        return faces
    coords=faces[:,:,[0,2]]
    lo=np.min(coords,axis=1); hi=np.max(coords,axis=1)
    b=prefilter.bounds
    cand=(hi[:,0]>=b[0])&(hi[:,1]>=b[1])&(lo[:,0]<=b[2])&(lo[:,1]<=b[3])
    edits=[]; keep=np.ones(len(faces),bool)
    for i in np.flatnonzero(cand):
        cut=cut_for(faces[i]); xy=coords[i]
        if cut is None: continue
        p=Polygon(xy)
        if p.area<1.e-9:
            # Drop buried old vertical skirts only when their complete projection is in the cut.
            if all(cut.covers(Point(*v)) for v in xy): keep[i]=False
            continue
        if not cut.intersects(p): continue
        rem=p.difference(cut)
        if p.area-rem.area<1.e-8: continue
        keep[i]=False
        edits.extend(subface(faces[i],v) for v in triangles(rem))
    return np.concatenate([faces[keep],np.asarray(edits).reshape(-1,3,faces.shape[-1])])


class Terrain:
    def __init__(self,path,center):
        self.center=np.asarray(center)
        raw=path.read_bytes(); assert struct.unpack_from('<4sIII',raw)==(b'GTAT',1,101,101)
        self.v=np.frombuffer(raw,'<f4',101*101*6,16).reshape(2,101,101,3).astype(float)
        self.v[0]+=center

    def point(self,xz):
        x,z=np.asarray(xz)-self.center[[0,2]]+250
        i,j=np.clip(np.floor([x/5,z/5]).astype(int),0,99)
        dx,dz=np.clip([x/5-i,z/5-j],0,1)
        h=self.v[0,j:j+2,i:i+2,1]
        return h[0,0]+((h[0,1]-h[0,0])*dx+(h[1,1]-h[0,1])*dz if dx>=dz else (h[1,0]-h[0,0])*dz+(h[1,1]-h[1,0])*dx)

    def clip(self,path,cut):
        v,n=self.v.reshape(2,-1,3); r,c=np.mgrid[:100,:100]; a=(r*101+c).ravel()
        idx=np.vstack((np.c_[a,a+1,a+102],np.c_[a,a+102,a+101]))
        faces=np.c_[v,n][idx]; faces=clip_triangles(faces,lambda f:cut,cut)
        v,ix=np.unique(np.round(faces.reshape(-1,6),6),axis=0,return_inverse=True); v[:,:3]-=self.center
        path.write_bytes(struct.pack('<4sIII',b'GTCT',1,len(v),ix.size)+np.asarray(v[:,:3],'<f4').tobytes()+np.asarray(v[:,3:],'<f4').tobytes()+np.asarray(ix,'<u4').tobytes())
        return len(faces)


def split_glb(data):
    assert data[:4]==b'glTF'; l=struct.unpack_from('<I',data,12)[0]
    return json.loads(data[20:20+l]),bytearray(data[28+l:])


class GLB:
    def __init__(self, doc=None, blob=None):
        self.d=doc if doc is not None else {'asset':{'version':'2.0'},'scene':0,'scenes':[{'nodes':[0]}],'nodes':[{'mesh':0}],'meshes':[{'primitives':[]}],'materials':[],'accessors':[],'bufferViews':[]}
        self.blob=blob if blob is not None else bytearray()

    def attr(self,data,component,kind,target):
        data=np.ascontiguousarray(data); self.blob.extend(b'\0'*((-len(self.blob))%4))
        v=self.d['bufferViews']; a=self.d['accessors']
        v.append({'buffer':0,'byteOffset':len(self.blob),'byteLength':data.nbytes,'target':target}); self.blob.extend(data.tobytes())
        info={'bufferView':len(v)-1,'componentType':component,'count':len(data),'type':kind}
        if kind=='VEC3' and target==34962:
            info.update(min=data.min(axis=0).tolist(),max=data.max(axis=0).tolist())
        a.append(info); return len(a)-1

    def read_attr(self,idx):
        a=self.d['accessors'][idx]; v=self.d['bufferViews'][a['bufferView']]; k={'SCALAR':1,'VEC2':2,'VEC3':3,'VEC4':4}[a['type']]; dtype={5126:'<f4',5125:'<u4',5123:'<u2'}[a['componentType']]
        assert 'byteStride' not in v
        return np.frombuffer(self.blob,dtype,a['count']*k,v.get('byteOffset',0)+a.get('byteOffset',0)).reshape(-1,k).copy()

    def save(self,path):
        self.blob.extend(b'\0'*((-len(self.blob))%4)); self.d['buffers']=[{'byteLength':len(self.blob)}]
        j=json.dumps(self.d,separators=(',',':')).encode(); j+=b' '*((-len(j))%4)
        path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,28+len(j)+len(self.blob),len(j),b'JSON')+j+struct.pack('<I4s',len(self.blob),b'BIN\0')+self.blob)

    def mesh(self, model):
        for name,(faces,mat) in model.items():
            if not faces: continue
            q=np.asarray(faces).reshape(-1,6)
            values,ix=np.unique(np.round(q,5),axis=0,return_inverse=True)
            pos=self.attr(values[:,:3].astype('<f4'),5126,'VEC3',34962); no=self.attr(values[:,3:6].astype('<f4'),5126,'VEC3',34962)
            ind=self.attr(ix.astype('<u4'),5125,'SCALAR',34963)
            mts=self.d['materials']; mi=len(mts); mts.append(dict(mat,name=name))
            self.d['meshes'][0]['primitives'].append({'attributes':{'POSITION':pos,'NORMAL':no},'indices':ind,'material':mi})


def trim_glb(path,cut,translation):
    """Clip flat transformed GLTF primitives, keeping their texturing/materials."""
    g=GLB(*split_glb(path.read_bytes())); removed=0
    for node in g.d['nodes']:
        if 'mesh' not in node: continue
        assert not any(k in node for k in ('matrix','translation','scale','rotation','children')), (path,node)
        for p in g.d['meshes'][node['mesh']]['primitives']:
            keys=['POSITION']+[k for k in p['attributes'] if k!='POSITION']
            arrays=[g.read_attr(p['attributes'][k]) for k in keys]
            i=g.read_attr(p['indices']).reshape(-1,3)
            vals=np.concatenate(arrays,axis=1).astype(float); vals[:,:3]+=translation
            faces=vals[i]; new=clip_triangles(faces,lambda f:cut,cut)
            if np.array_equal(faces,new): continue
            removed+=1
            vv,ix=np.unique(np.round(new.reshape(-1,vals.shape[1]),6),axis=0,return_inverse=True); vv[:,:3]-=translation
            at={}; start=0
            for k, a in zip(keys,arrays):
                n=a.shape[1]; at[k]=g.attr(vv[:,start:start+n].astype('<f4'),5126,'VEC'+str(n),34962); start+=n
            p.update(attributes=at,indices=g.attr(ix.astype('<u4'),5125,'SCALAR',34963))
    if removed:g.save(path)
    return removed
