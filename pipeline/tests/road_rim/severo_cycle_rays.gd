extends SceneTree

func _initialize() -> void:
	call_deferred("run")

func xyz(a: Array) -> Vector3:
	return Vector3(a[0],a[1],a[2])

func run() -> void:
	var data: Dictionary=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("CYCLE_RAYS")))
	var wm:=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._near_radius=430.
	wm._mid_radius=500.
	wm._unload_radius=600.
	wm._auto_facade_radius=0.
	wm._occlusion_enabled=false
	wm.update_streaming(xyz(data.focus),true)
	for k in range(10): await physics_frame
	var fails:=0
	var state:=root.world_3d.direct_space_state
	for side: String in data.routes:
		var mx:=0.
		var bad:=0
		var pts: Array=data.routes[side]
		for i in range(pts.size()):
			var p:=xyz(pts[i])
			var hit:=state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*.32,p-Vector3.UP*.30,1|2))
			var error: float=9. if hit.is_empty() else absf(hit.position.y-p.y)
			mx=maxf(mx,error)
			var pavement:= "" if hit.is_empty() else str(hit.collider.name)
			# The final stations merge back into the existing GTAP crossing.
			var native_crossing:=i>=pts.size()-5 and pavement.begins_with("ColPedestrian")
			if error>.12 or (not pavement.begins_with("ColRoads") and not native_crossing):
				bad+=1
				if bad<=18: print("RAY_MISS ",side," ",p," hit=",hit)
		fails+=bad
		print("CYCLE RAYS ",side," passed=",pts.size()-bad,"/",pts.size()," max_error=",mx)
	quit(1 if fails else 0)
