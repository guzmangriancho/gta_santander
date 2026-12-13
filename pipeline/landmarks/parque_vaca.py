"""Parque del Doctor Morales: native paths and heightfield, custom landmarks.

OSM geometry in parque_vaca_osm.json (ODbL), detail traced on PNOA (CC BY 4.0).
Run: PYTHONPATH=pipeline/landmarks python pipeline/landmarks/parque_vaca.py
"""
from __future__ import annotations
import json, math, struct
from functools import lru_cache
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.spatial import Delaunay
from shapely import constrained_delaunay_triangles, contains_xy, union_all
from shapely.geometry import Point, Polygon, LineString, box
from hernan_cortes import ROOT, WORLD, center, ground, chunk_at
from mortera_iglesia import Mesh, glb, MATS, norm

D = json.loads(Path(__file__).with_name('parque_vaca_osm.json').read_text())
PARK = Polygon(D['park'])
FEATURES = {k: Polygon(p) for k,p in D['features'].items()}
ZONE='centro/parque_vaca'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
RNG=np.random.default_rng(331983)
MATS.update({k:(col,r,m,t) for k,col,r,m,t in [
 ('pv_cement','e2dbce',.94,0,'pv_gravel'),('pv_brick','c0b39b',.95,0,'pv_stone'),
 ('pv_setts','a79e8d',.96,0,'pv_stone'),('pv_plinth','d8c9ac',.92,0,'pv_gravel'),
 ('pv_bronze','555a51',.63,.48,None),('pv_patina','687165',.66,.36,None),
 ('pv_detail','303931',.55,.40,None),('pv_horn','727365',.59,.48,None),
 ('pv_plaque','8a8270',.64,.26,'pv_plaque'),('pv_iron','343836',.76,.21,None),
 ('pv_blue','618eac',.89,0,'pv_blue'),('pv_blue_hi','b7cdd5',.91,0,'pv_blue_hi'),('pv_paint','b5c4ca',.92,0,'pv_paint'),
 ('pv_lip','d0d3cc',.71,.13,None),('pv_wet','405b55',.53,.12,'pv_wet'),
 ('pv_chalk','d3d0c3',.91,0,None),('pv_black','272c28',.95,0,None),
 ('pv_leaf','66804e',.95,0,None),('pv_moss','4b6341',.97,0,None),
 ('pv_orange','c76d27',.8,0,None),('pv_green','546a50',.88,0,None),
 ('pv_wood','98815b',.93,0,None),('pv_bench','3f6283',.79,0,None),
]})

@lru_cache(maxsize=None)
def native(chunk):
    """Exact horizontal projection of road, marks, and native pedestrian mesh."""
    d=WORLD/chunk; c=center(chunk); src=(d/'roads_mesh.bin').read_bytes()
    assert struct.unpack_from('<4sII',src)==(b'GTAR',3,4)
    i=12; polys=[]
    def union(t):return union_all([p for q in t if (p:=Polygon(q)).area>1.e-7])
    for _ in range(4):
        n,k=struct.unpack_from('<II',src,i); i+=8
        v=np.frombuffer(src,'<f4',3*n,i).reshape(-1,3)[:,[0,2]]+c
        ix=np.frombuffer(src,'<i4',k,i+40*n).reshape(-1,3); i+=40*n+4*k
        polys.append(union(v[ix]))
    assert i==len(src)
    src=(d/'pedestrian_mesh.bin').read_bytes(); magic,ver,_,n,k=struct.unpack_from('<4sIIII',src)
    assert magic==b'GTAP' and ver>=2
    v=np.frombuffer(src,'<f4',3*n,20).reshape(-1,3)[:,[0,2]]+c
    ix=np.frombuffer(src,'<i4',k,20+40*n).reshape(-1,3)
    return union_all(polys[:2]),polys[3],union_all([polys[2],union(v[ix])])

def xyz(q,y): return (float(q[0]),float(y),float(q[1]))
def g(q):return ground(float(q[0]),float(q[1]))
def shift(v,a):return [v[i]+a[i] for i in range(3)]
def forms(p):
    if isinstance(p,Polygon):
        if not p.is_empty:yield p
    elif hasattr(p,'geoms'):
        for x in p.geoms:yield from forms(x)

def triangles(poly,step):
    """Densify the ring as well as the interior, clip the Delaunay perimeter exactly."""
    for p in forms(poly):
        rings=[p.exterior,*p.interiors]; a=[]
        for ring in rings:
            a.extend(tuple(q) for q in ring.coords[:-1]); n=max(1,int(ring.length/step))
            a.extend(tuple(ring.interpolate(i/n,normalized=True).coords[0]) for i in range(n))
        x0,z0,x1,z1=p.bounds
        xy=np.array([(x,z) for x in np.arange(x0,x1,step) for z in np.arange(z0,z1,step)])
        if len(xy):a.extend(map(tuple,xy[contains_xy(p,xy[:,0],xy[:,1])]))
        a=np.unique(np.round(a,5),axis=0)
        if len(a)<3: continue
        for face in Delaunay(a).simplices:
            tp=Polygon(a[face]);
            if tp.area<1e-7:continue
            if p.covers(tp):yield a[face];continue
            for k in forms(p.intersection(tp)):
                if k.area<1e-7:continue
                for t in constrained_delaunay_triangles(k).geoms:
                    if t.area>1e-7:yield np.array(t.exterior.coords[:3])

def surface(m,c,poly,y,mat,step=1.1):
    for t in triangles(poly,step):
        pts=[xyz(p,y(p)) for p in t]
        a,b,d=map(np.asarray,pts); n=np.cross(b-a,d-a)
        if n[1]<0:n=-n
        if c is not None:c.face('physics',pts,normal=n)
        m.face(mat(np.mean(t,axis=0)) if callable(mat) else mat,pts,normal=n)

def textured():
    rng=np.random.default_rng(51); images={}
    for k,base,sd in [('pv_gravel',(142,132,111),10),('pv_blue',(81,131,171),6),('pv_blue_hi',(166,190,199),5),('pv_wet',(59,82,71),12)]:
        v=np.array(base)[None,None,:]+rng.normal(0,sd,(512,512,1))
        images[k]=Image.fromarray(np.uint8(np.clip(v,0,255)))
    im=Image.new('RGB',(512,512),'#5f5c51'); d=ImageDraw.Draw(im)
    for j in range(16):
        for i in range(-1,10):
            x=i*56+(j%2)*29;y=j*33;q=int(rng.integers(130,188)); w=int(rng.integers(48,55))
            d.polygon([(x,y+6),(x+8,y),(x+w-5,y+1),(x+w,y+9),(x+w-4,y+30),(x+5,y+29)],fill=(q,q-6,q-14))
    images['pv_stone']=im
    # Painted and worn concrete, with original abstract marks, not copied graffiti.
    im=images['pv_blue'].copy(); d=ImageDraw.Draw(im)
    for k in range(28):
        x,y=rng.integers(8,470,2); w,h=rng.integers(8,43,2)
        co=['#263b53','#73615d','#98a0aa','#5d486c','#a27555'][k%5]
        d.arc((x,y,x+w,y+h),20+k*11%100,195+k*11%100,fill=co,width=2)
        if k%3==0:d.line((x,y+h,x+w,y),fill=co,width=2)
    images['pv_paint']=im
    im=Image.new('RGB',(384,192),'#53534c'); d=ImageDraw.Draw(im);d.rectangle((4,4,379,187),outline='#a7a49a',width=4)
    for j,(line,sz) in enumerate([('MONUMENTO A LA VACA',27),('MANUEL CACICEDO CANALES',19),('1983',24)]):
        d.text((192,43+j*43),line,anchor='mm',fill='#ddd6be',font=ImageFont.truetype('DejaVuSans.ttf',sz))
    images['pv_plaque']=im
    return images

def ell(m,mat,at,size,tilt=0.,n=18,k=12):
    """Shaped cast pieces, with shared smooth normals and optional fore/aft tilt."""
    at=np.array(at); size=np.array(size); co,si=math.cos(tilt),math.sin(tilt)
    R=np.array([[1.,0.,0.],[0.,co,-si],[0.,si,co]])
    def get(a,b):
        v=np.array([math.cos(a)*math.cos(b),math.sin(a),math.cos(a)*math.sin(b)])
        return tuple(at+R@(v*size)),tuple(norm(R@(v/size)))
    for i in range(k):
        a=i*math.pi/k-math.pi/2; b=a+math.pi/k
        for j in range(n):
            u=2*j*math.pi/n; v=2*(j+1)*math.pi/n
            q=[get(a,u),get(b,u),get(b,v),get(a,v)]
            for inds in [(0,1,2),(0,2,3)]:
                w=[q[i] for i in inds]; p=[np.array(x[0]) for x in w]; nn=np.cross(p[1]-p[0],p[2]-p[0]); avg=sum(np.asarray(x[1]) for x in w)
                if np.linalg.norm(nn)<1e-9:continue
                if nn@avg<0:w[1],w[2]=w[2],w[1]
                m.b[mat].extend((*pt,*normal,0.,0.) for pt,normal in w)

def tube(m,mat,points,radii,n=12):
    pts=list(map(np.asarray,points)); rings=[]
    for i,(p,r) in enumerate(zip(pts,radii)):
        d=norm(pts[min(i+1,len(pts)-1)]-pts[max(0,i-1)]); a=norm(np.cross(d,(1,0,0) if abs(d[0])<.92 else (0,0,1)));b=np.cross(d,a)
        rings.append([p+r*(math.cos(j*2*math.pi/n)*a+math.sin(j*2*math.pi/n)*b) for j in range(n)])
    for i in range(len(rings)-1):
        for j in range(n):
            k=(j+1)%n; q=[rings[i][j],rings[i][k],rings[i+1][k],rings[i+1][j]]
            m.face(mat,q,normal=np.mean(q,axis=0)-(pts[i]+pts[i+1])*.5)

def railing(m,c,curve,height=.79):
    line=LineString(curve); nn=max(2,math.ceil(line.length/.19)); pts=[np.array(line.interpolate(i/nn,normalized=True).coords[0]) for i in range(nn+1)]
    ys=[g(p)+.12 for p in pts]
    for i,(p,y) in enumerate(zip(pts,ys)):
        r=.038 if i%12==0 else .016
        m.box_outward('pv_iron',xyz(p,y+height*.48),(r*2,height,r*2))
        if i%12==0:m.cylinder('pv_iron',xyz(p,y+height),.044,.05,8)
        if i:
            a=pts[i-1]; yy=ys[i-1]; m.beam('pv_iron',xyz(a,yy+height),xyz(p,y+height),.045,.042)
            if c is not None:
                d=norm(p-a); n=(-d[1],0,d[0]); q=[xyz(a,yy-.10),xyz(p,y-.10),xyz(p,y+height),xyz(a,yy+height)]
                c.face('physics',q,normal=n);c.face('physics',q,normal=-np.array(n))

def cow(m,o):
    b='pv_bronze'; p='pv_patina'; dark='pv_detail'; horn='pv_horn'
    def l(mat,at,s,t=0):ell(m,mat,shift(o,at),s,t)
    def t(mat,pts,rs):tube(m,mat,[shift(o,p) for p in pts],rs)
    l(b,(0,1.28,-.20),(.51,.55,1.08));l(b,(0,1.30,.35),(.52,.56,.54));l(b,(0,1.28,-.96),(.43,.48,.43));l(b,(0,1.60,.63),(.32,.65,.40),.33)
    l(b,(.035,2.10,.85),(.285,.43,.30),.36);l(b,(.045,1.96,1.08),(.238,.243,.276),.53);l(p,(.048,1.91,1.23),(.233,.158,.144),.44)
    l(b,(0,.88,-.60),(.24,.13,.34))
    for s in (-1,1):
        for z in (-.88,.45):
            back=z<0; pts=[(s*.32,1.25,z),(s*.34,.84,z-.07 if back else z),(s*.32,.54,z-.17 if back else z-.025),(s*.31,.23,z-.04),(s*.31,.09,z+.04)]
            t(b,pts,[.172 if back else .138,.105,.072,.058,.068]);l(dark,(s*.31,.082,z+.08),(.078,.082,.123))
        l(dark,(.05+s*.102,1.945,1.35),(.038,.033,.022));l(dark,(.035+s*.242,2.205,1.00),(.042,.035,.037))
        l(b,(.035+s*.355,2.235,.83),(.174,.06,.102),-.23)
        t(horn,[(.035+s*.191,2.36,.78),(.035+s*.288,2.35,.815),(.035+s*.375,2.395,.83),(.035+s*.405,2.47,.819)],[.067,.05,.034,.006])
        for z in (-.57,-.71):l(b,(s*.105,.767,z),(.027,.092,.031))
    t(b,[(0,1.51,-1.26),(.04,1.26,-1.39),(.13,1.02,-1.35),(.17,.78,-1.30)],[.062,.04,.033,.026]);l(dark,(.17,.75,-1.29),(.054,.12,.055))

def person(m,o,kind,scale=1.):
    b='pv_bronze';d='pv_detail'
    def pt(p):return shift(o,[x*scale for x in p])
    def l(mat,at,shape,tilt=0):ell(m,mat,pt(at),tuple(a*scale for a in shape),tilt,n=12,k=8)
    def t(mat,pts,rr):tube(m,mat,list(map(pt,pts)),[r*scale for r in rr],n=9)
    lean=.07 if kind=='pasiego' else .14 if kind=='segador' else -.04
    l(b,(lean,1.20,0),(.25,.41,.144),.10);l(b,(lean,1.57,.035),(.100,.15,.101));l(b,(lean,1.72,.035),(.13,.15,.121),.10)
    l(b,(lean,1.70,.137),(.042,.048,.039));l(b,(lean,1.82,.015),(.135,.062,.123))
    if kind=='labradora':
        t(b,[(0,.46,0),(lean,.74,0),(lean,1.13,0)],[.25,.225,.158]);l(b,(lean,1.75,-.078),(.125,.17,.068))
    for s in (-1,1):
        t(b,[(s*.14,.88,0),(s*.13,.53,.055 if s==1 else -.03),(s*.14,.15,.01)],[.132,.088,.061]);l(d,(s*.14,.09,.08),(.075,.08,.157))
        t(b,[(lean+s*.22,1.43,0),(lean+s*.31,1.15,.11),(lean+s*.29,1.36,.24)],[.103,.078,.054]);l(b,(lean+s*.29,1.37,.25),(.060,.082,.059))
    if kind=='pasiego':
        l(b,(lean,1.49,-.23),(.36,.40,.24),-.20)
        for j in range(5):
            t(d,[(-.24+j*.12,1.27,-.38),(-.26+j*.13,1.59,-.44),(-.18+j*.09,1.81,-.35)],[.022,.019,.013])
    x=lean+(.29 if kind=='labradora' else -.29)
    t(d,[(x-.18,.07,.37),(x,1.37,.25),(x+.095,1.81 if kind!='pasiego' else 2.00,.23)],[.022,.022,.018])

def trace(points):
    # Detail orthophoto: E432165/N4811710 top left, 6 px/m.
    return [(x/6-3027,z/6+730) for x,z in points]

def monument(m,c,ped):
    raw=next(Polygon(p['pts']) for p in D['paths'] if p['id']==1385389609)
    floor=raw.difference(ped.buffer(.17))
    surface(m,c,floor,lambda q:g(q)+.11,'pv_setts',.85)
    x,z=D['monument'];z+=.3;base=g((x,z))+.09
    def bx(name,x,y,z,w,h,d,col=True):
        m.box_outward(name,(x,y,z),(w,h,d));
        if col:c.box_outward('physics',(x,y,z),(w,h,d))
    bx('pv_plinth',x,base+.39,z,1.41,.79,2.42)
    dst=z+1.219; q=[(x-.45,base+.30,dst),(x+.45,base+.30,dst),(x+.45,base+.65,dst),(x-.45,base+.65,dst)]
    m.face('pv_plaque',q,[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
    cow(m,(x,base+.79,z))
    for dx,zd,people in [(-6.10,-4.1,[(0,'pasiego',1.02)]),(5.8,-4.55,[(-.42,'segador',.99),(.4,'labradora',.95)])]:
        q=(x+dx,z+zd); b=g(q)
        bx('pv_brick',*xyz(q,b+.35),2.15,.79,1.12)
        bx('pv_plinth',*xyz(q,b+.80),2.25,.14,1.22)
        for px,k,s in people:person(m,(q[0]+px,b+.87,q[1]),k,s)
    for dx,dz in [(-5.85,-1.28),(5.75,-1.33)]:
        xx,zz=x+dx,z+dz;y=g((xx,zz))
        bx('pv_brick',xx,y+.45,zz,3.24,.94,.51)
        bx('pv_plinth',xx,y+.47,zz+.273,2.37,.68,.06,False)
        for i in range(3):ell(m,'pv_brick',(xx-.69+i*.67,y+.48,zz+.31),(.31,.205,.036),n=12,k=6)
    # Keep the mapped footway fork and its collision; attach benches off it.
    for dx,dz in [(-5.55,1.56),(5.4,.95)]: bench(m,c,x+dx,z+dz,0.,'pv_bench')

def bench(m,c,x,z,ang,mat='pv_wood'):
    y=g((x,z)); co,si=math.cos(ang),math.sin(ang)
    def pt(a,h,b):return (x+co*a+si*b,y+h,z-si*a+co*b)
    for s in (-1,1):
        m.box('pv_iron',pt(s*.72,.24,0),(.08,.48,.47),ang);m.beam('pv_iron',pt(s*.73,.21,-.22),pt(s*.73,.97,-.25),.062)
    for d in [-.145,-.05,.045,.14]:m.box(mat,pt(0,.49,d),(1.95,.07,.075),ang)
    for h in [.67,.79,.90]:m.box(mat,pt(0,h,-.234),(1.95,.085,.048),ang)
    if c is not None:c.box('physics',pt(0,.25,0),(1.92,.51,.45),ang)

def skate(m,c,ped):
    outer=FEATURES['299711844'].difference(ped.buffer(.18))
    bowl=Polygon(trace([(234,244),(255,222),(280,234),(338,229),(383,214),(391,233),(373,249),(389,265),(371,279),(387,296),(405,350),(391,373),(371,369),(349,316),(333,307),(312,321),(307,343),(283,354),(262,344),(269,322),(268,297),(254,286),(240,287),(236,271)])).buffer(2.4).buffer(-2.4)
    dst=bowl.boundary
    bumps=[(-2975,774.5,3.15,.80),(-2980.2,785.8,3.1,.74),(-2969.6,788.1,2.4,.58),(-2966.0,772.5,1.65,.37)]
    ramps=[(-2977.6,800.4,3.6,2.95,.56),(-2967.4,800.0,3.25,2.4,.72),(-2961.0,797.8,1.65,3.8,.48)]
    def top(q):
        P=Point(q)
        base=g(q)+.22
        if bowl.covers(P):
            d=min(1.,P.distance(dst)/2.7); base+=(1-d)**2*.92
            return base+max([0]+[h*max(0,1-((q[0]-x)**2+(q[1]-z)**2)/r**2)**1.8 for x,z,r,h in bumps])
        d=P.distance(dst); w=min(1,d/4.4);base+=.92*(1-w)**1.2
        bump=0
        for x,z,rx,rz,h in ramps:
            dx,dz=abs(q[0]-x)/rx,abs(q[1]-z)/rz
            bump=max(bump,h*max(0,min(1,2.15*(1-dx)))*max(0,min(1,1.6*(1-dz))))
        # Native approach stays flush; only the park's sport equipment acquires height.
        bump*=min(1,outer.boundary.distance(P)/1.45)
        return base+bump
    def finish(q):
        pt=Point(q)
        if not bowl.covers(pt):return 'pv_blue_hi'
        return 'pv_paint' if dst.distance(pt)<2.4 or any((q[0]-x)**2+(q[1]-z)**2<r*r for x,z,r,h in bumps) else 'pv_blue'
    surface(m,c,outer,top,finish,.48)
    n=math.ceil(dst.length/.48); pts=[dst.interpolate(i/n,normalized=True).coords[0] for i in range(n+1)]
    for a,b in zip(pts,pts[1:]):m.beam('pv_lip',xyz(a,top(a)+.012),xyz(b,top(b)+.012),.060,.043)
    for x,z in [(-2987.7,804.5),(-2955.5,801.2),(-2990.1,768.8),(-2962.1,763.4)]:
        y=g((x,z));m.cylinder('pv_iron',(x,y,z),.066,4.3,10);m.box_outward('pv_iron',(x+.18,y+4.33,z),(.42,.11,.17))

def water(m,c,roads,ped):
    poly=FEATURES['1385389605'].difference(roads.buffer(.55)).difference(ped.buffer(.34)); assert poly.area>150
    for p in forms(poly):
        if p.area<2:continue
        bed=p.buffer(-.51)
        if bed.is_empty:continue
        def wet(q):return g(q)+.07
        surface(m,None,bed,wet,'pv_wet',.85)
        # Stone channel caps and railings outside the water and clear of the original walkways.
        surface(m,None,p.difference(bed),lambda q:g(q)+.19,'pv_brick',.52)
        allowed=p.buffer(-.26).exterior.difference(ped.buffer(.23)).difference(roads.buffer(.78)); lines=list(allowed.geoms) if hasattr(allowed,'geoms') else [allowed]
        for e in lines:
            if isinstance(e,LineString) and e.length>1.25:railing(m,c,e.coords,.78)
    x,z=trace([(1652,195)])[0];q=np.array([x,z]);y=g(q);
    rock=[(-.86,0,.35),(0,.9,0),(1.04,0,.18),(-1.00,.24,-.55),(.35,.40,-.47),(-.43,1.52,.01)]
    for xx,yy,zz in rock:ell(m,'pv_brick',(x+xx,y+yy+.14,z+zz),(.69,.68,.57),n=10,k=7)
    c.box_outward('physics',(x,y+.60,z),(1.98,1.20,1.0));
    for xx in np.linspace(-.45,.45,7):m.beam('pv_iron',(x+xx,y+.19,z+.48),(x+xx,y+1.03,z+.48),.031)
    m.box_outward('pv_black',(x,y+.58,z+.445),(1.06,.91,.035))
    for dx,dz in [(-2.9,-.82),(-2.22,-1.05),(1.,-1.20)]:
        ell(m,'pv_leaf',(x+dx,g((x+dx,z+dz))+.65,z+dz),(.72,.73,.62),n=12,k=8)

def vegetation(allow,avoid):
    # Tree stays where it stands in the PNOA where possible; additional park trees in bands.
    items=[]; chunks={}
    paths=[LineString(p['pts']) for p in D['paths'] if str(p['id']) in D['existing'] and len(p['pts'])>=2]
    def add(i,k,x,z,a,s):
        items.append(dict(id=i,asset_id=k,pos_xz=[round(x,3),round(z,3)],rot_deg=round(a,2),scale=round(s,3),snap_to_ground=True,is_building=True))
    tree_clear=union_all([avoid.buffer(3.3),*[p.buffer(4.8) for p in paths]])
    occupy=[]; x0,z0,x1,z1=PARK.bounds
    for x in np.arange(x0+8,x1,12.3):
        for z in np.arange(z0+5,z1,12.0):
            a,b=np.array((x,z))+RNG.uniform(-5.4,5.4,2)
            if not contains_xy(allow,a,b) or contains_xy(tree_clear,a,b):continue
            band=(.34+.22*math.sin(a/37+b/23)+.14*math.sin(a/16-b/38))
            commercial_edge=b<660 or (a<-3240 and b>680) or (-2880<a<-2800 and 750<b<790)
            if RNG.random()>(.56 if commercial_edge else band) or any((a-u)**2+(b-v)**2 < 5.8**2 for u,v in occupy):continue
            occupy.append((a,b)); mode=RNG.random();add(f'vaca_arbol_{len(occupy):03d}','arbol_pereda' if mode<.61 else 'castano_copa_extensa',a,b,RNG.uniform(0,360),RNG.uniform(.61,1.15))
    def is_free(x,z):return contains_xy(allow,x,z) and not contains_xy(avoid,x,z)
    for line in sorted(paths,key=lambda a:-a.length):
        if line.length<55:continue
        for p in np.arange(13,line.length-10,26):
            at=line.interpolate(p); q=np.array(at.coords[0]); t=np.array(line.interpolate(p+1).coords[0])-q
            n=norm((t[1],-t[0]));a,b=q+n*2.95
            if not is_free(a,b):continue
            if any((a-v['pos_xz'][0])**2+(b-v['pos_xz'][1])**2<8.5**2 for v in items):continue
            i=len(items)
            add(f'vaca_farola_{i:03d}','farola_parque_seta',a,b,0,.96)
            if i%4==0:
                a,b=q-n*3.25
                if is_free(a,b):add(f'vaca_banco_{i:03d}','banco_rural_tablon',a,b,-math.degrees(math.atan2(t[1],t[0])),1.)
    # Keep the monument framed by the documented trees, without moving the footway.
    for i,(x,z,scale) in enumerate([(-2873,764.2,1.08),(-2858.9,763.55,.92),(-2853.1,766.7,.86),(-2753.3,750.2,1.08),(-2765.8,753.6,.94),(-2784.6,759.0,1.05)]):
        if contains_xy(allow,x,z):add(f'vaca_arbol_marco_{i}','arbol_pereda',x,z,30+i*57,scale)
    print('mobiliario/arbolado',len(items))
    return items

def collision_check(pairs,roads,marks):
    for name,m,c,o in pairs:
        for label,obj in [('visible',m),('colisión',c)]:
            polygons=[]
            for mat,raw in obj.b.items():
                for t in np.array(raw).reshape(-1,3,8)[:,:,[0,2]]:
                    p=Polygon(t)
                    if p.area>1e-7:polygons.append(p)
                    elif np.ptp(t,axis=0).max()>.005:polygons.append(LineString(t))
            if not polygons:continue
            fp=union_all(polygons); a,b=fp.distance(roads),fp.distance(marks)
            print(name,label,'GTAR',round(a,3),'marcas',round(b,3));assert min(a,b)>.25

def main():
    live=[]
    for x in [21,22,23,24]:
        live.append(native(f'c_{x}_10'))
    roads,marks,ped=(union_all([f[i] for f in live]) for i in range(3)); forbidden=union_all([roads.buffer(2),ped.buffer(1.7)])
    pairs=[]
    for label,fn,args,o in [
        ('monumento',monument,[ped],D['monument']),
        ('skate',skate,[ped],(-2974,782)),
        ('fuente',water,[roads,ped],(-2765,767)),
    ]:
        m,c=Mesh(),Mesh();fn(m,c,*args);pairs.append((label,m,c,o))
    collision_check(pairs,roads,marks)
    store=ROOT/ASSETS;store.mkdir(parents=True,exist_ok=True); images=textured()
    items=[];models={}
    for label,m,c,o in pairs:
        aid='vaca_'+label; col=aid+'_colision';models.update({aid:f'{ASSETS}/{aid}.glb',col:f'{ASSETS}/{col}.glb'})
        for mesh,model,tex in [(m,aid,images),(c,col,{})]:
            for k,raw in mesh.b.items():mesh.b[k]=[(x-o[0],y,z-o[1],*args) for x,y,z,*args in raw]
            glb(store/f'{model}.glb',mesh,tex,'Parque del Doctor Morales: '+model)
        items.append(dict(id=aid,asset_id=aid,pos_xz=list(o),snap_to_ground=False,is_building=True,collision_asset_id=col,collision_layer=4))
    avoid=union_all([Point(D['monument']).buffer(12),FEATURES['299711844'].buffer(5),FEATURES['1385389605'].buffer(3),FEATURES['1385389621'].buffer(2),FEATURES['1385389625'].buffer(2)])
    items+=vegetation(PARK.buffer(-2.2).difference(forbidden),avoid)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    def save(p,d,ind=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=ind)+'\n')
    save(zone/'zona.json',dict(id=ZONE,nombre='Parque del Doctor Morales (La Vaca)',activa=True,version=1));save(zone/'objetos.json',dict(items=items),1)
    cat=ROOT/'assets/biblioteca/catalogo/indice.json'; d=json.loads(cat.read_text());d['recursos']['modelos'].update(models);save(cat,d,1)
    idx=ROOT/'assets/mapa/indice_zonas.json'; d=json.loads(idx.read_text());
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(idx,d)
if __name__=='__main__':main()
