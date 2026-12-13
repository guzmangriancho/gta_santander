extends SceneTree
## Actual in-game collisions on the former sea and after streaming back.
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	failures += int(not ok)

func _probe(world: WorldManager, x: float, z: float) -> float:
	var state := world.get_world_3d().direct_space_state
	var query := PhysicsRayQueryParameters3D.create(Vector3(x,60,z),Vector3(x,-20,z),1)
	var hit := state.intersect_ray(query)
	return -999. if hit.is_empty() else float((hit.position as Vector3).y)

func _run() -> void:
	var world := WorldManager.new()
	root.add_child(world)
	world.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	world._near_radius = 750.
	world._mid_radius = 900.
	var site := Vector3(5320,12,421)
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var heights := []
	for pair: Vector2 in [Vector2(4832,557),Vector2(4967,530),Vector2(5073,492),Vector2(5216,460),
			Vector2(5343,411),Vector2(5446,370),Vector2(5571,304),Vector2(5678,232),Vector2(5782,149)]:
		var height := _probe(world,pair.x,pair.y)
		heights.append(height)
		_check(height >= .25 and height <= 3.1, "dry native terrain at %s: %.3f m" % [pair,height])
	var last := Vector2(5250,490)
	var step := 0.
	for i in range(1,46):
		var p := last+Vector2(1.2,0.42)*float(i)
		var h := _probe(world,p.x,p.y)
		var prior := _probe(world,p.x-1.2,p.y-.42)
		_check(h>.12 and prior>.12,"dry transect sample %d" % i)
		step = maxf(step,absf(h-prior))
	_check(step < .50, "walkable joins across transect, maximum rise %.3f m per 1.27 m" % step)
	_check(_probe(world,5250,344)<-.2, "water remains outside restored apron")
	_check(_probe(world,5250,540)>7.5, "inland dune retains elevation")
	_check(is_equal_approx(world._overview._sea_mi.position.y,0.), "sea level unchanged")
	world.update_streaming(Vector3(-12000,12,-850),true)
	await physics_frame
	_check(_probe(world,5343,411)<-900.,"Somo collision streams out")
	world.update_streaming(site,true)
	await physics_frame
	await physics_frame
	_check(is_equal_approx(_probe(world,5343,411),float(heights[4])),"same dry terrain after streaming back")
	print("SOMO_DETALLE failures=", failures)
	quit(0 if failures == 0 else 1)
