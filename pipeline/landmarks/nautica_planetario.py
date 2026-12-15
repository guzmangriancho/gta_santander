"""Escuela de Náutica and the Planetario, Gamazo 1, Santander.

Run `python pipeline/landmarks/nautica_planetario.py`. See docs/NAUTICA_PLANETARIO.md.
Geometry retains the cadastral plan, the stepped roofs and two light courts.
The western cupola is modelled separately from its glazed drum. No interiors,
vehicles, or road edits. The generator may rewrite only this building's triangles.
"""
from __future__ import annotations

import json
import math
import struct
from pathlib import Path
from functools import lru_cache

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import LineString, Polygon, Point
from shapely.geometry.polygon import orient

from los_reginas import box, save
from mortera_iglesia import MATS, Mesh, glb
from hernan_cortes import ground
from parque_vaca import ell, surface

ROOT = Path(__file__).resolve().parents[2]
CH = ROOT/'data/processed/world/chunks/c_31_12'
ZONE = 'centro/nautica_planetario'
ASSET = 'nautica_planetario'
REF = '6327001VP3162E'
ORIGIN = np.array((817.56, -92.0))
ANGLE = math.atan2(12.512,71.721)
ROT = np.array(((math.cos(ANGLE),math.sin(ANGLE)),(-math.sin(ANGLE),math.cos(ANGLE))))
P = 'np_'
SURFACES = {
    'limestone':('ded1b9',.92,.0,'np_ashlar'), 'backstone':('c0b09c',.95,.0,'np_ashlar'),
    'trim':('d7cbb6',.88,.0,None), 'step':('888078',.94,.0,'np_roof'),
    'roof':('b5b5ae',.90,.04,'np_roof'), 'court':('a0a19c',.90,.0,'np_roof'),
    'tar':('797973',.94,.0,None), 'glazing':('405058',.37,.14,None),
    'glaze2':('526069',.39,.10,None), 'glass_drum':('a6b0ac',.42,.08,None),
    'frame':('4d433a',.65,.3,None), 'railing':('888a80',.55,.24,None),
    'oxide_a':('634743',.60,.42,'np_metal'), 'oxide_b':('75534c',.65,.38,'np_metal'),
    'oxide_c':('6b4a45',.64,.37,'np_metal'), 'rib':('3f3634',.59,.44,None),
    'crown':('776965',.52,.50,None), 'sign_s':('ffffff',.83,0,'np_entrance'),
    'sign_d':('ffffff',.60,.1,'np_uc'),
    'grass':('65774b',.96,0,'np_yard'),
    'plant_a':('536842',.93,0,'np_yard'), 'plant_b':('687947',.93,0,'np_yard'),
    'foliage':('456244',.93,0,'np_yard'), 'trunk':('665447',.96,0,None),
}
MATS.update({P+k:v for k,v in SURFACES.items()})


def maps():
    rng=np.random.default_rng(7321)
    s=256
    def paper(base):
        return Image.fromarray(np.uint8(np.clip(np.asarray(base)+rng.normal(0,3.4,(s,s,1)),0,255)))
    ash=paper((242,239,231)); dr=ImageDraw.Draw(ash)
    for row in range(8):
        y=row*32
        dr.line((0,y,s-1,y),fill=(188,182,173),width=1)
        for x in range(-96,s+1,64):
            t=x+(row%2)*32
            shade=tuple(int(v) for v in np.clip(np.array((241,238,231))+rng.integers(-10,9),0,255))
            dr.rectangle((t+1,y+1,t+63,y+31),fill=shade)
            dr.line((t,y,t,y+31),fill=(212,207,199),width=1)
    ash=Image.fromarray(np.uint8(np.clip(np.asarray(ash)+rng.normal(0,2.5,(s,s,1)),0,255)))
    roof=paper((223,222,216)); dr=ImageDraw.Draw(roof)
    for i in range(0,s,64):
        dr.line((i,0,i,s),fill=(176,174,167))
        dr.line((0,i,s,i),fill=(166,165,160))
    metal=paper((236,231,227)); dr=ImageDraw.Draw(metal)
    for i in range(0,s,64):
        dr.line((0,i,s,i),fill=(160,147,141))
        dr.line((0,i+1,s,i+1),fill=(217,212,209))
    signs={}
    for key, size, bg, fg, text, fs in (
            ('np_entrance',(768,64),(214,199,177),(58,55,50),'ESCUELA TÉCNICA SUPERIOR DE NÁUTICA',31),
            ('np_uc',(256,64),(93,67,61),(211,180,118),'UC  UNIVERSIDAD DE CANTABRIA',14)):
        im=Image.new('RGB',size,bg); dr=ImageDraw.Draw(im)
        dr.text((size[0]/2,size[1]/2),text,font=ImageFont.truetype('DejaVuSans-Bold.ttf',fs),fill=fg,anchor='mm')
        signs[key]=im
    return {'np_ashlar':ash,'np_roof':roof,'np_metal':metal,'np_yard':paper((224,230,218)),**signs}


def parts():
    d=json.loads((CH/'buildings_and_pois.json').read_text())
    chunk=np.array(d['chunk_center_world_xz'])
    b=next(b for b in d['buildings'] if b['ref_catastro']==REF)
    original=[Polygon(v['outer_ring_local']).buffer(0) for v in b['parts']]
    local=[Polygon((np.asarray(v['outer_ring_local'])+chunk-ORIGIN)@ROT.T).buffer(0) for v in b['parts']]
    return original,local


def edge(m,tag,a,b,y0,y1,offset=0.,uv=None):
    dx,dz=b[0]-a[0],b[1]-a[1]; l=math.hypot(dx,dz)
    if l<1e-5 or y1-y0<1e-5:return
    nx,nz=dz/l,-dx/l
    p=[(x+nx*offset,y,z+nz*offset) for (x,z),y in ((a,y0),(b,y0),(b,y1),(a,y1))]
    m.face(tag,p,uv or ((0,y0/4),(l/4,y0/4),(l/4,y1/4),(0,y1/4)),normal=(nx,0,nz))


def wall_strip(m,a,b,y0,y1,color,glazed=False,offset=0,step=1.45):
    l=math.dist(a,b); n=max(1,math.ceil(l/step)); a,b=np.asarray(a),np.asarray(b)
    if not glazed:
        edge(m,P+color,a,b,y0,y1,offset); return
    edge(m,P+'frame',a,b,y0,y1,offset)
    for i in range(n):
        left=(i*l/n+.032)/l; right=((i+1)*l/n-.032)/l
        if right<=left or y1-y0<=.10:continue
        edge(m,P+('glaze2' if i%6 in (1,4) else 'glazing'),a+left*(b-a),a+right*(b-a),
                y0+.048,y1-.046,offset+.012)


def prism(m, coll, p, bottom, top, bands=(), suppress=None):
    p=orient(p,sign=1.)
    m.polygon(P+'roof',p,top)
    coll.polygon('physics',p,top)
    for ring in [p.exterior,*p.interiors]:
        r=list(ring.coords)
        for a,b in zip(r,r[1:]):
            if suppress and suppress(a,b):continue
            edge(coll,'physics',a,b,bottom,top)
            for y0,y1,tag,glaze in bands:
                wall_strip(m,a,b,y0,y1,tag,glaze)


def step_run(m,c,x0,x1,z0,z1,yt,yb,n,low_base):
    for i in range(n):
        ya=yt-(yt-yb)*i/n
        d=(z1-z0)/n
        box(m,P+'step',x0,x1,low_base,ya,z0+d*i,z0+d*(i+1))
    p=((x1,yt,z0),(x0,yt,z0),(x0,yb,z1),(x1,yb,z1))
    c.face('physics',p,normal=(0,1,0))


def dome(m,c):
    base,glass0,glass1=2.5,9.01,10.8
    def at(a,y,r):return (r*math.cos(a),y,r*math.sin(a))
    def radius_wall(a,b,y0,y1,r,tag):
        h=(a+b)*.5
        m.face(P+tag,[at(a,y0,r),at(b,y0,r),at(b,y1,r),at(a,y1,r)],normal=(math.cos(h),0,math.sin(h)))
    for i in range(96):
        a,b=2*math.pi*i/96,2*math.pi*(i+1)/96
        for y0,y1,r,tag in ((base,8.85,6.53,'backstone'),(8.85,9.01,6.65,'trim'),
                             (glass0,glass1,6.54,'frame'),(glass1,10.96,6.65,'rib')):
            radius_wall(a,b,y0,y1,r,tag)
        radius_wall(a+(.007 if i%4==0 else 0),b-(.007 if i%4==3 else 0),
                    glass0+.09,glass1-.08,6.575,'glass_drum')
        c.face('physics',[at(a,base,6.55),at(b,base,6.55),at(b,10.83,6.55),at(a,10.83,6.55)],normal=(math.cos((a+b)*.5),0,math.sin((a+b)*.5)))
    # The lower part is vertical; elliptical shoulders taper into the small crown.
    rings=[(10.8,6.68),(11.14,6.72),(14.2,6.70),(16.65,6.66),(17.45,6.51)]
    rings += [(17.45+5.04*math.sin(t),6.51*math.cos(t)) for t in np.linspace(0,math.acos(.115),21)[1:]]
    count=96
    for i in range(count):
        a,b=2*math.pi*i/count,2*math.pi*(i+1)/count
        for j,((y0,r0),(y1,r1)) in enumerate(zip(rings,rings[1:])):
            th=(a+b)*.5
            normal=(math.cos(th)*(y1-y0),r0-r1,math.sin(th)*(y1-y0))
            tag=('oxide_a','oxide_c','oxide_b','oxide_c','oxide_a','oxide_c','oxide_b','oxide_c')[(i//6)%8]
            q=[at(a,y0,r0),at(b,y0,r0),at(b,y1,r1),at(a,y1,r1)]
            uv=((i/6,y0/2.15),((i+1)/6,y0/2.15),((i+1)/6,y1/2.15),(i/6,y1/2.15))
            m.face(P+tag,q,uv,normal)
            c.face('physics',q,normal=normal)
            if i%6==0: m.beam(P+'rib',at(a,y0,r0+.065),at(a,y1,r1+.065),.106)
    top,r=rings[-1]
    m.disc(P+'rib',(0,top,0),r+.13,(0,1,0),32)
    c.disc('physics',(0,top,0),r+.13,(0,1,0),32)
    for i in range(16):
        a,b=2*math.pi*i/16,2*math.pi*(i+1)/16
        m.beam(P+'crown',at(a,top, r+.10),at(a,top+.65,r+.10),.048)
        for y in (top+.33,top+.65):m.beam(P+'crown',at(a,y,r+.10),at(b,y,r+.10),.044)
    # Period photo: the university's bronze lettering faces Gamazo, above the glass drum.
    theta=math.radians(109)
    width=math.radians(25)
    for i in range(12):
        a,b=theta-width/2+width*i/12,theta-width/2+width*(i+1)/12
        h=(a+b)/2
        m.face(P+'sign_d',[at(a,11.54,6.746),at(b,11.54,6.746),at(b,12.12,6.746),at(a,12.12,6.746)],
               ((1-i/12,1),(1-(i+1)/12,1),(1-(i+1)/12,0),(1-i/12,0)), normal=(math.cos(h),0,math.sin(h)))


@lru_cache(maxsize=1)
def paving():
    picks=[]
    for chunk in (CH,CH.with_name('c_31_11')):
        shift=np.array(json.loads((chunk/'road_graph.json').read_text())['chunk_center_world_xz'])
        data=(chunk/'pedestrian_mesh.bin').read_bytes()
        magic,ver,_,n,j=struct.unpack_from('<4sIIII',data)
        assert magic==b'GTAP' and ver>=2
        vv=np.frombuffer(data,'<f4',n*3,20).reshape(-1,3)
        faces=[vv[np.frombuffer(data,'<i4',j,20+40*n).reshape(-1,3)]]
        data=(chunk/'roads_mesh.bin').read_bytes(); ptr=12
        for layer in range(4):
            n,j=struct.unpack_from('<II',data,ptr);ptr+=8
            if layer==2:
                vv=np.frombuffer(data,'<f4',n*3,ptr).reshape(-1,3)
                faces.append(vv[np.frombuffer(data,'<i4',j,ptr+40*n).reshape(-1,3)])
            ptr+=40*n+4*j
        for faces_ in faces:
            xz=(faces_[:,:,[0,2]]+shift-ORIGIN)@ROT.T
            subset=(xz.max(1)>=[-11,-8]).all(1)&(xz.min(1)<=[105,30]).all(1)
            for xs,y in zip(xz[subset],faces_[subset,:,1]):
                poly=Polygon(xs)
                if poly.area>1e-7:
                    plane=np.linalg.solve(np.column_stack((xs,np.ones(3))),y)
                    picks.append((poly,plane,poly.bounds))
    return tuple(picks)


def world(xz):
    return ORIGIN+np.asarray(xz)@ROT


def slab(q):
    x,z=q; y=ground(*world(q)); p=Point(q)
    for poly,plane,(x0,z0,x1,z1) in paving():
        if x0-1e-6<=x<=x1+1e-6 and z0-1e-6<=z<=z1+1e-6 and poly.covers(p):
            y=max(y,float(plane@[*q,1.]))
    return y


def garden(m,c):
    # Planting beds traced only within the frontage. Near-1m drape follows
    # native plaza/sidewalk grades without obstructing the open walking paths.
    beds=[((-2.77,10.63),(7.25,9.9),(13.5,10.84),(13.21,14.95),(3.01,14.7),
           (.57,18.17),(-1.18,25.58),(-4.31,25.11),(-4.35,19.03)),
          ((3.36,16.67),(15.35,15.59),(15.1,25.79),(2.12,27.04)),
          ((18.48,16.06),(25.54,15.85),(26.28,25.87),(19.21,26.09)),
          ((41.35,16.72),(50.22,16.7),(70.26,16.17),(70.65,24.22),(42.1,25.71)),
          ((80.16,20.53),(100.55,21.03),(99.78,28.27),(80.38,27.6))]
    for points in beds:
        p=Polygon(points).buffer(.42,join_style=1).buffer(-.6,join_style=1)
        surface(m,None,p,lambda q:slab(q)+.075,P+'grass',.7)
        surface(m,None,p.buffer(.125).difference(p),lambda q:slab(q)+.084,P+'trim',.82)
    # The planting along the low stone band does not cross the main stairs.
    for a,b,z,r in ((7.9,20.1,8.82,.65),(22.0,26.1,10.15,.64),(41.7,45.85,10.6,.60),
                    (57.8,62,8.9,.59),(72,77.7,8.94,.61)):
        for i,x in enumerate(np.arange(a,b,.56)):
            y=slab((x,z)); ell(m,P+('plant_a' if i%3 else 'plant_b'),(x,y+.31,z),(r,.43,r*.88),n=9,k=4)
    for x,z,r,h in ((21.1,20.,1.6,4.1),(16.0,11.3,1.65,4.9),(25.12,15.81,1.00,1.6),(9.42,21.13,1.30,1.55)):
        y=slab((x,z));m.beam(P+'trunk',(x,y,z),(x+.12,y+h*.69,z+.08),min(.25,r*.25))
        ell(m,P+'foliage',(x+.1,y+h*.77,z),(.82*r,h*.29,.88*r),n=11,k=6)
        for i in range(6):
            a=math.tau*i/6
            ell(m,P+('plant_a' if i%2 else 'plant_b'), (x+.57*r*math.cos(a),y+h*.67,z+.57*r*math.sin(a)),(.64*r,h*.20,.67*r),n=8,k=5)
    # The surviving ornamental rail is on the short western slope beside the dome.
    pts=[(x,slab((x,z)),z) for x,z in ((-9.24,1.08),(-8.86,2.82),(-8.23,4.49),(-7.67,5.82),(-6.72,7.6))]
    for i,(x,y,z) in enumerate(pts):
        m.beam(P+'railing',(x,y,z),(x,y+.91,z),.047)
        if i==0:continue
        a,b=np.array(pts[i-1]),np.array(pts[i]); lift=np.array((0,1,0))
        for h in (.34,.59,.88):m.beam(P+'railing',a+lift*h,b+lift*h,.032)
        c.face('physics',[a,b,b+lift*.90,a+lift*.90]);c.face('physics',[b,a,a+lift*.90,b+lift*.90])


def palms():
    items=[]
    for i,(x,z,scale) in enumerate(((42.36,17.99,.92),(59.43,18.06,.99),(43.7,24.14,.72),(80.8,18.39,.69)),1):
        items.append({'id':f'{ASSET}_palmera_{i}','asset_id':'palmera_piquio','pos_xz':list(world((x,z))),
                      'y_offset':slab((x,z))+.055,'rot_deg':43*i,'snap_to_ground':False,
                      'scale':scale,'is_building':False,'collision_layer':0})
    return items


def build(local):
    m,c=Mesh(),Mesh()
    body,hall,_,annex,wedge=local
    dome(m,c)
    prism(m,c,annex,2.8,15.42,((2.8,8.9,'backstone',False),(8.9,10.8,'frame',True),
           (10.8,12.78,'limestone',False),(12.78,13.23,'frame',True),(13.23,15.42,'limestone',False)))
    prism(m,c,wedge,4.8,13.12,((4.8,12.85,'backstone',False),(12.85,13.12,'trim',False)))
    for x in np.arange(3.7,31,3.8):
        seg=wedge.intersection(LineString([(x,-45),(x,0)]))
        if seg.geom_type=='LineString' and not seg.is_empty:
            z0,z1=sorted(y for _,y in seg.coords)
            if z1-z0>.7: box(m,P+'trim',x-.105,x+.105,13.12,13.28,z0+.15,z1-.15)
    # Gamazo has columns and a deep, recessed row of glazing below the two ribbon levels.
    south=lambda a,b: min(a[1],b[1])>6.70 and max(a[1],b[1])<6.85
    prism(m,c,body,2.7,18.05,((2.7,8.3,'backstone',False),(8.3,10.65,'frame',True),
           (10.65,12.36,'limestone',False),(12.36,14.16,'frame',True),
           (14.16,15.31,'limestone',False),(15.31,17.02,'frame',True),(17.02,18.05,'limestone',False)),suppress=south)
    prism(m,c,hall,2.7,20.45,((2.7,9.0,'backstone',False),(9,11.28,'frame',True),
           (11.28,13.46,'limestone',False),(13.46,15.03,'frame',True),(15.03,16.4,'limestone',False),
           (16.4,18.39,'frame',True),(18.39,20.45,'limestone',False)),suppress=south)
    for x0,x1,roof in ((26.088,40.585,20.45),(40.585,103.186,18.05)):
        # Orient the front strip toward local +Z; the lower wall is inset 1.55 m.
        a,b=(x1,6.771),(x0,6.771)
        for lo,hi,tag,is_glaze in ((11.22,12.36,'trim',False),(12.36,14.16,'frame',True),
                  (14.16,15.31,'limestone',False),(15.31,17.02,'frame',True),(17.02,18.05,'limestone',False)):
            wall_strip(m,a,b,lo,hi,tag,is_glaze)
        edge(c,'physics',a,b,11.22,18.05)
        a,b=(x1,5.221),(x0,5.221)
        for lo,hi,tag,is_glaze in ((2.8,7.32,'backstone',False),(7.32,8.11,'frame',True),
                    (8.11,9.01,'limestone',False),(9.01,11.30,'frame',True)):
            wall_strip(m,a,b,lo,hi,tag,is_glaze)
        edge(c,'physics',a,b,2.8,11.30)
        box(m,P+'trim',x0,x1,10.99,11.22,5.22,6.771)
        for x in np.arange(x0+.58,x1-.2,3.23):
            box(m,P+'trim',x-.24,x+.24,7.58,11.00,6.05,6.60)
            box(c,'physics',x-.24,x+.24,7.58,11.,6.05,6.60)
        if roof>18.1:
            # Bridge-shaped raised entrance wing with an upper row of windows.
            front=(x1,6.768),(x0,6.768)
            wall_strip(m,*front,18.05,18.49,'limestone')
            wall_strip(m,*front,18.49,19.31,'frame',True)
            wall_strip(m,*front,19.31,20.45,'limestone')
            edge(c,'physics',*front,18.05,20.45)
    # Main entrance terrace, from PNOA and the stone steps in the Gamazo photos.
    box(m,P+'step',27.15,40.2,6.1,8.25,5.22,8.12)
    box(c,'physics',27.15,40.2,6.1,8.25,5.22,8.12)
    for x0,x1 in ((27.9,33.65),(33.65,39.45)):
        yl,yr=slab((x0,12.75)),slab((x1,12.75))
        step_run(m,c,x0,x1,8.12,12.75,8.25,(yl+yr)/2+.035,12,5.67)
    # Limestone parapets at the two sides of the stair, kept out of the clear aisle.
    for x in (27.32,39.84):
        for i in range(5):
            a,b=8.05+i*.91,8.05+(i+1)*.91
            y=8.92-i*.385
            for mesh,tag in ((m,P+'limestone'),(c,'physics')):
                box(mesh,tag,x-.38,x+.38,5.43,y,a,b)
    edge(m,P+'sign_s',(38.54,6.771),(27.78,6.771),11.54,12.13,.018,((1,1),(0,1),(0,0),(1,0)))
    for x0,x1,z0,z1 in ((30.55,63.28,-22.82,-6.08),(78.31,103.2,-22.82,-6.08)):
        # Lower light-court roofs visible from above. Not a playable interior.
        box(m,P+'court',x0,x1,11.46,11.72,z0,z1)
        box(c,'physics',x0,x1,11.46,11.72,z0,z1)
        for x in np.arange(x0+2.19,x1-1,3.69):
            for z in np.arange(z0+1.79,z1-1,3.82):
                box(m,P+'trim',x-.46,x+.46,11.72,11.83,z-.48,z+.48)
    for x in np.arange(48,94,8):
        box(m,P+'tar',x-.28,x+.28,18.05,18.46,-27.35,-26.71)
    garden(m,c)
    return m,c


def trim(old_parts):
    """Drop only triangles whose full XZ lies in the identified school's footprint."""
    path=CH/'buildings_mesh.bin'
    src=path.read_bytes(); magic,ver,count=struct.unpack_from('<4sII',src)
    assert (magic,ver)==(b'GTAB',2)
    shell=union_all(old_parts).buffer(.015)
    at=12; out=bytearray(src[:12]); removed=0
    for _ in range(count):
        nv,ni=struct.unpack_from('<II',src,at); at+=8
        v=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
        rawv=src[at:at+24*nv]; at+=24*nv
        ind=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3); at+=4*ni
        flags=intersects_xy(shell,v[:,0],v[:,2]); erase=flags[ind].all(1)
        removed+=int(erase.sum()); kept=ind[~erase]
        out+=struct.pack('<II',nv,kept.size)+rawv+kept.astype('<i4').tobytes()
    assert at==len(src) and removed<2000,removed
    print('Native triangles removed:',removed)
    if removed:path.write_bytes(out)


def main():
    old,local=parts(); m,c=build(local); imgs=maps(); p=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; p.mkdir(parents=True,exist_ok=True)
    ip=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(ip.read_text())
    for key,mesh,maps_ in ((ASSET,m,imgs),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values()), key
        glb(p/(key+'.glb'),mesh,maps_,key)
        cat['recursos']['modelos'][key]=str((p/(key+'.glb')).relative_to(ROOT))
    save(ip,cat,1)
    ip=ROOT/'assets/mapa/indice_zonas.json'; idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE)
    save(ip,idx)
    p=ROOT/'assets/mapa/zonas'/ZONE; p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',{'id':ZONE,'nombre':'Escuela de Náutica y Planetario','activa':True,'version':1})
    save(p/'objetos.json',{'items':[{'id':ASSET,'asset_id':ASSET,'pos_xz':ORIGIN.tolist(),
         'rot_deg':round(-math.degrees(ANGLE),7),'snap_to_ground':False,'is_building':True,'collision_asset_id':ASSET+'_col','collision_layer':4},*palms()]})
    trim(old)

if __name__=='__main__':
    main()
