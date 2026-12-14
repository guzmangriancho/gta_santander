"""Data-driven retrofit for at-grade motorway ramps and a two-level connector."""
import argparse
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator
from shapely.geometry import LineString, Point, Polygon, box
from shapely.strtree import STRtree
from shapely.ops import unary_union
from pipeline.tunnels.build import Model, clip_new, deck_triangles, read, save
from pipeline.tunnels.geometry import span, lateral, footprint, smoothstep
from pipeline.tunnels.mesh_io import Terrain, clip_triangles, encode_chunks, read_chunks

WORLD=Path('data/processed/world'); UP=np.array([0.,1.,0.]); ASPHALT=(.22,.224,.237,1.); MARK=(.92,.93,.91,1.); WALK=(.48,.465,.43,1.)

class Axis:
    def __init__(self,points):
        self.v=np.asarray(points); self.s=span(self.v); self.length=self.s[-1]
        self.line=LineString(self.v[:,[0,2]])
    def at(self,q):return np.stack([np.interp(q,self.s,self.v[:,j]) for j in range(3)],axis=-1)
    def sample(self,a,b,step=.7):return np.unique(np.r_[np.linspace(a,b,int(np.ceil((b-a)/step))+1),self.s[(self.s>a)&(self.s<b)]])
    def shift(self,q,off):
        v=self.at(q); return v+lateral(v)*np.broadcast_to(off,(len(q),))[:,None]

class Height:
    def __init__(self, groups,region):
        groups=[g for g in groups if len(g)]
        f=np.concatenate(groups); xz=f[:,:,[0,2]]; b=region.bounds
        near=((xz[:,:,0].max(1)>=b[0])&(xz[:,:,0].min(1)<=b[2])&(xz[:,:,1].max(1)>=b[1])&(xz[:,:,1].min(1)<=b[3])&(f[:,:,4].min(1)>.5)); f=f[near]
        p=[Polygon(row[:,[0,2]]) for row in f]; self.f=np.array([x for x,y in zip(f,p) if y.area>1.e-8]); self.tree=STRtree([y for y in p if y.area>1.e-8])
    def candidates(self,v):
        hit=[]; xz=v[[0,2]]
        for i in self.tree.query(Point(*xz),predicate='intersects'):
            f=self.f[i]; x=f[:,[0,2]]; hit.append(f[0,1]+(xz-x[0])@np.linalg.solve(x[1:]-x[0],f[1:,1]-f[0,1]))
        return hit
    def near(self,v):
        hit=self.candidates(v); return min(hit,key=lambda y:abs(y-v[1])) if hit else v[1]


def build(site,base,root):
    if base.resolve()==root.resolve():raise ValueError('input and destination must differ')
    cell=site['chunk']; cells={}; meshes={}; additions={}; trims={}
    keys=set([cell]+[c for s in site['ramps'] for c,k in s['trunk_extension']]);
    for ck in sorted(keys):
        d=WORLD/'chunks'/ck; data=read(base/d/'road_graph.json'); cx,cz=data['chunk_center_world_xz']; c=np.array([cx,0.,cz]); mesh=read_chunks(base/d/'roads_mesh.bin',b'GTAR')
        for g in mesh:g[:,:,:3]+=c
        t=Terrain(base/d/'terrain_mesh.bin',c); region=box(cx-250,cz-250,cx+250,cz+250)
        cells[ck]=(d,c,t,region,{e['id'][-4:]:e for e in data['edges']}); meshes[ck]=mesh
        additions[ck]=[[],[],[],[]]; trims[ck]=[]
    def edge(ck,id):return np.array(cells[ck][-1][id]['spline_points_local'])+cells[ck][1]
    def combine(keys):
        rows=[]
        for ck,key,direction in keys:
            arr=edge(ck,key)[::direction];
            if rows and np.linalg.norm((rows[-1][-1]-arr[0])[[0,2]])>.04:raise ValueError((key,'axis discontinuity'))
            rows.append(arr)
        return Axis(np.vstack([r[:-1] for r in rows[:-1]]+[rows[-1]]))
    def ground(v):
        p=Point(*v[[0,2]]); ck=min(cells,key=lambda k:cells[k][-2].distance(p)); return cells[ck][2].point(v[[0,2]])
    def publish_tri(group,triangles):
        for ck,(d,c,t,reg,e) in cells.items():additions[ck][group]+=list(clip_new(triangles,reg))
    def add_mask(area,fn):
        for ck in cells:
            if cells[ck][-2].intersects(area):trims[ck].append((area,fn))
    br=site['bridge']; track=combine([(cell,k,d) for k,d in br['edges']]); q=track.sample(4.,track.length-4.); start=span(edge(cell,br['edges'][0][0]))[-1]; stop=start+span(edge(cell,br['bridge_edge']))[-1]; sec=br['edge_half']; axis=track.at(q); n=lateral(axis)
    area=footprint(axis+sec*n,axis-sec*n); H=Height([meshes[cell][0]],area.buffer(1))
    a=q[0];b=q[-1]; native_start=H.near(axis[0]); native_end=H.near(axis[-1]);
    design=br['grade_relative_to_bridge_start']
    p=np.array([[start+st,y if y is not None else native_start+.05] for st,y in design]); p[0]=[a,native_start]; p[-1]=[b,native_end]
    if np.any(np.diff(p[:,0])<=0): raise ValueError('grade stations are not increasing')
    grade=PchipInterpolator(*p.T)(q); old=axis[:,1].copy(); axis[:,1]=grade
    def deck(off):
        v=axis+n*off; v[:,1]+=max(0.,abs(off)-br['deck_half'])*.018
        for i in np.flatnonzero(np.minimum(q-a,b-q)<6.):
            f=float(smoothstep(1-min(q[i]-a,b-q[i])/6.)); tmp=v[i].copy();tmp[1]=old[i]; v[i,1]+=f*(H.near(tmp)-v[i,1])
        return v
    def classify_deck(f,k):
        v=f[:,:3].mean(0); dist=track.line.project(Point(*v[[0,2]]));
        if k==1:return False
        if k==2 and (dist<start+9 or dist>stop-6):return v[1]>np.interp(dist,q,grade)-1.05
        if k==0 or k==3:return v[1]>np.interp(dist,q,grade)-2.38
        return v[1]>np.interp(dist,q,grade)-1.35
    add_mask(area,classify_deck)
    asphalt=np.linspace(-br['deck_half'],br['deck_half'],25)
    publish_tri(0,[f for l,r in zip(asphalt[:-1],asphalt[1:]) for f in deck_triangles(deck(r),deck(l),ASPHALT)])
    for sign in (-1,1):
        publish_tri(2,list(deck_triangles(deck(sign*sec)+UP*.12,deck(sign*br['deck_half'])+UP*.12,WALK)))
        publish_tri(3,list(deck_triangles(deck(sign*3.58+.055)+UP*.018,deck(sign*3.58-.055)+UP*.018,MARK)))
    for off in (-.10,.10):publish_tri(3,list(deck_triangles(deck(off+.05)+UP*.018,deck(off-.05)+UP*.018,MARK)))
    m=Model(cells[cell][1][[0,2]]); con=(.52,.52,.50); metal=(.29,.34,.37); edge_nodes=[deck(-sec),deck(sec)]
    for i in range(len(q)-1):
        if q[i+1]<start+br['rail_from_m'] or q[i]>stop-br['rail_to_end_m']:continue
        l,r=[v[i:i+2] for v in edge_nodes]; depth=br['slab_depth']
        m.quad('losa_inferior',l[0]-UP*depth,r[0]-UP*depth,r[1]-UP*depth,l[1]-UP*depth,-UP,con)
        for sign,v in zip([-1,1],[l,r]):
            d=sign*n[i]; u,w=v; m.quad('canto',u-UP*depth,w-UP*depth,w+UP*.25,u+UP*.25,d,con)
            for h in (.44,.93):m.quad('barandilla',u+UP*h,w+UP*h,w+UP*(h+.10),u+UP*(h+.10),d,metal)
            if int(q[i]/2.6)!=int(q[i+1]/2.6):m.quad('postes',u+UP*.18,u+.065*(w-u)/np.linalg.norm(w-u)+UP*.18,u+.065*(w-u)/np.linalg.norm(w-u)+UP*1.03,u+UP*1.03,d,metal)
    stations=br['support_stations']
    for si,st in enumerate(stations):
        median=(si==1)
        i=int(np.argmin(abs(q-(start+st)))); centers=[axis[i]] if median else [axis[i]-n[i]*3.7,axis[i]+n[i]*3.7]
        for mid in centers:
            direction=axis[i+1]-axis[i-1];direction[1]=0.;direction/=np.linalg.norm(direction); base_y=ground(mid)-.20
            top=mid[1]-br['slab_depth']+.08; rad=.54 if median else .80
            corners=[mid+n[i]*rad*sn+direction*.56*ds for sn,ds in [(-1,-1),(-1,1),(1,1),(1,-1)]]
            for A,B in zip(corners,corners[1:]+corners[:1]):
                face=(A+B)/2-mid; m.quad('apoyos',[A[0],base_y,A[2]],[B[0],base_y,B[2]],[B[0],top,B[2]],[A[0],top,A[2]],face,con)
    routes=[]
    for sign,off,label in [(1,-br['lane_offset'],'hacia_alisal'),(-1,br['lane_offset'],'hacia_corban')]:
        points=deck(off)[::3][::sign]; routes.append(dict(id=label,points=points.round(5).tolist()))
    aux_probes=[]
    for s in site['ramps']:
        tr=combine([(cell,k,1) for k in s['ramp']]); reverse=s['junction']=='split'; junction=tr.v[0 if reverse else -1]; into=tr.at(min(32.,tr.length-1) if reverse else max(1.,tr.length-32.))
        ext=[]; last=junction
        for ck,k in s['trunk_extension']:
            v=edge(ck,k); direction=1 if np.linalg.norm((v[0]-last)[[0,2]])<np.linalg.norm((v[-1]-last)[[0,2]]) else -1
            ext.append((ck,k,direction)); last=v[::direction][-1]
        main=combine(ext);
        if np.linalg.norm((main.v[0]-junction)[[0,2]])>.04:raise ValueError((s['id'],'ramp and trunk not connected'))
        main_near=main.at(np.array([0.,3.])); side=float(np.sign(np.dot(into-main_near[0],lateral(main_near)[0]))); assert side
        # The auxiliary lane tapers back to the native shoulder at its far end.
        length=s['aux_m']; st=main.sample(0.,length); xx=main.at(st); nn=lateral(xx); amount=3.35*(1-smoothstep(st/length))
        apron=footprint(xx+side*(3.62+amount+.22)[:,None]*nn,xx+side*3.56*nn)
        source=Height([g[0] for g in meshes.values()],apron.buffer(6.))
        inner=xx+side*3.62*nn; outer=xx+side*(3.85+amount)[:,None]*nn;
        for j,(L,R) in enumerate(zip(inner,outer)):
            L[1]=max(source.near(L),ground(L)+.055); R[1]=max(L[1]-.016*abs(3.85+amount[j]-3.62),ground(R)+.075)
        surface_pol=footprint(inner,outer)
        for f in (.14,.37,.62,.83):
            j=int(np.argmin(abs(st-length*f))); probe=(inner[j]+outer[j])*.5
            aux_probes.append(dict(id=s['id'],p=probe.tolist()))
        def ramp_mask(f,k,ref=main,where=surface_pol):
            if k not in (0,3):return False
            v=f[:,:3].mean(0); d=ref.line.project(Point(*v[[0,2]])); return abs(v[1]-ref.at(d)[1])<1.35
        add_mask(surface_pol,ramp_mask); publish_tri(0,list(deck_triangles(inner,outer,ASPHALT)))
        # Stop the extra edge before it converges on the existing road edge.
        sel=amount>.34
        publish_tri(3,list(deck_triangles(outer[sel]+UP*.018+nn[sel]*side*-.11,outer[sel]+UP*.018+nn[sel]*side*-.22,MARK)))
        for station in np.arange(1.5,length-9.,6.):
            i0,i1=np.searchsorted(st,[station,station+2.6]); io=slice(i0,i1+1)
            publish_tri(3,list(deck_triangles(inner[io]+UP*.020+nn[io]*side*.055,inner[io]+UP*.020-nn[io]*side*.055,MARK)))
        # Join the gore at the branch without flattening either branch's approach grade.
        trunk=Axis(edge(cell,s['trunk_local'])); rt=tr if reverse else Axis(tr.v[::-1]); inward=trunk if reverse else Axis(trunk.v[::-1]); distance=52.
        p0=inward.sample(.3,distance); pp=inward.at(p0); normals=lateral(pp); arm=inward.line.project(Point(*rt.at(24.)[[0,2]])); dside=float(np.sign(np.dot(rt.at(24.)-inward.at(arm),normals[0])));
        rm=rt.at(p0); rn=lateral(rm); rd=float(np.sign(np.dot(pp[-1]-rm[-1],rn[-1]))); rw=cells[cell][-1][s['ramp'][0 if reverse else -1]]['width_m']*.5
        p1=pp+normals*(dside*3.78); p2=rm+rn*(rd*rw*.95); valid=np.flatnonzero(np.einsum("ij,ij->i",p2-p1,normals*dside)>.50)
        if len(valid)>2:
            ids=valid[(np.linalg.norm((p2-p1)[:,[0,2]],axis=1)[valid]<10.5)];
            if len(ids)>2:
                p1,p2=p1[ids],p2[ids]; gore=footprint(p1,p2); ground_y=Height([g[0] for g in meshes.values()],gore.buffer(4.))
                for k in (p1,p2):
                    for v in k:v[1]=ground_y.near(v)
                add_mask(gore,lambda f,k,ref=inward: k in (0,3) and abs(f[:,1].mean()-ref.at(ref.line.project(Point(*f[:,:3].mean(0)[[0,2]])))[1])<1.30)
                publish_tri(0,list(deck_triangles(p1,p2,ASPHALT)))
                for i in range(3,len(p1)-5,5):
                    L=p1[i]*.88+p2[i]*.12+UP*.018; R=p1[i+4]*.12+p2[i+4]*.88+UP*.018
                    if np.linalg.norm(L-R)>.2:
                        d=R-L; U=np.array([-d[2],0,d[0]])*.10/np.linalg.norm(d[[0,2]])
                        publish_tri(3,list(deck_triangles(np.array([L+U,R+U]),np.array([L-U,R-U]),MARK)))
        if reverse:
            path=Axis(np.vstack([main.v[::-1][np.flatnonzero(main.s[::-1]<length+12)[:-1]],tr.v]));
            qd=path.sample(3.,path.length-7.,1.8)
        else:
            path=Axis(np.vstack([tr.v[:-1],main.v[np.flatnonzero(main.s<length+12)]])); qd=path.sample(4.,path.length-3.,1.8)
        rp=path.at(qd); routes.append(dict(id=s['id'],points=rp.round(5).tolist()))
    clear=[]
    for r in site['through']:
        route=Axis(edge(cell,r['edge'])); q0,q1=r['samples']; qd=route.sample(q0,q1,1.7)
        for lane,offset in [('derecho',-1.8),('izquierdo',1.8)]:
            rp=route.shift(qd,offset); routes.append(dict(id=r['id']+'_'+lane,points=rp.round(5).tolist()))
        cross=route.line.intersection(track.line)
        if cross.geom_type!='Point': raise ValueError('missing grade-separated crossing')
        station=route.line.project(cross)
        for offset in (-1.8,1.8):
            v=route.shift(np.array([station-0.1,station,station+0.1]),offset)[1]; clear.append(v.tolist())
    for ck,(d,c,t,reg,_) in cells.items():
        if not any(additions[ck]):continue
        masks=trims[ck]; total=unary_union([v[0] for v in masks]); result=[]
        for i,(old,extra) in enumerate(zip(meshes[ck],additions[ck])):
            def cutter(f):
                v=Point(*f[:,:3].mean(0)[[0,2]]); use=[a for a,fn in masks if a.distance(v)<10 and fn(f,i)]; return unary_union(use) if use else None
            rem=clip_triangles(old,cutter,total); result.append(np.concatenate([rem,np.asarray(extra).reshape(-1,3,10)]))
        encode_chunks(root/d/'roads_mesh.bin',result,b'GTAR',3,c)
    name=site['id']; folder=root/'assets/biblioteca/local/puentes'/name; folder.mkdir(parents=True,exist_ok=True); m.write(folder/'estructura.glb');m.write(folder/'colision.glb',('postes','barandilla'))
    cat=root/'assets/biblioteca/catalogo/indice.json'; idx=root/'assets/mapa/indice_zonas.json'; cc,zz=read(cat),read(idx); zid='puentes/'+name; zz['zonas']=list(dict.fromkeys(zz['zonas']+[zid]));
    for k,f in [(name,'estructura.glb'),(name+'_colision','colision.glb')]:cc['recursos']['modelos'][k]=str((folder/f).relative_to(root))
    save(cat,cc,1);save(idx,zz); dest=root/'assets/mapa/zonas'/zid; save(dest/'zona.json',dict(nombre=site['name'],activa=True));save(dest/'objetos.json',dict(items=[dict(id=name,asset_id=name,collision_asset_id=name+'_colision',collision_layer=1,pos_xz=m.origin[[0,2]].tolist(),y_offset=0.,snap_to_ground=False,rot_deg=0.,scale=1.)]));
    save(root/WORLD/'interchange_tests'/f'{name}.json',dict(routes=routes,aux_probes=aux_probes,clearance_points=clear,bridge_surface=axis[np.argmin(abs(q-(start+stop)/2))].tolist()))

if __name__=='__main__':
    a=argparse.ArgumentParser(description=__doc__);a.add_argument('site',type=Path);a.add_argument('--base',type=Path,required=True);a.add_argument('--root',type=Path,default=Path.cwd());args=a.parse_args();build(read(args.site),args.base,args.root)
