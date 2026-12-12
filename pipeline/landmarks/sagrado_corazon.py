"""Church of the Sagrado Corazón and its San José entrance, Santander."""
import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon
from mortera_iglesia import Mesh, MATS, glb

ROOT=Path(__file__).resolve().parents[2]
CHUNK=ROOT/'data/processed/world/chunks/c_28_12'
REF='5028016VP3152G'
APRON_REF='5028017VP3152G'
ORIGIN=(-339.5,-140.)
THETA=math.atan2(-.954,.301)
S,C=math.sin(THETA),math.cos(THETA)
BASE=13.82
ASSET='assets/biblioteca/local/centro/sagrado_corazon/modelos'
ZONE='centro/sagrado_corazon'
MATS.update({
 'sc_stone':('dbcfb5',.96,0,None), 'sc_shadow':('a2947d',.92,0,None),
 'sc_trim':('f3e7cd',.93,0,None), 'sc_wall':('eee8d9',.96,0,None),
 'sc_found':('aba599',.96,0,None), 'sc_tile':('9c7060',.89,0,None),
 'sc_glass':('3d4c58',.45,.10,None), 'sc_gloom':('3e362f',.84,0,None),
 'sc_door':('51433a',.93,0,None), 'sc_iron':('38433c',.75,.25,None),
 'sc_bronze':('53746a',.83,.16,None), 'sc_gold':('d6be78',.65,.12,None),
})


def part_data(ref=REF):
    return next(b for b in json.loads((CHUNK/'buildings_and_pois.json').read_text())['buildings'] if b['ref_catastro']==ref)['parts']


def world(x,z): return ORIGIN[0]+C*x+S*z,ORIGIN[1]-S*x+C*z

def local(x,z):
    x-=ORIGIN[0]; z-=ORIGIN[1]
    return C*x-S*z,S*x+C*z


def surface(x,z,grid):
    x,z=world(x,z); u,v=np.clip([(x+692)/5,(z+560)/5],0,99.999)
    i,j=int(u),int(v); u-=i; v-=j
    a,b,c,d=grid[j,i],grid[j,i+1],grid[j+1,i],grid[j+1,i+1]
    return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))


def build():
    a,c=Mesh(),Mesh(); stone='sc_stone'; trim='sc_trim'; wall='sc_wall'; roof='sc_tile'; dark='sc_glass'
    body=a.box_outward
    def block(m,x0,x1,y0,y1,z0,z1,physical=False):
        p=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2); s=(x1-x0,y1-y0,z1-z0)
        body(m,p,s)
        if physical: c.box('physics',p,s)
    def face(m,pts,n): a.face(m,pts,normal=n)
    def solid_ring(m,pts,y0,y1,physical=False):
        winding = 1 if Polygon(pts).exterior.is_ccw else -1
        for p,q in zip(pts,pts[1:]+pts[:1]):
            v=[(p[0],y0,p[1]), (q[0],y0,q[1]),(q[0],y1,q[1]),(p[0],y1,p[1])]
            a.face(m,v,normal=(winding*(q[1]-p[1]),0,winding*(p[0]-q[0])))
            if physical: c.face('physics',v)
        a.polygon(m,Polygon(pts),y1)
        if physical: c.polygon('physics',Polygon(pts),y1)
    def gable(x0,x1,z0,z1,eave,ridge):
        mid=(x0+x1)/2
        for edge,sg in ((x0,-1),(x1,1)):
            face(roof,[(edge,eave,z0),(edge,eave,z1),(mid,ridge,z1),(mid,ridge,z0)],(sg*.65,1,0))
        for z,n in ((z0,-1),(z1,1)):
            face(stone,[(x0,eave,z),(x1,eave,z),(mid,ridge,z)],(0,0,n))
    def pointed(transform,x,low,width,spring,apex,panel=dark,profile=True,tracks=2,mullion=True):
        half=width/2
        vv=[(x-half,low),(x+half,low),(x+half,spring)]
        vv += [(x+half*(1-t)**.69,spring+(apex-spring)*t) for t in np.linspace(.1,1,10)]
        vv += [(x-half*(1-t)**.69,spring+(apex-spring)*t) for t in np.linspace(.9,0,10)]
        p=transform(x,(low+spring)/2,.014)
        normal=np.subtract(transform(x,low,1),transform(x,low,0))
        for u,v in zip(vv,vv[1:]+vv[:1]):
            a.face(panel,[p,transform(*u,.014),transform(*v,.014)],normal=normal)
        if profile:
            for k in range(tracks):
                xx=1+.145*k; yy=.16*k
                path=[transform(x+(u-x)*xx,y+(yy if y>low+.05 else 0),.05+k*.065) for u,y in vv[1:]+vv[:1]]
                for u,v in zip(path,path[1:]): a.beam(trim,u,v,.094+k*.025)
        if mullion:
            a.beam(stone,transform(x,low,.07),transform(x,apex-.12,.07),.085)
            if spring-low>1.8:
                a.beam(stone,transform(x-half,low+(spring-low)*.58,.075),transform(x+half,low+(spring-low)*.58,.075),.072)
    def front(z): return lambda u,y,o:(u,y,z+o)
    def back(z): return lambda u,y,o:(-u,y,z-o)
    def side(x,sign): return lambda u,y,o:(x+sign*o,y,u*sign)
    # Three naves, a taller red gable and the polygonal apse at the east.
    block(stone,-11.8,11.2,BASE-3,BASE+10.8,-46.3,-8.8,True)
    block(wall,-6.5,5.8,BASE+10.68,BASE+16.5,-47.8,-8.5,True)
    gable(-6.85,6.14,-48.4,-8.32,BASE+16.42,BASE+20.)
    for sg,x in ((-1,-11.8),(1,11.2)):
        inside=-6.30 if sg<0 else 5.7
        face(roof,[(x+sg*.23,BASE+10.72,-46.6),(x+sg*.23,BASE+10.72,-8.55),(inside,BASE+13.4,-8.55),(inside,BASE+13.4,-46.6)],(sg*.5,1,0))
        for z in (-12.5,-18.3,-24.1,-29.9,-35.7,-41.5):
            pointed(side(x,sg),z*sg,BASE+4.7,1.32,BASE+7.5,BASE+9.05)
            pointed(side(inside,sg),z*sg,BASE+13.52,1.18,BASE+14.92,BASE+16.,tracks=1)
        for z in (-9.7,-15.4,-21.2,-27,-32.8,-38.6,-44.4):
            x0,x1=sorted([x+sg*1.05,x-sg*.09]); block(trim,x0,x1,BASE-1.2,BASE+10.4,z-.44,z+.44)
            body(stone,(x+sg*.55,BASE+10.46,z),(1.18,.26,1.02))
    ap=[(-6.4,-45.),(-6.4,-50.4),(-4.45,-54.0),(-.7,-56.0),(3.25,-55.35),(5.75,-52.8),(6.04,-47.0)]
    solid_ring(stone,ap,BASE-2.5,BASE+15.9,True)
    for p,q in zip(ap[:-1],ap[1:]):
        face(roof,[(p[0],BASE+15.9,p[1]),(q[0],BASE+15.9,q[1]),(-.2,BASE+20.,-46.4)],(0,1,0))
        t=np.subtract(q,p); t=t/np.linalg.norm(t); n=np.array([t[1],-t[0]])
        mid=np.add(p,q)*.5
        if n @ (mid-np.array([0.,-49.]))<0: n=-n
        def tf(u,y,o):
            x,z=mid+u*t+o*n; return (x,y,z)
        pointed(tf,0,BASE+6.7,1.22,BASE+11.45,BASE+13.9,tracks=1)
    # Attached facades preserve the forms either side of the tower.
    for x0,x1,z0,z1,height,bays in ((-23,-5.75,-12.9,-3.57,19.,4),(4.65,23.1,-12.9,-3.2,18.5,5)):
        block(wall,x0,x1,BASE-3.3,BASE+height,z0,z1,True)
        face(roof,[(x0-.09,BASE+height,z1+.09),(x1+.09,BASE+height,z1+.09),((x0+x1)/2,BASE+height+3,z0+1)],(0,1,0))
        gable(x0-.11,x1+.11,z0,z1,BASE+height,BASE+height+2.8)
        for x in np.linspace(x0+1.75,x1-1.75,bays):
            for level in range(4):
                y=BASE+1.05+3.42*level
                if level==0 and abs(x)>16:
                    pointed(front(z1),x,y,1.34,y+1.45,y+2.15,tracks=1,mullion=False)
                else:
                    block(dark,x-.52,x+.52,y,y+1.62,z1+.015,z1+.035)
                    block(trim,x-.68,x+.68,y-.13,y-.01,z1+.02,z1+.23)
                    for sg in (-1,1): a.beam(stone,(x-.38,y-.45,z1+.02),(x+.38,y-.45+.23*sg,z1+.02),.067)
            y=BASE+height-3.2
            for o in (-.47,.47): pointed(front(z1),x+o,y,.63,y+.80,y+1.35,tracks=1,mullion=False)
            face(trim,[(x-1.27,BASE+height,z1+.12),(x+1.27,BASE+height,z1+.12),(x,BASE+height+1.45,z1+.12)],(0,0,1))
            body(trim,(x,BASE+height+1.48,z1+.13),(.27,.72,.28))
    block(wall,-5.76,4.66,BASE-2.8,BASE+15.5,-12.93,-2.78,True)
    gable(-5.8,4.71,-12.94,-2.75,BASE+15.5,BASE+18.5)
    # Tower rises in three square stages. Front and side get deep-looking Gothic panels.
    cx=-.48
    for y0,y1,r in ((BASE-1.8,BASE+10.25,3.23),(BASE+10.22,BASE+22.16,3.04),(BASE+22.11,BASE+31.77,2.72)):
        block(stone,cx-r,cx+r,y0,y1,-r+.12,r+.12,True)
        for h,k in ((y1-.42,.18),(y1-.06,.28),(y0+.13,.12)):
            block(trim,cx-r-k,cx+r+k,h-.12,h+.12,-r-k+.12,r+k+.12)
        for dx in (-r,r):
            for z in (-r+.12,r+.12): body(trim,(cx+dx,(y0+y1)/2,z),(.40,y1-y0,.41))
        for k in range(7):
            t=cx-r+.45+k*(2*r-.9)/6
            body(trim,(t,y1-.82,r+.23),(.22,.56,.37))
    for side_normal in (-1,1):
        c.face("physics",[(cx-1.7,BASE-.03,3.402),(cx+1.7,BASE-.03,3.402),(cx+1.7,BASE+7,3.402),(cx-1.7,BASE+7,3.402)],normal=(0,0,side_normal))
    for f,center in ((front(3.38),cx),(side(cx+3.26,1),.12)):
        pointed(f,center,BASE+.15,3.03,BASE+3.95,BASE+6.87,panel='sc_door',tracks=4)
        for j in (-1,1):
            a.beam('sc_iron',f(center+j*.59,BASE+1.4,.33),f(center+j*.59,BASE+1.88,.33),.046)
    for r,y0,spring,apex,width in ((3.04,BASE+11.68,BASE+16.92,BASE+20.35,2.58),(2.72,BASE+22.94,BASE+27.68,BASE+30.15,2.16)):
        for f,center in ((front(r+.13),cx),(back(-r+.105),-cx),(side(cx+r+.01,1),.12),(side(cx-r-.01,-1),-.12)):
            pointed(f,center,y0,width,spring,apex,panel='sc_gloom' if r<3 else dark,tracks=3)
            if r<3:
                for y in np.arange(y0+.18,spring,.32): a.beam('sc_shadow',f(center-width*.43,y,.072),f(center+width*.43,y,.072),.063)
    for f,center in ((front(2.87),cx),(side(cx+2.74,1),.12)):
        yy=BASE+31.37
        loc=f(center,yy,.08); norm=np.subtract(f(center,yy,1),f(center,yy,0))
        a.disc(trim,loc,.65,norm,28); a.disc('sc_iron',f(center,yy,.103),.53,norm,28)
        for t in range(12):
            phi=t*math.pi/6
            p=f(center+math.sin(phi)*.41,yy+math.cos(phi)*.41,.127)
            q=f(center+math.sin(phi)*.46,yy+math.cos(phi)*.46,.127)
            a.beam('sc_gold',p,q,.025)
        for x,y in ((.12,.26),(-.35,.08)): a.beam('sc_gold',f(center,yy,.13),f(center+x,yy+y,.13),.039)
    def pin(x,z,y,r,h):
        a.lathe(trim,(x,y,z),r,h,[(0,1),(.20,1),(.25,.67),(.32,.92),(.39,.65),(.91,.10),(1,.02)],8)
    for dx in (-2.35,2.35):
        for z in (-2.24,2.48): pin(cx+dx,z,BASE+31.69,.48,3.35)
    y_sp=BASE+31.6
    a.lathe('sc_shadow',(cx,y_sp,.12),1.82,10.85,[(0,1),(.17,.95),(.20,.76),(.32,.62),(1,.035)],8)
    for k in range(8):
        th=(k+.5)*math.pi/4
        def ray(r,y): return (cx+r*math.cos(th),y,.12+r*math.sin(th))
        a.beam(trim,ray(1.89,y_sp),ray(1.61,y_sp+2.38),.123)
        a.beam(trim,ray(1.61,y_sp+2.38),ray(.055,y_sp+10.9),.139)
        for j in range(6):
            frac=(j+1)/9; r=1.63*(1-frac); y=y_sp+2.30+8.55*frac
            pin(cx+math.cos(th)*r,.12+math.sin(th)*r,y,.17,.54)
    a.beam('sc_iron',(cx,BASE+42.35,.12),(cx,BASE+43,.12),.066)
    a.beam('sc_iron',(cx-.21,BASE+42.79,.12),(cx+.21,BASE+42.79,.12),.062)
    # Terraced apron against the real San José grade. Decorative steps ride a smooth collision ramp.
    grid=np.fromfile(CHUNK/'terrain_heightmap.bin','<f4').reshape(101,101)
    left,right=-20.9,20.4; inner,lip,far=3.37,7.7,13.95
    def land(x): return max(BASE+.23,surface(x,lip,grid)+.41)
    def grade(x,z):
        u=min(1.,max(0.,(z-lip)/(far-lip)))
        return land(x)*(1-u)+(surface(x,far,grid)+.315)*u
    sections=sorted(set([left,right,-5.,-.48,3.9,7.2,11.7,15.2]+list(np.arange(-20,20,2.5))))
    def quad(m,pts): face(m,pts,(0,1,0)); c.face('physics',pts,normal=(0,1,0))
    for u,v in zip(sections,sections[1:]):
        for r,t in ((-3.13,inner),(inner,lip)):
            quad('sc_found',[(u,land(u),r),(v,land(v),r),(v,land(v),t),(u,land(u),t)])
        for i in range(10):
            lo=lip+(far-lip)*i/10; hi=lip+(far-lip)*(i+1)/10
            # Left end blends with the higher natural approach instead of floating above it.
            al,bl=grade(u,lo),grade(v,lo); ar,br=grade(u,hi),grade(v,hi)
            face('sc_found',[(u,al,lo),(v,bl,lo),(v,bl,hi),(u,al,hi)],(0,1,0))
            face(stone,[(u,al,hi),(v,bl,hi),(v,br,hi),(u,ar,hi)],(0,0,1))
            c.face('physics',[(u,al,lo),(v,bl,lo),(v,br,hi),(u,ar,hi)],normal=(0,1,0))
    for x in (left,3.88,right):
        for z in (7.77,9.8,11.8,13.7):
            yy=grade(x,z); a.beam('sc_iron',(x,yy,z),(x,yy+.85,z),.061)
        a.beam('sc_iron',(x,grade(x,7.77)+.85,7.77),(x,grade(x,13.7)+.85,13.7),.071)
    # Low stone retaining face at the apron edge rather than a freestanding 5 m utility block.
    for u,v in zip(sections,sections[1:]):
        ya,yb=grade(u,far),grade(v,far)
        face(stone,[(u,ya-.52,far),(v,yb-.52,far),(v,yb,far),(u,ya,far)],(0,0,1))
    # Raised Sacred Heart figure beside the stairs; silhouette simplified.
    x,z=8.25,5.85; yy=land(x)
    for w,d,h,y in ((2.10,1.8,.27,0),(1.64,1.38,.24,.27),(1.11,.97,1.37,.51),(1.38,1.15,.29,1.88)):
        block(trim,x-w/2,x+w/2,yy+y,yy+y+h,z-d/2,z+d/2,True)
    a.lathe('sc_bronze',(x,yy+2.17,z),.40,1.43,[(0,.92),(.32,.82),(.68,.70),(.82,.97),(.95,.54),(1,.42)],10)
    a.lathe('sc_bronze',(x,yy+3.57,z),.19,.38,[(0,.68),(.23,1),(.71,.89),(1,.32)],10)
    for sg in (-1,1): a.beam('sc_bronze',(x,yy+3.45,z),(x+sg*.81,yy+3.34,z+.15),.18,.16)
    # Keep unaffected neighboring Catastro buildings intact; the inner court is simplified.
    poly=part_data()[1]['outer_ring_local']; p=[local(x-442,z-310) for x,z in poly]
    solid_ring('sc_found',p,BASE-4.5,BASE-.20,True)
    for mesh in (a,c):
        for buf in mesh.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(buf):
                buf[i]=(C*x+S*z,y,-S*x+C*z,C*nx+S*nz,ny,-S*nx+C*nz,u,v)
    return a,c


def trim_native():
    outline=union_all([Polygon(p['outer_ring_local']).buffer(0) for p in part_data()+part_data(APRON_REF)]).buffer(.022)
    p=CHUNK/'buildings_mesh.bin'; raw=p.read_bytes()
    magic,ver,count=struct.unpack_from('<4sII',raw)
    if (magic,ver)!=(b'GTAB',2): raise ValueError('Unexpected mesh schema')
    off=12; out=bytearray(raw[:12]); removed=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',raw,off); off+=8
        vs=np.frombuffer(raw,'<f4',nv*3,off).reshape(-1,3); attr=raw[off:off+24*nv]; off+=24*nv
        tri=np.frombuffer(raw,'<i4',ni,off).reshape(-1,3); off+=4*ni
        mask=intersects_xy(outline,vs[:,0],vs[:,2])[tri].all(axis=1)
        keep=tri[~mask]; removed+=int(mask.sum()); out+=struct.pack('<II',nv,keep.size)+attr+keep.tobytes()
    if off!=len(raw) or not 40<=removed<=750: raise ValueError(f'Unexpected count {removed}')
    p.write_bytes(out); print('Replaced native triangles:',removed)


def register():
    def save(p,d,n=2): p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',{'id':ZONE,'nombre':'Iglesia del Sagrado Corazón (Jesuitas)','activa':True,'version':1})
    save(zone/'objetos.json',{'items':[dict(id='sagrado_corazon',asset_id='sagrado_corazon',pos_xz=ORIGIN,snap_to_ground=False,is_building=True,collision_asset_id='sagrado_corazon_colision',collision_layer=4)]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE); save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(p.read_text())
    for name in ('sagrado_corazon','sagrado_corazon_colision'): d['recursos']['modelos'][name]=f'{ASSET}/{name}.glb'
    save(p,d,1)
    for file,suffix in [('world/WorldChunk.gd',': true'),('assets/AutoFacadeSystem.gd','')]:
        p=ROOT/'game/scripts'/file; s=p.read_text(); needle='\t"5127301VP3152E"'+suffix+','
        keys=[ref for ref in (REF,APRON_REF) if ref not in s]
        if keys: p.write_text(s.replace(needle,needle+''.join(f'\n\t"{ref}"{suffix},' for ref in keys)))


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--trim-native',action='store_true'); arg=p.parse_args()
    a,c=build(); output=ROOT/ASSET; output.mkdir(parents=True,exist_ok=True)
    glb(output/'sagrado_corazon.glb',a,{},'Sagrado Corazón de Santander')
    glb(output/'sagrado_corazon_colision.glb',c,{},'Colisión del Sagrado Corazón')
    if arg.trim_native: trim_native()
    register()
