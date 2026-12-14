"""Add the Calderón boarding infrastructure, without vehicles.

Run: python pipeline/landmarks/los_reginas.py
Geometry and photo sources: docs/LOS_REGINAS.md. No native tiles are rewritten.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from mortera_iglesia import MATS, Mesh, glb
from canon import DRESSED_STONE, texture

ROOT = Path(__file__).resolve().parents[2]
ZONE = 'centro/los_reginas'
STORE = f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN = np.array((-47.0, 91.71))
ANGLE = math.atan2(13.30, 39.63)
TOP, LOW = 4.054, 1.03
S0, S1 = -4.8, 3.4
LAND_RIGHT = 19.3
GANG_X = 13.3
COLORS = {
    'stone': ('a69b85', 'reginas_silleria'), 'algae': ('726d50', 'reginas_silleria'),
    'tread': ('ada994', 'reginas_granite'), 'coping': ('bcb6a5', 'reginas_granite'),
    'silver': ('c9c9bc', None), 'metal': ('757d78', None),
    'bronze': ('5d4235', None), 'fender': ('242726', None),
}
MATS.update({'lr_'+k: (s, .89, .2 if k in ('metal','silver') else 0, tex)
             for k, (s, tex) in COLORS.items()})


def save(path, obj, indent=2):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=indent)+'\n')


def images():
    rng = np.random.default_rng(307)
    texture_size = 256
    stone = texture(DRESSED_STONE).convert('RGB').resize((texture_size,texture_size))
    # Six staggered courses in a periodic 2 x 2 m atlas, on the shared sillar.
    seams = Image.new('L', (texture_size,texture_size), 0)
    draw = ImageDraw.Draw(seams)
    for row in range(6):
        y=int(row*texture_size/6)
        yn=int((row+1)*texture_size/6)
        draw.line(((0,y),(255,y)), fill=31, width=1)
        for x in (0,61,139,202,256):
            xx=(x+row*25)%256
            draw.line(((xx,y+1),(xx+2,yn-1)),fill=23,width=1)
    stone = Image.fromarray(np.clip(np.asarray(stone).astype(np.int16)-np.asarray(seams)[:,:,None],0,255).astype(np.uint8))
    grain = np.clip(221+rng.normal(0, 14, (128,128)), 0, 255).astype(np.uint8)
    return {'reginas_silleria':stone,'reginas_granite':Image.fromarray(grain).convert('RGB')}


def box(m, tag, x0, x1, y0, y1, z0, z1):
    m.box_outward(tag,((x0+x1)/2,(y0+y1)/2,(z0+z1)/2),(x1-x0,y1-y0,z1-z0))


def solid(m, tag, xa, xb, za, zb, ya, yb, thick):
    """Closed deck or gentle ramp, with explicitly outward facets."""
    top = ((xa,ya,za),(xa,ya,zb),(xb,yb,zb),(xb,yb,za))
    bot = tuple((x,y-thick,z) for x,y,z in top)
    m.face(tag,top,normal=(ya-yb,xb-xa,0)); m.face(tag,bot,normal=(yb-ya,xa-xb,0))
    for i,n in enumerate(((-1,0,0),(0,0,1),(1,0,0),(0,0,-1))):
        j=(i+1)%4
        pts = [top[i],bot[i],bot[j],top[j]]
        uv=[((p[0] if n[0]==0 else p[2])/2,p[1]/2) for p in pts]
        m.face(tag,pts,uv,normal=n)



def rail(m, c, a, b, h=1.03, mat='lr_silver', closed=True, spacing=1.14):
    a,b=np.asarray(a),np.asarray(b)
    count=max(1,math.ceil(np.linalg.norm(b-a)/spacing))
    for p in np.linspace(a,b,count+1):
        m.beam(mat,p,p+(0,h,0),.036)
        if closed: m.box_outward('lr_metal',p+(0,.026,0),(.11,.052,.11))
    for level,w in ((.39,.024),(.69,.025),(1,.043)):
        lift=np.array((0,h*level,0))
        m.beam(mat,a+lift,b+lift,w)
    if c is not None:
        c.face('physics',[a,b,b+(0,h,0),a+(0,h,0)])
        c.face('physics',[b,a,a+(0,h,0),b+(0,h,0)])


def bollard(m,x,y,z,scale=1):
    m.lathe('lr_bronze',(x,y,z),.21*scale,.36*scale,
            ((0,.98),(.14,1),(.32,.57),(.75,.54),(.82,.94),(1,1)),16)
    m.disc('lr_bronze',(x,y+.36*scale,z),.21*scale,(0,1,0),16)


def berth():
    m,c=Mesh(),Mesh()
    # South face: a scale and a solid masonry landing, not a floating marina.
    for tag,top,bottom in [('lr_algae',.38,-1.7),('lr_stone',.87,.38),('lr_coping',LOW,.87)]:
        solid(m,tag,S1,LAND_RIGHT,-.045,2.17,top,top,top-bottom)
    solid(c,'physics',S1,LAND_RIGHT,-.01,2.17,LOW,LOW,.47)
    # Small upper apron over the wall cap. Keep 1.66 m clear around the turn.
    for out,tag in ((m,'lr_tread'),(c,'physics')):
        solid(out,tag,S0-2.05,S0,-.74,2.17,TOP,TOP,.21)
    n=18
    borders = np.linspace(S0,S1,n+1)
    for i,(a,b) in enumerate(zip(borders,borders[1:])):
        h=TOP-(TOP-LOW)*(i+1)/n
        solid(m,'lr_stone',a,b,0,2.01,h-.065,h-.065,h+1.22)
        solid(m,'lr_tread',a,b,-.01,2.035,h,h,.065)
    # A continuous stair collider avoids Jolt catching the narrow nose of a
    # descending diagonal step. Half a rise is the maximum visual offset.
    dx=(S1-S0)/n
    solid(c,'physics',S0,S0+dx*.5,0,2.035,TOP,TOP,.34)
    solid(c,'physics',S0+dx*.5,S1-dx*.5,0,2.035,TOP,LOW,.34)
    solid(c,'physics',S1-dx*.5,S1,0,2.035,LOW,LOW,.34)
    for x in (S0-1.63,S1+1.03,LAND_RIGHT-.42):
        bollard(m,x,TOP if x<S0 else LOW,1.86,.62)
    # The photo shows light metal guard rails up beside the Palacete, but
    # bare stone stairs. Keep the top opening and the lower berth accessible.
    rail(m,c,(S0+.1,TOP,-.30),(LAND_RIGHT,TOP,-.30),.91)
    rail(m,c,(S0-2.0,TOP,2.11),(S0-.38,TOP,2.11),.91)
    # The removable boarding gangway is stored parallel to the quay.
    # It must never create a walkable route out over open water.
    g,gc=Mesh(),Mesh()
    ga,gb=GANG_X-1.27,GANG_X+1.27
    za,zb=1.01,1.97
    solid(g,'lr_metal',ga,gb,za,zb,LOW+.09,LOW+.09,.07)
    for x in np.linspace(ga+.09,gb-.09,17):
        box(g,'lr_silver',x-.012,x+.012,LOW+.09,LOW+.105,za+.03,zb-.03)
    for z in (za+.04,zb-.04):
        rail(g,None,(ga,LOW+.106,z),(gb,LOW+.106,z),.84)
        box(gc,'physics',ga,gb,LOW,LOW+.94,z-.043,z+.043)
    for x in (ga+.18,gb-.18):
        box(g,'lr_fender',x-.12,x+.12,LOW,LOW+.083,za+.06,zb-.06)
    # End barriers keep the path on the stone landing, not on stored equipment.
    for x in (ga+.042,gb-.042):
        rail(g,gc,(x,LOW+.09,za+.04),(x,LOW+.09,zb-.04),.84,spacing=.93)
    return (m,c),(g,gc)


def main():
    reg=ROOT/'assets/mapa/zonas'/ZONE
    out=ROOT/STORE
    reg.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    catp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(catp.read_text())
    ip=ROOT/'assets/mapa/indice_zonas.json'; zones=json.loads(ip.read_text())
    maps=images(); b,g=berth(); items=[]
    for key,(m,c) in [('los_reginas_escala',b),('los_reginas_pasarela',g)]:
        for name,mesh,pics in [(key,m,maps),(key+'_col',c,{})]:
            assert all(np.isfinite(v).all() for v in mesh.b.values()), name
            glb(out/(name+'.glb'),mesh,pics,name)
            cat['recursos']['modelos'][name]=f'{STORE}/{name}.glb'
        items.append({'id':key,'asset_id':key,'pos_xz':ORIGIN.tolist(),'rot_deg':round(math.degrees(ANGLE),7),
                      'snap_to_ground':False,'is_building':False,'collision_asset_id':key+'_col','collision_layer':2})
    if ZONE not in zones['zonas']: zones['zonas'].append(ZONE)
    save(catp,cat,1);save(ip,zones)
    save(reg/'zona.json',{'id':ZONE,'nombre':'Los Reginas, embarque de Calderón','activa':True,'version':1})
    save(reg/'objetos.json',{'items':items})


if __name__=='__main__':
    main()
