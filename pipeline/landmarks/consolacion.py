"""Iglesia de la Consolación: portada barroca y encaje con las casas y la acera de la Calle Alta."""
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Polygon, LineString
from shapely.ops import split
from shapely.geometry.polygon import orient

from hernan_cortes import ROOT, WORLD, center, ground
from mas import Elevation, loft
from menendez_pelayo import directed, rim
from mortera_iglesia import Mesh, MATS, glb

REF='4324023VP3142C'
CHUNK='c_27_11'; HOME=WORLD/CHUNK
ZONE='centro/consolacion'; ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN=np.array((-867.,200.))
F=np.array((-861.01,189.44)); U=np.array((1.,0.)); V=np.array((0.,-1.))
DOOR_Y=28.446
MATS.update({
 'co_ashlar':('ffffff',.94,0,'co_ashlar'),'co_rubble':('ffffff',.96,0,'co_rubble'),'co_trim':('e2d7c0',.94,0,None),
 'co_worn':('c9bda8',.95,0,None),'co_base':('a89f8d',.95,0,None),'co_pave':('8a8378',.96,0,'co_pave'),
 'co_roof':('ffffff',.95,0,'co_tile'),'co_cap':('9d674f',.93,0,None),'co_glass':('3d566b',.36,.14,None),
 'co_open':('222c33',.68,.10,None),'co_frame':('d3cdbd',.88,0,None),'co_iron':('3a3a3c',.76,.22,None),
 'co_gold':('c9a54b',.72,.28,None),'co_wood':('5e4630',.90,0,'co_wood'),'co_statue':('e8e2d4',.90,0,None),
 'co_plaque':('b9b0a0',.92,0,None),'co_plaster':('d8cdb8',.95,0,None),
})


def pt(u,y,v):
    x,z=F+u*U+v*V;return (float(x),y,float(z))


def uv(xz):
    d=np.asarray(xz)-F;return float(U@d),float(V@d)


def poly(coords):return Polygon([pt(u,0,v)[::2] for u,v in coords])


def native_parts():
    r=json.loads((HOME/'buildings_and_pois.json').read_text());cc=center(CHUNK)
    b=next(b for b in r['buildings'] if b['ref_catastro']==REF)
    assert len(b['parts'])==6
    return b['parts'],[Polygon(np.asarray(p['outer_ring_local'])+cc) for p in b['parts']]


def tex():
    rng=random.Random(4324023); out={}
    for k,w,h,base in [('co_ashlar',74,38,(199,190,172)),('co_rubble',29,22,(158,148,131)),('co_pave',38,30,(176,169,157)),('co_tile',21,18,(163,105,83)),('co_wood',60,200,(94,70,48))]:
        im=Image.new('RGB',(512,512),tuple(b-25 for b in base)); d=ImageDraw.Draw(im)
        for j in range(512//h+2):
            for i in range(-1,512//w+2):
                x=i*w+(j%2)*(w//2);y=j*h
                q=rng.randrange(-11,12); color=tuple(b+q for b in base)
                d.rectangle((x+1,y+1,x+w-1,y+h-1),fill=color)
                d.line((x+2,y+1,x+w-2,y+1),fill=tuple(b+8 for b in color))
                for _ in range(w*h//11):
                    n=rng.randrange(-13,14);d.point((x+rng.randrange(2,w-2),y+rng.randrange(2,h-2)),fill=tuple(b+n for b in color))
        out[k]=im
    return out


def floor_y(u):
    # Raised atrium floor over the street retaining wall.
    return 27.90


def floor_at(u,v):
    # The door stoop ramps gently up to the threshold inside the recess.
    if u>.31: return 27.90+(DOOR_Y-27.90)*max(0,min(1,(.55-v)/1.6))
    return 27.90


def steps(m,c,u,v0,v1,y0,y1,w,mat='co_base'):
    # Walkable access wedge toward the street (+v), same approach as the Parlamento entry.
    for mesh in (m,c):
        mat2=mat if mesh is m else 'physics'
        ps=[pt(u-w/2,y0,v0),pt(u+w/2,y0,v0),pt(u+w/2,y1,v1),pt(u-w/2,y1,v1)]
        nn=np.cross(np.array(ps[1])-np.array(ps[0]),np.array(ps[3])-np.array(ps[0]))
        mesh.face(mat2,ps,normal=nn if nn[1]>0 else -nn)
        # Wedge underside closes against the grade so nothing shows through.
        ps=[pt(u-w/2,y0-.04,v0),pt(u+w/2,y0-.04,v0),pt(u+w/2,y1-.02,v0),pt(u-w/2,y1-.02,v0)]
        if mesh is m: mesh.face(mat2,ps,normal=(0,0,1))
        for s in (-1,1):
            ps=[pt(u+s*w/2,y0,v0),pt(u+s*w/2,y1,v1),pt(u+s*w/2,y1-.02,v1),pt(u+s*w/2,y0-.02,v0)]
            mesh.face(mat2,ps,normal=(s,0,0))


def forecourt(m,c):
    # Atrium platform west of the portada and the door stoop, over the sloping grade.
    area=poly([(-12.05,-4.45),(.31,-4.45),(.31,.42),(-12.05,.42)])
    stoop=poly([(1.0,-1.05),(9.0,-1.05),(9.0,.55),(1.0,.55)])
    landing=poly([(1.0,-1.55),(9.0,-1.55),(9.0,-1.05),(1.0,-1.05)])
    for p in (area,stoop,landing):
        for t in constrained_delaunay_triangles(p).geoms:
            tri=list(t.exterior.coords)[:3]
            ps=[pt(uv((x,z))[0],floor_at(uv((x,z))[0],uv((x,z))[1]),uv((x,z))[1]) for x,z in tri]
            n=np.cross(np.array(ps[1])-ps[0],np.array(ps[2])-ps[0]); n*=1 if n[1]>0 else -1
            m.face('co_pave',ps,normal=n); c.face('physics',ps,normal=n)
    # Retaining wall along the sidewalk and at the stoop edge.
    for a,b in ((-12.05,-2.62),(-.66,.0),(.31,3.5),(6.5,9.0)):
        for mesh,mat in ((m,'co_rubble'),(c,'physics')):
            e=Elevation(mesh,pt(a,0,0)[::2],U); e.normal=V
            ya,yb=floor_y(a),float(np.interp(a,[0,10],[27.40,26.62]))
            e.plane(mat,[(0,26.85),(b-a,26.85),(b-a,floor_y(b)+.02),(0,ya+.02)],.66)
    # Steps: from the sidewalk up to the door stoop, and through the gate to the atrium.
    steps(m,c,5.0,.55,2.30,27.90,27.06,2.9)
    steps(m,c,-1.6,.45,2.00,27.90,27.30,1.7)


def fence(m,c):
    # Iron railing on a low stone wall with ashlar pillars, along the atrium front.
    ywall=lambda u:27.90
    for u in np.arange(-12.05,.29,.55):
        if -2.55<u<-.75:continue
        a,b=u,min(u+.55,.29)
        for mesh,mat in ((m,'co_base'),(c,'physics')):
            e=Elevation(mesh,pt(a,0,0)[::2],U);e.normal=V
            e.box(mat,(b-a)/2,ywall((a+b)/2)+.28,.48,b-a,.62,.15)
        for t in np.linspace(a+.06,b-.06,6):
            m.box_outward('co_iron',pt(t,ywall(t)+1.22,.48),(.028,1.0,.028))
        m.box_outward('co_iron',pt((a+b)/2,ywall((a+b)/2)+1.70,.48),(b-a,.05,.05))
    for u in (-12.05,-2.62,-.66,.29):
        for mesh in (m,c):
            mesh.box_outward('co_ashlar' if mesh is m else 'physics',pt(u,ywall(u)+.95,.48),(.34,1.95,.34))
        m.box_outward('co_trim',pt(u,ywall(u)+1.98,.48),(.44,.14,.44))
        m.box_outward('co_trim',pt(u,ywall(u)+2.14,.48),(.20,.20,.20))


def window(f,u,y,w,h,d=.018,barred=False):
    f.box('co_worn',u,y,d-.027,w+.17,h+.21,.12)
    f.box('co_open',u,y,d+.042,w+.043,h+.052,.06)
    f.panel('co_glass',u,y,d+.075,w-.06,h-.065)
    for t in (-.5,0,.5):f.box('co_frame',u+t*w,y,d+.082,.04,h+.02,.03)
    for t in np.linspace(-.5,.5,4):f.box('co_frame',u,y+t*h,d+.082,w,.038,.03)
    f.box('co_trim',u,y-h/2-.07,d+.05,w+.15,.12,.17)
    if barred:
        for t in (-.33,-.17,0,.17,.33):f.box('co_iron',u+t*w,y,d+.105,.02,h,.028)


def portada(f,cf):
    # Great recessed round arch sheltering the whole baroque portal.
    FL=DOOR_Y; ctr=5.0; r=4.25; spring=FL+3.55; thick=.62; cap=37.30
    for el,mat in ((f,'co_ashlar'),(cf,'physics')):
        for a,b,y in ((.08,ctr-r,26.12),(ctr+r,9.92,26.12)):
            el.box(mat,(a+b)/2,(y+cap)/2,.30,b-a,cap-y,thick)
    for i in range(20):
        t,s=math.pi*i/20,math.pi*(i+1)/20
        a,b=(ctr+r*math.cos(t),spring+r*math.sin(t)),(ctr+r*math.cos(s),spring+r*math.sin(s))
        for el,mat in ((f,'co_ashlar'),(cf,'physics')):
            el.plane(mat,[a,b,(b[0],cap),(a[0],cap)],.30)
            mid=(t+s)/2
            normal=(-math.cos(mid),-math.sin(mid),0)
            el.mesh.face(mat,[f.xyz(*p,.30) for p in (a,b)]+[f.xyz(*p,-1.07) for p in (b,a)],normal=normal)
    for u,sign in ((ctr-r,1),(ctr+r,-1)):
        for el,mat in ((f,'co_ashlar'),(cf,'physics')):
            el.mesh.face(mat,[pt(u,27.45,.31),pt(u,spring,.31),pt(u,spring,-1.07),pt(u,27.45,-1.07)],normal=(sign,0,0))
    f.arch(ctr,spring,r+.06,r+.06,.335,'co_trim',width=.24,depth=.06)
    # Recess back wall (sealed to the eave) with the door, fanlight, frieze and cornice.
    g=Elevation(f.mesh,pt(0,0,-1.05)[::2],U); g.normal=V
    gc=Elevation(cf.mesh,pt(0,0,-1.05)[::2],U); gc.normal=V
    for el,mat in ((g,'co_ashlar'),(gc,'physics')):
        el.plane(mat,[(0.30,FL-.4),(9.70,FL-.4),(9.70,37.30),(0.30,37.30)],0)
    doorw,doorh=2.55,3.05
    g.box('co_worn',ctr,FL+doorh/2-.05,.02,doorw+.34,doorh+.20,.14)
    g.box('co_open',ctr,FL+doorh/2-.02,.085,doorw+.03,doorh+.10,.07)
    g.box('co_wood',ctr-doorw/4-.015,FL+doorh/2-.12,.115,doorw/2-.04,doorh-.14,.05)
    g.box('co_wood',ctr+doorw/4+.015,FL+doorh/2-.12,.115,doorw/2-.04,doorh-.14,.05)
    for t in np.linspace(-.4,.4,5):g.box('co_frame',ctr+t*doorw,FL+doorh/2-.12,.15,.028,doorh-.12,.02)
    g.arch(ctr,FL+doorh-.05,doorw/2+.02,doorw/2+.02,.14,'co_frame',fill='co_glass',width=.10,depth=.03)
    for a in np.linspace(.25,2.89,7):
        x,y=ctr+(doorw/2-.06)*math.cos(a),FL+doorh-.05+(doorw/2-.06)*math.sin(a)
        g.beam('co_frame',ctr,FL+doorh-.05,.17,x,y,.17,.018)
    for u in (ctr-doorw/2-.45,ctr+doorw/2+.45):
        g.box('co_trim',u,FL+1.55,.10,.42,3.30,.16)
        g.box('co_trim',u,FL+3.30,.11,.58,.22,.20)
        g.box('co_base',u,FL+.16,.11,.56,.34,.20)
    # Frieze with the two carved heads of San Emeterio and San Celedonio, then the cornice.
    g.box('co_trim',ctr,FL+3.62,.09,doorw+1.7,.30,.20)
    g.box('co_worn',ctr,FL+3.94,.07,doorw+1.9,.34,.16)
    for u in (ctr-.78,ctr+.78):
        g.box('co_worn',u,FL+3.94,.17,.30,.30,.12)
        g.box('co_base',u,FL+3.94,.24,.16,.24,.08)
    g.box('co_trim',ctr,FL+4.22,.12,doorw+2.3,.24,.30)
    # Niche aedicule with the statue between volutes; pediment and cross.
    ny=FL+4.45
    g.box('co_worn',ctr,ny+1.30,.10,1.85,2.75,.22)
    g.box('co_base',ctr,ny+.62,.20,.80,.90,.10)
    g.arch(ctr,ny+1.35,.52,.50,.245,'co_trim',fill='co_base',width=.13,depth=.05)
    g.box('co_statue',ctr,ny+.98,.22,.42,1.15,.30)
    g.box('co_statue',ctr,ny+1.62,.23,.24,.24,.24)
    for u in (ctr-1.06,ctr+1.06):
        g.box('co_trim',u,ny+1.24,.19,.24,2.30,.28)
        g.box('co_trim',u,ny+2.42,.22,.40,.20,.32)
    g.plane('co_trim',[(ctr-1.42,ny+2.62),(ctr+1.42,ny+2.62),(ctr,ny+3.28)],.24)
    for a,b in (((ctr-1.48,ny+2.62),(ctr,ny+3.30)),((ctr,ny+3.30),(ctr+1.48,ny+2.62))):g.beam('co_trim',a[0],a[1],.25,b[0],b[1],.25,.10)
    g.box('co_trim',ctr,ny+3.44,.24,.10,.34,.10)
    g.box('co_trim',ctr,ny+3.52,.24,.30,.09,.10)
    for s in (-1,1):
        for i in range(10):
            a,b=math.pi*.5+i*.31,math.pi*.5+(i+1)*.31
            r0,r1=.34-i*.03,.34-(i+1)*.03
            u0,u1=ctr+s*1.95+s*r0*math.cos(a),ctr+s*1.95+s*r1*math.cos(b)
            g.beam('co_trim',u0,ny+1.15+r0*math.sin(a),.20,u1,ny+1.15+r1*math.sin(b),.20,.07)
        g.box('co_trim',ctr+s*1.95,ny+.96,.20,.30,.24,.26)
    # Plaques of Acción Católica and Menéndez Pelayo flanking the arch on the front face.
    for u in (-.15,10.15):
        f.box('co_plaque',u,FL+1.75,.315,.62,1.05,.07)
        f.box('co_base',u,FL+1.75,.345,.48,.88,.04)
    # Upper wall above the arch and the espadaña with two bells.
    ey=37.30
    for el,mat in ((f,'co_ashlar'),(cf,'physics')):
        el.box(mat,5.0,ey+2.30,.32,5.6,4.6,.55)
    for u in (3.85,6.15):
        f.box('co_open',u,ey+1.55,.62,1.06,2.05,.10)
        f.arch(u,ey+2.02,.53,.53,.63,'co_trim',width=.12,depth=.05)
        for t in (-.30,-.10,.10,.30):f.box('co_iron',u+t,ey+1.42,.665,.03,1.75,.03)
        f.box('co_gold',u,ey+1.30,.66,.42,.62,.34)
        f.box('co_trim',u,ey+2.62,.63,.92,.16,.10)
    for s in (-1,1):
        for i in range(8):
            a,b=i/8,(i+1)/8
            f.beam('co_trim',5.0+s*(2.80-1.05*a),ey+2.30+.85*a,.60,5.0+s*(2.80-1.05*b),ey+2.30+.85*b,.60,.16)
        f.box('co_trim',5.0+s*2.80,ey+3.30,.60,.30,.65,.30)
        f.box('co_trim',5.0+s*2.80,ey+3.72,.60,.18,.22,.18)
    f.beam('co_trim',2.48,ey+3.22,.60,7.52,ey+3.22,.60,.13)
    f.plane('co_trim',[(2.55,ey+3.22),(7.45,ey+3.22),(5.0,ey+4.15)],.60)
    for a,b in (((2.48,ey+3.22),(5.0,ey+4.22)),((5.0,ey+4.22),(7.52,ey+3.22))):f.beam('co_trim',a[0],a[1],.61,b[0],b[1],.61,.13)
    f.box('co_trim',5.0,ey+4.48,.60,.11,.55,.11)
    f.box('co_trim',5.0,ey+4.60,.60,.36,.10,.11)


def drum(m,c):
    # Rounded ashlar corner east of the portada.
    ctr=np.array((9.85,-5.32)); R=4.33; FL=floor_y(10)
    eave=37.30
    pts=[]
    for i in range(9):
        a=math.pi/2*(1-i/8)
        pts.append((ctr[0]+R*math.cos(a),ctr[1]+R*math.sin(a)))
    for i in range(8):
        a,b=pts[i],pts[i+1]
        mid=((a[0]+b[0])/2,(a[1]+b[1])/2)
        n=np.array((mid[0]-ctr[0],mid[1]-ctr[1])); n/=np.linalg.norm(n)
        g0=ground(*pt(mid[0],0,mid[1])[::2])
        for mesh,mat in ((m,'co_ashlar'),(c,'physics')):
            ps=[pt(a[0],g0-.4,a[1]),pt(b[0],g0-.4,b[1]),pt(b[0],eave,b[1]),pt(a[0],eave,a[1])]
            outer=(n[0],0,-n[1])
            mesh.face(mat,ps,normal=outer)
        m.beam('co_trim',pt(a[0],eave-.55,a[1]),pt(b[0],eave-.55,b[1]),.14)
    # Close the radial returns where the drum meets the portico and side wing.
    apex=pt(ctr[0],eave+2.35,ctr[1])
    for i in range(8):
        a,b=pts[i],pts[i+1]
        pa,pb=pt(a[0],eave,a[1]),pt(b[0],eave,b[1])
        n=np.cross(np.array(pb)-np.array(pa),np.array(apex)-np.array(pa))
        for mesh,mat in ((m,'co_roof'),(c,'physics')):
            mesh.face(mat,[pa,pb,apex],normal=-n if n[1]<0 else n)
    for end,n in ((pts[0],(-1,0,0)),(pts[-1],(0,0,1))):
        for mesh,mat in ((m,'co_ashlar'),(c,'physics')):
            mesh.face(mat,[pt(end[0],25.8,end[1]),pt(ctr[0],25.8,ctr[1]),apex,pt(end[0],eave,end[1])],normal=n)
    # Narrow slit in the drum, oriented with the curve instead of floating off it.
    a=1.17; n=np.array((math.cos(a),-math.sin(a)))
    pos=ctr+(R+.025)*np.array((math.cos(a),math.sin(a)))
    f=Elevation(m,pt(pos[0],0,pos[1])[::2],np.array((math.sin(a),math.cos(a)))); f.normal=n
    f.box('co_open',0,33.4,.028,.12,.88,.045)


def west_wing(m,c):
    # Set-back rubble wing west of the portada, behind the atrium fence.
    FL=lambda u:floor_y(u)
    f=Elevation(m,pt(-12.05,0,-4.45)[::2],U); f.normal=V
    cf=Elevation(c,pt(-12.05,0,-4.45)[::2],U); cf.normal=V
    w=12.36
    for el,mat in ((f,'co_rubble'),(cf,'physics')):
        el.plane(mat,[(0,25.6),(w,25.6),(w,33.10),(0,33.10)],0)
    for u in (.21,w-.21):
        for y in np.arange(26.0,33.0,.43):f.box('co_ashlar',u,y,.03,.42,.41,.11)
    for u in (3.1,6.2,9.3):
        window(f,u,31.55,1.02,1.52)
        window(f,u,28.45,.94,1.28,barred=True)
    for el,mat in ((f,'co_ashlar'),(cf,'physics')):
        el.box(mat,w/2,33.30,-.02,w,.42,.16)
    body=poly([(-12.05,-13.9),(.31,-13.9),(.31,-4.45),(-12.05,-4.45)])
    shell(m,c,body,33.50,1.35,omit_front=True)


def shell(m,c,body,eave,rise,wall='co_rubble',omit_front=False):
    # Split the exact footprint on the ridge, so triangulation cannot twist a roof
    # across its peak or span the void in an L-shaped cadastral envelope.
    body=orient(body,1)
    x0,z0,x1,z1=body.bounds
    mid=(z0+z1)/2
    height=lambda z:eave+rise*max(0,1-abs(z-mid)/max(.01,mid-z0))
    pieces=split(body,LineString([(x0-1,mid),(x1+1,mid)])).geoms
    for piece in pieces:
        for t in constrained_delaunay_triangles(piece).geoms:
            ps=[(x,height(z),z) for x,z in list(t.exterior.coords)[:3]]
            normal=np.cross(np.array(ps[1])-ps[0],np.array(ps[2])-ps[0]);normal*=1 if normal[1]>0 else -1
            m.face('co_roof',ps,normal=normal);c.face('physics',ps,normal=normal)
    ring=list(body.exterior.coords)
    for a,b in zip(ring,ring[1:]):
        if omit_front and max(a[1],b[1])<=z0+.01:continue
        pts=[a,b]
        if (a[1]-mid)*(b[1]-mid)<0:
            pts.insert(1,(a[0]+(b[0]-a[0])*(mid-a[1])/(b[1]-a[1]),mid))
        for (x,z),(xx,zz) in zip(pts,pts[1:]):
            low=min(ground(x,z),ground(xx,zz))-.50
            ps=[(x,low,z),(xx,low,zz),(xx,height(zz),zz),(x,height(z),z)]
            normal=(zz-z,0,x-xx)
            m.face(wall,ps,normal=normal);c.face('physics',ps,normal=normal)


def nave(m,c):
    _,polys=native_parts()
    shell(m,c,polys[0],36.3,2.55)


def annexes(m,c):
    parts,polys=native_parts()
    for idx in (1,2,3,4):
        h=float(parts[idx].get('height',8.0))
        body=polys[idx].buffer(-.35) if idx==1 else polys[idx]
        x0,z0,x1,z1=body.bounds
        g0=min(ground(x,z) for x,z in body.exterior.coords)
        top=g0+min(h,15.5 if idx==1 else 8.5)
        shell(m,c,body,top,min(2.2,(x1-x0)*.18),'co_plaster' if idx==1 else 'co_rubble')
        if idx==1:
            # Set windows against the actual slanted west wall, rather than its bounding box.
            a,b=min(zip(list(body.exterior.coords),list(body.exterior.coords)[1:]),key=lambda pair:sum(p[0] for p in pair))
            dx=np.array(b)-a; length=np.linalg.norm(dx)
            if length>2.0:
                f=Elevation(m,(np.array(a)+b)/2,dx); f.normal=np.array((-abs(f.normal[0]),f.normal[1]))
                for u in np.linspace(-.39*length,.39*length,max(2,round(length/2.9))):
                    for y in np.arange(g0+2,top-.8,2.6):window(f,u,y,.88,1.45)


def portada_block(m,c):
    # Side walls of the protruding block and its roof behind the espadaña.
    for u0,nx in ((.12,-1),(9.88,1)):
        e=Elevation(m,pt(u0,0,-.3)[::2],np.array((0.,-1.))); e.normal=np.array((float(nx),0.))
        ce=Elevation(c,pt(u0,0,-.3)[::2],np.array((0.,-1.))); ce.normal=np.array((float(nx),0.))
        for el,mat in ((e,'co_ashlar'),(ce,'physics')):
            el.plane(mat,[(-15.6,26.2),(.64,26.2),(.64,37.30),(-15.6,37.30)],0)
    eave=37.30; ry=39.35
    for mesh,mat in ((m,'co_roof'),(c,'physics')):
        for s in (-1,1):
            u0=5.0-4.9*s
            ps=[pt(u0,eave,.23),pt(u0,eave,-15.9),pt(5.0,ry,-15.9),pt(5.0,ry,.23)]
            n=np.cross(np.array(ps[1])-np.array(ps[0]),np.array(ps[3])-np.array(ps[0]))
            mesh.face(mat,ps,normal=n if n[1]>0 else -n)
        ps=[pt(.12,eave,-15.9),pt(9.88,eave,-15.9),pt(5.0,ry,-15.5)]
        n=np.cross(np.array(ps[1])-np.array(ps[0]),np.array(ps[2])-np.array(ps[0]))
        mesh.face(mat,ps,normal=n if n[1]>0 else -n)
    m.face('co_ashlar',[pt(.10,eave,.235),pt(9.90,eave,.235),pt(5.0,ry,.235)],normal=(0,0,-1))
    m.beam('co_cap',pt(5.0,ry+.04,.23),pt(5.0,ry+.04,-15.5),.15)


def street_facing(mesh,at):
    f=Elevation(mesh,at,U); f.normal=V
    return f


def make():
    m,c=Mesh(),Mesh()
    f=street_facing(m,F);cf=street_facing(c,F)
    portada(f,cf)
    drum(m,c); west_wing(m,c); nave(m,c); annexes(m,c); forecourt(m,c); fence(m,c); portada_block(m,c)
    # Connect the sacristies along the rear band of the source footprint. Do
    # not close off the genuine open setback or encroach on the atrium.
    _,parts=native_parts()
    rear=parts[5].intersection(poly([(-24,-23),(17,-23),(17,-10.5),(-24,-10.5)]))
    for section in (list(rear.geoms) if rear.geom_type=='MultiPolygon' else [rear]):
        if section.area>1: shell(m,c,section,34.1,1.45)
    check_clearance(m,c)
    for mesh in (m,c):
        for mat,v in mesh.b.items():mesh.b[mat]=[(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,t) for x,y,z,nx,ny,nz,u,t in v]
    return m,c


def check_clearance(*models):
    raw=(HOME/'roads_mesh.bin').read_bytes();at=12; cc=center(CHUNK); roads=[]; marks=[]
    assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
    for g in range(4):
        n,k=struct.unpack_from('<II',raw,at);at+=8
        if g in (0,1,3):
            v=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3)[:,[0,2]]+cc
            ix=np.frombuffer(raw,'<i4',k,at+40*n).reshape(-1,3)
            for t in v[ix]:
                if ((t[:,0]>-905)&(t[:,0]<-830)&(t[:,1]>175)&(t[:,1]<225)).any() and (p:=Polygon(t)).area>1e-9:(marks if g==3 else roads).append(p)
        at+=40*n+4*k
    road,stripe=union_all(roads),union_all(marks)
    raw=union_all(native_parts()[1])
    print(f'Original GTAB cadastral envelope overlaps native roadway: {raw.intersection(road).area:.3f} m²')
    for m in models:
        p=union_all([q for v in m.b.values() for t in np.array(v)[:,[0,2]].reshape(-1,3,2) if (q:=Polygon(t)).area>1e-9]); d=p.distance(road); s=p.distance(stripe)
        print(f'Consolación GTAR gap {d:.3f} m roadway, {s:.3f} m markings, {p.intersection(road).area:.4f} m² intersection')
        if min(d,s)<=.125:
            near=p.intersection(road.buffer(.125));print('Close bounds',near.bounds,[uv((x,z)) for x,z in ((near.bounds[0],near.bounds[1]),(near.bounds[2],near.bounds[3]))] if not near.is_empty else [])
        assert min(d,s)>.125


def trim():
    cc=center(CHUNK); g=union_all(native_parts()[1]).buffer(.001).buffer(-.001)
    p=Polygon(np.array(g.exterior.coords)-cc).buffer(.014)
    path=HOME/'buildings_mesh.bin';raw=path.read_bytes();at=12;out=bytearray(raw[:12]); cuts={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for group in range(12):
        n,k=struct.unpack_from('<II',raw,at);at+=8
        verts=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3); idx=np.frombuffer(raw,'<i4',k,at+24*n).reshape(-1,3)
        cut=intersects_xy(p,verts[:,0],verts[:,2])[idx].all(axis=1)
        if cut.any():cuts[group]=int(cut.sum())
        keep=idx[~cut];out+=struct.pack('<II',n,keep.size)+raw[at:at+24*n]+keep.tobytes();at+=24*n+4*k
    assert at==len(raw)
    print('Consolación GTAB trim:',cuts)
    if cuts:path.write_bytes(out)


def register():
    def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    q=ROOT/'assets/mapa/zonas'/ZONE;q.mkdir(parents=True,exist_ok=True)
    save(q/'zona.json',dict(id=ZONE,nombre='Iglesia de la Consolación',activa=True,version=1))
    save(q/'objetos.json',{'items':[dict(id='consolacion_edificio',asset_id='consolacion_edificio',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='consolacion_colision',collision_layer=4)]})
    q=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(q.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(q,d)
    q=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(q.read_text())
    for k in ('consolacion_edificio','consolacion_colision'):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
    save(q,d,1)


if __name__=='__main__':
    m,c=make(); out=ROOT/ASSETS; out.mkdir(parents=True,exist_ok=True)
    glb(out/'consolacion_edificio.glb',m,tex(),'Iglesia de Nuestra Señora de la Consolación')
    glb(out/'consolacion_colision.glb',c,{},'Consolación, colisión de exteriores y atrio')
    trim();register()
