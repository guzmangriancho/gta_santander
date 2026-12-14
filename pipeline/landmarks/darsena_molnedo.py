"""PNOA-traced hard shore of Puertochico, with localized terrain/collision cuts."""
import argparse
import math
import json
import struct

import numpy as np
from shapely import segmentize, union_all
from shapely.geometry import LineString, Point, Polygon, box
from shapely.geometry.polygon import orient

import pereda_cantil as pereda
from canon import DRESSED_STONE, texture
from mortera_iglesia import MATS, Mesh, glb
from pipeline.tunnels.geometry import triangles
from pipeline.tunnels.mesh_io import Terrain, clip_triangles, GLB, split_glb

BASE='3925c3fbbcdfa38653eccacf1df72ef1131af6af'
ID='darsena_molnedo'
ZONE='centro/'+ID
ROOT=pereda.ROOT
CENTERS={'c_30_11':(558,0,190),'c_30_12':(558,0,-310),'c_31_11':(1058,0,190)}
# From the geometric top of coping in IGN PNOA, corroborated with a separate image.
# No floating pontoons, clubhouse or footbridge are baked into the solid shore.
BOTTOM=[(323.71,25.17),(340,27.1),(455,41.1),(582,56.7),(693,69.6),
        (707,71.2),(710.8,70.0),(712.0,67.0),(711.4,64.5),(707.8,62.6)]
INNER=[(707.8,62.6),(690,60.2),(686.4,53.7),(594,42.0),(455,24.6),(343.0,10.7)]
WEST=[(343.0,10.7),(346.0,-32.4),(401.5,-75.5)]
NORTH=[(401.5,-75.5),(503.6,-64.0),(588,-54.2),(652,-47.2),(723.5,-40.4),
       (746,-37.6),(775,-34.1),(803.0,-19.8),(805,-20.0)]
# East ramp/apron is solid only to the photographed wall, not the dry shadow.
EAST=[(805,-20.0),(809.0,-18.6),(806.9,-11.4),(799.8,34.0),
      (803.6,35.2),(797.6,78.2),(798.5,82.9),(825,86.0)]
SEAM=[(825,73),(819,55),(816.6,44.0),(816,-7),(820,-30),(820,-39),
      (805,-45),(760,-50),(724,-50.7),(650,-57.1),(586,-64.2),(503,-75.0),
      (405,-88),(390,-81),(367,-62),(336,-37),(329,-25),(325,-12),
      (323.71,16.6)]
LINE=LineString(BOTTOM+INNER[1:]+WEST[1:]+NORTH[1:]+EAST[1:]); LAND=LineString(SEAM)
DECK=orient(Polygon(list(LINE.coords)+SEAM)); assert DECK.is_valid
BASIN=Polygon(INNER[::-1]+[(716.0,56.0),(792,65),(798.5,82.9)]+EAST[::-1][1:]+NORTH[::-1][1:]+WEST[::-1][1:]); assert BASIN.is_valid
# Buffer outboard only locally; no dry landfill added at the entrance.
REPLACE=union_all([DECK,BASIN,LINE.buffer(8.5,cap_style='flat')]).difference(box(280,0,323.71,110))
FAR_WATER=REPLACE.difference(DECK.union(LAND.buffer(1.3)))
MATS.update({'mol_granito':('cbc3b2',.96,0,'granito'), 'mol_mortero':('c5b9a1',.94,0,'hormigon'),
             'mol_piedra':('988b73',.97,0,'silleria'), 'mol_humedad':('625f4d',.97,0,'silleria'),
             'mol_corona':('aea798',.97,0,'silleria'), 'mol_corona_top':('b8b1a2',.96,0,'silleria'),
             'mol_hierro':('444744',.82,.35,None),'mol_rojo':('ae382d',.65,.10,None),
             'mol_blanco':('dddcd2',.72,.15,None),'mol_junta':('544f45',.98,0,None)})
SOUTH_CAP=LineString([(362,29.6),(455,41.0),(582,56.55),(693,69.35),(707.1,71.0)])
SOUTH=Polygon(BOTTOM+INNER[1:]+[(340,16.7),(323.71,14.1)])

def terrain_at(q):
    x,z=q; return TERRAINS['c_30_12' if z< -60 else 'c_31_11' if x>808 else 'c_30_11'].point(q)


def on_south(x,z):
    return x>338 and z>9.5+.121*(x-343)


def height(q):
    x,z=q
    if on_south(x,z):
        # The end of the real solid quay drops to a slipway beside its raised cap.
        return float(np.interp(x,[339,370,490,585,630,660,676,693,707,712],[3.80,3.91,3.72,3.52,3.40,2.92,1.90,1.12,.86,.84]))
    y=np.interp(x,[323.71,345,400,500,600,705,746,805,825],[3.80,3.83,3.97,3.9,4.0,4.13,4.43,4.38,4.03])
    if x>=748 and z>-31:
        blend=np.clip((z+31)/17,0,1)*np.clip((819-x)/9,0,1)
        y=y*(1-blend)+(1.25 if z<40 else 1.65)*blend
    d=LAND.distance(Point(q)); w=max(0,1-d/4)
    y=(1-w)*y+w*terrain_at(q)
    if x<330 and z>=15:
        old=pereda.grade((323.71,z)); y=old+(y-old)*(x-323.71)/6.29
    return float(y)


def chunk_box(c):
    x,_,z=c; return box(x-250,z-250,x+250,z+250)


def geom(deck,c):
    m,p=Mesh(),Mesh(); a=c[[0,2]]
    def xyz(q,y): return (q[0]-a[0],y,q[1]-a[1])
    def surface(poly,mat,level,phys=True,scale=2.5):
        if poly.is_empty or poly.area<1.e-8:return
        x0,z0,x1,z1=poly.bounds
        for x in range(int(np.floor(x0)),int(np.ceil(x1)),3):
            for z in range(int(np.floor(z0)),int(np.ceil(z1)),3):
                for f in triangles(poly.intersection(box(x,z,x+3,z+3))):
                    t=[xyz(q,level(q)) for q in f]
                    n=np.cross(np.subtract(t[1],t[0]),np.subtract(t[2],t[0])); n*=np.sign(n[1]);
                    m.face(mat,t,[(q[0]/scale,q[1]/scale) for q in f],n)
                    if phys:p.face('physics',t,normal=n)
    footing=deck.intersection(SOUTH)
    surface(footing,'mol_mortero',height)
    surface(deck.difference(SOUTH),'mol_granito',height,scale=2.1)
    for chain in (BOTTOM,INNER,WEST,NORTH,EAST):
        line=LineString(chain)
        for s,t in zip(chain,chain[1:]):
            run=line.project(Point(s)); d=np.subtract(t,s); L=np.linalg.norm(d); d=d/L
            # Use identical module boundaries in both chunks at X=808/Z=-60.
            for j in range(int(np.ceil(L/1.45))):
                u,v=np.array(s)+d*min(j*1.45,L),np.array(s)+d*min((j+1)*1.45,L)
                piece=LineString([u,v]).intersection(chunk_box(c))
                if piece.geom_type!='LineString' or piece.is_empty:continue
                u,v=np.array(piece.coords[0]),np.array(piece.coords[-1]); mid=(u+v)*.5
                if not chunk_box(c).covers(Point(mid)):continue
                n=np.array([-d[1],0,d[0]])
                if DECK.covers(Point(mid+np.array([n[0],n[2]])*.16)): n=-n
                HU,HV=height(u),height(v)
                lo=-.90
                overhang=chain is NORTH and 415<mid[0]<729
                # Slight setback in the historic quay gallery under the Castelar deck.
                shift=-np.array([n[0],n[2]])*(.83 if overhang else 0.)
                for mat,h0,h1,move in [('mol_humedad',lo,.45,shift),('mol_piedra',.45,None,shift),('mol_corona',None,None,np.zeros(2))]:
                    aa,bb=(HU-.24,HV-.24) if h0 is None else (h0,h0)
                    yy,zz=(HU,HV) if h0 is None else (HU-.24,HV-.24) if h1 is None else (h1,h1)
                    if yy<=aa or zz<=bb:continue
                    x0=run+float(np.dot(u-s,d)); x1=run+float(np.dot(v-s,d))
                    m.face(mat,[xyz(u+move,aa),xyz(v+move,bb),xyz(v+move,zz),xyz(u+move,yy)],[(x0/3,aa/2.6),(x1/3,bb/2.6),(x1/3,zz/2.6),(x0/3,yy/2.6)],n)
                p.face('physics',[xyz(u,lo),xyz(v,lo),xyz(v,HV),xyz(u,HU)],normal=n)
                if overhang and int((run+j*1.45)/1.45)%3==1:
                    for q in [mid]:
                        m.box('mol_piedra',xyz(q-.24*np.array([n[0],n[2]]),(height(q)-.32+.43)/2),(.58,height(q)-.75,.87),-np.arctan2(d[1],d[0]))
    # The narrow raised stone parapet is not a broad terrain ridge.
    cap=SOUTH_CAP.buffer(.80,cap_style='flat').intersection(deck)
    surface(cap,'mol_corona_top',lambda q: max(height(q)+.65,3.84),scale=2.4)
    for sign in [1,-1]:
        side=SOUTH_CAP.offset_curve(sign*.80).intersection(chunk_box(c))
        if side.geom_type!='LineString' or side.is_empty:continue
        for u,v in zip(list(segmentize(side,2).coords),list(segmentize(side,2).coords)[1:]):
            d=np.subtract(v,u); n=np.array([-d[1],0,d[0]])*sign
            f=[xyz(u,height(u)),xyz(v,height(v)),xyz(v,max(height(v)+.65,3.84)),xyz(u,max(height(u)+.65,3.84))]
            m.face('mol_piedra',f,normal=n);p.face('physics',f,normal=n)
    # Close the butt ends and cap the beacon pedestal. Its footing meets the water.
    for q,adj,facing in [(SOUTH_CAP.coords[0],SOUTH_CAP.coords[1],-1),(SOUTH_CAP.coords[-1],SOUTH_CAP.coords[-2],-1)]:
        if not chunk_box(c).covers(Point(q)):continue
        d=np.subtract(adj,q);d/=np.linalg.norm(d); n=np.array([-d[1],d[0]])*.80
        u,v=np.subtract(q,n),np.add(q,n)
        f=[xyz(u,height(u)),xyz(v,height(v)),xyz(v,max(height(v)+.65,3.84)),xyz(u,max(height(u)+.65,3.84))]
        m.face('mol_piedra',f,normal=(facing*d[0],0,facing*d[1]));p.face('physics',f,normal=(facing*d[0],0,facing*d[1]))
    if chunk_box(c).contains(Point(707.1,67.35)):
        q=(707.1,67.35); X,Y,Z=xyz(q,0)
        m.lathe('mol_piedra',(X,.39,Z),3.2,3.65,[(0,1),(.84,.64),(.89,.67),(1,.65)],16)
        p.lathe('physics',(X,.39,Z),3.2,3.65,[(0,1),(1,.65)],14)
        m.disc('mol_corona_top',(X,4.04,Z),2.09,(0,1,0),16);p.disc('physics',(X,4.04,Z),2.09,(0,1,0),16)
        m.cylinder('mol_blanco',(X,4.04,Z),.17,2.34);m.cylinder('mol_rojo',(X,6.38,Z),.29,1.68)
    # Metal ties are decorative, low enough to stay out of the walking band.
    for x in range(355,677,13):
        z=11+(x-343)*.125+1.05; q=(x,z)
        if deck.contains(Point(q)):
            yy=height(q)
            m.lathe('mol_hierro',xyz(q,yy),.25,.38,[(0,1),(.18,1),(.27,.58),(.71,.55),(.78,.85),(1,.83)],9)
    # Dark recessed arches and their stone voussoirs, under the Castelar coping.
    line=LineString(NORTH)
    for station in np.arange(18,326,4.35):
        point=line.interpolate(station); q=np.array([point.x,point.y]); q0=line.interpolate(station-.4);q1=line.interpolate(station+.4)
        d=np.array([q1.x-q0.x,q1.y-q0.y]);d/=np.linalg.norm(d);n=np.array([-d[1],d[0]])
        if not chunk_box(c).buffer(-2.5).covers(point):continue
        a=q-n*.59; zbase=.03; spring=max(1.70,height(q)-1.85); normal=(n[0],0,n[1]); radius=1.44
        def j(u,y,offset=0):return xyz(a+d*u+n*offset,y)
        m.face('mol_junta',[j(-radius,zbase),j(radius,zbase),j(radius,spring),j(-radius,spring)],normal=normal)
        for i in range(10):
            tt=[i*math.pi/10,(i+1)*math.pi/10]; inner=[j(radius*math.cos(k),spring+radius*.78*math.sin(k)) for k in tt]
            outer=[j((radius+.22)*math.cos(k),spring+(radius+.22)*.78*math.sin(k),.066) for k in tt]
            m.face('mol_junta',[j(0,spring),*inner],normal=normal)
            m.face('mol_piedra',[inner[0],inner[1],outer[1],outer[0]],normal=normal)
    return m,p


def nonempty(poly):
    return [] if poly.is_empty else [poly] if poly.geom_type=='Polygon' else [q for v in poly.geoms for q in nonempty(v)] if hasattr(poly,'geoms') else []


def read_terrain(d,c,base):
    path=d/'terrain_contour.bin'
    if d.name=='c_30_11':
        raw=pereda.original(base,path);sig,v,n,k=struct.unpack_from('<4sIII',raw);assert (sig,v)==(b'GTCT',1)
        a=np.c_[np.frombuffer(raw,'<f4',3*n,16).reshape(-1,3),np.frombuffer(raw,'<f4',3*n,16+12*n).reshape(-1,3)].astype(float)
        a[:,:3]+=c;return a[np.frombuffer(raw,'<u4',k,16+24*n).reshape(-1,3)]
    v,n=TERRAINS[d.name].v.reshape(2,-1,3); r,cc=np.mgrid[:100,:100]; a=(r*101+cc).ravel()
    return np.c_[v,n][np.vstack((np.c_[a,a+1,a+102],np.c_[a,a+102,a+101]))]


def encode_terrain(path,faces,c):
    v,ii=np.unique(np.round(faces.reshape(-1,6),6),axis=0,return_inverse=True); v[:,:3]-=c
    path.write_bytes(struct.pack('<4sIII',b'GTCT',1,len(v),ii.size)+v[:,:3].astype('<f4').tobytes()+v[:,3:].astype('<f4').tobytes()+ii.astype('<u4').tobytes())


def footprint(faces,c,region):
    a=faces[:,:,:3]+c; b=region.bounds; a=a[(a[:,:,[0,2]].max(1)>=b[:2]).all(1)&(a[:,:,[0,2]].min(1)<=b[2:]).all(1)]
    return union_all([p for q in a if (p:=Polygon(q[:,[0,2]])).is_valid and p.area>1e-8],grid_size=.0001)


def install(base):
    w=pereda.west; lib=ROOT/f'assets/biblioteca/local/{ZONE}/modelos';lib.mkdir(parents=True,exist_ok=True)
    images={'granito':texture('comun/texturas/suelos/tex_baldosa/tex_baldosa_albedo.png'),'silleria':texture(DRESSED_STONE)}
    from PIL import Image,ImageDraw,ImageFilter
    im=Image.fromarray(np.clip(np.random.default_rng(19).normal(210.,7.,(256,256)),0,255).astype('uint8')).convert('RGB').filter(ImageFilter.GaussianBlur(.5)); draw=ImageDraw.Draw(im)
    draw.line((0,0,0,255),fill='#85847d',width=1); draw.line((0,0,255,0),fill='#959289',width=1);images['hormigon']=im
    assets={}; items=[]; cuts=[]
    for dname,c in CENTERS.items():
        d=pereda.WORLD/dname; win=chunk_box(c); dr=DECK.intersection(win); region=REPLACE.intersection(win)
        r=d/'roads_mesh.bin'; pr=d/'pedestrian_mesh.bin'
        gt=pereda.groups(r,b'GTAR',base)
        protected=footprint(gt[0],c,region)
        for path in (r,pr):path.write_bytes(pereda.original(base,path))
        # Preserve minor roads off the harbor. The in-game strip down the breakwater
        # is the internal quay drive; replace its mesh but leave the lane graph intact.
        approach=LAND.buffer(1.1)
        basin_trim=region.difference(DECK.union(approach))
        edit=dr.union(basin_trim).difference(protected).difference(approach)
        geo=dr.difference(protected)
        for path,magic,ver,idx,cut in [(r,b'GTAR',3,1,edit.intersection(SOUTH.buffer(9)).difference(box(280,0,342,120)).union(basin_trim.intersection(box(735,-38,808,-18)))),
                                       (r,b'GTAR',3,2,edit),(pr,b'GTAP',2,0,edit)]:
            # Read from the in-memory original but patch the current binary so the
            # prior group edit isn't lost. Other GTAR group payloads stay exact.
            raw=path.read_bytes(); faces=pereda.groups(path,magic,base)[idx]; faces[:,:,:3]+=c
            if cut.is_empty:continue
            remaining=clip_triangles(faces,lambda f:cut,cut)
            if not np.array_equal(faces,remaining):pereda.replace_group(path,magic,ver,idx,c,raw,remaining)
        tr=read_terrain(d,c,base)
        cut=region.difference(protected).difference(LAND.buffer(.02)); cuts.append(cut)
        tr=clip_triangles(tr,lambda f:cut if f[:,1].max()>-.10 else geo,cut)
        encode_terrain(d/'terrain_contour.bin',tr,c)
        m,p=geom(geo,c); aid=f'{ID}_{dname}'
        for key,mesh,img in [(aid,m,images),(aid+'_col',p,{})]:
            f=lib/(key+'.glb'); glb(f,mesh,img,key); g=GLB(*split_glb(f.read_bytes()))
            if img:
                g.d['samplers']=[dict(magFilter=9729,minFilter=9987,wrapS=10497,wrapT=10497)]
                for t in g.d['textures']:t['sampler']=0
                g.save(f)
            assets[key]=f.relative_to(ROOT).as_posix()
        items.append(dict(id=aid,asset_id=aid,pos_xz=c[[0,2]].tolist(),snap_to_ground=False,collision_asset_id=aid+'_col',collision_layer=2))
        print(dname,'platform',round(geo.area,1),'cut envelope',round(cut.area,1),'road overlap',round(dr.intersection(protected).area,2))
    zone=ROOT/'assets/mapa/zonas'/ZONE; zone.mkdir(parents=True,exist_ok=True)
    w.save(zone/'zona.json',dict(id=ZONE,nombre='Dársena de Molnedo',activa=True,version=1)); w.save(zone/'objetos.json',dict(items=items))
    f=ROOT/'assets/biblioteca/catalogo/indice.json'; j=json.loads(f.read_text());j['recursos']['modelos'].update(assets);w.save(f,j,1)
    f=ROOT/'assets/mapa/indice_zonas.json';j=json.loads(f.read_text());
    if ZONE not in j['zonas']:j['zonas'].append(ZONE);w.save(f,j)


if __name__=='__main__':
    cli=argparse.ArgumentParser(); cli.add_argument('--from-ref',default=BASE); base=cli.parse_args().from_ref
    CENTERS={k:np.array(c) for k,c in CENTERS.items()}
    TERRAINS={k:Terrain(pereda.WORLD/k/'terrain_mesh.bin',c) for k,c in CENTERS.items()}
    pereda.TERRAINS=dict(TERRAINS,c_29_11=Terrain(pereda.WORLD/'c_29_11'/'terrain_mesh.bin',(58,0,190)))
    pereda.WEST_GRADE=pereda.west.Grade(pereda.west.source_surfaces()[1]);install(base)
