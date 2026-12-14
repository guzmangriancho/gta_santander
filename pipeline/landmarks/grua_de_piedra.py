"""Muelle de Maura's Grúa de Piedra. Native quay surface is not replaced."""
import math
import sys
import numpy as np
from shapely import Polygon, constrained_delaunay_triangles
from bolera_mateo import save
from hernan_cortes import ROOT, read
from mortera_iglesia import Mesh, MATS, glb, norm

sys.path.insert(0, str(ROOT/'pipeline/materiales'))
from canon import STONE, texture

ZONE='centro/grua_de_piedra'
STORE=f'assets/biblioteca/local/{ZONE}/modelos'
ANCHOR=(-153.35, 139.15)  # PNOA pedestal axis, checked against OSM node 2395111618.
Y=4.14  # actual Puerto Chico walkable quay ray hit, not underlying MDT.
AXIS=norm((.71,-.70))
MATS.update({
    'gp_stone': ('b1a89a', .94,0,'gp_stone'), 'gp_metal': ('777e86',.75,.29,None),
    'gp_edge': ('a2a8ac',.69,.31,None), 'gp_roof': ('92979d',.76,.26,None),
    'gp_glass': ('545d68',.33,.25,None), 'gp_deep': ('323941',.72,.38,None),
    'gp_pin': ('5b6269',.64,.36,None), 'gp_wire': ('45484c',.68,.42,None),
    'gp_rust': ('7e6855',.91,.10,None),
})


def turn(mesh):
    for key, rows in mesh.b.items():
        def rot(x,z): return (x*AXIS[0]-z*AXIS[1],x*AXIS[1]+z*AXIS[0])
        mesh.b[key]=[(rot(x,z)[0],y+Y,rot(x,z)[1],rot(nx,nz)[0],ny,rot(nx,nz)[1],u,v)
                     for x,y,z,nx,ny,nz,u,v in rows]


def plan(mesh, mat, points, lo, hi, repeat=3.8):
    poly=Polygon(points)
    for tri in constrained_delaunay_triangles(poly).geoms:
        q=list(tri.exterior.coords)[:3]
        for y,sign in [(lo,-1),(hi,1)]:
            mesh.face(mat,[(x,y,z) for x,z in q],[(x/repeat,z/repeat) for x,z in q],(0,sign,0))
    ring=list(poly.exterior.coords)
    s=0.
    for a,b in zip(ring,ring[1:]):
        dx,dz=np.asarray(b)-a; length=math.hypot(dx,dz)
        n=(dz,0,-dx) if poly.exterior.is_ccw else (-dz,0,dx)
        x,z=a;u,v=b
        mesh.face(mat,[(x,lo,z),(u,lo,v),(u,hi,v),(x,hi,z)],
                  [(s/repeat,lo/repeat),((s+length)/repeat,lo/repeat),((s+length)/repeat,hi/repeat),(s/repeat,hi/repeat)],n)
        s+=length


def disk(radius,count=44):
    return [(radius*math.cos(i*math.tau/count),radius*math.sin(i*math.tau/count)) for i in range(count)]


def make():
    m,c=Mesh(),Mesh()
    pedestal=disk(2.17)
    plan(m,'gp_stone',pedestal,-.14,2.49,4.9)
    plan(c,'physics',pedestal,-.14,2.64)
    for radius,low,high,key in [(2.22,2.42,2.57,'gp_stone'),(1.92,2.53,2.85,'gp_pin'),
                                (1.99,2.78,2.98,'gp_deep'),(1.74,2.97,3.15,'gp_edge'),
                                (1.65,3.14,3.63,'gp_pin')]:
        plan(m,key,disk(radius),low,high)
    for i in range(72):
        a=i*math.tau/72; q=(1.97*math.cos(a),2.88,1.97*math.sin(a))
        m.box_outward('gp_pin',q,(.092,.116,.092))
    # Rounded rear engine house, corrugated side walls and a broad front window.
    body=[(2.06,-1.82),(2.06,1.82),(-2.24,1.82),(-2.62,1.56),(-2.86,1.18),
          (-3.01,.63),(-3.05,0),(-3.01,-.63),(-2.86,-1.18),(-2.62,-1.56),(-2.24,-1.82)]
    plan(m,'gp_metal',body,3.91,6.53)
    plan(m,'gp_roof',[(x*1.023,z*1.04) for x,z in body],6.53,6.65)
    for side in (-1,1):
        z=side*1.824
        for x in np.arange(-2.24,2.06,.12):
            m.box_outward('gp_edge' if round(x*50)%7==0 else 'gp_metal',(x,5.18,z),(.028,2.48,.036))
        for x in (-1.55,.6):
            m.box_outward('gp_deep',(x,5.55,side*1.845),(.53,.6,.035))
            m.box_outward('gp_glass',(x,5.55,side*1.867),(.46,.51,.03))
            m.box_outward('gp_edge',(x,5.55,side*1.885),(.018,.51,.033))
            m.box_outward('gp_edge',(x,5.55,side*1.885),(.46,.019,.033))
        m.beam('gp_pin',(-2.72,1.94,side*.95),(-2.46,4.02,side*.95),.064)
    m.box_outward('gp_deep',(2.07,5.54,0),(.05,1.73,3.05))
    for i in range(8):
        for j in range(4):
            m.box_outward('gp_glass',(2.102,4.929+j*.406,-1.32+i*.377),(.022,.373,.349))
    for i in range(9): m.box_outward('gp_edge',(2.116,5.54,-1.52+i*.378),(.048,1.735,.025))
    for j in range(5): m.box_outward('gp_edge',(2.116,4.727+j*.408,0),(.048,.026,3.06))
    for i in range(6):
        m.box_outward('gp_deep',(-2.66,2.18+i*.25,0),(.75,.20,2.09))
    for i in range(11):
        h=2.+i*.192; x=-2.82+.20*i/10
        m.beam('gp_pin',(x,h,1.38),(x,h,1.79),.035)
    for z in (1.36,1.82): m.beam('gp_edge',(-2.84,1.96,z),(-2.61,4.10,z),.045)
    m.box_outward('gp_metal',(-1.70,6.69,0),(.69,.17,1.25))
    for i in range(8):m.box_outward('gp_deep',(-1.93+i*.065,6.8,0),(.028,.039,1.06))
    # Four tapered chords and lattice braces. +X faces NE along the quay.
    def chord(t,k,s):
        return np.array((1.64+9.31*t+(k*.38)*(1-t),4.75+9.08*t+k*(.76-.58*t),(1.02-.845*t)*s))
    for side in (-1,1):
        for k in (-1,1):m.beam('gp_metal',chord(0,k,side),chord(1,k,side),.165,.206)
        for i in range(8):
            a,b=i/8,(i+1)/8
            m.beam('gp_edge',chord(a,-1,side),chord(b,1,side),.072,.081)
            m.beam('gp_pin',chord(a,-1,side),chord(a,1,side),.073)
        m.beam('gp_pin',(-1.75,6.62,side*.86),chord(.961,1,side),.093)
        for t in (.26,.51,.74):
            lower=chord(t,1,side)
            high=np.array((-1.75,6.62,side*.86))+(chord(.961,1,side)-np.array((-1.75,6.62,side*.86)))*((lower[0]+1.75)/12.4)
            m.beam('gp_edge',lower,high,.055)
    for i in range(9):
        t=i/8
        for k in (-1,1):m.beam('gp_edge',chord(t,k,-1),chord(t,k,1),.084)
        if i<8:m.beam('gp_pin',chord(t,-1,-1),chord(t+.125,-1,1),.061)
    m.box_outward('gp_deep',(10.92,13.79,0),(.34,.36,.47))
    for x in (10.84,10.995):
        for z in (-.14,.14):m.beam('gp_wire',(x,13.82,z),(x,6.09,z),.022)
    for z in (-.19,-.09,.01,.11,.21):
        m.disc('gp_deep',(10.92,6.03,z),.31,(0,0,1),22)
        m.disc('gp_deep',(10.92,6.03,z-.025),.31,(0,0,-1),22)
    m.box_outward('gp_pin',(10.92,5.66,0),(.43,.18,.53))
    hook=[(10.92,5.56,0),(10.92,5.24,0),(10.86,5.10,0),(10.73,5.06,0),(10.58,5.10,0),(10.52,5.24,0),(10.58,5.36,0)]
    for i,(a,b) in enumerate(zip(hook,hook[1:])):
        m.beam('gp_deep',a,b,.145-.012*i,.17-.018*i)
    turn(m);turn(c)
    return m,c


def install():
    m,c=make(); directory=ROOT/STORE; directory.mkdir(parents=True,exist_ok=True)
    img=texture(STONE); extra={}
    for key,shape,tex in [('grua_de_piedra',m,{'gp_stone':img}),('grua_de_piedra_col',c,{})]:
        glb(directory/f'{key}.glb',shape,tex,key); extra[key]=f'{STORE}/{key}.glb'
    path=ROOT/'assets/mapa/zonas'/ZONE;path.mkdir(parents=True,exist_ok=True)
    save(path/'objetos.json',dict(items=[dict(id='grua_de_piedra',asset_id='grua_de_piedra',pos_xz=list(ANCHOR),snap_to_ground=False,is_building=True,collision_asset_id='grua_de_piedra_col',collision_layer=4)]))
    save(path/'zona.json',dict(id=ZONE,nombre='Grúa de Piedra',activa=True,version=1))
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; obj=read(p);obj['recursos']['modelos'].update(extra);save(p,obj,1)
    p=ROOT/'assets/mapa/indice_zonas.json'; obj=read(p)
    if ZONE not in obj['zonas']:obj['zonas'].append(ZONE);save(p,obj)


if __name__=='__main__':install()
