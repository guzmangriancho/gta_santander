"""Public gardens and the Luis Martínez stop opposite Reina Victoria 127."""
import math
import struct
import numpy as np
from shapely.geometry import LineString, Point, Polygon
from shapely import union_all
from shapely.affinity import translate
from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import native, ell, surface

ORIGIN=np.array([1863.,-987.]); CH='c_33_13'; ZONE='sardinero/mirador_reina_victoria'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
MATS.update({f'rv_{k}':(v,rough,metal,None) for k,v,rough,metal in (
 ('white','e9e6dd',.86,0.),('teal','204d4c',.70,.1),('top','c0c4c8',.63,.0),
 ('trim','50817e',.68,.1),('sign','e5e4d7',.86,0.),('brick','926050',.94,0.),
 ('pad','a39b8e',.92,0.),('leaf','516e36',.98,0.),('leaf2','698b3d',.98,0.),('seat','344945',.78,.08))})

def p(x,z):return np.array([x,z])-ORIGIN

def xyz(q,y):return (float(q[0]),float(y),float(q[1]))

def pedestrian_faces():
    raw=(WORLD/CH/'pedestrian_mesh.bin').read_bytes(); _,_,_,n,k=struct.unpack_from('<4sIIII',raw)
    v=np.frombuffer(raw,'<f4',3*n,20).reshape(-1,3).astype(float);v[:,[0,2]]+=center(CH)-ORIGIN
    ix=np.frombuffer(raw,'<i4',k,20+40*n).reshape(-1,3)
    for t in v[ix]:
        if abs(t[:,0].mean())>65 or abs(t[:,2].mean())>55:continue
        q=Polygon(t[:,[0,2]])
        if q.area>1.e-6:yield q,np.linalg.solve(np.column_stack((t[:,[0,2]],np.ones(3))),t[:,1])

FACES=list(pedestrian_faces())
ROAD=translate(union_all(native(CH)[:2]),xoff=-ORIGIN[0],yoff=-ORIGIN[1])

def grade(q):return max([ground(*(q+ORIGIN))]+[float(y@[*q,1]) for f,y in FACES if f.covers(Point(q))])

def two_sides(m,k,points):m.face(k,points);m.face(k,points[::-1])

def shelter(m,c):
    q=p(1836.4,-986.4);t=np.array([.945,.327]);n=np.array([t[1],-t[0]])
    a=lambda u,v:q+t*u+n*v
    assert ROAD.distance(LineString([a(-2.65,0.),a(2.65,0.)]))>1.2
    y=grade(q)+.035
    pad=Polygon([a(u,v) for u,v in ((-2.88,-.90),(2.88,-.90),(2.88,.84),(-2.88,.84))])
    assert pad.distance(ROAD)>.40
    patches=[]
    for face,plane in FACES:
        patch=pad.intersection(face)
        if patch.area>1e-7:
            surface(m,None,patch,lambda v:float(plane@[*v,1])+.026,'rv_pad',.29)
            patches.append(patch)
    surface(m,None,pad.difference(union_all(patches)),lambda v:ground(*(v+ORIGIN))+.037,'rv_pad',.23)
    for u,v in ((-2.48,.42),(.05,.42),(2.48,.42)):
        at=a(u,v)
        for mesh,mat in ((m,'rv_teal'),(c,'physics')):mesh.beam(mat,xyz(at,grade(at)-.05),xyz(at,y+2.31),.093)
    for v in [-.78,.78]:m.beam('rv_teal',xyz(a(-2.65,v),y+2.30),xyz(a(2.65,v),y+2.30),.095)
    for j in range(10):
        v1,v2=-.8+j*.16,-.8+(j+1)*.16
        h=lambda v:y+2.32+.305*(1-(v/.8)**2)
        two_sides(m,'rv_top',[xyz(a(-2.65,v1),h(v1)),xyz(a(2.65,v1),h(v1)),xyz(a(2.65,v2),h(v2)),xyz(a(-2.65,v2),h(v2))])
        for u in (-2.64,-.84,.84,2.64):m.beam('rv_trim',xyz(a(u,v1),h(v1)+.01),xyz(a(u,v2),h(v2)+.01),.04)
    for u in (.82,-2.35):
        two_sides(m,'rv_teal',[xyz(a(u,-.77),y+2.04),xyz(a(u+1.35,-.77),y+2.04),xyz(a(u+1.35,-.77),y+2.32),xyz(a(u,-.77),y+2.32)])
    glyphs={'A':(2,5,7,5,5),'E':(7,4,6,4,7),'I':(7,2,2,2,7),'L':(4,4,4,4,7),'M':(5,7,7,5,5),'N':(5,7,7,7,5),'R':(6,5,6,5,5),'S':(7,4,7,1,7),'T':(7,2,2,2,2),'U':(5,5,5,5,7),'Z':(7,1,2,4,7),' ':(0,0,0,0,0)}
    for i,ch in enumerate('LUIS MARTINEZ'):
        for row,bits in enumerate(glyphs[ch]):
            for j in range(3):
                if bits&(4>>j):
                    u=1.10+(i*4+j)*.021;v=-.787;h=y+2.22-row*.024
                    two_sides(m,'rv_white',[xyz(a(u,v),h),xyz(a(u+.017,v),h),xyz(a(u+.017,v),h-.020),xyz(a(u,v),h-.020)])
    for u in (-2.44,-.5):
        aa,bb=a(u,.43),a(u+.63,.43)
        two_sides(m,'rv_teal',[xyz(aa,y+.68),xyz(bb,y+.68),xyz(bb,y+1.94),xyz(aa,y+1.94)])
        aa,bb=a(u+.05,.41),a(u+.58,.41)
        two_sides(m,'rv_sign',[xyz(aa,y+.79),xyz(bb,y+.79),xyz(bb,y+1.87),xyz(aa,y+1.87)])
    bench(m,c,a(.69,.12),t,.93)


def bench(m,c,q,t,length=1.65):
    n=np.array([t[1],-t[0]]);y=grade(q);a,b=q-t*length/2,q+t*length/2
    for i in range(4):m.beam('rv_seat',xyz(a+n*(i-.75)*.105,y+.45),xyz(b+n*(i-.75)*.105,y+.45),.045,.087)
    for k in range(3):m.beam('rv_teal',xyz(a+n*.20,y+.63+k*.095),xyz(b+n*.20,y+.63+k*.095),.049,.083)
    for off in [-.36,.36]:
        v=q+t*off*length
        for mesh,mat in ((m,'rv_teal'),(c,'physics')):mesh.beam(mat,xyz(v,grade(v)-.05),xyz(v,y+.49),.077)
        m.beam('rv_teal',xyz(v+n*.20,y+.35),xyz(v+n*.20,y+.85),.051)
    c.beam('physics',xyz(a,y+.43),xyz(b,y+.43),.09,.42)


def pergola(m,c):
    # The pale pergola is behind the shelter, along the walking terrace, not over the road.
    a,b=p(1838.2,-992.45),p(1850.1,-996.4);t=(b-a)/np.linalg.norm(b-a);n=np.array([t[1],-t[0]])
    assert ROAD.distance(LineString([a,b]))>5
    bases=[a+(b-a)*f for f in np.linspace(0,1,5)];y=max(grade(q) for q in bases)+2.56
    for q in bases:
        for f in [-.92,.92]:
            v=q+n*f
            for mesh,k in ((m,'rv_white'),(c,'physics')):mesh.beam(k,xyz(v,grade(v)-.13),xyz(v,y),.24)
        m.beam('rv_white',xyz(q-n*1.31,y+.03),xyz(q+n*1.31,y+.03),.17)
    for f in (-.92,.92):m.beam('rv_white',xyz(a+n*f,y),xyz(b+n*f,y),.22)
    for q in np.linspace(a,b,14):m.beam('rv_white',xyz(q-n*1.27,y+.16),xyz(q+n*1.27,y+.16),.105,.13)


def hedge(m,c,a,b):
    t=(b-a)/np.linalg.norm(b-a);n=np.array([t[1],-t[0]])
    assert ROAD.distance(LineString([a,b]))>.85
    for i,q in enumerate(np.linspace(a,b,math.ceil(np.linalg.norm(b-a)/.34)+1)):
        y=grade(q);ell(m,'rv_leaf' if i%3 else 'rv_leaf2',xyz(q,y+.40),(.36,.47,.35),n=8,k=5)
    for mesh,k in ((m,'rv_brick'),(c,'physics')):
        # Short low planter curb follows the existing slope.
        for u,v in zip(np.linspace(a,b,14)[:-1],np.linspace(a,b,14)[1:]):mesh.beam(k,xyz(u,grade(u)+.10),xyz(v,grade(v)+.10),.21,.52)
    for u,v in zip(np.linspace(a,b,14)[:-1],np.linspace(a,b,14)[1:]):c.beam('physics',xyz(u,grade(u)+.32),xyz(v,grade(v)+.32),.57,.50)


def main():
    m,c=Mesh(),Mesh();shelter(m,c);pergola(m,c)
    for x,z,dx,dz in [(1839.9,-991.9,.95,-.30),(1858.2,-986.6,.91,.41),(1861.6,-984.5,.91,.41),(1865.,-982.8,.92,.39),(1868.9,-981.8,.87,.49),(1884.1,-972.7,.65,.76),(1885.5,-970.2,.65,.76)]:
        bench(m,c,p(x,z),np.array([dx,dz]))
    hedge(m,c,p(1849.2,-990.15),p(1854.2,-988.45));hedge(m,c,p(1861.05,-984.4),p(1865.0,-982.65))
    name='mirador_reina_victoria';d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True)
    glb(d/(name+'.glb'),m,{},name);glb(d/(name+'_col.glb'),c,{},name+'_col')
    d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
    save(d/'zona.json',dict(id=ZONE,nombre='Jardines y parada Luis Martínez frente a Reina Victoria 127',activa=True,version=1))
    save(d/'objetos.json',dict(items=[dict(id=name,asset_id=name,pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=False,collision_asset_id=name+'_col',collision_layer=2)]))
    q=ROOT/'assets/biblioteca/catalogo/indice.json';J=read(q)
    for k in (name,name+'_col'):J['recursos']['modelos'][k]=f'{ASSET}/{k}.glb'
    save(q,J,1)
    q=ROOT/'assets/mapa/indice_zonas.json';J=read(q)
    if ZONE not in J['zonas']:J['zonas'].append(ZONE);save(q,J)

if __name__=='__main__':main()
