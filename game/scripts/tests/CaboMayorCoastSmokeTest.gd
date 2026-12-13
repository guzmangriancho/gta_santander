extends SceneTree
## Verify the additional coastal relief through the game's real physics.
const ZONE := "sardinero/lastras_cabo_mayor_oeste"
const COUNT := 23
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _bodies(wm: WorldManager) -> Dictionary:
	var result := {}
	for ch: WorldChunk in wm._loaded_chunks.values():
		var overlay := ch.get_node_or_null("ZoneOverlay/ZoneStaticColliders")
		if overlay == null:
			continue
		for body: StaticBody3D in overlay.get_children():
			var info: Dictionary = body.get_meta("placed_item", {})
			if info.get("zone") == ZONE:
				var id := str(info.get("id"))
				_check(not result.has(id), "unique " + id)
				result[id] = body
	return result

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var site := Vector3(550,15,-3310)
	wm._near_radius = 750.0
	wm._mid_radius = 950.0
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	var bodies := _bodies(wm)
	_check(bodies.size() == COUNT, "bench count")
	var space := wm.get_world_3d().direct_space_state
	var highest := 0.0
	var substantial := 0
	for id: String in bodies:
		var body: StaticBody3D = bodies[id]
		var surface: CollisionShape3D = body.get_child(0)
		var shape: ConcavePolygonShape3D = surface.shape
		var faces := shape.get_faces()
		var rise := 0.0
		var seen := false
		for i in range(0,faces.size(),3):
			var p := surface.to_global((faces[i]+faces[i+1]+faces[i+2])/3.0)
			if p.y < 0.12:
				continue
			var upper := p + Vector3.UP*4.0
			var lower := p - Vector3.UP*6.0
			var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(upper,lower,1|2|4))
			if hit.get("collider") != body:
				continue
			seen = true
			var ground := space.intersect_ray(PhysicsRayQueryParameters3D.create(upper,lower,1))
			if not ground.is_empty():
				rise = maxf(rise, p.y - (ground["position"] as Vector3).y)
		highest = maxf(highest,rise)
		if rise >= .35:
			substantial += 1
		_check(seen,"visible collider " + id)
	_check(substantial >= 12 and highest >= .7, "surface relief over base: %d sections, max %.2f m" % [substantial,highest])
	wm.reload_asset_zones()
	await physics_frame
	_check(_bodies(wm).size() == COUNT,"refresh count")
	wm.update_streaming(Vector3(-11582,100,1139),true)
	await process_frame
	_check(_bodies(wm).is_empty(),"unloaded")
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).size() == COUNT,"reloaded")
	print("CABO_MAYOR_COAST failures=",failures)
	quit(0 if failures == 0 else 1)
