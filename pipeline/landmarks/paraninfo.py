"""Whole exterior on Sevilla; retain the native GTAP Plaza de la Universidad."""
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from shapely.geometry.polygon import orient

from casyc import HOME, CHUNK, ROOT, center, ground, parcels as casyc_parcels
from mas import Elevation, loft
from menendez_pelayo import directed, rim
from mortera_iglesia import Mesh, MATS, glb

REF = '4929401VP3142H'
ZONE = 'centro/paraninfo'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN = np.array((-377., -228.))
BASE = 13.9
ROOF = 32.09
MATS.update({
    'pu_stone': ('ffffff', .95, 0, 'pu_stone'), 'pu_plaza': ('c4b6a3', .94, 0, None),
    'pu_pale': ('e0d7c7', .91, 0, None), 'pu_course': ('cfbea9', .91, 0, None),
    'pu_glass': ('273b54', .38, .13, None), 'pu_glint': ('3e5e7c', .35, .11, None),
    'pu_dark': ('272e38', .71, .15, None), 'pu_iron': ('434844', .74, .26, None),
    'pu_roof': ('ffffff', .93, 0, 'pu_gravel'), 'pu_membrane': ('45484d', .89, 0, None),
    'pu_sky': ('5d96bd', .31, .10, None), 'pu_sky2': ('8dafc5', .34, .11, None),
    'pu_word': ('ffffff', .9, 0, 'pu_word'), 'pu_red': ('a83240', .9, 0, None),
    'pu_yellow': ('e4bc4e', .88, 0, None), 'pu_blue': ('294779', .9, 0, None),
    'pu_white': ('efebe2', .91, 0, None),
})


def parts():
    source = json.loads((HOME/'buildings_and_pois.json').read_text())
    row = next(b for b in source['buildings'] if b['ref_catastro'] == REF)
    ret = {int(p['part_id'][-1]): Polygon(np.asarray(p['outer_ring_local']) + center(CHUNK)) for p in row['parts']}
    assert set(ret) == {1, 2, 3, 4, 5}
    return ret


def textures():
    rng = random.Random(4929401)
    stone = Image.new('RGB', (512, 512), '#bfb6aa'); pen = ImageDraw.Draw(stone)
    for row in range(10):
        for col in range(-1, 7):
            x, y = col*86+(row % 2)*43, round(row*51.2)
            q = rng.randrange(-6, 7)
            pen.rectangle((x+1,y+1,x+84,y+50), fill=(218+q,210+q,196+q))
            for _ in range(180):
                t=q+rng.randrange(-10,10)
                pen.point((x+rng.randrange(2,83),y+rng.randrange(2,49)), fill=(218+t,210+t,196+t))
    gravel = Image.new('RGB', (192,192)); px=gravel.load()
    for y in range(192):
        for x in range(192):
            q=rng.randrange(-14,15); px[x,y]=(153+q,144+q,130+q)
    word = Image.new('RGB', (1024,96), '#cec4b3'); pen=ImageDraw.Draw(word)
    pen.text((512,48), 'UNIVERSIDAD DE CANTABRIA', font=ImageFont.truetype('DejaVuSerif.ttf',56), anchor='mm', fill='#3b3733')
    return {'pu_stone':stone, 'pu_gravel':gravel, 'pu_word':word}


def glass(f,u,y,w,h,rows=2,cols=2,d=.035):
    f.box('pu_dark',u,y,d-.035,w+.11,h+.11,.11)
    f.panel('pu_glass',u,y,d+.023,w,h)
    for i in range(1,cols):f.box('pu_dark',u+w*(i/cols-.5),y,d+.036,.040,h,.025)
    for j in range(1,rows):
        f.box('pu_dark',u,y+h*(j/rows-.5),d+.036,w,.044,.025)
    if h>3:
        f.panel('pu_glint',u-w*.25,y+h*.25,d+.024,w*.44,h*.18)


def gallery(f, lo, hi, street):
    n=max(1,round((hi-lo)/3.52)); g=(hi-lo)/n
    for j in range(n):
        u=lo+g*(j+.5)
        if street:
            base=ground(*f.xyz(u,0,.2)[::2]); sill=max(20.35, base+.38)
            glass(f,u,(sill+24.43)/2,g-.66,max(.35,24.43-sill),2,2) if sill<24.08 else None
        glass(f,u,27.80,g-.74,5.22,5,2)
        for v in ([u-g/2,u+g/2] if j==n-1 else [u-g/2]):
            f.box('pu_pale',v,27.82,.071,.46,5.52,.195)
            for h,w,d in ((30.48,.56,.22),(30.63,.72,.28),(30.78,.81,.33)):
                f.box('pu_pale',v,h,.095,w,.14,d)
    for y,h,d in ((24.87,.21,.23),(30.98,.23,.26),(31.27,.21,.35),(31.51,.22,.43)):
        f.box('pu_pale',(lo+hi)*.5,y,.098,hi-lo,h,d)


def auditorium(f,w,south):
    n=7 if south else 6
    for j in range(n):
        u=(j+.5-n/2)*(w-.85)/n
        base=ground(*f.xyz(u,0,.12)[::2]); low=max(18.35,base+.95)
        if low<21.55:glass(f,u,low,(w-.85)/n*.70,1.08,2,2)
        glass(f,u,22.04,(w-.85)/n*.71,1.91,2,2)
        if not south:
            glass(f,u,28.95,.43,2.20,2,1)
            if j in (1,4):glass(f,u,25.83,.44,.56,1,1)
    if south:
        r=w*.334; s=26.36; rise=3.42
        f.arch(0,s,r,rise,.165,'pu_course',fill='pu_glass',width=.125,depth=.109)
        for u in np.linspace(-r*.74,r*.74,6):
            h=rise*math.sqrt(1-(u/r)**2)
            f.box('pu_dark',float(u),s+h/2,.048,.036,h,.035)
        f.box('pu_course',0,s-.05,.081,2*r+.07,.11,.24)


def slab(m,c,p,y,b=.23,mat='pu_roof'):
    for mesh,color in ((m,mat),(c,'physics')):
        loft(mesh,p,y-b,y,color); mesh.polygon(color,p,y)
        # A soffit should be visible from below the projecting eastern bay or portico.
        if mesh is m:
            from shapely import constrained_delaunay_triangles
            for t in constrained_delaunay_triangles(p).geoms:
                mesh.face('pu_pale',[(x,y-b,z) for x,z in list(t.exterior.coords)[:3]],normal=(0,-1,0))


def canopy(m,c,p):
    a,b=min(rim(p),key=lambda e: e[0][0]+e[1][0]); f,w=directed(m,a,b); cf=Elevation(c,f.center,f.along)
    fy=25.12; top=30.10
    slab(m,c,p,top,.41,'pu_course')
    f.box('pu_pale',0,29.94,.008,w,.40,.095)
    f.panel('pu_word',0,29.92,.058,9.20,.86)
    f.box('pu_pale',0,30.43,.04,w,.17,.19)
    for u in (-5.98,-3.59,-1.20,1.20,3.59,5.98):
        f.column(u,fy,-.33,4.58,.205,'pu_pale')
        cf.box('physics',u,27.44,-.33,.44,4.64,.44)
    # Bevel the rise from the existing plaza into the portico, not the public sidewalk.
    # A vertical edge of only 0.11 m still stalls the stock capsule at this seam.
    portico_w=w-.30
    f.box('pu_plaza',0,24.95,-1.69,portico_w,.34,2.56)
    cf.box('physics',0,24.95,-1.69,portico_w,.34,2.56)
    for e,mat in ((f,'pu_plaza'),(cf,'physics')):
        q=portico_w*.5
        e.mesh.face(mat,[e.xyz(-q,24.76,.48),e.xyz(q,24.76,.48),e.xyz(q,fy,-.412),e.xyz(-q,fy,-.412)],normal=(e.normal[0]*.4,1,e.normal[1]*.4))
        for side in (-1,1):
            x=side*q
            e.mesh.face(mat,[e.xyz(x,24.65,.48),e.xyz(x,24.65,-.412),e.xyz(x,fy,-.412),e.xyz(x,24.76,.48)],normal=(side*e.along[0],0,side*e.along[1]))
    for a,col in ((-4.15,'pu_blue'),(-2.36,'pu_red'),(0.,'pu_red'),(2.36,'pu_white'),(4.15,'pu_blue')):
        f.beam('pu_pale',a,30.49,-.13,a,32.61,-.13,.047)
        def flag(mat,high,low):
            for l,r,k,h in ((.04,.38,0,-.07),(.38,.71,-.07,-.14),(.71,1.07,-.14,-.08)):
                f.plane(mat,[(a+l,low+k),(a+r,low+h),(a+r,high+h),(a+l,high+k)],-.113-(l*.05))
                m.face(mat,[f.xyz(a+l,low+k,-.117-l*.05),f.xyz(a+r,low+h,-.117-l*.05),f.xyz(a+r,high+h,-.117-l*.05),f.xyz(a+l,high+k,-.117-l*.05)],normal=(-f.normal[0],0,-f.normal[1]))
        if a==0:
            for mat,hi,lo in [('pu_red',32.51,32.34),('pu_yellow',32.34,32.03),('pu_red',32.03,31.85)]:flag(mat,hi,lo)
        elif a==-2.36:flag('pu_white',32.51,32.19);flag('pu_red',32.19,31.85)
        else:flag(col,32.51,31.85)


def boundaries(m,c):
    # Existing 802934414 plaza and its grade remain. Keep the fence behind the public footway and leave the native gate open.
    segments=[((-400.38,-251.33),(-400.84,-241.02)),((-401.16,-235.12),(-402.76,-194.89)),((-402.76,-194.89),(-399.33,-191.27)),((-399.33,-191.27),(-389.28,-192.49))]
    for a,b in segments:
        f,w=directed(m,a,b);cf=Elevation(c,f.center,f.along)
        count=max(1,round(w/2.0));g=w/count
        ys=[]
        for j in range(count+1):
            u=-w/2+j*g; x,_,z=f.xyz(u,0,0)
            foot=ground(x,z)+.22; st=.44 if z < -239 else (.76 if z<-204 else .96)
            y=foot+st; ys.append(y)
            f.box('pu_pale',u,y-.24,0,.22,.53,.31)
            f.box('pu_iron',u,y+.52,0,.052,1.07,.061)
        for j,(y,v) in enumerate(zip(ys,ys[1:])):
            u=-w/2+j*g
            a0,b0=f.xyz(u,y-.66,0),f.xyz(u+g,v-.66,0)
            a1,b1=f.xyz(u,y,0),f.xyz(u+g,v,0)
            for mesh,mat,depth in ((m,'pu_stone',.13),(c,'physics',.12)):
                for d in (-depth,depth):
                    e=(f.normal[0]*d,0,f.normal[1]*d)
                    mesh.face(mat,[tuple(np.array(p)+e) for p in (a0,b0,b1,a1)],normal=(f.normal[0]*np.sign(d),0,f.normal[1]*np.sign(d)))
                mesh.face(mat,[f.xyz(u,y,-depth),f.xyz(u+g,v,-depth),f.xyz(u+g,v,depth),f.xyz(u,y,depth)],normal=(0,1,0))
            for h in (.2,1.0): f.beam('pu_iron',u,y+h,0,u+g,v+h,0,.046)
            for j2 in range(1,round(g/.18)):
                t=j2/round(g/.18); f.box('pu_iron',u+g*t,y+(v-y)*t+.52,0,.026,1.02,.027)
            # Collider follows fence plane, not the adjacent sidewalk.
            cf.plane('physics',[(u,y),(u+g,v),(u+g,v+1),(u,y+1)],0)


def model():
    p=parts(); m,c=Mesh(),Mesh()
    footprint=union_all([p[1],p[3]]).buffer(.0001).buffer(-.0001).simplify(.012)
    assert footprint.geom_type=='Polygon'
    split_z=-218.52
    for a,b in rim(footprint):
        a,b=np.array(a),np.array(b)
        cuts=[a,b]
        if (a[1]-split_z)*(b[1]-split_z)<0: cuts.insert(1,a+(b-a)*(split_z-a[1])/(b[1]-a[1]))
        for a0,b0 in zip(cuts,cuts[1:]):
            f,w=directed(m,a0,b0); cf=Elevation(c,f.center,f.along)
            if w<.005: continue
            x,z=f.center; nx,nz=f.normal
            for e,mat in ((f,'pu_stone'),(cf,'physics')): e.plane(mat,[(-w/2,BASE),(w/2,BASE),(w/2,ROOF),(-w/2,ROOF)],0)
            if w<1.4: continue
            if nz>.94:
                auditorium(f,w,True)
            elif nx>.93:
                if z>split_z: auditorium(f,w,False)
                else: gallery(f,-w/2+.30,w/2-.30,True)
            elif nz<-.93:
                gallery(f,-w/2+.25,w/2-.25,True)
                # Garage door opens to Tantín below the stone cornice.
                glass(f, -w*.24,22.60,3.20,1.81,3,2)
            elif nx<-.92:
                if z<split_z:
                    n0=min(w/2,(-245.1-z)/f.along[1]); n1=min(w/2,(-228.90-z)/f.along[1])
                    for lo,hi in ((-w/2,n0),(n1,w/2)):
                        if hi-lo>1.8: gallery(f,lo+.18,hi-.18,False)
                    u=(-237.04-z)/f.along[1]
                    for j in (-1,0,1):glass(f,u+j*3.18,26.67,2.74,2.96,2,3,.065)
                    for j in (-1,1):glass(f,u+j*5.27,27.08,.99,2.33,2,1,.065)
                    for j in (-1,0,1):glass(f,u+j*2.25,31.16,1.79,.98,1,2)
                else:
                    for j in range(5):
                        u=(j-2)*w/5; glass(f,u,28.78,.41,2.18,2,1)
                        yy=ground(*f.xyz(u,0,.19)[::2])+1.01
                        glass(f,u,yy,1.87,1.10,2,2)
            f.box('pu_pale' if z<split_z else 'pu_course',0,ROOF-.15,.028,w,.30,.10)
    slab(m,c,footprint,ROOF,.25)
    for a,b in rim(footprint):
        if math.dist(a,b)<.05:continue
        f,w=directed(m,a,b); cf=Elevation(c,f.center,f.along)
        f.box('pu_stone',0,ROOF+.24,-.14,w,.50,.26)
        f.box('pu_pale',0,ROOF+.52,-.13,w,.09,.33)
        cf.box('physics',0,ROOF+.24,-.14,w,.5,.26)
    auditorium_roof=p[1].buffer(-.31)
    slab(m,c,auditorium_roof,ROOF+.023,.063,'pu_membrane')
    east_spur=p[5]
    for mesh,mat in ((m,'pu_stone'),(c,'physics')):
        loft(mesh,east_spur,16.8,23.72,mat)
    slab(m,c,east_spur,23.78,.19,'pu_pale')
    a,b=max(rim(east_spur),key=lambda r:r[0][0]+r[1][0]); e,w=directed(m,a,b)
    glass(e,0,21.67,w*.69,2.87,3,3)
    glass(e,0,19.84,w*.48,1.40,1,2)
    canopy(m,c,p[4]); boundaries(m,c)
    # Skylight and mechanical ends interpreted from the official orthophoto.
    sky=list(orient(p[2],sign=1).exterior.coords)[:4]
    sx,sz=p[2].centroid.coords[0]; tip=(sx,34.60,sz)
    slab(m,c,p[2],32.57,.49,'pu_pale')
    for j,(a,b) in enumerate(zip(sky,sky[1:]+sky[:1])):
        aa=(a[0],32.58,a[1]); bb=(b[0],32.58,b[1]);
        for mesh,mat in ((m,'pu_sky' if j%2==0 else 'pu_sky2'),(c,'physics')): mesh.face(mat,[aa,bb,tip],normal=np.cross(np.array(tip)-aa,np.array(bb)-aa))
        m.beam('pu_dark',aa,tip,.074)
        for t in (.25,.5,.75):m.beam('pu_glint',np.array(aa)*(1-t)+np.array(bb)*t,tip,.033)
    for x,z,y,w,l,h in ((-367.3,-246.9,32.40,6.4,3.3,.61),(-367.9,-248.1,32.91,3.5,2.4,.47),(-367.7,-224.7,32.39,7.7,3.0,.61),(-365.3,-221.3,32.44,6.6,2.5,.71),(-371.88,-224.0,32.61,2.9,4.1,.75)):
        for mesh,mat in ((m,'pu_membrane'),(c,'physics')):mesh.box_outward(mat,(x,y,z),(w,h,l))
        m.box_outward('pu_pale',(x,y+h/2+.05,z),(w+.16,.10,l+.16))
    clearance(m,c)
    for mesh in (m,c):
        for mat,v in mesh.b.items():mesh.b[mat]=[(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,t) for x,y,z,nx,ny,nz,u,t in v]
    return m,c


def clearance(*models):
    raw=(HOME/'roads_mesh.bin').read_bytes(); off=12; cc=center(CHUNK); polys=[[],[]]
    assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
    clip=box(-416,-263,-343,-185)
    for group in range(4):
        n,k=struct.unpack_from('<II',raw,off);off+=8
        if group in (0,1,3):
            pts=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3)[:,[0,2]]+cc
            idx=np.frombuffer(raw,'<i4',k,off+40*n).reshape(-1,3)
            for t in pts[idx]:
                if (p:=Polygon(t)).area>1e-8 and p.intersects(clip):polys[group==3].append(p)
        off+=40*n+4*k
    roads,marks=map(union_all,polys)
    assert not roads.is_empty and not marks.is_empty
    for m in models:
        p=union_all([Polygon(t) for v in m.b.values() for t in np.array(v)[:,[0,2]].reshape(-1,3,2) if Polygon(t).area>1e-8])
        print('Paraninfo GTAR clearance %.3f m road, %.3f m markings; overlaps %.3f/%.3f m²' % (p.distance(roads),p.distance(marks),p.intersection(roads).area,p.intersection(marks).area))
        if p.distance(roads)<.125:
            for l in p.intersection(roads.buffer(.13)).geoms if hasattr(p.intersection(roads.buffer(.13)),'geoms') else (p.intersection(roads.buffer(.13)),):print('Close geometry bounds',l.bounds)
        assert min(p.distance(roads),p.distance(marks))>.125


def trim():
    cc=center(CHUNK)
    local=lambda p: Polygon(np.asarray(p.exterior.coords)-cc).buffer(.014)
    target=local(union_all(list(parts().values())).buffer(.0001).buffer(-.0001))
    neighbor=local(union_all(list(casyc_parcels().values())))
    path=HOME/'buildings_mesh.bin'; raw=path.read_bytes(); off=12; out=bytearray(raw[:12]); counts={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for g in range(12):
        n,k=struct.unpack_from('<II',raw,off);off+=8
        pts=np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3)
        ix=np.frombuffer(raw,'<i4',k,off+24*n).reshape(-1,3)
        cut=intersects_xy(target,pts[:,0],pts[:,2])[ix].all(axis=1)
        assert not cut[intersects_xy(neighbor,pts[:,0],pts[:,2])[ix].any(axis=1)].any()
        if cut.any():counts[g]=int(cut.sum())
        keep=ix[~cut]; out+=struct.pack('<II',n,keep.size)+raw[off:off+24*n]+keep.tobytes(); off+=24*n+4*k
    assert off==len(raw) and counts in ({},{2:68,9:68,10:26}),counts
    if counts:path.write_bytes(out)
    print('Paraninfo triangles removed:',counts)


def register():
    def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='Paraninfo de la Universidad de Cantabria',activa=True,version=1))
    save(p/'objetos.json',{'items':[dict(id='paraninfo_edificio',asset_id='paraninfo_edificio',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='paraninfo_colision',collision_layer=4)]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(p.read_text())
    for k in ('paraninfo_edificio','paraninfo_colision'):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
    save(p,d,1)


if __name__=='__main__':
    m,c=model(); out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    glb(out/'paraninfo_edificio.glb',m,textures(),'Paraninfo de la Universidad de Cantabria')
    glb(out/'paraninfo_colision.glb',c,{},'Paraninfo, colisión de exteriores')
    trim();register()
