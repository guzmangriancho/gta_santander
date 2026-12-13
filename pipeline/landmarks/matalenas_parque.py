"""Native park paths, recessed Mataleñas pond and garden. See docs/MATALENAS_PARQUE.md."""
from itertools import pairwise
from shapely import LineString, Point, Polygon, box, constrained_delaunay_triangles, union_all
from shapely.geometry.polygon import orient
import numpy as np
import struct

from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, center, grid, ground, lines, read
from matalenas_playa import textures
from mortera_iglesia import Mesh, MATS, glb, norm
from parque_vaca import forms, native

CHUNK='c_31_16'; ZONE='sardinero/parque_matalenas'
STORE=f'assets/biblioteca/local/{ZONE}/modelos'; ORIGIN=np.array([1220.,-2420.])
OUTLINE=Polygon([(1161,-2422),(1163,-2417),(1173,-2411),(1186,-2407),(1201,-2405),(1218,-2405),
                 (1232,-2407),(1245,-2409),(1258,-2415),(1271,-2419),(1283,-2420),(1285,-2435),
                 (1276,-2435),(1261,-2431),(1249,-2428),(1232,-2423),(1217,-2425),(1206,-2424),
                 (1191,-2423),(1176,-2427),(1166,-2427)])
# Visible central raised peninsula in PNOA and dated photographs. Rounded end faces west.
ISLET=Polygon([(1248,-2419),(1250,-2421),(1255,-2422),(1262,-2425),(1268,-2428),(1275,-2429),
               (1276,-2426),(1271,-2423),(1263,-2419),(1257,-2417),(1251,-2417)]).buffer(.65,quad_segs=3)
MATS.update(dict(mpk_bed=('9c8f68',.99,0,'mpk_mud'),
                 mpk_wet=('72654b',.96,0,'mat_rock'),mpk_wall=('a89a7b',.94,0,'mat_ashlar'),
                 mpk_cap=('bdb3a0',.94,0,'mat_grit'),mpk_iron=('66695c',.75,.22,None),
                 mpk_leaf=('59653c',.98,0,None),mpk_leaf2=('707c49',.98,0,None),
                 mpk_rose=('a05a69',.96,0,None),
                 mpk_timber=('806748',.95,0,None)))


def geometry():
    road,mark,ped=native(CHUNK)
    guard=union_all((road,mark,ped))
    pond=max(forms(OUTLINE.difference(guard.buffer(.47))),key=lambda p:p.area)
    assert pond.distance(guard)>.44 and pond.area>1940
    return pond,guard


def baseline():
    p=WORLD/CHUNK/'terrain_mesh.bin';f=p.read_bytes();n=101
    assert struct.unpack_from('<4sIII',f)==(b'GTAT',1,n,n)
    pts=np.frombuffer(f,'<f4',n*n*3,16).copy().reshape(n,n,3)
    normals=np.frombuffer(f,'<f4',n*n*3,16+n*n*12).copy().reshape(n,n,3)
    return p,f[:16],pts,normals


def carve(pond,guard):
    p,hdr,pts,normals=baseline(); c=center(CHUNK); old=pts[:,:,1].copy()
    # Only vertices more than one incident-cell diagonal from native paving
    # may move. Use an absolute profile so rerunning generates the same result.
    deep=pond.difference(ISLET.buffer(1.05)); change=0
    for j,i in np.argwhere((pts[:,:,0]>100)&(pts[:,:,0]<239)&(pts[:,:,2]>-129)&(pts[:,:,2]<-88)):
        x,z=pts[j,i,[0,2]]+c; q=Point(x,z)
        if not deep.contains(q) or guard.intersects(box(x-5,z-5,x+5,z+5)):continue
        target=11.62+.015*(1282-x)
        prev=pts[j,i,1]; pts[j,i,1]=min(prev,target)
        change+=abs(prev-pts[j,i,1])>.001
    dz,dx=np.gradient(pts[:,:,1],5.,5.); n=np.stack((-dx,np.ones_like(dx),-dz),axis=-1)
    n/=np.linalg.norm(n,axis=-1,keepdims=True)
    mask=abs(pts[:,:,1]-old)>.001
    ext=mask.copy();ext[1:]|=mask[:-1];ext[:-1]|=mask[1:];ext[:,1:]|=mask[:,:-1];ext[:,:-1]|=mask[:,1:]
    normals[ext]=n[ext]; print('Pond terrain vertices lowered:',change)
    return [(p,hdr+pts.tobytes()+normals.tobytes()),(p.with_name('terrain_heightmap.bin'),pts[:,:,1].tobytes())]


def xyz(p,y):return float(p[0]-ORIGIN[0]),float(y),float(p[1]-ORIGIN[1])

def top(mesh,key,pts):
    n=np.cross(np.asarray(pts[1])-pts[0],np.asarray(pts[2])-pts[0]); mesh.face(key,pts,normal=n*np.sign(n[1]))


def levels(p):
    # The bowl slopes from west to east. Dry state in the 2026 coverage.
    return 11.66+.015*(1282-p[0])


def bed(mesh,pond):
    shape=pond.difference(ISLET.buffer(-.1))
    for x in range(1158,1290,5):
        for z in range(-2440,-2400,5):
            a,b,c,d=(x,z),(x+5,z),(x+5,z+5),(x,z+5)
            for tile in (Polygon([a,b,c]),Polygon([a,c,d])):
                for part in forms(shape.intersection(tile)):
                    for t in constrained_delaunay_triangles(part).geoms:
                        pts=list(t.exterior.coords)[:3]
                        top(mesh,'mpk_bed',[xyz(q,max(levels(q),ground(*q))+.021) for q in pts])


def rim(mesh,col,poly,inward):
    # Rail is on the rim, with no new paving over the ring trail.
    ring=orient(poly).exterior; N=max(1,round(ring.length/1.38))
    pts=[np.asarray(ring.interpolate(i/N,normalized=True).coords[0]) for i in range(N)]
    for i,(a,b) in enumerate(pairwise([*pts,pts[0]])):
        v=norm(b-a); n=np.array([-v[1],v[0]])
        inside=n if inward else -n; rail=inward
        ea,eb=a-inside*.21,b-inside*.21
        ya,yb=ground(*a)+.34,ground(*b)+.34
        lowa,lowb=min(levels(a)-.16,ground(*a)-.18), min(levels(b)-.16,ground(*b)-.18)
        wa,wb=xyz(a,ya),xyz(b,yb)
        mesh.face('mpk_wall',[xyz(a,lowa),xyz(b,lowb),wb,wa],normal=(inside[0],0,inside[1]))
        top(mesh,'mpk_cap',[wa,wb,xyz(eb,yb)])
        # A second triangle keeps the coping closed across the uneven bank.
        top(mesh,'mpk_cap',[wa,xyz(eb,yb),xyz(ea,ya)])
        mesh.face('mpk_wall',[xyz(ea,ground(*ea)-.13),xyz(eb,ground(*eb)-.13),xyz(eb,yb),xyz(ea,ya)],normal=(-inside[0],0,-inside[1]))
        if rail:
            for dy,gauge in ((.25,.033),(.50,.036),(.81,.051)):
                mesh.beam('mpk_iron',xyz(a,ya+dy),xyz(b,yb+dy),gauge)
            if i%2==0:mesh.beam('mpk_iron',xyz(a,ya-.025),xyz(a,ya+.83),.058)
            for nn in (inside,-inside):
                col.face('physics',[xyz(a,ground(*a)-.14),xyz(b,ground(*b)-.14),xyz(b,yb+.83),xyz(a,ya+.83)],normal=(nn[0],0,nn[1]))


def garden(mesh,col,guard):
    # Rose plots alongside the existing formal path grid. Select the recesses
    # between native paving polygons; never cross a path to fill a full grid.
    u=norm((.75,-.66));v=np.array([u[1],-u[0]]);anchor=np.array([1184.,-2251.]);rng=np.random.default_rng(271)
    plots=[]
    for i in np.arange(-29.,30.,2.8):
        for j in np.arange(-15.,17.,4.2):
            q=anchor+u*i+v*j
            if np.linalg.norm(q-anchor)>30 or guard.distance(Point(q))<1.22:continue
            for s in np.arange(-.6,.61,.62):
                p=q+u*s; y=ground(*p)
                at=xyz(p,y+.14)
                mesh.lathe('mpk_leaf',at,.36,.62,[(0,.55),(.32,1),(.69,.88),(1,.14)],7)
                for k in range(3):
                    p1=p+rng.uniform(-.21,.21,2);m='mpk_rose' if (i+j+k)%3<2 else 'mpk_leaf2'
                    mesh.cylinder(m,xyz(p1,y+.48+rng.uniform(0,.18)),.09,.065,5)
            plots.append(q)
    print('Rose plot groups:',len(plots))
    # Simple stone and timber rests at clearings, behind, not on the path.
    for x,z,ang in [(1218,-2400,10),(1240,-2431,-14),(1196,-2231,-35),(1266,-2358,30)]:
        p=np.array([x,z]);r=np.deg2rad(ang); u=np.array([np.cos(r),np.sin(r)]);v=np.array([-u[1],u[0]])
        if guard.distance(Point(p))<1.18:continue
        y=ground(*p)
        for side in [-1,1]:
            at=xyz(p+u*.72,y+.18);mesh.box_outward('mpk_cap',at,(.26,.43,.32));col.box_outward('physics',at,(.26,.43,.32))
        for off in [-.14,0,.14]:
            for mm,kk in [(mesh,'mpk_timber'),(col,'physics')]:mm.beam(kk,xyz(p-u*.92+v*off,y+.42),xyz(p+u*.92+v*off,y+.42),.13,.075)


def install():
    pond,guard=geometry()
    for p,b in carve(pond,guard):p.write_bytes(b)
    grid.cache_clear()
    a,b,c,d=Mesh(),Mesh(),Mesh(),Mesh()
    bed(a,pond);rim(a,b,pond,True);rim(a,b,ISLET,False)
    garden(c,d,guard)
    directory=ROOT/STORE;directory.mkdir(parents=True,exist_ok=True)
    catalog={};items=[];imgs=textures()
    from PIL import Image
    rng=np.random.default_rng(8441);x,z=np.meshgrid(np.arange(512)*np.pi/256,np.arange(512)*np.pi/256)
    v=(np.sin(3*x+2*z+1.3*np.cos(z-x))+np.sin(5*z-2*x))*.5
    v=v*.5 + rng.normal(0,.08,v.shape)
    imgs['mpk_mud']=Image.fromarray(np.uint8(np.clip(np.array([208,205,167])+v[:,:,None]*np.array([29,12,36]),0,255)))
    def mesh(k,m,t):
        glb(directory/f'{k}.glb',m,t,k);catalog[k]=f'{STORE}/{k}.glb'
    for name,v,p in [('matalenas_estanque',a,b),('matalenas_jardin',c,d)]:
        mesh(name,v,imgs);mesh(name+'_col',p,{})
        items.append(dict(id=name,asset_id=name,pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=name+'_col',collision_layer=4))
    # Referenced canopy bands, not a survey of every tree. All trunks clear the
    # roads and paths. Reuse the catalog's established tree and palm models.
    rng=np.random.default_rng(12645); occupied=[]
    bands=[[(1145,-2442),(1170,-2440),(1200,-2438),(1230,-2437),(1261,-2439),(1287,-2445)],
           [(1140,-2403),(1163,-2395),(1187,-2396),(1214,-2393),(1243,-2395),(1278,-2392)],
           [(1114,-2213),(1127,-2238),(1148,-2264),(1144,-2288),(1145,-2319),(1164,-2338),(1175,-2353)],
           [(1134,-2215),(1151,-2236),(1165,-2264),(1164,-2292),(1159,-2322),(1178,-2340),(1190,-2356)],
           [(1128,-2334),(1155,-2369),(1197,-2370),(1236,-2370),(1261,-2362),(1285,-2355)],
           [(1238,-2281),(1261,-2293),(1277,-2311),(1299,-2333),(1300,-2365),(1308,-2384)]]
    for band,xy in enumerate(bands):
        line=LineString(xy); stride=4.8 if band<2 else 7.5
        for i in np.arange(0,line.length,stride):
            pos=np.asarray(line.interpolate(i).coords[0])+rng.uniform(-2.4,2.4,2)
            q=Point(pos)
            if min(guard.distance(q),pond.distance(q))<1.28 or any(q.distance(other)<3.7 for other in occupied):continue
            occupied.append(q);asset=f'alameda_platano_{1+len(occupied)%4}' if band not in (2,3) else 'palmera_piquio'
            items.append(dict(id=f'matalenas_arbol_{len(occupied):02d}',asset_id=asset,pos_xz=pos.round(3).tolist(),snap_to_ground=True,is_building=True,scale=round(rng.uniform(.52,.75) if band==5 else rng.uniform(.65,.99),3),rot_deg=round(rng.uniform(0,360),3),collision_asset_id='alameda_tronco_colision',collision_layer=4))
    for x,z in [(1253,-2420),(1262,-2422),(1270,-2426)]:
        if ISLET.buffer(-.65).covers(Point(x,z)):
            i=len(items);items.append(dict(id=f'matalenas_isleta_arbol_{i}',asset_id=f'alameda_platano_{1+i%4}',pos_xz=[x,z],snap_to_ground=True,is_building=True,scale=.72,rot_deg=i*21%360,collision_asset_id='alameda_tronco_colision',collision_layer=4))
    print('Park placements:',len(items))
    folder=ROOT/'assets/mapa/zonas'/ZONE;folder.mkdir(parents=True,exist_ok=True)
    save(folder/'objetos.json',dict(items=items));save(folder/'zona.json',dict(id=ZONE,nombre='Parque y senda de Mataleñas',activa=True,version=1))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';data=read(p);data['recursos']['modelos'].update(catalog);save(p,data,1)
    p=ROOT/'assets/mapa/indice_zonas.json';data=read(p)
    if ZONE not in data['zonas']:data['zonas'].append(ZONE);save(p,data)


if __name__=='__main__':install()
