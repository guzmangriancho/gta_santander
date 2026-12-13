"""Small ridge lookout and woodland beside the original La Peña trail.

All placement coordinates are in the project's EPSG:25830-based world XZ.
The native GTAP trail, GTAR streets and GTAT relief are not regenerated.
"""

import json, math
import numpy as np
from shapely import union_all
from shapely.geometry import Point, Polygon
from hernan_cortes import ROOT, WORLD, center, grid, read
from mortera_iglesia import Mesh, glb
from parque_vaca import native, ell
from mortera_iglesia import MATS

ZONE='centro/pena_penacastillo'
ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN=np.array([-4655.,1335.6]); Y=133.76
CHUNKS=('c_19_08','c_19_09','c_20_08','c_20_09','c_21_09')
MATS.update({k:(c,r,m,None) for k,c,r,m in [
 ('pe_iron','344f4d',.56,.35),('pe_grid','6e7573',.69,.32),('pe_tread','6a6653',.90,0),('pe_wear','bbb8a1',.86,0),
 ('pe_cement','83776a',.91,0),('pe_red','8c4637',.94,0),('pe_yellow','bc9031',.92,0),('pe_violet','795078',.94,0),
 ('pe_trunk','8a8070',.95,0),('pe_bark','514939',.96,0),('pe_leaf','526246',.96,0),('pe_leaf_dark','394b37',.96,0),('pe_leaf_lit','66764f',.96,0)]})


def save(path,d,indent=2):path.write_text(json.dumps(d,ensure_ascii=False,indent=indent)+'\n')

def ground(x,z):
    cid=f'c_{math.floor((x+14692)/500):02}_{math.floor((5940-z)/500):02}'; cx,cz=center(cid)
    u,v=np.clip([(x-cx+250)/5,(z-cz+250)/5],0,99.999999); i,j=int(u),int(v); u-=i; v-=j
    h=grid(cid); a,b,c,d=h[j,i],h[j,i+1],h[j+1,i],h[j+1,i+1]
    return float(a+(u*(b-a)+v*(d-b) if u>=v else v*(c-a)+u*(d-c)))


def structure(path,forbidden):
    m,c=Mesh(),Mesh();w=2.85;L=2.35
    def box(mat,pos,size,physics=True):
        m.box_outward(mat,pos,size)
        if physics:c.box_outward('physics',pos,size)
    # Perforated look, continuous grate collision. Open west end towards the crest.
    box('pe_grid',(.62,Y-.049,0),(L,.098,w))
    for i in range(35):
        px=-.52+i*.066
        m.beam('pe_wear',(px,Y+.002,-1.36),(px,Y+.002,1.36),.014,.010)
    for i in range(22):
        z=-1.33+i*.126
        m.beam('pe_iron',(-.52,Y+.006,z),(1.77,Y+.006,z),.013,.012)
    for z in [-1.42,1.42]:
        box('pe_iron',(.63,Y+.95,z),(L+.06,.082,.075))
        box('pe_iron',(.63,Y+.106,z),(L+.05,.064,.061),False)
        for x in np.arange(-.49,1.8,.15):
            box('pe_iron',(float(x),Y+.50,z),(.033,.90,.038),False)
        for x in [-.50,.63,1.78]:
            box('pe_iron',(x,Y+.48,z),(.077,.96,.075),False)
            bot=ground(ORIGIN[0]+x,ORIGIN[1]+z)-.055
            if Y-bot>.10:box('pe_iron',(x,(Y+bot)/2,z),(.105,Y-bot,.105),False)
        # Continuous invisible physics panel under the handrail: no capsule-sized gaps.
        c.box_outward('physics',(.63,Y+.46,z),(L+.035,.90,.058))
    box('pe_iron',(1.78,Y+.95,0),(.077,.08,w+.035),False)
    box('pe_iron',(1.78,Y+.106,0),(.070,.064,w+.035),False)
    for z in np.arange(-1.35,1.355,.15):box('pe_iron',(1.78,Y+.5,float(z)),(.038,.90,.036),False)
    c.box_outward('physics',(1.78,Y+.46,0),(.057,.90,w))
    # Bridge the native path's raised shoulder without covering its GTAP triangles.
    # A slightly flared wing joins the level grate just off the existing trail edge.
    for j in range(17):
        def edge(i):
            f=i/17.;x=-4.115+3.58*f;hh=133.965+(Y-133.965)*f
            return [(x,hh,-.35-b*(.67+.28*f)) for b in [1,-1]]
        a,b=edge(j),edge(j+1)
        q=[a[0],b[0],b[1],a[1]]
        for model,mat in [(m,'pe_tread' if j%2 else 'pe_grid'),(c,'physics')]:model.face(mat,q,normal=(.057,1,0))
        m.beam('pe_iron',a[0],a[1],.034,.024)
        for k in range(2):
            v=np.array(a[k]);w=np.array(b[k]);v[1]-=.06;w[1]-=.06
            m.face('pe_iron',[a[k],tuple(v),tuple(w),b[k]],normal=(0,0,-1 if k==0 else 1))
    for b in (-1,1):
        m.beam('pe_iron',(-4.115,133.89,-.35+b*.64),(-.535,Y-.072,-.35+b*.92),.094,.12)
    for x,z in [(-3.88,-.87),(-3.88,.16),(-2.65,-.96),(-2.65,.23),(-1.7,-1.04),(-1.7,.31)]:
        y0=ground(*(ORIGIN+[x,z]))-.11; top=Y+(.535+x)*(-.057)
        if top-y0>.1:box('pe_iron',(x,(y0+top)/2,z),(.09,top-y0,.09),False)
    marker=np.array([-1.48,1.66]); px,pz=marker; base=ground(*(ORIGIN+marker))
    box('pe_cement',(px,base+.11,pz),(.81,.28,.79))
    for hh,h,mat in [(0,.37,'pe_violet'),(.37,.38,'pe_yellow'),(.75,.36,'pe_red')]:
        m.cylinder(mat,(px,base+.245+hh,pz),.143,h,13)
    c.box_outward('physics',(px,base+.77,pz),(.278,1.09,.278))
    fp=union_all([p for model in [m,c] for raw in model.b.values() for t in np.array(raw).reshape(-1,3,8)[:,:,[0,2]] if (p:=Polygon(t+ORIGIN)).area>1e-8]);
    assert fp.distance(forbidden)>.19,fp.distance(forbidden)
    print(f'Minimum horizontal distance to existing paths, roads, marks and buildings: {fp.distance(forbidden):.3f} m.')
    for key,mesh in [('pena_mirador',m),('pena_mirador_collision',c)]:glb(path/(key+'.glb'),mesh,{},key)


def trees(path):
    rng=np.random.default_rng(3138)
    for i in range(3):
        m=Mesh();k=7.2+i*1.25
        toe=(0,-.47,0); top=(.27+i*.06,k,.28)
        m.beam('pe_bark',toe,(.1,2.4,.13),.43,.37);m.beam('pe_trunk',(.1,2.4,.13),top,.23,.21)
        for j in range(7):
            a=j*2.399+i*.36; extent=rng.uniform(.9,2.45); level=k*(.55+j*.076)
            p=(math.cos(a)*extent,level,math.sin(a)*extent)
            m.beam('pe_trunk',(.18,level-1.45,.2),(p[0]*.73,level+.21,p[2]*.74),.10+j*.004)
            ell(m,['pe_leaf','pe_leaf_dark','pe_leaf_lit'][j%3],(p[0],p[1]+.74,p[2]),(1.85+i*.15,1.17+j*.095,1.59+i*.14),n=7,k=4)
        ell(m,'pe_leaf_lit',(.34,k+.18,.3),(1.61,1.29,1.45),n=8,k=5)
        glb(path/(f'pena_eucalipto_{i}.glb'),m,{},f'Pena eucalipto {i+1}')


def main():
    path=ROOT/ASSET;path.mkdir(parents=True,exist_ok=True)
    geom=[native(c) for c in CHUNKS];g=union_all([p for bundle in geom for p in bundle]); building=[]
    for c in CHUNKS:
        for b in read(WORLD/c/'buildings_and_pois.json')['buildings']:
            for part in b['parts']:
                ring=part.get('outer_ring_local',[])
                if len(ring)>2:building.append(Polygon(np.array(ring)+center(c)).buffer(0))
    forbid=g.union(union_all(building)); structure(path,forbid);trees(path)
    # Bands digitised from orthophoto: wooded northern half, open crest and chalk quarry.
    forest=Polygon([(-5018,1432),(-4936,1353),(-4783,1258),(-4604,1155),(-4420,1109),(-4255,1081),(-4117,1120),(-4128,1217),(-4245,1220),(-4337,1253),(-4474,1301),(-4556,1312),(-4681,1308),(-4819,1371),(-4953,1445)])
    verge=Polygon([(-5114,1504),(-5043,1467),(-4969,1495),(-4860,1501),(-4685,1403),(-4713,1513),(-4906,1540),(-5052,1549)])
    right=Polygon([(-4374,1353),(-4257,1279),(-4180,1224),(-4111,1231),(-4143,1308),(-4263,1395)])
    sector=forest.union(verge).union(right); rng=np.random.default_rng(87825); items=[];positions=[]
    items.append(dict(id='pena_mirador',asset_id='pena_mirador',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='pena_mirador_collision',collision_layer=4))
    for z0 in range(1094,1558,15):
        for x0 in range(-5120,-4100,15):
            x,z=[round(float(v),2) for v in np.array([x0,z0])+rng.uniform(-4.6,4.6,2)]; p=Point(x,z)
            if not sector.covers(p) or forbid.distance(p)<3.4 or p.distance(Point(*ORIGIN))<32:continue
            yy=ground(x,z);sl=max(abs(yy-ground(x+4,z)),abs(yy-ground(x,z+4)))/4
            if sl>1.24 or yy<33 or rng.random()<.12:continue
            s=round(float(rng.uniform(.87,1.43) if forest.covers(p) else rng.uniform(.71,1.21)),3)
            tree=f'pena_eucalipto_{len(positions)%3}' if forest.covers(p) and rng.random()<.63 else ['roble_prado_abierto','castano_copa_extensa'][len(positions)%2]
            it=dict(id=f'pena_arbol_{len(positions):03}',asset_id=tree,pos_xz=[x,z],scale=s,rot_deg=round(float(rng.uniform(0,360)),2),snap_to_ground=True,is_building=True)
            if forbid.distance(p)<12 and len(positions)%3==0:it.update(collision_asset_id='canadio_arbol_col',collision_layer=4)
            items.append(it);positions.append((x,z))
    print('Trees:',len(positions),'trunk colliders:',sum(i.get('collision_asset_id')=='canadio_arbol_col' for i in items))
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='La Peña de Peñacastillo',activa=True,version=1));save(zone/'objetos.json',dict(items=items))
    cat=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(cat);keys=['pena_mirador','pena_mirador_collision',*(f'pena_eucalipto_{i}' for i in range(3))]
    d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in keys});save(cat,d,1)
    idx=ROOT/'assets/mapa/indice_zonas.json';d=read(idx)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(idx,d)

if __name__=='__main__':main()
