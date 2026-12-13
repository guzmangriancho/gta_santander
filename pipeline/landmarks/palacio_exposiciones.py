"""Palacio de Exposiciones: full exterior, Catastro, PNOA and Cantabria MDS."""
import argparse
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import LineString, MultiPoint, Polygon, box
from shapely.geometry.polygon import orient

from bolera_mateo import save
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import ell, forms, native, surface

C='c_30_14'; REF='6241010VP3164A'; ID='palacio_exposiciones'; ZONE=f'sardinero/{ID}'
ASSET=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([740.42,-1464.95]); a,b=np.array([.93048,.36634])/np.hypot(.93048,.36634)
R=np.array([[a,b],[-b,a]])
ROW=next(x for x in read(WORLD/C/'buildings_and_pois.json')['buildings'] if x['ref_catastro']==REF)
PARTS={int(p['part_id'].split('part')[1]):Polygon((np.asarray(p['outer_ring_local'])+center(C)-O)@R) for p in ROW['parts']}
MATS.update({'expo_'+k:(v,r,met,t and 'expo_'+t) for k,v,r,met,t in [
 ('brick','b48f77',.92,0,'brick'),('stone','b7bab8',.93,0,'stone'),('metal','737875',.81,.14,'metal'),
 ('copper','524440',.85,.10,'copper'),('trim','383c39',.83,.10,None),('glass','526567',.48,.18,None),
 ('pane','657a7b',.48,.18,None),('frame','89654a',.65,.1,None),('wall','c3beb4',.89,0,None),
 ('roof_light','8f9390',.81,.10,'metal'),('roof_mid','808683',.84,.09,'metal'),
 ('leaf','657b47',.92,0,None),('leaf_light','81904d',.91,0,None),('bark','5e5142',.95,0,None),
 ('pave','b0ada5',.95,0,'pave'),('basin','a6a29a',.94,0,'pave'),('sign','ffffff',.92,0,'sign')]})

def w(x,z):return O+R@[x,z]
def g(x,z):return ground(*w(x,z))
def textures():
    rng=np.random.default_rng(1447); out={}
    for key,cols,rows,mortar,val in [('brick',11,39,197,222),('stone',6,9,132,211),('pave',7,8,191,211),('metal',1,1,213,219),('copper',9,1,120,217)]:
        pic=Image.new('L',(512,512),mortar);d=ImageDraw.Draw(pic)
        for row in range(rows):
            for col in range(-1,cols+1):
                x=(col-.5*(row%2))*512/cols; z=row*512/rows
                d.rectangle((x+1,z+1,x+512/cols-2,z+512/rows-2),fill=int(np.clip(rng.normal(val,7),0,255)))
        out['expo_'+key]=Image.fromarray(np.uint8(np.clip(np.asarray(pic)+rng.normal(0,3,(512,512)),0,255))).convert('RGB')
    pic=Image.new('RGB',(2048,128),'#90918d');d=ImageDraw.Draw(pic)
    for row in range(5):
        for col in range(-1,30):
            x=col*77-(row%2)*38; z=row*26;t=int(rng.integers(151,177));d.rectangle((x+1,z+1,x+75,z+25),fill=(t,t+1,t-1))
    d.text((1024,41),'P A L A C I O   D E   E X P O S I C I O N E S',anchor='mm',font=ImageFont.truetype('DejaVuSans-ExtraLight.ttf',77),fill='#414645')
    out['expo_sign']=pic
    return out


def build():
    m,c=Mesh(),Mesh(); road=union_all([q for ch in (C,'c_31_14') for q in native(ch)])
    def to_local(p):return Polygon((np.asarray(p.exterior.coords)-O)@R,[(np.asarray(r.coords)-O)@R for r in p.interiors])
    exclusion=union_all([to_local(p) for p in forms(road)]).buffer(.24)
    def strip(mat,a,b,lo,hi,n,mesh=m):
        x,z=a;u,v=b; ll=lo if callable(lo) else lambda q:lo;hh=hi if callable(hi) else lambda q:hi
        mesh.face('expo_'+mat if mesh is m else 'physics',[(x,ll(a),z),(u,ll(b),v),(u,hh(b),v),(x,hh(a),z)],normal=(n[0],0,n[1]))
    def edges(p):
        for r in (orient(p).exterior,*orient(p).interiors):
            for A,B in zip(r.coords,list(r.coords)[1:]):
                q=np.array(B)-A;L=np.linalg.norm(q)
                if L>.001:yield np.array(A),np.array(B),np.array([q[1],-q[0]])/L
    def shell(p,lo,hi,side,top,col=True):
        for s in forms(p):
            for A,B,n in edges(s):
                strip(side,A,B,lo,hi,n)
                if col:strip(side,A,B,lo,hi,n,c)
            surface(m,c if col else None,s,hi if callable(hi) else lambda _:hi,'expo_'+top,5)
    def cube(mat,pos,size,collide=False):
        m.box_outward('expo_'+mat,pos,size)
        if collide:c.box_outward('physics',pos,size)
    def solid(p,low,top,roof):
        for s in forms(p):
            for A,B,n in edges(s):
                strip('stone',A,B,low,10.77,n)
                strip('brick',A,B,10.77,top,n)
                strip('trim',A+n*.017,B+n*.017,lambda q:top(q)-.14,lambda q:top(q)+.03,n)
                strip('brick',A,B,low,top,n,c)
                if abs(A[0]-B[0])<.15 and np.linalg.norm(B-A)>5:
                    for t in (.09,.91):
                        x,z=A+t*(B-A)+n*.035; ceiling=top((x,z));cube('trim',(x,(10.37+ceiling)/2,z),(.10,ceiling-10.37,.10))
            surface(m,c,s,top,'expo_'+roof,4)
    hall=PARTS[4]
    levels=[(-.03,10.78,17.57,18.14),(10.78,20.76,20.05,20.51),(20.76,30.76,22.39,22.96),
            (30.76,40.61,24.80,25.33),(40.61,50.59,27.26,26.78),(50.59,60.59,24.87,24.41),
            (60.59,70.69,22.46,22.00),(70.69,80.39,20.04,19.60),(80.39,92.0,17.68,17.13)]
    for band,(za,zb,ya,yb) in enumerate(levels):
        plane=lambda q:ya+(yb-ya)*np.clip((q[1]-za)/(zb-za),0,1)
        s=hall.intersection(box(-1,za,49,zb));solid(s,3.65,plane,('roof_light','roof_mid','metal')[band%3])
        # Narrow standing seams along the drainage slope.
        for x in np.arange(.39,48,.77):
            line=s.intersection(LineString([(x,za+.045),(x,zb-.045)]))
            for l in (line.geoms if hasattr(line,'geoms') else [line]):
                if l.geom_type=='LineString' and l.length>.42:
                    A,B=list(l.coords)[0],list(l.coords)[-1]
                    m.beam('expo_'+('roof_mid' if band%3==0 else 'metal'),(A[0],plane(A)+.024,A[1]),(B[0],plane(B)+.024,B[1]),.023,.029)
    # Rare front window in the blind brick face. Frames are part of the complete building.
    for xx in [7.0,8.02,9.04,10.06]:
        cube('pane',(xx,12.16,-.044),(1.0,2.52,.034))
        cube('frame',(xx-.50,12.17,-.046),(.061,2.67,.05))
    for y in (10.86,12.06,13.47):cube('frame',(8.53,y,-.055),(4.17,.10,.095))
    # The Catastro canopy is a roof outline. The glazed entrance sits behind the canopy.
    annex=PARTS[1]; wing=PARTS[3]; canopy=union_all([annex.intersection(box(0,-27,70,.018)),wing]).buffer(.012,join_style=2)
    shell(canopy,11.49,13.07,'copper','metal')
    for s in forms(canopy):
        for t in constrained_delaunay_triangles(s).geoms:
            m.face('expo_copper',[(x,11.49,z) for x,z in list(t.exterior.coords)[:3]],normal=(0,-1,0))
    lobby=annex.intersection(box(29.44,-24.55,70,.035)).intersection(Polygon([(37,-25),(65,-25),(65,1),(29.44,1),(29.44,-12.7),(37,-16.1)]))
    for s in forms(lobby):
        for A,B,n in edges(s):
            signwall=A[1]<-24.5 and B[1]<-24.5
            strip('stone' if signwall or n[0]>.59 else 'glass',A,B,7.05,11.67,n)
            strip('stone',A,B,7.05,11.79,n,c)
            L=np.linalg.norm(B-A)
            if not signwall and n[0]<.58 and L>2.0:
                for t in np.linspace(.03,.97,max(3,round(L/1.35))):
                    x,z=A+(B-A)*t+n*.028;cube('frame',(x,10.06,z),(.095,3.35,.095))
        m.polygon('expo_pave',s,8.56)
    sign=40.1,62.5; z=-24.574
    m.face('expo_sign',[(sign[0],8.02,z),(sign[1],8.02,z),(sign[1],11.37,z),(sign[0],11.37,z)],[(1,1),(0,1),(0,0),(1,0)],(0,0,-1))
    for x,z in [(20.65,-23.85),(21.28,-19.00),(28.75,-15.58),(35.68,-23.88)]:cube('trim',(x,(11.54+g(x,z))/2,z),(.20,11.54-g(x,z),.20),True)
    for p,k in ((annex.intersection(box(0,.054,70,22.56)),0),(annex.intersection(box(0,22.56,70,52.69)),1),(annex.intersection(box(0,52.69,70,84)),0)):
        high=(lambda q:14.98+.051*q[1]) if k else (lambda q:13.04)
        shell(p,5.8,high,'brick','metal')
    shell(PARTS[2],6.7,lambda q:17.18-.104*(q[1]-90.39),'brick','metal')
    # Forecourt reads as part of the site, with no new surface on GTAR or GTAP.
    plaza=Polygon([(-30,-29.3),(63.8,-29.3),(63.8,-24.6),(36.45,-24.6),(30,-1.0),(.06,-.02),(-5,-4.2),(-14,-4.9),(-18,-11.4),(-26,-12.2)]).difference(exclusion)
    # Do not put a plaza on top of a building or fill the pond with water from old photos.
    plaza=plaza.difference(lobby)
    basin=box(.4,-7.1,27.8,-.22).intersection(plaza)
    surface(m,None,plaza.difference(basin),lambda q:g(*q)+.046,'expo_pave',.75)
    surface(m,None,basin,lambda q:g(*q)+.048,'expo_basin',.64)
    for x in np.arange(1.4,27.2,3.15):
        z=-7.23;y=g(x,z)
        cube('stone',(x,y+.39,z),(2.94,.18,.40),True)
        for xx in (x-.87,x+.87):cube('stone',(xx,y+.18,z),(.25,.34,.32))
    # Young trees along the plaza, compact crowns behind the original sidewalk.
    rng=np.random.default_rng(136)
    for x,z,h in [(-18,-24.95,4.0),(-12,-24.95,4.5),(-5,-24.87,4.5),(2,-24.83,4.4),(9,-24.80,4.1),(15.8,-24.69,3.9)]:
        y=g(x,z); tip=(x+.15,y+h*.85,z-.05)
        m.lathe('expo_bark',(x,y-.04,z),.13,h*.83,[(0,1),(.6,.71),(1,.3)],9)
        c.lathe('physics',(x,y-.025,z),.112,h*.64,[(0,1),(1,.6)],7)
        for j in range(7):
            ang=j*2.399; r=.53+rng.uniform(0,.33); dx,dz=np.cos(ang)*r,np.sin(ang)*r
            q=(tip[0]+dx,y+h*.69+.23*j,tip[2]+dz)
            m.beam('expo_bark',(x,y+h*.38,z),q,.066)
            ell(m,'expo_leaf' if j%2 else 'expo_leaf_light',q,(.53+rng.uniform(0,.26),.69,.56+rng.uniform(0,.25)),n=8,k=6)
    for label,mesh in [('visible',m),('colisión',c)]:
        near=1000.
        for k,vs in mesh.b.items():
            for tri in np.asarray(vs).reshape(-1,3,8)[:,:,:3]:
                d=MultiPoint([w(x,z) for x,_,z in tri]).convex_hull.distance(road);near=min(d,near)
                if d<.115:raise ValueError((label,k,d,tri.tolist()))
            for i,(x,y,z,nx,ny,nz,u,v) in enumerate(vs):
                X,Z=R@[x,z];NX,NZ=R@[nx,nz];vs[i]=(X,y,Z,NX,ny,NZ,u,v)
        print(label,'clearance',round(near,3),'m')
    return m,c


def trim_native():
    mask=union_all(list(PARTS.values())).buffer(.033); path=WORLD/C/'buildings_mesh.bin';data=path.read_bytes()
    assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12); out=bytearray(data[:12]);p=12; removed={}
    for k in range(12):
        n,i=struct.unpack_from('<II',data,p);p+=8
        v=np.frombuffer(data,'<f4',3*n,p).reshape(-1,3);raw=data[p:p+24*n];p+=24*n
        ix=np.frombuffer(data,'<i4',i,p).reshape(-1,3);p+=4*i
        xz=(v[ix][:,:,[0,2]]+center(C)-O)@R
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)
        if kill.any():removed[k]=int(kill.sum())
        keep=ix[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    assert p==len(data) and removed in ({1:230,9:230,10:107},{}),removed
    path.write_bytes(out);print('GTAB: retired',removed)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--trim-native',action='store_true'); opt=ap.parse_args()
    m,c=build(); folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True)
    for k,mesh,tex in [(ID,m,textures()),(ID+'_col',c,{})]:glb(folder/(k+'.glb'),mesh,tex,k)
    if opt.trim_native:trim_native()
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    things=[dict(id=ID+'_recinto',asset_id=ID,pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=ID+'_col',collision_layer=4,ref_catastro=REF)]
    save(site/'zona.json',dict(id=ZONE,nombre='Palacio de Exposiciones y Congresos',activa=True,version=1));save(site/'objetos.json',dict(items=things))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for k in (ID,ID+'_col')});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text()
    if REF not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+''.join(f'\t"ES.SDGC.BU.{REF}_part{i}": true,\n' for i in sorted(PARTS)),1))

if __name__=='__main__':main()
