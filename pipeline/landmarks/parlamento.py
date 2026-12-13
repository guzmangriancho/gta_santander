"""Hospital de San Rafael: Calle Alta exterior and open arcade, no courtyard interior."""
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Polygon, Point

from hernan_cortes import ROOT, WORLD, center, ground
from mas import Elevation, loft
from menendez_pelayo import directed, rim
from mortera_iglesia import Mesh, MATS, glb

REF='4324017VP3142C'
CHUNK='c_27_11'; HOME=WORLD/CHUNK
ZONE='centro/parlamento'; ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN=np.array((-1015.,246.))
F=np.array((-1021.3585,219.154)); U=np.array((41.351,-8.390)); U/=np.linalg.norm(U); V=np.array((-U[1],U[0]))
LEFT=-19.18; RIGHT=21.10; DEPTH=55.52
EAVE=40.86; RIDGE=43.66; BELT=35.96; START=33.92
MATS.update({
 'pr_stone':('ffffff',.94,0,'pr_stone'),'pr_rubble':('ffffff',.96,0,'pr_rubble'),'pr_trim':('d8cbb4',.94,0,None),
 'pr_worn':('c4b9a5',.95,0,None),'pr_base':('a69e8e',.95,0,None),'pr_pave':('797268',.96,0,'pr_pave'),
 'pr_vault':('c7bdab',.95,0,None),'pr_roof':('ffffff',.95,0,'pr_tile'),'pr_cap':('9d674f',.93,0,None),
 'pr_glass':('48627b',.36,.14,None),'pr_open':('26323a',.65,.12,None),'pr_frame':('cdc8b3',.88,0,None),
 'pr_iron':('414041',.77,.20,None),'pr_gold':('a38e68',.83,.13,None),'pr_word':('ffffff',.93,0,'pr_word'),
 'pr_red':('ac3042',.90,0,None),'pr_yellow':('dfb851',.90,0,None),'pr_white':('eee8e0',.90,0,None),
 'pr_sky':('6b969a',.35,.15,None),'pr_sky2':('527a83',.38,.18,None),'pr_steel':('829798',.53,.22,None),
})


def pt(u,y,v):
    x,z=F+u*U+v*V;return (float(x),y,float(z))


def uv(xz):
    d=np.asarray(xz)-F;return float(U@d),float(V@d)


def poly(coords):return Polygon([pt(u,0,v)[::2] for u,v in coords])


def native_parts():
    r=json.loads((HOME/'buildings_and_pois.json').read_text());cc=center(CHUNK)
    b=next(b for b in r['buildings'] if b['ref_catastro']==REF)
    assert len(b['parts'])==6
    return [Polygon(np.asarray(p['outer_ring_local'])+cc) for p in b['parts']]


def tex():
    rng=random.Random(4324017); out={}
    for k,w,h,base in [('pr_stone',86,46,(193,185,170)),('pr_rubble',35,26,(157,148,130)),('pr_pave',80,63,(190,183,170)),('pr_tile',21,18,(163,105,83))]:
        im=Image.new('RGB',(512,512),tuple(b-25 for b in base)); d=ImageDraw.Draw(im)
        for j in range(512//h+2):
            for i in range(-1,512//w+2):
                x=i*w+(j%2)*(w//2);y=j*h
                q=rng.randrange(-11,12); color=tuple(b+q for b in base)
                d.rectangle((x+1,y+1,x+w-1,y+h-1),fill=color)
                d.line((x+2,y+1,x+w-2,y+1),fill=tuple(b+8 for b in color))
                for _ in range(w*h//11):
                    n=rng.randrange(-13,14);d.point((x+rng.randrange(2,w-1),y+rng.randrange(2,h-1)),fill=tuple(b+n for b in color))
        out[k]=im
    im=Image.new('RGB',(1024,80),'#cdc4b1');d=ImageDraw.Draw(im)
    d.text((512,41),'PARLAMENTO DE CANTABRIA',font=ImageFont.truetype('DejaVuSerif.ttf',45),anchor='mm',fill='#655439');out['pr_word']=im
    return out


def box(m,mat,u,y,v,w,h,d):
    Elevation(m,F,U).box(mat,u,y,v,w,h,d)


def band(f,a,b,y,d=.06):
    for off,h,proj in ((0,.17,.14),(.15,.13,.24),(.27,.16,.32),(.44,.13,.39)):
        f.box('pr_trim',(a+b)/2,y+off,d+proj*.32,b-a,h,proj)


def window(f,u,y,w,h,d=.018,barred=False,door=False):
    f.box('pr_worn',u,y,d-.027,w+.19,h+.23,.13)
    f.box('pr_open',u,y,d+.042,w+.043,h+.052,.065)
    f.panel('pr_glass',u,y,d+.080,w-.07,h-.075)
    for t in (-.5,0,.5):f.box('pr_frame',u+t*w,y,d+.086,.045,h+.025,.035)
    for t in np.linspace(-.5,.5,6 if h>1.8 else 4):f.box('pr_frame',u,y+t*h,d+.086,w,.042,.035)
    if door:
        f.box('pr_frame',u,y-h*.31,d+.101,w-.10,h*.32,.065)
    else:
        f.box('pr_trim',u,y-h/2-.08,d+.052,w+.17,.13,.19)
    if barred:
        for t in (-.33,-.17,0,.17,.33):f.box('pr_iron',u+t*w,y,d+.11,.021,h,.031)


def arcade_open(f, cf, left, right, ctr, r, bottom_left, bottom_right, thickness, cap=BELT-.10):
    # Spandrels, voussoirs and their intrados are modeled; the opening is genuinely empty.
    for el,mat in ((f,'pr_stone'),(cf,'physics')):
        for a,b,y in ((left,ctr-r,bottom_left),(ctr+r,right,bottom_right)):
            el.box(mat,(a+b)/2,(y+cap)/2,-thickness/2,b-a,cap-y,thickness)
        for i in range(16):
            t,s=math.pi*i/16,math.pi*(i+1)/16
            a,b=(ctr+r*math.cos(t),START+r*math.sin(t)),(ctr+r*math.cos(s),START+r*math.sin(s))
            for d in (0,-thickness):
                if el is cf and d<0: continue
                if d==0:el.plane(mat,[a,b,(b[0],cap),(a[0],cap)],d)
                else:el.mesh.face(mat,[el.xyz(*p,d) for p in (a,b,(b[0],cap),(a[0],cap))],normal=(-el.normal[0],0,-el.normal[1]))
            el.mesh.face('pr_worn' if el is f else mat,[el.xyz(*p,d) for p,d in ((a,0),(b,0),(b,-thickness),(a,-thickness))],normal=(-el.along[0]*math.cos((t+s)/2),-math.sin((t+s)/2),-el.along[1]*math.cos((t+s)/2)))
    f.arch(ctr,START,r,r,.030,'pr_trim',width=.20,depth=.071)
    for u in (ctr-r-.09,ctr+r+.09):
        y=bottom_left if u<ctr else bottom_right
        f.box('pr_worn',u,(y+START)/2,.021,.18,START-y,.13)
        f.box('pr_trim',u,START,.048,.37,.14,.24)


def trim_niche(f):
    f.box('pr_worn',.74,38.22,.08,2.03,2.55,.22)
    f.box('pr_trim',.74,37.09,.19,2.20,.33,.37)
    f.box('pr_base',.74,37.91,.201,.98,1.08,.09)
    f.arch(.74,38.42,.50,.48,.259,'pr_trim',fill='pr_base',width=.14,depth=.057)
    for a in np.linspace(.17,2.97,12):
        f.beam('pr_trim',.74,38.425,.259,.74+.45*math.cos(a),38.425+.43*math.sin(a),.270,.024)
    for u in (-.04,1.52):
        f.box('pr_trim',u,38.19,.217,.23,1.96,.28)
        f.box('pr_trim',u,39.17,.25,.38,.19,.34)
    f.plane('pr_trim',[(-.42,39.29),(1.90,39.29),(.74,39.89)],.278)
    for a,b in (((-.47,39.29),(.74,39.91)),((.74,39.91),(1.95,39.29))):f.beam('pr_worn',*a,.30,*b,.30,.10)
    for s in (-1,1):
        u=.74+s*1.71
        f.box('pr_worn',u,37.37,.102,.55,.55,.19)
        for j in range(15):
            a=.52*j;b=.52*(j+1);r=.28-j*.015
            f.beam('pr_trim',u+r*math.cos(a),37.37+r*math.sin(a),.224,u+(r-.015)*math.cos(b),37.37+(r-.015)*math.sin(b),.224,.058)
        u=.74+s*3.30
        f.beam('pr_iron',u,36.26,.13,u,39.34,1.58,.046)
        for mat,l,h in (([('pr_white',0,.50),('pr_red',.50,1)] if s<0 else [('pr_red',0,.25),('pr_yellow',.25,.75),('pr_red',.75,1)])):
            for j in range(6):
                a,b=j/6,(j+1)/6
                def q(t,tt):return f.xyz(u+t*1.37,39.18-tt*1.39-.22*t,1.13+.27*math.sin(t*4.5)-.23*tt)
                pts=[q(a,l),q(b,l),q(b,h),q(a,h)]
                f.mesh.face(mat,pts);f.mesh.face(mat,pts[::-1])
    f.plane('pr_word',[(-4.96,35.275),(6.44,35.275),(6.44,36.145),(-4.96,36.145)],.064,[(1,1),(0,1),(0,0),(1,0)])


def board_y(u,v):
    # Both shoulders of Calle Alta already have different GTAR elevations.
    # Interpolate the native lip, then join the gallery floor with an internal taper.
    edge=np.interp(u,[-19.5,-16,-12,-8,-4,0,4,8,12,16,21.1],[31.199,31.187,31.173,31.163,31.156,31.148,31.121,31.094,31.056,31.010,30.945])
    return float(edge+max(0,min(1,(v+.20)/2.45))*(31.23-edge))


def floor(m,c):
    for a,b in zip(np.linspace(LEFT,RIGHT,40),np.linspace(LEFT,RIGHT,40)[1:]):
        for v,w in ((-.62,-.12),(-.12,.25),(.25,1.1),(1.1,2.25),(2.25,4.75)):
            ps=[pt(u,board_y(u,t)-(.22 if t<-.5 else .004 if t<0 else 0),t) for u,t in ((a,v),(b,v),(b,w),(a,w))]
            m.face('pr_pave',ps,normal=(0,1,0)); c.face('physics',ps,normal=(0,1,0))


def vaults(m, f, centers, gap):
    for ctr in centers:
        # The crossing barrel vaults rise toward the centre of each bay.
        w=gap/2-.01
        def p(a,b):
            y=START+1.63*max(math.sqrt(max(0,1-(a/w)**2)),math.sqrt(max(0,1-((b-2.31)/2.31)**2)))
            return pt(ctr+a,y,b)
        for i in range(12):
            a,b=-w+2*w*i/12,-w+2*w*(i+1)/12
            for j in range(12):
                z,h=.48+4.17*j/12,.48+4.17*(j+1)/12
                m.face('pr_vault',[p(a,z),p(b,z),p(b,h),p(a,h)],normal=(0,-1,0))
        for t in (-1,1):
            for i in range(10):
                a=i/10;b=(i+1)/10
                m.beam('pr_worn',p(w*(a-.5)*2,2.31+(a-.5)*4.60*t),p(w*(b-.5)*2,2.31+(b-.5)*4.60*t),.075)
        x,y,z=pt(ctr,35.12,2.50)
        m.cylinder('pr_iron',(x,34.80,z),.021,.36,8)
        m.box_outward('pr_iron',(x,34.69,z),(.22,.23,.22));m.box_outward('pr_gold',(x,34.66,z),(.18,.14,.23))


def roof(m,c):
    # North-to-south edges use the native gable outline except the shifted west alley.
    back_left=LEFT+.033*DEPTH
    outer=[(LEFT-.20,-.28),(RIGHT+.19,-.28),(RIGHT-.46,DEPTH+.09),(back_left-.20,DEPTH+.24)]
    ridge=[(LEFT+5.1,8.1),(RIGHT-7.5,8.1),(RIGHT-7.25,48.45),(back_left+4.3,48.45)]
    sky=[(-11.30,13.3),(12.15,13.3),(12.15,42.38),(-11.30,42.38)]
    for j in range(4):
        k=(j+1)%4
        for mesh,mat in ((m,'pr_roof'),(c,'physics')):
            for a,b,lo,hi in ((outer,ridge,EAVE,RIDGE),(ridge,sky,RIDGE,42.80)):
                ps=[pt(a[j][0],lo,a[j][1]),pt(a[k][0],lo,a[k][1]),pt(b[k][0],hi,b[k][1]),pt(b[j][0],hi,b[j][1])]
                n=np.cross(np.array(ps[1])-ps[0],np.array(ps[3])-ps[0]); mesh.face(mat,ps,uv=[(uv(p[::2])[0]*.25,uv(p[::2])[1]*.25) for p in ps],normal=n if n[1]>0 else -n)
        m.beam('pr_cap',pt(ridge[j][0],RIDGE+.035,ridge[j][1]),pt(ridge[k][0],RIDGE+.035,ridge[k][1]),.15)
        m.beam('pr_steel',pt(sky[j][0],42.83,sky[j][1]),pt(sky[k][0],42.83,sky[k][1]),.19)
    # This is an opaque exterior-only skylight. No model of the chamber or courtyard below.
    mid=np.mean(sky,axis=0);tip=pt(mid[0],45.14,mid[1]);p0=[pt(u,42.83,v) for u,v in sky]
    for j in range(4):
        a,b=p0[j],p0[(j+1)%4]
        for mesh,mat in ((m,'pr_sky' if j in (0,2) else 'pr_sky2'),(c,'physics')):
            normal=np.cross(np.array(b)-a,np.array(tip)-a);mesh.face(mat,[a,b,tip],normal=normal if normal[1]>0 else -normal)
        m.beam('pr_steel',a,tip,.090)
        for t in np.linspace(.055,.945,16):m.beam('pr_steel',np.array(a)*(1-t)+np.array(b)*t,tip,.033)
    for u,v,y in [(-8.2,11.2,43.11),(-4.1,11.2,43.11),(0.0,11.2,43.11),(4.1,11.2,43.11),(8.2,11.2,43.11),(-8.2,45.3,43.23),(-4.1,45.3,43.23),(0,45.3,43.23),(4.1,45.3,43.23),(8.2,45.3,43.23)]:
        box(m,'pr_cap',u,y,v,1.4,.18,1.1);box(m,'pr_sky2',u,y+.10,v,1.1,.10,.85)


def street_facing(mesh,at):
    f=Elevation(mesh,at,U); f.normal=-V
    return f


def make():
    m,c=Mesh(),Mesh(); f=street_facing(m,F);cf=street_facing(c,F)
    gap=(RIGHT-LEFT)/9; centers=[LEFT+(j+.5)*gap for j in range(9)]
    for j,u in enumerate(centers):
        a,b=u-gap/2,u+gap/2
        arcade_open(f,cf,a,b,u,1.72,board_y(a,0)-.27,board_y(b,0)-.27,.57)
        q=street_facing(m,F+V*4.62)
        window(q,u,32.59 if j%2 else 32.69,1.25 if j%2 else 1.68,1.54 if j%2 else 2.83,.09,door=j%2==0)
        if j!=4:
            big=j in (1,3,5,7)
            window(f,u,37.45 if big else 38.08,1.36 if big else 1.01,2.50 if big else 1.43)
    for e,mat in ((f,'pr_stone'),(cf,'physics')):
        e.box(mat,(LEFT+RIGHT)/2,(35.83+EAVE)/2,-.35,RIGHT-LEFT,EAVE-35.83,.70)
        e.box(mat,(LEFT+RIGHT)/2,33.63,-4.73,RIGHT-LEFT,4.90,.18)
    ceiling=poly([(LEFT,.40),(RIGHT,.40),(RIGHT,4.88),(LEFT,4.88)])
    for t in constrained_delaunay_triangles(ceiling).geoms:
        m.face('pr_vault',[(x,35.90,z) for x,z in list(t.exterior.coords)[:3]],normal=(0,-1,0))
    for y in (BELT,EAVE-.57):band(f,LEFT,RIGHT,y,.045)
    trim_niche(f); floor(m,c); vaults(m,f,centers,gap)
    # Side and back walls follow the grade. Recreate the one open east end of the arcade.
    corners=[(LEFT,0),(RIGHT,0),(RIGHT-.27,32),(RIGHT-.57,DEPTH),(LEFT+.033*DEPTH,DEPTH)]
    for k,(a,b) in enumerate(zip(corners[1:]+[corners[0]],corners[2:]+corners[:2])):
        if k==4:break
        if k==0:
            a0,b0=pt(a[0],0,a[1])[::2],pt(a[0]-.04,0,4.71)[::2]
            e,w=directed(m,b0,a0); ce=Elevation(c,e.center,e.along)
            # The side of the accessible portico uses the same level as the gallery.
            arcade_open(e,ce,-w/2,w/2,0,1.50,30.58,30.58,.49)
            band(e,-w/2,w/2,BELT,.015)
            for q,mat in ((e,'pr_rubble'),(ce,'physics')):q.plane(mat,[(-w/2,35.82),(w/2,35.82),(w/2,EAVE),(-w/2,EAVE)],0)
            window(e,0,37.74,1.06,1.69)
            for q,mat in ((e,'pr_pave'),(ce,'physics')):
                q.mesh.face(mat,[q.xyz(-1.48,31.23,-.30),q.xyz(1.48,31.23,-.30),q.xyz(1.48,30.64,.63),q.xyz(-1.48,30.83,.63)],normal=(q.normal[0]*.58,1,q.normal[1]*.58))
            a=(a[0]-.04,4.71)
        aa,bb=pt(a[0],0,a[1])[::2],pt(b[0],0,b[1])[::2]; e,w=directed(m,bb,aa);ce=Elevation(c,e.center,e.along)
        mat='pr_rubble' if k!=2 else 'pr_stone'
        for q,color in ((e,mat),(ce,'physics')):q.plane(color,[(-w/2,23),(w/2,23),(w/2,EAVE),(-w/2,EAVE)],0)
        for y in (35.71,EAVE-.56):band(e,-w/2,w/2,y,.015)
        n=max(1,round(w/4.52)); step=w/n
        for j in range(n):
            u=-w/2+(j+.5)*step; g=ground(*e.xyz(u,0,.22)[::2])
            window(e,u,37.38,1.14 if j%3 else 1.03,1.89 if j%3 else 1.58)
            if g<34:window(e,u,max(30.40,g+1.43),1.26,1.76,barred=k!=2)
            if g<29.55:window(e,u,g+.78,.91,1.11,barred=True)
        for u in (-w/2+.21,w/2-.21):
            for y in np.arange(26.1,EAVE-.30,.43):e.box('pr_stone',u,y,.033,.40+(round(y*10)%2)*.08,.41,.12)
    roof(m,c)
    check_clearance(m,c)
    for mesh in (m,c):
        for mat,v in mesh.b.items():mesh.b[mat]=[(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,t) for x,y,z,nx,ny,nz,u,t in v]
    return m,c


def check_clearance(*models):
    raw=(HOME/'roads_mesh.bin').read_bytes();at=12; cc=center(CHUNK); roads=[]; marks=[]
    assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
    for g in range(4):
        n,k=struct.unpack_from('<II',raw,at);at+=8
        if g in (0,1,3):
            v=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3)[:,[0,2]]+cc
            ix=np.frombuffer(raw,'<i4',k,at+40*n).reshape(-1,3)
            for t in v[ix]:
                if ((t[:,0]>-1075)&(t[:,0]<-958)&(t[:,1]>188)&(t[:,1]<304)).any() and (p:=Polygon(t)).area>1e-9:(marks if g==3 else roads).append(p)
        at+=40*n+4*k
    road,stripe=union_all(roads),union_all(marks)
    raw=union_all(native_parts())
    print(f'Original GTAB cadastral envelope overlaps native roadway: {raw.intersection(road).area:.3f} m²')
    for m in models:
        p=union_all([q for v in m.b.values() for t in np.array(v)[:,[0,2]].reshape(-1,3,2) if (q:=Polygon(t)).area>1e-9]); d=p.distance(road); s=p.distance(stripe)
        print(f'Parlamento GTAR gap {d:.3f} m roadway, {s:.3f} m markings, {p.intersection(road).area:.4f} m² intersection')
        if min(d,s)<=.125:
            near=p.intersection(road.buffer(.125));print('Close bounds',near.bounds,[uv((x,z)) for x,z in ((near.bounds[0],near.bounds[1]),(near.bounds[2],near.bounds[3]))] if not near.is_empty else [])
        assert min(d,s)>.125


def trim():
    cc=center(CHUNK); g=union_all(native_parts()).buffer(.001).buffer(-.001)
    p=Polygon(np.array(g.exterior.coords)-cc).buffer(.014)
    path=HOME/'buildings_mesh.bin';raw=path.read_bytes();at=12;out=bytearray(raw[:12]); cuts={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for group in range(12):
        n,k=struct.unpack_from('<II',raw,at);at+=8
        verts=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3); idx=np.frombuffer(raw,'<i4',k,at+24*n).reshape(-1,3)
        cut=intersects_xy(p,verts[:,0],verts[:,2])[idx].all(axis=1)
        if cut.any():cuts[group]=int(cut.sum())
        keep=idx[~cut];out+=struct.pack('<II',n,keep.size)+raw[at:at+24*n]+keep.tobytes();at+=24*n+4*k
    assert at==len(raw)
    print('Parlamento GTAB trim:',cuts)
    if cuts:path.write_bytes(out)


def register():
    def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    q=ROOT/'assets/mapa/zonas'/ZONE;q.mkdir(parents=True,exist_ok=True)
    save(q/'zona.json',dict(id=ZONE,nombre='Parlamento de Cantabria',activa=True,version=1))
    save(q/'objetos.json',{'items':[dict(id='parlamento_edificio',asset_id='parlamento_edificio',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='parlamento_colision',collision_layer=4)]})
    q=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(q.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(q,d)
    q=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(q.read_text())
    for k in ('parlamento_edificio','parlamento_colision'):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
    save(q,d,1)


if __name__=='__main__':
    m,c=make(); out=ROOT/ASSETS; out.mkdir(parents=True,exist_ok=True)
    glb(out/'parlamento_edificio.glb',m,tex(),'Parlamento de Cantabria, Hospital de San Rafael')
    glb(out/'parlamento_colision.glb',c,{},'Parlamento, colisión de exteriores y soportal')
    trim();register()
