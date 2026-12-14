"""First Puntal beach kiosk; only its own Catastro extrusion is replaced."""
import math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy
from shapely.geometry import Polygon
from virgen_del_mar_capilla import ROOT, Mesh, MATS, block, register

ZONE='puntal/tricio'
ANCHOR=(2365.,503.)
REF='000411700VP41A'
CHUNK='c_34_10'
ROT=22.8

MATS.update({key:(color,.93,0,tex) for key,color,tex in [
    ('timber','a37950',None),('timber_dark','4d3c2d',None),('deck','ad8e68',None),
    ('slat','ba9b73',None),('paint','f3ecdb',None),('canvas','fff9e7',None),
    ('seam','e2dbc8',None),('steel','8e8a83',None),('panel','324b60',None),
    ('rail','cec5a9',None),('glass','404844',None),('reed0','97825e',None),
    ('reed1','817052',None),('reed2','a28a69',None),('reed3','8c7a5e',None),
    ('reed4','74624d',None),('tricio_sign','ffffff','tricio_sign')]})


def rot(angle):
    t=math.radians(angle); return np.array(((math.cos(t),math.sin(t)),(-math.sin(t),math.cos(t))))


def bake(mesh,angle):
    r=rot(angle)
    for rows in mesh.b.values():
        for i,(x,y,z,nx,ny,nz,u,v) in enumerate(rows):
            a,b=np.array((x,z))@r; d,e=np.array((nx,nz))@r
            rows[i]=(a,y,b,d,ny,e,u,v)


def pair(m,c,key,x0,x1,y0,y1,z0,z1):
    block(m,key,x0,x1,y0,y1,z0,z1); block(c,'physics',x0,x1,y0,y1,z0,z1)


def lean(m,c,key,x0,x1,z0,z1,y0,y1):
    a=[(x0,y0,z0),(x1,y0,z0),(x1,y1,z1),(x0,y1,z1)]
    b=[(x,y-.12,z) for x,y,z in a]
    for mesh,mat in ((m,key),(c,'physics')):
        mesh.face(mat,a,normal=(0,1,-(y1-y0)/(z1-z0)))
        mesh.face(mat,b,normal=(0,-1,(y1-y0)/(z1-z0)))
        for i,n in enumerate(((0,0,-1),(1,0,0),(0,0,1),(-1,0,0))):
            j=(i+1)%4;mesh.face(mat,[a[i],a[j],b[j],b[i]],normal=n)


def sign(m,key,text,x0,x1,y0,y1,z,bg='#446443',fg='#f7efdc'):
    img=Image.new('RGB',(640,112),bg); d=ImageDraw.Draw(img)
    d.rectangle((5,5,634,106),outline=fg,width=2)
    face=ImageFont.truetype('DejaVuSans-Bold.ttf',47)
    d.text((320,57),text,font=face,fill=fg,anchor='mm')
    m.face(key,[(x0,y0,z),(x1,y0,z),(x1,y1,z),(x0,y1,z)],uv=[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
    return img


def parasol(m,c,x,z,y,i):
    r=1.48+i*.035
    for j,(radius,h,h2) in enumerate(((r,2.10,2.59),(r*.74,2.45,2.95),(r*.48,2.80,3.23))):
        for k in range(40):
            a,b=[k*math.tau/40+t*math.tau/40 for t in (0,1)]
            def p(t,rr,h):return (x+rr*math.cos(t),y+h,z+rr*math.sin(t))
            upper=radius*(.44 if j!=2 else .07)
            mesh=[p(a,radius,h),p(a,upper,h2),p(b,upper,h2),p(b,radius,h)]
            m.face('reed'+str((k*7+j*3+i)%4),mesh,normal=(math.cos((a+b)/2)*.55,1,math.sin((a+b)/2)*.55))
            m.face('reed4',mesh,normal=(-math.cos((a+b)/2)*.55,-1,-math.sin((a+b)/2)*.55))
            lip=[p(a,radius,h),p(b,radius,h),p(b,radius*.995,h-.065),p(a,radius*.995,h-.065)]
            m.face('reed4',lip,normal=(math.cos((a+b)/2),0,math.sin((a+b)/2)))
    m.cylinder('timber_dark',(x,y-.25,z),.064,3.45,12)
    pair(m,c,'timber',x-1.04,x+1.04,y+.79,y+.90,z-.20,z+.23)
    for dx,dz in [(-.72,-.69),(.72,-.65),(-.73,.67),(.73,.64)]:
        m.cylinder('timber_dark',(x+dx,y-.28,z+dz),.20,.73,11)
        m.disc('slat',(x+dx,y+.453,z+dz),.198,(0,1,0),11)
        block(c,'physics',x+dx-.16,x+dx+.16,y-.26,y+.45,z+dz-.16,z+dz+.16)
    for dx in (-.75,.75):
        m.cylinder('timber_dark',(x+dx,y-.24,z),.16,1.05,12)


def build():
    m,c=Mesh(),Mesh()
    # The OSM footprint includes the white roofed bays. Keep the terrace walkable.
    pair(m,c,'deck',-7.15,7.16,2.65,3.21,-4.92,5.52)
    for i in range(1,46):
        x=-7.14+i*.31; block(m,'timber',x,x+.010,3.222,3.227,-4.91,5.50)
    for i in range(3):
        top=3.05-i*.16; pair(m,c,'deck',-2.38,2.30,2.22,top,5.51+i*.39,5.91+i*.39)
    pair(m,c,'timber',-3.63,7.15,2.64,5.95,-4.58,-.58)
    lean(m,c,'steel',-3.8,7.31,-4.84,-.35,6.28,6.04)
    for x in np.arange(-3.65,7.25,1.08):
        m.beam('seam',(x,6.301,-4.84),(x,6.061,-.35),.035,.027)
    for x0,x1 in [(-3.02,-.1),(.16,2.73),(3.0,6.48)]:
        block(m,'glass',x0,x1,4.24,5.45,-.59,-.54)
        block(m,'paint',x0-.07,x1+.07,4.16,4.23,-.65,-.34)
        for x in (x0,x1):block(m,'timber_dark',x-.045,x+.045,4.22,5.51,-.58,-.46)
    block(m,'deck',-3.6,7.13,3.48,3.59,-.59,-.55)
    lean(m,c,'canvas',-7.27,-3.60,-4.92,5.48,6.10,5.56)
    lean(m,c,'canvas',-3.60,7.20,-.59,5.48,6.05,5.54)
    for left,right in [(-7.27,-3.60),(-3.59,7.20)]:
        block(m,'paint',left,right,5.34,5.55,5.45,5.55)
    for x in (-7.18,-3.54,.56,3.84,7.12):
        pair(m,c,'paint',x-.075,x+.075,3.20,5.55,5.34,5.48)
    for z in (-4.80,-1.28,2.10):
        pair(m,c,'paint',-7.22,-7.07,3.20,5.78,z-.075,z+.075)
    for x0,x1 in [(-7.15,-2.41),(2.37,7.14)]:
        block(m,'timber',x0,x1,3.25,3.79,5.42,5.53)
        for k in range(3):
            y=3.34+k*.14;block(m,'slat',x0,x1,y,y+.046,5.53,5.548)
    for j,x in enumerate((-2.9,1.1,5.0)):
        pair(m,c,'timber_dark',x-.66,x+.66,3.91,4.0,2.11,2.89)
        for dx in (-.50,.50):block(m,'paint',x+dx-.04,x+dx+.04,3.21,3.94,2.23,2.77)
        for z in (1.70,3.18):
            block(m,'deck',x-.53,x+.53,3.60,3.68,z-.12,z+.12)
            for dx in (-.40,.40):block(m,'timber_dark',x+dx-.043,x+dx+.043,3.21,3.61,z-.055,z+.055)
    # Rooftop panels near the north wall and pale seams on the principal awning.
    for j in range(4):
        x=2.20+.70*j; lean(m,Mesh(),'panel',x,x+.65,-4.52,-3.13,6.42,6.25)
    board=sign(m,'tricio_sign','EL PUNTAL TRICIO',-2.60,2.62,4.91,5.33,5.57)
    for i,(x,z,y) in enumerate([(-3.7,8.7,2.57),(0,8.7,2.62),(3.7,8.7,2.57),(-3.64,12.0,2.28),(0,12.,2.32),(3.64,12.,2.26)]):
        parasol(m,c,x,z,y,i)
    for mesh in (m,c): bake(mesh,ROT)
    return m,c,{'tricio_sign':board}


def trim_shell():
    import json
    path=ROOT/'data/processed/world/chunks'/CHUNK/'buildings_mesh.bin'
    b=json.loads(path.with_name('buildings_and_pois.json').read_text())
    assert len(b['buildings'])==1 and b['buildings'][0]['ref_catastro']==REF
    part,=b['buildings'][0]['parts']; zone=Polygon(part['outer_ring_local']).buffer(.08)
    src=path.read_bytes(); magic,ver,n=struct.unpack_from('<4sII',src); assert (magic,ver)==(b'GTAB',2)
    p=12; out=bytearray(src[:p]); tot=0
    for _ in range(n):
        nv,ni=struct.unpack_from('<II',src,p); p+=8
        v=np.frombuffer(src,dtype='<f4',count=nv*3,offset=p).reshape(-1,3)
        raw=src[p:p+24*nv];p+=24*nv
        idx=np.frombuffer(src,dtype='<i4',count=ni,offset=p);p+=ni*4
        assert intersects_xy(zone,v[idx,0],v[idx,2]).all(), 'Unexpected independent building triangle'
        tot+=ni//3;out+=struct.pack('<II',nv,0)+raw
    assert p==len(src)
    if tot:
        print(f'Removed {tot} Catastro triangles for {REF}; retained all vertex blocks/metadata')
        path.write_bytes(out)
    else: print(f'Catastro extrusion {REF} already trimmed')


if __name__=='__main__':
    trim_shell(); m,c,textures=build()
    register(ZONE,'Chiringuito El Puntal Tricio',[('puntal_tricio',ANCHOR,m,c,textures)])
