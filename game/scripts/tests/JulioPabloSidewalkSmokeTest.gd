extends SceneTree
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var w:=WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=390.
	w._mid_radius=390.
	w._occlusion_enabled=false
	w.update_streaming(Vector3(-3148.14,10.,4414.89),true)
	for k in range(6): await physics_frame
	var errors:=0
	for p: Array in [[-3151.14,4413.89,"ColRoadsMinor"],[-3150.14,4413.89,"ColRoadsMinor"],[-3148.14,4414.89,"ColSidewalks"],[-3146.14,4414.89,"ColSidewalks"]]:
		var hit:=root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(p[0],15.,p[1]),Vector3(p[0],-2.,p[1]),3))
		var ok:=not hit.is_empty() and str(hit.collider.name).begins_with(p[2])
		print("PASS " if ok else "FAIL ",p, " ",str(hit.collider.name) if not hit.is_empty() else "none")
		if not ok: errors+=1
	print("JULIO failures=",errors)
	quit(errors)
