"""Casa Pombo, surveyed exterior of the Real Club de Regatas, Santander."""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon

from mortera_iglesia import Mesh, MATS, glb
from santa_lucia import shade_maps

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_29_11'
ASSETS = ROOT / 'assets/biblioteca/local/centro/casa_pombo/modelos'
REF = '5127301VP3152E'
ANCHOR = (-171.475, -44.625)
# The east front faces Infantas and Pombo plaza; X runs along the front.
ROT = np.array([[-.123, .992406668], [-.992406668, -.123]])
W = 16.75
Z = 16.75
MATS.update({
    'cp_wall': ('dbd8ce', .91, 0., None),
    'cp_trim': ('f1efdf', .86, 0., None),
    'cp_stone': ('afa99b', .94, 0., 'lucia_ashlar'),
    'cp_clay': ('a35b36', .88, 0., None),
    'cp_glass': ('394954', .49, .18, None),
    'cp_roof_flat': ('858586', .95, 0., None),
    'cp_glass_lit': ('647580', .52, .12, None),
    'cp_iron': ('25272a', .71, .22, None),
    'cp_zinc': ('686d71', .85, .15, None),
    'cp_shop': ('49403a', .87, 0., None),
    'cp_shopwarm': ('82725d', .80, 0., None),
})


def box(a, mat, x0, x1, y0, y1, z0, z1, tf=lambda p:p):
    q=[(x0,y0,z0),(x1,y0,z0),(x1,y0,z1),(x0,y0,z1),
       (x0,y1,z0),(x1,y1,z0),(x1,y1,z1),(x0,y1,z1)]
    for f in ((0,1,2,3),(4,7,6,5),(0,4,5,1),(1,5,6,2),(2,6,7,3),(3,7,4,0)):
        a.face(mat,[tf(q[i]) for i in f])


def arch_panel(a, mat, x, width, floor, rise, crown, z, tf):
    x0,x1=x-width/2,x+width/2
    base=[(x0,floor,z),(x1,floor,z),(x1,rise,z),(x0,rise,z)]
    a.face(mat,[tf(p) for p in base]);
    arc=[(x+math.cos(t)*width/2,rise+math.sin(t)*crown,z) for t in np.linspace(0,math.pi,13)]
    for u,v in zip(arc,arc[1:]):
        a.face(mat,[tf((x,rise,z)),tf(u),tf(v)])
    return arc


def window(a,x,bottom,story,j,tf,bay=False):
    y1=bottom+2.35
    glass='cp_glass_lit' if (j+story*2)%5 in (0,1) else 'cp_glass'
    def b(mat,x0,x1,y0,y1,z0,z1): box(a,mat,x0,x1,y0,y1,z0,z1,tf)
    if bay:
        # Three curved-mirador faces, modeled as a shallow faceted bow.
        pts=[(-1.39,.05),(-.96,.67),(.96,.67),(1.39,.05)]
        y0=bottom-.10; yt=y1+.24
        for (u,z),(v,w) in zip(pts,pts[1:]):
            a.face(glass,[tf((x+u,y0,z+Z)),tf((x+v,y0,w+Z)),tf((x+v,yt,w+Z)),tf((x+u,yt,z+Z))])
            for yy in (y0+.01,y0+.83,yt-.05):
                a.beam('cp_trim',tf((x+u,yy,z+Z+.025)),tf((x+v,yy,w+Z+.025)),.07)
        for u,z in pts+[(-.32,.67),(.32,.67)]:
            a.beam('cp_trim',tf((x+u,y0,z+Z+.035)),tf((x+u,yt,z+Z+.035)),.066)
        b('cp_trim',x-1.44,x+1.44,yt,yt+.16,Z-.04,Z+.74)
        return
    half=.69
    b(glass,x-half,x+half,bottom,y1,Z+.014,Z+.028)
    for off in (-half,0,half): b('cp_trim',x+off-.067,x+off+.067,bottom-.08,y1+.08,Z+.03,Z+.10)
    for h in (bottom-.045,bottom+1.67,y1): b('cp_trim',x-half-.10,x+half+.10,h-.045,h+.045,Z+.027,Z+.115)
    b('cp_trim',x-half-.19,x+half+.19,bottom-.17,bottom-.055,Z+.01,Z+.18)
    a.beam('cp_trim',tf((x-.94,y1+.11,Z+.18)),tf((x,y1+.26,Z+.18)),.10)
    a.beam('cp_trim',tf((x,y1+.26,Z+.18)),tf((x+.94,y1+.11,Z+.18)),.10)
    b('cp_clay',x-.13,x+.13,y1+.12,y1+.37,Z+.115,Z+.27)


def rail(a,x0,x1,y,z,tf):
    for off in (0.,.79):
        a.beam('cp_iron',tf((x0,y+off,z)),tf((x1,y+off,z)),.043)
    for ii,x in enumerate(np.linspace(x0,x1,max(2,int((x1-x0)/.175)+1))):
        a.beam('cp_iron',tf((x,y,z)),tf((x,y+.79,z)),.025)
        if ii%2==0:
            a.beam('cp_iron',tf((x-.047,y+.16,z)),tf((x+.047,y+.47,z)),.017)


def balcony(a,x,y,w,depth,tf):
    x0,x1=x-w/2,x+w/2
    box(a,'cp_trim',x0-.06,x1+.06,y-.17,y,Z,Z+depth+.05,tf)
    rail(a,x0,x1,y+.06,Z+depth,tf)
    for end in (x0,x1):
        for xx in (0.13,depth-.02):
            a.beam('cp_iron',tf((end,y+.055,Z+xx)),tf((end,y+.85,Z+xx)),.03)
        a.beam('cp_iron',tf((end,y+.85,Z+.09)),tf((end,y+.85,Z+depth)),.043)
    for off in (-w*.36,w*.36):
        box(a,'cp_clay',x+off-.08,x+off+.08,y-.38,y-.16,Z+.015,Z+min(.3,depth),tf)


def facade(a, side):
    t=side*math.pi/2; co,si=round(math.cos(t)),round(math.sin(t))
    def tf(p): x,y,z=p; return (co*x+si*z,y,-si*x+co*z)
    def b(mat,x0,x1,y0,y1,z0,z1): box(a,mat,x0,x1,y0,y1,z0,z1,tf)
    n = 9 if side in (0,2) else 8
    bays=np.linspace(-14.65,14.65,n)
    for j,x in enumerate(bays):
        door=side==0 and j==4 or side in (1,3) and j==n//2
        y0=4.30 if door else 4.80
        glass='cp_shop' if door else ('cp_glass_lit' if j%4==3 else 'cp_glass')
        w=2.58 if door else 2.63
        arc=arch_panel(a,glass,x,w,y0,8.65,.42,Z+.058,tf)
        for off in (-w/2,w/2): b('cp_trim',x+off-.065,x+off+.065,y0,8.67,Z+.04,Z+.116)
        for u,v in zip(arc,arc[1:]):
            for xx in (0.,.16):
                p=(x+(u[0]-x)*(1+xx),8.65+(u[1]-8.65)*(1+xx),Z+.09)
                q=(x+(v[0]-x)*(1+xx),8.65+(v[1]-8.65)*(1+xx),Z+.09)
                a.beam('cp_stone',tf(p),tf(q),.074)
        b('cp_shopwarm',x-.023,x+.023,y0,8.87,Z+.065,Z+.115)
        b('cp_shopwarm',x-w/2,x+w/2,y0+1.86,y0+1.92,Z+.065,Z+.115)
        if not door:
            b('cp_stone',x-w/2-.13,x+w/2+.13,y0-.11,y0,Z+.06,Z+.19)
        else:
            b('cp_trim',x-1.39,x+1.39,9.04,9.21,Z+.08,Z+.49)
            b('cp_shopwarm',x-.90,x+.90,6.85,6.93,Z+.12,Z+.17)
            for sg in (-1,1):
                b('cp_shopwarm',x+sg*.54-.07,x+sg*.54+.07,5.78,6.21,Z+.125,Z+.24)
            for sg in (-1,1):
                a.beam('cp_iron',tf((x+sg*1.72,7.5,Z+.08)),tf((x+sg*1.72,7.74,Z+.43)),.09)
                b('cp_glass_lit',x+sg*1.72-.13,x+sg*1.72+.13,7.71,8.04,Z+.33,Z+.60)
    for h in (4.35,9.48,13.46,17.08,21.05,22.40):
        b('cp_trim',-W-.12,W+.12,h-.10,h+.11,Z-.02,Z+.32)
    for j,x in enumerate(bays):
        for k,h in enumerate((9.76,13.70,17.37)):
            bowed=side in (0,2) and j in (0,n-1)
            window(a,x,h,k,j,tf,bowed)
            if k==0 and side==0: continue
            width=2.82 if bowed else 1.98
            balcony(a,x,h-.09,width,.78 if bowed else .44,tf)
        b('cp_glass',x-.58,x+.58,21.46,21.95,Z+.02,Z+.047)
        for zz in (x-.64,x+.60): b('cp_trim',zz,zz+.06,21.36,22.03,Z+.025,Z+.116)
        b('cp_trim',x-.65,x+.65,21.97,22.06,Z+.02,Z+.13)
    if side==0:
        balcony(a,0,9.67,32.0,.75,tf)
        balcony(a,0,17.28,8.65,.64,tf)
        for x in (-2.32,2.32):
            b('cp_trim',x-.25,x+.25,9.67,17.23,Z-.04,Z+.54)
            for h in (9.7,16.86): b('cp_trim',x-.42,x+.42,h,h+.31,Z-.05,Z+.64)
            b('cp_clay',x-.48,x+.48,16.98,17.18,Z+.12,Z+.69)
        b('cp_wall',-1.67,1.67,21.09,25.04,Z-.35,Z+.45)
        b('cp_trim',-1.87,1.87,24.89,25.22,Z-.41,Z+.64)
        a.beam('cp_trim',tf((-1.88,25.21,Z+.50)),tf((0,25.61,Z+.50)),.23)
        a.beam('cp_trim',tf((0,25.61,Z+.50)),tf((1.88,25.21,Z+.50)),.23)
        a.disc('cp_clay',tf((0,23.79,Z+.47)),.66,(0,0,1),18)
    for x in np.linspace(-16.15,16.15,18):
        b('cp_clay',x-.095,x+.095,21.92,22.58,Z+.10,Z+.39)
        b('cp_trim',x-.12,x+.12,22.81,23.46,Z+.10,Z+.40)
    b('cp_trim',-W-.28,W+.28,22.37,22.79,Z-.16,Z+.57)
    b('cp_trim',-W-.12,W+.12,22.79,23.06,Z-.05,Z+.33)


def roof(a):
    o, i, well = 16.65, 9.3, 6.16
    for side in range(4):
        t=side*math.pi/2; co,si=round(math.cos(t)),round(math.sin(t))
        def tf(p): x,y,z=p; return (co*x+si*z,y,-si*x+co*z)
        a.face('cp_zinc',[tf(p) for p in ((-o,22.73,o),(-i,24.18,i),(i,24.18,i),(o,22.73,o))])
        a.face('cp_roof_flat',[tf(p) for p in ((-i,24.18,i),(i,24.18,i),(well,24.18,well),(-well,24.18,well))],normal=(0,1,0))
        box(a,'cp_trim',-well-.13,well+.13,20.09,24.20,well-.14,well+.12,tf)
        for x in (-9.95,-6.30,-2.70,2.70,6.30,9.95):
            box(a,'cp_zinc',x-.62,x+.62,23.04,23.60,12.23,13.48,tf)
            box(a,'cp_glass',x-.49,x+.49,23.20,23.59,13.44,13.49,tf)
    box(a,'cp_zinc',-well,well,17.01,18.14,-well,well)
    for x in (-4.45,4.45):
        box(a,'cp_wall',x-1.24,x+1.24,18.14,23.82,-4.90,4.90)
        box(a,'cp_trim',x-1.36,x+1.36,23.82,24.05,-5,5)
    for x in (-14.25,14.25):
        for z in (-14.25,14.25):
            # Four corner zinc cupolas, each with a small lantern and upper railing.
            a.lathe('cp_zinc',(x,22.54,z),2.53,4.42,[(0,1),(.15,.98),(.38,.76),(.69,.51),(1,.45)],8)
            a.lathe('cp_zinc',(x,26.65,z),1.24,2.14,[(0,1),(.15,.94),(.84,.94),(1,1.05)],8)
            a.cylinder('cp_zinc',(x,28.79,z),1.18,.22,8)
            for j in range(8):
                t=(j+.50)*math.tau/8; nh=(math.cos(t),0,math.sin(t)); fx=x+nh[0]*1.01; fz=z+nh[2]*1.01
                a.disc('cp_glass',(fx,27.78,fz),.32,nh,12)
                a.cylinder('cp_iron',(x+math.cos(j*math.tau/8)*1.37,26.69,z+math.sin(j*math.tau/8)*1.37),.033,.74,6)
                u=j*math.tau/8;v=(j+1)*math.tau/8
                a.beam('cp_iron',(x+math.cos(u)*1.37,27.42,z+math.sin(u)*1.37),(x+math.cos(v)*1.37,27.42,z+math.sin(v)*1.37),.04)
            a.cylinder('cp_iron',(x,29.0,z),.038,1.04,6)
    for x in (-14.25,14.25):
        box(a,'cp_trim',x-1.50,x+1.50,22.82,24.11,Z-.31,Z+.27)
        a.disc('cp_clay',(x,23.54,Z+.292),.76,(0,0,1),20)


def build():
    a,c=Mesh(),Mesh()
    box(a,'cp_stone',-W,W,3.48,9.6,-Z,Z)
    # Surround the lightwell with wall strips rather than capping it at cornice height.
    for x0,x1,z0,z1 in ((-W,-6.15,-Z,Z),(6.15,W,-Z,Z),(-6.15,6.15,-Z,-6.15),(-6.15,6.15,6.15,Z)):
        box(a,'cp_wall',x0,x1,9.60,22.51,z0,z1)
    box(c,'physics',-W,W,3.43,22.6,-Z,Z)
    for side in range(4): facade(a,side)
    roof(a)
    for mesh in (a,c):
        for buf in mesh.b.values():
            for k,(x,y,z,nx,ny,nz,u,v) in enumerate(buf):
                X,Z1=ROT@[x,z]; NX,NZ=ROT@[nx,nz];buf[k]=(X,y,Z1,NX,ny,NZ,u,v)
    return a,c


def trim_native():
    data=json.loads((CHUNK/'buildings_and_pois.json').read_text())
    building=next(b for b in data['buildings'] if b['ref_catastro']==REF)
    outline=union_all([Polygon(p['outer_ring_local']).buffer(0) for p in building['parts']]).buffer(.075)
    path=CHUNK/'buildings_mesh.bin';raw=path.read_bytes()
    magic,ver,n=struct.unpack_from('<4sII',raw)
    assert (magic,ver,n)==(b'GTAB',2,12)
    pos=12;out=bytearray(raw[:12]);count=0
    for _ in range(n):
        nv,ni=struct.unpack_from('<II',raw,pos);pos+=8
        v=np.frombuffer(raw,'<f4',nv*3,pos).reshape(-1,3)
        attrs=raw[pos:pos+24*nv];pos+=24*nv
        i=np.frombuffer(raw,'<i4',ni,pos).reshape(-1,3);pos+=ni*4
        mask=intersects_xy(outline,v[:,0],v[:,2])[i].all(axis=1); count+=int(mask.sum())
        keep=i[~mask];out+=struct.pack('<II',nv,keep.size)+attrs+keep.tobytes()
    if pos!=len(raw) or not 180<=count<=3000:
        raise ValueError(f'Parcel not in original state: {count} triangles selected')
    path.write_bytes(out); print(f'Trimmed {count} original Casa Pombo triangles')


def register():
    def save(p,d):p.write_text(json.dumps(d,ensure_ascii=False,indent=2)+'\n')
    zone=ROOT/'assets/mapa/zonas/centro/casa_pombo';zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',{'id':'centro/casa_pombo','nombre':'Casa Pombo y Real Club de Regatas','version':1,'activa':True})
    save(zone/'objetos.json',{'items':[{'id':'casa_pombo','asset_id':'casa_pombo','pos_xz':ANCHOR,'snap_to_ground':False,'is_building':True,'collision_asset_id':'casa_pombo_colision','collision_layer':4}]})
    for file,fn in [('assets/mapa/indice_zonas.json','zones'),('assets/biblioteca/catalogo/indice.json','models')]:
        p=ROOT/file;d=json.loads(p.read_text());
        if fn=='zones':
            if 'centro/casa_pombo' not in d['zonas']:d['zonas'].append('centro/casa_pombo');save(p,d)
        else:
            for name in ('casa_pombo','casa_pombo_colision'):
                d['recursos']['modelos'][name]=f'assets/biblioteca/local/centro/casa_pombo/modelos/{name}.glb'
            p.write_text(json.dumps(d,ensure_ascii=False,indent=1)+'\n')
    for file,suffix in [('world/WorldChunk.gd',': true'),('assets/AutoFacadeSystem.gd','')]:
        p=ROOT/'game/scripts'/file;s=p.read_text()
        if REF not in s:
            needle='\t"5227302VP3152E"'+suffix+','
            assert s.count(needle)==1
            p.write_text(s.replace(needle,needle+f'\n\t"{REF}"{suffix},'))


def main():
    p=argparse.ArgumentParser();p.add_argument('--trim-native',action='store_true');args=p.parse_args()
    a,c=build(); ASSETS.mkdir(parents=True,exist_ok=True)
    glb(ASSETS/'casa_pombo.glb',a,shade_maps(),'Casa Pombo, Real Club de Regatas')
    glb(ASSETS/'casa_pombo_colision.glb',c,{},'Casa Pombo, colisión exterior')
    if args.trim_native:trim_native()
    register()


if __name__=='__main__':main()
