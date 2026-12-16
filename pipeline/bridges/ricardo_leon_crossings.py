"""Replace two obsolete crossing-ramp patches at Ricardo León, in local coords."""
import numpy as np
import shapely as sh
from shapely.geometry import Polygon, Point, LineString
from shapely.ops import nearest_points

def refit_crossing(groups,ped,shift):
    rectangles = [(-3814.05, 749.9, -3811.6, 752.15), (-3726.05, 834.88, -3721.85, 839.2)]
    floors = [(30.8,31.8),(17.05,18.5)]
    old = ped[:,:,:3] + shift
    ramp = np.max(np.abs(ped[:,:,6:9].mean(1)-[.76,.68,.58]),axis=1)<.012
    remove=np.zeros(len(ped),bool)
    for i,(bounds,(lo,hi)) in enumerate(zip(rectangles,floors)):
        found=ramp & (old[:,:,0].min(1)>bounds[0]) & (old[:,:,0].max(1)<bounds[2]) & (old[:,:,2].min(1)>bounds[1]) & (old[:,:,2].max(1)<bounds[3]) & (old[:,:,1].min(1)>lo) & (old[:,:,1].max(1)<hi)
        assert np.count_nonzero(found)==3,(i,np.flatnonzero(found))
        remove |= found
        original=sh.union_all(sh.polygons(old[found][:,:,[0,2]]))
        rebuilt=[]
        for kind,X in enumerate(groups[:3]):
            F = X[:,:,:3] + shift
            hits = ((F[:,:,0].min(1)<bounds[2]+1)&(F[:,:,0].max(1)>bounds[0]-1)&(F[:,:,2].min(1)<bounds[3]+1)&(F[:,:,2].max(1)>bounds[1]-1)&(F[:,:,1].mean(1)>lo-.65)&(F[:,:,1].mean(1)<hi+.20)&(X[:,:,4].mean(1)>.65))
            for tri in F[hits]:
                poly=Polygon(tri[:,[0,2]])
                if poly.area>1e-7:rebuilt.append((poly,tri,kind))
        assert rebuilt
        cover=sh.union_all([a[0] for a in rebuilt]); gap=original.difference(cover)
        print('Ricardo crossing',i,'old area',original.area,'unsupported before fill',gap.area)
        assert gap.area<(0.01 if i==0 else 1.8)
        if gap.area<.0001:continue
        def drape(x,z):
            q=Point(x,z)
            ranked=sorted([(poly.distance(q),k,poly,f) for poly,f,k in rebuilt],key=lambda rec: rec[:2]); best=[]
            for dis,k,poly,f in ranked:
                if dis>ranked[0][0]+.002:break
                t=nearest_points(poly,q)[0]; a,b,c=f
                du,dv=np.linalg.solve(np.column_stack(((b-a)[[0,2]],(c-a)[[0,2]])),np.r_[t.x,t.y]-a[[0,2]])
                y=a[1]+du*(b[1]-a[1])+dv*(c[1]-a[1]);best.append((y,k))
            return [x,max(best)[0],z]
        patches=[]
        for geom in getattr(gap,'geoms',[gap]):
            if geom.area<1.e-7:continue
            for tri in sh.constrained_delaunay_triangles(geom).geoms:
                pts=np.array([drape(x,z) for x,z in tri.exterior.coords[:3]])
                a,b,c=pts; n=-np.cross(b-a,c-a); norm=np.linalg.norm(n)
                if norm<1.e-10:continue
                if n[1]<0:pts=pts[[0,2,1]];n=-n
                patches.append(np.array([np.r_[p-shift,n/norm,.51,.47,.42,1.] for p in pts]))
        groups[2]=np.concatenate([groups[2],np.asarray(patches).reshape(-1,3,10)])
    return ped[~remove]

def clip_vertical_faces(faces, region, select):
    """Clip nearly vertical triangles in their (projected along edge, Y) plane."""
    kept=[]; match=0
    for f in faces:
        if not select(f):
            kept.append(f);continue
        coords=f[:,[0,2]]
        i,j=max(((i,j) for i,j in ((0,1),(1,2),(2,0))), key=lambda ij:np.linalg.norm(coords[ij[1]]-coords[ij[0]]))
        v=coords[j]-coords[i]; length=np.linalg.norm(v)
        if length<.00001:
            if not region.covers(Point(*coords[i])):kept.append(f)
            else:match+=1
            continue
        u=v/length; a=(coords-coords[i])@u
        keep=LineString([coords[i],coords[j]]).difference(region)
        if keep.length >= length-1e-5:kept.append(f); continue
        match+=1
        for line in getattr(keep,'geoms',[keep]):
            if line.length<.00001:continue
            low,high=sorted((np.array(line.coords)[[0,-1]]-coords[i])@u)
            part=f.copy()
            for c,sg in ((low,1.),(high,-1.)):
                nn=[]
                for p,q in zip(part,np.roll(part,-1,axis=0)):
                    h=(np.dot(p[[0,2]]-coords[i],u)-c)*sg
                    k=(np.dot(q[[0,2]]-coords[i],u)-c)*sg
                    if h>=-.000001:nn.append(p)
                    if h*k<0.:nn.append(p+(q-p)*(h/(h-k)))
                part=np.asarray(nn)
                if len(part)<3:break
            for k in range(1,len(part)-1):kept.append(part[[0,k,k+1]])
    print('vertical edits:',match)
    return np.asarray(kept).reshape(-1,3,10)

def lower_nw_sidewalk(faces, offset, road_sample):
    """Drape the two curb cuts through the existing NW crossing footprint."""
    from pipeline.tunnels.mesh_io import triangles, subface, clip_triangles
    nn=offset(0,0.)[[0,2]]; u=offset(1.,0.)[[0,2]]-nn;u/=np.linalg.norm(u); w=np.r_[-u[1],u[0]]
    def center(t,l):return nn+t*u+l*w
    def sq(t1,t2,l1,l2):return Polygon([center(t1,l1),center(t2,l1),center(t2,l2),center(t1,l2)])
    def rule(f): return 30.99<f[:,1].mean()<31.9 and np.linalg.norm(f[:,:3].mean(0)[[0,2]]-nn)<15
    def trim(t): return np.clip(t,0.,1.)
    T=np.array([-2.4,-2.1,-1.8,-1.55,-1.32,-1.08,-.84,-.60,-.36,-.12,.08,.26,.47]); E=np.array([7.,7.17,7.35,7.54,7.75,8.0,8.25,8.53,8.80,9.0]);
    regions=[sq(T[0],T[-1],sg*E[0],sg*E[-1]) for sg in (-1,1)]
    replacement=[]
    for k, sg in enumerate((-1,1)):
        region=regions[k]; bays=[sq(a,b,sg*l,sg*m) for a,b in zip(T,T[1:]) for l,m in zip(E,E[1:])]; tree=sh.STRtree(bays)
        xlo,zlo,xhi,zhi=region.bounds
        near=(faces[:,:,0].min(1)<xhi)&(faces[:,:,0].max(1)>xlo)&(faces[:,:,2].min(1)<zhi)&(faces[:,:,2].max(1)>zlo)&(faces[:,:,4].mean(1)>.6)
        for f in faces[near]:
            if not rule(f):continue
            poly=Polygon(f[:,[0,2]])
            if poly.area<1.e-8: continue
            for ix in tree.query(poly,predicate='intersects'):
                for tri in triangles(poly.intersection(bays[ix])):
                    new=subface(f,tri)
                    for v in new:
                        t,l=(v[[0,2]]-nn)@u,(v[[0,2]]-nn)@w
                        hit=road_sample(t,sg*(6.98 if sg<0 else 7.16))
                        if hit is None:hit=road_sample(t,sg*6.5)
                        if hit is None:continue
                        blend=trim((t-T[0])/1.06)*trim((T[-1]-t)/.51)*trim((E[-1]-abs(l))/(E[-1]-(7.37 if sg<0 else 7.65)))
                        v[1]-=max(0.,min(.23,v[1]-hit-.008))*blend
                    norm=-np.cross(new[1,:3]-new[0,:3],new[2,:3]-new[0,:3]); ln=np.linalg.norm(norm)
                    if ln>1e-8:new[:,3:6]=norm/ln;replacement.append(new)
    window=sh.union_all(regions)
    final=clip_triangles(faces,lambda f:window if f[:,4].mean()>.6 and rule(f) else None,window)
    open_curb=sh.union_all([sq(-1.34,.05,sg*7.,sg*8.8) for sg in (-1,1)])
    final=clip_vertical_faces(final,open_curb,lambda f:abs(f[:,4].mean())<.35 and np.ptp(f[:,1])<1.18 and rule(f))
    print('northwest ramp faces',len(replacement))
    return np.concatenate([final,np.asarray(replacement).reshape(-1,3,10)])

def regrade_zebra(faces, asphalt, offset, span):
    centers=[(-.65,31.22),(span+.65,17.67)]
    rebuilt=0
    for ix,f in enumerate(faces):
        if f[:,4].mean()<.72 or f[:,6:9].mean()<.905:continue
        p=f[:,:3].mean(0)
        for t,y in centers:
            axis=offset(t,0.)[[0,2]]; tangent=offset(t+.02,0.)[[0,2]]-offset(t-.02,0.)[[0,2]];tangent/=np.linalg.norm(tangent)
            delta=p[[0,2]]-axis
            if abs(delta@tangent)>1.6 or np.linalg.norm(delta)>8.05 or abs(p[1]-y)>.38:continue
            result=[]
            for v in f:
                hit=asphalt(v[[0,2]],v[1])
                if hit is None:break
                result.append(hit+.016)
            if len(result)==3:
                f[:,1]=result
                N=-np.cross(f[1,:3]-f[0,:3],f[2,:3]-f[0,:3]);n=np.linalg.norm(N)
                if n>1e-8:f[:,3:6]=N/n
                rebuilt+=1
            break
    print('approach paint faces draped:',rebuilt)
    return faces
