"""Former Banco de España: complete exterior envelope in Santander."""
import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon
from mortera_iglesia import Mesh, MATS, glb

ROOT=Path(__file__).resolve().parents[2]
CHUNK=ROOT/'data/processed/world/chunks/c_28_11'
REF='4925701VP3142F'
REMOVED=436
ORIGIN=(-437.2,133.62)
C,S=math.cos(.125),math.sin(.125)
ASSET='assets/biblioteca/local/centro/banco_espana/modelos'
ZONE='centro/banco_espana'
MATS.update({k:(v,.92,0,None) for k,v in {
 'be_wall':'d1cabb','be_trim':'e7dcc8','be_shadow':'a49b8b','be_base':'716e66',
 'be_glass':'50606a','be_iron':'303d40','be_roof':'777b80','be_skylight':'a6bac1'}.items()})

def parcel():
    return next(b for b in json.loads((CHUNK/'buildings_and_pois.json').read_text())['buildings'] if b['ref_catastro']==REF)

def parts(): return parcel()['parts']

def rounded(x,z,r):
    return [(u*(x-r)+r*math.cos(t),v*(z-r)+r*math.sin(t)) for k,(u,v) in enumerate(((1,1),(-1,1),(-1,-1),(1,-1))) for t in np.linspace(k*math.pi/2,(k+1)*math.pi/2,7)]

def build():
    a,c=Mesh(),Mesh(); base=parcel()['base_elevation_m']; wx,wz=12.45,17.55
    def ring(mesh,m,x,z,r,y0,y1,cap=False):
        pts=rounded(x,z,r)
        for (u,v),(w,q) in zip(pts,pts[1:]+pts[:1]):
            mesh.face(m,[(u,y0,v),(w,y0,q),(w,y1,q),(u,y1,v)],normal=(q-v,0,u-w))
        if cap: mesh.polygon(m,Polygon(pts),y1)
    ring(a,'be_base',wx,wz,1.05,base-1.35,base+1.5)
    ring(a,'be_wall',wx,wz,1.05,base+1.5,base+15.29)
    ring(c,'physics',wx,wz,1.05,base-1.35,base+15.15,True)
    for h,d,t in ((.35,.09,.14),(1.43,.13,.28),(5.86,.13,.23),(6.12,.20,.29),(13.5,.13,.23),(14.49,.27,.29),(14.77,.41,.38),(15.08,.31,.23)):
        ring(a,'be_trim',wx+d,wz+d,1.05+d,base+h,base+h+t,True)
    for h in (2.24,2.99,3.74,4.49,5.24): ring(a,'be_shadow',wx+.012,wz+.012,1.062,base+h,base+h+.021)
    def front(u,v,d): return wx+d,base+v,u
    def pane(face,u,v,w,h,arch=False,bars=False,doors=False):
        nx,nz=face[1]; place=face[0]; n=(nx,0,nz); d=.049
        def poly(m,uv,depth): a.face(m,[place(x,y,depth) for x,y in uv],normal=n)
        def rail(m,p,q,v=.057,dep=.125): a.beam(m,place(*p,dep),place(*q,dep),v)
        r=w/2; top=v+h-(r if arch else 0)
        poly('be_glass' if not doors else 'be_iron',[(u-r,v),(u+r,v),(u+r,top),(u-r,top)],d)
        for sign in (-1,1): rail('be_trim',(u+sign*(r+.08),v),(u+sign*(r+.08),top),.16)
        if arch:
            for j in range(12):
                t0,t1=j*math.pi/12,(j+1)*math.pi/12
                def pt(t,rr): return u+rr*math.cos(t),top+rr*math.sin(t)
                poly('be_glass' if not doors else 'be_iron',[(u,top),pt(t0,r),pt(t1,r)],d)
                poly('be_trim',[pt(t0,r),pt(t1,r),pt(t1,r+.18),pt(t0,r+.18)],.096)
                if doors and j%2==0: rail('be_shadow',(u,top-.15),pt(t0,r*.90),.046,.09)
        else:
            rail('be_trim',(u-r-.15,top+.10),(u+r+.15,top+.10),.18)
            rail('be_trim',(u-r-.18,v-.09),(u+r+.18,v-.09),.18)
        if bars:
            for x in np.linspace(u-r*.83,u+r*.83,7): rail('be_iron',(x,v+.12),(x,top-.02),.048,.11)
            for y in np.linspace(v+.24,top-.15,4): rail('be_iron',(u-r*.9,y),(u+r*.9,y),.038,.12)
    east=(front,(1,0)); west=(lambda u,v,d:(-wx-d,base+v,u),(-1,0))
    north=(lambda u,v,d:(u,base+v,-wz-d),(0,-1)); south=(lambda u,v,d:(u,base+v,wz+d),(0,1))
    for u in (-14.3,-9.7,-4.85,0,4.85,9.7,14.3):
        pane(east,u,1.48,2.65 if not u else 1.7,4.35 if not u else 3.75,True,True,not u)
        pane(west,u,1.68,1.68,3.58,True,True)
        for side in (east,west):
            for h in (7.21,10.7): pane(side,u,h,1.5,2.02)
    for u in (-9.2,-4.6,0,4.6,9.2):
        for side in (north,south):
            pane(side,u,1.72,1.68,3.48,True,True)
            for h in (7.21,10.7): pane(side,u,h,1.48,2.03)
    for u in (-7.25,-2.47,2.47,7.25):
        for v in (-.29,.29):
            p=front(u+v,6.46,.14)
            a.lathe('be_trim',p,.27,6.73,[(0,1.18),(.047,1.22),(.06,.83),(.89,.71),(.92,.85),(.96,1.2),(1,1.08)],12)
    a.box_outward('be_trim',front(0,6.30,.26),(.65,.28,15.35))
    for u in (-6.0,-4.9,-3.8,-1.25,0,1.25,3.8,4.9,6.0):
        a.box_outward('be_trim',front(u,6.47,.53),(.24,.62,.15))
    a.beam('be_trim',front(-7.1,6.79,.53),front(7.1,6.79,.53),.15)
    for u in (-6.8,-2.5,2.5,6.8): a.box_outward('be_trim',front(u,5.98,.28),(.55,.50,.57))
    # Simplified pediment and shield. The historic inscription and carved figures are not reproduced literally.
    a.box_outward('be_trim',front(0,15.73,.05),(.48,1.13,15.6))
    a.disc('be_shadow',front(0,16.40,.34),.74,(1,0,0),18)
    a.disc('be_trim',front(0,16.40,.38),.54,(1,0,0),18)
    # Gray roof around a central skylight; no playable interior.
    outer=[(-wx,base+15.25,-wz),(wx,base+15.25,-wz),(wx,base+15.25,wz),(-wx,base+15.25,wz)]
    inner=[(-5.15,base+16.66,-6.3),(5.15,base+16.66,-6.3),(5.15,base+16.66,6.3),(-5.15,base+16.66,6.3)]
    for k,n in enumerate(((0,1,-.17),(.18,1,0),(0,1,.17),(-.18,1,0))):
        j=(k+1)%4; a.face('be_roof',[outer[k],outer[j],inner[j],inner[k]],normal=n)
    a.box_outward('be_skylight',(0,base+16.43,0),(10.3,.30,12.6))
    for k in np.arange(-4,5,2): a.beam('be_trim',(k,base+16.625,-6.3),(k,base+16.625,6.3),.075)
    for m in (a,c):
        for name,rows in m.b.items():
            m.b[name]=[(C*x+S*z,y,-S*x+C*z,C*nx+S*nz,ny,-S*nx+C*nz,u,v) for x,y,z,nx,ny,nz,u,v in rows]
    return a,c
def trim_native():
    outline=union_all([Polygon(p['outer_ring_local']).buffer(0) for p in parts()]).buffer(.022)
    p=CHUNK/'buildings_mesh.bin'; raw=p.read_bytes()
    magic,ver,count=struct.unpack_from('<4sII',raw)
    assert (magic,ver)==(b'GTAB',2)
    off=12; out=bytearray(raw[:12]); removed=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',raw,off); off+=8
        vs=np.frombuffer(raw,'<f4',nv*3,off).reshape(-1,3); attr=raw[off:off+24*nv]; off+=24*nv
        tri=np.frombuffer(raw,'<i4',ni,off).reshape(-1,3); off+=4*ni
        mask=intersects_xy(outline,vs[:,0],vs[:,2])[tri].all(axis=1)
        keep=tri[~mask]; removed+=int(mask.sum()); out+=struct.pack('<II',nv,keep.size)+attr+keep.tobytes()
    assert off==len(raw) and removed in (0,REMOVED),removed
    if removed: p.write_bytes(out)
    print('Native Banco de España triangles removed:',removed)


def verify_road_clearance(meshes):
    src=(CHUNK/'roads_mesh.bin').read_bytes()
    assert struct.unpack_from('<4sII',src)==(b'GTAR',3,4)
    center=np.array(json.loads((CHUNK/'buildings_and_pois.json').read_text())['chunk_center_world_xz'])
    at=12; polys=[]
    for group in range(4):
        n,m=struct.unpack_from('<II',src,at); at+=8
        if group<2:
            v=np.frombuffer(src,'<f4',3*n,at).reshape(n,3)[:,[0,2]]+center
            ids=np.frombuffer(src,'<i4',m,at+40*n).reshape(-1,3)
            for tri in v[ids]:
                q=Polygon(tri)
                if q.area>1e-6: polys.append(q)
        at+=40*n+4*m
    assert at==len(src) and polys
    road=union_all(polys)
    gaps=[]
    for mesh in meshes:
        outlines=[]
        for vertices in mesh.b.values():
            xy=np.asarray(vertices)[:,[0,2]]+np.asarray(ORIGIN)
            for tri in xy.reshape(-1,3,2):
                q=Polygon(tri)
                if q.area>1e-7: outlines.append(q)
        footprint=union_all(outlines)
        gaps.append(footprint.distance(road))
        assert gaps[-1]>.15, ('Banco de España asset overlaps native carriageway',len(gaps),gaps[-1],footprint.intersection(road).area)
    print('Minimum native carriageway clearance (building and building collision):', [round(g,3) for g in gaps])



def register():
    def save(p,d,n=2): p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Antiguo Banco de España',activa=True,version=1))
    save(zone/'objetos.json',{'items':[dict(id='banco_espana_edificio',asset_id='banco_espana_edificio',pos_xz=ORIGIN,snap_to_ground=False,is_building=True,collision_asset_id='banco_espana_colision',collision_layer=4)]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE); save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(p.read_text())
    for k in ('banco_espana_edificio','banco_espana_colision'): d['recursos']['modelos'][k]=f'{ASSET}/{k}.glb'
    save(p,d,1)
    for name,suffix in [('world/WorldChunk.gd',': true'),('assets/AutoFacadeSystem.gd','')]:
        p=ROOT/'game/scripts'/name; s=p.read_text(); needle='\t"4826401VP3142F"'+suffix+','
        assert needle in s
        if REF not in s: p.write_text(s.replace(needle,needle+f'\n\t"{REF}"{suffix},'))

if __name__=='__main__':
    import argparse
    ap=argparse.ArgumentParser(); ap.add_argument('--trim-native',action='store_true'); arg=ap.parse_args()
    a,c=build(); verify_road_clearance((a,c)); out=ROOT/ASSET; out.mkdir(parents=True,exist_ok=True)
    glb(out/'banco_espana_edificio.glb',a,{},'Antiguo Banco de España de Santander')
    glb(out/'banco_espana_colision.glb',c,{},'Colisión del antiguo Banco de España')
    if arg.trim_native: trim_native()
    register()
