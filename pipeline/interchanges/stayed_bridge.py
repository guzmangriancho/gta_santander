"""Cable-stayed motorway overpass with separate native carriageway axes."""
import argparse
from pathlib import Path
import numpy as np
from scipy.interpolate import PchipInterpolator, CubicHermiteSpline
from shapely.geometry import Point
from pipeline.interchanges.build import Axis, Height, WORLD, UP, ASPHALT, MARK, WALK
from pipeline.tunnels.build import Model, deck_triangles, read, save
from pipeline.tunnels.geometry import span, lateral, footprint, smoothstep
from pipeline.tunnels.mesh_io import Terrain, clip_triangles, encode_chunks, read_chunks


def beam(model,name,p0,p1,r0,r1,col,n=8):
    axis=p1-p0; axis/=np.linalg.norm(axis); u=np.cross(axis,UP if abs(axis[1])<.92 else [1.,0.,0.]);u/=np.linalg.norm(u); v=np.cross(axis,u)
    ring=np.array([u*np.cos(a)+v*np.sin(a) for a in np.linspace(0,2*np.pi,n+1)])
    for j in range(n):model.quad(name,p0+r0*ring[j],p1+r1*ring[j],p1+r1*ring[j+1],p0+r0*ring[j+1],ring[j]+ring[j+1],col)


def build(site,base,root):
    if base.resolve()==root.resolve():raise ValueError('separate source required')
    d=WORLD/'chunks'/site['chunk']; g=read(base/d/'road_graph.json'); x,z=g['chunk_center_world_xz']; c=np.array([x,0,z]); edges={e['id'][-4:]:e for e in g['edges']}; get=lambda key:np.array(edges[key]['spline_points_local'])+c
    t=Terrain(base/d/'terrain_mesh.bin',c); mesh=read_chunks(base/d/'roads_mesh.bin',b'GTAR');
    for f in mesh:f[:,:,:3]+=c
    axes=[]; bridge=[]
    for row in site['sides']:
        a,b,e=[get(k)[::sgn] for k,sgn in row]
        if any(np.linalg.norm((l[-1]-r[0])[[0,2]])>.035 for l,r in [(a,b),(b,e)]):raise ValueError('plan is discontinuous')
        # Keep the southern roundabout mouth unmodified and blend over 16 m north of the bridge.
        aa=Axis(np.vstack([a[:-1],b[:-1],e])); l=span(a)[-1]; h=l+span(b)[-1]; axes.append(aa); bridge.append((l,h))
    rs=np.linspace(0,1,158); rows=[]; route=[]; m=Model(c[[0,2]]); added=[[],[],[],[]]
    for j,(a,(s0,s1)) in enumerate(zip(axes,bridge)):
        q=np.unique(np.r_[a.sample(s0-18.,s1+2.3,.68),s0,s1]); v=a.at(q); side=lateral(v); area=footprint(v+side*6.15,v-side*6.15); H=Height(mesh[:3],area.buffer(1));
        ys=H.near(v[0]); ye=H.near(v[-1]); south_samples=[]
        for st in np.linspace(s1+1.5,s1+3.7,6):
            z=a.at(st); h=H.near(z); south_samples.append((st,h))
        native_slope=float(np.clip(np.polyfit(*np.asarray(south_samples).T,1)[0],-.045,.045))
        prof=np.array([[q[0],ys],[s0-7.,ys-.50],[s0+9.,46.55],[s0+36.,46.33],[s0+61.,45.83],[s0+77.,45.07],[s0+93.,44.05],[s1-1.5,ye+.16],[q[-1],ye]])
        profile=PchipInterpolator(*prof.T); main=v.copy(); main[:,1]=profile(q)
        join=s1-19.; join_y=44.45
        finish=CubicHermiteSpline([join,q[-1]],[join_y,ye],[-.10,native_slope]); before=q<join
        main[~before,1]=finish(q[~before]); cross=(q>join-7)&before
        main[cross,1]+=smoothstep((q[cross]-(join-7))/7)*(join_y-.10*(q[cross]-join)-main[cross,1])
        def deck(off):
            r=main+side*off
            for i in np.flatnonzero(q-q[0]<5.5):
                w=smoothstep(1-(q[i]-q[0])/5.5); test=v[i]+side[i]*off; r[i,1]+=w*(H.near(test)-r[i,1])
            end_test=v[-1]+side[-1]*off; end_h=H.near(end_test)
            for i in np.flatnonzero(q[-1]-q<6.):
                w=smoothstep(1-(q[-1]-q[i])/6.); r[i,1]+=w*(main[i,1]+(end_h-ye)-r[i,1]);
            return r
        grid=np.linspace(-3.8,3.8,23)
        for l,r in zip(grid[:-1],grid[1:]):added[0]+=list(deck_triangles(deck(r),deck(l),ASPHALT))
        for off in (-3.61,3.61):added[3]+=list(deck_triangles(deck(off+.06)+UP*.021,deck(off-.06)+UP*.021,MARK))
        for s in np.arange(q[0]+1,q[-1]-4,8):
            sub=(q>=s)&(q<=s+3.4);added[3]+=list(deck_triangles(deck(.055)[sub]+UP*.022,deck(-.055)[sub]+UP*.022,MARK))
        inner=1 if j==0 else -1; outer=-inner
        for sn in [inner,outer]:
            dest=sn*(4.66 if sn==inner else 6.32); t1,t2=deck(sn*3.80)+.10*UP,deck(dest)+.10*UP
            if sn==outer:
                # Taper exterior footway to the native 1.8 m edge at the two tie-ins.
                blend=np.minimum(1,np.minimum(q-q[0],q[-1]-q)/9); t2=t1+(t2-t1)*(.72+.28*blend[:,None]);
            added[2]+=list(deck_triangles(t1,t2,WALK));
        # Four lanes exercised independently; keep the fixture on the playable asphalt.
        for sn,label in ([(-1,'derecho'),(1,'izquierdo')] if j==0 else [(1,'derecho'),(-1,'izquierdo')]):
            uq=a.sample(s0-15,s1+2.,1.65); y=np.stack([np.interp(uq,q,deck(sn*1.83)[:,k]) for k in range(3)],axis=-1); y=y if j==0 else y[::-1]; route.append(dict(id=('hacia_pctcan' if j==0 else 'desde_pctcan')+'_'+label,points=y.round(5).tolist()))
        rows.append((a,q,s0,s1,deck(6.32*outer),deck(4.66*inner),area,profile,main))
    north_south=[]; inners=[]; walks=[]
    for a,q,s0,s1,out,inside,area,p,main in rows:
        stations=s0+(s1-s0)*rs
        north_south.append(np.stack([np.interp(stations,q,out[:,j]) for j in range(3)],axis=-1)); walks.extend((out[i]+(inside[i]-out[i])*.10+UP*.10).tolist() for i in np.linspace(np.searchsorted(q,s0)+8,np.searchsorted(q,s1)-8,6,dtype=int)); inners.append(np.stack([np.interp(stations,q,inside[:,j]) for j in range(3)],axis=-1))
    left,right=north_south; mid=(left+right)*.5; tang=lateral(mid); slab=.82; concrete=(.53,.55,.55); steel=(.78,.79,.76); wire=(.69,.71,.66); metal=(.29,.34,.36)
    # Close the inner strip and construct one continuous shallow deck, not two independent slabs.
    added[0]+=list(deck_triangles(inners[0]+UP*.06,inners[1]+UP*.06,(.45,.44,.41,1.)))
    for i in range(len(rs)-1):
        aa,ab=left[i:i+2]; ba,bb=right[i:i+2];
        m.quad('losa',aa-UP*slab,ab-UP*slab,bb-UP*slab,ba-UP*slab,-UP,concrete)
        for sn,L,R in [(-1,aa,ab),(1,ba,bb)]:
            direction=tang[i]*sn; m.quad('canto',L-UP*slab,R-UP*slab,R+UP*.18,L+UP*.18,direction,concrete)
            for h in [.44,.94]:
                m.quad('pretil',L+UP*h,R+UP*h,R+UP*(h+.07),L+UP*(h+.07),direction,metal)
                m.quad('pretil',L+UP*h-direction*.065,R+UP*h-direction*.065,R+UP*(h+.07)-direction*.065,L+UP*(h+.07)-direction*.065,-direction,metal)
            if i%4==0:
                e=L+(R-L)*.17; m.quad('pretil',L+UP*.16,e+UP*.16,e+UP*1.02,L+UP*1.02,direction,metal)
    for i in [5,len(rs)-5]:
        AA,BB=left[i],right[i];
        m.quad('estribos',AA-UP*slab,BB-UP*slab,[BB[0],t.point(BB[[0,2]])-.5,BB[2]],[AA[0],t.point(AA[[0,2]])-.5,AA[2]],(mid[i+1]-mid[i-1])*(1 if i<10 else -1),concrete)
    def center(fr):return np.stack([np.interp(fr,rs,mid[:,j]) for j in range(3)],axis=-1)
    pos=center(.20); lean=center(.29)-pos; lean[1]=0.
    peak=pos+UP*site['pylon_height_m']+lean*.69
    base_p=pos-UP*.4; top=peak
    beam(m,'mastil',base_p,top,1.55,.47,steel,n=4)
    beam(m,'contrafuerte',pos-UP*1.8,base_p,2.05,1.56,concrete,n=4)
    lateral_p=tang[int(len(rs)*.2)]
    for n,fr in enumerate(np.linspace(.33,.96,site['main_stays'])):
        A=peak-UP*(1.1+n*.62); B=center(fr)+UP*.29
        beam(m,'tirantes',A,B,.071,.064,wire,n=6)
        beam(m,'anclajes',B-UP*.12,B+UP*.27,.16,.10,concrete,n=6)
    north=center(.018)
    for sign in [-1,1]:
        for n in range(site['backstays_per_fan']):
            A=peak-UP*(2.0+n*.78)+lateral_p*.27*sign; B=north+lateral_p*sign*(6.3+n*.25); B[1]=max(B[1]-.25,t.point(B[[0,2]])+.15)
            beam(m,'retenidas',A,B,.062,.062,wire,n=6)
    # Keep native S-20 completely out of the mask using both plan and grade.
    mask=rows[0][6].union(rows[1][6])
    result=[]
    for i,group in enumerate(mesh):
        def cut(f):
            p=f[:,:3].mean(0); pt=Point(*p[[0,2]]); areas=[]
            for a,q,s0,s1,out,inside,area,profile,main in rows:
                if area.distance(pt)>10:continue
                q0=a.line.project(pt);
                grade=float(profile(np.clip(q0,q[0],q[-1])))
                is_old_deck=p[1]>grade-3.85 and p[1]>t.point(p[[0,2]])+.30
                is_approach=(q0<s0+7 or q0>s1-8) and p[1]>grade-.82
                if is_old_deck or is_approach: areas.append(area)
            return mask if len(areas)==2 else areas[0] if areas else None
        rest=clip_triangles(group,cut,mask) if i in (0,2,3) else group
        result.append(np.concatenate([rest,np.asarray(added[i]).reshape(-1,3,10)]))
    encode_chunks(root/d/'roads_mesh.bin',result,b'GTAR',3,c)
    checks=[]; axis_line=Axis(mid)
    for r in site['through']:
        tr=Axis(get(r['edge'])); a,b=r['samples']; q=tr.sample(a,b,1.7); cross=tr.line.intersection(axis_line.line)
        if cross.geom_type!='Point':raise ValueError('missing grade separation')
        s=tr.line.project(cross)
        for sn,label in [(-1,'derecho'),(1,'izquierdo')]:
            v=tr.shift(q,sn*1.8);route.append(dict(id=r['id']+'_'+label,points=v.round(5).tolist()))
            p=tr.shift(np.array([s-.1,s,s+.1]),sn*1.8)[1];checks.append(p.tolist())
    name=site['id']; dest=root/'assets/biblioteca/local/puentes'/name; dest.mkdir(parents=True,exist_ok=True);m.write(dest/'estructura.glb');m.write(dest/'colision.glb',('tirantes','retenidas','anclajes','pretil'))
    cat=root/'assets/biblioteca/catalogo/indice.json'; idx=root/'assets/mapa/indice_zonas.json'; cc,zz=read(cat),read(idx); zone='puentes/'+name; zz['zonas']=list(dict.fromkeys(zz['zonas']+[zone]));
    for k,p in [(name,'estructura.glb'),(name+'_colision','colision.glb')]:cc['recursos']['modelos'][k]=str((dest/p).relative_to(root))
    save(cat,cc,1);save(idx,zz); zdir=root/'assets/mapa/zonas'/zone;save(zdir/'zona.json',dict(nombre=site['name'],activa=True));save(zdir/'objetos.json',dict(items=[dict(id=name,asset_id=name,collision_asset_id=name+'_colision',collision_layer=1,pos_xz=m.origin[[0,2]].tolist(),y_offset=0.,snap_to_ground=False,rot_deg=0.,scale=1.)]));
    save(root/WORLD/'interchange_tests'/f'{name}.json',dict(routes=route,aux_probes=[],walk_probes=walks,clearance_points=checks,bridge_surface=mid[len(mid)//2].tolist()))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('site',type=Path);p.add_argument('--base',type=Path,required=True);p.add_argument('--root',type=Path,default=Path.cwd());a=p.parse_args();build(read(a.site),a.base,a.root)
