"""Fit low, broken limestone benches to the accepted game waterline."""
import json
import math

import contourpy
import numpy as np
from scipy.ndimage import gaussian_filter1d
from shapely import distance, points, union_all
from shapely.geometry import Polygon

from magdalena_cliffs import GUIDE, WEST_TOE
from magdalena_shore import PROTECT, COVE
from rocas_magdalena import clearance_features, terrain_height
from rocas_piquio import ROOT, MATS, glb

NAME='magdalena/lastras_orilla'
ZONE=ROOT/'assets/mapa/zonas'/NAME
OUT=ROOT/'assets/biblioteca/local'/NAME

def trace():
    # Sub-metre contour read from the exact triangles; it is not the PNOA tide.
    xx=np.arange(2195,3085,.8); zz=np.arange(-1055,-395,.8)
    h=np.array([[terrain_height(x,z)[0] for x in xx] for z in zz])
    return [l for l in contourpy.contour_generator(x=xx,y=zz,z=h).lines(.025) if len(l)>75]


def build():
    pavement,props,buildings=clearance_features()
    # Keep the aquarium, paths, buildings and the dry terrace. The broad
    # aquarium reservation straddles the sea; use actual structures there.
    keep=union_all([pavement.buffer(9),buildings.buffer(10),
                    PROTECT.difference(WEST_TOE.buffer(10)).buffer(1),
                    COVE.buffer(6), *(p.buffer(9) for p in props)])
    guide=union_all([GUIDE,WEST_TOE])
    for line in trace():
        s=np.r_[0,np.cumsum(np.linalg.norm(np.diff(line,axis=0),axis=1))]
        t=np.arange(0,s[-1],1.7)
        if len(t)<5: continue
        path=np.column_stack([np.interp(t,s,line[:,i]) for i in (0,1)])
        path=gaussian_filter1d(path,1.20,axis=0,mode='nearest')
        tang=np.gradient(path,axis=0); tang/=np.maximum(1e-6,np.linalg.norm(tang,axis=1,keepdims=True))
        left=tang[:,[1,0]]*[-1,1]
        for k in range(len(path)):
            a,b=[terrain_height(*q)[0] for q in (path[k]+left[k]*2,path[k]-left[k]*2)]
            if b>a:left[k]*=-1
        p=points(path)
        safe=(distance(guide,p)<23)&(distance(keep,p)>0)
        runs=np.flatnonzero(np.diff(np.r_[False,safe,False]))
        for a,b in zip(runs[::2],runs[1::2]):
            for start in range(a,b,27):
                end=min(b,start+27)
                if end-start<5:continue
                yield path[start:end],left[start:end],keep


def mesh(path,left,keep,origin):
    model={}; ns=[]; samples=[]
    for k,(p,n) in enumerate(zip(path,left)):
        x,z=p; phase=x*.41+z*.67
        # Vary with irregularly spaced cross joints, stepped benches and gaps.
        notch=(.5+.5*math.sin(phase*.57+math.sin(x*.21)))**5
        end=min(1.,k/3,(len(path)-1-k)/3)
        cluster=.5+.5*math.sin(x*.131-z*.111+1.4*math.sin(x*.049+z*.033))
        cluster=max(0.,min(1.,(cluster-.19)/.64))
        envelope=end*cluster
        reach=envelope*(.62+2.42*(.5+.5*math.sin(phase*.29))-.42*notch)
        ledge=envelope*(.48+.90*(.5+.5*math.sin(phase*.19+math.cos(z*.20)))+.42*(.5+.5*math.sin(phase))-.35*notch)
        w=2.5+6.2*envelope*(.5+.5*math.sin(phase*.26))
        row=[]
        for j,d in enumerate((-reach, -reach*.61, .32+notch*.32, 1.30+notch*.52,w)):
            q=p+n*d; base=terrain_height(*q)[0]
            # Back and seaward foot enter the terrain/water; the visible edge
            # is a fractured top and a short near-vertical face, not floating.
            levels=(min(base-.07,-.18),max(base-.09,ledge*.58-.12),max(base-.06,ledge-.065),base+ledge*.63-.11,base-.11)
            row.append(np.array([q[0],levels[j],q[1]]))
        samples.append(row)
    for k in range(len(path)-1):
        for j in range(4):
            a,b= samples[k][j:j+2]; c,d=samples[k+1][j:j+2]
            for tri in (np.array([a,b,d]),np.array([a,d,c])):
                fp=Polygon(tri[:,[0,2]])
                if fp.area<.005 or keep.intersects(fp):continue
                if max(tri[:,1])<.045:continue
                n=np.cross(tri[1]-tri[0],tri[2]-tri[0])
                if n[1]<0:tri=tri[[0,2,1]]
                x,_,z=tri.mean(axis=0)
                mat=('wet' if j==0 else 'fissure' if (k%7==3 or j==1 and k%4==0) else
                     'high' if math.sin(x*.40-z*.20)>.42 else 'ash')
                model.setdefault(mat,[]).append(tri-origin)
                ns.append(fp)
    return model,ns


def damp_colors(geom, origin):
    """Linear vertex tint on new shelves; no topology or collision changes."""
    result={}
    for material,tri in geom.items():
        x,y,z=(np.concatenate(tri)+origin).T
        lower=np.clip((1.85-y)/1.75,0,1)
        grain=.5+.23*np.sin(.47*x+.68*z)+.18*np.sin(1.38*x-.54*z)
        wet=lower*(.52+.48*grain)
        moss=lower*np.clip((grain-.59)*2.6,0,1)*np.clip(y*3.1,0,1)
        result[material]=np.column_stack([1-.37*wet-.23*moss,1-.31*wet-.055*moss,
                                          1-.26*wet-.30*moss,np.ones_like(y)])
    return result


def exposed_sections():
    for path,left,keep in build():
        world=path[len(path)//2]; origin=np.array([world[0],0,world[1]])
        geom,fp=mesh(path,left,keep,origin)
        if not geom or (count:=sum(map(len,geom.values())))<20: continue
        centers=(np.concatenate(list(geom.values()))+origin).mean(axis=1)
        if not any(y>.15 and y-terrain_height(x,z)[0]>.15 for x,y,z in centers):
            continue
        yield path,world,origin,geom,fp,count


def main():
    OUT.mkdir(parents=True,exist_ok=True); ZONE.mkdir(parents=True,exist_ok=True)
    MATS.update(wet=((.108,.111,.108),.51),fissure=((.155,.158,.148),.77),
                ash=((.192,.194,.181),.81),high=((.218,.222,.204),.85))
    index=ROOT/'assets/biblioteca/catalogo/indice.json'; catalog=json.loads(index.read_text())
    models=catalog['recursos']['modelos']; old={k for k in models if k.startswith('mag_toe_')}
    items=[]; tris=0; all_clear=[]; lengths=[]
    pavement,props,buildings=clearance_features()
    for path,world,origin,geom,fp,count in exposed_sections():
        name=f'mag_toe_{len(items):02d}'
        hull=union_all(fp); all_clear.append([pavement.distance(hull), buildings.distance(hull),min(p.distance(hull) for p in props)])
        for ident,data in ((name,geom),(name+'_colision',{'colision':np.concatenate(list(geom.values()))})):
            p=OUT/(ident+'.glb')
            glb(p,data,colors=damp_colors(geom,origin) if ident==name else None)
            models[ident]=p.relative_to(ROOT).as_posix(); old.discard(ident)
        items.append(dict(id=name,asset_id=name,pos_xz=world.tolist(),snap_to_ground=False,
                          collision_asset_id=name+'_colision',collision_layer=4))
        tris+=count; lengths.append(float(np.linalg.norm(np.diff(path,axis=0),axis=1).sum()))
    for k in old:
        (ROOT/models.pop(k)).unlink(missing_ok=True)
    assert 10<=len(items)<=40 and tris<7000
    index.write_text(json.dumps(catalog,ensure_ascii=False,indent=1)+'\n')
    (ZONE/'zona.json').write_text(json.dumps(dict(id=NAME,nombre='Lastras de la orilla rocosa de La Magdalena',activa=True,version=1),ensure_ascii=False,indent=2)+'\n')
    (ZONE/'objetos.json').write_text(json.dumps(dict(items=items),ensure_ascii=False,indent=1)+'\n')
    print('sections:',len(items),'faces:',tris,'total length:',round(sum(lengths)), 'minimum to path, building, prop:',np.min(all_clear,axis=0))


if __name__=='__main__': main()
