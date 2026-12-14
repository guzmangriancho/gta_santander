"""Stylized floating marina detail; no DEM, pavement or navigation edits."""
import json
import math
import numpy as np
from shapely.geometry import Point
from darsena_molnedo import ROOT, NORTH, DECK
from mortera_iglesia import Mesh, MATS, glb
from muelle_calderon import save

ID='pantalanes_molnedo'
ZONE='centro/'+ID
MATS.update({
    'pm_deck':('ac9e82',.92,0,None), 'pm_deck_edge':('766450',.93,0,None),
    'pm_float':('605a51',.95,0,None), 'pm_cap':('b2a690',.9,0,None),
    'pm_pile':('3d4650',.76,.25,None), 'pm_white':('e8e8de',.43,.06,None),
    'pm_silver':('a5a9ac',.58,.3,None), 'pm_steel':('485257',.58,.35,None),
    'pm_blue':('203857',.65,0,None), 'pm_yellow':('cbb17f',.75,0,None),
    'pm_window':('263b44',.36,.12,None), 'pm_hull_blue':('39485a',.49,.08,None),
    'pm_hull_green':('61766d',.55,.08,None)})
SOUTH=[(346,-32),(375,-35),(400,-32),(431,-27.2),(458,-24.5),(483,-22.8),(509,-20.5),
       (536,-15.8),(565,-11),(596,-7.4),(627,-4),(663,0),(703,3.2)]
# Separate fingers off the Castelar wall and the small newer slips near the east end.
NORTH_FINGERS=[(402,-52),(415,-48),(429,-48),(442,-46),(455,-44),(466,-44),(479,-47),
    (494,-45),(511,-41),(527,-41),(543,-37),(561,-40),(575,-36),(590,-29),(608,-31),
    (624,-27),(646,-34),(661,-28),(680,-22),(696,-22),(714,-19)]


def build():
    # Ownership by finger root, entirely inside the same streaming rectangle except
    # the few north fingers that straddle Z=-60. The asset remains loaded with the wall.
    anchors={'sur':(558,190),'norte':(558,-310),'noreste':(558,190)}
    banks={k:(Mesh(),Mesh()) for k in anchors}
    rng=np.random.default_rng(91023)
    occupied=[]
    def world(k):
        ox,oz=anchors[k]
        return lambda q,y:(q[0]-ox,y,q[1]-oz)
    def slab(k,a,b,width,ya,yb,thick,mat,side,collision=True):
        m,c=banks[k]; f=world(k); a,b=np.array(a,float),np.array(b,float)
        d=b-a; n=np.array([-d[1],d[0]])/np.linalg.norm(d);off=n*width/2
        pts=[f(a+off,ya),f(b+off,yb),f(b-off,yb),f(a-off,ya)]
        down=[(x,y-thick,z) for x,y,z in pts]
        for i,j in [(0,1),(1,2),(2,3),(3,0)]:
            nn=np.array(pts[i])-np.array(pts[j]); normal=(nn[2],0,-nn[0]);
            m.face(side,[pts[i],down[i],down[j],pts[j]],normal=normal)
        m.face(mat,pts,normal=(0,1,0))
        if collision:c.face('physics',pts,normal=(0,1,0))
        return d/np.linalg.norm(d), n
    def metal(k,q,y,r,h,material='pm_pile'):
        m,_=banks[k];m.cylinder(material,world(k)(q,y),r,h,9)
    def run(k,a,b,width,wood=True,collision=True,plates=True,pile=True):
        a=np.array(a,float);b=np.array(b,float);m,_=banks[k];f=world(k); length=np.linalg.norm(b-a)
        y=.82 if wood else .68
        d,n=slab(k,a,b,width,y,y,.94,'pm_deck' if wood else 'pm_cap','pm_deck_edge' if wood else 'pm_float',collision)
        if plates:
            for pos in np.arange(3.9,length-.25,4.):
                q=a+d*pos
                slab(k,q-d*.026,q+d*.026,width*.99,y+.003,y+.003,.008,'pm_deck_edge','pm_deck_edge',False)
        if pile:
            for pos in np.arange(3.4,length-1.1,11.):
                q=a+d*pos+n*(width*.53)
                metal(k,q,-.68,.135,2.78);metal(k,q,2.10,.147,.19,'pm_silver')
        return d,n
    def rail(k,a,b,top_a,top_b):
        m,_=banks[k];f=world(k)
        for hh in [.54,1.0]:m.beam('pm_silver',f(a,top_a+hh),f(b,top_b+hh),.047)
        for t in np.linspace(0,1,max(3,round(np.linalg.norm(b-a)/2))):
            q=a*(1-t)+b*t;y=top_a*(1-t)+top_b*t
            m.beam('pm_steel',f(q,y),f(q,y+1.),.067)
    def craft(k,q,heading,length,width,sail,variant):
        m,_=banks[k];d=np.array(heading);n=np.array([-d[1],d[0]]);f=world(k)
        def p(t,u,y):return f(q+d*t*length+n*u*width,y)
        # Tapered bow, flat transom and a freeboard stripe touch the water.
        shape=[(-.49,-.38),(-.46,-.46),(-.06,-.50),(.34,-.30),(.50,0),(.34,.30),(-.06,.50),(-.46,.46),(-.49,.38)]
        hull=['pm_white','pm_white','pm_hull_blue','pm_hull_green'][variant]
        for a,b in zip(shape,shape[1:]+shape[:1]):
            ru,rv=a;su,sv=b
            m.face(hull,[p(ru,rv,.69),p(su,sv,.69),p(su*.93,sv*.84,-.14),p(ru*.93,rv*.84,-.14)])
            m.face('pm_white',[p(0,0,.71),p(su,sv,.69),p(ru,rv,.69)],normal=(0,1,0))
        yaw=-math.atan2(d[1],d[0])
        m.box('pm_yellow',p(-.24,0,.726),(length*.39,.037,width*.66),yaw)
        m.box('pm_white',p(.01,0,1.03 if sail else 1.12),(length*.30,.61 if sail else .82,width*.63),yaw)
        m.box('pm_window',p(-.02,0,1.38 if sail else 1.59),(length*.22,.10,width*.60),yaw)
        if sail:
            mast=p(.02,0,1.40);m.cylinder('pm_silver',mast,.040,length*.87,6)
            m.beam('pm_silver',p(.02,0,2.0),p(-.29,0,2.0),.058)
        else:
            m.box('pm_blue',p(-.30,0,.93),(length*.17,.32,width*.53),yaw)
    def moorings(k,a,b,d,n,only_two_sides=True):
        L=np.linalg.norm(b-a)
        for ix,pos in enumerate(np.arange(5.,L-2.8,5.25)):
            for sign in [1,-1] if only_two_sides else [-1]:
                if rng.random()<.33:continue
                q=a+d*pos;n1=n*sign;sz=float(rng.uniform(5.1,9.1)); w=float(rng.uniform(1.9,2.65))
                # Each branch keeps real narrow fingers, with channel water between them.
                run(k,q,q+n1*(min(4.15,sz*.55)),.59,plates=False,pile=False)
                center=q+n1*(sz*.5+.95)+d*1.68
                if any(np.linalg.norm(center-r)<3.35 for r in occupied):continue
                if DECK.buffer(.45).covers(Point(center)) or DECK.buffer(.20).covers(Point(center+n1*sz*.5)):continue
                occupied.append(center); craft(k,center,n1,sz,w,bool(rng.random()<.39),int(rng.integers(0,4)))
    # South spine is at water level, separate from the solid dike behind it.
    a=(344.,9.);b=(697.4,52.6)
    run('sur',a,b,2.75,pile=False)
    for i,(ex,ez) in enumerate(SOUTH):
        rx=ex-5.8 if i<len(SOUTH)-1 else 697.4
        rz=9.+(rx-344.)*(43.6/353.4)
        p=np.array([rx,rz]);q=np.array([ex,ez]);d,n=run('sur',p,q,2.2 if i<12 else 2.9)
        moorings('sur',p,q,d,n,only_two_sides=i<12)
    run('sur',(702.1,53.6),(708.3,3.3),4.05,wood=False,collision=False,plates=True,pile=False)
    run('sur',(702.1,53.6),(725.8,56.5),3.4,wood=False,collision=False,plates=False,pile=False)
    # One measured boarding point descends from the south quay to its own spine.
    a=np.array((395.,18.85)); k=np.array((395.,16.48)); b=np.array((384.,13.90))
    # Short level landing over the coping keeps the up-ramp above the wall.
    _,n0=slab('sur',a,k,1.44,3.89,3.89,.15,'pm_deck','pm_steel')
    _,n=slab('sur',k,b,1.40,3.89,.82,.15,'pm_deck','pm_steel')
    for sign in [1,-1]:
        rail('sur',a+n0*sign*.66,k+n0*sign*.66,3.89,3.89)
        rail('sur',k+n*sign*.65,b+n*sign*.65,3.89,.82)

    for i,(x,z) in enumerate(NORTH_FINGERS):
        seg=next((a,b) for a,b in zip(NORTH,NORTH[1:]) if a[0]<=x<=b[0]); a,b=seg
        zz=a[1]+(b[1]-a[1])*(x-a[0])/(b[0]-a[0]); k='norte' if zz<-60 else 'noreste'
        p=np.array((x-.4,zz+1.33));q=np.array((x-2.1,z));d,n=run(k,p,q,1.42 if i%4 else 1.74)
        if i%4==1 and np.linalg.norm(q-p)>7.:
            a=p+d*4.5; run(k,a-n*4.9,a+n*4.9,1.06,plates=False,pile=False)
        moorings(k,p,q,d,n,only_two_sides=i<16)
    return anchors,banks,len(occupied)


def install():
    anchors,banks,boats=build(); models={}; entries=[]
    for k,(m,c) in banks.items():
        path=ROOT/f'assets/biblioteca/local/{ZONE}/modelos';path.mkdir(parents=True,exist_ok=True)
        aid=f'{ID}_{k}'
        for key,mesh in [(aid,m),(aid+'_col',c)]:
            f=path/(key+'.glb');glb(f,mesh,{},key);models[key]=f.relative_to(ROOT).as_posix()
        entries.append(dict(id=aid,asset_id=aid,pos_xz=list(anchors[k]),snap_to_ground=False,collision_asset_id=aid+'_col',collision_layer=2))
    f=ROOT/'assets/biblioteca/catalogo/indice.json';j=json.loads(f.read_text());j['recursos']['modelos'].update(models);save(f,j,1)
    f=ROOT/'assets/mapa/indice_zonas.json';j=json.loads(f.read_text());
    if ZONE not in j['zonas']:j['zonas'].append(ZONE);save(f,j)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Pantalanes de Molnedo',activa=True,version=1));save(zone/'objetos.json',dict(items=entries))
    print('Moored decorative boats',boats)

if __name__=='__main__':install()
