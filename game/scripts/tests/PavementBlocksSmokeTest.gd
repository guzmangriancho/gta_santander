extends SceneTree
var failures := 0
func _initialize() -> void: call_deferred("_run")
func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok: failures += 1
func ray(w: WorldManager, x: float, z: float) -> Dictionary:
	return w.get_world_3d().direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(x,24.,z),Vector3(x,-2.,z),3))
func _run() -> void:
	var w := WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._mid_radius=370.
	w._near_radius=370.
	w._auto_facade_radius=0.
	w.update_streaming(Vector3(238.,8.,15.),true)
	await physics_frame
	await physics_frame
	for row: Array in [[226.,2.,3.],[214.,3.5,4.5],[235.,1.,2.]]:
		var a:=ray(w,row[0],row[1])
		var b:=ray(w,row[0],row[2])
		if a.is_empty() or b.is_empty():
			check(false,"curb rays "+str(row))
			continue
		var rise: float=b.position.y-a.position.y
		check(str(a.collider.name).begins_with("ColRoads") and str(b.collider.name).begins_with("ColSidewalks") and rise>.10 and rise<.20,"street to raised sidewalk %s: %s → %s, rise %.3f m" % [str(row),a.collider.name,b.collider.name,rise])
	for z in [3.2,4.2,5.2,6.2,7.2]:
		var p:=ray(w,226.,z)
		check(not p.is_empty() and str(p.collider.name).begins_with("ColSidewalks"),"continuous Calderón inset at "+str(z))
	w.update_streaming(Vector3(4422.72,5.22,816.67),true)
	await physics_frame
	await physics_frame
	for q: Array in [[4426.,830.,"ColSidewalks"],[4427.,831.,"ColSidewalks"],[4430.,832.,"ColTerrain"],[4411.,824.,"ColPedestrian"]]:
		var h:=ray(w,q[0],q[1])
		check(not h.is_empty() and str(h.collider.name).begins_with(q[2]),"Somo %s expects %s" % [str(Vector2(q[0],q[1])),q[2]])
	check(bool(w._terrain_mat.get_shader_parameter("physical_sidewalks")),"no paint from terrain on physical branch")
	print("PAVEMENT_BLOCKS failures=",failures)
	quit(0 if failures==0 else 1)
