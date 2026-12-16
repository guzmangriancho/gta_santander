"""Bake the Severo Ochoa bridge and existing approach ties in native meshes.

Run once from the pre-Severo world. Source and destination are chunk parent
folders; writes are restricted to the eight GTAR/GTAP/graph files involved.
"""
import argparse
import json
from pathlib import Path
import sys

import numpy as np
import shapely as sh
from shapely.geometry import LineString, Polygon, Point
from shapely.ops import nearest_points
from scipy.interpolate import CubicHermiteSpline, PchipInterpolator
from scipy.ndimage import gaussian_filter1d
from scipy.spatial import cKDTree

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from pipeline.tunnels.mesh_io import encode_chunks, clip_triangles, Terrain
from pipeline.bridges.puente_ricardo_leon import geom, surfaces, profile, read_chunks, read_ped
from pipeline.bridges.ricardo_leon_crossings import clip_vertical_faces
from pipeline.bridges.severo_ochoa_north import emit_approach
from pipeline.tests.road_rim.prepare_severo_ties import prepare

CHUNKS = ('c_18_08', 'c_18_09')
BUNDLE = ('roads_mesh.bin', 'pedestrian_mesh.bin', 'road_graph.json', 'lane_graph.json')


def bake(base: Path, output: Path, census: Path, qa_dir: Path | None = None) -> None:
    names=('70984686','130013969')
    GD=[]; LG=[]; SHIFT=[]; DATA=[]; DS=[]
    for c in CHUNKS:
     src=base/c; dst=output/c
     if dst.is_symlink() or src.resolve()==dst.resolve():
      raise ValueError(f'Output chunk must be independent from source: {dst}')
     if any((dst/f).is_symlink() for f in BUNDLE):
      raise ValueError(f'Output bundles must not be symlinks: {dst}')
     DS.append(dst)
    for c,dst in zip(CHUNKS,DS):
     src=base/c
     dst.mkdir(exist_ok=True,parents=True)
     GD.append(json.loads((src/'road_graph.json').read_text()));LG.append(json.loads((src/'lane_graph.json').read_text()));g=GD[-1];s=np.r_[g['chunk_center_world_xz'][0],0,g['chunk_center_world_xz'][1]];SHIFT.append(s)
     mats=read_chunks(src/'roads_mesh.bin',b'GTAR')+[read_ped(src/'pedestrian_mesh.bin')]
     for m in mats:m[:,:,:3]+=s
     DATA.append(mats)
    A,B,S,M,Q=[geom(np.vstack([data[k] for data in DATA])) for k in range(5)]
    up=np.array([0.,1.,0.]);asphalt=(.22,.22,.23,1.);bike=(.24,.24,.245,1.);line=(.70,.66,.47,1.);walk=(.62,.61,.58,1.); fas=(.51,.49,.46,1.); unders=(.43,.41,.38,1.); rail=(.52,.53,.53,1.); median=(.38,.36,.30,1.); thickness=.64
    new=[[],[],[],[]]
    def emit(k,points,col,normal):
     a,b,c,d=points
     for a,b,c in ((a,b,c),(a,c,d)):
      n=-np.cross(b-a,c-a);l=np.linalg.norm(n)
      if l<1e-9:continue
      if n@normal<0:b,c=c,b;n=-n
      new[k].append(np.array([np.r_[z,n/l,col] for z in (a,b,c)]))
    def smooth(v):
     v=np.clip(v,0.,1.);return v*v*(3.-2.*v)
    def sample(p,groups,guess):
     x=p[[0,2]];return min([y for grp in groups for y in surfaces(x,grp)],key=lambda y:abs(y-guess),default=None)
    # Local OSM survey extract: the two-metre, two-way protected lane is mapped
    # independently from the motor lane at both abutments.
    osm=json.loads(census.read_text())
    cycle_ids=(846937689,846937696,846937695)
    cycle_lines={f['properties'].get('osm_id'):np.array(f['geometry']['coordinates']) for f in osm['features'] if f['geometry']['type']=='LineString' and f['properties'].get('osm_id') in cycle_ids}
    cycle_axis=LineString((np.vstack([cycle_lines[x] for x in cycle_ids])-[435192.,4812440.])*[1,-1])
    class Section:
     def __init__(self,i):
      self.i=i;self.oid=names[i];self.w=2.05 if i==0 else 3.8
      links=[next(e for e in g['edges'] if e['osm_id']==self.oid) for g in GD]
      p=[np.array(e['spline_points_local'])+shf for e,shf in zip(links,SHIFT)]
      if i==1:p.reverse()
      self.L,self.at,self.offset=profile(np.vstack([p[0],p[1][1:]]));self.span=self.L[-1];L=self.span; ax=lambda t:self.at(t)[[0,2]]
      self.ts=np.unique(np.r_[0,L,self.L,np.linspace(0,L,int(L/.85)+1)]);self.xy=np.array([ax(t) for t in self.ts]); self.tree=cKDTree(self.xy)
      self.ys=[sample(self.offset(t,0.),[A],self.at(t)[1]-1.3) for t in [-.09,L+.09]]
      assert all(y is not None for y in self.ys),self.ys
      st=np.arange(.6,L-.3,.7); base_y=np.array([sample(self.offset(t,0.),[A],self.at(t)[1]) for t in st]);assert np.isfinite(base_y).all()
      self.old=PchipInterpolator(st,gaussian_filter1d(base_y,3.),extrapolate=True)
      w=30. if i==0 else 28.
      h0=sample(self.offset(-1.4,0.),[A],self.ys[0]);h1=sample(self.offset(L+1.4,0.),[A],self.ys[1]);
      self.y0=CubicHermiteSpline([0,w],[self.ys[0],self.old(w)],[(self.ys[0]-h0)/1.31,self.old.derivative()(w)])
      self.y1=CubicHermiteSpline([L-w,L],[self.old(L-w),self.ys[1]],[self.old.derivative()(L-w),(h1-self.ys[1])/1.31]);self.blend=w
      self.section=Polygon([self.offset(t,12)[[0,2]] for t in self.ts]+[self.offset(t,-12)[[0,2]] for t in self.ts[::-1]]).buffer(0)
      self.cutxz=Polygon([self.offset(t,self.outer(t)+.35)[[0,2]] for t in self.ts]+[self.offset(t,-self.w-.10)[[0,2]] for t in self.ts[::-1]]).buffer(0)
      print(self.oid,'length',L,'edge y',self.ys,'grade anchors',h0,h1)
     def yh(self,t):
      t=np.clip(t,0.,self.span)
      if t<self.blend:return self.y0(t)
      if t>self.span-self.blend:return self.y1(t)
      return self.old(t)
     def cycle_c(self,t):
      p=self.at(t)[[0,2]]; q=nearest_points(Point(*p),cycle_axis)[1]; normal=(self.offset(t,1.)-self.at(t))[[0,2]]
      return float((np.r_[q.x,q.y]-p)@normal)
     def drive_out(self,t):
      if self.i==1:return self.w
      return self.cycle_c(t)-1.
     def curb_l(self,t):
      if self.i==0:return self.cycle_c(t)+1.
      return 3.80
     def outer(self,t):return self.curb_l(t)+(1.82 if self.i==0 else 1.9)
     def slope(self,t):
      return .12*(smooth(t/8)*smooth((self.span-t)/8))
     def point(self,t,l,h=0.):
      q=self.offset(t,l); q[1]=self.yh(t)+h;return q
     def bike_edge(self,t,l,kind):
      p=self.point(t,l)
      if self.i==1:return p
      # Match the retained north GTAP cycle pavement, a few centimetres higher
      # than the retained roadway. No extension is painted on top of that path.
      t1=self.span
      if kind=='road':h=0.
      else:
       end_l=(self.drive_out(t1) if kind=='in' else self.curb_l(t1))
       anchor=self.offset(t1+.12,end_l); estimate=self.ys[1]+.12
       h_abs=sample(anchor,[Q,S,A],estimate)
       h=0. if h_abs is None else np.clip(h_abs-self.ys[1],-.07,.19)
      p[1]+=h*(1-smooth((t1-t)/9.0))
      return p
     def cut(self,f,k):
      p=f[:,:3].mean(0);xz=p[[0,2]];d,j=self.tree.query(xz);t=self.ts[j];y=float(self.old(np.clip(t,.6,self.span-.3))); newer=float(self.yh(t));
      if d>self.outer(t)+10:return None
      if k==0:
       if min(abs(p[1]-y),abs(p[1]-newer))<1.28:return self.cutxz
      if k in (1,2,4) and y-2.38<p[1]<y+1.45:return self.cutxz
      return None
     def bar(self,a,b,l0,l1,h0,h1,col):
      p,q,r,s=[self.point(t,l,h0) for t,l in [(a,l0),(a,l1),(b,l1),(b,l0)]];N=up*(h1-h0); top=[z+N for z in [p,q,r,s]]; P,Q,R,S=top
      emit(1,top,col,up);emit(1,[p,q,r,s],col,-up)
      for seq,vec in [([p,P,Q,q],p-s),([q,Q,R,r],q-p),([r,R,S,s],s-p),([s,S,P,p],p-q)]:emit(1,seq,col,vec)
     def emit(self):
      for a,b in zip(self.ts,self.ts[1:]):
       aL,bL=self.curb_l(a),self.curb_l(b);ao,bo=self.outer(a),self.outer(b); ac,bc=self.slope(a),self.slope(b); p=self.point
       ab, bb=self.drive_out(a),self.drive_out(b)
       emit(0,[p(a,-self.w),p(a,ab),p(b,bb),p(b,-self.w)],asphalt,up)
       if self.i==0:
        x1,x2=self.bike_edge(a,ab,'in'),self.bike_edge(a,aL,'out');x3,x4=self.bike_edge(b,bL,'out'),self.bike_edge(b,bb,'in')
        emit(0,[x1,x2,x3,x4],bike,up)
        emit(1,[p(a,ab),x1,x4,p(b,bb)],fas,-(p(a,aL)-p(a,ab)))
        def stripe(x,y,q):return (1-q)*x+q*y+up*.012
        for l in [.035,.145]:emit(3,[stripe(x1,x2,l),stripe(x1,x2,l+.023),stripe(x4,x3,l+.023),stripe(x4,x3,l)],line,up)
       emit(1,[p(a,-self.w,-thickness),p(a,ao,-thickness),p(b,bo,-thickness),p(b,-self.w,-thickness)],unders,-up)
       out=p(a,ao)-p(a,aL)
       emit(1,[p(a,-self.w),p(a,-self.w,-thickness),p(b,-self.w,-thickness),p(b,-self.w)],fas,-out)
       inner1=self.bike_edge(a,aL,'out')+up*ac if self.i==0 else p(a,aL,ac)
       inner2=self.bike_edge(b,bL,'out')+up*bc if self.i==0 else p(b,bL,bc)
       out1=p(a,ao,ac);out2=p(b,bo,bc)
       if self.i==0:
        out1[1]+=(inner1[1]-self.yh(a)-ac);out2[1]+=(inner2[1]-self.yh(b)-bc)
       emit(2,[inner1,out1,out2,inner2],walk,up)
       emit(1,[inner1,self.bike_edge(a,aL,'out') if self.i==0 else p(a,aL),self.bike_edge(b,bL,'out') if self.i==0 else p(b,bL),inner2],fas,-out)
       emit(1,[out1,p(a,ao,-thickness),p(b,bo,-thickness),out2],fas,out)
       if a>1.5 and b<self.span-1.5:
        for h in (.23,.42,.63,.86,1.07):
         emit(1,[p(a,ao-.11,h),p(a,ao-.06,h),p(b,bo-.06,h),p(b,bo-.11,h)],rail,up)
         emit(1,[p(a,ao-.11,h-.045),p(a,ao-.11,h),p(b,bo-.11,h),p(b,bo-.11,h-.045)],rail,-out)
         emit(1,[p(a,ao-.06,h-.045),p(a,ao-.06,h),p(b,bo-.06,h),p(b,bo-.06,h-.045)],rail,out)
      for t in np.arange(1.75,self.span-1.75,2.6):
       end=self.outer(t);self.bar(t,t+.09,end-.13,end-.04,.08,1.08,rail)
       if self.i==0 and (int(t*100)%2)==0 and t>8 and t<self.span-18:
        self.bar(t,t+.055,self.drive_out(t)+.08,self.drive_out(t)+.13,.00,.46,(.14,.36,.48,1.))
    secs=[Section(i) for i in range(2)]
    for sec in secs:sec.emit()

    # Rebuild the south cycling approach inside its mapped footprint. The road and
    # sidewalk remain as native geometry on either side of this small cut. The far
    # end is on the real side-street crossing, not an arbitrary taper into the deck.
    first=secs[0]; lead=np.linspace(-13.25,0,55)
    # Existing lane t=-13.25 is asphalt on the Rafael Elola crossing.
    def first_in(t):return first.cycle_c(t)-1.
    def first_out(t):return first.cycle_c(t)+1.
    def lane_before(t,l):
     q=first.offset(t,l); end=first.ys[0]; p=first.offset(t,0.)
     native=sample(p,[A,B],end)
     if native is None:native=end
     q[1]=end+(native-end)*smooth(-t/3.)
     boundary=sample(first.offset(lead[0]-.09,l),[A,B],q[1]);
     if boundary is not None:q[1]+=(boundary-q[1])*(1-smooth((t-lead[0])/2.3))*smooth(-t/3.)
     return q
    for a,b in zip(lead,lead[1:]):
     p,q,r,s0=lane_before(a,first_in(a)),lane_before(a,first_out(a)),lane_before(b,first_out(b)),lane_before(b,first_in(b))
     emit(0,[p,q,r,s0],bike,up)
     curve=np.array(q)-p; n=curve.copy();n[1]=0.
     qa=sample(q,[S,Q],q[1]+.12);ra=sample(r,[S,Q],r[1]+.12)
     if qa is not None and ra is not None and qa>q[1]+.025 and ra>r[1]+.025 and a<-0.6:
      emit(1,[q,np.r_[q[0],qa,q[2]],np.r_[r[0],ra,r[2]],r],fas,-n)
     if a>=-11.85:
      for t0 in (.045,.145):emit(3,[p+(q-p)*t0+up*.012,p+(q-p)*(t0+.025)+up*.012,s0+(r-s0)*(t0+.025)+up*.012,s0+(r-s0)*t0+up*.012],line,up)
    south_cut=Polygon([first.offset(t,first_out(t))[[0,2]] for t in lead]+[first.offset(t,first_in(t))[[0,2]] for t in lead[::-1]]).buffer(0)

    # East approach sidewalk meets the real raised landing adjacent to the Rafael
    # Elola crossing. Refit the abrupt old curb into a short accessible grade.
    south_walk_st=np.linspace(-8.4,0.,43)
    def south_width(t):return 1.82+.53*smooth(-t/4.5)
    def south_foot(t,l):
     q=first.offset(t,first_out(t)+l)
     deck=first.point(0,first.curb_l(0)+l)[1]
     high=sample(q,[S,Q],deck+.12)
     if high is None:high=sample(q,[A,B],deck+.02)
     if high is None:high=deck+.07
     ramp=sample(first.offset(south_walk_st[0]-.14,first_out(south_walk_st[0]-.14)+l),[A,B,S],deck)
     if ramp is None:ramp=deck+.02
     q[1]=deck+(high-deck)*smooth(-t/2.5)
     q[1]=ramp+(q[1]-ramp)*smooth((t-south_walk_st[0])/3.5)
     return q
    for a,b in zip(south_walk_st,south_walk_st[1:]):
     p,q,r,s0=[south_foot(t,l) for t,l in [(a,0.),(a,south_width(a)),(b,south_width(b)),(b,0.)]]
     emit(2,[p,q,r,s0],walk,up)
     u,v=lane_before(a,first_out(a)),lane_before(b,first_out(b))
     emit(1,[p,u,v,s0],fas,p-q)
    south_foot_cut=Polygon([first.offset(t,first_out(t))[[0,2]] for t in south_walk_st]+[first.offset(t,first_out(t)+south_width(t))[[0,2]] for t in south_walk_st[::-1]]).buffer(0.)
    south_ramp_cut=south_cut.buffer(.17).intersection(Point(*first.at(0)[[0,2]]).buffer(6.3))

    # PNOA shows an independent outboard sidewalk continuing to the next marked
    # northern junction. Native asphalt cycling already continues there, but the
    # game has almost no exterior sidewalk width in the first 145 m.
    terrain=Terrain(base/'c_18_09'/'terrain_mesh.bin',SHIFT[1])
    north_cut,north_point,north_offset,north_end=emit_approach(first,(cycle_lines[846937695]-[435192.,4812440.])*[1,-1],S,Q,A,terrain,sample,emit,(walk,fas,bike,line,up))
    # Real continuous central planted strip centered between the adjacent lane edges.
    sa,sb=secs
    for u,v in zip(np.linspace(.014,.986,320)[:-1],np.linspace(.014,.986,320)[1:]):
     pa,pb,pc,pd=sa.point(u*sa.span,-sa.w),sb.point((1-u)*sb.span,-sb.w),sb.point((1-v)*sb.span,-sb.w),sa.point(v*sa.span,-sa.w)
     H=up*.095; emit(1,[pa+H,pb+H,pc+H,pd+H],median,up)
     emit(1,[pa,pa+H,pd+H,pd],fas,pa-pb);emit(1,[pb,pb+H,pc+H,pc],fas,pb-pa)
    # Exact seam split, including vertical fascia/rail faces. Interpolate all attrs.
    seam=(SHIFT[0][2]+SHIFT[1][2])*.5

    def tris_in(f,sg):
     r=[]
     for p,q in zip(f,np.roll(f,-1,axis=0)):
      a,b=(p[2]-seam)*sg,(q[2]-seam)*sg
      if a>=0:r.append(p)
      if (a<0<b) or (b<0<a):
       w=p+(q-p)*(a/(a-b));w[2]=seam;r.append(w)
     if len(r)<3:return []
     return [np.array([r[0],r[i],r[i+1]]) for i in range(1,len(r)-1)]

    def cut_for(f,k):
     tests=[c for sec in secs if (c:=sec.cut(f,k)) is not None]
     return sh.union_all(tests) if tests else None
    window=sh.union_all([s.cutxz for s in secs]+[south_cut,north_cut]).convex_hull
    for ci,(data,s,dst) in enumerate(zip(DATA,SHIFT,DS)):
     for k in (0,1,2,4):
      if k in (0,1,2):
       # The generic polygon clip does not bisect projected vertical triangles.
       # Remove the old raised roadside skirts that belong to the replaced span;
       # keep any old structural face that stays below the replacement deck.
       fs=data[k]; keep=np.ones(len(fs),bool)
       for j in np.flatnonzero((abs(fs[:,:,4].mean(1))<.35)&(np.ptp(fs[:,:,1],axis=1)>.32)):
        f=fs[j]; dm=f[:,:3].mean(0);xz=f[:,[0,2]]
        for sec in secs:
         dd,idx=sec.tree.query(xz);ts=sec.ts[idx]; high=np.max(f[:,1]-np.array([sec.yh(t) for t in ts]));
         if high<.22 or min(dd)>sec.outer(ts[0])+.3:continue
         if sec.cutxz.buffer(.09).covers(sh.LineString(xz)) or (k==0 and sec.cutxz.intersection(sh.LineString(xz)).length>.55*sh.LineString(xz).length and abs(dm[1]-sec.old(np.mean(ts)))<1.35):
          keep[j]=False;break
       data[k]=fs[keep]
      if ci==0:
       def south_surface(f):
        c=f[:,:3].mean(0);return 40.49<c[1]<41.45 and np.linalg.norm(c[[0,2]]-first.at(-6)[[0,2]])<23. and ((k in (0,4) and f[:,4].mean()>.35) or (k in (1,2) and f[:,4].mean()>.6))
       if k==4:
        # The beige ramp wings can protrude beyond the former generated curb.
        data[k]=clip_triangles(data[k],lambda f:south_ramp_cut if np.linalg.norm(f[:,6:9].mean(0)-[.76,.68,.58])<.04 and south_surface(f) else None,south_ramp_cut)
       if k in (1,2,4):
        data[k]=clip_triangles(data[k],lambda f:south_foot_cut if south_surface(f) else None,south_foot_cut)
       if k in (1,2,4):
        rim=south_foot_cut.buffer(.15)
        data[k]=clip_vertical_faces(data[k],rim,lambda f:abs(f[:,4].mean())<.34 and f[:,1].min()<41.17 and 40.95<f[:,1].max()<41.55 and 1508.3<f[:,2].mean()<1517.1 and -5329.<f[:,0].mean()<-5321.8)
       data[k]=clip_triangles(data[k],lambda f:south_cut if south_surface(f) else None,south_cut)
       if k in (1,2,4):
        data[k]=clip_vertical_faces(data[k],south_cut,lambda f: abs(f[:,4].mean())<.22 and 40.50<f[:,1].mean()<41.37 and np.linalg.norm(f[:,:3].mean(0)[[0,2]]-first.at(-6)[[0,2]])<22.)
      if ci==1 and k in (0,1,2,4):
       def north_surface(f):
        c=f[:,:3].mean(0)
        if not 57.9<c[1]<63.3:return False
        return True
       data[k]=clip_triangles(data[k],lambda f:north_cut if north_surface(f) and f[:,4].mean()>.45 else None,north_cut)
       data[k]=clip_vertical_faces(data[k],north_cut,lambda f:north_surface(f) and abs(f[:,4].mean())<.27 and (north_cut.bounds[0]-8<c[0]<north_cut.bounds[2]+8 if (c:=f[:,:3].mean(0)) is not None else False) and north_cut.bounds[1]-8<c[2]<north_cut.bounds[3]+8)
      data[k]=clip_triangles(data[k],lambda f:cut_for(f,k),window)
     sg=1 if ci==0 else -1
     for k in range(4):
      extra=np.asarray([p for f in new[k] for p in tris_in(f,sg)]).reshape(-1,3,10);data[k]=np.vstack([data[k],extra]);
     for mat in data:mat[:,:,:3]-=s
     encode_chunks(dst/'roads_mesh.bin',data[:4],b'GTAR',3,np.zeros(3));encode_chunks(dst/'pedestrian_mesh.bin',[data[4]],b'GTAP',2,np.zeros(3));
     for sec in secs:
      ed=next(e for e in GD[ci]['edges'] if e['osm_id']==sec.oid)
      for ob,key in [(ed,'spline_points_local')]+[(l,'points_local') for l in LG[ci]['lanes'] if str(l.get('osm_id'))==sec.oid]:
       for pt in ob[key]:
        _d,j=sec.tree.query((np.asarray(pt)+s)[[0,2]]);pt[1]=round(float(sec.yh(sec.ts[j])),4)
     (dst/'road_graph.json').write_text(json.dumps(GD[ci],ensure_ascii=False));(dst/'lane_graph.json').write_text(json.dumps(LG[ci],ensure_ascii=False))
    if qa_dir is not None:
     # Reload quantized on-disk output: decisions about support come from the final
     # bundle, not from the mathematical strip or the pre-edit surface.
     matrices=[]
     for dst,shift in zip(DS,SHIFT):
      m=read_chunks(dst/'roads_mesh.bin',b'GTAR')+[read_ped(dst/'pedestrian_mesh.bin')]
      for f in m:f[:,:,:3]+=shift
      matrices.append(m)
     sets=[geom(np.vstack([m[k] for m in matrices])) for k in (0,1,2,4)]
     prepare(qa_dir,GD,SHIFT,secs,sets,sample,(north_point,north_offset,north_end))


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--source', type=Path, required=True, help='Original chunk parent')
    p.add_argument('--output', type=Path, required=True, help='Independent chunk parent')
    p.add_argument('--census', type=Path, default=Path('datos_reales/vectorial/peatonal_osm.geojson'))
    p.add_argument('--qa-dir', type=Path, help='Write route and ray inputs from the baked output')
    args = p.parse_args()
    bake(args.source, args.output, args.census, args.qa_dir)


if __name__ == '__main__':
    main()
