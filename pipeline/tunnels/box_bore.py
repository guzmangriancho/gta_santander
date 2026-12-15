"""Rectangular urban tunnels: paired road receivers, open cuts, retained roof surface.

Run with a pristine source and separate staged output tree. No global rebuild.
Site stations are measured along OSM axes; profile anchors are game estimates.
"""
import argparse
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely import MultiPoint, Point, box
from shapely.ops import unary_union

from .bore import cut_existing_contour
from .build import ASPHALT, UP, Model, clip_new, deck_triangles, read, save
from .geometry import footprint, span
from .mesh_io import GLB, Terrain, clip_triangles, encode_chunks, read_chunks
from .portal_grade import RoadDeck, fit_row, quintic

WORLD = Path('data/processed/world')


class TunnelModel(Model):
    """Use the game's brick texture on the continuous Burgos wall surface."""
    def __init__(self, origin, textures):
        super().__init__(origin)
        self.textures=textures

    def write(self, p, exclude=(), visual=True):
        g=GLB()
        g.mesh({k:v for k,v in self.rows.items() if k not in exclude})
        if visual and self.textures:
            g.d['images']=[]; g.d['textures']=[]
            g.d['samplers']=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]
            for blob in self.textures:
                g.blob.extend(b'\0'*((-len(g.blob))%4))
                view=len(g.d['bufferViews'])
                g.d['bufferViews'].append(dict(buffer=0,byteOffset=len(g.blob),byteLength=len(blob)))
                g.blob.extend(blob)
                g.d['textures'].append(dict(source=len(g.d['images']),sampler=0))
                g.d['images'].append(dict(bufferView=view,mimeType='image/png'))
            for prim in g.d['meshes'][0]['primitives']:
                mat=g.d['materials'][prim['material']]; name=mat['name']
                coords=g.read_attr(prim['attributes']['POSITION'])+self.origin
                if name.startswith('ladrillo_'):
                    tex=0; uv=np.c_[coords[:,0]/2.25,-coords[:,1]/2.15]; tint=[.94,.88,.74,1.]
                elif name=='techo':
                    tex=1; uv=np.c_[coords[:,0]/3.4,coords[:,2]/2.1]; tint=[.50,.46,.37,1.]
                else:continue
                prim['attributes']['TEXCOORD_0']=g.attr(uv.astype('<f4'),5126,'VEC2',34962)
                mat['pbrMetallicRoughness'] = dict(mat['pbrMetallicRoughness'], baseColorTexture={'index':tex}, baseColorFactor=tint)
        g.save(p)


def assemble(chunks, edges, hint_x):
    parts = []
    for ck, key in edges:
        _, c, _, g, _ = chunks[ck]
        edge = next(v for v in g['edges'] if v['id'].endswith('_' + key))
        path = np.asarray(edge['spline_points_local']) + c
        if parts:
            d = np.linalg.norm(path[[0, -1]][:, [0, 2]] - parts[-1][-1, [0, 2]], axis=1)
            if d.min() > .035:
                raise ValueError(f'{ck}/{key}: discontinuous reference road')
            if d[1] < d[0]:
                path = path[::-1]
        elif (path[-1, 0] - path[0, 0]) * hint_x < 0:
            path = path[::-1]
        parts.append(path)
    return np.vstack([v[:-1] for v in parts[:-1]]+[parts[-1]])


def sample(path, q):
    s = span(path)
    return np.stack([np.interp(q, s, path[:, j]) for j in range(3)], axis=-1)


class Section:
    def __init__(self, spec, chunks):
        self.spec = spec
        self.cover = [assemble(chunks, r, 1) for r in spec['covered_axes']]
        self.west = [assemble(chunks, r, -1) for r in spec['west_receivers']]
        self.east = [assemble(chunks, r, 1) for r in spec['east_receivers']]
        self.length = float(np.mean([span(v)[-1] for v in self.cover]))
        self.aw, self.ae = map(float, spec['ramps_m'])
        for refs, end, d in [(self.west, 0, self.aw), (self.east, -1, self.ae)]:
            if min(span(v)[-1] for v in refs) < d + 5.:
                raise ValueError('native receivers must extend 5 m beyond the tie')
            if max(min(np.linalg.norm((v[0]-u[end])[[0,2]]) for u in self.cover) for v in refs) > .04:
                raise ValueError('receiver entrance is not a covered-axis endpoint')
        self.half = float(spec['clear_width_m']) * .5
        self.height = float(spec['clearance_m'])
        self.a, self.b = -self.aw, self.length + self.ae
        z1, z2 = spec['floor_m']
        self.anchors = np.array([[self.a, self.center(self.a)[1] - .25], [0., z1],
                                 [self.length, z2], [self.b, self.center(self.b)[1] - .25]])
        if len(spec.get('middle_profile', [])):
            self.anchors = np.concatenate([self.anchors[:2], [[f*self.length,y] for f,y in spec['middle_profile']], self.anchors[2:]])
        self.profile = PchipInterpolator(*self.anchors.T)
        self.q = np.unique(np.r_[np.arange(self.a,self.b,.65), self.anchors[:,0], self.b])
        self.q = self.q[np.r_[True,np.diff(self.q)>.000001]]
        self.xyz = self.center(self.q)
        self.xyz[:,1] = self.profile(self.q)
        self.n = self.normal(self.q)
        self.deck = None

    def center(self, q):
        q = np.asarray(q)
        inside = np.mean([sample(v, q / self.length * span(v)[-1]) for v in self.cover], axis=0)
        return np.where((q<0)[...,None], np.mean([sample(v,-q) for v in self.west],axis=0),
                        np.where((q>self.length)[...,None],np.mean([sample(v,q-self.length) for v in self.east],axis=0),inside))

    def normal(self,q):
        dv=self.center(q+.35)-self.center(q-.35)
        side=np.stack([dv[...,2],np.zeros_like(dv[...,1]),-dv[...,0]],axis=-1)
        return side/np.maximum(np.linalg.norm(side,axis=-1,keepdims=True),1.e-8)

    def project(self, xz):
        a=self.xyz[:-1][:,[0,2]]; d=self.xyz[1:][:,[0,2]]-a
        f=np.clip(np.sum((xz-a)*d,axis=1)/np.maximum(np.sum(d*d,axis=1),1.e-8),0.,1.)
        j=np.argmin(np.sum((a+f[:,None]*d-xz)**2,axis=1))
        return self.q[j]+f[j]*(self.q[j+1]-self.q[j])

    def halfwidth(self, q):
        q=np.asarray(q); target=self.spec.get('tie_half_width_m',[self.half,self.half])
        return self.half+(target[0]-self.half)*quintic((-q)/self.aw)+(target[1]-self.half)*quintic((q-self.length)/self.ae)

    @lru_cache(maxsize=None)
    def row(self, frac):
        off=frac*self.halfwidth(self.q)
        nominal=self.xyz+self.n*off[:,None]
        # Fail if the receiving lane center lacks asphalt. The median and edge
        # strips may meet a verge or another carriageway rather than the road.
        return fit_row(self.q,nominal,self.deck,blend=24.,required=abs(abs(frac)-.5)<.06,
                       tolerance=.42,height_window=1.65)

    def patch(self, lo, hi, fringe=0.):
        q=np.unique(np.r_[lo,self.q[(self.q>lo)&(self.q<hi)],hi]); c=self.center(q); n=self.normal(q)
        h=(self.halfwidth(q)+fringe)[:,None]
        return footprint(c+n*h,c-n*h)


def split_plane(poly, plane):
    """Partition a 3D face (with interpolated normals) at a signed plane."""
    if not len(poly):return [],[]
    above,below=[],[]
    d=np.asarray(poly)[:,:3]@plane[:3]+plane[3]
    for i,b in enumerate(poly):
        a=poly[i-1]; da=d[i-1]; db=d[i]
        if (da<0)!=(db<0):
            mid=a+(b-a)*(da/(da-db)); above.append(mid); below.append(mid)
        (above if db>=0 else below).append(b)
    return above,below


def trim_foundations(source, dest, sec, center):
    """Remove foundation triangles only within the rectangular clearance volume."""
    cells=[]
    for i in np.flatnonzero((sec.q[:-1]>=0)&(sec.q[1:]<=sec.length+1.e-6)):
        endpoints=sec.xyz[i:i+2]; n=sec.n[i:i+2]; h=sec.half+.025
        raw=np.concatenate([endpoints+n*h,endpoints-n*h])[:,[0,2]]
        quad=MultiPoint(raw).convex_hull; vs=np.asarray(quad.exterior.coords)[:-1]; ctr=vs.mean(0)
        e=np.roll(vs,-1,axis=0)-vs; normals=np.stack([e[:,1],-e[:,0]],axis=-1)
        normals*=np.where(np.sum(normals*(ctr-vs),axis=1,keepdims=True)>0,1.,-1.)
        base=[np.array([nx,0.,nz,-nx*x-nz*z]) for (nx,nz),(x,z) in zip(normals,vs)]
        delta=endpoints[1]-endpoints[0]; g=delta[[0,2]]*delta[1]/max(np.sum(delta[[0,2]]**2),1.e-10)
        p=endpoints[0]; height=p[1]-p[[0,2]]@g
        base.extend([np.array([-g[0],1.,-g[1],-height+.16]),np.array([g[0],-1.,g[1],height+sec.height+.025])])
        cells.append((quad.bounds,base,min(endpoints[:,1])-.17,max(endpoints[:,1])+sec.height+.026))
    data=source.read_bytes(); magic,version,groups=struct.unpack_from('<4sII',data); pos=12; out=bytearray(data[:12]); edits=0
    if (magic,version)!=(b'GTAB',2):raise ValueError('unrecognized buildings mesh')
    for k in range(groups):
        begin=pos; n,m=struct.unpack_from('<II',data,pos);pos+=8
        values=data[pos:pos+n*12]; v=np.frombuffer(values,'<f4').reshape(-1,3);pos+=12*n
        normals=data[pos:pos+n*12]; no=np.frombuffer(normals,'<f4').reshape(-1,3);pos+=12*n
        ix=np.frombuffer(data,'<u4',m,pos).reshape(-1,3);pos+=4*m
        if k not in ({9} if groups>4 else {groups-1}) or not m:
            out+=data[begin:pos];continue
        f=v[ix]+center; lo=f.min(1); hi=f.max(1)
        candidates={}
        for b,planes,y0,y1 in cells:
            filt=(hi[:,0]>=b[0])&(lo[:,0]<=b[2])&(hi[:,2]>=b[1])&(lo[:,2]<=b[3])&(hi[:,1]>=y0)&(lo[:,1]<=y1)
            for j in np.flatnonzero(filt):candidates.setdefault(j,[]).append(planes)
        keep=np.ones(len(ix),bool); append=[]
        for j,sets in candidates.items():
            pending=[np.c_[f[j],no[ix[j]]]]; changed=False
            for planes in sets:
                nxt=[]
                for poly in pending:
                    outside=[]; part=poly
                    for plane in planes:
                        part,rem=split_plane(part,plane)
                        if len(rem)>=3:outside.append(np.asarray(rem))
                        if len(part)<3:break
                    if len(part)>=3:
                        nxt.extend(outside); changed=True
                    else:nxt.append(poly)
                pending=nxt
            if changed:
                keep[j]=False
                for poly in pending:
                    for i in range(1,len(poly)-1):
                        tri=poly[[0,i,i+1]]
                        if np.linalg.norm(np.cross(tri[1,:3]-tri[0,:3],tri[2,:3]-tri[0,:3]))>1.e-7: append.extend(tri)
        count=int((~keep).sum()); edits+=count
        if not count:
            out+=data[begin:pos];continue
        more=np.asarray(append).reshape(-1,6); more[:,:3]-=center
        new_idx=np.r_[ix[keep].ravel(),n+np.arange(len(more),dtype='<u4')]
        out+=struct.pack('<II',n+len(more),len(new_idx))+values+np.asarray(more[:,:3],'<f4').tobytes()+normals+np.asarray(more[:,3:],'<f4').tobytes()+new_idx.astype('<u4').tobytes()
    assert pos==len(data)
    if edits:dest.write_bytes(out)
    return edits


def build(spec, base, out):
    if base.resolve()==out.resolve():
        raise ValueError('write to a staged copy, not the pristine input')
    chunks={}
    for ck in spec['chunks']:
        d=WORLD/'chunks'/ck; graph=read(base/d/'road_graph.json'); x,z=graph['chunk_center_world_xz']; c=np.array([x,0.,z])
        chunks[ck]=(d,c,Terrain(base/d/'terrain_mesh.bin',c),graph,box(x-250,z-250,x+250,z+250))
    sec=Section(spec,chunks)
    def ground(xz):
        return min(chunks.values(),key=lambda v:v[-1].distance(Point(*xz)))[2].point(xz)
    cover=sec.patch(0.,sec.length,.12)
    hole=unary_union([sec.patch(sec.a,0.,.045),sec.patch(sec.length,sec.b,.045)])
    cut=hole.union(cover)
    meshes={ck:read_chunks(base/ch[0]/'roads_mesh.bin',b'GTAR') for ck,ch in chunks.items()}
    for ck,groups in meshes.items():
        for f in groups:
            f[:,:,:3]+=chunks[ck][1]
    sec.deck=RoadDeck((g for groups in meshes.values() for g in groups[:2]),
                      unary_union([Point(*sec.xyz[k,[0,2]]).buffer(13.) for k in (0,-1)]))
    check=np.linspace(-1.,1.,25)
    rows=[sec.row(f) for f in check]
    roads=[[],[],[],[]]
    for l,r in zip(rows[:-1],rows[1:]):
        roads[0].extend(deck_triangles(l,r,ASPHALT))
    wall=[sec.row(k) for k in (-1.,1.)]; qa=[]
    brick=spec.get('brick',False)
    texture=[(base / f).read_bytes() for f in [
        'assets/biblioteca/comun/texturas/fachadas/tex_ladrillo_apagado/tex_ladrillo_apagado_albedo.png',
        'assets/biblioteca/local/centro/pereda/texturas/pereda_elementos/madera/madera_albedo.png',
    ]] if brick else []
    model={ck:TunnelModel(c[[0,2]],texture) for ck,(_,c,_,_,_) in chunks.items()}
    brick_color=np.array((.45,.31,.22)); concrete=(.49,.49,.46)
    roof=(.28,.28,.27); top=(.50,.49,.45); trim=(.30,.32,.31)
    sh=sec.height
    color=(.91,.90,.85,1.)
    inside=(sec.q>=0)&(sec.q<=sec.length)
    for f in (-.92,.92,-.027,.027):
        rows=[sec.row(f+s)[inside]+UP*.027 for s in [-.012,.012]]
        roads[3].extend(deck_triangles(*rows,color))
    for i,(lo,hi) in enumerate(zip(sec.q[:-1],sec.q[1:])):
        e=sec.xyz[i:i+2]; xz=e[:,[0,2]].mean(0)
        ck=next(ck for ck,c in chunks.items() if c[-1].covers(Point(*xz))); m=model[ck]
        covered=lo>=-1.e-7 and hi<=sec.length+1.e-7
        for sign,wl in zip((-1.,1.),wall):
            a,b=wl[i:i+2]; n=-sign*sec.n[i]
            if covered:
                ya,yb=e[:,1]+sh
            else:
                ya,yb=[max(v[1]+.025,ground(v[[0,2]])+.03) for v in [a,b]]
            p=np.array([a[0],ya,a[2]]); r=np.array([b[0],yb,b[2]])
            k=int(max(0.,lo)/3.5)
            face=tuple(brick_color*(.95+.08*((k*19)%11)/10.)) if brick else concrete
            m.quad('ladrillo_%d'%(k%5) if brick else 'muros',a-UP*.10,b-UP*.10,r,p,n,face)
            if not covered and max(ya-a[1],yb-b[1])>.15:
                m.quad('remate',p,r,r-n*.18,p-n*.18,UP,top)
            av=a+n*.20; bv=b+n*.20
            h=.125 if covered else min(.125,max(0.,(ya-a[1]-.09)*.55))
            if covered or h>.018:
                m.quad('bordillo',av,bv,bv+UP*h,av+UP*h,n,trim)
                m.quad('acera_servicio',av+UP*h,bv+UP*h,b+UP*h,a+UP*h,UP,(.38,.37,.34))
            if not covered and min(ya-a[1],yb-b[1])>.7:
                m.quad('barandilla',p+UP*.70,r+UP*.70,r+UP*.755,p+UP*.755,n,trim)
                m.quad('barandilla_exterior',p+UP*.70,p+UP*.755,r+UP*.755,r+UP*.70,-n,trim)
                if int(lo/2.8)!=int(hi/2.8):
                    f=(r-p)/max(np.linalg.norm(r-p),1.e-8)*.05
                    m.quad('poste',p,p+f,p+f+UP*.755,p+UP*.755,n,trim)
                    m.quad('poste_exterior',p,p+UP*.755,p+f+UP*.755,p+f,-n,trim)
            if covered and brick and int(lo/3.5)!=int(hi/3.5):
                p0=a+n*.022; p1=p0+(b-a)*.16
                m.quad('junta_ladrillo',p0,p1,p1+UP*sh,p0+UP*sh,n,(.27,.20,.15))
        if covered:
            ll=wall[0][i:i+2].copy(); rr=wall[1][i:i+2].copy()
            ll[:,1]=rr[:,1]=e[:,1]+sh
            m.quad('techo',ll[0],ll[1],rr[1],rr[0],-UP,roof)
            for sign in (-1.,1.):
                x=sec.row(.81*sign)[i:i+2].copy(); x[:,1]=e[:,1]+sh-.065
                n=sec.n[i]*.07
                m.quad('linea_luz',x[0]-n,x[1]-n,x[1]+n,x[0]+n,-UP,trim)
                if int(lo/5.)!=int(hi/5.):
                    a=x[0]-UP*.012; b=a+(x[1]-x[0])*.7
                    m.quad('luz',a-n,b-n,b+n,a+n,-UP,(.91,.73,.44),(.81,.51,.24))
    for d,sign in [(0.,-1.),(sec.length,1.)]:
        j=np.argmin(abs(sec.q-d)); e=sec.xyz[j]; n=sec.n[j]; p=Point(*e[[0,2]])
        ck=next(ck for ck,c in chunks.items() if c[-1].covers(p)); m=model[ck]
        v=[wl[j].copy() for wl in wall]; u=[a.copy() for a in v]; normal=(sec.xyz[j+1]-sec.xyz[j-1])*sign; normal[1]=0.
        for a,b in zip(v,u):
            a[1]=e[1]+sh; b[1]=max(ground(b[[0,2]])+.09,a[1]+.30)
        m.quad('dintel',v[0],v[1],u[1],u[0],normal,top)
    emitted=[]
    for ck,(d,c,t,g,region) in chunks.items():
        dest=out/d; dest.mkdir(parents=True,exist_ok=True)
        patch=hole.intersection(region)
        if not patch.is_empty and patch.area>.01:
            src=base/d/'terrain_contour.bin'; f=dest/'terrain_contour.bin'
            if src.exists():cut_existing_contour(src,f,c,patch)
            else:t.clip(f,patch)
            group=read_chunks(base/d/'pedestrian_mesh.bin',b'GTAP')[0]; group[:,:,:3]+=c
            encode_chunks(dest/'pedestrian_mesh.bin',[clip_triangles(group,lambda _f:patch,patch)],b'GTAP',2,c)
        result=[]
        def mask(f):
            x,y,z=f[:,:3].mean(0)
            st=sec.project(np.array([x,z])); yp=sec.profile(st)
            # Clear open ramps at any height. Under the lid, replace only
            # the old submerged deck. Do not touch the street/plaza above.
            under = y<min(yp+sh-.16,ground([x,z])-1.10)
            return cut if under else hole
        for group,extra in zip(meshes[ck],roads):
            clean=clip_triangles(group,mask,cut)
            result.append(np.concatenate([clean,np.asarray(list(clip_new(extra,region))).reshape(-1,3,10)]))
        encode_chunks(dest/'roads_mesh.bin',result,b'GTAR',3,c)
        for group in read_chunks(dest/'roads_mesh.bin',b'GTAR')[:2]:
            group[:,:,:3]+=c
            emitted.append(group)
        if spec.get('clip_foundations') and cover.intersects(region):
            removed=trim_foundations(base/d/'buildings_mesh.bin',dest/'buildings_mesh.bin',sec,c)
            if removed:print(ck,'foundation faces clipped below roof:',removed)
    zone='tuneles/'+spec['id']; cat=out/'assets/biblioteca/catalogo/indice.json'; idx=out/'assets/mapa/indice_zonas.json'
    c=read(cat if cat.exists() else base/cat.relative_to(out)); z=read(idx if idx.exists() else base/idx.relative_to(out)); items=[]
    for ck,m in model.items():
        if not m.rows:continue
        name=spec['id']+'_'+ck; p=out/'assets/biblioteca/local/tuneles'/name; p.mkdir(parents=True,exist_ok=True)
        for suffix,fn,ex in [('', 'estructura.glb',()),('_colision','colision.glb',('luz','junta_ladrillo','linea_luz'))]:
            f=p/fn; m.write(f,ex,visual=not suffix); c['recursos']['modelos'][name+suffix]=str(f.relative_to(out))
        items.append(dict(id=name,asset_id=name,collision_asset_id=name+'_colision',collision_layer=1,pos_xz=m.origin[[0,2]].tolist(),y_offset=0.,snap_to_ground=False,rot_deg=0.,scale=1.))
    if zone not in z['zonas']:z['zonas'].append(zone)
    save(cat,c,1); save(idx,z); save(out/'assets/mapa/zonas'/zone/'zona.json',dict(nombre=spec['name'],activa=True)); save(out/'assets/mapa/zonas'/zone/'objetos.json',dict(items=items))
    st=np.arange(sec.a-4.,sec.b+4.,2.0); mid=sec.length*.5
    for name,sign in [('oeste_este',-1.),('este_oeste',1.)]:
        off=sign*.5; r=sec.row(off)
        pts=np.stack([np.interp(st,sec.q,r[:,j]) for j in range(3)],axis=-1)
        mask_out=(st<sec.a)|(st>sec.b); q=st[mask_out]
        pts[mask_out]=sec.center(q)+sec.normal(q)*(sec.halfwidth(q)*off)[:,None]
        pts[mask_out,1]=[ground(v[[0,2]])+.085 for v in pts[mask_out]]
        cover_point=np.array([np.interp(mid,sec.q,r[:,j]) for j in range(3)])
        qa.append(dict(id=name,points=(pts if sign<0 else pts[::-1]).round(5).tolist(),cover_point=cover_point.tolist(),floor=float(cover_point[1]),ceiling=float(sec.profile(mid)+sh),min_traversal_y=float(min(r[:,1])+1.3),min_exit_y=float((pts[-1 if sign<0 else 0,1])-.9)))
    save(out/WORLD/'tunnel_tests'/f"{spec['id']}.json",dict(routes=qa,profile_status=spec['status']))
    cap_min=min(ground(v[[0,2]])-(v[1]+sh) for row in wall for v in row[inside])
    if cap_min<.05:raise ValueError(f'roof protrudes beyond surface: {cap_min:.3f} m')
    max_step=0.
    for tie in (sec.a,sec.b):
        x,_,z=sec.center(tie)
        road=RoadDeck(emitted,box(x-9,z-9,x+9,z+9))
        q=tie+np.linspace(-2.,2.,41)
        for f in (-.64,-.50,-.36,.36,.50,.64):
            row=sec.center(q)+sec.normal(q)*(f*sec.halfwidth(q))[:,None]
            samples=[road.at(v[[0,2]],float(v[1]),max_distance=.015,max_height_delta=1.9) for v in row]
            if any(v is None for v in samples):raise ValueError(f'tie at {tie:.2f} has a pavement gap on row {f:.2f}')
            max_step=max(max_step,float(np.max(np.abs(np.diff([v.y for v in samples])))))
    if max_step>.035:raise ValueError(f'deck changes {max_step:.3f} m in 0.10 m around a road tie')
    print(spec['id'],'covered metres',round(sec.length,2),'min cover at walls (m)',round(cap_min,3),
          'largest grade step near ties (mm per 0.1 m)',round(max_step*1000,2))


def main():
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('spec',type=Path); p.add_argument('--base',type=Path,required=True); p.add_argument('--root',type=Path,required=True); a=p.parse_args()
    build(read(a.spec),a.base.resolve(),a.root.resolve())


if __name__=='__main__':main()
