"""Rock ledges and two low breakwater remnants north of the Chiqui lookout.

PNOA EPSG:25830 436350,4814460,436560,4814720 (840x1040, north up).
The aerial delineates exposed rock, not a tide datum. Leave the existing water,
beach, paved surfaces, hotel and lookout unchanged. Photographs establish the
sedimentary strike and the broken masonry; do not recreate the lost breakwater.
"""
from functools import lru_cache
from itertools import pairwise
from math import cos, sin

import numpy as np
from PIL import Image
from shapely import Point, Polygon, constrained_delaunay_triangles, union_all
from shapely.geometry.polygon import orient

from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, ground, read
from mortera_iglesia import Mesh, MATS, glb, norm
from parque_vaca import forms, native

ZONE = 'sardinero/borde_rompeolas_chiqui'
MODEL = 'chiqui_estratos_y_rompeolas'
ORIGIN = np.array([1214., -2214.])
CHUNKS = ('c_31_16', 'c_32_16')
MATS.update({'rb_'+k: (rgb,.99,0,'rb_'+k) for k,rgb in
             [('cliff','cfbea4'),('wet','afa58e'),('masonry','a89c86')]})


def xy(points):
    return np.array([1158.,-2280.])+np.asarray(points)/4.


def poly(points):
    p = Polygon(xy(points)); assert p.is_valid
    return p


# Rock slope, and the two isolated exposed beds downslope, before the sand bars.
CLIFF = poly([(106,265),(136,246),(167,223),(192,200),(221,165),(257,127),
    (297,98),(344,71),(402,42),(442,26),(478,14),(489,20),(484,29),
    (468,42),(442,53),(424,64),(405,77),(369,89),(352,114),(319,138),
    (292,158),(262,171),(244,190),(211,204),(185,223),(165,231),(143,248),(115,269)])
BEDS = [poly(q) for q in [
 [(168,239),(203,218),(237,196),(275,176),(303,166),(338,146),(365,139),
  (370,148),(354,158),(315,179),(291,186),(258,207),(225,214),(199,231),(175,246)],
 [(184,380),(213,365),(243,350),(270,340),(298,326),(321,314),(333,314),
  (329,323),(306,335),(278,348),(250,362),(220,377),(200,383),(186,389)],
]]
# Only the two standing islands at the west end of the ruin. No continuous beam.
REMAINS = [poly(q) for q in [
 [(151,333),(163,329),(168,333),(167,346),(162,352),(156,350),(158,342)],
 [(157,355),(164,354),(162,366),(154,373),(151,372),(153,365)],
]]


def images():
    rng = np.random.default_rng(1809)
    y,x = np.indices((512,512)); out = {}
    for key in ('cliff','wet','masonry'):
        grain = rng.normal(0,6,x.shape) + 3*sin(.4)*np.sin(x*.14+y*.29)
        if key=='masonry':
            row = y//64; col = ((x+35*(row%2))//102)%5
            edge = ((x+35*(row%2))%102<3) | (y%64<4)
            vals = 220 + rng.normal(0,7,(8,5))[row,col] + grain - 35*edge
        else:
            z = y + 3*np.sin(2*np.pi*x/512) + 2*np.sin(2*np.pi*x/128+2*np.pi*y/256)
            vals = (225 if key=='cliff' else 188) + grain + 8*np.cos(2*np.pi*z/64) - 27*(z%64<3) - 7*(z%32<4)
        out['rb_'+key] = Image.fromarray(np.clip(vals,0,255).astype(np.uint8)).convert('RGB')
    return out


def v(p,h): return (p[0]-ORIGIN[0], h, p[1]-ORIGIN[1])


def relief(mesh,col,shape,key,amp,flat=False):
    # Clip each original 5 m terrain triangle, then tessellate at 1 m. Both
    # layers follow the native surface; only proven exposed outcrop can rise.
    xmin,zmin,xmax,zmax=shape.bounds
    @lru_cache(maxsize=40000)
    def level(q):
        x,z=q; native_y=ground(x,z)
        taper=min(1.,shape.boundary.distance(Point(q))/.85)
        phase=(.46*x+z)*1.47
        rock=amp*(.60+.29*sin(phase)+.08*cos(x*.88+z*.73))
        if flat: rock*=min(1.,max(0.,(native_y+2.0)/1.85))
        return native_y+.034+taper*rock
    count=0
    for x in range(808+5*int((xmin-808)//5),int(xmax)+1,5):
        for z in range(-2560+5*int((zmin+2560)//5),int(zmax)+1,5):
            for cell in (Polygon([(x,z),(x+5,z),(x+5,z+5)]),Polygon([(x,z),(x+5,z+5),(x,z+5)])):
                clipped=cell.intersection(shape)
                if clipped.is_empty: continue
                for xx in range(x,x+5):
                    for zz in range(z,z+5):
                        sub=clipped.intersection(Polygon([(xx,zz),(xx+1,zz),(xx+1,zz+1),(xx,zz+1)]))
                        for piece in forms(sub):
                            for t in constrained_delaunay_triangles(piece).geoms:
                                q=list(t.exterior.coords)[:3]; h=[level(p) for p in q]
                                a=[v(p,y) for p,y in zip(q,h)]; n=np.cross(np.subtract(a[1],a[0]),np.subtract(a[2],a[0])); n=norm(n if n[1]>=0 else -n)
                                uv=[((px*.90-pz*.42)/7.3,(y*.38+.20*px+.41*pz)/3.0) for (px,pz),y in zip(q,h)]
                                visual=mesh.b['rb_'+key]; start=len(visual)
                                mesh.face('rb_'+key,a,uv,normal=n); col.face('physics',a,normal=n)
                                for i in range(start,len(visual)):
                                    vx,y,vz,*_,u,w=visual[i]; px,pz=vx+ORIGIN[0],vz+ORIGIN[1]
                                    def surf(x,z):
                                        return level((x,z)) if shape.covers(Point(x,z)) else ground(x,z)+.034
                                    d=.70; dx=surf(px+d,pz)-surf(px-d,pz); dz=surf(px,pz+d)-surf(px,pz-d)
                                    visual[i]=(vx,y,vz,*norm((-dx,2*d,-dz)),u,w)
                                count+=1
    return count


def remnant(mesh,col,p,i):
    ring=list(orient(p).exterior.coords); center0=np.array(p.centroid.coords[0]); hs=ground(*center0)
    def top(q): return max(hs+.22,1.9+i*.11+(q[1]-center0[1])*.083+.12*cos(q[0]*3.7+q[1]*2.3))
    def toe(q): return min(ground(*q)-.24,-.23)
    for a,b in pairwise(ring):
        dx,dz=np.subtract(b,a); n=norm((dz,0,-dx)); length=np.hypot(dx,dz)
        pts=[v(a,toe(a)),v(b,toe(b)),v(b,top(b)),v(a,top(a))]
        mesh.face('rb_masonry',pts,[(0,toe(a)/1.7),(length/2.1,toe(b)/1.7),(length/2.1,top(b)/1.7),(0,top(a)/1.7)],normal=n)
        col.face('physics',pts,normal=n)
    for t in constrained_delaunay_triangles(p).geoms:
        pts=[v(q,top(q)) for q in list(t.exterior.coords)[:3]]
        mesh.face('rb_masonry',pts,normal=(0,1,0)); col.face('physics',pts,normal=(0,1,0))


def install():
    native_parts=[]
    for chunk in CHUNKS:
        if (WORLD/chunk/'roads_mesh.bin').exists():
            road,_,walk=native(chunk); native_parts.extend([road,walk])
    safe=union_all(native_parts).buffer(.85)
    mesh,col=Mesh(),Mesh()
    patches = [(CLIFF,'cliff',.58,False),*((p,'wet',.40,True) for p in BEDS)]
    for raw,k,a,f in patches:
        cut=raw.difference(safe); assert cut.area>.65*raw.area
        print(k, round(cut.area), 'm²', relief(mesh,col,cut,k,a,f), 'triangles')
    for i,p in enumerate(REMAINS):
        assert not p.intersects(safe) and not any(p.intersects(r) for r in [CLIFF,*BEDS])
        remnant(mesh,col,p,i)
    asset=f'assets/biblioteca/local/{ZONE}/modelos'; out=ROOT/asset; out.mkdir(parents=True,exist_ok=True)
    textures=images(); models={MODEL:mesh,MODEL+'_col':col}
    for k,m in models.items(): glb(out/f'{k}.glb',m,textures,k)
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Estratos y restos del rompeolas del Chiqui',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=MODEL,asset_id=MODEL,pos_xz=ORIGIN.tolist(),snap_to_ground=False,
        collision_asset_id=MODEL+'_col',collision_layer=4)]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; doc=read(p)
    doc['recursos']['modelos'].update({k:f'{asset}/{k}.glb' for k in models}); save(p,doc,1)
    p=ROOT/'assets/mapa/indice_zonas.json'; doc=read(p)
    if ZONE not in doc['zonas']:
        doc['zonas'].append(ZONE); save(p,doc)


if __name__=='__main__': install()
