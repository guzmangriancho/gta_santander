extends SceneTree
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ",label)
	failures += int(not ok)

func dry(world: WorldManager, x: float,z: float) -> float:
	var q := PhysicsRayQueryParameters3D.create(Vector3(x,45,z),Vector3(x,-12,z),1)
	var r := world.get_world_3d().direct_space_state.intersect_ray(q)
	return -999. if r.is_empty() else float((r.position as Vector3).y)

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 640.
	world._mid_radius = 720.
	world._unload_radius = 800.
	var site := Vector3(-12008.,15.,-350.)
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var h := dry(world,-12072.,-253.)
	check(h>.35 and h<2.5,"dry pocket between the outer rock and the mainland")
	check(dry(world,-12120.,-293.)>8.,"tilted outer rock stays tall")
	check(dry(world,-12220.8,-202.8)>2.8,"separate exposed offshore rock has terrain collision")
	check(dry(world,-12192.8,-254.)<-1. and dry(world,-12210.,-228.)<-.65,"open sea remains between rock and shore")
	check(dry(world,-11984.,-306.)>16.,"inland headland elevation retained")
	check(world._terrain_mat.get_shader_parameter("madero_enabled")==true,"authored sand, cobbles and limestone enabled")
	check(is_zero_approx(world._overview._sea_mi.position.y),"sea datum unchanged")
	world.update_streaming(Vector3(-2000.,10.,800.),true)
	await physics_frame
	check(dry(world,-12072.,-253.)<-900.,"cove collision streams out")
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	check(absf(dry(world,-12072.,-253.)-h)<.025,"collision returns unchanged on revisit")
	quit(0 if failures==0 else 1)
