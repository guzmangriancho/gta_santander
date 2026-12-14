"""Pedestrian tunnel variant on an OSM corridor with a daylight gallery."""
import argparse
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import box
from .build import Model, clip_new, deck_triangles, read, save
from .bore import cut_existing_contour
from .geometry import footprint, lateral, span
from .mesh_io import Terrain, clip_triangles, encode_chunks, read_chunks

UP=(0.,1.,0.)


def build(p,base,root):
    assert root!=base
    w=Path('data/processed/world'); ix=read(base/w/'world_index.json'); e,n=ix['origin_e_n_m']
    source=read(base/'datos_reales/vectorial/peatonal_osm.geojson')['features']; lines={f['properties']['osm_id']:f['geometry'] for f in source if f['properties']['osm_id'] in [p[k] for k in ('west_osm','tunnel_osm','east_osm')]}
    pieces=[np.asarray(lines[p[k]]['coordinates'])*[1,-1]+[-e,n] for k in ('west_osm','tunnel_osm','east_osm')]
    assert np.allclose(pieces[0][-1],pieces[1][0]) and np.allclose(pieces[1][-1],pieces[2][0]); xyz2=np.vstack([pieces[0][:-1],pieces[1][:-1],pieces[2]]); orig=np.c_[xyz2[:,0],np.zeros(len(xyz2)),xyz2[:,1]]; ss=span(orig); ss-=ss[len(pieces[0])-1]; length=ss[len(pieces[0])+len(pieces[1])-2]; assert 320<length<334
    a=p['grade_profile'][0][0]; b=p['terminal_station_m']; gal=p['gallery_start_m']; grade=PchipInterpolator(*np.asarray(p['grade_profile']).T)
    q=np.unique(np.r_[np.arange(a,b,.7),ss[(ss>a)&(ss<b)],gal,0.,1.0,length,b]); xyz=np.stack([np.interp(q,ss,orig[:,0]),grade(q),np.interp(q,ss,orig[:,2])],axis=-1); side=lateral(xyz)
    hf=p['bore_width_m']/2; width=np.interp(q,[a,-14,0,gal-8,gal,length,b],[2.18,2.,hf,hf,2.4,2.55,2.12]); height=p['bore_height_m']
    def side_at(u,y=0): return xyz+side*np.broadcast_to(u,(len(q),))[:,None]+[0,y,0]
    left,right=side_at(width),side_at(-width); cov=footprint(left,right)
    def patch(lo,hi,extra):
        m=(q>=lo)&(q<=hi); return footprint(side_at(width+extra)[m],side_at(-width-extra)[m])
    west_open=patch(a,1.,.17)
    east_open=patch(gal,b,.18)
    opening=west_open.union(east_open); chunks=[]
    for row in ix['chunks']:
        x,z=row['center_world_xz']; region=box(x-250,z-250,x+250,z+250)
        if cov.intersects(region):
            path=w/row['dir']; c=np.array([x,0.,z]); chunks.append((row['id'],path,c,region,Terrain(base/path/'terrain_mesh.bin',c)))
    def ground(v):
        t=min(chunks,key=lambda x:np.linalg.norm(np.maximum(np.abs(x[2][[0,2]]-v)-249.999,0.)))[-1];return t.point(v)
    def station(v):
        xy=orig[:,[0,2]]; seg=xy[1:]-xy[:-1]; mag=np.maximum(np.sum(seg*seg,axis=1),1.e-9); frac=np.clip(np.sum((v-xy[:-1])*seg,axis=1)/mag,0,1); i=np.argmin(np.linalg.norm(xy[:-1]+seg*frac[:,None]-v,axis=1));return ss[i]+frac[i]*(ss[i+1]-ss[i])
    floor=list(deck_triangles(left,right,(.33,.32,.31,1.))); paths=[]
    for id,path,c,region,terr in chunks:
        hole=opening.intersection(region)
        if not hole.is_empty:
            src=base/path/'terrain_contour.bin'; dest=root/path/'terrain_contour.bin'
            if src.exists(): cut_existing_contour(src,dest,c,hole)
            else: terr.clip(dest,hole)
            paths.append(dest)
        f=read_chunks(base/path/'pedestrian_mesh.bin',b'GTAP')[0];f[:,:,:3]+=c
        def cut(f):
            v=f[:,:3].mean(0); d=station(v[[0,2]]); th=ground(v[[0,2]]);
            return bore_cut if 1.<=d<=gal and v[1]<min(th-1.7,float(grade(d))+1.5) else None
        bore_cut=patch(1.,gal,.10)
        rr=clip_triangles(f,lambda _face:hole,hole) if not hole.is_empty else f
        rr=clip_triangles(rr,cut,bore_cut); extra=np.asarray(list(clip_new(floor,region))).reshape(-1,3,10); dest=root/path/'pedestrian_mesh.bin';encode_chunks(dest,[np.concatenate([rr,extra])],b'GTAP',2,c);paths.append(dest)
        if not hole.is_empty:
            f=read_chunks(base/path/'roads_mesh.bin',b'GTAR'); out=[]
            for gi,group in enumerate(f):
                group[:,:,:3]+=c
                # Keep all carriageways and markings. Trim terrain-level sidewalk
                # slivers at the edge of the east opening and keep the west tight.
                trim=west_open.union(east_open.buffer(.46,cap_style=2,join_style=2)).intersection(region)
                out.append(clip_triangles(group,lambda _face:trim,trim) if gi==2 and not trim.is_empty else group)
            dest=root/path/'roads_mesh.bin';encode_chunks(dest,out,b'GTAR',3,c);paths.append(dest)
    m=Model(xyz[len(q)//2,[0,2]].tolist()); stone=(.46,.42,.37); mortar=(.28,.26,.235); concrete=(.64,.60,.53); warm=(.89,.79,.53)
    for i in range(len(q)-1):
        full=q[i]>=0 and q[i+1]<=gal; gallery=q[i]>=gal and q[i+1]<=length
        for sign,arr in ((1,left),(-1,right)):
            P,Q=arr[i],arr[i+1]; normal=-side[i]*sign
            if full or (gallery and sign<0): y0=1.9 if full else 2.72; y1=y0
            elif gallery:
                y0=.70; y1=.70
                top0=max(.96,ground((P+side[i]*.29)[[0,2]])-P[1]); top1=max(.96,ground((Q+side[i+1]*.29)[[0,2]])-Q[1]);
                # Fill the exposed retaining bank beside the gallery instead of
                # looking out onto the underside of the terrain mesh.
                A=P+[0,.70,0]; B=Q+[0,.70,0]; E=A+side[i]*4.9+[0,max(.18,top0-.70),0]; F=B+side[i+1]*4.9+[0,max(.18,top1-.70),0]
                m.quad('banco_talud',A,B,F,E,UP,(.31,.35,.29));
                m.quad('banco_talud',E,F,F+[0,1.2,0],E+[0,1.2,0],normal,(.31,.35,.29))
            else:
                y0=max(.16,ground((P-normal*.17)[[0,2]])-P[1]+.11)
                y1=max(.16,ground((Q+side[i+1]*sign*.17)[[0,2]])-Q[1]+.11)
            m.quad('muro',P-[0,.04,0],Q-[0,.04,0],Q+[0,y1,0],P+[0,y0,0],normal,stone if full else concrete)
            if not full:
                P1=P+[0,y0,0]; Q1=Q+[0,y1,0]
                out0=side[i]*sign; out1=side[i+1]*sign
                m.quad('remate',P1,Q1,Q1+out1*.31,P1+out0*.31,UP,concrete)
                if q[i]>=length:
                    # A narrow shoulder meets the original verge outside the
                    # retaining wall. Sample at the outer edge to follow grade.
                    T=P1+out0*.31; U=Q1+out1*.31
                    H=T+out0*.44; K=U+out1*.44
                    H[1]=ground(H[[0,2]])+.045;K[1]=ground(K[[0,2]])+.045
                    m.quad('arcen_este',T,U,K,H,UP,(.34,.38,.31))
        if full:
            ang=np.linspace(0,np.pi,15)
            def ring(k):return xyz[k]+width[k]*np.cos(ang)[:,None]*side[k]+np.c_[np.zeros(15),1.9+(height-1.9)*np.sin(ang),np.zeros(15)]
            A,B=ring(i),ring(i+1)
            for j in range(14):m.quad('boveda',A[j],B[j],B[j+1],A[j+1],[0,-1,0],stone if int(q[i]//4)%5 else mortar)
        if gallery:
            A,B=xyz[i]+[0,2.72,0],xyz[i+1]+[0,2.72,0]; P,Q=side[i]*width[i],side[i+1]*width[i+1]
            m.quad('galeria',A-P,B-Q,B+Q,A+P,[0,-1,0],concrete)
            m.quad('cubierta_galeria',A-P+[0,.20,0],B-Q+[0,.20,0],B+Q+[0,.20,0],A+P+[0,.20,0],UP,concrete)
            m.quad('canto_galeria',A+P,B+Q,B+Q+[0,.20,0],A+P+[0,.20,0],side[i],concrete)
            # Above the covered end, join existing grades without leaving the
            # rectangular contour cut open all the way up to the sky.
            def fill(k):
                edge=side[k]*(width[k]+.20)
                ring=[xyz[k]-edge,xyz[k]+edge]; top=[ground(v[[0,2]]) for v in ring]
                for j,v in enumerate(ring):v[1]=max(v[1]+2.91,top[j]+.015)
                return ring
            C,D=fill(i); E,F=fill(i+1)
            m.quad('terreno_sobre_galeria',C,E,F,D,UP,(.37,.42,.36))
            for G,H,n in [(C,E,-side[i]),(D,F,side[i])]:
                g=G.copy(); h=H.copy();g[1]=A[1]+.17;h[1]=B[1]+.17
                m.quad('encuentro_cubierta',G,H,h,g,n,concrete)
            if int(q[i]/2.8)!=int(q[i+1]/2.8):
                P=left[i];m.quad('pilar',P,P+side[i]*.21,P+side[i]*.21+[0,2.72,0],P+[0,2.72,0],-side[i],concrete)
        if full and i%7==0:
            A,B=xyz[i]+[0,height-.045,0],xyz[i+1]+[0,height-.045,0];m.quad('luz',A-side[i]*.068,B-side[i+1]*.068,B+side[i+1]*.068,A+side[i]*.068,[0,-1,0],warm,[.70,.58,.25])
    k=np.searchsorted(q,length)
    C,D=fill(k); P,Q=left[k]+[0,2.70,0],right[k]+[0,2.70,0]
    hn=xyz[k+1]-xyz[k-1]; hn[1]=0.
    m.quad('frente_galeria',P,Q,C,D,hn,concrete)
    for cap0,cap1 in ((0.,1.),):
        ia=np.searchsorted(q,cap0); ib=np.searchsorted(q,cap1)
        roof=[]
        for k in (ia,ib):
            P=left[k].copy(); Q=right[k].copy(); P[1]=max(P[1]+height+.19,ground(P[[0,2]])+.02); Q[1]=max(Q[1]+height+.19,ground(Q[[0,2]])+.02); roof.append((P,Q))
        m.quad('tapa_oeste',roof[0][0]+side[ia]*.24,roof[1][0]+side[ib]*.24,roof[1][1]-side[ib]*.24,roof[0][1]-side[ia]*.24,UP,stone)
    for spot,sgn in ((0.,-1),(gal,1)):
        k=np.searchsorted(q,spot); coord=np.linspace(-width[k],width[k],30); aa=1.9+(height-1.9)*np.sqrt(1.-np.clip(coord/width[k],-1,1)**2); hn=sgn*(xyz[k+1]-xyz[k-1]);hn[1]=0.
        for i in range(len(coord)-1):
            P=xyz[k]+coord[i]*side[k]+[0,aa[i],0];Q=xyz[k]+coord[i+1]*side[k]+[0,aa[i+1],0]; h=max(P[1]+.32,Q[1]+.32,ground(P[[0,2]])+.10,ground(Q[[0,2]])+.10)
            m.quad('fronton',P,Q,[Q[0],h,Q[2]],[P[0],h,P[2]],hn,stone)
    ident=p['id']
    ca=root/'assets/biblioteca/catalogo/indice.json'; cat=read(ca)
    cat['recursos']['modelos'].pop(ident,None)
    cat['recursos']['modelos'].pop(ident+'_colision',None)
    placed=[]
    # Zone objects stream with their anchor chunk. Give each cell its own
    # shell so neither portal depends on the central chunk being loaded.
    for ck,_,center,_,_ in chunks:
        cm=Model(center[[0,2]])
        for material,(faces,params) in m.rows.items():
            fs=np.asarray(faces)
            if not fs.size: continue
            ws=fs[:,:,:3].mean(axis=1)+m.origin-center
            mask=(ws[:,0]>=-250)&(ws[:,0]<250)&(ws[:,2]>=-250)&(ws[:,2]<250)
            if not mask.any(): continue
            part=fs[mask].copy();part[:,:,:3]+=m.origin-center
            cm.rows[material]=(list(part),params)
        if not cm.rows: continue
        asset=f'{ident}_{ck}'; ap=root/'assets/biblioteca/local/tuneles'/asset; ap.mkdir(parents=True,exist_ok=True)
        ag=ap/'estructura.glb';cg=ap/'colision.glb';cm.write(ag);cm.write(cg,('luz',));paths.extend([ag,cg])
        cat['recursos']['modelos'].update({asset:str(ag.relative_to(root)),asset+'_colision':str(cg.relative_to(root))})
        placed.append(dict(id=asset,asset_id=asset,collision_asset_id=asset+'_colision',collision_layer=2,pos_xz=center[[0,2]].tolist(),y_offset=0.,snap_to_ground=False,rot_deg=0.,scale=1.))
    save(ca,cat,1)
    zi=root/'assets/mapa/indice_zonas.json';zs=read(zi); z='tuneles/'+ident
    if z not in zs['zonas']:zs['zonas'].append(z)
    save(zi,zs);zd=root/'assets/mapa/zonas'/z;save(zd/'zona.json',dict(nombre=p['name'],activa=True))
    save(zd/'objetos.json',dict(items=placed))
    qr=np.linspace(a+1.3,b-1.2,215); qa=root/w/'tunnel_tests'/f'{ident}.json'; points=[[float(np.interp(x,q,xyz[:,i])) for i in range(3)] for x in qr]; save(qa,dict(points=points,length_plan_m=float(length),gallery_start_m=gal,profile_status=p['disclaimer'],chunks=[{'id':i,'center':c.tolist()} for i,_,c,_,_ in chunks]));return paths+[qa]


def main():
    ap=argparse.ArgumentParser();ap.add_argument('site',type=Path);ap.add_argument('--base',type=Path,required=True);ap.add_argument('--root',type=Path,default=Path.cwd());a=ap.parse_args()
    for f in build(read(a.site),a.base.resolve(),a.root.resolve()):print(f.relative_to(a.root.resolve()))

if __name__=='__main__':main()
