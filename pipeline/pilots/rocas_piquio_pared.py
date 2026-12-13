"""Add terrain-fitted limestone ledges to Piquío without replacing the base grid."""
import json
import math

import numpy as np
from shapely.geometry import Point, Polygon
from shapely.affinity import translate

from rocas_piquio import ROOT, OUT, ZONE, glb, terrain_height, paving, MATS

ANCHOR = np.array([1452., 0., -1334.])
NAME = 'roca_piloto_piquio_estratos'


def smooth(lo, hi, x):
    t = float(np.clip((x-lo)/(hi-lo),0,1))
    return t*t*(3-2*t)


def relief(x,z,h):
    # Interrupted, subparallel beds. Abrupt lower lip and a longer slope back
    # into the hillside. The slight offset along strike breaks repeating edges.
    strike = z + .30*(x-1452)
    bend = .22*math.sin(strike*.48) + .13*math.sin(strike*1.31)
    phase = h - .055*(z+1334) - .035*(x-1452) + bend
    layers = (0.82, 1.15, .72, .97, .47)
    bed = 0.
    for j,(level,amp) in enumerate(zip((3.25,4.55,6.05,7.65,9.25), layers)):
        centre = level + .11*math.sin(strike*.73+j*1.7)
        q = phase-centre
        edge = smooth(-.38,.03,q)*(1-smooth(.06,.94,q))
        broken = .72+.28*math.cos(strike*.56+j*1.9)
        bed += amp*edge*broken
    cracks = 1-.34*max(0.,math.cos((strike + .22*h)*1.6))**10
    return (bed*cracks+.16)*smooth(2.3,3.9,h)*(1-smooth(9.7,11.1,h))


def build():
    # Footprint is the face below the engineered wall, not the park above it.
    face = Polygon([(1433,-1347.7),(1444,-1349),(1457,-1349.3),(1465,-1342),
                    (1467,-1333),(1466,-1320),(1461,-1308),(1453,-1305.5),
                    (1443,-1310),(1437,-1321),(1431,-1334)])
    hardscape = translate(paving(31,13,33,16,(1370-563,-1410+3260,1520-563,-1250+3260)),563,-3260)
    assert not hardscape.is_empty, 'Native paving guard must contain actual roads and paths'
    props = [Point(*it['pos_xz']) for it in json.loads((ROOT/'assets/mapa/zonas/sardinero/playas/objetos.json').read_text())['items'] if 'pos_xz' in it]
    xs=np.arange(1430,1468.01,.65); zs=np.arange(-1350,-1304.9,.65)
    p={}
    for j,z in enumerate(zs):
        for i,x in enumerate(xs):
            # Small deterministic grid jitter removes diagonal bands in the surface.
            x1=x+.13*math.sin(2.7*i+1.8*j); z1=z+.13*math.cos(1.9*i-2.2*j)
            q=Point(x1,z1)
            if not face.covers(q): continue
            h=terrain_height(x1,z1)[0]
            guard = smooth(2.6,5.3,hardscape.distance(q))
            prop = min(q.distance(o) for o in props)
            guard *= smooth(3.2,5.4,prop)
            e = smooth(.45,4.7,q.distance(face.boundary))*guard
            p[i,j]=(np.array([x1,h+e*relief(x1,z1,h)-.085,z1]),h)
    groups={}; collision=[]; normals={}
    def base_normal(x,z):
        dyx=terrain_height(x+.55,z)[0]-terrain_height(x-.55,z)[0]
        dyz=terrain_height(x,z+.55)[0]-terrain_height(x,z-.55)[0]
        v=np.array([-dyx,1.1,-dyz]); return v/np.linalg.norm(v)
    for j in range(len(zs)-1):
        for i in range(len(xs)-1):
            a,b,c,d=(i,j),(i,j+1),(i+1,j+1),(i+1,j)
            for keys in ((a,b,c),(a,c,d)):
                if not all(k in p for k in keys): continue
                tri=np.array([p[k][0] for k in keys]); base=np.array([p[k][1] for k in keys]); delta=tri[:,1]-base
                if max(delta)<-.005: continue
                fp=Polygon(tri[:,[0,2]])
                if fp.distance(hardscape)<2.55 or any(fp.distance(o)<3.15 for o in props): continue
                x,y,z=tri.mean(axis=0)
                n=np.cross(tri[1]-tri[0],tri[2]-tri[0]); n /= np.linalg.norm(n)
                field=math.sin(z*.83+x*.32)*math.cos(y*2.07-z*.56)
                # Contrast follows ledge faces, not random adjoining triangles.
                mat='cal'
                if max(delta) > .29:
                    if n[1] < .49: mat='mortero'
                    elif field < -.58: mat='sillar'
                    elif n[1] > .69 and field > .58: mat='crema'
                    if n[1] > .72 and y>8.1 and math.sin(z*.8+x*.27)>.88: mat='musgo'
                groups.setdefault(mat,[]).append(tri-ANCHOR)
                ns=[]
                for (vx,vy,vz),dh in zip(tri,delta):
                    w=.83*smooth(.02,.56,dh)
                    vn=n*w+base_normal(vx,vz)*(1-w); ns.append(vn/np.linalg.norm(vn))
                normals.setdefault(mat,[]).append(ns)
                collision.append(tri-ANCHOR)
    assert 500 < len(collision) < 7000, len(collision)
    print('wall mesh triangles',len(collision),'surfaces',len(groups))
    return groups, collision, normals


def main():
    groups, collision, normals = build()
    # Less contrast than loose rocks; the face must read as one outcrop.
    MATS.update(cal=((.284,.259,.217),.96),sillar=((.279,.251,.210),.96),
                crema=((.330,.303,.252),.95),mortero=((.237,.215,.179),.97),
                musgo=((.230,.250,.161),.98))
    glb(OUT/f'{NAME}.glb',groups,normals)
    glb(OUT/f'{NAME}_colision.glb',{'colision':collision})
    cat=ROOT/'assets/biblioteca/catalogo/indice.json'
    idx=json.loads(cat.read_text())
    for k in (NAME,NAME+'_colision'):
        idx['recursos']['modelos'][k]=(OUT/f'{k}.glb').relative_to(ROOT).as_posix()
    cat.write_text(json.dumps(idx,ensure_ascii=False,indent=1)+'\n')
    objects=ZONE/'objetos.json'; data=json.loads(objects.read_text())
    data['items']=[o for o in data['items'] if o['id']!=NAME]
    data['items'].append({'id':NAME,'asset_id':NAME,'pos_xz':[float(ANCHOR[0]),float(ANCHOR[2])],
                          'snap_to_ground':False,'collision_layer':4,'collision_asset_id':NAME+'_colision'})
    objects.write_text(json.dumps(data,ensure_ascii=False,indent=1)+'\n')


if __name__=='__main__':
    main()
