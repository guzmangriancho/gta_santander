"""Parque del Agua: local park pieces, no changes to GTAR, GTAP or the heightfield."""
from pathlib import Path
import json, math
import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.geometry import LineString, Point, Polygon
from hernan_cortes import ROOT, ground
from mortera_iglesia import Mesh, glb, MATS, norm
from parque_vaca import native, triangles, ell, tube

ZONE='centro/parque_agua'; ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
CHUNKS=('c_26_11','c_27_11','c_28_11')
ANCHOR=(-870.,241.)
MATS.update({k:(color,rough,metal,tex) for k,color,rough,metal,tex in [
 ('pa_stone','9d927e',.95,0,'pa_stone'),('pa_coping','b8b7a8',.91,0,None),
 ('pa_damp','52665b',.9,0,'pa_stone'),('pa_water','395d67',.42,.08,'pa_water'),
 ('pa_white','aac0bc',.5,.06,None),('pa_brown','79593b',.94,0,None),
 ('pa_woodlight','b38d5f',.91,0,None),('pa_brick','a36f55',.91,0,'pa_stone'),
 ('pa_steel','454745',.78,.13,None),('pa_ivy','456134',.93,0,None),
 ('pa_leaves','57713b',.93,0,None),('pa_bank','587945',.96,0,None)
]})

def xyz(xz,h): return (float(xz[0]),float(h),float(xz[1]))
def g(xz):return ground(float(xz[0]),float(xz[1]))
def flat(m,mat,poly,fun,step=1.):
    for face in triangles(poly,step):
        a,b,c=[np.array(xyz(q,fun(q))) for q in face]; n=np.cross(b-a,c-a)
        if n[1]<0:n=-n
        m.face(mat,[a,b,c],normal=n)

def rock(m,p,y,r,idx=0):
    x,z=p
    ell(m,'pa_damp' if idx%4==0 else 'pa_stone',(x,y,z),(r,r*(.43+.10*(idx%3)),r*(.75+.05*(idx%4))),n=8,k=5)

def hydraulic(m,c,clear):
    from shapely.affinity import scale
    footprint=scale(Point(-855.08,256.06).buffer(1,quad_segs=20),4.06,1.12)
    bed=footprint.buffer(-.22); skirt=footprint.buffer(.57)
    assert clear.covers(skirt)
    level=max(g(q) for q in bed.exterior.coords)+.082
    # Cascade and sample stretches beside (not across) the stepped pedestrian route.
    paths=[([(-879.5,227.7),(-876.7,228.4),(-875.4,231.0),(-875.1,234.5),(-871.9,236.3),(-869.2,238.4),(-866.2,240.5),(-864.8,243.3),(-866.15,246.6),(-866.75,248.6),(-863.2,251.6),(-861.2,254.2),(-859.38,255.74)],.78)]
    for line,w in paths:
        l=LineString(line); region=l.buffer(w,cap_style='round'); assert clear.covers(region)
        approach=region.difference(bed)
        def inlet(q):
            blend=min(1.,max(0.,1.0-bed.distance(Point(q))/2.2))
            return (g(q)+.12)*(1-blend)+(level+.004)*blend
        flat(m,'pa_water',approach,inlet,.46)
        rim=l.buffer(w+.43).difference(region.union(skirt));flat(m,'pa_damp',rim,lambda q:g(q)+.23,.55)
        for i in range(1,int(l.length/.73)):
            f=i*.73;p=np.array(l.interpolate(f).coords[0]);p2=np.array(l.interpolate(f+.2).coords[0]);d=norm(p2-p);v=np.array([d[1],-d[0]])
            for k in (-1,1):
                q=p+v*k*(w+.25)
                if skirt.distance(Point(q))<.40:continue
                rock(m,q,g(q)+.13,.46+.12*math.sin(i*1.9+k),i*2+k)
            if i%4==0 and skirt.distance(Point(p))>1:
                q=[p+v*.64-d*.055,p-v*.54-d*.055,p-v*.54+d*.055,p+v*.64+d*.055];m.face('pa_white',[xyz(a,g(a)+.144) for a in q],normal=(0,1,0))
    # Headwater is a landscaped bed. The rock outlet survives, as shown in the 2022 photos.
    for i,(x,z,s) in enumerate([(-880.4,227.2,.63),(-878.8,227.15,.79),(-879.5,227.05,.91),(-880.3,227.45,.72),(-878.55,227.85,.64)]):rock(m,(x,z),g((x,z))+.41,s,i)
    # Use the contour here instead of a level platform across the hillside.
    # The water and low lip are level. The grassy outside falls back to the native surface.
    flat(m,'pa_water',bed,lambda _:level,.42)
    flat(m,'pa_coping',footprint.difference(bed.union(region)),lambda _:level+.092,.35)
    flat(m,'pa_bank',skirt.difference(footprint.union(region)),lambda q:g(q)+.028+max(0,1-footprint.distance(Point(q))/.57)*(level+.092-g(q)),.23)
    wall=list(bed.exterior.coords)
    for a,b in zip(wall,wall[1:]):
        if region.intersects(LineString([a,b])):continue
        n=norm((a[1]-b[1],0,b[0]-a[0]));m.face('pa_stone',[xyz(a,level-.045),xyz(b,level-.045),xyz(b,level+.092),xyz(a,level+.092)],normal=n)
    lip=list(footprint.exterior.coords)
    for a,b in zip(lip,lip[1:]):
        if region.intersects(LineString([a,b])):continue
        n=norm((b[1]-a[1],0,a[0]-b[0]));qq=[xyz(a,g(a)-.18),xyz(b,g(b)-.18),xyz(b,level+.105),xyz(a,level+.105)]
        c.face('physics',qq,normal=n);c.face('physics',qq,normal=-n)
    for i,(q,r) in enumerate([((-856.53,256.47),.26),((-852.21,256.17),.31)]):rock(m,q,level+.01,r,i)


def wheel(m,c,clear):
    x,z=-863.0,244.3; p=(x,z); y=g(p); assert clear.covers(Point(p).buffer(1.45))
    cy=y+1.22;r=1.11
    for dx in [-.36,.36]:
        n=20
        for j in range(n):
            a,t=j*math.tau/n,(j+1)*math.tau/n
            def point(a):return (x+dx,cy+math.cos(a)*r,z+math.sin(a)*r)
            m.beam('pa_brown',point(a),point(t),.103,.105)
            if j%2==0:
                m.beam('pa_woodlight',(x+dx,cy,z),point(a),.074,.071)
                m.beam('pa_woodlight',(x-.42,point(a)[1],point(a)[2]),(x+.42,point(a)[1],point(a)[2]),.13,.067)
    m.beam('pa_steel',(x-.86,cy,z),(x+.86,cy,z),.102)
    for dx in (-.66,.66):
        for dz in (-.50,.50):m.beam('pa_brown',(x+dx,y+.04,z+dz),(x+dx,cy+.07,z),.13,.13)
        m.box_outward('pa_stone',(x+dx,y+.12,z),(.31,.30,1.32))
        c.box_outward('physics',(x+dx,y+.12,z),(.31,.30,1.32))


def pergola(m,c,clear):
    # Three rose-coloured piers and two seats, as in Street View next to the lower plaza.
    ctr=np.array([-878.8,266.1]);u=np.array([.922,-.387]);v=np.array([.387,.922]);q=lambda a,b:ctr+a*u+b*v
    apron=Polygon([q(a,b) for a,b in [(-3.5,-.9),(3.5,-.9),(3.7,1.35),(2.4,2.35),(-2.4,2.35),(-3.7,1.35)]])
    apron=apron.intersection(clear.buffer(-.09))
    flat(m,'pa_coping',apron,lambda p:g(p)+.13,.50)
    for a in (-2.22,0.,2.22):
        p=q(a,0); y=g(p)
        if not clear.covers(Point(p).buffer(.29)): continue
        m.box('pa_brick',xyz(p,y+1.02),(.29,2.15,.31),.39);c.box('physics',xyz(p,y+1.02),(.29,2.15,.31),.39)
    y=g(ctr)+2.13
    for b in (-.37,.36):m.beam('pa_brown',xyz(q(-2.65,b),y),xyz(q(2.65,b),y),.11,.12)
    for a in np.arange(-2.6,2.7,.49):
        m.beam('pa_brown',xyz(q(a,-.76),y+.05),xyz(q(a,.65),y+.05),.064,.067)
        p=q(a,.19);ell(m,'pa_ivy' if a%1>.42 else 'pa_leaves',xyz(p,y+.21+math.cos(a*2)*.15),(.54,.40,.65),n=9,k=6)
    for a in [-1.09,1.12]:
        p=q(a,.07);b=g(p);m.box('pa_woodlight',xyz(p,b+.43),(1.77,.11,.40),.39)
        for dx in [-.64,.64]:
            pp=q(a+dx,.07);m.box('pa_steel',xyz(pp,b+.21),(.09,.44,.33),.39)


def textures():
    rng=np.random.default_rng(147);a=np.full((512,512,3),(115,106,86),float)+rng.normal(0,7,(512,512,1));s=Image.fromarray(np.uint8(np.clip(a,0,255)));d=ImageDraw.Draw(s)
    for j in range(-1,15):
        for i in range(-1,12):
            x=i*49+(j%2)*23;y=j*38;n=int(rng.integers(132,183));d.polygon([(x+4,y+3),(x+42,y+1),(x+47,y+9),(x+42,y+33),(x+4,y+35),(x,y+27)], fill=(n,n-8,n-19))
    yy,xx=np.mgrid[:512,:512];w=np.array([58,91,98])+((np.sin(yy/9+xx/14)+np.sin(yy/3.5-xx/19))*3+rng.normal(0,2,(512,512)))[:,:,None]
    return {'pa_stone':s,'pa_water':Image.fromarray(np.uint8(np.clip(w,0,255)))}


def main():
    data=[native(ch) for ch in CHUNKS]
    roads,marks,ped=(union_all([n[i] for n in data]) for i in range(3)); limit=Point(-870,245).buffer(124)
    safe=limit.difference(roads.buffer(.8)).difference(ped.buffer(.26)).difference(marks.buffer(.9))
    m,c=Mesh(),Mesh(); hydraulic(m,c,safe);wheel(m,c,safe);pergola(m,c,safe)
    for name,mesh in [('visible',m),('collision',c)]:
        fp=union_all([p for raw in mesh.b.values() for t in np.array(raw).reshape(-1,3,8)[:,:,[0,2]] if (p:=Polygon(t)).area>1e-7])
        a,b,d=fp.distance(roads),fp.distance(marks),fp.distance(ped);print(name,'GTAR / marcas / GTAP',round(a,3),round(b,3),round(d,3));assert min(a,b)>.4 and d>.11
    path=ROOT/ASSETS;path.mkdir(parents=True,exist_ok=True); aid='parque_agua_conjunto';co=aid+'_colision';models={}
    for name,mesh,tx in [(aid,m,textures()),(co,c,{})]:
        for k,raw in mesh.b.items():mesh.b[k]=[(x-ANCHOR[0],y,z-ANCHOR[1],*rest) for x,y,z,*rest in raw]
        glb(path/f'{name}.glb',mesh,tx,'Parque del Agua: '+name);models[name]=f'{ASSETS}/{name}.glb'
    items=[dict(id=aid,asset_id=aid,pos_xz=list(ANCHOR),snap_to_ground=False,is_building=True,collision_asset_id=co,collision_layer=4)]
    accents=[(-886,226),(-869,226),(-868,235),(-861,231),(-855,242),(-849,246),(-841,244),(-918,253),(-914,258),(-912,268),(-892,271),(-882,261),(-851,247),(-834,241),(-822,247),(-926,269),(-944,270),(-935,283),(-902,272),(-886,236)]
    for i,p in enumerate(accents):
        if not safe.covers(Point(p).buffer(.93)) or (abs(p[0]+859)<10 and abs(p[1]-250)<8):continue
        items.append(dict(id=f'parque_agua_arbol_{i}',asset_id='arbol_pereda' if i%3 else 'castano_copa_extensa',pos_xz=list(p),scale=.79+(i%4)*.085,rot_deg=i*31,snap_to_ground=True,is_building=True))
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    def save(p,d,indent=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=indent)+'\n')
    save(zone/'zona.json',dict(id=ZONE,nombre='Parque del Agua (Sotileza)',activa=True,version=1));save(zone/'objetos.json',dict(items=items))
    cat=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(cat.read_text());d['recursos']['modelos'].update(models);save(cat,d,1)
    idx=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(idx.read_text());
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(idx,d)
if __name__=='__main__':main()
