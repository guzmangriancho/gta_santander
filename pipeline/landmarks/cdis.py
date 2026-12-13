"""Villaflorida: replace the whole CDIS pavilion, and only that pavilion."""
import json
import struct
from math import cos, sin, pi

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy
from shapely.geometry import Polygon

from mas import CHUNK, ROOT, Elevation, loft, roof_skin, verify_clearance
from menendez_pelayo import rim, directed
from mortera_iglesia import Mesh, MATS, glb
from hernan_cortes import ground

REF='4127024VP3142E'
PART=f'ES.SDGC.BU.{REF}_part4'
ZONE='centro/cdis'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
ANCHOR=np.array((-1155.,-58.))
MATS.update({
    'cd_cream':('edbf74',.95,0,None), 'cd_lime':('f5e1bd',.92,0,None),
    'cd_wood':('503d2d',.85,0,None), 'cd_dark':('332d26',.9,0,None),
    'cd_glass':('414747',.38,.1,None), 'cd_pale':('c4b8a3',.85,0,None),
    'cd_sign':('ffffff',.92,0,'cd_sign'), 'cd_blue':('175670',.9,0,None),
    'cd_tile':('ffffff',.93,0,'mas_tile'),
})


def parcel():
    d=json.loads((CHUNK/'buildings_and_pois.json').read_text()); cc=np.array(d['chunk_center_world_xz'])
    rows=next(b['parts'] for b in d['buildings'] if b['ref_catastro']==REF)
    part=next(r for r in rows if r['part_id']==PART)
    return Polygon(np.asarray(part['outer_ring_local'])+cc),Polygon(part['outer_ring_local'])


def door(f,u,base,w,straight,h,frame='cd_wood'):
    f.box(frame,u,base+straight/2,.054,w+.20,straight+.06,.14)
    f.panel('cd_glass',u,base+straight*.5,.134,w-.06,straight)
    f.arch(u,base+straight,w/2,h,.14,frame,fill=None,width=.12,depth=.075)
    for j in range(16):
        a,b=pi*j/16,pi*(j+1)/16
        f.plane('cd_glass',[(u,base+straight),(u+w*.5*cos(a),base+straight+h*sin(a)),(u+w*.5*cos(b),base+straight+h*sin(b))],.136)
    f.box(frame,u,base+straight,.16,w,.045,.07)
    for x in [-w/4,0,w/4]:
        f.box(frame,u+x,base+straight*.52,.159,.036,straight*1.01,.065)
    f.box('cd_pale',u,base+.04,.17,w+.16,.10,.28)


def window(f,u,y,w,h,d=.09):
    f.box('cd_wood',u,y,d,w+.11,h+.11,.15)
    f.panel('cd_glass',u,y,d+.081,w,h)
    f.box('cd_wood',u,y,d+.10,.054,h,.054)
    f.box('cd_wood',u,y,d+.099,w,.054,.05)


def eave_trim(f,w,y,d):
    f.box('cd_lime',0,y,d,w,.11,.09)
    for u in np.linspace(-w*.48,w*.48,max(4,int(w*8))):
        f.box('cd_lime',u,y-.09,d,.065,.13,.095)
        f.plane('cd_lime',[(u-.034,y-.139),(u+.034,y-.139),(u,y-.228)],d+.05)


def facade(f,w,c):
    # Left doorway, broad central arch, two upper bays and enclosed timber gallery.
    door(f,-3.60,17.14,1.10,1.82,.30)
    door(f,-.25,17.82,2.85,1.80,.53)
    door(f,3.65,18.75,.97,1.32,.29)
    f.panel('cd_sign',-4.63,19.11,.135,.67,.87)
    f.box('cd_blue',-2.91,18.05,.069,.36,.14,.06)
    # A doorstep follows the native grade; no new terrain or courtyard mesh.
    for u,y,d,width in ((-3.60,17.14,.22,1.34),(-.25,17.82,.10,2.94),(3.65,18.75,.10,1.20)):
        low=min(ground(*f.xyz(u+k*width/2,0,d+.20)[::2]) for k in (-1,0,1))-.13
        for obj,mat in ((f,'cd_pale'),(c,'physics')):
            obj.box(mat,u,(y+low)/2,d,width,y-low,.48)
    for u in (-4.26,-2.95):
        for d in (.30,.74):
            y=ground(*f.xyz(u,0,d)[::2]); f.box('cd_pale',u,y+.43,d,.055,.87,.053)
        y=ground(*f.xyz(u,0,.54)[::2]); f.beam('cd_pale',u,y+.77,.27,u,y+.77,.77,.061)
    eave_trim(f,w-.04,21.99,.255)
    # Central dark wood bay, mullioned glazing, bracketed apron and small roof.
    f.box('cd_wood',-.05,20.42,.35,3.22,.65,.66)
    for u in (-1.56,-.79,0,.79,1.46):
        f.box('cd_wood',u,21.55,.69,.13,1.70,.14)
        f.box('cd_dark',u,20.38,.39,.13,.17,.66)
    for u in (-1.15,-.40,.37,1.13):
        window(f,u,21.63,.66,1.33,.69)
    for u in (-1.53,1.44):
        f.box('cd_wood',u,21.58,.32,.11,1.77,.71)
        f.box('cd_glass',u+(.061 if u>0 else -.061),21.61,.35,.035,1.19,.45)
    f.box('cd_wood',-.05,22.48,.36,3.43,.15,.84)
    eave_trim(f,3.42,22.49,.80)
    for a,b in ((-1.78,-.05),(-.05,1.68)):
        peak=lambda u: 22.55+.45*(1-abs(u+.05)/1.73)
        f.mesh.face('cd_tile',[f.xyz(a,peak(a),.88),f.xyz(b,peak(b),.88),f.xyz(b,peak(b),-.55),f.xyz(a,peak(a),-.55)],normal=(0,1,0))
    for u in (-3.30,3.24):
        f.box('cd_wood',u,20.56,.26,1.16,.20,.49)
        window(f,u,21.29,.71,1.34)
        f.box('cd_wood',u,21.11,.52,1.03,.06,.07)
        for v in np.linspace(u-.48,u+.48,7): f.box('cd_wood',v,20.84,.52,.037,.51,.042)
        f.beam('cd_lime',u-.75,21.78,.66,u,22.47,.66,.099)
        f.beam('cd_lime',u,22.47,.66,u+.75,21.78,.66,.099)
        f.plane('cd_wood',[(u-.73,21.80),(u+.73,21.80),(u,22.44)],.59)
        for s in (-1,1):
            f.mesh.face('cd_tile',[f.xyz(u,22.51,.68),f.xyz(u+s*.82,21.77,.68),f.xyz(u+s*.82,21.77,-.53),f.xyz(u,22.51,-.53)],normal=(0,1,0))


def make():
    p,_=parcel(); m,c=Mesh(),Mesh(); rim_y=22.02
    loft(m,p,11.4,16.48,'cd_pale');loft(m,p,16.48,rim_y,'cd_cream');loft(c,p,11.4,rim_y,'physics')
    ctr=np.array((p.centroid.x,p.centroid.y)); e=np.array((.9894,-.1455)); n=np.array((-.1455,-.9894))
    cover=p.buffer(.22,join_style='mitre')
    m.face('cd_wood',[(x,rim_y-.045,z) for x,z in list(cover.exterior.coords)[:4]],normal=(0,-1,0))
    roof_skin(m,cover,e,n,ctr,rim_y,2.09,'cd_tile')
    roof_skin(c,p,e,n,ctr,rim_y,2.09,'physics')
    for a,b in rim(p):
        f,w=directed(m,a,b)
        if f.normal[0]>.8:
            facade(f,w,Elevation(c,f.center,f.along))
        else:
            eave_trim(f,w+.12,21.96,.23)
            for u in (-w*.27,w*.27):
                window(f,u,20.05 if f.normal[1]>.8 else 20.43,.75,1.60)
                if f.normal[1]>.8: door(f,u,16.48,.76,1.37,.26)
            if f.normal[1]>.8:
                f.box('cd_lime',0,18.72,.068,w,.11,.19)
                f.box('cd_lime',0,16.60,.010,w,.18,.15)
    verify_clearance((m,c))
    for q in (m,c):
        for k,v in q.b.items(): q.b[k]=[(x-ANCHOR[0],y,z-ANCHOR[1],nx,ny,nz,u,w) for x,y,z,nx,ny,nz,u,w in v]
    return m,c


def trim():
    _,p=parcel();p=p.buffer(.012);path=CHUNK/'buildings_mesh.bin';raw=path.read_bytes(); at=12; out=bytearray(raw[:12]); cuts={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for g in range(12):
        n,m=struct.unpack_from('<II',raw,at);at+=8; v=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3); a=raw[at:at+24*n];at+=24*n
        ix=np.frombuffer(raw,'<i4',m,at).reshape(-1,3);at+=4*m
        cut=intersects_xy(p,v[:,0],v[:,2])[ix].all(axis=1)
        if cut.any(): cuts[g]=int(cut.sum())
        keep=ix[~cut];out+=struct.pack('<II',n,keep.size)+a+keep.tobytes()
    assert at==len(raw) and cuts in ({},{2:8,7:8,9:16,10:2}),cuts
    if cuts: path.write_bytes(out)
    print('CDIS native triangles:',cuts)


def register():
    def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='Centro de Documentación de la Imagen de Santander',activa=True,version=1))
    save(p/'objetos.json',{'items':[dict(id='cdis_pabellon',asset_id='cdis_pabellon',pos_xz=ANCHOR.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='cdis_colision',collision_layer=4)]})
    p=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(p.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(p.read_text())
    for k in ('cdis_pabellon','cdis_colision'):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
    save(p,d,1)


if __name__=='__main__':
    from mas import textures
    m,c=make(); images=textures(); im=Image.new('RGB',(192,256),'#efe5cf'); d=ImageDraw.Draw(im)
    d.text((96,27),'CDIS',anchor='mm',font=ImageFont.truetype('DejaVuSans-Bold.ttf',38),fill='#283432')
    d.rectangle((14,59,177,204),fill='#302d2b');d.ellipse((30,75,162,187),outline='#f3ede0',width=5)
    for s in (20,32,45): d.ellipse((96-s,131-s,96+s,131+s),outline='#9fa49c',width=3)
    d.text((96,229),'SANTANDER',anchor='mm',font=ImageFont.truetype('DejaVuSans.ttf',20),fill='#302d2b')
    images['cd_sign']=im; out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    glb(out/'cdis_pabellon.glb',m,images,'CDIS, pabellón de Villaflorida');glb(out/'cdis_colision.glb',c,{},'CDIS, colisión')
    trim();register()
