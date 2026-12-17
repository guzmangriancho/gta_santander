"""Tetuán visual pass and film-only track. Use a pristine terrain/asset base.

python -m pipeline.tunnels.tetuan_identity --base /path/to/pristine --root .
Recolours only the native deck vertices and leaves road mesh bytes intact. Track is not a map asset.
"""
import argparse
from collections import defaultdict
from pathlib import Path
import struct

import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import Polygon

from .build import Model, read, save
from .geometry import span, triangles
from .mesh_io import GLB, split_glb

SITE = Path('pipeline/tunnels/sites/tetuan_pombo.json')
ASSETS = Path('assets/biblioteca')
LOCAL = Path('local/tuneles')
ZONE = Path('assets/mapa/zonas/tuneles/tetuan_pombo/objetos.json')
UV_STONE = 'tex_silleria_crema'
UV_BRICK = 'tex_ladrillo_apagado'
# Readable placement along the bend, not a survey of the individual refuge sites.
NICHES = [(29.,-1), (73.,1), (127.,-1), (171.,1), (229.,-1)]


class Axis:
    def __init__(self, base):
        cfg = read(base / SITE)
        ix = read(base / 'data/processed/world/world_index.json')
        e, n = ix['origin_e_n_m']
        ids = [cfg[k] for k in ('west_osm', 'tunnel_osm', 'east_osm')]
        feats = read(base / 'datos_reales/vectorial/peatonal_osm.geojson')['features']
        lines = {f['properties']['osm_id']: f['geometry']['coordinates'] for f in feats
                 if f['properties']['osm_id'] in ids}
        a, b, c = [np.asarray(lines[i])*[1,-1]+[-e,n] for i in ids]
        assert np.allclose(a[-1], b[0]) and np.allclose(b[-1], c[0])
        p = np.vstack([a[:-1], b[:-1], c])
        self.pos = np.c_[p[:,0], np.zeros(len(p)), p[:,1]]
        self.station = span(self.pos); self.station -= self.station[len(a)-1]
        self.delta = np.diff(p, axis=0); self.length2 = (self.delta**2).sum(axis=1)
        self.p = p; self.grade = PchipInterpolator(*np.asarray(cfg['grade_profile']).T)
        self.gal = cfg['gallery_start_m']; self.height = cfg['bore_height_m']; self.width = cfg['bore_width_m']/2

    def center(self, s):
        return np.array([np.interp(s,self.station,self.pos[:,0]), self.grade(s), np.interp(s,self.station,self.pos[:,2])])

    def basis(self, s):
        front = self.center(s+.04)-self.center(s-.04); front[1]=0; front/=np.linalg.norm(front)
        return front, np.array([front[2],0,-front[0]])

    def project(self, v):
        delta=v[None,:,[0,2]]-self.p[:-1,None,:]
        t=np.clip((delta*self.delta[:,None,:]).sum(axis=2)/np.maximum(self.length2[:,None],1.e-9),0,1)
        off=delta-t[...,None]*self.delta[:,None,:]; ids=(off**2).sum(axis=2).argmin(axis=0)
        s=self.station[ids]+t[ids,np.arange(len(v))]*np.diff(self.station)[ids]
        displacement=off[ids,np.arange(len(v))]
        side=self.delta[ids][:, [1,0]]*[1,-1]
        h=v[:,1]-self.grade(s)
        return s,h,(displacement*side).sum(axis=1)/np.maximum(np.linalg.norm(side,axis=1),1.e-9)


def texture(g, root, key, normal=False):
    path = ASSETS / 'comun/texturas/fachadas' / key / (key+('_normal.png' if normal else '_albedo.png'))
    data = (root/path).read_bytes(); g.blob.extend(b'\0'*((-len(g.blob))%4))
    views=g.d['bufferViews']; view=len(views)
    views.append(dict(buffer=0,byteOffset=len(g.blob),byteLength=len(data))); g.blob.extend(data)
    images=g.d.setdefault('images',[]); images.append(dict(bufferView=view,mimeType='image/png',name=path.stem))
    tex=g.d.setdefault('textures',[]); tex.append(dict(source=len(images)-1)); return len(tex)-1


def paint(g, prim, idx, tint, material_name, tex, uv):
    p=dict(prim,attributes=dict(prim['attributes']))
    p['attributes']['TEXCOORD_0']=g.attr(uv.astype('<f4'),5126,'VEC2',34962)
    if idx is not None: p['indices']=g.attr(idx.astype('<u4'),5125,'SCALAR',34963)
    p['material']=len(g.d['materials'])
    pbr=dict(baseColorFactor=[*tint,1.], roughnessFactor=.93, metallicFactor=0.)
    if tex is not None: pbr['baseColorTexture']=dict(index=tex[0])
    m=dict(name=material_name,pbrMetallicRoughness=pbr)
    if tex is not None:m['normalTexture']=dict(index=tex[1],scale=.5)
    g.d['materials'].append(m); return p


def box(m,name,A,B,C,D,height,rgb):
    dy=np.array([0.,height,0.]); corners=[A,B,C,D]; mean=np.mean(corners,axis=0)
    for i in range(4):
        p,q=corners[i],corners[(i+1)%4]; normal=(p+q)*.5-mean; normal[1]=0
        m.quad(name,p,q,q+dy,p+dy,normal,rgb)
    m.quad(name,A+dy,B+dy,C+dy,D+dy,[0,1,0],rgb)
    m.quad(name,A,B,C,D,[0,-1,0],rgb)


def arch_details(m, axis, station, sign, radius=None):
    center=axis.center(station); n, side=axis.basis(station); n*=sign
    # Closed relief of cut stones, outside the walk envelope. A recessed face
    # would need to replace the collider; the design leaves clear width intact.
    radius = (axis.width if sign < 0 else 2.4) if radius is None else radius
    neutral=[(.59,.49,.38),(.51,.46,.39),(.66,.59,.47),(.52,.48,.42),(.69,.62,.50)]
    def point(theta,r,depth):
        return center+(radius+r)*np.cos(theta)*side+[0,1.9+(axis.height-1.9+r)*np.sin(theta),0]+depth*n
    nb=17
    for i in range(nb):
        lo=i*np.pi/nb+.005; hi=(i+1)*np.pi/nb-.005
        a,b,c,d=point(lo,.018,.037),point(hi,.018,.037),point(hi,.245,.037),point(lo,.245,.037)
        rgb=neutral[(i*7+i//4)%len(neutral)]; m.quad('dovelas',a,b,c,d,n,rgb)
        for p,q in ((a,d),(d,c),(c,b),(b,a)):
            normal=(p+q)*.5-(a+b+c+d)*.25
            m.quad('dovelas',p,q,q-.043*n,p-.043*n,normal,rgb)
    # The photographed escutcheon is a date over intersecting letters. A
    # stylised carved monogram, not a guess about the order of its initials.
    base_y=axis.height+.24
    outline=np.array([[-.31,.59],[.31,.59],[.31,.19],[.24,.06],[.13,-.02],[0,-.04],[-.13,-.02],[-.24,.06],[-.31,.19]])
    def p(x,y,z=.065): return center+side*(x*sign)+[0,base_y+y,0]+n*z
    for j,c in enumerate(outline):
        d=outline[(j+1)%len(outline)];rgb=(.63,.58,.48)
        m.face('escudo', [p(0,.3),p(*c),p(*d)], n, rgb)
        mid=(c+d)*.5; normal=side*(mid[0]*sign)+[0,mid[1]-.3,0]
        m.quad('escudo',p(*c),p(*d),p(*d,.012),p(*c,.012),normal,rgb)
    rgb=(.30,.27,.22)
    def stroke(a,b,wide=.011):
        a=np.asarray(a); b=np.asarray(b); q=b-a; q=wide*np.array([-q[1],q[0]])/np.linalg.norm(q)
        m.quad('talla',p(*(a-q),.068),p(*(b-q),.068),p(*(b+q),.068),p(*(a+q),.068),n,rgb)
    digits={'1':[(.17,.7),(.46,1),(.46,0)],'8':[(.5,.53),(0,.66),(0,1),(1,1),(1,.66),(.5,.53),(0,.36),(0,0),(1,0),(1,.36),(.5,.53)],'9':[(1,.54),(0,.54),(0,1),(1,1),(1,0)],'2':[(0,1),(1,1),(1,.60),(0,.37),(0,0),(1,0)]}
    for j,dig in enumerate('1892'):
        path=[(-.193+j*.098+x*.071,.44+y*.09) for x,y in digits[dig]]
        for a,b in zip(path,path[1:]):stroke(a,b,.005)
    for a,b in zip([(-.19,.32),(.20,.32),(-.04,.32),(-.04,.10),(-.16,.30),(-.01,.07),(.12,.31),(.065,.31),(.153,.26),(.061,.18),(.15,.12),(.065,.08)], [(.20,.32),(.195,.31),(-.04,.10),(-.039,.101),(-.01,.07),(.12,.31),(.119,.309),(.153,.26),(.061,.18),(.15,.12),(.065,.08),(.064,.079)]):
        if np.linalg.norm(np.array(a)-b)>.012:stroke(a,b,.006)


def niche_outline(s):
    return np.array([(s-.44,.11),(s+.44,.11), *[(s+.44*np.cos(t),.88+.27*np.sin(t))
                                                for t in np.linspace(0,np.pi,15)]])


def cut_niches(g,p,ii,v,s,h,w,center):
    added=[]; keep=np.ones(len(ii),dtype=bool)
    norm=g.read_attr(p['attributes']['NORMAL']); arrays=np.c_[v-center,norm]; xy=np.c_[s,h]
    for st,sgn in NICHES:
        ring=Polygon(niche_outline(st)); ns=s[ii]; nw=w[ii].mean(axis=1)
        for f in np.flatnonzero((ns.min(axis=1)<st+.44)&(ns.max(axis=1)>st-.44)&(nw*sgn>1.7)):
            tri=xy[ii[f]]; poly=Polygon(tri)
            if poly.area<1.e-10 or not ring.intersects(poly): continue
            keep[f]=False; trans=(tri[1:]-tri[0]).T; inv=np.linalg.inv(trans)
            for xyz in triangles(poly.difference(ring)):
                b=(inv@(xyz-tri[0]).T).T
                if np.linalg.det((xyz[1:]-xyz[0]).T)*np.linalg.det(trans)<0:b=b[[0,2,1]]
                added.append(np.c_[1-b.sum(axis=1),b] @ arrays[ii[f]])
    if keep.all(): return p
    allrows=np.r_[arrays[ii[keep]].reshape(-1,6),np.asarray(added).reshape(-1,6)]
    vals,ind=np.unique(np.round(allrows,6),axis=0,return_inverse=True)
    a=g.attr(vals[:,:3].astype('<f4'),5126,'VEC3',34962);b=g.attr(vals[:,3:].astype('<f4'),5126,'VEC3',34962)
    return dict(p,attributes=dict(POSITION=a,NORMAL=b),indices=g.attr(ind.astype('<u4'),5125,'SCALAR',34963))


def niche_mesh(m,axis,station,sign):
    ring=niche_outline(station); front,side=axis.basis(station); side*=sign
    def fx(row,depth):
        s,h=row
        return axis.center(s)+axis.basis(s)[1]*sign*(axis.width+depth)+[0,h,0]
    rgb=(.44,.29,.17)
    for i,j in zip(ring,np.roll(ring,-1,axis=0)):
        a,b=fx(i,-.022),fx(j,-.022); c,d=fx(j,.22),fx(i,.22)
        ds,dy=j-i; normal=-dy*front+[0,ds,0]
        m.quad('apartadero_jambas',a,b,c,d,normal,rgb)
    for tri in triangles(Polygon(ring)):
        m.face('apartadero_fondo',[fx(p,.22) for p in tri],-side,(.21,.15,.098))


def west_backing(m,axis):
    center=axis.center(0.); f,side=axis.basis(0.); front=-f
    # The plaque is mounted on this masonry, not placed over the skyline.
    ll=center+side*1.86+front*.024+[0,axis.height+.233,0]
    rr=center-side*1.86+front*.024+[0,axis.height+.233,0]
    for row in range(3):
        fractions=np.unique(np.r_[0.,1.,np.arange(.07+(row%2)*.075,1.,.151)])
        for j,(a,b) in enumerate(zip(fractions,fractions[1:])):
            t=(row*5+j*7)%9*.009;dy=np.array([0,row*.227,0]);lo=ll+(rr-ll)*a+dy;hi=ll+(rr-ll)*b+dy
            box(m,'cuerpo_frontis_oeste',lo,hi,hi+f*.40,lo+f*.40,.221,(.52+t,.47+t,.39+t))
    lo=ll+side*.096+front*.045+[0,.681,0];hi=rr-side*.096+front*.045+[0,.681,0]
    box(m,'coronacion_oeste',lo,hi,hi+f*.50,lo+f*.50,.10,(.50,.45,.38))


def glb_geometry(path, center, axis, root, output, collision=False):
    original,_=split_glb(path.read_bytes()); g=GLB(*split_glb(path.read_bytes())); out=[]
    mats={} if collision else {k:(texture(g,root,k),texture(g,root,k,True)) for k in (UV_STONE,UV_BRICK)}
    for p in list(g.d['meshes'][0]['primitives']):
        name=original['materials'][p['material']]['name']
        v=g.read_attr(p['attributes']['POSITION'])+center; s,h,w=axis.project(v)
        ii=g.read_attr(p['indices']).reshape(-1,3); ss=s[ii].mean(axis=1)
        if name == 'luz': continue
        if name=='muro':
            p0=p; p=cut_niches(g,p,ii,v,s,h,w,center)
            if p is not p0:
                v=g.read_attr(p['attributes']['POSITION'])+center; s,h,w=axis.project(v)
                ii=g.read_attr(p['indices']).reshape(-1,3); ss=s[ii].mean(axis=1)
        if collision:
            out.append(p); continue
        if name=='boveda':
            ang=np.arctan2(np.maximum(0,h-1.9)/(axis.height-1.9), np.clip(w/axis.width,-1,1)); uv=np.c_[s/2.28,-ang/1.36]
            for a,b,k,tint,desc in ((-1,98,UV_STONE,(.72,.66,.56),'caliza'),(98,205,UV_BRICK,(.85,.63,.49),'ladrillo'),(205,999,UV_STONE,(.65,.49,.31),'arenisca')):
                tri=ii[(ss>=a)&(ss<b)];
                if len(tri):out.append(paint(g,p,tri.reshape(-1),tint,desc,mats[k],uv))
        elif name in {'muro','fronton'}:
            if name=='fronton': uv=np.c_[w/2.15,-v[:,1]/1.48]
            else:uv=np.c_[s/2.23,-v[:,1]/1.45]
            hist=(ss>=-.2)&(ss<=axis.gal+.02)
            for mask,tint,desc in ((hist,(.64,.54,.43),'mamposteria_interior'),(~hist,(.75,.69,.56),'silleria_exterior')):
                if name=='fronton': tint=(.84,.76,.61);desc='frente_silleria'
                tri=ii[mask]
                if len(tri):out.append(paint(g,p,tri.reshape(-1),tint,desc,mats[UV_STONE],uv))
        else: out.append(p)
    g.d['meshes'][0]['primitives']=out
    m=Model(center[[0,2]])
    for station,sign in [(0.,-1),(axis.gal,1)]:
        c=axis.center(station)-center
        if np.all(np.abs(c[[0,2]])<250):
            if not collision: arch_details(m,axis,station,sign)
            if sign<0: west_backing(m,axis)
    for station,sign in NICHES:
        c=axis.center(station)-center
        if np.all(np.abs(c[[0,2]])<250):niche_mesh(m,axis,station,sign)
    if not collision:
        for st in np.arange(3.,axis.gal-1.8,2.65):
            c=axis.center(st)-center
            if not np.all(np.abs(c[[0,2]])<249.): continue
            A=axis.center(st)+[0,axis.height-.093,0]; B=axis.center(st+1.67)+[0,axis.height-.093,0]
            u=axis.basis(st)[1];v=axis.basis(st+1.67)[1]
            box(m,'led_carcasa',A-u*.073,B-v*.073,B+v*.073,A+u*.073,.058,(.15,.15,.14))
            A[1]-=.002;B[1]-=.002
            m.quad('led_difusor',A-u*.049,B-v*.049,B+v*.049,A+u*.049,[0,-1,0],(.87,.84,.77),[.82,.76,.64])
    g.mesh(m.rows)
    g.save(output)


def film_track(axis,path):
    # Meter gauge plus 30 mm, as recorded for the Pombo steam line. Gauge is
    # measured between inside railhead faces, not between centres. Dimensions
    # of the track bed, steel section and sleepers are inferred set dressing.
    sig=1.030; head=.061; c=(sig+head)/2
    anchor=axis.center(130); m=Model(anchor[[0,2]])
    q=np.unique(np.r_[np.arange(-12,axis.gal+3,.48),axis.station[(axis.station>-12)&(axis.station<axis.gal+3)],axis.gal+3]); p=np.array([axis.center(s) for s in q]); sides=np.array([axis.basis(s)[1] for s in q]);
    def strip(name,lo,hi,y,rgb):
        l=p+sides*lo+[0,y,0]; r=p+sides*hi+[0,y,0]
        for i in range(len(q)-1):m.quad(name,l[i],l[i+1],r[i+1],r[i],[0,1,0],rgb)
    strip('balasto',-.88,.88,.020,(.17,.14,.11))
    strip('recebo_izq',-1.12,-.88,.012,(.23,.19,.14));strip('recebo_der',.88,1.12,.012,(.23,.19,.14))
    for x in (-c,c):
        for label,w,y,th,rgb in [('patin',.095,.062,.027,(.16,.092,.062)),('alma',.027,.088,.048,(.14,.087,.061)),('cabeza',head,.135,.026,(.34,.33,.30))]:
            l=p+sides*(x-w/2)+[0,y,0];r=p+sides*(x+w/2)+[0,y,0];dy=np.array([0.,th,0.])
            for k in range(len(q)-1):
                m.quad(label,l[k]+dy,l[k+1]+dy,r[k+1]+dy,r[k]+dy,[0,1,0],rgb)
                m.quad(label,l[k],l[k+1],l[k+1]+dy,l[k]+dy,-sides[k],rgb)
                m.quad(label,r[k],r[k+1],r[k+1]+dy,r[k]+dy,sides[k],rgb)
            for k,sgn in [(0,-1),(-1,1)]:m.quad(label,l[k],r[k],r[k]+dy,l[k]+dy,axis.basis(q[k])[0]*sgn,rgb)
    for j,s in enumerate(np.arange(-11.8,axis.gal+2.9,.64)):
        front,side=axis.basis(s); p0=axis.center(s)+[0,.018,0]; t=(j*13%29)*.003
        a,b,c,d=[p0+side*x+front*z for x,z in [(-.78,-.083),(.78,-.083),(.78,.083),(-.78,.083)]]
        box(m,'traviesas',a,b,c,d,.06,(.16+t,.10+t,.060+t))
    path.parent.mkdir(parents=True,exist_ok=True); m.write(path)
    save(path.with_suffix('.json'),{'origin_xz':anchor[[0,2]].tolist(),'gauge_m':sig,'from_station_m':float(q[0]),'to_station_m':float(q[-1]),'usage':'Rodaje: cargar explícitamente; no usar en el mapa actual.'})


def concrete_deck(src,dst,center,axis):
    # Same native triangles, vertices, UV convention and collision. Only edit
    # the exact old deck colour, with station and grade checks as extra guards.
    raw=bytearray(src.read_bytes());magic,ver,n,nv,ni=struct.unpack_from('<4sIIII',raw)
    assert (magic,ver,n)==(b'GTAP',2,1) and len(raw)==20+40*nv+4*ni
    v=np.frombuffer(raw,'<f4',3*nv,20).reshape(-1,3)+center
    colors=np.frombuffer(raw,'<f4',4*nv,20+24*nv).reshape(-1,4)
    exact=(np.abs(colors-[.33,.32,.31,1.]).max(axis=1)<1.e-5)
    s,h,w=axis.project(v[exact]);sel=(s>=-34.002)&(s<=379.102)&(np.abs(h)<.027)&(np.abs(w)<2.65)
    assert sel.any(),src
    colors[np.flatnonzero(exact)[sel]]=(.51,.49,.455,1.)
    dst.write_bytes(raw)


def main():
    ap=argparse.ArgumentParser();ap.add_argument('--base', type=Path,required=True);ap.add_argument('--root',type=Path,default=Path.cwd());args=ap.parse_args()
    base=args.base.resolve();root=args.root.resolve();assert base!=root
    axis=Axis(base)
    for it in read(base/ZONE)['items']:
        src=ASSETS/LOCAL/it['asset_id']/'estructura.glb';x,z=it['pos_xz']
        glb_geometry(base/src,np.array([x,0,z]),axis,root,root/src)
        local_stations=[0.,*[k for k,_ in NICHES]]
        if any(x-250 < axis.center(k)[0] < x+250 and z-250 < axis.center(k)[2] < z+250 for k in local_stations):
            col=src.with_name('colision.glb'); glb_geometry(base/col,np.array([x,0,z]),axis,root,root/col,collision=True)
        deck=Path('data/processed/world/chunks')/it['asset_id'].split('pombo_')[1]/'pedestrian_mesh.bin'
        concrete_deck(base/deck,root/deck,np.array([x,0,z]),axis)
    film_track(axis,root/'fuentes_assets/santander_stories/tetuan/via_pombo.glb')

if __name__=='__main__':main()
