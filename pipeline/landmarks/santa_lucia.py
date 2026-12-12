"""Procedural exterior of Santa Lucía. See docs/SANTA_LUCIA.md for survey and checks."""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon

from mortera_iglesia import Mesh as SharedMesh, MATS, glb

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_29_12'
ASSETS = ROOT / 'assets/biblioteca/local/centro/santa_lucia/modelos'
REF = '5228001VP3152G'
ANCHOR = np.array([-87.680, -117.292])
ROT = np.array([[.99353, .11355], [-.11355, .99353]])
FLOOR = 7.45
MATS.update({
    's_lapia': ('ffffff', .93, 0., 'lucia_ashlar'),
    's_stone': ('d4cbbb', .92, 0., None),
    's_band': ('b8ae99', .9, 0., None),
    's_step': ('afaa9e', .92, 0., None),
    's_tile': ('ffffff', .94, 0., 'lucia_tile'),
    's_glass': ('40515c', .63, .06, None),
    's_grille': ('171d1c', .83, .15, None),
    's_door': ('33382c', .89, 0., None),
    's_gilt': ('826c43', .81, .12, None),
    's_lamp': ('d6cbb1', .68, 0., None),
    's_zinc': ('737778', .83, .15, None),
})


class Mesh(SharedMesh):
    """Visual church masses with outward-facing walls (glTF CCW).

    Collision meshes keep the original winding: the gameplay tests were
    surveyed against it and Godot treats concave faces as one-sided.
"""

    def box(self, material, center, size, dy=0.):
        x, y, z = center
        a, b, c = np.asarray(size)/2.
        co, si = math.cos(dy), math.sin(dy)
        q = [(x+co*u*a+si*w*c, y+v*b, z-si*u*a+co*w*c)
             for u,v,w in ((-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1),
                           (-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1))]
        for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
            quad = [q[j] for j in f]
            # Direction from box center to face center supplies the outside normal.
            self.face(material, quad, normal=np.mean(quad, axis=0)-center)


def prism(mesh, mat, x0, x1, y0, y1, z0, z1):
    mesh.box(mat, ((x0+x1)/2, (y0+y1)/2, (z0+z1)/2), (x1-x0, y1-y0, z1-z0))


def arch(mesh, mat, x, spring, radius, z, depth, width, top=None, orient=lambda p:p):
    """True masonry soffit and a separate shaped surround, never a filled plane across the aperture."""
    for i in range(20):
        a,b = (i*math.pi/20, (i+1)*math.pi/20)
        def point(t, r, zz):
            return (x+r*math.cos(t), spring+r*math.sin(t), zz)
        for k in range(4):
            A,B = point(a,radius,z),point(b,radius,z)
            C,D = point(a,radius+width,z),point(b,radius+width,z)
            A2,B2,C2,D2 = [(u,v,w-depth) for u,v,w in (A,B,C,D)]
            fs = ((A,B,D,C),(B2,A2,C2,D2),(A2,B2,B,A),(C,D,D2,C2))
            mesh.face(mat,[orient(p) for p in fs[k]])
        if top is not None:
            A,B = point(a,radius+width,z-.04),point(b,radius+width,z-.04)
            q = [(A[0],top,A[2]),(B[0],top,B[2]),B,A]
            mesh.face('s_lapia',[orient(p) for p in q])
            mesh.face('s_lapia',[orient((u,v,w-depth+.08)) for u,v,w in q[::-1]])


def inset(mesh, x, bottom, spring, r, z, turn=lambda p:p, door=False, louvers=False):
    # Dark panel and recessed ring sit against the building wall, not across a portico opening.
    C=(x,spring,z)
    material = 's_door' if door else ('s_grille' if louvers else 's_glass')
    mesh.face(material,[turn(p) for p in [(x-r,bottom,z),(x+r,bottom,z),(x+r,spring,z),(x-r,spring,z)]])
    for i in range(18):
        a,b=i*math.pi/18,(i+1)*math.pi/18
        mesh.face(material,[turn(p) for p in [C,(x+r*math.cos(a),spring+r*math.sin(a),z),(x+r*math.cos(b),spring+r*math.sin(b),z)]])
    arch(mesh,'s_stone',x,spring,r,z+.115,.125,.17,orient=turn)
    for side in (-1,1):
        mesh.beam('s_stone',turn((x+side*(r+.075),bottom,z+.06)),turn((x+side*(r+.075),spring,z+.06)),.18,.14)
    if louvers:
        for y in np.arange(bottom+.19,spring+r-.10,.26):
            l=r-.016 if y<=spring else math.sqrt(max(0,r*r-(y-spring)**2))-.03
            if l>.06: mesh.beam('s_zinc',turn((x-l,y,z+.038)),turn((x+l,y,z+.038)),.055)
    if door:
        for side in (-1,1):
            for y in np.arange(bottom+.48,spring-.15,.78):
                x0=x+side*r*.48
                p=[(x0-.23,y-.26,z+.025),(x0+.23,y-.26,z+.025),(x0+.23,y+.26,z+.025),(x0-.23,y+.26,z+.025)]
                for a,b in zip(p,p[1:]+p[:1]): mesh.beam('s_gilt',turn(a),turn(b),.022)
        mesh.beam('s_gilt',turn((x,bottom+.10,z+.022)),turn((x,spring-.07,z+.022)),.032)
    elif not louvers:
        for dx in (-.40,0,.40):
            if abs(dx)>=r: continue
            t=spring+math.sqrt(r*r-dx*dx)-.08
            mesh.beam('s_grille',turn((x+dx,bottom+.04,z+.027)),turn((x+dx,t,z+.027)),.034)


def hip(mesh, x0,x1,z0,z1,eave,ridge,inset_ends):
    cx=(x0+x1)/2
    a,b,c,d=(x0,eave,z0),(x1,eave,z0),(x1,eave,z1),(x0,eave,z1)
    u,v=(cx,ridge,z0+inset_ends),(cx,ridge,z1-inset_ends)
    for face in ((a,b,u),(b,c,v,u),(c,d,v),(d,a,u,v)):
        outward=np.cross(np.subtract(face[1],face[0]),np.subtract(face[2],face[0]))
        mesh.face('s_tile',face if outward[1]>0 else face[::-1])
    mesh.beam('s_tile',u,v,.18)


def shade_maps():
    rng=np.random.default_rng(1905); n=256
    speckle=rng.normal(0,2.5,(n,n,1))
    ash=np.clip(np.array([197,184,159])+speckle,0,255).astype('uint8')
    im=Image.fromarray(ash); d=ImageDraw.Draw(im)
    for y in range(0,n,32):
        for x in range(-64+(y//32%2)*32,n,64):
            v=int(rng.integers(-10,11))
            d.rectangle((x+1,y+1,x+63,y+31),fill=(197+v,184+v,159+v))
        d.line((0,y,255,y),fill=(159,147,126),width=1)
    im=Image.blend(im,Image.fromarray(ash),.20).filter(ImageFilter.GaussianBlur(.38))
    tm=Image.new('RGB',(128,128),(149,93,67)); d=ImageDraw.Draw(tm)
    for x in range(0,128,8):
        for y in range(-16*(x//8%2),128,32):
            v=int(rng.integers(-10,10)); d.rectangle((x+1,y+1,x+7,y+31),fill=(158+v,101+v,71+v))
    return {'lucia_ashlar':im,'lucia_tile':tm.filter(ImageFilter.GaussianBlur(.5))}


def build():
    a,c=Mesh(),SharedMesh(); fy=FLOOR
    # Main volume, high nave and west annex, all distinct from the open south portico.
    bounds=[(-10.72,10.72,4.7,17.55,-41.2,-4.81),(-8.45,8.45,17.51,21.05,-37.8,-5.04),(-18.72,-10.71,5.2,14.3,-36.7,-25.68)]
    for b in bounds:
        prism(a,'s_lapia',*b); prism(c,'physics',*b)
    prism(a,'s_stone',-11.04,11.04,5.68,7.45,-4.82,0.006)
    prism(a,'s_band',-10.86,10.86,7.05,7.43,-41.30,-4.70)
    prism(a,'s_stone',-10.95,10.95,16.87,17.55,-41.43,-4.64)
    prism(a,'s_stone',-8.56,8.56,20.77,21.09,-37.93,-4.92)
    hip(a,-10.94,10.94,-41.45,-4.74,17.57,19.1,5.8)
    hip(a,-8.63,8.63,-38.02,-4.82,21.1,24.2,4.9)
    hip(a,-19.0,-10.69,-36.95,-25.42,14.35,16.4,3.6)
    # Northern apse, visible on the aerial and north street.
    ring=[(5.7*math.cos(i*math.pi/18),-40.85-3.20*math.sin(i*math.pi/18)) for i in range(19)]
    for (x,z),(u,v) in zip(ring,ring[1:]):
        a.face('s_lapia',[(u,5.1,v),(u,16.25,v),(x,16.25,z),(x,5.1,z)])
        a.face('s_tile',[(x,16.25,z),(0,18.4,-40.65),(u,16.25,v)],normal=(0,1,0))
        c.face('physics',[(u,5.1,v),(u,16.25,v),(x,16.25,z),(x,5.1,z)])
    for x in (-6.8, 6.8):
        inset(a,0,11.8,14.2,.71,41.209,lambda p,x=x:(x-p[0],p[1],-p[2]))
    for side in (-1,1):
        lo=9.7 if side==1 else 10.0
        for z in (-9.0,-15.1,-21.2,-27.2,-33.2):
            turn=(lambda p,z=z:(p[2],p[1],z-p[0])) if side==1 else (lambda p,z=z:(-p[2],p[1],z+p[0]))
            inset(a,0,lo,lo+2.30,.65,10.728,turn)
            inset(a,0,17.72,19.15,.56,8.459,turn)
        for z in (-6.2,-12.05,-18.2,-24.3,-30.3,-36.4,-40.85):
            prism(a,'s_stone',10.71 if side==1 else -10.91,10.91 if side==1 else -10.71,8.0,16.9,z-.24,z+.24)
    # The survey identifies five front arches, four columns and solid end piers.
    centers=(-8.54,-4.27,0,4.27,8.54); spring=12.64; width=.23; radius=2.015
    for x in centers:
        arch(a,'s_stone',x,spring,radius,.036,.77,width,top=15.51)
        arch(a,'s_band',x,spring,radius+.22,.075,.11,.09)
    for x in (-6.405,-2.135,2.135,6.405):
        prism(a,'s_stone',x-.44,x+.44,fy,fy+.18,-.84,-.02)
        a.lathe('s_stone',(x,fy+.12,-.43),.38,spring-fy-.13,
                [(0,1.06),(.03,1.10),(.065,.99),(.095,.77),(.84,.67),(.90,.73),(.95,.92),(1,1.04)],20)
        prism(a,'s_stone',x-.47,x+.47,spring-.34,spring-.10,-.83,.01)
        for side in (-1,1):
            X=x+.33*side; Y=spring-.18
            a.disc('s_band',(X,Y,.035),.15,(0,0,1),16)
            a.disc('s_stone',(X,Y,.055),.092,(0,0,1),14)
            a.disc('s_band',(X,Y,.072),.035,(0,0,1),10)
        c.cylinder('physics',(x,fy,-.43),.33,spring-fy,12)
    for side in (-1,1):
        x0,x1=(10.46,10.91) if side==1 else (-10.91,-10.46)
        prism(a,'s_lapia',x0,x1,fy,15.51,-.88,.07)
        prism(c,'physics',x0,x1,fy,15.51,-.88,.07)
        prism(a,'s_step',10.89 if side==1 else -11.3,11.3 if side==1 else -10.89,5.6,7.13,-4.75,.04)
        turn=(lambda p:(p[2],p[1],-2.70-p[0])) if side==1 else (lambda p:(-p[2],p[1],-2.70+p[0]))
        arch(a,'s_stone',0,spring,1.78,10.91,.64,.22,top=15.51,orient=turn)
        prism(a,'s_lapia',x0,x1,fy,spring+.04,-4.85,-4.37)
        prism(c,'physics',x0,x1,fy,spring+.04,-4.85,-4.37)
    for i,(y0,y1,spread) in enumerate(((15.44,15.74,.12),(15.74,16.04,.19),(16.04,16.21,.28))):
        prism(a,'s_lapia' if i==0 else 's_stone',-10.9-spread,10.9+spread,y0,y1,-4.99,spread)
    # A shallow, tiled canopy with a real open space underneath.
    a.face('s_tile',[(-11.24,16.24,.32),(11.24,16.24,.32),(11.24,17.34,-5.06),(-11.24,17.34,-5.06)])
    prism(a,'s_door',-10.55,10.55,15.46,15.50,-4.79,-.77)
    for x in (-4.28,0.,4.28):
        inset(a,x,fy+.017,11.00,.99,-4.801,door=True)
        a.beam('s_grille',(x,15.4,-1.0),(x,11.32,-1.0),.039)
        a.lathe('s_grille',(x,10.68,-1.),.24,.65,[(0,.3),(.1,.5),(.68,1.),(.89,.65),(1.,.24)],6)
        a.lathe('s_lamp',(x,10.76,-1.),.207,.43,[(0,.46),(1.,1.)],6)
    for x in (-6.4,-2.13,2.13,6.4):
        a.disc('s_band',(x,14.74,.09),.22,(0,0,1),18)
        a.disc('s_stone',(x,14.74,.10),.14,(0,0,1),18)
    # The shallow front pediment brackets the tower over the porch roof.
    front=-5.00
    for side in (-1,1):
        x0,x1=side*8.54,side*2.29
        a.face('s_lapia',[(x0,17.52,front),(x1,17.52,front),(x1,21.58,front),(x0,19.17,front)],normal=(0,0,1))
        a.beam('s_stone',(x0,19.17,front+.035),(x1,21.58,front+.035),.27,.34)
        a.beam('s_stone',(x0,17.82,front+.035),(x1,17.82,front+.035),.18,.27)
        a.beam('s_stone',(x0,17.70,front),(x0,19.19,front),.24,.37)
    # Clock and louvered bell tower with domed zinc crown; relief detail is simplified.
    tx,tz=0.,-8.03
    for y0,y1,r in ((17.24,24.1,2.30),(24.1,24.43,2.66),(24.43,30.15,2.13),(30.15,30.43,2.42)):
        prism(a,'s_lapia',-r,r,y0,y1,tz-r,tz+r)
    for side in range(4):
        ang=side*math.pi/2; co,si=math.cos(ang),math.sin(ang)
        t=lambda p:(p[0]*co+p[2]*si,p[1],tz-p[0]*si+p[2]*co)
        inset(a,0,24.69,28.53,1.065,2.138,t,louvers=True)
        if side!=2:
            a.disc('s_stone',t((0,22.51,2.40)),1.02,(si,0,co),24)
            a.disc('s_zinc',t((0,22.51,2.418)),.82,(si,0,co),24)
            a.disc('s_stone',t((0,22.51,2.427)),.76,(si,0,co),24)
            for i in range(12):
                ang2=i*math.pi/6
                a.beam('s_grille',t((.59*math.cos(ang2),22.51+.59*math.sin(ang2),2.451)),t((.69*math.cos(ang2),22.51+.69*math.sin(ang2),2.451)),.037)
            for x,y in ((-.22,22.89),(.40,22.68)): a.beam('s_grille',t((0,22.51,2.45)),t((x,y,2.45)),.049)
    for x in (-1.96,1.96):
        for z in (tz-1.96,tz+1.96):
            prism(a,'s_stone',x-.30,x+.30,24.36,30.48,z-.30,z+.30)
    a.lathe('s_zinc',(0,30.41,tz),2.54,2.76,[(0,1.),(.29,.87),(.58,.63),(.79,.40),(.92,.23),(1,.05)],8)
    a.beam('s_grille',(0,33.11,tz),(0,34.48,tz),.07)
    a.beam('s_grille',(-.41,34.02,tz),(.41,34.02,tz),.07)
    # Apron remains above native mesh; the visual tread nosings meet a continuous physics ramp.
    prism(c,'physics',-11.01,11.01,6.74,fy,-4.80,0.)
    bottom=6.24; n=7; depth=3.54; half=11.03
    for i in range(n):
        z0,z1=i*depth/n,(i+1)*depth/n
        y=fy-(i+1)*(fy-bottom)/n
        a.face('s_step',[(-half,y,z0),(half,y,z0),(half,y,z1),(-half,y,z1)],normal=(0,1,0))
        a.face('s_band',[(-half,y,z0),(-half,y+(fy-bottom)/n,z0),(half,y+(fy-bottom)/n,z0),(half,y,z0)],normal=(0,0,1))
        for x,nx in ((-half,-1),(half,1)):
            a.face('s_lapia',[(x,y,z0),(x,y,z1),(x,5.88,z1),(x,5.88,z0)],normal=(nx,0,0))
    c.face('physics',[(-half,fy-.012,0),(half,fy-.012,0),(half,bottom-.012,depth),(-half,bottom-.012,depth)],normal=(0,1,(fy-bottom)/depth))
    # Smooth apron transitions to the existing tilted street-side walk, not the carriageway.
    nodes=[(-11.03,6.205),(-9.,6.205),(-5.,6.201),(0.,6.181),(5.,6.16),(9.,6.141),(11.03,6.137)]
    for (x,y),(xx,yy) in zip(nodes,nodes[1:]):
        q=[(x,bottom,depth),(xx,bottom,depth),(xx,yy+.014,4.08),(x,y+.014,4.08)]
        a.face('s_step',q,normal=(0,1,0)); c.face('physics',[(u,v-.012,w) for u,v,w in q],normal=(0,1,0))
    return a,c


def trim_native():
    base=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    b=next(b for b in base['buildings'] if b['ref_catastro']==REF)
    outline=union_all([Polygon(p['outer_ring_local']) for p in b['parts']]).buffer(.018)
    file=CHUNK/'buildings_mesh.bin'; raw=file.read_bytes()
    magic,ver,count=struct.unpack_from('<4sII',raw)
    assert (magic,ver,count)==(b'GTAB',2,12)
    cursor=12; out=bytearray(raw[:cursor]); n=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',raw,cursor); cursor+=8
        v=np.frombuffer(raw,'<f4',nv*3,cursor).reshape(-1,3)
        vertices=raw[cursor:cursor+24*nv]; cursor+=24*nv
        indices=np.frombuffer(raw,'<i4',ni,cursor).reshape(-1,3); cursor+=4*ni
        remove=intersects_xy(outline,v[:,0],v[:,2])[indices].all(axis=1)
        keep=indices[~remove]; n+=int(remove.sum()); out+=struct.pack('<II',nv,keep.size)+vertices+keep.tobytes()
    if cursor!=len(raw) or not 20<=n<=300:
        raise ValueError(f'Expected untrimmed Santa Lucía parcel, found {n} triangles; no mesh written')
    print(f'Trimmed {n} original Santa Lucía parcel triangles')
    file.write_bytes(out)


def main():
    p=argparse.ArgumentParser();p.add_argument('--trim-native',action='store_true');args=p.parse_args()
    if args.trim_native: trim_native()
    models=build(); ASSETS.mkdir(parents=True,exist_ok=True)
    for m,suffix in zip(models,('', '_colision')):
        for vertices in m.b.values():
            for i, (x,y,z,nx,ny,nz,u,v) in enumerate(vertices):
                X,Z=ROT@np.array([x,z]); NX,NZ=ROT@np.array([nx,nz]); vertices[i]=(X,y,Z,NX,ny,NZ,u,v)
        glb(ASSETS / f'santa_lucia{suffix}.glb',m,shade_maps(),'Santa Lucía, centro de Santander')


if __name__=='__main__': main()
