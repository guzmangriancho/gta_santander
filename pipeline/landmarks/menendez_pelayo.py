"""Historic library (3), house museum (2, 4) and private garden fixtures, Santander."""
import argparse
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import intersects_xy, union_all
from shapely.geometry import Polygon
from shapely.geometry.polygon import orient

from mas import CHUNK, ROOT, Elevation, loft, parcel, roof_skin, verify_clearance
from hernan_cortes import ground
from mortera_iglesia import Mesh, MATS, glb

ZONE = 'centro/menendez_pelayo'
DIR = f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN = np.array((-930., -79.))
TARGET = {2, 3, 4}
MATS.update({'mp_piedra': ('ffffff', .92, 0, 'mp_piedra'), 'mp_brick': ('ffffff', .95, 0, 'mp_ladrillo'),
             'mp_cream': ('e8e0c8', .91, 0, None), 'mp_gold': ('c6ae7e', .92, 0, None),
             'mp_trim': ('e9dfca', .91, 0, None), 'mp_shadow': ('b4a68e',.95,0,None),
             'mp_wood': ('524033',.85,0,None), 'mp_glass': ('343837',.32,.11,None),
             'mp_lead': ('6c7072', .9, .12, None), 'mp_roof': ('ffffff',.94,0,'mp_teja'),
             'mp_iron': ('272a26',.72,.18,None), 'mp_green': ('536437',.96,0,None),
             'mp_leaf': ('727d40',.96,0,None), 'mp_marble': ('f7f2e7',.7,0,None),
             'mp_name': ('ffffff', .84, 0, 'mp_name'), 'mp_house': ('ffffff', .84, 0, 'mp_house')})


def textures():
    rng = random.Random(4427024)
    def bond(base,bg,w,h,noise):
        im=Image.new('RGB',(256,256),bg); d=ImageDraw.Draw(im)
        for y in range(0,256,h):
            for xx in range(-w,256,w):
                x=xx+(y//h%2)*w//2; k=rng.randint(-noise,noise)
                d.rectangle((x+1,y+1,x+w-1,y+h-1),fill=tuple(a+k for a in base))
                d.line((x+1,y+1,x+w-1,y+1),fill=tuple(a+k+7 for a in base))
                for _ in range(w*h//14):
                    n=rng.randint(-8,8); d.point((x+rng.randrange(2,w),y+rng.randrange(2,h)),fill=tuple(a+k+n for a in base))
        return im
    def plaque(text,small):
        im=Image.new('RGB',(384,96),'#594e40'); d=ImageDraw.Draw(im)
        d.rounded_rectangle((3,3,380,92),radius=8,outline='#c4ab7c',width=3)
        d.text((192,34),text,font=ImageFont.truetype('DejaVuSerif-Bold.ttf',28),fill='#f0e0b7',anchor='mm')
        d.text((192,66),small,font=ImageFont.truetype('DejaVuSerif.ttf',17),fill='#e9d6ac',anchor='mm')
        return im
    return {'mp_piedra':bond((164,151,130),'#908372',64,32,11), 'mp_ladrillo':bond((140,100,77),'#706053',32,12,12),
            'mp_teja':bond((153,95,66),'#654838',16,20,14),
            'mp_name':plaque('BIBLIOTECA','MENÉNDEZ PELAYO'), 'mp_house':plaque('CASA-MUSEO','MENÉNDEZ PELAYO')}


def parts():
    raw,p = parcel(); cc=np.array(raw['chunk_center_world_xz'])
    return {int(q['part_id'][-1]):Polygon(np.array(q['outer_ring_local'])+cc) for q in p['parts']}


def directed(mesh,a,b):
    a,b=np.array(a),np.array(b)
    return Elevation(mesh,(a+b)/2,b-a),float(np.linalg.norm(b-a))


def rim(poly):
    ring=list(orient(poly,sign=-1).exterior.coords)
    return zip(ring,ring[1:])


def mould(f,w,y,d=.13):
    for dz,h,depth in ((0,.23,.22),(.08,.13,.32),(.02,.10,.22)):
        f.box('mp_trim',0,y,d+dz,w+.08,h,depth)
        y+=h


def framed(f,u,y,w,h,d=.11):
    f.box('mp_gold',u,y,d-.045,w+.29,h+.34,.17)
    f.box('mp_wood',u,y,d+.041,w+.045,h+.045,.062)
    f.panel('mp_glass',u,y,d+.076,w-.12,h-.12)
    f.box('mp_trim',u,y-h/2-.15,d+.08,w+.44,.14,.27)
    f.box('mp_wood',u,y,d+.10,.046,h,.045)
    for fr in (-.25,0,.25): f.box('mp_wood',u,y+fr*h,d+.10,w,.041,.032)


def bay(f,u,y,h,w):
    f.box('mp_shadow',u,y+h*.5,.045,w+.41,h+.17,.17)
    f.box('mp_glass',u,y+h*.5,.144,w,h,.08)
    f.arch(u,y+h,w*.5,.77,.26,mat='mp_trim',fill='mp_glass',width=.20,depth=.07)
    for k in range(9): f.box('mp_iron',u+w*(k-4)/10,y+h*.5,.235,.037,h,.035)
    for t in (.22,.49,.76): f.box('mp_iron',u,y+t*h,.238,w,.046,.035)
    for k in (-.4,-.27,-.13,0,.13,.27,.4):
        f.beam('mp_iron',u,y+h,.237,u+k*w,y+h+.66*math.sqrt(1-4*k*k),.237,.034)


def box_steps(col, f, u_start, u_end, depth1, depth2, base, rise, n):
    s=abs(u_end-u_start)/n
    for k in range(n):
        x=u_start+(u_end-u_start)*(k+.5)/n; y=base+rise*(k+1)/n
        top=(depth1+depth2)/2; depth=abs(depth2-depth1)
        f.box('mp_piedra',x,(y+base-.15)/2,top,s+.014,y-base+.15,depth)
        e=Elevation(col,f.center,f.along)
        e.box('physics',x,(base+y)/2,top,s,y-base,depth)
        f.box('mp_trim',x,y+.028,top,s+.052,.056,depth+.045)


def library(m,c,p):
    y0=7.2; ledge=20.53
    loft(m,p,y0,ledge,'mp_piedra'); loft(c,p,y0,ledge,'physics')
    e=np.array((.9792,-.203)); n=np.array((-.203,-.9792)); ctr=np.array((p.centroid.x,p.centroid.y))
    # Three low zinc ridges run parallel to the front, not one stock tile roof.
    for loc in (-5.27,0,5.28):
        q=ctr+n*loc; f=Elevation(m,q,e); fc=Elevation(c,q,e)
        for signed in (-1,1):
            for obj,mt in ((f,'mp_lead'),(fc,'physics')):
                pts=[obj.xyz(u,y,d) for u,y,d in [(-9.35,20.49,signed*2.82),(9.35,20.49,signed*2.82),(9.35,21.25,0),(-9.35,21.25,0)]]
                obj.mesh.face(mt,pts,normal=(0,1,0))
        for u in np.linspace(-9.2,9.2,30):
            for s in (-1,1): f.beam('mp_lead',u,21.26,0,u,20.53,s*2.81,.033)
    m.polygon('mp_lead',p,20.46); c.polygon('physics',p,20.46)
    front=None
    for a,b in rim(p):
        f,w=directed(m,a,b)
        if f.normal[1]>.8: front=f
        f.box('mp_shadow',0,14.2,.005,w,.28,.16); mould(f,w,19.96)
        f.balusters(20.42,-w/2+.42,w/2-.42,.058,'mp_trim',spacing=.38)
        for u in (-w*.48,w*.48): f.finial(u,20.67,.045,.31,1.31,'mp_trim',True)
        if abs(f.normal[1])>.8:
            for j in range(5):
                u=(j-2)*3.48
                bay(f,u,15.46,2.91,2.30)
                if j<4:
                    f.column(u+1.74,15.08,.12,4.65,.24,'mp_trim')
                    f.box('mp_shadow',u+1.74,19.56,.135,.64,.25,.47)
            f.box('mp_trim',0,15.30,.095,w-.75,.23,.23)
            for u in (-6.1,-3.98,-2.25,2.25,3.98,6.1): f.finial(u,21.02,.055,.15,.39,'mp_trim')
        else:
            for j in range(4): framed(f,(j-1.5)*3.44,16.42,1.38,2.64)
            f.box('mp_shadow',0,14.49,.045,w-.65,.22,.16)
    assert front is not None
    f=front; fc=Elevation(c,f.center,f.along)
    f.box('mp_piedra',0,21.56,.07,2.29,2.17,.40)
    f.box('mp_shadow',0,21.91,.295,1.51,1.20,.14)
    f.mesh.disc('mp_trim',f.xyz(0,21.96,.37),.48,(f.normal[0],0,f.normal[1]),18)
    f.mesh.disc('mp_shadow',f.xyz(0,21.96,.375),.25,(f.normal[0],0,f.normal[1]),16)
    f.pediment(0,22.63,2.54,.56,.25,mat='mp_trim')
    for u in (-1.,0,1.): f.finial(u,22.62+(.49 if u==0 else 0),.13,.17,.49,'mp_trim')
    f.panel('mp_name',0,19.65,.21,2.25,.56)
    # The double stair is the building's own raised access, outside the road and over private forecourt.
    bottom=11.43; top=15.43
    f.box('mp_piedra',0,(top+bottom)/2,1.58,4.73,top-bottom,3.18)
    fc.box('physics',0,(top+bottom)/2,1.58,4.73,top-bottom,3.18)
    f.balusters(top,-2.33,2.33,3.17,'mp_trim')
    for s in (-1,1):
        box_steps(c,f,s*8.62,s*2.36,.51,2.96,bottom,top-bottom,26)
        f.beam("mp_trim",s*8.71,bottom+.76,3.05,s*2.32,top+.67,3.05,.21)
        for j in range(1,18):
            t=j/18; u=s*(8.69-6.38*t); y=bottom+.035+(top-bottom)*t
            m.lathe('mp_trim',f.xyz(u,y,3.05),.078,.56,[(0,.95),(.18,.59),(.44,1),(.7,.65),(1,.95)],8)
        f.finial(s*8.68,bottom,.3+2.70,.20,.73,'mp_trim')
    return f


def house(m,c,p,wing=False):
    y=15.08; eave=20.45 if wing else 23.77
    loft(m,p,8.1,y,'mp_piedra'); loft(m,p,y,eave,'mp_cream')
    loft(c,p,8.1,eave,'physics'); c.polygon('physics',p,eave)
    ctr=np.array((p.centroid.x,p.centroid.y)); e=np.array((.9792,-.203)); nr=np.array((-.203,-.9792))
    roof_skin(m,p.buffer(.40,join_style='mitre'),nr,e,ctr,eave,1.25 if wing else 2.58,'mp_roof')
    roof_skin(c,p,nr,e,ctr,eave,1.25 if wing else 2.58,'physics')
    for a,b in rim(p):
        f,w=directed(m,a,b)
        if w<1.4: continue
        f.box('mp_gold',0,y+3.44,.058,w,.22,.17)
        f.box('mp_trim',0,y+3.55,.070,w,.065,.20)
        f.box('mp_wood',0,eave,.143,w+.32,.21,.46)
        for u in np.linspace(-w*.47,w*.47,max(2,int(w/.54))):
            f.box('mp_wood',u,eave-.36,.041,.074,.63,.21)
        if w<4.: continue
        if wing:
            for u in (-w*.25,w*.25): framed(f,u,y+2.65,.85,1.72)
            continue
        garden=f.normal[1]>.8
        bays=(-w*.30,0,w*.30) if w>=8.5 else (-w*.23,w*.23)
        for u in bays:
            framed(f,u,y+1.59,.83,1.83)
            if not (garden and abs(u)<.01): framed(f,u,y+5.37,1.00,2.08)
        if garden and w>8.5:
            f.box('mp_cream',0,y+6.10,.245,2.62,3.52,.42)
            f.box('mp_gold',0,y+7.54,.51,2.90,.17,.20)
            fbox = f.box
            fbox('mp_wood',0,y+4.71,.555,2.45,.22,1.18)
            fbox('mp_wood',0,y+6.52,.555,2.63,.30,1.30)
            fbox('mp_wood',0,y+4.99,.559,2.45,.36,1.12)
            for u in (-1.13,-.56,0,.56,1.13):
                f.box('mp_wood',u,y+5.80,1.08,.13,1.48,.14)
            for u in (-.84,-.28,.28,.84):
                f.panel('mp_glass',u,y+5.81,1.08,.43,1.17)
                f.box('mp_wood',u,y+5.81,1.10,.45,.04,.035)
                f.beam('mp_gold',u-.19,y+4.86,1.14,u+.18,y+5.10,1.14,.035)
                f.beam('mp_gold',u+.19,y+4.86,1.14,u-.18,y+5.10,1.14,.035)
            for u in (-1.16,1.16):
                f.box('mp_wood',u,y+5.81,.58,.12,1.40,1.10)
                f.box('mp_glass',u*1.04,y+5.79,.61,.032,1.18,.77)
            f.box('mp_wood',0,y+1.49,.11,1.37,2.83,.22)
            f.box('mp_gold',0,y+2.97,.14,1.58,.21,.30)
            f.panel('mp_house',1.5,y+2.49,.101,1.02,.28)
            # Top of the central projection is a compact rooflet below the main ridge.
            for s in (-1,1):
                pts=[f.xyz(u,v,d) for u,v,d in [(s*1.65,y+8.51,1.13),(s*1.65,y+8.51,-.91),
                                                  (0,y+9.35,-.94),(0,y+9.35,1.19)]]
                m.face('mp_roof',pts,normal=(0,1,0))
        if f.normal[0]<-.8:
            f.panel('mp_house',0,y+3.02,.17,.97,.28)
        if abs(f.normal[1])>.8 and w>8.0:
            for u in (-3.25,3.25):
                f.box('mp_cream',u,eave+.90,-1.20,1.32,1.21,.88)
                f.box('mp_glass',u,eave+.96,-.742,.79,.68,.09)
                f.box('mp_wood',u,eave+.96,-.675,.059,.71,.05)
                f.box('mp_roof',u,eave+1.57,-1.27,1.51,.25,1.13)

def garden(m,c):
    # Brick parapet follows the private boundary and terrain, with six exterior steps
    # to the old private garden. Its geometry is outside the stock sidewalk and roadway.
    pts=[(-941.00,-95.36),(-945.92,-94.35),(-944.65,-84.40),(-938.91,-89.06),(-938.45,-83.42),
         (-934.43,-84.63),(-933.78,-80.41),(-928.49,-82.14),(-928.49,-79.15),(-936.23,-76.77),
         (-936.23,-71.21),(-942.52,-69.42),(-942.97,-62.76),(-941.35,-62.22),(-940.31,-52.57)]
    # Use short wall sections so the coping and iron pickets stay seated on sloped ground.
    for a,b in zip(pts,pts[1:]):
        f,w=directed(m,a,b); fc=Elevation(c,f.center,f.along)
        count=max(2,round(w/.55)); width=w/count
        for i in range(count):
            u=-w/2+(i+.5)*width
            y=ground(*f.xyz(u,0,0)[::2]); y2=round(y/.12)*.12
            low=y2-.32; hi=y2+.55
            f.box('mp_brick',u,(low+hi)/2,0,width+.012,hi-low,.32)
            fc.box('physics',u,(low+hi+.95)/2,0,width+.012,hi+.95-low,.32)
            f.box('mp_trim',u,hi+.06,0,width+.018,.12,.44)
            for off in (-.29,.29): f.box('mp_iron',u+width*off,hi+.53,0,.037,.94,.037)
        for height in (.17,.94):
            ya=ground(*a)+.55+height; yb=ground(*b)+.55+height
            f.beam('mp_iron',-w/2,ya,0,w/2,yb,0,.052)
    # Seated Benlliure statue on the parcel's Rubio forecourt, schematic but readable.
    e=Elevation(m,(-924.05,-50.15),(0.9941,.1087))
    ec=Elevation(c,e.center,e.along)
    e.box('mp_piedra',0,12.02,.05,2.08,2.23,1.72); ec.box('physics',0,12.02,.05,2.08,2.23,1.72)
    for s in (-1,1):
        e.box('mp_trim',s*.82,13.25,.16,.16,.34,.34)
        e.box('mp_marble',s*.82,12.70,.14,.20,.73,.32)
    # Robed seated figure: knees project forward, shoulders taper to an oval head.
    for u,y,d,sx,sy,sz in ((0,14.12,.02,1.09,1.26,.66),(0,14.91,.05,.31,.27,.29),
                            (0,15.17,.07,.45,.56,.43),(-.31,13.58,.40,.51,.76,.80),
                            (.30,13.58,.40,.51,.76,.80),(-.52,14.08,.27,.27,.77,.32),
                            (.52,14.08,.27,.27,.77,.32),(-.30,13.88,.55,.43,.24,.29),
                            (.31,13.88,.55,.43,.24,.29)):
        n=14; rings=[]
        for j in range(9):
            phi=math.pi*j/8
            rings.append([e.xyz(u+sx*.5*math.sin(phi)*math.cos(2*math.pi*k/n),y+sy*.5*math.cos(phi),
                                d+sz*.5*math.sin(phi)*math.sin(2*math.pi*k/n)) for k in range(n)])
        center=np.asarray(e.xyz(u,y,d))
        for j in range(8):
            for k in range(n):
                l=(k+1)%n
                for pts in ((rings[j][k],rings[j+1][k],rings[j+1][l]),(rings[j][k],rings[j+1][l],rings[j][l])):
                    m.face('mp_marble',pts,normal=np.mean(pts,axis=0)-center)
    ec.box('physics',0,14.25,.15,1.22,2.15,1.05)
    # Low garden gate posts and historic plots. The lawn and hedge stay existing ground.
    for x,z in ((-929.0,-53.8),(-929.6,-52.4),(-921.6,-53.8),(-921.4,-55.0)):
        e=Elevation(m,(x,z),(1,0)); y=ground(x,z)
        e.box('mp_piedra',0,y+.32,0,.58,.64,.58); e.box('mp_trim',0,y+.72,0,.78,.18,.78)
        e.finial(0,y+.78,0,.20,.42,'mp_trim')


def build():
    p=parts(); groups={key:(Mesh(),Mesh()) for key in ('biblioteca','casa','jardin')}
    library(*groups['biblioteca'],p[3]); house(*groups['casa'],p[2]); house(*groups['casa'],p[4],wing=True)
    garden(*groups['jardin'])
    verify_clearance(tuple(q for group in groups.values() for q in group))
    for group in groups.values():
        for q in group:
            for material,verts in q.b.items():
                q.b[material]=[(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,v) for x,y,z,nx,ny,nz,u,v in verts]
    return groups


def trim_native():
    _,site=parcel()
    replaced=[Polygon(q['outer_ring_local']) for q in site['parts'] if int(q['part_id'][-1]) in TARGET]
    preserved=[Polygon(q['outer_ring_local']) for q in site['parts'] if int(q['part_id'][-1]) not in TARGET]
    target=union_all(replaced).buffer(.012); neighbor=union_all(preserved).buffer(.012)
    path=CHUNK/'buildings_mesh.bin'; raw=path.read_bytes(); magic,version,count=struct.unpack_from('<4sII',raw)
    assert (magic,version,count)==(b'GTAB',2,12); at=12; out=bytearray(raw[:12]); removed={}
    for group in range(count):
        n,m=struct.unpack_from('<II',raw,at);at+=8;v=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3);attr=raw[at:at+24*n];at+=24*n;ix=np.frombuffer(raw,'<i4',m,at).reshape(-1,3);at+=4*m
        def inside(poly): return intersects_xy(poly,v[:,0],v[:,2])[ix].all(axis=1)
        cut=inside(target); both=cut & inside(neighbor)
        tri=v[ix[both]]
        if len(tri):
            rawn=np.cross(tri[:,1]-tri[:,0],tri[:,2]-tri[:,0])
            assert np.all(np.abs(rawn[:,1])<.0001) and np.all(np.abs(rawn[:,2])>1.)
            # Shared boundaries: keep the preserved institution's outside face.
            cut[np.flatnonzero(both)[rawn[:,2]>0]]=False
        expected={0:30,9:30,10:9}.get(group,0)
        assert cut.sum() in (0,expected),(group,cut.sum(),expected)
        if cut.any(): removed[group]=int(cut.sum())
        out+=struct.pack('<II',n,np.size(ix[~cut]))+attr+ix[~cut].tobytes()
    assert at==len(raw)
    assert not removed or removed=={0:30,9:30,10:9},removed
    if removed: path.write_bytes(out)
    print('Native Menéndez Pelayo triangles removed by surface:',removed)


def register():
    def save(p,d,n=2): p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    p=ROOT/'assets/mapa/zonas'/ZONE; p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='Biblioteca y Casa-Museo de Menéndez Pelayo',activa=True,version=1))
    save(p/'objetos.json',{'items':[dict(id=f'mp_{key}',asset_id=f'mp_{key}',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=f'mp_{key}_colision',collision_layer=4) for key in ('biblioteca','casa','jardin')]})
    p=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(p.read_text())
    if ZONE not in d['zonas']: d['zonas'].append(ZONE); save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(p.read_text())
    for obsolete in ('mp_conjunto','mp_colision'): d['recursos']['modelos'].pop(obsolete,None)
    for key in ('biblioteca','casa','jardin'):
        for suffix in ('','_colision'):
            k=f'mp_{key}{suffix}'; d['recursos']['modelos'][k]=f'{DIR}/{k}.glb'
    save(p,d,1)


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--trim-native',action='store_true');args=parser.parse_args()
    groups=build(); out=ROOT/DIR;out.mkdir(parents=True,exist_ok=True);images=textures()
    for key,(m,c) in groups.items():
        glb(out/f'mp_{key}.glb',m,images,f'Menéndez Pelayo: {key}')
        glb(out/f'mp_{key}_colision.glb',c,{},f'Menéndez Pelayo: colisión {key}')
    if args.trim_native: trim_native()
    register()
