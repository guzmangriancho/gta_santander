"""San Lorenzo de Peñacastillo: complete exterior; retain the native approach."""
import argparse
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely import intersects_xy, union_all
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient

from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import native
from pena_penacastillo import ground
from santa_lucia import shade_maps

CHUNK = 'c_19_08'
REF = '0312613VP3101A'
ZONE = 'centro/san_lorenzo'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
ANCHOR = np.array([-5040., 1472.])
ANGLE = math.atan2(.341792, .939776)
cs, sn = math.cos(ANGLE), math.sin(ANGLE)
R = np.array([[cs, sn], [-sn, cs]])
MATS.update({k: (color, .91, 0., tex) for k,color,tex in [
    ('l_plaster','dba437','l_grain'),('l_light','edb243','l_grain'),('l_dim','c88b30','l_grain'),
    ('l_ashlar','ffffff','lucia_ashlar'),('l_trim','bfb79e',None),('l_rough','a69c85','lucia_ashlar'),('l_sill','e1d6be',None),
    ('l_tile','ffffff','lucia_tile'),('l_slate','ffffff','l_slate'),('l_ridge','63625e',None),('l_gutter','324a44',None),
    ('l_glass','35464a',None),('l_shine','647c7d',None),('l_dark','202524',None),('l_green','263b36',None),
    ('l_bronze','726641',None),('l_clock','d0b991',None),('l_concrete','a4a18a',None)]})


def images():
    out=shade_maps(); rng=np.random.default_rng(20261213)
    out['l_grain']=Image.fromarray(np.clip(rng.normal(248,3.5,(192,192)),222,255).astype('uint8')).convert('RGB')
    sl=Image.new('RGB',(256,256),(74,78,81)); d=ImageDraw.Draw(sl)
    for y in range(0,256,16):
        for x in range(-(y//16%2)*12,256,24):
            v=int(rng.integers(-10,10));d.rectangle((x+1,y+1,x+23,y+15),fill=(74+v,78+v,81+v))
    out['l_slate']=sl.filter(ImageFilter.GaussianBlur(.36))
    return out


def world(x,z): return R@np.array([x,z])+ANCHOR

def local_ground(x,z): return ground(*world(x,z))


def cub(m, mat, x0,x1,y0,y1,z0,z1):
    m.box_outward(mat,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0))


def shell(m,mat,poly,bottom,top):
    q=list(orient(poly).exterior.coords)
    for (x,z),(u,v) in zip(q,q[1:]):
        m.face(mat,[(x,bottom,z),(u,bottom,v),(u,top,v),(x,top,z)],normal=(v-z,0,x-u))
    m.polygon(mat,poly,top)


def roof(m,mat,x0,x1,z0,z1,mid,eave,ridge,end0=0.,end1=0.):
    a,b,c,d=(x0,eave,z0),(x1,eave,z0),(x1,eave,z1),(x0,eave,z1)
    u,v=(x0+end0,ridge,mid),(x1-end1,ridge,mid)
    # A fascia closes the small interval between the eaves and the masonry.
    for p,q,n in [(a,b,(0,0,-1)),(d,c,(0,0,1)),(a,d,(-1,0,0)),(b,c,(1,0,0))]:
        m.face('l_trim',[p,q,(q[0],eave-.21,q[2]),(p[0],eave-.21,p[2])],normal=n)
    if not end0:
        m.face('l_plaster',[a,d,u],normal=(-1,0,0))
    if not end1:
        m.face('l_plaster',[b,c,v],normal=(1,0,0))
    for face in [(a,b,v,u),(d,u,v,c)]+([(a,u,d)] if end0 else [])+([(b,c,v)] if end1 else []):
        n=np.cross(np.subtract(face[1],face[0]),np.subtract(face[2],face[0]));m.face(mat,face,normal=n if n[1]>0 else -n)
    m.beam('l_ridge' if mat=='l_slate' else 'l_tile',u,v,.14,.11)
    for p,q in [(a,b),(d,c)]:m.beam('l_gutter',p,q,.15,.10)


def surround(m, turn, x, floor, spring, r, *, paired=False, bell=False):
    depth=.11; border=.13 if not bell else .23
    mat='l_dark' if bell else 'l_glass'
    normal=np.subtract(turn((0,0,1)),turn((0,0,0)))
    def f(mat,coords):m.face(mat,[turn(p) for p in coords],normal=normal)
    def rod(mat,a,b,w,d=None):m.beam(mat,turn(a),turn(b),w,d)
    f(mat,[(x-r,floor,.022),(x+r,floor,.022),(x+r,spring,.022),(x-r,spring,.022)])
    for i in range(16):
        a,b=np.array([i,i+1])*math.pi/16
        def arc(t,rr,d):return (x+rr*math.cos(t),spring+rr*math.sin(t),d)
        f(mat,[(x,spring,.022),arc(a,r,.022),arc(b,r,.022)])
        f('l_ashlar',[arc(a,r,depth),arc(a,r+border,depth),arc(b,r+border,depth),arc(b,r,depth)])
        q=[arc(a,r,depth),arc(b,r,depth),arc(b,r,.023),arc(a,r,.023)]
        de=np.subtract(turn((x,spring,0)),turn(arc((a+b)/2,r,0)))
        m.face('l_trim',[turn(p) for p in q],normal=de)
    for s in (-1,1):rod('l_ashlar',(x+s*(r+border*.5),floor,.07),(x+s*(r+border*.5),spring,.07),border,.12)
    rod('l_sill',(x-r-border,floor,.09),(x+r+border,floor,.09),.11,.22)
    if paired:
        rod('l_sill',(x,floor,.075),(x,spring-.17,.075),.12,.095)
        rod('l_sill',(x-r,spring-.30,.075),(x+r,spring-.30,.075),.075,.08)
        for i in range(14):
            a,b=np.array([i,i+1])*math.tau/14
            rod('l_sill',(x+.205*math.cos(a),spring+.07+.205*math.sin(a),.076),(x+.205*math.cos(b),spring+.07+.205*math.sin(b),.076),.06,.07)
        for s in (-1,1): rod('l_shine',(x+s*.31,floor+.14,.049),(x+s*.31,spring-.49,.049),.035,.035)
    if bell:
        # Bronze bell behind the edge of the opening; only the lower rim catches light.
        for row in range(6):
            y=floor+.34+row*.145;w=.42-.034*row
            rod('l_bronze',(x-w,y,.045),(x+w,y,.045),.15,.06)


def rect_open(m,turn,x,b,t,w,mat='l_glass',frame='l_green',cols=2,rows=2,lintel=False):
    n=np.subtract(turn((0,0,1)),turn((0,0,0)))
    m.face(mat,[turn(p) for p in [(x-w/2,b,.033),(x+w/2,b,.033),(x+w/2,t,.033),(x-w/2,t,.033)]],normal=n)
    def line(a,b,mat=frame,width=.058):m.beam(mat,turn(a),turn(b),width,.098)
    for j in range(cols+1):
        xx=x-w/2+j*w/cols;line((xx,b,.059),(xx,t,.059))
    for j in range(rows+1):
        yy=b+(t-b)*j/rows;line((x-w/2,yy,.059),(x+w/2,yy,.059))
    if lintel:
        h=t+.13
        line((x-w/2-.08,h,.09),(x+w/2+.08,h,.09),'l_sill',.11)
        for s in (-1,1):
            a=x+s*(w/2+.08);line((a,h,.09),(a,h-.31,.09),'l_sill',.10)
            line((a,h-.31,.09),(a+s*.20,h-.31,.09),'l_sill',.085)


def build():
    m,c=Mesh(),Mesh()
    def mass(poly,b,t,mat='l_plaster',rugged=True):
        shell(m,mat,poly,b,t);shell(c,'physics',poly,b,t)
        if rugged:
            q=list(orient(poly).exterior.coords)
            for (x,z),(u,v) in zip(q,q[1:]):
                l=math.hypot(u-x,v-z);d=np.array([v-z,x-u])*(.022/max(.01,l));p,q2=np.array([x,z])+d,np.array([u,v])+d
                for i in range(1+int(l/1.05)):
                    a,h=i/(1+int(l/1.05)),(i+1)/(1+int(l/1.05)); A=p+(q2-p)*a;B=p+(q2-p)*h
                    top=[(float(j[0]),min(t-.10,local_ground(*j)+.48),float(j[1])) for j in (A,B)]
                    m.face('l_rough',[(A[0],b,A[1]),(B[0],b,B[1]),top[1],top[0]],normal=(d[0],0,d[1]))
    # Six window bays, tapered buttresses and the dark pitched roof of the nave.
    x0,x1=-2.78,20.67; z0,z1=-5.67,5.03; mid=(z0+z1)/2
    mass(box(x0,z0,x1,z1),59.6,74.58)
    roof(m,'l_slate',x0-.22,x1+.22,z0-.19,z1+.19,mid,74.78,78.33,0.,3.15)
    for s,z in [(-1,z0),(1,z1)]:
        for h,w in [(74.53,.18),(74.67,.29)]:cub(m,'l_trim',x0-.11,x1+.12,h,h+.13,z-w/2,z+w/2)
        for x in [-.58,3.24,7.05,10.86,14.67,18.48]:
            orient_side=lambda p,x=x,s=s,z=z:(x+s*p[0],p[1],z+s*p[2]); surround(m,orient_side,0,70.07,73.26,.66,paired=True)
        for x in [x0+.18,1.33,5.14,8.95,12.76,16.57,x1-.20]:
            for y,yt,w,d in [(68.42,71.11,.54,.44),(71.11,72.78,.46,.32),(72.78,74.40,.32,.22)]:
                pos=z+s*d*.43
                cub(m,'l_ashlar',x-w/2,x+w/2,y,yt,pos-d/2,pos+d/2)
                if yt<74:cub(m,'l_trim',x-w/2-.06,x+w/2+.06,yt-.11,yt+.04,pos-d/2-.055,pos+d/2+.055)
    # Low continuous galleries, with the distinctive curved ends at the tower.
    def gallery(s):
        outer=9.73 if s==1 else 10.8
        z_in=5.03 if s==1 else 5.67
        rounded=[(-.7-2.13*math.cos(a),s*(outer-2.42+2.42*math.sin(a))) for a in np.linspace(0,math.pi/2,14)]
        outline=[(-2.83,s*z_in),*rounded,(20.63,s*outer),(20.63,s*z_in)]
        mass(Polygon(outline),60.4,68.35 if s==1 else 69.02,'l_light')
        top=68.38 if s==1 else 69.06
        # One continuous sloping roof, including the rounded end. All points share the same plane.
        canopy=Polygon(outline).buffer(.08,join_style=1,quad_segs=3)
        def elevate(x,z):return (x,top+1.15*(outer-abs(z))/(outer-z_in),z)
        m.polygon('l_tile',canopy,0)
        for i,(x,y,z,nx,ny,nz,u,v) in enumerate(m.b['l_tile']):
            if y==0:
                x,y,z=elevate(x,z);k=s*1.15/(outer-z_in);MAG=math.hypot(1,k)
                m.b['l_tile'][i]=(x,y,z,0.,1/MAG,k/MAG,u,v)
        for (x,z),(u,v) in zip(outline[1:-1],outline[2:-1]):
            m.beam('l_gutter',elevate(x,z+s*.061),elevate(u,v+s*.061),.115,.09)
        out=s*outer
        for k,x in enumerate([1.32,4.57,7.85,11.14,14.43,17.72,20.39]):
            cub(m,'l_ashlar',x-.20,x+.20,61.1,top-.16,out-.10,out+.10)
            if k not in (0,6):
                turn=lambda p,x=x,s=s:(x+s*p[0],p[1],out+s*p[2]);rect_open(m,turn,1.50,top-1.31,top-.33,2.77,cols=3,rows=1)
        for x in [2.43,19.06]:
            turn=lambda p,x=x,s=s:(x+s*p[0],p[1],out+s*p[2]); h=local_ground(x,out+s*.19)
            rect_open(m,turn,0,h+.40,top-.31,.81,'l_green','l_gutter',cols=1,rows=3)
            for side in (-1,1):
                xx=x+side*.54; pairs=[(out+s*.13,h+.42),(out+s*.94,local_ground(x,out+s*.94)+.065)]
                for z,bot in pairs:m.beam('l_gutter',(xx,bot,z),(xx,bot+.77,z),.039)
                m.beam('l_gutter',(xx,pairs[0][1]+.77,pairs[0][0]),(xx,pairs[1][1]+.77,pairs[1][0]),.043)
            for i in range(3):
                za,zb=sorted([out+s*(.11+i*.27),out+s*(.38+i*.27)])
                cub(m,'l_concrete',x-.51,x+.51,h-.17,h+.42-i*.13,za,zb)
            # Native kerb/road untouched. Short non-slip access belongs to the building.
            q=[(x-.53,h+.42,out+s*.11),(x+.53,h+.42,out+s*.11),(x+.53,local_ground(x,out+s*.96)+.05,out+s*.96),(x-.53,local_ground(x,out+s*.96)+.05,out+s*.96)]
            c.face('physics',q,normal=(0,1,-s*.42))
        # One inset on the curved foot of each gallery.
        turn=lambda p,s=s:(-2.84-p[2],p[1],s*(z_in+.64)+p[0]);rect_open(m,turn,0,64.47,66.66,.61,frame='l_trim',lintel=True)
    gallery(-1);gallery(1)
    # Sanctuary behind the roof, and three plain stepped attached service volumes.
    apse=Polygon([(18.53,-5.27),(22.74,-5.27),(25.48,-3.22),(25.48,2.15),(22.74,4.12),(18.53,4.12)])
    mass(apse,62.2,73.18)
    vals=list(apse.exterior.coords)
    for (x,z),(u,v) in zip(vals,vals[1:]):m.face('l_slate',[(x,73.33,z),(u,73.33,v),(20.62,75.58,-.48)],normal=(0,1,0))
    mass(box(21.45,-8.07,30.35,8.14),61.85,71.52,'l_dim')
    roof(m,'l_tile',21.34,30.48,-8.16,8.24,-.17,71.67,73.62,2.10,2.95)
    mass(box(23.44,-11.48,29.57,-8.06),62.2,69.44,'l_light')
    roof(m,'l_tile',23.32,29.69,-11.59,-7.96,-9.94,69.53,70.24,.83,1.36)
    mass(box(22.90,8.04,29.45,9.80),62.1,67.58,'l_dim')
    roof(m,'l_tile',22.79,29.58,7.93,9.91,8.78,67.66,68.13,.70,.62)
    for zz in [-5.83,-2.97,1.52,4.51,6.64]:
        for y in [65.91,68.82]:
            rect_open(m,lambda p,zz=zz:(30.36+p[2],p[1],zz-p[0]),0,y,y+1.29,.79,rows=3)
    for s,z in [(-1,-11.49),(1,9.81)]:
        for x in [24.72,27.36]:rect_open(m,lambda p,x=x,s=s,z=z:(x+s*p[0],p[1],z+s*p[2]),0,65.07,66.67,.75,rows=3)
    # West tower, limestone quoins, open-looking belfry and eight-sided spire.
    tx,tz=-3.15,-.32; h=1.76
    footprint=box(tx-h,tz-h,tx+h,tz+h);mass(footprint,59.85,85.64)
    for j in range(4):
        a=j*math.pi/2; co,si=math.cos(a),math.sin(a)
        def turn(p):return (tx+co*p[0]+si*(h+p[2]),p[1],tz-si*p[0]+co*(h+p[2]))
        if j==3:
            surround(m,turn,0,68.38,70.70,.37);rect_open(m,turn,0,63.96,65.31,.28,cols=1,rows=2)
        rect_open(m,turn,0,79.19,80.64,.83,frame='l_sill',rows=2)
        v=(si,0,co); m.disc('l_ashlar',turn((0,81.68,.072)),.53,v,25);m.disc('l_clock',turn((0,81.68,.090)),.40,v,25)
        for k in range(12):
            t=k*math.pi/6; m.beam('l_dark',turn((.31*math.cos(t),81.68+.31*math.sin(t),.11)),turn((.37*math.cos(t),81.68+.37*math.sin(t),.11)),.024,.02)
        for x,y in [(-.16,81.90),(.24,81.77)]:m.beam('l_dark',turn((0,81.68,.117)),turn((x,y,.117)),.032,.021)
        # Carve the belfry opening with jamb blocks and a fitted archivolt; keep the shaft closed for physics.
        surround(m,turn,0,82.64,84.95,.64,bell=True)
        for xx in [-1.02,1.02]:
            m.beam('l_ashlar',turn((xx,82.37,.12)),turn((xx,85.50,.12)),.34,.28)
    for x in [tx-h,tx+h]:
        for z in [tz-h,tz+h]:
            for j,y in enumerate(np.arange(62.06,85.58,.50)):
                a,b=(.53,.33) if j%2==0 else (.33,.53)
                cub(m,'l_ashlar',x-a/2,x+a/2,y,y+.476,z-b/2,z+b/2)
    for y,w,d in [(75.06,3.68,.12),(80.92,3.69,.095),(82.27,3.77,.18),(85.42,3.90,.21),(85.63,4.00,.21)]:
        cub(m,'l_trim',tx-w/2,tx+w/2,y,y+d,tz-w/2,tz+w/2)
    m.lathe('l_slate',(tx,85.78,tz),2.13,6.40,[(0,1),(.06,.96),(.47,.56),(.86,.18),(1,.035)],8)
    m.cylinder('l_bronze',(tx,92.10,tz),.102,.39,10)
    m.beam('l_dark',(tx,92.32,tz),(tx,93.28,tz),.068)
    m.beam('l_dark',(tx-.34,92.92,tz),(tx+.34,92.92,tz),.050)
    for s in [-1,1]:
        for y in [64.33,70.42]:rect_open(m,lambda p,s=s:(x0-p[2],p[1],s*3.58+p[0]),0,y,y+1.64,.64,frame='l_sill',rows=3,lintel=True)
    for x,z in [(x0,z0+.18),(x0,z1-.18)]:
        for j,y in enumerate(np.arange(62.5,74.31,.48)):
            d=.50 if j%2 else .39;cub(m,'l_ashlar',x-.17,x+.29,y,y+.446,z-d/2,z+d/2)
    # Keep even bands/drip edges clear of the actual protected native mesh.
    native_layers=union_all(native(CHUNK))
    def fig(points): return Polygon([world(*p) for p in points])
    for label,model in [('visible',m),('collision',c)]:
        triangles=[p for data in model.b.values() for t in np.array(data).reshape(-1,3,8)[:,:,[0,2]] if (p:=fig(t)).area>1e-8]
        d=union_all(triangles).distance(native_layers)
        print(f'{label} minimum clearance from original road/trail/markings: {d:.3f} m')
        if d<=.14:
            for mat,data in model.b.items():
                close=[np.round(t.tolist(),3).tolist() for t in np.array(data).reshape(-1,3,8)[:,:,[0,2]] if (p:=fig(t)).area>1e-8 and p.distance(native_layers)<=.14]
                if close: print(mat,len(close),close[:12])
        assert d>.14, (label,d)
        for vertices in model.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(vertices):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz]
                vertices[i]=(X,y,Z,NX,ny,NZ,u,v)
    return m,c


def trim_native():
    folder=WORLD/CHUNK
    row=next(b for b in read(folder/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
    outline=union_all([Polygon(p['outer_ring_local']) for p in row['parts']]).buffer(.018)
    path=folder/'buildings_mesh.bin';raw=path.read_bytes()
    magic,version,count=struct.unpack_from('<4sII',raw);assert (magic,version,count)==(b'GTAB',2,12)
    pos=12;out=bytearray(raw[:12]);removed=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',raw,pos);pos+=8
        v=np.frombuffer(raw,'<f4',nv*3,pos).reshape(-1,3);block=raw[pos:pos+24*nv];pos+=24*nv
        indices=np.frombuffer(raw,'<i4',ni,pos).reshape(-1,3);pos+=ni*4
        rem=intersects_xy(outline,v[:,0],v[:,2])[indices].all(axis=1);ids=indices[~rem];removed+=int(rem.sum())
        out+=struct.pack('<II',nv,ids.size)+block+ids.tobytes()
    if pos!=len(raw) or not 30<=removed<=450:raise ValueError(f'Unexpected or already trimmed Catastro mesh: {removed} triangles')
    path.write_bytes(out);print(f'Removed {removed} GTAB triangles for {REF}')


def save(p,d,level=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=level)+'\n')


def main():
    p=argparse.ArgumentParser();p.add_argument('--trim-native',action='store_true');opts=p.parse_args()
    m,c=build(); path=ROOT/ASSETS;path.mkdir(parents=True,exist_ok=True)
    for ident,mesh,tex in [('san_lorenzo',m,images()),('san_lorenzo_col',c,{})]:glb(path/(ident+'.glb'),mesh,tex,ident)
    if opts.trim_native:trim_native()
    d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
    save(d/'zona.json',dict(id=ZONE,nombre='Iglesia de San Lorenzo de Peñacastillo',activa=True,version=1))
    items=[dict(id='san_lorenzo_exterior',asset_id='san_lorenzo',pos_xz=ANCHOR.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='san_lorenzo_col',collision_layer=4,ref_catastro=REF)]
    # Canopies in the PNOA, set back from the native street / trail at the foot of the hill.
    native_mesh=union_all(native(CHUNK))
    trees=[(-5040.1,1490.4,.87),(-5032.6,1491.2,1.06),(-5025.7,1491.,.91),(-5017.6,1488.4,.72),
           (-5036.,1442.1,.94),(-5031.2,1438.,1.05),(-5026.4,1435.9,.91),(-5008.8,1423.2,.87)]
    for i,(x,z,scale) in enumerate(trees):
        assert native_mesh.distance(Point(x,z))>3.80
        items.append(dict(id=f'san_lorenzo_arbol_{i:02}',asset_id=['roble_prado_abierto','castano_copa_extensa'][i%2],
                          pos_xz=[x,z],scale=scale,rot_deg=i*31,snap_to_ground=True,is_building=True))
    save(d/'objetos.json',dict(items=items))
    q=ROOT/'assets/biblioteca/catalogo/indice.json'; d=read(q);d['recursos']['modelos'].update({i:f'{ASSETS}/{i}.glb' for i in ['san_lorenzo','san_lorenzo_col']});save(q,d,1)
    q=ROOT/'assets/mapa/indice_zonas.json';d=read(q)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(q,d)
    q=ROOT/'game/config/auto_facade_styles.json'; s=q.read_text()
    if REF not in s:q.write_text(s.replace('  "exclude_catastro_refs": [','  "exclude_catastro_refs": [\n    "'+REF+'",',1))


if __name__=='__main__':main()
