extends SceneTree
## Physics and streaming regression for the coastal rockfall.
const ZONE := "magdalena/derrumbe_piloto"
const COUNT := 235
var failures := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", label)

func _bodies(wm: WorldManager) -> Dictionary:
	var by_id := {}
	for chunk: WorldChunk in wm._loaded_chunks.values():
		var overlay := chunk.get_node_or_null("ZoneOverlay/ZoneStaticColliders")
		if overlay == null:
			continue
		for body in overlay.get_children():
			var item: Dictionary = body.get_meta("placed_item", {})
			if item.get("zone") == ZONE:
				var id := str(item.get("id"))
				_check(not by_id.has(id), "unique " + id)
				by_id[id] = body
	return by_id

func _run() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	var site := Vector3(2655, 12, -955)
	wm.update_streaming(site, true)
	await physics_frame
	await physics_frame
	var bodies := _bodies(wm)
	_check(wm._terrain_mat.get_shader_parameter("magdalena_cliffs") == true, "coast material active in the base game")
	_check(bodies.size() == COUNT, "all fragments and shelves loaded")
	var space := wm.get_world_3d().direct_space_state
	for id: String in bodies:
		var body: StaticBody3D = bodies[id]
		var p := body.global_position
		var found := false
		var radius := 28 if "banco" in id else 7
		var step := 3 if "banco" in id else 1
		for phase in [0.0, 0.5]:
			for x: int in range(-radius, radius + 1, step):
				for z: int in range(-radius, radius + 1, step):
					var q := Vector3(p.x + x + phase, maxf(25.0, p.y + 12.0), p.z + z + phase)
					var hit := space.intersect_ray(PhysicsRayQueryParameters3D.create(q, q - Vector3.UP * 65, 1|2|4))
					if hit.get("collider") == body:
						found = true
						break
				if found:
					break
			if found:
				break
		_check(found, "exposed rock collider " + id)
	wm.reload_asset_zones()
	await physics_frame
	_check(_bodies(wm).size() == COUNT, "refresh has no duplicates")
	wm.update_streaming(Vector3(-11582,100,1139), true)
	await process_frame
	_check(_bodies(wm).is_empty(), "rocks unload away from La Magdalena")
	wm.update_streaming(site,true)
	await physics_frame
	await physics_frame
	_check(_bodies(wm).size() == COUNT, "rocks stream back")
	print("MAGDALENA_ROCKFALL failures=", failures)
	quit(0 if failures == 0 else 1)
