"""La Horadada as it is now: two outcrops and a navigation beacon, no arch.

PNOA EPSG:25830 437810,4812650,437870,4812710, 600 px, north up.
Puerto de Santander gives the 5 m support and colours; its published point
is on the rock. The visible footing in the orthophoto fixes the mesh centre.
Rock heights are approximate from photos, not a tidal survey.
"""
from itertools import pairwise
from math import cos, sin, tau

import numpy as np
from PIL import Image
from shapely import Point, Polygon, constrained_delaunay_triangles
from shapely.geometry.polygon import orient

from bolera_mateo import save
from hernan_cortes import ROOT, ground, read
from mortera_iglesia import Mesh, MATS, glb, norm

ORIGIN=np.array([2650.,-238.]); ZONE='magdalena/pena_horadada'; MODEL='pena_horadada'
MATS.update({'ph_'+k:(c,r,me,t) for k,c,r,me,t in [
    ('dark_rock','837a63',.98,0,'ph_grain'),('limestone','c2a985',.99,0,'ph_grain'),
    ('fracture','9b866a',.96,0,'ph_grain'),('concrete','a8a396',.92,0,'ph_grain'),
    ('black','242724',.78,.12,None),('red','c04135',.80,.08,None),('rail','838b82',.60,.15,None),
    ('lens','d0dbc7',.31,.16,None)]})


def outline(points):
    raw=Polygon(np.array([2618.,-270.])+np.asarray(points)/10.)
    assert raw.is_valid
    return orient(raw)


MAIN=outline([(264,416),(268,401),(279,389),(281,372),(275,355),(280,338),(279,323),
    (292,309),(309,302),(320,306),(332,301),(348,309),(351,327),(347,341),(358,355),
    (365,372),(356,386),(348,400),(334,405),(331,420),(312,435),(299,439),(288,451),(279,439)])
NORTH=outline([(352,276),(359,262),(374,257),(382,247),(397,254),(403,268),(400,282),
    (391,293),(379,289),(374,300),(363,293)])
BEACON=np.array([2650.8, -233.6]); PAD=2.11


def at(q,h): return (q[0]-ORIGIN[0],h,q[1]-ORIGIN[1])


def cliff(m,c,p,high,secondary=False):
    C=np.array(p.centroid.coords[0]); P=np.array(list(p.exterior.coords)[:-1]); R=[]
    for j,(y,scale,ripple) in enumerate([(-6.06,.92,.01),(-.59,1.01,.022),(-.03,1,.0),(.36,.92,.065),
                                        (.86,.86,.066),(1.29,.77,.077),(high,.67,.069)] if not secondary else
                                       [(-6.06,.95,.01),(-.55,1.03,.025),(-.03,1.,.0),(.33,.89,.07),
                                        (.68,.76,.066),(0.92,.65,.060),(high,.51,.079)]):
        ring=[]
        for i,A in enumerate(P):
            t=1.0+(ripple if not secondary else .014)*(sin(i*1.83+j*.41)+.37*cos(i*.93-j*.72)); Q=C+(A-C)*scale*t
            h=(y+(.08 if not secondary else .022)*sin(i*2.1+j*.8)) if j else y
            if j==6:
                h += (.08*sin(i*.79)+.022*cos(i*1.99)) if secondary else (.38*sin(i*.79)+.14*cos(i*1.99))
                if not secondary and np.linalg.norm(Q-BEACON) < 1.8:
                    h=min(h,PAD-.15)
            ring.append(at(Q,h))
        R.append(ring)
    for j,(low,up) in enumerate(pairwise(R)):
        for i in range(len(P)):
            k=(i+1)%len(P); edge=np.subtract(low[k],low[i]); n=norm((edge[2],-edge[0]))
            for r in ([low[i], low[k],up[k]],[low[i],up[k],up[i]]):
                uv=[(.39*x+.28*z, .61*y-.10*x+.19*z) for x,y,z in r]
                style='dark_rock' if j<=1 else 'fracture' if (i*9+j*7)%8<2 else 'limestone'
                actual=np.cross(np.subtract(r[1],r[0]),np.subtract(r[2],r[0])); signed=actual if np.dot(actual,(n[0],0.,n[1]))>=0 else -actual
                m.face('ph_'+style,r,uv,normal=signed);c.face('physics',r,normal=signed)
    H={(v[0],v[2]):v[1] for v in R[-1]}; shell=Polygon(list(H)); assert shell.is_valid
    U=Point(*(BEACON-ORIGIN)).buffer(.9) if not secondary else Point(*(C-ORIGIN)).buffer(.37)
    flat=shell.intersection(U); assert flat.area>.26
    cap=[(shell,high,'limestone')] if secondary else [(shell.difference(U),high,'limestone'),(flat,PAD-.07,'limestone')]
    for area,h,mat in cap:
        pieces = (area,) if area.geom_type=='Polygon' else area.geoms
        for piece in pieces:
            for tri in constrained_delaunay_triangles(piece).geoms:
                vs=[(x,H.get((x,z),h),z) for x,z in list(tri.exterior.coords)[:3]]
                uv=[(.4*x,.4*z) for x,_,z in vs];m.face('ph_'+mat,vs,uv,normal=(0,1,0));c.face('physics',vs,normal=(0,1,0))
    # Crest fall-off blocks follow the silhouettes, not the lost arc span.
    for q,s,y in ([(np.array([2649.5,-238.4]),1.20,high-.10),(np.array([2648.3,-237.1]),.73,high-.11)] if not secondary else []):
        p=at(q,y)
        for mesh,k in [(m,'ph_fracture'),(c,'physics')]:
            mesh.lathe(k,p,s,.89,[(0,1.),(.36,.98),(.65,.63),(1,.22)],9)


def beacon(m,c):
    x,z=BEACON-ORIGIN
    for H,rad,h,k,profile,n in [
        (1.79,1.43,.35,'concrete',[(0,1.),(.87,1.),(1,.89)],20),
        (PAD,1.14,1.18,'black',[(0,1.),(1,1.)],24),
        (PAD+1.18,1.14,1.10,'red',[(0,1.),(1,1.)],24),
        (PAD+2.28,1.14,.27,'black',[(0,1.),(1,1.)],24),
        (PAD+2.55,1.14,.67,'black',[(0,1.),(.87,.72),(1,.70)],24),
        (PAD+3.22,.83,.12,'black',[(0,1.),(1,1.)],24),
        (PAD+3.31,.20,.85,'black',[(0,1.),(1,1.)],12),
        (PAD+4.03,.22,.17,'lens',[(0,1.),(1,1.)],14),
        (PAD+4.20,.23,.14,'black',[(0,1.),(1,.79)],13)]:
        m.lathe('ph_'+k,(x,H,z),rad,h,profile,n)
    m.beam('ph_rail',(x,PAD+4.27,z),(x,PAD+4.94,z),.055)
    for h in (4.43,4.79):
        # Isolated-danger topmark: two black spheres, not lantern windows.
        m.lathe('ph_black',(x,PAD+h,z),.155,.31,[(0,.06),(.12,.65),(.28,.88),(.5,1.),(.72,.88),(.88,.65),(1,.06)],12)
    N=10; D=[(x+.85*cos(t*tau/N),z+.85*sin(t*tau/N)) for t in range(N)]
    for a,b in pairwise(D+[D[0]]):
        def end(q,h):return (q[0],PAD+h,q[1])
        m.beam('ph_rail',end(a,3.27),end(a,3.93),.033)
        for h in (3.65,3.93):m.beam('ph_rail',end(a,h),end(b,h),.036)
    for i in range(2):
        zz=z-.20+i*.41;m.beam('ph_rail',(x-1.17,PAD+.24,zz),(x-1.17,PAD+2.41,zz),.033)
    for i in range(8):
        y=PAD+.29+i*.25;m.beam('ph_rail',(x-1.17,y,z-.20),(x-1.17,y,z+.21),.03)
    c.cylinder('physics',(x,1.79,z),1.16,3.6,14)
    c.cylinder('physics',(x,1.76,z),1.43,.38,14)


def rock_texture():
    y,x=np.indices((384,384));Y=y+3*np.sin(x*tau/384)+2*np.sin(x*tau/96)
    rock=223+11*np.cos(Y*tau/48)+5*np.sin(x*tau/64+y*tau/96)-26*(Y%48<3)+np.random.default_rng(1170).normal(0,8,x.shape)
    return {'ph_grain':Image.fromarray(np.uint8(np.clip(rock,0,255))).convert('RGB')}


def install():
    assert MAIN.covers(Point(*BEACON)) and MAIN.distance(NORTH) > 1.6
    assert ground(*BEACON) < -5.9
    vis,col=Mesh(),Mesh(); cliff(vis,col,MAIN,2.04); cliff(vis,col,NORTH,1.18,True);beacon(vis,col)
    tx=rock_texture()
    asset=f'assets/biblioteca/local/{ZONE}/modelos'; out=ROOT/asset; out.mkdir(parents=True,exist_ok=True)
    models={MODEL:vis,MODEL+'_col':col}
    for k,m in models.items(): glb(out/f'{k}.glb',m,tx,k)
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Peña Horadada y baliza',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=MODEL,asset_id=MODEL,pos_xz=ORIGIN.tolist(),snap_to_ground=False,
        collision_asset_id=MODEL+'_col',collision_layer=4)]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';doc=read(p)
    doc['recursos']['modelos'].update({k:f'{asset}/{k}.glb' for k in models});save(p,doc,1)
    p=ROOT/'assets/mapa/indice_zonas.json';doc=read(p)
    if ZONE not in doc['zonas']:doc['zonas'].append(ZONE);save(p,doc)


if __name__=='__main__':install()
