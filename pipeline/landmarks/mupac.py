"""Nuevo MUPAC: exterior de concurso contrastado con fotos de obra, en metros del mapa."""
from __future__ import annotations
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from shapely import constrained_delaunay_triangles
from shapely.geometry import Point, Polygon, box
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import Mesh, MATS, glb

CHUNK = 'c_30_12'
ZONE = 'centro/mupac'
ANCHOR = np.array([400., 0., -205.])
ASSETS = ROOT / 'assets/biblioteca/local' / ZONE / 'modelos'
# Local parcel boundary, before clipping against the native street meshes.
PARCEL = Polygon([(365,-241),(370,-246),(434,-252),(435,-229),(436,-206),
                  (442,-184),(442,-163),(373,-168),(369,-176),(367,-197),(366,-213)])
MATS.update({
    'mupac_brick': ('d5d1c7',.95,0,'brick'), 'mupac_base': ('bdb9b1',.95,0,'brick'),
    'mupac_roof': ('bcb9ad',.91,0,'roof'),
    'mupac_metal': ('343c3c',.63,.18,None), 'mupac_coping': ('b6b5ae',.81,0,None),
    'mupac_brass': ('aa9569',.6,.13,None), 'mupac_pave': ('bcb9ad',.96,0,'pave'),
    'mupac_pave_dark': ('b1aca1',.96,0,'pave'), 'mupac_sign': ('ffffff',.95,0,'sign'),
})
for i, color in enumerate(('657977','728580','87958c','586f72','7d8d8a','53676a','969c8d','656f6c')):
    MATS[f'mupac_glass{i}'] = (color,.36,.14,None)
BRICK, BASE, ROOF, METAL = ('mupac_'+s for s in ('brick','base','roof','metal'))


def textures():
    rng = np.random.default_rng(23083)
    # Repeating light long-format brick, 16 courses per 1.6 m of height.
    arr = np.empty((512,512,3), dtype=np.int16)
    for j in range(16):
        for i in range(-1, 8):
            start = 73*i + (j%2)*36
            a,b = max(0,start),min(512,start+73)
            if b<=a: continue
            hue = int(rng.integers(-7,8))
            arr[j*32:(j+1)*32,a:b] = np.array([218,215,207])+hue
            if 0<=start<512: arr[j*32:(j+1)*32,start:start+2] = [200,197,190]
        arr[j*32:j*32+3] = [191,188,182]
        arr[j*32+3:j*32+5] += 10
    arr += rng.integers(-4,5,(512,512,1),dtype=np.int16)
    brick = Image.fromarray(arr.clip(0,255).astype('uint8')).filter(ImageFilter.GaussianBlur(2.6))
    roof = Image.fromarray(np.repeat(rng.integers(216,228,(128,128,1),dtype=np.uint8),3,axis=2))
    pave = Image.new('RGB',(256,256),(222,218,208)); d=ImageDraw.Draw(pave)
    for j in range(0,256,32):
        for i in range(-32,256,64):
            x=i+(32 if (j//32)%2 else 0); c=int(rng.integers(214,239))
            d.rectangle((x,j,x+62,j+30), fill=(c,c-4,c-10))
    sign=Image.new('RGB',(256,128),(34,41,41)); d=ImageDraw.Draw(sign)
    d.text((128,48),'MUPAC',font=ImageFont.truetype('DejaVuSans.ttf',43),fill='#edeae0',anchor='mm')
    d.text((128,88),'MUSEO DE PREHISTORIA',font=ImageFont.truetype('DejaVuSans.ttf',13),fill='#edeae0',anchor='mm')
    return dict(brick=brick,roof=roof,pave=pave,sign=sign)


def native_masks():
    """Take the actual baked GTAR and GTAP triangles, not buffered OSM axes."""
    folder = WORLD / CHUNK
    shift = center(CHUNK)
    bounds = box(*PARCEL.bounds).buffer(2)

    def tris(data, pos, vc, ic):
        verts=np.frombuffer(data,'<f4',vc*3,pos).reshape(-1,3)
        idx=np.frombuffer(data,'<u4',ic,pos+vc*40) if ic else np.arange(vc)
        xz=verts[:,[0,2]].astype(float)+shift
        rings=xz[idx.reshape(-1,3)]
        a,b,c,d=bounds.bounds
        for t in rings[(rings[:,:,0].max(axis=1)>=a)&(rings[:,:,0].min(axis=1)<=c)&
                       (rings[:,:,1].max(axis=1)>=b)&(rings[:,:,1].min(axis=1)<=d)]:
            p=Polygon(t)
            if p.area>1e-8: yield p

    data=(folder/'roads_mesh.bin').read_bytes()
    magic,ver,ng=struct.unpack_from('<4sII',data)
    assert (magic,ver)==(b'GTAR',3)
    masks=[]; pos=12
    for _ in range(ng):
        vc,ic=struct.unpack_from('<II',data,pos); pos+=8
        masks.append(unary_union(list(tris(data,pos,vc,ic))))
        pos+=vc*40+ic*4
    data=(folder/'pedestrian_mesh.bin').read_bytes()
    magic,ver,_,vc,ic=struct.unpack_from('<4sIIII',data)
    assert (magic,ver)==(b'GTAP',2)
    masks.append(unary_union(list(tris(data,20,vc,ic))))
    return masks


def put(mesh, mat, points, uv=None, n=None):
    mesh.face(mat,[tuple(np.array(p)-ANCHOR) for p in points],uv,normal=n)


def wall(mesh, mat, a, b, lo, hi, offset=0., uv=None):
    ax,az=a; bx,bz=b
    length=math.hypot(bx-ax,bz-az)
    nx,nz=(bz-az)/length,(ax-bx)/length
    ax+=offset*nx; bx+=offset*nx; az+=offset*nz; bz+=offset*nz
    l,r=lo if isinstance(lo,tuple) else (lo,lo)
    h,k=hi if isinstance(hi,tuple) else (hi,hi)
    if uv is None and mat in (BRICK,BASE):
        uv=[(0,l/1.6),(length/4.8,r/1.6),(length/4.8,k/1.6),(0,h/1.6)]
    put(mesh,mat,[(ax,l,az),(bx,r,bz),(bx,k,bz),(ax,h,az)],uv,(nx,0,nz))


def beam(mesh, mat, a,b,w,d=None):
    mesh.beam(mat,np.array(a)-ANCHOR,np.array(b)-ANCHOR,w,d)


def box3(mesh, mat, p,s):
    mesh.box_outward(mat,np.array(p)-ANCHOR,s)


def glazing(mesh,a,b,lo,hi, pitch=1.65, floor=3.22, doors=False):
    a,b=np.array(a),np.array(b); length=float(np.linalg.norm(b-a))
    p=lambda t: tuple(a+(b-a)*t)
    n=max(1,round(length/pitch)); levels=max(1,round((hi-lo)/floor))
    for j in range(levels):
        y0=lo+(hi-lo)*j/levels; y1=lo+(hi-lo)*(j+1)/levels
        for i in range(n):
            wall(mesh,f'mupac_glass{(i*7+j*5+i*j)%8}',p(i/n),p((i+1)/n),y0,y1,.024)
        wall(mesh,METAL,a,b,y0,y0+.075,.04)
        if not doors or j>0:
            wall(mesh,'mupac_glass5',a,b,y1-.36,y1-.07,.038)
        else:
            wall(mesh,'mupac_brass',p(.21),p(.79),y0+1.15,y0+1.19,.05)
    wall(mesh,METAL,a,b,hi-.08,hi,.04)
    for i in range(n+1):
        wall(mesh,METAL,p(max(0,i/n-.023/length)),p(min(1,i/n+.023/length)),lo,hi,.045)


def volume(vis, coll, ring, top, glass=None, base=6.0, roof=True):
    """Use a height function for each roof plane; exterior and collision share footprints."""
    poly=orient(Polygon(ring),1.0)
    assert poly.is_valid
    ls=list(poly.exterior.coords)
    glass=glass or {}
    for a,b in zip(ls,ls[1:]):
        hi=(top(*a),top(*b))
        wall(coll,'physics',a,b,base,hi)
        style=glass.get((a,b),glass.get((b,a)))
        if style:
            lo,tall=style
            wall(vis,BASE,a,b,base,lo)
            glazing(vis,a,b,lo,tall)
            if min(hi)>tall: wall(vis,BRICK,a,b,tall,hi)
        else:
            if base<11.15:
                wall(vis,BASE,a,b,base,11.15)
            wall(vis,BRICK,a,b,max(base,11.15),hi)
        if roof:
            beam(vis,'mupac_coping',(a[0],hi[0]+.01,a[1]),(b[0],hi[1]+.01,b[1]),.09,.13)
    for tri in constrained_delaunay_triangles(poly).geoms:
        points=[(x,top(x,z),z) for x,z in list(tri.exterior.coords)[:3]]
        top_face(vis, ROOF, points)
        top_face(coll,'physics',points)
    return poly


def bar(vis,coll,west,east,z0,z1,h,rise,window=False):
    """Each pair of sawteeth leans toward the bay. End walls fold in plan too."""
    t=.5*(z0+z1)
    a=(west+2.8,z0); b=(east,z0-1.2); c=(east-1.7,t); d=(west+.8,t)
    e=(east+.8,z1); f=(west-2.2,z1+1.)
    p=volume(vis,coll,[a,b,c,d],lambda x,z:h)
    q=volume(vis,coll,[d,c,e,f],lambda x,z:h+rise*(z-t)/(z1-t))
    if window:
        # Short curtain wall high on the southern face, without a fake interior.
        w,v=f,e
        a0=tuple(np.array(w)*.76+np.array(v)*.24)
        a1=tuple(np.array(w)*.52+np.array(v)*.48)
        glazing(vis,a1,a0,h-7.6,h-.70,pitch=2.05,floor=2.45)
    return p.union(q)


def top_face(mesh, mat, points, uv=None):
    normal=np.cross(np.subtract(points[1],points[0]),np.subtract(points[2],points[0]))
    put(mesh,mat,points,uv,normal if normal[1]>0 else -normal)


def plaza_height(x,z):
    # Match the native crossing landing (+0.23 m) near the Casimiro access.
    t=min(1.0,max(0.0,(min(z+206.,-195.-z))/2.0))
    t*=min(1.0,max(0.0,(381.-x)/4.0))
    return ground(x,z)+.092+.138*t


def paved(vis,coll,open_site):
    """Follow the same 5 m diagonals as GTAT. No floating paving across a street or dip."""
    for x in range(358,453,5):
        for z in range(-255,-155,5):
            for points in (((x,z),(x+5,z),(x+5,z+5)),((x,z),(x+5,z+5),(x,z+5))):
                part=open_site.intersection(Polygon(points))
                for p in getattr(part,'geoms',[part]):
                    if p.geom_type!='Polygon' or p.area < 1e-6: continue
                    for tri in constrained_delaunay_triangles(p).geoms:
                        xz=list(tri.exterior.coords)[:3]
                        xyz=[(x1,plaza_height(x1,z1),z1) for x1,z1 in xz]
                        uv=[(x1/3.2,z1/3.2) for x1,z1 in xz]
                        mat='mupac_pave_dark' if x>426 else 'mupac_pave'
                        top_face(vis,mat,xyz,uv)
                        top_face(coll,'physics',xyz)


def model():
    vis,coll=Mesh(),Mesh()
    # Lower public galleries to the south and taller stacked volumes to the north.
    mass=[bar(vis,coll,389,428,-172.8,-171.1,26.3,1.15,True),
          bar(vis,coll,380,428,-181.4,-175.5,29.5,1.45,True),
          bar(vis,coll,376.7,432,-196.4,-182.5,30.1,2.4),
          bar(vis,coll,376.3,431,-219.8,-204.5,34.8,2.8),
          bar(vis,coll,373,431,-233.9,-220.1,38.2,2.5)]
    # Recessed link and entry on Casimiro, with matching link on the uphill side.
    a,b,c,d=(381,-205.3),(429,-205.3),(429,-196.2),(381,-196.2)
    mass.append(volume(vis,coll,[a,b,c,d],lambda x,z:27.7,{(a,d):(8.45,27.56),(b,c):(13.25,27.56)}))
    # Office elevation on Canalejas: long curtain wall, opaque ends and recessed roof terrace.
    a,b,c,d=(374,-239.0),(430,-244.7),(431.5,-235.3),(375,-232.2)
    mass.append(volume(vis,coll,[a,b,c,d],lambda x,z:33.0,{(a,b):(11.4,32.75)}))
    # Setback clerestory, roof equipment and the north terrace parapet.
    a,b,c,d=(391,-236.3),(416,-238.6),(416.4,-230),(391.7,-229)
    mass.append(volume(vis,coll,[a,b,c,d],lambda x,z:37.8,{(a,b):(34.05,37.68)},base=32.99))
    beam(vis,METAL,(375,34.01,-239),(429.7,34.01,-244.55),.055)
    for t in np.linspace(0,1,29):
        x,z=375+54.7*t,-239-5.55*t
        beam(vis,METAL,(x,33.02,z),(x,34.01,z),.045)
    for x,z in ((382,-236),(422,-239),(415,-213),(403,-192)):
        # Height samples are the local roof sheet, outside gutters and skyline edges.
        h={382:33.,422:33.,415:34.8,403:30.1}[x]
        box3(vis,'mupac_coping',(x,h+.27,z),(2.7,.54,1.3))
    # Linear skylight over the glazed link. Keep it clear of the taller wings.
    box3(vis,METAL,(402,27.86,-201),(16,.31,4.0))
    for ix in range(10):
        for iz in range(2):
            box3(vis,f'mupac_glass{(ix+iz*3)%8}',(394.8+ix*1.6,28.035,-202+iz*2),(1.53,.11,1.91))
    # Casimiro entry has a lintel and a small readable sign, not an invented interior.
    wall(vis,METAL,(380.98,-196.5),(380.98,-205.1),11.78,12.11,.029)
    wall(vis,'mupac_sign',(380.96,-198.7),(380.96,-202.95),10.96,11.69,.028,
         [(1,1),(0,1),(0,0),(1,0)])
    native=unary_union(native_masks())
    safe=PARCEL.difference(native.buffer(.022))
    footprint=unary_union(mass)
    if footprint.difference(safe.buffer(.05)).area > .005:
        raise ValueError(f'Building clashes with parcel edge or native meshes: {footprint.difference(safe.buffer(.05)).area:.3f} m2; {footprint.difference(safe.buffer(.05)).bounds}')
    open_site=safe.difference(footprint)
    assert footprint.intersection(native).area < 1e-8
    assert open_site.intersection(native).area < 1e-8
    paved(vis,coll,open_site)
    # Sparse planting in the forecourt only, clear of the crosswalk and the main approach.
    for x,z in ((371.8,-235.8),(372.65,-224),(374.4,-214),(375.8,-188),
                (379.2,-177.4),(384,-171.1),(436.6,-171.8)):
        if not open_site.covers(Point(x,z).buffer(.59)):
            continue
        y=plaza_height(x,z)+.001
        vis.cylinder('hc_soil',tuple(np.array([x,y,z])-ANCHOR),.55,.036,12)
        vis.cylinder('hc_trunk',tuple(np.array([x,y,z])-ANCHOR),.11,3.4,10)
        coll.cylinder('physics',tuple(np.array([x,y,z])-ANCHOR),.11,3.4,8)
        for i,(dx,dz,h,r) in enumerate(((0,0,3.2,1.13),(.52,.25,2.65,.91),(-.58,.18,2.55,.92),(-.18,-.63,2.85,.82))):
            v=np.array([x+dx,y+h,z+dz])-ANCHOR
            vis.lathe('hc_leaf_a' if i%2 else 'hc_leaf_b',tuple(v),r,2.12,
                      [(0,.08),(.24,.71),(.49,1),(.74,.83),(.92,.49),(1,.02)],11)
    print(f'Footprint {footprint.area:.1f} m2; plaza {open_site.area:.1f} m2; overlap with GTAR/GTAP: 0 m2')
    return vis,coll


def write_visual_glb(path, mesh):
    glb(path,mesh,textures(),'GTA Santander / Nuevo MUPAC')
    # GLTFDocument uses the glTF sampler for the streamed asset. Without an
    # explicit mip filter, thin horizontal joints alias heavily along the street.
    data=path.read_bytes()
    count,=struct.unpack_from('<I',data,12)
    schema=json.loads(data[20:20+count])
    schema['samplers']=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]
    for t in schema['textures']:
        t['sampler']=0
    text=json.dumps(schema,separators=(',',':')).encode()
    text+=b' '*((-len(text))%4)
    remainder=data[20+count:]
    path.write_bytes(struct.pack('<4sII',b'glTF',2,20+len(text)+len(remainder))+
                     struct.pack('<I4s',len(text),b'JSON')+text+remainder)


def register():
    def write(p,data):
        p.write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    zone=ROOT/'assets/mapa/zonas'/ZONE
    zone.mkdir(parents=True,exist_ok=True)
    write(zone/'zona.json',dict(id=ZONE,nombre='Nuevo MUPAC, Museo de Prehistoria y Arqueología de Cantabria',activa=True,version=1))
    write(zone/'objetos.json',dict(items=[dict(id='mupac_edificio',asset_id='mupac_edificio',pos_xz=[400,-205],snap_to_ground=False,is_building=True,collision_asset_id='mupac_colision',collision_layer=4)]))
    for path,anchor,lines in (
        ('assets/mapa/indice_zonas.json','    "centro/mas",',['    "centro/mupac",']),
        ('assets/biblioteca/catalogo/indice.json',
         '   "mas_edificio": "assets/biblioteca/local/centro/mas/modelos/mas_edificio.glb",',
         [f'   "{name}": "{ASSETS.relative_to(ROOT)}/{name}.glb",' for name in ('mupac_edificio','mupac_colision')]),
    ):
        p=ROOT/path; content=p.read_text()
        if lines[0] not in content:
            assert content.count(anchor)==1
            p.write_text(content.replace(anchor,'\n'.join([anchor,*lines])))


if __name__=='__main__':
    asst,coll=model()
    ASSETS.mkdir(parents=True,exist_ok=True)
    write_visual_glb(ASSETS/'mupac_edificio.glb',asst)
    glb(ASSETS/'mupac_colision.glb',coll,{},'GTA Santander / Nuevo MUPAC, colision')
    register()
