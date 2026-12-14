extends SceneTree

var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	failures += int(not ok)

func height_at(world: WorldManager, p: Vector2) -> float:
	var q := PhysicsRayQueryParameters3D.create(Vector3(p.x,70,p.y),Vector3(p.x,-10,p.y),1)
	var hit := world.get_world_3d().direct_space_state.intersect_ray(q)
	return -999. if hit.is_empty() else float(hit.position.y)

func _run() -> void:
	var args := OS.get_cmdline_user_args()
	if args.size() != 1 or not args[0] in ["valdearenas", "canallave"]:
		quit(2)
		return
	var site := args[0]
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 950.
	world._mid_radius = 1150.
	world._unload_radius = 1300.
	var probes := {
		"valdearenas": [[Vector2(-13946,1682),3.5,4.7], [Vector2(-13838,1656),10.,12.],
			[Vector2(-14104,1807),3.2,4.9]],
		"canallave": [[Vector2(-13209,1026),.2,1.2], [Vector2(-13119,1029),.9,2.2],
			[Vector2(-13030,978),.8,2.1], [Vector2(-12857,861),2.6,3.8],
			[Vector2(-13290,1007),-1.1,-.15]],
	}
	var position: Vector2 = probes[site][0][0]
	var anchor := Vector3(position.x,5.,position.y)
	world.update_streaming(anchor,true)
	await physics_frame
	await physics_frame
	for row: Array in probes[site]:
		var h := height_at(world,row[0])
		check(h >= row[1] and h <= row[2], "terrain %s: %.3f" % [row[0],h])
	if site == "valdearenas":
		world.update_streaming(Vector3(-14198,10,2220),true)
		await physics_frame
		await physics_frame
		var spur := height_at(world,Vector2(-14198,2306))
		check(spur < -.5 and spur > -6.5,"rectangular false spur remains under water: %.3f" % spur)
		world.update_streaming(anchor,true)
		await physics_frame
		await physics_frame
	var start := position
	var step := Vector2(1.6,-1.25) if site == "valdearenas" else Vector2(1.4,-.9)
	var rise := 0.
	var min_height := 99.
	var prior := height_at(world,start)
	for i in range(1,31):
		var h := height_at(world,start+step*float(i))
		rise = maxf(rise,absf(h-prior))
		min_height = minf(min_height,h)
		prior = h
	check(min_height > .15 and rise < .65,"continuous dry grade: min %.2f, max step %.2f" % [min_height,rise])
	var mask_path := "res://pilot_coastal_materials/atlas-%s.png" % site
	var texture := load(mask_path) as Texture2D
	check(texture != null and texture.get_image().get_size().x >= 600,"lossless site mask present")
	check(is_equal_approx(world._overview._sea_mi.position.y,0.),"sea at original datum")
	var original := height_at(world,position)
	world.reload_asset_zones()
	await physics_frame
	check(is_equal_approx(original,height_at(world,position)),"same collision after F5 zone reload")
	world.update_streaming(Vector3(-1900,8,-1300),true)
	await physics_frame
	await physics_frame
	check(height_at(world,position) < -900.,"site collision streams out")
	world.update_streaming(anchor,true)
	await physics_frame
	await physics_frame
	check(is_equal_approx(original,height_at(world,position)),"site collision returns unchanged")
	print("LIENCRES ",site," failures=",failures)
	quit(1 if failures else 0)
