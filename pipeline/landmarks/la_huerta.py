"""La Huerta, Soto de la Marina. Footprint, provenance and QA in docs/LA_HUERTA.md."""
import math
import struct
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw
from shapely import intersects_xy, union_all
from shapely.affinity import translate
from shapely.geometry import Point, Polygon, box

from bolera_mateo import save
from club_maritimo import block, panel, ring, xyz
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import ell, forms, native, surface, triangles

CH='c_12_12'; REF='6729037VP2162N'; ZONE='oeste/la_huerta_soto'; ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([-8534.,-232.]); ROW=next(b for b in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
BODY=Polygon(np.array(ROW['parts'][0]['outer_ring_local'])+center(CH)-O)
# WFS CP GetParcel, EPSG:25830, from the official reference returned for Calle de la Arnía 1(B).
PARCEL_EN=[(426670.30,4812689.56),(426671.75,4812685.30),(426676.13,4812678.04),(426678.54,4812670.39),
 (426675.10,4812669.23),(426657.09,4812663.18),(426650.46,4812660.95),(426637.56,4812656.62),
 (426637.47,4812656.76),(426629.67,4812670.84),(426641.77,4812675.77),(426660.42,4812683.35),
 (426660.97,4812685.90),(426661.92,4812687.80),(426662.99,4812689.00)]
PARCEL=Polygon([np.array([e-435192,4812440-n])-O for e,n in PARCEL_EN])
MATS.update({f'lh_{k}':(v,r,m,t) for k,v,r,m,t in (
 ('lime','a49b81',.98,0,'lh_stone'),('darkbase','646558',.97,0,None),('beam','50372b',.91,0,None),
 ('roof','647c70',.94,0,'lh_metal'),('ridge','758a77',.92,0,None),('redwood','9a6648',.95,0,'lh_wood'),
 ('clear','bfb8a2',.94,0,'lh_awning'),('taupe','8a756a',.96,0,None),('canvas','d5caba',.96,0,'lh_awning'),
 ('slate','656970',.98,0,'lh_slate'),('gravel','a3957c',.98,0,'lh_gravel'),('grass','638049',.99,0,'lh_gravel'),
 ('path','8c826b',.97,0,'lh_gravel'),('mulch','685743',.97,0,'lh_gravel'),('frame','58452e',.89,0,None),
 ('glass','304139',.46,.11,None),('glass2','3e4c46',.46,.13,None),('rail','35372c',.86,.11,None),
 ('reed','b6a684',.94,0,'lh_wood'),('leaf1','5b7335',.98,0,None),('leaf2','688747',.97,0,None),
 ('leaf3','7c9754',.97,0,None),('brown','5e4934',.94,0,None),('bark','706253',.97,0,None),
 ('lamp','dac69c',.75,.1,None),('scaffold','babab0',.84,.18,None),('seat','383a32',.94,0,None),
 ('table','ad8963',.94,0,'lh_wood'),('herb','879455',.96,0,None),('seed','c9ac78',.96,0,None))})


def textures():
    rng=np.random.default_rng(6729037);ims={}
    for n,b,s in [('lh_gravel',220,15),('lh_wood',223,5),('lh_metal',226,4),('lh_awning',225,3)]:
        a=b+rng.normal(0,s,(256,256));
        if n=='lh_wood':a+=6*np.sin(np.arange(256)[None,:]/2.2)+4*np.sin(np.arange(256)[None,:]/.43)
        i=Image.fromarray(np.uint8(np.clip(a,0,255))).convert('RGB');d=ImageDraw.Draw(i)
        if n in ('lh_metal','lh_awning'):
            for x in range(0,256,32):
                d.line((x,0,x,255),fill='#b2b1a7',width=2)
                d.line((x+2,0,x+2,255),fill='#ededde')
        ims[n]=i
    # Periodic nearest-cell stone pattern. Cells and grout are synthetic, not photo textures.
    grid=np.indices((256,256)).astype(float);sites=[]
    for y in range(8):
        for x in range(8):sites.append((np.array([y*32,x*32])+rng.uniform(4,27,2),int(rng.integers(164,244))))
    a=np.full((256,256),1.e10); b=a.copy();shade=np.zeros((256,256))
    for s,v in sites:
        delta=(grid-s[:,None,None]+128.)%256.-128.;dist=np.sqrt((delta**2).sum(0));swap=dist<a
        b=np.where(swap,a,np.minimum(b,dist));a=np.minimum(a,dist);shade=np.where(swap,v,shade)
    for n,base in [('lh_slate',200),('lh_stone',194)]:
        c=np.where(b-a<1.7,base,shade)+rng.normal(0,5,(256,256));ims[n]=Image.fromarray(np.uint8(np.clip(c,0,255))).convert('RGB')
    return ims


def pix(x,z):return np.array([-8571.+x*.1,-289.+z*.1])-O

def shape(points):return Polygon([pix(*p) for p in points])

def g(q):return ground(*(np.asarray(q)+O))


@lru_cache(maxsize=1)
def pedestrian_faces():
    raw=(WORLD/CH/'pedestrian_mesh.bin').read_bytes(); magic,k,_,n,j=struct.unpack_from('<4sIIII',raw)
    assert magic==b'GTAP' and k>=2
    v=np.frombuffer(raw,'<f4',n*3,20).reshape(-1,3).astype(float);v[:,[0,2]]+=center(CH)-O
    idx=np.frombuffer(raw,'<i4',j,20+40*n).reshape(-1,3); res=[]
    for t in v[idx]:
        p=Polygon(t[:,[0,2]])
        if p.area>1.e-6 and p.intersects(PARCEL.buffer(3)):
            res.append((p,np.linalg.solve(np.column_stack((t[:,[0,2]],np.ones(3))),t[:,1])))
    return res


def y_hard(q):
    pt=Point(q)
    return max([g(q)]+[float(y@[*q,1]) for p,y in pedestrian_faces() if p.covers(pt)])


def finish(m,c,p,mat):
    existing=[]
    for q,y in pedestrian_faces():
        sub=p.intersection(q)
        if sub.area<1.e-6:continue
        existing.append(q);surface(m,None,sub,lambda pt:float(y@[*pt,1])+.022,mat,.8)
    surface(m,c,p.difference(union_all(existing)),lambda q:g(q)+.035,mat,.81)


def underside(mesh,poly,y,mat):
    for t in triangles(poly,1.0):mesh.face(mat,[xyz(q,y(q)-.07) for q in t],normal=(0,-1,0))


def beam(m,mat,a,b,y,w=.09,d=None):m.beam(mat,xyz(a,y),xyz(b,y),w,d)


def leaf(m,q,y,r,rng):
    for j in range(6):
        a=j*math.tau/6+.08*rng.random();k=q+r*.45*np.array([math.cos(a),math.sin(a)])
        ell(m,f'lh_leaf{1+j%3}',(k[0],y+rng.uniform(-.15,.2)*r,k[1]),(.56*r,.56*r,.48*r),n=6,k=4)


def trailing_vine(mesh,q,y,r,rng):
    # Flat, lobed bunches distinct from the fruit trees' canopy masses.
    for _ in range(16):
        off=rng.uniform(-.85,.85,2)*r; at=q+off; h=y+r*rng.uniform(-.95,.23)
        w=rng.uniform(.045,.095); t=rng.uniform(0,math.tau)
        lateral=np.array([math.cos(t),math.sin(t)])*w;depth=np.array([-math.sin(t),math.cos(t)])*w
        tip=at-lateral*.48+depth*.46
        pts=[xyz(at-lateral,h+.03),xyz(at+depth*.56,h+.105),xyz(at+lateral,h+.018),xyz(tip,h-.105)]
        mat=f'lh_leaf{1+int(rng.integers(3))}'
        mesh.face(mat,pts);mesh.face(mat,pts[::-1])


def build():
    pub,cp,garden,cg=Mesh(),Mesh(),Mesh(),Mesh();rng=np.random.default_rng(1937)
    road=translate(union_all(native(CH)[:2]),xoff=-O[0],yoff=-O[1]).buffer(.18)
    plot=PARCEL.buffer(-.025).difference(road)
    assert BODY.difference(PARCEL.buffer(.075)).area<.18
    north_np=BODY.exterior.coords; a,b=np.array(north_np[0]),np.array(north_np[1]); d=(b-a)/np.linalg.norm(b-a)
    n=np.array([d[1],-d[0]]); loc=lambda s,t:a+s*d+n*t
    # Replace this one cadastral volume only. The out-of-parcel southern green roof remains native.
    block(pub,'lh_lime',BODY,22.65,26.00,'lh_roof');block(cp,'physics',BODY,22.65,26.00)
    eaves=BODY.buffer(.14,join_style=2).intersection(PARCEL.buffer(.02))
    yr=lambda q:26.02+.105*max(0.,3.-abs(float((q-a)@n)+2.2))
    surface(pub,cp,eaves,yr,'lh_roof',.9)
    for i in np.linspace(0.17,19.8,24):
        r0,r1=loc(i,-.03),loc(i,-3.56)
        if all(eaves.buffer(.08).covers(Point(q)) for q in (r0,r1)):
            pub.beam('lh_ridge',xyz(r0,yr(r0)+.02),xyz(r1,yr(r1)+.02),.035)
    for q,r in zip(ring(eaves),ring(eaves)[1:]):pub.beam('lh_beam',xyz(q,yr(q)-.04),xyz(r,yr(r)-.04),.12,.10)
    # Door and glaze facing the covered terrace. Stone recurs in the lower piers.
    for j,(x,w) in enumerate([(3.12,2.6),(6.55,2.85),(10.03,2.72),(13.4,1.85),(16.35,2.60)]):
        y0=23.53 if j==3 else 24.15;y1=25.63; l,r=loc(x-w/2,.033),loc(x+w/2,.033)
        panel(pub,'lh_frame',l,r,y0,y1,n)
        for i in range(2):
            l,r=loc(x-w/2+i*w/2+.065,.050),loc(x-w/2+(i+1)*w/2-.045,.050)
            panel(pub,'lh_glass' if j%2 else 'lh_glass2',l,r,y0+.065,y1-.068,n)
    for s in np.linspace(.40,19.25,73):
        q=loc(s,.065); trailing_vine(pub,q,25.83+rng.uniform(-.115,.16),rng.uniform(.25,.44),rng)
        if int(s*3)%5==0:trailing_vine(pub,loc(s,.12),25.54,rng.uniform(.22,.33),rng)
    # Slatted annex and cloth roof align to visible strips along the inside (north) face.
    covers=[(shape([(348,597),(433,568),(452,609),(368,642)]),'lh_canvas',25.94),
            (shape([(273,621),(350,596),(366,648),(292,674)]),'lh_redwood',26.02),
            (shape([(211,650),(272,628),(290,676),(235,697)]),'lh_clear',26.08)]
    terraces=[]
    for outline,mat,y in covers:
        sh=outline.intersection(plot).difference(BODY.buffer(.012));terraces.append(sh)
        for poly in forms(sh):
            if poly.area<1.:continue
            roof=lambda q:y+.043*((q-a)@n)
            surface(pub,cp,poly,roof,mat,.75);underside(pub,poly,roof,mat)
            rr=np.asarray(ring(poly))
            for q,r in zip(rr,rr[1:]):
                pub.beam('lh_beam',xyz(q,roof(q)-.085),xyz(r,roof(r)-.085),.115,.14)
                if np.linalg.norm(r-q)>1.5:
                    off=q+.05*(np.array(poly.centroid.coords[0])-q); low=y_hard(off)
                    pub.beam('lh_beam',xyz(off,low),xyz(off,roof(off)-.07),.13);cp.beam('physics',xyz(off,low),xyz(off,roof(off)-.07),.13)
    # Open square timber pavilion under its own brown roof inside the garden.
    pano=shape([(246,529),(318,500),(344,560),(274,583)]).intersection(plot)
    mid=np.array(pano.centroid.coords[0]); rows=np.asarray(ring(pano)); low=26.60
    apex=xyz(mid,27.30)
    for q,r in zip(rows,rows[1:]):
        pub.face('lh_taupe',[xyz(q,low),xyz(r,low),apex],normal=(0,1,0));pub.face('lh_taupe',[xyz(q,low-.05),xyz(r,low-.05),apex],normal=(0,-1,0))
        for target in (pub,cp):target.beam('lh_beam' if target is pub else 'physics',xyz(q,g(q)),xyz(q,low),.14)
        beam(pub,'lh_beam',q,r,low,.13)
    # Gate leaves an opening off the existing road. Curb and road collision remain native.
    for mark in [(457,439),(482,449)]:
        q=pix(*mark)
        if plot.buffer(.035).covers(Point(q)):
            for target in (garden,cg):target.beam('lh_beam' if target is garden else 'physics',xyz(q,y_hard(q)),xyz(q,y_hard(q)+1.3),.15)
    walk=shape([(451,432),(481,448),(476,464),(458,487),(466,508),(470,539),(480,573),(467,599),(436,603),(424,578),(437,540),(431,507),(437,478)]).intersection(plot)
    stone=union_all(terraces+[shape([(335,570),(390,548),(420,564),(443,601),(427,624),(355,648),(319,616)])]).intersection(plot).difference(BODY)
    pav=shape([(449,461),(517,481),(557,555),(568,578),(487,605),(477,552),(462,505)]).intersection(plot).difference(stone)
    stone=stone.difference(walk); pav=pav.difference(walk)
    rest=plot.difference(union_all([stone,walk,pav,BODY]));finish(garden,cg,stone,'lh_slate');finish(garden,cg,walk,'lh_path');finish(garden,cg,pav,'lh_gravel');finish(garden,cg,rest,'lh_grass')
    # Hedged boundary but never across the entry. Add visible trees within, not on neighbours' plots.
    for x,z,rad,ht in [(340,574,1.55,3.2),(407,572,1.34,3.1),(442,462,1.33,3.0),(481,467,1.15,2.55),(223,552,1.58,3.1),
                       (186,570,1.64,3.45),(154,584,1.7,3.35),(125,607,1.53,3.1),(131,630,1.91,3.83),(184,653,1.25,2.95),(362,536,1.17,2.6),(307,582,1.10,2.45),(257,609,1.30,2.65)]:
        q=pix(x,z);y=g(q)
        if plot.covers(Point(q)) and not walk.buffer(.25).covers(Point(q)):
            garden.beam('lh_bark',xyz(q,y),xyz(q,y+ht-.35),.16); leaf(garden,q,y+ht,rad,rng)
            for j in range(2):
                a=q+rng.uniform(-.6,.6,2);garden.beam('lh_brown',xyz(q,y+ht*.44),xyz(a,y+ht),.08)
    for u,v in [(182,612),(208,590),(239,570),(278,595),(300,609),(335,536),(373,525),(397,519),(207,628),(241,616),(266,580),(340,551),(388,542)]:
        q=pix(u,v)
        if not rest.buffer(-.21).covers(Point(q)):continue
        y=g(q);garden.box_outward('lh_brown',(q[0],y+.04,q[1]),(.99,.11,.67));garden.box_outward('lh_mulch',(q[0],y+.104,q[1]),(.86,.09,.55))
        for j in range(5):
            pt=q+np.array([rng.uniform(-.36,.36),rng.uniform(-.23,.23)]);ell(garden,'lh_herb',xyz(pt,y+.26),(.12,.19,.12),n=5,k=4)
    for j,(u,v,shade) in enumerate([(431,482,1.03),(445,513,1.37),(461,543,1.39),(465,573,1.13),(361,594,0.),(391,591,0.),(420,579,0.)]):
        q=pix(u,v);y=y_hard(q)+.044
        if not plot.covers(Point(q)):continue
        if shade:
            top=xyz(q,y+2.46); nodes=[q+shade*np.array([math.cos(i*math.tau/8),math.sin(i*math.tau/8)]) for i in range(8)]
            for a,b in zip(nodes,nodes[1:]+nodes[:1]):
                t=[xyz(a,y+2.11),xyz(b,y+2.11),top];garden.face('lh_canvas',t,normal=(0,1,0));garden.face('lh_canvas',t,normal=(0,-1,0))
            garden.beam('lh_scaffold',xyz(q,y),top,.036)
        garden.box_outward('lh_table',xyz(q,y+.74),(.87,.07,.61));garden.beam('lh_rail',xyz(q,y+.02),xyz(q,y+.73),.073)
        for s in (-1.,1.):
            t=q+np.array([s*.66,s*.17]);l=y_hard(t)+.04;garden.box_outward('lh_seat',xyz(t,l+.43),(.38,.07,.35))
            garden.box_outward('lh_seat',xyz(t+np.array([s*.16,0.]),l+.62),(.042,.33,.34))
            for a in (-.14,.14):
                for b in (-.12,.12):
                    p=t+np.array([a,b]);garden.beam('lh_scaffold',xyz(p,l),xyz(p,l+.42),.022)
    # A line of warm unlit bulbs along the photograph's garden edge.
    for s in np.linspace(.6,18.5,11):
        t=loc(s,.18);garden.beam('lh_rail',xyz(t,25.94),xyz(t,25.68),.019);ell(garden,'lh_lamp',xyz(t,25.64),(.052,.071,.052),n=7,k=5)
    return {'la_huerta_soto_pub':pub,'la_huerta_soto_pub_col':cp,'la_huerta_soto_jardin':garden,'la_huerta_soto_jardin_col':cg}


def trim():
    p=WORLD/CH/'buildings_mesh.bin';s=p.read_bytes();out=bytearray(s[:12]);i=12;cnt=[]
    assert struct.unpack_from('<4sII',s)==(b'GTAB',2,12)
    mask=BODY.buffer(.025)
    for _ in range(12):
        n,j=struct.unpack_from('<II',s,i);i+=8
        v=np.frombuffer(s,'<f4',n*3,i).reshape(-1,3);raw=s[i:i+24*n];i+=24*n
        f=np.frombuffer(s,'<i4',j,i).reshape(-1,3);i+=4*j
        q=v[f];xz=q[:,:,[0,2]]+center(CH)-O
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(q[:,:,1].min(1)>18.)&(q[:,:,1].max(1)<28.)
        f=f[~kill];out+=struct.pack('<II',n,f.size)+raw+f.tobytes();cnt.append(int(kill.sum()))
    assert i==len(s)
    if any(cnt):
        assert cnt==[0,10,0,0,2,0,0,0,0,12,0,3],cnt
        p.write_bytes(out)


def main():
    models=build();tex=textures();folder=ROOT/ASSETS;folder.mkdir(parents=True,exist_ok=True)
    for k,v in models.items():glb(folder/(k+'.glb'),v,tex,k)
    trim();site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    save(site/'zona.json',dict(id=ZONE,nombre='La Huerta, Soto de la Marina',activa=True,version=1));
    save(site/'objetos.json',dict(items=[dict(id='soto_la_huerta_pub',asset_id='la_huerta_soto_pub',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='la_huerta_soto_pub_col',collision_layer=4,ref_catastro=REF),
         dict(id='soto_la_huerta_jardin',asset_id='la_huerta_soto_jardin',pos_xz=O.tolist(),snap_to_ground=False,is_building=False,collision_asset_id='la_huerta_soto_jardin_col',collision_layer=2)]))
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({k:f'{ASSETS}/{k}.glb' for k in models});save(p,d,1)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text()
    if REF not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+f'\t"ES.SDGC.BU.{REF}_part1": true,\n',1))

if __name__=='__main__':main()
