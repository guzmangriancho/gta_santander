extends SceneTree
func _initialize() -> void:
 call_deferred("run")
func run() -> void:
 var w:=WorldManager.new()
 root.add_child(w);w.initialize(OS.get_environment("TEST_WORLD"));w._near_radius=305.;w._mid_radius=395.;w._unload_radius=460.;w._auto_facade_radius=0.;w._occlusion_enabled=false
 w.update_streaming(Vector3(-9496,57,3026),true)
 for j in range(9):await physics_frame
 var rows:Array=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("GUARD_CASES")))
 var d:=root.world_3d.direct_space_state
 var fail:=0
 for a:Dictionary in rows:
  var p:=Vector3(a.p[0],57.,a.p[1]);var u:=Vector3(a.u[0],0.,a.u[1]);var foot:=p+u*.38
  var h:=d.intersect_ray(PhysicsRayQueryParameters3D.create(foot+Vector3.UP*8.,foot-Vector3.UP*8.,1));
  if h.is_empty() or not String(h.collider.name).begins_with("ColRoads"):
   print("GUARD foot miss ",p);fail+=1;continue
  p.y=h.position.y+.45
  var hit:=d.intersect_ray(PhysicsRayQueryParameters3D.create(p+u*.28,p-u*.38,1));
  if hit.is_empty() or not String(hit.collider.name).begins_with("ColRoads"):
   print("GUARD rail miss ",p," ",hit);fail+=1
 print("EL RAMO GUARD ",rows.size()-fail,"/",rows.size());quit(1 if fail else 0)
