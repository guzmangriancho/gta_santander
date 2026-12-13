"""Full exterior of CASYC on the Tantín parcel, leaving Paraninfo untouched."""
import json
import math
import random
import struct

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from shapely import constrained_delaunay_triangles, intersects_xy, union_all
from shapely.geometry import LineString, Polygon, Point, box

from hernan_cortes import ROOT, WORLD, center, ground
from mas import Elevation, loft
from menendez_pelayo import directed, rim
from mortera_iglesia import Mesh, MATS, glb

REF='4929201VP3142H'
PARANINFO='4929401VP3142H'
CHUNK='c_28_12'
HOME=WORLD/CHUNK
ZONE='centro/casyc'
ASSETS=f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN=np.array((-377.,-285.))
BASE=15.30
MATS.update({
    'cy_stone':('ffffff', .93,0,'cy_ashlar'), 'cy_trim':('e7ddd0',.91,0,None),
    'cy_gold':('b7a587',.91,0,None), 'cy_worn':('c8b6a1',.94,0,None),
    'cy_metal':('49463e',.68,.24,None), 'cy_door':('514840',.75,.11,None),
    'cy_glass':('4c5b5b',.32,.20,None), 'cy_glass_lit':('6c7160',.39,.13,None),
    'cy_shadow':('322c29',.84,0,None), 'cy_roof':('ffffff',.94,0,'cy_slate'),
    'cy_zinc':('575c5c',.82,.18,None), 'cy_sky':('687b86',.35,.13,None),
    'cy_crest':('decbb1',.97,0,None), 'cy_blue':('ffffff',.93,0,'cy_blue'),
    'cy_green':('ffffff',.93,0,'cy_green'), 'cy_photo':('ffffff',.93,0,'cy_photo'),
    'cy_red':('a8282f',.91,0,None), 'cy_pale':('eee5d6',.92,0,None),
    'cy_yellow':('d6a849',.88,0,None), 'cy_flag_blue':('20527c',.91,0,None),
})


def parcels():
    d=json.loads((HOME/'buildings_and_pois.json').read_text()); cc=center(CHUNK)
    b=next(b for b in d['buildings'] if b['ref_catastro']==REF)
    assert len(b['parts'])==5 and any(b['ref_catastro']==PARANINFO for b in d['buildings'])
    return {int(q['part_id'][-1]): Polygon(np.asarray(q['outer_ring_local'])+cc) for q in b['parts']}


def textures():
    rng=random.Random(4929201)
    ash=Image.new('RGB',(384,384),'#b5a690'); d=ImageDraw.Draw(ash)
    for j in range(8):
        for i in range(-1,5):
            x=i*111+(j%2)*56; y=j*48; k=rng.randint(-8,8)
            d.rectangle((x+1,y+1,x+110,y+47),fill=(209+k,198+k,182+k))
            for _ in range(600):
                a,b=rng.randrange(x+1,x+111),rng.randrange(y+1,y+48); n=k+rng.randint(-12,11)
                d.point((a,b),fill=(209+n,198+n,182+n))
            d.line((x+2,y+2,x+109,y+2),fill=(224+k,211+k,196+k))
    slate=Image.new('RGB',(256,256),'#535558'); d=ImageDraw.Draw(slate)
    for j in range(22):
        for i in range(-1,13):
            x=i*23+(j%2)*11;y=j*12;k=rng.randrange(-10,11)
            d.rectangle((x+1,y+1,x+22,y+11),fill=(101+k,105+k,109+k))
            d.line((x+2,y+11,x+22,y+11),fill=(79+k,83+k,87+k))
    def sign(bg,name,sub=None):
        im=Image.new('RGB',(128,500),bg); d=ImageDraw.Draw(im)
        d.rectangle((3,3,124,496),outline='#d5ddd9',width=2)
        bar=Image.new('RGB',(390,85),bg); g=ImageDraw.Draw(bar)
        g.text((32,40),name,font=ImageFont.truetype('DejaVuSans.ttf',57),anchor='lm',fill='#e8eee6')
        im.paste(bar.rotate(90,expand=True),(20,77));d=ImageDraw.Draw(im)
        d.rectangle((45,30,82,63),outline='#ebedda',width=3)
        d.line((46,58,66,36,81,59),fill='#ebedda',width=2)
        if sub:d.text((64,463),sub,font=ImageFont.truetype('DejaVuSans.ttf',15),fill='#e8eee6',anchor='mm')
        return im
    return {'cy_ashlar':ash,'cy_slate':slate,'cy_green':sign('#3f5b4b','casyc','Tantín'),
        'cy_blue':sign('#285b84','casyc','Santander'),'cy_photo':sign('#262e2a','Casyc','PHOTO')}


def mould(f,u,y,w,d=.12):
    for dy,h,p in ((0,.17,.18),(.15,.11,.25),(.28,.15,.35),(.39,.07,.38)):
        f.box('cy_trim',u,y+dy,d+p*.40,w,h,p)


def arch(f,u,y,w,straight,rise,d=.20,glass=True,grille=False):
    mat='cy_glass' if glass else 'cy_shadow'; total=straight+rise
    f.panel(mat,u,y+straight*.5,d-.028,w,straight)
    f.arch(u,y+straight,w*.5,rise,d+.13,'cy_trim',fill=mat,width=.19,depth=.13)
    for s in (-1,1):
        f.box('cy_gold',u+s*(w/2+.10),y+straight/2,d-.021,.22,straight,.30)
        f.box('cy_trim',u+s*(w/2+.10),y+straight-.055,d+.01,.34,.175,.39)
        f.box('cy_metal',u+s*(w/2-.039),y+straight*.5,d-.004,.036,straight,.061)
    f.box('cy_door',u,y+straight,d-.003,w,.062,.05)
    f.box('cy_trim',u,y-.06,d+.02,w+.38,.14,.30)
    if glass:
        for j in ([-.37,-.24,-.12,0,.12,.24,.37] if grille else [0]):
            f.box('cy_metal',u+j*w,y+total*.5,d+.03,.039,total-.04 if j==0 else straight+.64*rise,.043)
        for frac in ([.28,.52,.75] if grille else [.57]):
            f.box('cy_metal',u,y+straight*frac,d+.02,w,.044,.041)


def square(f,u,y,w,h,grid=(2,2),d=.075,stone=True):
    if stone:f.box('cy_worn',u,y,d-.031,w+.24,h+.21,.15)
    f.box('cy_door',u,y,d+.051,w+.055,h+.046,.082)
    f.panel('cy_glass',u,y,d+.094,w-.06,h-.05)
    a,b=grid
    for i in range(1,a): f.box('cy_metal',u+(i/a-.5)*w,y,d+.10,.047,h,.035)
    for i in range(1,b): f.box('cy_metal',u,y+(i/b-.5)*h,d+.10,w,.045,.035)
    if stone:f.box('cy_trim',u,y-h*.5-.095,d+.073,w+.35,.13,.24)


def balconies(f,c,u0,u1,y,d=.63):
    w=u1-u0; u=(u1+u0)/2
    if w<1:return
    f.box('cy_trim',u,y-.085,d/2,w,.17,d+.12)
    f.box('cy_gold',u,y-.21,d/2-.035,w,.10,d+.05)
    c.box('physics',u,y-.15,d/2,w,.30,d+.12)
    f.balusters(y,u0+.13,u1-.13,d,'cy_trim',.31)
    for end in (u0+.10,u1-.10):f.box('cy_trim',end,y+.36,d,.23,.71,.30)
    for q in np.linspace(u0+.68,u1-.68,max(1,round(w/3.7))):
        f.beam('cy_trim',float(q),y-.24,d*.83,float(q),y-.78,.09,.24)


def stone_relief(f,u,y,w,h,d):
    f.box('cy_gold',u,y,d,w,h,.15)
    f.box('cy_trim',u,y,d+.096,w-.12,h-.11,.07)
    f.box('cy_gold',u,y,d+.14,w*.70,h*.69,.025)
    f.plane('cy_crest',[(u-w*.24,y+h*.28),(u+w*.24,y+h*.28),(u+w*.20,y-h*.14),(u,y-h*.30),(u-w*.20,y-h*.14)],d+.168)
    for s in (-1,1):
        f.beam('cy_trim',u+s*w*.38,y+h*.28,d+.13,u+s*w*.26,y-h*.26,d+.17,.08)
        f.box('cy_trim',u+s*w*.30,y+h*.33,d+.15,.19,.15,.06)
    f.box('cy_gold',u,y+h*.20,d+.175,w*.36,.09,.041)
    for j in (-1,0,1):f.box('cy_gold',u+j*w*.07,y+h*.035,d+.176,.064,.21,.052)


def pilaster(f,u,lo,hi,r=.28):
    f.box('cy_trim',u,(lo+hi)/2,.12,r,hi-lo,.23)
    f.box('cy_trim',u,lo+.12,.16,r+.17,.23,.27)
    f.box('cy_trim',u,hi-.14,.17,r+.22,.26,.35)


def fascia(f,w,y,d=.31):
    mould(f,0,y,w,d-.12)
    for u in np.linspace(-w*.47,w*.47,max(3,round(w/.38))):
        f.box('cy_gold',float(u),y-.105,d,.095,.16,.14)


def grade_panels(f,w,low,top,spacing=.84):
    for a,b in zip(np.linspace(-w/2,w/2,max(2,round(w/spacing))),np.linspace(-w/2,w/2,max(2,round(w/spacing)))[1:]):
        y1=max(low,min(top-.22,ground(*f.xyz(float(a),0,.06)[::2])+.12))
        y2=max(low,min(top-.22,ground(*f.xyz(float(b),0,.06)[::2])+.12))
        f.plane('cy_worn',[(a,y1-.36),(b,y2-.36),(b,y2+.40),(a,y1+.40)],.014)
        f.beam('cy_trim',float(a),y1+.40,.027,float(b),y2+.40,.027,.047)


def south(f,c,w,eastwing):
    # Tantín slopes east. Historic sills follow fixed horizontal courses above the plinth.
    grade_panels(f,w,BASE,26)
    for y in (28.88,33.11,38.30):mould(f,0,y,w,.08)
    count=max(2,round(w/3.63))
    gap=w/count
    for j in range(count):
        u=-w/2+gap*(j+.5); x,_,z=f.xyz(u,0,0); g=ground(x,z)
        arched=(eastwing and j>=1) or (not eastwing and j in (1,2,4,5))
        s=max(g+.15,23.05 if not eastwing else 21.75)
        if arched:
            arch(f,u,s,min(1.93,gap*.60),max(1.61,27.10-s),.83,.12,True,j%3==0)
        else:
            square(f,u,s+1.74,min(1.69,gap*.62),2.05,(2,2))
        square(f,u,31.04,min(1.3,gap*.53),1.87,(1,2))
        if eastwing and j>=1:
            arch(f,u,34.08,min(1.90,gap*.63),2.18,.82,.115,True,True)
        else:
            square(f,u,36.04,min(2.09,gap*.69),3.00,(3,3),.085)
            f.box('cy_gold',u,35.79,.184,min(1.96,gap*.61),.43,.039)
        if j<count-1:pilaster(f,u+gap*.5,33.63,38.40,.35)
    balconies(f,c,-w/2+.035,w/2-.035,28.80,.59)
    if w>11 and not eastwing:
        stone_relief(f, -.34,31.13,1.82,1.61,.26)
        mould(f,-.34,32.05,2.13,.25)
        f.plane('cy_trim',[(-1.39,32.27),(.71,32.27),(-.34,32.92)],.43)
    fascia(f,w,38.59,.23)


def lateral(f,c,w,kind):
    hi={'west_main':38.53,'west_early':33.8,'west_rear':33.65,'north_west':33.62,'north_east':37.67,'east':38.25,'east_corner':38.25}[kind]
    grade_panels(f,w,BASE,28.5)
    for y in (28.83,33.12):
        if y<hi-1:mould(f,0,y,w,.083)
    if kind=='east':
        gap=w/11
        for j in range(11):
            u=-w/2+gap*(j+.5)
            arch(f,u,34.49,min(1.75,gap*.69),1.61,.60,.105,True,True)
            f.box('cy_worn',u,30.94,.038,gap-.15,2.85,.08)
            if j>=2:
                f.box('cy_shadow',u,24.23,.065,gap-.46,1.58,.13)
                for k in range(6):f.box('cy_door',u,23.61+k*.245,.156,gap-.53,.08,.06)
        balconies(f,c,-w/2+.20,-w/2+4.18,28.78,.52)
        balconies(f,c,-w/2+.20,-w/2+4.18,33.13,.52)
        square(f,-w/2+2.14,30.36,1.04,1.35)
    elif kind=='east_corner':
        balconies(f,c,-w/2+.20,w/2-.20,28.78,.58)
        balconies(f,c,-w/2+.20,w/2-.20,33.13,.58)
        arch(f,0,34.50,1.42,1.59,.57,.104,True,True)
    else:
        n=max(1,round(w/3.75)); gap=w/n
        for j in range(n):
            u=-w/2+gap*(j+.5);g=ground(*f.xyz(u,0,.15)[::2]); bottom=g+.43
            if kind=='west_main':
                square(f,u,bottom+1.25,min(1.68,gap*.58),2.13,(2,2))
                square(f,u,31.17,min(1.23,gap*.51),1.70)
                square(f,u,36.11,min(2.12,gap*.71),2.96,(3,3))
                pilaster(f,u+gap*.5-.075,33.65,38.31,.29)
            elif kind in ('west_early','west_rear','north_west'):
                square(f,u,bottom+1.20,min(1.63,gap*.61),1.98,(6,3))
                square(f,u,30.53,min(1.71,gap*.62),1.99,(2,2))
            else:
                if j not in (0,n-1):square(f,u,34.66,min(1.42,gap*.59),1.85,(2,1))
                square(f,u,bottom+1.25,min(1.58,gap*.62),1.89,(4,3))
        if kind=='north_west' and w>8:
            f.panel('cy_photo',-w*.32,27.0,.22,.40,1.36)
        if kind=='west_main':balconies(f,c,-w/2+.035,w/2-.035,28.8,.54)
    fascia(f,w,hi-.20,.22)


def steps(f,c,y0):
    # Real three-step corner portal; only the staircase is solid outside the building.
    for i,(height,width,front) in enumerate(((.15,3.77,1.21),(.30,3.52,.94),(.46,3.27,.66))):
        back=-.04; r=.17; at=width/2
        points=[(-at,back),(at,back),(at,front-r),(at-r,front),(-at+r,front),(-at,front-r)]
        ring=Polygon([(f.xyz(u,0,d)[0],f.xyz(u,0,d)[2]) for u,d in points]);
        low=min(ground(x,z) for x,z in ring.exterior.coords)-.16
        for mesh,mat in ((f.mesh,'cy_trim'),(c.mesh,'physics')):
            loft(mesh,ring,low,y0+height,mat);mesh.polygon(mat,ring,y0+height)


def portal(f,c,w):
    y=24.01; steps(f,c,y)
    arch(f,0,y+.46,2.51,2.42,1.14,.24,True)
    for s,mat in ((-1,'cy_blue'),(1,'cy_green')):
        u=s*1.66; pilaster(f,u,24.45,28.03,.38)
        f.panel(mat,u,26.16,.312,.49,2.50)
    balconies(f,c,-w/2+.02,w/2-.02,28.80,.70)
    for u in (-1.16,1.16):
        f.beam('cy_trim',u,28.68,.51,u,27.95,.15,.36)
        f.box('cy_crest',u,28.30,.41,.33,.34,.25)
    stone_relief(f,0,30.90,1.54,1.55,.195)
    f.plane('cy_trim',[(-1.05,31.78),(1.05,31.78),(0,32.43)],.305)
    mould(f,0,31.73,2.20,.23)
    square(f,0,35.73,2.68,3.14,(3,3),.14)
    for u in (-1.57,1.57):pilaster(f,u,33.58,38.35,.27)
    mould(f,0,38.70,w,.25)
    for j,(u,mat) in enumerate(((-.81,'cy_flag_blue'),(0,'cy_red'),(.81,'cy_pale'))):
        f.beam('cy_metal',u,34.28,.22,u,35.44,.91,.041)
        for k in range(4):
            a=-.22+.11*k; b=a+.11; col='cy_yellow' if j==1 and k in (1,2) else ('cy_red' if j==2 and k==3 else mat)
            f.plane(col,[(u+a,35.24),(u+b,35.24),(u+b,34.45),(u+a,34.45)],.72+.051*k)


def hip_roof(mesh, poly, y, rise, axis, mat='cy_roof'):
    # Explicit hips: partition the outline where the distance to the ridge changes.
    axis=np.asarray(axis,float);axis/=np.linalg.norm(axis);perp=np.array([-axis[1],axis[0]])
    centroid=np.array([poly.centroid.x,poly.centroid.y]); ring=np.array(poly.exterior.coords)[:-1]
    major=(ring-centroid)@axis; minor=(ring-centroid)@perp
    a,b=major.min()+min(4.9,.24*(major.max()-major.min())),major.max()-min(4.9,.24*(major.max()-major.min()))
    p,q=centroid+axis*a,centroid+axis*b; ridge=LineString([p,q]); bounds=poly.boundary
    # Triangulation includes ridge endpoints and midpoint; each perimeter point remains at the eave.
    from shapely.ops import triangulate
    from shapely.geometry import MultiPoint
    pts=[*map(tuple,ring),tuple(p),tuple((p+q)/2),tuple(q)]
    def elevation(x,z):
        pt=Point(x,z);return y+rise*min(1,bounds.distance(pt)/max(.001,bounds.distance(pt)+ridge.distance(pt)))
    for t in triangulate(MultiPoint(pts)):
        part=t.intersection(poly)
        if part.is_empty or part.geom_type!='Polygon' or part.area<1e-5:continue
        for tri in constrained_delaunay_triangles(part).geoms:
            p0=[(x,elevation(x,z),z) for x,z in list(tri.exterior.coords)[:3]]
            n=np.cross(np.asarray(p0[1])-p0[0],np.asarray(p0[2])-p0[0]); n=n if n[1]>0 else -n
            mesh.face(mat,p0,normal=n)
    return elevation


def tower(m,c,p):
    y=37.98; top=47.03
    loft(m,p,y,top,'cy_stone');loft(c,p,y,top,'physics');m.polygon('cy_zinc',p,top);c.polygon('physics',p,top)
    for a,b in rim(p):
        f,w=directed(m,a,b);cf=Elevation(c,f.center,f.along)
        mould(f,0,40.47,w,.10)
        if f.normal[1]>.35:stone_relief(f,0,39.73,min(2.28,w-.34),1.67,.19)
        for u in (-w*.292,0,w*.292):arch(f,u,42.25,min(.77,w*.186),1.14,.45,.155,False)
        balconies(f,cf,-w/2+.038,w/2-.038,42.15,.23)
        fascia(f,w,46.1,.23)
        f.balusters(47.03,-w/2+.10,w/2-.10,.025,'cy_trim',.31)
        f.finial(-w/2+.19,47.12,.08,.16,.68,'cy_trim',True)


def make():
    m,c=Mesh(),Mesh(); parts=parcels(); p=union_all(list(parts.values())).buffer(0)
    assert p.geom_type=='Polygon' and len(p.interiors)==0
    # Merge the almost-collinear edges of the five Catastro parts into physical facades.
    p=p.simplify(.04,preserve_topology=True)
    cut_x=-377.60; cut_z=-283.86
    def street_segments(a,b,division):
        t=[0.,1.]
        for j,coord in division:
            if abs(b[j]-a[j])>1e-7 and 0<(i:=(coord-a[j])/(b[j]-a[j]))<1:
                t.append(i)
        for i,j in zip(sorted(t),sorted(t)[1:]):
            yield a+(b-a)*i,a+(b-a)*j
    grade_cut=[]
    for p0,p1 in rim(p):
        a,b=np.array(p0),np.array(p1)
        for aa,bb in street_segments(a,b,[(0,cut_x)] if max(a[1],b[1])<-300 else ([(1,cut_z)] if min(a[0],b[0])<-397 else [])):
            grade_cut.append((aa,bb))
    for a,b in grade_cut:
        f,w=directed(m,a,b); cf=Elevation(c,f.center,f.along)
        x,z=f.center;nx,nz=f.normal
        if w<.012: continue
        lowwing=x<cut_x and z<cut_z
        for el,mat in ((f,'cy_stone'),(cf,'physics')):
            hi=33.67 if lowwing else 38.32
            el.plane(mat,[(-w/2,BASE),(w/2,BASE),(w/2,hi),(-w/2,hi)],0)
        if w<.4: continue
        if nz>.90:
            south(f,cf,w,x>-374)
        elif nx<-.35 and nz>.40:
            portal(f,cf,w)
        elif nx>.35 and nz>.40:
            lateral(f,cf,w,'east_corner')
        elif nx>.88:
            lateral(f,cf,w,'east')
        elif nx<-.85:
            lateral(f,cf,w,'west_rear' if lowwing else 'west_main')
        elif nz<-.86:
            lateral(f,cf,w,'north_west' if lowwing else 'north_east')
        else:
            lateral(f,cf,w,'west_rear' if x<-378 else 'north_east')
    for roof, y, rise, ax in ((p.intersection(box(-450,-350,cut_x,cut_z)),33.67,2.70,(1,.06)),
        (p.intersection(box(-450,cut_z,cut_x,-275.7)),38.10,1.45,(1,-.03)),
        (p.intersection(box(-450,-275.7,cut_x,-240)),38.32,2.20,(1,-.03)),
        (p.intersection(box(cut_x,-350,-330,-240)),38.33,3.10,(0,1))):
        if roof.is_empty: continue
        # Original CAD lines nearly meet at the north-west to main-building junction.
        if roof.geom_type=='MultiPolygon':roof=max(roof.geoms,key=lambda q:q.area)
        loft(m,roof,y-.16,y+.10,'cy_trim');loft(c,roof,y-.12,y+.02,'physics')
        elev=hip_roof(m,roof,y,rise,ax);hip_roof(c,roof,y,rise,ax,'physics')
        if y>38 and ax==(0,1):
            for z, xs in [(-298.2,(-370.3,-367.9,-365.8)),(-293.9,(-371.7,-364.3)),(-290.2,(-372.1,-369.1,-366.2,-362.6)),(-285.7,(-372.0,-364.1)),(-281.4,(-372.4,-369.6,-366.6,-363.0)),(-277.9,(-372.2,-364.0)),(-272.7,(-370.8,-368.3,-366.1))]:
                for x in xs:
                    if roof.contains(Point(x,z)):
                        m.box_outward('cy_zinc',(x,elev(x,z)+.15,z),(1.19,.26,1.09))
                        m.box_outward('cy_sky',(x,elev(x,z)+.29,z),(.89,.062,.81))
        if y<34:
            # Close the exposed street-side transition against the taller contiguous volume.
            for a,b in rim(roof):
                if max(abs(a[0]-cut_x),abs(b[0]-cut_x))<.09 or max(abs(a[1]-cut_z),abs(b[1]-cut_z))<.09:
                    f,w=directed(m,b,a);cf=Elevation(c,f.center,f.along)
                    f.box('cy_stone',0,36.02,-.04,w,4.63,.13);cf.box('physics',0,36.02,-.021,w,4.63,.05)
    # Rooftop links and utility casings are interpreted from PNOA, not exposed inputs.
    for x,z,y,w,l in ((-379.8,-283.4,38.62,5.8,6.3),(-379.0,-281.2,39.58,2.5,4.2),
                      (-382.7,-274.7,40.18,2.9,1.85),(-389.3,-273.6,39.56,2.2,1.55),
                      (-392.7,-271.3,39.19,3.7,4.4)):
        for mesh,mat in ((m,'cy_zinc'),(c,'physics')):
            mesh.box_outward(mat,(x,y,z),(w,.72,l))
        m.box_outward('cy_worn',(x,y+.40,z),(w+.11,.12,l+.12))
    tower(m,c,parts[5]);verify_clearance(m,c)
    for mesh in (m,c):
        for k,v in mesh.b.items():mesh.b[k]=[(x-ORIGIN[0],y,z-ORIGIN[1],nx,ny,nz,u,w) for x,y,z,nx,ny,nz,u,w in v]
    return m,c


def verify_clearance(*models):
    r=(HOME/'roads_mesh.bin').read_bytes(); assert struct.unpack_from('<4sII',r)==(b'GTAR',3,4)
    at=12;roads=[];marks=[];cc=center(CHUNK)
    for g in range(4):
        n,m=struct.unpack_from('<II',r,at);at+=8
        if g in (0,1,3):
            v=np.frombuffer(r,'<f4',3*n,at).reshape(-1,3)[:,[0,2]]+cc
            ix=np.frombuffer(r,'<i4',m,at+40*n).reshape(-1,3)
            for t in v[ix]:
                if ((t[:,0]>-412)&(t[:,0]<-343)&(t[:,1]>-315)&(t[:,1]<-253)).any():
                    if (p:=Polygon(t)).area>1e-8:(roads if g<2 else marks).append(p)
        at+=40*n+4*m
    road,stripe=union_all(roads),union_all(marks); assert not road.is_empty and not stripe.is_empty
    for mesh in models:
        footprint=union_all([p for v in mesh.b.values() for t in np.asarray(v)[:,[0,2]].reshape(-1,3,2) if (p:=Polygon(t)).area>1e-8]);gap=footprint.distance(road)
        stripe_gap=footprint.distance(stripe)
        print(f'CASYC native GTAR gap {gap:.3f} m, markings {stripe_gap:.3f} m, overlap {footprint.intersection(road).area:.4f} m²')
        assert gap>.125 and stripe_gap>.125


def trim():
    p=union_all(list(parcels().values()));cc=center(CHUNK)
    p=Polygon(np.asarray(p.exterior.coords)-cc).buffer(.014)
    path=HOME/'buildings_mesh.bin';raw=path.read_bytes();at=12;out=bytearray(raw[:12]);cuts={}
    assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    for g in range(12):
        n,m=struct.unpack_from('<II',raw,at);at+=8;v=np.frombuffer(raw,'<f4',3*n,at).reshape(-1,3);a=raw[at:at+24*n];at+=24*n
        ix=np.frombuffer(raw,'<i4',m,at).reshape(-1,3); at+=4*m
        cut=intersects_xy(p,v[:,0],v[:,2])[ix].all(axis=1)
        if cut.any():cuts[g]=int(cut.sum())
        keep=ix[~cut];out+=struct.pack('<II',n,keep.size)+a+keep.tobytes()
    assert at==len(raw) and cuts in ({},{4:86,9:86,10:33}),cuts
    if cuts:path.write_bytes(out)
    print('CASYC native triangles removed:',cuts)


def register():
    def save(p,d,n=2):p.write_text(json.dumps(d,ensure_ascii=False,indent=n)+'\n')
    p=ROOT/'assets/mapa/zonas'/ZONE;p.mkdir(parents=True,exist_ok=True)
    save(p/'zona.json',dict(id=ZONE,nombre='CASYC de Tantín',activa=True,version=1))
    save(p/'objetos.json',{'items':[dict(id='casyc_edificio',asset_id='casyc_edificio',pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id='casyc_colision',collision_layer=4)]})
    p=ROOT/'assets/mapa/indice_zonas.json';d=json.loads(p.read_text())
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=json.loads(p.read_text())
    for k in ('casyc_edificio','casyc_colision'):d['recursos']['modelos'][k]=f'{ASSETS}/{k}.glb'
    save(p,d,1)


if __name__=='__main__':
    m,c=make();out=ROOT/ASSETS;out.mkdir(parents=True,exist_ok=True)
    glb(out/'casyc_edificio.glb',m,textures(),'CASYC, Monte de Piedad de Tantín');glb(out/'casyc_colision.glb',c,{},'CASYC, colisión de exteriores')
    trim();register()
