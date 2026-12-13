"""Palace, chapel, tower and enclosing wall, aligned to PNOA and Cadastre."""
from __future__ import annotations
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, LineString
from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import Mesh, MATS, glb
from plaza_toros import Elevation

HOME=WORLD/'c_24_11'
REF='2924104VP3122D'
O=np.array([-2418.2,151.5]); U=np.array([.972,-.235]); V=np.array([.235,.972])
ZONE='centro/pronillo'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
MATS.update({
 'pr_lime':('f3eee5',.95,0,'pr_lime'), 'pr_rubble':('e6dbc6',.95,0,'pr_stone'),
 'pr_dress':('d0b995',.93,0,'pr_lime'), 'pr_dress_pale':('e8d3b2',.95,0,'pr_lime'),
 'pr_ash':('a29780',.95,0,'pr_lime'), 'pr_roof':('a1a9ac',.88,.18,'pr_roof'),
 'pr_glass':('324744',.47,.13,None), 'pr_wood':('4a3429',.84,0,None),
 'pr_stonefloor':('a9a398',.96,0,'pr_lime'), 'pr_metal':('37332b',.72,.33,None),
 'pr_blue':('14547f',.82,0,None),'pr_red':('9b2928',.69,.10,None),
 'pr_yellow':('e5b525',.66,.11,None), 'pr_shade':('b1a183',.95,0,'pr_lime'),
 'pr_recess':('282720',.94,0,None), 'pr_moss':('585540',.98,0,'pr_stone'),
})

def W(u,v):return O+u*U+v*V

def xyz(q,y):return (float(q[0]),float(y),float(q[1]))

def quad3(m,mat,p,h,n):
    m.face(mat,[xyz(W(u,v),y) for (u,v),y in zip(p,h)],normal=n)

def rect(m,mat,u0,u1,v0,v1,y):
    quad3(m,mat,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)],[y]*4,(0,1,0))

def E(a,b):return Elevation(W(*a),W(*b))

def rect_box(m,mat,u0,u1,v0,v1,y0,y1):
    for a,b in [((u0,v0),(u1,v0)),((u1,v0),(u1,v1)),((u1,v1),(u0,v1)),((u0,v1),(u0,v0))]:
        e=E(a,b); e.quad(m,mat,0,e.w,y0,y1)
    rect(m,mat,u0,u1,v0,v1,y1)
    quad3(m,mat,[(u0,v0),(u1,v0),(u1,v1),(u0,v1)],[y0]*4,(0,-1,0))

def surfaces(m,c,mat,u0,u1,v0,v1,h):
    rect(m,mat,u0,u1,v0,v1,h);rect(c,'physics',u0,u1,v0,v1,h)

def textures():
    rng=np.random.default_rng(1910)
    sz=512; tx,ty=np.meshgrid(np.arange(sz),np.arange(sz))
    noise=rng.normal(0,3,(sz,sz)); lime=np.clip(235+noise+2*np.sin(tx/13)*np.cos(ty/14),0,255).astype('uint8')
    rock=Image.new('RGB',(sz,sz),'#928a74'); d=ImageDraw.Draw(rock)
    for row in range(-1,21):
        yy=row*25
        for col in range(-1,15):
            xx=col*39+(row%2)*19
            x0=xx+int(rng.integers(0,6));x1=xx+39-int(rng.integers(1,5));y0=yy+int(rng.integers(0,6));y1=yy+25-int(rng.integers(1,5))
            colr=int(rng.integers(150,218)); p=[(x0,y0+6),(x0+int(rng.integers(3,11)),y0),(x1-6,y0+int(rng.integers(0,5))),(x1,y0+int(rng.integers(4,10))),(x1-1,y1-int(rng.integers(1,8))),(x1-7,y1),(x0+5,y1-1),(x0,y1-6)]
            d.polygon(p,fill=(colr,colr-6,colr-16));d.line(p[:3],fill=(min(248,colr+21),colr+10,colr+1),width=2)
    ra=np.uint8(np.clip(np.asarray(rock,dtype=float)+rng.normal(0,5,(sz,sz,1)),0,255))
    roof=Image.new('RGB',(256,256),'#626775');d=ImageDraw.Draw(roof)
    for j in range(0,256,11):
        h=int(rng.integers(115,141));d.rectangle((j,0,j+9,255),fill=(h,h+4,h+8));d.line((j,0,j,255),fill='#575d68');d.line((j+1,0,j+1,255),fill='#8e929e')
    return {'pr_stone':Image.fromarray(ra),'pr_lime':Image.fromarray(lime).convert('RGB'),'pr_roof':roof}

def dressed(e,m,lo,hi,y0,y1,d=.04):
    i=0
    while y0<y1-.02:
        top=min(y1,y0+(.36 if i%3 else .49)); extra=.08 if i%2 else 0
        e.slab(m,'pr_dress' if i%3 else 'pr_dress_pale',lo-extra,hi+extra,y0,top-.012,d-.07,d)
        i+=1;y0=top

def opening(hbase, u, radius, hs, rise):
    # Segmental arch: ellipse profile is a close approximation to the shallow voussoirs.
    return [(u-radius*math.cos(a), hbase+hs+rise*math.sin(a)) for a in np.linspace(0,math.pi,25)]

def wall_with_arches(m,c,e,mat,base,top,arches, thickness=.55):
    """Cut true apertures in both sides of a wall, with voussoirs and intrados."""
    last=0
    for u,r,z,rise in sorted(arches):
        if u-r>last:
            e.slab(m,mat,last,u-r,base,top,-thickness,0);e.slab(c,'physics',last,u-r,base,top,-thickness+.025,-.02)
        samples=opening(base,u,r,z,rise)
        outer=opening(base,u,r+.22,z+.028,rise+.19)
        for i,((u0,y0),(u1,y1)) in enumerate(zip(samples,samples[1:])):
            solid=[(u0,y0),(u1,y1),(u1,top),(u0,top)]
            for depth in (0,-thickness):
                inward=depth<0
                e.face(m,mat,solid,depth,inside=inward)
                e.face(c,'physics',solid,depth+(.02 if inward else -.02),inside=inward)
            q=[e.p(u0,y0,0),e.p(u1,y1,0),e.p(u1,y1,-thickness),e.p(u0,y0,-thickness)]
            m.face('pr_dress_pale',q,normal=(0,-1,0));c.face('physics',q,normal=(0,-1,0))
            if i%2==0:
                j=min(24,i+2);a,b=outer[i],outer[j];d,f=samples[j],samples[i]
                e.face(m,'pr_dress' if i%4 else 'pr_dress_pale',[a,b,d,f],.041)
        for s in (-1,1):
            x=u+s*r
            dressed(e,m,x-.17 if s<0 else x+.012,x-.012 if s<0 else x+.17,base,base+z,.045)
        last=u+r
    if e.w>last:
        e.slab(m,mat,last,e.w,base,top,-thickness,0);e.slab(c,'physics',last,e.w,base,top,-thickness+.025,-.02)

def window(e,m,x,cy,w,h, bars=True):
    e.quad(m,'pr_glass',x-w/2,x+w/2,cy-h/2,cy+h/2,.035)
    for s in (-1,1):
        p=x+s*w*.5
        dressed(e,m,p-.15,p+.15,cy-h/2-.09,cy+h/2+.10,.09)
    for yy in (cy-h/2,cy+h/2):e.slab(m,'pr_dress_pale',x-w/2-.21,x+w/2+.21,yy-.08,yy+.07,-.045,.16)
    if bars:
        for f in (-.25,0,.25):e.slab(m,'pr_metal',x+w*f-.016,x+w*f+.016,cy-h/2,cy+h/2,.042,.07)
        e.slab(m,'pr_metal',x-w/2,x+w/2,cy-.02,cy+.02,.034,.07)


def roof(m,c,u0,u1,v0,v1,y,rise,hip=False):
    um=(u0+u1)/2
    if hip:
        vm0=v0+(v1-v0)*.43;vm1=v1-(v1-v0)*.43
        quads=[([(u0,v0),(u1,v0),(um,vm0)],[y,y,y+rise]), ([(u1,v0),(u1,v1),(um,vm1),(um,vm0)],[y,y,y+rise,y+rise]),
          ([(u1,v1),(u0,v1),(um,vm1)],[y,y,y+rise]), ([(u0,v1),(u0,v0),(um,vm0),(um,vm1)],[y,y,y+rise,y+rise])]
    else:
        quads=[([(u0,v0),(um,v0),(um,v1),(u0,v1)],[y,y+rise,y+rise,y]), ([(um,v0),(u1,v0),(u1,v1),(um,v1)],[y+rise,y,y,y+rise])]
        for v,sgn in [(v0,-1),(v1,1)]:
            quad3(m,'pr_lime',[(u0,v),(u1,v),(um,v)],[y,y,y+rise],xyz(sgn*V,0))
            quad3(c,'physics',[(u0,v),(u1,v),(um,v)],[y,y,y+rise],xyz(sgn*V,0))
    for pts,hh in quads:
        f=[xyz(W(u,v),h) for (u,v),h in zip(pts,hh)]; uv=[(v*.36,u*.3) for u,v in pts]
        m.face('pr_roof',f,uv,normal=(0,1,0));c.face('physics',f,normal=(0,1,0))


def palace(m,c):
    u0,u1,v0,v1=-19.95,-9.39,10.51,30.87
    y=61.91; top=68.17
    e=E((u1,v0),(u1,v1)); arches=[(8.25,1.64,2.03,.49),(11.99,1.64,2.03,.49)]
    wall_with_arches(m,c,e,'pr_lime',y,top,arches,.62)
    for k in (8.25,11.99):
        window(e,m,k,65.72,1.08,1.22)
        # Glass installed behind the open stone arcade during the rehabilitation.
        # Its visual doors remain open in this build so the zaguán is usable.
        for off in (-1,1):
            xx=k+off*1.32
            e.slab(m,'pr_wood',xx-.26,xx+.26,y+.03,y+2.06,-.81,-.74)
    e.slab(m,'pr_dress',9.84,10.40,y+.02,y+.24,-.76,.15)
    e.slab(m,'pr_dress_pale',9.90,10.34,y+2.00,y+2.25,-.72,.10)
    for a,b in [((u0,v1),(u0,v0)),((u1,v1),(u0,v1)),((u0,v0),(u1,v0))]:
        q=E(a,b); g=min(q.y0,q.y1)-.5
        q.slab(m,'pr_lime',0,q.w,g,top,-.48,0)
        q.slab(c,'physics',0,q.w,g,top,-.45,-.03)
        for xx in np.arange(2.0,q.w-1,4.7):
            if q.w<11:continue
            for yy in (63.2,66.05):window(q,m,xx,yy,.66,.96)
    # The short thresholds belong to the building; the patio itself stays native.
    a,b=-9.39,-7.80
    for k in (v0+8.25,v0+11.99):
        f=[(a,k-1.61),(b,k-1.61),(b,k+1.61),(a,k+1.61)]
        h=[y,max(ground(*W(b,k-1.61)),ground(*W(b,k)),ground(*W(b,k+1.61)))+.12]*2
        h=[h[0],h[1],h[1],h[0]]
        quad3(m,'pr_stonefloor',f,h,(0,1,0));quad3(c,'physics',f,h,(0,1,0))
    surfaces(m,c,'pr_stonefloor',u0+.38,u1+.045,v0+.08,v1-.22,y)
    roof(m,c,u0-.24,u1+.25,v0-.16,v1+.16,top,1.20)
    rect_box(m,'pr_rubble',-15.8,-13.9,13.6,16.2,top+.30,top+1.75)
    for k in (0,e.w):
        dressed(e,m,max(0,k-.26),min(e.w,k+.26),y-.28,top,.055)
    e.slab(m,'pr_dress_pale',0,e.w,top-.22,top+.02,-.07,.14)
    m.face('pr_roof',[e.p(0,top+.032,-.11),e.p(e.w,top+.032,-.11),e.p(e.w,top+.032,.27),e.p(0,top+.032,.27)],normal=(0,1,0))


def tower(m,c):
    u0,u1,v0,v1=-14.53,-6.16,25.55,32.84
    top=71.0
    for idx,(a,b) in enumerate([((u0,v0),(u1,v0)),((u1,v0),(u1,v1)),((u1,v1),(u0,v1)),((u0,v1),(u0,v0))]):
        e=E(a,b); gy=min(e.y0,e.y1)-.55
        if idx==1:
            e.slab(m,'pr_lime',0,e.w,gy,top,-.55,0);e.slab(c,'physics',0,e.w,gy,top,-.52,-.027)
            # Sealed dressed arch at base, beside the main wing.
            x=3.45;r=.73; h=61.12
            e.quad(m,'pr_wood',x-r,x+r,h,h+1.67,.049)
            for i,((a0,b0),(a1,b1)) in enumerate(zip(opening(h,x,r,1.67,.69),opening(h,x,r,1.67,.69)[1:])):
                e.face(m,'pr_wood',[(x,h+1.67),(a0,b0),(a1,b1)],.049)
            for off in (-1,1):dressed(e,m,x+off*r-.14,x+off*r+.14,h,h+1.74,.079)
        else:
            e.slab(m,'pr_rubble' if idx==3 else 'pr_lime',0,e.w,gy,top,-.55,0)
            e.slab(c,'physics',0,e.w,gy,top,-.52,-.027)
        for x in (0,e.w):dressed(e,m,max(0,x-.40),min(e.w,x+.40),gy+.3,top,.087)
        if idx!=3:
            for yy in (64.7,67.3,69.55):window(e,m,e.w*.66,yy,.74,.88,yy!=69.55)
        e.slab(m,'pr_dress',0,e.w,top-.32,top-.15,-.08,.14)
        e.slab(m,'pr_ash',0,e.w,top-.15,top+.04,-.12,.24)
    roof(m,c,u0-.25,u1+.25,v0-.24,v1+.24,top,1.15,True)


def chapel(m,c):
    # The northern room is under its own shorter roof, with the stone north wall
    # on the old closure and a small opening toward the courtyard.
    u0,u1,v0,v1=-15.40,-9.46,4.53,10.64;y=61.99;top=67.96
    for idx,(a,b) in enumerate([((u0,v0),(u1,v0)),((u1,v0),(u1,v1)),((u1,v1),(u0,v1)),((u0,v1),(u0,v0))]):
        e=E(a,b); gy=min(e.y0,e.y1)-.55
        e.slab(m,'pr_lime' if idx==1 else 'pr_rubble',0,e.w,gy,top,-.53,0);e.slab(c,'physics',0,e.w,gy,top,-.50,-.027)
        if idx==1:
            window(e,m,3.42,64.43,.48,.91)
            e.quad(m,'pr_wood',1.01,2.00,y,y+2.03,.037)
            for x in (1.,2.01):dressed(e,m,x-.15,x+.15,y-.06,y+2.14,.078)
            e.slab(m,'pr_dress',.85,2.14,y+2.03,y+2.23,-.04,.085)
        elif idx==0:
            window(e,m,e.w*.52,64.6,.63,1.15)
        for x in (0,e.w):dressed(e,m,max(0,x-.19),min(e.w,x+.19),gy+.2,top,.064)
    roof(m,c,u0-.15,u1+.15,v0-.12,v1+.12,top,.87)
    # Close the roof/fascia junction rather than letting coplanar faces shimmer.
    for vv,ss in [(v0-.12,-1),(v1+.12,1)]:
        quad3(m,'pr_rubble',[(u0-.15,vv),(u1+.15,vv),(u1+.15,vv),(u0-.15,vv)],[top-.13,top-.13,top-.015,top-.015],xyz(V*ss,0))


def wall(m,c,pts,width,heights,fixed=None):
    for j,(a,b) in enumerate(zip(pts,pts[1:])):
        e=E(a,b); gy0=e.y0;gy1=e.y1
        h0=heights[j];h1=heights[j+1]
        lo0=gy0-.42;lo1=gy1-.42
        hi0=(gy0+h0) if fixed is None else fixed[j];hi1=(gy1+h1) if fixed is None else fixed[j+1]
        for model,mat in [(m,'pr_rubble'),(c,'physics')]:
            f=[(0,lo0),(e.w,lo1),(e.w,hi1),(0,hi0)]
            e.face(model,mat,f,width/2);e.face(model,mat,f,-width/2,inside=True)
            model.face(mat,[e.p(0,hi0,-width/2),e.p(e.w,hi1,-width/2),e.p(e.w,hi1,width/2),e.p(0,hi0,width/2)],normal=(0,1,0))
            for x,l,h,s in [(0,lo0,hi0,-1),(e.w,lo1,hi1,1)]:
                model.face(mat,[e.p(x,l,-width/2),e.p(x,l,width/2),e.p(x,h,width/2),e.p(x,h,-width/2)],normal=xyz(e.u*s,0))


def crest(e,m,x,y,inside=False):
    # Simple relief shield, side scrolls and vertical centre seam, not a decal.
    d=.055 if not inside else -.89
    coords=[(x-.60,y+.52),(x+.60,y+.52),(x+.60,y-.26),(x+.35,y-.69),(x,y-.88),(x-.36,y-.70),(x-.60,y-.26)]
    for a,b in zip(coords,coords[1:]+coords[:1]):
        e.face(m,'pr_dress_pale',[(x,y),a,b],d+.023,inside=inside)
        m.beam('pr_ash',e.p(*a,d+.055),e.p(*b,d+.055),.046)
    for yy in (-.08,.23):e.slab(m,'pr_ash',x-.42,x+.42,y+yy-.025,y+yy+.025,d+.022,d+.045)
    for xx in (-.18,.14):e.slab(m,'pr_ash',x+xx-.029,x+xx+.029,y-.58,y+.42,d+.02,d+.06)
    for s in (-1,1):
        for j in range(5):
            a=(x+s*(.63+.12*math.sin(j*1.2)),y-.50+.25*j)
            b=(x+s*(.86+.13*math.cos(j*1.2)),y-.30+.25*j)
            m.beam('pr_dress',e.p(*a,d+.04),e.p(*b,d+.08),.14)


def gate(m,c):
    y=61.91; x0,x1=-3.48,3.53; v=.32
    e=E((x0,v),(x1,v)); u=e.w/2
    wall_with_arches(m,c,e,'pr_dress',y-.4,y+5.47,[(u,1.77,3.03,.56)],.94)
    for m0,mat in [(m,'pr_dress_pale'),(c,'physics')]:
        e.slab(m0,mat,.73,e.w-.73,y+5.26,y+5.48,-.99,.09)
    crest(e,m,u,y+4.45)
    # Incised sundial plate on the interior face, with a modest angled gnomon.
    e.face(m,'pr_dress_pale',[(u-.59,y+3.92),(u+.59,y+3.92),(u+.59,y+4.79),(u-.59,y+4.79)],-.965,inside=True)
    for k in range(7):
        d=(k-3)*.25
        m.beam('pr_ash',e.p(u,y+4.67,-.971),e.p(u+d*.68,y+4.19+.15*abs(d),-.971),.018)
    m.beam('pr_metal',e.p(u,y+4.64,-.975),e.p(u,y+4.52,-1.10),.025)
    for x in (x0+.61,x1-.61):
        p=W(x,v-.40);base=ground(*p)-.40
        for md,mat in [(m,'pr_rubble'),(c,'physics')]:
            md.lathe(mat,xyz(p,base),.62,7.24,[(0,1.02),(.72,1.03),(.74,1.19),(.77,1.19),(.79,.89),(1,.87)],n=18)
        for j in range(6):
            a=j*math.tau/6;p0=p+np.array([math.cos(a),math.sin(a)])*.42
            m.box_outward('pr_dress',xyz(p0,base+7.34),(.21,.33,.21))
    for xx in (u-1.39,u,u+1.39):
        p=e.p(xx,y+5.45,-.39)
        m.lathe('pr_dress_pale',p,.15,.53,[(0,1),(.16,1),(.92,.32),(1,0)],n=8)
    # Side walls of the historic enclosure, with service opening to the west.
    wall(m,c,[(-3.53,.13),(-7.90,1.05)],.67,[2.75,2.98])
    wall(m,c,[(-9.72,1.34),(-15.55,3.12),(-16.93,4.74)],.65,[2.93,3.13,2.70])
    wall(m,c,[(3.49,.03),(9.25,-.12),(15.4,-1.3)],.7,[2.49,2.42,2.53])
    # Street-facing rough masonry stops at the broad approach, not across it.
    wall(m,c,[(-31.95,-28.13),(-21,-30.30),(-12,-32.06),(-5.25,-33.37)],.62,[2.65,2.50,2.56,2.60])
    wall(m,c,[(4.88,-30.84),(20.25,-31.02)],.64,[2.64,2.58])
    wall(m,c,[(-2.66,-13.1),(-2.59,-1.08),(-3.20,-.26)],.71,[2.37,2.76,2.72])
    wall(m,c,[(4.86,-30.75),(4.89,-23.70)],.58,[2.59,1.99])
    wall(m,c,[(5.03,-11.01),(17.13,-11.95),(17.67,-10.25),(15.3,-1.25),(10.55,17.2),(5.45,36.45),(-12.90,37.44)],.56,
         [1.85,2.03,2.55,2.61,1.67,1.47,1.53])
    p=W(4.12,-29.6);base=ground(*p)
    m.box_outward('pr_blue',xyz(p,base+.81),(.19,1.62,.21))


def yard(m):
    # Two-toned sculpture visible in the courtyard of the restored palace.
    u,v=-6.75,23.4;p=W(u,v);y=ground(*p)+.10
    for mat,height,profile in [('pr_red',.65,[(0,.35),(.10,.55),(.41,.84),(.69,1),(1,.98)]),('pr_yellow',.76,[(0,1),(.26,.99),(.57,.89),(.83,.59),(1,.02)])]:
        m.lathe(mat,xyz(p,y+(0 if mat=='pr_red' else .71)),.74,height,profile,n=32)


def native_roads():
    raw=(HOME/'roads_mesh.bin').read_bytes(); off=12; by_group=[]; o=center(HOME.name)
    assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
    for g in range(4):
        n,k=struct.unpack_from('<II',raw,off);off+=8
        v=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3)[:,[0,2]]+o
        ix=np.frombuffer(raw,'<i4',k,off+40*n).reshape(-1,3);off+=40*n+4*k
        by_group.append(union_all([p for t in v[ix] if t[:,0].max()>-2485 and t[:,0].min()<-2370 and t[:,1].max()>105 and t[:,1].min()<211 if (p:=Polygon(t)).area>1e-8]))
    assert off==len(raw)
    return union_all(by_group[:2]),by_group[3]


def road_check(pairs):
    roads, marks=native_roads()
    for label,m,c in pairs:
        for k,mesh in [('visible',m),('collision',c)]:
            outlines=[]
            for part in mesh.b.values():
                for t in np.asarray(part).reshape(-1,3,8)[:,:,[0,2]]:
                    p=Polygon(t)
                    if p.area>1e-8:outlines.append(p)
                    elif np.ptp(t,axis=0).max()>.001:outlines.append(LineString(t))
            if not outlines:continue
            fp=union_all(outlines);d=fp.distance(roads);dm=fp.distance(marks)
            print(label,k,'GTAR clearance',round(d,3),'marks',round(dm,3))
            if min(d,dm)<=.12:
                from shapely.ops import nearest_points
                print('Closest to GTAR:',[[(np.array(p.coords[0])-O)@U,(np.array(p.coords[0])-O)@V] for p in nearest_points(fp,roads)])
            assert min(d,dm)>.12


def trim():
    data=json.loads((HOME/'buildings_and_pois.json').read_bytes());b=next(b for b in data['buildings'] if b['ref_catastro']==REF)
    target=union_all([Polygon(p['outer_ring_local']).buffer(.013) for p in b['parts']]);path=HOME/'buildings_mesh.bin';raw=path.read_bytes();out=bytearray(raw[:12]);off=12;cuts={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for g in range(12):
        n,k=struct.unpack_from('<II',raw,off);off+=8
        v=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3);ix=np.frombuffer(raw,'<i4',k,off+24*n).reshape(-1,3)
        cut=intersects_xy(target,v[:,0],v[:,2])[ix].all(axis=1)
        if cut.any():cuts[g]=int(cut.sum())
        left=ix[~cut];out+=struct.pack('<II',n,left.size)+raw[off:off+24*n]+left.tobytes();off+=24*n+4*k
    assert off==len(raw) and cuts in ({},{3:26,9:26,11:9}), cuts
    print('GTAB removed:',cuts)
    if cuts:path.write_bytes(out)


def register(pairs):
    def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='Palacio de Riva-Herrera (Pronillo)',activa=True,version=1))
    records={}; items=[]
    for label,m,c in pairs:
        id='pronillo_'+label; col=id+'_colision'
        item=dict(id=id,asset_id=id,pos_xz=O.tolist(),snap_to_ground=False,is_building=True)
        records[id]=f'{ASSETS}/{id}.glb'
        if c.b:records[col]=f'{ASSETS}/{col}.glb';item.update(collision_asset_id=col,collision_layer=4)
        items.append(item)
    save(p/'objetos.json',dict(items=items))
    q=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(q.read_bytes())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(q,d)
    q=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(q.read_bytes());d['recursos']['modelos'].update(records);save(q,d,1)


def main():
    p=ROOT/ASSETS;p.mkdir(parents=True,exist_ok=True); art=textures()
    pairs=[]
    for label,fn in [('palacio',palace),('torre',tower),('capilla',chapel),('cierre',gate),('patio',None)]:
        m,c=Mesh(),Mesh()
        if fn:fn(m,c)
        else:yard(m)
        pairs.append((label,m,c))
    road_check(pairs)
    for label,m,c in pairs:
        for mesh,suf,tex in [(m,'',art),(c,'_colision',{})]:
            if not mesh.b:continue
            for mat,v in mesh.b.items():mesh.b[mat]=[(x-O[0],y,z-O[1],nx,ny,nz,u,v) for x,y,z,nx,ny,nz,u,v in v]
            glb(p/f'pronillo_{label}{suf}.glb',mesh,tex,'Pronillo: '+label+suf)
    trim();register(pairs)

if __name__=='__main__':main()
