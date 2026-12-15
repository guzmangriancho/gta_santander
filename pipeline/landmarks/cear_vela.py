"""Build the CEAR de Vela exterior and its Puertochico hardstanding.

PX are traced from the IGN orthophoto; see docs/CEAR_VELA.md. No boats,
interiors, public-road edits or Gamazo/Duna works are included.
"""
from __future__ import annotations

import json
import math
import struct
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import Point, Polygon, box as rect
from shapely.geometry.polygon import orient

from hernan_cortes import ground
from los_reginas import box, save
from mortera_iglesia import MATS, Mesh, glb
from nautica_planetario import edge
from parque_vaca import surface

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_31_11'
ZONE = 'centro/cear_vela'
ASSET = 'cear_vela'
REF = '6226001VP3162E'
ORIGIN = np.array((828.,-34.))
ANG = math.radians(9.974)
ROT = np.array(((math.cos(ANG),math.sin(ANG)),(-math.sin(ANG),math.cos(ANG))))
P = 'cv_'
MATS.update({P+key:v for key,v in {
    'stone':('dbceba',.87,0.,'cv_stone'), 'stem':('a19a88',.91,0.,'cv_stone'),
    'quay':('908774',.97,0.,'cv_rubble'), 'sett':('98958c',.94,0.,'cv_sett'),
    'concrete':('b8b4a8',.94,0.,'cv_concrete'), 'mark':('d5d4bb',.95,0.,None),
    'roof':('636b71',.71,.25,'cv_zinc'), 'roof_b':('737a7f',.72,.25,'cv_zinc'),
    'skylight':('57737f',.38,.20,None),
    'skylight_b':('6c8188',.39,.18,None), 'frame':('41474a',.65,.22,None),
    'bronze':('6d604c',.68,.22,None), 'glass_a':('657983',.40,.18,'cv_glass_a'),
    'glass_b':('586e7a',.42,.19,'cv_glass_b'), 'glass_c':('6b777e',.40,.16,'cv_glass_c'),
    'glass_d':('485b68',.40,.19,'cv_glass_d'), 'ledge':('a1a6a4',.68,.17,None),
    'pole':('aaaa9e',.53,.28,None),
    'flag_es':('ffffff',.90,0.,'cv_flag_es'), 'flag_cb':('ffffff',.90,0.,'cv_flag_cb'),
    'flag_fed':('d4d7ce',.92,0.,None), 'flag_blue':('265585',.90,0.,None),
    'letter':('ffffff',.85,0.,'cv_sign'),
}.items()})


def images():
    rng=np.random.default_rng(42190)
    def paper(base,s=256,sd=3):
        return Image.fromarray(np.uint8(np.clip(np.array(base)+rng.normal(0,sd,(s,s,1)),0,255)))
    def blocks(w,h,base,grout):
        im=paper(base); d=ImageDraw.Draw(im)
        for j,y in enumerate(range(0,256,h)):
            for i in range(-1,math.ceil(256/w)):
                x=i*w+(j%2)*int(w*.5); k=int(rng.integers(-9,10))
                b=tuple(max(0,min(255,v+k)) for v in base)
                d.rectangle((x,y,x+w-1,y+h-1),fill=grout)
                d.rectangle((x+1,y+1,x+w-1,y+h-1),fill=b)
        return Image.fromarray(np.uint8(np.clip(np.asarray(im)+rng.normal(0,2.6,(256,256,1)),0,255)))
    roof=paper((235,235,230));d=ImageDraw.Draw(roof)
    # Standing seams in the zinc, without coplanar overdraw on the roof.
    for i in range(0,256,42):
        d.line((i,0,i,255),fill=(176,181,180),width=1)
        d.line((i+1,0,i+1,255),fill=(243,242,235),width=1)
    rubble=paper((214,209,192));d=ImageDraw.Draw(rubble)
    for j,y in enumerate(range(-24,256,28)):
        for i in range(-2,7):
            x=i*45+(j%2)*21; k=int(rng.integers(147,239)); dy=int(rng.integers(-3,4))
            d.polygon(((x,y+5),(x+13,y+dy),(x+40,y+4),(x+44,y+16),(x+33,y+26),
                       (x+12,y+27),(x-1,y+16)),fill=(k,k-5,k-16),outline=(114,110,94))
    sign=Image.new('RGB',(384,112),'#ccbfa9'); d=ImageDraw.Draw(sign)
    d.text((14,10),'C E A R  D E  V E L A',font=ImageFont.truetype('DejaVuSans-Bold.ttf',28),fill='#4d4840')
    d.text((15,53),'PRÍNCIPE FELIPE',font=ImageFont.truetype('DejaVuSans.ttf',22),fill='#574e43')
    d.text((15,81),'REAL FEDERACIÓN ESPAÑOLA DE VELA',font=ImageFont.truetype('DejaVuSans.ttf',12),fill='#554c41')
    es=Image.new('RGB',(96,64),'#b82b31'); ImageDraw.Draw(es).rectangle((0,16,95,47),fill='#edbe31')
    cb=Image.new('RGB',(96,64),'#f1ede3'); ImageDraw.Draw(cb).rectangle((0,32,95,63),fill='#ba3040')
    im={'cv_stone':blocks(64,34,(235,229,218),(190,186,174)),'cv_rubble':rubble,
        'cv_sett':blocks(30,24,(218,215,205),(151,149,141)),
        'cv_concrete':paper((222,218,210),256,5.2),'cv_zinc':roof,'cv_sign':sign,
        'cv_flag_es':es,'cv_flag_cb':cb}
    # Subtle stripes reflect sky and dark framing while the inside stays closed to players.
    for i,c in enumerate('abcd'):
        v=np.zeros((192,96,3)); yy=np.arange(192)[:,None]; xx=np.arange(96)[None,:]
        diffuse=23*np.exp(-((yy-43-i*8)/64)**2)+11*np.sin(xx*.069+i)*np.exp(-((yy-83)/70)**2)
        for ch,h in enumerate((210,218,220)):
            v[:,:,ch]=h+diffuse-38*np.clip((yy-127)/65,0,1)
        d=Image.fromarray(np.uint8(np.clip(v,0,255))); dr=ImageDraw.Draw(d)
        dr.line((int(18+i*10),0,int(30+i*10),192),fill=(195,201,204),width=1)
        im['cv_glass_'+c]=d
    return im


def local(p): return tuple((np.asarray(p)-ORIGIN)@ROT.T)
def world(q): return tuple(ORIGIN+np.asarray(q)@ROT)
def xyz(q,y): return (q[0],y,q[1])
def orient_pts(pts): return [*orient(Polygon(pts),sign=1.).exterior.coords]

# Trace the silver cladding, not the dark north/east shadow in the PNOA frame.
# The edge between the volumes is oblique, near the edge of the north roof's ribs.
NORTH_TRACE=((-2.35,1.0),(9.7,1.0),(17.0,1.2),(22.5,1.82),(26.45,2.86),
             (29.55,4.25),(31.9,6.1),(33.48,8.65),(34.1,11.25),(34.1,13.9),(-3.72,25.8))
SOUTH_TRACE=((6.25,22.66),(34.1,13.9),(34.1,72.15),(6.25,72.15))
HEIGHT_BASE=4.01
EAVE=11.40
# The baked service strips and the old grade are not suitable as the hardstanding.
# This polygon excludes Germán Gamazo, the cycle lane and the walk by Zaera.
APRON=Polygon(((-8.9,14.5),(-4.0,13.9),(-2.95,21.5),(6.30,25.8),
               (6.30,72.15),(34.1,72.15),(34.9,80.0),(31.5,87.0),
               (11.2,89.3),(-3.8,88.6),(-7.6,83.65),(-9.55,66.0),(-9.55,20.23)))
SLIP=Polygon(((-17.74,13.75),(-9.55,14.5),(-9.55,66.0),(-10.1,67.1),(-15.2,66.8),(-17.97,53.2),(-18.36,32.3)))
# Hand-traced apron and ramp polygons are the only GTAR service exclusion.
CUT=APRON.union(SLIP).buffer(.14,join_style=2).intersection(rect(-19.5,13.35,10.0,87.55))



def long_ridge(q):
    x,z=q
    return EAVE+2.18*max(0.,1-abs(x-19.75)/14.35)


def canopy(q):
    x,z=q
    hinge=11.0+(x+2)*.055
    prop=1-min(1.,abs(z-hinge)/(hinge-1.0 if z<=hinge else max(4.3,25.0-.315*(x+2)-hinge)))**2
    return (11.66+3.10*prop)+.008*(x-15.)


def glazing(m,a,b,lo,hi,across=2,fl=5,offset=.018,i=0):
    a,b=np.array(a),np.array(b); direction=b-a
    edge(m,P+'frame',a,b,lo,hi,offset)
    for k in range(fl):
        l,h=(lo+(hi-lo)*k/fl+.029,lo+(hi-lo)*(k+1)/fl-.029)
        for j in range(across):
            u,v=(j/across+.006,(j+1)/across-.006)
            edge(m,P+('glass_'+'acbdabcd'[(3+k+2*j+i)%8]),a+u*direction,a+v*direction,l,h,offset+.015,
                 ((0,1),(1,1),(1,0),(0,0)))
    for k in range(1,fl):
        y=lo+(hi-lo)*k/fl
        edge(m,P+('bronze' if k==1 else 'frame'),a,b,y-.025,y+.025,offset+.024)


def solid_edge(m,c,a,b,top,tag,low=3.53):
    edge(m,P+tag,a,b,low,top)
    edge(c,'physics',a,b,low,top)


def stone_oculus(m,a,b,lo,hi):
    a,b=np.array(a),np.array(b); d=b-a; normal=np.array((d[1],-d[0]))/np.linalg.norm(d)
    glazing(m,a,b,lo,hi,1,1,-.011)
    # Triangulated limestone panel with an actual circular opening, dark glazing immediately behind it.
    hole=[(.5+.72*math.cos(t)/np.linalg.norm(d),8.99+.72*math.sin(t)) for t in np.linspace(0,math.tau,33)]
    from shapely import constrained_delaunay_triangles
    panel=Polygon([(0,lo),(1,lo),(1,hi),(0,hi)],[hole])
    for t in constrained_delaunay_triangles(panel).geoms:
        us=np.asarray(t.exterior.coords[:3]); pts=[xyz(a+u*d,y) for u,y in us]
        m.face(P+'stone',pts,uv=[(u*np.linalg.norm(d)/4,y/4) for u,y in us],normal=(normal[0],0,normal[1]))
    center=a+.5*d+normal*.015
    for t,s in zip(hole[:-1],hole[1:]):
        m.beam(P+'bronze',xyz(center+(t[0]-.5)*d,t[1]),xyz(center+(s[0]-.5)*d,s[1]),.048)


def hall(m,c):
    poly=Polygon(SOUTH_TRACE)
    skylights=[rect(16.98,24.2,23.15,43.35),rect(16.98,48.2,23.15,66.25)]
    remaining=poly.difference(union_all(skylights))
    # Split roof, including the glazing on both sides of its ridge, so no triangles bridge the fold.
    for i,(lo,hi) in enumerate(((0,19.75),(19.75,38))):
        span=rect(lo,11,hi,76)
        surface(m,c,remaining.intersection(span),long_ridge,P+('roof_b' if i else 'roof'),1.65)
        for j,window in enumerate(skylights):
            surface(m,c,window.intersection(span),lambda p:long_ridge(p)+.016,P+('skylight' if i else 'skylight_b'),1.10)
            z0,z1=window.bounds[1],window.bounds[3]
            for x in np.linspace(max(lo,16.98),min(hi,23.15),4):
                m.beam(P+'frame',xyz((x,z0),long_ridge((x,z0))+.043),xyz((x,z1),long_ridge((x,z1))+.043),.067)
            for z in np.linspace(z0,z1,19):
                x0,x1=max(lo,16.98),min(hi,23.15)
                m.beam(P+'ledge',xyz((x0,z),long_ridge((x0,z))+.046),xyz((x1,z),long_ridge((x1,z))+.046),.060)
    # West elevation: tall divided lights, shallow frames, individual ashlar pilasters.
    for i,(z0,z1) in enumerate(zip(np.linspace(22.52,72.16,11)[:-1],np.linspace(22.52,72.16,11)[1:])):
        a,b=(6.36,z1),(6.36,z0)
        solid_edge(m,c,a,b,HEIGHT_BASE+.30,'stem')
        glazing(m,a,b,HEIGHT_BASE+.27,EAVE-.48,2,5,.009,i)
        edge(m,P+'frame',a,b,EAVE-.47,EAVE+.038)
        if i in (0,2,4,6,8):
            z=(z0+z1)/2
            edge(m,P+'bronze',(6.30,z+.43),(6.30,z-.43),HEIGHT_BASE+.31,HEIGHT_BASE+2.75,.012)
            glazing(m,(6.29,z+.37),(6.29,z-.37),HEIGHT_BASE+.38,HEIGHT_BASE+2.69,1,2,.018,i)
        for zpost in ([z0,z1] if i==9 else [z0]):
            box(m,P+'stone',6.05,6.64,3.55,EAVE-.18,zpost-.23,zpost+.23)
            box(m,P+'ledge',6.03,6.67,EAVE-.62,EAVE-.47,zpost-.27,zpost+.27)
    # The south gable exposes a framed multi-storey end; east is mostly pale masonry.
    a,b=(34.05,13.91),(34.05,72.06)
    solid_edge(m,c,a,b,EAVE,'stone')
    for y in (6.51,8.58,10.31):
        for k,z in enumerate(np.arange(19.1,69.,3.2)):
            if k%7==5:continue
            edge(m,P+'stem',(34.05,z-.09),(34.05,z+1.63),y-.07,y+.68,.033)
            glazing(m,(34.05,z),(34.05,z+1.54),y,y+.60,2,1,.063,k)
    a,b=(34.05,72.06),(6.36,72.06)
    solid_edge(m,c,a,b,4.36,'stone')
    for i,(u,v) in enumerate(zip(np.linspace(34.05,6.36,8)[:-1],np.linspace(34.05,6.36,8)[1:])):
        for lo,hi in ((4.30,6.32),(6.43,8.38),(8.49,10.52)):
            glazing(m,(u,72.06),(v,72.06),lo,hi,2,2,.018,i)
        box(m,P+'stone',u-.16,u+.16,4.05,EAVE,71.92,72.24)
    edge(m,P+'ledge',a,b,10.57,EAVE+.10)
    gable=[(6.25,EAVE,72.15),(34.1,EAVE,72.15),(19.75,long_ridge((19.75,72.15)),72.15)]
    for mesh,tag in ((m,P+'roof'),(c,'physics')):
        mesh.face(tag,gable,normal=(0,0,1))
    # A simple closed physics envelope independent of the decorative glazing and window trim.
    edge(c,'physics',(6.36,72.05),(6.36,22.6),3.5,EAVE)
    edge(c,'physics',a,b,3.5,EAVE+.16)


def north(m,c):
    p=Polygon(NORTH_TRACE)
    surface(m,c,p,canopy,P+'roof_b',.86)
    # Roof skirt follows the actual barrel profile including the curve by Gamazo.
    pts=orient_pts(NORTH_TRACE)
    for shape_a,shape_b in zip(pts[:-1],pts[1:]):
        aa,bb=np.asarray(shape_a),np.asarray(shape_b); d=bb-aa
        count=max(1,math.ceil(np.linalg.norm(d)/.92)); n=(d[1],0,-d[0])
        for i in range(count):
            a,b=aa+i/count*d,aa+(i+1)/count*d
            ya,yb=max(EAVE+.01,canopy(a)),max(EAVE+.01,canopy(b))
            q=[xyz(a,EAVE),xyz(b,EAVE),xyz(b,yb),xyz(a,ya)]
            m.face(P+'roof',q,uv=((i/4,0),((i+1)/4,0),((i+1)/4,(yb-EAVE)/3),(i/4,(ya-EAVE)/3)),normal=n)
            c.face('physics',q,normal=n)
        a,b=aa,bb
        if abs(d[1])>22 and np.mean([a[0],b[0]])<0:
            # The recognizable stone panel and its oculus on the Puertochico end of the north wing.
            po=lambda t:a+t*d
            solid_edge(m,c,po(0),po(1),4.21,'stem')
            solid_edge(m,c,po(.76),po(1),EAVE,'stone')
            stone_oculus(m,po(.55),po(.76),4.18,EAVE)
            glazing(m,po(.00),po(.55),4.23,EAVE-.15,5,5,.006,2)
            edge(m,P+'letter',po(.80),po(.985),6.60,8.16,.022,((0,1),(1,1),(1,0),(0,0)))
            edge(c,'physics',a,b,3.52,EAVE)
        elif min(d[1],abs(d[0]))< -7 or abs(d[0])>20:
            # On the oblique meeting line, draw only where the two roofs don't overlap.
            # At street (z≈1) the strip below the zinc is largely masonry.
            if min(a[1],b[1])<3:
                solid_edge(m,c,a,b,EAVE,'stone')
                for t in np.linspace(.10,.88,10):
                    for y in (6.75,9.2):
                        glazing(m,a+t*d,a+(t+.043)*d,y,y+1.25,1,2,.017)
            else:
                cutoff=(6.25-a[0])/d[0]
                if 0.0<cutoff<1.0:
                    if a[0]<6.25:b=a+cutoff*d
                    else:a=a+cutoff*d
                glazing(m,a,b,4.30,EAVE-.12,4,5,.016,1)
                edge(c,'physics',a,b,3.5,EAVE)
        else:
            solid_edge(m,c,a,b,EAVE,'stone')
            glazing(m,a+.10*d,a+.90*d,6.32,9.23,max(1,math.ceil(np.linalg.norm(d)/2)),3,.020,2)


def slip(m,c):
    # Historic slip joins the same plaza at the top, then runs alongside a straight
    # masonry retaining wall toward the dársena. Its final metres are wet stone.
    def yard_y(q):
        x,z=q
        shore=4.12-.09*max(0.,min(1.,(z-75)/14.))
        return max(ground(*world(q))+.035,shore)
    def grade(q):
        x,z=q
        return float(np.interp(z,(13.4,16,25,36,47,57,66),(3.88,3.87,3.51,3.08,2.57,2.08,1.68)))
    for l,h in ((13,25),(25,36),(36,47),(47,57),(57,67)):
        surface(m,c,SLIP.intersection(rect(-22,l,-8,h)),grade,P+'sett',.84)
    surface(m,c,APRON,yard_y,P+'concrete',1.06)
    for poly,profile in ((APRON,yard_y),(SLIP,grade)):
        pts=orient_pts(list(poly.exterior.coords)[:-1])
        for a,b in zip(pts[:-1],pts[1:]):
            ax,az=a; bx,bz=b
            if min(ax,bx)>-6.4:continue
            pts_=np.linspace(a,b,max(3,math.ceil(math.dist(a,b)/1.9)))
            for u,v in zip(pts_[:-1],pts_[1:]):
                y0,y1=profile(u),profile(v)
                if poly is APRON:
                    low0=min(y0-.05,grade(u)-.03) if max(ax,bx)<-8 else min(y0-.05,ground(*world(u))-.07)
                    low1=min(y1-.05,grade(v)-.03) if max(ax,bx)<-8 else min(y1-.05,ground(*world(v))-.07)
                else:
                    if min(ax,bx)>-10:continue
                    low0,low1=min(ground(*world(u)),y0-.085),min(ground(*world(v)),y1-.085)
                dx,dz=v-u; n=(dz,0,-dx)
                pts3=[xyz(u,low0),xyz(v,low1),xyz(v,y1),xyz(u,y0)]
                m.face(P+'quay',pts3,normal=n)
                c.face('physics',pts3,normal=n)
                if poly is APRON and max(ax,bx)<-8:
                    cap=[xyz(u,y0-.13),xyz(v,y1-.13),xyz(v,y1),xyz(u,y0)]
                    cap=[(x-.012,y,z) for x,y,z in cap]
                    m.face(P+'stem',cap,normal=n)
    # Small flush junction between the lane and the court at the head, away from
    # the street and the neighbouring Casa de Prácticos.
    joint=Polygon(((-9.55,14.50),(-8.90,14.50),(-9.55,20.23)))
    surface(m,c,joint,lambda q:grade(q)+(4.12-grade(q))*(q[0]+9.55)/.65,P+'sett',.45)


def clip_service_strip(base):
    # Preserve the navigation graph and every non-service render/collision group.
    # The edit is limited to the paved footprint and near-edge triangles.
    from subprocess import check_output
    sys.path.insert(0,str(ROOT))
    from pipeline.tunnels.mesh_io import subface
    from pipeline.tunnels.geometry import triangles as triangulate
    path=CH/'roads_mesh.bin'
    src=check_output(['git','show',f'{base}:{path.relative_to(ROOT)}'],cwd=ROOT) if base else path.read_bytes()
    assert struct.unpack_from('<4sII',src)==(b'GTAR',3,4)
    # Work in the native binary's coordinates. Keep every existing vertex as
    # written and its uncut triangle indices exactly. Only add cut boundary verts.
    cut=Polygon([np.asarray(world(q))-(1058.,190.) for q in CUT.exterior.coords])
    pos=12; out=bytearray(src[:12]); removed=added=0
    for bucket in range(4):
        begin=pos; nv,ni=struct.unpack_from('<II',src,pos);pos+=8
        planes=[]
        for width in (3,3,4):
            planes.append(np.frombuffer(src,'<f4',width*nv,pos).reshape(-1,width));pos+=width*4*nv
        ind=np.frombuffer(src,'<u4',ni,pos).reshape(-1,3);pos+=4*ni
        if bucket!=1:
            out+=src[begin:pos];continue
        rows=np.column_stack(planes)
        faces=rows[ind]; coords=faces[:,:,[0,2]]; lo=coords.min(1); hi=coords.max(1)
        b=cut.bounds
        cand=(hi>=[b[0],b[1]]).all(1)&(lo<=[b[2],b[3]]).all(1)
        keep=np.ones(len(faces),bool); new=[]
        for i in np.flatnonzero(cand):
            xy=coords[i]; p=Polygon(xy)
            if p.area<1e-9:
                if all(cut.covers(Point(x,z)) for x,z in xy):keep[i]=False
                continue
            rem=p.difference(cut)
            if p.area-rem.area<1e-8:continue
            keep[i]=False
            new.extend(subface(faces[i],q) for q in triangulate(rem))
        extra=np.asarray(new,dtype='<f4').reshape(-1,10)
        if len(extra):extra,ids=np.unique(extra,axis=0,return_inverse=True)
        else:ids=np.empty(0,dtype='<u4')
        kept=ind[keep]
        out+=struct.pack('<II',nv+len(extra),kept.size+ids.size)
        for old,i,j in zip(planes,(0,3,6),(3,6,10)):
            out+=old.tobytes()+extra[:,i:j].tobytes()
        out+=kept.tobytes()+(nv+ids).astype('<u4').tobytes()
        removed,added=int((~keep).sum()),len(new)
    assert len(src)==pos
    print('Local service triangles removed / inserted:',removed,added)
    if out!=path.read_bytes():path.write_bytes(out)


def fixed_details(m,c):
    for i,z in enumerate((29.25,39.36,49.1,59.15,68.83)):
        x=5.35; y=HEIGHT_BASE+.025; h=(10.39,11.40,11.8,10.64,10.35)[i]
        m.cylinder(P+'pole',(x,y,z),.055,h,9)
        m.cylinder(P+'stem',(x,y-.07,z),.186,.29,12)
        if i>=4:continue
        t=P+('flag_fed','flag_cb','flag_es','flag_blue')[i]
        for j in range(8):
            f,g=j/8,(j+1)/8
            def pt(u,v):return (x+.053+u*.60,y+h-.15-v*.80+.04*math.sin(u*math.tau),z+u*1.21+.072*math.sin(u*10))
            uv=((f,0),(g,0),(g,1),(f,1)); verts=[pt(f,0),pt(g,0),pt(g,1),pt(f,1)]
            m.face(t,verts,uv); m.face(t,verts[::-1],uv[::-1])
    # Low berth fittings and restrained painted joints, with no spawnable props.
    for x,z in ((-8.91,23.8),(-8.93,45.9),(-8.93,54.1),(-8.93,65.56),(-7.65,76.87)):
        y=4.12
        m.cylinder(P+'frame',(x,y,z),.10,.33,10)
        m.beam(P+'frame',(x-.155,y+.275,z),(x+.155,y+.275,z),.102)
    for z in (32.5,49.,64.):
        m.beam(P+'ledge',(1.3,4.13,z),(5.8,4.13,z),.022,.022)


def trim():
    path=CH/'buildings_mesh.bin'; source=path.read_bytes()
    magic,ver,count=struct.unpack_from('<4sII',source)
    assert (magic,ver)==(b'GTAB',2)
    buildings=json.loads((CH/'buildings_and_pois.json').read_text())['buildings']
    b=next(o for o in buildings if o['ref_catastro']==REF)
    hull=union_all([Polygon(q['outer_ring_local']).buffer(0) for q in b['parts']]).buffer(.015)
    pos=12; out=bytearray(source[:12]); total=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',source,pos);pos+=8
        vt=np.frombuffer(source,'<f4',nv*3,pos).reshape(-1,3)
        raw=source[pos:pos+nv*24];pos+=nv*24
        indices=np.frombuffer(source,'<i4',ni,pos).reshape(-1,3);pos+=4*ni
        fil=intersects_xy(hull,vt[:,0],vt[:,2])[indices].all(1)
        total+=int(fil.sum()); keep=indices[~fil]
        out+=struct.pack('<II',nv,keep.size)+raw+keep.astype('<i4').tobytes()
    assert pos==len(source) and total < 2000, total
    print(f'CEAR native triangles removed: {total}')
    if total:path.write_bytes(out)


def main(base=None):
    m,c=Mesh(),Mesh()
    hall(m,c); north(m,c); slip(m,c); fixed_details(m,c)
    p=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; p.mkdir(parents=True,exist_ok=True)
    ip=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(ip.read_text())
    for key,mesh,maps in ((ASSET,m,images()),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values()),key
        glb(p/(key+'.glb'),mesh,maps,key); cat['recursos']['modelos'][key]=str((p/(key+'.glb')).relative_to(ROOT))
    save(ip,cat,1)
    ip=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE)
    save(ip,idx)
    p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',{'id':ZONE,'nombre':'CEAR de Vela Príncipe Felipe','activa':True,'version':1})
    save(p/'objetos.json',{'items':[{'id':ASSET,'asset_id':ASSET,'pos_xz':ORIGIN.tolist(), 'rot_deg':-9.974,
         'snap_to_ground':False,'is_building':True,'collision_asset_id':ASSET+'_col','collision_layer':4}]})
    trim()
    clip_service_strip(base)


if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(__doc__)
    ap.add_argument('--base',default='d632c99d9f32811c1dbdd271c71e3fbb218b5537',
                    help='source commit for the native service mesh (use empty to read the working tree)')
    main(ap.parse_args().base)
