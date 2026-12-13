"""Mateo Grijuela, Santander. Complete site-specific hall around the bolo palma kit."""
import argparse
import json
import math
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon

from hernan_cortes import ROOT, WORLD, center, read
from mortera_iglesia import Mesh, MATS, glb
from parque_vaca import native
from pena_penacastillo import ground
from bolo_palma_kit import block, floor, court, tiers, timber_ribs, maps

C='c_21_10'; REF='2319001VP3121G'; ZONE='centro/bolera_mateo'; ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([-3738.,709.]); angle=math.atan2(.06438,.997926);co,si=math.cos(angle),math.sin(angle)
R=np.array([[co,si],[-si,co]])
Y=29.72
MATS.update({k:(s,r,a,tx) for k,s,r,a,tx in [
 ('bg_blue','285887',.93,0,None),('bg_foot','767c75',.91,0,None),('bg_cement','bbb9ab',.94,0,'bg_cement'),
 ('bg_clinker','ffffff',.93,0,'bg_clinker'),('bg_vapour','515b5c',.65,.12,None),('bg_door','263943',.77,.08,None),
 ('bg_panel','7d8887',.69,.16,None),('bg_fascia','4d5758',.65,.20,None),('bg_grid','a3aaaa',.60,.20,None),
 ('bg_glass_deep','405d63',.64,.17,None),('bg_glass_low','506a71',.63,.19,None),('bg_glass_mid','6c8789',.57,.18,None),
 ('bg_glass_sky','8fa6ac',.58,.15,None),('bg_glass_lit','b2bcb7',.56,.17,None),
 ('bg_glass_inside','b4c7c6',.79,0,None),('bg_glass_cloud','c6d2cf',.80,0,None),('bg_light','e9eee4',.84,0,None),
 ('bg_board','303e43',.82,0,None),('bg_score','f2c46b',.83,0,None),('bg_name','ffffff',.89,0,'bg_name') ]})


def images():
    out=maps();rng=np.random.default_rng(5547)
    cement=np.clip(np.array([236,233,218])+rng.normal(0,5.2,(256,256,1)),0,255).astype('uint8'); out['bg_cement']=Image.fromarray(cement).filter(ImageFilter.GaussianBlur(.42))
    tile=Image.new('RGB',(256,256),(124,94,78)); d=ImageDraw.Draw(tile)
    for y in range(0,256,11):
        for x in range(-38*((y//11)%2)//2,256,38):
            v=int(rng.integers(-10,11));d.rectangle((x,y,x+36,y+9),fill=(143+v,79+v,56+v))
    out['bg_clinker']=tile.filter(ImageFilter.GaussianBlur(.45))
    metal=np.full((256,256,3),245,dtype='uint8')
    for j in range(0,256,18):metal[:,j:j+2]=211
    out['bg_zinc']=Image.fromarray(metal).filter(ImageFilter.GaussianBlur(.35))
    badge=Image.new('RGB',(512,112),(49,66,71));d=ImageDraw.Draw(badge)
    d.text((256,41),'BOLERA MUNICIPAL',font=ImageFont.truetype('DejaVuSans-Bold.ttf',26),anchor='mm',fill='#e7ebe4')
    d.text((256,77),'MATEO GRIJUELA',font=ImageFont.truetype('DejaVuSans-Bold.ttf',32),anchor='mm',fill='#e7ebe4')
    out['bg_name']=badge;return out


def wp(x,z):return O+R@[x,z]
def g(x,z):return ground(*wp(x,z))


def build():
    m,c=Mesh(),Mesh()
    def solid(mat,x0,x1,y0,y1,z0,z1):
        block(m,mat,x0,x1,y0,y1,z0,z1);block(c,'physics',x0,x1,y0,y1,z0,z1)
    def panel(q,n,mat):m.face(mat,q,normal=n)
    x0,x1=-24.95,27.65; zn,zs=-12.62,10.77
    # East-west footprint, high grey north retaining face and low blue plinth down the slope.
    solid('bg_blue',x0,x1,22.55,Y-.027,zn,9.55)
    solid('bp_step',x0+.03,x1-.03,Y-.028,Y,zn+.09,10.51)
    solid('bg_cement',x0,x1,28.45,38.75,zn,zn+.28)
    for i,x in enumerate(np.linspace(x0+.25,x1-.25,15)):
        block(m,'bg_fascia',x-.023,x+.023,29.1,38.72,zn-.018,zn+.015)
        for y in [31.83,34.48,37.12]:
            m.disc('bg_vapour',(x+.15,y,zn-.023),.036,(0,0,-1),7)
    # Site-fitted envelope: asymmetric section with raised grey north and a glazed south sweep.
    raw_profile=[(zn,38.69),(-10.80,39.45),(-8.9,40.20),(-6.5,40.97),(-3.65,41.58),(-1.0,41.91),(1.5,42.0),
                 (3.72,41.74),(5.52,40.97),(7.0,39.75),(8.32,38.12),(9.48,36.24),(10.12,34.05),(10.51,31.86),(zs,29.73)]
    subdivisions=np.linspace(0,1,4)[:-1]
    profile=[(a+(b-a)*t,y+(yy-y)*t) for (a,y),(b,yy) in zip(raw_profile,raw_profile[1:]) for t in subdivisions]+[raw_profile[-1]]
    spine=np.linspace(x0-.14,x1+.15,34)
    tint=['bg_glass_deep','bg_glass_low','bg_glass_mid','bg_glass_sky','bg_glass_lit']
    for idx,((z,y),(zz,yy)) in enumerate(zip(profile,profile[1:])):
        band=(z+zz)/2; up=(0,zz-z,y-yy)
        if band<5.52:
            q=[(x0-.14,y,z),(x1+.15,y,z),(x1+.15,yy,zz),(x0-.14,yy,zz)]
            panel(q,up,'bg_panel');panel([(x,h-.095,v) for x,h,v in q],tuple(-w for w in up),'bp_underroof')
            if idx%3==0:m.beam('bg_fascia',(x0-.13,y+.047,z),(x1+.14,y+.047,z),.06,.06)
        else:
            ix=1 if band>=10.8 else 0 if band>9.70 else 2 if band>8.35 else 4 if band>7.25 else 3
            for j,(a,b) in enumerate(zip(spine,spine[1:])):
                q=[(a,y,z),(b,y,z),(b,yy,zz),(a,yy,zz)];k=(j*79+idx*23)%31
                shade=max(0,min(4,ix+(-1 if k<3 else 1 if k>27 else 0)))
                panel(q,up,tint[shade]);panel([(x,h-.10,v-.15) for x,h,v in q],tuple(-w for w in up),'bg_glass_cloud' if (j+idx)%7 in [1,2] else 'bg_glass_inside')
            if idx%2==0:m.beam('bg_grid',(x0-.14,y+.03,z+.03),(x1+.15,y+.03,z+.03),.037,.045)
            if idx%3 in [0,2]:
                for a in spine:m.beam('bg_grid',(a,y+.043,z+.029),(a,yy+.043,zz+.029),.043,.044)
        for x in [x0-.15,x1+.16]:m.beam('bg_fascia',(x,y+.04,z),(x,yy+.04,zz),.135,.19)
    for x in np.linspace(x0+2.25,x1-1.8,10):
        for (z,y),(zz,yy) in zip(raw_profile[:9],raw_profile[1:9]):m.beam('bg_fascia',(x,y+.037,z),(x,yy+.037,zz),.067,.066)
    for x in [-11.9,.85,13.85]:
        z=4.12;y=float(np.interp(z,*np.asarray(raw_profile).T));m.cylinder('bg_light',(x,y-.04,z),.59,.20,22);m.lathe('bg_light',(x,y+.16,z),.59,.21,[(0,1.),(.55,.86),(1,.60)],22)
    # The stepped brick/glass gable, not a generic curtain wall. Both ends follow the actual profile.
    for s,x in [(-1,x0),(1,x1)]:
        outward=(s,0,0);glass_grid=[-12.62,-10.85,-9.09,-7.33,-5.57,-3.81,-2.05,-.29,1.47,3.23,4.99,6.75,8.51,10.27,10.77]
        for i in range(len(glass_grid)-1):
            lo,hi=glass_grid[i:i+2]; top0,top1=np.interp([lo,hi],*np.array(profile).T)
            brick_top=top0 if i<4 else 37.36 if i==4 else 35.15 if i<7 else 34.15 if i<10 else 29.98
            prev=Y
            for h in [31.37,32.05,32.86,34.32,35.81,37.25,38.67,40.13,42.,43.]:
                ya,yb=min(h,top0),min(h,top1);pa,pb=min(prev,top0),min(prev,top1)
                q=[(x,pa,lo),(x,pb,hi),(x,yb,hi),(x,ya,lo)]
                hollow=i==2 and h<=32.05
                isbrick=(i<4 or (ya+yb)/2<=brick_top)
                if max(ya-pa,yb-pb)>.02 and not hollow:
                    panel(q,outward,'bg_clinker' if isbrick else tint[min(4,1+int(max(0,h-33)/2.8))]);panel([(xx-s*.13,y,z) for xx,y,z in q],(-s,0,0),'bg_cement' if isbrick else 'bg_glass_inside')
                    if not isbrick:
                        m.beam('bg_grid',(x+s*.025,pa,lo),(x+s*.025,pb,hi),.061,.062)
                        m.beam('bg_grid',(x+s*.025,pa,lo),(x+s*.025,ya,lo),.055,.052)
                prev=h
                if min(ya,yb)>=max(top0,top1)-.035:break
        for a,b in [(zn,-9.09),(-7.33,10.61)]:block(c,'physics',x-.12,x+.12,Y,38.0,a,b)
        for z in [-11.1,-4.55,1.04]:
            b=Y+.57 if z>-8 else 34.57; t=b+(.55 if z>-8 else 1.22)
            q=[(x+s*.033,b,z-.41),(x+s*.033,b,z+.41),(x+s*.033,t,z+.41),(x+s*.033,t,z-.41)]
            panel(q,outward,'bg_vapour')
            for p,q2 in zip(q,q[1:]+q[:1]):m.beam('bg_grid',p,q2,.066)
        z=-10.81;pts=[(x+s*.045,33.43,z-.64),(x+s*.045,33.43,z+.64),(x+s*.045,33.76,z+.64),(x+s*.045,33.76,z-.64)]
        m.face('bg_name',pts,uv=[(0,1),(1,1),(1,0),(0,0)],normal=outward)
    # Upper public end approaches. The west entrance follows the game terrain into the lobby.
    # This keeps the current GTAP and GTAR meshes immutable.
    for start,end in [(-29.15,x0+.19),(30.83,x1-.19)]:
        qa=(start,g(start,-8.95)+.06,-9.02);qb=(start,g(start,-7.39)+.06,-7.38)
        u,v=(end,Y,-9.02),(end,Y,-7.38); quad=[qa,qb,v,u]
        panel(quad,(0,1,0),'bp_step');c.face('physics',quad,normal=(0,1,0));
        for a,b in [(qa,u),(qb,v)]:
            panel([a,b,(b[0],min(a[1],b[1])-.24,b[2]),(a[0],a[1]-.24,a[2])],(0,0,math.copysign(1,a[2]+8.2)),'bg_blue')
            m.beam('bp_rail',(a[0],a[1]+.83,a[2]),(b[0],b[1]+.83,b[2]),.058)
            for k in range(4):
                q=np.array(a)+(np.array(b)-a)*k/3;m.beam('bp_rail',q,q+[0,.83,0],.047)
    for z in [-9.08,-7.36]:
        for x in (x0,x1):m.beam('bg_grid',(x,Y,z),(x,Y+2.33,z),.101)
    for x in (x0,x1):m.beam('bg_grid',(x,Y+2.33,-9.08),(x,Y+2.33,-7.36),.107)
    # Street-side lower windows and translucent overhanging south curtain.
    for j,x in enumerate(np.arange(x0+2,x1-1,3.45)):
        yy=g(x,9.55); shade='bg_door' if j%3 else 'bg_glass_deep'
        o=.50 if j%3 else .75
        panel([(x-o,yy+.58,9.569),(x+o,yy+.58,9.569),(x+o,min(Y-.21,yy+2.31),9.569),(x-o,min(Y-.21,yy+2.31),9.569)],(0,0,1),shade)
        for xx in [x-o,x+o]:m.beam('bg_grid',(xx,yy+.57,9.585),(xx,min(Y-.22,yy+2.32),9.585),.052)
        if j%3==0:m.beam('bg_grid',(x,yy+.58,9.585),(x,min(Y-.23,yy+2.31),9.585),.049)
        if j%3==1:block(m,'bg_cement',x+.81,x+1.14,yy-.4,Y+.03,9.35,9.97)
    # Local hall interior; stairs continue to the concourse, not through a wall.
    court(m,c,y=Y,x0=-17.,z=-.35,gaps=[(-1,-10.5,1.52),(-1,10.50,1.52),(1,-10.5,1.52),(1,10.50,1.52)])
    for side,z,rows,tread,rise in [(-1,-5.08,8,.73,.28),(1,4.91,6,.73,.27)]:
        tiers(m,c,x0=-18.76,x1=18.76,z=z,y=Y,side=side,rows=rows,tread=tread,rise=rise,aisles=(-10.5,10.5))
        far=z+side*rows*tread; a,b=sorted([far,far+side*1.17]); solid('bp_step',-19.,19.,Y-.019,Y+rows*rise,a,b)
        m.beam('bp_rail',(-19,Y+rows*rise+.86,far+side*1.1),(19,Y+rows*rise+.86,far+side*1.1),.061)
        for x in np.arange(-18.9,19,2.18):m.beam('bp_rail',(x,Y+rows*rise,far+side*1.1),(x,Y+rows*rise+.86,far+side*1.1),.052)
    for s in (-1,1):
        x0e=20.37*s; begin,end=sorted([x0e,x0e+4.27*s]);
        # Short perpendicular benches and the score panel at the head of the cancha.
        for j in range(4):
            a,b=sorted((x0e+j*.72*s,x0e+(j+1)*.72*s));y=Y+.28*(j+1)
            solid('bp_stone',a,b,Y-.02,y,-3.12,3.61)
            for z in np.arange(-2.83,3.40,.61):
                block(m,'bp_chair',a+.15,b-.09,y+.26,y+.34,z-.245,z+.24)
                block(m,'bp_chair_dark',b-.14 if s==1 else a+.10,b-.078 if s==1 else a+.16,y+.33,y+.61,z-.23,z+.23)
    block(m,'bg_board',23.17,23.37,34.68,36.12,-1.95,2.15)
    for i in range(8):block(m,'bg_score',23.135,23.165,35.04,35.56,-1.67+.47*i,-1.37+.47*i)
    timber_ribs(m,[(z-(.30 if z>6 else 0),y-.14) for z,y in raw_profile],x0=x0+.19,x1=x1-.19,bays=11)
    # Collision screen stops where the running surface stops. Thin roof shell is non-walkable.
    block(c,'physics',x0+.03,x1-.03,Y,35.35,10.45,10.55)
    mask=union_all(native(C))
    for label,model in [('visible',m),('collision',c)]:
        bad=[];near=99.
        for mat,data in model.b.items():
            for t in np.array(data).reshape(-1,3,8)[:,:,:3]:
                p=Polygon([wp(x,z) for x,y,z in t]);
                if p.area<=1e-8:continue
                d=p.distance(mask);near=min(near,d)
                if d<.17:bad.append((mat,np.round(t,3).tolist(),round(d,3)))
        print(label,'minimum road/path clearance',round(near,3))
        if bad:raise ValueError(str(bad[:12]))
        for verts in model.b.values():
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(verts):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz]; verts[i]=(X,y,Z,NX,ny,NZ,u,v)
    return m,c


def trim_native():
    parent=WORLD/C; row=next(b for b in read(parent/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
    mask=union_all([Polygon(d['outer_ring_local']) for d in row['parts']]).buffer(.019)
    fp=parent/'buildings_mesh.bin'; inp=fp.read_bytes();out=bytearray(inp[:12]);pos=12;removed=0
    assert struct.unpack_from('<4sII',inp)==(b'GTAB',2,12)
    for i in range(12):
        nv,ni=struct.unpack_from('<II',inp,pos);pos+=8;v=np.frombuffer(inp,'<f4',nv*3,pos).reshape(-1,3)
        verts=inp[pos:pos+nv*24];pos+=nv*24;ids=np.frombuffer(inp,'<i4',ni,pos).reshape(-1,3);pos+=ni*4
        kill=intersects_xy(mask,v[:,0],v[:,2])[ids].all(axis=1);new=ids[~kill];removed+=int(kill.sum())
        out+=struct.pack('<II',nv,new.size)+verts+new.tobytes()
    if pos!=len(inp) or not 30<=removed<=450:raise ValueError(f'Unexpected untrimmed GTAB for {REF}: {removed}')
    fp.write_bytes(out);print('Trimmed native triangles:',removed)


def save(p,d,indent=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=indent)+'\n')


def main():
    a=argparse.ArgumentParser();a.add_argument('--trim-native',action='store_true');opts=a.parse_args();m,c=build()
    path=ROOT/ASSET;path.mkdir(parents=True,exist_ok=True)
    for k,obj,img in [('bolera_mateo',m,images()),('bolera_mateo_col',c,{})]:glb(path/(k+'.glb'),obj,img,k)
    if opts.trim_native:trim_native()
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Bolera Municipal Mateo Grijuela',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id='bolera_mateo_recinto',asset_id='bolera_mateo',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='bolera_mateo_col',collision_layer=4,ref_catastro=REF)]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({i:f'{ASSET}/{i}.glb' for i in ['bolera_mateo','bolera_mateo_col']});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/config/auto_facade_styles.json';s=p.read_text()
    if REF not in s:p.write_text(s.replace('  "exclude_catastro_refs": [','  "exclude_catastro_refs": [\n    "'+REF+'",',1))

if __name__=='__main__':main()
