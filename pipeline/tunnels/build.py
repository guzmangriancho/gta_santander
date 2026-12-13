"""Build a tunnel from its site JSON and a pristine base tree.

Writes only named chunks, local assets and shared cut manifests. Source heights
and standard GTAT grid are left intact. Run as python -m pipeline.tunnels.build.
"""
import argparse
import json
import shutil
from pathlib import Path
import numpy as np
from shapely.geometry import Point, Polygon, box
from shapely.ops import unary_union
from .geometry import Track, footprint, lateral, orient_face, strip, triangles
from .mesh_io import GLB, Terrain, clip_triangles, encode_chunks, read_chunks, trim_glb, subface

ASPHALT = (.20,.21,.24,1.)
MARK = (.94,.95,.96,1.)
SIDEPATH = (.50,.50,.48,1.)
UP = np.array([0.,1.,0.])


def read(p):
    return json.loads(p.read_text())


def save(p,v,indent=2):
    p.parent.mkdir(parents=True,exist_ok=True)
    p.write_text(json.dumps(v,ensure_ascii=False,indent=indent)+'\n')


class Model:
    def __init__(self,origin):
        self.origin=np.array([origin[0],0,origin[1]])
        self.rows={}

    def face(self,name,v,normal,color,emissive=None):
        v=np.asarray(v,float); n=np.asarray(normal,float)
        if np.linalg.norm(np.cross(v[1]-v[0],v[2]-v[0]))<1.e-9:return
        v=orient_face(v,n)
        true=np.cross(v[1]-v[0],v[2]-v[0]); true/=np.linalg.norm(true)
        mat={'pbrMetallicRoughness':{'baseColorFactor':[*color,1.], 'roughnessFactor':.86, 'metallicFactor':0.}}
        if emissive:mat['emissiveFactor']=emissive
        self.rows.setdefault(name,([],mat))[0].append(np.c_[v-self.origin,[true]*3])

    def quad(self,name,a,b,c,d,n,color,emissive=None):
        self.face(name,[a,b,c],n,color,emissive)
        self.face(name,[a,c,d],n,color,emissive)

    def write(self,p,exclude=()):
        g=GLB(); g.mesh({k:v for k,v in self.rows.items() if k not in exclude}); g.save(p)


def deck_triangles(a,b,color):
    for i in range(len(a)-1):
        for t in ([a[i],b[i],a[i+1]],[b[i],b[i+1],a[i+1]]):
            t=orient_face(t,UP,True); n=-np.cross(t[1]-t[0],t[2]-t[0]); l=np.linalg.norm(n)
            if l>1.e-8:yield np.c_[t,[n/l]*3,[color]*3]


def clip_new(faces,region):
    b=region.bounds
    for tri in faces:
        xz=tri[:,[0,2]]
        if np.min(xz[:,0])>=b[0] and np.max(xz[:,0])<=b[2] and np.min(xz[:,1])>=b[1] and np.max(xz[:,1])<=b[3]:
            yield tri
        elif np.min(xz[:,0])<b[2] and np.max(xz[:,0])>b[0] and np.min(xz[:,1])<b[3] and np.max(xz[:,1])>b[1]:
            yield from (subface(tri,v) for v in triangles(Polygon(xz).intersection(region)))


class Tunnel:
    def __init__(self,p,base):
        self.p,self.base=p,base
        self.chunks={}
        for ck in p['chunks']:
            path=base/'data/processed/world/chunks'/ck
            graph=read(path/'road_graph.json'); x,z=graph['chunk_center_world_xz']; center=np.array([x,0.,z]);
            self.chunks[ck]=(path,center,{i['id'].split('_')[-1]:i for i in graph['edges']})
        self.terrains=[Terrain(path/'terrain_mesh.bin',center) for path,center,_ in self.chunks.values()]
        self.heading=np.asarray(p['axis_heading_xz'],float)
        self.heading/=np.linalg.norm(self.heading)
        assert len(p['carriageways'])==2 and [s['outer'] for s in p['carriageways']]==['right','left'], 'paired single-bore cross section; list right track first'
        self.tracks=[Track(*self.segments(spec),p,spec) for spec in p['carriageways']]
        self.half=p['lane_count_each']*p['lane_width_m']*.5+p['shoulder_m']
        self.walk=p['walkway_m']
        self.rims=[]
        for r in p['portal_rim_pixels']:
            f=p['ortho_frame']
            def xy(v):return np.asarray(v)*[f['width_m']/f['pixel_width'],f['height_m']/f['pixel_height']]+[f['x_min'],f['z_min']]
            west=r['approach']=='west'
            n=50
            a,b=self.tracks
            ka=np.linspace(a.wtop,a.w,n) if west else np.linspace(a.etop,a.e,n)
            kb=np.linspace(b.wtop,b.w,n) if west else np.linspace(b.etop,b.e,n)
            aa,bb=a.at(ka),b.at(kb)
            # Match the photographed rim where it clears the road, but never let
            # a wall bisect an open lane: the game graph is offset locally.
            aouter=-1 if west else 1
            margin=self.half+self.walk+.22
            def edge(pts,sign,guide):
                side=lateral(pts)*sign; vv=pts[:,[0,2]]; sd=side[:,[0,2]]
                sight=xy(guide)
                offsets=[]
                for r,d in zip(vv,sd):
                    ds=sight[1:]-sight[:-1]; v=r-sight[:-1]; f=np.clip(np.sum(v*ds,axis=1)/np.sum(ds*ds,axis=1),0.,1.)
                    points=sight[:-1]+ds*f[:,None]
                    near=points[np.argmin(np.sum((points-r)**2,axis=1))]; offsets.append(np.clip((near-r)@d,margin,margin+1.15))
                offsets=np.convolve(np.pad(offsets,3,mode='edge'),np.ones(7)/7,mode='valid')
                return vv+sd*offsets[:,None]
            left=edge(bb,-aouter,r['left']); right=edge(aa,aouter,r['right'])
            # Continuous rounded lintel in plan, a few metres into the cut.
            along=(aa[-1]-aa[-4]+bb[-1]-bb[-4])[[0,2]]; along/=np.linalg.norm(along)
            l,u=left[-1],right[-1]
            cap=np.array([l+(u-l)*v+along*r['cap_depth_m']*np.sin(np.pi*v) for v in np.linspace(0.,1.,19)[1:-1]])
            poly=Polygon(np.vstack([left,cap,right[::-1]])); assert poly.is_valid and poly.area>0,r['approach']
            self.rims.append((left,cap,right[::-1],poly))
        self.cut=unary_union([r[-1] for r in self.rims]); assert self.cut.is_valid
        self.dry=unary_union([self.cut,*[footprint(*strip(t.sample(apron=1.)[1],self.half+self.walk,-self.half-self.walk)) for t in self.tracks]]).buffer(.75)
        self.roof=self._covered()

    def segments(self,spec):
        def edge(ck,e):
            _,c,es=self.chunks[ck]; return np.array(es[e]['spline_points_local'])+c
        parts=[]
        for key in ('west','under','east'):
            edges=[]
            for desc in spec[key]:
                v=edge(*desc)
                if edges and np.linalg.norm(edges[-1][-1,[0,2]]-v[-1,[0,2]])<np.linalg.norm(edges[-1][-1,[0,2]]-v[0,[0,2]]):v=v[::-1]
                if edges:assert np.linalg.norm(edges[-1][-1,[0,2]]-v[0,[0,2]])<.15, spec['id']
                edges.append(v)
            v=np.vstack([*[e[:-1] for e in edges[:-1]],edges[-1]])
            if (v[-1]-v[0])[[0,2]] @ self.heading < 0:v=v[::-1]
            parts.append(v)
        for i in (0,1):assert np.linalg.norm(parts[i][-1,[0,2]]-parts[i+1][0,[0,2]])<.15
        return parts

    def terrain(self,p):
        t=min(self.terrains,key=lambda q:np.linalg.norm(np.maximum(np.abs(q.center[[0,2]]-p)-249.999,0.)))
        return t.point(p)

    def _covered(self):
        a,b=self.tracks
        u=np.r_[np.linspace(-11,0,9)[:-1], np.linspace(0,1,144),np.linspace(1.005,1.049,8)]
        a1=a.at(a.w+np.where(u<0,u,u*(a.e-a.w))); b1=b.at(b.w+np.where(u<0,u,u*(b.e-b.w)))
        left=strip(b1,self.half+self.walk+.5,-self.half)[0]; right=strip(a1,self.half,-self.half-self.walk-.5)[1]
        return footprint(left,right).difference(self.cut)

    def paths(self):
        roads=[[],[],[],[]]; clip_parts=[]
        for track in self.tracks:
            q,pts=track.sample(apron=5.)
            # Match the native asphalt above the untouched terrain at the ends.
            base=np.array([self.terrain(x) for x in pts[:,[0,2]]])+.085
            h=pts[:,1].copy()
            # Shift the ramp at its approach by the measured native-surface difference and fade it out before the mouth.
            fw=1.-np.clip((q-track.wtop)/(track.w-track.wtop),0.,1.); fe=1.-np.clip((track.etop-q)/(track.etop-track.e),0.,1.)
            pts[:,1]=h+(base-h)*np.maximum(fw**4,fe**4)
            a,b=strip(pts,self.half,-self.half)
            roads[0].extend(deck_triangles(a,b,ASPHALT)); clip_parts.append(footprint(a,b))
            outer=1 if track.spec['outer']=='left' else -1
            a,b=strip(pts,outer*(self.half+self.walk),outer*self.half,.12)
            # Walkway and paint follow the exact same sampled asphalt to prevent seams on the ramps.
            roads[2].extend(deck_triangles(a,b,SIDEPATH)); clip_parts.append(footprint(a,b))
            for off in (-self.half+.40,self.half-.40):
                roads[3].extend(deck_triangles(*strip(pts,off+.062,off-.062,.028),MARK))
            for i in np.arange(q[0],q[-1]-4,7.5):
                ix=(q>i)&(q<i+3.1); st=np.r_[i,q[ix],i+3.1]; xyz=np.stack([np.interp(st,q,pts[:,j]) for j in range(3)],axis=1)
                roads[3].extend(deck_triangles(*strip(xyz,.067,-.067,.029),MARK))
        return roads,unary_union(clip_parts)

    def shell(self):
        p=self.p; m=Model(p['origin']); ceiling=p['ceiling_m']; floor=p['floor_estimate_m']
        concrete=(.58,.59,.60); capcol=(.57,.58,.58); interior=(.24,.26,.28); dark=(.18,.20,.22)
        def yp(xz,y):return np.array([xz[0],y,xz[1]])
        def noxz(xz):return np.array([xz[0],0.,xz[1]])
        for rim in self.rims:
            left,cap,right,poly=rim
            for line in (left,right):
                for a,b in zip(line[:-1],line[1:]):
                    mid=(a+b)/2; d=b-a; norm=np.array([-d[1],d[0]])/np.linalg.norm(d)
                    if not poly.covers(Point(*(mid+norm*.08))):norm*=-1
                    ta,tb=self.terrain(a)+.28,self.terrain(b)+.28
                    ya=min(self.tracks,key=lambda t:np.linalg.norm(t.at(t.projected_station(a))[[0,2]]-a)).surface(a)-.10
                    yb=min(self.tracks,key=lambda t:np.linalg.norm(t.at(t.projected_station(b))[[0,2]]-b)).surface(b)-.10
                    a0,b0=yp(a,ya),yp(b,yb); a1,b1=yp(a,ta),yp(b,tb)
                    m.quad('muros_rampa',a0,b0,b1,a1,noxz(norm),concrete)
                    ao,bo=yp(a-norm*.25,ta),yp(b-norm*.25,tb)
                    m.quad('albardilla',a1,b1,bo,ao,UP,capcol)
                    m.quad('exterior_muro',ao,bo,yp(b-norm*.25,tb-.43),yp(a-norm*.25,ta-.43),-noxz(norm),concrete)
            arc=np.vstack((left[-1],cap,right[0]))
            for a,b in zip(arc[:-1],arc[1:]):
                ta,tb=self.terrain(a)+.15,self.terrain(b)+.15
                d=b-a; n=np.array([-d[1],d[0]])/np.linalg.norm(d)
                if not poly.covers(Point(*((a+b)/2+n*.08))):n=-n
                # The visible rounded lip covers the terrain cut edge. Ceiling below extends behind it.
                m.quad('dintel',yp(a,ceiling-.015),yp(b,ceiling-.015),yp(b,tb),yp(a,ta),noxz(n),capcol)
                m.quad('dintel_tapa',yp(a,ta),yp(b,tb),yp(b-n*.28,tb),yp(a-n*.28,ta),UP,capcol)
        for t in triangles(self.roof):
            m.face('techo',np.c_[t[:,0],[ceiling]*3,t[:,1]],-UP,interior)
        for t in self.tracks:
            q=np.linspace(t.w-8,t.e+9,155); xy=t.at(q); outer=1 if t.spec['outer']=='left' else -1
            a,_=strip(xy,outer*(self.half+self.walk+.49),0)
            for i in range(len(a)-1):
                r,s=a[i],a[i+1]; mid=(r+s)/2
                if self.cut.contains(Point(mid[0],mid[2])):continue
                dr=lateral(xy)[i]*-outer
                m.quad('muros_interior',[r[0],floor-.28,r[2]],[s[0],floor-.28,s[2]],[s[0],ceiling+.04,s[2]],[r[0],ceiling+.04,r[2]],dr,interior)
        a,b=self.tracks
        u=np.linspace(0.,1.,289)
        axy=a.at(a.wtop+u*(a.etop-a.wtop)); bxy=b.at(b.wtop+u*(b.etop-b.wtop))
        am,_=strip(axy,self.half+.04,0); bm,_=strip(bxy,-self.half-.04,0)
        for i in range(len(am)-1):
            P,Q,R,S=[v.copy() for v in (am[i],am[i+1],bm[i+1],bm[i])]
            d=(P-S); d[1]=0.
            d2=(Q-R); d2[1]=0.
            if np.linalg.norm(d)>8.5 or np.linalg.norm(d2)>8.5:continue
            side=-lateral(axy)[i]
            if d@side<=.04 or d2@side<=.04:continue
            # Fill the paved island to both edges. The retaining curb runs as a
            # separate strip above it, so it doesn't widen across a fork.
            for v in (P,Q,R,S):v[1]+=.022
            m.quad('isleta',P,Q,R,S,UP,(.34,.35,.35))
            w1=min(.28,np.linalg.norm(d)*.45); w2=min(.28,np.linalg.norm(d2)*.45)
            v1=d/np.linalg.norm(d); v2=d2/np.linalg.norm(d2)
            h=.24*min(1.,i/5,(len(am)-2-i)/5)
            c1=(P+S)/2; c2=(Q+R)/2
            a0,b0,c0,d0=c1+v1*w1,c2+v2*w2,c2-v2*w2,c1-v1*w1
            aa,bb,cc,dd=[v+UP*h for v in (a0,b0,c0,d0)]
            m.quad('mediana',aa,bb,cc,dd,UP,capcol)
            m.quad('mediana',a0,b0,bb,aa,d,concrete)
            m.quad('mediana',c0,d0,dd,cc,-d,concrete)
        # Discreet ceiling luminaires are visual only.
        for t in self.tracks:
            for j in np.arange(t.w+8,t.e-4,12):
                q=t.at([j,j+1.6]); l,r=strip(q,.14,-.14)
                l[:,1]=r[:,1]=ceiling-.025
                m.quad('luminarias',l[0],l[1],r[1],r[0],-UP,dark,(.77,.76,.72))
        return m

    def build(self,root):
        assert self.base != root, "use a pristine base export; never rebuild from already cut meshes"
        p=self.p; site=p['id']; outpaths=[]
        wd=root/'data/processed/world'; dry=wd/'tunnel_dry_areas.json'
        water_data=read(dry) if dry.exists() else {'sites':{},'site_chunks':{}}
        claimed=water_data.setdefault('site_chunks',{})
        for other,chunks in claimed.items():
            if other!=site and set(chunks)&set(self.chunks):
                raise ValueError(f'Tunnel {other} already owns a contour in a selected chunk; combine the cuts first')
        roads,road_plan=self.paths()
        surfacecut=self.cut.union(road_plan.buffer(.025))
        fullcut=surfacecut.union(self.roof)
        buried_y=p.get('replace_existing_deck_below_m',p['ceiling_m']-.7)
        for (ck,(src,center,_)),terrain in zip(self.chunks.items(),self.terrains):
            chunk=root/'data/processed/world/chunks'/ck; x,_,z=center; region=box(x-250,z-250,x+250,z+250)
            support=self.cut.intersection(region)
            contour=chunk/'terrain_contour.bin'; print(ck,'contour faces',terrain.clip(contour,support)); outpaths.append(contour)
            paths=read_chunks(src/'roads_mesh.bin',b'GTAR')
            def cutoff(face):
                if face[:,1].mean()<buried_y:return fullcut
                return surfacecut
            clipped=[]
            for faces,new in zip(paths,roads):
                faces[:,:,:3]+=center
                a=clip_triangles(faces,cutoff,fullcut)
                extra=np.array(list(clip_new(new,region))).reshape(-1,3,10)
                clipped.append(np.concatenate([a,extra]))
            r=chunk/'roads_mesh.bin'; encode_chunks(r,clipped,b'GTAR',3,center); outpaths.append(r)
            if (src/'pedestrian_mesh.bin').exists():
                g=read_chunks(src/'pedestrian_mesh.bin',b'GTAP'); g[0][:,:,:3]+=center
                a=clip_triangles(g[0],lambda _f:self.cut,self.cut)
                if not np.array_equal(g[0],a):
                    path=chunk/'pedestrian_mesh.bin'; encode_chunks(path,[a],b'GTAP',2,center); outpaths.append(path)
        for t in p.get('surface_trims',[]):
            src=self.base/t['file']; dest=root/t['file']
            if src!=dest:shutil.copyfile(src,dest)
            n=trim_glb(dest,self.cut,np.asarray(t['transform'])); print(t['file'],n,'surfaces clipped'); outpaths.append(dest)
        asset=root/'assets/biblioteca/local/tuneles'/site; asset.mkdir(parents=True,exist_ok=True)
        m=self.shell(); g=asset/'estructura.glb'; c=asset/'colision.glb'; m.write(g); m.write(c,('luminarias',)); outpaths.extend([g,c]);
        item={'id':site,'asset_id':site+'_tunel','collision_asset_id':site+'_tunel_colision','collision_layer':1,'pos_xz':p['origin'],'y_offset':0.,'snap_to_ground':False,'rot_deg':0.,'scale':1.}
        catalog=root/'assets/biblioteca/catalogo/indice.json'; j=read(catalog); j['recursos']['modelos'].update({site+'_tunel':str(g.relative_to(root)),site+'_tunel_colision':str(c.relative_to(root))}); save(catalog,j,indent=1); outpaths.append(catalog)
        zonas=root/'assets/mapa/indice_zonas.json'; j=read(zonas); zid='tuneles/'+site
        if zid not in j['zonas']: j['zonas'].append(zid)
        save(zonas,j); outpaths.append(zonas)
        z=root/'assets/mapa/zonas'/zid; save(z/'zona.json',{'nombre':p['name'],'activa':True}); save(z/'objetos.json',{'items':[item]}); outpaths.extend([z/'zona.json',z/'objetos.json'])
        if 'object_trims' in p:
            dest=root/p['object_trims']; j=read(self.base/p['object_trims']); kept=[]
            for it in j['items']:
                if it.get('collision_asset_id') or not self.cut.buffer(.25).contains(Point(*it['pos_xz'])):kept.append(it)
                else:print('fixture clear of tunnel opening:',it['id'])
            j['items']=kept; save(dest,j); outpaths.append(dest)
        polys=[list(x.exterior.coords)[:-1] for x in getattr(self.dry,'geoms',[self.dry])]
        water_data['sites'][site]=polys; claimed[site]=list(self.chunks); save(dry,water_data); outpaths.append(dry)
        # Cut a real hole in the sea plane rather than make land or water globally move.
        sea_center=np.array([-3000.,1000.]); water=box(-29000.,-20000.,23000.,22000.)
        void=unary_union([Polygon(poly) for polys in water_data['sites'].values() for poly in polys]); assert water.contains(void)
        faces=np.array(list(triangles(water.difference(void))));
        if len(faces)>0:
            y=np.zeros((len(faces),3,1)); q=np.concatenate([faces[:,:,:1]-sea_center[0],y,faces[:,:,1:]-sea_center[1]],axis=2)
            q=np.array([orient_face(t,UP,True) for t in q],dtype='<f4'); sea=wd/'tunnel_sea_mesh.bin'; sea.write_bytes(q.tobytes()); outpaths.append(sea)
        routes=[]
        for t in self.tracks:
            q=np.linspace(t.wtop-12,t.etop+12,int(np.ceil((t.etop-t.wtop+24)/2.7))+1); xyz=t.at(q)
            # Rightmost lane in direction of traffic, not the dashed centreline.
            xyz-=lateral(xyz)*p['lane_width_m']*.50*t.spec['direction']; mid=xyz[(q>t.w+10)&(q<t.e-10)]
            if t.spec['direction']==-1: xyz=xyz[::-1]
            routes.append({'id':t.spec['id'],'cover_point':mid[len(mid)//2].tolist(),'points':np.round(xyz,4).tolist()})
            assert abs((t.e-t.w)-p['covered_axis_length_official_m']) < 14.
        qa=wd/'tunnel_tests'/f'{site}.json'; save(qa,{'routes':routes,'ceiling':p['ceiling_m'],'floor':p['floor_estimate_m'],'camera_focus':p['camera_focus'], 'min_traversal_y':p.get('min_traversal_y',p['floor_estimate_m']+.9),'min_exit_y':p.get('min_exit_y',min(min(t.base_w,t.base_e) for t in self.tracks)-.20)}); outpaths.append(qa)
        return outpaths


def main():
    ap=argparse.ArgumentParser(__doc__); ap.add_argument('site',type=Path);ap.add_argument('--base',type=Path,required=True);ap.add_argument('--root',type=Path,default=Path(__file__).resolve().parents[2]); args=ap.parse_args()
    t=Tunnel(read(args.site),args.base.resolve())
    for p in t.build(args.root.resolve()):print(p.relative_to(args.root.resolve()))


if __name__=='__main__':main()
