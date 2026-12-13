"""Steps, landing walls and beach access at Mataleñas. See docs/MATALENAS_PLAYA.md."""
from itertools import pairwise

import numpy as np
from PIL import Image, ImageDraw
from shapely import LineString, Point, Polygon, constrained_delaunay_triangles, union_all

from bolera_mateo import save
from hernan_cortes import ROOT, SIDEWALK, WORLD, ground, lines, read
from mortera_iglesia import MATS, Mesh, glb, norm
from parque_vaca import forms, native

ZONE = 'sardinero/playa_matalenas'
ASSET = f'assets/biblioteca/local/{ZONE}/modelos'
ORIGIN = np.array([1058., -2570.])
CHUNKS = ('c_31_16', 'c_31_17')
ROUTE_IDS = ('1560098312', '88412317', '1383763326', '1383763335', '1383763132')
SPUR_IDS = ('1385367365', '1385367366')
MATS.update({f'mat_{k}': (color, .91, metal, tex) for k, color, metal, tex in (
    ('grit', 'e5dcc3', 0, 'mat_grit'), ('riser', 'b9ac8f', 0, 'mat_grit'),
    ('ashlar', 'd8caac', 0, 'mat_ashlar'), ('cope', 'bbb096', 0, 'mat_grit'),
    ('green', '40583f', .24, None), ('sand', 'd4bc8f', 0, 'mat_sand'),
    ('rock', '989284', 0, 'mat_rock'), ('rock_dark', '756d5e', 0, 'mat_rock'),
)})


def textures():
    rng = np.random.default_rng(283173)
    out = {}
    for k, base, detail, blur in [('grit', 208, 25, 5), ('sand', 234, 8, 4), ('rock', 218, 11, 15), ('ashlar', 233, 9, 3)]:
        im = Image.new('L', (512, 512), base)
        d = ImageDraw.Draw(im)
        if k == 'ashlar':
            d.rectangle((0, 0, 511, 511), fill=144)
            for j in range(12):
                for i in range(-1, 7):
                    x = round((i - (j % 2) * .48) * 512/6)
                    d.rectangle((x+2, round(j*512/12)+2, x+83, round((j+1)*512/12)-2), fill=int(rng.integers(211, 244)))
        broad = np.asarray(Image.fromarray(np.uint8(rng.integers(110, 146, (16, 16)))).resize((512,512), Image.Resampling.BICUBIC), dtype=float)-128
        noise = rng.normal(0, detail, (512,512)) + broad * blur/12
        out['mat_'+k] = Image.fromarray(np.uint8(np.clip(np.asarray(im)+noise, 0, 255))).convert('RGB')
    return out


def path(ids):
    out = []
    for i in ids:
        for chunk in CHUNKS:
            for e, line in lines(chunk, 'pedestrian_zones.json', 'walkways', 'points_local'):
                if e['osm_id'] != i:
                    continue
                q = list(line.coords)
                if out and np.linalg.norm(np.array(q[-1])-out[-1]) < .01:
                    q.reverse()
                if out and np.linalg.norm(np.array(q[0])-out[-1]) > .01:
                    raise ValueError(f'Discontinuous Mataleñas path at {i}: {q[0]} != {out[-1]}')
                for p in q:
                    if not out or np.linalg.norm(np.array(p)-out[-1]) > .15:
                        out.append(np.array(p))
    return np.asarray(out)


def xyz(p, y):
    return (p[0]-ORIGIN[0], y, p[1]-ORIGIN[1])


def floor_face(mesh, key, a, b, c, d):
    mesh.face(key, [a, b, c], normal=np.cross(np.array(c)-a, np.array(b)-a) * np.sign(np.cross(np.array(c)-a, np.array(b)-a)[1]))
    n = np.cross(np.array(d)-a, np.array(c)-a)
    mesh.face(key, [a, c, d], normal=n*np.sign(n[1]))


def offsets(p, half):
    tangents = np.array([norm(b-a) for a,b in pairwise(p)])
    n = np.stack([-tangents[:,1], tangents[:,0]], axis=1)
    return np.array([n[0]*half,*[norm(a+b) * min(half*1.62, half / max(.01, np.dot(norm(a+b), a))) for a,b in pairwise(n)],n[-1]*half])


def profile(p, extra):
    # Fit the native path and terrain, including the high side. Bound the slope
    # in both directions without flattening the switchbacks into each other.
    edge = offsets(p, .83)
    y = np.array([max(ground(*q) for q in (a, a+.75*v, a-.75*v)) + SIDEWALK + extra for a,v in zip(p,edge)])
    dist = np.linalg.norm(np.diff(p,axis=0), axis=1)
    for j in range(len(y)-2,-1,-1):
        y[j] = max(y[j], y[j+1]-.58*dist[j])
    for j in range(1,len(y)):
        y[j] = max(y[j], y[j-1]-.62*dist[j-1])
    return y


def platform_ends(p, y):
    junction = np.argmin(np.linalg.norm(p-SPUR[0],axis=1))
    corners = {junction:1.55}
    if len(p)>8:
        # The tight lower U-turn has two flights close together in plan.
        # Give it a separate level landing so sloping faces cannot overlap.
        corners[np.argmin(np.linalg.norm(p-[1054.05,-2590.478],axis=1))]=1.55
    ps,ys=[],[]
    for j,(a,b) in enumerate(pairwise(p)):
        ps.append(a);ys.append(y[j])
        length=np.linalg.norm(b-a)
        def landing(t,at):
            ps.append(a+(b-a)*t);ys.append(y[at])
        if j in corners and j!=0:landing(min(.44,corners[j]/length),j)
        if j+1 in corners:landing(1-min(.44,corners[j+1]/length),j+1)
    return np.asarray([*ps,p[-1]]),np.asarray([*ys,y[-1]])


def stairs(p, y, mesh, col, count, spur=False):
    width = np.ones(len(p)) * 1.25
    width[0] = 1.1
    if not spur:
        width[-1] = 1.10
    ed = offsets(p, 1.)*width[:,None]
    dist = np.linalg.norm(np.diff(p,axis=0), axis=1)
    dy = abs(np.diff(y))
    flights = (dist>=.9)&(dy>.07)
    weights = np.where(flights, np.maximum(dist*.55, dy*3.2), 0)
    target = count * weights/weights.sum()
    ns = np.floor(target).astype(int)
    for i in np.argsort(-(target-ns), kind='stable')[:count-ns.sum()]: ns[i]+=1
    assert ns.sum()==count
    for i,(a,b) in enumerate(pairwise(p)):
        u,v=ed[i:i+2]; hi,lo=y[i:i+2]
        def q(t, s, h):return xyz(a+(b-a)*t+(u+(v-u)*t)*s,h)
        def h(t):return hi+(lo-hi)*t
        # Walkable collision follows the tread noses, not the stone risers.
        floor_face(col,'physics',q(0,-1,hi),q(1,-1,lo),q(1,1,lo),q(0,1,hi))
        n = int(ns[i]); prev = hi
        for step in range(max(n,1)):
            t0,t1=step/max(1,n),(step+1)/max(1,n)
            if n:
                top=h(t0) if hi>=lo else h(t1)
                end=top
            else:
                top,end=h(t0),h(t1)
            floor_face(mesh,'mat_grit',q(t0,-1,top),q(t1,-1,end),q(t1,1,end),q(t0,1,top))
            if n and step==0 and hi<lo:
                mesh.face('mat_riser',[q(0,-1,hi),q(0,1,hi),q(0,1,top),q(0,-1,top)], normal=(a[0]-b[0],0,a[1]-b[1]))
            if n and hi>=lo:
                mesh.face('mat_riser',[q(t1,-1,h(t1)),q(t1,1,h(t1)),q(t1,1,end),q(t1,-1,end)],normal=(b[0]-a[0],0,b[1]-a[1]))
            elif n and step:
                mesh.face('mat_riser',[q(t0,-1,prev),q(t0,1,prev),q(t0,1,top),q(t0,-1,top)],normal=(a[0]-b[0],0,a[1]-b[1]))
            for side in (-1,1):
                # Follow the actual terrain under both exposed slab edges.
                def bed(t):
                    p0=a+(b-a)*t+(u+(v-u)*t)*side
                    return min(ground(*p0)-.23, h(t)-.23)
                A,B=q(t0,side,top),q(t1,side,end)
                direction=norm((u+v)*side)
                mesh.face('mat_ashlar',[q(t0,side,bed(t0)),q(t1,side,bed(t1)),B,A],normal=(direction[0],0,direction[1]))
            prev=end
        for side in (-1,1):
            # Leave the through path and the branch opening clear. At the branch
            # only the rail on the away side spans the junction.
            if not spur and (i==0 or i>=len(p)-3):continue
            if not spur and min(np.linalg.norm(a-SPUR[0]),np.linalg.norm(b-SPUR[0]))<.02:
                mid=(a+b)*.5+.91*(u+v)*.5*side
                if LineString(SPUR[:2]).distance(Point(mid)) < 1.38:continue
            if spur and i==0:continue
            rail = .91 * side
            # Hairpin miters can fold across the opposite flight. Replace those
            # short inside gaps with the clearance of the adjoining landing.
            rail_line = LineString([a+u*rail,b+v*rail])
            if any(rail_line.distance(LineString([p[j],p[j+1]])) < .53
                   for j in range(len(p)-1) if j!=i):continue
            upslope = ground(*(a+.87*u*side))+ground(*(b+.87*v*side)) > ground(*a)+ground(*b)+.6
            plinth = .16 if upslope else .025
            if upslope:
                for s in (.86,1.):
                    x,z=norm((u+v)*side*(1 if s==1. else -1))
                    mesh.face('mat_ashlar',[q(0,s*side,hi-.02),q(1,s*side,lo-.02),q(1,s*side,lo+plinth),q(0,s*side,hi+plinth)],normal=(x,0,z))
                floor_face(mesh,'mat_cope',q(0,.86*side,hi+plinth),q(1,.86*side,lo+plinth),q(1,side,lo+plinth),q(0,side,hi+plinth))
            for offset,gauge in ((.30,.035),(.59,.038),(.92,.068)):
                mesh.beam('mat_green',q(0,rail,hi+plinth+offset),q(1,rail,lo+plinth+offset),gauge)
            for t in np.arange(0,1,1/max(1,round(dist[i]/1.85))):
                mesh.beam('mat_green',q(t,rail,h(t)+plinth-.04),q(t,rail,h(t)+plinth+.94),.059)
            A,B=q(0,rail,hi-.075),q(1,rail,lo-.075)
            x,z=norm(-(u+v)*side)
            col.face('physics',[A,B,q(1,rail,lo+plinth+.92),q(0,rail,hi+plinth+.92)],normal=(x,0,z))
    return int(ns.sum())


PATH,SPUR = path(ROUTE_IDS),path(SPUR_IDS)


def concha(mesh,col):
    # Georeferenced from the 80 m PNOA crop, not a symmetrical semicircle.
    edge = np.asarray([(1058.2,-2595.15),(1059.9,-2594.58),(1061.55,-2593.83),(1063.15,-2592.95),
                      (1064.73,-2591.86),(1066.1,-2590.63),(1067.55,-2589.12),(1069.08,-2587.28),(1071.75,-2584.75)])
    ed = -offsets(edge,1.)
    for i,(a,b) in enumerate(pairwise(edge)):
        u,v=ed[i:i+2]
        for tier in range(4):
            inner=.54*tier-.29; outer=inner+.54
            def vtx(p,k,t,dy=0.):
                pos=p+t*k
                return xyz(pos,ground(*pos)+.19*(4-tier)+dy)
            A,B,C,D=vtx(a,u,inner),vtx(b,v,inner),vtx(b,v,outer),vtx(a,u,outer)
            floor_face(mesh,'mat_cope',A,B,C,D)
            x,z=norm(u+v)
            mesh.face('mat_riser',[D,C,np.asarray(C)-[0,.195,0],np.asarray(D)-[0,.195,0]],normal=(x,0,z))
        # The curved seat is step-height geometry, with continuous access to the open sand.
        def cpt(p,n,d):
            q=p+d*n
            return xyz(q,ground(*q)+np.interp(d,[-.29,1.87],[.73,.09]))
        floor_face(col,'physics',cpt(a,u,-.29),cpt(b,v,-.29),cpt(b,v,1.87),cpt(a,u,1.87))
        x,z=norm(u+v)
        # Back wall of the concha drops to terrain, without a floating black slit.
        A,B=cpt(a,u,-.29),cpt(b,v,-.29)
        mesh.face('mat_ashlar',[A,B,np.asarray(B)-[0,.94,0],np.asarray(A)-[0,.94,0]],normal=(-x,0,-z))


def cove(mesh):
    # Beach/backshore footprint from PNOA (NW and SE walls, then the shore).
    # Pixel tracing from the wide IGN tile (959,-2840), 3 px/m.
    sand_px = [(279,693),(279,723),(289,753),(309,778),(346,788),(386,773),
               (423,752),(470,738),(512,719),(570,686),(625,656),(686,626),
               (742,598),(812,565),(877,541),(943,507),(960,454),(953,391),
               (921,319),(880,250),(849,168),(813,102),(784,49),(748,45),
               (697,103),(654,172),(587,228),(539,261),(484,285),(446,315),
               (397,368),(354,409),(335,470),(312,538),(295,613)]
    sand = Polygon([(959+x/3,-2840+z/3) for x,z in sand_px]).buffer(0)
    avoid = union_all([LineString(PATH).buffer(1.36),LineString(SPUR).buffer(1.34)])
    sand=sand.difference(avoid)
    # Use the same triangle lattice as the terrain, including the diagonal.
    # Subdividing at arbitrary points makes thin grass patches through the sand.
    for x in range(1048,1284,5):
        for z in range(-2840,-2574,5):
            a,b,c,d=(x,z),(x+5,z),(x+5,z+5),(x,z+5)
            for tile in (Polygon([a,b,c]), Polygon([a,c,d])):
                for q in forms(sand.intersection(tile)):
                    for t in constrained_delaunay_triangles(q).geoms:
                        pts=[xyz(v,ground(*v)+.025) for v in t.exterior.coords[:3]]
                        n=np.cross(np.asarray(pts[1])-pts[0],np.asarray(pts[2])-pts[0])
                        mesh.face('mat_sand',pts,normal=n*np.sign(n[1]))
    rng=np.random.default_rng(6703)
    # Rock facets are seated on the native bluff and kept off both public routes.
    bank_px = [[(275,740),(267,688),(273,629),(280,587),(298,525),(320,470),(338,415),(369,371),(403,335),(438,299),(473,272),(515,254),(567,229),(602,202)],
               [(327,788),(359,795),(387,786),(420,769),(454,752),(486,739),(522,725),(558,709),(594,690),(631,673),(671,650),(704,634),(739,617),(781,599),(825,575),(870,553),(909,532)]]
    banks=[[(959+x/3,-2840+z/3) for x,z in line] for line in bank_px]
    for ridge in banks:
        for a,b in pairwise(np.asarray(ridge)):
            tangent=norm(b-a); side=np.asarray([-tangent[1],tangent[0]])
            for t in np.sort(rng.uniform(0,1,round(np.linalg.norm(b-a)/1.2)+1)):
                q=a+(b-a)*t+side*rng.uniform(-1.95,2.45)
                r=rng.uniform(.75,3.55)
                if avoid.distance(Point(q))<r+.6:continue
                y=ground(*q); pts=[]
                for theta in np.arange(7)*np.pi*2/7:
                    pos=q+r*rng.uniform(.7,1.22)*np.array([np.cos(theta),np.sin(theta)])
                    pts.append(xyz(pos,ground(*pos)-.32))
                top=xyz(q+side*.36,y+r*rng.uniform(.16,.51))
                for j,(A,B) in enumerate(pairwise([*pts,pts[0]])):
                    d=np.cross(np.asarray(B)-A,np.asarray(top)-A)
                    mesh.face('mat_rock_dark' if (j%4==0) else 'mat_rock',[A,B,top],normal=d*np.sign(d[1]))


def build():
    assert 26 <= len(PATH) <= 28, len(PATH)
    visual,physics,cove_m,cove_p=Mesh(),Mesh(),Mesh(),Mesh()
    y=profile(PATH,.16)
    # Native ties: step-free blends at the top and at the beach path end.
    y[0]=ground(*PATH[0])+SIDEWALK+.005
    y[-1]=ground(*PATH[-1])+SIDEWALK+.005
    junction = np.argmin(np.linalg.norm(PATH-SPUR[0],axis=1))
    y[junction] += 1.26
    # Limit slope at the inside edge of each hairpin, not at its centerline.
    def limit(p,h):
        side = offsets(p,1.)*1.25
        arcs = np.minimum(np.linalg.norm(np.diff(p+side,axis=0),axis=1),np.linalg.norm(np.diff(p-side,axis=0),axis=1))
        for i in reversed(range(len(arcs))): h[i]=max(h[i],h[i+1]-.58*arcs[i])
        for i,L in enumerate(arcs): h[i+1]=max(h[i+1],h[i]-.58*L)
        return h
    y=limit(PATH,y)
    ps,ys=platform_ends(PATH,y)
    def inner_grade(p,h,max_grade=.44):
        side=offsets(p,1.)*1.25
        v=np.diff(p,axis=0);length=np.linalg.norm(v,axis=1)
        run=length-abs(np.sum(np.diff(side,axis=0)*v,axis=1))/length
        run=np.maximum(.04,run)
        for i in reversed(range(len(run))):h[i]=max(h[i],h[i+1]-max_grade*run[i])
        for i in range(len(run)):h[i+1]=max(h[i+1],h[i]-max_grade*run[i])
        return h
    ys=inner_grade(ps,ys)
    # The spur is a short lookout, not a second way down to the beach.
    sy=ys[np.argmin(np.linalg.norm(ps-SPUR[0],axis=1))] - np.array([0.,.08,.25,.52])
    branch,bs=SPUR,inner_grade(SPUR,sy)
    # Feather the last landing to beach grade instead of leaving a raised lip.
    # The upper end of the connector belongs to the landing, not the beach.
    toe=np.asarray([[1056.12,-2597.96],[1057.83,-2600.]])
    ps=np.vstack([ps,toe]);ys=np.r_[ys,[ground(*q)+.06 for q in toe]]
    ys[-1]=ground(*toe[-1])-.025;ys[-2]=ground(*toe[-2])+.075
    print('Stair treads', stairs(ps,ys,visual,physics,156),'spur',stairs(branch,bs,visual,physics,5,True))
    concha(cove_m,cove_p);cove(cove_m)
    road=union_all([native(chunk)[0] for chunk in CHUNKS])
    for name,m,c in [('escalinata_matalenas',visual,physics),('concha_matalenas',cove_m,cove_p)]:
        for layer,mesh in ((name,m),(name+'_col',c)):
            for data in mesh.b.values():
                t=np.asarray(data).reshape(-1,3,8)[:,:,[0,2]]+ORIGIN
                assert not any(Polygon(q).intersects(road) for q in t),f'{layer}: GTAR overlap'
    return (visual,physics,cove_m,cove_p), y, sy


def main():
    (visual,physics,cove_m,cove_p),_,_=build()
    folder=ROOT/ASSET;folder.mkdir(parents=True,exist_ok=True)
    imgs=textures(); names=['escalinata_matalenas','concha_matalenas']
    for name,m,c in zip(names,[visual,cove_m],[physics,cove_p]):
        glb(folder/f'{name}.glb',m,imgs,name); glb(folder/f'{name}_col.glb',c,{},name+'_col')
    site=ROOT/'assets/mapa/zonas'/ZONE;site.mkdir(parents=True,exist_ok=True)
    save(site/'zona.json',dict(id=ZONE,nombre='Playa de Mataleñas y escalinata',activa=True,version=1))
    save(site/'objetos.json',dict(items=[dict(id=k,asset_id=k,pos_xz=ORIGIN.tolist(),snap_to_ground=False,is_building=True,collision_asset_id=k+'_col',collision_layer=4) for k in names]))
    p=ROOT/'assets/biblioteca/catalogo/indice.json';d=read(p)
    d['recursos']['modelos'].update({k:f'{ASSET}/{k}.glb' for key in names for k in (key,key+'_col')});save(p,d,1)
    p=ROOT/'assets/mapa/indice_zonas.json';d=read(p)
    if ZONE not in d['zonas']:d['zonas'].append(ZONE);save(p,d)


if __name__=='__main__':main()
