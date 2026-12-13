"""Casa Pardo / El Promontorio, Santander, modeled from the parcel and exterior references."""
import argparse
import struct

import numpy as np
from PIL import Image,ImageDraw
from shapely import intersects_xy, union_all
from shapely.geometry import MultiPoint, Polygon

from bolo_palma_kit import block
from bolera_mateo import save
from hernan_cortes import ROOT,WORLD,center,ground,read
from mortera_iglesia import MATS,Mesh,glb
from parque_vaca import native
from villa_garden_kit import fence,stone_rail,planting

C='c_32_12'; REF='6730054VP3163B'; REPLACED=range(3,12)
ZONE='centro/casa_pardo'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([1606.,-417.]);a,b=np.array([.946,.324])/np.hypot(.946,.324);R=np.array([[a,b],[-b,a]])
row=next(b for b in read(WORLD/C/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
PARTS={int(p['part_id'].split('part')[1]):Polygon((np.array(p['outer_ring_local'])+center(C)-O)@R) for p in row['parts']}
MATS.update({k:(v,r,met,tx) for k,v,r,met,tx in [
 ('cp_stone','c4b49a',.93,0,'cp_ashlar'),('cp_trim','c5ae8e',.89,0,None),('cp_slab','aaa18d',.96,0,None),
 ('cp_roof','a45d45',.87,0,'cp_tiles'),('cp_ridge','a05a42',.84,0,None),('cp_wood','4d3628',.91,0,None),
 ('cp_glass','3b4d57',.53,.12,None),('cp_lit','57676c',.55,.10,None),('cp_dark','382e27',.89,0,None),
 ('cp_brass','a98851',.62,.11,None),('cp_terracotta','a45d43',.9,0,None)]})


def wp(x,z):return O+R@[x,z]
def g(x,z):return ground(*wp(x,z))


def images():
    rng=np.random.default_rng(2525)
    a=np.clip(np.array([223,218,208])+rng.normal(0,4,(256,256,1)),0,255).astype('uint8');s=Image.fromarray(a);d=ImageDraw.Draw(s)
    for y in range(0,256,24):
        d.line((0,y,256,y),fill='#aa9e8e',width=2)
        x=-int(rng.integers(10,42))
        while x<256:
            w=int(rng.integers(22,60));v=int(rng.integers(196,235));d.rectangle((x+2,y+3,x+w-1,y+21),fill=(v,v-6,v-15));x+=w
    s2=Image.new('RGB',(256,256),'#e8d5c6');d=ImageDraw.Draw(s2)
    for y in range(0,256,24):
        d.line((0,y,256,y),fill='#927869',width=2)
        for x in range(0,256,16):d.line((x,y+2,x,y+23),fill='#9a8477',width=2);d.line((x+3,y+3,x+3,y+20),fill='#fbf4ec',width=2)
    return {'cp_ashlar':s,'cp_tiles':s2}


def build():
    m,c=Mesh(),Mesh()
    def box(mat,xa,xb,lo,hi,za,zb):block(m,mat,xa,xb,lo,hi,za,zb)
    def solid(mat,xa,xb,lo,hi,za,zb):
        box(mat,xa,xb,lo,hi,za,zb);block(c,'physics',xa,xb,lo,hi,za,zb)
    def volume(poly,lo,hi,mat='cp_stone'):
        # Native footprint polygon, independent visual and collision shells.
        from shapely.geometry.polygon import orient
        poly=orient(poly,sign=1);ring=list(poly.exterior.coords)
        for (ax,az),(bx,bz) in zip(ring,ring[1:]):
            n=(bz-az,0,ax-bx);q=[(ax,lo,az),(bx,lo,bz),(bx,hi,bz),(ax,hi,az)]
            m.face(mat,q,normal=n);c.face('physics',q,normal=n)
        m.polygon(mat,poly,hi);c.polygon('physics',poly,hi)
    def roof(xa,xb,za,zb,y,peak):
        mid=(xa+xb)/2; zz=(za+zb)/2;hd=min((xb-xa)/3,(zb-za)/3);x1,x2=mid,mid;z1,z2=zz,zz
        if xb-xa>=zb-za:x1,x2=xa+hd,xb-hd
        else:z1,z2=za+hd,zb-hd
        p=(x1,peak,z1);q=(x2,peak,z2); corners=[(xa,y,za),(xb,y,za),(xb,y,zb),(xa,y,zb)];ridges=[p,q,q,p] if xb-xa>=zb-za else [p,p,q,q]
        for i,(u,v) in enumerate(zip(corners,corners[1:]+corners[:1])):
            r,s=ridges[i],ridges[(i+1)%4];pts=[u,v,s] if r==s else [u,v,s,r];n=np.cross(np.subtract(v,u),np.subtract(s,u));n=n if n[1]>0 else -n
            m.face('cp_roof',pts,normal=n);c.face('physics',pts,normal=n)
            m.beam('cp_wood',(u[0],u[1]-.16,u[2]),(v[0],v[1]-.16,v[2]),.16,.28)
            m.beam('cp_ridge',u,v,.12);m.beam('cp_ridge',u,r,.11)
            for j in np.linspace(.06,.94,max(2,int(np.linalg.norm(np.subtract(v,u))/.44))):
                w=np.asarray(u)*(1-j)+np.asarray(v)*j;w[1]-=.24
                m.beam('cp_wood',w,w+np.array([-.13*n[0]/abs(n[1]),-.04,-.13*n[2]/abs(n[1])]),.095)
        m.beam('cp_ridge',p,q,.16)
    def win(x,z,y,w,h,n=(0,1),arch=False,mat='cp_glass'):
        # n gives the direction the window looks, mostly the garden and the bay.
        nx,nz=n;ax,az=nz,-nx
        def at(u,v,dep):return (x+ax*u+nx*dep,y+v,z+az*u+nz*dep)
        m.face(mat,[at(-w/2,0,.018),at(w/2,0,.018),at(w/2,h,.018),at(-w/2,h,.018)],normal=(nx,0,nz))
        if arch:
            m.disc(mat,at(0,h,.019),w/2,(nx,0,nz),14)
            for A,B in zip(np.linspace(0,np.pi,12),np.linspace(0,np.pi,12)[1:]):m.beam('cp_trim',at(np.cos(A)*w/2,h+np.sin(A)*w/2,.05),at(np.cos(B)*w/2,h+np.sin(B)*w/2,.05),.095)
        else:m.beam('cp_trim',at(-w/2-.08,h+.045,.05),at(w/2+.08,h+.045,.05),.11)
        for u in (-w/2,0,w/2):m.beam('cp_wood' if u==0 else 'cp_trim',at(u,0,.05),at(u,h,.05),.046 if u==0 else .086)
        m.beam('cp_trim',at(-w/2-.11,-.04,.05),at(w/2+.11,-.04,.05),.16,.12)
        m.beam('cp_wood',at(-w/2,h*.66,.04),at(w/2,h*.66,.04),.043)
    # Heights and positions keep the square mirador above the terracotta hips.
    levels={3:66.96,4:64.97,5:67.03,6:66.70,7:64.94,8:66.87,9:71.02,10:61.75,11:64.55}
    for i in REPLACED:volume(PARTS[i],54.6,levels[i])
    for x0,x1,z0,z1,y,h in [(-14.04,-6.28,-6.55,3.05,65.04,67.18),(-8.74,2.33,7.27,11.23,64.99,66.23),(-6.86,2.31,-8.47,7.84,66.78,70.32),(1.68,8.27,-8.5,4.02,65.08,67.49),(7.68,15.37,-5.06,4.63,61.87,63.21)]:roof(x0,x1,z0,z1,y,h)
    for i,at,r,y in [(3,(-13.83,-5.48),1.78,66.95),(5,(-13.83,2.62),1.75,67.03),(8,(6.90,-5.54),2.20,66.87)]:
        m.cylinder('cp_trim',(at[0],y-.12,at[1]),r+.16,.20,16);m.lathe('cp_roof',(at[0],y+.072,at[1]),r,1.05,[(0,1),(.55,.47),(1,.002)],20)
        for a in np.arange(0,2*np.pi,.25*np.pi):
            x,z=at[0]+(r+.07)*np.cos(a),at[1]+(r+.07)*np.sin(a);m.lathe('cp_trim',(x,y+.08,z),.105,.44,[(0,.86),(.42,.53),(.7,1),(1,.26)],8)
    # The tower's continuous stone cornice and iron crown.
    box('cp_trim',1.83,9.27,70.22,70.42,3.72,11.02)
    box('cp_trim',1.71,9.42,70.86,71.13,3.59,11.16)
    for x in np.linspace(2.08,9.05,6):
        for z in (3.88,10.84):m.lathe('cp_trim',(x,71.08,z),.235,1.12 if x in (2.08,9.05) else .76,[(0,1),(.24,.78),(.39,1),(.59,.48),(1,.08)],10)
    for z in np.linspace(4.65,10.10,7):
        for x in (2.08,9.05):m.lathe('cp_trim',(x,71.08,z),.17,.68,[(0,.85),(.42,.58),(.68,1),(1,.09)],10)
    for z in (3.91,10.80):
        for x in np.arange(2.09,9.08,.20):m.beam('vg_iron',(x,71.10,z),(x,71.60,z),.022)
        m.beam('vg_iron',(2.06,71.6,z),(9.09,71.6,z),.044)
    for x in (2.08,9.05):
        for z in np.arange(3.9,10.85,.20):m.beam('vg_iron',(x,71.10,z),(x,71.60,z),.022)
        m.beam('vg_iron',(x,71.6,3.90),(x,71.6,10.85),.044)
    for z,n in [(10.865,(0,1)),(3.853,(0,-1))]:
        for x in np.linspace(3.18,7.93,5):win(x,z,68.25,.675,1.10,n,True)
    for x,n in [(2.008,(-1,0)),(9.112,(1,0))]:
        for z in np.linspace(4.75,9.87,5):win(x,z,68.25,.63,1.10,n,True)
    win(5.53,10.87,63.58,2.98,2.55);win(5.53,10.88,58.20,1.76,2.43,(0,1),True,'cp_dark')
    roof(3.67,7.39,10.68,12.02,66.28,66.92)
    for x in [3.94,7.12]:m.cylinder('cp_trim',(x,63.12,11.55),.15,3.1,12)
    for x in (4.63,6.40):win(x,10.87,66.88,.53,.59)
    # Limestone crest and the carved balcony's stone supports.
    m.face('cp_brass',[(5.04,67.36,10.908),(6.00,67.36,10.908),(5.83,66.98,10.908),(5.24,66.98,10.908)],normal=(0,0,1))
    for x in [-6.93,-4.6,-2.14,.36]:
        win(x,10.88,58.4,1.08,2.15,(0,1),True);win(x,10.88,61.5,.87,1.69)
    for x in [-1.8,.45]:win(x,-8.171,63.0,1.04,1.76,(0,-1))
    for x in [2.99,5.10,6.71]:win(x,-3.85,60.6,.86,1.55,(0,-1))
    for z in [-4.39,-2.24,-.15,1.65]:
        win(-13.68,z,59.0,1.12,2.14,(-1,0),True);win(-13.68,z,62.10,.83,1.58,(-1,0))
    for z in [-3.0,-1.18,.68,2.25]:win(15.136,z,58.60,1.29,1.67,(1,0),False,'cp_lit')
    for i,at,r in [(3,(-13.83,-5.48),1.78),(5,(-13.83,2.62),1.75),(8,(6.9,-5.54),2.20)]:
        for az in [-np.pi*.51,0,np.pi*.49,np.pi]:
            norm=(np.cos(az),np.sin(az));x,z=np.asarray(at)+np.asarray(norm)*(r-.12)
            win(x,z,62.13,.66,1.41,norm,True);win(x,z,64.77,.60,1.10,norm)
    for x,z,y in [(-8.4,-1.5,66.87),(-1.3,-4.0,69.6),(3.6,-3.8,66.35)]:
        box('cp_stone',x-.32,x+.32,y-.55,y+1.34,z-.33,z+.33);box('cp_trim',x-.43,x+.43,y+1.19,y+1.36,z-.44,z+.44)
    # Grounds: a playable terrace following the edge of the hill, not a street layer.
    y=57.59; terrace=Polygon([(-16,7.2),(-14.8,13.1),(-10.9,17.35),(7.6,17.05),(15.7,13.68),(17.6,7.6),(15.3,4.1),(9.0,6.2),(-9.4,5.0)])
    volume(terrace,53.20,y,'cp_slab'); edge=[(-15.0,12.13),(-14.8,13.1),(-10.9,17.35),(7.6,17.05),(15.7,13.68),(17.6,7.6)]
    for a,b in zip(edge,edge[1:]):stone_rail(m,c,a,b,y,mat='cp_trim')
    for x,z in [(-10.9,17.35),(7.6,17.05),(15.7,13.68),(17.6,7.6),(-14.8,13.1)]:
        m.lathe('cp_terracotta',(x,y+.15,z),.39,.56,[(0,.69),(.13,.64),(.85,1),(1,1)],12)
        m.lathe('vg_hedge',(x,y+.63,z),.42,.57,[(0,.8),(.25,1),(.76,.79),(1,.03)],12)
    # Continuous threshold from the west court to the inclined approach and terrace.
    x0,x1=-18.30,-16.31; z0,z1=10.07,11.73
    ramp=[(x0,g(x0,z0)+.027,z0),(x0,g(x0,z1)+.027,z1),(x1,y,z1),(x1,y,z0)]
    m.face('cp_slab',ramp,normal=(0,1,0));c.face('physics',ramp,normal=(0,1,0))
    ramp_top=[(x1,y,z0),(x1,y,z1),(-14.36,y,z1),(-14.36,y,z0)]
    m.face('cp_slab',ramp_top,normal=(0,1,0));c.face('physics',ramp_top,normal=(0,1,0))
    for z in (z0,z1):
        m.face('cp_slab',[(x0,g(x0,z)-.2,z),(x1,56.54,z),(-14.36,56.54,z),(-14.36,y,z)],normal=(0,0,1 if z==z1 else -1))
        m.face('cp_slab',[(x0,g(x0,z)-.19,z),(-14.36,y,z),(x1,y,z),(x0,g(x0,z)+.027,z)],normal=(0,0,1 if z==z1 else -1))
    low=Polygon([(-13.9,14.4),(-11.7,18.25),(-7.4,20.55),(-1.9,21.30),(8.4,19.70),(13.93,16.02),(16.1,13.10),(7.55,16.11),(-10.0,16.50)])
    volume(low,51.5,55.42,'cp_slab')
    for i,(a,b) in enumerate(zip(list(low.exterior.coords),list(low.exterior.coords)[1:])):
        if i<7:stone_rail(m,c,a,b,55.42,mat='cp_trim',height=.73)
    for x,z in [(-8.48,18.74),(-4.28,19.21),(2.10,18.55),(6.1,17.86),(11.62,16.43)]:
        m.lathe('vg_soil',(x,55.434,z),.56,.115,[(0,.84),(.36,1.),(1,.92)],14)
        m.lathe('vg_hedge',(x,55.47,z),.53,.77,[(0,.69),(.23,1.),(.57,.86),(.85,.73),(1,.10)],12)
    # Garden railing along the old boundary, with the west and east approaches open.
    fence(m,c,[(-16.5,-13),(-14.1,-15.35),(-11.3,-16.2),(-7.5,-16.4),(-4.6,-16.4),(-1.9,-15.9),(1.0,-15.55),(3.4,-14.7)],g,gate_after=(3,),plinth=.31)
    mask=union_all(native(C));clearance={}
    for name,mesh in [('visible',m),('collision',c)]:
        near=999.
        for k,vs in mesh.b.items():
            if not vs:continue
            for t in np.asarray(vs).reshape(-1,3,8)[:,:,:3]:
                d=MultiPoint([wp(x,z) for x,y,z in t]).convex_hull.distance(mask);near=min(near,d)
                if d<.13:raise ValueError((name,k,d,t.round(3).tolist()))
            for j,(x,y,z,nx,ny,nz,u,v) in enumerate(vs):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz];vs[j]=(X,y,Z,NX,ny,NZ,u,v)
        clearance[name]=near
    print('Native mesh clearance',clearance)
    return m,c


def trim_native():
    fp=WORLD/C/'buildings_mesh.bin';data=fp.read_bytes();out=bytearray(data[:12]);assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
    mask=union_all([PARTS[i] for i in REPLACED]).buffer(.024);p=12;removed={}
    for k in range(12):
        n,i=struct.unpack_from('<II',data,p);p+=8
        v=np.frombuffer(data,'<f4',3*n,p).reshape(-1,3);raw=data[p:p+24*n];p+=24*n;ix=np.frombuffer(data,'<i4',i,p).reshape(-1,3);p+=4*i
        vv=v[ix];xz=(vv[:,:,[0,2]]+center(C)-O)@R
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(vv[:,:,1].min(1)>52.5)&(vv[:,:,1].max(1)<72.1)
        if kill.any():removed[k]=int(kill.sum())
        keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    print('Trimmed native GTAB:',removed);assert p==len(data) and 75<sum(removed.values())<900
    fp.write_bytes(out)


def main():
    pa=argparse.ArgumentParser();pa.add_argument('--trim-native',action='store_true');opt=pa.parse_args();m,c=build()
    if opt.trim_native:trim_native()
    folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True)
    for k,mesh,tex in [('casa_pardo',m,images()),('casa_pardo_col',c,{})]:glb(folder/(k+'.glb'),mesh,tex,k)
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    items=[dict(id='casa_pardo_recinto',asset_id='casa_pardo',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='casa_pardo_col',collision_layer=4,ref_catastro=REF)]
    items+=planting('casa_pardo',[(-17,-17,1.27),(-14,-19.4,.72),(-11.9,-24.1,.81),(-7.3,-23.4,.63),(-16.1,-26.76,.72),(12.5,-14,.89),(16.5,-9,.78),(-18.4,10,.80),(-15.9,18,.77),(-13,21,.91),(-2,23,.72),(9.6,21.8,.72),(18.3,14.2,.74)],wp,union_all(native(C)))
    save(site/'zona.json',dict(id=ZONE,nombre='Casa Pardo',activa=True,version=1));save(site/'objetos.json',dict(items=items))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in ['casa_pardo','casa_pardo_col']});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text();lines=''.join(f'\t"ES.SDGC.BU.{REF}_part{i}": true,\n' for i in REPLACED)
    if REF not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+lines,1))

if __name__=='__main__':main()
