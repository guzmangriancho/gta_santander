"""Quinta de los Pinares. Catastro footprints, built silhouette and exterior garden."""
import argparse
import struct

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import MultiPoint, Point, Polygon, box
from shapely.geometry.polygon import orient

from bolo_palma_kit import block
from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import forms, native
from villa_garden_kit import fence, planting, stone_rail

C='c_32_13'; REF='6835101VP3163F'; REPLACED=range(2,13)
ID='quinta_pinares'; ZONE=f'sardinero/{ID}'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([1560.,-961.]); a,b=np.array([.897,.442])/np.hypot(.897,.442); R=np.array([[a,-b],[b,a]])
ROW=next(b for b in read(WORLD/C/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
PARTS={int(p['part_id'].split('part')[1]):Polygon((np.asarray(p['outer_ring_local'])+center(C)-O)@R) for p in ROW['parts']}
MATS.update({k:(v,r,met,t) for k,v,r,met,t in [
    ('qp_wall','c2af8e',.92,0,'qp_ashlar'),('qp_base','a29a83',.94,0,'qp_ashlar'),('qp_trim','bca782',.88,0,None),
    ('qp_light','d4c09e',.89,0,None),('qp_roof','777873',.94,0,'qp_grit'),('qp_pave','a29c8c',.94,0,'qp_grit'),
    ('qp_shade','534e3e',.93,0,None),('qp_glass','435e60',.55,.12,None),('qp_green','33554b',.81,.05,None),
    ('qp_sills','a79878',.94,0,None),('qp_foliage','657046',.95,0,None),('qp_flower','a26055',.94,0,None),('qp_statuary','a99a7b',.95,0,None)]})

def wp(x,z): return O+R@[x,z]
def g(x,z): return ground(*wp(x,z))

def textures():
    rng=np.random.default_rng(1741)
    ar=np.clip(215+rng.normal(0,4,(256,256)),0,255).astype('uint8')
    stone=Image.fromarray(ar).convert('RGB'); d=ImageDraw.Draw(stone)
    for y in range(0,256,32):
        for x in range(-int(rng.integers(0,52)),256,57):
            v=int(rng.integers(194,228)); d.rectangle((x+1,y+1,x+55,y+30),fill=(v,v,v-4))
            d.line((x+2,y+2,x+54,y+2),fill=(v+11,v+11,v+8))
    grit=Image.fromarray(np.clip(225+rng.normal(0,8,(256,256)),0,255).astype('uint8')).convert('RGB')
    return dict(qp_ashlar=stone,qp_grit=grit)


def build():
    m,c=Mesh(),Mesh()
    native_world=union_all(native(C))
    def mask_local(p):
        ext=(np.asarray(p.exterior.coords)-O)@R; holes=[(np.asarray(r.coords)-O)@R for r in p.interiors]
        return Polygon(ext,holes)
    excluded=union_all([mask_local(p) for p in forms(native_world)]).buffer(.36)
    def block2(mat,lo,hi,xa,xb,za,zb):block(m,mat,xa,xb,lo,hi,za,zb)
    def shell(poly,lo,hi,mat,coll=False):
        for p in forms(poly):
            for r in (orient(p,sign=1).exterior,*orient(p,sign=1).interiors):
                for (ax,az),(bx,bz) in zip(r.coords,list(r.coords)[1:]):
                    pts=[(ax,lo,az),(bx,lo,bz),(bx,hi,bz),(ax,hi,az)]; n=(bz-az,0,ax-bx)
                    m.face(mat,pts,normal=n)
                    if coll:c.face('physics',pts,normal=n)
            m.polygon(mat,p,hi)
            if coll:c.polygon('physics',p,hi)
    def band(poly,y,h,width,mat='qp_trim'):
        p=poly.buffer(width,join_style=2)
        shell(p.difference(poly.buffer(-width*.6,join_style=2)),y,y+h,mat)
    def finial(x,z,y,h=.95):
        m.lathe('qp_light',(x,y,z),.225,h,[(0,1),(.13,1),(.23,.71),(.44,.64),(.61,.4),(.89,.16),(1,.02)],10)
    def rail_poly(poly,y):
        r=list(poly.exterior.coords)
        for a,b in zip(r,r[1:]):stone_rail(m,Mesh(),a,b,y,mat='qp_trim',height=.64)
        for x,z in r[:-1]:finial(x,z,y+.60)
    def win(x,z,y,w,h,n,arch=False,door=False):
        nx,nz=n; ax,az=-nz,nx
        def p(u,v,d):return (x+ax*u+nx*d,y+v,z+az*u+nz*d)
        m.face('qp_shade',[p(-w*.57,-.06,.032),p(w*.57,-.06,.032),p(w*.57,h,.032),p(-w*.57,h,.032)],normal=(nx,0,nz))
        m.face('qp_green' if door else 'qp_glass',[p(-w*.45,.04,.045),p(w*.45,.04,.045),p(w*.45,h,.045),p(-w*.45,h,.045)],normal=(nx,0,nz))
        if arch:
            m.disc('qp_shade',p(0,h,.044),w*.57,(nx,0,nz),20)
            m.disc('qp_green' if door else 'qp_glass',p(0,h,.048),w*.445,(nx,0,nz),20)
            for A,B in zip(np.linspace(0,np.pi,13),np.linspace(0,np.pi,13)[1:]):
                m.beam('qp_trim',p(np.cos(A)*w*.55,h+np.sin(A)*w*.55,.09),p(np.cos(B)*w*.55,h+np.sin(B)*w*.55,.09),.14)
            m.beam('qp_light',p(0,h+w*.52,.15),p(0,h+w*.68,.15),.17)
        else:
            m.beam('qp_light',p(-w*.64,h+.07,.11),p(w*.64,h+.07,.11),.14,.18)
        for u in (-w*.53,w*.53):m.beam('qp_trim',p(u,-.06,.073),p(u,h,.073),.11,.145)
        m.beam('qp_green',p(0,.025,.06),p(0,h+w*.38*arch,.06),.06)
        m.beam('qp_green',p(-w*.45,h*.78,.055),p(w*.45,h*.78,.055),.053)
        m.beam('qp_light',p(-w*.67,-.06,.13),p(w*.67,-.06,.13),.17,.11)
    def facade(a,b,levels):
        a,b=np.asarray(a),np.asarray(b); d=b-a; length=np.linalg.norm(d); n=(d[1]/length,-d[0]/length)
        for height,num,w,h,arch in levels:
            for t in (np.arange(num)+.5)/num:
                q=a+d*t; win(*q,height,w,h,n,arch)
        for t in (.08,.92):
            q=a+d*t+np.asarray(n)*.065
            lo=16.13; hi=levels[-1][0]+levels[-1][3]+.42
            m.lathe('qp_light',(q[0],lo,q[1]),.212,hi-lo,[(0,1),(.055,1),(.075,.75),(.47,.63),(.485,1),(.52,1),(.55,.74),(.92,.65),(.96,1),(1,1)],8)
    # Actual roof masses: flat wings and central bay, two canted north towers, small rear core.
    whole=union_all([PARTS[i] for i in REPLACED]).buffer(.036,join_style=2).buffer(-.02,join_style=2)
    shell(whole,12.9,21.37,'qp_wall',True)
    band(whole,16.18,.28,.08,'qp_base');band(whole,20.90,.18,.11);band(whole,21.11,.20,.15,'qp_light')
    center_bay=Polygon([(-3.01,-9.73),(2.98,-9.62),(2.92,-1.50),(-3.16,-1.60)])
    left_tower=Polygon([(-11.39,-3.87),(-8.79,-6.92),(-7.88,-8),(-5.93,-6.37),(-5.93,-1.86),(-10.44,-1.9),(-11.96,-3.20)])
    right_tower=Polygon([(5.81,-6.16),(7.79,-7.71),(11.13,-3.46),(11.69,-2.76),(10.11,-1.52),(5.74,-1.61)])
    left_wing=Polygon([(-13.64,1.07),(-6.03,1.20),(-5.95,6.81),(-13.74,6.67)])
    right_wing=Polygon([(5.41,1.42),(13.21,1.57),(13.10,7.17),(5.31,7.02)])
    crowns=[(center_bay,29.10),(left_tower,28.17),(right_tower,28.17),(left_wing,27.44),(right_wing,27.44)]
    for p,h in crowns:
        shell(p,21.18,h,'qp_wall',True)
        for y,w,hh in [(23.34,.093,.14),(h-.58,.105,.14),(h-.37,.22,.12),(h-.19,.28,.19)]:band(p,y,hh,w)
        m.polygon('qp_roof',p.buffer(.05,join_style=2),h+.035)
        rail_poly(p.buffer(.08,join_style=2),h+.04)
    shell(PARTS[12],21.38,24.78,'qp_wall',True);band(PARTS[12],24.51,.26,.16)
    m.polygon('qp_roof',PARTS[12],24.82)
    for q in (PARTS[3],PARTS[4]):
        shell(q,13.9,21.3,'qp_wall',True);band(q,18.62,.14,.10);band(q,21.13,.20,.13);rail_poly(q.buffer(.10,quad_segs=1).simplify(.1),21.38)
    for p,h in crowns:
        ext=list(orient(p,sign=1).exterior.coords)
        for aa,bb in zip(ext,ext[1:]):
            L=np.linalg.norm(np.subtract(aa,bb))
            if L<2.5:continue
            ns=3 if L>5.1 else 2
            facade(aa,bb,[(17.15,ns,.78,1.88,False),(21.75,ns,.80,1.35,False),(h-3.30,ns,.78,1.32,True)])
    # The exterior connecting bays remain part of the same complete asset.
    for k in (3,4):
        r=list(orient(PARTS[k],sign=1).exterior.coords)
        for j in (4,11,18):
            aa,bb=np.array(r[j]),np.array(r[j+1]); x,z=(aa+bb)/2; dx,dz=bb-aa; n=(dz/np.hypot(dx,dz),-dx/np.hypot(dx,dz))
            win(x,z,17.2,.58,1.94,n)
    win(-.38,10.135,17.5,1.53,2.01,(-.02,1.),True,True)
    for x,z in [(-4.65,6.24),(3.98,6.41)]:win(x,z,17.45,.84,1.78,(-.018,.9998),True)
    # Crest, north door, porch and the real double flight (lateral ascent).
    win(-.05,-9.70,17.54,1.58,2.03,(-.019,-.9998),True,True)
    win(-.05,-9.71,23.66,1.31,2.02,(-.019,-.9998),True,True)
    m.lathe('qp_statuary',(-.04,29.77,-9.64),.51,.68,[(0,1),(.25,.90),(.54,.97),(.78,.65),(1,.20)],12)
    deck=box(-3.07,-12.85,3.00,-9.63); deck_y=17.54
    shell(deck,13.4,deck_y,'qp_base',True)
    stone_rail(m,c,(-3.07,-12.85),(3.00,-12.85),deck_y,mat='qp_light',height=.78)
    for x in (-2.52,2.48):
        for z in (-12.57,-10.06):
            m.lathe('qp_light',(x,deck_y,z),.225,3.33,[(0,1),(.08,1),(.10,.72),(.81,.60),(.92,1),(1,1)],12)
    block2('qp_trim',20.85,21.08,-3.47,3.48,-13.02,-9.54)
    block2('qp_light',21.09,21.35,-3.60,3.60,-13.15,-9.51)
    stone_rail(m,Mesh(),(-3.38,-13.04),(3.37,-13.04),21.37,mat='qp_light',height=.65)
    def flight(side):
        z0,z1=-12.84,-10.42; start=side*(3.0 if side>0 else 3.07); end=side*8.50
        y0=max(g(end,z0),g(end,z1))+.04; ybase=min(g(end,z0),g(end,z1))-.20
        n=19
        for k in range(n):
            xa,xb=sorted([start+(end-start)*k/n,start+(end-start)*(k+1)/n]); y=deck_y+(y0-deck_y)*k/n
            block2('qp_light' if k%2==0 else 'qp_sills',ybase,y,xa,xb,z0,z1)
        top=[(start,deck_y,z0),(end,y0,z0),(end,y0,z1),(start,deck_y,z1)]
        c.face('physics',top,normal=(0,1,0))
        toe=end+side*1.50
        for mesh,mat in ((m,'qp_pave'),(c,'physics')):
            mesh.face(mat,[(end,y0,z0),(toe,g(toe,z0)+.026,z0),(toe,g(toe,z1)+.026,z1),(end,y0,z1)],normal=(0,1,0))
        for z,direction in [(z0,-1),(z1,1)]:
            m.beam('qp_trim',(start,deck_y+.76,z),(end+side*.032,y0+.76,z),.25,.12)
            for t in np.linspace(.03,.96,14):
                x=start+(end-start)*t;y=deck_y+(y0-deck_y)*t
                m.lathe('qp_trim',(x,y,z),.105,.75,[(0,1),(.18,.76),(.35,1),(.58,.56),(.77,.79),(1,.95)],8)
            c.face('physics',[(start,deck_y,z),(end,y0,z),(end,y0+.79,z),(start,deck_y+.79,z)],normal=(0,0,direction))
        finial(end,z0,y0+.76,.48);finial(end,z1,y0+.76,.48)
    flight(-1); flight(1)
    # Garden gate from the orthophoto; keep a playable opening at mapped pedestrian approach.
    boundaries=[(-28,21),(-27.2,11),(-26.4,0),(-25.6,-10),(-24.9,-18),(-23.9,-25),(-23.2,-31),(-21.5,-37),(-17.6,-41.5),(-13.0,-44.2),(-9.1,-45.0),(-4.5,-44.6),(-.4,-43.8),(4.4,-41.9),(6.0,-38.5)]
    fence(m,c,boundaries,g,plinth=.74,height=1.06,gate_after=(10,),stone='qp_base')
    for x,z in (boundaries[10],boundaries[11]):
        y=g(x,z)
        shell(box(x-.37,z-.38,x+.37,z+.38),y-.1,y+2.90,'qp_base',True)
        for lo,hi,w,mat in [(-.04,.29,.44,'qp_base'),(.28,.43,.43,'qp_light'),(.52,2.63,.376,'qp_wall'),(2.61,2.73,.44,'qp_trim'),(2.74,2.90,.49,'qp_light'),(2.90,3.02,.44,'qp_trim')]:
            block2(mat,y+lo,y+hi,x-w,x+w,z-w,z+w)
        finial(x,z,y+3.02,.85)
    # Conforming rear court. Clip it to the actual native road/pedestrian mesh.
    court=Polygon([(-20,-3),(-14,-9),(-13,-5),(-13,7),(-1.8,10.7),(7,9),(8,10),(3,15),(-4,15),(-5,20),(-13,21),(-22,20),(-23,15),(-22,4)]).difference(excluded)
    for p in forms(court):
        for t in constrained_delaunay_triangles(p).geoms:
            q=list(t.exterior.coords)[:3];A,B,D=map(np.array,q)
            n=max(1,int(max(np.linalg.norm(A-B),np.linalg.norm(A-D),np.linalg.norm(B-D))/.85)+1)
            def at(i,j):
                x,z=A+(B-A)*i/n+(D-A)*j/n;return x,g(x,z)+.052,z
            for i in range(n):
                for j in range(n-i):
                    m.face('qp_pave',[at(i,j),at(i+1,j),at(i,j+1)],normal=(0,1,0))
                    if i+j<n-1:m.face('qp_pave',[at(i+1,j),at(i+1,j+1),at(i,j+1)],normal=(0,1,0))
    for x,z in [(-11.1,-25.1),(6.8,-17.9)]:
        rng=np.random.default_rng(abs(int(x*100)))
        for i in range(28):
            theta=rng.uniform(0,2*np.pi); r=rng.uniform(.33,1.)**.5
            bx,bz=x+2.4*r*np.cos(theta),z+1.25*r*np.sin(theta)
            m.lathe('qp_foliage' if i%5 else 'qp_flower',(bx,g(bx,bz),bz),rng.uniform(.14,.33),rng.uniform(.21,.41),[(0,.73),(.34,1),(.67,.86),(1,.05)],7)
    for x,z in [(-11.1,-25.1),(6.8,-17.9)]:
        y=g(x,z)
        m.lathe('qp_statuary',(x,y,z),.32,.70,[(0,1),(.1,1),(.15,.70),(.87,.70),(.93,1),(1,1)],12)
        m.lathe('qp_statuary',(x,y+.70,z),.31,.64,[(0,.36),(.31,.80),(.48,1),(.58,.65),(.73,.39),(.88,.43),(1,.10)],12)
    for label,mesh in [('visible',m),('collision',c)]:
        near=999.
        for k,vs in mesh.b.items():
            if not vs:continue
            for t in np.asarray(vs).reshape(-1,3,8)[:,:,:3]:
                d=MultiPoint([wp(x,z) for x,y,z in t]).convex_hull.distance(native_world);near=min(near,d)
                if d<.13:raise ValueError((label,k,round(d,4),t.round(3).tolist()))
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(vs):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz];vs[i]=(X,y,Z,NX,ny,NZ,u,v)
        print('Native mesh clearance',label,round(near,4))
    return m,c


def trim_native():
    fp=WORLD/C/'buildings_mesh.bin'; data=fp.read_bytes(); out=bytearray(data[:12])
    assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
    mask=union_all([PARTS[i] for i in REPLACED]).buffer(.024); p=12; removed={}
    for k in range(12):
        n,i=struct.unpack_from('<II',data,p);p+=8
        v=np.frombuffer(data,'<f4',3*n,p).reshape(-1,3);raw=data[p:p+24*n];p+=24*n
        ix=np.frombuffer(data,'<i4',i,p).reshape(-1,3);p+=4*i
        vv=v[ix];xz=(vv[:,:,[0,2]]+center(C)-O)@R
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(vv[:,:,1].min(1)>8)&(vv[:,:,1].max(1)<35)
        if kill.any():removed[k]=int(kill.sum())
        keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    print('Trimmed native GTAB:',removed)
    assert p==len(data) and 80<sum(removed.values())<1300
    fp.write_bytes(out)


def main():
    pa=argparse.ArgumentParser();pa.add_argument('--trim-native',action='store_true');opt=pa.parse_args();m,c=build()
    if opt.trim_native:trim_native()
    folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True)
    for k,mesh,tex in [(ID,m,textures()),(ID+'_col',c,{})]:glb(folder/(k+'.glb'),mesh,tex,k)
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    items=[dict(id=ID+'_recinto',asset_id=ID,pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=ID+'_col',collision_layer=4,ref_catastro=REF)]
    mask=union_all(native(C))
    items+=planting(ID,[(-23.4,-18,1.1),(-23,-7,.91),(-22.8,5,.96),(-22.7,24,.94),(-17.7,28,.90),(-11.2,34,.86),(7.8,20,.96),(21.0,11,.96),(20.9,2,.79),(19.7,-13,.97),(16.5,-24,.94),(13,-33,.86),(8,-39,.75),(-23.7,-28,.82),(-22,-11,.82),(17.3,17,.88),(13,30,.98),(22,27,.88),(-17,36,.86)],wp,mask)
    items+= [dict(id=f'{ID}_palma_{i}',asset_id='palmera_piquio',pos_xz=wp(x,z).tolist(),scale=s,rot_deg=float(71*i),snap_to_ground=True,is_building=True)
        for i,(x,z,s) in enumerate([(-20.1,-26.6,1.04),(-22,-22,.78),(-.9,-30,.93),(17.2,.45,.69),(-20.3,27,.77)]) if mask.distance(Point(wp(x,z)))>1.8]
    save(site/'zona.json',dict(id=ZONE,nombre='Quinta de los Pinares',activa=True,version=1));save(site/'objetos.json',dict(items=items))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p)
    d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in (ID,ID+'_col')});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text();lines=''.join(f'\t"ES.SDGC.BU.{REF}_part{i}": true,\n' for i in REPLACED)
    if REF not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+lines,1))

if __name__=='__main__':main()
