"""Mercado del Este and the Bailén entrance of the Mercado-site MUPAC."""
from __future__ import annotations

import argparse
import json
import math
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Point, Polygon, box as rect

from casa_pombo import box
from mortera_iglesia import Mesh, MATS, glb
from santa_lucia import shade_maps

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_28_11'
ASSETS = ROOT / 'assets/biblioteca/local/centro/mercado_este/modelos'
REF = '5027401VP3152E'
ANCHOR = (-264.30, -32.63)
CO, SI = math.cos(math.radians(7.28)), math.sin(math.radians(7.28))
W, Z = 29.22, 19.34
FLOOR = 5.51
PORTALS = (-23.29, 0.0, 23.06)
MATS.update({
    'me_wall': ('e2dbc8', .92, 0., None), 'me_trim': ('ece6d8', .86, 0., None),
    'me_stone': ('ddd2bf', .93, 0., 'lucia_ashlar'),
    'me_floor': ('b4aea3', .83, 0., 'me_pavers'), 'me_entry': ('e0d8c9', .91, 0., 'me_pavers'),
    'me_iron': ('333635', .64, .24, None), 'me_glass': ('6d888f', .54, .11, None),
    'me_light': ('9caaa7', .61, .1, None), 'me_skylight_under': ('b4bfb8', .62, 0., None), 'me_roof': ('a4a79e', .95, .05, 'me_seam'),
    'me_wood': ('876247', .80, 0., None), 'me_woodlight': ('bc9872', .88, 0., None),
    'me_red': ('713833', .87, 0., None), 'me_gold': ('ded1a8', .81, .11, None),
    'me_pat': ('c4c7ba', .85, .15, 'me_oxidized'), 'me_dark': ('423e39', .92, 0., None),
    'me_sconce': ('efdb9b', .7, 0., None), 'me_logo': ('fff9e8', .75, 0., 'me_logo'),
    'me_name': ('fff1dc', .9, 0., 'me_name'), 'me_tile': ('fff6dc', .9, 0., 'me_tile'),
    'me_frieze': ('fff6e4', .9, 0., 'me_frieze'),
})


def textures():
    rng = np.random.default_rng(50274)
    maps = shade_maps()
    for name, c, sd in [('me_pavers', (153,147,138),1.25),('me_seam',(192,196,189),.65),('me_oxidized',(78,91,87),5)]:
        noise = rng.normal(0, sd, (256,256,1))
        if name == 'me_oxidized':
            cloud = Image.fromarray(np.clip(rng.normal(128,25,(24,24)),0,255).astype('uint8')).resize((256,256),Image.Resampling.BICUBIC)
            noise += (np.asarray(cloud,dtype=float)[...,None]-128)*.76
        im = Image.fromarray(np.clip(np.asarray(c)+noise,0,255).astype('uint8')); d = ImageDraw.Draw(im)
        if name == 'me_pavers':
            for y in range(0,256,48):
                d.line((0,y,256,y),fill=(107,104,98),width=2)
                for x in range((y//48%2)*32,256,64): d.line((x,y,x,y+48),fill=(113,109,104),width=2)
        elif name == 'me_seam':
            for x in range(0,256,28):
                d.line((x,0,x,256),fill=(177,182,175),width=1)
                d.line((x+1,0,x+1,256),fill=(206,209,202),width=1)
        maps[name] = im
    def sign(name,bg,fg,lines):
        im=Image.new('RGB',(576,224),bg); d=ImageDraw.Draw(im)
        for tx,yy,sz in lines:
            font=ImageFont.truetype('DejaVuSerif.ttf',sz)
            d.text((288,yy),tx,fill=fg,font=font,anchor='mm')
        maps[name]=im
        return d
    sign('me_logo',(69,80,76),(229,216,170),[('MUPAC',112,103)])
    sign('me_name',(215,203,177),(103,90,71),[('MERCADO DEL ESTE',97,45),('SANTANDER',150,28)])
    tile=sign('me_tile',(218,213,187),(41,61,68),[('COMPAÑÍA TRASATLÁNTICA',53,27),('Salidas desde Santander',106,30),('La Habana y Veracruz',151,27),('Montevideo y Buenos Aires',188,24)])
    tile.rectangle((7,7,568,216),outline=(50,83,109),width=11)
    for yy in range(31,210,28):
        for xx in (9,565): tile.ellipse((xx-2,yy-3,xx+2,yy+3),fill=(230,227,207))
    sign('me_frieze',(207,197,173),(143,55,45),[('MUSEO DE PREHISTORIA',83,31),('Y ARQUEOLOGÍA DE CANTABRIA',135,25)])
    return maps


def skin(a,m,u0,u1,y0,y1,v,tf):
    a.face(m,[tf((u0,y0,v)),tf((u1,y0,v)),tf((u1,y1,v)),tf((u0,y1,v))],uv=[(0,1),(1,1),(1,0),(0,0)])


def facade(a,c,sign):
    # North and south have three market doors, with the middle one the tallest.
    def tf(p): return (p[0]*sign,p[1],p[2]*sign)
    def b(m,x0,x1,y0,y1,z0,z1,collision=False):
        box(a,m,x0,x1,y0,y1,z0,z1,tf)
        if collision: box(c,'physics',x0,x1,y0,y1,z0,z1,tf)
    openings=[(x,2.05 if x == 0 else 1.68) for x in PORTALS]
    left=-W
    for x,r in openings+[ (W,0) ]:
        right=x-r
        b('me_wall',left,right,4.2,8.4,Z-.48,Z,True)
        b('me_stone',left,right,4.2,5.92,Z,Z+.043)
        for mid in np.linspace(left+.95,right-.95,max(1,round((right-left)/3.55))):
            if right-left<4.6: continue
            b('me_trim',mid-.71,mid+.71,7.24,7.86,Z,Z+.095)
            for off in (-.29,.29):
                b('me_iron',mid+off-.232,mid+off+.232,7.35,7.68,Z+.096,Z+.108)
                for y in (7.41,7.48,7.55,7.62): b('me_dark',mid+off-.231,mid+off+.231,y,y+.021,Z+.108,Z+.121)
            b('me_stone',mid-.67,mid+.67,7.20,7.28,Z,Z+.14)
        left=x+r
    b('me_trim',-W,W,8.36,8.61,Z-.49,Z+.20)
    b('me_wall',-W,W,8.64,9.81,Z-.58,Z-.08)
    b('me_trim',-W,W,9.81,9.94,Z-.61,Z+.025)
    for x,r in openings:
        half=r+.50; crown=10.79 if x==0 else 10.39; base=8.63; radius=r-.31; rr=radius+.25
        b('me_wall',x-half,x+half,8.40,crown,Z-.43,Z+.028)
        b('me_trim',x-half-.10,x+half+.10,crown-.22,crown,Z-.45,Z+.24)
        for s in (-1,1):
            b('me_stone',x+s*r-.24,x+s*r+.24,FLOOR,5.92,Z-.51,Z+.11,True)
            a.cylinder('me_wood',(tf((x+s*r,5.92,Z+.005))),.14,2.47,12)
            b('me_iron',x+s*r-.19,x+s*r+.19,8.22,8.43,Z-.14,Z+.16)
            b('me_trim',x+s*half-.10,x+s*half+.10,8.54,crown-.19,Z,Z+.070)
        for k in range(24):
            q,t=k*math.pi/24,(k+1)*math.pi/24
            def ap(th,s,v): return tf((x+s*math.cos(th),base+s*math.sin(th),Z+v))
            a.face('me_trim',[ap(q,radius,.048),ap(t,radius,.048),ap(t,rr,.048),ap(q,rr,.048)],normal=(0,0,sign))
            a.face('me_glass',[tf((x,base,Z+.052)),ap(q,radius,.052),ap(t,radius,.052)],normal=(0,0,sign))
            if k%2==0: a.beam('me_iron',tf((x,base,Z+.068)),ap(q,radius,.068),.032)
        b('me_iron',x-r,x+r,8.25,8.44,Z-.50,Z-.16)
        for off in (-r+.22,r-.22):
            b('me_iron',x+off-.045,x+off+.045,FLOOR,8.31,Z-.64,Z-.44)
        if x==0: skin(a,'me_name',x-1.32,x+1.32,crown-.21,crown-.02,Z+.241,tf)
        # Visible low treads; a shallow collision slope provides uninterrupted travel.
        reach=2.77 if sign==1 else 2.65
        lx,_,lz=tf((x,0.,Z+reach))
        foot=apron_height(lx,lz,5.231) if sign==-1 else south_y(x)+.015
        for i in range(3):
            b('me_entry',x-r+.02,x+r-.02,4.40,foot+(FLOOR-foot)*(2-i)/3,Z+i*reach/3,Z+(i+1)*reach/3)
        p=[(x-r+.03,FLOOR+.018,Z-.20),(x-r+.03,foot,Z+reach),(x+r-.03,foot,Z+reach),(x+r-.03,FLOOR+.018,Z-.20)]
        c.face('physics',[tf(q) for q in p],normal=(0,1,0))
        if sign==1:
            rail=x-.44
            a.beam('me_iron',tf((rail,FLOOR+.76,Z+.12)),tf((rail,foot+.76,Z+reach-.20)),.052)
            for yy,zz in [(FLOOR,Z+.12),(foot+.06,Z+reach-.20)]: a.beam('me_iron',tf((rail,yy,zz)),tf((rail,yy+.76,zz)),.050)
    if sign==1:
        x=26.41
        skin(a,'me_tile',x-1.10,x+1.10,7.15,8.50,Z+.055,tf)


def side_walls(a,c):
    def wall(x0,x1,z0,z1,y0=4.05,y1=8.65):
        box(a,'me_wall',x0,x1,y0,y1,z0,z1)
        box(c,'physics',x0,x1,y0,y1,z0,z1)
        if y0<5: box(a,'me_stone',x0-.04,x1+.04,y0,5.75,z0,z1)
    wall(-W,-W+.46,-Z,Z)
    m0,m1=7.1,13.5
    wall(W-.42,W,-Z,m0)
    wall(W-.42,W,m1,Z)
    wall(W-.42,W,m0,m1,8.16,8.65)
    box(a,'me_wall',W-.48,W-.18,8.55,9.69,-Z+.02,Z-.02)
    box(a,'me_wall',-W+.18,-W+.48,8.55,9.69,-Z+.02,Z-.02)
    # Tall oxidized-cladding portal seen from Bailén. Recess is open to its inner glass doors.
    for z0,z1 in ((m0-.33,m0+1.18),(m1-1.17,m1+.26)):
        box(a,'me_pat',W-.72,W+2.03,4.26,9.00,z0,z1)
        box(c,'physics',W-.72,W+2.03,4.26,9.00,z0,z1)
        for zz in np.arange(z0+.49,z1,.49): box(a,'me_iron',W+2.028,W+2.042,4.36,8.99,zz,zz+.014)
        for yy in (5.60,6.92,8.24): box(a,'me_iron',W+2.03,W+2.041,yy,yy+.017,z0,z1)
    box(a,'me_pat',W-.72,W+2.03,8.18,9.00,m0+1.15,m1-1.13)
    box(a,'me_woodlight',W-.68,W+1.94,8.10,8.16,m0+1.18,m1-1.17)
    for z in (9.08,11.36): a.disc('me_sconce',(W+1.25,8.095,z),.068,(0,-1,0),12)
    box(a,'me_entry',W-.68,W+2.28,4.17,4.64,m0+1.18,m1-1.17)
    c.face('physics',[(W-.69,4.65,m0+1.18),(W-.69,4.65,m1-1.17),(W+2.85,4.49,m1-1.17),(W+2.85,4.49,m0+1.18)],normal=(0,1,0))
    box(a,'me_glass',W-.67,W-.59,4.64,8.11,m0+1.18,m1-1.17)
    box(c,'physics',W-.66,W-.59,4.50,8.12,m0+1.18,m1-1.17)
    for z in np.linspace(m0+1.18,m1-1.17,6): box(a,'me_iron',W-.60,W-.52,4.64,8.12,z-.037,z+.037)
    box(a,'me_iron',W-.61,W-.52,7.28,7.41,m0+1.18,m1-1.17)
    # South-facing sign on the tall portal return, and archaeological frieze outside.
    skin(a,'me_logo',W+.06,W+1.95,6.83,7.57,m1+.267,lambda p:p)
    skin(a,'me_frieze',-17.55,-13.34,7.37,8.48,W+.034,lambda p:(p[2],p[1],-p[0]))
    for z in (-11.6,-8.6,-5.6,-2.6,.4,3.4):
        box(a,'me_trim',W,W+.12,7.45,7.83,z-.28,z+.28)
        box(a,'me_dark',W+.125,W+.135,7.54,7.74,z-.215,z+.215)
    for z in (-5.9,-4.85,-3.8):
        for x in (W+.45,W+1.13): a.beam('me_iron',(x,4.65,z),(x,5.32,z),.046)
        a.beam('me_iron',(W+.45,5.32,z),(W+1.13,5.32,z),.046)


def south_y(x):
    # The east end of Argenta drops towards Bailén.
    return float(np.interp(x,[-30,-23,0,12,23,31],[5.165,5.16,5.08,5.02,4.74,4.65]))


@lru_cache(maxsize=1)
def native_carriageway():
    """Read the exact native driving triangles where market paving could overlap."""
    raw=(CHUNK/'roads_mesh.bin').read_bytes()
    magic,version,groups=struct.unpack_from('<4sII',raw)
    assert (magic,version,groups)==(b'GTAR',3,4)
    metadata=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    at=12; footprints=[]; near=rect(-32.,-27.,33.,-18.)
    center=np.asarray(metadata['chunk_center_world_xz'])-ANCHOR
    for group in range(groups):
        nv,ni=struct.unpack_from('<II',raw,at); at+=8
        if group<2:
            xz=np.frombuffer(raw,'<f4',nv*3,at).reshape(-1,3)[:,[0,2]]+center
            xz=xz@np.array([[CO,SI],[-SI,CO]])
            idx=np.frombuffer(raw,'<i4',ni,at+nv*40).reshape(-1,3)
            for tri in xz[idx]:
                if np.all(tri.max(axis=0)>=(-32,-27)) and np.all(tri.min(axis=0)<=(33,-18)):
                    poly=Polygon(tri)
                    if poly.area>1e-7: footprints.append(poly.intersection(near))
        at+=nv*40+ni*4
    assert at==len(raw) and footprints
    return union_all(footprints).buffer(.035)


@lru_cache(maxsize=1)
def native_surface_tris():
    """Native carriageway and sidewalk triangles beside the market, local frame."""
    metadata=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    center=np.asarray(metadata['chunk_center_world_xz'])-ANCHOR
    rot=np.array([[CO,SI],[-SI,CO]]); tris=[]
    def collect(name,wanted,magic,version):
        raw=(CHUNK/name).read_bytes(); at=12
        mg,vr,groups=struct.unpack_from('<4sII',raw)
        assert (mg,vr)==(magic,version)
        for group in range(groups):
            nv,ni=struct.unpack_from('<II',raw,at); at+=8
            if group in wanted:
                pos=np.frombuffer(raw,'<f4',nv*3,at).reshape(-1,3).copy()
                idx=np.frombuffer(raw,'<i4',ni,at+nv*40).reshape(-1,3)
                pos[:,[0,2]]=(pos[:,[0,2]]+center)@rot
                t=pos[idx]
                keep=np.all(t[...,[0,2]].max(axis=1)>=(-34.,-29.),axis=1)&np.all(t[...,[0,2]].min(axis=1)<=(35.,-16.),axis=1)
                tris.append(t[keep])
            at+=nv*40+ni*4
        assert at==len(raw)
    collect('roads_mesh.bin',{0,1,2},b'GTAR',3)
    t=np.concatenate(tris); assert len(t)
    return t


def native_height(x,z):
    """Highest native road/sidewalk surface at a local point, or None."""
    t=native_surface_tris(); a,b,cv=t[:,0],t[:,1],t[:,2]
    v0=np.stack([cv[:,0]-a[:,0],cv[:,2]-a[:,2]],1)
    v1=np.stack([b[:,0]-a[:,0],b[:,2]-a[:,2]],1)
    v2=np.array([x,z])-np.stack([a[:,0],a[:,2]],1)
    den=v0[:,0]*v1[:,1]-v1[:,0]*v0[:,1]; ok=np.abs(den)>1e-12
    u=np.where(ok,(v2[:,0]*v1[:,1]-v1[:,0]*v2[:,1])/np.where(ok,den,1),-1.)
    v=np.where(ok,(v0[:,0]*v2[:,1]-v2[:,0]*v0[:,1])/np.where(ok,den,1),-1.)
    inside=ok&(u>=-.01)&(v>=-.01)&(u+v<=1.02)
    if not inside.any(): return None
    w=1-u-v
    return float((a[:,1]*w+b[:,1]*v+cv[:,1]*u)[inside].max())


def apron_height(x,z,original):
    from hernan_cortes import ground, ASPHALT
    d=min(1.,native_carriageway().distance(Point(x,z))/1.35)
    native=native_height(x,z)
    if native is None:
        native=ground(ANCHOR[0]+CO*x+SI*z,ANCHOR[1]-SI*x+CO*z)+ASPHALT
    base=native+.011
    return base+(original-base)*d


WEST_DOOR=rect(-24.66,-22.45,-21.46,-21.70)  # flush curb ramp at the west market door


def west_door_ramp(x,z):
    """Rises from the carriageway over the native curb face to the sidewalk edge."""
    from hernan_cortes import ground, ASPHALT
    t=min(1.,max(0.,(z+22.45)/.65))
    carr=ground(ANCHOR[0]+CO*x+SI*z,ANCHOR[1]-SI*x+CO*z)+ASPHALT+.011
    side=(native_height(x,-21.55) or 5.197)+.011
    return carr+(side-carr)*t


def public_paving(a,c):
    """Pedestrian granite, clipped against the native carriageway footprint."""
    road=native_carriageway()
    def emit(poly):
        uv=[(x*.42,z*.42) for x,y,z in poly]
        a.face('me_entry',poly,uv=uv,normal=(0,1,0))
        c.face('physics',poly,normal=(0,1,0))
    def band(x0,x1,z0,z1,y0,y1,back0,back1,clip=False):
        corners=[(x0,y0,z0),(x1,y1,z0),(x1,back1,z1),(x0,back0,z1)]
        if not clip: emit(corners); return
        def plane_at(x,z):
            t=(z-z0)/(z1-z0); f=(x-x0)/(x1-x0)
            return (y0+(back0-y0)*t)*(1-f)+(y1+(back1-y1)*t)*f
        region=rect(x0,z0,x1,z1).difference(road)
        if z0<=-21.70<=z1: region=region.union(WEST_DOOR)
        minx,minz,maxx,maxz=region.bounds; step=.3
        gz=minz
        while gz<maxz-1e-9:
            gx=minx
            while gx<maxx-1e-9:
                cell=rect(gx,gz,min(gx+step,maxx),min(gz+step,maxz)).intersection(region)
                if cell.area>1e-6:
                    for p in constrained_delaunay_triangles(cell).geoms:
                        pts=list(p.exterior.coords)[:3]
                        emit([(x,west_door_ramp(x,z) if WEST_DOOR.covers(Point(x,z)) else apron_height(x,z,plane_at(x,z)),z) for x,z in pts])
                gx+=step
            gz+=step
    band(-29.76,31.34,-25.2,-19.27,5.23,5.23,5.23,5.23,clip=True)
    band(-29.76,31.34,-26.07,-25.2,5.18,5.16,5.23,5.23,clip=True)
    for x0,x1 in zip([-29.8,-23,0,12,23],[ -23,0,12,23,31.34]):
        y0,y1=south_y(x0),south_y(x1)
        band(x0,x1,19.27,24.2,y0,y1,y0,y1)
        band(x0,x1,24.2,25.04,y0,y1,y0-.13,y1-.15)
    for z0,z1,y0,y1 in [(-19.30,-14.,5.22,5.06),(-14.,-3.,5.06,4.80),(-3.,6.9,4.80,4.57),(6.9,8.22,4.57,4.50),(8.22,12.34,4.50,4.51),(12.34,13.74,4.51,4.56),(13.74,19.34,4.56,4.65)]:
        inner_x=W+2.72 if z0==8.22 else W-.08
        t=(inner_x-(W-.08))/5.50
        band(inner_x,W+5.42,z0,z1,y0-.024*t,y0-.024,y1-.024*t,y1-.024)
    for i in range(18):
        x=-28+i*3.23; z=24.19; y=south_y(x)
        a.cylinder('me_iron',(x,y,z),.058,.69,10)


def roof(a):
    # Orthophoto: perimeter hip, four raised skylights, octagonal center, and two glazed side strips.
    def surface(p,m='me_roof',across=False):
        uv=[((q[0] if not across else q[2])*.10,(q[2] if not across else q[0])*.13) for q in p]
        a.face(m,p,uv=uv,normal=(0,1,0))
        underside='me_skylight_under' if m in ('me_glass','me_light') else 'me_wood'
        a.face(underside,p,normal=(0,-1,0))
    outer=(W-.16,Z-.14); inner=(24.4,16.2)
    for s in (-1,1):
        surface([(-outer[0],9.67,s*outer[1]),(outer[0],9.67,s*outer[1]),(inner[0],10.52,s*inner[1]),(-inner[0],10.52,s*inner[1])])
        surface([(s*outer[0],9.65,-outer[1]),(s*inner[0],10.52,-inner[1]),(s*inner[0],10.52,inner[1]),(s*outer[0],9.65,outer[1])],'me_glass',True)
        for z in np.arange(-18,19,1.05):
            a.beam('me_iron',(s*28.8,9.73,z),(s*24.6,10.49,z*.86),.042)
    xs=[-24.4,-20,-3.15,3.15,20,24.4]; zs=[-16.2,-12.7,-5.12,2.0,10.07,16.2]
    for i,(x0,x1) in enumerate(zip(xs,xs[1:])):
        for j,(z0,z1) in enumerate(zip(zs,zs[1:])):
            if i in (1,3) and j in (1,3):
                d=.85; yy=11.49
                for p in [((x0,10.52,z0),(x0+d,yy,z0+d),(x1-d,yy,z0+d),(x1,10.52,z0)),((x1,10.52,z0),(x1-d,yy,z0+d),(x1-d,yy,z1-d),(x1,10.52,z1)),((x1,10.52,z1),(x1-d,yy,z1-d),(x0+d,yy,z1-d),(x0,10.52,z1)),((x0,10.52,z1),(x0+d,yy,z1-d),(x0+d,yy,z0+d),(x0,10.52,z0))]: surface(p,'me_glass')
                for axis in (0,1):
                    loc=[x0+d,x1-d] if axis==0 else [z0+d,z1-d]
                    for u in loc:
                        p,q=((u,yy,z0+d),(u,yy,z1-d)) if axis==0 else ((x0+d,yy,u),(x1-d,yy,u))
                        a.beam('me_iron',p,q,.068)
                for x in np.arange(x0+d+.9,x1-d,1.18):
                    a.beam('me_roof',(x,yy,z0+d),(x,yy,z1-d),.045)
                surface([(x0+d,yy-.02,z0+d),(x1-d,yy-.02,z0+d),(x1-d,yy-.02,z1-d),(x0+d,yy-.02,z1-d)],'me_light')
            else: surface([(x0,10.52,z0),(x1,10.52,z0),(x1,10.52,z1),(x0,10.52,z1)])
    a.lathe('me_roof',(0,10.52,-1.04),3.04,1.86,[(0,1),(.33,1),(1,.04)],8)
    a.cylinder('me_iron',(0,12.34,-1.04),.16,.21,8)
    # Narrow continuous rooflights over the aisle ends, split by the entry bays.
    for sg in (-1,1):
        z0,z1=sorted((sg*16.56,sg*19.04))
        for x0,x1 in ((-20.9,-2.28),(2.25,20.86)):
            h=10.49
            surface([(x0,h,z0),(x1,h,z0),(x1,h,z1),(x0,h,z1)],'me_glass')
            box(a,'me_roof',x0,x1,h-.12,h+.012,z0-.08,z0+.08)
            box(a,'me_roof',x0,x1,h-.12,h+.012,z1-.08,z1+.08)
            for x in np.arange(x0+.12,x1,1.68):
                a.beam('me_iron',(x,h+.04,z0),(x,h+.04,z1),.048)
    for z in (-15.1,-6.9,1.34,9.54,16.9):
        nodes=[(-26,9.36,z),(-19.4,9.62,z),(0,10.29,z),(19.4,9.62,z),(26,9.36,z)]
        for p,q in zip(nodes,nodes[1:]): a.beam('me_woodlight',p,q,.19,.24)
        a.beam('me_wood',(-26,9.06,z),(26,9.06,z),.20,.24)
        for x in (-20,-11,0,11,20):
            a.beam('me_woodlight',(x-3.87,9.06,z),(x,9.62+(.40 if x==0 else .15),z),.12)


def interior(a,c):
    box(a,'me_floor',-W+.09,W-.1,FLOOR-.18,FLOOR,-Z-.13,Z+.13)
    box(c,'physics',-W+.11,W-.11,FLOOR-.16,FLOOR,-Z-.10,Z+.10)
    for x0,x1 in [(-20.34,-3.42),(3.42,20.27)]:
        for z0,z1 in [(-10.34,-4.10),(3.94,10.46)]:
            box(a,'me_red',x0,x1,FLOOR,7.85,z0,z1)
            box(c,'physics',x0,x1,FLOOR,7.88,z0,z1)
            for z,sgn in ((z0,-1),(z1,1)):
                for x in np.linspace(x0+1.24,x1-1.24,4):
                    box(a,'me_dark',x-1.03,x+1.03,6.38,7.51,z+min(0,sgn*.03),z+max(.012,sgn*.03))
                    box(a,'me_woodlight',x-1.18,x+1.18,6.30,6.46,z-.19,z+.19)
                    box(a,'me_gold',x-.59,x+.59,7.62,7.70,z-.034,z+.034)
            for x in (x0,x1):
                for z in (z0,z1):
                    box(a,'me_wood',x-.13,x+.13,FLOOR,9.09,z-.13,z+.13)
                    box(a,'me_stone',x-.18,x+.18,FLOOR,FLOOR+.38,z-.18,z+.18)
    for x,z,sgn in [(-14.7,-11.35,1),(-8.3,-11.31,1),(11.2,-11.31,1),(15.1,-11.25,1),(-10.8,11.41,-1),(10.7,11.36,-1)]:
        a.lathe('me_wood',(x,FLOOR,z),.36,.96,[(0,.87),(.18,.93),(.5,1),(.82,.95),(1,.87)],12)
        a.cylinder('me_woodlight',(x,FLOOR+.96,z),.38,.047,12)
        for h in (.19,.73): a.cylinder('me_iron',(x,FLOOR+h,z),.343,.052,12)
        for dx in (-.58,.58):
            st=(x+dx,FLOOR,z+sgn*.13); a.cylinder('me_iron',st,.033,.56,8)
            a.cylinder('me_woodlight',(st[0],FLOOR+.56,st[2]),.16,.047,12)
    for z in (-14,-9,-4,1,6,11,16):
        for x in (-22.12,-2.16,2.16,22.12):
            a.beam('me_iron',(x,9.12,z),(x,8.64,z),.035)
            a.cylinder('me_sconce',(x,8.60,z),.105,.09,10)


def build():
    a,c=Mesh(),Mesh()
    facade(a,c,-1); facade(a,c,1)
    side_walls(a,c); public_paving(a,c); roof(a); interior(a,c)
    for mesh in (a,c):
        for buf in mesh.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(buf):
                buf[i]=(CO*x+SI*z,y,-SI*x+CO*z,CO*nx+SI*nz,ny,-SI*nx+CO*nz,u,v)
    return a,c


def trim_native():
    data=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    b=next(b for b in data['buildings'] if b['ref_catastro']==REF)
    outline=union_all([Polygon(p['outer_ring_local']).buffer(0) for p in b['parts']]).buffer(.06)
    path=CHUNK/'buildings_mesh.bin'; raw=path.read_bytes()
    magic,version,n=struct.unpack_from('<4sII',raw)
    if (magic,version)!=(b'GTAB',2): raise ValueError('Unexpected base mesh schema')
    offset=12; result=bytearray(raw[:12]); removed=0
    for _ in range(n):
        nv,ni=struct.unpack_from('<II',raw,offset); offset+=8
        vs=np.frombuffer(raw,'<f4',nv*3,offset).reshape(-1,3)
        attrs=raw[offset:offset+24*nv]; offset+=24*nv
        tris=np.frombuffer(raw,'<i4',ni,offset).reshape(-1,3); offset+=ni*4
        mask=intersects_xy(outline,vs[:,0],vs[:,2])[tris].all(axis=1); removed+=int(mask.sum())
        keep=tris[~mask]; result+=struct.pack('<II',nv,keep.size)+attrs+keep.tobytes()
    if offset!=len(raw) or not 24<=removed<=3000: raise ValueError(f'Parcel not in original condition: {removed} triangles selected')
    path.write_bytes(result); print(f'Trimmed {removed} native Mercado del Este triangles')


def register():
    def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    zone=ROOT/'assets/mapa/zonas/centro/mercado_este'; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',{'id':'centro/mercado_este','nombre':'Mercado del Este y acceso al MUPAC','version':1,'activa':True})
    save(zone/'objetos.json',{'items':[{'id':'mercado_este','asset_id':'mercado_este','pos_xz':ANCHOR,'snap_to_ground':False,'is_building':True,'collision_asset_id':'mercado_este_colision','collision_layer':4}]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if 'centro/mercado_este' not in d['zonas']: d['zonas'].append('centro/mercado_este'); save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(p.read_text())
    for name in ('mercado_este','mercado_este_colision'): d['recursos']['modelos'][name]=f'assets/biblioteca/local/centro/mercado_este/modelos/{name}.glb'
    p.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n')
    for file,suffix in [('world/WorldChunk.gd',': true'),('assets/AutoFacadeSystem.gd','')]:
        p=ROOT/'game/scripts'/file; s=p.read_text()
        if REF not in s:
            needle='\t"5127301VP3152E"'+suffix+','
            assert s.count(needle)==1
            p.write_text(s.replace(needle,needle+f'\n\t"{REF}"{suffix},'))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--trim-native',action='store_true');args=p.parse_args()
    a,c=build(); ASSETS.mkdir(parents=True,exist_ok=True)
    glb(ASSETS/'mercado_este.glb',a,textures(),'Mercado del Este, Santander')
    glb(ASSETS/'mercado_este_colision.glb',c,{},'Mercado del Este, colisión')
    if args.trim_native: trim_native()
    register()
