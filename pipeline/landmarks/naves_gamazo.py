"""Exterior of the Naves de Gamazo. See docs/NAVES_GAMAZO.md."""
from __future__ import annotations

import argparse
import json
import math
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.affinity import affine_transform
from shapely.geometry import Point, Polygon, LineString, box as rect
from shapely.geometry.polygon import orient

from hernan_cortes import ground
from los_reginas import box, save
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import surface

ROOT=Path(__file__).resolve().parents[2]
sys.path.insert(0,str(ROOT))
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import subface

BASE='1703ee98712b8047d4dccea86ef366f603a5881c'
ASSET='naves_gamazo'
ZONE='centro/'+ASSET
REF='6427012VP3162E'
CH=ROOT/'data/processed/world/chunks/c_31_11'
SHIFT=np.array((1058.,190.))
ORIGIN=np.array((1057.14,-39.80))
YAW=10.52
A=math.radians(YAW)
R=np.array(((math.cos(A),math.sin(A)),(-math.sin(A),math.cos(A))))
W,L,SPLIT=19.75,41.80,8.66
Y=5.42
EAVE=11.29
P='ng_'
MATS.update({P+k:(v,r,m,P+t if t else None) for k,v,r,m,t in (
 ('lime','f8f5eb',.95,0.,'rubble'),('brick','f6f1e6',.94,0.,'brick'),
 ('trim','efebe1',.91,0.,'grain'),('rim','e6e0d2',.94,0.,'grain'),
 ('base','ded9ce',.95,0.,'rubble'),('ret','a69e8c',.95,0.,'ret'),
 ('pave','cbc4b8',.95,0.,'pave'),('soil','514c43',.99,0.,'soil'),
 ('fol0','5f673e',.96,0.,None),('fol1','77794c',.96,0.,None),
 ('fol2','98735b',.96,0.,None),('fol3','74475a',.96,0.,None),
 ('fol4','657c60',.96,0.,None),('fol5','9da16b',.96,0.,None),
 ('roof','8a9ba5',.75,.18,'zinc'),('roof2','98a7ae',.77,.17,'zinc'),
 ('skylight','637d8b',.49,.22,'shine'),('skylight2','8c9da5',.48,.22,'shine'),
 ('fr','454a49',.62,.19,None),('fascia','908d82',.72,.26,'grain'),
 ('cover','8ba2ad',.54,.16,'shine'),('light','e2e9e6',.38,.0,None),
 ('door','363c3b',.44,.2,'shine'),('glass','879c9d',.45,.16,'shine'),
 ('steel','75756b',.64,.21,'grain'),('poster','ffffff',.92,0.,'poster'),
 ('wordmark','ffffff',.91,0.,'wordmark'),('bronze','4c5148',.84,.21,'rubble'),
 ('bronze2','616358',.88,.15,'rubble'),('bronze3','7b7762',.88,.15,'grain'),
)})


def local(w):return (np.asarray(w)-ORIGIN)@R.T

def world(p):return ORIGIN+np.asarray(p)@R

def xyz(p,y):return (float(p[0]),float(y),float(p[1]))


def images():
    rng=np.random.default_rng(193218)
    def noise(base,sig=3.):
        return Image.fromarray(np.uint8(np.clip(np.array(base)+rng.normal(0,sig,(256,256,1)),0,255)))
    def masonry(cols,rows,base,grout,bent=False):
        w,h=256//cols,256//rows; im=Image.new('RGB',(256,256),grout); d=ImageDraw.Draw(im)
        for j in range(-1,rows+1):
            for i in range(-1,cols+2):
                x=i*w+(j%2)*w//2; y=j*h; a=int(rng.integers(-8,9)); c=tuple(min(255,max(0,k+a)) for k in base)
                if bent:
                    o=int(rng.integers(1,4)); g=int(rng.integers(1,4));
                    d.polygon(((x+2,y+o+2),(x+w-5,y+1),(x+w-2,y+g+2),(x+w-1,y+h-4),(x+w-6,y+h-1),(x+3,y+h-2),(x+1,y+h-6)),fill=c)
                else:d.rectangle((x+1,y+1,x+w-1,y+h-1),fill=c)
        return Image.fromarray(np.uint8(np.clip(np.asarray(im)+rng.normal(0,4,(256,256,1)),0,255)))
    zinc=noise((232,236,237),2); d=ImageDraw.Draw(zinc)
    for x in range(0,256,32):
        d.line((x,0,x,255),fill=(159,172,179),width=1)
        d.line((x+1,0,x+1,255),fill=(249,249,246),width=1)
    shine=noise((146,151,151),2); d=ImageDraw.Draw(shine)
    for y in range(256):
        k=int(213-63*y/256+21*math.exp(-((y-85)/43)**2));d.line((0,y,255,y),fill=(k-5,k,k+1))
    for x in (37,177):d.line((x,0,x+23,255),fill=(176,183,189),width=2)
    poster=Image.new('RGB',(296,390),'#f0ebe1'); d=ImageDraw.Draw(poster)
    font=lambda k:ImageFont.truetype('DejaVuSans-Bold.ttf',k)
    for row in range(12):
        for col in range(9):
            x=col*42-25;y=row*32
            if x<y*.74+57 and x>y*.48-87:
                d.polygon([(x,y),(x+28,y+6),(x+21,y+31),(x-10,y+23)],fill=('#236e76','#c9823b','#9f5054','#bbb295')[(row+col*3)%4])
    d.rectangle((0,162,246,265),fill='#282b2b')
    d.text((15,179),'NAVES DE GAMAZO',fill='white',font=font(19)); d.text((15,218),'FUNDACIÓN ENAIRE',fill='#e5dfd7',font=font(17))
    word=Image.new('RGB',(512,128),'#323936');d=ImageDraw.Draw(word)
    d.text((18,6),'NAVES DE GAMAZO',fill='#e9e5d8',font=font(38))
    d.text((19,63),'F U N D A C I Ó N   E N A I R E',fill='#e9e5d8',font=font(20))
    return {P+k:v for k,v in dict(rubble=masonry(15,17,(239,236,229),(225,222,216),True),
             brick=masonry(11,28,(238,232,222),(244,239,231)), grain=noise((245,242,235)),
             pave=masonry(25,27,(230,226,217),(214,210,200),True),
             ret=masonry(10,13,(205,198,181),(154,151,139),True),soil=noise((198,187,174),16),
             zinc=zinc,shine=shine,poster=poster,wordmark=word).items()}


# Plaza outline is the site, not the roads or their continuous outer footways.
PLOT=Polygon(((-11.4,.2),(43.,.2),(46.8,-.25),(45.4,8.),(44.6,13.),
 (42.9,20.),(39.2,27.3),(34.5,32.),(27.,35.4),(17.3,36.2),
 (-11.5,36.4),(-11.45,18.5)))
FOOT=rect(0,0,L,W)
WEST_BANK=LineString([(-11.40,.20),(0,.20)])
BEDS=(rect(-1.7,23.25,20.4,31.48),rect(25.2,21.84,34.4,26.74))
CUT=PLOT.union(FOOT)


def reference(path,base):
    return subprocess.check_output(['git','show',f'{base}:{path.relative_to(ROOT)}'],cwd=ROOT) if base else path.read_bytes()


def raw_group(raw,offset,stride):
    start=offset; nv,ni=struct.unpack_from('<II',raw,start);offset+=8
    planes=[]
    for w in stride:
        planes.append(np.frombuffer(raw,'<f4',nv*w,offset).reshape(-1,w));offset+=4*nv*w
    ind=np.frombuffer(raw,'<u4',ni,offset).reshape(-1,3);offset+=4*ni
    return planes,ind,offset


def patch(raw,begin,stride,cut):
    planes,ind,end=raw_group(raw,begin,stride)
    rows=np.column_stack(planes); faces=rows[ind]; xy=faces[:,:,[0,2]]
    lo,hi=xy.min(1),xy.max(1); b=cut.bounds
    mask=(hi>=b[:2]).all(1)&(lo<=b[2:]).all(1)
    keep=np.ones(len(ind),bool); new=[]
    for i in np.flatnonzero(mask):
        corners=xy[i]; p=Polygon(corners)
        if p.area<1e-8:
            if all(cut.covers(Point(q)) for q in corners):keep[i]=False
            continue
        if not cut.intersects(p):continue
        rem=p.difference(cut)
        if p.area-rem.area<1e-8:continue
        keep[i]=False
        new.extend(subface(faces[i],v) for v in triangles(rem))
    ver=len(rows); cols=sum(stride)
    extra=np.asarray(new,dtype='<f4').reshape(-1,cols)
    if len(extra):extra,ids=np.unique(extra,axis=0,return_inverse=True)
    else:ids=np.empty(0,dtype='<u4')
    remaining=ind[keep]
    out=struct.pack('<II',ver+len(extra),remaining.size+ids.size)
    for old,i,j in zip(planes,np.cumsum((0,)+stride),np.cumsum(stride)):
        out+=old.tobytes()+extra[:,i:j].tobytes()
    out+=remaining.tobytes()+(ver+ids).astype('<u4').tobytes()
    return out,end,int((~keep).sum()),len(new)


def chunk_poly(poly):
    return affine_transform(poly,[R[0,0],R[1,0],R[0,1],R[1,1],*(ORIGIN-SHIFT)])


def support(base):
    """Preserve all road groups except the small inner sidewalk replacement."""
    clips={}; nearby=[]; drive=[]
    for name,fmt,stride,groups,target,n0 in (
        ('terrain_contour',b'GTCT',(3,3),1,0,8),('pedestrian_mesh',b'GTAP',(3,3,4),1,0,12),
        ('roads_mesh',b'GTAR',(3,3,4),4,2,12),
    ):
        path=CH/(name+'.bin'); raw=reference(path,base);assert raw[:4]==fmt
        clips[name]=(raw,n0,stride,groups,target,path)
        off=n0
        for i in range(groups):
            planes,ix,off=raw_group(raw,off,stride)
            v=planes[0][ix].astype(float); q=local(v[:,:,[0,2]]+SHIFT)
            f=(q.max(1)>=[-16,-6]).all(1)&(q.min(1)<=[52,42]).all(1)
            if i==target or (name=='roads_mesh' and i in (0,1)):
                for poly,vs in zip(q[f],v[f]):
                    p=Polygon(poly)
                    if p.area<1e-8:continue
                    if name=='roads_mesh' and i in (0,1):
                        drive.append(p);continue
                    nearby.append((p,p.bounds,np.linalg.solve(np.column_stack((poly,np.ones(3))),vs[:,1])))
        assert off==len(raw)
    road=union_all(drive,grid_size=.0001)
    assert road.intersection(FOOT).area<.01
    # GTAR vehicle strips own their shoulders; any protrusion in the ortho trace is trimmed out.
    cut=CUT.difference(road.buffer(.16,join_style=2))
    assert cut.geom_type=='Polygon' and cut.area>1100 and cut.covers(FOOT.buffer(-.01))
    ycut=chunk_poly(cut)
    for name,(raw,off,stride,groups,target,path) in clips.items():
        out=bytearray(raw[:off]); delta=(0,0)
        for i in range(groups):
            if i==target:
                grp,off,r,k=patch(raw,off,stride,ycut);delta=(r,k);out+=grp
            else:
                _,_,end=raw_group(raw,off,stride);out+=raw[off:end];off=end
        assert off==len(raw)
        path.write_bytes(out)
        print(name, 'cut faces / remnants',*delta)
    def native(q):
        x,z=q; pt=Point(x,z)
        hs=[a@np.array([x,z,1.]) for p,b,a in nearby
            if b[0]-.001<=x<=b[2]+.001 and b[1]-.001<=z<=b[3]+.001 and p.distance(pt)<.001]
        return max(hs,default=ground(*world(q)))
    return cut,native


def gg(z0,z1,high):
    shape=(0,.085,.37,.42,.5,.58,.63,.915,1.)
    h=(0,0,.72,.91,1,.91,.72,0,0)
    return [(z0+f*(z1-z0),EAVE+.20+v*high) for f,v in zip(shape,h)]


def plane(m,tag,axis,fixed,pts,s,uv=None):
    v=[(fixed,y,u) if axis=='x' else (u,y,fixed) for u,y in pts]
    n=(s,0,0) if axis=='x' else (0,0,s)
    if uv is None:
        uv=[((u*s*(-1 if axis=='x' else 1))/4,-y/4) for u,y in pts]
    m.face(tag,v,uv,n)


def panel(m,tag,axis,fixed,a,b,l,h,s,full=False):
    if full:
        # As seen from each exterior face.
        flip=s>0 if axis=='x' else s<0
        uv=((1,1),(0,1),(0,0),(1,0)) if flip else ((0,1),(1,1),(1,0),(0,0))
    else:uv=None
    plane(m,tag,axis,fixed,((a,l),(b,l),(b,h),(a,h)),s,uv)


def trim_lines(m,axis,fixed,path,s,th=.047,tag='trim'):
    for (a,y),(b,h) in zip(path,path[1:]):
        va,vb=((fixed,y,a),(fixed,h,b)) if axis=='x' else ((a,y,fixed),(b,h,fixed))
        m.beam(P+tag,va,vb,th*.80,th)


def fill(m,tag,axis,fixed,poly,s):
    for t in constrained_delaunay_triangles(poly).geoms:
        plane(m,tag,axis,fixed,list(t.exterior.coords)[:3],s)


def opening(m,axis,fixed,a,b,y,h,s,tag='glass',mid=True):
    panel(m,P+'rim',axis,fixed+s*.026,a-.13,b+.13,y-.055,h+.13,s)
    panel(m,P+'fr',axis,fixed+s*.046,a-.025,b+.025,y-.011,h+.027,s)
    panel(m,P+tag,axis,fixed+s*.054,a+.07,b-.07,y+.033,h-.06,s,True)
    for u in ([a+.062,b-.062,a+.3*(b-a)] if mid else [a+.064,b-.064]):
        panel(m,P+'steel',axis,fixed+s*.074,u-.034,u+.034,y+.026,h-.045,s)
    panel(m,P+'fr',axis,fixed+s*.076,a+.055,b-.055,h-.095,h-.05,s)


def end(m,c,x,s):
    low1,low2=gg(.0,SPLIT,1.79),gg(SPLIT,W,2.53)
    for gi,(profile,tag) in enumerate(((low1,'brick'),(low2,'lime'))):
        z0,z1=profile[0][0],profile[-1][0]
        p=Polygon([(z0,4.14),(z1,4.14)]+profile[::-1]);fill(m,P+tag,'x',x,p,s);fill(c,'physics','x',x,p,s)
        for i in range(3):
            d=.31+i*.11; a,b=z0+d,z1-d; lower=Y+(2.84 if gi==0 else 1.3)+i*.10
            path=[(a,lower),(a,EAVE-.34-i*.13)]
            path += [(z,EAVE+(y-EAVE)*.85-.28-i*.13) for z,y in profile[2:-2]]
            path += [(b,EAVE-.34-i*.13),(b,lower),(a,lower)]
            trim_lines(m,'x',x+s*(.05+(.006*(2-i))),path,s,(.082,.047,.050)[i])
        trim_lines(m,'x',x+s*.074,profile,s,.095,'rim')
    for z in (.30,W-.30):
        box(m,P+'brick',x-.14,x+.14,Y, EAVE+.35,z-.29,z+.29)
        m.lathe(P+'trim',(x,EAVE+.35,z),.23,.39,[(0,.35),(.16,.78),(.45,1.),(.72,.81),(.93,.42),(1.,.015)],16)
    for z in (SPLIT-.31,SPLIT+.31):
        box(m,P+'brick',x-.18,x+.18,EAVE-.19,EAVE+.68,z-.3,z+.30)
        m.lathe(P+'trim',(x,EAVE+.61,z),.26,1.36,[(0,.90),(.11,.92),(.17,.73),(.27,1.),(.40,.85),(.88,.53),(.97,.41),(1,.09)],16)
    for a,b in (((0.,3.42),(7.68,W)) if s<0 else ((0.,1.06),(5.52,15.01),(17.34,W))):
        panel(m,P+'base','x',x+s*.037,a,b,Y-.63,Y+.45,s)
    for a,b in (((.1,3.42),(7.68,W-.1)) if s<0 else ((.1,1.06),(5.52,15.01),(17.34,W-.1))):
        panel(m,P+'trim','x',x+s*.056,a,b,Y+.41,Y+.49,s)
    if s<0:
        opening(m,'x',x,3.56,7.54,Y+.008,Y+2.63,s,'door')
        panel(m,P+'wordmark','x',x+s*.093,6.1,7.31,Y+1.63,Y+1.92,s,True)
        panel(m,P+'fr','x',x+s*.097,14.79,17.52,Y+.46,Y+2.66,s)
        panel(m,P+'poster','x',x+s*.111,14.87,17.44,Y+.51,Y+2.59,s,True)
    else:
        opening(m,'x',x,1.20,5.38,Y+.008,Y+2.55,s,'glass')
        opening(m,'x',x,15.15,17.20,Y+.008,Y+2.54,s,'steel',False)


def roof(m,c,z0,z1,rise,sky=False):
    mid=(z0+z1)/2
    def lvl(z):return EAVE+rise*(1-abs(z-mid)/(z1-z0)*2)
    cuts=[z0,mid,z1] if not sky else [z0,mid-1.50,mid,mid+1.50,z1]
    for n,(a,b) in enumerate(zip(cuts,cuts[1:])):
        for xa,xb in ((.13,L-.13),) if not sky else ((.13,2.38),(2.38,L-2.45),(L-2.45,L-.13)):
            glass=sky and n in (1,2) and xa>1 and xb<L-1
            h=.09 if glass else 0
            pts=[(xa,lvl(a)+h,a),(xb,lvl(a)+h,a),(xb,lvl(b)+h,b),(xa,lvl(b)+h,b)]
            nrm=(0,1,(lvl(a)-lvl(b))/(b-a))
            tag=('skylight' if n==1 else 'skylight2') if glass else ('roof' if sky else 'roof2')
            m.face(P+tag,pts,[(xa/4,a/6),(xb/4,a/6),(xb/4,b/6),(xa/4,b/6)],normal=nrm)
            c.face('physics',pts,normal=nrm)
    if sky:
        for z,s in ((mid-1.50,-1),(mid+1.50,1)):
            x0,x1=2.38,L-2.45; y=lvl(z)
            m.face(P+'fr',[(x0,y,z),(x1,y,z),(x1,y+.09,z),(x0,y+.09,z)],normal=(0,0,s))
        for z in (mid-1.51,mid,mid+1.51):
            m.beam(P+'fr',(2.37,lvl(z)+.105,z),(L-2.44,lvl(z)+.105,z),.073,.069)
        for x in np.linspace(2.37,L-2.44,22):
            for a,b in ((mid-1.51,mid),(mid,mid+1.51)):
                m.beam(P+'fascia',(x,lvl(a)+.11,a),(x,lvl(b)+.11,b),.062,.052)


def arches(m,x,z,s):
    w=1.15; hh=Y+4.55; yy=Y+3.18
    rim=[(x-w,yy),(x-w,hh-.33)]
    rim += [(x+t*w,hh-.33*t*t) for t in np.linspace(-1,1,13)]
    rim += [(x+w,yy),(x-w,yy)]
    inner=[(x-w+.125,yy+.115),(x-w+.125,hh-.42)]
    inner += [(x+t*(w-.125),hh-.11-.31*t*t) for t in np.linspace(-.95,.95,13)]
    inner += [(x+w-.125,hh-.42),(x+w-.125,yy+.115),(x-w+.125,yy+.115)]
    poly=Polygon(rim,[inner]);assert poly.is_valid
    fill(m,P+'trim','z',z+s*.040,poly,s)
    trim_lines(m,'z',z+s*.042,rim,s,.038)
    panel(m,P+'rim','z',z+s*.054,x-w-.06,x+w+.06,yy-.041,yy+.066,s)


def sides(m,c):
    for z,s,tag in ((.0,-1,'brick'),(W,1,'lime')):
        panel(m,P+tag,'z',z,0,L,4.12,EAVE,s)
        panel(c,'physics','z',z,0,L,4.12,EAVE,s)
        for h,t in ((EAVE-.07,.15),(EAVE-.29,.10),(Y+.48,.09)):
            intervals=((0.,22.65),(27.04,L)) if s>0 and h<Y+.6 else ((0.,L),)
            for a,b in intervals:panel(m,P+'trim','z',z+.040*s,a,b,h,h+t,s)
        if s<0:
            for x in (6.3,15.1,23.9,32.7,38.3):arches(m,x,z,s)
            continue
        for x in (3.0,8.17,18.11,23.12,28.23,33.30,38.4):arches(m,x,z,s)
        for a,b,bot,top in ((10.61,12.8,1.68,3.01),(13.3,14.64,1.05,3.12),(26.98,29.46,.55,3.23)):
            trim_lines(m,'z',z+.064,[(a,Y+bot),(a,Y+top),(b,Y+top),(b,Y+bot),(a,Y+bot)],1,.12)
        opening(m,'z',z,22.80,26.88,Y+.02,Y+2.51,1,'glass',False)
        for x in (5.65,20.64,36.21):
            m.beam(P+'rim',(x,Y+.37,z+.10),(x,EAVE-.15,z+.10),.055)
        # Original long cantilevered stone bench, only west of the glazed opening.
        box(m,P+'trim',.43,22.65,Y+.34,Y+.47,W+.09,W+.63)
        box(c,'physics',.43,22.65,Y+.28,Y+.47,W+.09,W+.63)
        for x in np.linspace(.65,22.40,12):
            box(m,P+'rim',x-.105,x+.105,Y-.14,Y+.34,W+.16,W+.49)


def canopy(m,c):
    left,right,ya,yb=-3.14,.070,Y+3.49,Y+3.87
    for z in (1.08,17.77):
        box(m,P+'fascia',left,right,ya,yb,z-.08,z+.08)
    for x in (left,0.):
        box(m,P+'fascia',x-.076,x+.076,ya,yb,1.0,17.85)
    for z in np.linspace(1.07,17.77,10):
        box(m,P+'fr',left+.06,right,ya+.008,yb,z-.043,z+.043)
        box(m,P+'light',left+.095,right-.09,ya-.006,ya+.011,z-.018,z+.018)
    zg=np.linspace(1.07,17.77,10)
    for a,b in zip(zg[:-1],zg[1:]):
        box(m,P+'cover',left+.075,-.033,ya+.24,ya+.305,a+.047,b-.047)
    box(c,'physics',left,right,ya,yb,1.0,17.85)


def ornament(m,c,g):
    """Small abstract bronze silhouette and its low plinth in the west parterre."""
    x,z=.55,27.77; y=g((x,z))+.045
    box(m,P+'rim',x-.92,x+.92,y,y+.30,z-.73,z+.72)
    box(c,'physics',x-.88,x+.88,y,y+.29,z-.70,z+.69)
    rng=np.random.default_rng(7731)
    for i,(a,b,h,s,w,d) in enumerate(((-.19,.07,.63,.91,.66,.54),(.01,.0,1.13,1.02,.71,.66),
           (.2,-.08,1.79,1.03,.65,.71),(.56,-.14,2.36,1.43,.62,.75),
           (.82,-.11,2.72,1.02,.43,.46),(-.25,.12,1.34,.9,.44,.53),(-.11,.42,1.63,1.24,.43,.48),
           (.24,.12,.90,1.24,.60,.49))):
        a+=x;b+=z; yy=y+h; corners=[]
        for lev in (0,1):
            for ang in np.arange(5)*math.tau/5+.35*i+lev*.43:
                corners.append((a+(.19*lev-.08)+s*.5*math.cos(ang)*rng.uniform(.66,1.15),
                  yy+(lev-.5)*w+rng.uniform(-.14,.10),b+d*.5*math.sin(ang)*rng.uniform(.62,1.16)))
        for j in range(5):
            k=(j+1)%5
            for q in ((j,k,k+5),(j,k+5,j+5)):
                m.face(P+('bronze','bronze2','bronze3')[(i+j)%3],[corners[u] for u in q])
        for h0 in (0,5):
            for j in range(1,4):
                ids=[h0,h0+j,h0+j+1];m.face(P+'bronze2',[corners[u] for u in (ids if h0 else ids[::-1])])
    box(c,'physics',x-.55,x+.64,y+.29,y+2.46,z-.41,z+.42)


def turf(m,bed,g,index):
    rng=np.random.default_rng(178101+index); a,b,d,e=bed.bounds
    for _ in range(190 if index==0 else 94):
        x,z=rng.uniform((a+.11,b+.11),(d-.11,e-.11)); y=g((x,z))-.045
        if index==0 and abs(x-.55)<1.10 and abs(z-27.77)<.92:continue
        n=int(rng.integers(4,8)); h=rng.uniform(.13,.55); tag=P+'fol'+str(int(rng.integers(0,6)))
        if rng.random()<.08:h*=1.46
        for j in range(n):
            angle=rng.uniform(0,math.tau); f,k=math.cos(angle),math.sin(angle); s=rng.uniform(.035,.068)
            a0=(x-k*s,y,z+f*s); b0=(x+k*s,y,z-f*s); q=(x+f*h*.65,y+h*rng.uniform(.65,1.05),z+k*h*.65)
            m.face(tag,[a0,b0,q]);m.face(tag,[b0,a0,q])


def plaza(m,c,cut,native):
    p=cut.difference(FOOT); edge=cut.boundary.difference(WEST_BANK.buffer(.90))
    def grade(q):
        pt=Point(q); x,z=q
        # Approach at the historic flat threshold; blend back into the existing sidewalk.
        toward=FOOT.distance(pt)
        w=min(1.,edge.distance(pt)/4.1)
        if toward<1.35 and x>-.38 and x<L+.38 and z>.31:
            w=max(w,1-toward/1.35)
        if x<0 and z<8.8:
            w=max(w,min(1.,max(0.,(x+11.4)/4.1)))
        target=Y-max(0.,z-22)*.041
        return native(q)*(1-w)+target*w + .018*math.sin(math.pi*w)
    # Respect existing edge heights down to the exact original terrain triangles.
    # Triangulate with sufficient boundary samples so roads, curbs and the new paving meet.
    pavement=p.difference(union_all(BEDS))
    surface(m,c,pavement,grade,P+'pave',.53)
    for i,b in enumerate(BEDS):
        surface(m,c,b,lambda q:grade(q)-.063,P+'soil',.54)
        pts=list(orient(b,sign=1.).exterior.coords)
        for a,d in zip(pts,pts[1:]):
            a,d=np.asarray(a),np.asarray(d); vec=d-a;n=int(np.ceil(np.linalg.norm(vec)/.48));normal=(vec[1],0,-vec[0]);
            for k in range(n):
                q,r=a+k/n*vec,a+(k+1)/n*vec; y0,y1=grade(q),grade(r)
                args=[xyz(q,y0-.071),xyz(r,y1-.071),xyz(r,y1+.012),xyz(q,y0+.012)]
                m.face(P+'rim',args,normal=normal)
                m.face(P+'rim',args,normal=tuple(-v for v in normal))
        turf(m,b,grade,i)
    ornament(m,c,grade)
    # The unbroken north-side retaining wall at the entrance shown in the photos.
    # No fence or wall encircles the plaza or continues into the neighbouring land.
    def walltop(x):return max(grade((x,.25))+.82,native((x,-.28))+.06)
    for j in range(29):
        x0=-11.34+j*11.34/29;x1=-11.34+(j+1)*11.34/29
        y0,y1=walltop(x0),walltop(x1); l0=grade((x0,.28))-.13;l1=grade((x1,.28))-.13
        pts=[(x0,l0,.28),(x1,l1,.28),(x1,y1,.28),(x0,y0,.28)]
        m.face(P+'ret',pts,normal=(0,0,1));c.face('physics',pts,normal=(0,0,1))
        m.face(P+'ret',[(x1,l1,-.04),(x0,l0,-.04),(x0,y0,-.04),(x1,y1,-.04)],normal=(0,0,-1))
        m.face(P+'rim',[(x0,y0+.066,-.09),(x1,y1+.066,-.09),(x1,y1+.066,.35),(x0,y0+.066,.35)],normal=(0,1,0))
        m.face(P+'rim',[(x0,y0-.008,.35),(x1,y1-.008,.35),(x1,y1+.066,.35),(x0,y0+.066,.35)],normal=(0,0,1))
    # Individual outline letters on the stone, with no temporary event or opening-hours claims.
    label=Image.new('L',(250,90)); d=ImageDraw.Draw(label)
    bold=ImageFont.truetype('DejaVuSans-Bold.ttf',38)
    d.text((4,-2),'NAVES',font=bold,fill=255);d.text((4,37),'DE GAMAZO',font=bold,fill=255)
    for v in range(78):
        k=0
        while k<label.width:
            if label.getpixel((k,v))<128:k+=1;continue
            n=k+1
            while n<label.width and label.getpixel((n,v))>=128:n+=1
            left=-6.98+k*.0175;right=-6.98+n*.0175;y=6.67-v*.0126
            panel(m,P+'trim','z',.293,left,right,y-.0126,y,1)
            k=n


def trim(base):
    path=CH/'buildings_mesh.bin'; raw=reference(path,base)
    assert struct.unpack_from('<4sII',raw)[:2]==(b'GTAB',2)
    count=struct.unpack_from('<I',raw,8)[0]
    d=json.loads((CH/'buildings_and_pois.json').read_text())
    assert d['chunk_center_world_xz']==SHIFT.tolist()
    b=next(o for o in d['buildings'] if o['ref_catastro']==REF)
    hull=union_all([Polygon(q['outer_ring_local']).buffer(0) for q in b['parts']]).buffer(.013)
    assert FOOT.symmetric_difference(affine_transform(hull,[R[0,0],R[0,1],R[1,0],R[1,1],*local(SHIFT)])).area<4.
    out=bytearray(raw[:12]);off=12;n=0
    for _ in range(count):
        planes,ix,end=raw_group(raw,off,(3,3)); v=planes[0]
        remove=intersects_xy(hull,v[:,0],v[:,2])[ix].all(1);k=ix[~remove];n+=remove.sum()
        out+=struct.pack('<II',len(v),k.size)+raw[off+8:off+8+len(v)*24]+k.tobytes();off=end
    assert len(raw)==off and 1<=n<1800, n
    path.write_bytes(out);print('GTAB native triangles removed:',n)


def main(base):
    m,c=Mesh(),Mesh();cut,native=support(base)
    plaza(m,c,cut,native);end(m,c,0,-1);end(m,c,L,1);sides(m,c);canopy(m,c)
    roof(m,c,0,SPLIT,1.69);roof(m,c,SPLIT,W,2.43,True)
    path=ROOT/'assets/biblioteca/local'/ZONE/'modelos';path.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
    for key,mesh,textures in ((ASSET,m,images()),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        f=path/(key+'.glb');glb(f,mesh,textures,key)
        cat['recursos']['modelos'][key]=str(f.relative_to(ROOT))
    save(cp,cat,1)
    p=ROOT/'assets/mapa/indice_zonas.json';index=json.loads(p.read_text())
    if ZONE not in index['zonas']:index['zonas'].append(ZONE);save(p,index)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Naves de Gamazo, Fundación ENAIRE',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=ORIGIN.tolist(),rot_deg=-YAW,
          snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    trim(base)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--base',default=BASE,help='commit with native building, terrain and paving data')
    main(p.parse_args().base)
