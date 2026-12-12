"""Build the exterior of Maremondo / Complejo Rhin at Plaza de Italia.

Run: python pipeline/landmarks/maremondo.py [--trim]
Build deps: numpy, Pillow, shapely>=2.1. See docs/MAREMONDO.md for references.
"""
from __future__ import annotations

import argparse
import json
import math
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from casino_sardinero import Mesh, norm
import banco_santander as exporter

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_32_14'
REF = '6838301VP3163H'
ANCHOR = np.array([1584., -1112.])
R = np.array([[.714, -.700], [.700, .714]])
R /= np.hypot(.714, .700)
BASE = 9.12
MATS = {
    'stucco': ('ddd3bf', .91, 0, 'mineral'), 'trim': ('f2ead7', .87, 0, None),
    'zocalo': ('b3a695', .96, 0, 'mineral'), 'roof': ('585d62', .97, 0, 'mineral'),
    'metalroof': ('969fa0', .8, .02, 'metalroof'), 'glass': ('31525c', .22, .27, None),
    'warmglass': ('414d49', .27, .18, None), 'dark': ('26343c', .80, .02, None),
    'steel': ('a7b7b7', .72, .05, None), 'blue': ('164e85', .85, 0, None),
    'ivory': ('f6f0d9', .92, 0, None), 'mural': ('ffffff', .93, 0, 'mural'),
    'red': ('b94433', .73, 0, None), 'yellow': ('ebc14b', .71, 0, None),
    'cyan': ('1b77a7', .73, 0, None), 'pavers': ('a29e94', .96, 0, 'pavers'),
    'boards': ('ae8d6c', .92, 0, 'boards'),
    'plant': ('506146', 1, 0, None), 'planter': ('60584a', .98, 0, None),
    'sign': ('ffffff', .90, 0, 'sign'), 'physics': ('ffffff', 1, 0, None),
}


def at(x, y, v):
    """Restaurant frame: x toward La Magda, v toward the sand."""
    return (x, y, -v)


def box(mesh, mat, x, y, v, w, h, d):
    mesh.box(mat, at(x, y, v), (w, h, d))


def slab(mesh, mat, x1, x2, v1, v2, top, thick):
    box(mesh, mat, (x1+x2)/2, top-thick/2, (v1+v2)/2, x2-x1, thick, v2-v1)


def block(mesh, mat, poly, lo, hi, cap=None):
    p = orient(poly, sign=1.)
    for a, b in zip(p.exterior.coords, list(p.exterior.coords)[1:]):
        if math.dist(a,b) < .03:
            continue
        n = norm(np.array([b[1]-a[1], 0., a[0]-b[0]]))
        mesh.face(mat, [(a[0],lo,a[1]), (b[0],lo,b[1]), (b[0],hi,b[1]), (a[0],hi,a[1])], normal=n)
    mesh.polygon(cap or mat, p, hi)


def deck(a, c, x1, x2, v1, v2, top, mat='pavers', thick=.30):
    slab(a, mat, x1, x2, v1, v2, top, thick)
    slab(c, 'physics', x1, x2, v1, v2, top, thick)


def rail(a, c, p, q, mat='trim', collision=True, balusters=True):
    p, q = np.array(p), np.array(q)
    d = np.linalg.norm(q-p)
    if d < .1:
        return
    for h, w in ((.08,.10), (.98,.10)):
        off = np.array([0,h,0])
        a.beam(mat,p+off,q+off,w)
    n = max(1, math.ceil(d/(.42 if balusters else 1.9)))
    for i in range(n+1):
        v = p+(q-p)*i/n
        a.beam(mat,v,v+[0.,1.,0.], .095 if i in (0,n) else .055)
    if collision:
        mid_xz = (q-p)*.5
        c.face('physics',[p,q,q+[0,1.,0],p+[0,1.,0]])
        # TriMesh is one-sided. Give the rail a second plane facing inward.
        offset = .04*norm(np.cross(mid_xz,(0.,1.,0.)))
        c.face('physics',[p+offset,p+offset+[0,1.,0],q+offset+[0,1.,0],q+offset])


def side_windows(a, v, x1, x2, sill, height, spacing, *, out=1, mat='glass'):
    n = max(1, round((x2-x1)/spacing))
    step = (x2-x1)/n
    for i in range(n):
        x = x1+step*(i+.5)
        w = step-.32
        box(a, 'trim', x, sill+height/2, v+.04*out, w+.11, height+.10, .13)
        box(a, mat, x, sill+height/2, v+.12*out, w-.08, height-.10, .06)
        box(a, 'steel', x, sill+height/2, v+.16*out, .055, height-.11, .06)
        box(a, 'trim', x, sill-.03, v+.10*out, w+.17, .11, .22)
    for i in range(n+1):
        x = x1+step*i
        box(a, 'stucco', x, sill+height/2+.15, v+.07*out, .18, height+.65, .22)


def stairs(a, c, x1, x2, v1, v2, top, bottom, n):
    """Visible treads and a smooth controller ramp, no vertical risers in collision."""
    for i in range(n):
        start = v1+(v2-v1)*i/n
        end = v1+(v2-v1)*(i+1)/n
        y = top+(bottom-top)*i/n
        slab(a,'boards',x1,x2,start,end+.009,y,.18)
        box(a,'boards',(x1+x2)/2,y-.105,start,(x2-x1),.19,.09)
    c.face('physics',[at(x1,top,v1),at(x2,top,v1),at(x2,bottom,v2),at(x1,bottom,v2)],normal=(0,1,0))
    # Extend the low end below the native sand, across the entire stair width.
    # This removes the vertical lip even when the sampled beach slope varies laterally.
    c.face('physics',[at(x1,bottom,v2),at(x2,bottom,v2),at(x2,bottom-.48,v2+1.75),at(x1,bottom-.48,v2+1.75)],normal=(0,1,0))
    for x in (x1+.11,x2-.11):
        a.beam('boards',at(x,top-.27,v1),at(x,bottom-.22,v2),.21,.32)
    slab(a,'boards',x1,x2,v2-.035,v2+.58,bottom,.095)
    for x in (x1,x2):
        rail(a,c,at(x,top,v1),at(x,bottom,v2),'blue',balusters=False)


def panels(a, mat, x1, x2, y1, y2, v, out=None):
    a.face(mat,[at(x1,y1,v),at(x2,y1,v),at(x2,y2,v),at(x1,y2,v)],
           [(0,1),(1,1),(1,0),(0,0)],normal=(0,0,-1 if (out if out is not None else v>0) else 1))


def images():
    out = {}
    rng = np.random.default_rng(749)
    grain = np.uint8(np.clip(rng.normal(233,8,(128,128)),0,255))
    out['mineral'] = Image.fromarray(grain).convert('RGB')
    for name, bg, dark, delta, vertical in (
        ('pavers',239,192,64,True), ('boards',233,178,20,False), ('metalroof',226,181,32,False),
    ):
        im = Image.fromarray(np.uint8(np.clip(rng.normal(bg,6,(128,128)),0,255))).convert('RGB')
        draw = ImageDraw.Draw(im)
        for i in range(0,128,delta):
            draw.line((0,i,128,i),fill=(dark,)*3,width=2)
            if vertical:
                draw.line((i,0,i,128),fill=(dark,)*3,width=2)
        out[name] = im
    # Original color study, not a copy of the Orallo mural or a street-view crop.
    mural = Image.new('RGB',(192,352),'#68aaa9')
    d = ImageDraw.Draw(mural)
    for i in range(28):
        y = int(rng.integers(0,352)); x = int(rng.integers(-50,192))
        d.polygon([(x,y),(x+70,y-20),(x+130,y+2),(x+70,y+18)],
                  fill=('#257ca0','#a8cbd3','#7abfcd','#e4c879')[i%4])
    for x,y,s in ((86,65,42),(53,182,35),(131,255,38)):
        d.ellipse((x-s*.33,y-s*.7,x+s*.33,y-s*.03),fill='#e5c091')
        d.polygon([(x,y),(x+s,y+s*.7),(x,y+s*1.4),(x-s*.75,y+s*.74)],fill='#ecdfb9',outline='#24597c',width=4)
        d.polygon([(x-s*.9,y+s),(x+s,y+s*.7),(x-s*.28,y+s*1.5)],fill='#448263')
    out['mural'] = mural
    sign = Image.new('RGB',(512,88),'#263438')
    d = ImageDraw.Draw(sign)
    font = ImageFont.truetype('DejaVuSans.ttf',62)
    d.text((256,41),'maremondo',fill='#f5f1ea',font=font,anchor='mm')
    d.ellipse((169,16,179,26),fill='#58bdcb')
    out['sign'] = sign
    return out


def main_build(a,c,parts):
    # The low end follows part 2; part 4 supplies the curved shoulder and exact
    # parcel edge. The reference roof is much lower than the generic extrusion.
    main = parts['part4'].simplify(.055, preserve_topology=True)
    low = parts['part2'].simplify(.055, preserve_topology=True)
    block(a,'stucco',main,4.6,12.75,'roof')
    block(c,'physics',main,4.5,12.75)
    block(a,'zocalo',low,3.8,9.1,'pavers')
    block(c,'physics',low,3.8,9.1)
    for x in (-23.,-12.,-.7,10.7):
        box(a,'stucco',x,6.9,-1.0,.45,3.9,.45)
    # Promenade: dark portrait glazing, stone surrounds, thin white cornice.
    side_windows(a,-14.72,-23.6,11.4,9.26,2.45,2.48,out=-1,mat='warmglass')
    for levels in ((12.42,.22,.47),(12.78,.22,.40)):
        y,h,d = levels
        box(a,'trim',-6.02,y,-14.68,36.4,h,d)
    box(a,'dark',-13.45,13.11,-14.58,6.36,.96,.12)
    panels(a,'sign',-16.55,-10.35,12.66,13.55,-14.66)
    # Retaining feet and the return of the glazing toward the northwest terrace.
    for v in (-11.7,-8.4,-5.1,-1.85,1.45):
        box(a,'trim',-24.28,10.58,v,.15,2.63,2.93)
        box(a,'glass',-24.38,10.58,v,.08,2.44,2.75)
        box(a,'steel',-24.43,10.58,v,.07,2.42,.066)
    box(a,'trim',-24.28,12.59,-5.1,.32,.27,19.1)
    for v in (-12.0,-8.8,-5.7):
        box(a,'trim',12.08,10.61,v,.20,2.52,2.56)
        box(a,'glass',12.22,10.61,v,.12,2.33,2.30)
    # Jettied beach side and arcs (polygon shoulder preserved above).
    side_windows(a,4.67,-23.85,2.9,9.35,2.35,2.57)
    side_windows(a,8.3,-23.65,-2.05,6.22,1.83,2.48)
    box(a,'trim',-10.15,12.60,4.68,27.5,.35,.42)
    box(a,'blue',-11.75,8.77,8.42,23.5,.16,.20)
    for x in (-22.5,-17.5,-12.5,-7.5,-2.5):
        box(a,'trim',x,5.52,8.29,.22,2.41,.21)
    # A roof-mounted Orallo tower, with a white plinth, splayed landings,
    # and the red, yellow and blue tubular frame observed in street photos.
    tower = parts['part5']
    block(a,'trim',tower,12.75,13.88,'roof')
    block(c,'physics',tower,12.75,13.88)
    tx,tv = -.88,-6.74
    box(a,'stucco',tx,17.16,tv,3.05,6.64,2.75)
    box(c,'physics',tx,17.16,tv,3.05,6.64,2.75)
    panels(a,'mural',tx-1.52,tx+1.52,14.0,20.43,tv-1.397)
    panels(a,'mural',tx-1.52,tx+1.52,14.0,20.43,tv+1.397,out=True)
    for x,n in ((tx-1.532,-1),(tx+1.532,1)):
        a.face('mural',[at(x,14,tv-1.3),at(x,14,tv+1.3),at(x,20.45,tv+1.3),at(x,20.45,tv-1.3)],
               [(0,1),(1,1),(1,0),(0,0)],normal=(n,0,0))
    # Selected entry bays have their own transom and handles, not an uninterrupted glass wall.
    for x in (-17.55,-5.2,4.8):
        box(a,'trim',x,11.17,-14.91,2.07,.13,.08)
        for offset in (-.16,.16):
            box(a,'steel',x+offset,10.37,-14.985,.038,.37,.043)
    for x in (-21.5,-14.4,-9.5,-2.3,2.45,7.5):
        terrace_details(a,x,-15.63,9.04,umbrella=False)
    for off,y in ((.28,16.2),(.42,18.38),(.19,20.1)):
        box(a,'trim',tx+.12,y,tv,3.85+off,.20,3.85+off)
        for x in (tx-2.02,tx+2.14):
            box(a,'steel',x,y+.33,tv,.06,.68,3.82)
    frame = (
        ('red', [(-2.76,14.4,-8.66),(-2.76,19.95,-8.66),(-1.9,21.55,-7.32),(.92,21.05,-7.55),(1.92,19.7,-8.4)]),
        ('cyan',[(-1.65,13.97,-5.33),(-1.65,19.0,-4.27),(-1.19,21.95,-4.76),(.28,22.02,-4.78),(.71,20.24,-4.85)]),
        ('yellow',[(-3.17,16.52,-8.44),(2.26,18.14,-8.49),(2.45,18.8,-4.66),(-3.05,18.58,-4.43)]),
    )
    for color, pts in frame:
        for p,q in zip(pts,pts[1:]):
            a.beam(color,at(*p),at(*q),.21)
            a.sphere(color,at(*q),.115,8)
    for x,v in [(-15.,-8.),(-10.,-2.),(6.2,-9.9),(8.3,-4.0)]:
        box(a,'roof',x,12.87,v,1.28,.30,1.05)
        box(a,'steel',x,13.08,v,.93,.28,.78)


def terrace_details(a,u,v,y,umbrella=True):
    a.cylinder('dark',at(u,y,v),.06,.76,8)
    a.cylinder('ivory',at(u,y+.76,v),.48,.082,14)
    for off in (-.74,.74):
        x = u+off
        box(a,'dark',x,y+.27,v,.43,.10,.44)
        box(a,'steel',x+off*.31,y+.49,v,.07,.52,.38)
        for dz in (-.16,.16):
            box(a,'steel',x,y+.13,v+dz,.38,.25,.055)
    if umbrella:
        a.cylinder('ivory',at(u,y+.80,v),.046,1.66,8)
        for i in range(8):
            t1,t2=math.tau*i/8,math.tau*(i+1)/8
            a.face('ivory',[at(u,y+2.54,v),at(u+1.44*math.cos(t1),y+2.07,v+1.44*math.sin(t1)),
                            at(u+1.44*math.cos(t2),y+2.07,v+1.44*math.sin(t2))],normal=(0,1,0))
            a.beam('ivory',at(u+1.44*math.cos(t1),y+2.04,v+1.44*math.sin(t1)),
                   at(u+1.44*math.cos(t2),y+2.04,v+1.44*math.sin(t2)),.062)


def terrace_build(a,c):
    # Two paved wings are on promenade level, above a lower beach frontage.
    deck(a,c,-55.1,-24.1,-14.9,8.42,BASE)
    deck(a,c,12.,39.2,-13.65,8.7,BASE)
    for x1,x2,v in ((-55.1,-24.15,8.39),(12.05,35.7,8.67)):
        rail(a,c,at(x1,BASE,v),at(x2,BASE,v))
        for x in np.arange(x1+.65,x2,.79):
            box(a,'trim',x,BASE+.48,v,.10,.72,.14)
        for x in np.arange(x1+1.15,x2,3.4):
            box(a,'stucco',x,6.41,v-.21,.38,4.77,.44)
        for m, y, h in (('stucco',5.5,2.35),('trim',8.42,.33)):
            box(a,m,(x1+x2)/2,y,v-.3,x2-x1,h,.46)
        side_windows(a,v-.052,x1+.14,x2-.19,5.8,1.48,2.38)
    for x in (-55.09,39.18):
        rail(a,c,at(x,BASE,-8.7),at(x,BASE,8.58),'trim')
        box(a,'zocalo',x,6.49,-.2,.27,4.63,17.30)
    # Street apron meets the existing sidewalks; the terrain continues under the slabs.
    deck(a,c,-53.6,37.5,-18.25,-14.87,9.04,'pavers',.15)
    deck(a,c,12.08,38.8,-14.91,-13.63,9.09,'pavers',.16)
    deck(a,c,-23.98,11.95,-14.91,-14.53,9.04,'pavers',.14)
    # Transition to the street follows actual sampled grade at the curb.
    for x1,x2 in ((-55.1,-24.1),(12.,39.2)):
        for x in np.arange(x1+1.2,x2-1.2,5.0):
            for v in (-8.8,-4.8):
                terrace_details(a,float(x),v,BASE,umbrella=(x<0 and v==-4.8))
    # La Amura: low glazed dining room on the north-west portion.
    x1,x2,v1,v2 = -54.3,-31.6,1.15,8.21
    for x in np.linspace(x1,x2,9):
        for v in (v1,v2):
            box(a,'trim',float(x),BASE+1.36,v,.12,2.73,.12)
    for xa,xb in ((x1,-46.3),(-43.9,-37.4),(-35.2,x2)):
        box(a,'glass',(xa+xb)/2,BASE+1.45,v1,xb-xa,2.68,.10)
        box(c,'physics',(xa+xb)/2,BASE+1.45,v1,xb-xa,2.68,.10)
    box(a,'trim',(x1+x2)/2,BASE+2.65,v1,x2-x1,.17,.22)
    box(a,'glass',(x1+x2)/2,BASE+1.33,v2-.04,x2-x1,2.5,.11)
    for x in (x1,x2):
        box(a,'glass',x,BASE+1.33,(v1+v2)/2,.10,2.5,v2-v1)
        for v in np.linspace(v1,v2,4):
            box(a,'trim',x,BASE+1.36,float(v),.10,2.73,.12)
        box(c,'physics',x,BASE+1.33,(v1+v2)/2,.1,2.5,v2-v1)
    box(c,'physics',(x1+x2)/2,BASE+1.33,v2,x2-x1,2.5,.1)
    deck(a,c,x1-.23,x2+.19,v1-.28,v2+.28,BASE+2.85,'metalroof',.17)
    # Lower level: beach doors and a fan-shaped chiringuito canopy.
    deck(a,c,1.9,31.5,7.72,13.4,6.13,'boards',.25)
    deck(a,c,31.5,35.43,7.72,12.1,6.13,'boards',.25)
    rail(a,c,at(13.47,6.13,13.31),at(31.44,6.13,13.31),'blue',balusters=False)
    rail(a,c,at(31.44,6.13,13.31),at(31.44,6.13,12.03),'blue',balusters=False)
    rail(a,c,at(31.44,6.13,12.03),at(35.40,6.13,12.03),'blue',balusters=False)
    for x in (2.1,7.3,13.0,19.0,25.0,31.3):
        box(a,'stucco',x,5.49,12.88,.24,1.19,.36)
    a.beam('zocalo',at(1.95,5.91,13.28),at(31.41,5.91,13.28),.18)
    stairs(a,c,10.65,13.35,13.41,18.9,6.13,4.56,10)
    # Walkable upper-to-beach steps at the south-east end; retain the open approach.
    stairs(a,c,35.75,39.04,8.73,19.0,BASE,4.52,28)
    rail(a,c,at(35.73,BASE,8.66),at(35.75,BASE,8.74))
    for x in (19.,24.,29.):
        terrace_details(a,x,11.35,6.13,umbrella=x!=24.)
    # White low walls and blue shutters at the corner visible from the sand.
    for x in (13.7,17.9,22.1,26.3,30.5,34.5):
        box(a,'blue',x,7.0,8.43,2.37,1.27,.11)
    center = (4.05,8.55)
    box(a,'stucco',4.05,6.80,9.23,6.8,1.35,1.53)
    box(c,'physics',4.05,6.80,9.23,6.8,1.35,1.53)
    box(a,'blue',4.0,6.76,10.02,4.85,.85,.18)
    for i in range(13):
        t1 = -.12+math.pi*i/13
        t2 = -.12+math.pi*(i+1)/13
        u1,v1=center[0]+6.42*math.cos(t1),center[1]+6.42*math.sin(t1)
        u2,v2=center[0]+6.42*math.cos(t2),center[1]+6.42*math.sin(t2)
        a.face('ivory',[at(center[0],8.61,center[1]),at(u1,7.58,v1),at(u2,7.58,v2)],normal=(0,1,0))
        a.beam('trim',at(center[0],8.63,center[1]),at(u1,7.61,v1),.065)
        a.beam('trim',at(u1,7.60,v1),at(u2,7.60,v2),.085)
        if i in (2,6,10):
            c.cylinder('physics',at(u1,6.05,v1),.07,1.52,8)
            a.cylinder('trim',at(u1,6.05,v1),.075,1.52,10)
    for x in (-50.,-46.,-42.,-38.,-34.,-29.2,15.,20.,25.,30.,35.):
        box(a,'planter',x,BASE+.21,-12.4,1.9,.42,.67)
        for du in (-.59,0,.59):
            a.sphere('plant',at(x+du,BASE+.58,-12.4),.43,8,.66)


def local_parts():
    data = json.loads((CHUNK/'buildings_and_pois.json').read_text())
    b = next(b for b in data['buildings'] if b['ref_catastro']==REF)
    cc = np.array(data['chunk_center_world_xz'])
    parts = {p['part_id'].split('_')[-1]: Polygon((np.array(p['outer_ring_local'])+cc-ANCHOR)@R).buffer(0)
             for p in b['parts']}
    return parts,cc


def transform(mesh):
    for mat, data in mesh.b.items():
        v = np.asarray(data)
        v[:,[0,2]] = v[:,[0,2]]@R.T
        v[:,[3,5]] = v[:,[3,5]]@R.T
        mesh.b[mat] = v.tolist()


def trim(center,parts):
    zone=union_all([Polygon(np.asarray(parts[key].exterior.coords)@R.T+ANCHOR-center)
                    for key in ('part2','part4','part5')]).buffer(.055)
    path=CHUNK/'buildings_mesh.bin'
    src=path.read_bytes()
    magic,version,groups=struct.unpack_from('<4sII',src)
    if (magic,version,groups)!=(b'GTAB',2,12):
        raise ValueError('Unexpected buildings_mesh.bin format')
    at=12; out=bytearray(src[:at]); removed=0
    for _ in range(groups):
        nv,ni=struct.unpack_from('<II',src,at); at+=8
        vp=np.frombuffer(src,dtype='<f4',offset=at,count=nv*3).reshape(-1,3)
        xyz=src[at:at+24*nv]; at+=24*nv
        idx=np.frombuffer(src,dtype='<i4',offset=at,count=ni).reshape(-1,3); at+=ni*4
        keep=~intersects_xy(zone,vp[:,0],vp[:,2])[idx].all(axis=1)
        clean=idx[keep]; removed+=int((~keep).sum())
        out+=struct.pack('<II',nv,clean.size)+xyz+clean.astype('<i4').tobytes()
    if at!=len(src) or not 120<=removed<=500:
        raise ValueError(f'Expected original Maremondo extrusion: removed {removed} faces; no file written')
    print(f'Removed {removed} generic Maremondo faces; kiosk retained')
    path.write_bytes(out)


def zone():
    def write(path,payload,indent=1):
        path.write_text(json.dumps(payload,ensure_ascii=False,indent=indent)+'\n')
    z=ROOT/'assets/mapa/zonas/sardinero/maremondo'
    z.mkdir(parents=True,exist_ok=True)
    write(z/'zona.json', {'id':'sardinero/maremondo','nombre':'Maremondo y terrazas del antiguo Rhin','activa':True,'version':1},2)
    loc=ANCHOR.tolist()
    items=[{'id':'maremondo','asset_id':'maremondo','pos_xz':loc,'snap_to_ground':False,'is_building':True,
            'collision_asset_id':'maremondo_colision','collision_layer':4},
           ]
    for i,x in enumerate((-24.2,-15.,-5.8,4.25,13.7,34.4)):
        world=np.array([x,16.7])@R.T+ANCHOR
        items.append({'id':f'maremondo_paseo_arbol_{i+1:02d}','asset_id':'pollard','pos_xz':[round(c,2) for c in world],
                      'snap_to_ground':True,'rot_deg':35*i,'scale':.87 if i%2 else 1.0})
    write(z/'objetos.json', {'items':items})
    index=ROOT/'assets/mapa/indice_zonas.json'
    zi=json.loads(index.read_text())
    if 'sardinero/maremondo' not in zi['zonas']:
        zi['zonas'].append('sardinero/maremondo'); write(index,zi,2)
    index=ROOT/'assets/biblioteca/catalogo/indice.json'
    zi=json.loads(index.read_text())
    for model in ('maremondo','maremondo_colision'):
        zi['recursos']['modelos'][model]=f'assets/biblioteca/local/sardinero/maremondo/modelos/{model}.glb'
    write(index,zi)


def main():
    args=argparse.ArgumentParser(description=__doc__)
    args.add_argument('--trim',action='store_true',help='Remove only Maremondo triangles from the original GTAB')
    cfg=args.parse_args()
    a,c=Mesh(),Mesh()
    parts,center=local_parts()
    main_build(a,c,parts)
    terrace_build(a,c)
    if cfg.trim:
        trim(center,parts)
    exporter.MATS=MATS
    directory=ROOT/'assets/biblioteca/local/sardinero/maremondo/modelos'
    directory.mkdir(parents=True,exist_ok=True)
    imgs=images()
    for mesh,model,name in ((a,'maremondo','Maremondo exterior'),(c,'maremondo_colision','Maremondo collision')):
        transform(mesh)
        exporter.glb(directory/f'{model}.glb',mesh,imgs,name)
    zone()


if __name__=='__main__':
    main()
