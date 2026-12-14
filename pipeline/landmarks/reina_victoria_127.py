"""Avenida de la Reina Victoria 127: identifiable residential block, without parcel closures."""
import json
import math
import struct
import numpy as np
from PIL import Image, ImageDraw
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon, box
from bolera_mateo import save
from club_maritimo import block, panel
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import surface

CH='c_33_13';REF='7136402VP3173E';ORIGIN=np.array([1842.5,-949.73]);ZONE='sardinero/reina_victoria_127'
NAME='reina_victoria_127';ASSET=f'assets/biblioteca/local/{ZONE}/modelos';DELTA=math.atan(.3186)
R=np.array([[math.cos(DELTA),math.sin(DELTA)],[-math.sin(DELTA),math.cos(DELTA)]])
ROW=next(i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro']==REF)
PARTS=[p['part_id'] for p in ROW['parts'] if not p['part_id'].endswith('_part1')]

MATS.update({f'r127_{k}':(rgb,r,m,tex) for k,rgb,r,m,tex in (
 ('brick','e09657',.9,0,'brick127'),('plaster','777a72',.93,0,None),('concrete','a19e88',.94,0,None),
 ('edge','827e6c',.94,0,None),('column','72766b',.95,0,None),('frame','292c29',.78,.14,None),
 ('glass','557488',.36,.12,None),('glass2','415563',.48,.06,None),('glass3','778b93',.44,.06,None),
 ('balcony','8da8b4',.29,.10,None),('soffit','b8af93',.95,0,None),('roof','333f4d',.94,0,'roof127'),
 ('lightroof','515960',.93,0,'roof127'),('vent','424548',.9,0,None),('skylight','647b88',.58,.15,None),
 ('entry','383f3b',.89,0,None),('floor','888779',.93,0,None))})


def grade(x,z):return ground(*(np.array([x,z])@R+ORIGIN))

def box3(m,k,x0,x1,z0,z1,y0,y1):block(m,k,box(x0,z0,x1,z1),y0,y1)

def segment(m,k,a,b,y,w=.07):m.beam(k,(a[0],y,a[1]),(b[0],y,b[1]),w)

def world_mesh(source):
    target=Mesh()
    for k,arr in source.b.items():
        a=np.asarray(arr).copy();a[:,[0,2]]=a[:,[0,2]]@R;a[:,[3,5]]=a[:,[3,5]]@R;target.b[k]=a.tolist()
    return target


def transparent_balcony(path):
    b=path.read_bytes();n=struct.unpack_from('<I',b,12)[0];doc=json.loads(b[20:20+n]);end=b[20+n:]
    mat=next(j for j in doc['materials'] if j['name']=='r127_balcony')
    mat.update(alphaMode='BLEND',doubleSided=True);mat['pbrMetallicRoughness']['baseColorFactor'][3]=.52
    text=json.dumps(doc,separators=(',',':')).encode();text+=b' '*((-len(text))%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(text)+len(end),len(text),b'JSON')+text+end)


def textures():
    rng=np.random.default_rng(127);a=np.full((256,256),224.)+rng.normal(0,5,(256,256));im=Image.fromarray(np.uint8(np.clip(a,0,255))).convert('RGB');d=ImageDraw.Draw(im)
    for y in range(0,256,8):
        for x in range(-32,256,24):
            j=x+12*((y//8)%2);v=int(rng.integers(206,245));d.rectangle((j,y,j+22,y+6),fill=(v,v,v))
        d.line((0,y+7,255,y+7),fill=(161,160,154))
    a=np.full((256,256),222.)+rng.normal(0,8,(256,256));roof=Image.fromarray(np.uint8(np.clip(a,0,255))).convert('RGB');d=ImageDraw.Draw(roof)
    for x in range(0,256,32):d.line((x,0,x,255),fill=(153,156,161),width=2)
    stone=Image.fromarray(np.uint8(np.clip(208+rng.normal(0,12,(256,256)),0,255))).convert('RGB'); d=ImageDraw.Draw(stone)
    for y in range(0,256,16):
        d.line((0,y,255,y),fill=(145,137,124),width=1)
        for x in range(-40,256,38):d.line((x+(y//16%2)*19,y,x+(y//16%2)*19,y+16),fill=(146,139,129),width=1)
    return {'brick127':im,'roof127':roof,'stone127':stone}


def framed(m,a,b,n,y0,y1,count):
    a,b,n=np.asarray(a),np.asarray(b),np.asarray(n); a=a+n*.033;b=b+n*.033
    t=(b-a)/np.linalg.norm(b-a); k='r127_frame'
    for y in (y0,y1):segment(m,k,a,b,y,.086)
    for q in np.linspace(a,b,count+1):m.beam(k,(q[0],y0,q[1]),(q[0],y1,q[1]),.066)
    for i,(u,v) in enumerate(zip(np.linspace(a,b,count+1)[:-1],np.linspace(a,b,count+1)[1:])):
        paint=['r127_glass','r127_glass3','r127_glass2'][(int(abs(a[0]*12))+i)%3]
        panel(m,paint,u+t*.04-n*.025,v-t*.04-n*.025,y0+.046,y1-.046,n)
        if y1-y0>1.25:segment(m,k,u,v,y0+(y1-y0)*.72,.051)


def rail(m,c,z,y):
    xs=np.linspace(-9.96,9.84,27);k='r127_frame'
    for u,v in zip(xs[:-1],xs[1:]):
        panel(m,'r127_balcony',(u+.038,z+.025),(v-.038,z+.025),y+.17,y+.91,(0,-1))
        m.beam(k,(u,y+.11,z),(u,y+.96,z),.052)
    m.beam(k,(xs[-1],y+.11,z),(xs[-1],y+.96,z),.052)
    for h in (.13,.96):segment(m,k,(xs[0],z),(xs[-1],z),y+h,.075)
    c.beam('physics',(xs[0],y+.53,z),(xs[-1],y+.53,z),.08,.95)
    for x in (xs[0],xs[-1]):
        panel(m,'r127_balcony',(x,z+.07),(x,z+1.29),y+.17,y+.91,(1 if x>0 else -1,0))
        for h in (.13,.96):segment(m,k,(x,z),(x,z+1.38),y+h,.068)
        c.beam('physics',(x,y+.53,z),(x,y+.53,z+1.37),.07,.95)


def roof(m,c):
    outer=np.array([[-10.92,-9.51],[10.74,-9.51],[10.74,9.35],[-10.92,9.35]])
    inner=np.array([[-4.68,-2.04],[4.50,-2.04],[4.50,8.99],[-4.68,8.99]])
    for i in range(4):
        j=(i+1)%4
        for mesh,k in ((m,'r127_roof' if i!=2 else 'r127_lightroof'),(c,'physics')):
            mesh.face(k,[(outer[i][0],33.54,outer[i][1]),(outer[j][0],33.54,outer[j][1]),(inner[j][0],35.29,inner[j][1]),(inner[i][0],35.29,inner[i][1])],normal=(0,1,0))
        a,b=outer[i],outer[j];segment(m,'r127_frame',a,b,33.54,.127)
    box3(m,'r127_lightroof',-4.68,4.5,-2.04,8.99,35.17,35.29)
    box3(c,'physics',-4.68,4.5,-2.04,8.99,35.17,35.29)
    box3(m,'r127_soffit',-10.92,10.74,-9.51,9.35,33.39,33.52)
    for x,z,h,sz in [(-3,1.8,.39,.47),(3.17,1.1,.32,.53),(2.2,5.0,.44,.47),(-2.75,5.88,.41,.47),(.5,7.1,.58,.95)]:
        box3(m,'r127_vent',x-sz/2,x+sz/2,z-.34,z+.34,35.27,35.27+h)
    for side in [-1.,1.]:
        for z in [0.6,2.4,4.2,6.0]:
            q=np.array([side*8.26,0.]); y=33.54+(10.8-abs(q[0]))/6.23*1.75
            pts=[(q[0]+u,y-side*u*.28+.03,z+v) for u,v in [(-.38,-.37),(.38,-.37),(.38,.37),(-.38,.37)]]
            m.face('r127_skylight',pts,normal=(side*.28,1,0))


def build():
    """The photo at no. 127 shows deep stone bands and an occupied slate attic."""
    m,c=Mesh(),Mesh()
    MATS.update({f'r127_{k}':(rgb,r,0,tex) for k,rgb,r,tex in (
        ('stone','5c5751',.97,'stone127'),('stone_dark','4c4540',.95,'stone127'),
        ('wood','40332c',.93,None),('blind','d3cabc',.94,None))})
    wall='r127_stone'; band='r127_stone_dark'; wood='r127_wood'
    for mesh,k in ((m,wall),(c,'physics')):
        box3(mesh,k,-10.18,10.06,-8.65,8.57,17.45,20.74)
    # Recessed ground-level glazing and columns. No added parcel edges or hedge.
    for x in (-9.13,-4.07,.81,6.69,9.22):
        box3(m,wall,x-.32,x+.32,-9.15,-8.61,18.34,20.84)
        box3(c,'physics',x-.32,x+.32,-9.15,-8.61,18.34,20.84)
    for x in (-7.3,-2.17,3.29,8.28):
        framed(m,(x-1.22,-8.68),(x+1.22,-8.68),(0,-1),18.68,20.43,3)
    for j,y in enumerate((20.75,23.58,26.41)):
        for mesh,k in ((m,wall),(c,'physics')):
            box3(mesh,k,-10.12,10.04,-8.65,8.54,y,y+2.83)
            box3(mesh,band if mesh==m else 'physics',-10.50,10.39,-9.43,-8.58,y-.19,y+.64)
        for x in (-10.35,10.25):
            box3(m,band,x-.13,x+.13,-8.57,8.68,y-.19,y+.52)
            for z in (-5.90,-.1,5.35):
                framed(m,(x,z-.71),(x,z+.71),(-1 if x<0 else 1,0),y+.54,y+2.30,2)
        for i,x in enumerate((-8.50,-6.00,-3.60,-1.12,1.35,3.80,6.26,8.68)):
            if (j,i) in ((0,0),(1,0),(1,1),(1,2),(1,3),(2,0),(2,6),(2,7)):
                panel(m,'r127_blind',(x-1.02,-8.692),(x+1.02,-8.692),y+.68,y+2.40,(0,-1))
            framed(m,(x-1.12,-8.711),(x+1.12,-8.711),(0,-1),y+.64,y+2.46,2 if i not in (3,4) else 3)
            framed(m,(x-.81,8.59),(x+.81,8.59),(0,1),y+.82,y+2.40,2)
        segment(m,wood,(-10.54,-9.44),(10.46,-9.44),y+.63,.082)
    e=29.23; t=32.38
    # Mansard-like hip, front inset containing the visible long ribbon of attic glazing.
    for mesh,k in ((m,wood),(c,'physics')):box3(mesh,k,-10.57,10.45,-9.55,8.86,e-.16,e+.09)
    a=(-11.04,e,-9.74);b=(10.91,e,-9.74);d=(10.91,e,9.10);f=(-11.04,e,9.10)
    u=(-7.72,t,-4.70);v=(7.65,t,-4.70);w=(7.65,t,5.46);q=(-7.72,t,5.46)
    al=(-7.60,e,-9.74); ar=(7.38,e,-9.74); ul=(-7.55,t,-4.70); ur=(7.30,t,-4.70)
    for face in [(a,al,ul,u),(ar,b,v,ur),(b,d,w,v),(d,f,q,w),(f,a,u,q),(u,v,w,q)]:
        m.face('r127_roof',face,[(p[0]*.51,(p[1]+p[2])*.51) for p in face],normal=(0,1,0));c.face('physics',face,normal=(0,1,0))
    attic_z=-7.50
    for mesh,k in ((m,wood),(c,'physics')):
        box3(mesh,k,-7.51,7.28,attic_z,-4.60,e+.06,31.80)
    framed(m,(-7.31,attic_z-.033),(7.06,attic_z-.033),(0,-1),e+.54,31.61,12)
    for mesh,k in ((m,'r127_roof'),(c,'physics')):
        box3(mesh,k,-7.62,7.38,attic_z-.20,-4.5,31.77,31.96)
        box3(mesh,k,-7.62,7.38,-9.78,attic_z+.01,e-.05,e+.08)
        mesh.face(k,[(ul[0],31.95,attic_z-.2),(ur[0],31.95,attic_z-.2),ur,ul],normal=(0,1,0))
    box3(m,wall,-.58,.53,-1.43,-.81,32.33,33.42)
    box3(m,band,-.68,.63,-1.55,-.68,33.36,33.52)
    for P,Q in ((a,b),(b,d),(d,f),(f,a)):m.beam(wood,P,Q,.12)
    return world_mesh(m),world_mesh(c)


def trim_native():
    # Only the seven replaced parts. Keep the rear ancillary Catastro part and every other vertex/index payload.
    mask=union_all([Polygon(np.array(i['outer_ring_local'])+center(CH)-ORIGIN)
                    for i in ROW['parts'] if i['part_id'] in PARTS]).buffer(.035)
    q=WORLD/CH/'buildings_mesh.bin';data=q.read_bytes();offset=12;out=bytearray(data[:12]);removed=[]
    assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12)
    for _ in range(12):
        n,k=struct.unpack_from('<II',data,offset);offset+=8
        verts=np.frombuffer(data,'<f4',3*n,offset).reshape(-1,3);raw=data[offset:offset+24*n];offset+=24*n
        ix=np.frombuffer(data,'<i4',k,offset).reshape(-1,3);offset+=4*k
        vv=verts[ix];xz=vv[:,:,[0,2]]+center(CH)-ORIGIN
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(vv[:,:,1].min(1)>11.8)&(vv[:,:,1].max(1)<35.8)
        removed.append(int(kill.sum())); keep=ix[~kill]
        out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    assert offset==len(data)
    if any(removed):
        assert removed==[0,116,0,0,0,0,0,0,0,116,44,0],removed
        q.write_bytes(out)


def main():
    trim_native()
    m,c=build();d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True)
    glb(d/f'{NAME}.glb',m,textures(),NAME)
    glb(d/f'{NAME}_col.glb',c,{},NAME+'_col')
    d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
    save(d/'zona.json',dict(id=ZONE,nombre='Avenida de la Reina Victoria 127',activa=True,version=1))
    save(d/'objetos.json',dict(items=[dict(id=NAME,asset_id=NAME,pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=NAME+'_col',collision_layer=4,ref_catastro=REF)]))
    q=ROOT/'assets/biblioteca/catalogo/indice.json';j=read(q)
    for k in (NAME,NAME+'_col'):j['recursos']['modelos'][k]=f'{ASSET}/{k}.glb'
    save(q,j,1)
    q=ROOT/'assets/mapa/indice_zonas.json';j=read(q)
    if ZONE not in j['zonas']:j['zonas'].append(ZONE);save(q,j)
    q=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=q.read_text();head='const CUSTOM_LANDMARK_PART_IDS := {\n'
    new=''.join(f'\t"{pid}": true,\n' for pid in PARTS if pid not in s)
    if new:q.write_text(s.replace(head,head+new,1))

if __name__=='__main__':main()
