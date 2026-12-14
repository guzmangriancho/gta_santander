"""Las Esclavas, Pérez Galdós 41. See docs/LAS_ESCLAVAS.md for sources and restoration."""
import math
import struct
from functools import lru_cache

import numpy as np
from PIL import Image
from shapely import intersects_xy, union_all
from shapely.affinity import translate
from shapely.geometry import LineString, Point, Polygon

from bolera_mateo import save
from club_maritimo import block, panel, ring, xyz
from hernan_cortes import ROOT, WORLD, center, ground, read
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import ell, forms, native, surface

CH='c_32_13'; REF='7134610VP3173C'; ZONE='sardinero/las_esclavas'; ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
O=np.array([1764.,-679.]); P0=np.array([1664.,-790.]); D=(P0-O)
ROW=next(b for b in read(WORLD/CH/'buildings_and_pois.json')['buildings'] if b['ref_catastro']==REF)
PARTS=[Polygon(np.array(q['outer_ring_local'])+center(CH)-O) for q in ROW['parts']]


def pix(x,y):return D+np.array([x,y])*.2

def shape(points):return Polygon([pix(*p) for p in points])


# Official cadastral CP (WFS) expressed in PNOA image coordinates, precision 2 cm.
PARCEL=shape([(189.5,425.4),(185.8,414.9),(146.7,300),(169.3,291.2),(172,290.4),(189.5,284.4),
 (221.2,273.7),(225.8,272.1),(259.9,260.6),(262.3,259.8),(340.7,233.4),(352.3,229.5),(355.4,228.5),
 (533.6,168.3),(547.1,163.7),(537.3,137.3),(630.2,105.8),(666.6,93.5),(681.8,136),(699.6,185.6),
 (699.8,186.2),(708.5,211.2),(720.5,245.8),(721.4,248.4),(774.8,395.4),(678.3,425.4),(681.4,434.2),
 (726.9,566.9),(740.6,606.9),(779.5,720.1),(793.1,759.8),(809.0,806.2),(820.9,841.7),(827,859.9),
 (623.6,928.3),(402.3,1002.7),(385.8,993.5),(363.4,928.3),(299.2,741.4),(255.9,615.3)])
MATS.update({f'es_{k}':(v,r,m,t) for k,v,r,m,t in (
 ('cream','e2d5b8',.95,0,'stucco'),('back','bfaa93',.96,0,'stucco'),('stone','c3ae8e',.96,0,'ashlar'),
 ('darkstone','918475',.97,0,'ashlar'),('arch','e7d7b9',.91,0,'ashlar'),('plinth','a18b72',.96,0,'ashlar'),
 ('tile','925337',.95,0,'clay'),('ridge','a97551',.96,0,None),('metal','417c73',.92,.14,'standing'),
 ('metalshade','356760',.92,.12,'standing'),('skylight','9baca0',.68,.12,None),('slab','77766e',.98,0,'stucco'),
 ('white','ddd6c2',.94,0,None),('claydoor','604339',.97,0,None),('frame','675244',.94,0,None),
 ('glass','2c3431',.44,.16,None),('lightglass','716347',.48,.1,None),('accent','345a61',.65,.08,None),
 ('court','607b90',.99,0,'grain'),('court2','667f91',.99,0,'grain'),('paint','e1dbbc',.91,0,None),
 ('paintblue','d2cdab',.93,0,None),('key','a16d59',.98,0,'grain'),('key2','bda673',.98,0,'grain'),
 ('turf','395c47',.98,0,'turf'),('turf2','44644e',.98,0,'turf'),('scrub','6b7f4e',.99,0,'grain'),
 ('pink','a28479',.98,0,'grain'),('concrete','939186',.99,0,'grain'),('ink','4e5655',.96,0,None),
 ('leaf','496637',.95,0,None),('leaf2','576e41',.95,0,None),('leaf3','697e4e',.95,0,None),('bark','615847',.96,0,None))})


def textures():
    rng=np.random.default_rng(7134610); out={}
    for name,base,noise in [('stucco',224,6),('ashlar',215,11),('clay',218,8),('standing',222,3),('grain',226,10),('turf',226,13)]:
        y,x=np.indices((256,256)); z=base+rng.normal(0,noise,(256,256));
        if name=='clay':z+=17*np.sin(x*math.tau/16)-16*(y%32<2)+5*np.sin(y*math.tau/64)
        elif name=='ashlar':z-=24*((y%52<2)|((x+(y//52%2)*56)%111<2));z+=5*np.sin(x/10.)*np.sin(y/14.)
        elif name=='standing':z-=27*(x%32<2);z+=11*(x%32==3)
        elif name=='turf':z+=4*np.sin(x*math.tau/64)
        out[name]=Image.fromarray(np.uint8(np.clip(z,0,255))).convert('RGB')
    return out


def g(q):return ground(*(q+O))

def local_point(p):return np.array([p.x,p.y])

def pv(x):return np.asarray(x,dtype=float)


@lru_cache(maxsize=1)
def paving_faces():
    src=(WORLD/CH/'pedestrian_mesh.bin').read_bytes();magic,ver,_,n,j=struct.unpack_from('<4sIIII',src)
    assert magic==b'GTAP' and ver>=2
    v=np.frombuffer(src,'<f4',n*3,20).reshape(-1,3).astype(float);v[:,[0,2]]+=center(CH)-O
    ix=np.frombuffer(src,'<i4',j,20+40*n).reshape(-1,3)
    candidates=[v[ix]]
    road=(WORLD/CH/'roads_mesh.bin').read_bytes();i=12
    for layer in range(4):
        n,j=struct.unpack_from('<II',road,i);i+=8
        if layer in (1,2):
            v=np.frombuffer(road,'<f4',n*3,i).reshape(-1,3).astype(float);v[:,[0,2]]+=center(CH)-O
            f=np.frombuffer(road,'<i4',j,i+40*n).reshape(-1,3);candidates.append(v[f])
        i+=40*n+4*j
    ab,cd=np.array(PARCEL.bounds).reshape(2,2);ret=[]
    for stack in candidates:
        xy=stack[:,:,[0,2]]
        for t in stack[((xy.max(1)>=ab-2)&(xy.min(1)<=cd+2)).all(1)]:
            p=Polygon(t[:,[0,2]])
            if p.area>1e-5:
                ret.append((p,np.linalg.solve(np.column_stack((t[:,[0,2]],np.ones(3))),t[:,1]),p.bounds))
    return ret


def slab(q):
    x,z=q;h=g(q)
    for p,zcoef,(a,b,c,d) in paving_faces():
        if a-1e-6<=x<=c+1e-6 and b-1e-6<=z<=d+1e-6 and p.covers(Point(q)):
            h=max(h,float(zcoef@[*q,1]))
    return h


def finish(mesh,collider,poly,mat,dz=.036,step=1.45):
    if poly.is_empty:return
    inherited=[];a,b,c,d=poly.bounds
    for p,y,(q,r,s,t) in paving_faces():
        if c<q or d<r or a>s or b>t:continue
        x=p.intersection(poly)
        if x.area<1e-6:continue
        inherited.append(x)
        # The native paving already owns the walkable collision on this portion.
        surface(mesh,None,x,lambda k:float(y@[*k,1])+dz,mat,step)
    rest=poly.difference(union_all(inherited));surface(mesh,collider,rest,lambda k:g(k)+dz,mat,step)


def hipped(m,c,poly,coords,eave,rise,roofmat,shell='es_cream',base=38.0,body=True,hip=True):
    a,b,p,d=[pix(*k) for k in coords]; u=(b-a)/np.linalg.norm(b-a);w=np.linalg.norm(b-a)
    v=(d-a)/np.linalg.norm(d-a);depth=np.linalg.norm(d-a)
    if body:
        for pi in forms(poly):
            block(m,shell,pi,base,eave,roofmat);block(c,'physics',pi,base,eave)
    lip=poly.buffer(.22,join_style=2).intersection(PARCEL.buffer(.04))
    def jy(q):
        x,z=(q-a)@u,(q-a)@v
        a0=min(z,depth-z,max(depth,12.)*.50)
        d0=min(x,w-x,a0) if hip else a0
        return eave+.12+rise*np.clip(d0/max(depth/2,1.),0.,1.)
    # Cut explicitly at the ridge; triangulation cannot flatten across it.
    reach=max(w,depth)+20
    def hp(lo,hi):return Polygon([a+u*x+v*z for x,z in [(-reach,lo),(w+reach,lo),(w+reach,hi),(-reach,hi)]])
    for rr in (hp(-reach,depth*.5),hp(depth*.5,depth+reach)):
        surface(m,c,lip.intersection(rr),jy,roofmat,1.11)

    for part in forms(lip):
        for q,r in zip(ring(part),ring(part)[1:]):
            m.beam('es_ridge' if roofmat=='es_tile' else 'es_white',xyz(q,jy(pv(q))-.04),xyz(r,jy(pv(r))-.04),.12,.18)
    for shell_poly in forms(poly):
        for l,r in zip(ring(shell_poly),ring(shell_poly)[1:]):
            l,r=pv(l),pv(r);edge=r-l;length=np.linalg.norm(edge)
            if length<1e-4:continue
            outward=np.array([edge[1],-edge[0]])/length
            count=max(1,math.ceil(length/.65))
            for i in range(count):
                q,p=l+edge*i/count,l+edge*(i+1)/count
                yq,yp=jy(q),jy(p)
                for mesh,mat in [(m,shell),(c,'physics')]:
                    mesh.face(mat,[xyz(q,eave-.015),xyz(p,eave-.015),xyz(p,yp),xyz(q,yq)],normal=(outward[0],0,outward[1]))
    s=depth/2 if hip else .2
    if s<w-s:
        p,r=a+u*s+v*depth/2,a+u*(w-s)+v*depth/2
        m.beam('es_ridge' if roofmat=='es_tile' else 'es_metalshade',xyz(p,jy(p)+.02),xyz(r,jy(r)+.02),.14,.14)
    return a,u,v,w,depth,jy


def window(m,q,w,y,h,t,n,kind='plain'):
    a=q-t*w/2;b=q+t*w/2
    for k,mat in [(0.,'es_stone'),(.075,'es_frame'),(.090,'es_glass')]:
        trim=0. if k==0 else .115 if k<.08 else .170
        panel(m,mat,a+t*trim+n*k,b-t*trim+n*k,y+trim,y+h-trim,n)
    m.beam('es_arch',xyz(a-t*.06+n*.10,y-.035),xyz(b+t*.06+n*.10,y-.035),.105,.15)
    if kind=='chapel':
        for i in (-.23,0,.23):
            p=q+t*w*i+n*.11;m.beam('es_stone',xyz(p,y+.12),xyz(p,y+h-.14),.072)
        for k in np.linspace(.23,.83,4):m.beam('es_stone',xyz(a+t*.11+n*.11,y+h*k),xyz(b-t*.11+n*.11,y+h*k),.035)
    else:
        p=q+n*.109;m.beam('es_frame',xyz(p,y+.16),xyz(p,y+h-.16),.057)
        m.beam('es_frame',xyz(a+t*.15+n*.104,y+h*.61),xyz(b-t*.15+n*.104,y+h*.61),.045)


def arc_portal(m,q,t,n,y,w,h):
    rad=w/2; spring=y+h-rad;v=[q+t*rad*math.cos(a) for a in np.linspace(0,math.pi,17)]
    panel(m,'es_claydoor' if y<43.6 else 'es_glass',q-t*rad,q+t*rad,y,spring,n)
    for a,b,ang0,ang1 in zip(v,v[1:],np.linspace(0,math.pi,17),np.linspace(0,math.pi,17)[1:]):
        m.face('es_claydoor' if y<43.6 else 'es_glass',[xyz(q,spring),xyz(a,spring+rad*math.sin(ang0)),xyz(b,spring+rad*math.sin(ang1))],normal=(n[0],0,n[1]))
    for fac,mat,r in [(1.02,'es_stone',.105),(1.15,'es_arch',.10)]:
        ra=rad*fac
        curve=[xyz(q+t*ra*math.cos(a)+n*.072,spring+ra*math.sin(a)) for a in np.linspace(0,math.pi,19)]
        for a,b in zip(curve,curve[1:]):m.beam(mat,a,b,r)
        for sign in [-1,1]:m.beam(mat,xyz(q+t*sign*ra+n*.072,y),xyz(q+t*sign*ra+n*.072,spring),r)


def side_detail(m,p,y0,y1,ignore=None,back=False):
    for a,b in zip(ring(p),ring(p)[1:]):
        a,b=pv(a),pv(b);l=np.linalg.norm(b-a)
        if l<2.65:continue
        t=(b-a)/l;n=np.array([t[1],-t[0]])
        if ignore and ignore(a,b):continue
        for y in (y0+.22,y1-.23):m.beam('es_stone',xyz(a+n*.045,y),xyz(b+n*.045,y),.14,.14)
        for s in np.linspace(1.24,l-1.24,max(1,round(l/2.78))):
            q=a+t*s+n*.035
            for y in np.arange(y0+.94,y1-2.22,3.12):window(m,q,1.16,y,1.47,t,n)


def front_detail(m,c,front):
    # The south wall is separated into the three main cadastre segments with a recognisable chapel front.
    a,b=pix(402,982),pix(777,856);t=(b-a)/np.linalg.norm(b-a);n=np.array([-t[1],t[0]]);L=np.linalg.norm(b-a)
    def p(s,d=.0):return a+t*s+n*d
    z0=39.00; e=51.18
    # Light stone trim and three storeys of dark deep-set windows on both sides of the chapel.
    for j,s in enumerate(np.linspace(2.6,L-2.4,23)):
        if abs(s-39.4)<6.65:continue
        d=.043
        for y in (42.22,45.65,48.81):
            if j in (6,17) and y<49.:continue
            window(m,p(s,d),1.38,y,1.69,t,n)
    for s in (2.,11.7,23.1,30.2,49.6,56.7,68.7,76.5):
        q=p(s,.082);m.beam('es_stone',xyz(q,z0+1.5),xyz(q,e+.065),.23,.25)
    for y in (40.66,44.95,51.15):
        for s0,s1 in ((.3,31.95),(45.95,L-.2)):
            m.beam('es_arch' if y>50 else 'es_stone',xyz(p(s0,.09),y),xyz(p(s1,.09),y),.15 if y>50 else .09,.16)
    for s in (22.6,56.9):
        for x in (-1.2,1.2):m.beam('es_stone',xyz(p(s+x,.19),40.3),xyz(p(s+x,.19),50.4),.24,.25)
        arc_portal(m,p(s,.12),t,n,40.79,1.57,2.6)
        l,r=p(s-1.51,.24),p(s+1.51,.24)
        m.face('es_arch',[xyz(l,43.85),xyz(r,43.85),xyz(p(s,.25),44.49)],normal=(n[0],0,n[1]))
        for h,size in [(51.32,1.84),(52.46,1.35),(53.36,.91)]:
            nodes=[p(s-size/2,.20),p(s+size/2,.20),p(s+size/2,-.81),p(s-size/2,-.81)]
            block(m,'es_arch',Polygon(nodes),h-.58,h+.29)
        arc_portal(m,p(s,.26),t,n,51.78,.47,1.04)
        for k in (-.46,.46):ell(m,'es_arch',xyz(p(s+k,-.09),53.78),(.12,.32,.12),n=8,k=7)
    # Project the chapel order a short distance from the wall. Interior is intentionally closed.
    l,r=31.9,46.95; y=53.12
    for mesh,mat in [(m,'es_arch'),(c,'physics')]:
        block(mesh,mat,Polygon([p(l,-.21),p(r,-.21),p(r,.60),p(l,.60)]),38.,y)
    panel(m,'es_cream',p(l+.75,.612),p(r-.7,.612),41.17,52.72,n)
    for x in (l+.17,l+.94,r-.98,r-.18):
        q=p(x,.68);m.beam('es_stone',xyz(q,41.26),xyz(q,51.85),.45,.41)
        for h in (41.34,51.67):m.beam('es_arch',xyz(p(x-.31,.79),h),xyz(p(x+.31,.79),h),.22,.21)
    for i,s in enumerate((35.25,39.42,43.65)):
        arc_portal(m,p(s,.65),t,n,45.35 if i!=1 else 45.12,1.13 if i!=1 else 2.12,2.75 if i!=1 else 3.41)
        window(m,p(s,.66),.94 if i!=1 else 1.52,45.50,1.95,t,n,'chapel')
    arc_portal(m,p(39.42,.65),t,n,40.46,1.70,3.02)
    def ped(mat,d,base,peak,half):
        l,p0,r=p(39.42-half,d),p(39.42,d),p(39.42+half,d)
        m.face(mat,[xyz(l,base),xyz(r,base),xyz(p0,peak)],normal=(n[0],0,n[1]))
        return [xyz(l,base),xyz(p0,peak),xyz(r,base)]
    ped('es_stone',.69,53.10,56.27,7.77); seg=ped('es_cream',.72,53.44,55.73,6.63)
    for q,r in zip(seg,seg[1:]):m.beam('es_arch',q,r,.15,.23)
    m.beam('es_arch',xyz(p(31.35,.80),53.15),xyz(p(47.31,.80),53.15),.23,.30)
    q=p(39.42,.14);m.beam('es_arch',xyz(q,56.05),xyz(q,57.75),.15)
    m.beam('es_arch',xyz(q-t*.46,57.20),xyz(q+t*.46,57.20),.13)


def structure(m,c):
    # Two courtyard voids and the central perpendicular chapel nave are visible in both aerial sources.
    west,main,gym,chapel,entry,annex=PARTS
    coords=[(402,982),(777,856),(749,770),(373,896)]
    front=main.intersection(shape(coords).buffer(.24)); back=main.difference(front)
    hipped(m,c,front,coords,51.18,3.55,'es_tile')
    hipped(m,c,chapel,[(555,930),(618,910),(561,739),(498,760)],53.02,2.92,'es_tile','es_cream',37.35,hip=True)
    rear=shape([(445,667),(683,587),(710,667),(472,747)]).buffer(.15);north=back.intersection(rear);rest=back.difference(north)
    hipped(m,c,north,[(445,667),(683,587),(710,667),(472,747)],50.89,2.96,'es_tile','es_back',36.6)
    for p in forms(rest):
        if p.area<.01:continue
        block(m,'es_back',p,37.45,48.55,'es_slab');block(c,'physics',p,37.45,48.55)
        side_detail(m,p,39.38,48.52)
    block(m,'es_back',west,38.9,53.14,'es_slab');block(c,'physics',west,38.9,53.14)
    for a,b in zip(ring(west),ring(west)[1:]):m.beam('es_stone',xyz(a,52.97),xyz(b,52.97),.20,.17)
    side_detail(m,west,41.04,53.11)
    a,b=pix(402,982),pix(777,856);n=np.array([-(b-a)[1],(b-a)[0]])/np.linalg.norm(b-a)
    for pi in forms(front):side_detail(m,pi,40.0,51.1,lambda l,r:max(abs((l-a)@n),abs((r-a)@n))<.66)
    for p in forms(north):side_detail(m,p,38.87,50.88)
    side_detail(m,chapel,39.60,53.)
    for p,e in [(entry,44.06),(annex,47.10)]:
        block(m,'es_back',p,36.65,e,'es_slab');block(c,'physics',p,36.65,e)
        side_detail(m,p,39.43,e)
    front_detail(m,c,front)
    # Sports hall: low-profile standing seam roof and four long translucent strips.
    a,u,v,w,deep,y=hipped(m,c,gym,[(370,307),(631,229),(671,363),(410,441)],47.75,1.32,'es_metal','es_slab',36.6,hip=False)
    for lo,hi in [(14.05,29.75),(31.75,47.48)]:
        for delta in (10.15,18.28):
            r=Polygon([a+u*x+v*z for x,z in [(lo,delta),(hi,delta),(hi,delta+1.7),(lo,delta+1.7)]])
            surface(m,None,r,lambda q:y(q)+.048,'es_skylight',.77)
            for x in np.arange(lo+.61,hi,.95):
                p,q=a+u*x+v*delta,a+u*x+v*(delta+1.7)
                m.beam('es_white',xyz(p,y(p)+.072),xyz(q,y(q)+.072),.038)
    for a,b in zip(ring(gym),ring(gym)[1:]):
        a,b=pv(a),pv(b);l=np.linalg.norm(b-a);t=(b-a)/l;n=np.array([t[1],-t[0]])
        m.beam('es_metalshade',xyz(a+n*.052,46.88),xyz(b+n*.052,46.88),.23,.22)
        for s in np.arange(1.2,l-.5,2.5):
            q=a+t*s+n*.041
            panel(m,'es_metalshade',q-t*.037,q+t*.037,41.87,47.6,n)
            if abs(t[0])>.7:window(m,q,1.42,44.68,1.05,t,n)
    # Glass canopy on the enclosed east courtyard. Keep the yard's real open roof elsewhere.
    shade=shape([(719,652),(744,644),(777,740),(752,748)]).intersection(PARCEL).difference(union_all(PARTS))
    for p in forms(shade):
        surface(m,c,p,lambda q:44.55,'es_skylight',1.3)
        for a,b in zip(ring(p),ring(p)[1:]):m.beam('es_white',xyz(a,44.50),xyz(b,44.50),.12)
        for q in list(p.exterior.coords)[:-1]:m.beam('es_white',xyz(q,slab(q)),xyz(q,44.50),.10)


def fence(mesh,col,points,height=2.2):
    for a,b in zip(points,points[1:]):
        a,b=pv(a),pv(b);l=np.linalg.norm(b-a)
        if l<.25:continue
        t=(b-a)/l;n=np.array([t[1],-t[0]])
        for sub in np.linspace(0.,l,max(2,math.ceil(l/2.05)+1)):
            q=a+t*sub;y=slab(q);mesh.beam('es_ink',xyz(q,y),xyz(q,y+height),.079)
        for lo,hi in zip(np.arange(0,l,1.85),np.minimum(l,np.arange(0,l,1.85)+1.85)):
            p,q=a+t*lo,a+t*hi;h,k=slab(p),slab(q)
            for d in (.16,height*.48,height-.07):mesh.beam('es_ink',xyz(p,h+d),xyz(q,k+d),.028)
            for s in np.arange(.17,hi-lo,.16):
                at=p+t*s;j=h+(k-h)*s/(hi-lo)
                mesh.beam('es_ink',xyz(at,j+.18),xyz(at,j+height-.10),.012)
            pts=[xyz(p,h-.05),xyz(q,k-.05),xyz(q,k+height),xyz(p,h+height)]
            col.face('physics',pts,normal=(n[0],0,n[1]));col.face('physics',pts[::-1],normal=(-n[0],0,-n[1]))


def courts(m,c,plot):
    patios=[([(232,281),(349,242),(364,294),(248,332)],'es_court',False),
       ([(242,348),(344,315),(363,376),(264,407)],'es_court',False),
       ([(285,420),(352,396),(401,525),(330,547)],'es_court2',False),
       ([(366,222),(535,168),(554,223),(384,280)],'es_turf',True)]
    marks=[];all_p=[]
    for k,(coords,mat,football) in enumerate(patios):
        a,b,p,d=[pix(*pt) for pt in coords]; u=(b-a)/np.linalg.norm(b-a);v=(d-a)/np.linalg.norm(d-a)
        w=float(np.linalg.norm(b-a));l=float(np.linalg.norm(d-a));q=lambda x,z:a+x*u+z*v
        if w>l and not football:
            a=b;u,v=v,-u;w,l=l,w
        poly=shape(coords).intersection(plot); all_p.append(poly)
        def rect(x0,z0,x1,z1):return Polygon([q(x0,z0),q(x1,z0),q(x1,z1),q(x0,z1)])
        markings=[]; keys=[]
        def line(*coords):markings.append(LineString([q(*x) for x in coords]).buffer(.073 if football else .055))
        line((.39,.39),(w-.39,.39),(w-.39,l-.39),(.39,l-.39),(.39,.39))
        if football:
            line((w/2,.39),(w/2,l-.39));circ=Point(q(w/2,l/2)).buffer(2.1,quad_segs=18).boundary.buffer(.053);markings.append(circ)
            line((.4,l*.23),(w*.17,l*.23),(w*.17,l*.77),(.40,l*.77));line((w-.4,l*.23),(w*.83,l*.23),(w*.83,l*.77),(w-.4,l*.77))
            pts=[q(.59,.45),q(.59,l-.45),q(w-.46,l-.45),q(w-.46,.51)]
            fence(m,c,pts,2.25)
            for x,target in [(1.00,1.92),(w-1.00,w-1.92)]:
                ends=[q(x,l/2-1.46),q(x,l/2+1.46)]
                for pt in ends:
                    y=slab(pt);m.beam('es_white',xyz(pt,y),xyz(pt,y+1.76),.085)
                m.beam('es_white',xyz(ends[0],slab(ends[0])+1.76),xyz(ends[1],slab(ends[1])+1.76),.088)
        else:
            stretch=min(l*.26,4.6);width=min(w*.67,9.)
            for back in [False,True]:
                z=0 if not back else l;sgn=1. if not back else -1.;pt=q(w/2,z+sgn*.57);h=slab(pt)
                disk=Point(q(w/2,z+sgn*.32)).buffer(width*.51,quad_segs=24).intersection(poly)
                keys.append((disk,'es_key' if k!=2 else 'es_key2'))
                keys.append((rect(w/2-width*.17,min(z+.32*sgn,z+sgn*stretch),w/2+width*.17,max(z+.32*sgn,z+sgn*stretch)).intersection(poly),'es_key2' if k!=2 else 'es_key'))
                markings.append(Point(q(w/2,z+sgn*stretch)).buffer(1.16,quad_segs=13).boundary.buffer(.047))
                line((w/2-width*.17,z+sgn*.40),(w/2-width*.17,z+sgn*stretch),(w/2+width*.17,z+sgn*stretch),(w/2+width*.17,z+sgn*.40))
                m.beam('es_white',xyz(pt,h),xyz(pt,h+3.42),.113)
                q0=pt+v*sgn*.88;m.beam('es_white',xyz(pt,h+3.35),xyz(q0,h+3.35),.078)
                for norm in [v,-v]:panel(m,'es_white',q0-u*.64,q0+u*.64,h+2.97,h+3.78,norm)
                r=Point(q0+v*.24*sgn).buffer(.236,quad_segs=5).exterior.coords
                for ab,bc in zip(r,r[1:]):m.beam('es_key',xyz(ab,h+3.01),xyz(bc,h+3.01),.039)
            line((.4,l/2),(w-.4,l/2));circ=Point(q(w/2,l/2)).buffer(min(1.55,w*.14),quad_segs=20);keys.append((circ,'es_key'))
            markings.append(circ.boundary.buffer(.054))
        mark=union_all(markings).intersection(poly); occupied=mark
        for p,material in reversed(keys):
            finish(m,c,p.difference(occupied),material,dz=.038,step=1.00);occupied=union_all([p,occupied]);
        finish(m,c,poly.difference(occupied),mat,dz=.038,step=1.32)
        finish(m,c,mark,'es_paint',dz=.040,step=.93)
    return union_all(all_p)


def wall(m,c,points,height,width=.30):
    for pts in zip(points,points[1:]):
        a,b=pts;l=np.linalg.norm(b-a); t=(b-a)/l;n=np.array([t[1],-t[0]])
        for al,be in zip(np.arange(0,l,1.15),np.minimum(l,np.arange(0,l,1.15)+1.15)):
            qa,qb=a+t*al,a+t*be;ya,yb=slab(qa),slab(qb)
            for mesh,mat in ((m,'es_darkstone'),(c,'physics')):
                for sign in (-1,1):
                    q,r=qa+n*width*.5*sign,qb+n*width*.5*sign
                    v=[xyz(q,ya-.12),xyz(r,yb-.12),xyz(r,yb+height),xyz(q,ya+height)]
                    mesh.face(mat,v,normal=(n[0]*sign,0,n[1]*sign))
                mesh.face(mat,[xyz(qa-n*width/2,ya+height),xyz(qb-n*width/2,yb+height),xyz(qb+n*width/2,yb+height),xyz(qa+n*width/2,ya+height)],normal=(0,1,0))
            m.beam('es_stone',xyz(qa,ya+height),xyz(qb,yb+height),.095,width+.075)


def grounds(m,c):
    forbidden=translate(union_all(native(CH)[:2]),xoff=-O[0],yoff=-O[1]).buffer(.20)
    plot=PARCEL.buffer(-.04).difference(forbidden).difference(union_all(PARTS).buffer(.037))
    pitches=courts(m,c,plot)
    # Reference photos show the low retaining edge below the court and the mesh on the
    # upper pitch. The western grove obscures other sections, so do not enclose the campus.
    front=[pix(*p) for p in [(412,991),(457,975),(483,966)]]
    front_e=[pix(*p) for p in [(602,927),(665,904),(726,884),(770,870)]]
    for chain in (front,front_e):
        for a,b in zip(chain,chain[1:]):
            if plot.buffer(.012).covers(LineString([a,b]).buffer(.20)):wall(m,c,[a,b],.47,.32)
    fence(m,c,[pix(235,281),pix(250,328)],1.53)
    wall(m,c,[pix(252,338),pix(267,388),pix(280,410)],.54,.35)

    # PNOA paths: pink central court and two branches, gray surrounds and the eastern blue courtyard.
    lines=[([(279,609),(362,582),(446,566),(504,548),(569,534),(647,539),(690,563)],5.6),
           ([(449,567),(479,523),(510,477),(553,439),(623,416),(671,400)],4.0)]
    path=union_all([LineString([pix(*r) for r in pts]).buffer(width,cap_style=2,join_style=1) for pts,width in lines])
    path=path.intersection(plot).difference(pitches)
    blue=shape([(614,721),(722,685),(756,756),(631,801)]).intersection(plot).difference(path)
    patios=union_all([shape([(228,344),(368,303),(418,529),(325,566),(282,503)]),shape([(364,800),(471,771),(500,854),(401,889)]),shape([(386,955),(788,826),(801,864),(409,995)])])
    patios=patios.intersection(plot).difference(union_all([pitches,path,blue]))
    finish(m,c,path,'es_pink',step=1.22);finish(m,c,blue,'es_court',step=1.37);finish(m,c,patios,'es_concrete',step=1.28)
    garden=shape([(453,574),(639,552),(700,586),(668,603),(461,670)]).intersection(plot).difference(path)
    finish(m,c,garden,'es_scrub',step=1.24)
    # Canopies follow the central garden only. Existing trees along the street are unchanged.
    rng=np.random.default_rng(41)
    for x,z,rad,h in [(474,579,2.41,5.3),(604,567,2.57,5.7),(652,565,3.45,6.2),(677,506,3.0,5.1),(547,472,1.65,4.2),(497,491,1.8,4.4)]:
        q=pix(x,z);y=slab(q)
        if not plot.buffer(-.6).covers(Point(q)) or path.buffer(.6).covers(Point(q)):continue
        m.beam('es_bark',xyz(q,y),xyz(q,y+h-.50),.27)
        for j in range(8):
            a=j*math.tau/8; p=q+np.array([math.cos(a),math.sin(a)])*rad*.45
            ell(m,('es_leaf','es_leaf2','es_leaf3')[j%3],xyz(p,y+h+rng.uniform(-.4,.5)),(rad*.63,rad*.53,rad*.62),n=9,k=6)
    return plot


def trim():
    mask=union_all([p.buffer(.024) for p in PARTS]);p=WORLD/CH/'buildings_mesh.bin';s=p.read_bytes();out=bytearray(s[:12]);i=12;cnt=[]
    assert struct.unpack_from('<4sII',s)==(b'GTAB',2,12)
    for k in range(12):
        n,j=struct.unpack_from('<II',s,i);i+=8
        v=np.frombuffer(s,'<f4',n*3,i).reshape(-1,3);raw=s[i:i+24*n];i+=24*n
        f=np.frombuffer(s,'<i4',j,i).reshape(-1,3);i+=4*j
        q=v[f];xz=q[:,:,[0,2]]+center(CH)-O
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)&(q[:,:,1].min(1)>32)&(q[:,:,1].max(1)<56)
        f=f[~kill];out+=struct.pack('<II',n,f.size)+raw+f.tobytes();cnt.append(int(kill.sum()))
    assert i==len(s)
    if any(cnt):
        assert cnt==[0,0,0,0,0,112,0,0,0,112,44,0],cnt
        p.write_bytes(out)
    print('native triangles removed',cnt)


def main():
    assert PARTS[1].difference(PARCEL.buffer(.025)).area<.10
    m,c,p,pc=Mesh(),Mesh(),Mesh(),Mesh();structure(m,c);grounds(p,pc);tex=textures()
    models={'esclavas_colegio':m,'esclavas_colegio_col':c,'esclavas_pistas':p,'esclavas_pistas_col':pc}
    folder=ROOT/ASSETS;folder.mkdir(parents=True,exist_ok=True)
    for k,v in models.items():glb(folder/(k+'.glb'),v,tex,k)
    trim(); site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    save(site/'zona.json',dict(id=ZONE,nombre='Colegio Las Esclavas',activa=True,version=1))
    save(site/'objetos.json',dict(items=[dict(id='las_esclavas_colegio',asset_id='esclavas_colegio',pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='esclavas_colegio_col',collision_layer=4,ref_catastro=REF),
         dict(id='las_esclavas_pistas',asset_id='esclavas_pistas',pos_xz=O.tolist(),snap_to_ground=False,is_building=False,collision_asset_id='esclavas_pistas_col',collision_layer=2)]))
    q=ROOT/'assets/mapa/indice_zonas.json';d=read(q)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(q,d)
    q=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(q);d['recursos']['modelos'].update({k:f'{ASSETS}/{k}.glb' for k in models});save(q,d,1)
    q=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=q.read_text()
    if REF not in s:q.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+''.join(f'\t"ES.SDGC.BU.{REF}_part{i}": true,\n' for i in range(1,7)),1))

if __name__=='__main__':main()
