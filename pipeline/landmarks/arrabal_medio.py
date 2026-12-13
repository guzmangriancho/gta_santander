"""Build street-facing modules for the Arrabal and Calle del Medio OSM corridors."""
from __future__ import annotations
import json
import math
import zlib
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw
from shapely import constrained_delaunay_triangles
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.strtree import STRtree

from mortera_iglesia import Mesh, MATS, glb

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_28_12'
REL = 'centro/arrabal_medio'
ASSET_DIR = f'assets/biblioteca/local/{REL}/modelos'
ORIGIN = np.array([-272., -128.])
COLORS = ['d7c9a9','ddcfbf','ebe7da','bd8c73','aaa991','d5b290']
TRIMS = ['435759','6f4139','606249','323b41','596966','864b3e']
for i,c in enumerate(COLORS): MATS[f'am_wall_{i}'] = c,.96,0,None
for i,c in enumerate(TRIMS): MATS[f'am_trim_{i}'] = c,.85,0,None
MATS.update({
    'am_stone': ('ac9d89',.95,0,None), 'am_white': ('ece5d5',.88,0,None),
    'am_window': ('4a5d68',.36,.04,None), 'am_shop': ('393a35',.66,0,None),
    'am_lit': ('b79e7d',.67,0,None), 'am_iron': ('2b3031',.68,.17,None),
    'am_pave': ('ffffff',.96,0,'am_tiles'), 'am_side': ('e6e6e6',.96,0,'am_tiles'),
})


def read(path): return json.loads(path.read_text())
def write(path, obj): path.write_text(json.dumps(obj, ensure_ascii=False, indent=1)+'\n')


def corridors():
    walk = {o['osm_id']:o['points_local'] for o in read(CHUNK/'pedestrian_zones.json')['walkways']}
    roads = {o['osm_id']:o['spline_points_local'] for o in read(CHUNK/'road_graph.json')['edges']}
    return [LineString([(x-442,z-310) for x,_,z in pts]) for pts in (
        walk['4342487'], roads['26256139'][::-1]+roads['802137102'][-2::-1],
        walk['47250886'][::-1]+roads['124521366'][1:]+walk['4342490'][-2::-1],
    )]


def terrain():
    grid = np.fromfile(CHUNK/'terrain_heightmap.bin','<f4').reshape(101,101)
    def at(x,z):
        u,v=np.clip([(x+692)/5,(z+560)/5],0,99.999999)
        i,j=int(u),int(v); u-=i; v-=j
        a,b,c,d=grid[j,i],grid[j,i+1],grid[j+1,i],grid[j+1,i+1]
        return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))
    return at


def shopfront_bay(models, pt, face, box, trim, u, y, h, w, sign_y, *, portal, lit, awning):
    """Ground-floor details from the original Hernán Cortés fronts."""
    box(trim,u,y+h/2,.105,w+.095,h+.095,.15)
    face('am_shop',u-w/2,y+.03,u+w/2,y+h,.185)
    for q in (-.24,.24):
        face('am_lit' if lit else 'am_window',u+w*q-w*.20,y+(.19 if portal else .41),u+w*q+w*.20,y+h-.12,.19)
    if portal:
        box('am_iron',u+w*.09,y+.96,.241,.065,.055,.037)
        box('am_white',u,sign_y,.116,w+.16,.47,.14)
    box(trim,u,y+h*.52,.201,.045,h-.04,.05)
    box('am_stone',u,y+.08,.14,w+.16,.15,.29)
    if portal:
        box(trim,u,sign_y,.201,w*.86,.17,.025)
    elif not awning:
        box(trim,u,sign_y,.106,w+.10,.32,.17)
        # Short painted strokes read as a generic shop mark, not present-day branding.
        for v in (-.23,-.112,0,.112,.23):
            box('am_white',u+v*w,sign_y,.198,.052,.075,.012)
    else:
        for v in np.linspace(-.42,.42,7):
            color=trim if round(v*100)%2 else 'am_white'
            models.face(color,[pt(u+(v-.069)*w,sign_y+.08,.14),pt(u+(v+.069)*w,sign_y+.08,.14),pt(u+(v+.069)*w,sign_y-.23,.79),pt(u+(v-.069)*w,sign_y-.23,.79)],normal=(0,1,0))


def frontage(parts, lanes, ground, *, origin=ORIGIN, reach=(5.9,10.1,6.5),
             commercial=False, protected=(), owned_ids=None):
    models = Mesh(); areas=[p[1] for p in parts]; tree=STRtree(areas)
    count=[0]*len(lanes)
    for part,poly,parcel in parts:
        if part['height_m'] < 2.8 or parcel in protected: continue
        if owned_ids is not None and id(part) not in owned_ids: continue
        coords=list(poly.exterior.coords)
        for edge,(a,b) in enumerate(zip(coords,coords[1:])):
            a,b=np.asarray(a),np.asarray(b); d=b-a; width=float(np.linalg.norm(d))
            if width < 2.05: continue
            t=d/width; n=np.array([t[1],-t[0]])
            mid=(a+b)*.5
            if poly.covers(Point(mid+.12*n)): n=-n
            distances=[lane.distance(Point(mid)) for lane in lanes]
            k=int(np.argmin(distances))
            if not .8 < distances[k] < reach[k]: continue
            lane=lanes[k]; near=np.array(lane.interpolate(lane.project(Point(mid))).coords[0]); vec=near-mid
            if np.dot(n,vec)/distances[k]<.79: continue
            if np.dot(n,near-mid)<.8: continue
            if any(areas[i] is not poly and areas[i].covers(Point(mid+n*.18)) for i in tree.query(Point(mid+n*.18))): continue
            # Avoid dressing rear buildings seen through the corner of another parcel.
            sight=LineString([mid+.28*n,near]); overlaps=tree.query(sight)
            if any(areas[i] is not poly and areas[i].intersection(sight).length>.30 for i in overlaps): continue
            floor=ground(*mid)+.27
            top=part['base_elevation_m']+part['height_m']-.18
            if top-floor<2.65: continue
            seed=zlib.crc32(f'{parcel}:{part["part_id"]}:{edge}'.encode())
            # Consistent wall color per parcel; details vary by frontage and floor.
            wall=f'am_wall_{zlib.crc32(parcel.encode())%len(COLORS)}'
            trim=f'am_trim_{seed%len(TRIMS)}'
            portal_index=seed%max(1,min(8,round((width-.45)/2.1)))
            def pt(u,y,z):
                x,zz=a+t*u+n*z-origin
                return (x,y,zz)
            normal=(n[0],0,n[1]); yaw=math.atan2(-t[1],t[0])
            def face(m,u0,y0,u1,y1,z):
                models.face(m,[pt(u0,y0,z),pt(u1,y0,z),pt(u1,y1,z),pt(u0,y1,z)],normal=normal)
            def box(m,u,y,z,w,h,dep):
                models.box(m,pt(u,y,z),(w,h,dep),yaw)
            low=min(ground(*a),floor,ground(*b))-.05
            face(wall,.025,low,width-.025,top,.045)
            sign_y=min(floor+2.53,top-.22)
            box('am_stone',width/2,floor+.27,.074,width-.055,1.05,.13)
            bays=max(1,min(8,round((width-.45)/2.1)))
            span=(width-.32)/bays
            for j in range(bays):
                u=.16+(j+.5)*span
                y=ground(*(a+t*u))+.29
                h=min(y+2.26,sign_y-.14)-y
                if h<1.65: continue
                w=min(1.94,span*.86)
                portal = commercial and j==portal_index and (bays>1 or seed%4==0)
                shopfront_bay(models, pt, face, box, trim, u, y, h, w, sign_y,
                              portal=portal, lit=not portal and (seed+j)%3==0,
                              awning=not portal and (seed+j)%3==1)
                level=0
                while floor+4.15+level*2.93+1.04<top:
                    wy=floor+4.15+level*2.93
                    ww=min(1.13,span*.60)
                    gallery=(seed//29+j)%7==0 and width>4
                    if commercial: gallery=(seed//29+j)%5==0 and width>4 and level<3
                    frame='am_white' if gallery or (seed%3==0) else trim
                    box(frame,u,wy,.106,ww+.17,2.19,.13)
                    face('am_window',u-ww/2,wy-1.03,u+ww/2,wy+1.03,.175)
                    if gallery:
                        box(frame,u,wy,.30,ww+.24,2.28,.39)
                        face('am_window',u-ww/2,wy-.98,u+ww/2,wy+.98,.498)
                    outer=.51 if gallery else .187
                    box(frame,u,wy,outer,.055,2.04,.041)
                    box(frame,u,wy+.31,outer,ww,.057,.041)
                    if not gallery and (seed+j+level)%4!=0:
                        bw=min(span*.80,ww+.41)
                        box('am_stone',u,wy-1.10,.34,bw+.07,.13,.58)
                        box('am_iron',u,wy-.19,.61,bw,.052,.055)
                        for bar in np.linspace(-bw*.47,bw*.47,7):
                            box('am_iron',u+bar,wy-.64,.61,.022,.88,.027)
                    level+=1
            box('am_stone',width/2,top-.035,.085,width-.04,.12,.17)
            count[k]+=1
    print('street-facing walls',count)
    return models


def pavement(lanes, parts, ground):
    bounds=(5.70,10.5,6.5)
    # Two pedestrian lanes and light stone margins behind the upper street's existing sidewalks.
    walls=unary_union([poly for part,poly,_ in parts if part['height_m']>1.0]).buffer(-.075)
    mesh=Mesh(); collision=Mesh()
    zones=[lane.buffer(w,cap_style=2,join_style=2) for lane,w in zip(lanes,bounds)]
    upper=zones[1].difference(lanes[1].buffer(2.95,cap_style=2,join_style=2))
    paths=zones[0].union(zones[2]).difference(walls)
    for geom,mat in ((paths,'am_pave'),(upper.difference(paths).difference(walls),'am_side')):
        for x in range(-347,-197,5):
            for z in range(-200,-60,5):
                for cell in (Polygon([(x,z),(x+5,z),(x+5,z+5)]),Polygon([(x,z),(x+5,z+5),(x,z+5)])):
                    poly=geom.intersection(cell)
                    for tr in constrained_delaunay_triangles(poly).geoms:
                        xz=list(tr.exterior.coords)[:3]
                        coords=[(x-ORIGIN[0],ground(x,z)+.375,z-ORIGIN[1]) for x,z in xz]
                        uv=[((x+.41*z)/1.6,(z-.41*x)/1.6) for x,z in xz]
                        mesh.face(mat,coords,uv,normal=(0,1,0))
                        collision.face('physics',coords,normal=(0,1,0))
    im=Image.new('RGB',(128,128)); draw=ImageDraw.Draw(im)
    rng=np.random.default_rng(426)
    for row in range(8):
        for col in range(-1,8):
            x=col*32+16*(row%2); y=row*16; v=int(rng.integers(132,161))
            draw.rectangle((x,y,x+31,y+15),fill=(106,102,96))
            draw.rectangle((x+1,y+1,x+30,y+14),fill=(v+5,v+2,v-2))
    return mesh,collision,im


def main():
    lanes=corridors(); ground=terrain(); parts=[]
    limit=unary_union([lane.buffer(15) for lane in lanes])
    for b in read(CHUNK/'buildings_and_pois.json')['buildings']:
        for p in b['parts']:
            if p.get('is_ground_or_courtyard') or len(p.get('outer_ring_local',[]))<3: continue
            geom=Polygon(np.asarray(p['outer_ring_local'])+[-442,-310])
            if not geom.is_valid: geom=geom.buffer(0)
            for poly in ([geom] if geom.geom_type=='Polygon' else geom.geoms):
                if poly.intersects(limit): parts.append((p,poly,b['ref_catastro']))
    # Processed centerlines are also chunk-local.
    out=ROOT/ASSET_DIR; out.mkdir(parents=True,exist_ok=True)
    pav,coll,img=pavement(lanes,parts,ground)
    names=['arrabal_pavimento','arrabal_pavimento_colision']
    for name,mesh in zip(names,(pav,coll)):
        glb(out/f'{name}.glb',mesh,{'am_tiles':img},name)
    catalog=ROOT/'assets/biblioteca/catalogo/indice.json'; ci=read(catalog)
    ci['recursos']['modelos'].pop('arrabal_fachadas',None)
    (out/'arrabal_fachadas.glb').unlink(missing_ok=True)
    for name in names: ci['recursos']['modelos'][name]=f'{ASSET_DIR}/{name}.glb'
    write(catalog,ci)
    zi_path=ROOT/'assets/mapa/indice_zonas.json'; zi=read(zi_path)
    if REL not in zi['zonas']: zi['zonas'].append(REL); zi_path.write_text(json.dumps(zi, ensure_ascii=False, indent=2)+'\n')
    zone=ROOT/'assets/mapa/zonas'/REL; zone.mkdir(parents=True,exist_ok=True)
    write(zone/'zona.json',{'id':REL,'nombre':'El Arrabal y la Calle del Medio','activa':True,'version':1})
    entries=[dict(id=names[0],asset_id=names[0],pos_xz=ORIGIN.tolist(),snap_to_ground=False,collision_asset_id=names[1],collision_layer=2)]
    write(zone/'objetos.json',{'items':entries})


if __name__=='__main__': main()
