extends SceneTree
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var w:=WorldManager.new(); root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=390.; w._mid_radius=390.; w._occlusion_enabled=false
	w.update_streaming(Vector3(723.,21.,-443.04),true)
	for i in range(6): await physics_frame
	var space:=root.world_3d.direct_space_state; var failures:=0
	for point: Vector2 in [Vector2(720.5,-442.633),Vector2(723.,-443.043),Vector2(724.5,-443.289),Vector2(726.,-443.535),Vector2(727.5,-443.781)]:
		var ray:=PhysicsRayQueryParameters3D.create(Vector3(point.x,50.,point.y),Vector3(point.x,-5.,point.y),2)
		var first:=space.intersect_ray(ray)
		var sidewalk:=not first.is_empty() and str(first.collider.name).begins_with("ColSidewalks")
		if not sidewalk:
			print("FAIL missing sidewalk at ",point," ",first); failures+=1; continue
		ray.exclude=[first.rid]
		var second:=space.intersect_ray(ray)
		var unique:=second.is_empty() or not str(second.collider.name).begins_with("ColPedestrian") or absf(first.position.y-second.position.y)>.0004
		print("PASS " if unique else "FAIL ","one sidewalk plane at ",point," ",first," ",second)
		if not unique: failures+=1
	print("TETUAN SECOND failures=",failures)
	quit(failures)
