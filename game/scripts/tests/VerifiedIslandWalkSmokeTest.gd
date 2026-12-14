extends SceneTree
func _initialize() -> void: call_deferred("run")
func run() -> void:
	var w := WorldManager.new()
	root.add_child(w)
	w.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	w._near_radius=390.
	w._mid_radius=390.
	w._occlusion_enabled=false
	w.update_streaming(Vector3(-6195.,45.,1368.5),true)
	await physics_frame
	await physics_frame
	var bad:=0
	for row: Array in [[-6195.,1368.5,"ColSidewalks"],[-6195.,1369.5,"ColSidewalks"],[-6196.,1368.5,"ColSidewalks"],[-6201.,1368.5,"ColTerrain"],[-6186.,1375.,"ColRoads"],[-6195.,1358.,"ColTerrain"],[-6195.,1371.,"ColSidewalks"],[-6193.5,1371.,"ColSidewalks"],[-6191.5,1371.,"ColSidewalks"]]:
		var a:=Vector3(row[0],60.,row[1])
		var hit:=root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(a,a-Vector3(0,30,0),3))
		var kind:= "none" if hit.is_empty() else str(hit.collider.name)
		var ok:=kind.begins_with(row[2]); print("PASS " if ok else "FAIL ", row, " ",kind, " ", hit.get("position"))
		if not ok: bad+=1
	quit(bad)
