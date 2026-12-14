"""Exterior of the Virgen del Mar chapel; leaves beach, bridge and terrain alone."""
from pathlib import Path
import json, math
import numpy as np
from shapely.geometry import Polygon
from mortera_iglesia import Mesh, MATS, glb
from canon import texture, TILE, STONE, DRESSED_STONE

ROOT = Path(__file__).resolve().parents[2]
ZONE = 'costa_quebrada/virgen_del_mar_capilla'
ANCHOR = (-6146., -1879.)
# Local longitudinal axis follows the OSM southwest-to-northeast roof.
R = np.array([[.826174,-.563415],[.563415,.826174]])
RING = [(-15.,8.09),(-15.,-9.71),(12.28,-9.68),(18.42,-5.45),(18.42,4.56),
        (10.29,8.42),(10.29,3.22),(4.19,3.21),(4.20,8.11)]
BASE, EAVE, RIDGE = 19.06,24.45,28.42
MATS.update({k:(v,.92,0,t) for k,v,t in [
    ('vdm_stone','dad7ce','masonry'),('vdm_ashlar','dbd4c0','ashlar'),
    ('vdm_lime','e9e3d2',None),('vdm_plinth','a99f8b','ashlar'),
    ('vdm_tile','ecae91','tiles'),('vdm_ridge','a85c43',None),
    ('vdm_shadow','2a271f',None),('vdm_oak','503929',None),
    ('vdm_iron','383837',None),('vdm_bronze','655137',None)]})


def prism(m,mat,ring,low,high):
    g=Polygon(ring); assert g.is_valid
    m.polygon(mat,g,high)
    for a,b in zip(ring,ring[1:]+ring[:1]):
        n=(b[1]-a[1],0,a[0]-b[0])
        m.face(mat,[(a[0],low,a[1]),(b[0],low,b[1]),(b[0],high,b[1]),(a[0],high,a[1])],normal=n)


def block(m,mat,x0,x1,y0,y1,z0,z1):
    m.box_outward(mat,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0))


def arch(m,x,z,y,w,h,inset=.0):
    r=w/2; spring=y+h-r
    outer=[(x+(r+.18)*math.cos(t),spring+(r+.18)*math.sin(t)) for t in np.linspace(0,math.pi,15)]
    inner=[(x+r*math.cos(t),spring+r*math.sin(t)) for t in np.linspace(0,math.pi,15)]
    for i in range(14):
        a,b=inner[i:i+2]; c,d=outer[i:i+2]
        m.face('vdm_ashlar',[(u,v,z+.045) for u,v in [a,b,d,c]],normal=(0,0,1))
        m.face('vdm_shadow',[(x,spring,z),(a[0],a[1],z),(b[0],b[1],z)],normal=(0,0,1))
    for side in (-1,1):
        a,b=sorted((x+side*r,x+side*(r+.18)))
        block(m,'vdm_ashlar',a,b,y,spring,z-.09,z+.045)
    m.face('vdm_oak',[(x-r,y,z),(x+r,y,z),(x+r,spring,z),(x-r,spring,z)],normal=(0,0,1))
    for u in np.linspace(x-r+.12,x+r-.12,11):
        block(m,'vdm_shadow',u-.018,u+.018,y+.02,spring,z+.001,z+.022)


def shell():
    m,c=Mesh(),Mesh()
    prism(m,'vdm_plinth',RING,15.9,BASE+.17)
    prism(m,'vdm_stone',RING,BASE,EAVE)
    prism(c,'physics',RING,15.9,EAVE)
    # Limewashed elevation facing the bridge. Keep dressed stone on reveals.
    for a,b in zip(RING,RING[1:]+RING[:1]):
        if b[0]>=a[0] or min(a[1],b[1])<=0: continue
        v=np.array([b[1]-a[1], a[0]-b[0]]); v*=.018/np.linalg.norm(v); a=np.array(a)+v; b=np.array(b)+v
        m.face('vdm_lime',[(a[0],BASE+.21,a[1]),(b[0],BASE+.21,b[1]),(b[0],EAVE-.20,b[1]),(a[0],EAVE-.20,a[1])],normal=(v[0],0,v[1]))
    # Low hipped terracotta roof. Split the main and annex eaves at the notch.
    r0=(-9.75,RIDGE,-.55); r1=(11.15,RIDGE,-.55)
    p0=(-15.42,EAVE,-10.18); p1=(12.51,EAVE,-10.14); p2=(18.86,EAVE,-5.66); p3=(18.86,EAVE,4.81)
    p4=(10.49,EAVE+.39,8.81); p5=(10.57,EAVE+.86,2.89); p6=(3.85,EAVE+.84,2.88); p7=(3.85,EAVE,8.57); p8=(-15.40,EAVE,8.55)
    def roof(p):
        for k in range(1,len(p)-1):
            t=[p[0],p[k],p[k+1]]; a,b,d=np.array(t); n=np.cross(b-a,d-a); n*=1 if n[1]>0 else -1
            m.face('vdm_tile',t,uv=[(x*.21,(z+y*.3)*.23) for x,y,z in t],normal=n)
            c.face('physics',t,normal=n)
    for panel in [(p0,p1,r1,r0),(p1,p2,r1),(p2,p3,r1),(p3,p4,p5,r1),(p5,p6,r0,r1),(p6,p7,p8,r0),(p8,p0,r0)]:roof(panel)
    # Close the raised eave around the recessed southeast corner.
    perimeter=[p0,p1,p2,p3,p4,p5,p6,p7,p8]
    for a,b in zip(perimeter,perimeter[1:]+perimeter[:1]):
        n=(b[2]-a[2],0,a[0]-b[0]); ax,ay,az=a; bx,by,bz=b
        m.face('vdm_ridge',[(ax,EAVE-.12,az),(bx,EAVE-.12,bz),b,a],normal=n)
    # Project the notch wall up to its roof. The trim above stays at the eave.
    for i,j in [(5,6),(4,5),(6,7)]:
        a,b=perimeter[i],perimeter[j]; A=np.asarray(a); B=np.asarray(b)
        n=np.asarray((b[2]-a[2],0,a[0]-b[0])); n/=np.linalg.norm(n)
        u=A-n*.22; v=B-n*.22
        m.face('vdm_lime',[(u[0],EAVE-.19,u[2]),(v[0],EAVE-.19,v[2]),v,u],normal=n)
    for a,b in [(r0,r1),(r0,p0),(r0,p8),(r1,p2),(r1,p3)]:
        m.beam('vdm_ridge',np.array(a)+(0,.039,0),np.array(b)+(0,.039,0),.13,.10)
    for x in (-12.1,-7.9,-3.7,.5,4.7,9.0):
        block(m,'vdm_shadow',x-.10,x+.10,BASE+2.30,BASE+3.32,-9.744,-9.702)
        block(m,'vdm_ashlar',x-.15,x+.15,BASE+2.26,BASE+2.34,-9.77,-9.71)
    arch(m,-10.18,8.158,BASE+.17,2.18,3.21)
    for x in (-6.40,-4.20,-1.35,.86,3.0):
        block(m,'vdm_shadow',x-.27,x+.27,BASE+3.06,BASE+3.72,8.12,8.17)
        block(m,'vdm_ashlar',x-.32,x+.32,BASE+3.00,BASE+3.10,8.13,8.24)
        block(m,'vdm_shadow',x-.10,x+.10,BASE+.85,BASE+1.36,8.12,8.16)
    # Small roof espadaña with actual open bell bay, not a tall tower.
    for u in (-10.98,-9.58):block(m,'vdm_ashlar',u-.23,u+.23,27.96,30.07,-.95,-.21)
    block(m,'vdm_ashlar',-11.42,-9.11,27.96,28.46,-1.18,-.02)
    block(m,'vdm_ashlar',-11.31,-9.25,29.95,30.21,-1.00,-.17)
    for k in range(2):
        part=(-11.31+k*.23,-9.25-k*.23); block(m,'vdm_ashlar',*part,30.17+k*.25,30.46+k*.25,-.87,-.29)
    m.lathe('vdm_bronze',(-10.28,28.92,-.56),.38,.73,[(0,1),(.15,.95),(.56,.52),(.86,.43),(1,.26)],16)
    m.beam('vdm_iron',(-10.28,30.65,-.55),(-10.28,31.53,-.55),.07)
    m.beam('vdm_iron',(-10.58,31.23,-.55),(-9.98,31.23,-.55),.065)
    # Shallow steps at the single visible entrance; all three remain private geometry.
    for i in range(3):
        for mesh,mat in [(m,'vdm_ashlar'),(c,'physics')]:
            block(mesh,mat,-11.75,-8.6,17.66,BASE+.17-.18*i,8.04+.35*i,8.40+.35*i)
    for mesh in (m,c):
        for arr in mesh.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(arr):
                a,b=np.array((x,z))@R; s,t=np.array((nx,nz))@R
                arr[i]=(a,y,b,s,ny,t,u,v)
    return m,c


def save(p,v,indent=2):p.write_text(json.dumps(v,ensure_ascii=False,indent=indent)+'\n')


def register(zone,name,entries):
    path=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(path.read_text())
    folder=ROOT/'assets/biblioteca/local'/zone/'modelos'; folder.mkdir(parents=True,exist_ok=True)
    models=d['recursos']['modelos']; items=[]
    for key,position,mesh,collision,images in entries:
        col=key+'_colision';
        for ident,geo,tex in [(key,mesh,images),(col,collision,{})]:
            output=folder/(ident+'.glb'); glb(output,geo,tex,ident); models[ident]=str(output.relative_to(ROOT))
        items.append(dict(id=key,asset_id=key,pos_xz=position,snap_to_ground=False,is_building=True,collision_asset_id=col,collision_layer=4))
    save(path,d,1)
    maps=ROOT/'assets/mapa'; site=maps/'zonas'/zone; site.mkdir(parents=True,exist_ok=True)
    save(site/'zona.json',dict(id=zone,nombre=name,activa=True,version=1)); save(site/'objetos.json',dict(items=items))
    path=maps/'indice_zonas.json'; doc=json.loads(path.read_text())
    if zone not in doc['zonas']:
        doc['zonas'].append(zone); save(path,doc)


if __name__=='__main__':
    m,c=shell()
    register(ZONE,'Ermita de la Virgen del Mar',[('virgen_del_mar_capilla',ANCHOR,m,c,
        dict(tiles=texture(TILE),masonry=texture(STONE),ashlar=texture(DRESSED_STONE)))])
