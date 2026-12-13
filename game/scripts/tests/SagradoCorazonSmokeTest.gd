extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/SagradoCorazonSmokeTest.gd
const CHUNK := Vector2i(28, 12)
const FOCUS := Vector3(-339, 14, -140)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 19.0, z), Vector3(x, 8, z), mask)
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
	await _load(FOCUS)
	_check(_count("centro/sagrado_corazon") == 1, "church loads once")
	_check(_count("centro/arrabal_medio") == 1, "only the Arrabal ground group remains nearby")
	await _walk(_xz(-.48,13.85), _xz(-.48,3.92), "west approach to the church doors")
	await _walk(_xz(12,13.9), _xz(12,4.8), "upper terrace via the southern flight")
	await _walk(_xz(-4.4,6.85), _xz(16,6.85), "walk across the landing")
	var a := _xz(-.48,4)
	var b := _xz(-.48,1.8)
	var q := PhysicsRayQueryParameters3D.create(Vector3(a.x,15.1,a.y),Vector3(b.x,15.1,b.y),4)
	q.hit_back_faces = true
	var hit := root.world_3d.direct_space_state.intersect_ray(q)
	_check(not hit.is_empty() and Vector2(hit.position.x,hit.position.z).distance_to(_xz(-.48,3.35)) < 0.20, "entrance stays closed; no invented interior")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(CHUNK), "target unloads")
	await _load(FOCUS)
	_check(_count("centro/sagrado_corazon") == 1 and _count("centro/arrabal_medio") == 1, "target and Arrabal reload once")
	print("SAGRADO_CORAZON_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _count(zone_name: String) -> int:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null:
		return 0
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == zone_name).size()

func _xz(x: float, z: float) -> Vector2:
	return Vector2(-339.5+.300893*x-.953661*z,-140+.953661*x+.300893*z)
