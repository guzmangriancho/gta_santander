"""Plaza de los Condes de la Mortera. IGN PNOA trace and August 2026 street photos.

North-up georeferenced trace, in metres; axis follows the two semicircular
heads. The patch keeps the terrain and road network and covers just the island
and its immediate parking shoulders. Run after the church generator, if used.
"""
from __future__ import annotations

import json
import math
import struct
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, box

from llamas_parque import Mesh, glb
from mortera_pista import tube

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_08_08'
ZONE = 'pielagos/mortera_plaza_condes'
CENTER = np.array(json.loads((CHUNK/'pedestrian_zones.json').read_text())['chunk_center_world_xz'])

def ortho(px, py):
    return np.array([-10567 + px*210/1268, 1700 + py*150/906])

WEST, EAST = ortho(284, 741), ortho(609, 623)
LENGTH = float(np.linalg.norm(EAST-WEST))
AXIS = (EAST-WEST)/LENGTH
SOUTH = np.array([-AXIS[1], AXIS[0]])
RADIUS = 5.80
XING = float((ortho(447, 678)-WEST)@AXIS)

MATS = {k:(v, .89, .0, None) for k,v in {
    'edge':'9c9686','sill':'a49c86','bed':'7c7650','white':'e1dfce',
    'brown':'815840','brown2':'946951','steel':'515554','lamp':'303d36',
    'opal':'d4c8a1','cast':'e50925','cap':'9f1d21','blue':'326996',
    'physics':'ffffff',
}.items()}
MATS.update(paver=('ffffff',.95,0,'paver'), asphalt=('ffffff',.93,0,'asphalt'))


def out(path, data, indent=1):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=indent)+'\n')


def texture(name):
    rng = np.random.default_rng(2890 if name=='paver' else 4890)
    if name=='asphalt':
        colors = np.array([123, 120, 109]) + rng.normal(0,4,(128,128,1))
        return Image.fromarray(colors.clip(0,255).astype(np.uint8))
    arr=np.empty((256,256,3)); c=np.array([167,156,131])
    for j in range(4):
        for i in range(4):
            arr[j*64:(j+1)*64,i*64:(i+1)*64,:]=c+rng.uniform(-6,6)+rng.normal(0,2,(64,64,1))
    image=Image.fromarray(arr.clip(0,255).astype(np.uint8)); d=ImageDraw.Draw(image)
    for i in range(0,256,64):
        d.line((i,0,i,255),fill=(149,139,119),width=2)
        d.line((0,i,255,i),fill=(149,139,119),width=2)
        d.line((i+2,0,i+2,255),fill=(164,154,132),width=1)
        d.line((0,i+2,255,i+2),fill=(164,154,132),width=1)
    return image.filter(ImageFilter.GaussianBlur(.7))


def world(s,t):
    return WEST + AXIS*s + SOUTH*t


def surface_sampler():
    """Maximum of actual world terrain, sidewalk, driving and pedestrian decks."""
    raw=(CHUNK/'roads_mesh.bin').read_bytes()
    assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
    groups=[]; off=12
    for g in range(4):
        nv,ni=struct.unpack_from('<II',raw,off); off+=8
        xyz=np.frombuffer(raw,'<f4',nv*3,off).reshape(-1,3)
        idx=np.frombuffer(raw,'<i4',ni,off+nv*40).reshape(-1,3)
        if g<3: groups.append(xyz[idx])
        off+=nv*40+ni*4
    assert off==len(raw)
    raw=(CHUNK/'pedestrian_mesh.bin').read_bytes()
    magic,ver,_,nv,ni=struct.unpack_from('<4s4I',raw)
    assert (magic,ver)==(b'GTAP',2)
    xyz=np.frombuffer(raw,'<f4',nv*3,20).reshape(-1,3)
    idx=np.frombuffer(raw,'<i4',ni,20+nv*40).reshape(-1,3)
    groups.append(xyz[idx]); tri=np.concatenate(groups); xy=tri[:,:,[0,2]]
    x0,z0=world(-15,-17)-CENTER; x1,z1=world(LENGTH+15,17)-CENTER
    min_z=min((world(s,t)-CENTER)[1] for s in (-15,LENGTH+15) for t in (-17,17))
    max_z=max((world(s,t)-CENTER)[1] for s in (-15,LENGTH+15) for t in (-17,17))
    pick=(xy[:,:,0].max(1)>=x0)&(xy[:,:,0].min(1)<=x1)&(xy[:,:,1].max(1)>=min_z)&(xy[:,:,1].min(1)<=max_z)
    tri=tri[pick]; xy=xy[pick]
    basis=np.concatenate((xy.transpose(0,2,1),np.ones((len(xy),1,3))),axis=1)
    pick=np.abs(np.linalg.det(basis))>1e-6
    inv=np.linalg.inv(basis[pick]); yy=tri[pick,:,1]
    hm=np.fromfile(CHUNK/'terrain_heightmap.bin','<f4').reshape(101,101)

    def floor(x,z):
        X,Z=(x+250)/5,(z+250)/5
        i,j=int(X),int(Z); u,v=X-i,Z-j
        a,b,c,d=hm[j,i],hm[j,i+1],hm[j+1,i],hm[j+1,i+1]
        return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))

    def sample(s,t):
        x,z=world(s,t)-CENTER; base=floor(x,z)
        w=inv@np.array([x,z,1]); hit=(w>=-1e-7).all(1)
        return max(base,float((w[hit]*yy[hit]).sum(1).max())) if hit.any() else base
    return sample


def build():
    ground=surface_sampler(); vis,col=Mesh(),Mesh()
    angles=math.atan2(-AXIS[1],AXIS[0]); placements=[]

    def pt(s,t,y):
        x,z=world(s,t)-WEST
        return np.array([x,y,z])

    def mesh_floor(mat,poly,surface,spacing=.9,solid=False, repeat=2.36):
        if poly.is_empty: return
        x0,z0,x1,z1=poly.bounds
        for ii in range(math.floor(x0/spacing),math.ceil(x1/spacing)):
            for jj in range(math.floor(z0/spacing),math.ceil(z1/spacing)):
                sub=poly.intersection(box(ii*spacing,jj*spacing,(ii+1)*spacing,(jj+1)*spacing))
                for tri in constrained_delaunay_triangles(sub).geoms:
                    q=list(tri.exterior.coords)[:3]
                    xyz=[pt(s,t,surface(s,t)) for s,t in q]
                    vis.face(mat,xyz,uv=[(s/repeat,t/repeat) for s,t in q],normal=(0,1,0))
                    if solid: col.face('physics',xyz,normal=(0,1,0))

    crossing_width=3.0
    core=LineString([(0,0),(LENGTH,0)]).buffer(RADIUS,quad_segs=24)
    edge=core.buffer(-.22)
    crossing=box(XING-crossing_width/2,-16,XING+crossing_width/2,16)
    beds=box(2.4,-1.77,LENGTH-1.65,1.77).difference(crossing.buffer(.5,join_style=2))
    # Widen only the inner shoulder, preserving the outer driving lanes. A light
    # curb and ramps cut from the same grade replace the misleading grass edge.
    apron=LineString([(0,0),(LENGTH-1,0)]).buffer(10.66,quad_segs=26)
    apron=apron.intersection(box(-8.7,-10.7,LENGTH+8.85,10.7)).difference(core)
    @lru_cache(maxsize=None)
    def local_envelope(s,t):
        # Span the inherited raised sidewalk that used to border the grass.
        # The distance term blends it into the bay and builds a continuous slope.
        return max(ground(s+ds,t+dt)-.071*abs(dt)-.09*abs(ds)
                   for ds in (-.55,0,.55) for dt in (-1.5,-1.,-.5,0,.5,1.,1.5))

    def bay(s,t):
        blend=min(1,max(0,(14.0-abs(t))/3.5))
        old=ground(s,t)
        return old+.016+blend*(local_envelope(s,t)-old+.114)
    def deck(s,t):
        fade=min(1,max(0,(abs(s-XING)-1.40)/.95))
        return bay(s,t)+.007+.13*fade
    approach=box(XING-1.85,-14.0,XING+1.85,14.0).difference(core)
    mesh_floor('asphalt',apron.union(approach),bay,.75,True,4.65)
    mesh_floor('paver',edge.difference(beds),deck,solid=True)
    mesh_floor('edge',core.difference(edge),deck,.61,True)
    mesh_floor('bed',beds,lambda s,t:deck(s,t)+.010,1.1,True)
    for ring in (core.exterior,):
        pts=list(ring.coords)
        for a,b in zip(pts,pts[1:]):
            n=max(1,math.ceil(math.dist(a,b)/.66))
            for i in range(n):
                u=np.array(a)+(np.array(b)-a)*i/n; v=np.array(a)+(np.array(b)-a)*(i+1)/n
                ua,va=pt(*u,deck(*u)),pt(*v,deck(*v))
                ub,vb=pt(*u,ground(*u)-.045),pt(*v,ground(*v)-.045)
                vis.face('sill',[ua,va,vb,ub])
                if abs((u[0]+v[0])/2-XING)>1.85: col.face('physics',[ua,va,vb,ub])
    paint=[]
    for start,end in ((.6,XING-2.8),(XING+2.9,LENGTH-.85)):
        for s in np.linspace(start,end,round((end-start)/2.48)+1):
            for side in (-1,1):
                a,b=sorted((side*5.85,side*10.28))
                paint.append(box(s-.055,a,s+.055,b))
                paint.append(box(s-.22,b-.075 if side==1 else a,s+.22,b if side==1 else a+.075))
    for side in (-1,1):
        for c in np.arange(6.05,13.12,.78):
            a,b=sorted((side*c,side*(c+.35)))
            paint.append(box(XING-1.35,a,XING+1.35,b))
    for p in paint:
        mesh_floor('white',p,lambda s,t:bay(s,t)+.024,.90)

    def box3(material,s,y,t,dims,collide=False):
        pos=pt(s,t,y); vis.box(material,pos,dims,angles)
        if collide: col.box('physics',pos,dims,angles)

    def mbr(material,a,b,width,collide=False):
        q,r=pt(*a),pt(*b)
        tube(vis,material,q,r,width)
        if collide: tube(col,'physics',q,r,width)

    def place(id, asset, s, t, offset, scale, rot=0):
        placements.append(dict(id=id,asset_id=asset,pos_xz=[round(v,4) for v in world(s,t)],
                               y_offset=round(deck(s,t)+offset,4),snap_to_ground=False,scale=scale,
                               rot_deg=rot,collision_layer=0))

    # Both verified benches sit on the southern walk. Visible slats alternate in
    # tone; open metal frames follow the photographed cast bench, not stone seats.
    for s,t in [(17.5,2.55),(51.1,2.58)]:
        y=deck(s,t)
        for j in range(4):
            box3('brown' if j%2 else 'brown2',s,y+.45,t-.22+j*.123,(1.78,.038,.104),True)
        for j in range(3):
            box3('brown' if j%2 else 'brown2',s,y+.61+j*.105,t-.262-j*.024,(1.78,.087,.046),True)
        for f in (-.76,.76):
            u=s+f
            mbr('steel',(u,t+.31,deck(u,t+.31)+.008),(u,t+.215,y+.57),.048,True)
            mbr('steel',(u,t-.31,deck(u,t-.31)+.008),(u,t-.218,y+.48),.052,True)
            mbr('steel',(u,t+.216,y+.57),(u,t-.276,y+.57),.040)
            mbr('steel',(u,t-.24,y+.44),(u,t-.318,y+.86),.042)

    # Tree rhythm in the planting strip, interrupted at the center crossing.
    for j,s in enumerate((3.1,9.4,16.2,22.7,34.3,40.6,46.8,53.3)):
        t=(-.55,.31,-.20,.47,-.15,.40,-.62,.44)[j]
        place(f'condes_arbol_{j+1}','roble_prado_abierto',s,t,.008,.79+.085*((3*j)%5),float(j*59%360))

    for s,t in ((4.3,.30),(23.6,-.48),(36.8,-.13),(52.0,.1)):
        y=deck(s,t); box3('lamp',s,y+.16,t,(.245,.32,.245),True)
        mbr('lamp',(s,t,y+.25),(s,t,y+4.08),.097,True)
        box3('lamp',s,y+4.05,t,(.12,.23,.12))
        for side in (-1,1):
            def arm(b,delta): return (s,t+side*b,y+delta)
            for a,b in zip([(0,3.52),(.25,3.83),(.59,3.9)],[(.25,3.83),(.59,3.9),(.86,3.67)]):
                mbr('lamp',arm(*a),arm(*b),.042)
            box3('lamp',s,y+3.56,t+side*.86,(.39,.11,.39))
            box3('opal',s,y+3.49,t+side*.86,(.28,.10,.28))
            box3('lamp',s,y+3.425,t+side*.86,(.32,.035,.32))

    s,t=(ortho(620,619)-WEST)@np.array([AXIS,SOUTH]).T
    place('monolito_condes','monolito_condes',s,t,.015,.59,90)
    col.box('physics',pt(s,t,deck(s,t)+.89),(.57,1.78,.57),angles)
    # Hydrant and blue wayfinding at the east head; a thin pole does not narrow
    # the walking band or the adjacent traffic lane.
    h_s,h_t=s-2.8,t+2.0; y=deck(h_s,h_t)
    box3('cast',h_s,y+.24,h_t,(.18,.47,.18),True)
    box3('cap',h_s,y+.48,h_t,(.22,.09,.22))
    box3('cast',h_s,y+.31,h_t,(.33,.13,.15))
    for q,r in ((LENGTH-5.7,-2.70),(LENGTH+1.8,3.55)):
        y=deck(q,r)
        mbr('steel',(q,r,y+.01),(q,r,y+1.98),.064)
        for h in (1.61,1.85):
            box3('blue',q,y+h,r,(.85,.18,.051))
            box3('white',q+.23,y+h,r+.031,(.22,.026,.006))
    vis.b.pop('physics',None)
    return vis,col,placements


def main():
    vis,col,items=build()
    folder=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; folder.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(cp.read_text())
    for label,mesh in [('mortera_plaza_condes',vis),('mortera_plaza_condes_colision',col)]:
        fp=folder/f'{label}.glb'
        glb(fp,mesh,{k:texture(k) for k in ('paver','asphalt')} if mesh is vis else {},label,materials=MATS)
        cat['recursos']['modelos'][label]=fp.relative_to(ROOT).as_posix()
    out(cp,cat)
    items.insert(0,dict(id='mortera_plaza_condes',asset_id='mortera_plaza_condes',pos_xz=[round(v,5) for v in WEST],
                       y_offset=0,rot_deg=0,scale=1,snap_to_ground=False,
                       collision_asset_id='mortera_plaza_condes_colision',collision_layer=2))
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    out(zone/'objetos.json',{'items':items})
    out(zone/'zona.json',{'id':ZONE,'nombre':'Plaza de los Condes de la Mortera','activa':True,'version':1})
    idx_path=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(idx_path.read_text())
    if ZONE not in idx['zonas']:
        idx['zonas'].append(ZONE); out(idx_path,idx,2)
    church=ROOT/'assets/mapa/zonas/pielagos/mortera_iglesia/objetos.json'
    old=json.loads(church.read_text())
    old['items']=[i for i in old['items'] if i['id'] not in ('monolito_condes','campa_banco_1','campa_banco_2')]
    out(church,old)


if __name__=='__main__':
    main()
