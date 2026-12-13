extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ArrabalSmokeTest.gd
const CHUNK := Vector2i(28, 12)
const FOCUS := Vector3(-272, 8, -128)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 12.0, z), Vector3(x, 2, z), mask)
	return root.world_3d.direct_space_state.intersect_ray(query)

func _load(at: Vector3) -> void:
	wm.update_streaming(at, true)
	for i in range(10):
		await physics_frame

func _walk(start: Vector2, finish: Vector2, description: String) -> void:
	var g := _ray(start.x, start.y, 15)
	if g.is_empty():
		_check(false, description + ": starting floor not found")
		return
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	var heading := (finish - start).normalized()
	player.teleport_to(g.position, atan2(-heading.x, -heading.y))
	for i in range(10):
		await physics_frame
	player._walk_toggled = true
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var ticks := int(ceilf(start.distance_to(finish) / PedestrianController.WALK_SPEED_MS * 124.0)) + 300
	var travelled := 0.0
	for i in range(ticks):
		await physics_frame
		var p := Vector2(player.position.x, player.position.z)
		travelled = (p - start).dot(heading)
		if travelled >= start.distance_to(finish) - 0.17:
			break
	var landed := player.is_on_floor()
	if travelled < start.distance_to(finish) - 0.17 or not landed:
		print("walk end ", player.position, " floor ", landed, " velocity ", player.velocity)
		for i in range(player.get_slide_collision_count()):
			var collision := player.get_slide_collision(i)
			print(" obstacle ", collision.get_collider(), " at ", collision.get_position(), " normal ", collision.get_normal())
	var key_up := InputEventKey.new()
	key_up.physical_keycode = KEY_W
	key_up.pressed = false
	Input.parse_input_event(key_up)
	Input.flush_buffered_events()
	player.queue_free()
	await physics_frame
	_check(travelled >= start.distance_to(finish) - 0.30 and landed, "%s (%.1f / %.1f m)" % [description, travelled, start.distance_to(finish)])

func _test() -> void:
	wm = WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 300.0
	wm._mid_radius = 300.0
	wm._unload_radius = 380.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	_check(_present(), "existing ground loads once, without frontage")
	await _walk(Vector2(-339,-91.3), Vector2(-319,-100.8), "Arrabal west entrance")
	await _walk(Vector2(-321,-99.8), Vector2(-267.5,-126.5), "Arrabal pedestrian lane")
	await _walk(Vector2(-260.0,-134.5), Vector2(-231.4,-183.1), "upper Arrabal carriageway")
	await _walk(Vector2(-336.5,-69.5), Vector2(-274.2,-92.4), "Calle del Medio west stretch")
	await _walk(Vector2(-272.5,-93.1), Vector2(-257.8,-99.1), "Calle del Medio bend")
	await _walk(Vector2(-257.8,-99.1), Vector2(-204.5,-116.2), "Calle del Medio middle road and east stretch")
	await _load(Vector3(2500,8,2400))
	_check(not wm._loaded_chunks.has(CHUNK), "target unloads")
	await _load(FOCUS)
	_check(_present(), "ground reloads without frontage")
	print("ARRABAL_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _present() -> bool:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	return ch != null and ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/arrabal_medio").map(func(item: Dictionary) -> String: return str(item.get("id", ""))) == ["arrabal_pavimento"]
