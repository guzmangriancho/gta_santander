"""Local evidence-bound insertion of an actual street parking pocket in GTAR."""
from pathlib import Path
from collections import Counter
import json, sys, struct, hashlib
import shapely as sh
from shapely import Point, Polygon, LineString, box, union_all
from shapely.affinity import scale, translate
import numpy as np
from pipeline.interchanges.perimetro import get,mesh,group_bytes
from pipeline.interchanges.arcen import mesh_parts
from pipeline.tunnels.geometry import triangles,orient_face
from pipeline.tunnels.mesh_io import clip_triangles,encode_chunks,read_chunks,Terrain
from pipeline.marcas.parkings import RoadDeck,Painter,WHITE
from pipeline.marcas.apron import to_frame,bay_exit_template,draw_bay_marks

B=Path(sys.argv[1]).resolve(); O=Path(sys.argv[2]).resolve(); conf=json.loads((O/'site.json').read_text()); chunk=conf['chunk']; d,g,c=get(B,chunk); f=d/'roads_mesh.bin'; raw=f.read_bytes(); orig=mesh(B,chunk); ground=Terrain(d/'terrain_mesh.bin',c)
w=np.asarray(conf['world']); p=Polygon(w); org=w[0]; axis=w[1]-w[0]; axis/=np.linalg.norm(axis); n=np.array([axis[1],-axis[0]]); local=lambda shape:to_frame(shape,org,axis,n); xyz=lambda x,z:org+axis*x+n*z
area=box(*p.buffer(17).bounds); native=RoadDeck(orig[:2],area); walk=RoadDeck((orig[2],),area); A=local(union_all(native.polys)); Q=local(union_all(walk.polys)); zone=box(2.,.3,67.,8.5)
# Reuse the exact existing asphalt edge by subtracting it, maintain the native
# sidewalk on the grass side, and taper the new bay into original kerb ends.
outline=Polygon([(2,8.5),(8,.30),(61,.30),(67,8.5)])
new=outline.difference(A); assert new.geom_type=='Polygon' and new.area>300 and A.distance(new)<1e-6
assert new.intersection(A).area<1e-7
walk_remainder=Q.difference(new); widths=[]
for s in np.arange(9.,61.,1.):
 cross=walk_remainder.intersection(LineString([(s,-4),(s,.31)])); widths.append(cross.length)
assert min(widths)>1.85,(min(widths),max(widths))
# Boundary protection for current stripes, crosswalks and the existing buildings.
scoped=lambda faces,region: [Polygon(tri[:,[0,2]]) for tri in faces if region.intersects(Polygon(tri[:,[0,2]])) and Polygon(tri[:,[0,2]]).is_valid and Polygon(tri[:,[0,2]]).area>1e-7]
mask=to_frame(new,org,axis,n,True); existing=union_all(scoped(orig[3],mask.buffer(9.)),grid_size=.001)
assert mask.intersection(existing).area<.001
P=read_chunks(d/'pedestrian_mesh.bin',b'GTAP')[0]; P[:,:,:3]+=c; walk_other=union_all(scoped(P,mask),grid_size=.001); overlapping_other=mask.intersection(walk_other).area
assert overlapping_other<.01,overlapping_other

# Samples include every original seam break plus short stations, so the new
# road touches the same 3D edge rather than floating above an offset copy.
seam=new.boundary.intersection(A.boundary); lines=[l for l in sh.get_parts(seam) if l.geom_type=='LineString' and l.length>1e-6]; assert sum(l.length for l in lines)>55
ends=(new.bounds[0],new.bounds[2]);
def atedge(s):
 hit=A.intersection(LineString([(s,4.8),(s,13.8)])); q=[e.bounds[1] for e in sh.get_parts(hit) if e.geom_type=='LineString' and e.length>.10];
 if not q:raise ValueError(f'no road edge at {s}')
 v=min(q); p=xyz(s,v); h=native.at(p,ground.point(p)+.10,.045,.45);
 if h is None:raise ValueError(f'missing source road height at {s} {v}')
 return v,h.y

def outer(s):
 if s<8.:return .30+(8.50-.30)*(8.-s)/6.
 if s>61.:return .30+(8.50-.30)*(s-61.)/6.
 return .30

def calc(s,t):
 edge,y=atedge(s); out=outer(s); p=xyz(s,out); curb=walk.at(p,y+.15,.10,.55); k=0.
 if curb is not None and edge-out>.75:k=float(np.clip((curb.y-.14-y)/(edge-out),-.027,.019))
 return y+max(0.,edge-t)*k

UP=np.array([0.,1.,0.]); color=np.array(orig[1][0,0,6:10]); color=np.array([.26,.27,.30,1.]); pavement=[]; curbs=[]; clearance=[]; seam_heights=[];
ss=np.unique(np.concatenate([np.linspace(*ends,int(np.ceil((ends[1]-ends[0])/.65))+1),[8,61],*[np.array(l.coords)[:,0] for l in lines]]));
for i in range(len(ss)-1):
 u,v=ss[i:i+2];
 if v-u<1e-7:continue
 for sub in triangles(new.intersection(box(u,0.,v,8.8))):
  vv=[]
  for s,t in sub:
   q=xyz(s,t); y=calc(s,t);vv.append([q[0],y,q[1]]); clearance.append(y-ground.point(q))
   if abs(t-atedge(s)[0])<.002:
    expected=native.at(q,y,.014,.3); assert expected; seam_heights.append(abs(y-expected.y))
  r=np.asarray(vv); r=orient_face(r,UP,godot=True); no=UP; pavement.append(np.c_[r,np.broadcast_to(no,(3,3)),np.broadcast_to(color,(3,4))])
 # Grade of the retained footway is unchanged. Clad the inner face of its
 # new curb line without building a barrier across either taper mouth.
 mid=(u+v)*.5
 if atedge(mid)[0]-outer(mid)<.04:continue
 q=[xyz(s,outer(s)) for s in (u,v)]; bot=[calc(s,outer(s)) for s in (u,v)]; top=[]
 for xy,y in zip(q,bot):
  h=walk.at(xy,y+.16,.08,.55);top.append(h.y if h else y)
 if min(y-z for y,z in zip(top,bot))<-.025 or max(y-z for y,z in zip(top,bot))>.29:raise ValueError('curb height out of range')
 rv=np.array([[q[0][0],bot[0],q[0][1]],[q[1][0],bot[1],q[1][1]],[q[1][0],top[1],q[1][1]],[q[0][0],top[0],q[0][1]]]); norm=np.array([n[0],0,n[1]])
 for sel in ([0,1,2],[0,2,3]):
  if np.linalg.norm(np.cross(rv[sel[1]]-rv[sel[0]],rv[sel[2]]-rv[sel[0]]))<1e-7:continue
  r=orient_face(rv[sel],norm,godot=True); no=norm;curbs.append(np.c_[r,np.broadcast_to(no,(3,3)),np.broadcast_to([.62,.60,.56,1.],(3,4))]);
assert min(clearance)>.01, min(clearance)
assert max(seam_heights)<.004,(len(seam_heights),max(seam_heights))
pavement=np.asarray(pavement); curbs=np.asarray(curbs)
# The inherited near-vertical curb lip extends into the road footprint. It
# must not remain across the new entry after the adjoining walktop is clipped.
lip_local=union_all(lines).buffer(.34,cap_style='round').intersection(A)
walk_cut=mask.union(to_frame(lip_local,org,axis,n,True))
cuts=clip_triangles(orig[2],lambda tri:(walk_cut.buffer(.002) if np.ptp(tri[:,1])>.045 and Polygon(tri[:,[0,2]]).area<.018 and all(Point(*q).distance(mask)<.33 for q in tri[:,[0,2]]) else walk_cut),walk_cut.buffer(.003)); combined=(orig[0],np.concatenate([orig[1],pavement]),np.concatenate([cuts,curbs]),orig[3]);

# White only, on the OSM pocket and the new road. Existing traffic lanes are
# unmodified. Model a turn from the existing travel lane, never park on it.
ready=RoadDeck((combined[1],),area); paint=Painter(ready); norm=0.0; bounds=local(p); available=A.union(new); past=local(existing); berm=new.intersection(bounds).buffer(-.12); turns=bay_exit_template(6.05,2.5,5.,4.6,1.85,2.7/np.tan(np.radians(33.))); bays=[]; station=[]; bay_checks=Counter()
protected_data=json.loads((O/'crossings.json').read_text()); junctions=union_all([Point(x,z).buffer(5.5) for x,z,_ in protected_data['graph']]+[LineString(v[0]).buffer(2.1) for v in protected_data['paths'].values()])
for s in np.arange(9.,59.,2.5):
 v=.49; q=np.array([[s,v+5],[s+2.5,v+5],[s+2.5,v],[s,v]]); footprint=Polygon(q); sw=[translate(scale(turns,xfact=sgn,yfact=-1,origin=(0,0)),xoff=s+1.25,yoff=v+5) for sgn in (1,-1)];
 bay_checks[(berm.covers(footprint),any(available.buffer(.005).covers(u) and not junctions.intersects(u) for u in sw),round(min(u.intersection(past).area for u in sw),2))]+=1
 if berm.covers(footprint) and any(available.buffer(.005).covers(u) and not junctions.intersects(u) for u in sw):
  bays.append(org+q[:,0,None]*axis+q[:,1,None]*n); station.append(float(s))
print("bay tests",bay_checks,flush=True); assert len(bays)>8
nom=calc(34,4); draw_bay_marks(paint,bays,lambda v:np.array([v[0],nom,v[1]]),WHITE); assert paint.skipped==0
pre=O/'road-shell.bin'; encode_chunks(pre,combined,b'GTAR',3,c); parts=mesh_parts(pre.read_bytes()); prior=mesh_parts(raw); pre.write_bytes(raw[:12]+prior[0]+parts[1]+parts[2]+prior[3]); final=O/'roads_mesh.bin'; final.write_bytes(group_bytes(pre,np.asarray(paint.marks),c));
assert mesh_parts(final.read_bytes())[0]==prior[0]; assert len(mesh_parts(final.read_bytes())[3])>len(prior[3]);

def probe(s,t):
 q=xyz(s,t); h=ready.at(q,ground.point(q),.035,.5); assert h; return [q[0],h.y,q[1]]
# Straight-through stays on the original street. A second swept path moves
# from its outer lane smoothly across the seam and returns to the same lane.
f1=[probe(s,8.8) for s in np.arange(-3.,73.,.60)]; f2=[]
for s in np.arange(7.,63.,.45):
 if s<20.:v=8.8
 elif s<31.:a=(s-20.)/11.;v=8.8-(8.8-4.)*(a*a*(3-2*a))
 elif s<42.:v=4.
 elif s<53.:a=(s-42.)/11.;v=4.+(8.8-4.)*(a*a*(3-2*a))
 else:v=8.8
 f2.append(probe(s,v))
spots=[]
for s in (12.,24.,37.,54.,58.):
 for t in (1.0,3.4,5.6,7.8):spots.append({'id':'micaela-asfalto','p':probe(s,t)})
walk_checks=[]
for s in (13.,29.,44.,56.):
 q=xyz(s,-.55); qh=walk.at(q,calc(s,.3)+.15,.035,.45);assert qh;walk_checks.append([q[0],qh.y,q[1]])
fixture=dict(bridge_surface=f1[20],clearance_points=[],aux_probes=spots,walk_probes=walk_checks,routes=[{'id':'Micaela-calzada-original','points':f1},{'id':'Micaela-cruce-de-union','points':f2}]);(O/'drive.json').write_text(json.dumps(fixture));
center=xyz(34.9,3); cams=[[center[0],nom,center[1],'micaela-cenital',center[0],nom+110,center[1],-84]]
for us,vt,so,to,tag in ((12,1,20,11,'micaela-union-oeste'),(58,2,45,12,'micaela-union-este'),(35,2,39,14,'micaela-rasante')):
 q=xyz(us,vt); eye=xyz(so,to); cams.append([q[0],calc(us,vt),q[1],tag,eye[0],calc(so,to)+2.65,eye[1],59]);
(O/'cameras.txt').write_text('\n'.join(' '.join(map(str,r)) for r in cams)+'\n'); print(json.dumps(dict(pocket_area_m2=round(new.area,2),bays=len(bays),remaining_walk_width_min_m=round(min(widths),3),terrain_clearance_min_m=round(min(clearance),4),seam_checks=len(seam_heights),max_seam_error_m=max(seam_heights),gtap_overlap_m2=overlapping_other,stations_m=station,mesh_sha256=hashlib.sha256(final.read_bytes()).hexdigest(),chunk=chunk),indent=2));
