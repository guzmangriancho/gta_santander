"""Build an authored single-bore tunnel against an unchanged game surface.

No shared runtime changes or water-plane edits. World X east, Z south.
Run with a pristine source and a separate destination checkout.
"""
import argparse
import struct
from pathlib import Path
from functools import lru_cache
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import MultiPoint, Point, Polygon, box
from shapely.ops import unary_union
from .build import Model, clip_new, deck_triangles, read, save
from .geometry import footprint, lateral, span, strip
from .mesh_io import Terrain, clip_triangles, encode_chunks, read_chunks

UP=(0.,1.,0.)
ROAD=(.225,.23,.245,1.)
GRAY=(.49,.46,.42,1.)
RED=(.51,.105,.085,1.)
WHITE=(.91,.92,.89,1.)


def cut_existing_contour(source, dest, center, hole):
    raw=source.read_bytes(); tag,ver,nv,ni=struct.unpack_from('<4sIII',raw); assert (tag,ver)==(b'GTCT',1)
    v=np.frombuffer(raw,'<f4',nv*3,16).reshape(-1,3)+center
    normals=np.frombuffer(raw,'<f4',nv*3,16+nv*12).reshape(-1,3)
    ix=np.frombuffer(raw,'<u4',ni,16+nv*24).reshape(-1,3)
    faces=clip_triangles(np.c_[v,normals][ix],lambda _f:hole,hole)
    rows,index=np.unique(np.round(faces.reshape(-1,6),6),axis=0,return_inverse=True)
    dest.write_bytes(struct.pack('<4sIII',b'GTCT',1,len(rows),index.size)+np.asarray(rows[:,:3]-center,'<f4').tobytes()+np.asarray(rows[:,3:],'<f4').tobytes()+np.asarray(index,'<u4').tobytes())


def build(p,base,root):
    assert root!=base
    w=Path('data/processed/world'); chunks={}; pieces=[]
    for ck,id in p['route']:
        if ck not in chunks:
            d=w/'chunks'/ck; j=read(base/d/'road_graph.json'); x,z=j['chunk_center_world_xz']; c=np.array([x,0.,z]); chunks[ck]=(d,c,Terrain(base/d/'terrain_mesh.bin',c),j)
        d,c,t,j=chunks[ck]; edge=next(e for e in j['edges'] if e['id'].endswith('_'+id)); v=np.asarray(edge['spline_points_local'])+c
        if pieces and np.linalg.norm(pieces[-1][-1,[0,2]]-v[-1,[0,2]])<.02: v=v[::-1]
        if pieces: assert np.linalg.norm(pieces[-1][-1,[0,2]]-v[0,[0,2]])<.02
        pieces.append(v)
    orig=np.vstack([a[:-1] for a in pieces[:-1]]+[pieces[-1]])
    if receivers:=p.get('far_end_receivers'):
        # A fork may sit immediately past the last tunnel-tagged edge. Use
        # the centre of its two connecting road axes, not the first fork arm
        # (which would steer both directions into one lane).
        continuations=[]
        for ck,id in receivers:
            _,center,_,graph=chunks[ck]
            e=next(e for e in graph['edges'] if e['id'].endswith('_'+id))
            q=np.asarray(e['spline_points_local'])+center
            if np.linalg.norm((q[-1]-orig[-1])[[0,2]])<.05:q=q[::-1]
            if np.linalg.norm((q[0]-orig[-1])[[0,2]])>.05:raise ValueError('disconnected pavement receiver')
            continuations.append(q)
        distances=np.arange(.75,1.+min(span(q)[-1] for q in continuations),.75)
        extension=np.mean([np.stack([np.interp(distances,span(q),q[:,j]) for j in range(3)],axis=-1) for q in continuations],axis=0)
        orig=np.vstack([orig,extension])
    ss=span(orig)
    profile=np.asarray(p['profile']); grade=PchipInterpolator(profile[:,0],profile[:,1]); a,b=profile[[0,-1],0]; south,north=p['portals']; half=p['road_half_width']; left=half+p['west_walk_m']; right=half+p['east_cycle_m']; apex=p['vault_height_m']; spring=p['straight_wall_m']
    def at(q):
        v=np.stack([np.interp(q,ss,orig[:,j]) for j in range(3)],axis=-1); v[...,1]=grade(q); return v
    q=np.unique(np.r_[np.arange(a,b,1.0),orig_s:=ss[(ss>a)&(ss<b)],profile[:,0],south,north,b]); xyz=at(q); n=lateral(xyz)
    # Both terminals use the actual receiver planes (not a location-specific
    # station or box). The same rows carry asphalt, edges, curbs and markings.
    from .portal_grade import RoadDeck, fit_row
    rec=unary_union([Point(*xyz[k,[0,2]]).buffer(13.) for k in (0,-1)])
    def native_groups():
        for d,c,_t,_j in chunks.values():
            for group in read_chunks(base/d/'roads_mesh.bin',b'GTAR')[:2]:
                group[:,:,:3]+=c;yield group
    deck=RoadDeck(native_groups(),rec)
    @lru_cache(maxsize=None)
    def pts(off,rise=0):
        fcurb=np.clip((b-q)/5.,0.,1.); fcurb=fcurb*fcurb*(3.-2.*fcurb)
        local_rise=rise*fcurb if .12<=rise<=.14 else np.full_like(q,rise)
        nominal=xyz+n*off
        top=fit_row(q,nominal,deck,blend=15.,required=abs(off)<half-.24,tolerance=.80)
        top[:,1]+=local_rise
        return top

    def make_strip(off1,off2,height,color):return list(deck_triangles(pts(off1,height),pts(off2,height),color))
    offsets=np.linspace(-half,half,15)
    new=[[f for l,r in zip(offsets[:-1],offsets[1:]) for f in make_strip(l,r,0,ROAD)],[],make_strip(left,half,.13,GRAY)+make_strip(-half,-right,.13,RED),[]]
    # Line markings in the bore only; preserve existing junction approaches.
    inside=(q>=south)&(q<=north);
    for offset in (-half-.13,-right+.13):
        new[3]+=list(deck_triangles(pts(offset+.045,.134)[inside],pts(offset-.045,.134)[inside],WHITE))
    for d in np.arange(south+2,north-4,7.0):
        ix=(q>d)&(q<d+3.1); ln=at(np.r_[d,q[ix],d+3.1]); new[3]+=list(deck_triangles(*strip(ln,.055,-.055,.018),WHITE))
    def patch(lo,hi,l,r):
        t=(q>=lo-1.e-6)&(q<=hi+1.e-6); return footprint(pts(l)[t],pts(r)[t])
    south_cut=patch(a,south+.001,left+.22,-right-.22); north_cut=patch(north-.001,b,left+.22,-right-.22); opening=south_cut.union(north_cut)
    replaced=patch(a,b,left+.10,-right-.10); srcgrade=orig[:,1]
    def projection(v):
        xy=orig[:,[0,2]]; seg=xy[1:]-xy[:-1]; lens=np.maximum(np.sum(seg*seg,axis=1),1.e-12); fr=np.clip(np.sum((v-xy[:-1])*seg,axis=1)/lens,0,1); j=np.argmin(np.sum((xy[:-1]+seg*fr[:,None]-v)**2,axis=1));return ss[j]+fr[j]*(ss[j+1]-ss[j])
    def ground(xz):
        terr=min([v[2] for v in chunks.values()],key=lambda t:np.linalg.norm(np.maximum(np.abs(t.center[[0,2]]-xz)-249.999,0.))); return terr.point(xz)
    published=[]
    for ck,(d,c,t,j) in chunks.items():
        reg=box(c[0]-250,c[2]-250,c[0]+250,c[2]+250)
        # Beyond the exposed ramps no terrain must be removed. End each cut
        # under the deck before its cross-section meets the native road.
        hole=opening.intersection(reg)
        if not hole.is_empty:
            src=base/d/'terrain_contour.bin'; dest=root/d/'terrain_contour.bin'
            if src.exists(): cut_existing_contour(src,dest,c,hole)
            else: t.clip(dest,hole)
            published.append(dest)
        road=read_chunks(base/d/'roads_mesh.bin',b'GTAR'); out=[]
        for i,(group,add) in enumerate(zip(road,new)):
            group[:,:,:3]+=c
            def mask(f):
                v=f[:,:3].mean(0); d=projection(v[[0,2]]); y=np.interp(d,ss,srcgrade)
                surface=ground(v[[0,2]])
                if ck != "c_30_13" and (d<south+7 or d>north-7): return replaced
                return replaced if abs(v[1]-y)<1.15 and v[1]<surface-1.75 else None
            if ck=="c_30_14" and i==2:
                sidewalk_trim=replaced.union(north_cut)
                # Two original vertical skirt quads straddle the west retaining
                # wall. Remove only those identified by the north portal review;
                # preserve their horizontal sidewalk surfaces and other skirts.
                artifact=box(621.7,-1073.02,624.05,-1071.83)
                stray=np.array([bool(np.max(np.abs(f[:,4]))<.05 and
                    np.allclose(f[:,6:9],(.5,.5,.48),atol=.025) and
                    np.ptp(f[:,1])>.59 and artifact.covers(MultiPoint(f[:,[0,2]])))
                    for f in group])
                z=clip_triangles(group[~stray],lambda f:sidewalk_trim if projection(f[:,:3].mean(0)[[0,2]])>north-7 else mask(f),sidewalk_trim)
            else:
                z=clip_triangles(group,mask,replaced)
            extra=np.asarray(list(clip_new(add,reg))).reshape(-1,3,10); out.append(np.concatenate([z,extra]))
        dst=root/d/'roads_mesh.bin'; encode_chunks(dst,out,b'GTAR',3,c); published.append(dst)
        if not hole.is_empty:
            ped=read_chunks(base/d/'pedestrian_mesh.bin',b'GTAP')[0]; ped[:,:,:3]+=c; out_ped=clip_triangles(ped,lambda f:hole,hole)
            dest=root/d/'pedestrian_mesh.bin'; encode_chunks(dest,[out_ped],b'GTAP',2,c); published.append(dest)
    # A short asset per cell keeps the long structure loaded from either mouth.
    cat=root/'assets/biblioteca/catalogo/indice.json'; catalog=read(cat); zi=root/'assets/mapa/indice_zonas.json'; zones=read(zi); zone='tuneles/'+p['id']; zone_dir=root/'assets/mapa/zonas'/zone
    items=[]; pieces=np.searchsorted(q,[q[0],ss[len(pieces[0])+len(pieces[1])-2],ss[len(pieces[0])+len(pieces[1])+len(pieces[2])-3],q[-1]])
    vault=(.35,.36,.37); brick=(.44,.33,.28); concrete=(.56,.55,.50); corten=(.44,.24,.16); limestone=(.66,.62,.54); metal=(.24,.27,.28)
    sidepoints=[pts(-right-.22),pts(left+.22)]
    for j,(lo,hi) in enumerate(zip(pieces[:-1],pieces[1:])):
        ident=f"{p['id']}_{j}"; mid=xyz[(lo+hi)//2,[0,2]].tolist(); m=Model(mid)
        for i in range(lo,hi):
            for sign, outer in ((1,left),(-1,right)):
                nside=-sign*n[i]
                F,G=pts(sign*half)[i:i+2]
                H,I=pts(sign*half,.13)[i:i+2]
                m.quad('bordillo',F,G,I,H,nside,concrete)
                P,Q=pts(sign*outer,.13)[i:i+2]
                U,V=pts(-right-.22 if sign<0 else left+.22,.13)[i:i+2]
                m.quad('remate_acera',P,Q,V,U,UP,concrete)
            if i==lo or i==hi-1:
                end=lo if i==lo else hi
                if end in (0,len(q)-1):
                    for sign,outer in ((1,left),(-1,right)):
                        p0=pts(sign*half,.13)[end]; p1=pts(sign*outer,.13)[end]
                        facing=xyz[min(end+1,len(q)-1)]-xyz[max(end-1,0)]; facing[1]=0
                        if not end: facing=-facing
                        if not end: m.quad('remate_terminal',p0,p1,p1-[0,.32,0],p0-[0,.32,0],facing,concrete)
            for k,rows in enumerate(sidepoints):
                inward=n[i]*(1 if k==0 else -1); P,Q=rows[i],rows[i+1]; in_bore=q[i]>=south and q[i+1]<=north
                rail=P+inward*(p['east_cycle_m']+.12 if k==0 else p['west_walk_m']+.12); rail2=Q+inward*(p['east_cycle_m']+.12 if k==0 else p['west_walk_m']+.12)
                m.quad('barandilla',rail+[0,1.03,0],rail2+[0,1.03,0],rail2+[0,1.10,0],rail+[0,1.10,0],inward,metal)
                if i%3==0: m.quad('barandilla',rail+[0,.13,0],rail+.045*n[i]+[0,.13,0],rail+.045*n[i]+[0,1.1,0],rail+[0,1.1,0],inward,metal)
                py,qy=(P[1]+spring,Q[1]+spring) if in_bore else (max(P[1]+.18,ground(P[[0,2]])+.15),max(Q[1]+.18,ground(Q[[0,2]])+.15))
                m.quad('hastiales' if in_bore else 'muros_boca',P+[0,-.09,0],Q+[0,-.09,0],[Q[0],qy,Q[2]],[P[0],py,P[2]],inward,brick if in_bore else concrete)
            if q[i]>=south and q[i+1]<=north:
                rings=[]
                for k in (i,i+1):
                    tr=np.linspace(0,np.pi,19); off=.5*(left-right)+(.5*(left+right)+.22)*np.cos(tr); rings.append(xyz[k]+off[:,None]*n[k]+np.c_[np.zeros(19),spring+(apex-spring)*np.sin(tr),np.zeros(19)])
                for k in range(18):m.quad('boveda',rings[0][k],rings[1][k],rings[1][k+1],rings[0][k+1],[0,-1,0],vault)
                if i%12==0:
                    a0=xyz[i]+[0,apex-.1,0]; a1=xyz[i+1]+[0,apex-.1,0]; m.quad('luz',a0-.13*n[i],a1-.13*n[i],a1+.13*n[i],a0+.13*n[i],[0,-1,0],(.85,.85,.70),(.60,.57,.42))
        for portal,col,sign in ((south,corten,-1),(north,limestone,1)):
            idx=int(np.searchsorted(q,portal));
            if not lo<=idx<hi: continue
            cross=np.linspace(-right-.22,left+.22,31); xx=(cross-.5*(left-right))/(.5*(left+right)+.22); arch=spring+(apex-spring)*np.sqrt(np.maximum(0,1-xx*xx)); norm=sign*(xyz[min(idx+1,len(q)-1)]-xyz[idx-1]); norm[1]=0
            for k in range(len(cross)-1):
                r=xyz[idx]+cross[k]*n[idx]+[0,arch[k],0]; s=xyz[idx]+cross[k+1]*n[idx]+[0,arch[k+1],0]; top=max(r[1]+.45,s[1]+.45,ground(r[[0,2]])+.2,ground(s[[0,2]])+.2)
                m.quad('fachada',r,s,[s[0],top,s[2]],[r[0],top,r[2]],norm,col)
        assets=root/'assets/biblioteca/local/tuneles'/ident; assets.mkdir(parents=True,exist_ok=True); mesh=assets/'estructura.glb'; col=assets/'colision.glb'; m.write(mesh); m.write(col,('luz',)); published += [mesh,col]
        catalog['recursos']['modelos'].update({ident:str(mesh.relative_to(root)),ident+'_colision':str(col.relative_to(root))}); items.append(dict(id=ident,asset_id=ident,collision_asset_id=ident+'_colision',collision_layer=1,pos_xz=mid,y_offset=0.,snap_to_ground=False,rot_deg=0.,scale=1.))
    if zone not in zones['zonas']:zones['zonas'].append(zone)
    save(cat,catalog,1); save(zi,zones); save(zone_dir/'zona.json',dict(nombre=p['name'],activa=True)); save(zone_dir/'objetos.json',dict(items=items));
    qr=np.linspace(a-0.0,b-.3,325); path=at(qr); i=len(path)//2
    def route(off, forward):
        track=pts(off); result=np.stack([np.interp(qr,q,track[:,j]) for j in range(3)],axis=-1)
        return np.round(result if forward else result[::-1],4).tolist()
    routes=[dict(id='sur_norte',points=route(-1.63,True),cover_point=path[i].tolist()),dict(id='norte_sur',points=route(1.63,False),cover_point=path[i].tolist())]
    qa=root/w/'tunnel_tests'/f"{p['id']}.json"; save(qa,dict(routes=routes,floor=float(path[i,1]),ceiling=float(path[i,1]+apex),min_traversal_y=17.,min_exit_y=17.5,profile_status=p['profile_status']));return published+[qa]


def main():
    arg=argparse.ArgumentParser();arg.add_argument('site',type=Path);arg.add_argument('--base',required=True,type=Path);arg.add_argument('--root',type=Path,default=Path.cwd());a=arg.parse_args()
    for f in build(read(a.site),a.base.resolve(),a.root.resolve()):print(f.relative_to(a.root.resolve()))

if __name__=='__main__':main()
