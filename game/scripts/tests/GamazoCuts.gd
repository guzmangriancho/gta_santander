extends RefCounted
# Production-only cuts. Existing world collision / project files are not edited.
var patched: Array[Dictionary]=[]
var counts: Dictionary={}
const LAND_MESHES=["Terrain","Pedestrian","Sidewalks","RoadsMajor","RoadsMinor","RoadMarkings"]
# Each mask lists local x/z of a convex CCW polygon and its lower cut height.
func init(root:Node3D, ref:Node3D, common:Array, period:Array) -> void:
 var scan: Array[Node]=[root]
 while not scan.is_empty():
  var n:Node=scan.pop_back()
  scan.append_array(n.get_children())
  if n is MultiMeshInstance3D and "duna_zaera" in str(n.name).to_lower():
   var mm:=n as MultiMeshInstance3D
   if mm.multimesh.instance_count==1 and mm.multimesh.mesh is ArrayMesh:
    var shape:Transform3D=mm.multimesh.get_instance_transform(0)
    var ctx:=ref.global_transform.affine_inverse()*mm.global_transform*shape
    var src:ArrayMesh=mm.multimesh.mesh
    var live:=_trim(src,ctx,common)
    var dry:=_trim(live,ctx,period)
    if dry!=src or live!=src:
     var nat:=mm.multimesh.duplicate() as MultiMesh; nat.mesh=live
     var repl:=mm.multimesh.duplicate() as MultiMesh; repl.mesh=dry
     patched.append({"batch":mm,"present":nat,"past":repl})
     print("GAMAZO_CUT duna native ",mm.name)
   continue
  if not n is MeshInstance3D or not n.mesh is ArrayMesh: continue
  var mesh_inst:=n as MeshInstance3D
  var key:=str(n.name)
  var path:=str(n.get_path()).to_lower()
  if key not in LAND_MESHES and not "duna_zaera" in path: continue
  var trans:=ref.global_transform.affine_inverse()*mesh_inst.global_transform
  var bounds:=trans*mesh_inst.get_aabb()
  if bounds.end.x<55 or bounds.position.x>173 or bounds.end.z< -40 or bounds.position.z>70: continue
  var normal:=_trim(mesh_inst.mesh,trans,common)
  var past:=_trim(normal,trans,period)
  if past!=mesh_inst.mesh or normal!=mesh_inst.mesh:
   patched.append({"node":mesh_inst,"present":normal,"past":past})
   print("GAMAZO_CUT ",path," ",bounds)
 use_period(false)
 print("GAMAZO_CUT_SUM ",counts," mesh nodes ",patched.size())
func use_period(use:bool)->void:
 for m:Dictionary in patched:
  if m.has("batch"):
   var batch:MultiMeshInstance3D=m["batch"]
   var model:MultiMesh=m["past" if use else "present"]
   if batch.multimesh!=model:batch.multimesh=model
   continue
  var node: MeshInstance3D=m["node"]
  var desired: ArrayMesh=m["past" if use else "present"]
  if node.mesh!=desired: node.mesh=desired
func _relevant(lo:Vector3,hi:Vector3,p:Array)->bool:
 return hi.x>p[0] and lo.x<p[1] and hi.z>p[2] and lo.z<p[3] and hi.y>p[4]
func _plane_seq(poly:Array, ymin:float)->Array[Plane]:
 var planes:Array[Plane]=[]
 for i in range(poly.size()):
  var a:Vector2=poly[i]; var b:Vector2=poly[(i+1)%poly.size()]
  var vec:=b-a
  var n:=Vector3(-vec.y,0,vec.x).normalized()
  planes.append(Plane(n,n.dot(Vector3(a.x,0,a.y))))
 planes.append(Plane(Vector3.UP,ymin))
 return planes
func _clip(vs:Array[Vector3], weights:Array[Vector3], plane:Plane, inside:bool)->Array:
 var p:Array[Vector3]=[]; var w:Array[Vector3]=[]
 for i in range(vs.size()):
  var k:=(i+1)%vs.size()
  var da:=plane.distance_to(vs[i])*(1.0 if inside else -1.0)
  var db:=plane.distance_to(vs[k])*(1.0 if inside else -1.0)
  if da>=0:
   p.append(vs[i]);w.append(weights[i])
  if (da>0 and db<0) or (da<0 and db>0):
   var t:=da/(da-db)
   p.append(vs[i].lerp(vs[k],t));w.append(weights[i].lerp(weights[k],t))
 return [p,w]
func _difference(v:Array[Vector3], weights:Array[Vector3],planes:Array[Plane])->Array:
 # The outside pieces against successive planes partition the convex subtraction.
 var rem:Array=[]
 for plane:Plane in planes:
  var out:=_clip(v,weights,plane,false)
  if out[0].size()>=3:rem.append(out)
  var next:=_clip(v,weights,plane,true)
  if next[0].size()<3:return rem
  v=next[0];weights=next[1]
 return rem
func _trim(src:ArrayMesh,xf:Transform3D,masks:Array)->ArrayMesh:
 if masks.is_empty():return src
 var polys:Array=[]
 for a:Array in masks:
  var pp:Array=a[0]; var r:=Rect2(pp[0],Vector2.ZERO)
  for q:Vector2 in pp:r=r.expand(q)
  polys.append([_plane_seq(pp,a[1]),[r.position.x,r.end.x,r.position.y,r.end.y,a[1]]])
 var result:=ArrayMesh.new(); var changed:=false
 for s in range(src.get_surface_count()):
  var a:Array=src.surface_get_arrays(s)
  var v:PackedVector3Array=a[Mesh.ARRAY_VERTEX]
  if src.surface_get_primitive_type(s)!=Mesh.PRIMITIVE_TRIANGLES or v.is_empty():continue
  var ids:PackedInt32Array=a[Mesh.ARRAY_INDEX] if a[Mesh.ARRAY_INDEX]!=null else PackedInt32Array(range(v.size()))
  var c:PackedColorArray=a[Mesh.ARRAY_COLOR] if a[Mesh.ARRAY_COLOR]!=null else PackedColorArray()
  var n:PackedVector3Array=a[Mesh.ARRAY_NORMAL] if a[Mesh.ARRAY_NORMAL]!=null else PackedVector3Array()
  var uv:PackedVector2Array=a[Mesh.ARRAY_TEX_UV] if a[Mesh.ARRAY_TEX_UV]!=null else PackedVector2Array()
  var uv2:PackedVector2Array=a[Mesh.ARRAY_TEX_UV2] if a[Mesh.ARRAY_TEX_UV2]!=null else PackedVector2Array()
  var tan:PackedFloat32Array=a[Mesh.ARRAY_TANGENT] if a[Mesh.ARRAY_TANGENT]!=null else PackedFloat32Array()
  # Native static ground uses no bones or custom channels. Preserve any such surface untouched.
  var unsupported:=false
  for m in [Mesh.ARRAY_CUSTOM0,Mesh.ARRAY_CUSTOM1,Mesh.ARRAY_CUSTOM2,Mesh.ARRAY_CUSTOM3,Mesh.ARRAY_BONES,Mesh.ARRAY_WEIGHTS]:
   if a[m]!=null:unsupported=true
  if unsupported:
   result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a,[],{},src.surface_get_format(s));result.surface_set_material(result.get_surface_count()-1,src.surface_get_material(s));continue
  var world:=PackedVector3Array();world.resize(v.size())
  for j in range(v.size()):world[j]=xf*v[j]
  var ind:=PackedInt32Array(); var removed:=0
  var has_c:=not c.is_empty();var has_n:=not n.is_empty();var has_uv:=not uv.is_empty();var has_uv2:=not uv2.is_empty();var has_tan:=not tan.is_empty()
  for j in range(0,ids.size(),3):
   var i0:=ids[j];var i1:=ids[j+1];var i2:=ids[j+2]
   var p0:=world[i0];var p1:=world[i1];var p2:=world[i2]
   var lo:=p0.min(p1).min(p2);var hi:=p0.max(p1).max(p2)
   var pieces:Array=[]; var did:=false
   for pair:Array in polys:
    if not _relevant(lo,hi,pair[1]):continue
    var planes:Array[Plane]=pair[0]
    var touch:=true
    for plane in planes:
     if maxf(plane.distance_to(p0),maxf(plane.distance_to(p1),plane.distance_to(p2)))<.00001:
      touch=false;break
    if not touch:continue
    if not did:
     var p:Array[Vector3]=[p0,p1,p2];var w:Array[Vector3]=[Vector3.RIGHT,Vector3.UP,Vector3.BACK]
     pieces=[[p,w]]; did=true
    var keep:Array=[]
    for part:Array in pieces:keep.append_array(_difference(part[0],part[1],planes))
    pieces=keep
   if not did:
    ind.append(i0);ind.append(i1);ind.append(i2);continue
   removed+=1
   for piece:Array in pieces:
    var first:=v.size(); var ww:Array[Vector3]=piece[1];var pp:Array[Vector3]=piece[0]
    for q:Vector3 in ww:
     v.append(v[i0]*q.x+v[i1]*q.y+v[i2]*q.z)
     if has_c:c.append(c[i0]*q.x+c[i1]*q.y+c[i2]*q.z)
     if has_n:n.append((n[i0]*q.x+n[i1]*q.y+n[i2]*q.z).normalized())
     if has_uv:uv.append(uv[i0]*q.x+uv[i1]*q.y+uv[i2]*q.z)
     if has_uv2:uv2.append(uv2[i0]*q.x+uv2[i1]*q.y+uv2[i2]*q.z)
     if has_tan:
      for m in range(4):tan.append(tan[4*i0+m]*q.x+tan[4*i1+m]*q.y+tan[4*i2+m]*q.z)
    for k in range(1,ww.size()-1):
     if (pp[k]-pp[0]).cross(pp[k+1]-pp[0]).length_squared()<.000000001:continue
     ind.append(first);ind.append(first+k);ind.append(first+k+1)
  if removed>0:
   changed=true;counts["cut triangles"]=counts.get("cut triangles",0)+removed
   if ind.is_empty():continue
   a[Mesh.ARRAY_VERTEX]=v;a[Mesh.ARRAY_INDEX]=ind
   if has_c:a[Mesh.ARRAY_COLOR]=c
   if has_n:a[Mesh.ARRAY_NORMAL]=n
   if has_uv:a[Mesh.ARRAY_TEX_UV]=uv
   if has_uv2:a[Mesh.ARRAY_TEX_UV2]=uv2
   if has_tan:a[Mesh.ARRAY_TANGENT]=tan
  result.add_surface_from_arrays(Mesh.PRIMITIVE_TRIANGLES,a);result.surface_set_material(result.get_surface_count()-1,src.surface_get_material(s))
 return result if changed else src
