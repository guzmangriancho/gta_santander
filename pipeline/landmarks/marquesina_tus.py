"""Generate the reusable TUS shelter at local origin and independent name plates."""
import math
import numpy as np
from shapely.geometry import Polygon
from bolera_mateo import save
from hernan_cortes import ROOT, read
from mirador_reina_victoria import ROAD, p, grade
from PIL import Image, ImageDraw, ImageFont
from mortera_iglesia import Mesh, glb, MATS


def make_shelter():
    m, c = Mesh(), Mesh()
    for x in (-2.48,.05,2.48):
        for mesh,k in ((m,'rv_teal'),(c,'physics')):
            mesh.beam(k,(x,-.22,-.42),(x,2.31,-.42),.093)
    for z in (-.78,.78):m.beam('rv_teal',(-2.65,2.30,z),(2.65,2.30,z),.095)
    def h(z):return 2.32+.305*(1-(z/.8)**2)
    for i in range(10):
        z,w=-.8+i*.16,-.64+i*.16
        pts=[(-2.65,h(z),z),(2.65,h(z),z),(2.65,h(w),w),(-2.65,h(w),w)]
        m.face('rv_top',pts);m.face('rv_top',pts[::-1])
        for x in (-2.64,-.84,.84,2.64):m.beam('rv_trim',(x,h(z)+.01,z),(x,h(w)+.01,w),.04)
    for x in (-2.44,-.5):
        for inset,k in ((0,'rv_teal'),(.05,'rv_sign')):
            z=-.43+inset*.4;pts=[(x+inset,.68+inset,z),(x+.63-inset,.68+inset,z),(x+.63-inset,1.94-inset,z),(x+inset,1.94-inset,z)]
            m.face(k,pts);m.face(k,pts[::-1])
    for u in (.71,-2.37):
        pts=[(u,2.04,.77),(u+1.51,2.04,.77),(u+1.51,2.32,.77),(u,2.32,.77)]
        m.face('rv_teal',pts);m.face('rv_teal',pts[::-1])
    for i in range(4):m.beam('rv_seat',(.22,.45,-.12-(i-.75)*.105),(1.16,.45,-.12-(i-.75)*.105),.045,.087)
    for k in range(3):m.beam('rv_teal',(.22,.63+k*.095,-.32),(1.16,.63+k*.095,-.32),.049,.083)
    for x in (.355,1.025):m.beam('rv_teal',(x,.35,-.32),(x,.85,-.32),.051)
    for x in (.32,1.04):
        for mesh,k in ((m,'rv_teal'),(c,'physics')):mesh.beam(k,(x,-.22,-.12),(x,.49,-.12),.077)
    c.beam('physics',(.22,.43,-.12),(1.16,.43,-.12),.09,.36)
    return m,c


def nameplate(name):
    mat='tus_placa';MATS[mat]=('ffffff',.92,0,mat);img=Image.new('RGB',(512,80),'#204d4c');d=ImageDraw.Draw(img)
    font=ImageFont.truetype('DejaVuSans-Bold.ttf',40)
    while d.textlength(name,font=font)>482:font=ImageFont.truetype('DejaVuSans-Bold.ttf',font.size-1)
    d.text((256,39),name,font=font,anchor='mm',fill='#eee9de');m=Mesh()
    pts=[(.71,2.06,.815),(2.22,2.06,.815),(2.22,2.31,.815),(.71,2.31,.815)];uv=[(0,1),(1,1),(1,0),(0,0)]
    m.box('rv_teal',(1.465,2.185,.804),(1.525,.257,.035));m.face(mat,[(x,y,.832) for x,y,z in pts],uv,normal=(0,0,1))
    return m,{mat:img}

ASSET='assets/biblioteca/local/comunes/marquesina_tus/modelos'
GARDEN='sardinero/mirador_reina_victoria'
PILOT='sardinero/marquesinas_tus'
STOPS=(
    (GARDEN, 'luis_martinez', 'Luis Martínez', (1836.4,-986.4), -math.degrees(math.atan2(.327,.945)),22,169),
    (PILOT, 'reina_victoria_129', 'Reina Victoria 129', (1827.49,-974.31), 180-math.degrees(math.atan2(.327,.945)),32,191),
)


def stops_for(zone):
    items=[]
    for z,slug,name,(x,w),rot,num,municipal in STOPS:
        if z!=zone: continue
        q=p(x,w);rad=math.radians(rot);t=np.array([math.cos(rad),-math.sin(rad)]);n=np.array([math.sin(rad),math.cos(rad)])
        cover=Polygon([q+t*u+n*v for u,v in ((-2.65,-.8),(2.65,-.8),(2.65,.8),(-2.65,.8))]);dist=cover.distance(ROAD)
        assert dist>=.75,(slug,dist)
        y=round(grade(q)+.035,4)
        common=dict(pos_xz=[x,w],rot_deg=rot,y_offset=y,snap_to_ground=False,is_building=False)
        items.extend([dict(id='marquesina_'+slug,asset_id='marquesina_tus_'+slug,collision_asset_id='marquesina_tus_col',collision_layer=2,stop_id=municipal,stop_num=num,**common)])
        print(slug, 'calzada a techo',round(dist,2),'m, nivel',y)
    return items


def install_assets():
    d=ROOT/ASSET;d.mkdir(parents=True,exist_ok=True);m,c=make_shelter()
    assets=[('marquesina_tus',m,{}),('marquesina_tus_col',c,{})]
    for _,slug,name,*_ in STOPS:
        sign,tex=nameplate(name.upper());instance,_=make_shelter()
        for material,vertices in sign.b.items():instance.b[material].extend(vertices)
        assets.append(('marquesina_tus_'+slug,instance,tex))
    a=ROOT/'assets/biblioteca/catalogo/indice.json';j=read(a)
    for _,slug,*_ in STOPS:
        id='rotulo_tus_'+slug;j['recursos']['modelos'].pop(id,None);(d/f'{id}.glb').unlink(missing_ok=True)
    for id,m,tex in assets:
        glb(d/f'{id}.glb',m,tex,id);j['recursos']['modelos'][id]=f'{ASSET}/{id}.glb'
    save(a,j,1)
    d=ROOT/'assets/mapa/zonas'/PILOT;d.mkdir(parents=True,exist_ok=True)
    save(d/'zona.json',dict(id=PILOT,nombre='Marquesinas verificadas de TUS',activa=True,version=1))
    save(d/'objetos.json',dict(items=stops_for(PILOT)))
    a=ROOT/'assets/mapa/indice_zonas.json';j=read(a)
    if PILOT not in j['zonas']:j['zonas'].append(PILOT);save(a,j)
