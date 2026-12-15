"""Recreate the exterior of the Caseta de Bombas beside the Gamazo dry dock."""
from __future__ import annotations

import argparse
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles, intersects_xy
from shapely.geometry import Point, Polygon, box

from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, CH, raw_group, reference

BASE = '071cd368821cfb7446d926aac066e8dc71ee31e5'
REF = '6124701VP3162C'
ASSET = 'caseta_bombas'
ZONE = 'centro/' + ASSET
P = 'cb_'
MATS.update({P+k:(v,r,m,P+t if t else None) for k,v,r,m,t in (
    ('brick','ffffff',.96,0,'brick'), ('stone','d0c6ae',.92,0,'stone'),
    ('foot','a59b84',.94,0,'stone'), ('tile','a45b44',.91,0,'tile'),
    ('ridge','b27355',.91,0,None), ('glass','40575c',.38,.16,'glass'),
    ('door','54392b',.79,0,None), ('metal','747877',.58,.2,None),
    ('sill','ded2b7',.95,0,None),
)})


def textures():
    rng=np.random.default_rng(22341); out={}
    for k,v in dict(brick=(157,84,65),stone=(237,231,219),tile=(230,224,219),glass=(211,221,221)).items():
        a=np.clip(np.array(v)+rng.normal(0,4,(384,384,1)),0,255).astype('uint8')
        im=Image.fromarray(a); d=ImageDraw.Draw(im)
        if k=='brick':
            for j in range(24):
                y=16*j
                for x in range(-32*(j%2),384,64):
                    v=int(rng.integers(-15,11)); d.rectangle((x+1,y+1,x+63,y+15),fill=(153+v,86+v,68+v))
                    d.line((x+2,y+2,x+61,y+2),fill=(172+v,101+v,80+v))
                d.line((0,y,383,y),fill=(142,105,85))
            # The cream lattice is an observed masonry motif, not glazing or paint.
            for b in range(-384,769,192):
                d.line((0,b,384,b+384),fill=(211,184,144),width=5)
                d.line((0,b,384,b-384),fill=(211,184,144),width=5)
        elif k=='stone':
            for y in range(0,384,96):d.line((0,y,383,y),fill=(174,172,161),width=2)
        elif k=='tile':
            for x in range(0,384,32):
                d.line((x,0,x,383),fill=(157,146,141),width=2)
                d.line((x+2,0,x+2,383),fill=(252,236,226),width=2)
            for y in range(0,384,48):
                d.line((0,y,383,y),fill=(184,164,152),width=1)
        else:
            d.polygon(((0,120),(384,0),(384,38),(0,200)),fill=(230,236,232))
        out[P+k]=im
    return out


def arched(u, r, bottom, spring, rise=None):
    if rise is None:rise=r
    return Polygon([(u-r,bottom),(u+r,bottom)]+[(u+r*math.cos(t),spring+rise*math.sin(t)) for t in np.linspace(0,math.pi,17)])


def model(length,width,y):
    m,c=Mesh(),Mesh()
    eave=y+5.0; top=eave+2.46
    # Close the base against the existing fall toward the basin, entirely
    # inside the original building footprint. No pavement or dock triangles change.
    m.box_outward(P+'foot',(length/2,(2.12+y)/2,width/2),(length-.012,y-2.12,width-.012))
    def render_poly(dest, tag, poly, axis, fixed, sign, size=2.):
        normal=(sign,0,0) if axis=='x' else (0,0,sign)
        for tri in constrained_delaunay_triangles(poly).geoms:
            q=list(tri.exterior.coords)[:3]
            pts=[(fixed,h,u) if axis=='x' else (u,h,fixed) for u,h in q]
            dest.face(tag,pts,[(u/size,(h-y)/size) for u,h in q],normal=normal)
    def wall(axis,fixed,sign,w,windows,gable):
        def poly(t,p,depth=0.,size=2.):
            if not p.is_empty:render_poly(m,P+t,p,axis,fixed+sign*depth,sign,size)
        end=eave-.24
        outline=Polygon([(0,2.12),(w,2.12),(w,end)]+([(w, eave),(w/2,top),(0,eave)] if gable else [(0,end)]))
        hull=outline
        for u,r,bot,spring,t,rise,mode in windows:
            hole=arched(u,r,bot,spring,rise)
            ring=arched(u,r+t,bot-t,spring,rise+t)
            hull=hull.difference(ring)
            poly('stone',ring.difference(hole),.018)
            poly('door' if mode=='door' else 'glass',hole,-.072,3.)
            if mode=='arcade':
                for a,b,h in [(u-.45,u-.40,bot),(u+.4,u+.45,bot)]:poly('metal',box(a,h,b,spring),-.042)
                poly('metal',box(u-r,spring-.04,u+r,spring+.04),-.042)
            elif mode=='glass':poly('sill',box(u-r-.10,bot-.093,u+r+.10,bot+.03),.08)
        if gable:
            o=Point(w/2,eave+1.03)
            hole=o.buffer(.43,quad_segs=10);ring=o.buffer(.59,quad_segs=10)
            hull=hull.difference(ring)
            poly('stone',ring.difference(hole),.026)
            poly('glass',hole,-.063)
        poly('brick',hull.difference(box(-1,y-1,w+1,y+.42)),0,2.5)
        poly('foot',hull.intersection(box(-1,2.10,w+1,y+.43)),.025)
        for a,b in ((0,.34),(w-.34,w)):
            poly('stone',box(a,y,b,end),.043,.86)
        poly('stone',box(0,end-.06,w,end+.15),.058)
        render_poly(c,'physics',outline,axis,fixed,sign)
    # Western gable: three almost full-width semicircular entrances to the
    # restored hall. Eastern gable: three arched windows above the plinth.
    xs=[width*k for k in (.187,.5,.813)]
    wall('x',0,-1,width,[(u,1.46,y+.035,y+2.79,.26,1.46,'arcade') for u in xs],True)
    wall('x',length,1,width,[(u,.91,y+.63,y+3.18,.14,.83,'glass') for u in xs],True)
    for z,sign in ((0,-1),(width,1)):
        windows=[(u, .84,y+.66,y+3.47,.16,.80,'glass') for u in np.linspace(1.87,length-1.87,7)]
        if sign==1:
            u=length/2;windows[3]=(u,1.02,y+.06,y+3.45,.18,.79,'door')
        wall('z',z,sign,length,windows,False)
    for lo,hi in ((-.22,width/2),(width/2,width+.22)):
        def h(z):return top-(top-eave)*abs(z-width/2)/(width/2)
        pts=[(x,h(z),z) for x,z in ((-.29,lo),(length+.29,lo),(length+.29,hi),(-.29,hi))]
        m.face(P+'tile',pts,[(x/3,z/2.2) for x,_,z in pts],normal=(0,width/2,(-1 if lo<0 else 1)*(top-eave)))
        c.face('physics',pts,normal=(0,width/2,(-1 if lo<0 else 1)*(top-eave)))
    for z in (-.22,width+.22):
        m.beam(P+'stone',(-.29,eave-.09,z),(length+.29,eave-.09,z),.20,.22)
    for x in (-.24,length+.24):
        for a,b in ((-.22,width/2),(width/2,width+.22)):
            m.beam(P+'stone',(x,eave+(top-eave)*(1-abs(a-width/2)/(width/2))-.05,a),(x,eave+(top-eave)*(1-abs(b-width/2)/(width/2))-.05,b),.24,.20)
    m.beam(P+'ridge',(-.3,top+.05,width/2),(length+.3,top+.05,width/2),.24,.15)
    for x in (length*.42,length*.49):
        m.box_outward(P+'stone',(x,top+.22,width/2+.38),(.46,.72,.45))
        m.box_outward(P+'metal',(x,top+.61,width/2+.38),(.51,.095,.49))
    return m,c


def native_foot():
    d=json.loads((CH/'buildings_and_pois.json').read_text());shift=np.array(d['chunk_center_world_xz'])
    b=next(o for o in d['buildings'] if o['ref_catastro']==REF)
    assert len(b['parts'])==1 and b['ground_floor_pois'][0]['osm_id']=='way/360260845'
    q=np.array(b['parts'][0]['outer_ring_local']);assert len(q)==4
    i=int(np.argmin(q[:,0]+q[:,1]));q=np.roll(q,-i,axis=0)
    o=q[0]; pair=[q[-1]-o,q[1]-o];dx=max(pair,key=np.linalg.norm);dz=min(pair,key=np.linalg.norm)
    assert dx[0]>0 and dz[1]>0 and (dx[0]*dz[1]-dx[1]*dz[0])>0
    return shift+o, math.degrees(math.atan2(-dx[1],dx[0])), np.linalg.norm(dx),np.linalg.norm(dz),Polygon(q),b


def trim(base,hull):
    path=CH/'buildings_mesh.bin';raw=reference(path,base)
    magic,ver,count=struct.unpack_from('<4sII',raw);assert (magic,ver)==(b'GTAB',2)
    limits=hull.buffer(.015);out=bytearray(raw[:12]);off=12;n=0
    for _ in range(count):
        planes,ix,end=raw_group(raw,off,(3,3)); v=planes[0]
        remove=intersects_xy(limits,v[:,0],v[:,2])[ix].all(1);k=ix[~remove];n+=int(remove.sum())
        out+=struct.pack('<II',len(v),k.size)+raw[off+8:off+8+len(v)*24]+k.tobytes();off=end
    assert len(raw)==off and 10<=n<=45,n
    return path,out,n


def main(base):
    origin,yaw,l,w,hull,b=native_foot()
    path,after,n=trim(base,hull)
    y=b['base_elevation_m']+.24
    m,c=model(l,w,y)
    dest=ROOT/'assets/biblioteca/local'/ZONE/'modelos';dest.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
    for key,mesh,images in ((ASSET,m,textures()),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        glb(dest/(key+'.glb'),mesh,images,key);cat['recursos']['modelos'][key]=str((dest/(key+'.glb')).relative_to(ROOT))
    save(cp,cat,1)
    p=ROOT/'assets/mapa/indice_zonas.json';index=json.loads(p.read_text())
    if ZONE not in index['zonas']:index['zonas'].append(ZONE);save(p,index)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Caseta de Bombas de Gamazo',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=origin.tolist(),rot_deg=yaw,snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    path.write_bytes(after)
    print(f'GTAB removed {n} triangles of {REF}: origin {origin}, yaw {yaw:.2f}, {l:.2f} x {w:.2f} m, floor {y:.2f}')


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',default=BASE);main(p.parse_args().base)
