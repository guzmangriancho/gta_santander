"""Historic Botín headquarters, the Pedrueca / Sautuola corner, not Centro Botín."""
from __future__ import annotations
import math
import json
import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from arrabal_medio import ROOT, read, write
from filmoteca import font
from hernan_cortes import ASPHALT, SIDEWALK, ground, lines, tile
from mortera_iglesia import Mesh, MATS, glb

REL='centro/fundacion_botin'
ASSETS=f'assets/biblioteca/local/{REL}/modelos'
# Catastro 5128212VP3152G, in world coordinates. Closed building retained underneath.
CORNER=np.array([-198.442,-131.593]); WEST=np.array([-201.552,-154.544]); SOUTH=np.array([-182.062,-133.643])
MATS.update({f'fb_{k}':(v,.92,0,tx) for k,v,tx in (
    ('wall','f0e8d8',None),('wall2','ede1d0',None),('shade','897c68',None),
    ('limestone','e0d7c7',None),('joint','aca395',None),('slab','e5ded2',None),
    ('glass','394743',None),('glass2','526060',None),('door','333833',None),('sash','b19f82',None),
    ('iron','242d32',None),('metal','586064',None),('relief','b9b0a0',None),('gold','aa8a55',None),
    ('soffit','85867e',None),('gutter','686f70',None),('trunk','695b48',None),('leaf','536345',None),('leaf2','6f7d51',None),('earth','4c493e',None),('pave','ffffff','pave'),('setts','ffffff','setts'),
    ('banner','ffffff','banner'),('plaque','ffffff','plaque'),('street','ffffff','street'),
)})

class Front:
    def __init__(self,end):
        self.t=(end-CORNER)/np.linalg.norm(end-CORNER)
        self.n=np.array([self.t[1],-self.t[0]]) if end[1]<WEST[1]+.01 else np.array([-self.t[1],self.t[0]])
        self.length=float(np.linalg.norm(end-CORNER))
        self.yaw=math.atan2(-self.t[1],self.t[0])

    def q(self,u,y,d):
        x,z=self.t*u+self.n*d;return x,y,z

    def normal(self):return (self.n[0],0,self.n[1])

    def floor(self,u,d=.1):
        x,_,z=self.q(u,0,d);return ground(x+CORNER[0],z+CORNER[1])+SIDEWALK+.025

    def face(self,m,mat,l,r,b,t,d,uv=None):
        m.face('fb_'+mat,[self.q(l,b,d),self.q(r,b,d),self.q(r,t,d),self.q(l,t,d)],uv,normal=self.normal())

    def strip(self,m,mat,l,r,b,t,d):
        m.face('fb_'+mat,[self.q(l,b(l),d),self.q(r,b(r),d),self.q(r,t(r),d),self.q(l,t(l),d)],normal=self.normal())

    def block(self,m,mat,u,y,d,w,h,dep):m.box('fb_'+mat,self.q(u,y,d),(w,h,dep),self.yaw)

    def beam(self,m,mat,a,b,width=.045):m.beam('fb_'+mat,self.q(*a),self.q(*b),width)

FACES=(Front(WEST),Front(SOUTH))


def art():
    b=Image.new('RGB',(256,760),'#eee9db'); d=ImageDraw.Draw(b)
    d.rectangle((2,2,253,757),outline='#d3c8b6',width=3)
    strip=Image.new('RGBA',(650,95)); ds=ImageDraw.Draw(strip)
    ds.text((37,23),'FUNDACIÓN BOTÍN',font=font(57,True),fill='#843f45')
    strip=strip.rotate(-90,expand=True,resample=Image.Resampling.BICUBIC);b.paste(strip,(90,34),strip)
    d.line((38,718,211,718),fill='#a55558',width=3)
    p=Image.new('RGB',(320,430),'#343735');d=ImageDraw.Draw(p)
    d.rectangle((13,13,307,417),outline='#aa9b73',width=3);d.text((160,105),'FUNDACIÓN',anchor='mt',font=font(37,True),fill='#e8dbc0')
    d.text((160,165),'BOTÍN',anchor='mt',font=font(48,True),fill='#e8dbc0');d.line((70,261,250,261),fill='#aa9b73',width=3)
    d.text((160,304),'PEDRUECA, 1',anchor='mt',font=font(29),fill='#e8dbc0')
    s=Image.new('RGB',(400,154),'#24466b');d=ImageDraw.Draw(s)
    d.rectangle((7,7,393,147),outline='#c9d4dc',width=3);d.text((200,54),'PEDRUECA',anchor='mt',font=font(52,True),fill='#e5e9eb')
    return {'banner':b,'plaque':p,'street':s}


def rails(m,points,y):
    for a,b in zip(points,points[1:]):
        m.beam('fb_iron',(a[0],y+.89,a[1]),(b[0],y+.89,b[1]),.065)
        m.beam('fb_iron',(a[0],y+.08,a[1]),(b[0],y+.08,b[1]),.042)
        a,b=np.array(a),np.array(b);n=max(2,round(float(np.linalg.norm(b-a))/.151))
        for k in range(n+1):
            x,z=a+(b-a)*k/n;w=.051 if k in (0,n) else .031
            m.box('fb_iron',(x,y+.47,z),(w,.86,w))
            if k%2:m.box('fb_iron',(x,y+.43,z),(w*1.43,.13,w*1.43))


def balcony(m,f,u,y,w,deep=.86):
    f.block(m,'slab',u,y-.105,deep/2,w,.21,deep)
    f.block(m,'limestone',u,y-.029,deep+.036,w+.065,.075,.103)
    rail=[f.q(x,0,z)[::2] for x,z in ((u-w/2,.18),(u-w/2,deep-.055),(u+w/2,deep-.055),(u+w/2,.18))]
    rails(m,rail,y)
    for x in (u-w*.38,u+w*.38):
        f.beam(m,'iron',(x,y-.81,.21),(x,y-.16,deep-.055))
        c=(y-.79,.24)
        pts=[(x,c[0]+math.sin(t)*.116,c[1]+math.cos(t)*.114) for t in np.linspace(0,5.6,11)]
        for a,b in zip(pts,pts[1:]):f.beam(m,'iron',a,b,.029)


def aperture(m,f,u,y,w,h,grille=False,portal=False):
    f.block(m,'shade' if grille else 'sash',u,y+h/2,.222,w+.24,h+.22,.19)
    f.face(m,'door' if portal else 'glass',u-w/2,u+w/2,y,y+h,.341)
    if not portal:f.face(m,'glass2',u-w/2+.06,u+w/2-.06,y+h*.65,y+h-.065,.345)
    f.block(m,'iron' if grille else 'sash',u,y+h/2,.39,.040,h,.051)
    f.block(m,'iron' if grille else 'sash',u,y+h*.74,.38,w,.046,.056)
    if grille:
        for x in np.linspace(u-w/2+.1,u+w/2-.1,max(4,round(w/.125))):
            f.block(m,'iron',float(x),y+h*.50,.424,.037,h,.035)
        for dy in (.12,h*.23,h*.79,h-.10):f.block(m,'iron',u,y+dy,.418,w,.044,.045)
    if portal:
        for dx in (-.12,.12):f.block(m,'gold',u+dx,y+1.03,.458,.034,.16,.066)
        f.block(m,'limestone',u,y-.032,.42,w+.23,.067,.57)
    if not grille:f.block(m,'limestone',u,y-.048,.286,w+.30,.078,.38)


def facade():
    m=Mesh()
    for j,f in enumerate(FACES):
        end=f.length-.06; bays=([2.00,5.60,9.65,13.42,17.12,20.78] if j==0 else [1.92,5.12,8.42,11.60,14.65]); portal=9.65 if j==0 else 1.92
        f.strip(m,'limestone',-.08,end,lambda u:f.floor(u)-.16,lambda u:11.34,.19)
        for y in np.arange(7.15,11.27,.405):
            f.face(m,'joint',-.11,end,y,y+.016,.194)
        f.strip(m,'wall',-.06,end,lambda _:11.30,lambda _:19.72,.192)
        f.face(m,'wall2',-.06,end,19.69,22.74,.193)
        f.block(m,'relief',end/2,11.31,.31,end+.14,.12,.39)
        f.block(m,'limestone',end/2,19.64,.25,end+.13,.13,.40)
        f.block(m,'gutter',end/2,22.84,.55,end+.15,.11,1.19)
        f.block(m,'soffit',end/2,22.71,.56,end+.16,.16,1.16)
        for u in np.linspace(.03,end,round(end/.37)):
            f.block(m,'relief',float(u),22.56,.62,.12,.19,1.06)
        for i,u in enumerate(bays):
            is_door=u==portal;lo=f.floor(u)+(.025 if is_door else .39)
            aperture(m,f,u,lo,1.34 if is_door else 1.03,3.02 if is_door else 2.44,True,is_door)
            if is_door:
                f.block(m,'slab',u,lo+3.13,.31,1.72,.19,.33)
                f.face(m,'plaque',u+1.00,u+1.50,lo+.66,lo+1.33,.209,[(0,1),(1,1),(1,0),(0,0)] if j==0 else [(1,1),(0,1),(0,0),(1,0)])
            for k,y in enumerate((11.65,15.66,19.65)):
                aperture(m,f,u,y,1.11 if k<2 else .90,2.44 if k<2 else 1.94)
                if k==0 and i==0:continue
                balcony(m,f,u,y+.04,1.86 if k<2 else 1.43,.80 if k<2 else .51)
            if i>0 or j==1:
                for d in (-.28,.28):
                    p=f.q(u+d,15.06,.24);m.disc('fb_relief',p,.12,f.normal(),12)
                m.disc('fb_relief',f.q(u,15.06,.25),.20,f.normal(),12)
                m.disc('fb_shade',f.q(u,15.06,.254),.086,f.normal(),10)
        f.block(m,'limestone',.12,16.85,.38,.52,11.1,.47)
        for y in np.arange(11.65,22.0,.52):f.block(m,'joint',.13,y,.62,.515,.020,.018)
    w,s=FACES
    # Close the exposed upper miter, where the cadastral front and main roof have different heights.
    cp=[w.n*.33-w.t*.075,w.n*.33+w.t*.54,s.n*.33+s.t*.54,s.n*.33-s.t*.075]
    for a,b in zip(cp,cp[1:]):
        m.face('fb_limestone',[(a[0],18.84,a[1]),(b[0],18.84,b[1]),(b[0],22.75,b[1]),(a[0],22.75,a[1])])
        m.face('fb_limestone',[(b[0],18.84,b[1]),(a[0],18.84,a[1]),(a[0],22.75,a[1]),(b[0],22.75,b[1])])
    for h in (22.63,22.79):
        m.polygon('fb_soffit',Polygon([tuple(q) for q in [(0,0),w.n*1.11+w.t*.75,w.n*1.11+s.n*1.11,s.n*1.11+s.t*.75]]),h)
    # Continuous first-storey corner balcony, including its visible mitre.
    corner=w.n*.87+s.n*.87; aw=w.q(3.34,0,.88)[::2];az=s.q(3.42,0,.88)[::2]
    pp=Polygon([w.q(3.34,0,.05)[::2],(0,0),s.q(3.42,0,.05)[::2],az,corner,aw])
    m.polygon('fb_slab',pp,11.72)
    rails(m,[w.q(3.34,0,.11)[::2],aw,corner,az,s.q(3.42,0,.11)[::2]],11.72)
    for a,b in zip((aw,corner,az),(corner,az,s.q(3.42,0,.11)[::2])):m.beam('fb_slab',(a[0],11.66,a[1]),(b[0],11.66,b[1]),.15)
    for f in FACES:
        for u in (.39,1.61,2.98):f.beam(m,'iron',(u,10.93,.20),(u,11.63,.79))
    # Corner heraldic relief and contemporary hanging cloth.
    for x,y,r in ((.22,19.22,.28),(.22,19.57,.26),(.22,19.96,.21),(.22,20.23,.22)):
        m.disc('fb_gold',w.q(x,y,.65),r,w.normal(),13)
    for x in (-.02,.46):
        m.disc('fb_relief',w.q(x,19.92,.66),.22,w.normal(),11)
    u=1.02
    for y in (13.97,18.37):w.beam(m,'iron',(u,y,.20),(u,y,1.64),.044)
    for side in (-1,1):
        pts=[w.q(u+side*.012,13.99,.25),w.q(u+side*.012,13.99,1.52),w.q(u+side*.012,18.32,1.52),w.q(u+side*.012,18.32,.25)]
        m.face('fb_banner',pts,[(0,1),(1,1),(1,0),(0,0)] if side==1 else [(1,1),(0,1),(0,0),(1,0)],normal=(side*w.t[0],0,side*w.t[1]))
    s.face(m,'street',.35,1.01,10.64,10.87,.202,[(1,1),(0,1),(0,0),(1,0)])
    return m


def street_mesh():
    m,col=Mesh(),Mesh()
    w,s=FACES
    def xy(f,u,d):return tuple(CORNER+np.array(f.q(u,0,d)[::2]))
    pad=Polygon([xy(w,w.length,0),(CORNER[0],CORNER[1]),xy(s,s.length,0),xy(s,s.length,6.5),(-202.40,-124.80),xy(w,w.length,4.75)])
    axes=[]
    for k in ('c_28_12','c_29_12'):
        for e,l in lines(k,'road_graph.json','edges','spline_points_local'):
            if e['osm_id'] in ('4342495','25947383'):
                axes.append(l.buffer(e['width_m']/2+.065,cap_style='square',join_style='round'))
    road=unary_union(axes)
    pavement=pad.difference(road)
    corner=road.intersection(box(-207.11,-128.10,-200.65,-121.94))
    for mat,g,h,sz in [('pave',pavement,SIDEWALK+.028,2.18),('setts',corner,ASPHALT+.067,1.3)]:
        xmin,zmin,xmax,zmax=g.bounds
        for x in range(math.floor(xmin/2)*2,math.ceil(xmax/2)*2,2):
            for z in range(math.floor(zmin/2)*2,math.ceil(zmax/2)*2,2):
                for p in constrained_delaunay_triangles(g.intersection(box(x,z,x+2,z+2))).geoms:
                    coords=list(p.exterior.coords)[:3]
                    pts=[(X-CORNER[0],ground(X,Z)+h,Z-CORNER[1]) for X,Z in coords]
                    m.face('fb_'+mat,pts,[(X/sz,Z/sz) for X,Z in coords],normal=(0,1,0))
                    if mat=='pave':col.face('physics',pts,normal=(0,1,0))
    for j,f in enumerate(FACES):
        for u in np.arange(1.1,f.length-.70,2.58):
            d=3.65 if j==1 else 3.30
            x,z=xy(f,u,d)
            if not pavement.buffer(-.10).covers(Point(x,z)):continue
            q=f.q(u,ground(x,z)+SIDEWALK+.031,d)
            m.cylinder('fb_iron',q,.056,.77,10)
    # Small clipped street trees on Sautuola, placed beyond the walking line.
    for u in (4.35,12.05,19.45):
        d=3.05;x,z=xy(w,u,d); y=ground(x,z)+SIDEWALK+.034; px,_,pz=w.q(u,y,d)
        m.cylinder('fb_earth',(px,y,pz),.46,.016,20);m.cylinder('fb_trunk',(px,y,pz),.079,2.23,12)
        for i in range(7):
            th=i*2.39996; r=.55 if i else 0; a=px+math.sin(th)*r;b=pz+math.cos(th)*r
            m.lathe('fb_leaf' if i%3 else 'fb_leaf2',(a,y+1.95+(i%3)*.14,b),.69,1.39,
              [(0,.16),(.19,.76),(.38,1),(.56,1),(.77,.77),(1,.04)],11)
    return m,col


def main():
    out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    zones=ROOT/'assets/mapa/zonas';z=zones/REL;z.mkdir(parents=True,exist_ok=True)
    p,c=street_mesh(); assets={
        'botin_sede_fachada':(facade(),art()),
        'botin_sede_aceras':(p,{'pave':tile(543,32,32,(169,161,148),(123,119,112)),
                              'setts':tile(219,16,16,(144,138,129),(83,81,74))}),
        'botin_sede_aceras_colision':(c,{})}
    cat=ROOT/'assets/biblioteca/catalogo/indice.json';ci=read(cat)
    for name,(mesh,textures) in assets.items():
        glb(out/f'{name}.glb',mesh,textures,name);ci['recursos']['modelos'][name]=f'{ASSETS}/{name}.glb'
    write(cat,ci)
    def item(id,**extra):return dict(id=id,asset_id=id,pos_xz=CORNER.tolist(),snap_to_ground=False,**extra)
    write(z/'zona.json',dict(id=REL,nombre='Fundación Botín, sede histórica de Pedrueca',activa=True,version=1))
    write(z/'objetos.json',{'items':[item('botin_sede_fachada'),item('botin_sede_aceras',collision_asset_id='botin_sede_aceras_colision',collision_layer=2)]})
    zi=zones.parent/'indice_zonas.json';cfg=read(zi)
    if REL not in cfg['zonas']:
        cfg['zonas'].append(REL);zi.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')

if __name__=='__main__':main()
