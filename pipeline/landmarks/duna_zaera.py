"""Duna de Zaera, built geometry and immediate approaches. See docs/DUNA_ZAERA.md."""
from __future__ import annotations
import argparse, json, math

import numpy as np
from PIL import Image, ImageDraw
from shapely import union_all
from shapely.affinity import affine_transform
from shapely.geometry import Point, Polygon, box as rect
from shapely.strtree import STRtree

from hernan_cortes import ground
from los_reginas import save
from mortera_iglesia import MATS, Mesh, glb
from naves_gamazo import ROOT, CH, SHIFT, patch, raw_group, reference
from parque_vaca import surface

BASE='f960da51b1776a9a69091d9052e5b08a46833b7e'
ASSET='duna_zaera'; ZONE='centro/'+ASSET
ORIGIN=np.array((846.,60.)); YAW=10.8
A=math.radians(YAW); R=np.array(((math.cos(A),math.sin(A)),(-math.sin(A),math.cos(A))))
P='dz_'
MATS.update({P+k:(v,r,m,P+t if t else None) for k,v,r,m,t in (
 ('wood','a48c7c',.88,0,'wood'),('nose','8b7565',.92,0,'wood'),
 ('trim','bab0a0',.86,0,'cement'),('apron','dddad2',.96,0,'pave'),
 ('stone','b4ae9d',.97,0,'stone'),('wet','7c7a68',.96,0,'stone'),
 ('slab','aba397',.92,0,'cement'),('grass','879a73',.99,0,'grass'),
 ('glazing','637571',.42,.18,'glass'),('shade','494846',.93,0,'cement'),
 ('metal','999c97',.74,.18,None),('cable','a6aaa4',.72,.18,None),
 ('mast','777774',.71,.16,None),('lens','ece4d4',.4,.03,None),
 ('drain','727976',.93,.09,None),('sand','b6aa96',.98,0,'cement'),
)})

def tex():
    rng=np.random.default_rng(58204); out={}
    def noise(rgb,sigma=3):
        return Image.fromarray(np.uint8(np.clip(np.array(rgb)+rng.normal(0,sigma,(256,256,1)),0,255)))
    for k,v in dict(cement=(237,234,229),pave=(239,236,231),wood=(220,207,197),stone=(231,226,217),grass=(206,221,201),glass=(213,222,221)).items():
        im=noise(v,11 if k=='grass' else 3.);d=ImageDraw.Draw(im)
        if k=='wood':
            for j in range(16):
                column=16*j; a=int(rng.integers(-10,11)); c=(218+a,213+a,206+a)
                d.line((column,0,column,255),fill=(141,131,123),width=1)
                d.line((column+1,0,column+1,255),fill=c,width=1)
                for q in range(3):
                    x=column+int(rng.integers(2,16));y=int(rng.integers(-36,252));h=int(rng.integers(30,137))
                    d.line((x,y,x,y+h),fill=tuple(min(255,n+6) for n in c))
        elif k in ('stone','pave'):
            for j in range(6 if k=='stone' else 4):
                h=43 if k=='stone' else 64; y=j*h;d.line((0,y,255,y),fill=(169,164,155))
                for x in range(-32+(j%2)*32,256,64):
                    d.line((x,y,x,y+h),fill=(177,170,161));d.line((x+1,y+1,x+1,y+h-1),fill=(247,240,228))
        elif k=='glass':
            for x in range(0,256,32):
                d.line((x,0,x,255),fill=(117,139,136),width=2)
                d.line((x+2,0,x+2,255),fill=(238,245,243),width=1)
        elif k=='grass':
            layer=np.array(im,dtype=float); coarse=noise((170,181,165),28).resize((32,32)).resize((256,256),Image.Resampling.BICUBIC)
            layer=.44*layer+.56*np.array(coarse,dtype=float);im=Image.fromarray(layer.astype('uint8'))
        out[P+k]=im
    return out

# PNOA plan in a frame parallel to the north parapet. Outline includes the lower apron and its rounded tip.
NORTH=[(1.8,-3.15),(5.8,-5.05),(69,-6.15),(104.5,-6.55),(120.6,-6.2),(123.1,-5.85),(124.6,-4.65),(124.95,-3.05)]
SEA=[(1.8,28.45),(6.2,27.9),(22,25.45),(41,22.85),(61,20.15),(73,17.7),(86,14.5),(98,10.65),(109,6.65),(117,2.7),(121,.35),(123.6,-1.35),(124.95,-3.05)]
HULL=Polygon(NORTH+SEA[-2::-1]); assert HULL.is_valid
# Gamazo dry dock, not the modern slip alongside the Duna. Trace the top rim
# and leave the existing pedestrian crossing and pump house at the east end.
DOCK=Polygon([(160.1,-44.60),(65,-44.85),(45,-44.62),(38,-43.38),(31,-44.25),(26,-46.05),
 (22.65,-49.05),(21.3,-52.7),(21.1,-56.8),(22.2,-60.9),(25.3,-64.4),(30.9,-67.0),
 (38,-68.15),(69,-68.06),(160.1,-67.42)])
DOCK_CUT=DOCK.buffer(2.05,join_style=2)
BROW=[(7.0,13.9),(15,12.9),(30,11.05),(47,8.75),(61,6.45),(72,4.6),(82,2.65),(92,.30),(101.5,-2.34),(104.5,-3.45)]
TOE=[(7.0,24.70),(15,23.72),(30,21.72),(47,19.50),(61,17.35),(72,15.65),(82,13.10),(92,10.09),(101.5,7.07),(107.65,4.87)]
LIP=[(7.0,-4.82),(104.5,-6.48)]
# Lower apron about 2.85 m wide. Upper boards taper into the sheltered prow.
TOP_END=[LIP[-1],(105.35,-6.00),(107.65,4.87),BROW[-1]]
LAWN=Polygon(((9.7,-2.72),(87.3,-4.20),(87.0,-3.19),(10.8,9.53)))
LOW_WEST,LOW_EAST=4.14,3.27

def lerp(x,pts):return float(np.interp(x,[p[0] for p in pts],[p[1] for p in pts]))
def lower(q):return lerp(q[0],[(0,LOW_WEST),(14,LOW_WEST),(100,LOW_EAST),(126,LOW_EAST)])
def upper(q):return lower(q)+2.20

def lawn_grade(q):
    x,z=q; q0=lerp(x,[(9.7,-2.72),(87.3,-4.20)]); q1=lerp(x,[(10.8,9.53),(87.,-3.19)])
    # The green is the north roof face, not a separate hill.
    return upper(q)-max(0.,min(1.,(q1-z)/max(1.1,q1-q0)))*min(1.78,max(.1,(q1-q0)*.136))

def north_roof(q):
    x,z=q; q0=lerp(x,[(9.7,-2.72),(87.3,-4.20)]);q1=lerp(x,[(10.8,9.53),(87.,-3.19)])
    d=min(1.78,max(.1,(q1-q0)*.136))*max(0.,min(1.0,(q1-z)/max(1.1,q1-q0)))
    # At the ends the narrow path ties the west shoulder and upper terrace into the roof.
    return upper(q)-d*min(1.,max(0.,(x-7)/2.5),max(0.,(104.5-x)/16.))

def xyz(p,y):return (p[0],y,p[1])
def plot(q):return (np.asarray(q)+SHIFT-ORIGIN)@R.T

def support(base):
    specs=(('terrain_contour',8,(3,3),1,0),('pedestrian_mesh',12,(3,3,4),1,0),('roads_mesh',12,(3,3,4),4,2))
    rawdata=[]; near=[]; coeff=[]; road=[]
    for name,start,stride,count,target in specs:
        path=CH/(name+'.bin');raw=reference(path,base); rawdata.append((path,raw,start,stride,count,target));off=start
        for i in range(count):
            v,ix,off=raw_group(raw,off,stride);t=v[0][ix]; xy=plot(t[:,:,[0,2]])
            sel=(xy.max(1)>=[-8,-71]).all(1)&(xy.min(1)<=[173,39]).all(1)
            for p,vs in zip(xy[sel],t[sel]):
                poly=Polygon(p)
                if poly.area<1.e-6:continue
                if name=='roads_mesh' and i in (0,1,3):road.append(poly)
                else:
                    near.append(poly); coeff.append(np.linalg.solve(np.column_stack((p,np.ones(3))),vs[:,1]))
        assert off==len(raw)
    live=union_all(road,grid_size=.0001)
    assert live.intersection(HULL).area<.001, 'real road or ramp crosses Duna outline'
    tree=STRtree(near)
    def native(p):
        hits=tree.query(Point(p).buffer(.002),predicate='intersects')
        return float(max((coeff[i]@np.r_[p,1.] for i in hits),default=ground(*(ORIGIN+np.asarray(p)@R))))
    # Exact replacement within the hull; western seam and narrow seaward cleanup only.
    collar=Polygon(((-2.1,-4.1),(4,-5.9),(25,-6.4),(66,-7.0),(103,-7.38),(121.7,-7.4),(125.9,-5.6),
      (132.4,-4.25),(133.4,-1.6),(133.1,4.2),(124.0,9.0),(110,13.0),(90,22),(73,27.9),(58,31.0),(38,35.2),(18,37.5),(4,37.3),(-2.1,34.2)))
    cut=HULL.union(collar).difference(live.buffer(.1)); assert cut.geom_type=='Polygon' and cut.is_valid
    dock_cut=DOCK_CUT.difference(live.buffer(.15)); assert dock_cut.geom_type=='Polygon'
    print('Dock protected area', round(DOCK_CUT.area-dock_cut.area,3))
    cut_world=affine_transform(cut.union(dock_cut),[R[0,0],R[1,0],R[0,1],R[1,1],*(ORIGIN-SHIFT)])
    for path,raw,off,stride,count,target in rawdata:
        out=bytearray(raw[:off]); report=(0,0)
        for i in range(count):
            if i==target:
                b,off,*report=patch(raw,off,stride,cut_world);out+=b
            else:
                _,_,end=raw_group(raw,off,stride);out+=raw[off:end];off=end
        assert off==len(raw);path.write_bytes(out);print(path.name,*report)
    return cut,dock_cut,native


def floor(m,c,poly,fn,tag,step=.65):
    surface(m,c,poly,fn,P+tag,step)


def pas(m,c,ring,fn,h=.96):
    for a,b in zip(ring,ring[1:]):
        a,b=np.array(a),np.array(b);n=max(1,math.ceil(np.linalg.norm(b-a)/2.68)); ts=np.linspace(a,b,n+1)
        for i,(p,q) in enumerate(zip(ts,ts[1:])):
            u=np.asarray(xyz(p,fn(p)));v=np.asarray(xyz(q,fn(q)))
            if i==0:m.beam(P+'metal',u,u+(0,h,0),.041)
            m.beam(P+'metal',v,v+(0,h,0),.041)
            for dy,t in ((h,.036),(.70*h,.018),(.43*h,.018),(.16*h,.018)):
                m.beam(P+'cable' if dy<h else P+'metal',u+(0,dy,0),v+(0,dy,0),t)
            if c is not None:
                pts=[u,v,v+(0,h,0),u+(0,h,0)]
                c.face('physics',pts);c.face('physics',pts[::-1])


def edge(m,c,a,b,lower_fn,upper_fn,tag,n=None):
    a,b=np.asarray(a),np.asarray(b); d=b-a
    if n is None:n=(d[1],0.,-d[0])
    aa,bb=lower_fn(a),lower_fn(b);cc,dd=upper_fn(b),upper_fn(a)
    pts=[xyz(a,aa),xyz(b,bb),xyz(b,cc),xyz(a,dd)]
    axis=d/max(1.e-8,np.linalg.norm(d))
    m.face(P+tag,pts,[(np.dot((x,z),axis)/4,y/2.1) for x,y,z in pts],normal=n)
    if c is not None:c.face('physics',pts,normal=n)


def lamps(m,c):
    for x,z,dx,dz,h in [(10,10.7,-.39,.44,4.1),(17,16.3,1.0,.72,4.1),(26,11.,.23,-.56,4.),
      (34,13.,-.12,.63,4.7),(46,10.25,.75,.16,4.55),(55,6.25,-.46,.07,4.3),(61,8.0,1.1,-.30,4.3),
      (69,3.35,.76,.47,4.65),(76,3.6,-.40,-.20,4.25),(83,.60,.89,.23,4.3),(91,1.28,-.38,-.55,4.35),(101.5,-3.2,.22,.32,3.95)]:
        z=min(z,lerp(x,BROW)-.53); y=north_roof((x,z))
        start=np.array((x,y,z));top=start+(dx,h,dz)
        m.beam(P+'mast',start,top,.079,.079)
        m.box_outward(P+'slab',start+(0,.054,0),(.18,.10,.18))
        m.beam(P+'mast',top-(0,.11,0),top+(.31,-.11,.02),.078,.112)
        m.box_outward(P+'lens',top+(.22,-.153,.015),(.20,.023,.086))
        c.box_outward('physics',start+(0,1.0,0),(.16,2,.16))


def trace_terrace(m,c):
    roof=Polygon([LIP[0],LIP[1]]+TOP_END[1:2]+[BROW[-1]]+BROW[-2::-1]); assert roof.is_valid and roof.covers(LAWN)
    floor(m,c,roof.difference(LAWN),north_roof,'wood',.49)
    floor(m,c,LAWN,lawn_grade,'grass',.55)
    # West incline rises along the short end. Lower footway stays open beside it.
    ramp=Polygon([(1.8,-3.15),(LIP[0][0],LIP[0][1]),BROW[0],(7.,15.72),(4.65,15.72)])
    def ramp_y(p):
        x,z=p
        grade=2.2*max(0.,min(1.,(z+3.25)/17.15))
        # Ramp starts flush at the open northwest corner, not against the flank.
        blend=min(1.,max(0.,(x-(1.8+2.85*max(0.,(z+3.15)/18.87)))/min(2.25,max(.75,1.75-z*.1))))
        if z>8.0:blend=max(blend,min(1.,(z-8.)/5.8))
        return lower(p)+grade*blend
    # Grade the outer seam with a curb where it retains the roof rather than hiding a wall in the grass.
    floor(m,c,ramp,ramp_y,'wood',.44)
    rim=[(1.8,-3.15),(4.65,15.72),(7.,15.72),BROW[0]]
    for a,b in zip(rim,rim[1:]):
        n=max(1,math.ceil(math.dist(a,b)/.6));ts=np.linspace(a,b,n+1)
        for q,r in zip(ts,ts[1:]):edge(m,c,q,r,lower,ramp_y,'slab')
    # Stair lanes interrupt the six seating tiers in a slight fan. Forty centimetres
    # of each tread are split into paired pedestrian risers of about eighteen cm.
    def band(x,f):
        top=lerp(x,BROW);toe=lerp(x,TOE)
        return top+(toe-top)*f
    def point(x,f):return (x,band(x,f))
    xcuts=[7.,19.5,34.5,49.2,63.9,78.3,91.5,101.5]
    def rung(m0,c0,x0,x1,n):
        for i in range(n):
            u,v=i/n,(i+1)/n; q,r,s,t=point(x0,u),point(x1,u),point(x1,v),point(x0,v)
            def ht(p):return upper(p)-2.2*i/n
            def bd(p):return upper(p)-2.2*(i+1)/n
            # Model the riser on the outward edge; UVs run along each board's metre grid.
            m0.face(P+'wood',[xyz(p,ht(p)) for p in (q,r,s,t)],normal=(0,1,0))
            edge(m0,c0 if n==6 else None,t,s,bd,ht,'nose',(0,0,1))
            if c0 is None:continue
            if n==6:c0.face('physics',[xyz(p,ht(p)) for p in (q,r,s,t)],normal=(0,1,0))
        if n!=6 and c0 is not None:
            c0.face('physics',[xyz(point(x0,0),upper((x0,0))),xyz(point(x1,0),upper((x1,0))),
              xyz(point(x1,1),lower((x1,0))),xyz(point(x0,1),lower((x0,0)))],normal=(0,1,0))
    def cheek(x,n):
        # Seal the sides of the intermediate steps against each seating bank.
        for i in range(12):
            if i%2==0:continue
            a,b=point(x,i/12),point(x,(i+1)/12)
            y0=lambda p:upper(p)-2.2*i/12
            y1=lambda p:upper(p)-2.2*(i//2)/6
            edge(m,None,a,b,y0,y1,'nose',(n,0,0))
    for j,(a,b) in enumerate(zip(xcuts,xcuts[1:])):
        # One broad stair route at the west end, then recessed aisles every few banks.
        if j==0:
            rung(m,c,a,a+2.35,12);a+=2.35;cheek(a,-1)
        n=1.36 if j==len(xcuts)-2 else 1.52
        rung(m,c,a,b-n,6);rung(m,c,b-n,b,12);cheek(b-n,1)
        if j<len(xcuts)-2:cheek(b,-1)
    # Close the west testero below the raised walking surface. It is a concrete
    # enclosure beneath the shell, not a way through to the dry dock.
    for a,b in zip(np.linspace(LIP[0],BROW[0],36)[:-1],np.linspace(LIP[0],BROW[0],36)[1:]):
        edge(m,c,a,b,ramp_y,north_roof,'slab',(-1,0,0))
    x=7.
    for i in range(12):
        a,b=point(x,i/12),point(x,(i+1)/12)
        fn=lambda p:upper(p)-2.20*i/12
        edge(m,c,a,b,lower,fn,'slab',(-1,0,0))
    # Last fan panel connects the asymmetrical end wall and the quayside step-off.
    x=xcuts[-1]; ea,eb=(105.35,-6.00),TOE[-1]
    for i in range(12):
        u,v=i/12,(i+1)/12;a,b=point(x,u),tuple(np.array(ea)*(1-u)+np.array(eb)*u)
        d,e=point(x,v),tuple(np.array(ea)*(1-v)+np.array(eb)*v)
        hi=lambda p:upper(p)-2.2*u;lo=lambda p:upper(p)-2.2*v
        m.face(P+'wood',[xyz(p,hi(p)) for p in (a,b,e,d)],normal=(0,1,0))
        edge(m,None,d,e,lo,hi,'nose',(0,0,1))
    c.face('physics',[xyz(point(x,0),upper((x,0))),xyz(ea,upper(ea)),xyz(eb,lower(eb)),xyz(point(x,1),lower((x,0)))],normal=(0,1,0))
    stepfoot=Polygon(BROW+[(105.35,-6.),TOE[-1]]+TOE[-2::-1]); assert stepfoot.is_valid
    apron=HULL.difference(union_all([roof,ramp,stepfoot]))
    floor(m,c,apron,lower,'apron',.61)
    # Continuous outer handrail, with a lower rail on the north-facing prow.
    guard=[(x+.045 if x<10 else x-.23,z-.37) for x,z in SEA]
    pas(m,c,guard,lower,.97)
    pas(m,c,[(124.72,-3.43),(123.18,-5.34),(120.48,-5.8),(109.5,-5.97)],lower,.96)
    pas(m,c,[(7.2,-4.60),(44,-5.17),(73,-5.65),(104.10,-6.23)],north_roof,.96)
    # East façade: ribbed U-glass beneath the shell, with a chamfered return.
    left,right=np.array((105.35,-6.)),np.array(TOE[-1]); count=20
    zline=np.linspace(left,right,count+1)
    for j,(a,b) in enumerate(zip(zline,zline[1:])):
        roof_at=lambda q: upper(q)-2.20*np.clip(np.dot(q-left,right-left)/np.dot(right-left,right-left),0,1)
        edge(m,c,a,b,lower,roof_at,'glazing',(1,0,-.20))
        if j%3==0:
            m.beam(P+'metal',xyz(a,lower(a)),xyz(a,roof_at(a)),.038)
    # Hull wall, with a stone cap above the tide-darkened courses.
    back=NORTH[:6]; sea=SEA
    for ring,north in ((back,True),(sea,False),(NORTH[5:]+SEA[-1:],True)):
        for a,b in zip(ring,ring[1:]):
            dx,dz=np.array(b)-a;n=(dz,0,-dx) if north else (-dz,0,dx)
            edge(m,c,a,b,lambda p:-3.3,lambda p:.62,'wet',n)
            edge(m,c,a,b,lambda p:.62,lambda p:lower(p)-.27,'stone',n)
            edge(m,c,a,b,lambda p:lower(p)-.27,lower,'trim',n)
    rear=np.linspace(*LIP,125)
    for a,b in zip(rear,rear[1:]):
        edge(m,c,a,b,lambda p:lower(p)-.14,north_roof,'slab',(0,0,-1))
    lamps(m,c)


def approaches(m,c,cut,native):
    # Flush seam to the existing CEAR paving; beyond the seawall drop below the cap.
    apron=cut.difference(HULL)
    def height(p):
        x,z=p; pt=Point(p)
        if x<5 and z>-5:
            # CEAR ties on the west side. Only the last metres go in this file.
            f=max(0.,min(1.,1-pt.distance(HULL)/3.0))
            return f*lower(p)+(1-f)*native(p)
        if pt.distance(HULL.boundary)<.45 and z<-4:
            return min(native(p),lower(p)-.08)
        if z>lerp(x,SEA):
            return min(native(p),lower(p)-.39)
        return native(p)
    # Coastal collar is native fill near the dry slip, not a plaza built into the bay.
    west=apron.intersection(rect(-2.2,-5,5,33.5)).intersection(Polygon(((-2.2,-5),(5,-5),(5,28),(-2.2,29.4)))); rest=apron.difference(west)
    floor(m,c,west,height,'apron',.43)
    # No beach apron in PNOA, where the stone falls directly into the bay. Leave
    # the wetted strip open instead of replicating the old sand bank at the toe.
    coast=Polygon(SEA+[(132,-8.0),(136,-8.0),(138,45),(-5,45),(-5,29.25)])
    floor(m,c,rest.difference(coast),height,'wet',.62)


def dry_dock(m,c,cut,native):
    # Reuse the existing lip elevations; finish the missing stone amphitheatre
    # section with offset courses rather than modifying the shared terrain grid.
    def rim(p):
        a=DOCK.exterior.interpolate(DOCK.exterior.project(Point(p)))
        x,z=a.coords[0]
        return max(3.64,min(4.22,4.18-.0021*(x-21.1)+.0018*(z+53)))
    def outside(p):
        f=min(1.,DOCK.distance(Point(p))/2.04)
        return rim(p)*(1-f)+native(p)*f
    floor(m,c,cut.difference(DOCK),outside,'stone',.53)
    old=DOCK
    # Ashlar ledges photographed around the historic basin, with the south
    # and curved head more pronounced than the toe beside the old ship gate.
    for i in range(8):
        w=(i+1)*.58; new=DOCK.buffer(-w,join_style=1,quad_segs=7)
        band=old.difference(new)
        h=lambda p:rim(p)-i*.40
        floor(m,c,band,h,'stone' if i<5 else 'wet',.69)
        pts=list(new.exterior.coords)
        for a,b in zip(pts,pts[1:]):
            n=max(1,math.ceil(math.dist(a,b)/1.5)); ts=np.linspace(a,b,n+1)
            for q,r in zip(ts,ts[1:]):edge(m,c,q,r,lambda p:h(p)-.40,h,'stone')
        old=new
    base=lambda p:rim(p)-3.20
    floor(m,c,old,base,'sand',.94)
    # Stationary drainage channel and coping, as recorded after rehabilitation.
    ch=old.intersection(rect(30.,-56.32,154.4,-55.79))
    floor(m,None,ch,lambda p:base(p)+.013,'drain',1.)
    guard=list(DOCK.buffer(.32,join_style=2).exterior.coords)
    for a,b in zip(guard,guard[1:]):
        if a[0]>159 and b[0]>159:continue
        pas(m,c,[a,b],rim,.94)


def main(base):
    m,c=Mesh(),Mesh();cut,dock_cut,native=support(base)
    trace_terrace(m,c); approaches(m,c,cut,native);dry_dock(m,c,dock_cut,native)
    path=ROOT/'assets/biblioteca/local'/ZONE/'modelos';path.mkdir(parents=True,exist_ok=True)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';cat=json.loads(cp.read_text())
    for key,mesh,textures in ((ASSET,m,tex()),(ASSET+'_col',c,{})):
        assert all(np.isfinite(v).all() for v in mesh.b.values())
        f=path/(key+'.glb');glb(f,mesh,textures,key);cat['recursos']['modelos'][key]=str(f.relative_to(ROOT))
    save(cp,cat,1)
    p=ROOT/'assets/mapa/indice_zonas.json';index=json.loads(p.read_text())
    if ZONE not in index['zonas']:index['zonas'].append(ZONE);save(p,index)
    zone=ROOT/'assets/mapa/zonas'/ZONE;zone.mkdir(parents=True,exist_ok=True)
    save(zone/'zona.json',dict(id=ZONE,nombre='Duna de Zaera y explanada de Gamazo',activa=True,version=1))
    save(zone/'objetos.json',dict(items=[dict(id=ASSET,asset_id=ASSET,pos_xz=ORIGIN.tolist(),rot_deg=-YAW,
      snap_to_ground=False,collision_asset_id=ASSET+'_col',collision_layer=4)]))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--base',default=BASE);main(p.parse_args().base)
