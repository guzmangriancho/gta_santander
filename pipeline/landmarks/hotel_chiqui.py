"""Hotel Chiqui and the public seafront lookout, models only. See docs/HOTEL_CHIQUI.md."""
import argparse
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.ops import nearest_points
from shapely.geometry import LineString, MultiPoint, Point, Polygon, box
from shapely.geometry.polygon import orient

from bolera_mateo import save
from hernan_cortes import ROOT, SIDEWALK, WORLD, center, ground, read
from mortera_iglesia import Mesh, MATS, glb, norm
from parque_vaca import ell, forms, native, surface

C, REF = 'c_31_16', '6447801VP3164E'
ZONE = 'sardinero/hotel_chiqui'
ASSET = f'assets/biblioteca/local/{ZONE}/modelos'
O = np.array([1078.5, -2121.8]); a,b = np.array([.765,.644])/np.hypot(.765,.644)
R = np.array([[a,b],[-b,a]])
ROW = next(q for q in read(WORLD/C/'buildings_and_pois.json')['buildings'] if q['ref_catastro']==REF)

def local(p):
    return Polygon((np.asarray(p.exterior.coords)-O)@R,[(np.asarray(r.coords)-O)@R for r in p.interiors])

PARTS = {int(p['part_id'].split('part')[1]):local(Polygon(np.asarray(p['outer_ring_local'])+center(C))) for p in ROW['parts'] if not p['is_ground_or_courtyard']}
EXACT = tuple(sorted(PARTS))
NATIVE = [native(k) for k in (C,'c_31_17') if (WORLD/k/'roads_mesh.bin').exists()]
ROAD = union_all([local(p) for n in NATIVE for p in forms(n[0])])
WALK = union_all([local(p) for n in NATIVE for p in forms(n[2])])

MATS.update({'chq_'+k:(v,r,me,'chq_'+t if t else None) for k,v,r,me,t in [
    ('cream','e7e4db',.86,0,None),('white','f7f2e7',.83,0,None),('shadow','bfbdab',.91,0,None),
    ('sill','b7b5a6',.83,0,None),('glass','566d7e',.37,.25,None),('glass_light','7498ad',.42,.22,None),
    ('blue','375d74',.71,.07,None),('roof','49525d',.91,.04,'slate'),('roof2','545d66',.88,.07,'slate'),
    ('ridge','585e64',.84,.11,None),('stone','c4bbaa',.95,0,'stone'),('lightstone','ddd2bc',.95,0,'stone'),
    ('tile','c6bfb2',.92,0,'tile'),('tile_dark','a5a39e',.95,0,'tile'),('band','d8c5af',.9,0,None),
    ('iron','294653',.78,.30,None),('water','548d94',.26,.22,None),('wood','8c7153',.88,0,None),
    ('sign','ffffff',.91,0,'sign'),('leaf','60733e',.98,0,None),('leaf2','778451',.97,0,None),('bark','675b49',.99,0,None),
    ('bronze','5a675e',.73,.35,None),('cloth','eee1c7',.96,0,None)]})

def tex():
    rng = np.random.default_rng(8215); out={}
    for key,cols,rows,color,grout in [('slate',8,20,223,181),('tile',8,8,224,188),('stone',6,10,209,152)]:
        im=Image.new('L',(384,384),grout); d=ImageDraw.Draw(im)
        for j in range(rows):
            for i in range(-1,cols+1):
                x=int(384*(i-(j%2)*.5)/cols); y=int(j*384/rows)
                d.rectangle((x+1,y+1,x+384//cols-1,y+384//rows-1),fill=int(rng.integers(color-12,color+8)))
        out['chq_'+key]=Image.fromarray(np.uint8(np.clip(np.asarray(im)+rng.normal(0,6,(384,384)),0,255))).convert('RGB')
    im=Image.new('RGB',(1024,128),'#e6e1d6'); d=ImageDraw.Draw(im)
    d.text((512,63),'P A N O R A M A',anchor='mm',fill='#4e554e',font=ImageFont.truetype('DejaVuSans.ttf',76))
    out['chq_sign']=im
    return out


def world(q): return O+R@np.asarray(q)
def g(q): return ground(*world(q))
def traced(points): return (np.array([1052,-2200])+np.asarray(points)/6-O)@R

def value(h,q): return h(q) if callable(h) else h

class Model:
    def __init__(self): self.m,self.c=Mesh(),Mesh()
    def edge(self,k,A,B,lo,hi,n,col=False):
        x,z=A; u,w=B
        pts=[(x,value(lo,A),z),(u,value(lo,B),w),(u,value(hi,B),w),(x,value(hi,A),z)]
        self.m.face('chq_'+k,pts,normal=(n[0],0,n[1]))
        if col:self.c.face('physics',pts,normal=(n[0],0,n[1]))
    def floor(self,k,p,h,col=False,step=1.5):
        if callable(h):surface(self.m,self.c if col else None,p,h,'chq_'+k,step)
        else:
            for q in forms(p):
                self.m.polygon('chq_'+k,q,h)
                if col:self.c.polygon('physics',q,h)
    def shell(self,p,lo,hi,k,top,col=True):
        for q in forms(p):
            for ring in (orient(q).exterior,*orient(q).interiors):
                for A,B in zip(ring.coords,ring.coords[1:]):
                    d=np.asarray(B)-A; n=norm((d[1],-d[0])); self.edge(k,A,B,lo,hi,n,col)
        if top:self.floor(top,p,hi,col)
    def cube(self,k,at,s,col=False):
        self.m.box_outward('chq_'+k,at,s)
        if col:self.c.box_outward('physics',at,s)
    def beam(self,k,A,B,w,d=None,col=False):
        self.m.beam('chq_'+k,A,B,w,d)
        if col:self.c.beam('physics',A,B,w,d)
    def write(self,name,images,clearance):
        for label,mesh in [(name,self.m),(name+'_col',self.c)]:
            near=1.e5
            for key,verts in mesh.b.items():
                for tri in np.asarray(verts).reshape(-1,3,8)[:,:,:3]:
                    near=min(near,MultiPoint(tri[:,[0,2]]).convex_hull.distance(ROAD))
                for i,(x,y,z,nx,ny,nz,u,v) in enumerate(verts):
                    X,Z=R@[x,z]; NX,NZ=R@[nx,nz]; verts[i]=(X,y,Z,NX,ny,NZ,u,v)
            if near<clearance: raise ValueError((label,'GTAR clearance',near))
            print(label,'GTAR clearance',round(near,3),'m')
            glb(ROOT/ASSET/(label+'.glb'),mesh,images if mesh is self.m else {},label)


def pitched(m,p,bounds,eave,rise,along='x'):
    # Four pitch planes meet at a ridge; no broad flat caps behind the eaves.
    x0,z0,x1,z1=bounds
    if along=='x':
        c=(z0+z1)/2; h=min((z1-z0)/2,(x1-x0)/2-.015); r0=x0+h; r1=x1-h
        sectors=[([(x0,z0),(x1,z0),(r1,c),(r0,c)],lambda q:eave+rise*(q[1]-z0)/h),
            ([(x0,z1),(r0,c),(r1,c),(x1,z1)],lambda q:eave+rise*(z1-q[1])/h),
            ([(x0,z0),(r0,c),(x0,z1)],lambda q:eave+rise*(q[0]-x0)/h),
            ([(x1,z0),(x1,z1),(r1,c)],lambda q:eave+rise*(x1-q[0])/h)]
    else:
        c=(x0+x1)/2; h=min((x1-x0)/2,(z1-z0)/2-.015); r0=z0+h; r1=z1-h
        sectors=[([(x0,z0),(c,r0),(c,r1),(x0,z1)],lambda q:eave+rise*(q[0]-x0)/(c-x0)),
            ([(x1,z0),(x1,z1),(c,r1),(c,r0)],lambda q:eave+rise*(x1-q[0])/(x1-c)),
            ([(x0,z0),(x1,z0),(c,r0)],lambda q:eave+rise*(q[1]-z0)/h),
            ([(x0,z1),(c,r1),(x1,z1)],lambda q:eave+rise*(z1-q[1])/h)]
    for i,(polygon,plane) in enumerate(sectors):
        q=p.intersection(Polygon(polygon));m.floor('roof' if i in (0,2) else 'roof2',q,plane,True,1.9)
    # The roof's closed underside is visible from the promenade.
    for f in forms(p):
        for hole_free in constrained_delaunay_triangles(f).geoms:
            m.m.face('chq_white',[(x,eave-.21,z) for x,z in list(hole_free.exterior.coords)[:3]],normal=(0,-1,0))
    if along=='x':m.beam('ridge',(r0,eave+rise+.04,c),(r1,eave+rise+.04,c),.14,.10)
    else:m.beam('ridge',(c,eave+rise+.04,r0),(c,eave+rise+.04,r1),.14,.10)
    for q in forms(p):
        for A,B in zip(orient(q).exterior.coords,orient(q).exterior.coords[1:]):
            d=np.asarray(B)-A
            if abs(d[0])<.006 or abs(d[1])<.006:
                mid=Point((np.asarray(A)+B)/2)
                if box(x0+.05,z0+.05,x1-.05,z1-.05).covers(mid): continue
                m.edge('ridge',A,B,eave-.25,eave+.018,norm((d[1],-d[0])))


def dormer(m,x,z,sign,base):
    # Small glazed dormer with a roof sloping into the real mansard.
    d=1.55; B=z+sign*1.24
    m.cube('cream',(x,base+.44,z),(2.22,1.03,1.26))
    for i in [-.62,0,.62]:m.cube('glass',(x+i,base+.52,z+sign*.639),(.48,.53,.05))
    for s in [-1,1]:
        pts=[(x,base+1.43,B),(x+s*1.17,base+.97,B),(x+s*1.17,base+1.09,z-sign*d),(x,base+1.43,z-sign*d)]
        m.m.face('chq_roof',pts,normal=(s*.26,1,0))
    m.m.face('chq_cream',[(x-1.08,base+.91,B),(x+1.08,base+.91,B),(x,base+1.42,B)],normal=(0,0,sign))


def hotel():
    m=Model()
    high=union_all([p for i,p in PARTS.items() if ROW['parts'][i-1]['height_m']>=14]).buffer(.025,join_style=2)
    whole=union_all(list(PARTS.values())).buffer(.026,join_style=2)
    base=whole.difference(high)
    shoulder=union_all([PARTS[i] for i in (8,14,15,16,20,21,25)]).difference(PARTS[9].buffer(.012))
    tall=high.difference(shoulder)
    m.shell(tall,lambda q:min(g(q)-.26,5.13),23.03,'cream',None)
    m.shell(shoulder,lambda q:min(g(q)-.26,5.13),21.72,'cream','roof2')
    # Terrace restaurant and hotel lobby share the ground floor, not the public plaza.
    m.shell(base,lambda q:min(g(q)-.30,4.98),9.58,'glass_light','tile')
    for p in forms(base):
        ring=orient(p).exterior
        for A,B in zip(ring.coords,ring.coords[1:]):
            q=np.asarray(B)-A; l=np.linalg.norm(q)
            if l<.85 or high.buffer(.08).covers(Point((np.asarray(A)+B)/2)): continue
            n=norm((q[1],-q[0])); a0=np.asarray(A)+n*.031; b0=np.asarray(B)+n*.031
            m.edge('stone',a0,b0,lambda a:min(g(a)-.18,5.0),7.02,n)
            m.edge('white',a0,b0,8.97,9.65,n)
            for t in np.linspace(.04,.96,max(3,round(l/1.35))):
                x,z=np.asarray(A)+t*q+n*.046;m.cube('white',(x,8.02,z),(.095,2.13,.095))
    # The two balcony wings seen from García Lago, the blue end bay and the glazed stair core.
    for x0,x1 in [(0.15,25.9),(44.45,62.05),(62.15,71.05)]:
        z=12.72 if x1<30 or x0<61 else 14.66
        for k in range(5):
            y=10.4+k*2.43
            m.cube('shadow',((x0+x1)/2,y+1.03,z+.035),(x1-x0,1.56,.075))
            for x in np.linspace(x0+1.26,x1-1.26,max(3,round((x1-x0)/2.78))):
                m.cube('glass',(x,y+.98,z+.12),(1.62,1.42,.065))
                m.cube('white',(x,y+.98,z+.16),(.064,1.46,.077))
                for xx in (x-1.12,x+1.12):m.cube('white',(xx,y+1.01,z+.36),(.20,1.93,.63))
            for dz in (.35,.66):m.cube('white',((x0+x1)/2,y-.08 if dz<.4 else y+.53,z+dz),(x1-x0,.19 if dz<.4 else .10,.68 if dz<.4 else .082))
            for x in np.arange(x0+.14,x1-.02,.21):m.cube('white',(x,y+.25,z+.655),(.044,.56,.049))
    for p in forms(tall):
        for A,B in zip(orient(p).exterior.coords,orient(p).exterior.coords[1:]):
            v=np.asarray(B)-A;L=np.linalg.norm(v)
            if L<1.15: continue
            n=norm((v[1],-v[0])); a0=np.asarray(A)+n*.019; b0=np.asarray(B)+n*.019
            for y,h in [(10.0,.19),(22.39,.21),(22.65,.19),(22.91,.21)]:m.edge('white',a0,b0,y,y+h,n)
            if n[1]>.76 and 7.0<A[1]<15.0 and 7.0<B[1]<15.0:continue
            if 25.6<min(A[0],B[0]) and max(A[0],B[0])<45.0 and min(A[1],B[1])>12.0:continue
            for t in np.linspace(.11,.89,max(1,round(L/3.35))):
                h0=np.asarray(A)+v*t; span=v/L*min(.69,L*.25); u=h0-span+n*.044;w=h0+span+n*.044
                for y in [11.66,14.08,16.50,18.91,21.32]:m.edge('glass',u,w,y,y+1.13,n)
    for x in [-2.57,-1.17]:
        m.cube('blue',(x,15.86,12.49),(1.31,13.51,.18))
        for y in np.arange(10.4,22.0,2.43):m.cube('glass_light',(x,y+.58,12.59),(1.02,1.23,.047))
    for x,side in [(26.39,-1),(43.98,1)]:
        for z in np.arange(14.01,27.0,2.59):
            if side<0 and z>23:continue
            m.cube('glass_light',(x+side*.035,16.18,z),(.052,11.38,1.52))
            for y in np.arange(11.0,21.8,1.09):m.cube('white',(x+side*.065,y,z),(.09,.055,1.56))
    for x in np.arange(30.95,39.45,1.9):
        for y in [11.42,13.80,16.22,18.65,21.05]:
            m.cube('glass_light',(x,y+.52,36.094),(1.13,1.20,.081))
    for p in forms(shoulder):
        for A,B in zip(orient(p).exterior.coords,orient(p).exterior.coords[1:]):
            v=np.asarray(B)-A;L=np.linalg.norm(v); n=norm((v[1],-v[0]))
            if L < .72 or tall.buffer(.07).covers(Point((np.asarray(A)+B)*.5)):continue
            for y in (10.14,21.46):m.edge('white',np.asarray(A)+n*.022,np.asarray(B)+n*.022,y,y+.14,n)
            for t in np.linspace(.18,.82,max(1,round(L/1.96))):
                a0=np.asarray(A)+t*v+n*.039; delta=norm(v)*min(.45,L*.25)
                for y in (11.32,13.75,16.18,18.61,20.42):m.edge('glass_light',a0-delta,a0+delta,y,y+.95,n)


    # Restaurant awning and low coastal stone garden retaining wall are attached to the exterior.
    m.shell(box(2.0,27.10,23.9,29.45),8.73,9.02,'cloth','cloth')
    m.cube('white',(15.25,9.66,33.10),(18.05,.58,.29))
    m.m.face('chq_sign',[(6.4,9.39,33.25),(24.1,9.39,33.25),(24.1,9.93,33.25),(6.4,9.93,33.25)],[(0,1),(1,1),(1,0),(0,0)],normal=(0,0,1))
    for x in (2.35,12.98,23.41):m.cube('white',(x,7.37,29.09),(.13,2.95,.14),True)
    for x in (7.84,11.95,16.06,20.17,24.28):
        m.shell(box(x-.95,33.14,x+.95,34.63),9.08,lambda q:9.42-(q[1]-33.14)*.18,'cloth','cloth',False)

    # Reported terrace pool is private, narrow and on the low seaward roof.
    water=Polygon(traced([(557,313),(581,321),(535,397),(510,390)])).intersection(PARTS[12].buffer(-.55))
    m.floor('white',water.buffer(.36),9.615);m.floor('water',water,9.638)
    for points in [[(527,413),(542,402)],[(537,419),(552,408)]]:
        A,B=traced(points); p=LineString([A,B]).buffer(.43,cap_style=3).intersection(PARTS[12].buffer(-.4));m.shell(p,9.62,9.78,'cloth','cloth',False)
    # Hotel's own frontage: low planters stop short of the native access aisle.
    planting=LineString(traced([(246,571),(274,621),(317,643),(372,608),(426,568),(475,523),(528,480),(578,425),(610,363)])).difference(ROAD.buffer(.9)).difference(whole.buffer(.38))
    rng=np.random.default_rng(128)
    segments=[planting] if planting.geom_type=='LineString' else planting.geoms
    for line in segments:
        for dist in np.arange(1,line.length-1,1.35):
            q=line.interpolate(dist);x,z=q.x,q.y;y=g((x,z));
            if path_at(ROAD,x,z)<1.02 or path_at(WALK,x,z)<.76:continue
            ell(m.m,'chq_leaf2' if int(dist)%4 else 'chq_leaf',(x,y+.48,z),(.60,.53+rng.uniform(0,.2),.55),n=8,k=5)
    # Street wall, cornice and roofs for all sides of the one building mesh.
    west=(-3.83,1.83,72.48,15.04)
    pitched(m,box(*west),west,23.16,2.54)
    tip=(26.10,9.65,44.46,36.53)
    pitched(m,box(*tip),tip,23.17,4.62,'z')
    for x in (1.3,10.1,17.35,24.20,48.19,54.91,61.65,68.33):
        dormer(m,x,12.82,1,23.37)
    for x in (3.2,11.3,20.04,27.45,44.87,52.89,61.63,68.02):
        dormer(m,x,3.06,-1,23.27)
    for i,(x,z) in enumerate([(4,6.12),(14.2,6.12),(21.5,5.4),(30.65,12.15),(41.48,14.04),(48.4,6.1),(56.3,5.8),(64.96,6.29)]):
        y=25.12 if i not in (3,4) else 25.54
        m.cube('cream',(x,y,z),(.63,2.06,.57));m.cube('ridge',(x,y+1.01,z),(.88,.18,.80))
    return m


def path_at(poly,x,z): return poly.distance(Point(x,z))

def lookout():
    m=Model()
    # PNOA trace of the rounded, seaward slab and the low retaining wall beneath it.
    outer_px=[(788,133),(801,220),(814,280),(832,314),(860,332),(896,346),(927,363),(946,387),
        (956,415),(956,442),(947,468),(934,490),(918,505),(898,519),(874,526),(843,527),(820,529),
        (798,536),(774,552),(729,590),(674,633),(617,680),(588,704),(558,730)]
    edge=LineString(traced(outer_px)); inner=traced([(547,655),(632,580),(701,528),(743,470),(764,388),(767,302),(765,223),(759,144)])
    slab=Polygon([*edge.coords,*inner]).buffer(0).difference(ROAD.buffer(.35))
    # Fit to native promenade at the landward join, but keep the seaward dais level.
    join=WALK.intersection(slab.buffer(2.5))
    def deck(q):
        pt=Point(q); dist=join.distance(pt); ideal=max(g(q)+.075,5.07)
        if dist>=4.3:return ideal
        match=nearest_points(join,pt)[0]
        native_y=g((match.x,match.y))+SIDEWALK-.008
        blend=np.clip(dist/4.3,0,1);return native_y*(1-blend)+ideal*blend
    field=slab.difference(WALK.buffer(.008))
    radial=Polygon(traced([(834,392),(868,369),(907,379),(931,413),(928,456),(899,486),(858,486),(826,457),(822,422)])).intersection(field)
    m.floor('tile',field.difference(radial),deck,True,.7)
    m.floor('tile_dark',radial,lambda q:deck(q)+.004,True,.65)
    strip=radial.boundary.buffer(.15).intersection(field)
    m.floor('band',strip,lambda q:deck(q)+.022,False,.55)
    # Broad shallow three-step insert, not a barrier across the approach.
    dais0=Polygon(traced([(847,396),(866,386),(902,393),(918,415),(916,451),(895,471),(862,470),(839,451),(837,422)])).intersection(field)
    for i,(off,k) in enumerate([(0,'lightstone'),(.46,'tile'),(.93,'tile_dark')]):
        q=dais0.buffer(-off,join_style=2);m.shell(q,lambda v:deck(v)+i*.146-.014,lambda v:deck(v)+(i+1)*.146,'lightstone',k)
    # Paths on the original promenade remain, with railing only along traced sea wall.
    for A,B in zip(list(edge.coords)[1:],list(edge.coords)[2:]):
        A=np.asarray(A);B=np.asarray(B); v=B-A; N=norm((v[1],-v[0])); L=np.linalg.norm(v)
        if L<.1: continue
        Aa=A+N*.16; Bb=B+N*.16
        m.edge('stone',A,B,lambda q:min(g(q)-.38,1.28),deck,N,True)
        m.beam('lightstone',(*Aa[:1],deck(A)+.07,Aa[1]),(*Bb[:1],deck(B)+.07,Bb[1]),.28,.23,True)
        postes=max(1,round(L/2.4))
        for i in range(postes):
            t=(i+.11)/postes; P=A+v*t+N*.01;y=deck(P)
            m.cube('iron',(P[0],y+.45,P[1]),(.073,.92,.073),True)
            if (i==0 and (int(L)%3==0 or len(edge.coords)<8)):
                m.cube('lightstone',(P[0],y+.41,P[1]),(.30,.80,.30),True)
        for dy,th in [(.34,.040),(.59,.038),(.91,.063)]:
            m.beam('iron',(A[0],deck(A)+dy,A[1]),(B[0],deck(B)+dy,B[1]),th,th,False)
        # Continuous invisible face within the open railing, to prevent squeezing through.
        if not slab.buffer(.4).covers(Point((A+B)/2)):continue
        m.c.face('physics',[(A[0],deck(A)+.06,A[1]),(B[0],deck(B)+.06,B[1]),(B[0],deck(B)+.93,B[1]),(A[0],deck(A)+.93,A[1])],normal=(-N[0],0,-N[1]))
    # The linear stone object on the dais is simplified as a low public fixture.
    A,B=traced([(898,411),(890,456)])
    m.beam('lightstone',(A[0],deck(A)+.92,A[1]),(B[0],deck(B)+.92,B[1]),.96,.42,True)
    for t in [.16,.84]:
        x,z=A+(B-A)*t; m.cube('stone',(x,deck((x,z))+.72,z),(.58,.35,.65),True)
    # Planting outside the native pavement/parking, plus the stone/bust in the existing island.
    P=traced([(683,418)])[0]; x,z=P;y=g(P)
    m.shell(Point(*P).buffer(1.82,quad_segs=10),y-.05,y+.10,'lightstone','lightstone',False)
    m.cube('lightstone',(x,y+.87,z),(1.43,1.54,.78),True)
    m.cube('white',(x,y+1.64,z),(.97,.17,.69))
    ell(m.m,'chq_bronze',(x,y+1.88,z),(.37,.28,.26),n=12,k=7)
    ell(m.m,'chq_bronze',(x+.035,y+2.22,z),(.22,.30,.21),n=12,k=9)
    rng=np.random.default_rng(195)
    for P in traced([(755,489),(745,516),(700,566),(656,610),(606,653),(557,693),(509,736),(461,777),(406,822),(668,555),(612,604),(568,643),(514,688),(465,729),(423,763)]):
        if path_at(ROAD,*P)<.42 or path_at(WALK,*P)<.25: continue
        x,z=P;y=g(P); H=rng.uniform(4.3,5.6); dx=rng.uniform(-.34,.21);dz=rng.uniform(-.25,.4)
        m.beam('bark',(x,y-.02,z),(x+dx,y+H*.74,z+dz),.25,.26,True)
        for j in range(9):
            theta=j*2.399; r=rng.uniform(.55,1.65);qx=x+dx+np.cos(theta)*r;qz=z+dz+np.sin(theta)*r;qy=y+H*(.79+rng.random()*.19)
            m.beam('bark',(x,y+H*.53,z),(qx,qy,qz),.054)
            ell(m.m,'chq_leaf2' if j%3==0 else 'chq_leaf',(qx,qy,qz),(rng.uniform(.68,.92),rng.uniform(.62,.87),rng.uniform(.72,.95)),n=9,k=6)
    # Rock cut behind the hotel, only on the unused bank. Native path stays unmodified.
    bank=traced([(571,194),(601,163),(626,133),(657,101),(690,74),(726,40),(760,10)])
    rng=np.random.default_rng(320)
    for i,(A,B) in enumerate(zip(bank,bank[1:])):
        d=B-A; L=np.linalg.norm(d); n=norm((-d[1],d[0]))
        for j in range(int(L/.91)):
            P=A+d*((j+.4)/int(L/.91))+n*rng.uniform(.1,.85)
            if ROAD.distance(Point(P))<2.4 or WALK.distance(Point(P))<1.15:continue
            x,z=P;y=g(P);r=rng.uniform(.34,.80)
            ell(m.m,'chq_stone' if j%4 else 'chq_lightstone',(x,y+.09,z),(r,rng.uniform(.16,.35),.61),n=7,k=4)
    return m


def trim_native():
    mask=union_all(list(PARTS.values())).buffer(.035); path=WORLD/C/'buildings_mesh.bin'; data=path.read_bytes()
    assert struct.unpack_from('<4sII',data)==(b'GTAB',2,12); out=bytearray(data[:12]); i=12; removed={}
    for group in range(12):
        n,k=struct.unpack_from('<II',data,i);i+=8
        verts=np.frombuffer(data,'<f4',3*n,i).reshape(-1,3);raw=data[i:i+24*n];i+=24*n
        indices=np.frombuffer(data,'<i4',k,i).reshape(-1,3);i+=4*k
        xz=(verts[indices][:,:,[0,2]]+center(C)-O)@R
        kill=intersects_xy(mask,xz[:,:,0],xz[:,:,1]).all(1)
        if kill.any():removed[group]=int(kill.sum())
        keep=indices[~kill];out+=struct.pack('<II',n,keep.size)+raw+keep.tobytes()
    assert i==len(data) and removed in ({1:500,9:500,10:184},{}),removed
    path.write_bytes(out);print('GTAB: retired',removed)


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--trim-native',action='store_true'); opt=parser.parse_args()
    (ROOT/ASSET).mkdir(parents=True,exist_ok=True)
    names=['hotel_chiqui','chiqui_mirador']
    images=tex()
    hotel().write(names[0],images,.12); lookout().write(names[1],images,.12)
    if opt.trim_native:trim_native()
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    items=[]
    for key in names:
        q=dict(id=key,asset_id=key,pos_xz=O.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=key+'_col',collision_layer=4)
        if key==names[0]:q['ref_catastro']=REF
        items.append(q)
    save(site/'zona.json',dict(id=ZONE,nombre='Hotel Chiqui y mirador',activa=True,version=1));save(site/'objetos.json',dict(items=items))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p);d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for key in names for k in (key,key+'_col')});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=p.read_text()
    if REF not in s:p.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {\n','const CUSTOM_LANDMARK_PART_IDS := {\n'+''.join(f'\t"ES.SDGC.BU.{REF}_part{i}": true,\n' for i in EXACT),1))

if __name__=='__main__':main()
