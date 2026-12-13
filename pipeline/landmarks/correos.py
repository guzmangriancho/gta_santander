"""Palacio de Correos (Delegación de Correos) y plaza de Alfonso XIII, Santander."""
import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon
from hernan_cortes import ground
from mortera_iglesia import Mesh, MATS, glb

ROOT=Path(__file__).resolve().parents[2]
CHUNK=ROOT/'data/processed/world/chunks/c_28_11'
REF='4826401VP3142F'
REMOVED=330
ORIGIN=(-460.75,82.65)
C,S=0.99760,0.06924  # local +x faces the plaza, +z points south
ASSET='assets/biblioteca/local/centro/correos/modelos'
ZONE='centro/correos'
MATS.update({
 'co_stone':('d9d4c6',.95,0,None), 'co_trim':('f2eee0',.93,0,None),
 'co_plinth':('57534c',.94,0,None), 'co_tile':('a3623f',.90,0,None),
 'co_alero':('38312a',.92,0,None), 'co_band':('c78f3a',.88,0,None),
 'co_glass':('39454e',.5,.08,None), 'co_door':('2f4438',.85,.05,None),
 'co_iron':('2e3838',.7,.2,None), 'co_globe':('f7f3e2',.35,0,None),
 'co_bronze':('55705f',.8,.15,None), 'co_clock':('f4f1e4',.7,0,None),
 'co_patio':('9fb4b8',.3,.1,None),
})


def parts(ref=REF):
    return next(b for b in json.loads((CHUNK/'buildings_and_pois.json').read_text())['buildings'] if b['ref_catastro']==ref)['parts']


def world(x,z): return ORIGIN[0]+C*x+S*z, ORIGIN[1]-S*x+C*z


def base():
    return ground(*world(17.4,0))+.06


def build():
    a,c=Mesh(),Mesh()
    B=base()
    def block(m,x0,x1,y0,y1,z0,z1,physical=False):
        p=((x0+x1)/2,(y0+y1)/2,(z0+z1)/2); s=(x1-x0,y1-y0,z1-z0)
        a.box_outward(m,p,s)
        if physical: c.box_outward('physics',p,s)
    def win(x,z,y,w,h,axis):
        if axis=='x':
            n=(1 if x>0 else -1,0,0)
            f=[(x,y,z-w/2),(x,y,z+w/2),(x,y+h,z+w/2),(x,y+h,z-w/2)]
            t=[(x,y-.15,z-w/2-.16),(x,y-.15,z+w/2+.16),(x,y+h+.15,z+w/2+.16),(x,y+h+.15,z-w/2-.16)]
        else:
            n=(0,0,1 if z>0 else -1)
            f=[(x-w/2,y,z),(x+w/2,y,z),(x+w/2,y+h,z),(x-w/2,y+h,z)]
            t=[(x-w/2-.16,y-.15,z),(x+w/2+.16,y-.15,z),(x+w/2+.16,y+h+.15,z),(x-w/2-.16,y+h+.15,z)]
        def forward(points,d): return [(u+d*n[0],v,w+d*n[2]) for u,v,w in points]
        a.face('co_trim',forward(t,.11),None,n)
        a.face('co_glass',forward(f,.14),None,n)
        u,v,w=f[0]; j,k,l=f[1]
        a.beam('co_alero',(0.5*(u+j)+.155*n[0],v,.5*(w+l)+.155*n[2]),(.5*(u+j)+.155*n[0],v+h,.5*(w+l)+.155*n[2]),.055)
    # Main body: plinth and four floor bands.
    block('co_plinth',-16.9,17.4,B-1.1,B+1.35,-15.4,15.4,True)
    block('co_stone',-16.7,17.2,B+1.35,B+14.25,-15.2,15.2,True)
    # Ochre tiled band wrapped around the whole body.
    a.box('co_band',(17.23,B+10.82,0),(.14,3.04,24.6))
    a.box('co_band',(-16.73,B+10.82,0),(.14,3.04,30.4))
    for sg in (-1,1): a.box('co_band',(0,B+10.82,sg*15.23),(33.4,3.04,.14))
    # East arcade: central portal and one arch per side, all closed.
    ex=17.28
    for cz,w,h in ((0,4.4,4.7),(-8.6,3.5,4.2),(8.6,3.5,4.2)):
        floor=B+1.35; spring=floor+h*.62; r=w/2
        a.face('co_glass',[(ex,floor,cz-r),(ex,floor,cz+r),(ex,spring,cz+r),(ex,spring,cz-r)],None,(1,0,0))
        for sg in (-1,1): a.box_outward('co_trim',(ex,(floor+spring)/2,cz+sg*(r+.12)),(.24,spring-floor,.24))
        for i in range(12):
            t,u=math.pi*i/12,math.pi*(i+1)/12
            def arc(theta,radius,x): return (x,spring+radius*math.sin(theta),cz+radius*math.cos(theta))
            a.face('co_glass',[(ex,spring,cz),arc(t,r,ex),arc(u,r,ex)],None,(1,0,0))
            a.face('co_trim',[arc(t,r,ex+.04),arc(u,r,ex+.04),arc(u,r+.22,ex+.04),arc(t,r+.22,ex+.04)],None,(1,0,0))
    a.box_outward('co_door',(ex+.07,B+2.65,0),(.11,2.6,2.0))
    # Glass marquee over the portal.
    a.box('co_iron',(ex+1.05,B+4.95,0),(2.4,.09,4.6))
    a.box('co_patio',(ex+1.05,B+5.04,0),(2.3,.05,4.5))
    for sg in (-1,1): a.beam('co_iron',(ex+.1,B+4.55,sg*2.1),(ex+2.1,B+4.93,sg*2.1),.05)
    # Low, graduated stone steps integral to the portal, within the footway.
    for i in range(5):
        block('co_trim',17.4,19.15-i*.30,B+.18+i*.225,B+.405+i*.225,-2.6,2.6,True)
    # Piano nobile and ground-floor windows.
    for z in (-12.4,-8.6,-4.3,4.3,8.6,12.4): win(17.24,z,B+6.35,2.5,2.5,'x')
    for z in (-13.4,-11.0,11.0,13.4): win(17.24,z,B+2.6,1.5,2.2,'x')
    for sg in (-1,1):
        for x in (-13.5,-9.5,-5.5,-1.5,2.5,6.5,10.5,14.0): win(x,sg*15.24,B+6.35,2.4,2.5,'z')
        for x in (-13.5,-9.5,-5.5,-1.5,2.5,6.5,10.5,14.0): win(x,sg*15.24,B+2.6,2.0,2.2,'z')
    for z in (-12.4,-8.6,-4.3,0,4.3,8.6,12.4): win(-16.74,z,B+6.35,2.3,2.5,'x')
    for z in (-12.4,-8.6,-4.3,0,4.3,8.6,12.4): win(-16.74,z,B+2.6,1.9,2.2,'x')
    # Paired narrow windows on the tiled band.
    for z in (-11.0,-7.6,-4.2,4.2,7.6,11.0):
        for dz in (-.62,.62): win(17.26,z+dz,B+9.75,.95,2.0,'x')
    for sg in (-1,1):
        for x in (-12.5,-8.5,-4.5,-.5,3.5,7.5,11.5):
            for dx in (-.6,.6): win(x+dx,sg*15.26,B+9.75,.9,2.0,'z')
    # Clock with ornate surround at the band center.
    a.box('co_trim',(17.34,B+11.0,0),(.55,3.4,3.0))
    a.disc('co_clock',(17.66,B+11.15,0),1.02,(1,0,0),28)
    a.disc('co_iron',(17.68,B+11.15,0),.9,(1,0,0),28)
    a.disc('co_clock',(17.70,B+11.15,0),.8,(1,0,0),28)
    a.beam('co_iron',(17.74,B+11.15,0),(17.74,B+11.62,0),.04)
    a.beam('co_iron',(17.74,B+11.15,0),(17.74,B+11.05,.4),.04)
    # Attic square windows.
    for z in (-12.4,-8.6,-4.3,0,4.3,8.6,12.4): win(17.24,z,B+12.9,1.15,1.05,'x')
    for sg in (-1,1):
        for x in (-12,-8,-4,0,4,8,12): win(x,sg*15.24,B+12.9,1.15,1.05,'z')
    # Wide dark alero on brackets.
    block('co_alero',-16.95,18.9,B+14.25,B+14.9,-15.4,16.9)
    for z in np.arange(-15.18,16,2.0):
        a.beam('co_alero',(16.9,B+14.25,z),(18.6,B+14.55,z),.16,.3)
        a.beam('co_alero',(-16.4,B+14.25,z),(-16.88,B+14.55,z),.16,.3)
    for x in np.arange(-16.6,17,2.0):
        for sg in (-1,1): a.beam('co_alero',(x,B+14.25,sg*14.9),(x,B+14.55,(16.6 if sg>0 else -15.35)),.16,.3)
    # Four terracotta wings around the inset skylight.
    y0,y1=B+14.9,B+17.8
    outer=[(-16.93,y0,-15.39),(18.5,y0,-15.39),(18.5,y0,16.5),(-16.93,y0,16.5)]
    inner=[(-6.5,y1,-5.7),(5.5,y1,-5.7),(5.5,y1,5.7),(-6.5,y1,5.7)]
    for i,n in enumerate(((0,.92,-.38),(.38,.92,0),(0,.92,.38),(-.38,.92,0))):
        j=(i+1)%4
        a.face('co_tile',[outer[i],outer[j],inner[j],inner[i]],None,n)
        a.beam('co_tile',outer[i],inner[i],.17)
        a.beam('co_trim',inner[i],inner[j],.22)
    a.box_outward('co_patio',(-.5,y1-.18,0),(12.0,.22,11.4))
    for x in np.linspace(-5.5,4.5,6):
        a.beam('co_trim',(x,y1+.005,-5.7),(x,y1+.005,5.7),.06)
    # Octagonal towers flanking the east facade.
    def tower(z,r,body_h,spire_h,pinnacles,vane):
        a.cylinder('co_stone',(15.9,B,z),r,body_h,8)
        c.cylinder('physics',(15.9,B,z),r,body_h,8)
        a.cylinder('co_trim',(15.9,B+body_h-.55,z),r+.14,.65,8)
        a.cylinder('co_alero',(15.9,B+body_h-.08,z),r+.44,.30,8)
        top=B+body_h+spire_h
        for k in range(8):
            a0=math.pi/8+k*math.pi/4; a1=a0+math.pi/4
            a.face('co_tile',[(15.9+(r+.45)*math.cos(a0),B+body_h,z+(r+.45)*math.sin(a0)),(15.9+(r+.45)*math.cos(a1),B+body_h,z+(r+.45)*math.sin(a1)),(15.9,top,z)],None,(math.cos((a0+a1)/2),.6,math.sin((a0+a1)/2)))
        for lvl in (B+6.3,B+10.6):
            wx=15.9+r+.03
            a.face('co_glass',[(wx,lvl,z-.55),(wx,lvl,z+.55),(wx,lvl+1.7,z+.55),(wx,lvl+1.7,z-.55)],None,(1,0,0))
            for sg in (-1,1):
                wz=z+sg*(r+.03)
                a.face('co_glass',[(15.9-.55,lvl,wz),(15.9+.55,lvl,wz),(15.9+.55,lvl+1.7,wz),(15.9-.55,lvl+1.7,wz)],None,(0,0,sg))
        a.disc('co_glass',(15.9+r+.03,B+body_h-1.9,z),.45,(1,0,0),16)
        if pinnacles:
            for k in range(4):
                ang=math.pi/4+k*math.pi/2
                px=15.9+(r-.4)*math.cos(ang); pz=z+(r-.4)*math.sin(ang)
                a.lathe('co_tile',(px,B+body_h,pz),.16,1.15,[(0,1),(.55,1),(.7,.35),(1,.05)],8)
        if vane:
            a.beam('co_iron',(15.9,top-.1,z),(15.9,top+1.7,z),.035)
            a.beam('co_iron',(15.9-.5,top+1.25,z),(15.9+.5,top+1.25,z),.03)
    tower(-12.6,3.25,19.1,1.45,True,True)
    tower(12.6,3.15,16.9,1.45,False,False)
    # Rotate the local frame into the world frame.
    for mesh in (a,c):
        for buf in mesh.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(buf):
                buf[i]=(C*x+S*z,y,-S*x+C*z,C*nx+S*nz,ny,-S*nx+C*nz,u,v)
    return a,c


def plaza():
    """Bust by the portal and the ornate farolas of the esplanade."""
    a,c=Mesh(),Mesh()
    def place(u,v):
        x,z=world(u,v); return x,ground(x,z),z
    # Bust on a stone pedestal facing the portal.
    x,y,z=place(23.5,0)
    a.box('co_trim',(x,y+.8,z),(1.0,1.6,1.0)); c.box('physics',(x,y+.8,z),(1.0,1.6,1.0))
    a.box('co_trim',(x,y+1.68,z),(1.14,.16,1.14))
    a.lathe('co_bronze',(x,y+1.76,z),.34,.62,[(0,1),(.55,.9),(.8,.55),(1,.34)],10)
    a.lathe('co_bronze',(x,y+2.36,z),.21,.34,[(0,.8),(.35,1),(.8,.9),(1,.3)],10)
    # Farolas: black post, triple white globes, on the esplanade.
    for u,v in ((24.5,-11.5),(24.5,11.5),(33.5,-11.5),(33.5,11.5),(33.5,0),(43.5,0)):
        x,y,z=place(u,v)
        a.cylinder('co_plinth',(x,y,z),.42,.5,10); c.cylinder('physics',(x,y,z),.42,4.6,8)
        a.lathe('co_iron',(x,y+.5,z),.10,3.3,[(0,1.4),(.06,1.3),(.12,1),(.8,.6),(.97,.5),(1,.42)],10)
        a.lathe('co_globe',(x,y+3.8,z),.30,.62,[(0,.28),(.18,.86),(.5,1),(.82,.86),(1,.28)],12)
        for sg in (-1,1):
            a.beam('co_iron',(x,y+3.15,z),(x+C*sg*.85,y+3.45,z-S*sg*.85),.045)
            a.lathe('co_globe',(x+C*sg*1.0,y+3.4,z-S*sg*1.0),.24,.5,[(0,.28),(.18,.86),(.5,1),(.82,.86),(1,.28)],12)
    for mesh in (a,c):
        for buf in mesh.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(buf):
                buf[i]=(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,v)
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
    print('Native Correos triangles removed:',removed)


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
        assert gaps[-1]>.15, ('Correos asset overlaps native carriageway',len(gaps),gaps[-1],footprint.intersection(road).area)
    print('Minimum native carriageway clearance (building, building collision, furniture, furniture collision):', [round(g,3) for g in gaps])


def register():
    def save(p,d,n=2): p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',{'id':ZONE,'nombre':'Palacio de Correos y plaza de Alfonso XIII','activa':True,'version':1})
    save(zone/'objetos.json',{'items':[
        dict(id='correos_edificio',asset_id='correos_edificio',pos_xz=ORIGIN,snap_to_ground=False,is_building=True,collision_asset_id='correos_edificio_colision',collision_layer=4),
        dict(id='correos_plaza',asset_id='correos_plaza',pos_xz=ORIGIN,snap_to_ground=False,collision_asset_id='correos_plaza_colision',collision_layer=4),
    ]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE); save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(p.read_text())
    for name in ('correos_edificio','correos_edificio_colision','correos_plaza','correos_plaza_colision'):
        d['recursos']['modelos'][name]=f'{ASSET}/{name}.glb'
    save(p,d,1)
    for file,suffix in [('world/WorldChunk.gd',': true'),('assets/AutoFacadeSystem.gd','')]:
        p=ROOT/'game/scripts'/file; s=p.read_text(); needle='\t"5127802VP3152E"'+suffix+','
        if REF not in s: p.write_text(s.replace(needle,needle+f'\n\t"{REF}"{suffix},'))


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('--trim-native',action='store_true'); arg=ap.parse_args()
    a,c=build(); pa,pc=plaza()
    verify_road_clearance((a,c,pa,pc))
    out=ROOT/ASSET; out.mkdir(parents=True,exist_ok=True)
    glb(out/'correos_edificio.glb',a,{},'Palacio de Correos de Santander')
    glb(out/'correos_edificio_colision.glb',c,{},'Colisión del Palacio de Correos')
    glb(out/'correos_plaza.glb',pa,{},'Busto y farolas de la plaza de Alfonso XIII')
    glb(out/'correos_plaza_colision.glb',pc,{},'Colisión del mobiliario de Correos')
    if arg.trim_native: trim_native()
    register()
