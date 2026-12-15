"""Complete the missing north edge of the El Camello promenade.

PNOA / IGN August 2023, ETRS89 / UTM 30N, 436812,4812990,437592,4813690;
OSM 724749833, matched to its generated pedestrian mesh. The historical and
2025 promenade photographs establish the rail, flush cap and masonry facing.
Preserves the existing south railing, road, pedestrian triangles and sand.
"""
from __future__ import annotations
import json
import struct
import sys
import tempfile
from itertools import pairwise

import numpy as np
from shapely import LineString, Point, Polygon, STRtree, set_precision, union_all
from shapely.ops import substring, nearest_points

from hernan_cortes import ROOT, WORLD, center, ground, read
from biblioteca_central import Mesh, glb
from PIL import Image
from parque_vaca import native, triangles


sys.path.insert(0, str(ROOT/'pipeline'/'materiales'))
from canon import DRESSED_STONE, STONE, texture

CID='c_33_13'
ZONE='sardinero/el_camello'
ID='camello_muro_paseo_norte'
ANCHOR=np.array([1930.,-978.])
# Existing commissioned rail starts here. Keep one shared post. Preserve the
# original positions to the south, including the promenade material override.
JOIN=np.array([1978.76,-904.34])
MATS={
    'sillar':('9f9988',.98,0,'sillar'), 'zocalo':('726e54',.98,0,'sillar'),
    'remate':('ffffff',.88,0,'cenefa'), 'albardilla':('bdb5a4',.94,0,'remate'), 'physics':('ffffff',1.,0,None),
}


def surfaces(roads):
    path=WORLD/CID
    if roads:
        raw=(path/'roads_mesh.bin').read_bytes()
        assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
        off=12
        for i in range(4):
            nv,ni=struct.unpack_from('<II',raw,off);off+=8
            verts=np.frombuffer(raw,'<f4',nv*3,off).reshape(-1,3).astype(float)
            verts[:,[0,2]]+=center(CID)
            idx=np.frombuffer(raw,'<i4',ni,off+40*nv).reshape(-1,3)
            off+=40*nv+4*ni
            if i<3:
                yield from verts[idx]
        assert off==len(raw)
    else:
        raw=(path/'pedestrian_mesh.bin').read_bytes()
        magic,ver,_,nv,ni=struct.unpack_from('<4sIIII',raw)
        assert magic==b'GTAP' and ver>=2
        verts=np.frombuffer(raw,'<f4',nv*3,20).reshape(-1,3).astype(float)
        verts[:,[0,2]]+=center(CID)
        idx=np.frombuffer(raw,'<i4',ni,20+40*nv).reshape(-1,3)
        yield from verts[idx]


def surface_sampler(roads=False):
    polygons, planes=[],[]
    for t in surfaces(roads):
        xz=t[:,[0,2]]
        if xz[:,0].max()<1850 or xz[:,0].min()>2018 or xz[:,1].max()<-1060 or xz[:,1].min()>-858:
            continue
        p=Polygon(xz)
        if p.area<1e-6:continue
        polygons.append(p)
        planes.append(np.linalg.solve(np.column_stack((xz-ANCHOR,np.ones(3))),t[:,1]))
    tree=STRtree(polygons)
    def value(xz,nearest=False):
        p=Point(xz)
        if nearest:
            i=tree.nearest(p); q=np.asarray(nearest_points(polygons[i],p)[0].coords[0]);
            return float(planes[i]@np.r_[q-ANCHOR,1]),p.distance(polygons[i])
        candidates=[float(planes[i]@np.r_[xz-ANCHOR,1]) for i in tree.query(p,predicate='intersects')]
        return max(candidates) if candidates else None
    return value


def alignment():
    d=read(WORLD/CID/'pedestrian_zones.json')
    row=next(w for w in d['walkways'] if w['osm_id']=='724749833')
    road=LineString(np.array(row['points_local'])[:,[0,2]]+center(CID))
    # North corner is a non-walkable seaward edge. The cut starts by the
    # exposed bend, outside the westward continuation to La Concha.
    start=road.project(Point(1867.0,-1037.9))
    road=substring(road,start,road.length)
    rail=road.offset_curve(-2.40,join_style=2).simplify(.115)
    points=np.asarray(rail.coords)
    assert np.linalg.norm(points[-1]-JOIN)<.30
    points[-1]=JOIN
    assert len(points)>=10 and 175<LineString(points).length<198
    # Divide long straight runs at a believable double-span cadence; retain
    # the PNOA corner breaks and exactly one shared post with the south run.
    dense=[points[0]]
    for a,b in pairwise(points):
        for t in np.linspace(0.,1.,max(1,round(np.linalg.norm(b-a)/6.72))+1)[1:]:
            dense.append(a+(b-a)*t)
    return road,np.asarray(dense)


def world(p,h):return (p[0]-ANCHOR[0],h,p[1]-ANCHOR[1])


def build(uv_at=None):
    path,axis=alignment()
    rail=LineString(axis)
    paving=surface_sampler(); roadway=surface_sampler(roads=True)
    surf=[]
    for p in axis:
        on=path.interpolate(path.project(Point(p)))
        q=np.asarray(on.coords[0]); y=paving(q)
        assert y is not None, q
        surf.append(y+.018)
    # Use the height at the original endpoint for a smooth tie to the old span.
    surf[-1]=max(ground(*JOIN),surf[-1]-.10)
    assert max(abs(np.diff(surf)))<.72 and 4.8<min(surf)<=max(surf)<7.4
    road,mark,ped=native(CID)
    occupied=union_all([road,mark,ped])
    # Mitered shore face, slightly forward of the low modular pretil. The walk
    # substrate is only the strip outside native vehicular and pedestrian faces.
    d=np.diff(axis,axis=0);d/=np.linalg.norm(d,axis=1)[:,None]
    n=np.column_stack((d[:,1],-d[:,0]))
    bis=n[1:]+n[:-1];bis/=np.linalg.norm(bis,axis=1)[:,None]
    shift=np.vstack((n[0],bis/np.maximum(.5,(bis*n[:-1]).sum(axis=1))[:,None],n[-1]))
    shore=axis+.22*shift
    shore[-1]=JOIN  # exact physical and visual connection to the curved terrace
    inland=np.asarray(path.offset_curve(-.64,join_style=2).coords)
    shell=Polygon([*shore,*inland[::-1]]).buffer(0)
    infill=set_precision(shell.difference(occupied.buffer(.00015)),.0001)
    # The paved strip meets the parking pavement in the street photo; the
    # green ribbon here was an unfilled gap between the two native meshes.
    # Stop against the actual east asphalt edge, not against the road axis.
    inner=path.offset_curve(5.5,join_style=2)
    repair=Polygon([*path.coords,*list(inner.coords)[::-1]]).buffer(0)
    curb_gap=set_precision(repair.difference(occupied.buffer(.00015)),.0001)
    curb_gap=set_precision(curb_gap.difference(infill),.0001)
    assert 1.<infill.area<320. and 5.<curb_gap.area<410.
    assert union_all([infill,curb_gap]).intersection(occupied).area<.0001
    m,c=Mesh(),Mesh()
    dist=np.r_[0.,np.cumsum(np.linalg.norm(np.diff(axis,axis=0),axis=1))]
    def surface_at(p):
        # Pad rides just outside the existing edge. Interpolate both near ends
        # and the coast side; do not create a separate walking plane over GTAP.
        h=float(np.interp(rail.project(Point(p)),dist,surf))
        gt,gd=paving(p,True)
        return h+(gt-h)*max(0.,1.-gd/.95) if gd<.95 else h
    # Fill the missing shoulder with a native-compatible walkable strip.
    def tri(mesh,key,v,hint,uv=None):
        # Compute normals from the quantized exported geometry. Avoid tiny
        # remainder triangles caused by snapping against a long native edge.
        v=np.round(np.asarray(v,dtype=float),5)
        for order in ((0,1,2),(0,2,3)) if len(v)==4 else ((0,1,2),):
            sub=v[list(order)];n=np.cross(sub[1]-sub[0],sub[2]-sub[0])
            if np.linalg.norm(n)<1e-5 or abs(float(n@hint))<1e-7:continue
            if n@hint<0:n=-n
            mesh.face(key,sub,[uv[i] for i in order] if uv is not None else None,normal=n)
    def inner_height(p):
        py,dp=paving(p,True); ry,dr=roadway(p,True)
        # Interpolate between the exact native GTAP and GTAR faces the strip joins.
        return (py*dr+ry*dp)/max(.001,dp+dr)+.003
    for shape,height in ((infill,surface_at),(curb_gap,inner_height)):
        for p in triangles(shape,1.3):
            vertices=[world(q,height(q)) for q in p]
            tri(m,'remate',vertices,(0,1,0),[uv_at(q) if uv_at else (q[0]*.77,q[1]*.77) for q in p])
            tri(c,'physics',vertices,(0,1,0))
    # Sloped foundation, vertical face with a narrow coping. One physical face
    # blocks the drop below the edge; a second thin face follows the railing.
    edge_len=0.
    for i,(a,b) in enumerate(pairwise(shore)):
        direction=(b-a)/np.linalg.norm(b-a); n=np.array([direction[1],-direction[0]])
        h0,h1=surf[i:i+2]; length=np.linalg.norm(b-a)
        lo0=min(h0-.48,ground(*(a+n*1.5))-.55);lo1=min(h1-.48,ground(*(b+n*1.5))-.55)
        # Seaward flare grounds the face at the toe, rather than a sheet across
        # the existing side slope. The cap remains below the modular railing.
        A,B=a+n*.34,b+n*.34
        for lo,hi,tag in ((0.,.39,'zocalo'),(.39,.91,'sillar'),(.91,1.,'albardilla')):
            def v(t,l):
                q=(a,b)[t]; Q=(A,B)[t]; low=(lo0,lo1)[t]; high=(h0,h1)[t]; return world(Q+(q-Q)*l,low+(high-low)*l)
            p=[v(0,lo),v(1,lo),v(1,hi),v(0,hi)]
            u=(edge_len/2.2,(edge_len+length)/2.2)
            tri(m,tag,p,(n[0],0,n[1]),[(u[j],p[k][1]/1.1) for k,j in enumerate((0,1,1,0))])
        # Same edge on both approach directions, without duplicate geometry.
        wall=[world(A,lo0),world(B,lo1),world(b,h1+.94),world(a,h0+.94)]
        tri(c,'physics',wall,(n[0],0,n[1]))
        edge_len+=length
    print('North edge',round(rail.length,2),'m; outside native surfaces',round(infill.area+curb_gap.area,2),'m²; paving range',round(min(surf),2),round(max(surf),2))
    return m,c,axis,surf,union_all([infill,curb_gap]),surface_at,inner_height,infill


def write_atomic(path,data):
    # The native workspace, imported game assets and QA snapshots may share an
    # inode. Replacing the destination, never truncating it, keeps them separate.
    with tempfile.NamedTemporaryFile(dir=path.parent,prefix='.'+path.name+'.',delete=False) as dst:
        dst.write(data)
        tmp=type(path)(dst.name)
    tmp.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o644)
    tmp.replace(path)


def atomic_glb(path,*args,**kwargs):
    with tempfile.TemporaryDirectory(dir=path.parent,prefix='.'+path.stem+'.') as stage:
        tmp=type(path)(stage)/path.name
        glb(tmp,*args,**kwargs)
        tmp.replace(path)


def save(path,data,indent=2):
    write_atomic(path,(json.dumps(data,ensure_ascii=False,indent=indent)+'\n').encode())


def install_north(uv_at=None):
    m,c,axis,surf,footprint,height,inner_height,outer=build(uv_at)
    store=ROOT/f'assets/biblioteca/local/{ZONE}/modelos';store.mkdir(parents=True,exist_ok=True)
    atomic_glb(store/(ID+'.glb'),m,{'sillar':texture(DRESSED_STONE),'remate':texture(STONE),'cenefa':cenefa_image()},ID,materials=MATS,filter_collapsed=True)
    atomic_glb(store/(ID+'_col.glb'),c,{},ID+'_col',materials=MATS,filter_collapsed=True)
    p=ROOT/'assets/biblioteca/catalogo/indice.json';j=read(p)
    for key in (ID,ID+'_col'):j['recursos']['modelos'][key]=str((store/(key+'.glb')).relative_to(ROOT))
    save(p,j,1)
    d=ROOT/f'assets/mapa/zonas/{ZONE}';p=d/'objetos.json';j=read(p)
    by=[o for o in j['items'] if o['id']!=ID];by.append(dict(id=ID,asset_id=ID,pos_xz=ANCHOR.tolist(),snap_to_ground=False,is_building=False,collision_asset_id=ID+'_col',collision_layer=4));j['items']=by;save(p,j)
    return axis,surf,footprint,height,inner_height,outer


def cenefa_image():
    path=ROOT/f'assets/biblioteca/local/{ZONE}/texturas/suelos/cenefa_el_camello/camello_cenefa_color_512x128.png'
    with Image.open(path) as im:
        return im.convert('RGB')

if __name__=='__main__':
    from camello_mirador import install
    install()
