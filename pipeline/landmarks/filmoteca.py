"""Facade and independent programme panels for the Filmoteca at Bonifaz 6."""
from __future__ import annotations
import argparse
import json
import math

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles
from shapely.geometry import Polygon

from arrabal_medio import ROOT, read, write
from hernan_cortes import ground, ASPHALT, SIDEWALK, tile, lines
from mortera_iglesia import Mesh, MATS, glb

REL='centro/filmoteca'
ASSETS=f'assets/biblioteca/local/{REL}/modelos'
ANCHOR=np.array([166.,-190.16])
C,S=math.cos(math.atan(.12)),math.sin(math.atan(.12))
MATS.update({
    'fc_bluewash': ('b3bdc5',.91,0,None), 'fc_ink': ('4c4f60',.91,0,None),
    'fc_plinth': ('858887',.94,0,None), 'fc_ashlar': ('d8cfb7',.87,0,None),
    'fc_door': ('3b5366',.76,0,None), 'fc_door_inset': ('475e70',.77,0,None),
    'fc_glass': ('273841',.39,.13,None), 'fc_glass_hi': ('506875',.42,.10,None),
    'fc_recess': ('262932',.91,0,None), 'fc_frame': ('5a5a4c',.63,.16,None),
    'fc_metal': ('49514f',.62,.34,None), 'fc_brass': ('a49772',.55,.24,None),
    'fc_canopy': ('aab7bb',.65,.06,None), 'fc_canopy_edge': ('d2dad9',.67,.10,None),
    'fc_sign': ('ffffff',.92,0,'fc_title'), 'fc_flag': ('ffffff',.86,0,'fc_flag_art'),
    'fc_art': ('ffffff',.82,0,'fc_poster'),
    'fc_slab': ('ffffff',.95,0,'fc_slab_tex'), 'fc_setts': ('ffffff',.95,0,'fc_setts_tex'),
})


def point(u,y,d=0):
    # Local positive d faces out of the wall, toward Bonifaz (north).
    return (C*u-S*d,y,-S*u-C*d)


def paint(mesh,mat,u0,y0,u1,y1,d,tx=False):
    uv=[(1,1),(0,1),(0,0),(1,0)] if tx else None
    mesh.face(mat,[point(u0,y0,d),point(u1,y0,d),point(u1,y1,d),point(u0,y1,d)],uv,normal=(-S,0,-C))


def block(mesh,mat,u,y,d,w,h,depth):
    mesh.box(mat,point(u,y,d),(w,h,depth),math.atan(.12))


def base(u):
    x,_,z=point(u,0,.07); return ground(x+ANCHOR[0],z+ANCHOR[1])+SIDEWALK+.018


def face_strip(a,m,u0,u1,lo,hi,d):
    a.face(m,[point(u0,lo(u0),d),point(u1,lo(u1),d),point(u1,hi(u1),d),point(u0,hi(u0),d)],normal=(-S,0,-C))


def door(a,u,w,arch=False):
    y=base(u)+.026; lumin=2.49 if arch else 2.13
    paint(a,'fc_recess',u-w/2-.12,y,u+w/2+.12,y+lumin+.13,.365)
    for x in (u-w/2-.042,u+w/2+.042):
        block(a,'fc_door',x,y+lumin/2,.401,.084,lumin+.02,.092)
    for i in (-1,1):
        q=u+i*w/4
        block(a,'fc_door',q,y+lumin/2,.400,w/2-.022,lumin,.064)
        for j in range(3):
            lo=y+.70+j*.455; hi=lo+.387
            paint(a,'fc_glass_hi' if (i+j)%3==0 else 'fc_glass',q-w*.21,lo,q+w*.21,hi,.438)
        paint(a,'fc_door_inset',q-w*.195,y+.11,q+w*.195,y+.63,.438)
        block(a,'fc_brass',u+i*.108,y+.966,.47,.032,.16,.045)
    block(a,'fc_ashlar',u,y-.017,.408,w+.16,.043,.68)
    if arch:
        cy=y+lumin+.10
        r=w*.54
        border=[point(u-r,cy,.41),point(u+r,cy,.41)]
        for j in range(13):
            th=math.pi*j/12; p=point(u+r*math.cos(th),cy+r*math.sin(th),.41)
            if j>0:
                a.face('fc_glass',[point(u,cy,.41),border[-1],p],normal=(-S,0,-C))
                a.beam('fc_ashlar',border[-1],p,.094,.047)
            border.append(p)
        for th in np.linspace(.25,math.pi-.25,5):
            a.beam('fc_door',point(u,cy,.426),point(u+r*math.cos(th),cy+r*math.sin(th),.426),.042)


def font(size,bold=False):
    g='/usr/share/fonts/truetype/dejavu/DejaVuSans'+('-Bold' if bold else '')+'.ttf'
    return ImageFont.truetype(g,size)


def emblem(draw,x,y,w,h,fill):
    for k in range(3):
        xx=x+w*k*.332; top=y if k<2 else y+h*.50; right=xx+w*.275
        pts=[(xx,y+h),(xx,top)]
        for th in np.linspace(0,math.pi/2,16):
            pts.append((xx+(right-xx)*math.sin(th),top+(y+h-top)*.56*(1-math.cos(th))))
        pts.extend([(right,y+h),(xx,y+h)]); draw.polygon(pts,fill=fill)


def sign_art():
    im=Image.new('RGB',(1024,300),'#b3bdc5'); d=ImageDraw.Draw(im)
    emblem(d,57,48,290,195,'#10171a')
    for k,(s,b) in enumerate([('Filmoteca',True),('de Cantabria',True),('Mario Camus',False)]):
        d.text((363,27+k*75),s,font=font(72,b),fill='#10171a')
    return im


def flag_art():
    im=Image.new('RGB',(512,512),'#283742'); d=ImageDraw.Draw(im)
    emblem(d,82,86,345,197,'#eef2eb')
    for k,s in enumerate(('Filmoteca','de Cantabria','Mario Camus')):
        d.text((256,328+47*k),s,font=font(40,k<2),anchor='mt',fill='#e7ede5')
    return im


def programme(second):
    im=Image.new('RGB',(768,768),'#cec4a6'); d=ImageDraw.Draw(im)
    d.rectangle((15,15,366,753),fill='#e9e3cf'); d.rectangle((385,15,753,753),fill='#ddcfb3')
    emblem(d,39,49,61,45,'#28333a')
    d.text((118,57),'FILMOTECA',font=font(31,True),fill='#353a38')
    d.text((39,131),'CICLO DE ARCHIVO' if second else 'PROGRAMACIÓN',font=font(29,True),fill='#26393a')
    d.line((39,184,343,184),width=4,fill='#3a5258')
    for y in range(221,708,43):
        d.rectangle((41,y,91,y+10),fill='#435b60'); d.rectangle((108,y,322-(y%29),y+8),fill='#5c625d')
        d.rectangle((108,y+17,228+y%36,y+22),fill='#7f8173'); d.line((40,y+30,342,y+30),fill='#b3b3a0',width=1)
    labels=('EL NORTE','OCÉANO','BUTACA','PANTALLA','EL ANDÉN','SEGUNDA LUZ') if second else ('MAREA','EL PASEO','BLANCO Y NEGRO','LA BAHÍA','NOCHE AZUL','CINE CLÁSICO')
    colors=['#516b73','#7b6349','#394c55','#8c6e58','#5b6e5c','#74695f']
    for i,s in enumerate(labels):
        x=401+(i%2)*172; y=33+(i//2)*241; col=colors[(i+int(second)*2)%len(colors)]
        d.rectangle((x,y,x+153,y+215),fill=col)
        d.ellipse((x+38,y+23,x+118,y+100),fill=('#c0baa2' if i%2 else '#d2b681'))
        d.polygon([(x+4,y+155),(x+68,y+65),(x+123,y+169),(x+146,y+117),(x+153,y+173),(x+153,y+187),(x+4,y+187)],fill='#34464b')
        d.text((x+76,y+193),s,font=font(12,True),anchor='mt',fill='#efe8cd')
    return im


def program_mesh():
    a=Mesh(); u=1.60;y=base(u)+1.62
    paint(a,'fc_art',u-.74,y-.71,u+.74,y+.71,.445,True)
    # A second, smaller poster pocket beside the box-office window.
    u=13.47;y=base(u)+1.43
    paint(a,'fc_art',u-.31,y-.40,u+.31,y+.40,.445,True)
    return a


def facade():
    a=Mesh()
    for x0,x1,y in [(-15.01,1.61,21.025),(1.61,15.19,23.021)]:
        face_strip(a,'fc_bluewash',x0,x1,lambda x:base(x)-.18,lambda x:y,.077)
        block(a,'fc_metal',(x0+x1)/2,y-.034,.084,x1-x0,.115,.16)
    # Pale classical bay to the left of the cinema's modern insert.
    for u in (-14.63,-10.44):
        block(a,'fc_plinth',u,base(u)+.50,.29,.54,1.04,.40)
        block(a,'fc_ashlar',u,18.17,.225,.39,4.15,.28)
        for i,w in enumerate((.56,.49,.64)):
            block(a,'fc_ashlar',u,20.21+i*.14,.285,w,.16,.36)
    door(a,-12.57,1.37,True)
    # Three glazed entrances under the continuous canopy. Closed doors preserve the existing collider.
    for u in (-.89,4.75,9.34): door(a,u,1.88)
    # A slightly raised wall panel gives each opening a visible reveal.
    sections=[(-10.19,-2.08),(.21,3.63),(5.89,8.22),(10.44,15.15)]
    for u0,u1 in sections:
        face_strip(a,'fc_plinth',u0,u1,lambda u:base(u)-.14,lambda u:base(u)+.94,.187)
        face_strip(a,'fc_ink' if -2.5<u0<9 else 'fc_bluewash',u0,u1,lambda u:base(u)+.94,lambda u:18.14,.187)
    for x0,x1 in [(-10.22,15.15)]:
        block(a,'fc_ink',(x0+x1)/2,18.25,.170,x1-x0,.24,.24)
    block(a,'fc_ink',6.63,19.22,.093,16.9,.103,.10)
    for u in (-3.32,3.25,8.04,14.92):
        block(a,'fc_ink',u,19.58,.156,.27,2.73,.23)
    for u in (-8.71,-5.55,0.11,5.65,10.33):
        block(a,'fc_ashlar',u,20.05,.207,.20,2.15,.21)
        block(a,'fc_ashlar',u,19.05,.234,.43,.17,.24)
    for u,row in ((-1.4,(20.00,20.76)),(4.85,(19.86,20.62,22.01,22.57)),(10.22,(19.96,20.73,22.04,22.59))):
        for y in row:
            for dx in (-.42,.42):
                block(a,'fc_ink',u+dx,y,.147,.46,.38,.14)
                paint(a,'fc_glass',u+dx-.155,y-.109,u+dx+.155,y+.109,.223)
                block(a,'fc_ashlar',u+dx,y-.178,.205,.46,.068,.22)
    # Thin sloped canopy, individually panelled, with diagonal steel brackets.
    start,end=-9.97,15.04; steps=11
    for k in range(steps):
        u0=start+(end-start)*k/steps; u1=start+(end-start)*(k+1)/steps
        q=[point(u0,18.29,.22),point(u1,18.29,.22),point(u1,18.04,1.42),point(u0,18.04,1.42)]
        a.face('fc_canopy',q,normal=(0,1,0));a.face('fc_canopy',q[::-1],normal=(0,-1,0))
        a.beam('fc_canopy_edge',q[-1],q[-2],.065)
        a.beam('fc_metal',q[0],q[3],.041)
        a.beam('fc_metal',point(u0,17.80,.24),point(u0,18.07,1.20),.044)
        block(a,'fc_metal',u0,17.84,.251,.061,.30,.058)
    # Sign above a ticket slot; programme cards are separate zone items.
    paint(a,'fc_sign',-8.69,16.855,-4.65,18.038,.195,True)
    y=base(-6.60)+1.03
    block(a,'fc_frame',-6.6,y,.263,.92,.54,.21)
    paint(a,'fc_glass',-7.00,y-.22,-6.20,y+.21,.378)
    block(a,'fc_plinth',-6.6,y-.195,.366,.93,.067,.28)
    for u,w,h in ((1.60,1.60,1.54),(13.47,.70,.90)):
        y=base(u)+(1.62 if u<2 else 1.43)
        block(a,'fc_frame',u,y,.308,w,h,.245)
        for X in (u-w/2+.031,u+w/2-.031): block(a,'fc_brass',X,y,.438,.045,h,.031)
        for Y in (y-h/2+.027,y+h/2-.027): block(a,'fc_brass',u,Y,.438,w,.042,.031)
    block(a,'fc_frame',1.60,base(1.60)+1.63,.445,.033,1.40,.028)
    # Double-sided projecting pennant, high enough to leave the writing and entrance clear.
    u=-9.36; y=19.8
    for yy in (y-.58,y+.58): a.beam('fc_metal',point(u,yy,.15),point(u,yy,1.35),.041)
    for side in (-1,1):
        p=[point(u+side*.025,y-.57,.28),point(u+side*.025,y-.57,1.19),point(u+side*.025,y+.57,1.19),point(u+side*.025,y+.57,.28)]
        a.face('fc_flag',p,[(0,1),(1,1),(1,0),(0,0)] if side==1 else [(1,1),(0,1),(0,0),(1,0)],normal=(side*C,0,-side*S))
    return a


def sidewalk():
    a,c=Mesh(),Mesh()
    def cut(u0,u1,d0,d1):
        return Polygon([(x+ANCHOR[0],z+ANCHOR[1]) for x,_,z in [point(u0,0,d0),point(u1,0,d0),point(u1,0,d1),point(u0,0,d1)]])
    axis=next(l for e,l in lines('c_29_12','road_graph.json','edges','spline_points_local')
              if e['osm_id']=='4349273' and l.bounds[0]<154<l.bounds[2])
    road=axis.buffer(2.045,cap_style='flat').intersection(cut(-15.08,15.22,2.0,7.5))
    # The additional pavement reaches the native sidewalk, not the carriageway.
    for mat,g,off,scale in (
        ('fc_slab',cut(-15.08,15.22,-.025,4.2).difference(road),SIDEWALK+.018,2.24),
        ('fc_setts',road,ASPHALT+.023,1.63),
    ):
        xmin,zmin,xmax,zmax=g.bounds
        for x in range(math.floor(xmin/5)*5,math.ceil(xmax/5)*5,5):
            for z in range(math.floor(zmin/5)*5,math.ceil(zmax/5)*5,5):
                for cell in (Polygon([(x,z),(x+5,z),(x+5,z+5)]),Polygon([(x,z),(x+5,z+5),(x,z+5)])):
                    for t in constrained_delaunay_triangles(g.intersection(cell)).geoms:
                        xy=list(t.exterior.coords)[:3]
                        p=[(r-ANCHOR[0],ground(r,s)+off,s-ANCHOR[1]) for r,s in xy]
                        uv=[((C*r-S*s)/scale,(S*r+C*s)/scale) for r,s in xy]
                        a.face(mat,p,uv,normal=(0,1,0))
                        if mat=='fc_slab': c.face('physics',p,normal=(0,1,0))
    for u in (-13.1,-9.78,-3.62,2.76,7.45,12.02,14.40):
        x,_,z=point(u,0,2.47); y=ground(x+ANCHOR[0],z+ANCHOR[1])+SIDEWALK
        a.cylinder('fc_metal',(x,y,z),.066,.70,10);a.cylinder('fc_canopy_edge',(x,y+.58,z),.069,.027,10)
    return a,c


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--carteles',choices=('programacion','archivo'),default='programacion');ap.add_argument('--solo-carteles',action='store_true');args=ap.parse_args()
    out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    zones=ROOT/'assets/mapa/zonas';z=zones/REL;z.mkdir(parents=True,exist_ok=True)
    if args.solo_carteles:
        items=read(z/'objetos.json');next(i for i in items['items'] if i['id']=='filmoteca_carteles')['asset_id']='filmoteca_carteles_'+args.carteles
        write(z/'objetos.json',items);return
    assets={
        'filmoteca_fachada':(facade(),{'fc_title':sign_art(),'fc_flag_art':flag_art()}),
        'filmoteca_carteles_programacion':(program_mesh(),{'fc_poster':programme(False)}),
        'filmoteca_carteles_archivo':(program_mesh(),{'fc_poster':programme(True)}),
    }
    a,c=sidewalk();assets.update({'filmoteca_acera':(a,{'fc_slab_tex':tile(260,32,32,(164,161,149),(124,121,114)),
        'fc_setts_tex':tile(101,16,8,(118,112,102),(87,83,77))}),'filmoteca_acera_colision':(c,{})})
    cat=ROOT/'assets/biblioteca/catalogo/indice.json';ci=read(cat)
    for name,(m,textures) in assets.items():
        glb(out/f'{name}.glb',m,textures,name);ci['recursos']['modelos'][name]=f'{ASSETS}/{name}.glb'
    write(cat,ci)
    def item(id,asset_id=None,**extra): return dict(id=id,asset_id=asset_id or id,pos_xz=ANCHOR.tolist(),snap_to_ground=False,**extra)
    write(z/'zona.json',dict(id=REL,nombre='Filmoteca de Cantabria Mario Camus',activa=True,version=1))
    write(z/'objetos.json',{'items':[item('filmoteca_fachada'),item('filmoteca_carteles','filmoteca_carteles_'+args.carteles),item('filmoteca_acera',collision_asset_id='filmoteca_acera_colision',collision_layer=2)]})
    zi=zones.parent/'indice_zonas.json';cfg=read(zi)
    if REL not in cfg['zonas']:
        cfg['zonas'].append(REL); zi.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__': main()
