"""Exterior of the Balneario de La Concha and its BNS terrace, Santander.

Survey: cadastral parcel 7037401VP3173E, IGN imagery, operator and Repsol photos.
The replacement is the complete building, not a facade mounted on the stock block.
The public promenade and beach are not replaced. This model has no interiors.
"""
from __future__ import annotations
import math, json, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import Polygon, union_all, intersects_xy
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, raw_group, reference
from monumento_incendio import texture
from los_reginas import save

BASE='363e8a143cdb43e9480707184e0bcfcac50a1b81'
ASSET='balneario_concha'; ZONE='sardinero/'+ASSET
C=ROOT/'data/processed/world/chunks/c_32_13'
A=np.array([1704.049,-1029.534]); U=np.array([.959,.284]); N=np.array([-.284,.959]); E=56.0
MATS.update({k:(rgb,r,0,tex) for k,rgb,r,tex in (
 ('bns_stone','bcb8aa',.98,'stone'),('bns_wall','edebe0',.94,None),('bns_trim','d5d5cc',.91,None),
 ('bns_window','394a50',.47,None),('bns_roof','b68267',.94,'roof'),('bns_wood','a1856e',.95,'wood'),
 ('bns_blue','3f5f91',.87,None),('bns_steel','626966',.7,None),('bns_tent','ebeadb',.97,None),
 ('bns_yellow','c4a758',.91,None),('bns_pot','494b46',.96,None),('bns_leaf','657548',.92,None),
 ('bns_logo','ffffff',.94,'logo'),('bns_seat','e4e3d9',.93,None),('bns_glass','8aabae',.45,None),('bns_joint','76624f',.97,None),
)})

def q(x,y,z):
    p=x*U+z*N
    return (p[0],y,p[1])

def block(m,k,x0,x1,y0,y1,z0,z1):
    p=[q(x,y,z) for y in (y0,y1) for x,z in ((x0,z0),(x1,z0),(x1,z1),(x0,z1))]
    for v,d in zip(((0,1,2,3),(4,5,6,7),(0,1,5,4),(1,2,6,5),(2,3,7,6),(3,0,4,7)),((0,-1,0),(0,1,0),(-N[0],0,-N[1]),(U[0],0,U[1]),(N[0],0,N[1]),(-U[0],0,-U[1]))):
        m.face(k,[p[i] for i in v],normal=d)

def beam(m,k,a,b,r):m.beam(k,q(*a),q(*b),r)

def deck(m,c,a,b,z0,z1,y0,y1,k):
    points=[q(a,y0,z0),q(b,y1,z0),q(b,y1,z1),q(a,y0,z1)]
    m.face(k,points,uv=[(a/3,0),(b/3,0),(b/3,(z1-z0)/3),(a/3,(z1-z0)/3)],normal=(0,1,0))
    c.face('physics',points,normal=(0,1,0))
    for z,n in ((z0,-N),(z1,N)):
        m.face('bns_trim',[q(a,y0-.22,z),q(b,y1-.22,z),q(b,y1,z),q(a,y0,z)],normal=(n[0],0,n[1]))

def rail(m,c,a,b,z,y0,y1):
    for y in (.10,.55,1.055):beam(m,'bns_steel',(a,y0+y,z),(b,y1+y,z),.043 if y<1 else .069)
    for t in np.linspace(a,b,max(2,math.ceil((b-a)/1.45)+1)):
        h=y0+(y1-y0)*(t-a)/(b-a);beam(m,'bns_steel',(t,h,z),(t,h+1.05,z),.056)
    pp=[q(a,y0,z),q(b,y1,z),q(b,y1+1.06,z),q(a,y0+1.06,z)]
    for n in (N,-N):c.face('physics',pp,normal=(n[0],0,n[1]))

def build():
    m,c=Mesh(),Mesh()
    # Publish photographs show seaside masonry/white piers, two levels under
    # the terrace and a terracotta pavilion beside the open, shaded BNS deck.
    for obj,mat in ((m,'bns_stone'),(c,'physics')):
        block(obj,mat,1.0,55.75,3.9,8.00,-8.9,-.24)
        block(obj,mat,1.0,55.75,7.9,11.17,-8.88,-.85)
        block(obj,mat,1.0,55.75,10.98,11.84,-8.88,-.85)
    for x in np.arange(2,55.8,2.68):
        for base,h in ((8.21,1.0),(9.75,1.23)):
            block(m,'bns_window',x-.99,x+.99,base,base+h,-9.012,-8.985)
            block(m,'bns_wall',x-1.18,x-1.00,base-.12,base+h+.11,-9.20,-8.91)
            block(m,'bns_wall',x+1.00,x+1.18,base-.12,base+h+.11,-9.20,-8.91)
            block(m,'bns_wall',x-1.20,x+1.20,base+h,base+h+.13,-9.20,-8.93)
            block(m,'bns_steel',x-.033,x+.033,base,base+h,-9.08,-9.02)
    for y in (8.02,9.60,11.28):block(m,'bns_wall',.82,56.0,y,y+.18,-9.22,-8.85)
    for x in (4.4,15.15,26.,36.85,47.5):block(m,'bns_blue',x-3.2,x+3.2,9.39,9.54,-10.0,-9.03)
    # Western pavilion with tiled roof; an enclosed volume underneath.
    for obj,k in ((m,'bns_wall'),(c,'physics')):block(obj,k,9.3,28.2,11.76,14.86,-8.48,-.86)
    for x in np.arange(10.7,28.,2.55):
        for z in (-8.53,-.8):
            block(m,'bns_window',x-.86,x+.86,12.35,14.27,z-.024,z+.024)
            block(m,'bns_trim',x-.05,x+.05,12.32,14.31,z-.05,z+.05)
    for z,s in ((-8.73,-1),(-.58,1)):
        mid=-4.655; x0,x1=9.05,28.50
        m.face('bns_roof',[q(x0,14.87,z),q(x1,14.87,z),q(x1,16.47,mid),q(x0,16.47,mid)],normal=(0,1,0))
        for x in (9.3,28.2):m.face('bns_wall',[q(x,14.80,z),q(x,14.80,mid),q(x,16.47,mid)],normal=(-U[0],0,-U[1]) if x<10 else (U[0],0,U[1]))
        beam(m,'bns_trim',(x0,14.85,z),(x1,14.85,z),.145)
    # The BNS area occupies the east terrace with two rows of square umbrellas.
    grade=lambda t:11.91+.0165*t
    for a,b in ((.8,9.29),(28.22,34.),(34.,43.),(43.,52.),(52.,56.05)):
        deck(m,c,a,b,-8.98,-.47,grade(a),grade(b),'bns_wood')
        rail(m,c,a,b,-8.91,grade(a),grade(b))
    # Narrow threshold meets the existing public sidewalk without replacing it.
    for x0,x1 in ((41.75,43.75),):
        pts=[q(x0,grade(x0),-.47),q(x1,grade(x1),-.47),q(x1,12.96,1.64),q(x0,12.91,1.64)]
        for obj,k in ((m,'bns_wood'),(c,'physics')):
            for ids in ((0,1,2),(0,2,3)):obj.face(k,[pts[i] for i in ids],normal=(0,1,0))
    for x in np.arange(28.42,56.,.36):
        h=grade(x)+.004
        m.face('bns_joint',[q(x,h,-8.96),q(x+.014,h,-8.96),q(x+.014,h,-.50),q(x,h,-.50)],normal=(0,1,0))
    for z in (-6.7,-3.05):
        for x in (40.25,46.15):
            h=grade(x); w=1.44
            for j, corners in enumerate(((-1,-1,1,-1),(1,-1,1,1),(1,1,-1,1),(-1,1,-1,-1))):
                sx,sz,tx,tz=corners
                p=[q(x+sx*w,h+2.22,z+sz*w),q(x+tx*w,h+2.22,z+tz*w),q(x,h+2.77,z)]
                m.face('bns_tent',p,normal=(0,1,0)); m.face('bns_tent',p[::-1],normal=(0,-1,0))
            beam(m,'bns_steel',(x,h,z),(x,h+2.69,z),.06)
            block(c,'physics',x-.095,x+.095,h,h+2.25,z-.095,z+.095)
            block(m,'bns_seat',x-1.38,x-.49,h,h+.51,z-.53,z+.53)
            block(m,'bns_seat',x+.49,x+1.38,h,h+.51,z-.53,z+.53)
            block(m,'bns_wood',x-.37,x+.37,h+.46,h+.54,z-.41,z+.41)
    rng=np.random.default_rng(93)
    for x in (32.8,36.5,43.25,49.25,53.8):
        z=-8.07;h=grade(x)
        block(m,'bns_pot',x-.35,x+.35,h,h+.64,z-.33,z+.33)
        for k in range(10):
            a=k*math.tau/10; r=float(rng.uniform(.28,.57)); dx,dz=r*math.cos(a),r*math.sin(a)
            beam(m,'bns_leaf',(x,h+.58,z),(x+dx,h+float(rng.uniform(.82,1.15)),z+dz),.093)
    # BNS bar and branded seaward panel, away from the pedestrian aisle.
    for obj,k in ((m,'bns_wall'),(c,'physics')):block(obj,k,50.85,55.7,grade(50.85),15.31,-6.95,-3.8)
    block(m,'bns_blue',50.7,55.9,15.23,15.47,-7.18,-3.59)
    block(m,'bns_yellow',51.02,55.52,grade(52)+.27,14.49,-7.055,-6.951)
    m.face('bns_logo',[q(51.15,13.73,-7.07),q(55.36,13.73,-7.07),q(55.36,14.58,-7.07),q(51.15,14.58,-7.07)],[(0,1),(1,1),(1,0),(0,0)],normal=(-N[0],0,-N[1]))
    return m,c

def trim():
    b=json.loads((C/'buildings_and_pois.json').read_text()); a=next(a for a in b['buildings'] if a['ref_catastro']=='7037401VP3173E')
    region=union_all([Polygon(x['outer_ring_local']) for x in a['parts']]).buffer(.035)
    path=C/'buildings_mesh.bin'; raw=reference(path,BASE)
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    off=12; out=bytearray(raw[:12]); removed={}
    for i in range(12):
        p,ix,end=raw_group(raw,off,(3,3)); mask=intersects_xy(region,*p[0][:,[0,2]].T)[ix].sum(1)
        assert not ((mask>0)&(mask<3)).any()
        if (mask==3).any():
            keep=ix[mask!=3];removed[i]=len(ix)-len(keep)
            out+=struct.pack('<II',len(p[0]),keep.size)+raw[off+8:off+8+len(p[0])*24]+keep.tobytes()
        else:out+=raw[off:end]
        off=end
    assert off==len(raw) and removed=={0:78,9:78,10:35},removed
    return path,out

def main():
    path,out=trim(); m,c=build(); d=ROOT/'assets/biblioteca/local'/ZONE/'modelos'; d.mkdir(parents=True,exist_ok=True)
    logo=Image.new('RGB',(512,112),'#405b7b'); draw=ImageDraw.Draw(logo)
    draw.text((256,53),'BNS',anchor='mm',font=ImageFont.truetype('DejaVuSans-Bold.ttf',89),fill='#f4f1e5')
    tx=dict(stone=texture((192,188,175),35,13,89),roof=texture((182,132,110),28,12,92),wood=texture((177,147,119),22,9,91),logo=logo)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json'; cat=json.loads(cp.read_text())
    for k,obj,tex in ((ASSET,m,tx),(ASSET+'_col',c,{})):
        p=d/(k+'.glb'); glb(p,obj,tex,k);cat['recursos']['modelos'][k]=str(p.relative_to(ROOT))
    save(cp,cat,1); idx=ROOT/'assets/mapa/indice_zonas.json';data=json.loads(idx.read_text())
    if ZONE not in data['zonas']:data['zonas'].append(ZONE);save(idx,data)
    z=ROOT/'assets/mapa/zonas'/ZONE;z.mkdir(parents=True,exist_ok=True)
    save(z/'zona.json',dict(id=ZONE,nombre='Balneario de La Concha y Terraza BNS',activa=True,version=1))
    save(z/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=A.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]));path.write_bytes(out)

if __name__=='__main__':main()
