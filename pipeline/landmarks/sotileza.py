"""Rampa de Sotileza: retaining wall and public art; no road/sidewalk overlays."""
from __future__ import annotations
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import STRtree, union_all
from shapely.geometry import Point, Polygon

from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import Mesh, MATS, glb

CHUNK = 'c_27_11'
SOURCE = WORLD / CHUNK
ZONE = 'centro/sotileza'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
WALL = (-751.0, 239.0)
MAST = (-793.50, 242.94)
MATS.update({
    'st_stone': ('ffffff', .98, 0, 'st_stone'), 'st_worn': ('a39d8e', .98, 0, None),
    'st_cap': ('74564c', .95, 0, None), 'st_rail': ('747770', .68, .20, None),
    'st_ivy': ('53653d', .97, 0, None), 'st_ivy_dark': ('3d5435', .97, 0, None),
    'st_aluminum': ('ffffff', .82, .10, 'st_letters'), 'st_plaque': ('bfbaaa', .87, .08, None),
    'st_blue': ('16365b', .60, .28, None), 'st_gold': ('bb9443', .68, .25, None),
    'st_dress': ('984134', .85, .14, None), 'st_bronze': ('b89872', .77, .25, None),
    'st_hair': ('513934', .89, .12, None), 'st_scope': ('403a30', .69, .25, None),
})


def native():
    """Visible GTAR/GTAP triangles: forbid encroachment on every road group."""
    x0, z0 = center(CHUNK)
    rows = []
    for name, groups, header in [('roads', 4, (b'GTAR',3,4)), ('pedestrian',1,(b'GTAP',2,1))]:
        raw = (SOURCE/f'{name}_mesh.bin').read_bytes()
        assert struct.unpack_from('<4sII',raw) == header
        off = 12
        for g in range(groups):
            n,k = struct.unpack_from('<II',raw,off)
            off += 8
            v = np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3) + (x0,0,z0)
            tris = np.frombuffer(raw,'<i4',k,off+40*n).reshape(-1,3)
            off += 40*n+4*k
            for t in v[tris]:
                if t[:,0].max() < -811 or t[:,0].min() > -704 or t[:,2].max() < 189 or t[:,2].min() > 275:
                    continue
                p = Polygon(t[:,[0,2]])
                if p.area > 1e-7:
                    rows.append((p,g if name=='roads' else 4,np.linalg.solve(np.c_[t[:,[0,2]],np.ones(3)],t[:,1])))
        assert off == len(raw)
    return rows


def surfaces(rows):
    tree = STRtree([p for p,_,_ in rows])
    def heights(x,z,groups):
        return [float(rows[i][2]@[x,z,1]) for i in tree.query(Point(x,z),predicate='intersects') if rows[i][1] in groups]
    return heights


def textures():
    rng = random.Random(4336984)
    stone = Image.new('RGB',(768,768),'#53534a')
    d = ImageDraw.Draw(stone)
    for j in range(20):
        x = rng.randint(-80,-20)
        y = j*41 - 18
        while x<768:
            w,h = rng.randint(54,132),rng.randint(34,46)
            c = rng.randint(112,165)
            d.polygon([(x+2,y+4),(x+w-8,y+1),(x+w-2,y+9),(x+w-3,y+h-4),(x+6,y+h-2)],fill=(c,c-2,c-12))
            d.line([(x+6,y+4),(x+w-8,y+2),(x+w-3,y+9)],fill=(c+17,c+15,c+3),width=2)
            for _ in range(65):
                a,b = x+rng.randrange(7,w-7), y+rng.randrange(6,min(h-4,35))
                k = c+rng.randrange(-34,23)
                d.ellipse((a,b,a+2,b+1),fill=(k,k-2,k-10))
            x+=w
    # Original public-domain Pereda text, newly typeset; no photo or copy of the original handwriting.
    text = ('El cuarto era angosto, bajo de techo y triste de luz; negreaban á partes las paredes, '
            'que habían sido blancas, y un espeso tapiz de roña, empedernida casi, cubría las carcomidas tablas del suelo. '
            'Contenía una mesa de pino, un derrengado sillón de vaqueta y tres sillas desvencijadas; un crucifijo con un ramo '
            'de laurel seco, dos estampas de la Pasión y un rosario de Jerusalén, en las paredes; un tintero de cuerno con '
            'pluma de ave, un viejo breviario muy recosido, una carpetilla de badana negra, un calendario y una palmatoria '
            'de hoja de lata, encima de la mesa; y, por último, un paraguas de mahón azul con corva empuñadura de asta, '
            'en uno de los rincones más obscuros. El cuarto tenía también una alcoba, en cuyo fondo, y por los resquicios '
            'que dejaba abiertos una cortinilla de indiana, que no alcanzaba á tapar la menguada puerta, se entreveía una '
            'pobre cama, y sobre ella un manteo y un sombrero de teja.')
    lettering = Image.new('RGBA',(4096,544),(206,199,177,0))
    font = ImageFont.truetype('/usr/share/fonts/opentype/urw-base35/Z003-MediumItalic.otf',39)
    def lines_for(words,width):
        lines=['']
        for word in words:
            q=(lines[-1]+' '+word).strip()
            if font.getlength(q)>width: lines.append(word)
            else: lines[-1]=q
        return lines
    # Ten lines of text, faithful to scale and general rhythm rather than copying the artist's hand.
    words=(text+' '+text).split()
    d=ImageDraw.Draw(lettering)
    for j,line in enumerate(lines_for(words,3990)[:10]):
        d.text((rng.randint(20,45),j*50+16),line,font=font,fill=(203,200,183,255),anchor='lt')
    return {'st_stone':stone,'st_letters':lettering}


def place_wall(vis,col,height,road):
    doc = json.loads((SOURCE/'road_graph.json').read_text())
    spline = np.array(next(e['spline_points_local'] for e in doc['edges'] if e['osm_id']=='4336984'))[:,[0,2]]+center(CHUNK)
    # Inner side of the lower bend only. Ends taper with the upper terrace.
    raw = spline[36:48]
    dist = np.r_[0.,np.cumsum(np.linalg.norm(np.diff(raw,axis=0),axis=1))]
    interp = lambda u: np.array([np.interp(u,dist,raw[:,i]) for i in range(2)])
    sections=[]
    for k,u in enumerate(np.linspace(0,dist[-1],71)):
        t=interp(min(u+.8,dist[-1]))-interp(max(0,u-.8)); t/=np.linalg.norm(t)
        outward=np.array([-t[1],t[0]])
        ctr=interp(u); q=ctr-outward*3.96
        # Expand the setback where the native sidewalk flares at the lower mouth.
        for _ in range(30):
            if Point(q).distance(road)>.16:break
            q-=outward*.08
        lip=height(*(ctr-outward*3.28),(2,4))
        base=min(max(lip,default=ground(*q)),ground(*q)+.20)-.32
        h=float(np.interp(u/dist[-1],[0,.08,.22,.71,.84,.95,1],[.15,1.0,2.55,4.18,3.65,2.22,.2]))
        top=base+h
        sections.append((q,outward,base,top,u))
    def p(q,h):return (q[0],h,q[1])
    q,n,lo,hi,_=sections[33]
    tangent=np.array([n[1],-n[0]])
    # Small interpretation plaque on the stone itself, away from the sidewalk.
    for i,mat in enumerate(('st_worn','st_plaque')):
        a,b=q+n*(.022+i*.02)-tangent*(.34-i*.025),q+n*(.022+i*.02)+tangent*(.34-i*.025)
        vis.face(mat,[p(a,lo+.43+i*.025),p(b,lo+.43+i*.025),p(b,lo+.80-i*.025),p(a,lo+.80-i*.025)],normal=(n[0],0,n[1]))
    rng=random.Random(25114)
    for j,((a,na,lo,hi,u),(b,nb,lo2,hi2,v)) in enumerate(zip(sections,sections[1:])):
        A,B=a-na*.30,b-nb*.30
        n=np.r_[(na+nb)[0],0,(na+nb)[1]]
        for mesh,stone,cap in ((vis,'st_stone','st_cap'),(col,'physics','physics')):
            mesh.face(stone,[p(a,lo),p(b,lo2),p(b,hi),p(a,hi)],uv=[(u/3.4,lo/3.4),(v/3.4,lo2/3.4),(v/3.4,hi2/3.4),(u/3.4,hi/3.4)],normal=n)
            mesh.face(stone,[p(A,lo),p(B,lo2),p(B,hi),p(A,hi)],normal=-n)
            mesh.face(cap,[p(a,hi),p(b,hi2),p(B,hi2),p(A,hi)],normal=(0,1,0))
        if j in (0,len(sections)-2):
            q,Q,low,high=(a,A,lo,hi) if j==0 else (b,B,lo2,hi2)
            for mesh,mat in ((vis,'st_stone'),(col,'physics')): mesh.face(mat,[p(q,low),p(Q,low),p(Q,high),p(q,high)],normal=None if j==0 else (1,0,1))
        vis.face('st_cap',[p(a+na*.014,hi-.25),p(b+nb*.014,hi2-.25),p(b+nb*.014,hi2+.03),p(a+na*.014,hi+.03)],normal=n,uv=None)
        # Direct UVs keep the writing reading left to right as seen from the pavement.
        if min(hi-lo,hi2-lo2)>1.4:
            front,front2=a+na*.014,b+nb*.014
            v0,v1=u/dist[-1],v/dist[-1]
            vis.face('st_aluminum',[p(front,lo+.55),p(front2,lo2+.55),p(front2,hi2-.38),p(front,hi-.38)],uv=[(v0,1),(v1,1),(v1,0),(v0,0)],normal=n)
        # Thin metal rim rails; mounted behind wall face so they do not overhang the footway.
        if min(hi-lo,hi2-lo2)>1.3:
            for level in (.37,.74):vis.beam('st_rail',p(A,hi+level),p(B,hi2+level),.026)
            if j%3==0:vis.beam('st_rail',p(A,hi),p(A,hi+.76),.044)
        if j%4==1 and hi-lo>1.3:
            at=(a+b)/2; h=lo+rng.uniform(.45,max(.46,hi-lo-.40))
            for k in range(rng.randint(4,9)):
                lateral=(b-a)*rng.uniform(-.32,.32); sh=at+lateral+(na+nb)*.016
                vis.disc('st_ivy' if k%3 else 'st_ivy_dark',p(sh,h+rng.uniform(-.23,.23)),rng.uniform(.035,.088),n,5)


def place_mast(m,c):
    x,z=MAST
    base=ground(x,z)-.08
    m.cylinder('st_worn',(x,base-.36,z),.44,.52,20)
    m.lathe('st_blue',(x,base+.10,z),1,8.02,[(0,.40),(.97,.207),(1,.20)],32)
    m.disc('st_blue',(x,base+8.12,z),.20,(0,1,0),24)
    c.lathe('physics',(x,base-.3,z),1,8.48,[(0,.425),(.045,.40),(1,.20)],18)
    # Gold low relief at the foot, alternating short wave lines around the sleeve.
    def wave(a,row):
        y=base+.28+row*.19+.064*math.sin(a*5+row*.8)
        r=.405-.2*(y-base)/8.02
        return (x+r*math.cos(a),y,z+r*math.sin(a))
    for row in range(6):
        for j in range(40):
            a=2*math.pi*j/40
            if (j+row*7)%11 not in (0,1): m.beam('st_gold',wave(a,row),wave(a+math.pi/20,row),.022)
    # Painted bronze figure: fitted red dress, two raised arms and horizontal telescope.
    tip=base+8.12
    f=np.array((.88,.475)); f/=np.linalg.norm(f); side=np.array((-f[1],f[0]))
    def p(a,h,b=0):
        q=np.array((x,z))+f*a+side*b
        return (q[0],tip+h,q[1])
    def oval(center_,scales,mat):
        a,h,b=center_; l,v,w=scales
        def at(i,j):
            theta=math.pi*i/10; phi=math.tau*j/16
            return p(a+l*math.sin(theta)*math.cos(phi),h+v*math.cos(theta),b+w*math.sin(theta)*math.sin(phi))
        for i in range(10):
            for j in range(16):
                pts=[at(i,j),at(i+1,j),at(i+1,j+1),at(i,j+1)]
                if i==0:pts=pts[:3]
                elif i==9:pts=[pts[0],pts[1],pts[3]]
                ctr=np.array(p(a,h,b)); q=np.mean(pts,axis=0)-ctr
                m.face(mat,pts,normal=q)
    for b in (-.073,.073):
        oval((.014,.045,b),(.12,.045,.060),'st_scope')
        m.beam('st_bronze',p(-.04,.09,b),p(-.055,.43,b),.082)
        m.beam('st_bronze',p(-.055,.38,b),p(-.024,.65,b),.096)
    profile=[(.60,.128,.152),(.77,.145,.167),(.98,.158,.191),(1.12,.104,.133),(1.29,.121,.157),(1.50,.119,.177),(1.595,.077,.109)]
    for (h,a,b),(hh,A,B) in zip(profile,profile[1:]):
        for j in range(18):
            t,tt=j*math.tau/18,(j+1)*math.tau/18
            face=[p(a*math.cos(t),h,b*math.sin(t)),p(a*math.cos(tt),h,b*math.sin(tt)),p(A*math.cos(tt),hh,B*math.sin(tt)),p(A*math.cos(t),hh,B*math.sin(t))]
            m.face('st_dress',face,normal=np.mean(face,axis=0)-np.array(p(0,(h+hh)/2)))
    m.beam('st_bronze',p(.00,1.53),p(.04,1.75),.098)
    oval((.051,1.792,0),(.106,.151,.095),'st_bronze')
    oval((.004,1.847,0),(.112,.123,.102),'st_hair')
    for b,end in [(.152,.31),(-.145,.47)]:
        elbow=p(.21,1.49,b); hand=p(end,1.795,b*.27)
        m.beam('st_bronze',p(.00,1.51,b),elbow,.083)
        m.beam('st_bronze',elbow,hand,.070)
        oval((end,1.795,b*.27),(.057,.036,.034),'st_bronze')
    m.beam('st_scope',p(.096,1.805,.015),p(.67,1.824,.015),.047)
    m.beam('st_scope',p(.61,1.823,.015),p(.70,1.826,.015),.065)


def export(path,mesh,images,label):
    glb(path,mesh,images,label)
    if 'st_aluminum' not in mesh.b:return
    # Masked letters on the sculpted wall, not a copied photograph or an extra street surface.
    raw=path.read_bytes(); n=struct.unpack_from('<I',raw,12)[0]; header=json.loads(raw[20:20+n]); tail=raw[20+n:]
    for mat in header['materials']:
        if mat['name']=='st_aluminum': mat.update(alphaMode='MASK',alphaCutoff=.3)
    data=json.dumps(header,ensure_ascii=True,separators=(',',':')).encode();data+=b' '*((-len(data))%4)
    path.write_bytes(struct.pack('<4sIII4s',b'glTF',2,20+len(data)+len(tail),len(data),b'JSON')+data+tail)


def validate(mesh,road,walk):
    arrs=[np.asarray(v)[:,[0,2]].reshape(-1,3,2) for v in mesh.b.values() if v]
    q=union_all([p for a in arrs for t in a if (p:=Polygon(t)).area>1e-7])
    rd,pd=q.distance(road),q.distance(walk)
    print(f'Clearance: GTAR driving/stripes {rd:.3f} m; GTAR/GTAP footway {pd:.3f} m; footway overlap {q.intersection(walk).area:.4f} m²')
    assert rd>.15 and pd>.03


def main():
    rows=native(); heights=surfaces(rows)
    road=union_all([p for p,g,a in rows if g in (0,1,3)])
    walk=union_all([p for p,g,a in rows if g in (2,4)])
    area=union_all([road,walk]); out=ROOT/ASSETS; out.mkdir(parents=True,exist_ok=True)
    sources=[('paredon',WALL),('mastil',MAST)]
    products=[]
    for name,origin in sources:
        v,c=Mesh(),Mesh()
        if name=='paredon':place_wall(v,c,heights,area)
        else:place_mast(v,c)
        for mesh in (v,c):
            validate(mesh,road,walk)
            for m,arr in mesh.b.items():mesh.b[m]=[(x-origin[0],y,z-origin[1],nx,ny,nz,u,t) for x,y,z,nx,ny,nz,u,t in arr]
        products.append((name,origin,v,c))
    objects=[]; files={}
    for name,origin,v,c in products:
        key='sotileza_'+name; col=key+'_colision'
        export(out/(key+'.glb'),v,textures() if name=='paredon' else {},key)
        export(out/(col+'.glb'),c,{},col)
        files[key]=f'{ASSETS}/{key}.glb';files[col]=f'{ASSETS}/{col}.glb'
        objects.append(dict(id=key,asset_id=key,collision_asset_id=col,collision_layer=4,pos_xz=list(origin),snap_to_ground=False,is_building=True))
    save=lambda p,data,indent=2:p.write_text(json.dumps(data,ensure_ascii=False,indent=indent)+'\n')
    q=ROOT/'assets/mapa/zonas'/ZONE; q.mkdir(parents=True,exist_ok=True)
    save(q/'zona.json',dict(id=ZONE,nombre='Sotileza y Cabildo de Arriba',activa=True,version=1))
    save(q/'objetos.json',dict(items=objects))
    index=ROOT/'assets/mapa/indice_zonas.json';data=json.loads(index.read_text())
    if ZONE not in data['zonas']:data['zonas'].append(ZONE);save(index,data)
    cat=ROOT/'assets/biblioteca/catalogo/indice.json'; data=json.loads(cat.read_text())
    data['recursos']['modelos'].update(files);save(cat,data,1)


if __name__=='__main__':main()
