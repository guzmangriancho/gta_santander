"""Rebuild authored Cañadío furniture and steps. No map data is modified.

Run from any path: PYTHONPATH=... python pipeline/landmarks/canadio.py
Dependencies: numpy, shapely, Pillow (as for Plaza Porticada).
Absolute step coordinates and levels are local to c_29_12; see docs/CANADIO.md.
"""
from __future__ import annotations

import math
from pathlib import Path

import numpy as np

from plaza_porticada import Mesh, glb, MATS, norm

ROOT = Path(__file__).resolve().parents[2]
LOCAL = ROOT / 'assets/biblioteca/local/centro/canadio/modelos'
COMMON = ROOT / 'assets/biblioteca/comun/modelos/plaza_y_barrio'
ANCHOR = np.array([-74.55, 0.0, -166.5])
MATS.update({
    'granito': ('97988e', .89, 0., None), 'huella': ('858579', .93, 0., None),
    'forja': ('35403d', .72, .32, None), 'acero': ('53605b', .67, .30, None),
    'tela': ('ded9c3', .92, 0., None), 'ribete': ('c6bfa6', .91, 0., None),
    'asiento': ('aa7957', .84, 0., None), 'mesa': ('7a5943', .83, 0., None),
    'grafito': ('3f4543', .85, .07, None), 'seto': ('445341', .94, 0., None),
})


def panel(mesh, mat, a, b, c, d):
    mesh.face(mat, [a,b,c,d])


def pipe(mesh, mat, a, b, r, sides=8):
    a,b = np.array(a), np.array(b)
    direction = norm(b-a)
    u = norm(np.cross(direction, (0,1,0) if abs(direction[1])<.92 else (1,0,0)))
    v = np.cross(direction,u)
    ring = [r*(math.cos(i*math.tau/sides)*u+math.sin(i*math.tau/sides)*v) for i in range(sides)]
    for i, q in enumerate(ring):
        w = ring[(i+1)%sides]
        mid = norm(q+w)
        mesh.face(mat, [a+q,a+w,b+w,b+q], normal=mid)
        mesh.face(mat, [b,b+q,b+w], normal=direction)
        mesh.face(mat, [a,a+w,a+q], normal=-direction)


def steps():
    mesh, col = Mesh(), Mesh()
    # Each segment is fitted to ground raycasts in the vanilla c_29_12.
    # Upper and lower landings meet the old grades. Intermediate treads are
    # above the mesh rather than intersecting it as the game slopes longitudinally.
    stations = [
        (-72.45,-164.80,-158.80,(9.470,9.304,9.139,8.974,8.808,8.639,8.422)),
        (-70.00,-165.28,-159.28,(9.302,9.184,9.020,8.855,8.690,8.525,8.337)),
        (-67.00,-165.86,-160.05,(9.140,9.061,8.901,8.742,8.583,8.423,8.217)),
        (-64.00,-166.25,-160.48,(8.996,8.941,8.815,8.667,8.519,8.365,8.160)),
        (-61.00,-166.60,-160.90,(8.854,8.781,8.696,8.569,8.423,8.277,8.084)),
        (-58.00,-167.05,-161.28,(8.634,8.574,8.510,8.396,8.274,8.152,7.984)),
        (-55.00,-167.38,-161.65,(8.371,8.331,8.271,8.192,8.095,7.988,7.820)),
        (-52.00,-167.81,-162.00,(8.142,8.083,8.024,7.960,7.861,7.762,7.616)),
        (-49.50,-168.18,-162.31,(7.859,7.803,7.729,7.653,7.594,7.541,7.424))]
    flights = 6
    def point(station, t, level=None):
        x,z0,z1,levels = station
        if level is None:
            i=min(flights-1,int(t*flights))
            f=t*flights-i
            y=levels[i]*(1-f)+levels[i+1]*f
        else:
            y=levels[level]
        return np.array([x,y,(1-t)*z0+t*z1]) - ANCHOR
    for fst,lst in zip(stations,stations[1:]):
        for i in range(flights):
            t0,t1 = i/flights,(i+1)/flights
            a,b = point(fst,t0,i),point(lst,t0,i)
            c,d = point(lst,t1,i),point(fst,t1,i)
            e,f = point(fst,t1,i+1),point(lst,t1,i+1)
            n = norm(np.cross(b-a,c-a))
            if n[1]<0: n=-n
            mesh.face('granito',[a,b,c,d],normal=n)
            mesh.face('huella',[d,c,f,e],normal=(0,0,1))
            # The real player capsule catches on risers before reaching its step
            # probe. A matching continuous slope is used for movement, as with
            # the original plaza. The downhill edges of each tread meet it.
            pa,pb,pc,pd = a-[0,.012,0],b-[0,.012,0],f-[0,.012,0],e-[0,.012,0]
            cn = norm(np.cross(pb-pa,pc-pa))
            if cn[1]<0: cn=-cn
            col.face('physics',[pa,pb,pc,pd],normal=cn)
        # Upper lip blends into the existing top walk; the outer stone keeps
        # the first tread closed without imposing a collider-sized curb.
        a,b=point(fst,0,0),point(lst,0,0)
        al,bl=point(fst,-.12,0),point(lst,-.12,0)
        mesh.face('granito',[a,b,b-[0,.36,0],a-[0,.36,0]],normal=(0,0,-1))
        col.face('physics',[al-[0,.23,0],bl-[0,.23,0],b-[0,.012,0],a-[0,.012,0]],normal=(0,1,0))
    for st,side in ((stations[0],-1),(stations[-1],1)):
        for i in range(flights):
            t0,t1=i/flights,(i+1)/flights
            a,b=point(st,t0,i),point(st,t1,i)
            mesh.face('granito',[a,b,b-[0,.35,0],a-[0,.35,0]],normal=(side,0,0))
    # Characteristic forged diagonals and central rings: three descending rails.
    for st in (stations[0],stations[4],stations[-1]):
        bases=[point(st,i/4.) for i in range(5)]
        for base in bases:
            pipe(mesh,'forja',base-[0,.12,0],base+[0,1.0,0],.028)
        for a,b in zip(bases,bases[1:]):
            pipe(mesh,'forja',a+[0,1,0],b+[0,1,0],.028)
            pipe(mesh,'forja',a+[0,.22,0],b+[0,.22,0],.014)
            pipe(mesh,'forja',a+[0,.25,0],b+[0,.96,0],.012)
            pipe(mesh,'forja',a+[0,.96,0],b+[0,.25,0],.012)
            pipe(col,'physics',a+[0,.82,0],b+[0,.82,0],.055,6)
            center=(a+b)/2+[0,.61,0]
            ring=[center+[0,.095*math.cos(i*math.tau/12),.095*math.sin(i*math.tau/12)] for i in range(12)]
            for p,q in zip(ring,ring[1:]+ring[:1]):
                pipe(mesh,'forja',p,q,.014,5)
    return mesh,col


def mesa():
    m=Mesh()
    m.box('mesa',(0,.735,0),(.72,.054,.72))
    pipe(m,'grafito',(0,.05,0),(0,.715,0),.032)
    for a in (0,math.pi/2,math.pi,1.5*math.pi):
        pipe(m,'grafito',(0,.15,0),(.31*math.cos(a),.032,.31*math.sin(a)),.018)
    return m


def silla():
    m=Mesh()
    for x in (-.19,.19):
        for z in (-.17,.17):
            pipe(m,'grafito',(x,0,z),(x,.79 if z>0 else .43,z),.015)
        pipe(m,'grafito',(x,.41,-.17),(x,.41,.17),.016)
    for z in (-.137,-.067,.003,.073,.143):
        m.box('asiento',(0,.438,z),(.412,.033,.063))
    for y in (.60,.671,.743):
        m.box('asiento',(0,y,.182),(.41,.053,.028))
    return m


def parasol():
    m=Mesh()
    pipe(m,'acero',(0,.05,0),(0,2.69,0),.031)
    m.box('grafito',(0,.051,0),(.46,.10,.46))
    end = [(x,2.19,z) for x,z in [(-1.55,-1.55),(0,-1.55),(1.55,-1.55),(1.55,0),(1.55,1.55),(0,1.55),(-1.55,1.55),(-1.55,0)]]
    top = (0,2.74,0)
    for i,a in enumerate(end):
        b=end[(i+1)%len(end)]
        direction=np.cross(np.array(b)-top,np.array(a)-top)
        m.face('tela',[top,a,b],normal=direction)
        m.face('tela',[(0,2.72,0),(a[0],a[1]-.022,a[2]),(b[0],b[1]-.022,b[2])], normal=-direction)
        m.beam('ribete',a,b,.055,.045)
        pipe(m,'acero',(0,2.38,0),(a[0]*.96,2.16,a[2]*.96),.011,5)
    return m


def colliders():
    def box(x,y,z):
        m=Mesh(); m.box('physics',(0,y/2,0),(x,y,z)); return m
    plinth=Mesh()
    # Tapered lamp socket matches reused GLB radii and can be walked onto.
    for r,y0,y1 in [(1.2925,-.15,.25),(1.0615,.246,.46),(.649,.456,.673),(.396,.667,.853),(.33,.845,1.87),(.17,1.86,3.25)]:
        pipe(plinth,'physics',(0,y0,0),(0,y1,0),r,24)
    return {'canadio_farola_col':plinth, 'canadio_arbol_col':box(.39,2.18,.36),
            'canadio_banco_col':box(1.80,.47,.53),'canadio_mesa_col':box(.65,.77,.65),
            'canadio_maceta_col':box(.84,.83,.84)}


def main():
    LOCAL.mkdir(parents=True, exist_ok=True)
    steps_vis, steps_col = steps()
    for n,m in {'canadio_escalinata':steps_vis,'canadio_escalinata_col':steps_col,
                **colliders()}.items():
        glb(LOCAL/(n+'.glb'),m,{},'canadio.py')
    for n,m in {'mesa_terraza_cuadrada':mesa(),'silla_terraza_listones':silla(),'parasol_terraza_marfil':parasol()}.items():
        glb(COMMON/(n+'.glb'),m,{},'canadio.py')


if __name__ == '__main__':
    main()
