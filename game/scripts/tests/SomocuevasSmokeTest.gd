extends SceneTree
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	failures += int(not ok)

func height_at(world: WorldManager, u: float, v: float) -> float:
	var x := -11913.+u*640./700.
	var z := -1316.+v*640./700.
	var q := PhysicsRayQueryParameters3D.create(Vector3(x,80,z),Vector3(x,-12,z),1)
	var r := world.get_world_3d().direct_space_state.intersect_ray(q)
	return -999. if r.is_empty() else float((r.position as Vector3).y)

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 660.
	world._mid_radius = 720.
	world._unload_radius = 800.
	var site := Vector3(-11593.,15.,-996.)
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var west := height_at(world,319,447)
	var east := height_at(world,498,429)
	var saddle := height_at(world,371,388)
	check(west>1.0 and west<5.0,"western dry sand pocket")
	check(east>.85 and east<4.8,"eastern dry sand pocket")
	check(saddle>5.0,"land neck stays above the two beaches")
	check(height_at(world,273,331)>12. and height_at(world,387,285)>16.,"bedrock heights remain on both headlands")
	check(height_at(world,191,269)>1.5 and height_at(world,215,297)<-1.5,"western rock and channel stay separate")
	check(height_at(world,249,467)<-.8 and height_at(world,458,381)<-.8,"both bays remain open to water")
	check(world._terrain_mat.get_shader_parameter("somo_w_enabled")==true,"west material active")
	if OS.get_cmdline_user_args().has("oriental"):
		check(height_at(world,516,260)>12. and height_at(world,465,270)<-1.5,"eastern islet and channel")
		check(world._terrain_mat.get_shader_parameter("somo_e_enabled")==true,"east material active")
	check(is_zero_approx(world._overview._sea_mi.position.y),"sea datum unchanged")
	world.update_streaming(Vector3(-2000.,10.,800.),true)
	await physics_frame
	check(height_at(world,319,447)<-900.,"site streams out")
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	check(absf(height_at(world,319,447)-west)<.025 and absf(height_at(world,498,429)-east)<.025,"beaches stream back with the same collision")
	quit(0 if failures==0 else 1)
