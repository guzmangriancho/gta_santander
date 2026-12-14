"""Whole Palacete del Embarcadero replacement, isolated from Calderón quay paving."""
from __future__ import annotations
import sys
import math
import struct
import argparse
import subprocess
import numpy as np
from PIL import Image, ImageDraw
from shapely import Point, Polygon, box, union_all, intersects_xy
from shapely.geometry.polygon import orient
from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import Mesh, MATS, glb, norm
from grua_de_piedra import plan
sys.path.insert(0,str(ROOT/'pipeline/materiales'))
from canon import DRESSED_STONE, texture

ID='palacete_embarcadero'; ZONE=f'centro/{ID}'; REF='5226403VP3152E'; CHUNK='c_29_11'
ANCHOR=np.array((-64.,78.)); AXIS=norm((.868,-.496))
R=np.array([[AXIS[0],-AXIS[1]],[AXIS[1],AXIS[0]]]); Y=3.98
STORE=f'assets/biblioteca/local/{ZONE}/modelos'
LEVELS={
 'pe_white':('e6e5df',.94,0,None), 'pe_lit':('e4dfd3',.85,0,None),
 'pe_mould':('c1b8a6',.87,0,None),'pe_shade':('756e63',.86,0,None),
 'pe_granite':('aea89f',.95,0,'pe_stone'),'pe_skirt':('777a81',.94,0,'pe_stone'),
 'pe_roof':('eeeeee',.58,.03,'pe_tiles'),'pe_roof_flat':('768084',.91,0,None),
 'pe_glass':('63868c',.36,.31,None),'pe_glass_hilight':('93a9a8',.42,.24,None),
 'pe_frame':('4c5556',.69,.12,None),'pe_bronze':('504944',.69,.32,None),
 'pe_metal':('515e67',.68,.26,None),'pe_es_r':('a5231b',.86,0,None),
 'pe_es_y':('e3ab2d',.86,0,None),'pe_fl_white':('f1efed',.93,0,None),
 'pe_fl_red':('a72c35',.92,0,None),'pe_fl_blue':('244e92',.92,0,None),
}
MATS.update(LEVELS)
ROW=next(b for b in read(WORLD/CHUNK/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
NATIVE=union_all([orient(Polygon((np.array(p['outer_ring_local'])+center(CHUNK)-ANCHOR)@R),sign=1) for p in ROW['parts']])


def prism(mesh,mat,p,lo,hi,repeat=4):plan(mesh,mat,list(orient(p,sign=1).exterior.coords)[:-1],lo,hi,repeat)

def ring(x,z,r,n,phi=0):return [(x+r*math.cos(t+phi),z+r*math.sin(t+phi)) for t in np.arange(n)*math.tau/n]

def boxy(mesh,mat,x,z,h0,h1,w,d):mesh.box_outward(mat,(x,(h0+h1)*.5,z),(w,h1-h0,d))


def tiles():
    # New art: synthetic scale tiles. Photo and archive plan are color/pattern references only.
    img=Image.new('RGB',(768,768),'#c9c8bc');d=ImageDraw.Draw(img)
    rng=np.random.default_rng(5226403)
    for j in range(44):
        step=18; y=j*step-14; shift=16*(j%2)
        for i in range(-1,25):
            x=i*32+shift
            dist=abs(((i+(14 if j%2 else 0))+2*j)%11-5)
            blue=j>=35 or (6<=j<25 and dist<=int(j%7 in (3,4))) or (j<5 and dist<=2)
            base=np.array((43,64,112) if blue else (221,219,209))
            v=tuple(np.clip(base+rng.integers(-10,11),0,255))
            dark=tuple(max(0,k-18) for k in v); light=tuple(min(255,k+13) for k in v)
            d.rounded_rectangle((x,y,x+31,y+23),radius=8,fill=dark)
            d.rounded_rectangle((x+1,y,x+29,y+19),radius=7,fill=v)
            d.arc((x+3,y+6,x+28,y+20),15,165,fill=light,width=1)
    return img


def finial(m,x,z,y,h,r):
    m.lathe('pe_mould',(x,y,z),r,h,[(0,.84),(.12,1),(.20,.95),(.32,.75),(.36,.65),(.66,.44),(.82,.29),(.83,.12),(.86,.29),(.94,.49),(1,0)],18)
    for a in np.arange(10)*math.tau/10:
        c,s=math.cos(a),math.sin(a)
        m.beam('pe_lit',(x+c*r*.89,y+h*.23,z+s*r*.89),(x+c*r*.53,y+h*.56,z+s*r*.53),.037 if h<1 else .06)


def roof(m,x,z,r,base,rise,n=8,small=False):
    rings=[]
    for i in range(6):
        t=i/5
        radius=r*(1-.94*t)
        y=base+rise*(math.sin(t*1.4)/math.sin(1.4) if small else t)
        rings.append([(u,y,v) for u,v in ring(x,z,radius,n,math.pi/8 if n==8 else 0)])
    for j in range(5):
        for i in range(n):
            q=(i+1)%n
            pts=[rings[j][i],rings[j][q],rings[j+1][q],rings[j+1][i]]
            mid=np.mean(pts,axis=0); normv=(mid[0]-x,r*.9,mid[2]-z)
            u0=i/n;u1=(i+1)/n;v0=j/5;v1=(j+1)/5
            m.face('pe_roof',pts,[(u0,1-v0),(u1,1-v0),(u1,1-v1),(u0,1-v1)],normv)
            m.beam('pe_mould',pts[0],pts[3],.061 if small else .095,.055)
    m.polygon('pe_mould',Polygon([(p[0],p[2]) for p in rings[-1]]),base+rise)


def elevation(m,mat,x,z,w,h,y,n,depth=.05):
    nx,nz=n; dx,dz=-nz,nx
    def p(u,v):return(x+dx*u+nx*depth,y+v,z+dz*u+nz*depth)
    m.face(mat,[p(-w/2,0),p(w/2,0),p(w/2,h),p(-w/2,h)],normal=(nx,0,nz))


def window(m,x,z,n,w=1.28,h=2.78,y=.83):
    nx,nz=n;dx,dz=-nz,nx
    def p(u,v,b):return(x+dx*u+nx*b,y+v,z+dz*u+nz*b)
    elevation(m,'pe_mould',x,z,w+.23,h+.16,y-.075,n,.025)
    elevation(m,'pe_frame',x,z,w,h,y,n,.034)
    elevation(m,'pe_glass',x,z,w-.13,h-.14,y+.06,n,.042)
    elevation(m,'pe_glass_hilight',x,z,w-.15,h*.23,y+h*.72,n,.043)
    for yy in [h*.32,h*.72]:m.beam('pe_frame',p(-w*.49,yy,.049),p(w*.49,yy,.049),.043)
    m.beam('pe_mould',p(-w*.63,-.078,.065),p(w*.63,-.078,.065),.12,.16)


def arch_wall(m,key,coord,lo,hi,left,right,r,spring,front,back,axis='z'):
    # Spandrel front/back plus true curved underside, never a solid box behind the arch.
    def point(u,y,d):return (u+coord,y,d) if axis=='z' else (d,y,u+coord)
    va=(0,0,1) if axis=='z' else (1,0,0)
    if front<back:va=tuple(-v for v in va)
    for a,b,l,h in [(left,-r,lo,hi),(r,right,lo,hi)]:
        for d,sig in [(front,1),(back,-1)]:
            m.face(key,[point(a,l,d),point(b,l,d),point(b,h,d),point(a,h,d)],normal=tuple(v*sig for v in va))
    edge=[(-r,spring)]+[(-r*math.cos(theta),spring+r*math.sin(theta)) for theta in np.arange(1,24)*math.pi/24]+[(r,spring)]
    for (u,y),(v,k) in zip(edge,edge[1:]):
        for depth,sign in [(front,1),(back,-1)]:
            m.face(key,[point(u,y,depth),point(v,k,depth),point(v,hi,depth),point(u,hi,depth)],normal=tuple(q*sign for q in va))
        n=np.subtract(point((u+v)*.5,spring,(front+back)*.5),point((u+v)*.5,(y+k)*.5,(front+back)*.5))
        n[0 if axis=='z' else 2] = -(u+v)*.5
        m.face(key,[point(u,y,front),point(v,k,front),point(v,k,back),point(u,y,back)],normal=n)
    for u,sig in [(left,-1),(-r,1),(r,-1),(right,1)]:
        y=spring if abs(u)==r else hi
        m.face(key,[point(u,lo,front),point(u,lo,back),point(u,y,back),point(u,y,front)],normal=(sig,0,0) if axis=='z' else (0,0,sig))
    return edge


def arch_trim(m,center,width,spring,coord,axis='z'):
    def p(u,y,d):return (center+u,y,d) if axis=='z' else (d,y,center+u)
    for i in range(3):
        r=width+(i+1)*.08;depth=coord-.052-i*.035 if axis=='z' else coord+.052+i*.035
        a=np.linspace(0,math.pi,30)
        for s,t in zip(a,a[1:]):m.beam('pe_mould' if i%2==0 else 'pe_lit',p(-r*np.cos(s),spring+r*np.sin(s),depth),p(-r*np.cos(t),spring+r*np.sin(t),depth),.099,.106)
    m.beam('pe_lit',p(0,spring+width+.05,depth),p(0,spring+width+.35,depth),.24,.2)


def garnish(m,x,z,n,y,scale=1):
    nx,nz=n;dx,dz=-nz,nx
    def p(u,v,d):return(x+dx*u*scale+nx*d,y+v*scale,z+dz*u*scale+nz*d)
    q=[(-.83,-.17),(-.68,.1),(-.54,.19),(-.31,.37),(-.14,.52),(0,.55),(.14,.52),(.31,.37),(.54,.19),(.68,.1),(.83,-.17)]
    for (u,v),(uu,vv) in zip(q,q[1:]):
        for d,sign in [(0,1),(-.15,-1)]:
            m.face('pe_white',[p(u,-.4,d),p(uu,-.4,d),p(uu,vv,d),p(u,v,d)],normal=(nx*sign,0,nz*sign))
        m.face('pe_lit',[p(u,v,0),p(uu,vv,0),p(uu,vv,-.15),p(u,v,-.15)],normal=(0,1,0))
        m.beam('pe_mould',p(u,v,.06),p(uu,vv,.06),.096*scale,.11*scale)
    m.disc('pe_mould',p(0,.39,.056),.13*scale,(nx,0,nz),18)


def build():
    m,c=Mesh(),Mesh()
    # Harbor is local +Z; street entrance is local -Z. The base is not an added quay slab.
    hall=box(-7.54,-6.82,7.60,8.48)
    prism(m,'pe_white',hall,.63,4.96)
    prism(m,'pe_granite',hall,-.86,.63,5.5)
    prism(c,'physics',hall,-.85,5.9)
    for y0,y1,w,mat in [(4.77,4.94,.13,'pe_shade'),(4.94,5.07,.22,'pe_mould'),(5.07,5.21,.29,'pe_lit'),(5.21,5.35,.19,'pe_mould'),(5.35,5.76,.065,'pe_white'),(5.76,5.84,.13,'pe_lit')]:
        prism(m,mat,hall.buffer(w,join_style=2),y0,y1)
    prism(m,'pe_roof_flat',hall.buffer(-.10),5.84,5.885)
    for x,n in [(-7.54,(-1,0)),(7.60,(1,0))]:
        for z in (-5,-1.82,1.35,4.50):window(m,x,z,n,w=1.35 if abs(z)<2 else 1.19,h=2.78)
        garnish(m,x+n[0]*.12,.7,n,5.73,1.0)
        for z in (-5.7,-2.9,4.3,7.6):
            boxy(m,'pe_white',x,z,5.63,5.99,.42,.49);finial(m,x,z,5.98,.53,.21)
    for x in (-3.0,0,3):window(m,x,8.48,(0,1),w=1.35,h=2.77)
    garnish(m,0,8.57,(0,1),5.73,.94)
    zfront=-10.68
    # The main street arch is open to a shallow glazed vestibule, not a playable interior.
    for x in (-4.1,4.07):
        vol=box(x-1.51,-10.18,x+1.51,-6.76)
        prism(m,'pe_white',vol,.45,3.81);prism(m,'pe_granite',vol,-.37,.45)
        for y0,y1,w,mat in [(3.58,3.75,.17,'pe_shade'),(3.75,3.89,.24,'pe_mould'),(3.89,4.03,.15,'pe_lit')]:
            prism(m,mat,vol.buffer(w,join_style=2),y0,y1)
        prism(c,'physics',vol,-.38,4.02)
        for dx in (-.65,.65):window(m,x+dx,-10.18,(0,-1),w=.50,h=2.27,y=.73)
        for z in (-9.70,-8.70,-7.68):window(m,x+math.copysign(1.51,x),z,(int(math.copysign(1,x)),0),w=.50,h=2.20,y=.78)
    arch_wall(m,'pe_white',0,-.26,4.86,-2.64,2.64,1.43,2.37,zfront,-7.87)
    arch_trim(m,0,1.43,2.37,zfront)
    arch_wall(c,'physics',0,-.30,4.90,-2.64,2.64,1.43,2.37,zfront,-7.87)
    vestibule=box(-1.44,-10.77,1.44,-6.68)
    prism(m,'pe_granite',vestibule,-.23,.028)
    prism(c,'physics',vestibule,-.18,.028)
    boxy(m,'pe_frame',0,-7.88,.03,3.88,2.84,.105)
    for x in (-.67,.67):elevation(m,'pe_glass',x,-7.94,1.22,2.56,.054,(0,-1),.011)
    for x in (-2.38,2.38):boxy(m,'pe_mould',x,zfront-.003,-.27,.68,.61,.17)
    for lo,hi,w,mat in [(4.83,4.96,5.61,'pe_shade'),(4.96,5.13,5.82,'pe_mould'),(5.13,5.27,5.97,'pe_lit'),(5.27,5.51,5.62,'pe_white')]:
        boxy(m,mat,0,-9.26,lo,hi,w,3.16)
    garnish(m,0,zfront-.12,(0,-1),5.78,1.4)
    for x in (-2.15,2.15):
        boxy(m,'pe_white',x,-10.3,5.46,5.91,.66,.64);finial(m,x,-10.3,5.9,.63,.25)
    # Rounded street towers and southwest tiled cupola, anchored to the Catastro lobes.
    for x,z,r,big in [(-7.0,-7.78,1.34,False),(6.92,-7.9,1.34,False),(-5.42,7.14,2.77,True)]:
        p=Point(x,z); poly=p.buffer(r,quad_segs=16)
        prism(m,'pe_skirt',poly,-.87,.12)
        prism(m,'pe_granite',poly,.12,.64,5.5)
        prism(m,'pe_white',poly,.64,5.25)
        prism(c,'physics',poly,-.88,5.8)
        for lo,hi,rr,key in [(5.22,5.32,1.014,'pe_shade'),(5.32,5.44,1.046,'pe_mould'),(5.44,5.65,1.07,'pe_lit'),(5.65,5.80,1.037,'pe_mould')]:
            prism(m,key,p.buffer(r*rr,quad_segs=16),lo,hi)
        if big:
            roof(m,x,z,r*1.01,5.76,1.48,16,True)
            for a in np.linspace(.12,2.88,5):
                bx,bz=x+math.cos(a)*r*.95,z+math.sin(a)*r*.95
                boxy(m,'pe_white',bx,bz,5.54,6.03,.37,.39);finial(m,bx,bz,6.0,.47,.18)
            window(m,x,z+r,(0,1),1.20,2.52,.79)
            finial(m,x,z,7.23,1.35,.26)
            m.beam('pe_metal',(x,8.49,z),(x,9.75,z),.039)
            for ax,az in [(1,0),(0,1)]:m.beam('pe_metal',(x-ax*.76,8.94,z-az*.76),(x+ax*.76,8.94,z+az*.76),.033)
            m.beam('pe_metal',(x-.48,9.16,z),(x+.62,9.16,z),.067)
        else:
            for xx,zz in ring(x,z,r*.98,18):m.beam('pe_mould',(xx,5.29,zz),(xx,5.76,zz),.091,.123)
            m.lathe('pe_lit',(x,5.78,z),r*1.03,1.01,[(0,1),(.12,.97),(.24,.88),(.34,.77),(.48,.56),(.72,.33),(1,.21)],28)
            finial(m,x,z,6.69,1.61,.36)
            sign=-1 if x<0 else 1
            q=(x+.66*sign,z-r*.885)
            m.disc('pe_mould',(q[0],3.77,q[1]),.40,(sign*.39,0,-.915),20)
    # Octagonal ballroom roof, shell tiles and iron ball crest.
    oct_base=Polygon(ring(0,.15,7.10,8,math.pi/8))
    prism(m,'pe_mould',oct_base,5.86,6.12)
    roof(m,0,.15,7.10,6.11,2.22)
    m.lathe('pe_bronze',(0,8.30,.15),.46,1.13,[(0,.81),(.21,.81),(.26,.44),(.37,.42),(.45,.84),(.60,1),(.78,.78),(.9,.32),(1,0)],20)
    m.beam('pe_bronze',(0,9.38,.15),(0,10.58,.15),.058)
    # East/south covered landing, replacing the former solid generic extrusion.
    # Model in a frame rotated 45 degrees; roof remains inside the original part-2 footprint.
    angle=math.radians(45);cp,sp=math.cos(angle),math.sin(angle)
    pm,pc=Mesh(),Mesh()
    for x in (-1.71,1.71):
        for z in (-1.64,1.64):
            boxy(pm,'pe_granite',x,z,-.51,.41,.61,.61);boxy(pm,'pe_white',x,z,.41,3.31,.49,.49)
            for a,b,w,mat in [(2.70,2.80,.58,'pe_mould'),(2.80,2.98,.66,'pe_lit')]:boxy(pm,mat,x,z,a,b,w,w)
            boxy(pc,'physics',x,z,-.55,3.52,.63,.63)
            finial(pm,x,z,4.15,.58,.24)
    for z in (-1.9,1.9):arch_wall(pm,'pe_white',0,2.79,3.95,-1.88,1.88,1.39,2.48,z,z*.79)
    for x in (-1.95,1.95):arch_wall(pm,'pe_white',0,2.79,3.95,-1.88,1.88,1.36,2.49,x,x*.80,'x')
    for a,b,w,d,mat in [(3.77,3.92,4.36,4.14,'pe_shade'),(3.92,4.1,4.44,4.18,'pe_mould'),(4.10,4.26,4.20,4.02,'pe_white'),(4.26,4.29,4.02,3.94,'pe_roof_flat')]:
        boxy(pm,mat,0,0,a,b,w,d)
    boxy(pc,'physics',0,0,3.55,4.26,4.25,4.04)
    for dest,source in ((m,pm),(c,pc)):
        for key,rows in source.b.items():
            dest.b[key].extend((7.57+x*cp-z*sp,y,8.27+x*sp+z*cp,nx*cp-nz*sp,ny,nx*sp+nz*cp,u,v) for x,y,z,nx,ny,nz,u,v in rows)
    # Small, fixed pennants on the street face, not cloned brand or source images.
    for x,z,spec,top in [(-4.61,-9.83,['pe_fl_white','pe_fl_red'],7.52),(0,-9.90,['pe_es_r','pe_es_y','pe_es_y','pe_es_r'],8.52),(4.64,-9.80,['pe_fl_white','pe_fl_blue'],7.50)]:
        m.beam('pe_metal',(x,3.92,z),(x,top,z),.042)
        for j,key in enumerate(spec):
            lo=top-.15-(j+1)*1.13/len(spec);hi=top-.15-j*1.13/len(spec)
            for i in range(8):
                def p(t,y):return (x+t*1.73,y-t*.29+.08*math.sin(t*8),z+.19*math.sin(t*12)+t*.24)
                pts=[p(i/8,lo),p((i+1)/8,lo),p((i+1)/8,hi),p(i/8,hi)]
                m.face(key,pts);m.face(key,list(reversed(pts)))
    for mesh in (m,c):
        for key,rows in mesh.b.items():
            mesh.b[key]=[(x*AXIS[0]-z*AXIS[1],y+Y,x*AXIS[1]+z*AXIS[0],nx*AXIS[0]-nz*AXIS[1],ny,nx*AXIS[1]+nz*AXIS[0],u,v) for x,y,z,nx,ny,nz,u,v in rows]
    return m,c


def trim_native(base_ref):
    target=WORLD/CHUNK/'buildings_mesh.bin'
    data=subprocess.check_output(['git','show',f'{base_ref}:{target.relative_to(ROOT)}'],cwd=ROOT)
    assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
    out=bytearray(data[:12]);cursor=12;removed={};mask=NATIVE.buffer(.045)
    for k in range(12):
        n,i=struct.unpack_from('<II',data,cursor);cursor+=8
        coords=np.frombuffer(data,'<f4',3*n,cursor).reshape(-1,3);raw=data[cursor:cursor+24*n];cursor+=24*n
        ix=np.frombuffer(data,'<i4',i,cursor).reshape(-1,3);cursor+=4*i
        vv=coords[ix];xz=(vv[:,:,[0,2]]+center(CHUNK)-ANCHOR)@R
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(vv[:,:,1].min(1)>-2)&(vv[:,:,1].max(1)<10)
        if kill.any():removed[k]=int(kill.sum())
        keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    print('Removed GTAB triangles by material:',removed);assert cursor==len(data) and 45<sum(removed.values())<450
    target.write_bytes(out)


def install():
    m,c=build(); path=ROOT/STORE;path.mkdir(parents=True,exist_ok=True)
    for name,mesh,tex in [(ID,m,{'pe_tiles':tiles(),'pe_stone':texture(DRESSED_STONE)}),(ID+'_col',c,{})]:glb(path/f'{name}.glb',mesh,tex,name)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Palacete del Embarcadero',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=ID,asset_id=ID,pos_xz=ANCHOR.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=ID+'_col',collision_layer=4,ref_catastro=REF)]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({name:f'{STORE}/{name}.glb' for name in (ID,ID+'_col')});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    for script,anchor,keys in [('world/WorldChunk.gd','const LANDMARK_EXCLUDED_REFS: Dictionary = {',[REF]),
                               ('assets/FacadeBuilder.gd','const CUSTOM_LANDMARK_PART_IDS := {',[p['part_id'] for p in ROW['parts']])]:
        p=ROOT/'game/scripts'/script;s=p.read_text()
        patch=''.join('\n\t'+chr(34)+k+chr(34)+': true,' for k in keys if chr(34)+k+chr(34) not in s)
        if patch:p.write_text(s.replace(anchor,anchor+patch,1))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--trim-from',default=None);args=p.parse_args()
    if args.trim_from:trim_native(args.trim_from)
    install()
