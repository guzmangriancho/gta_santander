extends SceneTree
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var w:=WorldManager.new(); root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=390.; w._mid_radius=390.; w._occlusion_enabled=false
	w.update_streaming(Vector3(723.,21.,-443.04),true)
	for i in range(6): await physics_frame
	var space:=root.world_3d.direct_space_state; var failures:=0
	for row: Array in [[720.08,-444.207,"ColRoadsMinor"],[720.49,-443.973,"ColRoadsMinor"],[721.25,-444.265,"ColRoadsMinor"],[719.50,-444.032,"ColRoadsMinor"],[721.10,-443.38,"ColSidewalks"],[724.50,-443.29,"ColSidewalks"],[726.00,-443.54,"ColSidewalks"]]:
		var query:=PhysicsRayQueryParameters3D.create(Vector3(row[0],50.,row[1]),Vector3(row[0],-5.,row[1]),3)
		var hit:=space.intersect_ray(query)
		var correct:=not hit.is_empty() and str(hit.collider.name).begins_with(row[2])
		print("PASS " if correct else "FAIL ",row," ",hit)
		if not correct: failures+=1
	print("TETUAN ROAD EDGE failures=",failures)
	quit(failures)
