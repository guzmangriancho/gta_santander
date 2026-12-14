"""El Puntal passenger pier, matched to PNOA; see docs/PUNTAL_LOS_REGINAS.md."""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from mortera_iglesia import MATS, Mesh, glb
from los_reginas import box, save

ROOT = Path(__file__).resolve().parents[2]
ZONE = 'puntal/los_reginas'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
ID = 'puntal_los_reginas_embarcadero'
ENTRY = (2334.2,505.0)
ANGLE = math.degrees(math.atan2(-.844863895,-.535))
PROFILE = [(-1.55,1.774),(0.,1.685),(13.,1.86),(46.,1.88),(63.,1.68),(72.,1.39),
           (80.3,.67),(87.,.67)]
# Godot terrain probes on the traced axis, sampled before adding the pier.
BED = [(-2,1.81),(0,1.65),(4,1.31),(8,.78),(12,.11),(16,-1.8),(20,-2.55),
       (24,-3.69),(30,-5.39),(38,-6.),(87,-6.)]

P = 'pr_'
MATS.update({P+k:(v,.92,0,t) for k,v,t in [
    ('green0','53805b','puntal_wood'),('green1','5e8b61','puntal_wood'),('green2','4d7b54','puntal_wood'),
    ('green3','638e62','puntal_wood'),('darkgreen','3c5947',None),('gap','272c26',None),
    ('timber','685540','puntal_wood'),('brace','5b4c3d',None),('red','a52e2c',None),
    ('red_cap','bb3933',None),('metal','6f6e60',None),('rubber','282c2c',None),
    ('rope','625449',None),('sign','ffffff','puntal_sign')]})


def height(s):
    return float(np.interp(s,*zip(*PROFILE)))


def half_width(s):
    return float(np.interp(s,[PROFILE[0][0],7,53,72,79,87],[.76,.94,.91,.94,1.19,1.19]))


def face_deck(mesh, mat, a, b, inset=0., drop=0.):
    aw,bw=half_width(a)-inset,half_width(b)-inset
    ya,yb=height(a)-drop,height(b)-drop
    q=[(a,ya,-aw),(a,ya,aw),(b,yb,bw),(b,yb,-bw)]
    # Wood grain follows each individual plank across the walk.
    uv=[(0,(a%2.2)/2.2),(1,(a%2.2)/2.2),(1,(a%2.2+b-a)/2.2),(0,(a%2.2+b-a)/2.2)]
    mesh.face(mat,q,uv,normal=((ya-yb)/(b-a),1,0))


def footing(x):
    return float(np.interp(x,*zip(*BED)))-.21


def guard_wall(c, a, b, s):
    pa=(a,height(a),s*(half_width(a)-.045)); pb=(b,height(b),s*(half_width(b)-.045))
    q=[pa,pb,(b,pb[1]+1.03,pb[2]),(a,pa[1]+1.03,pa[2])]
    c.face('physics',q); c.face('physics',q[::-1])


def build():
    m,c=Mesh(),Mesh()
    first,last=PROFILE[0][0],PROFILE[-1][0]
    # Segment the collision only where width or height changes. The visible
    # boards and tiny gaps do not become hundreds of individual colliders.
    knots=sorted(set([x for x,h in PROFILE]+[7,53,79]))
    for a,b in zip(knots,knots[1:]):
        face_deck(c,'physics',a,b)
        face_deck(m,P+'gap',a,b,inset=.018,drop=.018)
        for side in (-1,1):
            m.beam(P+'darkgreen',(a,height(a)-.08,half_width(a)*side),
                   (b,height(b)-.08,half_width(b)*side),.145,.16)
            m.beam(P+'timber',(a,height(a)-.19,(half_width(a)-.28)*side),
                   (b,height(b)-.19,(half_width(b)-.28)*side),.14,.18)
    rng=np.random.default_rng(2309)
    edges=np.r_[np.arange(first,last,.255),last]
    for a,b in zip(edges,edges[1:]):
        face_deck(m,P+'green'+str(int(rng.integers(0,4))),a,b-.009)
    # Paired pile bents, transverse crosshead, and staggered diagonals.
    bents=np.r_[np.arange(2.1,81.6,4.0),83.0,86.2]
    for i,a in enumerate(bents):
        yy=height(a); span=half_width(a)-.15
        low=footing(a)
        for s in (-1,1):
            m.beam(P+'timber',(a-.18+.06*s,low,s*(span+.22)),(a,yy-.14,s*span),.145,.16)
            if i < len(bents)-1:
                b=bents[i+1]; sb=half_width(b)-.145
                lo_a=max(low, min(yy-.45,-.08));lo_b=max(footing(b), min(height(b)-.45,-.08))
                if i%2==0:
                    m.beam(P+'brace',(a,lo_a,s*(span+.065)),(b,height(b)-.29,s*(sb+.065)),.084)
                else:
                    m.beam(P+'brace',(a,yy-.29,s*(span+.065)),(b,lo_b,s*(sb+.065)),.083)
                if a<21 and yy-lo_a>.70:
                    m.beam(P+'brace',(a,yy-.30,s*(span+.09)),(b,lo_b,s*(sb+.09)),.065)
        m.beam(P+'brace',(a,yy-.32,span),(a,yy-.32,-span),.126)
        for side in (-1,1):
            m.beam(P+'brace',(a-.035,yy-.31,-side*span),(a-.035,max(low,yy-2.34),side*span),.064)
    # Red-painted posts and handrails, as in the close-up.
    ra=np.r_[.6,np.arange(2.05,80.3,2.74),80.3,83.5,86.94]
    for s in (-1,1):
        for a in ra:
            yy=height(a);w=half_width(a)
            m.cylinder(P+'red',(a,yy-.24,s*(w-.036)),.064 if a>75 else .057,1.325,8)
            m.disc(P+'red_cap',(a,yy+1.086,s*(w-.036)),.059,(0,1,0),8)
        for a,b in zip(ra,ra[1:]):
            ya,yb=height(a),height(b);wa,wb=half_width(a)-.036,half_width(b)-.036
            m.beam(P+'red_cap',(a,ya+1.01,s*wa),(b,yb+1.01,s*wb),.058)
            m.beam(P+'rope',(a,ya+.53,s*wa),(b,yb+.53,s*wb),.018)
            guard_wall(c,a,b,s)
    # End across the full width without a departure, so an open boarding
    # lane never acts as a drop from the playable route into the water.
    end,yy=86.94,height(86.94)
    for dy in (.58,1.01):
        m.beam(P+'red',(end,yy+dy,-1.16),(end,yy+dy,1.16),.05)
    box(c,'physics',end-.04,end+.04,yy,yy+1.04,-1.18,1.18)
    for a in (80.9,83.15,85.4):
        for s in (-1,1):
            box(m,P+'rubber',a-.22,a+.22,.21,.67,s*1.2-.07,s*1.2+.07)
    # A small green boarding marker, not a facsimile of a ticket or sign.
    a=74.8; z=-half_width(a)+.035; h=height(a)
    m.beam(P+'red',(a,h,z),(a,h+1.92,z),.053)
    q=[(a-.33,h+1.30,z-.029),(a+.33,h+1.30,z-.029),(a+.33,h+1.93,z-.029),(a-.33,h+1.93,z-.029)]
    m.face(P+'sign',q,[(0,1),(1,1),(1,0),(0,0)],(0,0,-1))
    box(m,P+'darkgreen',a-.34,a+.34,h+1.29,h+1.94,z-.027,z+.016)
    return m,c


def textures():
    rng=np.random.default_rng(2231)
    board=np.clip(223+rng.normal(0,8,(128,128,1))+rng.normal(0,7,(128,1,1)),0,255).astype(np.uint8)
    wood=Image.fromarray(np.repeat(board,3,axis=2))
    sign=Image.new('RGB',(160,150),'#345d46'); d=ImageDraw.Draw(sign)
    d.rounded_rectangle((6,6,153,143),radius=4,outline='#dae8c9',width=2)
    f=ImageFont.truetype('DejaVuSans-Bold.ttf',18)
    d.text((80,52),'EL PUNTAL',font=f,anchor='mm',fill='#f1f4dc')
    d.text((80,100),'EMBARQUE',font=f,anchor='mm',fill='#f1f4dc')
    return {'puntal_wood':wood,'puntal_sign':sign}


def main():
    a=ROOT/ASSETS; a.mkdir(parents=True,exist_ok=True)
    z=ROOT/'assets/mapa/zonas'/ZONE; z.mkdir(parents=True,exist_ok=True)
    ix=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(ix.read_text())
    zones=ROOT/'assets/mapa/indice_zonas.json'; j=json.loads(zones.read_text())
    m,c=build()
    for name,mesh,pics in [(ID,m,textures()),(ID+'_col',c,{})]:
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        glb(a/(name+'.glb'),mesh,pics,name)
        d['recursos']['modelos'][name]=f'{ASSETS}/{name}.glb'
    save(ix,d,1)
    if ZONE not in j['zonas']: j['zonas'].append(ZONE)
    save(zones,j)
    save(z/'objetos.json',{'items':[dict(id=ID,asset_id=ID,pos_xz=ENTRY,rot_deg=ANGLE,snap_to_ground=False,
                                         collision_asset_id=ID+'_col',collision_layer=2,is_building=False)]})
    save(z/'zona.json',dict(id=ZONE,nombre='Embarcadero de Los Reginas en El Puntal',activa=True,version=1))


if __name__=='__main__':
    main()
