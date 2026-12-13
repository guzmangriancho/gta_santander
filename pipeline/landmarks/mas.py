"""Whole MAS envelope, Calle Rubio 6, and reusable exhibition sign, Santander."""
import argparse
import json
import math
import random
import struct
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import LineString, Polygon
from shapely.geometry.polygon import orient
from shapely.ops import split
from hernan_cortes import ground
from mortera_iglesia import Mesh, MATS, glb

ROOT = Path(__file__).resolve().parents[2]
CHUNK = ROOT / 'data/processed/world/chunks/c_27_12'
ASSET = 'assets/biblioteca/local/centro/mas/modelos'
ZONE = 'centro/mas'
REF = '4427024VP3142E'
ORIGIN = np.array((-905., -48.))
PART_IDS = {f'ES.SDGC.BU.{REF}_part{i}' for i in (6, 7, 8)}
MATS.update({
    'mas_wall': ('e8e2d5', .94, 0, None), 'mas_trim': ('f5efe1', .9, 0, None),
    'mas_recess': ('c7beac', .94, 0, None), 'mas_stone': ('ffffff', .95, 0, 'mas_ashlar'),
    'mas_portal': ('d0bea3', .9, 0, None), 'mas_dark': ('262929', .78, .05, None),
    'mas_wood': ('624534', .78, 0, None), 'mas_glass': ('33454b', .36, .12, None),
    'mas_amber': ('b69860', .48, 0, None), 'mas_roof': ('ffffff', .94, 0, 'mas_tile'),
    'mas_sky': ('809ca3', .35, .08, None), 'mas_metal': ('b8b2a3', .65, .22, None),
    'mas_lamp': ('fff0ce', .5, 0, None), 'mas_word': ('ffffff', .83, 0, 'mas_word'),
    'mas_sign': ('ffffff', .92, 0, 'mas_sign'),
})


def parcel():
    d = json.loads((CHUNK / 'buildings_and_pois.json').read_text())
    p = next(b for b in d['buildings'] if b['ref_catastro'] == REF)
    assert PART_IDS <= {part['part_id'] for part in p['parts']}
    return d, p


def textures():
    rng = random.Random(426)
    ash = Image.new('RGB', (256, 256), '#736657'); d = ImageDraw.Draw(ash)
    for j in range(8):
        for i in range(-1, 4):
            x, y = i*86 + 42*(j%2), j*32
            k = rng.randint(-12, 12)
            d.rectangle((x+2,y+2,x+85,y+31), fill=(163+k,148+k,125+k))
            for _ in range(260):
                u, v = rng.randrange(x+2,x+85), rng.randrange(y+2,y+31)
                k2 = k + rng.randrange(-15,16)
                d.point((u,v), fill=(163+k2,148+k2,125+k2))
            d.line((x+3,y+2,x+84,y+2), fill=(191+k,175+k,152+k))
    roof = Image.new('RGB', (256, 256), '#704d3f'); d = ImageDraw.Draw(roof)
    for j in range(16):
        for i in range(16):
            x,y=i*16,j*16; k = rng.randrange(-12, 13)
            d.rectangle((x+1,y+1,x+15,y+15), fill=(151+k,90+k,62+k))
            d.line((x+4,y+1,x+4,y+14),fill=(176+k,106+k,77+k),width=2)
            d.line((x+1,y+13,x+15,y+13),fill=(129+k,72+k,49+k))
    word = Image.new('RGB',(256,96),'#242627'); d = ImageDraw.Draw(word)
    face = ImageFont.truetype('DejaVuSerif.ttf',74)
    d.text((128,46),'MAS',font=face,fill='#fff6e5',anchor='mm')
    sign = Image.new('RGB',(240,386),'#f5eee1'); d = ImageDraw.Draw(sign)
    bold = lambda n: ImageFont.truetype('DejaVuSans-Bold.ttf', n)
    d.rectangle((0,0,239,61), fill='#262829'); d.text((16,33),'MAS',font=bold(31),fill='white',anchor='lm')
    d.polygon(((12,198),(125,80),(224,118),(109,242)), fill='#bc5e47')
    d.ellipse((94,93,198,197),fill='#507e7e'); d.polygon(((34,215),(103,122),(188,225)),fill='#ddac55')
    d.text((15,269),'SALA DE',font=bold(26),fill='#1e2425'); d.text((15,299),'EXPOSICIONES',font=bold(23),fill='#1e2425')
    d.text((15,350),'RUBIO 6  /  SANTANDER',font=bold(14),fill='#4e5350')
    return {'mas_ashlar': ash, 'mas_tile': roof, 'mas_word': word, 'mas_sign': sign}


class Elevation:
    """u to viewer's right, d projects out of the wall; y is absolute."""
    def __init__(self, mesh, center, along):
        self.mesh = mesh
        self.center = np.asarray(center)
        self.along = np.asarray(along) / np.linalg.norm(along)
        self.normal = np.array((-self.along[1], self.along[0]))

    def xyz(self, u, y, d):
        x,z = self.center + u*self.along + d*self.normal
        return float(x), y, float(z)

    def plane(self, mat, pts, d, uv=None):
        self.mesh.face(mat,[self.xyz(u,y,d) for u,y in pts],uv, (self.normal[0],0,self.normal[1]))

    def box(self, mat, u, y, d, w, h, depth):
        corners = [self.xyz(u+i*w/2, y+j*h/2, d+k*depth/2) for i,j,k in
                   ((-1,-1,-1),(1,-1,-1),(1,-1,1),(-1,-1,1),(-1,1,-1),(1,1,-1),(1,1,1),(-1,1,1))]
        dx,dz = self.normal; ux,uz = self.along
        for ids, normal in (((0,1,2,3),(0,-1,0)),((4,7,6,5),(0,1,0)),((0,4,5,1),(-dx,0,-dz)),
                            ((1,5,6,2),(ux,0,uz)),((2,6,7,3),(dx,0,dz)),((3,7,4,0),(-ux,0,-uz))):
            self.mesh.face(mat,[corners[i] for i in ids],normal=normal)

    def beam(self, mat, u,y,d, v,z,e, w):
        self.mesh.beam(mat,self.xyz(u,y,d),self.xyz(v,z,e),w)

    def panel(self, mat, u,y,d,w,h):
        self.plane(mat,[(u-w/2,y-h/2),(u+w/2,y-h/2),(u+w/2,y+h/2),(u-w/2,y+h/2)],d,
                   [(0,1),(1,1),(1,0),(0,0)])

    def window(self,u,y,w,h,d=.045,mat='mas_glass',bars=False):
        self.box('mas_trim',u,y,d-.035,w+.29,h+.27,.19)
        self.box('mas_wood',u,y,d+.075,w+.08,h+.08,.08)
        self.panel(mat,u,y,d+.122,w,h)
        self.box('mas_trim',u,y-h/2-.14,d+.09,w+.43,.15,.25)
        for f in (-.25,0,.25):
            if bars or f == 0:
                self.box('mas_dark' if bars else 'mas_wood',u+w*f,y,d+.17,.043,h,.043)
        for f in ([-.29,0,.29] if bars else [0]):
            self.box('mas_dark' if bars else 'mas_wood',u,y+h*f,d+.17,w,.047,.045)

    def arch(self,u,s,r,h,d,mat='mas_trim',fill=None,width=.20,depth=.13):
        arc = lambda i, extra: (u+(r+extra)*math.cos(math.pi*i/20),s+(h+extra)*math.sin(math.pi*i/20))
        for i in range(20):
            a,b,c,e = arc(i,0),arc(i+1,0),arc(i+1,width),arc(i,width)
            if fill: self.plane(fill,[(u,s),a,b],d-depth-.02)
            self.plane(mat,[a,b,c,e],d)
            for p,q,sg in [(a,b,-1),(e,c,1)]:
                t = (i+.5)*math.pi/20
                n=self.along*math.cos(t)*sg
                self.mesh.face(mat,[self.xyz(*p,d),self.xyz(*q,d),self.xyz(*q,d-depth),self.xyz(*p,d-depth)],normal=(n[0],math.sin(t)*sg,n[1]))

    def pediment(self,u,y,w,h,d,mat='mas_trim'):
        self.plane('mas_wall',[(u-w/2,y),(u+w/2,y),(u,y+h)],d-.09)
        self.box(mat,u,y,d-.04,w+.26,.13,.24)
        self.beam(mat,u-w/2,y,d,u,y+h,d,.14)
        self.beam(mat,u,y+h,d,u+w/2,y,d,.14)

    def column(self,u,y,d,h,r,mat='mas_trim'):
        self.box(mat,u,y+.11,d,2.55*r,.22,2.55*r)
        self.mesh.lathe(mat,self.xyz(u,y+.17,d),r,h-.33,[(0,1.14),(.05,1.04),(.14,.90),(.76,.80),(.93,.87),(1,1.13)],16)
        self.box(mat,u,y+h-.105,d,2.65*r,.21,2.65*r)

    def balusters(self,y,u0,u1,d,mat='mas_trim',spacing=.37):
        self.box(mat,(u0+u1)/2,y+.05,d,u1-u0+.12,.10,.27)
        self.box(mat,(u0+u1)/2,y+.64,d,u1-u0+.15,.13,.26)
        for u in np.linspace(u0,u1,max(2,round((u1-u0)/spacing)+1)):
            self.mesh.lathe(mat,self.xyz(float(u),y+.10,d),.09,.49,[(0,.90),(.19,.65),(.43,.97),(.64,.69),(1,.91)],8)

    def finial(self,u,y,d,r,h,mat='mas_trim',stepped=False):
        self.box(mat,u,y+.10,d,2.55*r,.20,2.50*r)
        profile = [(0,1),(.29,.85),(.31,.65),(.51,.62),(.54,.44),(.73,.34),(.88,.22),(1,0)] if stepped else [(0,.5),(.18,.76),(.44,1),(.71,.88),(.91,.52),(1,0)]
        self.mesh.lathe(mat,self.xyz(u,y+.20,d),r,h,profile,12)


def loft(mesh, poly, low, high, mat):
    ring = np.asarray(orient(poly,sign=1).exterior.coords)
    for a,b in zip(ring,ring[1:]):
        dx,dz=b-a
        mesh.face(mat,[(a[0],low,a[1]),(b[0],low,b[1]),(b[0],high,b[1]),(a[0],high,a[1])],normal=(dz,0,-dx))


def roof_skin(mesh, poly, east, north, center, eave, rise, mat):
    # Two continuous planes with a long ridge, clipped to the original polygon.
    h = lambda p: eave + max(0, rise - .36*abs(float(np.dot(p-center,east))))
    axis = LineString([center-80*north,center+80*north])
    for piece in split(poly,axis).geoms:
        for tri in constrained_delaunay_triangles(piece).geoms:
            pts = [np.asarray(p) for p in list(tri.exterior.coords)[:3]]
            normal = np.cross(np.array([pts[1][0]-pts[0][0], h(pts[1])-h(pts[0]),pts[1][1]-pts[0][1]]),
                              np.array([pts[2][0]-pts[0][0], h(pts[2])-h(pts[0]),pts[2][1]-pts[0][1]]))
            if normal[1] < 0: normal=-normal
            uv = [(float(np.dot(p-center,east))*.28,float(np.dot(p-center,north))*.28) for p in pts]
            mesh.face(mat,[(p[0],h(p),p[1]) for p in pts],uv,normal)
    ring = np.asarray(orient(poly,sign=1).exterior.coords)
    for a,b in zip(ring,ring[1:]):
        dx,dz=b-a
        da,db=float(np.dot(a-center,east)),float(np.dot(b-center,east))
        cut=[a,a+da/(da-db)*(b-a),b] if da*db<0 else [a,b]
        for q,r in zip(cut,cut[1:]):
            mesh.face(mat,[(q[0],eave-.04,q[1]),(r[0],eave-.04,r[1]),(r[0],h(r),r[1]),(q[0],h(q),q[1])],normal=(dz,0,-dx))
    return h


def rubio(mesh, center, direction):
    f = Elevation(mesh,center,direction)
    b = 8.85
    f.panel('mas_wall',0,11.94,.028,10.28,3.76)
    f.panel('mas_stone',0,b+.60,.032,10.28,1.52)
    for y in (10.2,10.85,11.48,12.12):
        f.box('mas_recess',0,y,.025,10.22,.036,.026)
    for y,h,d in ((12.76,.20,.20),(12.96,.19,.30),(13.11,.17,.39),(19.45,.23,.39),
                  (19.65,.13,.27),(22.23,.19,.29),(22.43,.17,.34)):
        f.box('mas_trim',0,y,d/2-.018,10.29,h,d)
    f.box('mas_trim',0,10.38,.075,2.03,3.05,.37)
    f.box('mas_dark',0,10.24,.193,1.68,2.76,.16)
    f.panel('mas_amber',0,10.14,.281,1.42,2.34)
    f.box('mas_wood',0,10.14,.284,.052,2.34,.038)
    f.box('mas_stone',0,8.91,.17,1.70,.13,.41)
    f.panel('mas_word',0,11.68,.294,1.62,.50)
    f.box('mas_portal',0,12.28,.14,1.73,.31,.20)
    for u in (-3.03,3.03):
        f.window(u,10.88,1.17,2.05,mat='mas_amber',bars=True)
        f.window(u,15.52,.96,1.88)
        f.window(u,17.25,.80,.80,mat='mas_amber')
        f.window(u,21.05,.97,1.66,bars=True)
        f.mesh.disc('mas_lamp',f.xyz(u*.55,11.33,.12),.125,(f.normal[0],0,f.normal[1]),16)
    f.window(0,15.67,2.00,2.25,mat='mas_amber',bars=True)
    f.arch(0,17.12,1.06,.85,.21,fill='mas_amber',width=.19,depth=.12)
    for u in (-.52,0,.52):
        f.box('mas_wood',u,17.44,.085,.051,.66 if not u else .53,.056)
    f.box('mas_wood',0,17.30,.081,1.98,.044,.05)
    f.box('mas_wood',0,17.62,.080,1.50,.048,.052)
    f.window(0,20.82,1.60,1.31,bars=True)
    f.pediment(0,21.65,2.24,.44,.24)
    for u in (-1.93,1.93):
        f.box('mas_trim',u,13.27,.20,.92,.47,.53)
        f.box('mas_wall',u,14.06,.11,.77,1.05,.38)
        f.box('mas_trim',u,14.66,.24,.89,.22,.56)
        f.column(u,14.75,.32,4.60,.31)
        f.box('mas_trim',u,19.44,.31,.85,.37,.63)
        f.box('mas_trim',u,12.49,.24,.62,.36,.39)
    for u in (-4.55,4.55):
        f.box('mas_trim',u,16.29,.10,.61,5.73,.29)
        f.box('mas_trim',u,20.88,.09,.62,2.63,.31)
        for y in (13.53,14.05,19.12,19.38,22.04):
            f.box('mas_trim',u,y,.14,.84,.14,.38)
    # First-floor balustrade and the prominent balcony at the upper level.
    for y,w,d in ((14.35,2.02,.30),(19.73,4.75,.61)):
        f.box('mas_trim',0,y-.07,d/2,w+.17,.24,d+.08)
        if d < .4:
            for u in np.linspace(-.91,.91,12): f.box('mas_dark',float(u),y+.205,d,.033,.40,.033)
            f.box('mas_dark',0,y+.409,d,w,.047,.048)
        else:
            f.balusters(y,-w/2,w/2,d)
    f.balusters(22.50,-4.77,-2.48,.17)
    f.balusters(22.50,2.48,4.77,.17)
    f.pediment(0,22.48,5.15,1.02,.25)
    for u,r,h in ((-4.69,.19,.75),(-4.22,.16,.57),(-2.55,.15,.30),(2.55,.15,.30),(4.22,.16,.57),(4.69,.19,.75)):
        f.finial(u,23.11 if abs(u)>3 else 22.67,.14,r,h,stepped=abs(u)>3)
    return f


def garden(mesh,a,b,port_center,port_along):
    v=np.asarray(b)-a
    w=float(np.linalg.norm(v)); f=Elevation(mesh,(a+b)*.5,v)
    low=float(min(ground(*a),ground(*b))-.15)
    f.box('mas_stone',0,low+.35,.014,w-.2,1.15,.073)
    for y,h,d in ((13.42,.15,.19),(17.99,.17,.29),(18.17,.16,.37),(22.26,.24,.33),(22.46,.12,.30)):
        f.box('mas_trim',0,y,d/2-.05,w-.06,h,d)
    for u in np.linspace(-w/2+1.72,w/2-1.72,6):
        u=float(u)
        f.window(u,15.90,1.65,2.75,bars=True)
        f.arch(u,17.14,1.0,.47,.20,fill='mas_recess',width=.16)
        f.mesh.disc('mas_trim',f.xyz(u,17.35,.222),.13,(f.normal[0],0,f.normal[1]),15)
        f.window(u,20.33,1.08,1.79)
        f.pediment(u,21.43,1.70,.37,.22)
    for u in np.linspace(-w/2+.31,w/2-.31,7):
        u=float(u)
        f.box('mas_trim',u,15.58,.074,.29,4.76,.23)
        f.box('mas_trim',u,20.14,.075,.29,3.74,.23)
        for y in (13.47,17.87,18.28,22.03): f.box('mas_trim',u,y,.11,.52,.16,.31)
    f.balusters(22.51,-w/2+.20,w/2-.20,.12,spacing=.47)
    for u in (-w/2+.35,-w/2+2.8,-.2,w/2-2.9,w/2-.4):
        f.finial(u,23.14,.13,.15,.59 if abs(u)>w/3 else .37,stepped=abs(u)>w/3)

    # The west portico belongs to the MAS, not to the separate library wing.
    # It is glazed behind the real arched aperture; the museum interior is not built.
    p=Elevation(mesh,port_center,port_along)
    y0=13.85; spring=16.96; top=19.77
    for u in (-2.88,2.88):
        p.box('mas_portal',u,16.71,-.12,1.12,5.73,.44)
        p.column(u,14.05,.31,5.40,.34,'mas_portal')
        p.box('mas_trim',u,14.00,.24,1.10,.34,.66)
        p.box('mas_portal',u,19.60,.21,1.15,.42,.72)
    # Ashlar substructure is part of the museum. Add the barred lower bay
    # and the parapet of the original balcony without laying any new ground.
    p.window(-1.53,11.55,1.44,1.70,d=.005,mat='mas_dark',bars=True)
    p.box('mas_portal',0,13.78,-.01,10.05,.18,.27)
    p.balusters(13.85,-4.63,-3.47,.06,'mas_portal',spacing=.27)
    p.balusters(13.85,3.47,4.62,.06,'mas_portal',spacing=.27)
    for u in (-4.57,4.56): p.finial(u,14.52,.10,.16,.26,'mas_portal')
    for u in (-4.65,4.65):
        p.box('mas_portal',u,16.68,-.15,.62,5.65,.47)
        p.column(u,14.12,.18,5.18,.235,'mas_portal')
    for u in (-3.76,3.76):
        p.box('mas_recess',u,16.0,-.11,.67,4.26,.20)
        p.window(u,16.41,.56,2.55,d=.01,mat='mas_dark')
        p.arch(u,17.50,.34,.38,.17,mat='mas_portal',fill='mas_dark',width=.11)
    p.box('mas_dark',0,15.44,-.47,4.76,3.19,.19)
    p.arch(0,spring,2.28,1.43,.08,mat='mas_portal',width=.24,depth=.33)
    p.arch(0,spring,2.27,1.42,-.14,mat='mas_portal',fill='mas_glass',width=.075,depth=.06)
    p.panel('mas_glass',0,15.40,-.33,4.53,3.14)
    for u in (-1.62,-.81,0,.81,1.62): p.box('mas_dark',u,15.51,-.28,.076,3.16,.09)
    for y in (14.12,16.05,16.93): p.box('mas_wood',0,y,-.26,4.52,.085,.09)
    for u in (-2.38,2.38): p.box('mas_portal',u,15.40,.025,.27,3.12,.34)
    for y,h,d,w in ((19.13,.26,.43,10.03),(19.42,.22,.62,10.14),(19.71,.31,.43,10.12),(19.93,.18,.53,10.17)):
        p.box('mas_portal',0,y,d*.15,w,h,d)
    p.box('mas_portal',0,20.77,.04,1.71,1.53,.52)
    p.box('mas_trim',0,20.78,.32,1.06,.94,.09)
    p.mesh.disc('mas_recess',p.xyz(0,20.79,.379),.33,(p.normal[0],0,p.normal[1]),18)
    p.pediment(0,21.53,2.13,.51,.29,'mas_portal')
    p.balusters(top+.25,-4.64,-1.12,.20,'mas_portal')
    p.balusters(top+.25,1.12,4.64,.20,'mas_portal')
    for u,r,h in ((-4.70,.21,.54),(-3.9,.20,1.05),(-1.22,.15,.29),(0,.18,.36),(1.22,.15,.29),(3.9,.20,1.05),(4.70,.21,.54)):
        p.finial(u,22.01 if u==0 else 20.67,.21,r,h,'mas_portal',stepped=abs(u)==3.9)


def sign_module():
    mesh=Mesh(); f=Elevation(mesh,(0,0),(1,0))
    f.box('mas_dark',0,0,0,.82,1.30,.058)
    f.panel('mas_sign',0,0,.034,.735,1.19)
    f.box('mas_metal',0,0,-.071,.60,.91,.09)
    return mesh


def build():
    raw, p=parcel()
    cc=np.asarray(raw['chunk_center_world_xz'])
    parts={i+1: Polygon(np.array(t['outer_ring_local'])+cc) for i,t in enumerate(p['parts']) if t['part_id'] in PART_IDS}
    body,port,service = [parts[k] for k in (6,7,8)]
    body_port=union_all([body,port]); entire=union_all([body_port,service]); assert entire.is_valid
    # Below grade volumes are cut exactly to the three source polygons.
    mesh,c=Mesh(),Mesh()
    loft(mesh,entire,5.0,13.83,'mas_stone')
    loft(c,entire,4.8,13.83,'physics')
    loft(mesh,body,13.83,22.30,'mas_wall'); loft(c,body,13.83,22.3,'physics')
    loft(mesh,service,13.83,15.95,'mas_recess'); loft(c,service,13.83,15.95,'physics')
    mesh.polygon('mas_metal',service,15.95); c.polygon('physics',service,15.95)
    mesh.polygon('mas_stone',port,13.83); c.polygon('physics',port,13.83)
    # Slight alignment offsets from the published cadastral projection are inside the original footprint.
    ridge=np.array((-907.15,-51.)); east=np.array((.981,-.194)); north=np.array((-.194,-.981))
    h=roof_skin(mesh,body,east,north,ridge,22.30,1.91,'mas_roof')
    roof_skin(c,body,east,north,ridge,22.30,1.91,'physics')
    for lo,hi,hw in [(-12.7,-9.7,.76),(-7.1,-4.9,1.22),(-1.15,1.15,1.45),(4.35,6.75,1.18),(13.0,15.72,.82)]:
        for side in (-1,1):
            cx=lambda u,v: ridge + side*u*east + v*north
            pts=[cx(.08,lo),cx(hw,lo),cx(hw,hi),cx(.08,hi)]
            assert body.covers(Polygon(pts))
            mesh.face('mas_sky',[(q[0],h(q)+.09,q[1]) for q in pts],normal=(side*.36*east[0],1,side*.36*east[1]))
            for u,v in [(a,b) for a,b in zip(pts,pts[1:]+pts[:1])]+[(cx(.08,(lo+hi)/2),cx(hw,(lo+hi)/2))]:
                mesh.beam('mas_metal',(u[0],h(u)+.111,u[1]),(v[0],h(v)+.111,v[1]),.078)
    front = rubio(mesh,(-904.55,-31.072),(10.391,.221))
    garden(mesh,np.array((-915.85,-70.03)),np.array((-911.89,-44.63)),(-914.57,-37.94),(.156,.988))
    # Safe substitute for collision of deep exterior details, confined to the native portico footprint.
    pc=Elevation(c,(-914.19,-37.93),(.156,.988))
    for u in (-4.30,-2.83,2.83,4.30): pc.box('physics',u,16.52,.0,.42,5.37,.37)
    pc.box('physics',0,15.39,-.51,4.68,3.15,.35)
    pc.box('physics',0,18.98,-.34,9.45,1.85,.35)
    # Sign fixed to Rubio's front. Its local coordinates make it reusable in other zones.
    sign=sign_module(); anchor_x,y,anchor_z=front.xyz(4.17,10.55,.105)
    # Bake Rubio's small angle into the placed copy via the zone's Y rotation.
    rotation=-math.degrees(math.atan2(front.along[1],front.along[0])); yaw=math.radians(rotation)
    world_sign=Mesh()
    for material, verts in sign.b.items():
        for x,sy,z,nx,ny,nz,u,v in verts:
            world_sign.b[material].append((anchor_x+math.cos(yaw)*x+math.sin(yaw)*z, y+sy, anchor_z-math.sin(yaw)*x+math.cos(yaw)*z,nx,ny,nz,u,v))
    verify_clearance((mesh,c,world_sign))
    for m in (mesh,c):
        for material,verts in m.b.items():
            m.b[material]=[(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,v) for x,y,z,nx,ny,nz,u,v in verts]
    return mesh,c,sign,(anchor_x,y,anchor_z),rotation


def verify_clearance(meshes):
    road=[]
    # Rubio straddles the game chunk boundary at world z=-60 m.
    for ck in (CHUNK,CHUNK.with_name('c_27_11')):
        raw=(ck/'roads_mesh.bin').read_bytes()
        assert struct.unpack_from('<4sII',raw)==(b'GTAR',3,4)
        cc=np.asarray(json.loads((ck/'road_graph.json').read_text())['chunk_center_world_xz'])
        at=12
        for group in range(4):
            n,m=struct.unpack_from('<II',raw,at); at+=8
            if group<2:
                p=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3)[:,[0,2]]+cc
                idx=np.frombuffer(raw,'<i4',m,at+40*n).reshape(-1,3)
                for q in p[idx]:
                    poly=Polygon(q)
                    if poly.area>1e-7: road.append(poly)
            at+=40*n+4*m
        assert at==len(raw)
    assert road
    road=union_all(road)
    gaps=[]
    for mesh in meshes:
        polygons=[]
        for verts in mesh.b.values():
            for tri in np.asarray(verts)[:,[0,2]].reshape(-1,3,2):
                p=Polygon(tri)
                if p.area>1e-7: polygons.append(p)
        footprint=union_all(polygons)
        gap=footprint.distance(road); gaps.append(gap)
        assert gap>.15, (gap,footprint.intersection(road).area)
    print('Native road clearance (mas visual, collider, sign):',*[round(x,3) for x in gaps])


def trim_native():
    _,site=parcel()
    replaced = [Polygon(p['outer_ring_local']) for p in site['parts'] if p['part_id'] in PART_IDS]
    preserved = [Polygon(p['outer_ring_local']) for p in site['parts'] if p['part_id'] not in PART_IDS]
    target=union_all(replaced).buffer(.012); neighbor=union_all(preserved).buffer(.012)
    path=CHUNK/'buildings_mesh.bin'; raw=path.read_bytes()
    magic,version,count=struct.unpack_from('<4sII',raw)
    assert (magic,version,count)==(b'GTAB',2,12)
    at=12; out=bytearray(raw[:12]); removed={}
    for group in range(count):
        n,m=struct.unpack_from('<II',raw,at); at+=8
        v=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3)
        attr=raw[at:at+24*n]; at+=24*n
        idx=np.frombuffer(raw,'<i4',m,at).reshape(-1,3); at+=4*m
        def inside(g): return intersects_xy(g,v[:,0],v[:,2])[idx].all(axis=1)
        cut=inside(target)
        both=cut & inside(neighbor)
        tri=v[idx[both]]
        if len(tri):
            # Coincident shared boundary: preserve library-owned triangles only.
            # GTAB's raw winding has -Z points on the library's southern face.
            raw_n=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            assert np.all(np.abs(raw_n[:,1])<.0001) and np.all(np.abs(raw_n[:,2])>1.)
            cut[np.flatnonzero(both)[raw_n[:,2]<0]]=False
        assert cut.sum() in (0,{0:54,9:54,10:21}.get(group,0)), (group,cut.sum())
        if cut.any(): removed[group]=int(cut.sum())
        keep=idx[~cut]; out+=struct.pack('<II',n,keep.size)+attr+keep.tobytes()
    assert at==len(raw)
    assert not removed or removed=={0:54,9:54,10:21},removed
    if removed: path.write_bytes(out)
    print('Native MAS triangles removed by surface:',removed)


def register(anchor,rotation):
    def save(p,d,n=2): p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    p=ROOT/'assets/mapa/zonas'/ZONE; p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='MAS, Museo de Arte Moderno y Contemporáneo',activa=True,version=1))
    x,y,z=anchor
    save(p/'objetos.json',{'items':[
        dict(id='mas_edificio',asset_id='mas_edificio',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='mas_colision',collision_layer=4),
        dict(id='mas_cartel',asset_id='mas_cartel_exposiciones',pos_xz=[x,z],y_offset=y,rot_deg=rotation,snap_to_ground=False,is_building=True),
    ]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE); save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(p.read_text())
    for k in ('mas_edificio','mas_colision','mas_cartel_exposiciones'): d['recursos']['modelos'][k]=f'{ASSET}/{k}.glb'
    save(p,d,1)


if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--trim-native',action='store_true'); args=parser.parse_args()
    mesh,collider,sign,anchor,yaw=build(); out=ROOT/ASSET; out.mkdir(parents=True,exist_ok=True)
    images=textures()
    glb(out/'mas_edificio.glb',mesh,images,'MAS, exterior completo')
    glb(out/'mas_colision.glb',collider,{},'MAS, colisión del edificio')
    glb(out/'mas_cartel_exposiciones.glb',sign,images,'MAS, módulo de cartelería')
    if args.trim_native: trim_native()
    register(anchor,yaw)
