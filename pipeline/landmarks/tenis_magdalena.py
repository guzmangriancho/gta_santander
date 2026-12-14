"""Exterior reconstruction of the two Magdalena tennis grounds, in metres (X, Z).

Court and canopy corners traced on PNOA (IGN / SCNE, CC BY 4.0). Building
outlines use the Catastro parts already in the map. See docs/TENIS_MAGDALENA.md.
"""
from __future__ import annotations

import json
import math
import struct

import numpy as np
from shapely import intersects_xy, union_all
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.polygon import orient

from hernan_cortes import ROOT, WORLD, center, ground
from mortera_iglesia import MATS, Mesh, glb
from parque_vaca import forms, native, surface

CH = 'c_33_13'
ORIGIN = np.array([2228., -703.])
ZONE = 'magdalena/tenis_y_juvenil'
ASSETS = f'assets/biblioteca/local/{ZONE}/modelos'
REFS = {'8034008VP3183C': {1, 3, 4, 5, 9, 10, 11}, '8034003VP3183C': {4, 5, 6}}
QUADS = {
    'tierra_n': [(2198.13,-701.30),(2251.39,-707.95),(2257.41,-670.86),(2202.88,-663.89)],
    'tierra_s': [(2203.20,-663.57),(2237.12,-668.01),(2242.51,-630.61),(2207.32,-625.22)],
    'piscina_s': [(2262.80,-627.12),(2269.14,-628.07),(2273.26,-603.03),(2266.92,-602.07)],
    'piscina_n': [(2204.47,-791.64),(2227.61,-800.84),(2232.37,-790.06),(2209.54,-780.86)],
    'piscina_infantil': [(2272.63,-800.84),(2281.82,-804.32),(2284.99,-796.71),(2275.80,-793.54)],
    'cubierta_oeste': [(2214.61,-778.33),(2227.61,-784.03),(2241.24,-750.75),(2227.61,-745.04)],
    'cubierta_este': [(2228.56,-784.03),(2246.63,-791.01),(2260.90,-756.14),(2242.51,-749.48)],
    'polideportiva': [(2250.75,-793.86),(2265.02,-800.20),(2284.36,-763.11),(2268.51,-755.19)],
}
MATS.update({f'ten_{k}': (v, r, m, None) for k,v,r,m in (
    ('plaster','f3eee0',.91,0.),('sandstone','c1ab8b',.93,0.),('trim','e0d3bd',.85,0.),
    ('roof','324f47',.78,.02),('roof_lit','42615a',.78,.02),('glass','526d6e',.41,.12),
    ('dark','284139',.75,.08),('stripe','9c5240',.90,0.),('terrace','bda38b',.94,0.),
    ('clay','b9704a',.98,0.),('clay_dark','a86243',.98,0.),('line','f2e5cb',.82,0.),
    ('blue','5485a4',.87,0.),('blue_border','3a5b69',.92,0.),('water','72bdc3',.33,.06),
    ('water_dark','5ca9b2',.33,.06),('mesh','61746d',.87,.07),('net','26322a',.99,0.),
    ('white_roof','e6e3d8',.84,.04),('seam','b9b9aa',.88,0.),('turf','677e58',.96,0.),
    ('pink','b59a83',.88,0.),('black','2b302f',.82,.02),('red','b83f34',.85,0.),
)})


def xyz(q, y):
    return (float(q[0]), float(y), float(q[1]))


def wall(mesh, mat, a, b, low_a, low_b, hi_a, hi_b, normal=None):
    if normal is None:
        delta = np.array(b)-a
        normal = (delta[1], 0., -delta[0])
    mesh.face(mat,[xyz(a,low_a),xyz(b,low_b),xyz(b,hi_b),xyz(a,hi_a)],normal=normal)


def prism(mesh, outline, low, high, wall_mat, top_mat=None):
    for p in forms(outline):
        p = orient(p, sign=1.)
        mesh.polygon(top_mat or wall_mat,p,high)
        for ring in [p.exterior,*p.interiors]:
            for a,b in zip(ring.coords, list(ring.coords)[1:]):
                wall(mesh,wall_mat,a,b,low,low,high,high)


def stroke(mesh, mat, a, b, y, width):
    poly = LineString([a,b]).buffer(width/2, cap_style='flat')
    mesh.polygon(mat,poly,y)


def plan(key):
    a,b,c,d=np.asarray(QUADS[key]); return lambda u,v: (1-v)*((1-u)*a+u*b)+v*((1-u)*d+u*c)


def fence(m, c, a,b,y,height=2.25,with_mesh=True):
    a,b=np.asarray(a),np.asarray(b); length=np.linalg.norm(b-a)
    if length<.5:return
    for t in np.linspace(0,1,max(2,math.ceil(length/2.6)+1)):
        p=a+(b-a)*t
        m.box_outward('ten_dark',xyz(p,y+height/2),(.065,height,.065))
    for h in (.15,height):
        m.beam('ten_dark',xyz(a,y+h),xyz(b,y+h),.045)
    if c is not None:
        wall(c,'physics',a,b,y,y,y+height,y+height)
        wall(c,'physics',b,a,y,y,y+height,y+height)
    if with_mesh:
        # Thin rails suggest chain link at play distance without an opaque green wall.
        for h in (.68,1.20,1.72):
            if h<height:m.beam('ten_mesh',xyz(a,y+h),xyz(b,y+h),.009)
        for t in np.linspace(0,1,max(2,math.ceil(length/.38)+1)):
            p=a+(b-a)*t
            m.beam('ten_mesh',xyz(p,y+.16),xyz(p,y+height-.04),.009)


def bound_strip(m,c,a,b,floor,top,width,face,cap):
    outline=LineString([a,b]).buffer(width/2,cap_style='flat')
    prism(m,outline,floor,top,face,cap)
    prism(c,outline,floor,top,'physics')


def court_separator(m,c,protected):
    # The green windscreen in the club photos divides the two banks of clay courts.
    a,b=np.array([2203.98,-664.00]),np.array([2236.60,-668.22])
    assert protected.distance(LineString([a,b]))>.17
    fence(m,c,a,b,9.42,2.10,False)
    # Fabric screen, double-sided; the existing fences on the north/east remain.
    wall(m,'ten_turf',a,b,9.55,9.55,11.34,11.34)
    wall(m,'ten_turf',b,a,9.55,9.55,11.34,11.34)


def sea_pool_wall(m,c,f,y,protected):
    # White seawall, green base/pilasters and dark cap, documented in the club album.
    a,b=f(-.063,-.116),f(1.063,-.116)
    assert protected.distance(LineString([a,b]))>.28
    base=min(y-.19,ground(*a)-.09,ground(*b)-.09)
    bound_strip(m,c,a,b,base,y+1.72,.33,'ten_plaster','ten_dark')
    n=np.array([-(b-a)[1],(b-a)[0]])/np.linalg.norm(b-a)
    for sign in (-1.,1.):
        d=n*.168*sign
        wall(m,'ten_dark',a+d,b+d,y-.02,y-.02,y+.27,y+.27,normal=(n[0]*sign,0,n[1]*sign))
    m.beam('ten_dark',xyz(a,y+1.72),xyz(b,y+1.72),.12,.43)
    for t in np.linspace(0,1,8):
        q=a+(b-a)*t
        m.box_outward('ten_turf',xyz(q,y+.79),(.38,1.61,.41))


def mapped_parts():
    d=json.loads((WORLD/CH/'buildings_and_pois.json').read_text())
    off=np.array(d['chunk_center_world_xz'])
    return {ref:[(p, Polygon(np.asarray(p['outer_ring_local'])+off,
                         [np.asarray(r)+off for r in p.get('holes_local',[])]).buffer(0))
                for b in d['buildings'] if b['ref_catastro']==ref for p in b['parts']
                if int(p['part_id'].split('part')[-1]) in ids]
            for ref,ids in REFS.items()}


def social(m,c,parts,protected):
    shell=union_all([p for _,p in parts]).difference(protected.buffer(.19))
    # Three-storey northern end; terraces follow the site as the street drops.
    tiers=[]
    for p,poly in parts:
        i=int(p['part_id'].split('part')[-1]); base=float(p['base_elevation_m'])
        level={1:15.1,3:19.6,4:21.3,5:21.0,9:19.0,10:15.8,11:18.1}[i]
        poly=poly.intersection(shell)
        tiers.append((i,base,level,poly))
    for i,base,hi,poly in sorted(tiers,key=lambda t:t[2],reverse=True):
        above=union_all([p for _,_,height,p in tiers if height>hi+.05])
        for p in forms(poly.difference(above)):
            p=orient(p,sign=1.)
            if p.area<.01:continue
            low=min(base-2.5,min(ground(x,z) for x,z in p.exterior.coords)-.38)
            prism(m,p,low+.45,hi,'ten_plaster','ten_terrace')
            prism(c,p,low,hi,'physics')
            for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):
                a,b=np.asarray(a),np.asarray(b); vec=b-a; dist=np.linalg.norm(vec)
                if dist<.27:continue
                mid=(a+b)/2; normal=np.array([vec[1],-vec[0]])/dist
                if shell.contains(Point(mid+normal*.12)):continue
                out=normal*.014
                wall(m,'ten_sandstone',a+out,b+out,low,low,base+.22,base+.22)
                wall(m,'ten_trim',a+out,b+out,hi-.19,hi-.19,hi-.035,hi-.035)
                if dist<2.3:continue
                floor=base+.5
                while floor+1.65<hi-.24:
                    n=max(1,round(dist/(2.25 if normal[0]>.35 else 3.25)))
                    for j in range(n):
                        aa=a+vec*((j+.14)/n)+normal*.028
                        bb=a+vec*((j+.83)/n)+normal*.028
                        gm=max(ground(*((aa+bb)*.5))+.04,floor)
                        if gm+.8>floor+1.50:continue
                        wall(m,'ten_dark',aa,bb,gm-.03,gm-.03,floor+1.55,floor+1.55)
                        wall(m,'ten_glass',aa+(bb-aa)*.049+normal*.009,bb-(bb-aa)*.049+normal*.009,
                             gm+.035,gm+.035,floor+1.48,floor+1.48)
                        midshade=(aa+bb)/2+normal*.023
                        m.beam('ten_trim',xyz(midshade,gm+.03),xyz(midshade,floor+1.49),.035)
                    floor+=2.65
                if normal[0]>.40 and hi>14.0:
                    band=hi-.45
                    wall(m,'ten_stripe',a+out,b+out,band-.08,band-.08,band,band)
            # The reference shows low green tiled hips at the north end, with flat terraces to the south.
            if i in (3,4,5) and p.area>18:
                for r in forms(p.buffer(-.035)):
                    def hip(q): return hi+.025+min(1.35,r.boundary.distance(Point(q))*.28)
                    surface(m,c,r,hip,'ten_roof',1.45)
                    for a,b in zip(r.exterior.coords,list(r.exterior.coords)[1:]):
                        m.beam('ten_roof_lit',xyz(a,hi+.04),xyz(b,hi+.04),.095)
            else:
                for a,b in zip(p.exterior.coords,list(p.exterior.coords)[1:]):
                    if LineString([a,b]).length<1.2:continue
                    mid=LineString([a,b]).interpolate(.5,normalized=True)
                    if above.distance(mid)<.2:continue
                    m.beam('ten_dark',xyz(a,hi+.82),xyz(b,hi+.82),.046)
                    for t in np.linspace(.04,.96,max(2,int(LineString([a,b]).length/.52))):
                        q=np.array(a)+(np.array(b)-a)*t
                        m.beam('ten_dark',xyz(q,hi+.01),xyz(q,hi+.82),.028)
    # White clock tower and thin red cornice above the terrace, as seen from the courts.
    xz=np.array([2176.7,-681.9]);
    if shell.contains(Point(xz)):
        m.box_outward('ten_plaster',xyz(xz,21.45),(2.4,4.5,2.75));m.box_outward('ten_stripe',xyz(xz,23.15),(2.48,.095,2.82))
        c.box_outward('physics',xyz(xz,21.45),(2.4,4.5,2.75))
        front=xz+np.array([1.22,0.]); y=22.36; r=.43
        for j in range(24):
            a,b=2*math.pi*j/24,2*math.pi*(j+1)/24
            m.face('ten_dark',[xyz(front,y),xyz(front+(0,r*math.cos(a)),y+r*math.sin(a)),xyz(front+(0,r*math.cos(b)),y+r*math.sin(b))],normal=(1,0,0))
        m.beam('ten_line',xyz(front+(.015,0),y), xyz(front+(.015,.21),y+.07),.036)
    return shell


def traced_deck(m,c,key,mat,y,protected):
    p=Polygon(QUADS[key]).difference(protected.buffer(.11))
    if key == 'tierra_n':
        # A narrow graded run-off meets the higher northwest corner; playing lines remain level.
        fy=lambda q: max(y,ground(*q)+.035) if q[0]<2203.7 and q[1]<-694. else y
    else:
        fy=lambda _:y
    surface(m,c,p,fy,mat,1.4)
    # Retaining fascia follows the original terrain and ends below it.
    for q in forms(p):
        q=orient(q,sign=1.)
        for ring in [q.exterior,*q.interiors]:
            n=max(3,math.ceil(ring.length/1.6)); sample=[ring.interpolate(i/n,normalized=True).coords[0] for i in range(n+1)]
            for a,b in zip(sample,sample[1:]):
                ya,yb=fy(a),fy(b); ga=min(ya-.10,ground(*a)-.07); gb=min(yb-.10,ground(*b)-.07)
                wall(m,'ten_sandstone',a,b,ga,gb,ya,yb)
                if c is not None:wall(c,'physics',a,b,ga,gb,ya,yb)
    return p


def courts(m,c,protected):
    for key,columns,y in [('tierra_n',3,9.49),('tierra_s',2,9.32)]:
        f=plan(key); p=traced_deck(m,c,key,'ten_clay',y,protected)
        # The rectangles are traced at overall scale, with regulation 23.77 x 10.97 m markings.
        for j in range(columns):
            mid=(j+.5)/columns; w=np.linalg.norm(f(1,.5)-f(0,.5)); h=np.linalg.norm(f(mid,1)-f(mid,0))
            us=.5*10.97/w; vs=.5*23.77/h
            def mark(x,z,x2,z2):
                a,b=f(mid+x,.50+z),f(mid+x2,.50+z2)
                clipped=LineString([a,b]).buffer(.046,cap_style='flat').intersection(p)
                for q in forms(clipped):m.polygon('ten_line',q,y+.025)
            for k in [-1,1]:
                mark(k*us,-vs,k*us,vs);mark(k*us*.75,-vs,k*us*.75,vs);mark(-us,k*vs,us,k*vs)
                mark(-us*.75,k*6.40/h,us*.75,k*6.40/h)
            mark(0,-6.40/h,0,6.40/h)
            a,b=f(mid-us*1.15,.50),f(mid+us*1.15,.50)
            fence(m,None,a,b,y,.96,False)
            for k in np.linspace(.01,.99,58):
                q=a+(b-a)*k; m.beam('ten_net',xyz(q,y+.1),xyz(q,y+.94),.012)
            for h_ in np.linspace(.12,.93,7):m.beam('ten_net',xyz(a,y+h_),xyz(b,y+h_),.012)
        if key=='tierra_n':
            fence(m,c,f(.12,.018),f(.985,.018),y,2.2)
            fence(m,c,f(.98,.025),f(.98,.97),y,2.2)
        else:
            fence(m,c,f(.97,.03),f(.97,.96),y,2.2)
            fence(m,c,f(.88,.97),f(.16,.97),y,2.2)


def entrance_link(m,c,points,width,high,protected):
    # Keep the sidewalk and the annex; turn around the latter to reach the deck.
    axis=LineString(points); length=axis.length
    path=axis.buffer(width/2,cap_style='flat').difference(protected.buffer(.015))
    def h(q):
        t=axis.project(Point(q))/length
        return max(ground(*q)+.015,(1-t)*(ground(*points[0])+.026)+t*high)
    surface(m,c,path,h,'ten_terrace',.42)


def pool(m,c,key,y,protected,lanes):
    p=Polygon(QUADS[key]); terrace=p.buffer(1.68,join_style='mitre')
    shell=terrace.difference(p).difference(protected.buffer(.10))
    surface(m,c,shell,lambda _:y,'ten_terrace',1.2)
    for pp in forms(terrace):
        pp=orient(pp,sign=1.)
        for a,b in zip(pp.exterior.coords,list(pp.exterior.coords)[1:]):
            if protected.distance(LineString([a,b]))<.10:continue
            lo=min(ground(*a),ground(*b),y-.17)-.08
            wall(m,'ten_sandstone',a,b,lo,lo,y,y)
            wall(c,'physics',a,b,lo,lo,y,y)
    f=plan(key); m.polygon('ten_water',p,y-.085)
    for j in range(1,lanes):
        if key=='piscina_n':a,b=f(.04,j/lanes),f(.96,j/lanes)
        else:a,b=f(j/lanes,.04),f(j/lanes,.96)
        stroke(m,'ten_water_dark',a,b,y-.082,.085)
    for a,b in zip(QUADS[key],QUADS[key][1:]+QUADS[key][:1]):stroke(m,'ten_line',a,b,y+.025,.13)
    # Boundary on the exposed sea side, without inventing a public entrance through the pool.
    q1,q2=(f(.0,-.09),f(1.,-.09)) if key!='piscina_s' else (f(1.19,.04),f(1.19,.96))
    if key=='piscina_n':sea_pool_wall(m,c,f,y,protected)
    elif protected.distance(LineString([q1,q2]))>.09:fence(m,c,q1,q2,y,1.14)


def roof_court(m,c,key,protected):
    f=plan(key); p=Polygon(QUADS[key]); assert protected.distance(p)>.08
    y=8.86; base=8.43; sides=[(0,.0),(.2,.8),(.5,1.15),(.8,.8),(1.,.0)]
    traced_deck(m,c,key,'ten_terrace',base,protected)
    for (u,a),(v,b) in zip(sides,sides[1:]):
        pts=[xyz(f(u,0),y+a+2.18),xyz(f(v,0),y+b+2.18),xyz(f(v,1),y+b+2.18),xyz(f(u,1),y+a+2.18)]
        m.face('ten_white_roof',pts,normal=(0,1,0)); m.face('ten_white_roof',[(x,h-.06,z) for x,h,z in pts],normal=(0,-1,0))
        for t in np.linspace(0,1,8):m.beam('ten_seam',xyz(f(u,t),y+a+2.195),xyz(f(v,t),y+b+2.195),.040)
    for u in (0.,1.):
        for v in np.linspace(0,1,8):
            q=f(u,v); m.box_outward('ten_dark',xyz(q,(base+y+2.18)/2),(.12,y+2.18-base,.12))
        end=.74 if key=='cubierta_oeste' and u==0. else .96
        fence(m,c,f(u,.04),f(u,end),base,1.9)
    for v in (0.,1.):
        for (u,a),(uu,b) in zip(sides,sides[1:]):
            m.beam('ten_dark',xyz(f(u,v),y+a+2.17),xyz(f(uu,v),y+b+2.17),.095)
    for u in (.21,.79):stroke(m,'ten_line',f(u,.12),f(u,.88),base+.012,.06)
    for v in (.12,.88):stroke(m,'ten_line',f(.21,v),f(.79,v),base+.012,.06)


def juvenile(m,c,parts,protected):
    f=plan('polideportiva'); y=12.18
    p=union_all([p for part,p in parts]).union(Polygon(QUADS['polideportiva'])).difference(protected.buffer(.16))
    prism(m,p,4.8,y-.16,'ten_plaster','ten_blue_border'); prism(c,p,4.75,y-.16,'physics')
    traced_deck(m,c,'polideportiva','ten_blue',y,protected)
    for a,b in [((.08,.07),(.92,.07)),((.92,.07),(.92,.93)),((.92,.93),(.08,.93)),((.08,.93),(.08,.07)),((.08,.5),(.92,.5))]:stroke(m,'ten_line',f(*a),f(*b),y+.027,.084)
    for end,d in [(.07,1),(.93,-1)]:
        for a,b in [((.25,end),(.25,end+.14*d)),((.25,end+.14*d),(.75,end+.14*d)),((.75,end+.14*d),(.75,end))]:stroke(m,'ten_line',f(*a),f(*b),y+.027,.074)
        a,b=f(.36,end-.035*d),f(.64,end-.035*d)
        m.beam('ten_line',xyz(a,y+1.35),xyz(b,y+1.35),.055)
        for q in [a,b]:m.beam('ten_line',xyz(q,y),xyz(q,y+1.35),.055)
    for i in range(32):
        a=2*math.pi*i/32;b=2*math.pi*(i+1)/32
        stroke(m,'ten_line',f(.5+.155*math.cos(a),.5+.064*math.sin(a)),f(.5+.155*math.cos(b),.5+.064*math.sin(b)),y+.027,.084)
    for a,b in [((0.,0.),(1.,0.)),((1.,0.),(1.,1.)),((1.,1.),(0.,1.)),((0.,1.),(0.,0.))]:fence(m,c,f(*a),f(*b),y,2.62)
    # Continuous pale fascia and dark glazed band on the walls below the blue upper court.
    for q in forms(p):
        q=orient(q,sign=1.)
        for a,b in zip(q.exterior.coords,list(q.exterior.coords)[1:]):
            a,b=np.array(a),np.array(b); vec=b-a; L=np.linalg.norm(vec)
            if L<3.:continue
            normal=np.array([vec[1],-vec[0]])/L; out=normal*.024
            wall(m,'ten_trim',a+out,b+out,y-.40,y-.40,y-.15,y-.15)
            for t in np.linspace(.09,.84,max(1,int(L/2.8))):
                u=a+vec*t+out; v=u+vec/L*min(1.72,L*.095)
                if min(ground(*u),ground(*v))<9.25:wall(m,'ten_glass',u,v,9.30,9.30,10.67,10.67)


def trim_native(parts):
    """Retain every original index outside the replacement parcels, including nearby houses."""
    fp=WORLD/CH/'buildings_mesh.bin'; raw=fp.read_bytes(); assert struct.unpack_from('<4sII',raw)==(b'GTAB',2,12)
    p=union_all([poly for values in parts.values() for _,poly in values]).buffer(.016)
    off=center(CH); out=bytearray(raw[:12]); cursor=12; count=0
    for _ in range(12):
        n,k=struct.unpack_from('<II',raw,cursor);cursor+=8
        v=np.frombuffer(raw,'<f4',3*n,cursor).reshape(-1,3)
        verts=raw[cursor:cursor+24*n]; cursor+=24*n
        ix=np.frombuffer(raw,'<i4',k,cursor).reshape(-1,3);cursor+=4*k
        inside=intersects_xy(p,v[:,0]+off[0],v[:,2]+off[1])[ix].all(axis=1)
        new=ix[~inside]; count+=int(inside.sum())
        out+=struct.pack('<II',n,new.size)+verts+new.tobytes()
    assert cursor==len(raw)
    assert count in (0,621), count
    if count:fp.write_bytes(out)
    print('Native GTAB triangles removed:',count)


def register(models):
    def edit(p, m=None, depth=2):
        if m is None:return json.loads(p.read_text())
        p.write_text(json.dumps(m,ensure_ascii=False,indent=depth)+'\n')
    reg=ROOT/'assets/mapa/zonas'/ZONE; reg.mkdir(parents=True,exist_ok=True)
    edit(reg/'zona.json',dict(id=ZONE,nombre='Real Sociedad de Tenis de La Magdalena y Club Juvenil El Camello',activa=True,version=1))
    edit(reg/'objetos.json',dict(items=[dict(id=k,asset_id=k,collision_asset_id=k+'_colision',collision_layer=4,
                snap_to_ground=False,pos_xz=ORIGIN.tolist(),is_building=building) for k,_,_,building in models]))
    ip=ROOT/'assets/mapa/indice_zonas.json';i=edit(ip)
    if ZONE not in i['zonas']:i['zonas'].append(ZONE);edit(ip,i)
    cp=ROOT/'assets/biblioteca/catalogo/indice.json';c=edit(cp)
    for k,_,_,_ in models:
        for name in [k,k+'_colision']:c['recursos']['modelos'][name]=f'{ASSETS}/{name}.glb'
    edit(cp,c,1)


def main():
    parts=mapped_parts(); assert list(map(len,parts.values()))==[7,3]
    road,mark,path=native(CH); forbidden=union_all([road,mark,path]);
    main,maincol,young,youngcol,out,outcol=(Mesh() for _ in range(6))
    social(main,maincol,parts['8034008VP3183C'],forbidden)
    juvenile(young,youngcol,parts['8034003VP3183C'],forbidden)
    courts(out,outcol,forbidden)
    court_separator(out,outcol,forbidden)
    entrance_link(out,outcol,[(2196.6,-690.7),(2201.3,-690.7)],1.65,9.49,forbidden)
    entrance_link(out,outcol,[(2227.8,-729.7),(2225.1,-733.7),(2224.5,-744.8),(2230.2,-748.2)],2.1,8.43,forbidden)
    for k,y,lanes in [('piscina_s',7.69,4),('piscina_n',6.95,5),('piscina_infantil',6.71,0)]:pool(out,outcol,k,y,forbidden,lanes)
    for k in ['cubierta_oeste','cubierta_este']:roof_court(young,youngcol,k,forbidden)
    models=[('tenis_magdalena_sede',main,maincol,True),('tenis_magdalena_juvenil',young,youngcol,True),('tenis_magdalena_exterior',out,outcol,False)]
    d=ROOT/ASSETS;d.mkdir(parents=True,exist_ok=True)
    for k,m,c,_ in models:
        for mesh,name in [(m,k),(c,k+'_colision')]:
            for verts in mesh.b.values():
                for i,(x,y,z,*tail) in enumerate(verts):verts[i]=(x-ORIGIN[0],y,z-ORIGIN[1],*tail)
            glb(d/(name+'.glb'),mesh,{},name)
    trim_native(parts);register(models)
    fp=ROOT/'game/scripts/assets/FacadeBuilder.gd';s=fp.read_text()
    ids=[p['part_id'] for values in parts.values() for p,_ in values]
    ins=''.join(f'\n\t"{i}": true,' for i in ids if '"'+i+'"' not in s)
    fp.write_text(s.replace('const CUSTOM_LANDMARK_PART_IDS := {','const CUSTOM_LANDMARK_PART_IDS := {'+ins,1))


if __name__=='__main__':main()
