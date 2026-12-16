extends SceneTree
func _initialize() -> void:
	call_deferred("run")
func run() -> void:
	var wm:=WorldManager.new()
	root.add_child(wm)
	wm.initialize(OS.get_environment("TEST_WORLD"))
	wm._near_radius=340.
	wm._mid_radius=425.
	wm._unload_radius=540.
	wm._auto_facade_radius=0.
	wm._occlusion_enabled=false
	var cases: Array=JSON.parse_string(FileAccess.get_file_as_string(OS.get_environment("PROBE_CASES")))
	var fail:=0
	for c: Dictionary in cases:
		if c.gone.is_empty() and c.deck.is_empty():
			print("RIM MEDIAN ",c.id," checks 0 mismatches 0")
			continue
		var first: Array = (c.gone + c.deck)[0]
		wm.update_streaming(Vector3(first[0],first[1],first[2]),true)
		for i in range(9): await physics_frame
		var checks:=0
		var hits:=0
		for k: String in ["gone","deck"]:
			for a: Array in c[k]:
				var p:=Vector3(a[0],a[1],a[2])
				var h:=root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3.UP*6.,p-Vector3.UP*15.,3))
				var prefix := "" if h.is_empty() else String(h.collider.name)
				var r:=prefix.begins_with("ColRoads")
				checks+=1
				if (k=="gone" and r) or (k=="deck" and not r):
					hits+=1
					if hits<5:print("Mismatch ",c.id," ",k," ",p," collider ",prefix)
		fail+=hits
		print("RIM MEDIAN ",c.id," checks ",checks," mismatches ",hits)
	quit(1 if fail>0 else 0)
