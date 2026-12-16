extends SceneTree
func _initialize() -> void:
	call_deferred("run")
func run() -> void:
	var wm:=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._near_radius=305.;wm._mid_radius=380.;wm._unload_radius=460.;wm._auto_facade_radius=0.;wm._occlusion_enabled=false
	var routes: Array=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("DRIVE_ROUTE")))
	var out:=[]
	for route: Dictionary in routes:
		wm.update_streaming(Vector3(route.points[0][0],route.points[0][1],route.points[0][2]),true)
		for tick in range(8): await physics_frame
		var pts:=[]
		for a: Array in route.points:
			var p:=Vector3(a[0],a[1],a[2])
			var h:=root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*8.,p-Vector3.UP*20.,1|2))
			pts.append([a[0],(h.position.y if not h.is_empty() and String(h.collider.name).begins_with("ColRoads") else a[1]),a[2]])
		out.append({"id":route.id,"endpoint":route.endpoint,"points":pts})
	var f:=FileAccess.open(OS.get_environment("HEIGHTS_OUT"),FileAccess.WRITE)
	f.store_string(JSON.stringify(out))
	quit()
