"""Cabo Mayor west: classify photographed limestone; generate a waterline atlas and ledges."""
from __future__ import annotations

import json

import contourpy
import numpy as np
from PIL import Image
from scipy.ndimage import distance_transform_edt, gaussian_filter1d
from shapely import contains_xy, distance, points, union_all
from shapely.affinity import affine_transform
from shapely.geometry import Point, Polygon, box, shape

import magdalena_rock_toe as ledge
from magdalena_foam import surface
from rocas_piquio import MATS, glb
from sardinero_shore import MATERIALS, ROOT

# IGN / PNOA, 1 m per pixel, upper-left (435242, 4816200), ETRS89 / UTM 30N.
REFERENCE_XZ = (50, -3760)
BOUNDS = (50, -3540, 1090, -3060)
STEP = .65
ZONE_ID = 'sardinero/lastras_cabo_mayor_oeste'
PREFIX = 'cabo_mayor_toe_'
# Exposed shelves seen on the ortho. No sea shadows or turf polygons.
LIMESTONE = [
 [(0,427),(33,416),(68,402),(99,407),(110,442),(101,458),(72,457),(47,475),(12,473),(0,478)],
 [(102,447),(131,436),(154,420),(172,420),(187,392),(210,383),(236,392),(249,411),(230,426),(212,424),(199,452),(181,462),(151,467),(126,485),(110,481)],
 [(220,414),(256,395),(282,405),(303,417),(322,422),(349,411),(381,411),(354,386),(376,375),(426,378),(435,393),(422,413),(413,442),(405,478),(381,498),(344,502),(320,506),(310,486),(272,476),(253,458),(222,453)],
 [(401,465),(435,455),(462,445),(489,418),(523,401),(538,410),(528,440),(544,459),(583,461),(596,448),(613,417),(637,407),(640,426),(626,467),(646,455),(667,437),(686,445),(696,475),(692,491),(664,497),(641,510),(618,527),(597,519),(572,506),(536,488),(498,499),(455,513),(420,513),(392,502)],
 [(717,515),(745,502),(773,487),(789,503),(805,526),(813,548),(808,561),(780,550),(755,540),(728,541),(721,555)],
 [(840,573),(860,563),(876,544),(888,539),(907,550),(920,554),(946,544),(979,527),(999,514),(1016,520),(1035,531),(1039,561),(1015,576),(983,582),(950,588),(926,605),(877,602),(855,591)],
]


def keepouts(domain):
    # Explicit Faro reservation plus existing street/path/building footprints.
    keep = [Point(874.5, -3141).buffer(53)]
    for layer in ('calles_osm', 'peatonal_osm', 'edificios_catastro'):
        root = json.loads((ROOT/'datos_reales/vectorial'/f'{layer}.geojson').read_text())
        for row in root['features']:
            if not row['geometry']:
                continue
            g = affine_transform(shape(row['geometry']), [1, 0, 0, -1, -435192, 4812440])
            if not g.intersects(domain.buffer(15)):
                continue
            p = row['properties']; h = p.get('highway')
            if layer == 'edificios_catastro': keep.append(g.buffer(10))
            elif h and h not in ('crossing', 'traffic_signals', 'stop'):
                keep.append(g.buffer(7 if h in ('footway','steps','track','path','cycleway') else 12))
            elif p.get('leisure') in ('playground','pitch','garden') or p.get('natural') in ('beach','sand'):
                keep.append(g.buffer(7))
    return union_all(keep)


def ranges(line, allowed, keep):
    dist = np.r_[0, np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
    t = np.arange(0, dist[-1], 1.7)
    if len(t) < 8:
        return
    path = gaussian_filter1d(np.column_stack([np.interp(t,dist,line[:,i]) for i in (0,1)]), 1.05, axis=0, mode='nearest')
    tangent = np.gradient(path, axis=0)
    tangent /= np.maximum(np.linalg.norm(tangent,axis=1,keepdims=True), 1e-6)
    normals = tangent[:,[1,0]]*[-1,1]
    q = points(path)
    safe = (distance(allowed,q) < 8) & (distance(keep,q) > 5)
    for i in np.flatnonzero(safe):
        h1,h2 = [ledge.terrain_height(*v)[0] for v in (path[i]+normals[i]*2.5,path[i]-normals[i]*2.5)]
        if not np.all(np.isfinite([h1,h2])) or max(h1,h2) < .10:
            safe[i] = False
        elif h2 > h1:
            normals[i] *= -1
    runs = np.flatnonzero(np.diff(np.r_[False,safe,False]))
    for a,b in zip(runs[::2],runs[1::2]):
        for start in range(a,b,27):
            end = min(b,start+27)
            if end - start >= 6:
                yield path[start:end], normals[start:end]


def apply_shelves(height, xx, zz, faces):
    for a,b,c in faces:
        xy = np.array([a,b,c])
        ix = np.searchsorted(xx, [xy[:,0].min(),xy[:,0].max()])
        iz = np.searchsorted(zz, [xy[:,2].min(),xy[:,2].max()])
        cell = height[iz[0]:iz[1],ix[0]:ix[1]]
        if not cell.size:
            continue
        x,z = np.meshgrid(xx[ix[0]:ix[1]]-a[0],zz[iz[0]:iz[1]]-a[2])
        b,c = b-a,c-a
        det = b[0]*c[2]-b[2]*c[0]
        if abs(det) < 1e-8:
            continue
        u,v = (x*c[2]-z*c[0])/det,(z*b[0]-x*b[2])/det
        m = (u>=0)&(v>=0)&(u+v<=1)&(a[1]+u*b[1]+v*c[1]>=0)
        cell[m] = np.maximum(cell[m], (a[1]+u*b[1]+v*c[1])[m])


def main():
    x0,z0,x1,z1=BOUNDS
    domain=box(*BOUNDS)
    good=union_all([Polygon([(u+REFERENCE_XZ[0],v+REFERENCE_XZ[1]) for u,v in ring]).buffer(0) for ring in LIMESTONE])
    keep=keepouts(domain)
    safe_rock=good.difference(keep)
    nx,nz=round((x1-x0)/STEP),round((z1-z0)/STEP)
    sx,sz=(x1-x0)/nx,(z1-z0)/nz
    xx,zz=x0+(np.arange(nx)+.5)*sx,z0+(np.arange(nz)+.5)*sz
    h=surface(xx,zz)
    lines=contourpy.contour_generator(x=xx,y=zz,z=np.ma.masked_invalid(h)).lines(.025)
    model_path=ROOT/'assets/biblioteca/local'/ZONE_ID
    zone_path=ROOT/'assets/mapa/zonas'/ZONE_ID
    model_path.mkdir(parents=True,exist_ok=True);zone_path.mkdir(parents=True,exist_ok=True)
    index=ROOT/'assets/biblioteca/catalogo/indice.json'; catalog=json.loads(index.read_text()); models=catalog['recursos']['modelos']
    old={key for key in models if key.startswith(PREFIX)}
    MATS.update(wet=((.108,.111,.108),.51),fissure=((.155,.158,.148),.77),ash=((.192,.194,.181),.81),high=((.218,.222,.204),.85))
    items=[]; tri_count=0; length=0.; all_faces=[]
    for line in lines:
        if len(line)<22:
            continue
        for path,left in ranges(line,safe_rock,keep):
            mid=path[len(path)//2]; origin=np.array([mid[0],0.,mid[1]])
            geom,fps=ledge.mesh(path,left,keep,origin)
            if not geom:
                continue
            faces=np.concatenate(list(geom.values()))
            if len(faces)<25 or not np.isfinite(faces).all() or keep.intersects(union_all(fps)):
                continue
            absolute=faces+origin
            center=absolute.mean(axis=1)
            if sum(y>max(.16,ledge.terrain_height(x,z)[0]+.16) for x,y,z in center)<9:
                continue
            name=f'{PREFIX}{len(items):03d}'
            for key,data in ((name,geom),(name+'_colision',{'colision':faces})):
                p=model_path/(key+'.glb')
                glb(p,data,colors=ledge.damp_colors(geom,origin) if key==name else None)
                models[key]=p.relative_to(ROOT).as_posix();old.discard(key)
            items.append(dict(id=name,asset_id=name,pos_xz=mid.tolist(),snap_to_ground=False,collision_asset_id=name+'_colision',collision_layer=4))
            length+=np.linalg.norm(np.diff(path,axis=0),axis=1).sum();tri_count+=len(faces);all_faces.extend(absolute)
    assert 7 <= len(items) <= 75 and 700 < tri_count < 18000
    for key in old: (ROOT/models.pop(key)).unlink(missing_ok=True)
    index.write_text(json.dumps(catalog,ensure_ascii=False,indent=1)+'\n')
    (zone_path/'zona.json').write_text(json.dumps(dict(id=ZONE_ID,nombre='Lastras de Cabo Mayor oeste',activa=True,version=1),ensure_ascii=False,indent=2)+'\n')
    (zone_path/'objetos.json').write_text(json.dumps(dict(items=items),ensure_ascii=False,indent=1)+'\n')

    px,pz=np.meshgrid(xx,zz)
    pts=points(px,pz)
    signed=np.where(contains_xy(safe_rock,px,pz),1.,-1.) * distance(safe_rock.boundary,pts)
    clearance=np.clip(distance(keep,pts)/8,0,1)
    rock=np.clip((signed+3)/9,0,1)*clearance
    # These polygons are PNOA exposures, not today's tide. Reach the game
    # waterline across a small measured horizontal offset, only at the toe.
    toe=np.clip((23-distance(safe_rock,pts))/12,0,1)*np.clip((7.0-h)/5.,0,1)
    rock=np.maximum(rock,np.nan_to_num(toe)*clearance)
    edges=np.minimum(np.minimum(px-x0,x1-px),np.minimum(pz-z0,z1-pz))
    fade=np.clip(edges/17,0,1)
    apply_shelves(h,xx,zz,all_faces)
    wet=np.isfinite(h)&(h<0.)
    d=distance_transform_edt(wet,sampling=(sz,sx))
    sel=wet&(d<8.)
    p=pts[sel]; band=np.clip((35-distance(safe_rock,p))/19,0,1)*np.clip(distance(keep,p)/8,0,1)
    atlas=np.zeros((*h.shape,3),np.uint8)
    atlas[:,:,0]=np.minimum(255,np.rint(d*25.5)).astype(np.uint8)
    atlas[:,:,1]=np.rint(rock*fade*255).astype(np.uint8)
    atlas[:,:,2][sel]=np.rint(band*fade[sel]*255).astype(np.uint8)
    assert int((atlas[:,:,1]>30).sum()) > 6000 and int((atlas[:,:,2]>30).sum()) > 700
    Image.fromarray(atlas).save(MATERIALS/'atlas-costa-cabo-mayor-oeste.png',optimize=True)
    print(f'{len(items)} sections, {tri_count} triangles, {length:.0f} m of fragmented shelf; bounds {BOUNDS}')

if __name__=='__main__':
    main()
