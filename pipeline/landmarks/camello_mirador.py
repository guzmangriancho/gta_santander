"""Semicircular lookout and beach stair opposite Niño Neptuno, EPSG:25830.

Platform edge and the southern steps follow PNOA August 2023. Retaining wall
from the attributed Camello beach photographs. Native sidewalks keep all their
triangles and share the old cenefa and one UV projection with the new pieces.
"""
from __future__ import annotations
import json
import struct
import subprocess
from itertools import pairwise

import numpy as np
from shapely import LineString, Point, Polygon, set_precision, union_all

import camello_paseo_norte as north
from camello_paseo_norte import CID, JOIN, ROOT, WORLD, ZONE, read, save
from biblioteca_central import Mesh
from parque_vaca import native, triangles
from canon import DRESSED_STONE, STONE, texture

BASE='c7270146eed6fed81ce05393b30a92115aaec35a'
BEFORE_NORTH='3850409c4ff54cdf80ee067e8014f0208f272751'
ID='camello_mirador_neptuno'
O=np.array([1986.2,-896.4])
ARC=np.array([(1978.76,-904.34),(1981.50,-906.15),(1984.58,-905.85),(1987.08,-904.95),
    (1989.38,-903.41),(1991.29,-901.10),(1992.43,-898.80),(1993.16,-895.70),
    (1993.06,-892.71),(1992.60,-889.42),(1991.84,-887.02)])
STAIR_END=np.array([1997.10,-876.40])
STAIR_AXIS=STAIR_END-ARC[-1];STAIR_LEN=np.linalg.norm(STAIR_AXIS);STAIR_AXIS/=STAIR_LEN
STAIR_LEFT=np.array([-STAIR_AXIS[1],STAIR_AXIS[0]])
STAIR_WIDTH=2.60
STAIR_IN=ARC[-1]+STAIR_LEFT*STAIR_WIDTH
H=7.035
# (X,Z,Y) samples of the 1 m Cantabria MDS 2018–19, nearest dry pixels to
# 5 m terrain nodes. The exact compact set excludes the constant 1.56 m in sea.
SAND_LEVELS=[(1993,-895,1.91),(1998,-895,1.93),(2003,-895,2.01),
 (1993,-890,2.25),(1998,-890,2.19),(2003,-890,2.19),
 (1993,-885,2.60),(1998,-885,2.42),(2003,-885,2.40),
 (1993,-880,2.84),(1998,-880,2.73),(2003,-880,2.59),(2008,-880,2.57),
 (1993,-875,3.15),(1998,-875,3.15),(2003,-875,2.90),(2008,-875,2.75),(2013,-875,2.68),
 (1998,-870,3.60),(2003,-870,3.53),(2008,-870,3.23),(2013,-870,2.82),
 (2003,-865,3.71),(2008,-865,3.67),(2013,-865,3.22)]
MATS={**north.MATS,'baranda':('34588c',.58,.15,None),'escalon':('b9b3a4',.89,0,'remate')}


def git_file(ref,p):
    return subprocess.check_output(['git','show',f'{ref}:{p.relative_to(ROOT)}'],cwd=ROOT)


def original_rules(name):
    return json.loads(git_file(BEFORE_NORTH,ROOT/f'assets/mapa/zonas/{ZONE}/{name}.json'))


def definition():
    _,clip_axis=north.alignment()
    south=original_rules('superficies')['items'][0]
    # Place the pattern axis 1.4 m inland of the rail, including at the seam.
    raw=np.asarray(LineString(clip_axis).offset_curve(1.4,join_style=2).simplify(.07).coords)
    south_pts=np.asarray(south['franja_puntos_xz']);raw[-1]=south_pts[0]
    path=np.vstack((raw,south_pts[1:])).round(4);seg=np.diff(path,axis=0);lens=np.linalg.norm(seg,axis=1);unit=seg/lens[:,None]
    station=np.r_[0.,np.cumsum(lens)]; phase=station[len(raw)-1]; across=np.column_stack((-unit[:,1],unit[:,0]))
    def uv(q):
        diff=q[None,:]-path[:-1];t=np.sum(diff*unit,axis=1);clamp=np.clip(t,0,lens); foot=diff-unit*clamp[:,None]
        k=int(np.argmin(np.sum(foot**2,axis=1)));v=float(diff[k]@across[k]);along=t[k] if (k==0 and t[k]<0 or k==len(lens)-1 and t[k]>lens[k]) else clamp[k];u=station[k]+along-round(float(phase),4)
        return (u/7.2,float(np.clip((v+.22)/2.45,.002,.998)))
    south['franja_puntos_xz']=path.round(4).tolist();south['usar_polilinea']=True;south['fase_m']=round(float(phase),4)
    return south,uv


def patch_ground():
    p=WORLD/CID/'terrain_mesh.bin'; data=git_file(BASE,p)
    assert struct.unpack_from('<4sIII',data)==(b'GTAT',1,101,101)
    v,n=np.frombuffer(data,'<f4',101*101*6,16).reshape(2,101,101,3).copy(); y=v[:,:,1]; before=y.copy()
    center=north.center(CID); road,mark,ped=native(CID); protected=union_all([road,mark,ped]); seen=[]
    for x,z,w in SAND_LEVELS:
        assert protected.distance(Point(x,z))>(.90 if (x,z)==(1993,-875) else 2.5), (x,z)
        k,j=np.rint((np.array([x,z])-center+250)/5).astype(int)
        assert (v[j,k,[0,2]]+center==[x,z]).all() and 0<k<100 and 0<j<100
        new=min(float(y[j,k]), w)
        if y[j,k]-new > .12:
            y[j,k]=new;seen.append((j,k))
    assert 16<len(seen)<=len(SAND_LEVELS) and np.max(before-y)<4.2
    dz,dx=np.gradient(y,5.,5.); nn=np.stack((-dx,np.ones_like(y),-dz),-1);nn/=np.linalg.norm(nn,axis=-1,keepdims=True)
    for j,k in seen:n[j-1:j+2,k-1:k+2]=nn[j-1:j+2,k-1:k+2]
    assert (before[[0,-1]]==y[[0,-1]]).all() and (before[:,[0,-1]]==y[:,[0,-1]]).all()
    north.write_atomic(p,data[:16]+v.tobytes()+n.tobytes());north.write_atomic(p.with_name('terrain_heightmap.bin'),y.tobytes())
    from hernan_cortes import grid
    grid.cache_clear()
    print('Lowered coastal terrain vertices:',len(seen))


def south_edge(old):
    # The wall visible in PNOA continues beside the stair. Keep the upper rail
    # high on the promenade; snapping it to the lowered beach hangs it in air.
    axis=np.asarray([STAIR_IN.tolist()]+old['puntos_xz'][4:9]); ped=north.surface_sampler(); ys=[H]
    for j,q in enumerate(axis[1:],1):
        gt=north.ground(*q); top=ped(q,True)[0]
        ys.append(top if j<3 else gt+(top-gt)*max(0.,(5-j)/2.))
    return axis,np.array(ys)


def piece(uv,north_shape,north_height,inner_height,north_outer,join_height,south,levels):
    m,c=Mesh(),Mesh();terrain=north.ground;ped=north.surface_sampler();r=north.surface_sampler(True)
    road,mark,walk=native(CID);built=union_all([road,mark,walk]);
    dry_side=np.asarray(LineString(south).offset_curve(3.40,join_style=2).coords)
    # Include the local gap between the original kerb and promenade here only.
    # PNOA shows a flush paved front, not a strip of lawn at the lookout.
    lay=Polygon([*ARC,*south,*dry_side[::-1],(1980.7,-883.5),(1970.5,-903.4),(1973.7,-904.7)]).buffer(0)
    stair=Polygon([ARC[-1],STAIR_END,STAIR_END+STAIR_LEFT*STAIR_WIDTH,STAIR_IN])
    lay=lay.difference(stair)
    deck=set_precision(lay.difference(union_all([built.buffer(.00015),north_shape])),.0001)
    assert 80<deck.area<510 and deck.intersection(built).area<.0001 and deck.intersection(stair).area<.0001
    assert deck.intersection(north_shape).area < 1e-6
    seam=deck.boundary.intersection(north_shape.boundary)
    assert seam.length>2.0,seam.length
    print('Shared edge %.3f m; no overlapping pave faces' % seam.length)
    def world(q,h):return (q[0]-O[0],h,q[1]-O[1])
    def add(mesh,key,ps,hint,uvs=None):
        ps=np.round(np.asarray(ps,dtype=float),5)
        for order in ((0,1,2),(0,2,3)) if len(ps)==4 else ((0,1,2),):
            t=ps[list(order)];n=np.cross(t[1]-t[0],t[2]-t[0])
            if np.linalg.norm(n)<1e-5 or abs(float(n@hint))<1e-7:continue
            if n@hint<0:n=-n
            mesh.face(key,t,[uvs[i] for i in order] if uvs is not None else None,normal=n)
    south_line=LineString(south);stations=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(south,axis=0),axis=1))]
    def floor(q):
        py,dp=ped(q,True);ry,dr=r(q,True);near,d=(py,dp) if dp<dr else (ry,dr)
        top=H+(near-H)*max(0.,1.-d/2.)
        p=Point(q); ds=p.distance(seam)
        south_d=p.distance(south_line)
        if south_d<2.:top+=(float(np.interp(south_line.project(p),stations,levels))-top)*max(0.,1.-south_d/2.)*min(1.,d/.10)
        if p.distance(LineString([ARC[-1],STAIR_IN])) < .0003:
            return H
        if ds<1.5:
            nearq=np.asarray(seam.interpolate(seam.project(p)).coords[0])
            face_height = north_height if north_outer.distance(Point(nearq))<.0002 else inner_height
            top+=(face_height(nearq)-top)*max(0.,1.-ds/1.5)*min(1.,d/.02+.00001)
        return top
    for xy in triangles(deck,.85):
        vs=[world(q,floor(q)) for q in xy]
        add(m,'remate',vs,(0,1,0),[uv(q) for q in xy]);add(c,'physics',vs,(0,1,0))
    # Curved ashlar wall and the low stone coping from the beach-side photo.
    # End cap on the top of the stair uses the same point, not another panel.
    run=0.
    y_arc=np.array([floor(q) for q in ARC]);y_arc[0]=join_height
    y_arc[-1]=H
    delta=np.diff(ARC,axis=0);delta/=np.linalg.norm(delta,axis=1)[:,None]
    normal=np.column_stack((delta[:,1],-delta[:,0]))
    miter=normal[1:]+normal[:-1];miter/=np.linalg.norm(miter,axis=1)[:,None]
    miter=np.vstack((normal[0],miter/(miter*normal[:-1]).sum(axis=1)[:,None],normal[-1]))
    miter[0]=0.  # vertical joined end; all rings share corners
    for i,(a,b) in enumerate(pairwise(ARC)):
        diff=b-a;n=np.array([diff[1],-diff[0]])/np.linalg.norm(diff)
        h0,h1=y_arc[i:i+2];tail=(min(2.25,terrain(*a)-.6),min(2.25,terrain(*b)-.6));
        for lo,hi,key in ((0,.31,'zocalo'),(.31,.93,'sillar'),(.93,1.,'albardilla')):
            def pti(j,s,hi,t):return world(ARC[j]+(.17*(1-t))*miter[j],s+(hi-s)*t)
            ps=[pti(i,tail[0],h0,lo),pti(i+1,tail[1],h1,lo),pti(i+1,tail[1],h1,hi),pti(i,tail[0],h0,hi)]
            end=run+np.linalg.norm(diff)
            add(m,key,ps,(n[0],0,n[1]),[(u/2.4,p[1]/1.5) for u,p in zip((run,end,end,run),ps)])
        add(c,'physics',[world(a,tail[0]),world(b,tail[1]),world(b,h1+.92),world(a,h0+.92)],(n[0],0,n[1]))
        run+=np.linalg.norm(diff)
    for i,(a,b) in enumerate(pairwise(south)):
        delta=b-a;u=delta/np.linalg.norm(delta); n=np.array([u[1],-u[0]])
        h0,h1=levels[i:i+2]
        toe0,toe1=[min(top-.20,terrain(*q)-.30) for q,top in ((a,h0),(b,h1))]
        ps=[world(a,toe0),world(b,toe1),world(b,h1),world(a,h0)]
        add(m,'sillar',ps,(n[0],0,n[1]),[(0,toe0),(np.linalg.norm(delta)/2.4,toe1),(np.linalg.norm(delta)/2.4,h1),(0,h0)])
        add(c,'physics',[*ps[:2],world(b,h1+.88),world(a,h0+.88)],(n[0],0,n[1]))
    # Stair is inset into the adjoining sand. Constant 17–20 cm risers, a
    # generous intermediate landing, and a collision ramp for the controller.
    low=max(3.10,terrain(*(STAIR_END+.5*STAIR_LEFT*STAIR_WIDTH))+.015)
    assert low<3.85,low
    steps=20;landing=1.85;tread=(STAIR_LEN-landing)/steps
    Q=lambda u,v:ARC[-1]+STAIR_AXIS*u+STAIR_LEFT*v
    V=lambda u,v,y:world(Q(u,v),y)
    ends=[i*tread+(landing if i>10 else 0) for i in range(steps+1)]
    ys=np.linspace(H,low,steps+1)
    for i,(u,w) in enumerate(pairwise(ends)):
        hi,lo=ys[i:i+2]
        if i==10:
            end=u+landing
            add(m,'escalon',[V(u,0,hi),V(end,0,hi),V(end,STAIR_WIDTH,hi),V(u,STAIR_WIDTH,hi)],(0,1,0),[(0,0),(0,1),(1,1),(1,0)])
            for lateral,s in ((0.,-1),(STAIR_WIDTH,1)):
                add(m,'sillar',[V(u,lateral,terrain(*Q(u,lateral))-.35),V(end,lateral,terrain(*Q(end,lateral))-.35),V(end,lateral,hi),V(u,lateral,hi)],(STAIR_LEFT[0]*s,0,STAIR_LEFT[1]*s))
            u=end
        top=[V(u,0,lo),V(w,0,lo),V(w,STAIR_WIDTH,lo),V(u,STAIR_WIDTH,lo)]
        add(m,'escalon',top,(0,1,0),[(0,0),(0,.45),(1,.45),(1,0)])
        add(m,'albardilla',[V(u,0,lo),V(u,STAIR_WIDTH,lo),V(u,STAIR_WIDTH,hi),V(u,0,hi)],(STAIR_AXIS[0],0,STAIR_AXIS[1]))
        for lateral,s in ((0.,-1),(STAIR_WIDTH,1)):
            z0=min(lo-.13,terrain(*Q(u,lateral))-.25);z1=min(lo-.13,terrain(*Q(w,lateral))-.25)
            add(m,'sillar',[V(u,lateral,z0),V(w,lateral,z1),V(w,lateral,lo),V(u,lateral,lo)],(STAIR_LEFT[0]*s,0,STAIR_LEFT[1]*s))
    add(m,'sillar',[V(STAIR_LEN,0,terrain(*Q(STAIR_LEN,0))-.22),V(STAIR_LEN,STAIR_WIDTH,terrain(*Q(STAIR_LEN,STAIR_WIDTH))-.22),V(STAIR_LEN,STAIR_WIDTH,low),V(STAIR_LEN,0,low)],(STAIR_AXIS[0],0,STAIR_AXIS[1]))
    for u,w,h0,h1 in ((0,ends[10],H,ys[10]),(ends[10],ends[10]+landing,ys[10],ys[10]),(ends[10]+landing,STAIR_LEN,ys[10],low)):
        add(c,'physics',[V(u,0,h0),V(w,0,h1),V(w,STAIR_WIDTH,h1),V(u,STAIR_WIDTH,h0)],(0,1,0))
        for v in (.05,STAIR_WIDTH-.05):
            m.beam('baranda',V(u,v,h0+.91),V(w,v,h1+.91),.055)
            for t in np.linspace(0.,1.,max(2,round((w-u)/1.56))+1):
                length=u+(w-u)*t;y=h0+(h1-h0)*t
                if t==1. and w<STAIR_LEN:continue
                m.beam('baranda',V(length,v,y),V(length,v,y+.91),.040)
    print('Mirador span %.2f m, surface %.2f m², stair end %.3f m; 20 risers' % (run,deck.area,low))
    return m,c,y_arc


def install():
    patch_ground()
    surface,uv=definition()
    axis,surf,footprint,height,inner_height,outer=north.install_north(uv)
    r=original_rules('tramos');south_path,south_y=south_edge(r['items'][0]);
    m,c,t=piece(uv,footprint,height,inner_height,outer,surf[-1],south_path,south_y)
    out=ROOT/f'assets/biblioteca/local/{ZONE}/modelos'; repos=ROOT/f'assets/mapa/zonas/{ZONE}'
    path=ROOT/'assets/biblioteca/catalogo/indice.json';cat=read(path)
    for name,mesh,images in ((ID,m,{'cenefa':north.cenefa_image(),'sillar':texture(DRESSED_STONE),'remate':texture(STONE)}),(ID+'_col',c,{})):
        f=out/(name+'.glb');north.atomic_glb(f,mesh,images,name,materials=MATS,filter_collapsed=True);cat['recursos']['modelos'][name]=str(f.relative_to(ROOT))
    save(path,cat,1)
    p=repos/'objetos.json';o=read(p);o['items']=[i for i in o['items'] if i['id']!=ID]+[dict(id=ID,asset_id=ID,pos_xz=O.tolist(),snap_to_ground=False,is_building=False,collision_asset_id=ID+'_col',collision_layer=4)];save(p,o)
    p=repos/'tramos.json';north_rail=r['items'][0].copy();south=r['items'][0].copy()
    # The one mirrored arc branches off the former straight course. Only one
    # instance owns the north connection; the stair mouth is deliberately open.
    north_rail['puntos_xz']=np.vstack([axis,ARC[1:]]).round(4).tolist();north_rail['cotas_y']=[round(x,3) for x in [*surf,*t[1:]]]
    south['id']='camello_barandilla_embocadura_sur';south['puntos_xz']=south_path.round(4).tolist()+south['puntos_xz'][9:];south['cotas_y']=south_y.round(3).tolist()+[None]*(len(south['puntos_xz'])-len(south_y))
    r['items']=[north_rail,south];save(p,r)
    p=repos/'superficies.json';s=original_rules('superficies');s['items'][0]=surface;save(p,s)

if __name__=='__main__':install()
