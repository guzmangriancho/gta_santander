"""Muelle de Calderón: replace the beach slope with the surveyed quay outline.

A GTCT cut is merged into the existing tunnel contour. GTAT and all other
chunks stay as they were. Low remnants of the former coastal paths are clipped only at the new quay.
"""
from __future__ import annotations
import argparse
import json
from pathlib import Path
import struct
import subprocess
import sys

import numpy as np
from shapely import STRtree, get_parts, polygons, segmentize, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import nearest_points

from bolera_mateo import save
from mortera_iglesia import MATS, Mesh, glb

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT), str(ROOT / 'pipeline/materiales')]
from canon import DRESSED_STONE, texture
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import GLB, Terrain, clip_triangles, encode_chunks, read_chunks, split_glb

BASE = 'bc519ccefe5c54067c188ee04256bb5fd3d851f1'
CHUNK = ROOT / 'data/processed/world/chunks/c_29_11'
CENTER = np.array((58, 0, 190))
ID = 'muelle_calderon'
ZONE = f'centro/{ID}'
ANCHOR = np.array((-64., 0, 78.))
STORE = f'assets/biblioteca/local/{ZONE}/modelos'
# Plan of the built edge, from PNOA EPSG:25830 and OSM 100542115. The
# western end follows the existing Jardines platform, not a second deck.
SEAWALL = [(-89.7,94.2),(-93.,82.),(-84.75,81.46),(-77.18,95.46),
    (-74.29,93.77),(-72.16,98.06),(-66.27,96.13),(-65.56,97.94),
    (-25.93,84.64),(-17.8,81.56),(-16.96,80.35),(-17.09,78.66),
    (-18.79,77.27),(-20.41,77.47),(-19.99,78.85),(-40.52,85.75),
    (-46.05,76.14),(-47.41,74.56),(-45.66,73.51),(-52.25,62.53),
    (-5.87,56.66),(-6.47,51.83),(7.43,50.17),(26.,47.94)]
INLAND = [(26.,43.),(5.,45.9),(-15.,47.1),(-40.,48.3),(-62.,52.),
    (-80.,57.),(-93.,63.),(-111.,76.),(-111.,92.)]
# Close the narrow junction into the retained Maura slab. The synthetic
# west end of its platform extends seaward of the surveyed line.
JOIN = Polygon([(-93,82),(-84.75,81.46),(-78.8,92.46),(-89.7,94.2)])
DECK = orient(Polygon(SEAWALL+INLAND).union(JOIN), sign=1.)
MATS.update({
    'mc_pavimento':('dad5cb',.90,0,'baldosa'),
    'mc_silleria':('a09887',.96,0,'silleria'),
    'mc_zocalo':('777262',.97,0,'silleria'),
    'mc_remate':('ccc5b7',.91,0,'silleria'),
})


def authored_park():
    """Visual counterpart of the original physical west platform."""
    path = ROOT/'assets/biblioteca/local/centro/pereda/modelos/jardines_geometria.glb'
    g = GLB(*split_glb(path.read_bytes()))
    n = next(n for n in g.d['nodes'] if n.get('name')=='paseo_gris')
    out=[]
    for p in g.d['meshes'][n['mesh']]['primitives']:
        v = g.read_attr(p['attributes']['POSITION'])+np.array([-255,4.04,194])
        out.extend(v[g.read_attr(p['indices']).reshape(-1,3)])
    return np.asarray(out)


def source_surfaces():
    gtap=read_chunks(CHUNK/'pedestrian_mesh.bin',b'GTAP')[0]
    gtar=read_chunks(CHUNK/'roads_mesh.bin',b'GTAR')[:3]
    usable=lambda t:t[(t[:,:,4].mean(1)>.4)&(t[:,:,1].mean(1)>2.8),:,:3]+CENTER
    road=np.concatenate([usable(x) for x in gtar[:2]])
    ped=np.concatenate((usable(gtar[2]),usable(gtap),authored_park()))
    return road,ped


def plan_union(t):
    a=t[:,:,[0,2]]; bbox=DECK.buffer(3).bounds
    a=a[(a.max(1)>=bbox[:2]).all(1)&(a.min(1)<=bbox[2:]).all(1)]
    p=polygons(a); p=[q for q in p if q.is_valid and q.area>1e-9]
    return union_all(p,grid_size=.0001)


class Grade:
    def __init__(self, t):
        self.terrain=Terrain(CHUNK/'terrain_mesh.bin',CENTER)
        self.t=[]; self.p=[]
        for f in t:
            xz=f[:,[0,2]]; p=Polygon(xz)
            if not p.is_valid or p.area<1.e-6 or not p.intersects(DECK.buffer(3)):
                continue
            self.t.append(np.linalg.solve(np.c_[xz,np.ones(3)],f[:,1])); self.p.append(p)
        self.tree=STRtree(self.p)
        self.back=LineString(INLAND)

    def __call__(self, q):
        x,z=q; p=Point(q)
        base=4.14 if x<-95 else 4.045
        # Preserve the pre-existing access level against the west and north
        # seams and exact native pedestrian borders, tapering outside them.
        blend=max(0.,1-self.back.distance(p)/2.6)
        y=(1-blend)*base+blend*self.terrain.point(q)
        if x<-94 and z>81: y=max(y,4.14-max(0.,x+105)*.012)
        for j in self.tree.query(p.buffer(1.6),predicate='intersects'):
            a=self.p[j]; d=a.distance(p)
            if d>1.6: continue
            w=nearest_points(p,a)[1]; h=self.t[j] @ [w.x,w.y,1.]
            # Preserve the platform. Very low native strips are existing
            # water landings; they do not drag down the main pedestrian deck.
            if 3.67<h<4.46:
                if d<.001: return h
                y=y+(h-y)*max(0,1-d/1.6)**3
        return float(y)


def build():
    road,ped=source_surfaces(); road_plan=plan_union(road); ped_plan=plan_union(ped)
    assert DECK.intersection(road_plan).area<.001
    kept=DECK.difference(road_plan.union(ped_plan)); grade=Grade(ped)
    graphics=Mesh(); collision=Mesh()
    def pt(q,h): return q[0]-ANCHOR[0],h,q[1]-ANCHOR[2]
    def deck_height(q): return grade(q)
    # Use the real sidewalk footprints for exclusion, and a shared 2.5 m
    # tessellation so a grade sample is shared by adjacent triangles.
    for x in range(-112,26,2):
        for z in range(42,100,2):
            cell=kept.intersection(box(x,z,x+2,z+2))
            for face in triangles(cell):
                pts=[pt(q,deck_height(q)) for q in face]
                uv=[(q[0]/2,q[1]/2) for q in face]
                graphics.face('mc_pavimento',pts,uv,(0,1,0))
                collision.face('physics',pts,normal=(0,1,0))
    # Vertical masonry (including return noses); no barrier on top of the
    # promenade. Continuous coping; darker lower courses near the waterline.
    seaward = [SEAWALL[0], (-78.8,92.46)] + SEAWALL[3:]
    line=list(segmentize(LineString(seaward),1.8).coords)
    run=0.
    for a,b in zip(line,line[1:]):
        da=np.subtract(b,a); span=np.linalg.norm(da); normal=(da[1],0,-da[0])
        mid=np.mean([a,b],axis=0)
        if DECK.contains(Point(mid+np.array([normal[0],normal[2]])*.001)): normal=tuple(-v for v in normal)
        ya,yb=deck_height(a),deck_height(b)
        for mat,lo,hi in [('mc_zocalo',-.95,.57),('mc_silleria',.57,None),('mc_remate',None,None)]:
            la,lb=(ya-.24,yb-.24) if lo is None else (lo,lo)
            ha,hb=((ya,yb) if lo is None else (ya-.24,yb-.24)) if hi is None else (hi,hi)
            pts=[pt(a,la),pt(b,lb),pt(b,hb),pt(a,ha)]
            uv=[(run/3,la/2.4),((run+span)/3,lb/2.4),((run+span)/3,hb/2.4),(run/3,ha/2.4)]
            graphics.face(mat,pts,uv,normal)
        collision.face('physics',[pt(a,-.95),pt(b,-.95),pt(b,yb),pt(a,ya)],normal=normal)
        run+=span
    print(f'Deck {DECK.area:.2f} m², original hardscape preserved {DECK.area-kept.area:.2f} m², cantil {run:.2f} m')
    return graphics,collision


def recut(base):
    target=CHUNK/'terrain_contour.bin'
    orig=subprocess.check_output(['git','show',f'{base}:{target.relative_to(ROOT)}'],cwd=ROOT)
    sig,ver,n,k=struct.unpack_from('<4sIII',orig); assert (sig,ver)==(b'GTCT',1)
    rows=np.c_[np.frombuffer(orig,'<f4',n*3,16).reshape(-1,3),np.frombuffer(orig,'<f4',n*3,16+n*12).reshape(-1,3)].astype(float)
    rows[:,:3]+=CENTER
    idx=np.frombuffer(orig,'<u4',k,16+n*24).reshape(-1,3); faces=rows[idx]
    # Cut under the built deck. Remove only the exposed natural slope in
    # the adjoining sea strip; do not extend past either end or west deck.
    # The north side of this polyline is land, even where the deck
    # ends before the inland road. Do not cut that terrain.
    land=Polygon(SEAWALL[1:]+[(26,-5),(-118,-5),(-118,94)])
    assert land.is_valid
    water=LineString(SEAWALL[1:]).buffer(10.5,cap_style='flat').difference(land)
    water=water.difference(LineString(INLAND+[SEAWALL[0],SEAWALL[1]]).buffer(.025)).difference(plan_union(authored_park()))
    # Positive Z is seaward, except around the inset berth, where the plan
    # sector is bounded explicitly so the cut cannot reach the road.
    water=water.intersection(Polygon([(-118,96),(-94,85),(-87,82),(-74,71),(-61,54),(-10,43),(26,43),
     (26,66),(3,73),(-7,99),(-118,123)]))
    # Keep neighboring native platform and asphalt, while the new
    # masonry occludes only the terrain that used to emerge at sea.
    water=water.difference(plan_union(np.concatenate(source_surfaces())))
    mask=DECK.union(water)
    output=clip_triangles(faces,lambda f:mask if f[:,1].max()>=-.1 else DECK,mask)
    assert len(output)>len(faces)*.92
    out,ii=np.unique(np.round(output.reshape(-1,6),6),axis=0,return_inverse=True)
    out[:,:3]-=CENTER
    target.write_bytes(struct.pack('<4sIII',b'GTCT',1,len(out),ii.size)+out[:,:3].astype('<f4').tobytes()+out[:,3:].astype('<f4').tobytes()+ii.astype('<u4').tobytes())
    print(f'GTCT polygon {mask.area:.2f} m²; tunnel contour source preserved outside that polygon')


def trim_native_paths(base):
    # Replace the low, terrain-following fragments around the cantil; keep
    # normal street sidewalks and keep the recorded carriageway untouched.
    # The lower access is a separate reconstruction, not these sloped strips.
    strip=LineString(SEAWALL[2:]).buffer(8,cap_style='flat')
    mask=strip.intersection(DECK.buffer(6)).difference(LineString(INLAND).buffer(.7))
    for filename,magic,ver,group in [('roads_mesh.bin',b'GTAR',3,2),('pedestrian_mesh.bin',b'GTAP',2,0)]:
        target=CHUNK/filename
        raw=subprocess.check_output(['git','show',f'{base}:{target.relative_to(ROOT)}'],cwd=ROOT)
        target.write_bytes(raw)
        group_faces=read_chunks(target,magic)[group]
        group_faces[:,:,:3]+=CENTER
        # GTAP contains high inland paths too, including the central street
        # sidewalk. Low faces near the replacement must not cut through it.
        new=clip_triangles(group_faces,lambda f:mask if f[:,1].mean()<3.92 else None,mask)
        scratch=target.with_suffix('.tmp')
        # Native encoding uses the original 10 attributes. Splice only the
        # changed group so roads, marks and other groups remain byte-identical.
        encode_chunks(scratch,[new],magic,ver,CENTER)
        payload=scratch.read_bytes()[12:]; scratch.unlink()
        start=12
        for k in range(group+1):
            vc,ic=struct.unpack_from('<II',raw,start); end=start+8+40*vc+4*ic
            if k!=group:start=end
        target.write_bytes(raw[:start]+payload+raw[end:])
        print(f'{filename} group {group}: {len(group_faces)} -> {len(new)} faces')


def trim_legacy_finish(base):
    # These two rules are visual coatings, not paths or physical sidewalks.
    # Keep the west part of the Maura ribbon and east part of paseo_muelle.
    target=ROOT/'assets/mapa/zonas/centro/puerto_chico/superficies.json'
    d=json.loads(subprocess.check_output(['git','show',f'{base}:{target.relative_to(ROOT)}'],cwd=ROOT))
    for item in d['items']:
        if item['id']=='muelle_maura':
            item['franja_puntos_xz']=[q for q in item['franja_puntos_xz'] if q[0]<-111]
        elif item['id']=='paseo_muelle':
            poly=Polygon(item['poligono_xz']); cropped=poly.intersection(box(26,0,350,150))
            assert cropped.geom_type=='Polygon'
            item['poligono_xz']=[list(q) for q in list(cropped.exterior.coords)[:-1]]
    save(target,d,1)


def install(base):
    trim_native_paths(base)
    trim_legacy_finish(base)
    graphics,collision=build(); store=ROOT/STORE;store.mkdir(parents=True,exist_ok=True)
    images={'baldosa':texture('comun/texturas/suelos/tex_baldosa/tex_baldosa_albedo.png'), 'silleria':texture(DRESSED_STONE)}
    glb(store/f'{ID}.glb',graphics,images,ID)
    glb(store/f'{ID}_col.glb',collision,{},ID+'_col')
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Muelle de Calderón',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=ID,asset_id=ID,pos_xz=ANCHOR[[0,2]].tolist(),snap_to_ground=False,collision_asset_id=ID+'_col',collision_layer=2)]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(p.read_text());d['recursos']['modelos'].update({name:f'{STORE}/{name}.glb' for name in (ID,ID+'_col')});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(p.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    recut(base)


if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--terrain-from',default=BASE)
    install(p.parse_args().terrain_from)
