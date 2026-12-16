extends SceneTree
func _initialize() -> void:
 call_deferred("run")
func run() -> void:
 var w := WorldManager.new()
 root.add_child(w)
 w.initialize(OS.get_environment("TEST_WORLD"))
 w._near_radius=295.;w._mid_radius=375.;w._unload_radius=465.;w._auto_facade_radius=0.;w._occlusion_enabled=false
 var rows: Array=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("FENCE_CASES")))
 var miss:=0
 for a: Dictionary in rows:
  var p := Vector3(a.p[0],a.p[1],a.p[2])
  var dir:=Vector3(a.u[0],0.,a.u[1]);var left:=Vector3(-dir.z,0.,dir.x)
  w.update_streaming(p,true)
  for i in range(12): await physics_frame
  for d in [-1.9,-1.425,-.95,-.475,0.,.475,.95,1.425,1.9]:
   var q:=p+left*float(d)
   var foot:=q-dir*.28
   var h:=root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(foot+Vector3.UP*3.,foot-Vector3.UP*4.,1))
   if h.is_empty() or not String(h.collider.name).begins_with("ColRoads"):
    print("MISS foot ",a.id," ",d);miss+=1;continue
   var hit_rail:=false
   for dz in [.22,.27,.32,.37,.52,.57,.62,.67,.72]:
    q.y=h.position.y+float(dz)
    var test:=root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(q-dir*.22,q+dir*.27,1))
    if not test.is_empty() and String(test.collider.name).begins_with("ColRoads") and absf((test.position-q).dot(dir))<.15:
     hit_rail=true
   if not hit_rail:
    print("MISS rail ",a.id," ",d);miss+=1
 print("fence-probe failures=",miss)
 quit(1 if miss else 0)
