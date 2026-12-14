"""Bake a single pavement coverage atlas from real decks and validated ground coverage.

Legacy per-zone tile overlays contribute paint, not raised geometry. Their land
support is tested against the finished terrain (GTCT where present), so the
legacy outline cannot restore a cut in a harbor or tunnel.
"""
from __future__ import annotations

import argparse
from collections import defaultdict
from functools import lru_cache
import json
import math
from pathlib import Path
import struct

import numpy as np
from affine import Affine
from PIL import Image
from rasterio.features import rasterize
from shapely import STRtree, box, polygons
from shapely.geometry import LineString, Polygon

from .pavement_migrate import BASE
from .src.urban_boolean import _sample_chunk_hm_batch
from .tunnels.mesh_io import read_chunks

SIZE, HALO = 500, 6
CENTRO = (-900., -350., 630., 260.)


def q10(n):
    return math.floor(n*10 + .5)


def stable_area_id(osm, ring):
    q = np.asarray(ring)
    x,z = q.mean(axis=0)
    u,v = q.T
    a = abs(np.dot(u,np.roll(v,-1))-np.dot(v,np.roll(u,-1)))/2
    sig = f'{osm}|{q10(x)}|{q10(z)}|{q10(a)}|{len(ring)}'
    hash32=0x811c9dc5
    for b in sig.encode('ascii'):
        hash32=((hash32 ^ b)*0x01000193)&0xffffffff
    return f'plaza_{osm}_{hash32 & 0xffffff:06x}'


def known_areas(world, idx, names):
    result={}
    ids={k.split('_')[1] for k in names}
    for cell in idx['chunks']:
        f=world/cell['dir']/'pedestrian_zones.json'
        if not f.is_file(): continue
        for a in json.loads(f.read_text())['areas']:
            osm=str(a['osm_id'])
            if osm not in ids: continue
            origin=np.asarray(cell['center_world_xz'])
            outer = (np.asarray(a['outer_ring_local'])+origin).tolist()
            key=stable_area_id(osm,outer)
            if key in names:
                holes=[(np.asarray(h)+origin).tolist() for h in a.get('holes_local',[]) if len(h)>=3]
                result[key]=Polygon(outer,holes).buffer(0)
    if set(result)!=names:
        raise ValueError('Unresolved zone surfaces: '+', '.join(sorted(names-result.keys())))
    return result


def legacy_rules(root,world,idx):
    # A material override on an existing mesh (e.g. Cañadío or Camello) is not
    # a duplicate floating surface. Only fold the plain tile overlays.
    files={}
    names=set()
    for f in (root/'assets/mapa/zonas').rglob('superficies.json'):
        doc=json.loads(f.read_text()); selected=[]
        for rule in doc['items']:
            if rule.get('aplicacion')=='malla_peatonal' or rule.get('material')!='tex_baldosa': continue
            if rule.get('surface_id'):
                names.add(rule['surface_id'])
            if any(k in rule for k in ('poligono_xz','franja_puntos_xz','surface_id')):
                selected.append(rule)
        if selected:
            files[f]=(doc,selected)
    named=known_areas(world,idx,names)
    shapes=[]
    for f,(doc,sel) in files.items():
        for item in sel:
            if 'poligono_xz' in item: g=Polygon(item['poligono_xz']).buffer(0)
            elif 'franja_puntos_xz' in item: g=LineString(item['franja_puntos_xz']).buffer(float(item['ancho_m'])/2,cap_style='flat',join_style='round')
            else: g=named[item['surface_id']]
            shapes.append(g)
    return files,STRtree(shapes)


def physical_decks(world, idx):
    decks={}
    nz=idx['grid_size_x_y'][1]
    for c in idx['chunks']:
        p=world/c['dir']/'roads_mesh.bin'
        if not p.is_file():continue
        at=np.asarray(c['center_world_xz'])
        cell=decks.setdefault((c['cx'],nz-1-c['cy']),[[],[]])
        folder=p.parent
        hm=np.fromfile(folder/'terrain_heightmap.bin','<f4').reshape(101,101)
        for i,faces in enumerate(read_chunks(p,b'GTAR')[:3]):
            top=(faces[:,:,4]>.65).all(1) & (faces[:,:,1]>.15).all(1)
            palette=[[.20,.21,.24],[.26,.27,.30]] if i<2 else [[.73,.71,.67]]
            top &= np.logical_or.reduce([np.isclose(faces[:,:,6:9], rgb, atol=.002).all((1,2)) for rgb in palette])
            t=faces[top]
            if len(t):
                # Do not project bridges, tunnels, raised slabs or ramps onto
                # their underpasses as painted copies.
                points=t[:,:,[0,2]]+at
                original=_sample_chunk_hm_batch(hm,at[0]-250,at[1]-250,5.,points.reshape(-1,2)).reshape(-1,3)
                bias=.085 if i<2 else .235
                grade=(np.abs(t[:,:,1]-original-bias)<.16).all(1)
                xy=points[grade]
                if len(xy): cell[0 if i==2 else 1].append(xy)
    return decks



def draw(geoms, tf, shape=(512,512)):
    return rasterize(geoms,out_shape=shape,transform=tf,fill=0,default_value=255,dtype='uint8') if len(geoms) else np.zeros(shape,dtype='uint8')


def pack(root, src, out):
    world=root/'data/processed/world'; idx=json.loads((world/'world_index.json').read_text())
    files,legacy=legacy_rules(root,world,idx)
    decks=physical_decks(world,idx)
    big=np.asarray(Image.open(src/'atlas-centro-manzanas.png').convert('L'))
    nx,nz=idx['grid_size_x_y']; x0,z0,*_=idx['world_bounds_xz']; north={(c['cx'],nz-1-c['cy']):c for c in idx['chunks']}
    pages=out/'pavimento-mapa'; pages.mkdir(parents=True,exist_ok=True)

    @lru_cache(maxsize=12)
    def dry_land(i,j):
        c=north.get((i,j))
        if not c: return np.zeros((500,500),bool)
        folder=world/c['dir']; x,z=c['center_world_xz']; tf=Affine(1,0,x-250,0,1,z-250)
        contours=folder/'terrain_contour.bin'
        if contours.is_file():
            b=contours.read_bytes(); sig,ver,v,k=struct.unpack_from('<4sIII',b)
            assert (sig,ver)==(b'GTCT',1)
            xyz=np.frombuffer(b,'<f4',count=v*3,offset=16).reshape(v,3)
            inds=np.frombuffer(b,'<u4',count=k,offset=16+24*v).reshape(-1,3)
            faces=xyz[inds]; dry=faces[(faces[:,:,1]>.18).all(1)]
            return draw(polygons(dry[:,:,[0,2]]+[x,z]),tf,(500,500))>0
        h=np.fromfile(folder/'terrain_heightmap.bin','<f4').reshape(101,101)
        # Native terrain triangles use NW-SE diagonals, as in the 5m mesh.
        q=(np.arange(500)+.5)/5.; k=q.astype(int); w=q-k
        a,b=h[k[:,None],k],h[k[:,None],k+1]; c,d=h[(k+1)[:,None],k],h[(k+1)[:,None],k+1]
        s,t=w[None,:],w[:,None]
        return np.where(s>=t,a+s*(b-a)+t*(d-b),a+t*(c-a)+s*(d-c))>.18

    stats=defaultdict(int)
    for i,j in sorted(north):
        name=f'{i:02}_{j:02}.png'; past=src/'pavimento-mapa'/name
        x,z=x0+i*SIZE,z0+j*SIZE
        window=box(x-HALO,z-HALO,x+SIZE+HALO,z+SIZE+HALO)
        tf=Affine(1,0,x-HALO,0,1,z-HALO)
        axes=x-HALO+np.arange(512)+.5,z-HALO+np.arange(512)+.5
        eq=src/'manzanas-mapa'/name
        base=np.asarray(Image.open(eq).convert('L')).copy() if eq.exists() else np.zeros((512,512),np.uint8)
        px,pz=axes; u0,v0,u1,v1=CENTRO
        validx=(px>=u0)&(px<u1); validz=(pz>=v0)&(pz<v1)
        if validx.any() and validz.any():
            xx=np.clip(((px-u0)*big.shape[1]/(u1-u0)).astype(int),0,big.shape[1]-1)
            zz=np.clip(((pz-v0)*big.shape[0]/(v1-v0)).astype(int),0,big.shape[0]-1)
            valid=validz[:,None]&validx[None,:]; base[valid]=big[zz[:,None],xx][valid]
        if past.exists():
            rgb=np.asarray(Image.open(past).convert('RGB')).copy()
        else:
            rgb=np.zeros((512,512,3),np.uint8)
            rgb[:,:,0]=base
        min_x,min_z,max_x,max_z=window.bounds
        for channel in range(2):
            pieces=[]
            for u in range(i-1,i+2):
                for v in range(j-1,j+2):
                    for xy in decks.get((u,v),[[],[]])[channel]:
                        lo=xy.min(1); hi=xy.max(1)
                        mask=(lo[:,0]<max_x)&(hi[:,0]>min_x)&(lo[:,1]<max_z)&(hi[:,1]>min_z)
                        if mask.any():pieces.append(xy[mask])
            if pieces:
                mapped=draw(polygons(np.concatenate(pieces)),tf)
                stats[('sidewalk_px','road_px')[channel]]+=int(np.count_nonzero(mapped[6:-6,6:-6]))
                rgb[:,:,channel]=np.maximum(rgb[:,:,channel],mapped)
        ids=legacy.query(window,predicate='intersects')
        if len(ids):
            mask=draw(legacy.geometries[ids],tf)>0
            dry=np.zeros((512,512),bool)
            cuts=[(-1,slice(0,6),slice(494,500)),(0,slice(6,506),slice(0,500)),(1,slice(506,512),slice(0,6))]
            for dx,ox,ix in cuts:
                for dz,oz,iz in cuts:
                    dry[oz,ox]=dry_land(i+dx,j+dz)[iz,ix]
            here=mask&dry
            rgb[:,:,0][here]=255
            stats['legacy_supported_px']+=int(np.count_nonzero(here[6:-6,6:-6]))
            stats['legacy_rejected_px']+=int(np.count_nonzero((mask&~dry)[6:-6,6:-6]))
        # The paved walk and the road share an edge but not an overlapping finish.
        rgb[:,:,0] = np.minimum(rgb[:,:,0], 255-rgb[:,:,1])
        if rgb.any():
            Image.fromarray(rgb).save(pages/name,compress_level=3)
            stats['pages']+=1
    (pages/'unified.tres').write_text('[gd_resource type="Resource" format=3]\n\n[resource]\n')
    for path,(doc,sel) in files.items():
        # Keep the original overlay definitions in the same manifest for
        # traceability; runtime ignores these because the atlas now owns them.
        for rule in sel:rule['aplicacion']='atlas_suelo'
        target=out/path.relative_to(root); target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(json.dumps(doc,indent=1,ensure_ascii=False)+'\n')
    return dict(stats)


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('output',type=Path)
    p.add_argument('--root',type=Path,default=BASE)
    p.add_argument('--source',type=Path,required=True,
                   help='Original paving inputs before this bake (not the already merged game atlas).')
    args=p.parse_args()
    print(json.dumps(pack(args.root,args.source,args.output),indent=2,sort_keys=True))
