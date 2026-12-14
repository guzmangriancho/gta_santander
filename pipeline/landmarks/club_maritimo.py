"""Over-water clubhouse and short footbridge. Data/provenance: docs/CLUB_MARITIMO.md."""
from __future__ import annotations
import json
import math
import struct
import subprocess

import numpy as np
from shapely import constrained_delaunay_triangles, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient

from hernan_cortes import ROOT, WORLD
from mortera_iglesia import MATS, Mesh, glb
from darsena_molnedo import encode_terrain
from pipeline.tunnels.mesh_io import clip_triangles, encode_chunks, read_chunks

CH='c_30_11'
CENT=np.array([558.,0.,190.]); ORG=np.array([314.7,39.1]); A=.116
R=np.array([[math.cos(A),-math.sin(A)],[math.sin(A),math.cos(A)]])
ZONE='centro/club_maritimo'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
SRC='ca7f6dae8e2c2690c175135b741bd8209278bdf5'
PASEO=np.array([324.8,24.6]); CLUB=np.array([330.7,41.80]); DECK_Y=3.83
MATS.update({f'rc_{k}':(c,r,m,None) for k,c,r,m in (
 ('white','f3efe4',.88,0.),('shade','cec8b9',.92,0.),('coping','dfddd1',.85,0.),
 ('glass','43636a',.42,.08),('blueglass','567781',.45,.14),('frame','873d34',.85,.04),
 ('stone','8f8b78',.94,0.),('rooflight','c6c2b6',.91,0.),('pile','a9a090',.92,0.),('deck','b5afa0',.95,0.),
 ('teak','a77852',.93,0.),('metal','d0d2c7',.60,.14),('blue','37567a',.87,0.),
 ('navy','263742',.87,0.),('gold','c2a666',.71,.08),('dark','363e3c',.94,0.),
)})


def ring(poly):
    return list(orient(poly,sign=1.).exterior.coords)


def xyz(p,y):return (float(p[0]),float(y),float(p[1]))


def block(mesh,mat,p,lo,hi,roof=None):
    nodes=ring(p)
    for a,b in zip(nodes,nodes[1:]):
        n=(b[1]-a[1],0,a[0]-b[0]);mesh.face(mat,[xyz(a,lo),xyz(b,lo),xyz(b,hi),xyz(a,hi)],normal=n)
    mesh.polygon(roof or mat,p,hi)
    for t in constrained_delaunay_triangles(p).geoms:
        mesh.face(mat,[xyz(q,lo) for q in list(t.exterior.coords)[:3]],normal=(0,-1,0))


def rounded_east(x0,z0,x1,z1,r):
    return Polygon([(x0,z0),(x1,z0),(x1,z1-r)]+[(x1-r+r*math.cos(a),z1-r+r*math.sin(a)) for a in np.linspace(.03,math.pi/2,14)]+[(x0,z1)])


def panel(mesh,mat,a,b,y0,y1,n):mesh.face(mat,[xyz(a,y0),xyz(b,y0),xyz(b,y1),xyz(a,y1)],normal=(n[0],0,n[1]))


def casement(mesh,x,z,w,y,h,out=(0,-1),frame='rc_frame',grid=3):
    o=np.array(out);t=np.array([-o[1],o[0]]);q=np.array([x,z]);a,b=q-w*.5*t,q+w*.5*t
    panel(mesh,frame,a+o*.023,b+o*.023,y-h*.5,y+h*.5,o)
    for i in range(grid):
        l=a+t*(i*w/grid+.055)+o*.039;r=a+t*((i+1)*w/grid-.055)+o*.039
        panel(mesh,'rc_glass' if i%3 else 'rc_blueglass',l,r,y-h*.50+.074,y+h*.50-.074,o)
    mesh.beam('rc_coping',xyz(a+o*.075,y-h*.5-.05),xyz(b+o*.075,y-h*.5-.05),.050,.14)


def railing(m,c,poly,y,segments=None,physical=False):
    coords=ring(poly) if isinstance(poly,Polygon) else list(poly)
    for i,(a,b) in enumerate(zip(coords,coords[1:])):
        if segments is not None and i not in segments:continue
        a,b=np.array(a),np.array(b);L=np.linalg.norm(b-a)
        if L<.025:continue
        for h in (.29,.56,.89):m.beam('rc_metal',xyz(a,y+h),xyz(b,y+h),.027)
        m.beam('rc_teak',xyz(a,y+.95),xyz(b,y+.95),.057,.075)
        for t in np.linspace(.0,1.,max(2,math.ceil(L/1.36)+1)):
            q=a+(b-a)*t;m.beam('rc_metal',xyz(q,y),xyz(q,y+.92),.043)
        if physical:
            n=np.array([b[1]-a[1],a[0]-b[0]])/L
            for side in (n,-n):panel(c,'physics',a,b,y-.1,y+1.,side)


def shell():
    m,c=Mesh(),Mesh()
    slab=rounded_east(-.1,-.10,49.9,17.2,3.6)
    # Keep the real water layer between the unclad concrete piles.
    for x in np.arange(1.15,49.,4.18):
        for z in (1.25,5.84,10.6,15.44):
            if not slab.buffer(-.25).covers(Point(x,z)):continue
            m.box_outward('rc_pile',(x,0.48,z),(.51,5.8,.55));c.box_outward('physics',(x,0.48,z),(.51,5.8,.55))
    block(m, 'rc_shade',slab,3.08,DECK_Y,'rc_deck');block(c,'physics',slab,3.08,DECK_Y)
    # The northern entrance sits west of the vertical stair bay. Leave a shallow open landing.
    lower=union_all([box(.35,.40,12.88,12.75),box(12.88,1.70,16.78,12.75),rounded_east(16.78,.40,47.95,12.75,2.3)])
    middle=rounded_east(.36,.42,47.6,11.87,1.25)
    upper=union_all([box(.42,.48,17.4,10.85),box(17.4,.48,29.4,12.25)])
    for poly,lo,hi in [(lower,DECK_Y,6.60),(middle,6.83,9.43),(upper,9.65,12.43)]:
        block(m,'rc_white',poly,lo,hi,'rc_rooflight');block(c,'physics',poly,lo,hi)
        for z in [poly.bounds[1]]:
            m.beam('rc_coping',(poly.bounds[0],hi-.12,z-.045),(poly.bounds[2]-.18,hi-.12,z-.045),.09)
    # Horizontal open bay terraces are the opposite of the closed north facade.
    for y,x0,x1,dep in [(6.68,.17,49.2,16.08),(9.51,.19,48.3,14.18),(12.54,.25,31.0,12.6)]:
        p=rounded_east(x0,.26,x1,dep,2.3)
        block(m,'rc_white',p,y-.17,y,('rc_rooflight' if y>10 else 'rc_deck') if y>7 else 'rc_blue');block(c,'physics',p,y-.17,y)
        coords=ring(p); railing(m,c,p,y,segments={i for i,(a,b) in enumerate(zip(coords,coords[1:])) if min(a[1],b[1])>dep-2.5})
    # North-facing white stair drum and vertical strip of glazing (not a rectangular extrusion).
    drum=Polygon([(12.9,1.8),(12.9,-.012)]+[(15.5+2.6*math.cos(a),-.02-2.16*math.sin(a)) for a in np.linspace(math.pi,0,28)]+[(18.1,1.8)])
    block(m,'rc_white',drum,6.90,14.03,'rc_deck');block(c,'physics',drum,6.90,14.03)
    arc=[(15.5+2.62*math.cos(a),-.02-2.18*math.sin(a)) for a in np.linspace(math.pi,0,28)]
    for a,b in zip(arc,arc[1:]):
        for y in (12.98,13.92):m.beam('rc_coping',xyz(a,y),xyz(b,y),.09)
    for i in range(4,23,2):
        a=np.array(arc[i]);b=np.array(arc[i+1]);n=np.array([a[0]-15.5,a[1]+.02]); n/=np.linalg.norm(n)
        panel(m,'rc_frame',a+n*.008,b+n*.008,10.53,11.64,n)
        panel(m,'rc_glass',a+(b-a)*.11+n*.020,b-(b-a)*.11+n*.020,10.59,11.59,n)
    casement(m,15.5,-2.22,1.24,8.94,2.14,grid=2)
    # North facade bays are set back; the roof over the eastern half is lower.
    for x in (2.24,6.06,9.90,20.7,25.22,29.72,34.22,38.72,43.22):
        for y,z in [(4.93,.4),(7.88,.42),(10.80,.48)]:
            if y>10 and x>=29.0:continue
            casement(m,x,z,1.57 if y<5.0 else 2.35,y,1.01 if y<5 else 1.19)
    # Windows sit behind both rows of sea terraces. Higher rounded bridge of the "ship".
    for x in np.linspace(2.3,45.0,13):
        for y,z in [(5.16,12.75),(8.13,11.87),(10.88,12.25)]:
            if y>10 and not 19<x<28.8:continue
            casement(m,float(x),z,2.39,y,1.36,(0,1))
    for x,n in [(.356,(-1,0)),(47.6,(1,0))]:
        for z in (2.4,5.94,9.32):
            for y in (7.95,10.88) if x<1 else (7.95,):casement(m,x,z,2.1,y,1.1,n)
    bridge=Polygon([(21.3,9.9),(29.15,9.9),(29.15,13.0)]+[(25.23+3.92*math.cos(a),13+1.8*math.sin(a)) for a in np.linspace(.0,math.pi,19)]+[(21.3,9.9)])
    block(m,'rc_white',bridge,9.52,12.62,'rc_deck');block(c,'physics',bridge,9.52,12.62)
    for a,b in zip(ring(bridge),ring(bridge)[1:]):
        if min(a[1],b[1])<13.:continue
        a,b=np.array(a),np.array(b);v=b-a
        if np.linalg.norm(v)<.01:continue
        n=np.array([v[1],-v[0]])/np.linalg.norm(v)
        panel(m,'rc_frame',a+n*.022,b+n*.022,10.34,11.38,n)
        panel(m,'rc_glass',a+.075*v+n*.032,b-.075*v+n*.032,10.43,11.28,n)
    # Roof edge, thin red frames, poles and ganged stairs visible from the bay.
    for y,x,z in [(12.42,8.1,4.3),(12.55,23.1,7.1),(9.56,42.1,4.1)]:
        m.beam('rc_metal',(x,y,z),(x,y+2.35,z),.068); m.beam('rc_metal',(x-.52,y+1.81,z),(x+.52,y+1.81,z),.04)
    for i in range(11):
        x=42.4-i*.225;y=DECK_Y+(i+.5)*.257
        m.box_outward('rc_metal',(x,y,15.51),(.231,.13,1.04));
    m.beam('rc_metal',(42.52,4.62,16.02),(40.05,7.26,16.02),.044)
    # Raised edge around the exposed lower deck, with an open gap at the landward bridge.
    railing(m,c,[(-.08,-.08),(12.5,-.08)],DECK_Y,physical=True)
    railing(m,c,[(17.4,-.08),(49.89,-.08),(49.89,13.5)],DECK_Y,physical=True)
    seaward=ring(slab)
    railing(m,c,slab,DECK_Y,segments={i for i,(a,b) in enumerate(zip(seaward,seaward[1:])) if min(a[1],b[1])>13.0},physical=True)
    railing(m,c,[(-.08,17.16),(-.08,-.08)],DECK_Y,physical=True)
    # Recessed entrance; it is an exterior landing, not a modeled interior.
    casement(m,14.88,1.70,2.08,4.98,2.27,grid=2)
    for x in (13.36,16.42):m.box_outward('rc_shade',(x,4.33,1.11),(.32,1.0,.32))
    return m,c


def walk_bridge():
    m,c=Mesh(),Mesh(); vec=CLUB-PASEO; u=vec/np.linalg.norm(vec); n=np.array([u[1],-u[0]])
    end=CLUB+u*1.88; w=1.05
    corners=[PASEO-n*w,PASEO+n*w,end+n*w,end-n*w];p=Polygon(corners)
    def h(q):return 3.752+.078*np.clip(np.dot(np.array(q)-PASEO,u)/1.90,0.,1.)
    # Slices align visual and collision and give a flush vanishing apron on the quay.
    length=np.linalg.norm(end-PASEO)
    for a,b in zip(np.linspace(0,length,25),np.linspace(0,length,25)[1:]):
        pts=[PASEO+u*a-n*w,PASEO+u*a+n*w,PASEO+u*b+n*w,PASEO+u*b-n*w]
        verts=[xyz(p_,h(p_)) for p_ in pts]
        m.face('rc_deck',verts,normal=(0,1,0));c.face('physics',verts,normal=(0,1,0))
        for i,j in [(0,3),(1,2)]:
            lo,hi=verts[i],verts[j]; normal=((1 if i else -1)*n[0],0,(1 if i else -1)*n[1]);
            m.face('rc_white',[lo,hi,(hi[0],hi[1]-.37,hi[2]),(lo[0],lo[1]-.37,lo[2])],normal=normal)
    for s in (-1,1):
        a=PASEO+u*1.48+n*s*w;b=CLUB+u*.28+n*s*w
        railing(m,c,[a,b],DECK_Y,physical=True)
        for q in [a,b]:m.box_outward('rc_white',xyz(q,DECK_Y+.38),(.28,.75,.27))
        if s==1:
            m.beam('rc_teak',xyz(a,DECK_Y),xyz(a,DECK_Y+3.),.064)
    return m,c,p


def clip_old_deck(bridge):
    d=WORLD/CH
    # The base accidentally treats the clubhouse and its shadow as raised ground.
    # Preserve the existing quay itself (its seaward edge runs from 323.71/25.17 to 455/41.1).
    water_only=Polygon([(305,23.1),(375,31.85),(384,78),(301,79)]).difference(Polygon([(299,4),(382,4),(382,32.34),(299,22.25)]))
    envelope=union_all([Polygon([(304,40),(331,35.2),(343,33.8),(360,35.6),(364,47),(372,55),(371,75),(351,75),(345,64),(302,65)]),bridge.buffer(1.40)]).intersection(water_only)
    p=d/'terrain_contour.bin'; raw=subprocess.check_output(['git','show',f'{SRC}:{p.relative_to(ROOT)}'],cwd=ROOT)
    sig,ver,n,k=struct.unpack_from('<4sIII',raw);assert (sig,ver)==(b'GTCT',1)
    v=np.c_[np.frombuffer(raw,'<f4',3*n,16).reshape(-1,3),np.frombuffer(raw,'<f4',3*n,16+12*n).reshape(-1,3)].astype(float)
    v[:,:3]+=CENT;faces=v[np.frombuffer(raw,'<u4',k,16+24*n).reshape(-1,3)]
    result=clip_triangles(faces,lambda f:envelope if f[:,1].max()>-.08 else None,envelope)
    encode_terrain(p,result,CENT)
    # Strip the narrow old partial bridge mesh outside the actual promenade.
    fp=d/'pedestrian_mesh.bin'; blob=subprocess.check_output(['git','show',f'{SRC}:{fp.relative_to(ROOT)}'],cwd=ROOT)
    fp.write_bytes(blob);source=read_chunks(fp,b'GTAP')[0];source[:,:,:3]+=CENT
    remain=clip_triangles(source,lambda f:envelope,envelope);encode_chunks(fp,[remain],b'GTAP',2,CENT)
    print('clipped water-only envelope',round(envelope.area,2),'terrain',len(faces),len(result),'walk mesh',len(source),len(remain))


def main():
    m,c=shell();u,v,p=walk_bridge();ref={'rcms_sede':(m,c,True),'rcms_pasarela':(u,v,False)}
    local=ROOT/ASSETS;local.mkdir(parents=True,exist_ok=True)
    def save(p,d,i=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=i)+'\n')
    reg=ROOT/'assets/mapa/zonas'/ZONE;reg.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text()); items=[]
    for key,(a,b,building) in ref.items():
        for mesh,f in [(a,key),(b,key+'_col')]:
            for verts in mesh.b.values():
                for i,(x,y,z,nx,ny,nz,tx,tz) in enumerate(verts):
                    w=R@[x,z] if building else np.array([x,z])-ORG; n=R@[nx,nz] if building else (nx,nz)
                    verts[i]=(w[0],y,w[1],n[0],ny,n[1],tx,tz)
            assert all(np.isfinite(rows).all() for rows in mesh.b.values()), f
            glb(local/(f+'.glb'),mesh,{},f);cat['recursos']['modelos'][f]=f'{ASSETS}/{f}.glb'
        items.append(dict(id=key,asset_id=key,pos_xz=ORG.tolist(),snap_to_ground=False,is_building=building,
                          collision_asset_id=key+'_col',collision_layer=4 if building else 2))
    save(cp,cat,1);save(reg/'zona.json',dict(id=ZONE,nombre='Real Club Marítimo de Santander',activa=True,version=1));save(reg/'objetos.json',dict(items=items))
    ip=ROOT/'assets/mapa/indice_zonas.json';j=json.loads(ip.read_text());
    if ZONE not in j['zonas']:j['zonas'].append(ZONE);save(ip,j)
    clip_old_deck(p)


if __name__=='__main__':main()
