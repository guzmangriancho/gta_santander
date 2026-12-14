"""Avenida de la Reina Victoria 129: identifiable residential block, without parcel closures."""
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

CH='c_32_13';REF='7136401VP3173E';ORIGIN=np.array([1803.43,-955.45]);ZONE='sardinero/reina_victoria_129'
NAME='reina_victoria_129';ASSET=f'assets/biblioteca/local/{ZONE}/modelos';DELTA=math.atan(.0833)
R=np.array([[math.cos(DELTA),math.sin(DELTA)],[-math.sin(DELTA),math.cos(DELTA)]])
ROW=next(i for i in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if i['ref_catastro']==REF)
EXPECT=[0,0,0,0,0,0,20,0,0,0,6,0]
PARTS=[p['part_id'] for p in ROW['parts']]

MATS.update({f'r127_{k}':(rgb,r,m,tex) for k,rgb,r,m,tex in (
 ('brick','e09657',.9,0,'brick127'),('plaster','777a72',.93,0,None),('concrete','a19e88',.94,0,None),
 ('edge','827e6c',.94,0,None),('column','72766b',.95,0,None),('frame','292c29',.78,.14,None),
 ('glass','557488',.36,.12,None),('glass2','415563',.48,.06,None),('glass3','778b93',.44,.06,None),
 ('balcony','8da8b4',.29,.10,None),('soffit','b8af93',.95,0,None),('roof','333f4d',.94,0,'roof127'),
 ('lightroof','515960',.93,0,'roof127'),('vent','424548',.9,0,None),('skylight','647b88',.58,.15,None),
 ('entry','383f3b',.89,0,None),('floor','888779',.93,0,None))})


SCALE=np.array([1.50,.445])
def grade(x,z):return ground(*((np.array([x,z])*SCALE)@R+ORIGIN))

def box3(m,k,x0,x1,z0,z1,y0,y1):block(m,k,box(x0,z0,x1,z1),y0,y1)

def segment(m,k,a,b,y,w=.07):m.beam(k,(a[0],y,a[1]),(b[0],y,b[1]),w)

def world_mesh(source):
    target=Mesh()
    for k,arr in source.b.items():
        a=np.asarray(arr).copy();a[:,[0,2]]=(a[:,[0,2]]*SCALE)@R;a[:,[3,5]]=(a[:,[3,5]]/SCALE)@R;a[:,3:6]/=np.maximum(1.e-8,np.linalg.norm(a[:,3:6],axis=1,keepdims=True));target.b[k]=a.tolist()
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
    return {'brick127':im,'roof127':roof}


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
            mesh.face(k,[(outer[i][0],33.54,outer[i][1]),(outer[j][0],33.54,outer[j][1]),(inner[j][0],33.79,inner[j][1]),(inner[i][0],33.79,inner[i][1])],normal=(0,1,0))
        a,b=outer[i],outer[j];segment(m,'r127_frame',a,b,33.54,.127)
    box3(m,'r127_lightroof',-4.68,4.5,-2.04,8.99,33.72,33.79)
    box3(c,'physics',-4.68,4.5,-2.04,8.99,33.72,33.79)
    box3(m,'r127_soffit',-10.92,10.74,-9.51,9.35,33.39,33.52)
    for x,z,h,sz in [(-3,1.8,.39,.47),(3.17,1.1,.32,.53),(2.2,5.0,.44,.47),(-2.75,5.88,.27,.47),(.5,7.1,.58,.95)]:
        box3(m,'r127_vent',x-sz/2,x+sz/2,z-.34,z+.34,33.74,33.74+h)
    for side in [-1.,1.]:
        for z in [0.6,2.4,4.2,6.0]:
            q=np.array([side*8.26,0.]); y=33.54+(10.8-abs(q[0]))/6.23*1.75
            pts=[(q[0]+u,y-side*u*.28+.03,z+v) for u,v in [(-.38,-.37),(.38,-.37),(.38,.37),(-.38,.37)]]
            m.face('r127_skylight',pts,normal=(side*.28,1,0))


def build():
    m,c=Mesh(),Mesh(); k='r127_column';floors=[20.54,23.63,26.72,29.81]
    # Low building slab sits over native terrain. The forward half remains open under the apartment floors.
    surface(m,None,box(-10.08,-9.03,9.9,6.49),lambda q:grade(*q)+.028,'r127_floor',.42)
    for x in [-9.75,-6.85,-3.68,-.35,2.9,6.12,9.58]:
        for z in [-8.25,-3.65,3.05]:
            lo=grade(x,z)-.19;w=.46 if z==-8.25 else .55
            for mesh,mat in ((m,k),(c,'physics')):box3(mesh,mat,x-w/2,x+w/2,z-.27,z+.27,lo,20.56)
    for z in [-8.25,-3.65,3.05]:
        box3(m,k,-10.32,10.13,z-.27,z+.27,20.13,20.52)
    for mesh,mat in ((m,'r127_entry'),(c,'physics')):
        box3(mesh,mat,-1.46,1.36,2.47,8.81,18.10,21.04)
        box3(mesh,mat,-8.68,8.47,6.61,8.70,18.63,20.60)
    framed(m,(-.96,8.84),(.92,8.84),(0,1),19.12,20.65,3)
    for j,y in enumerate(floors):
        for mesh,mat in ((m,'r127_concrete'),(c,'physics')):
            box3(mesh,mat,-10.17,9.99,-9.98 if j<3 else -9.74,8.81,y-.25,y)
            box3(mesh,mat,-10.02,9.84,-8.15,8.51,y,y+2.85 if j<3 else 33.46)
        # Overlay the rendered core by material, with orange-brick end walls and grey balcony recesses.
        # Exposed brick returns are narrow fins at each end, not full-width balcony partitions.
        for x in (-10.02,9.84):
            box3(m,'r127_brick',x-.10,x+.10,-8.82,-8.16,y+.015,y+2.83 if j<3 else 33.42)
        for x,n in [(-10.035,(-1,0)),(9.855,(1,0))]:
            panel(m,'r127_brick',(x,-8.20),(x,8.53),y-.03,y+2.98 if j<3 else 33.42,n)
            for z in [-4.31,3.19]:
                framed(m,(x,z-.49),(x,z+.49),n,y+.80,y+2.06,1)
        z=-8.186
        panel(m,'r127_plaster',(-10.02,z),(9.84,z),y,y+2.95 if j<3 else 33.50,(0,-1))
        panel(m,'r127_plaster',(-10.02,8.55),(9.84,8.55),y,y+2.95 if j<3 else 33.47,(0,1))
        for i,x in enumerate([-8.72,-6.57,-4.61,-2.54,-.13,2.22,4.21,6.29,8.38]):
            half=.84 if i!=4 else .94
            framed(m,(x-half,z),(x+half,z),(0,-1),y+.36 if i in (1,7) else y+.19,y+2.20,3 if i%2==0 else 2)
            if i!=4:framed(m,(x-.70,8.55),(x+.70,8.55),(0,1),y+.86,y+2.15,2)
        for x in [-7.61,-4.52,-1.47,1.59,4.65,7.71]:
            m.beam('r127_frame',(x,y+.97,-9.77),(x,y+3.09,-9.77),.042)
        rail(m,c,-9.86 if j<3 else -9.62,y)
        box3(m,'r127_edge',-10.17,9.99,-9.996 if j<3 else -9.756,-9.90 if j<3 else -9.66,y-.245,y-.145)
    roof(m,c);return world_mesh(m),world_mesh(c)


def trim_native(write=True):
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
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(vv[:,:,1].min(1)>13.0)&(vv[:,:,1].max(1)<37.0)
        removed.append(int(kill.sum())); keep=ix[~kill]
        out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    assert offset==len(data)
    if write and any(removed):
        assert removed==EXPECT,removed
        q.write_bytes(out)
    return removed


def main():
    trim_native()
    m,c=build();d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True)
    glb(d/f'{NAME}.glb',m,textures(),NAME);transparent_balcony(d/f'{NAME}.glb')
    glb(d/f'{NAME}_col.glb',c,{},NAME+'_col')
    d=ROOT/'assets/mapa/zonas'/ZONE;d.mkdir(parents=True,exist_ok=True)
    save(d/'zona.json',dict(id=ZONE,nombre='Avenida de la Reina Victoria 129',activa=True,version=1))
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
