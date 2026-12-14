"""Centro Cultural Doctor Madrazo, former fish market, Puertochico.

The roof of the separate market remains a native asset outside the stair and
entry strips. PNOA, cadastral parts, the 2016 architect's elevation, and present
photos ground the recreated shell. This is an exterior, not a floor plan.
"""
from __future__ import annotations

import argparse
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Polygon, box

from los_reginas import save
from monumento_incendio import limb, skin, texture
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, raw_group, reference

BASE = 'aabc154aa2574334107ace927ba9a96b5c50255c'
CH = ROOT/'data/processed/world/chunks/c_30_12'
REF = '6030053VP3163A'
ASSET='centro_madrazo'; ZONE='centro/'+ASSET
ANCHOR=np.array((-189.988,-4.673)); ANGLE=math.atan2(.930,8.450)
R=np.array([[math.cos(ANGLE),math.sin(ANGLE)],[-math.sin(ANGLE),math.cos(ANGLE)]])
DECK=18.234; FLOOR=18.278
P='cmd_'
MATS.update({P+k:(rgb,r,metal,P+t if t else None) for k,rgb,r,metal,t in (
    ('wall','f3f1e9',.94,0,'wall'),('stone','c0bfb8',.94,0,'stone'),('joint','aaa9a0',.98,0,None),
    ('ledge','aaa99e',.94,0,'stone'),('tile','9c7865',.94,0,'roof'),('darktile','876957',.94,0,'roof'),
    ('glass','36464b',.41,.18,None),('door','7d7161',.93,0,'wall'),('frame','dcd9ce',.93,0,'wall'),
    ('rail','303b40',.86,.25,None),('paver','ffffff',.96,0,'paver'),('tread','858482',.98,0,'stone'),
    ('riser','696969',.98,0,'stone'),('lamp','e3d1ac',.63,0,None),('plaque','414e55',.85,.1,None),
)})


def survey():
    j=json.loads((CH/'buildings_and_pois.json').read_text())
    b=next(v for v in j['buildings'] if v['ref_catastro']==REF)
    assert any(v['osm_id']=='node/6485122895' for v in b['ground_floor_pois'])
    parts=[Polygon(v['outer_ring_local']) for v in b['parts']]
    assert len(parts)==8 and all(p.is_valid for p in parts)
    return ANCHOR+j['chunk_center_world_xz'], parts


def local(p): return (p-ANCHOR)@R.T

def paver():
    # Three equal rhombi per hexagon give the plaza's alternating cube pattern.
    w,h=384,332; image=Image.new('RGB',(w,h),'#d7d5cf'); d=ImageDraw.Draw(image)
    for j in range(-2,5):
        for i in range(-2,5):
            x=128*i+64*(j%2); y=111*j; t=37.; a=64.
            for col,pts in (('#25292b',[(x,y),(x+a,y-t),(x+a,y+t),(x,y+2*t)]),
                            ('#a2a39e',[(x,y),(x-a,y-t),(x-a,y+t),(x,y+2*t)]),
                            ('#e3e1d9',[(x,y),(x+a,y-t),(x,y-2*t),(x-a,y-t)])):
                d.polygon(pts,fill=col,outline='#85847c')
    data=np.asarray(image).astype(float)
    return Image.fromarray(np.clip(data+np.random.default_rng(11).normal(0,3,(h,w,1)),0,255).astype('uint8'))


def textures():
    r=Image.new('RGB',(256,256),'#e2ddd5'); d=ImageDraw.Draw(r)
    for y in range(-32,256,32):
        d.line((0,y,256,y),fill='#a7a39e',width=2)
        for x in range(-24,285,13):d.line((x+(y//32%2)*6,y,x+(y//32%2)*6,y+29),fill='#bcb6ac',width=1)
    return {P+'wall':texture((243,240,235),7,4,1984),P+'stone':texture((213,211,204),24,12,2017),P+'roof':r,P+'paver':paver()}


def polytri(p):
    if p.is_empty: return []
    return [list(t.exterior.coords)[:3] for t in constrained_delaunay_triangles(p).geoms if t.area>1e-8]


def arch(u, bottom, spring, radius, n=20):
    return Polygon([(u-radius,bottom),(u+radius,bottom)]+[(u+radius*math.cos(a),spring+radius*math.sin(a)) for a in np.linspace(0,math.pi,n+1)])


def building(m,c):
    def panel(poly,mat,axis,pos,s,mesh=m):
        for q in polytri(poly):
            mesh.face(mat if mesh is c else P+mat,[(pos,y,u) if axis=='x' else (u,y,pos) for u,y in q],
                      normal=(s,0,0) if axis=='x' else (0,0,s))

    def box3(mat,axis,pos,s,u0,u1,y0,y1,t):
        m.box_outward(P+mat,(pos+s*t/2,(y0+y1)/2,(u0+u1)/2) if axis=='x' else ((u0+u1)/2,(y0+y1)/2,pos+s*t/2),
            (t,y1-y0,u1-u0) if axis=='x' else (u1-u0,y1-y0,t))

    def quoin(axis,pos,s,u,w,lo,hi):
        top=lo
        while top<hi-.005:
            q=min(hi,top+.48); box3('stone',axis,pos,s,u-w/2,u+w/2,top+.008,q,.075); top=q

    def frame(axis,pos,s,u,bt,hh,w,split=2):
        poly=box(u-w/2,bt,u+w/2,bt+hh)
        panel(poly.buffer(.043,join_style=2),'glass',axis,pos-s*.056,s)
        panel(poly.buffer(.075,join_style=2).difference(poly),'frame',axis,pos+s*.019,s)
        for j in range(1,split):
            v=u-w/2+j*w/split; box3('frame',axis,pos-s*.064,s,v-.021,v+.021,bt,bt+hh,.029)
        for j in range(1,3):
            y=bt+hh*j/3; box3('frame',axis,pos-s*.064,s,u-w/2,u+w/2,y-.025,y+.025,.027)
        box3('ledge',axis,pos,s,u-w/2-.07,u+w/2+.07,bt-.11,bt-.048,.145)
        return poly

    def kfish(axis,pos,s,u,y):
        def xf(p):
            a,b,d=p
            return (pos+s*(d+.12),b+y,u+a) if axis=='x' else (u+a,b+y,pos+s*(d+.12))
        skin(m,P+'stone',[(0,-.24,.03,.107,.08),(0,-.13,.10,.13,.10),(.03,.02,.083,.102,.100),
             (.10,.14,.03,.067,.057),(.035,.24,.019,.044,.036)],xf,n=12,ripple=.09)
        for sign in (-1,1):limb(m,P+'stone',[((.045,.18,.039),.047),((sign*.091,.282,.043),.052),((sign*.118,.32,.037),.018)],xf,n=7)

    def roof(x0,x1,z0,z1,y,h):
        mid=(z0+z1)/2; a,b=x0-.19,x1+.19; j,k=z0-.18,z1+.18
        for left,right,tag in ((j,mid,'tile'),(mid,k,'darktile')):
            yl=y+(h if left==mid else 0); yr=y+(h if right==mid else 0)
            m.face(P+tag,[(a,yl,left),(b,yl,left),(b,yr,right),(a,yr,right)],normal=(0,1,0))
            m.face(P+'wall',[(a,yl-.03,left),(b,yl-.03,left),(b,yr-.03,right),(a,yr-.03,right)],normal=(0,-1,0))
        for x,s in ((x0,-1),(x1,1)):
            panel(Polygon([(j,y-.02),(k,y-.02),(mid,y+h)]),'wall','x',x,s)
            for z,zz,ya,yb in ((j,mid,y,y+h),(mid,k,y+h,y)):
                m.beam(P+'ledge',(x+.23*s,ya-.01,z),(x+.23*s,yb-.01,zz),.16,.19)
        for z in (j,k):m.box_outward(P+'ledge',((x0+x1)/2,y-.13,z),(x1-x0+.50,.22,.17))

    # Principal volume with taller gable and regular fenestration on the north and east sides.
    eave=25.30; lx,rx,nz,sz=5.0,20.50,-2.10,11.90
    for axis,pos,s,lo,hi in (('x',lx,-1,nz,sz),('x',rx,1,nz,sz),('z',nz,-1,lx,rx),('z',sz,1,lx,rx)):
        gaps=[]
        for u in np.linspace(lo+1.6,hi-1.6,5):
            gaps.append(frame(axis,pos,s,float(u),22.67,1.33,.83))
            if axis=='x' and pos==lx and 0<=u<=8.5:continue
            if axis=='z' and pos==sz:continue
            a=arch(float(u),19.11,20.69,.63)
            panel(a,'glass',axis,pos-s*.075,s)
            panel(a.buffer(.16,join_style=2).difference(a),'stone',axis,pos+s*.035,s)
            box3('frame',axis,pos-s*.055,s,u-.041,u+.041,19.15,21.18,.054)
            for yy in (19.65,20.23,20.71):box3('frame',axis,pos-s*.057,s,u-.57,u+.57,yy-.023,yy+.023,.042)
            kfish(axis,pos,s,float(u),21.42); gaps.append(a)
        if axis=='x' and pos==lx:
            door=box(3.28,FLOOR,5.21,20.91); gaps.append(door)
            panel(door,'door',axis,pos+.032,s)
            panel(door.buffer(.14,join_style=2).difference(door),'stone',axis,pos-.035,s)
            box3('plaque',axis,pos,s,3.80,4.70,21.20,21.51,.036)
            kfish(axis,pos,s,4.25,21.88)
        shell=box(lo,17.90,hi,eave)
        panel(shell.difference(union_all(gaps)),'wall',axis,pos,s)
        panel(shell,'physics',axis,pos,s,c)
        for u in (lo+.22,hi-.22):quoin(axis,pos,s,u,.43,FLOOR,eave)
        for y,t in ((FLOOR+.06,.15),(24.94,.14),(25.19,.25)):
            box3('stone',axis,pos,s,lo-.08,hi+.08,y,y+.14,t)
    roof(lx,rx,nz,sz,eave,1.28)

    # Projecting two-level west portico, open across the three bays and both returns.
    py=24.73
    for axis,pos,s,lo,hi,bays,windows in (
        ('x',0.,-1,0.,8.50,(1.60,4.25,6.90),np.linspace(.93,7.57,6)),
        ('z',0.,-1,0.,5.,(2.53,),(1.55,3.49)),('z',8.50,1,0.,5.,(2.53,),(1.55,3.49)),
    ):
        radius=1.055 if axis=='x' else 1.59; spring=20.83; band=22.19
        ar=[arch(u,FLOOR-.17,spring,radius) for u in bays]
        rect=box(lo,FLOOR,hi,py)
        wall=rect.difference(union_all(ar))
        for u in windows:wall=wall.difference(frame(axis,pos,s,float(u),22.67,1.46,.73))
        panel(wall,'wall',axis,pos,s)
        panel(rect.intersection(box(lo,21.89,hi,py)),'wall',axis,pos-s*.29,-s)
        for u,a in zip(bays,ar):
            outer=arch(u,FLOOR-.17,spring,radius+.237)
            surround=outer.difference(a).intersection(box(lo,spring-.07,hi,py))
            panel(surround,'stone',axis,pos+s*.047,s)
            for k in range(1,9):
                t=k*math.pi/9
                q=Polygon([(u+r*math.cos(t+o),spring+r*math.sin(t+o)) for r,o in ((radius,-.006),(radius+.237,-.006),(radius+.237,.006),(radius,.006))])
                panel(q,'joint',axis,pos+s*.055,s)
            for k in range(18):
                a0,b0=k*math.pi/18,(k+1)*math.pi/18
                u0,y0=u+radius*math.cos(a0),spring+radius*math.sin(a0)
                u1,y1=u+radius*math.cos(b0),spring+radius*math.sin(b0)
                def xyz(uu,yy,xx):return (xx,yy,uu) if axis=='x' else (uu,yy,xx)
                m.face(P+'stone',[xyz(u0,y0,pos+s*.052),xyz(u1,y1,pos+s*.052),xyz(u1,y1,pos-s*.32),xyz(u0,y0,pos-s*.32)],
                       normal=(0,-1,-math.cos((a0+b0)/2)) if axis=='x' else (-math.cos((a0+b0)/2),-1,0))
            kfish(axis,pos,s,u,spring+radius+.255)
        limits=[lo]+[u+radius for u in bays]
        ends=[u-radius for u in bays]+[hi]
        for a,b in zip(limits,ends):
            quoin(axis,pos,s,(a+b)/2,b-a+.06,FLOOR,py if a==lo or b==hi else spring+.11)
            for y,w in ((FLOOR,.22),(FLOOR+.64,.12),(spring-.12,.21)):
                box3('stone',axis,pos,s,a-.09,b+.09,y,y+w,.21)
            q=(pos-s*.106,(FLOOR+spring)/2,(a+b)/2) if axis=='x' else ((a+b)/2,(FLOOR+spring)/2,pos-s*.106)
            c.box_outward('physics',q,(.36,spring-FLOOR,b-a+.10) if axis=='x' else (b-a+.10,spring-FLOOR,.36))
        for y,t in ((band,.32),(band+.19,.14),(py-.19,.29)):
            box3('ledge',axis,pos,s,lo-.18,hi+.18,y,y+.12,t)
    roof(0.,5.,0.,8.50,py,.80)
    # True porch soffit and three small hanging lanterns.
    m.face(P+'wall',[(0,22.25,0),(5,22.25,0),(5,22.25,8.5),(0,22.25,8.5)],normal=(0,-1,0))
    for z in (1.60,4.25,6.9):
        m.box_outward(P+'rail',(1.48,22.00,z),(.035,.51,.035))
        m.box_outward(P+'rail',(1.48,21.72,z),(.24,.065,.24))
        m.box_outward(P+'lamp',(1.48,21.555,z),(.14,.27,.14))
        for dx in (-.086,.086):
            for dz in (-.086,.086): m.box_outward(P+'rail',(1.48+dx,21.56,z+dz),(.022,.311,.022))
        m.box_outward(P+'rail',(1.48,21.40,z),(.19,.046,.19))

    # Lower south aisle and its arched opening, distinct from the later market roof.
    for axis,pos,s,lo,hi in (('x',5.4,-1,11.9,15.61),('x',20.49,1,11.9,15.61),('z',15.61,1,5.4,20.49)):
        e=22.31; panel0=box(lo,17.96,hi,e)
        centers=[(lo+hi)/2] if axis=='x' else [7.5,11.25,14.65,18.45]
        gaps=[]
        for u in centers:
            a=arch(u,FLOOR+.34,20.19,1.17 if axis=='x' else .88)
            panel(a.buffer(.043),'glass',axis,pos-s*.045,s); gaps.append(a)
            panel(a.buffer(.165,join_style=2).difference(a),'stone',axis,pos+s*.04,s)
        panel(panel0.difference(union_all(gaps)),'wall',axis,pos,s)
        panel(panel0,'physics',axis,pos,s,c)
        for q in (lo+.2,hi-.2):quoin(axis,pos,s,q,.40,FLOOR,e)
        box3('ledge',axis,pos,s,lo,hi,e-.17,e,.19)
    m.face(P+'tile',[(5.32,22.23,15.79),(20.64,22.23,15.79),(20.64,23.07,11.80),(5.32,23.07,11.80)],normal=(0,1,0))


# Native roof and retaining wall edits are limited to the overlap with this stair.
# Its low edge meets the west sidewalk, following the latter's longitudinal fall.
STAIR=Polygon([(-9.90,-21.45),(-4.72,-21.45),(-4.72,-7.15),(-9.31,-7.15)])


def access(m,c):
    def paving(p,y,mat,collide=True):
        for q in polytri(p):
            pos=[(x,y,z) for x,z in q]; uv=[(x/2.2,z/1.90) for x,z in q]
            m.face(P+mat,pos,uv,normal=(0,1,0))
            if collide:c.face('physics',pos,normal=(0,1,0))

    # Contiguous strip from the top of the stairs to the open porch. Keep its
    # edge flush with the surviving market roof, no new parapet across the walk.
    walkway=union_all([box(-4.78,-21.45,-2.70,-.08),box(-3.33,-9.35,3.96,12.25),
                       box(-2.50,-.22,5.,8.76),box(3.25,7.9,7.2,15.64),
                       box(4.17,15.60,21.95,18.60),box(5.05,-3.35,20.50,15.62)])
    # Walkable porch and threshold finish above the surrounding patterned paving.
    qp=box(-.15,.03,5.03,8.47)
    paving(walkway.difference(qp),DECK+.025,'paver')
    paving(qp,FLOOR,'paver')
    for z in (1.610,6.884):
        m.box_outward(P+'stone',(-.093,FLOOR+.26,z),(.47,.52,2.05))
        m.box_outward(P+'ledge',(-.085,FLOOR+.545,z),(.49,.069,2.13))
        c.box_outward('physics',(-.108,FLOOR+.254,z),(.43,.504,2.07))

    # The camera sees stone steps; the actor walks a continuous collision plane.
    z0,z1=-21.45,-7.15
    def q(t,z):
        mix=(z-z0)/(z1-z0)
        lowx=-9.90+.59*mix; lowy=15.55-.64*mix
        return (lowx+(-4.72-lowx)*t,lowy+(DECK+.023-lowy)*t,z)
    count=16
    for i in range(count):
        a,b=i/count,(i+1)/count
        al,ar=q(a,z0),q(a,z1); bl,br=q(b,z0),q(b,z1)
        alh=(al[0],bl[1],al[2]); arh=(ar[0],br[1],ar[2]);
        m.face(P+'riser',[al,ar,arh,alh],normal=(-1,0,0))
        m.face(P+'tread',[alh,arh,br,bl],normal=(0,1,0))
    # A compact bevel into the changing sidewalk grade prevents capsule edge catches.
    def ramp(t,z):
        x,y,zz=q(t,z)
        if t<0.:x=q(0,z)[0]-.52; y=q(0,z)[1]-.105
        return (x,y,zz)
    for a,b in ((-.1,0.),(0.,1.),(1.,1.06)):
        p0,p1,p2,p3=ramp(a,z0),ramp(a,z1),ramp(b,z1),ramp(b,z0)
        if b>1.0:p2=(-4.35,DECK+.025,z1);p3=(-4.35,DECK+.025,z0)
        c.face('physics',[p0,p1,p2],normal=(0,1,0))
        c.face('physics',[p0,p2,p3],normal=(0,1,0))
    for z,s in ((z0,-1),(z1,1)):
        a,b=q(0,z),q(1,z)
        pts=[(a[0],11.8,z),(b[0],11.8,z),b,a]
        for mesh,k in ((m,P+'riser'),(c,'physics')):mesh.face(k,pts,normal=(0,0,s))
    # Dark steel handrails follow the broad stair without blocking the approach.
    for z in (z0+.16,(z0+z1)/2,z1-.16):
        def r(t,h):
            x,y,z_=q(t,z); return (x,y+h,z_)
        for t in np.linspace(.055,.96,6):
            m.beam(P+'rail',r(t,0),r(t,.98),.041)
        m.beam(P+'rail',r(.035,1.01),r(.975,1.01),.052)
        if z in (z0+.16,z1-.16):
            for j in range(35):
                t=.065+.025*j
                m.beam(P+'rail',r(t,.065),r(t,.98),.018)
    for z in (z0-.045,z1+.045):
        for t in (0,.25,.50,.75):
            a,b=q(t,z),q(t+.25,z)
            pts=[a,b,(b[0],b[1]+.64,b[2]),(a[0],a[1]+.64,a[2])]
            c.face('physics',pts,normal=(0,0,-1));c.face('physics',pts[::-1],normal=(0,0,1))


def cut_vertical(planes, faces, stair):
    """Cut only sections of near-vertical native walls that cross the stair."""
    from shapely.geometry import LineString
    rows=np.column_stack(planes)
    select=np.ones(len(faces),dtype=bool)
    new=[]
    for i,face in enumerate(rows[faces]):
        pts=face[:,[0,2]]
        if np.ptp(face[:,1])<.2 or Polygon(pts).area>=.002:continue
        ij=max(((a,b) for a,b in ((0,1),(1,2),(0,2))),key=lambda ab:np.linalg.norm(pts[ab[1]]-pts[ab[0]]))
        a,b=pts[list(ij)]; v=b-a; mag=float(v@v)
        if mag<.001:continue
        span=LineString([a,b]).intersection(stair)
        if span.geom_type!='LineString' or span.length<.001:continue
        ts=((pts-a)@v)/mag
        lo,hi=sorted(float((np.array(p)-a)@v/mag) for p in (span.coords[0],span.coords[-1]))
        if hi-lo<1e-5:continue
        proj=np.column_stack((ts,face[:,1]))
        clipped=Polygon(proj).difference(box(lo,face[:,1].min()-1.,hi,face[:,1].max()+1.))
        weights=np.linalg.inv(np.column_stack((proj,np.ones(3))).T)
        sign=np.linalg.det(np.column_stack((proj,np.ones(3))))
        for pts_ in polytri(clipped):
            dst=np.column_stack((pts_,np.ones(3)))
            if np.linalg.det(dst)*sign<0:dst=dst[::-1]
            new.extend((weights@dst.T).T@face)
        select[i]=False
    if select.all():return faces,rows,0,0
    extra=np.asarray(new,dtype='<f4').reshape(-1,6)
    uniq,inds=np.unique(extra,axis=0,return_inverse=True)
    rem=np.concatenate((faces[select],(len(rows)+inds).reshape(-1,3).astype('<u4')))
    return rem,np.vstack((rows,uniq)),int((~select).sum()),len(extra)//3


def trim_gtab(base,parts):
    path=CH/'buildings_mesh.bin'; raw=reference(path,base)
    magic,v,count=struct.unpack_from('<4sII',raw); assert (magic,v,count)==(b'GTAB',2,12)
    shell=union_all(parts[:7]).buffer(.017)
    # Coordinate transform back to the chunk before clipping the one lower roof.
    from shapely.affinity import affine_transform
    from naves_gamazo import patch
    stair=affine_transform(STAIR,[R[0,0],R[1,0],R[0,1],R[1,1],*ANCHOR])
    assert stair.intersection(shell).area<.001 and 52<stair.intersection(parts[-1]).area<55
    out=bytearray(raw[:12]); off=12; groups={}; clipped={}
    for i in range(count):
        planes,inds,end=raw_group(raw,off,(3,3)); v=planes[0]
        drop=intersects_xy(shell,v[:,0],v[:,2])[inds].all(1)
        if drop.any():groups[i]=int(drop.sum())
        if i in (6,9,10):
            kept,rows,walls,pieces=cut_vertical(planes,inds[~drop],stair)
            blob=struct.pack('<II',len(rows),kept.size)+rows[:,:3].tobytes()+rows[:,3:].tobytes()+kept.tobytes()
            # Only the stair footprint can clip the native lower market volume.
            group,_,removed,added=patch(blob,0,(3,3),stair)
            if removed or walls:clipped[i]=(removed,added,walls,pieces)
            out+=group
        else:
            assert not drop.any()
            out+=raw[off:end]
        off=end
    assert off==len(raw) and groups=={6:94,9:94,10:27},groups
    assert clipped=={6:(0,0,4,12),9:(0,0,4,12),10:(2,8,0,0)},clipped
    return path,out,groups,clipped


def main(base):
    pos,parts=survey(); path,raw,removed,clipped=trim_gtab(base,parts)
    m,c=Mesh(),Mesh();building(m,c);access(m,c)
    dp=ROOT/'assets/biblioteca/local'/ZONE/'modelos';dp.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
    for k,mesh,t in ((ASSET,m,textures()),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        f=dp/(k+'.glb');glb(f,mesh,t,k);cat['recursos']['modelos'][k]=str(f.relative_to(ROOT))
    save(cp,cat,1)
    ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
    zp=ROOT/'assets/mapa/zonas'/ZONE;zp.mkdir(parents=True,exist_ok=True)
    save(zp/'zona.json',dict(id=ZONE,nombre='Centro Cultural Doctor Madrazo',activa=True,version=1))
    save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=pos.tolist(),rot_deg=math.degrees(ANGLE),
        snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    path.write_bytes(raw)
    print(ASSET,pos,'shell',removed,'stair trim',clipped)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',default=BASE);main(p.parse_args().base)
