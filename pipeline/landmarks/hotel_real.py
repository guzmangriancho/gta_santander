"""Eurostars Hotel Real, Santander. Whole-parcel landmark on its own hill."""
import argparse
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import MultiPoint, Point, Polygon

from bolera_mateo import save
from bolo_palma_kit import block, floor
from hernan_cortes import ROOT, WORLD, center, lines as map_lines, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import native

C='c_32_12'; REF='6730039VP3163B'; ZONE='centro/hotel_real'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([1536.,-420.]); a,b=np.array([.946,.324])/np.hypot(.946,.324); R=np.array([[a,b],[-b,a]])
row=next(b for b in read(WORLD/C/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
PARTS={int(p['part_id'].rsplit('t',1)[1]):dict(ring=(np.asarray(p['outer_ring_local'])+center(C)-O)@R,base=p['base_elevation_m'],h=p['height_m']) for p in row['parts']}
MATS.update({k:(s,r,a,t) for k,s,r,a,t in [
 ('hr_white','f3efe2',.90,0,None),('hr_shade','ddd7c6',.92,0,None),('hr_trim','cfc8b4',.88,0,None),
 ('hr_stone','b3ab97',.93,0,None),('hr_slate','454a52',.72,.10,None),('hr_slate_hi','585f68',.70,.10,None),
 ('hr_zinc','76838c',.55,.25,None),('hr_zinc_hi','8d99a1',.52,.25,None),
 ('hr_glass','3c4b4e',.62,.14,None),('hr_glass_hi','54666a',.60,.14,None),('hr_door','2e2b26',.80,.05,None),
 ('hr_iron','2c3537',.66,.30,None),('hr_gold','b3923c',.55,.45,None),('hr_shield','ffffff',.88,0,'hr_shield'),
 ('hr_flag','c8b45a',.85,0,None),('hr_awn','7d2e2e',.90,0,None)]})

def images():
    out={}
    s=Image.new('RGB',(256,320),'#efe9da'); d=ImageDraw.Draw(s)
    d.rectangle((88,66,168,150),fill='#7d2e2e',outline='#b3923c',width=6)
    d.polygon([(88,150),(168,150),(128,196)],fill='#7d2e2e',outline='#b3923c')
    d.ellipse((108,88,148,128),fill='#b3923c')
    d.text((128,238),'HOTEL REAL',font=ImageFont.truetype('DejaVuSans-Bold.ttf',30),anchor='mm',fill='#3a3630')
    for x in (52,204):d.line((x,40,x,286),fill='#cfc8b4',width=10)
    out['hr_shield']=s
    return out

def wp(x,z):return O+R@[x,z]

def build():
    m,c=Mesh(),Mesh()
    def solid(mat,x0,x1,y0,y1,z0,z1):
        block(m,mat,x0,x1,y0,y1,z0,z1);block(c,'physics',x0,x1,y0,y1,z0,z1)
    def face(mat,pts,n,uv=None):m.face(mat,pts,uv=uv,normal=n)
    # --- main mass (part 49) -------------------------------------------------
    p49=PARTS[49]; x0,x1=-33.88,16.42; z0,z1=3.04,19.18
    x0f,z0f=x0+.69,z0+.04  # native road and garden paths run flush on the north and west
    base=min(p49['base'],62.2); E0=79.0; E1=86.35
    solid('hr_stone',x0f-.03,x1+.08,base-.6,63.25,z0f-.03,z1+.08)
    solid('hr_white',x0f,x1,63.2,E0,z0f,z1)
    # The north wing forms an L, leaving the arrival court open to its west.
    wing=(.48,16.25,-25.37,3.08)
    wa,wb,wz,wq=wing
    solid('hr_stone',wa,wb,61.3,63.2,wz,wq)
    solid('hr_white',wa,wb,63.2,E0,wz,wq)
    # cornice lines around the block
    for y in (66.6,69.7,72.8,75.9,78.95):
        for a,b,z,n in [(x0f,x1+.06,z1+.06,1),(x0f,x1+.06,z0f-.06,-1)]:
            block(m,'hr_trim',a,b,y-.09,y+.09,z-.06 if n==1 else z-.06,z+.10 if n==1 else z+.10)
        for a,b,x,n in [(z0f,z1,x0f-.06,-1),(z0f,z1,x1+.06,1)]:
            block(m,'hr_trim',x-.06 if n==1 else x-.10,x+.10 if n==1 else x+.06,y-.09,y+.09,a,b)
    # window grid + iron balconies on the four fronts
    floors=[(64.35,66.25),(67.55,67.55+2.0),(70.65,70.65+2.0),(73.75,73.75+2.0)]
    def window_wall(a0,a1,z,n,arches=False):
        for u in np.arange(a0+1.7,a1-1.4,2.75):
            for j,(y0w,y1w) in enumerate(floors):
                if j==0 and n==1 and z>10 and a0<-20:continue
                if arches and j==0:
                    face('hr_glass',[(u-.62,y0w,z),(u+.62,y0w,z),(u+.62,y0w+2.45,z),(u-.62,y0w+2.45,z)],(0,0,n))
                    m.disc('hr_glass',(u,y0w+2.45,z),.62,(0,0,n),14)
                    continue
                face('hr_glass' if (int(u*7)+j)%3 else 'hr_glass_hi',[(u-.52,y0w,z),(u+.52,y0w,z),(u+.52,y1w,z),(u-.52,y1w,z)],(0,0,n))
                block(m,'hr_trim',u-.62,u+.62,y1w+.02,y1w+.14,z-.03 if n==1 else z-.09,z+.09 if n==1 else z+.03)
                if j in (1,2,3) and z>-25:
                    rail=z+n*.35
                    m.beam('hr_iron',(u-.69,y0w+.75,rail),(u+.69,y0w+.75,rail),.044)
                    for off in np.linspace(-.67,.67,8):m.beam('hr_iron',(u+off,y0w+.07,rail),(u+off,y0w+.75,rail),.03)
                    block(m,'hr_trim',u-.78,u+.78,y0w-.06,y0w+.04,z-.44 if n==-1 else z-.02,z+.02 if n==-1 else z+.44)
    window_wall(x0f,x1,z0f-.045,-1)
    def window_side(zA,zB,x,n,arches=False):
        for u in np.arange(zA+1.7,zB-1.4,2.75):
            for j,(y0w,y1w) in enumerate(floors):
                if arches and j==0:
                    face('hr_glass',[(x,y0w,u-.62),(x,y0w,u+.62),(x,y0w+2.45,u+.62),(x,y0w+2.45,u-.62)],(n,0,0))
                    m.disc('hr_glass',(x,y0w+2.45,u),.62,(n,0,0),14)
                    continue
                face('hr_glass' if (int(u*7)+j)%3 else 'hr_glass_hi',[(x,y0w,u-.52),(x,y0w,u+.52),(x,y1w,u+.52),(x,y1w,u-.52)],(n,0,0))
                block(m,'hr_trim',x-.09 if n==1 else x-.03,x+.03 if n==1 else x+.09,y1w+.02,y1w+.14,u-.62,u+.62)
                if j in (1,2,3) and zA>=0:
                    rail=x+n*.35
                    m.beam('hr_iron',(rail,y0w+.75,u-.69),(rail,y0w+.75,u+.69),.044)
                    for off in np.linspace(-.67,.67,8):m.beam('hr_iron',(rail,y0w+.07,u+off),(rail,y0w+.75,u+off),.03)
                    block(m,'hr_trim',x-.44 if n==-1 else x-.02,x+.02 if n==-1 else x+.44,y0w-.06,y0w+.04,u-.78,u+.78)
    window_side(z0f,z1,x1+.045,1,arches=True); window_side(z0f,z1,x0f-.045,-1,arches=True)
    window_wall(x0f,x1,z1+.045,1,arches=True)
    window_wall(wa,wb,wz-.04,-1)
    window_side(wz,wq,wa-.04,-1,arches=True)
    window_side(wz,wq,wb+.04,1,arches=True)
    # Escalonado y escudo de la fachada de levante, opuestos a la cúpula.
    for x,w,h in [(-27.4,11.5,81.55),(-27.4,8.0,83.2),(-27.4,5.7,85.4),(-27.4,4.15,86.28)]:
        solid('hr_white',x-w/2,x+w/2,78.7,h,18.67,19.68)
        block(m,'hr_trim',x-w/2-.11,x+w/2+.11,h-.13,h+.05,18.63,19.80)
        for u in (x-w/2+.18,x+w/2-.18):
            m.lathe('hr_trim',(u,h,19.42),.21,.94,[(0,1),(.30,.85),(.48,.67),(.7,.88),(1,.13)],10)
    m.face('hr_shield',[(-28.56,82.7,19.69),(-26.24,82.7,19.69),(-26.24,85.15,19.69),(-28.56,85.15,19.69)],uv=[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
    # mansard: steep band with dormers, then shallow cap
    def mansard_band(yA,yB,inA,inB,mat,bounds=None):
        x0,x1,z0,z1=bounds or (-33.19,16.42,3.08,19.18)
        quads=[([(x0+inA,yA,z0+inA),(x1-inA,yA,z0+inA),(x1-inB,yB,z0+inB),(x0+inB,yB,z0+inB)],(0,1,-1)),
               ([(x1-inA,yA,z1-inA),(x0+inA,yA,z1-inA),(x0+inB,yB,z1-inB),(x1-inB,yB,z1-inB)],(0,1,1)),
               ([(x0+inA,yA,z1-inA),(x0+inA,yA,z0+inA),(x0+inB,yB,z0+inB),(x0+inB,yB,z1-inB)],(-1,1,0)),
               ([(x1-inA,yA,z0+inA),(x1-inA,yA,z1-inA),(x1-inB,yB,z1-inB),(x1-inB,yB,z0+inB)],(1,1,0))]
        for q,n in quads:
            face(mat,q,tuple(float(w) for w in n))
            c.face('physics',q,normal=tuple(float(w) for w in n))
    mansard_band(E0,83.1,.0,1.15,'hr_slate')
    mansard_band(83.1,E1,1.15,3.1,'hr_slate_hi')
    mansard_band(E0,83.1,0,1.15,'hr_slate',wing)
    mansard_band(83.1,E1,1.15,3.1,'hr_slate_hi',wing)
    solid('hr_slate',wa+3.1,wb-3.1,E1-.08,E1,wz+3.1,wq-3.1)
    floor(m,'hr_slate',x0f+3.1,x1-3.1,z0+3.1,z1-3.1,E1+.01)
    c.face('physics',[(x0f+3.1,E1+.01,z0+3.1),(x1-3.1,E1+.01,z0+3.1),(x1-3.1,E1+.01,z1-3.1),(x0f+3.1,E1+.01,z1-3.1)],normal=(0,1,0))
    block(m,'hr_trim',x0-.12,x1+.12,E0-.10,E0+.16,z1-.12,z1+.16)
    block(m,'hr_trim',x0f-.12,x1+.12,E0-.10,E0+.16,z0f-.16,z0f+.12)
    block(m,'hr_trim',x0f-.16,x0f+.12,E0-.10,E0+.16,z0f,z1)
    block(m,'hr_trim',x1-.12,x1+.16,E0-.10,E0+.16,z0,z1)
    # gabled dormers on both long slopes
    for side in (-1,1):
        zf=z1 if side==1 else z0
        for u in np.arange(x0+3.4,x1-2.6,3.55):
            za=zf+side*.04; zb=zf-side*1.55
            solid('hr_white',u-.62,u+.62,80.15,82.6,min(za,zb),max(za,zb))
            front=za+side*.034
            face('hr_glass',[(u-.34,80.45,front),(u+.34,80.45,front),(u+.34,81.85,front),(u-.34,81.85,front)],(0,0,side))
            m.beam('hr_trim',(u,80.43,front+side*.025),(u,81.87,front+side*.025),.054)
            p=(u-.75,82.53,za+side*.08);q=(u+.75,82.53,za+side*.08);r=(u,83.18,za+side*.08)
            face('hr_white',[p,q,r],(0,0,side))
            for e,n in ((p,(-.7,.7,0)),(q,(.7,.7,0))):
                roof_hidden=zb-side*.62
                face('hr_slate',[e,r,(r[0],r[1],roof_hidden),(e[0],e[1],roof_hidden)],n)
    # chimneys
    for u,z in [(-26,9),(-9,10),(8,-12)]:solid('hr_white',u-.36,u+.36,E1-.04,E1+.96,z-.37,z+.37)
    # --- corner tower + dome (part 1, SE corner) ------------------------------
    tc=np.array([12.45,13.3]); tr=4.6
    m.cylinder('hr_white',(tc[0],base-.6,tc[1]),tr,E0+3.23-(base-.6),36)
    for y in (66.6,69.7,72.8,75.9):m.cylinder('hr_trim',(tc[0],y,tc[1]),tr+.12,.18,24)
    for k in range(16):
        a=2*np.pi*k/16; ux,uz=tc[0]+(tr+.03)*np.cos(a),tc[1]+(tr+.03)*np.sin(a)
        for y0w,y1w in [(67.55,69.55),(70.65,72.65),(73.75,75.75)]:
            face('hr_glass',[(ux-.42*np.sin(a),y0w,uz+.42*np.cos(a)),(ux+.42*np.sin(a),y0w,uz-.42*np.cos(a)),(ux+.42*np.sin(a),y1w,uz-.42*np.cos(a)),(ux-.42*np.sin(a),y1w,uz+.42*np.cos(a))],(np.cos(a),0,np.sin(a)))
    m.cylinder('hr_iron',(tc[0],80.0,tc[1]),tr+.55,.9,24); m.cylinder('hr_trim',(tc[0],80.85,tc[1]),tr+.6,.16,24)
    dome=[(0,1.),(.18,.98),(.42,.90),(.62,.74),(.78,.52),(.9,.28),(.97,.10),(1,.0)]
    dome_base=83.15
    m.cylinder('hr_white',(tc[0],81.01,tc[1]),tr+.025,dome_base-81.01,32)
    m.lathe('hr_zinc',(tc[0],dome_base,tc[1]),tr+.28,5.55,dome,40)
    for j in range(8):
        aa=j*np.pi/4
        def at(h,r):return (tc[0]+((tr+.28)*r+.017)*np.cos(aa),dome_base+5.55*h,tc[1]+((tr+.28)*r+.017)*np.sin(aa))
        for (ha,ra),(hb,rb) in zip(dome,dome[1:]):m.beam('hr_zinc_hi',at(ha,ra),at(hb,rb),.078)
    m.lathe('hr_zinc_hi',(tc[0],88.67,tc[1]),1.05,1.9,[(0,1),(.7,.9),(1,.55)],20)
    m.beam('hr_gold',(tc[0],90.55,tc[1]),(tc[0],92.3,tc[1]),.10)
    m.cylinder('hr_gold',(tc[0],92.2,tc[1]),.22,.3,10)
    # dome collision
    c.face('physics',[(tc[0]-tr-.6,E0+3.1,tc[1]-tr-.6),(tc[0]+tr+.6,E0+3.1,tc[1]-tr-.6),(tc[0]+tr+.6,E0+3.1,tc[1]+tr+.6),(tc[0]-tr-.6,E0+3.1,tc[1]+tr+.6)],normal=(0,1,0))
    # --- oriel bays (parts 22-48) ---------------------------------------------
    for i,p in PARTS.items():
        if not 22<=i<=48:continue
        ring=np.asarray(p['ring']);xa,za=ring.min(0);xb,zb=ring.max(0)
        xa=max(xa,x0+.69);za=max(za,-25.24);zb=min(zb,20.05)
        solid('hr_white',xa,xb,p['base']-.4,E0-.3,za,zb)
        horiz=(xb-xa)>(zb-za)
        for y0w,y1w in floors[1:]:
            if horiz:
                xa2,xb2=xa+max(.12,(xb-xa-1.0)/2),xb-max(.12,(xb-xa-1.0)/2)
                face('hr_glass',[(xa2,y0w,zb+.023),(xb2,y0w,zb+.023),(xb2,y1w,zb+.023),(xa2,y1w,zb+.023)],(0,0,1))
            else:
                face('hr_glass',[(xb+.02,y0w,za+.12),(xb+.02,y0w,zb-.12),(xb+.02,y1w,zb-.12),(xb+.02,y1w,za+.12)],(1,0,0))
        block(m,'hr_slate',xa-.05,xb+.05,E0-.35,E0+.15,za-.05,zb+.05)
    # --- north entrance: recessed door, canopy, flags --------------------------
    ex=-7.25; ze=.49
    solid('hr_shade',ex-1.9,ex+1.9,63.2,66.4,ze-.05,ze+.28)
    face('hr_door',[(ex-1.5,63.25,ze-.083),(ex+1.5,63.25,ze-.083),(ex+1.5,66.3,ze-.083),(ex-1.5,66.3,ze-.083)],(0,0,-1))
    block(m,'hr_trim',ex-2.6,ex+2.6,66.35,66.6,ze-1.83,ze+.30)
    for i,fl in enumerate(['hr_flag','hr_awn','hr_shield']):
        fx=ex-2.2+i*2.2; m.beam('hr_iron',(fx,66.6,ze-1.26),(fx,69.9,ze-1.26),.05)
        face(fl if fl!='hr_shield' else 'hr_flag',[(fx,69.9,ze-1.26),(fx+1.1,69.9,ze-1.26),(fx+1.1,69.15,ze-1.26),(fx,69.15,ze-1.26)],(0,0,-1))
    block(m,'hr_trim',ex-2.13,ex+2.13,63.15,63.34,ze-1.47,ze+.12)
    for x in (ex-1.9,ex+1.9):
        solid('hr_trim',x-.16,x+.16,63.30,66.45,ze-1.60,ze-1.27)
    for w,h in [(9.4,81.9),(6.8,83.75),(4.8,85.8)]:
        solid('hr_white',-26.7-w/2,-26.7+w/2,78.8,h,2.89,3.96)
        block(m,'hr_trim',-26.7-w/2-.09,-26.7+w/2+.09,h-.16,h+.07,2.76,4.0)
    m.face('hr_shield',[(-25.59,82.65,2.88),(-27.81,82.65,2.88),(-27.81,85.46,2.88),(-25.59,85.46,2.88)],uv=[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,-1))
    # Lower galleries attached to the main L. Independent service buildings stay native.
    for i in (12,13,14,15,19,20):
        p=PARTS[i];ring=np.asarray(p['ring']);xa,za=ring.min(0);xb,zb=ring.max(0)
        if i==20:xb=min(xb,24.88)
        yb=p['base']; top=yb+p['h'];horiz=(xb-xa)>(zb-za)
        solid('hr_white',xa,xb,yb-.4,top,za,zb)
        # arched openings along the long face
        if horiz:
            for u in np.arange(xa+1.1,xb-.9,2.2) if i in (15,19) else ():
                face('hr_glass',[(u-.55,yb+.35,zb+.03),(u+.55,yb+.35,zb+.03),(u+.55,yb+2.6,zb+.03),(u-.55,yb+2.6,zb+.03)],(0,0,1))
                m.disc('hr_glass',(u,yb+2.6,zb+.03),.55,(0,0,1),12)
        else:
            for u in np.arange(za+1.1,zb-.9,2.2):
                face('hr_glass',[(xb+.03,yb+.35,u-.55),(xb+.03,yb+.35,u+.55),(xb+.03,yb+2.6,u+.55),(xb+.03,yb+2.6,u-.55)],(1,0,0))
                m.disc('hr_glass',(xb+.03,yb+2.6,u),.55,(1,0,0),12)
        if i in (15,19):
            block(m,'hr_trim',xa,xb,top+.74,top+.85,zb-.13,zb+.032)
            block(c,'physics',xa,xb,top,top+.85,zb-.13,zb+.032)
        # terrace balustrade
        step=.55
        if horiz:
            for u in np.arange(xa,xb,step):block(m,'hr_trim',u,min(u+.14,xb),top,top+.8,zb-.12,zb+.02)
        else:
            for u in np.arange(za,zb,step):block(m,'hr_trim',xb-.12,xb+.02,top,top+.8,u,min(u+.14,zb))
    # Projecting rail at the garden terrace, fixed to the main gallery.
    for z,y in [(19.31,70.54),(19.78,64.30)]:
        block(m,'hr_trim',-31.05,11.70,y-.14,y+.01,z-.78,z+.17)
        block(m,'hr_trim',-31.05,11.70,y+.72,y+.84,z-.02,z+.10)
        for x in np.arange(-31,11.65,.31):
            m.lathe('hr_white',(x,y,z+.023),.081,.73,[(0,.84),(.14,.80),(.38,1.),(.62,.58),(.86,.61),(1,.76)],7)
    # --- clearance guard -------------------------------------------------------
    mask=union_all(native(C));clearance={}
    for name,model in [('visible',m),('collision',c)]:
        near=99.; bad={}
        for mat,data in model.b.items():
            for t in np.array(data).reshape(-1,3,8)[:,:,:3]:
                q=MultiPoint([wp(x,z) for x,y,z in t]).convex_hull
                dd=q.distance(mask);near=min(near,dd)
                if dd<.12: bad.setdefault(mat,[]).append(t)
        clearance[name]=near
        for k,ts in bad.items():
            coords=np.vstack(ts); print('OVERLAP',name,k,len(ts),coords.min(0).round(3),coords.max(0).round(3),ts[0].round(2).tolist())
        for verts in model.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(verts):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz];verts[i]=(X,y,Z,NX,ny,NZ,u,v)
    print('Native mesh clearance:',{n:round(d,3) for n,d in clearance.items()})
    if min(clearance.values())<.12:raise ValueError("native surface clearance")
    return m,c

def trim_native():
    d=WORLD/C; fp=d/'buildings_mesh.bin'; src=fp.read_bytes()
    assert struct.unpack_from('<4sII',src)==(b'GTAB',2,12)
    tall=union_all([Polygon(np.asarray(PARTS[i]['ring'])) for i in list(range(22,50))+[1]]).buffer(.02)
    low=union_all([Polygon(np.asarray(PARTS[i]['ring'])) for i in (12,13,14,15,19,20)]).buffer(.02)
    out=bytearray(src[:12]);pos=12;killed=0
    for k in range(12):
        n,i=struct.unpack_from('<II',src,pos);pos+=8
        verts=src[pos:pos+12*n]; v=np.frombuffer(src,'<f4',3*n,pos).reshape(-1,3);pos+=12*n
        norms=src[pos:pos+12*n];pos+=12*n
        ix=np.frombuffer(src,'<i4',i,pos).reshape(-1,3);pos+=4*i
        if not i:
            out+=struct.pack('<II',0,0);continue
        tris=v[ix];loc=(tris[:,:,[0,2]]+center(C)-O)@R;cent=loc.mean(axis=1)
        ymin=tris[:,:,1].min(1);ymax=tris[:,:,1].max(1)
        ht=intersects_xy(tall,cent[:,0],cent[:,1])&(ymin>=56.0)
        hl=intersects_xy(low,cent[:,0],cent[:,1])&~ht&(ymin>=54.5)&(ymax<=76.0)
        inside=intersects_xy(tall.union(low),loc[:,:,0],loc[:,:,1]).all(axis=1)
        kill=((ht|hl)&inside) if k in (5,9,10) else np.zeros(len(ix),bool);killed+=int(kill.sum())
        new=ix[~kill]
        out+=struct.pack('<II',n,new.size)+verts+norms+new.astype('<i4').tobytes()
    assert pos==len(src) and 2300<=killed<=2440,killed
    fp.write_bytes(out);print('Hotel Real GTAB:',killed,'triangles removed')

def main():
    p=argparse.ArgumentParser();p.add_argument('--trim-native',action='store_true');opt=p.parse_args()
    m,c=build()
    folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True)
    for k,obj,img in [('hotel_real',m,images()),('hotel_real_col',c,{})]:glb(folder/(k+'.glb'),obj,img,k)
    if opt.trim_native:trim_native()
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    save(site/'zona.json',dict(id=ZONE,nombre='Eurostars Hotel Real',activa=True,version=1))
    items=[dict(id='hotel_real_recinto',asset_id='hotel_real',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='hotel_real_col',collision_layer=4,ref_catastro=REF)]
    roads,_,_=native(C)
    footways=union_all([line for _,line in map_lines(C,'pedestrian_zones.json','walkways','points_local')])
    for i,(x,z,scale) in enumerate([(-26,30,.62),(-28,45,.74),(-17,48,.73),(-7,51,.77),(4,53,.71),(15,48,.74),(20,43,.78),(22,34,.68),(-18,-41,.89),(-28,-46,1.03),(-36,-51,1.01),(-23,-56,.92)]):
        point=wp(x,z)
        if min(roads.distance(Point(point)),footways.distance(Point(point)))<2.15:continue
        items.append(dict(id=f'hotel_real_arbol_{i:02}',asset_id=['roble_prado_abierto','castano_copa_extensa'][i%2],pos_xz=point.tolist(),scale=scale,rot_deg=i*43.0,snap_to_ground=True,is_building=True))
    save(site/'objetos.json',dict(items=items))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in ['hotel_real','hotel_real_col']});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text()
    lines=''.join(f'\t"ES.SDGC.BU.{REF}_part{i}": true,\n' for i in (1,12,13,14,15,19,20,*range(22,50)))
    if REF not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+lines,1))

if __name__=='__main__':main()
