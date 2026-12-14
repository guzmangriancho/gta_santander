"""Replace the surveyed Pereda promenade's false shore, east of Calderón."""
import argparse
import json
import math
import struct
import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter
from shapely import segmentize, union_all
from shapely.geometry import LineString, Point, Polygon, box

import muelle_calderon as west
from canon import DRESSED_STONE, texture
from mortera_iglesia import Mesh, glb
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import Terrain, clip_triangles, encode_chunks, split_glb

BASE='f2083220ed6f4fc3dccdda2aa1d9592507a76d49'
ID='pereda_cantil'
ZONE=f'centro/{ID}'
ROOT=west.ROOT
WORLD=west.CHUNK.parent
CENTERS={'c_29_11':np.array([58,0,190]), 'c_30_11':np.array([558,0,190])}
# Northern edge nests against existing GTAP/GTAR, preserving the roadside
# sidewalk and pedestrian crossings. Southern line follows the PNOA coping.
EDGE=[(26,47.94),(83.1,41.09),(101.08,38.93),(242.76,21.78),
      (242.44,17.44),(308,23.15),(323.71,25.17)]
INLAND=[(26,43),(32,32),(70,28.5),(120,23),(180,14),(232,7.4),
        (245,6.1),(269,5.4),(280,8),(292,13.7),(308,15),(323.71,16.6)]
DECK=Polygon(EDGE+INLAND[::-1]); assert DECK.is_valid
APPROACH=LineString(INLAND)
QUAY=LineString(EDGE)
WATER=Polygon(EDGE+[(323.71,46),(26,62)]); assert WATER.is_valid


def original(base,path):
    return subprocess.check_output(['git','show',f'{base}:{path.relative_to(ROOT)}'],cwd=ROOT)


def groups(path,magic,base):
    raw=original(base,path); sig,version,n=struct.unpack_from('<4sII',raw); assert sig==magic
    pos=12; out=[]
    for i in range(n):
        vc,ic=struct.unpack_from('<II',raw,pos);pos+=8
        v=np.frombuffer(raw,'<f4',vc*3,pos).reshape(-1,3);pos+=vc*12
        norm=np.frombuffer(raw,'<f4',vc*3,pos).reshape(-1,3);pos+=vc*12
        color=np.frombuffer(raw,'<f4',vc*4,pos).reshape(-1,4);pos+=vc*16
        idx=np.frombuffer(raw,'<u4',ic,pos).reshape(-1,3);pos+=ic*4
        out.append(np.c_[v,norm,color][idx].astype(float))
    assert pos==len(raw)
    return out


def footprint(faces, center):
    t=faces[:,:,:3]+center
    b=DECK.buffer(1).bounds
    t=t[(t[:,:,[0,2]].max(1)>=b[:2]).all(1)&(t[:,:,[0,2]].min(1)<=b[2:]).all(1)]
    p=[Polygon(q[:,[0,2]]) for q in t]
    return union_all([q for q in p if q.is_valid and q.area>1e-8],grid_size=.0001)


def replace_group(path,magic,version,group,center,raw,faces):
    tmp=path.with_suffix('.tmp'); encode_chunks(tmp,[faces],magic,version,center)
    payload=tmp.read_bytes()[12:]; tmp.unlink()
    start=12
    for k in range(group+1):
        vc,ic=struct.unpack_from('<II',raw,start); end=start+8+40*vc+4*ic
        if k!=group:start=end
    path.write_bytes(raw[:start]+payload+raw[end:])


def terrain_faces(d,center,base):
    t=Terrain(d/'terrain_mesh.bin',center)
    if d.name=='c_29_11':
        raw=original(base,d/'terrain_contour.bin')
        sig,v,n,k=struct.unpack_from('<4sIII',raw); assert (sig,v)==(b'GTCT',1)
        rows=np.c_[np.frombuffer(raw,'<f4',n*3,16).reshape(-1,3),np.frombuffer(raw,'<f4',n*3,16+n*12).reshape(-1,3)].astype(float)
        rows[:,:3]+=center
        return rows[np.frombuffer(raw,'<u4',k,16+24*n).reshape(-1,3)]
    r,c=np.mgrid[:100,:100]; a=(r*101+c).ravel()
    v,n=t.v.reshape(2,-1,3)
    return np.c_[v,n][np.vstack((np.c_[a,a+1,a+102],np.c_[a,a+102,a+101]))]


def grade(q):
    x,z=q
    p=Point(q); d=APPROACH.distance(p)
    src=TERRAINS['c_29_11' if x<=308 else 'c_30_11'].point(q)
    coast=float(np.interp(x,[26,38,95,198,245,270,308,324],[4.045,4.045,4.01,4.00,3.98,3.94,3.83,3.80]))
    blend=max(0,1-d/4.0)
    y=src*blend+coast*(1-blend)
    if x<30:
        w=1-(x-26)/4
        y=w*WEST_GRADE((26,z))+(1-w)*y
    return y


def geometry(deck, center):
    m,c=Mesh(),Mesh()
    anchor=center*np.array([1,0,1])
    def p(q,y):return (q[0]-anchor[0],y,q[1]-anchor[2])
    for x in range(int(deck.bounds[0]),int(np.ceil(deck.bounds[2])),2):
        for z in range(4,50,2):
            for f in triangles(deck.intersection(box(x,z,x+2,z+2))):
                pts=[p(q,grade(q)) for q in f]; uv=[(q[0]/2,q[1]/2) for q in f]
                m.face('mc_pavimento',pts,uv,(0,1,0));c.face('physics',pts,normal=(0,1,0))
    line=QUAY.intersection(box(anchor[0]-250,0,anchor[0]+250,60)); pts=list(segmentize(line,1.8).coords)
    run=QUAY.project(Point(pts[0]))
    for a,b in zip(pts,pts[1:]):
        da=np.subtract(b,a); length=np.linalg.norm(da); n=(-da[1],0,da[0]); ya,yb=grade(a),grade(b)
        for material,lo,hi in [('mc_zocalo',-.95,.57),('mc_silleria',.57,None),('mc_remate',None,None)]:
            a0,b0=(ya-.24,yb-.24) if lo is None else (lo,lo)
            a1,b1=(ya,yb) if lo is None else (ya-.24,yb-.24) if hi is None else (hi,hi)
            v=[p(a,a0),p(b,b0),p(b,b1),p(a,a1)]; u0,u1=run/3,(run+length)/3
            m.face(material,v,[(u0,a0/2.4),(u1,b0/2.4),(u1,b1/2.4),(u0,a1/2.4)],n)
        c.face('physics',[p(a,-.95),p(b,-.95),p(b,yb),p(a,ya)],normal=n);run+=length
    return m,c


def ez(x):
    """Seaward edge at x. Use the upper wall, not the aerial toe shadow."""
    profile=EDGE[:4] if x<242.44 else EDGE[4:]
    return float(np.interp(x,*zip(*profile)))


def instances(tramo):
    """Match the point stepping and yaw of the existing tramo renderer."""
    step=tramo['paso_m']
    for a,b in zip(tramo['puntos_xz'],tramo['puntos_xz'][1:]):
        delta=np.subtract(b,a); dist=np.linalg.norm(delta)
        if dist<.2:continue
        for d in np.arange(step*.5,dist-.15+1.e-7,step):
            x,z=a+delta*(d/dist)
            yield float(x),float(z),math.degrees(math.atan2(delta[0],delta[1]))


def update_existing(base,deck,cut):
    zone=ROOT/'assets/mapa/zonas/centro/puerto_chico'
    p=zone/'superficies.json'; sup=json.loads(original(base,p)); refined=[]
    for element in sup['items']:
        if element['id']!='paseo_muelle':refined.append(element);continue
        # Leave the original coating inland of the physical replacement.
        rem=Polygon(element['poligono_xz']).difference(cut.buffer(.04))
        for i,part in enumerate(rem.geoms if rem.geom_type=='MultiPolygon' else [rem]):
            if part.area<.1:continue
            assert not part.interiors
            refined.append(dict(element,id=f'paseo_muelle_resto_{i}',poligono_xz=[list(q) for q in part.exterior.coords[:-1]]))
    sup['items']=refined;west.save(p,sup,1)
    p=zone/'objetos.json'; obj=json.loads(original(base,p))
    for element in obj['items']:
        p0=Point(element['pos_xz'])
        if deck.buffer(-.14).covers(p0):
            element.update(snap_to_ground=False,y_offset=round(grade((p0.x,p0.y))+element.get('y_offset',0)-.014,4))
    p=zone/'tramos.json'; tracks=json.loads(original(base,p))
    ids={'norays_muelle','palmeras_paseo','farolas_paseo'}
    for track in tracks['items']:
        if track['id'] not in ids:continue
        tag=track['id']; model=track['conjunto']
        retained=[q for q in track['puntos_xz'] if q[0]<26]
        # Materialize just the replacements as objects with their actual
        # top-surface elevations, so a cold chunk/F5 cannot use the old DEM.
        for i,(x,z,az) in enumerate(instances(track)):
            if x<26:continue
            inner=float(np.interp(x,*zip(*INLAND)))
            if tag=='norays_muelle':
                if 238<x<245:continue # corner kept clear for Los Raqueros
                z=ez(x)-1.0
            elif tag=='palmeras_paseo':
                if x>216:continue # real plaza is open east of the tree line
                z=inner+.40*(ez(x)-inner)
            else:
                z=max(inner+.50,min(z,ez(x)-1.20))
            q=(round(x,3),round(z,3)); assert deck.buffer(-.25).covers(Point(q)),(tag,q)
            obj['items'].append(dict(id=f'{tag}_cantil_{i:02d}',asset_id=model,pos_xz=list(q),
                snap_to_ground=False,y_offset=round(grade(q)-.015,4),rot_deg=round(az,2)))
        # Preserve the pre-existing placements on all untouched western segments,
        # including the final one crossing the phase boundary when present.
        last=len(retained)
        if last<len(track['puntos_xz']):
            a,b=track['puntos_xz'][last-1:last+1]
            length=np.linalg.norm(np.subtract(b,a)); f=(26-a[0])/(b[0]-a[0]);
            if length*f>=track['paso_m']*.5+.15:
                retained.append([26,a[1]+f*(b[1]-a[1])])
        track['puntos_xz']=retained
    west.save(zone/'tramos.json',tracks,1);west.save(zone/'objetos.json',obj,1)


def install(base):
    store=ROOT/f'assets/biblioteca/local/{ZONE}/modelos'; store.mkdir(parents=True,exist_ok=True)
    placed=[]; models={}; decks={}; cuts={}; images={'baldosa':texture('comun/texturas/suelos/tex_baldosa/tex_baldosa_albedo.png'),'silleria':texture(DRESSED_STONE)}
    # Prefilter subpixel detail for an orthographic view over the full quay.
    tile=images['baldosa']; images['baldosa']=Image.blend(tile,tile.filter(ImageFilter.GaussianBlur(2.5)),.52)
    for dname,center in CENTERS.items():
        d=WORLD/dname
        window=box(center[0]-250,0,center[0]+250,70)
        roads=d/'roads_mesh.bin'; gtar=groups(roads,b'GTAR',base)
        protected=footprint(np.concatenate(gtar[:2]),center)
        deck=DECK.intersection(window).difference(protected)
        decks[dname]=deck
        # No sidewalk patch outside the new quay. Preserve the car deck,
        # markings, and pavement inland of the authored promenade seam.
        cut=deck.union(WATER.intersection(window)).difference(protected)
        cuts[dname]=cut
        for filename,magic,ver,k in [('roads_mesh.bin',b'GTAR',3,2),('pedestrian_mesh.bin',b'GTAP',2,0)]:
            target=d/filename; faces=groups(target,magic,base)[k]; faces[:,:,:3]+=center
            # Small upper crossing links are reserved by the landward seam.
            limited=cut.difference(APPROACH.buffer(.13))
            new=clip_triangles(faces,lambda f:limited if f[:,1].mean()<4.55 else None,limited)
            if np.array_equal(faces,new):
                target.write_bytes(original(base,target))
            else:
                replace_group(target,magic,ver,k,center,original(base,target),new)
        tf=terrain_faces(d,center,base)
        out=clip_triangles(tf,lambda f:cut if f[:,1].max()>-.12 else deck,cut)
        v,ii=np.unique(np.round(out.reshape(-1,6),6),axis=0,return_inverse=True); v[:,:3]-=center
        (d/'terrain_contour.bin').write_bytes(struct.pack('<4sIII',b'GTCT',1,len(v),ii.size)+v[:,:3].astype('<f4').tobytes()+v[:,3:].astype('<f4').tobytes()+ii.astype('<u4').tobytes())
        m,c=geometry(deck,center); aid=ID+'_'+dname
        for key,mesh,tex in [(aid,m,images),(aid+'_col',c,{})]:
            target=store/(key+'.glb');glb(target,mesh,tex,key)
            if tex:
                from pipeline.tunnels.mesh_io import GLB
                g=GLB(*split_glb(target.read_bytes()))
                g.d['samplers']=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]
                for tx in g.d['textures']:tx['sampler']=0
                g.save(target)
            models[key]=target.relative_to(ROOT).as_posix()
        # The model's local origin can be in the sea; its X coordinate
        # determines the same streaming owner as the baked terrain seam.
        placed.append(dict(id=aid,asset_id=aid,pos_xz=center[[0,2]].tolist(),snap_to_ground=False,collision_asset_id=aid+'_col',collision_layer=2))
        print(dname, 'deck',round(deck.area,2),'cut',round(cut.area,2),'native carriageway overlap',round(DECK.intersection(window).intersection(protected).area,5))
    update_existing(base, union_all(list(decks.values())), union_all(list(cuts.values())))
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    west.save(zone/'zona.json',dict(id=ZONE,nombre='Cantil de Pereda',activa=True,version=1));west.save(zone/'objetos.json',dict(items=placed))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';j=json.loads(p.read_text());j['recursos']['modelos'].update(models);west.save(p,j,1)
    p=ROOT/'assets/mapa/indice_zonas.json';j=json.loads(p.read_text());
    if ZONE not in j['zonas']:j['zonas'].append(ZONE);west.save(p,j)


if __name__=='__main__':
    cli=argparse.ArgumentParser();cli.add_argument('--from-ref',default=BASE);base=cli.parse_args().from_ref
    WEST_GRADE=west.Grade(west.source_surfaces()[1]); TERRAINS={k:Terrain(WORLD/k/'terrain_mesh.bin',c) for k,c in CENTERS.items()}; install(base)
