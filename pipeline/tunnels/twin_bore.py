"""Twin single-direction road bores under a retained urban surface."""
import argparse
from pathlib import Path
from functools import lru_cache

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from shapely.strtree import STRtree

from .bore import cut_existing_contour
from .build import Model, clip_new, deck_triangles, read, save
from .geometry import footprint, lateral, span
from .mesh_io import Terrain, clip_triangles, encode_chunks, read_chunks

WORLD=Path('data/processed/world')
UP=np.array([0.,1.,0.]); ASPHALT=(.24,.245,.255,1.); WHITE=(.92,.92,.89,1.)

class Bore:
    def __init__(self,spec,chunks,section):
        self.spec=spec
        arrays=[]
        for cell,key in spec['edges']:
            _,c,_,g,_=chunks[cell]
            e=next(e for e in g['edges'] if e['id'].endswith('_'+key))
            v=np.array(e['spline_points_local'])+c
            if arrays and np.linalg.norm(arrays[-1][-1,[0,2]]-v[0,[0,2]])>.02: raise ValueError((cell,key,'disconnected'))
            arrays.append(v)
        self.raw=np.vstack([v[:-1] for v in arrays[:-1]]+[arrays[-1]])
        self.s=span(self.raw)-span(arrays[0])[-1]
        grade=np.asarray(spec['grade']); self.fit=PchipInterpolator(*grade.T)
        self.a,self.b=grade[[0,-1],0]; self.w,self.e=spec['bore']; self.half=section['road_half_m']; self.outer=section['outer_half_m']; self.wall=section['wall_m']; self.crown=section['crown_m']
        turn=self.s[(self.s>self.a)&(self.s<self.b)]
        self.q=np.unique(np.r_[np.arange(self.a,self.b,.80),grade[:,0],turn,self.w,self.e,self.b]); self.xyz=self.at(self.q); self.n=lateral(self.xyz)
        self.track= self.poly(self.a,self.b,self.outer+.18)
        self.holes=unary_union([self.poly(self.a,self.w,self.outer-.045),self.poly(self.e,self.b,self.outer-.045)])
    def at(self,q):
        v=np.stack([np.interp(q,self.s,self.raw[:,j]) for j in range(3)],axis=-1); v[...,1]=self.fit(q); return v
    @lru_cache(maxsize=None)
    def pts(self,off):return self.xyz+self.n*off
    def poly(self,a,b,wide):
        ix=(self.q>=a)&(self.q<=b); return footprint(self.pts(wide)[ix],self.pts(-wide)[ix])
    def project(self,xz):
        v=self.raw[:,[0,2]]; d=np.diff(v,axis=0); tmp=xz-v[:-1]
        f=np.clip(np.sum(tmp*d,axis=1)/np.maximum(np.sum(d*d,axis=1),1.e-10),0.,1.)
        j=np.argmin(np.sum((tmp-d*f[:,None])**2,axis=1)); return self.s[j]+f[j]*(self.s[j+1]-self.s[j])
    def rise(self,k):return self.wall+(self.crown-self.wall)*np.sqrt(max(0.,1-(k/self.outer)**2))


def build(site,base,root):
    if root.resolve()==base.resolve():raise ValueError('pristine input and output must differ')
    chunks={}
    for ck in site['chunks']:
        d=WORLD/'chunks'/ck; g=read(base/d/'road_graph.json'); x,z=g['chunk_center_world_xz']; c=np.array([x,0.,z]); chunks[ck]=(d,c,Terrain(base/d/'terrain_mesh.bin',c),g,box(x-250,z-250,x+250,z+250))
    bores=[Bore(s,chunks,site['section']) for s in site['tracks']]
    if bores[0].track.intersects(bores[1].track):raise ValueError('tube envelopes overlap')
    holes=unary_union([b.holes for b in bores]); corridor=unary_union([b.track for b in bores]); changed=[]
    def ground(xz):
        ch=min(chunks.values(),key=lambda c:c[-1].distance(Point(*xz))); return ch[2].point(xz)
    roads=[[],[],[],[]]; structures=[]
    mouths={-1:[],1:[]}
    for bore in bores:
        # Blend the two pavement edges to the original asphalt at both cut limits.
        originals=[]
        for d,c,_,_,_ in chunks.values():
            raised=read_chunks(base/d/'roads_mesh.bin',b'GTAR')[0]; raised[:,:,:3]+=c
            for f in raised[raised[:,:,4].min(1)>.6]:
                if Polygon(f[:,[0,2]]).intersects(bore.track) and Polygon(f[:,[0,2]]).area>1.e-8: originals.append(f)
        tree=STRtree([Polygon(f[:,[0,2]]) for f in originals]);
        def point_height(xz,nominal):
            h=[]
            for j in tree.query(Point(*xz),predicate='intersects'):
                f=originals[j]; x=f[:,[0,2]]; h.append(f[0,1]+(xz-x[0])@np.linalg.solve(x[1:]-x[0],f[1:,1]-f[0,1]))
            return min(h,key=lambda y:abs(y-nominal)) if h else nominal
        @lru_cache(maxsize=None)
        def surf(off):
            v=bore.pts(off).copy(); delta=np.minimum(bore.q-bore.a,bore.b-bore.q); f=np.clip(1-delta/8.,0.,1.); f=f*f*(3.-2*f)
            for i in np.flatnonzero(f): v[i,1]+=f[i]*(point_height(v[i,[0,2]],v[i,1])-v[i,1])
            return v
        cross_section=np.linspace(-bore.half,bore.half,25)
        for a,b in zip(cross_section[:-1],cross_section[1:]):
            roads[0]+=list(deck_triangles(surf(b),surf(a),ASPHALT))
        for sign in [-1,1]:
            a1,a2=surf(sign*bore.half),surf(sign*bore.outer); roads[0]+=list(deck_triangles(a1,a2,(.33,.335,.34,1.)))
            off=sign*(bore.half-.19); roads[3]+=list(deck_triangles(surf(off+.065)+UP*.016,surf(off-.065)+UP*.016,WHITE))
        for d0 in np.arange(bore.a+1.,bore.b-4.,10.):
            ids=(bore.q>=d0)&(bore.q<d0+3.9); lines=[surf(v)[ids]+UP*.017 for v in [-.058,.058]]; roads[3]+=list(deck_triangles(*lines,WHITE))
        by_chunk={key:Model(c[[0,2]]) for key,(_,c,_,_,_) in chunks.items()}
        concrete=(.57,.56,.53); ceiling=(.39,.39,.37); barrier=(.44,.46,.49); facade=(.60,.59,.56)
        for i in range(len(bore.q)-1):
            lo,hi=bore.q[i:i+2]; xy=bore.xyz[i:i+2,[0,2]].mean(0); ck=next(key for key,v in chunks.items() if v[-1].covers(Point(*xy))); m=by_chunk[ck]
            covered=lo>=bore.w-1.e-6 and hi<=bore.e+1.e-6
            for sign in [-1.,1.]:
                a,b=surf(sign*bore.outer)[i:i+2]; inward=-sign*bore.n[i]; heights=[v[1]+bore.wall if covered else max(v[1]+.12,ground(v[[0,2]])+.12) for v in [a,b]]
                m.quad('hastiales' if covered else 'muros_rampa',a-.12*UP,b-.12*UP,[b[0],heights[1],b[2]],[a[0],heights[0],a[2]],inward,concrete)
                if not covered and abs(heights[0]-a[1])>.20:
                    v0=np.array([a[0],heights[0],a[2]]); v1=np.array([b[0],heights[1],b[2]]); m.quad('remate',v0,v1,v1-inward*.18,v0-inward*.18,UP,concrete)
                if not covered and sign<0:
                    a1,b1=surf(sign*(bore.outer-.15))[i:i+2]; m.quad('barrera',a1+UP*.57,b1+UP*.57,b1+UP*.69,a1+UP*.69,inward,barrier)
            if covered:
                cross=np.linspace(-bore.outer,bore.outer,13)
                rows=[[bore.pts(off)[j]+UP*bore.rise(off) for off in cross] for j in [i,i+1]]
                for k in range(len(cross)-1):m.quad('boveda',rows[0][k],rows[1][k],rows[1][k+1],rows[0][k+1],-UP,ceiling)
                if int(lo/7)!=int(hi/7):
                    for sign in (-1,1):
                        a,b=surf(sign*3.5)[i:i+2]+UP*4.76; m.quad('luminarias',a-.10*bore.n[i],b-.10*bore.n[i],b+.10*bore.n[i],a+.10*bore.n[i],-UP,(.89,.75,.51),(.81,.65,.41))
        for d,sign in [(bore.w,-1.),(bore.e,1.)]:
            j=np.searchsorted(bore.q,d); ck=next(key for key,v in chunks.items() if v[-1].covers(Point(*bore.xyz[j,[0,2]]))); m=by_chunk[ck]
            normal=sign*(bore.xyz[j+1]-bore.xyz[j-1]); normal[1]=0.; off=np.linspace(-bore.outer,bore.outer,15); lower=[bore.pts(x)[j]+UP*bore.rise(x) for x in off]
            top=max(max(v[1] for v in lower)+.72, max(ground(v[[0,2]]) for v in lower)+.16)
            for a,b in zip(lower[:-1],lower[1:]):m.quad('frente_hormigon',a,b,[b[0],top,b[2]],[a[0],top,a[2]],normal,facade)
            # Recessed blue patterned parapet panels visible in street imagery.
            for start in np.arange(-bore.outer+.20,bore.outer-.32,.66):
                a=bore.pts(0)[j]+bore.n[j]*start; b=a+bore.n[j]*.43
                f=normal/max(np.linalg.norm(normal),1.e-9)*.022
                a=a+f; b=b+f; a[1]=b[1]=top-.43
                m.quad('paños_azules',a,b,b+.27*UP,a+.27*UP,normal,(.20,.27,.34))
            mouths[int(np.sign(normal[0]))].append((bore,j,top,normal,ck))
            for sign2 in [-1,1]:
                a=bore.pts(sign2*bore.outer)[j]; b=a+sign2*bore.n[j]*.34; m.quad('pilastra',a,b,[b[0],top+.10,b[2]],[a[0],top+.10,a[2]],normal,facade)
        structures.extend((bore.spec['id'],ck,m) for ck,m in by_chunk.items() if m.rows)
    for key, ends in mouths.items():
        (a,i,ya,na,ck),(b,j,yb,nb,kb)=ends
        if ck!=kb: raise ValueError('paired front needs clipping at chunk edge')
        m=next(m for tid,k,m in structures if k==ck and tid==a.spec['id'])
        candidates=[(a.pts(si*a.outer)[i].copy(),b.pts(sj*b.outer)[j].copy()) for si in [-1,1] for sj in [-1,1]]
        u,v=min(candidates,key=lambda uv:np.linalg.norm((uv[0]-uv[1])[[0,2]]))
        p=u.copy(); q=v.copy(); p[1]=max(u[1],ground(u[[0,2]])-.15); q[1]=max(v[1],ground(v[[0,2]])-.15)
        u[1]=max(ya,p[1]+.20); v[1]=max(yb,q[1]+.20)
        m.quad('frente_mediana',p,q,v,u,na,(.60,.59,.56))
    for ck,(d,c,t,g,region) in chunks.items():
        hole=holes.intersection(region)
        src=base/d/'terrain_contour.bin'; dst=root/d/'terrain_contour.bin'
        if src.exists():cut_existing_contour(src,dst,c,hole)
        else:t.clip(dst,hole)
        changed.append(dst)
        output=[]
        for k,(group,add) in enumerate(zip(read_chunks(base/d/'roads_mesh.bin',b'GTAR'),roads)):
            group[:,:,:3]+=c
            def mask(face):
                x,y,z=face[:,:3].mean(0); p=Point(x,z); loc=[]
                for b in bores:
                    if b.track.distance(p)>8.:continue
                    st=b.project(np.array([x,z]));
                    if st < b.w-3. or st>b.e+3. or y < ground([x,z])-1.35: loc.append(b.track)
                return unary_union(loc) if loc else None
            clean=clip_triangles(group,mask,corridor)
            extra=np.asarray(list(clip_new(add,region))).reshape(-1,3,10); output.append(np.concatenate([clean,extra]))
        dst=root/d/'roads_mesh.bin'; encode_chunks(dst,output,b'GTAR',3,c); changed.append(dst)
    zone='tuneles/'+site['id']; cat=root/'assets/biblioteca/catalogo/indice.json'; idx=root/'assets/mapa/indice_zonas.json'; c=read(cat); z=read(idx); items=[]
    for bore,ck,m in structures:
        name=f's20_{bore}_{ck}'; p=root/'assets/biblioteca/local/tuneles'/name; p.mkdir(parents=True,exist_ok=True)
        for suffix,base_name,excluded in [('', 'estructura.glb',()),('_colision','colision.glb',('luminarias','paños_azules'))]:
            f=p/base_name; m.write(f,excluded); c['recursos']['modelos'][name+suffix]=str(f.relative_to(root)); changed.append(f)
        items.append(dict(id=name,asset_id=name,collision_asset_id=name+'_colision',collision_layer=1,pos_xz=m.origin[[0,2]].tolist(),y_offset=0.,snap_to_ground=False,rot_deg=0.,scale=1.))
    if zone not in z['zonas']:z['zonas'].append(zone)
    save(cat,c,1); save(idx,z); save(root/'assets/mapa/zonas'/zone/'zona.json',dict(nombre=site['name'],activa=True)); save(root/'assets/mapa/zonas'/zone/'objetos.json',dict(items=items))
    qa=[]
    for b in bores:
        for lane,offset in [('derecho',-1.85),('izquierdo',1.85)]:
            q=np.arange(b.a-7,b.b+8,2.2); center=b.at(np.clip(q,b.a,b.b))
            center[:,0]=np.interp(q,b.s,b.raw[:,0]); center[:,2]=np.interp(q,b.s,b.raw[:,2]); normal=lateral(center)
            center+=normal*offset; center[(q<b.a)|(q>b.b),1]=[ground(x)+.085 for x in center[(q<b.a)|(q>b.b)][:,[0,2]]];
            middle=b.at((b.w+b.e)*.5); qa.append(dict(id=b.spec['id']+'_'+lane,points=center.round(5).tolist(),cover_point=middle.tolist(),floor=middle[1],ceiling=middle[1]+b.crown,min_traversal_y=15.5,min_exit_y=15.0))
    p=root/WORLD/'tunnel_tests'/f"{site['id']}.json"; save(p,dict(routes=qa,profile_status=site['status'])); changed.append(p)
    return changed

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__); parser.add_argument('site',type=Path); parser.add_argument('--base',type=Path,required=True); parser.add_argument('--root',type=Path,default=Path.cwd()); args=parser.parse_args()
    for path in build(read(args.site),args.base,args.root):print(path)
