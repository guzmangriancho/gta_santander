"""Armillary sphere and planting within the native Cuatro Caminos island."""
from __future__ import annotations
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw
from shapely import STRtree, get_coordinates, union_all
from shapely.geometry import Polygon
from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import Mesh, MATS, glb
from alameda import lobe, tapered

CHUNK='c_25_11'
ZONE='centro/cuatro_caminos'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN=np.array([-2039.6,373.8])
MATS.update({
    'cc_iron':('ffffff',.68,.38,'cc_patina'), 'cc_edge':('92776a',.61,.42,None),
    'cc_dark':('56433b',.72,.28,None), 'cc_gold':('bb9c5c',.56,.33,None),
    'cc_globe':('b5956c',.71,.18,'cc_patina'), 'cc_stone':('827b66',.96,.0,'cc_grain'),
    'cc_hedge_a':('82964e',.96,0,'cc_grain'), 'cc_hedge_b':('617c36',.97,0,'cc_grain'),
    'cc_hedge_c':('9ca64e',.97,0,'cc_grain'), 'cc_mulch':('646347',.98,0,'cc_grain'),
    'cc_pink':('d44a60',.87,0,None), 'cc_rose':('b9334b',.91,0,None),
    'cc_pale':('f3c8bb',.91,0,None),
})

def native(source):
    """GTAR and GTAP triangles, retaining each local height plane."""
    x0, z0 = center(source.name)
    rows = []
    for name, groups, header in [('roads', 4, (b'GTAR',3,4)), ('pedestrian',1,(b'GTAP',2,1))]:
        raw = (source/f'{name}_mesh.bin').read_bytes()
        assert struct.unpack_from('<4sII',raw) == header
        off = 12
        for g in range(groups):
            n,k = struct.unpack_from('<II',raw,off)
            off += 8
            v = np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3) + (x0,0,z0)
            tris = np.frombuffer(raw,'<i4',k,off+40*n).reshape(-1,3)
            off += 40*n+4*k
            for t in v[tris]:
                if t[:,0].max() < -2130 or t[:,0].min() > -1950 or t[:,2].max() < 280 or t[:,2].min() > 435:
                    continue
                p = Polygon(t[:,[0,2]])
                if p.area > 1e-7:
                    rows.append((p,g if name=='roads' else 4,np.linalg.solve(np.c_[t[:,[0,2]],np.ones(3)],t[:,1])))
        assert off == len(raw)
    return rows


def textures():
    rnd=np.random.default_rng(3494);x,y=np.meshgrid(np.arange(256),np.arange(256));
    shade=np.clip(142+18*np.sin(x/21.+1.45*np.sin(y/62))+12*np.cos(y/18+x/62)+rnd.normal(0,7.5,(256,256)),81,207)
    iron=Image.fromarray(np.stack([shade*.99,shade*.75,shade*.64],2).astype('uint8'));d=ImageDraw.Draw(iron)
    rng=random.Random(84351)
    for _ in range(450):
        i,j=rng.randrange(256),rng.randrange(256); c=rng.randint(92,151)
        d.line([(i,j),(i+rng.randrange(2,13),j+rng.randrange(0,2))],fill=(c,int(c*.78),int(c*.68)))
    grain=np.clip(rnd.normal(211,23,(128,128)),100,255).astype('uint8');return {'cc_patina':iron,'cc_grain':Image.fromarray(grain).convert('RGB')}


def armillary(m,c):
    # Bounding diameter ~5.5 m from the orthophoto; elevation and tilt matched by sight.
    cy=3.62; R=2.71; ctr=np.array([0,cy,0]);axis=np.array([-.385,.779,.49]);axis/=np.linalg.norm(axis)
    forward=np.cross([0.,0.,1.],axis);forward/=np.linalg.norm(forward);side=np.cross(axis,forward)
    def ring(u,v,r,w,depth,mat='cc_iron',n=96,origin=ctr):
        nrm=np.cross(u,v);out=[]
        for i in range(n+1):
            a=i*math.tau/n;rad=u*math.cos(a)+v*math.sin(a)
            out.append([origin+rad*(r+rr)+nrm*h for rr,h in ((0,-w/2),(0,w/2),(-depth,w/2),(-depth,-w/2))])
        for i,(a,b) in enumerate(zip(out,out[1:])):
            for j in range(4):
                k=(j+1)%4;pts=[a[j],b[j],b[k],a[k]];norm=np.mean(pts,axis=0)-origin
                if j in (1,3):norm=nrm*(1 if j==1 else -1)
                elif j==2:norm=-norm
                m.face(mat if j in (0,2) else 'cc_edge',pts,uv=[(i/n*8,0),((i+1)/n*8,0),((i+1)/n*8,1),(i/n*8,1)],normal=norm)
    ring(forward,side,R,.68,.099)
    for h in [-.315,.315]:ring(forward,side,R+.023,.031,.04,'cc_edge',origin=ctr+axis*h)
    for ang in (-.57,.50,1.57):
        u=forward*math.cos(ang)+side*math.sin(ang)
        ring(u,axis,R-.085,.156,.084,n=84)
    for tilt in (-.63,.61):
        u=forward; v=side*math.cos(tilt)+axis*math.sin(tilt)
        ring(u,v,R-.21,.125,.071,n=84)
    for s in (-1,1):
        arm=ctr+axis*s*2.32; ring(forward,side,.49,.115,.095,n=42,origin=arm)
        for a in np.arange(0,math.tau,math.tau/4):
            off=(forward*math.cos(a)+side*math.sin(a))*.43
            tapered(m,'cc_edge',[arm+off,arm+axis*.20*s+off*.57,arm+axis*.30*s],[.043,.036,.025],7)
    tapered(m,'cc_dark',[ctr-axis*2.59,ctr+axis*2.59],[.056,.056],9)
    lobe(m,ctr,(.55,.55,.55),random.Random(5295),'cc_globe',sides=24,bands=14)
    # Original line-drawn zodiac engravings, in the order of the zodiac. Not traced from artwork.
    glyphs=[
      [[(-.43,.18),(-.35,.48),(-.06,.39),(0,-.47),(.06,.39),(.35,.48),(.43,.18)]],
      [[(-.35,.48),(-.23,.21),(0,.10),(.23,.21),(.35,.48)],[(-.24,-.05),(0,.14),(.25,-.05),(.23,-.31),(0,-.44),(-.21,-.33),(-.24,-.05)]],
      [[(-.42,.39),(0,.32),(.42,.39)],[(-.42,-.40),(0,-.30),(.42,-.40)],[(-.22,.33),(-.22,-.30)],[(.22,.33),(.22,-.30)]],
      [[(-.44,.23),(-.14,.45),(.21,.35),(.30,.12),(.10,.04),(-.04,.16),(-.08,.29)],[(.44,-.23),(.14,-.45),(-.21,-.35),(-.30,-.12),(-.10,-.04),(.04,-.16),(.08,-.29)]],
      [[(-.24,.09),(-.44,-.08),(-.39,-.30),(-.18,-.34),(-.05,-.17),(-.13,.04),(-.01,.36),(.17,.40),(.33,.25),(.25,-.04),(.14,-.25),(.27,-.43),(.45,-.33)]],
      [[(-.45,-.28),(-.45,.32),(-.31,.43),(-.18,.31),(-.18,-.22),(-.18,.33),(-.04,.42),(.09,.30),(.09,-.28),(.09,.24),(.25,.33),(.39,.23),(.40,-.04),(.09,-.40),(.36,-.43)]],
      [[(-.42,-.14),(-.15,-.14),(-.24,.04),(-.16,.27),(0,.35),(.17,.27),(.24,.04),(.15,-.14),(.42,-.14)],[(-.43,-.37),(.43,-.37)]],
      [[(-.45,-.28),(-.45,.32),(-.31,.44),(-.18,.31),(-.18,-.22),(-.18,.33),(-.04,.42),(.09,.30),(.09,-.28),(.09,.29),(.25,.34),(.34,.19),(.30,-.3),(.44,-.43),(.49,-.26)]],
      [[(-.40,-.38),(.39,.40),(.02,.35),(.39,.40),(.31,.05)],[(-.27,.15),(.18,-.30)]],
      [[(-.43,.39),(-.27,.33),(-.12,.12),(-.27,-.31),(-.12,.11),(.08,.35),(.25,.27),(.17,.03),(.24,-.31),(.43,-.37),(.49,-.17),(.39,-.04),(.19,-.15)]],
      [[(-.45,.12),(-.23,.34),(-.08,.11),(.15,.32),(.29,.11),(.48,.29)],[(-.45,-.24),(-.23,-.02),(-.08,-.25),(.15,-.04),(.29,-.25),(.48,-.07)]],
      [[(-.38,.40),(-.22,.23),(-.17,0),(-.22,-.23),(-.38,-.40)],[(.38,.40),(.22,.23),(.17,0),(.22,-.23),(.38,-.40)],[(-.44,0),(.44,0)]]]
    for i,paths in enumerate(glyphs):
        a=(i+.12)*math.tau/12
        for path in paths:
            def pt(q):
                az=a-q[0]*.23
                return ctr+axis*q[1]*.59+(forward*math.cos(az)+side*math.sin(az))*(R+.033)
            for p,q in zip(path,path[1:]):m.beam('cc_gold',pt(p),pt(q),.041,.025)
    rng=random.Random(4211)
    for q in [(0,.36,0),(-.68,.26,.15),(.64,.21,-.25),(.31,.17,.62),(-.25,.28,-.71)]:
        lobe(m,q,(rng.uniform(.56,.95),rng.uniform(.43,.72),rng.uniform(.56,.94)),rng,'cc_stone',sides=7,bands=4)
    lobe(m,(0,.69,.02),(.61,.63,.68),rng,'cc_stone',sides=9,bands=5)
    tapered(m,'cc_dark',[(0,.72,0),(0,1.05,0),(0,1.31,0)],[.39,.30,.19],10)
    c.cylinder('physics',(0,-.48,0),1.34,1.76,16)
    c.lathe('physics',(0,.80,0),1,5.54,[(0,.69),(.18,2.17),(.48,2.60),(.73,2.41),(.95,1.25),(1,.04)],22)


def garden(m):
    # Raised shrubs and discrete beds only. The native terrain remains visible between plants.
    rng=random.Random(89153)
    Y0=ground(*ORIGIN)
    def point(x,z,h=0):return (x,ground(*(ORIGIN+[x,z]))-Y0+h,z)
    for i in range(8):
        a=i*math.tau/8+.06; d=np.array([math.cos(a),math.sin(a)]); perp=np.array([-d[1],d[0]])
        # Low radial hedges and flower patches between them.
        for j,r in enumerate(np.arange(2.3,9.36,.29)):
            x,z=d*r+perp*rng.uniform(-.11,.11)
            cross=.19+.25*math.sin(math.pi*j/26)
            lobe(m,point(x,z,.18),(.40,.24+cross*.32,.33+cross*.26),rng,'cc_hedge_a' if (i+j)%3 else 'cc_hedge_c',sides=7,bands=4)
        b=a+math.tau/16; ux,uz=9.1*math.cos(b),9.1*math.sin(b); rot=b+.88
        c,s=math.cos(rot),math.sin(rot)
        def leafpos(p,q):return (ux+c*p-s*q,uz+s*p+c*q)
        for j in range(43):
            ang=rng.random()*math.tau; r=math.sqrt(rng.random());x,z=leafpos(math.cos(ang)*r*1.31,math.sin(ang)*r*.91)
            lobe(m,point(x,z,.085),(.27,.15,.26),rng,'cc_mulch' if j%3==0 else 'cc_hedge_b',sides=6,bands=3)
            px,pz=x+rng.uniform(-.13,.13),z+rng.uniform(-.11,.11);h=rng.uniform(.16,.33)
            lobe(m,point(px,pz,h),(.14,.09,.125),rng,['cc_pink','cc_pale','cc_rose'][rng.randrange(3)],sides=6,bands=3)
    for i,a in enumerate([.95,2.33,3.99,5.52]):
        x,z=10.1*math.cos(a),10.1*math.sin(a); x,y,z=point(x,z,-.06)
        tapered(m,'cc_dark',[(x,y,z),(x,y+1.32,z),(x+.13,y+2.3,z)],[.093,.074,.043],8)
        for k in range(12):
            xx=x+rng.uniform(-.68,.68);zz=z+rng.uniform(-.65,.65);yy=y+rng.uniform(1.8,3.14)
            lobe(m,(xx,yy,zz),(rng.uniform(.40,.63),rng.uniform(.38,.57),rng.uniform(.38,.64)),rng,'cc_hedge_b' if (k+i)%3 else 'cc_hedge_a',sides=8,bands=5)


def verify(meshes):
    rows=native(WORLD/CHUNK)
    road_rows=[]
    by={k:[] for k in ['road','walk','tunnel']}
    for p,g,a in rows:
        q=p.representative_point(); h=float(a@[q.x,q.y,1])
        tunnel=g==0 and h<ground(q.x,q.y)-1.8
        if g==0 and tunnel:road_rows.append((p,a))
        by['tunnel' if tunnel else ('walk' if g in (2,4) else 'road')].append(p)
    shapes={k:union_all(p) for k,p in by.items()}
    tree=STRtree([p for p,a in road_rows]); y0=ground(*ORIGIN)
    for name,mesh in meshes:
        parts=[]
        for buf in mesh.b.values():
            for tri in np.asarray(buf).reshape(-1,3,8):
                p=Polygon(tri[:,[0,2]]+ORIGIN)
                if p.area>1e-7:parts.append((p,float(tri[:,1].min()+y0)))
        fp=union_all([p for p,h in parts]); rd,walk=(fp.distance(shapes[k]) for k in ('road','walk'))
        print(f'{name}: surface carriageway/marks {rd:.3f} m; GTAR/GTAP footway {walk:.3f} m; tunnel projection overlap {fp.intersection(shapes["tunnel"]).area:.3f} m²')
        assert min(rd,walk)>.35
        # Where the island and the tunnel share XZ, compare the triangle planes in 3D.
        gap=math.inf
        for p,h in parts:
            for i in tree.query(p,predicate='intersects'):
                tunnel,a=road_rows[i];xz=get_coordinates(tunnel.intersection(p))
                if len(xz):gap=min(gap,h-float((xz@a[:2]+a[2]).max()))
        print(f'{name}: minimum vertical separation at overlap {gap:.3f} m')
        assert gap>2.9


def main():
    out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    v,c,g=Mesh(),Mesh(),Mesh();armillary(v,c);garden(g)
    verify([('sphere',v),('sphere collider',c),('planting',g)])
    files={};tex=textures()
    for key,asset in [('cuatro_esfera',v),('cuatro_esfera_colision',c),('cuatro_jardin',g)]:
        glb(out/(key+'.glb'),asset,tex,key);files[key]=f'{ASSETS}/{key}.glb'
    p=[float(x) for x in ORIGIN]; y=round(ground(*p),4)
    objects=[dict(id=key,asset_id=key,pos_xz=p,y_offset=y,snap_to_ground=False,is_building=True,**extra) for key,extra in [('cuatro_esfera',{'collision_asset_id':'cuatro_esfera_colision','collision_layer':4}),('cuatro_jardin',{})]]
    save=lambda path,d,n=2:path.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    dest=ROOT/'assets/mapa/zonas'/ZONE;dest.mkdir(parents=True,exist_ok=True)
    save(dest/'zona.json',dict(id=ZONE,nombre='Cuatro Caminos',activa=True,version=1))
    save(dest/'objetos.json',dict(items=objects))
    idx=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(idx.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(idx,d)
    cat=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(cat.read_text());d['recursos']['modelos'].update(files);save(cat,d,1)


if __name__=='__main__':main()
