"""La Sardinera, Ramón Ruiz Lloreda, 1991. Game-scale interpretation, not a scan.

PNOA centers the small stone base within the existing island. Street photos show
an asymmetric skirt, apron, raised right hand and the shallow carpancho of fish.
"""
from __future__ import annotations

import json
import math

import numpy as np

from los_reginas import save
from monumento_incendio import limb, skin, spin, texture
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT

ASSET = 'la_sardinera'
ZONE = 'centro/' + ASSET
ORIGIN = (352.7355, -357.9626)
BASE_Y = 16.91
YAW = math.radians(201)
BZ, PAT, DARK, ST, JOINT = 'ls_bronze', 'ls_patina', 'ls_dark', 'ls_stone', 'ls_joint'
MATS.update({BZ: ('59605a', .69, .26, 'ls_bz'), PAT: ('555f58', .78, .17, 'ls_bz'),
             DARK: ('414843', .83, .18, 'ls_bz'), ST: ('a39f94', .95, 0, 'ls_st'),
             JOINT: ('696963', .99, 0, None)})


def body(p):
    x, y, z = spin(p, YAW)
    return x, y + BASE_Y, z


def model():
    m, c = Mesh(), Mesh()
    # Below-grade skirt on the sloping island; stonework tapers to the upper disc.
    for j in range(18):
        a, b = (2 * math.pi * k / 18 for k in (j, j+1))
        def at(t, r, y):
            return r*math.cos(t), BASE_Y+y, r*math.sin(t)
        for lo, hi, r, rr, shift in ((-.50,-.17,1.08,1.05,.00),(-.17,.005,1.052,.96,.12)):
            a1,b1 = a+shift,b+shift
            for aa,bb,mat in ((a1,a1+.017,JOINT),(a1+.017,b1-.017,ST),(b1-.017,b1,JOINT)):
                m.face(mat,[at(aa,r,lo),at(bb,r,lo),at(bb,rr,hi),at(aa,rr,hi)],
                       normal=(math.cos((aa+bb)/2), .4, math.sin((aa+bb)/2)))
        m.face(ST, [(0,BASE_Y+.005,0),at(a,.96,.005),at(b,.96,.005)], normal=(0,1,0))
    c.cylinder('physics',(0,BASE_Y-.50,0),1.052,.50,24)
    c.cylinder('physics',(0,BASE_Y,0),.31,2.66,12)

    # Bodice, turned head, hair and a neck that is visible under the basket.
    skin(m,BZ,[(0,1.35,0,.29,.18),(.04,1.56,-.017,.23,.151),(.045,1.78,.00,.32,.198),
               (.058,1.98,.01,.355,.19),(.06,2.085,-.005,.285,.158),(.012,2.18,.004,.13,.126)],body,n=23,ripple=.09)
    skin(m,BZ,[(.01,2.10,.021,.103,.092),(.007,2.22,.018,.102,.095),(-.024,2.253,.045,.111,.114),
               (-.047,2.32,.07,.137,.145),(-.049,2.42,.05,.146,.15),(-.038,2.53,.008,.123,.14),
               (-.026,2.59,-.006,.099,.108),(-.021,2.624,.0,.042,.048)],body,n=20,ripple=.035)
    skin(m,DARK,[(-.048,2.30,-.095,.094,.055),(-.04,2.43,-.102,.13,.079),(-.032,2.55,-.06,.12,.096),
                 (-.025,2.62,-.022,.071,.068)],body,n=15,ripple=.082)
    limb(m,BZ,[((-.067,2.346,.186),.029),((-.075,2.388,.217),.042),((-.068,2.449,.172),.018)],body,n=9)
    for s in (-1,1):
        limb(m,DARK,[((-.065+s*.087,2.413,.172),.013),((-.068+s*.04,2.42,.193),.013)],body,n=7)
    limb(m,DARK,[((-.112,2.314,.188),.009),((-.074,2.305,.203),.012),((-.017,2.316,.181),.008)],body,n=8)

    # Bare shins below a wrapped underskirt; separate leading and rear feet.
    for s, top, foot, dz in ((-1,.91,-.246,.10),(1,1.06,.155,-.055)):
        skin(m,PAT,[(foot,.012,dz+.092,.104,.168),(foot-.005,.067,dz+.057,.086,.13),
                    (foot,.13,dz,.066,.069),(foot+.019,.28,dz-.017,.074,.067),
                    (foot+.027,.45,dz-.008,.10,.103),(foot+.047,.60,dz+.007,.092,.093),
                    (s*.14,top,.02,.118,.108)],body,n=13,ripple=.10)
    skin(m,DARK,[(-.075,.52,.003,.265,.151),(-.051,.65,.003,.31,.181),(-.026,.78,.0,.36,.184),
                  (.012,1.08,.004,.368,.201),(.041,1.30,.003,.33,.197),(.049,1.56,-.014,.226,.151)],body,n=34,ripple=.21,phase=2.1)
    # Apron lies over the skirt, with two pockets and stitched folds.
    def apron(u,v):
        w=.335-.077*(v**1.55)
        return u*w+.037-.037*(1-v), .79+.77*v+u*.064*(1-v), .194+.060*(1-u*u)+.019*math.sin(11*u+v*4)*(1.0-.42*v)
    for i in range(12):
        for j in range(20):
            u=-1+j/10; v=i/12
            m.face(PAT,[body(apron(a,b)) for a,b in ((u,v),(u+.1,v),(u+.1,v+1/12),(u,v+1/12))],normal=spin((0,.1,1),YAW))
    for s in (-1,1):
        for edge in ((-.27,.32,-.27,.61),(.27,.32,.27,.61),(-.27,.32,.27,.32),(-.27,.61,.27,.61)):
            a,b,d,e=edge
            p=apron(s*.49+a,b); q=apron(s*.49+d,e)
            limb(m,BZ,[((p[0],p[1],p[2]+.009),.012),((q[0],q[1],q[2]+.011),.012)],body,n=7)
    for s in (-1,1):
        limb(m,PAT,[((s*.223,2.075,.103),.030),((s*.154,1.985,.182),.037),
                    ((s*.072,1.736,.213),.029),((.048,1.579,.181),.016)],body,n=8)
    limb(m,PAT,[((-.22,1.55,.136),.021),((-.077,1.554,.232),.026),((.127,1.55,.231),.026),
                ((.263,1.535,.144),.022)],body,n=10)

    # Right arm up against the rim; opposite elbow and knuckles at the waist.
    limb(m,BZ,[((-.229,2.058,.003),.155),((-.403,2.068,.012),.141),((-.558,2.145,.027),.119),
               ((-.658,2.218,.045),.101),((-.696,2.324,.078),.081),((-.707,2.477,.106),.069),
               ((-.697,2.593,.130),.043),((-.690,2.650,.136),.059),((-.668,2.718,.118),.037)],body,n=15,ripple=.12)
    limb(m,PAT,[((.251,2.051,-.010),.145),((.383,1.978,.013),.148),((.483,1.867,.038),.134),
                ((.579,1.772,.051),.105),((.574,1.710,.092),.089),((.441,1.641,.119),.071),
                ((.303,1.538,.167),.050),((.270,1.484,.168),.069),((.254,1.414,.153),.047)],body,n=15,ripple=.095)
    for i in range(4):
        limb(m,BZ,[((-.73+i*.028,2.657,.142),.018),((-.728+i*.028,2.724,.137),.014),
                    ((-.722+i*.029,2.733,.101),.010)],body,n=6)
        limb(m,BZ,[((.267+i*.021,1.482,.194),.015),((.245+i*.020,1.433,.196),.014)],body,n=6)

    # Low wicker profile in bronze. Fish are individual raised silhouettes, not a solid helmet.
    basket=[(-.008,2.610,0,.44,.31),(-.008,2.637,0,.61,.423),(-.012,2.682,0,.731,.507),
            (-.011,2.725,0,.757,.522),(-.011,2.746,0,.735,.506)]
    skin(m,DARK,basket,body,n=40,ripple=.031)
    def rim(t, radius=1., dy=0.):
        return (-.011+.751*radius*math.cos(t),2.728+dy+.017*math.sin(3*t),.515*radius*math.sin(t))
    for i in range(49):
        a,b=(2*math.pi*k/49 for k in (i,i+1))
        limb(m,BZ,[(rim(a),.023),(rim(b),.023)],body,n=6)
        limb(m,PAT,[(rim(a,.89,-.055),.012),(rim((a+b)/2,.99,-.014),.014)],body,n=5)
    rng=np.random.default_rng(1991)
    for i in range(18):
        theta=i*2.399
        r=.06+.72*math.sqrt(i/17)
        x,z=.67*r*math.cos(theta),.46*r*math.sin(theta)
        ang=theta+float(rng.uniform(-1.25,1.25)); length=float(rng.uniform(.19,.34))
        tilt = float(rng.uniform(-.1,.17))
        def fish(p):
            u,v,w=spin(p,ang)
            return body((u+x, v+2.753+tilt*w, w+z))
        skin(m,PAT if i%3 else BZ,[(0,.0,-length*.47,.015,.018),(0,.011,-length*.28,.039,.025),
                                   (0,.018,length*.10,.051,.036),(0,.014,length*.36,.027,.024),
                                   (0,.014,length*.48,.010,.008)],fish,n=9,ripple=.08)
        m.face(BZ,[fish((0,.016,length*.35)),fish((-.047,.068,length*.59)),fish((0,.038,length*.51)),
                   fish((.039,.053,length*.58))],normal=(0,1,0))
    return m,c


def main():
    m,c = model()
    out=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; out.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(cp.read_text())
    images={'ls_bz':texture((211,221,215),23,19,1991),'ls_st':texture((224,224,219),28,7,1992)}
    for key,mesh,tex in ((ASSET,m,images),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        path=out/(key+'.glb'); glb(path,mesh,tex,key)
        cat['recursos']['modelos'][key]=str(path.relative_to(ROOT))
    save(cp,cat,1)
    ip=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']: idx['zonas'].append(ZONE); save(ip,idx)
    zp=ROOT/'assets/mapa/zonas'/ZONE; zp.mkdir(parents=True,exist_ok=True)
    save(zp/'zona.json',dict(id=ZONE,nombre='La Sardinera',activa=True,version=1))
    save(zp/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=list(ORIGIN),rot_deg=0,
         snap_to_ground=False,collision_asset_id=ASSET+'_col',collision_layer=4)]))


if __name__=='__main__':
    main()
