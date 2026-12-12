"""Dress the surviving cadastral street fronts and ground along Calle Hernán Cortés."""
from __future__ import annotations
import json
import math
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon, box
from shapely.ops import linemerge, unary_union

from arrabal_medio import ROOT, frontage, read, write
from mortera_iglesia import Mesh, MATS, glb
from mercado_este import ANCHOR as MARKET, CO, SI

WORLD = ROOT / 'data/processed/world/chunks'
REL = 'centro/hernan_cortes'
ASSETS = f'assets/biblioteca/local/{REL}/modelos'
CHUNKS = ('c_28_11','c_28_12','c_29_12','c_30_12')
BUILD_CHUNKS = (*CHUNKS, 'c_29_11')
AXIS_IDS = {'4342494','932777162','4339505','1121493387','4349264','1236035892','909033347'}
PROTECTED = {'5027401VP3152E','5127301VP3152E','5227302VP3152E','5228001VP3152G','5126101VP3152E'}
ROAD = read(ROOT/'config/pipeline_params.json')['roads']
ASPHALT = ROAD['boolean_asphalt_clearance_m']
SIDEWALK = ASPHALT + ROAD['sidewalk_height_m']
MATS.update({
    'hc_setts': ('ffffff', .94, 0, 'hc_granite'),
    'hc_slab': ('ffffff', .95, 0, 'hc_limestone'),
    'hc_ped': ('e8e3d6', .94, 0, 'hc_limestone'),
    'hc_post': ('424a49', .68, .2, None), 'hc_band': ('aab2ad', .69, .2, None),
    'hc_trunk': ('675146', .91, 0, None), 'hc_soil': ('5d5142', .96, 0, None),
    'hc_leaf_a': ('597848', .92, 0, None), 'hc_leaf_b': ('6e8954', .92, 0, None),
    'hc_wood': ('aa7d4e', .90, 0, None), 'hc_canvas': ('ded4bf', .91, 0, None),
})


@lru_cache
def center(chunk):
    return np.array(read(WORLD/chunk/'road_graph.json')['chunk_center_world_xz'])


@lru_cache
def grid(chunk):
    return np.fromfile(WORLD/chunk/'terrain_heightmap.bin','<f4').reshape(101,101)


def chunk_at(x,z):
    return f'c_{int((x+692)//500)+28}_{12-int((z+560)//500)}'


def ground(x,z):
    chunk=chunk_at(x,z); a,b=center(chunk); h=grid(chunk)
    u,v=np.clip([(x-a+250)/5,(z-b+250)/5],0,99.999999)
    i,j=int(u),int(v); u-=i; v-=j
    a,b,c,d=h[j,i],h[j,i+1],h[j+1,i],h[j+1,i+1]
    return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))


def lines(chunk, file, key, points):
    shift=center(chunk)
    for entry in read(WORLD/chunk/file)[key]:
        p=entry.get(points,[])
        if len(p)>1:
            yield entry,LineString(np.round(np.array(p)[:,[0,2]]+shift,3))


def street_geometry():
    mains,others,crossings=[],[],[]
    for chunk in BUILD_CHUNKS:
        for e,line in lines(chunk,'road_graph.json','edges','spline_points_local'):
            (mains if e['osm_id'] in AXIS_IDS else others).append((e,line))
        for e,line in lines(chunk,'pedestrian_zones.json','walkways','points_local'):
            if e['osm_id']=='4339505': mains.append((e,line))
            if e.get('kind')=='crossing': crossings.append(line.buffer(1.25))
    axis=linemerge(unary_union([l for _,l in mains]))
    if axis.geom_type!='LineString': raise ValueError('Hernán alignment is disconnected')
    others=[l.buffer(e.get('width_m',4.1)/2+.37,cap_style='square') for e,l in others
            if l.distance(axis)<8.5 and e.get('layer',0)==0]
    return axis,unary_union(others+crossings)


def all_parts(axis):
    groups={}
    limit=axis.buffer(17)
    for chunk in BUILD_CHUNKS:
        shift=center(chunk); parts=[]
        for b in read(WORLD/chunk/'buildings_and_pois.json')['buildings']:
            for p in b['parts']:
                if (p.get('is_ground_or_courtyard') or len(p.get('outer_ring_local',[]))<3): continue
                g=Polygon(np.array(p['outer_ring_local'])+shift)
                if not g.is_valid: g=g.buffer(0)
                for poly in ([g] if g.geom_type=='Polygon' else g.geoms):
                    if poly.intersects(limit): parts.append((p,poly,b['ref_catastro']))
        groups[chunk]=parts
    return groups


def tile(seed,wide,tall,base,joint):
    im=Image.new('RGB',(128,128),joint); draw=ImageDraw.Draw(im); rng=np.random.default_rng(seed)
    for r in range(128//tall):
        for p in range(-1,128//wide):
            x=p*wide+wide//2*(r%2); y=r*tall
            shade=int(rng.integers(-10,11)); color=tuple(c+shade for c in base)
            draw.rectangle((x+1,y+1,x+wide-1,y+tall-1),fill=color)
            draw.line((x+2,y+2,x+wide-2,y+2),fill=tuple(min(255,c+5) for c in color))
    return im


def market_mask():
    return Polygon([tuple(np.asarray(MARKET)+[CO*x+SI*z,-SI*x+CO*z])
                    for x,z in [(-30.05,-26.3),(31.65,-26.3),(31.65,25.25),(-30.05,25.25)]])


def surfaces(axis,cross,building):
    # Keep authored paving at the Mercado and at Pombo's Cañadío passage.
    pombo=Polygon([(-149,-68),(-147,-28),(-8,-44),(-12,-86)]).union(
          Polygon([(-59.5,-85.45),(-51.8,-86.4),(-51.3,-76.8),(-60.2,-75.8)]))
    reserved=market_mask().union(pombo).union(building.buffer(-.04)).union(cross)
    west_east=box(-329,-210,-239,0).union(box(326,-210,363,0))
    ped=box(-152.75,-210,-11.10,0)
    lane=axis.buffer(2.045,cap_style='flat',join_style='mitre')
    full=axis.buffer(5.6,cap_style='flat',join_style='mitre')
    # Small triangular setbacks remain free where the street meets a wider plaza.
    edge=full.difference(axis.buffer(2.12,cap_style='flat',join_style='mitre'))
    return [
        ('hc_setts',lane.intersection(west_east).difference(reserved),ASPHALT+.070,1.92),
        ('hc_ped',full.intersection(ped).difference(reserved),SIDEWALK+.014,2.38),
        ('hc_slab',edge.difference(ped).difference(reserved),SIDEWALK+.013,2.30),
    ]


def pave(chunk,surfaces):
    draw,collision=Mesh(),Mesh(); a,b=center(chunk)
    square=box(a-250,b-250,a+250,b+250)
    for mat,area,offset,scale in surfaces:
        geom=area.intersection(square)
        if geom.is_empty: continue
        x0,z0,x1,z1=geom.bounds
        for x in range(math.floor(x0/5)*5,math.ceil(x1/5)*5,5):
            for z in range(math.floor(z0/5)*5,math.ceil(z1/5)*5,5):
                if not geom.intersects(box(x,z,x+5,z+5)): continue
                for cell in (Polygon([(x,z),(x+5,z),(x+5,z+5)]),Polygon([(x,z),(x+5,z+5),(x,z+5)])):
                    for t in constrained_delaunay_triangles(geom.intersection(cell)).geoms:
                        xy=list(t.exterior.coords)[:3]
                        p=[(u-a,ground(u,v)+offset,v-b) for u,v in xy]
                        uv=[((.993*u-.12*v)/scale,(.12*u+.993*v)/scale) for u,v in xy]
                        draw.face(mat,p,uv,normal=(0,1,0))
                        collision.face('physics',p,normal=(0,1,0))
    return draw,collision


def props(chunk,axis,cross,building,draw):
    a,b=center(chunk)
    def pos(x,side,distance):
        # X is a monotonic coordinate on the street; interpolate the crossing of its meridian.
        z=axis.intersection(LineString([(x,-190),(x,-25)])).y
        return x,z+side*distance
    def valid(x,z,r=.28):
        p=Point(x,z)
        return chunk_at(x,z)==chunk and building.distance(p)>r and cross.distance(p)>.65 and market_mask().distance(p)>.25
    for x in (*range(-328,-239,7),*range(330,363,4)):
        for side in (-1,1):
            xx,z=pos(x,side,2.60)
            if not valid(xx,z): continue
            y=ground(xx,z)+SIDEWALK+.012
            draw.cylinder('hc_post',(xx-a,y,z-b),.071,.64,9)
            draw.cylinder('hc_band',(xx-a,y+.53,z-b),.075,.048,9)
    # Keep trees on one side, never in the traffic lane or mapped crossings.
    for x,side in ((46,1),(67,1),(91,1),(111,1),(147,1),(168,1),(192,1),(213,1),(343,1),(355,1)):
        xx,z=pos(x,side,4.03)
        if not valid(xx,z,1.13): continue
        y=ground(xx,z)+SIDEWALK+.014; x,z=xx-a,z-b
        draw.box('hc_soil',(x,y,z),(1.03,.037,1.22))
        draw.cylinder('hc_trunk',(x,y,z),.119,3.3,10)
        for i,(dx,dz,h,r) in enumerate(((0,0,3.15,1.31),(.61,.34,2.75,.89),(-.53,.25,2.60,.88),(-.21,-.63,2.9,.91))):
            draw.lathe('hc_leaf_a' if i%2 else 'hc_leaf_b',(x+dx,y+h,z+dz),r,2.12,[(0,.10),(.21,.72),(.44,1),(.69,.91),(.89,.55),(1,.02)],11)
    for x in (331.5,335.5,351.0):
        xx,z=pos(x,1,4.43)
        if not valid(xx,z,1.30): continue
        y=ground(xx,z)+SIDEWALK+.017; u,v=xx-a,z-b
        draw.cylinder('hc_post',(u,y,v),.044,.78,8)
        draw.cylinder('hc_wood',(u,y+.72,v),.42,.067,12)
        for dx in (-.63,.63):
            draw.box('hc_wood',(u+dx,y+.46,v),(.31,.06,.39))
            for dz in (-.12,.12): draw.box('hc_post',(u+dx,y+.22,v+dz),(.045,.44,.046))
        draw.cylinder('hc_post',(u,y+.78,v),.029,1.55,8)
        draw.lathe('hc_canvas',(u,y+2.14,v),1.07,.34,[(0,1),(.2,.98),(1,.02)],12)


def main():
    axis,cross=street_geometry(); parts=all_parts(axis)
    all_polys=[g for group in parts.values() for p,g,ref in group if p['height_m']>1]
    building=unary_union(all_polys)
    geometry=surfaces(axis,cross,building)
    out=ROOT/ASSETS; out.mkdir(parents=True,exist_ok=True)
    textures={'hc_granite':tile(241,16,8,(117,114,109),(84,83,81)),
              'hc_limestone':tile(243,32,32,(156,151,140),(127,122,115))}
    catalog=ROOT/'assets/biblioteca/catalogo/indice.json'; ci=read(catalog)
    items=[]
    for ch in BUILD_CHUNKS:
        origin=center(ch); others=[par for k,group in parts.items() if k!=ch for par in group]
        fac=frontage(parts[ch]+others,[axis],ground,origin=origin,reach=(9.1,),commercial=True,
                     protected=PROTECTED, owned_ids={id(p) for p,_,_ in parts[ch]})
        deck,coll=pave(ch,geometry)
        props(ch,axis,cross,building,deck)
        print(ch, 'terrain faces',sum(len(v)//3 for v in deck.b.values()))
        for stem,mesh in (('fachadas',fac),('calle',deck),('colision',coll)):
            if not mesh.b: continue
            name=f'hernan_{ch[2:]}_{stem}'
            glb(out/f'{name}.glb',mesh,textures,name)
            ci['recursos']['modelos'][name]=f'{ASSETS}/{name}.glb'
            if stem=='colision': continue
            item=dict(id=name,asset_id=name,pos_xz=origin.tolist(),snap_to_ground=False)
            if stem=='calle' and coll.b: item.update(collision_asset_id=f'hernan_{ch[2:]}_colision',collision_layer=2)
            items.append(item)
    write(catalog,ci)
    zone=ROOT/'assets/mapa/zonas'/REL; zone.mkdir(parents=True,exist_ok=True)
    write(zone/'zona.json',{'id':REL,'nombre':'Calle Hernán Cortés','activa':True,'version':1})
    write(zone/'objetos.json',{'items':items})
    zi=ROOT/'assets/mapa/indice_zonas.json'; cfg=read(zi)
    if REL not in cfg['zonas']:
        cfg['zonas'].append(REL); zi.write_text(json.dumps(cfg,ensure_ascii=False,indent=2)+'\n')


if __name__=='__main__': main()
