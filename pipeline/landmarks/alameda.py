"""Alameda de Oviedo: add freestanding tree rows and benches, no new ground layer."""
from __future__ import annotations
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.geometry import Point, Polygon, LineString
from shapely.affinity import rotate, translate
from hernan_cortes import ROOT, WORLD, center, ground, chunk_at
from mortera_iglesia import Mesh, MATS, glb

CHUNKS = ('c_25_11','c_26_11')
ZONE = 'centro/alameda'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
MATS.update({
    'ao_bark':('ffffff',.96,0,'ao_bark'),
    'ao_leaf0':('78984d',.99,0,'ao_leaves'), 'ao_leaf1':('678a45',.98,0,'ao_leaves'),
    'ao_leaf2':('567641',.98,0,'ao_leaves'), 'ao_leaf3':('7f9053',.98,0,'ao_leaves'),
    'ao_green':('274942',.80,.06,None), 'ao_glint':('446058',.85,.03,None),
    'ao_cast':('a9aaa1',.73,.23,None), 'ao_fix':('585b55',.70,.25,None),
})

def native(source):
    """Visible GTAR/GTAP triangles: forbid encroachment on every road group."""
    x0, z0 = center(source.name)
    rows = []
    for name, groups, header in [('roads', 4, (b'GTAR',3,4)), ('pedestrian',1,(b'GTAP',2,1))]:
        raw = (source/f'{name}_mesh.bin').read_bytes()
        assert struct.unpack_from('<4sII',raw) == header
        off = 12
        for g in range(groups):
            n,k = struct.unpack_from('<II',raw,off)
            off += 8
            v = np.frombuffer(raw,'<f4',3*n,off).reshape(-1,3) + (x0,0,z0)
            tris = np.frombuffer(raw,'<i4',k,off+40*n).reshape(-1,3)
            off += 40*n+4*k
            for t in v[tris]:
                if t[:,0].max() < -2050 or t[:,0].min() > -1310 or t[:,2].max() < 60 or t[:,2].min() > 430:
                    continue
                p = Polygon(t[:,[0,2]])
                if p.area > 1e-7:
                    rows.append((p,g if name=='roads' else 4,np.linalg.solve(np.c_[t[:,[0,2]],np.ones(3)],t[:,1])))
        assert off == len(raw)
    return rows


def textures():
    rng = random.Random(381654)
    bark=Image.new('RGB',(256,512),'#7e7765'); d=ImageDraw.Draw(bark)
    for _ in range(780):
        x,y=rng.randrange(256),rng.randrange(512); w,h=rng.randrange(4,29),rng.randrange(6,56)
        fill=rng.choice(('#a19a80','#8e937c','#93917c','#74695e','#ada38c','#7f836f','#9b9f85'))
        f=[(x+rng.gauss(0,w),y+rng.gauss(0,h)) for k in range(8)]
        f=sorted(f,key=lambda q:math.atan2(q[1]-y,q[0]-x))
        for dx in (0,-256,256):
            for dy in (0,-512,512):d.polygon([(a+dx,b+dy) for a,b in f],fill=fill)
    for _ in range(5000):
        x,y=rng.randrange(256),rng.randrange(512); cr=bark.getpixel((x,y)); a=rng.randrange(-26,18)
        d.line([(x,y),(x+1,y+rng.randrange(3))],fill=tuple(min(255,max(0,p+a)) for p in cr))
    # Original layered canopy texture, tiled. Soft silhouette comes from the lobed volumes.
    leaf=Image.new('RGB',(256,256),'#aeb09a'); d=ImageDraw.Draw(leaf)
    for _ in range(3250):
        x,y=rng.randrange(256),rng.randrange(256); w,h=rng.randrange(1,8),rng.randrange(2,9)
        c=rng.randrange(154,241); d.polygon([(x-w,y+1),(x-2,y-2),(x-1,y-h),(x+2,y-3),(x+w,y-3),(x+3,y+2),(x+1,y+h)],fill=(c,c,max(0,c-19)))
    return {'ao_bark':bark,'ao_leaves':leaf}


def tapered(m,material,centers,radii,sides=11):
    centers=np.asarray(centers); frames=[]
    for i, (p,r) in enumerate(zip(centers,radii)):
        d=centers[min(i+1,len(centers)-1)]-centers[max(i-1,0)]; d/=np.linalg.norm(d)
        ref=np.array([1.,0.,0.]) if abs(d[0])<.85 else np.array([0.,0.,1.]); u=np.cross(ref,d);u/=np.linalg.norm(u);v=np.cross(d,u)
        frames.append([p+r*(1+.08*math.sin(j*7.2))* (u*math.cos(j*math.tau/sides)+v*math.sin(j*math.tau/sides)) for j in range(sides)])
    v=0.
    for i,(a,b) in enumerate(zip(frames,frames[1:])):
        vv=v+np.linalg.norm(centers[i+1]-centers[i])/2.7
        for j in range(sides):
            k=(j+1)%sides
            pts=[a[j],b[j],b[k],a[k]]
            direction=np.mean(pts,axis=0)-(centers[i]+centers[i+1])/2
            m.face(material,pts,uv=[(j/sides,v),(j/sides,vv),((j+1)/sides,vv),((j+1)/sides,v)],normal=direction)
        v=vv


def lobe(mesh,at,sz,rng,mat,sides=12,bands=7):
    at=np.asarray(at);sz=np.asarray(sz); phi=rng.uniform(0,math.tau); rings=[]
    for k in range(1,bands):
        t=math.pi*k/bands
        row=[]
        for j in range(sides):
            a=j*math.tau/sides+phi+(k%2)*.13
            row.append(at+sz*np.array([math.sin(t)*math.cos(a),math.cos(t),math.sin(t)*math.sin(a)])*rng.uniform(.85,1.13))
        rings.append(row)
    top=at+sz*[0,1,0];bot=at-sz*[0,1,0]; offset=rng.random()*2
    def face(q):
        normal=(np.mean(q,axis=0)-at)/sz**2
        axis=int(np.argmax(abs(normal))); u=[((p[0] if axis!=0 else p[2])*.51+offset,(p[2] if axis==1 else p[1])*.58+offset) for p in q]
        # Use outward vertex normals for the continuous crowns, not triangle shading.
        start=len(mesh.b[mat]);mesh.face(mat,q,uv=u,normal=normal)
        for i,v in enumerate(mesh.b[mat][start:],start):
            n=(np.asarray(v[:3])-at)/sz**2;n/=np.linalg.norm(n)
            mesh.b[mat][i]=(*v[:3],*n,*v[6:])
    for j in range(sides):
        f=(j+1)%sides
        face([top,rings[0][j],rings[0][f]]);face([bot,rings[-1][f],rings[-1][j]])
        for a,b in zip(rings,rings[1:]):
            face([a[j],b[j],b[f]]);face([a[j],b[f],a[f]])


def tree(seed):
    rng=random.Random(seed); m,c=Mesh(),Mesh(); dx,dz=rng.uniform(-.48,.48),rng.uniform(-.4,.4)
    trunk=[(0,-.13,0),(0,.32,0),(.17*dx,1.8,.17*dz),(.55*dx,3.25,.55*dz),(dx,5.3,dz),(1.9*dx,7.18,1.9*dz),(2.4*dx,9.,2.4*dz)]
    tapered(m,'ao_bark',trunk,[.58,.47,.41,.355,.25,.145,.039],16)
    c.cylinder('physics',(0,-.20,0),.48,3.12,12)
    # Branches and smaller foliage clumps, avoiding the rigid sphere outline of a single canopy.
    a0=rng.random()*math.tau
    for j in range(7):
        a=a0+j*2.4+rng.uniform(-.3,.3); co,si=math.cos(a),math.sin(a)
        y=rng.uniform(3.65,6.25); spread=rng.uniform(2.5,4.9) * (1-.18*(y-3.65)/2.6)
        p=np.array([dx*.67,y,dz*.67]); mid=p+[co*spread*.48,1.5,si*spread*.48]; tip=p+[co*spread,rng.uniform(2.6,4.3),si*spread]
        tapered(m,'ao_bark',[p,mid,mid*.36+tip*.64,tip],[.24,.15,.079,.025],8)
        for k in range(3):
            ang=a+rng.uniform(-1.05,1.05); radius=rng.uniform(.57,1.45)
            sh=tip+[math.cos(ang)*radius,rng.uniform(-.25,1.7),math.sin(ang)*radius]
            if k<2:tapered(m,'ao_bark',[mid,tip*.87+mid*.13,sh],[.073,.052,.013],6)
            lobe(m,sh,(rng.uniform(1.54,2.55),rng.uniform(1.08,1.90),rng.uniform(1.51,2.55)),rng,f'ao_leaf{rng.randrange(4)}')
    for j in range(7):
        sh=(rng.uniform(-2.6,2.6)+dx, rng.uniform(8.2,11.7),rng.uniform(-2.6,2.6)+dz)
        lobe(m,sh,(rng.uniform(1.4,2.5),rng.uniform(1.27,2.31),rng.uniform(1.43,2.65)),rng,f'ao_leaf{rng.randrange(4)}')
    return m,c


def bench():
    m,c=Mesh(),Mesh()
    # Local +Z is the seat/front. Five timber slats at the seat, five at the back.
    for j in range(5):
        m.box_outward('ao_green' if j%2 else 'ao_glint',(0,.436+abs(j-2)*.006,-.20+j*.102),(2.16,.043,.086))
        m.box_outward('ao_green' if j%3 else 'ao_glint',(0,.535+j*.090,-.241-j*.014),(2.16,.074,.039))
    for x in (-.82,.82):
        for profile in ([(-.35,-.06),(-.29,.065),(-.17,.22),(.00,.393),(.21,.413)],[(.288,-.06),(.228,.055),(.105,.23),(.027,.396)],[(.056,.37),(-.15,.40),(-.245,.55),(-.30,.75),(-.312,.917)]):
            tapered(m,'ao_cast',[(x,y,z) for z,y in profile],[.048,.063,.046,.034,.026][:len(profile)],9)
        for z in [-.345,.282]:m.box_outward('ao_cast',(x,-.045,z),(.20,.068,.19))
        for y,z in [(.54,-.215),(.90,-.272),(.455,.185)]:m.box_outward('ao_fix',(x,y,z),(.037,.017,.026))
    c.box_outward('physics',(0,.31,0),(2.16,.82,.71))
    return m,c


def build():
    rows=[r for ch in CHUNKS for r in native(WORLD/ch)]
    rd=union_all([p for p,g,a in rows if g in (0,1,3)])
    walk=union_all([p for p,g,a in rows if g in (2,4)])
    rng=random.Random(457048)
    route=lambda x:150.4-.356*(x+1390)
    # Street-view/orthophoto spacing is approximate, fitted to the available garden strips in the game.
    # The interruption at Perines/Alceda and the approaches at the ends are left open.
    laterals=[(-1996,5.5),(-1907,5.5),(-1831,6),(-1782,5.5),(-1714,6),(-1550,5.5),(-1438,5.5),(-1356,5.5)]
    no_plant=[(-1711,-1628),(-2008,-1992),(-1357,-1328)]
    corridor=LineString([(-2005,route(-2005)),(-1355,route(-1355))]).buffer(1.7)
    objects=[]; clear=[]; placements=[]; groups={}
    def place(asset,x,z,dim,angle,name,clearance):
        x,z=round(x,3),round(z,3)
        fp=translate(rotate(dim,-angle,origin=(0,0)),x,z)
        d1,d2,d3=fp.distance(rd),fp.distance(walk),fp.distance(corridor)
        if min(d1,d2)<clearance or d3<.02 or any(fp.distance(p)<.25 for p in placements):return False
        h=ground(x,z); placements.append(fp); clear.append([d1,d2,d3]); ch=chunk_at(x,z)
        assert ch in CHUNKS
        q=dict(id='alameda_'+name,asset_id=asset,collision_asset_id=('alameda_tronco_colision' if asset.startswith('alameda_platano') else 'alameda_banco_colision'),
               collision_layer=4,pos_xz=[x,z],y_offset=round(h,3),rot_deg=round(angle,3),snap_to_ground=False,is_building=True)
        objects.append(q);groups[ch]=groups.get(ch,0)+1
        return True
    def allowed(x):return not any(a<=x<=b for a,b in no_plant) and not any(abs(x-c)<d for c,d in laterals)
    for s,offset in enumerate((-4.15,7.75)):
        for i,x in enumerate(np.arange(-1989+s*2.2,-1359,12.4-s*.2)):
            x+=rng.uniform(-1.8,1.8)
            if not allowed(x):continue
            r=rng.uniform(0,359)
            for j in (0,.45,-.45,.90,-.90,1.35,-1.35):
                z=route(x)+offset+j
                if place(f'alameda_platano_{(i+s)%4+1}',x,z,Point(0,0).buffer(.64),r,f'platano_{s}_{i:02d}',.34):break
    B=Polygon([(-1.1,-.40),(1.1,-.40),(1.1,.40),(-1.1,.40)])
    for s,offset in enumerate((-2.86,5.84)):
        for i,x in enumerate([-1964,-1920,-1861,-1805,-1762,-1736,-1611,-1570,-1522,-1486,-1417,-1385]):
            x+=s*3.4
            if not allowed(x):continue
            for shift in (0,.35,.70,1.05,1.40,1.75):
                z=route(x)+offset+shift*(-1 if s==0 else 1)
                if place('alameda_banco',x,z,B,19.60+180*s,f'banco_{s}_{i:02d}',.24):break
    assert all(v>10 for v in groups.values())
    clearances=np.array(clear).min(axis=0)
    print('Objects by chunk:',groups,'trees',sum('platano' in q['id'] for q in objects),'benches',sum('banco' in q['id'] for q in objects))
    print('Min clearance road/marks, GTAR/GTAP footways, walking-test buffer:',clearances)
    return objects


def main():
    objects=build(); out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    tex=textures(); files={}
    def save_model(key,model):
        glb(out/(key+'.glb'),model,tex,key);files[key]=f'{ASSETS}/{key}.glb'
    for i in range(4):
        v,c=tree(6218+i*107);save_model(f'alameda_platano_{i+1}',v)
        if i==0:save_model('alameda_tronco_colision',c)
    v,c=bench();save_model('alameda_banco',v);save_model('alameda_banco_colision',c)
    save=lambda p,obj,n=2:p.write_text(json.dumps(obj,indent=n,ensure_ascii=False)+'\n')
    dest=ROOT/'assets/mapa/zonas'/ZONE;dest.mkdir(parents=True,exist_ok=True)
    save(dest/'zona.json',dict(id=ZONE,nombre='Alameda de Oviedo',activa=True,version=1))
    save(dest/'objetos.json',dict(items=objects))
    idx=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(idx.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(idx,d)
    cat=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(cat.read_text());d['recursos']['modelos'].update(files);save(cat,d,1)


if __name__=='__main__':main()
