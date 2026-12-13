"""Two relocated monumental lamps on Numancia's original pedestrian islands."""
import json
import math
import struct

import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely import union_all

from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import MATS, Mesh, glb

ZONE = 'centro/numancia'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
CHUNK = 'c_26_11'
POSITIONS = [('norte', -1329.2, 91.5), ('sur', -1318.0, 124.2)]
ROT = -17.0
MODEL = 'numancia_farola_monumental'
COLLIDER = 'numancia_farola_colision'
MATS.update({
    'nu_stone': ('c9bea9', .92, 0, None), 'nu_lime': ('e1d5bf', .9, 0, None),
    'nu_joint': ('a69b85', .95, 0, None), 'nu_iron': ('293831', .72, .28, None),
    'nu_rim': ('536153', .64, .37, None), 'nu_glass': ('e9cb86', .34, .08, None),
    'nu_panes': ('d1c3a5', .44, .05, None),
})


def band(mesh, material, low, high, n=8, cap=True):
    """Closed horizontal section, with square corners cut back on the stonework."""
    def ring(s):
        x, y, z, r = s
        return [(a,y,b) for a,b in [(-x+r,-z),(x-r,-z),(x,-z+r),(x,z-r),
                                     (x-r,z),(-x+r,z),(-x,z-r),(-x,-z+r)]]
    a,b = ring(low),ring(high)
    for j in range(n):
        k=(j+1)%n
        mid=np.asarray(a[j])+np.asarray(a[k]); mid[1]=0
        mesh.face(material,[a[j],a[k],b[k],b[j]],normal=mid)
        if cap:
            mesh.face(material,[(0,high[1],0),b[j],b[k]],normal=(0,1,0))
            mesh.face(material,[(0,low[1],0),a[k],a[j]],normal=(0,-1,0))


def tube(mesh, mat, pts, width, depth=None):
    for a,b in zip(pts,pts[1:]):
        mesh.beam(mat,a,b,width,depth)


def sphere(mesh, mat, c, r, n=16):
    x,y,z=c; profile=[]
    for q in np.linspace(-math.pi/2, math.pi/2, 13):
        profile.append(((math.sin(q)+1)*.5,math.cos(q)))
    mesh.lathe(mat,(x,y-r,z),r,2*r,profile,n)


def make():
    m,c=Mesh(),Mesh()
    sections=[(.89,-.20,.81,.19),(.89,.13,.81,.19),(.82,.17,.74,.20),
              (.82,.32,.74,.20),(.70,.40,.63,.16),(.62,.59,.57,.13),
              (.57,.65,.52,.10),(.55,1.62,.51,.095),(.63,1.68,.59,.12),
              (.67,1.79,.63,.13),(.67,1.91,.63,.13),(.60,2.00,.56,.12)]
    for i,(a,b) in enumerate(zip(sections,sections[1:])):
        band(m,('nu_lime' if i in (1,3,5,7,8,10) else 'nu_stone'),a,b,cap=i==len(sections)-2)
    band(c,'physics',(.88,-.20,.80,.18),(.88,0,.80,.18),cap=False)
    band(c,'physics',(.88,0,.80,.18),(.66,.53,.60,.14),cap=False)
    band(c,'physics',(.66,.53,.60,.14),(.55,.68,.51,.10),cap=False)
    band(c,'physics',(.55,.68,.51,.10),(.55,1.64,.51,.10),cap=False)
    band(c,'physics',(.55,1.64,.51,.10),(.60,1.94,.56,.12))
    for z in (-.52,.52):
        m.box_outward('nu_joint',(0,1.18,z),(.62,.75,.027))
        m.box_outward('nu_stone',(0,1.18,z*1.021),(.54,.68,.022))
    m.lathe('nu_iron',(0,1.99,0),.54,1.06,[(0,1),(.11,1),(.18,.88),(.28,.79),(.34,.80),(.42,.66),(.51,.52),(.74,.45),(.87,.53),(.93,.57),(1,.40)],20)
    m.lathe('nu_iron',(0,2.93,0),.25,4.88,[(0,.98),(.04,.95),(.07,.73),(.24,.68),(.47,.57),(.63,.52),(.81,.49),(.91,.48),(.93,.72),(.97,.70),(1,.55)],18)
    for y,r,h in [(2.13,.44,.075),(2.54,.31,.06),(3.04,.227,.065),(3.39,.199,.047),(4.49,.183,.068),(5.5,.169,.075),(6.94,.155,.059),(7.64,.19,.085)]:
        m.cylinder('nu_rim',(0,y,0),r,h,18)
    for s in (-1,1):
        for t in (-1,1):
            tube(m,'nu_iron',[(s*.61,2.06,t*.40),(s*.55,2.32,t*.37),(s*.34,2.55,t*.20),(s*.17,2.39,t*.12)],.095)
        tube(m,'nu_iron',[(0,4.05,0),(s*.29,4.33,0),(s*.54,4.51,0),(s*.81,4.48,0),(s*.88,4.58,0),(s*.88,4.89,0)],.084)
        tube(m,'nu_rim',[(s*.13,4.31,0),(s*.38,4.61,0),(s*.63,4.73,0),(s*.77,4.66,0),(s*.70,4.55,0),(s*.52,4.57,0)],.047)
        x=s*.88
        m.lathe('nu_iron',(x,4.83,0),.20,.21,[(0,0),(.17,.36),(.62,.65),(1,1)],8)
        m.lathe('nu_panes',(x,5.00,0),.21,.44,[(0,.63),(.08,.69),(.93,1),(1,.99)],8)
        for a in np.linspace(0,2*math.pi,8,endpoint=False):
            u,v=math.cos(a),math.sin(a)
            m.beam('nu_iron',(x+u*.136,5,v*.136),(x+u*.211,5.45,v*.211),.027)
        m.lathe('nu_iron',(x,5.44,0),.24,.24,[(0,1),(.16,1),(.28,.80),(.73,.29),(1,0)],8)
    # Oval crown, suspended globe and finials. Dark casting, not a clock face.
    for side in (-1,1):
        pts=[(side*.58*math.sin(a),8.13-.82*math.cos(a),0) for a in np.linspace(0,math.pi,22)]
        tube(m,'nu_iron',pts,.065)
        tube(m,'nu_rim',[(side*.08,8.87,0),(side*.22,9.04,0),(side*.20,9.24,0),(side*.11,9.33,0),(side*.11,9.59,0)],.046)
        tube(m,'nu_iron',[(0,7.33,0),(side*.29,7.45,0),(side*.49,7.67,0),(side*.60,7.86,0),(side*.64,7.77,0)],.046)
    m.lathe('nu_iron',(0,8.36,0),.17,.62,[(0,1),(.17,.97),(.38,.54),(.85,.44),(1,.58)],16)
    sphere(m,'nu_glass',(0,8.13,0),.241)
    m.lathe('nu_iron',(0,8.94,0),.096,.73,[(0,1),(.23,.95),(.60,.44),(.76,.59),(1,0)],10)
    return m,c


def raw_triangles():
    """Raw visual carriageway/markings and native pedestrian mesh, in world coordinates."""
    p= WORLD/CHUNK
    a=center(CHUNK); offset=np.array([a[0],0,a[1]])
    r=(p/'roads_mesh.bin').read_bytes()
    assert struct.unpack_from('<4sII',r)==(b'GTAR',3,4)
    at=12
    for g in range(4):
        n,m=struct.unpack_from('<II',r,at); at+=8
        v=np.frombuffer(r,'<f4',3*n,at).reshape(-1,3)+offset
        ix=np.frombuffer(r,'<i4',m,at+40*n).reshape(-1,3)
        yield g,v[ix]
        at+=40*n+4*m
    assert at==len(r)
    r=(p/'pedestrian_mesh.bin').read_bytes()
    magic,version,_,n,m=struct.unpack_from('<4sIIII',r)
    assert (magic,version)==(b'GTAP',2) and len(r)==20+n*40+m*4
    v=np.frombuffer(r,'<f4',3*n,20).reshape(-1,3)+offset
    ix=np.frombuffer(r,'<i4',m,20+40*n).reshape(-1,3)
    yield 4,v[ix]


def project(mesh, x, z):
    a=math.radians(ROT); co,si=math.cos(a),math.sin(a)
    verts=np.array([v for vs in mesh.b.values() for v in vs])
    points=np.c_[x+co*verts[:,0]+si*verts[:,2],z-si*verts[:,0]+co*verts[:,2]]
    return union_all([p for t in points.reshape(-1,3,2) if (p:=Polygon(t)).area>1e-8])


def verify(mesh, collider):
    near=box(-1342,79,-1306,137)
    all_tri=[]
    for g,tri in raw_triangles():
        for t in tri:
            if ((t[:,0]>-1345)&(t[:,0]<-1303)&(t[:,2]>76)&(t[:,2]<140)).any():
                p=Polygon(t[:,[0,2]])
                if p.area>1e-8 and near.intersects(p): all_tri.append((g,p,t))
    for name,x,z in POSITIONS:
        y=ground(x,z); coords=Point(x,z)
        roads=union_all([p for g,p,t in all_tri if g in (0,1) and t[:,1].max()>=y-1.1])
        stripes=union_all([p for g,p,t in all_tri if g==3 and t[:,1].max()>=y-1.1])
        floors=[]
        for g,p,t in all_tri:
            if g!=4 or not p.covers(coords): continue
            weights=np.linalg.solve(np.vstack((t[:,0],t[:,2],np.ones(3))),[x,z,1])
            floors.append(float(t[:,1] @ weights))
        assert floors and abs(max(floors)-y)<.30,(name,y,floors)
        y=max(floors)
        for shape in (mesh,collider):
            p=project(shape,x,z); a,b=p.distance(roads),p.distance(stripes)
            assert a>2.5 and b>3.5,(name,a,b)
            print(f'{name}: piso original {y:.3f} m, distancia GTAR {a:.3f}, marcas {b:.3f}')
        yield name,x,z,y


def save(p, d, n=2):
    p.write_text(json.dumps(d, ensure_ascii=False, indent=n)+'\n')


def generate():
    m,c=make(); placements=list(verify(m,c)); out=ROOT/ASSETS; out.mkdir(parents=True,exist_ok=True)
    glb(out/f'{MODEL}.glb',m,{},'Numancia, farola histórica')
    glb(out/f'{COLLIDER}.glb',c,{},'Numancia, pedestal sólido')
    p=ROOT/'assets/mapa/zonas'/ZONE; p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='Calle Burgos y Plaza de Numancia',activa=True,version=1))
    save(p/'objetos.json',dict(items=[dict(id=f'numancia_farola_{name}',asset_id=MODEL,pos_xz=[x,z],
                    snap_to_ground=False,y_offset=round(y,5),rot_deg=ROT,is_building=False,
                    collision_asset_id=COLLIDER,collision_layer=4) for name,x,z,y in placements]))
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(p.read_text())
    for k in (MODEL,COLLIDER):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
    save(p,d,1)


if __name__=='__main__':
    generate()
