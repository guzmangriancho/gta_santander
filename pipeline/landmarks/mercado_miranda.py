"""Replace the generic cadastral shell of the Mercado de Miranda, Canalejas 85.

Use the present-day silhouette from the PNOA roof and the municipal/RAET
photos. Keep the original pavement and fit only the steps under the portal.
"""
from __future__ import annotations

import argparse
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Polygon, box, Point

from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, raw_group, reference

BASE = '6edd0c95b67f1ef3fc4682740ec760d39052e467'
REF = '6431020VP3163A'
CH = ROOT/'data/processed/world/chunks/c_31_12'
ASSET = 'mercado_miranda'
ZONE = 'centro/'+ASSET
P = 'mm_'
MATS.update({P+n:(h,r,m,P+t if t else None) for n,h,r,m,t in (
    ('wall','f5f0e5',.92,0,'plaster'),('trim','ece6d7',.89,0,'plaster'),
    ('stone','c2b49c',.98,0,'step'),('roof','b8a18c',.93,0,'tile'),
    ('timber','624a36',.9,0,'wood'),('glass','303f56',.38,.17,'glazing'),
    ('frame','463c34',.82,0,None),('entry','4a453b',.79,0,None),
    ('sign','ffffff',.88,0,'sign'),('riser','ab9c89',.99,0,'step'),
)})


def survey():
    j=json.loads((CH/'buildings_and_pois.json').read_text())
    b=next(x for x in j['buildings'] if x['ref_catastro']==REF)
    assert any(x['osm_id']=='way/788128045' for x in b['ground_floor_pois'])
    a=np.array((63.675,-149.580)); v=np.array((71.765,-150.019))-a
    w=float(np.linalg.norm(v)); t=v/w; ortho=np.array((-t[1],t[0]))
    hull=union_all([Polygon(s['outer_ring_local']) for s in b['parts']])
    coords=np.array(hull.exterior.coords)-a
    length=-float((coords@ortho).min())
    assert 8.0<w<8.2 and 13.5<length<13.8
    return (a+j['chunk_center_world_xz']).tolist(),math.degrees(math.atan2(-t[1],t[0])),w,length,hull


def trim_gtab(base,hull):
    path=CH/'buildings_mesh.bin'; raw=reference(path,base)
    magic,ver,count=struct.unpack_from('<4sII',raw); assert (magic,ver,count)==(b'GTAB',2,12)
    out=bytearray(raw[:12]); off=12; removed={}
    h=hull.buffer(.015)
    for i in range(count):
        planes,indices,end=raw_group(raw,off,(3,3)); v=planes[0]
        mask=intersects_xy(h,v[:,0],v[:,2])[indices].all(1)
        if mask.any(): removed[i]=int(mask.sum())
        keep=indices[~mask]
        out+=struct.pack('<II',len(v),keep.size)+raw[off+8:off+8+len(v)*24]+keep.tobytes()
        off=end
    assert len(raw)==off and removed=={4:88,9:88,10:40},removed
    return path,out,sum(removed.values())


def texs():
    rng=np.random.default_rng(1912); out={}
    for k,base,sigma in (('plaster',(239,238,234),2.1),('step',(220,214,206),5),('tile',(171,151,135),5),('wood',(194,175,147),5),('glazing',(200,220,241),5)):
        p=np.clip(np.array(base)+rng.normal(0,sigma,(256,256,1)),0,255).astype('uint8')
        im=Image.fromarray(p); d=ImageDraw.Draw(im)
        if k=='tile':
            for y in range(0,256,48):
                d.line((0,y,256,y),fill=(131,113,99),width=2); d.line((0,y+2,256,y+2),fill=(184,164,147),width=2)
                for x in range(-64,256,64):
                    t=x+32*((y//48)%2); d.line((t,y+3,t,y+47),fill=(151,134,119),width=1)
        if k=='wood':
            for y in range(0,256,15):d.line((0,y,256,y),fill=(149,122,94),width=1)
        if k=='step':
            for y in (10,143):d.line((0,y,256,y),fill=(198,192,183),width=1)
        if k=='glazing':
            d.polygon([(0,5),(110,0),(256,115),(256,125)],fill=(224,233,244))
        out[P+k]=im
    im=Image.new('RGB',(1000,136),(224,219,207)); d=ImageDraw.Draw(im)
    d.text((500,68),'EL MERCADO DE MIRANDA',font=ImageFont.truetype('DejaVuSans-Bold.ttf',55),fill=(62,51,41),anchor='mm',stroke_width=1)
    out[P+'sign']=im.rotate(270,expand=True)
    return out


def model(w,L):
    m,c=Mesh(),Mesh(); mid=w/2
    y0,floor,eave,peak=52.65,55.12,60.19,61.92

    def panel(poly, tag, axis, fixed, nsign, mesh=m):
        n=(nsign,0,0) if axis=='x' else (0,0,nsign)
        for t in constrained_delaunay_triangles(poly).geoms:
            q=list(t.exterior.coords)[:3]
            mesh.face(tag if mesh is c else P+tag,[(fixed,y,u) if axis=='x' else (u,y,fixed) for u,y in q],normal=n)

    def wall(axis, pos, s, lo, hi, gaps, pilasters):
        envelope=box(lo,y0,hi,eave); masks=union_all([p.buffer(.065,join_style=2) for p in gaps])
        solid=envelope.difference(masks)
        panel(solid.intersection(box(lo,y0,hi,55.55)),'stone',axis,pos,s)
        panel(solid.intersection(box(lo,55.55,hi,eave)),'wall',axis,pos,s)
        panel(envelope,'physics',axis,pos,s,c)
        for g in gaps:
            is_entry=g.bounds[1]<55.2
            panel(g.buffer(.065,join_style=2).difference(g),'trim',axis,pos+s*.04,s)
            panel(g.buffer(.019,join_style=2),'entry' if is_entry else 'glass',axis,pos+s*.009,s)
            if not is_entry and g.bounds[3]-g.bounds[1]>.65:
                u0,y,u1,h=g.bounds
                panel(box(u0,h-.27,u1,h-.20),'frame',axis,pos+s*.058,s)
                panel(box(u0-.075,y-.075,u1+.075,y-.028),'trim',axis,pos+s*.093,s)
        for xx in pilasters:
            for ya,yb,ww,dd in ((54.5,55.61,.55,.18),(55.61,58.71,.44,.12),(58.71,58.92,.54,.17),
                    (58.92,59.10,.63,.21),(59.10,eave,.47,.14)):
                m.box_outward(P+'trim', (pos+s*dd*.25,(ya+yb)/2,xx) if axis=='x' else (xx,(ya+yb)/2,pos+s*dd*.25),
                    (dd,yb-ya,ww) if axis=='x' else (ww,yb-ya,dd))
        for ya,yb,depth in ((55.53,55.65,.14),(56.64,56.75,.10)):
            band=box(lo,ya,hi,yb).difference(masks)
            panel(band,'trim',axis,pos+s*depth,s)

    # The low central hall has a deep wooden eave, pale pilasters and high glazing.
    for x,s in ((0,-1),(w,1)):
        wall('x',x,s,-L,0,[box(q-.76,58.45,q+.76,59.73) for q in (-2.07,-4.47,-9.25,-11.66)],[-L+.30,-10.44,-6.88,-3.32,-.30])
    wall('z',-L,-1,0,w,[box(mid-.84,54.75,mid+.84,57.54),box(mid-.74,58.36,mid+.74,59.65),
         box(.91,58.42,2.18,59.58),box(w-2.18,58.42,w-.91,59.58)],[.31,w-.31])
    wall('z',0,1,0,w,[box(.88,58.18,2.54,59.75),box(w-2.54,58.18,w-.88,59.75)],[.35,w-.35])

    # Four hipped slopes and continuous boxed soffits with exposed wood brackets.
    over=.40; r1,r2=-L+3.42,-3.42
    a,b,d,e=(-over,eave,over),(w+over,eave,over),(w+over,eave,-L-over),(-over,eave,-L-over)
    q,r=(mid,peak,r2),(mid,peak,r1)
    for face,n in (((a,b,q),(0,4.2,1.8)),((b,d,r,q),(1.8,4.2,0)),((d,e,r),(0,4.2,-1.8)),((e,a,q,r),(-1.8,4.2,0))):
        m.face(P+'roof',face,[(x/1.8+z/4.9,z/1.95+x/4.9) for x,y,z in face],normal=n)
        c.face('physics',face,normal=n)
    for z in (over,-L-over):
        if z<0:
            m.box_outward(P+'timber',(mid,eave-.105,z*.995),(w+.81,.22,.22))
        else:
            for a,b in ((-over,mid-1.40),(mid+1.40,w+over)):
                m.box_outward(P+'timber',((a+b)/2,eave-.105,z*.995),(b-a,.22,.22))
    for x in (-over,w+over):
        m.box_outward(P+'timber',(x,eave-.105,-L/2),(.22,.22,L+.81))
        for z in np.linspace(-L+.34,-.34,15):
            s=-1 if x<0 else 1
            m.beam(P+'timber',(x-s*.47,eave-.31,z),(x,eave-.13,z),.106,.19)
    for z in (-.38,-L+.38):
        for x in np.linspace(.45,w-.45,9):
            if abs(x-mid)>1.37 or z<-1:
                s=1. if z>-.4 else -1.
                m.beam(P+'timber',(x,eave-.34,z),(x,eave-.14,z+s*.74),.102,.17)

    # Taller decorated portal against the south hip, flat cornice with two stone balls.
    zf=.475; high=61.91; xl,xr=mid-1.36,mid+1.36
    portal=box(xl,54.48,xr,high)
    door=Polygon([(mid-.87,floor),(mid+.87,floor),(mid+.87,57.53),(mid+.62,57.60),(mid+.59,57.89),
        (mid+.30,58.04),(mid,58.10),(mid-.30,58.04),(mid-.59,57.89),(mid-.62,57.60),(mid-.87,57.53)])
    arch=Point(mid,58.46).buffer(.64,quad_segs=15).intersection(box(mid-1,58.46,mid+1,59.50))
    panel(portal.difference(door.union(arch.buffer(.09))),'wall','z',zf,1)
    panel(door,'entry','z',zf+.026,1)
    panel(box(mid-.65,floor,mid+.65,57.26),'frame','z',zf+.04,1)
    panel(box(mid-.49,floor+.035,mid+.49,56.90),'glass','z',zf+.056,1)
    panel(box(mid-.49,56.95,mid+.49,57.17),'glass','z',zf+.057,1)
    panel(arch,'glass','z',zf+.029,1)
    panel(arch.buffer(.09).difference(arch),'trim','z',zf+.067,1)
    for i in range(3):m.box_outward(P+'trim',(mid,58.42-.105*i,zf+.072),(1.50-.08*i,.09,.13))
    for u in (xl+.16,xr-.16):
        for bottom,top,ww,dd,mat in ((54.5,55.22,.44,.20,'stone'),(55.22,61.20,.37,.16,'trim'),(61.20,61.39,.50,.22,'trim'),(61.39,61.61,.60,.32,'trim')):
            m.box_outward(P+mat,(u,(top+bottom)/2,zf+dd*.22),(ww,top-bottom,dd))
        if u<mid:
            z=zf+.121
            m.face(P+'sign',[(u-.112,56.24,z),(u+.112,56.24,z),(u+.112,60.90,z),(u-.112,60.90,z)],
                   [(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
    m.box_outward(P+'wall',(mid,(high+54.49)/2,zf*.5-.085),(2.72,high-54.49,zf+.14))
    # Keep relief and door in front of the solid sides; back volume closes above the hip.
    m.box_outward(P+'wall',(mid,(high+eave)/2,-.22),(2.72,high-eave,1.05))
    for y,s in ((61.60,2.85),(61.76,3.01),(61.87,3.16)):
        m.box_outward(P+'trim',(mid,y,-.10),(s,.15,.94+(s-2.85)))
    for x in (mid-1.06,mid+1.06):
        m.box_outward(P+'stone',(x,61.99,.09),(.40,.15,.41))
        m.lathe(P+'stone',(x,62.08,.09),.181,.374,[(0,.25),(.12,.63),(.29,.91),(.5,1),(.71,.91),(.88,.63),(1,.25)],18)
    c.box_outward('physics',(mid,(high+54.49)/2,.18),(2.75,high-54.49,.58))

    # Fanned visual treads meet the sloping pavement. A single collision
    # ramp under their noses keeps the wide pedestrian capsule from catching
    # simultaneous risers on the shallow treads. Retain the side boundaries.
    for top,z,ww in ((54.72,1.62,3.07),(54.86,1.24,2.83),(54.99,.90,2.59),(55.12,.58,2.36)):
        x=mid-.05; bottom=53.80; back=.25
        m.box_outward(P+'riser',(x,(top+bottom)/2,(z+back)/2),(ww,top-bottom,z-back))
        m.box_outward(P+'stone',(x,top-.027,(z+back)/2),(ww+.05,.055,z-back+.04))
    x=mid-.05
    rings=[(z,y,x-w/2,x+w/2) for z,y,w in ((1.72,54.61,3.09),(1.62,54.68,3.07),
        (1.24,54.82,2.83),(.90,54.95,2.59),(.58,55.08,2.36),(.45,55.12,2.36))]
    for (z0,y0,l0,r0),(z1,y1,l1,r1) in zip(rings,rings[1:]):
        c.face('physics',[(l0,y0,z0),(r0,y0,z0),(r1,y1,z1),(l1,y1,z1)],normal=(0,z0-z1,y1-y0))
        for side,a,b in ((-1,l0,l1),(1,r0,r1)):
            c.face('physics',[(a,y0,z0),(a,53.80,z0),(b,53.80,z1),(b,y1,z1)],normal=(side,0,0))
    return m,c


def main(base):
    anchor,yaw,w,L,foot=survey()
    path,payload,count=trim_gtab(base,foot)
    m,c=model(w,L)
    dest=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; dest.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json'; catalog=json.loads(cp.read_text())
    for id,mesh,images in ((ASSET,m,texs()),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        f=dest/(id+'.glb'); glb(f,mesh,images,id); catalog['recursos']['modelos'][id]=str(f.relative_to(ROOT))
    save(cp,catalog,1)
    p=ROOT/'assets/mapa/indice_zonas.json'; index=json.loads(p.read_text())
    if ZONE not in index['zonas']:index['zonas'].append(ZONE); save(p,index)
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Mercado de Miranda',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=anchor,rot_deg=yaw,
        snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    path.write_bytes(payload)
    print(f'{ASSET}: {anchor}, yaw {yaw:.2f}; {w:.2f} x {L:.2f} m; {count} GTAB triangles removed from {REF}')


if __name__ == '__main__':
    p=argparse.ArgumentParser(description=__doc__); p.add_argument('--base',default=BASE); main(p.parse_args().base)
