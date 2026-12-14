"""Exterior of Santander bus station, cadastral parcel 4624501VP3142D.

References: IGN PNOA for the roof, Wikimedia exterior photos for the glazed
wings and arches. Keeps native plaza levels, circulation and underground areas.
"""
import json, math, struct
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import Polygon, Point, box, constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry.polygon import orient
from torre_estaciones import AX, ROT, DATA, CH, ROOT, raw_group, reference, Mesh, MATS, glb, save, textures

BASE='26f65993a875140febc14184ded8b8b2d2c68b9b'
ASSET='estacion_autobuses_santander'; ZONE='centro/'+ASSET
B=next(b for b in DATA['buildings'] if b['ref_catastro']=='4624501VP3142D')
RAW=union_all([Polygon(q['outer_ring_local']).buffer(0) for q in B['parts']])
ORIGIN=np.array(RAW.centroid.coords[0]); P=orient(Polygon((np.asarray(RAW.exterior.coords)-ORIGIN)@ROT.T).simplify(.09,preserve_topology=True),1)
MATS.update({'bs_'+k:(v,.87,0,t) for k,v,t in [
 ('concrete','cdc7b9','te_stone'),('stone','aaa89e','te_stone'),('glass','527981',None),('dark','425458',None),
 ('metal','b0b0a4',None),('roof','b29b76',None),('roof_rib','8f7e63',None),('sign','ffffff','bs_sign'),('physics','ffffff',None)]})


def materials():
    im=Image.new('RGB',(1400,110),'#c0bbad');d=ImageDraw.Draw(im)
    d.text((700,55),'ESTACIÓN DE AUTOBUSES',font=ImageFont.truetype('DejaVuSans-Bold.ttf',69),fill='#514e48',anchor='mm')
    return textures()|{'bs_sign':im}


def model():
    m,c=Mesh(),Mesh()
    def face(obj,k,pts,n):obj.face('bs_'+k,pts,normal=n)
    for a,b in zip(P.exterior.coords,list(P.exterior.coords)[1:]):
        a,b=np.array(a),np.array(b);L=np.linalg.norm(b-a);u=(b-a)/L;n=np.array([u[1],-u[0]]);front=n[0]<-.95; central=front and L>20 and abs((a[1]+b[1])/2)<1
        def at(s,y,t=0):
            x,z=a+s*u+t*n;return float(x),float(y),float(z)
        def panel(obj,k,area,t=0,uv=None):
            for tri in constrained_delaunay_triangles(area).geoms:
                points=list(tri.exterior.coords)[:3]
                obj.face('bs_'+k,[at(s,y,t) for s,y in points],[uv(s,y) if uv else (s/3.6,-y/3.6) for s,y in points],(n[0],0,n[1]))
        holes=[]
        def glazed(s,y,w,h,divs,recess=.09):
            r=box(s-w/2,y,s+w/2,y+h);holes.append(r);panel(m,'glass',r,-recess)
            for xx in np.linspace(s-w/2,s+w/2,divs+2):m.beam('bs_metal',at(xx,y,-recess+.015),at(xx,y+h,-recess+.015),.053)
            for yy in (y,y+h*.38,y+h*.66,y+h):m.beam('bs_metal',at(s-w/2,yy,-recess+.018),at(s+w/2,yy,-recess+.018),.043)
        if central:
            width=(L-.60)/6
            for j in range(6):
                s=.30+width*(j+.5);r=width*.44
                shape=Polygon([(s-r,4.58),(s+r,4.58)]+[(s+r*math.cos(t),7.04+r*.76*math.sin(t)) for t in np.linspace(0,math.pi,17)])
                holes.append(shape);panel(m,'dark',shape,-.77)
                arc=[(s+r*math.cos(t),7.04+r*.76*math.sin(t)) for t in np.linspace(0,math.pi,17)]
                for (s0,y0),(s1,y1) in zip(arc,arc[1:]):
                    m.face('bs_concrete',[at(s0,y0),at(s1,y1),at(s1,y1,-.77),at(s0,y0,-.77)])
                    m.face('bs_concrete',[at(s1,y1),at(s0,y0),at(s0,y0,-.77),at(s1,y1,-.77)])
                for x in (s-r,s,s+r):m.beam('bs_metal',at(x,4.63,-.73),at(x,7.53,-.73),.062)
                m.beam('bs_metal',at(s-r,6.7,-.73),at(s+r,6.7,-.73),.057)
                glazed(s,9.10,width*.80,3.58,3,.16)
                if j>0:m.beam('bs_concrete',at(s-width/2,8.93,.14),at(s-width/2,14.10,.14),.20,.30)
            for s in (1.13,L-1.13):
                cartouche=box(s-.72,12.99,s+.72,14.28).union(Point(s,14.28).buffer(.72,quad_segs=8));panel(m,'concrete',cartouche,.11)
                panel(m,'stone',Point(s,13.87).buffer(.46,quad_segs=7),.145)
            left,right=2.05,L-2.05
            panel(m,'sign',box(left,13.45,right,14.13),.085,lambda s,y:(1-(s-left)/(right-left),1-(y-13.45)/.68))
        elif L>3.1:
            glazed(L/2,9.18,L-.32,3.34,max(2,round(L/2.0)))
            if L>6:glazed(L/2,6.03,L*.62,1.37,max(2,round(L/2.8)))
        wall=box(0,1.7,L,14.35)
        panel(m,'concrete',wall.difference(union_all(holes)));panel(c,'physics',wall)
        panel(m,'stone',box(0,1.7,L,5.91).difference(union_all(holes)),.026)
        for y in (5.95,8.87,12.91,14.20):panel(m,'concrete',box(0,y,L,y+.16),.05)
    corners=[(-9.78,14.35,-20.12),(10.71,14.35,-20.12),(10.71,14.35,20.12),(-9.78,14.35,20.12)]
    lo=(.47,16.97,-11.24);hi=(.47,16.97,11.24)
    for pts in ([corners[0],corners[1],lo],[corners[1],corners[2],hi,lo],[corners[2],corners[3],hi],[corners[3],corners[0],lo,hi]):
        n=np.cross(np.subtract(pts[1],pts[0]),np.subtract(pts[2],pts[0]));n*=1 if n[1]>0 else -1
        face(m,'roof',pts,n);face(c,'physics',pts,n)
    for z in np.linspace(-11.1,11.1,27):
        for x in (-9.78,10.71):m.beam('bs_roof_rib',(x,14.38,float(z)),(.47,17.0,float(z)),.025)
    m.beam('bs_roof_rib',lo,hi,.11)
    for z in (-9.8,9.8):m.box_outward('bs_roof',(.47,17.47,z),(3.6,1.26,2.36))
    m.box_outward('bs_glass',(.47,16.85,0),(4.26,.30,9.3))
    m.polygon('bs_roof',P,14.34);c.polygon('bs_physics',P,14.34)
    return m,c


def native():
    dest=CH/'buildings_mesh.bin';raw=reference(dest,BASE);off=12;out=bytearray(raw[:12]); checked=0
    ranges={8:[(24,132)],9:[(36938,37046)],11:[(7645,7687)]}
    for j in range(struct.unpack_from('<I',raw,8)[0]):
        arrays,ix,stop=raw_group(raw,off,(3,3))
        if j not in ranges:out+=raw[off:stop]
        else:
            keep=np.ones(len(ix),dtype=bool)
            for l,r in ranges[j]:
                x,y,z=arrays[0][ix[l:r]].transpose(2,0,1)
                assert intersects_xy(RAW.buffer(.022),x,z).all() and y.max()<20.37
                keep[l:r]=False;checked+=r-l
            out+=struct.pack('<II',len(arrays[0]),ix[keep].size)+b''.join(a.tobytes() for a in arrays)+ix[keep].tobytes()
        off=stop
    assert checked==258 and off==len(raw) and dest.read_bytes() in (raw,out)
    return dest,out


def install():
    dest,changed=native();m,c=model(); p=ROOT/'assets/biblioteca/local'/ZONE/'modelos';p.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
    for name,mesh,tx in [(ASSET,m,materials()),(ASSET+'_col',c,{})]:
        f=p/(name+'.glb');glb(f,mesh,tx,name);cat['recursos']['modelos'][name]=str(f.relative_to(ROOT))
    save(cp,cat,1);ip=ROOT/'assets/mapa/indice_zonas.json';idx=json.loads(ip.read_text())
    if ZONE not in idx['zonas']:idx['zonas'].append(ZONE);save(ip,idx)
    z=ROOT/'assets/mapa/zonas'/ZONE;z.mkdir(parents=True,exist_ok=True)
    save(z/'zona.json',dict(id=ZONE,nombre='Estación de Autobuses de Santander',activa=True,version=1))
    save(z/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=(ORIGIN+DATA['chunk_center_world_xz']).tolist(),rot_deg=-math.degrees(math.atan2(AX[1],AX[0])),snap_to_ground=False,is_building=True,collision_asset_id=ASSET+'_col',collision_layer=4)]))
    tmp=dest.with_suffix('.new');tmp.write_bytes(changed);tmp.replace(dest)


if __name__=='__main__':install()
