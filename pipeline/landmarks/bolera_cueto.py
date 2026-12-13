"""The Cueto bolo palma hall, preserving the shared Uco Lastra parcel."""
import argparse
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import Point, Polygon

from bolera_mateo import save
from bolo_palma_kit import block, court, maps, tiers, timber_ribs
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import native

C='c_30_16'; REF='5751019VP3155B'; PART=f'ES.SDGC.BU.{REF}_part2'
ZONE='centro/bolera_cueto'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([357.14,-2397.58]); a,b=np.array([-.2438,-.96985])/np.hypot(.2438,.96985)
R=np.array([[a,-b],[b,a]])
Y=67.18
MATS.update({key:(s,r,a,t) for key,s,r,a,t in [
 ('cu_concrete','d5d0bf',.91,0,None),('cu_wall_in','e4dfce',.91,0,None),('cu_base','b6b1a2',.92,0,None),
 ('cu_blue','456582',.8,0,None),('cu_blue_light','587c98',.8,0,None),('cu_blue_deep','293f58',.82,0,None),
 ('cu_roof','bec7c6',.67,.14,None),('cu_roof_rib','a4aeae',.69,.16,None),('cu_roof_edge','707e81',.72,.14,None),
 ('cu_window','526665',.60,.15,None),('cu_window_light','768b87',.62,.13,None),('cu_window_in','a9baac',.74,0,None),
 ('cu_frame','8f9690',.72,.14,None),('cu_seam','a29d90',.94,0,None),('cu_sign','ffffff',.9,0,'cu_sign'),
 ('cu_ads','ffffff',.93,0,'cu_ads'),('cu_sand','ffffff',.97,0,'cu_sand'),('cu_chair','288cbd',.72,0,None),
 ('cu_chair_dark','1975a2',.75,0,None),('cu_chair_light','3f9ac9',.72,0,None),('cu_door','283b3d',.79,.03,None),
]})


def wp(x,z):return O+R@[x,z]
def g(x,z):return ground(*wp(x,z))


def images():
    r=maps();rng=np.random.default_rng(8419)
    a=np.clip(np.array([141,121,88])+rng.normal(0,4.8,(256,256,1)),0,255).astype('uint8')
    r['cu_sand']=Image.fromarray(a)
    s=Image.new('RGB',(768,256),'#eeeae0');d=ImageDraw.Draw(s)
    d.text((384,55),'BOLERA MUNICIPAL',font=ImageFont.truetype('DejaVuSans-Bold.ttf',58),anchor='mm',fill='#293637')
    d.text((384,128),'Marcelino Ortiz Tercilla',font=ImageFont.truetype('DejaVuSans.ttf',51),anchor='mm',fill='#344448')
    d.text((384,202),'DEPORTES  ·  AYUNTAMIENTO DE SANTANDER',font=ImageFont.truetype('DejaVuSans-Bold.ttf',25),anchor='mm',fill='#426582')
    r['cu_sign']=s
    s=Image.new('RGB',(1024,192),'#f2efe4');d=ImageDraw.Draw(s)
    for i,(word,sub,col) in enumerate([('CUETO','BOLO PALMA','#24610d'),('SANTANDER','DEPORTE MUNICIPAL','#ae3437'),('BANSANDER','PEÑA BOLÍSTICA','#2c577c'),('CANTABRIA','BOLO PALMA','#af4140')]):
        x=128+i*256;d.rectangle((x-119,16,x+119,164),outline=col,width=4)
        d.text((x,74),word,font=ImageFont.truetype('DejaVuSans-Bold.ttf',28),anchor='mm',fill=col)
        d.text((x,121),sub,font=ImageFont.truetype('DejaVuSans.ttf',17),anchor='mm',fill=col)
    r['cu_ads']=s
    return r


def build():
    m,c=Mesh(),Mesh(); x0,x1=-26.52,21.18; z0,z1=-1.54,14.75; lower=63.78
    # The main volume follows the street, with shorter rear annex stopped at the Uco Lastra seam.
    roof=[(z0-.07,75.08),(6.62,75.55),(z1+.09,75.09)]
    def solid(mat,a,b,lo,hi,u,v):
        block(m,mat,a,b,lo,hi,u,v);block(c,'physics',a,b,lo,hi,u,v)
    def face(mat,pts,n):m.face(mat,pts,normal=n)
    def sheet(mat,pts,n):
        face(mat,pts,n)
        c.face('physics',pts,normal=n)
    def side(mat,xlo,xhi,lo,hi,z,n=1):
        face(mat,[(xlo,lo,z),(xhi,lo,z),(xhi,hi,z),(xlo,hi,z)],(0,0,n))
    def label(mat,xlo,xhi,lo,hi,z,n=1):
        pts=[(xlo,lo,z),(xhi,lo,z),(xhi,hi,z),(xlo,hi,z)] if n==1 else [(xhi,lo,z),(xlo,lo,z),(xlo,hi,z),(xhi,hi,z)]
        m.face(mat,pts,[(0,1),(1,1),(1,0),(0,0)],(0,0,n))
    # The at-grade street door leads into a short indoor aisle and ramp to the level court.
    dx=2.70; dl,dr=dx-1.23,dx+1.23; entry=g(dx,z1+.14)+.025
    print('Street threshold',round(entry,3),'court',Y)
    for a,b in [(x0,dl),(dr,x1)]:solid('cu_base',a,b,lower,Y-.03,z1-.27,z1)
    solid('cu_base',dl,dr,lower,entry-.025,z1-.27,z1)
    for a,b in [(x0,dx-1.37),(dx+1.37,x1)]:solid('bp_step',a,b,Y-.17,Y,z0+.05,z1-.21)
    solid('bp_step',dx-1.37,dx+1.37,Y-.17,Y,z0+.05,9.31)
    for n in (-1,1):
        exc=dx+n*1.30; solid('cu_wall_in',exc-.067,exc+.067,entry-.24,Y+.12,9.40,z1-.28)
    zs=[z1+.45,z1-.14,13.68,9.34]; vs=[g(dx,zs[0])+.026,entry,entry,Y]
    for z,zz,lo,hi in zip(zs,zs[1:],vs,vs[1:]):
        sheet('bp_step',[(dx-1.23,lo,z),(dx+1.23,lo,z),(dx+1.23,hi,zz),(dx-1.23,hi,zz)],(0,1,(hi-lo)/(z-zz)))
    for n in (-1,1):
        x=dx+n*1.17;m.beam('cu_frame',(x,entry+.88,13.67),(x,Y+.88,9.36),.052)
        for t in [0,.33,.66,1]:m.beam('cu_frame',(x,entry+(Y-entry)*t,13.67-4.31*t),(x,entry+.88+(Y-entry)*t,13.67-4.31*t),.044)
    # Street panels, blue belt, recessed door, and clerestory under the metal roof.
    bounds=[x0,-20.55,-14.54,-8.52,-2.48,dl,dx,dr,7.55,13.57,19.59,x1]
    strips=[(Y,68.22,'cu_concrete'),(68.22,69.85,'cu_blue'),(69.85,71.22,'cu_window'),(71.22,73.11,'cu_concrete'),(73.11,74.81,'cu_window_light'),(74.81,75.10,'cu_roof_edge')]
    for i,(aa,bb) in enumerate(zip(bounds,bounds[1:])):
        mid=(aa+bb)/2;door=dl<mid<dr
        if door and entry+2.32<Y:solid('cu_concrete',aa,bb,entry+2.32,Y,z1-.22,z1)
        for h,k,mat in strips:
            hlo=max(h,entry+2.32) if door else h
            if k-hlo<.025:continue
            side(('cu_blue_light' if i%4==1 and mat=='cu_blue' else mat) if not door or mat!='cu_blue' else 'cu_blue_deep',aa,bb,hlo,k,z1+.004)
            side('cu_window_in' if 'window' in mat else 'cu_wall_in',aa,bb,hlo,k,z1-.235,-1)
            if 'window' in mat:
                for x in np.linspace(aa,bb,4):block(m,'cu_frame',x-.032,x+.032,hlo,k,z1-.258,z1+.026)
        wall_bottom=max(Y,entry+2.32) if door else Y
        block(c,'physics',aa,bb,wall_bottom,75.08,z1-.21,z1)
    for x in bounds[1:-1]:
        if dl+.02<x<dr-.02:continue
        block(m,'cu_concrete',x-.092,x+.092,Y-.015,75.12,z1-.055,z1+.075)
    for h in [68.22,69.85,71.22,73.11,74.81]:block(m,'cu_frame',x0,x1,h-.025,h+.023,z1-.06,z1+.033)
    for h in [65.50,66.38]:
        for aa,bb in [(x0,dl),(dr,x1)]:block(m,'cu_seam',aa,bb,h-.011,h+.011,z1+.008,z1+.018)
    for x in [x0,dl,dr,x1]:block(m,'cu_frame',x-.063,x+.063,max(g(x,z1)-.05,lower),Y+.72,z1-.045,z1+.035)
    for x in [dl,dr]:block(m,'cu_frame',x-.065,x+.065,entry,entry+2.44,z1-.26,z1+.036)
    label('cu_sign',dx-1.63,dx+1.63,entry+2.31,entry+3.39,z1+.090)
    # Two gable walls, corrugated shallow-pitched roof, and rear wing.
    for sign,x in [(-1,x0),(1,x1)]:
        solid('cu_concrete',x-.10,x+.10,lower,72.96,z0,z1)
        for a,b in zip(np.linspace(z0,z1,10),np.linspace(z0,z1,10)[1:]):
            for h,k,t in [(72.96,74.37,'cu_window'),(74.37,75.19,'cu_concrete')]:
                ya,yb=np.interp([a,b],*np.asarray(roof).T);p=x+sign*.095
                face(t,[(p,h,a),(p,h,b),(p,min(ya,k),b),(p,min(ya,k),a)],(sign,0,0));p=x-sign*.105
                face('cu_window_in' if t=='cu_window' else 'cu_wall_in',[(p,h,a),(p,h,b),(p,min(ya,k),b),(p,min(ya,k),a)],(-sign,0,0))
            block(m,'cu_frame',x-.12,x+.12,72.94,74.37,a-.031,a+.031)
    for (z,y),(zz,yy) in zip(roof,roof[1:]):
        pts=[(x0-.09,y,z),(x1+.10,y,z),(x1+.10,yy,zz),(x0-.09,yy,zz)]
        face('cu_roof',pts,(0,1,(y-yy)/(zz-z)))
        face('cu_roof',[(x,h-.12,v) for x,h,v in pts],(0,-1,(yy-y)/(zz-z)))
        for x in np.arange(x0+.015,x1,.54):
            m.beam('cu_roof_rib',(x,y+.029,z),(x,yy+.029,zz),.035,.022)
            m.beam('cu_roof_rib',(x,y-.160,z),(x,yy-.160,zz),.025,.021)
        for x in [x0-.08,x1+.09]:m.beam('cu_roof_edge',(x,y-.05,z),(x,yy-.05,zz),.15,.22)
    for x in [-17.7,13.3]:
        for (z,y),(zz,yy) in zip(roof,roof[1:]):m.beam('cu_roof_edge',(x,y+.05,z),(x,yy+.05,zz),.074,.062)
    for y,z in [(roof[0][1],roof[0][0]),(roof[-1][1],roof[-1][0])]:m.beam('cu_roof_edge',(x0-.10,y-.055,z),(x1+.11,y-.055,z),.148,.21)
    # Back of the main hall is open at the grandstand, over the wing's covered balcony.
    solid('cu_concrete',x0,-19.12,lower,75.06,z0,z0+.18)
    solid('cu_concrete',18.06,x1,lower,75.06,z0,z0+.18)
    solid('cu_concrete',-19.12,18.06,72.89,75.06,z0,z0+.18)
    xa,xb=-19.12,18.06; zback=-4.94; slab=Y+1.31
    solid('cu_concrete',xa,xb,lower,Y-.04,zback,z0+.06)
    solid('cu_concrete',xa,xb,Y-.04,slab,zback,zback+.17)
    solid('cu_concrete',xa,xb,slab,73.10,zback,zback+.17)
    solid('cu_roof_edge',xa-.08,xb+.08,72.92,73.10,zback-.09,z0+.045)
    for x in [xa,xb]:solid('cu_concrete',x-.09,x+.09,slab,73.07,zback,z0+.02)
    for x in np.linspace(xa,xb,15):block(m,'cu_frame',x-.044,x+.044,70.36,72.57,zback-.03,zback+.019)
    side('cu_window',xa,xb,70.36,72.57,zback-.019,-1)
    side('cu_window_in',xa,xb,70.36,72.57,zback+.19,1)
    # Court, West stand and glazed balcony, plus a perpendicular north stand.
    xc,zc=-20.8,5.28
    court(m,c,y=Y,x0=xc,z=zc,gaps=[(-1,-10.22,1.49),(-1,9.0,1.49),(1,dx,2.45)])
    m.b['cu_sand']=m.b.pop('bp_sand')
    def stand(sm,sc,**kwargs):
        tiers(sm,sc,**kwargs)
        for a,b in [('bp_chair','cu_chair'),('bp_chair_dark','cu_chair_dark'),('bp_chair_lt','cu_chair_light')]:
            if a in sm.b:sm.b[b].extend(sm.b.pop(a))
    sf=-.02; rows=5; tread=.686;rise=.292; zz=sf-rows*tread; balcony=Y+rows*rise
    stand(m,c,x0=-17.42,x1=13.5,z=sf,y=Y,side=-1,rows=rows,tread=tread,rise=rise,aisles=(-10.22,9.0))
    solid('bp_step',-17.42,13.50,slab-.02,balcony,zback+.21,zz)
    for h in [70.21,72.41]:m.beam('cu_frame',(-17.38,h,zback+.23),(13.5,h,zback+.23),.045)
    for x in np.arange(-17.38,13.51,2.1):m.beam('cu_frame',(x,balcony,zback+.35),(x,balcony+.92,zback+.35),.052)
    m.beam('cu_blue_deep',(-17.38,balcony+.92,zback+.35),(13.50,balcony+.92,zback+.35),.059)
    for aa,bb in [(-16.8,-11.35),(-9.21,-3.2),(-2.6,3.1),(3.55,7.9),(10.27,13.24)]:label('cu_ads',aa,bb,Y+.02,Y+.51,1.264)
    mm,cc=Mesh(),Mesh()
    stand(mm,cc,x0=1.30,x1=10.68,z=-14.66,y=Y,side=-1,rows=8,tread=.701,rise=.292,aisles=(2.25,9.72))
    for base,part in [(m,mm),(c,cc)]:
        for k,verts in part.b.items():base.b[k].extend((-z,y,x,-nz,ny,nx,u,v) for x,y,z,nx,ny,nz,u,v in verts)
    solid('bp_step',20.27,x1-.13,Y-.04,Y+8*.292,1.30,10.68)
    for x,z,w in [(16.9,10.96,.72),(-17.91,.24,1.41)]:
        block(m,'cu_blue',x-.66,x+.66,Y-.03,71.88,z-w,z+w)
        block(c,'physics',x-.66,x+.66,Y-.03,71.88,z-w,z+w)
    block(m,'cu_door',x1-.18,x1-.13,72.32,73.80,4.08,8.19)
    for i in range(6):block(m,'bp_light',x1-.194,x1-.182,72.77,73.32,4.40+i*.58,4.64+i*.58)
    timber_ribs(m,[(z+(.19 if i==0 else -.19 if i==2 else 0),y-.11) for i,(z,y) in enumerate(roof)],x0=x0+.36,x1=x1-.36,bays=6,rib_width=.30,rib_depth=.57,purlins=9)
    # Building-only triangles may not sit on any native road, marking, or walkway.
    mask=union_all(native(C));clearance={}
    for name,model in [('visible',m),('collision',c)]:
        near=99.
        for mat,data in model.b.items():
            for t in np.array(data).reshape(-1,3,8)[:,:,:3]:
                p=Polygon([wp(x,z) for x,y,z in t]);d=p.distance(mask);near=min(near,d)
                if d<.12:raise ValueError((name,mat,round(d,4),t.tolist()))
        clearance[name]=near
        for verts in model.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(verts):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz];verts[i]=(X,y,Z,NX,ny,NZ,u,v)
    print('Native mesh clearance:',{n:round(d,3) for n,d in clearance.items()})
    return m,c


def trim_native():
    """Exact part walls; clip intersecting roof/base triangles only inside its footprint."""
    d=WORLD/C; row=next(b for b in read(d/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
    part=next(p for p in row['parts'] if p['part_id']==PART);cut=Polygon(part['outer_ring_local']);m=cut.buffer(.022)
    neighbor=union_all([Polygon(p['outer_ring_local']) for p in row['parts'] if p['part_id']!=PART]);top=part['base_elevation_m']+part['height_m']
    fp=d/'buildings_mesh.bin';src=fp.read_bytes();assert struct.unpack_from('<4sII',src)==(b'GTAB',2,12)
    out=bytearray(src[:12]);pos=12; killed=clipped=0
    for k in range(12):
        n,i=struct.unpack_from('<II',src,pos);pos+=8
        points=np.frombuffer(src,'<f4',n*3,pos).reshape(-1,3);pos+=12*n
        normals=np.frombuffer(src,'<f4',n*3,pos).reshape(-1,3);pos+=12*n
        idx=np.frombuffer(src,'<i4',i,pos).reshape(-1,3);pos+=4*i
        buffer=[];ps=[];ns=[]
        if k in (5,9,10):
            for ids,t in zip(idx,points[idx]):
                uv=t[:,[0,2]];yc=t[:,1];mid=uv.mean(axis=0)
                if np.any(uv.max(axis=0)<np.array(m.bounds[:2])) or np.any(uv.min(axis=0)>np.array(m.bounds[2:])):
                    buffer.append(ids);continue
                p=Polygon(uv)
                if p.area<.0005:
                    # Main walls and wall base have matching vertices; leave the shared taller wall.
                    on_edge=m.covers(Point(mid)) and intersects_xy(m,uv[:,0],uv[:,1]).all()
                    part_wall=abs(yc.max()-top)<.012
                    part_foot=k==9 and abs(yc.max()-67.934)<.012 and neighbor.distance(Point(mid))>.018
                    if on_edge and (part_wall or part_foot):killed+=1;continue
                    buffer.append(ids);continue
                inter=p.intersection(cut).area
                if inter<.005 or not (k==10 or (k==9 and yc.max()<69.0)):
                    buffer.append(ids);continue
                remain=p.difference(cut)
                if remain.area<.003:killed+=1;continue
                u,v=uv[1]-uv[0],uv[2]-uv[0];det=np.linalg.det(np.stack((u,v)).T)
                if abs(det)<1e-7:buffer.append(ids);continue
                inv=np.linalg.inv(np.stack((u,v)).T)
                tn=normals[ids];clipped+=1
                for tri in constrained_delaunay_triangles(remain).geoms:
                    xyz=np.asarray(tri.exterior.coords)[:3]
                    if np.sign(np.linalg.det(xyz[1:]-xyz[0]))!=np.sign(det):xyz=xyz[[0,2,1]]
                    base=n+len(ps);buffer.append(np.arange(base,base+3))
                    for q in xyz:
                        a,b=inv@(q-uv[0]);w=np.array([1-a-b,a,b]);ps.append((q[0],w@yc,q[1]));norm=w@tn;ns.append(norm/max(1.e-7,np.linalg.norm(norm)))
        else:buffer=idx
        ix=np.asarray(buffer,dtype='<i4');out+=struct.pack('<II',n+len(ps),ix.size)+points.tobytes()+np.asarray(ps,dtype='<f4').tobytes()+normals.tobytes()+np.asarray(ns,dtype='<f4').tobytes()+ix.tobytes()
    assert pos==len(src) and killed==46 and 0<=clipped<=30,(killed,clipped)
    fp.write_bytes(out);print('Part2 GTAB:',killed,'triangles removed,',clipped,'boundary triangles clipped')


def main():
    p=argparse.ArgumentParser();p.add_argument('--trim-native',action='store_true');opt=p.parse_args();m,c=build()
    folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True)
    for k,obj,img in [('bolera_cueto',m,images()),('bolera_cueto_col',c,{})]:glb(folder/(k+'.glb'),obj,img,k)
    if opt.trim_native:trim_native()
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    save(site/'zona.json',dict(id=ZONE,nombre='Bolera Municipal Marcelino Ortiz Tercilla',activa=True,version=1))
    save(site/'objetos.json',dict(items=[dict(id='bolera_cueto_recinto',asset_id='bolera_cueto',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='bolera_cueto_col',collision_layer=4,ref_catastro=REF)]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in ['bolera_cueto','bolera_cueto_col']});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text()
    if PART not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {','const CUSTOM_LANDMARK_PART_IDS := {\n\t"'+PART+'": true,',1))


if __name__=='__main__':main()
