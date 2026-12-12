extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasaPomboSmokeTest.gd
const CHUNK := Vector2i(29, 11)
const FOCUS := Vector3(-153, 6, -43)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 12, z), Vector3(x, 2, z), mask)
	return root.world_3d.direct_space_state.intersect_ray(query)

func _load(at: Vector3) -> void:
	wm.update_streaming(at, true)
	for i in range(4):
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
	wm._near_radius = 410.0
	wm._mid_radius = 410.0
	wm._unload_radius = 450.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null:
		_check(false, "target chunk loaded")
		quit(1)
		return
	var placed := ch.get_placed_zone_items()
	var house := placed.filter(func(item: Dictionary) -> bool: return item.get("id", "") == "casa_pombo")
	_check(house.size() == 1, "one Casa Pombo landmark in streamed chunk")
	var adjacent: WorldChunk = wm._loaded_chunks.get(Vector2i(29, 12))
	var both := placed + adjacent.get_placed_zone_items() if adjacent != null else placed
	_check(both.filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/pombo").size() == 75, "all 75 plaza items preserved")
	var hit := root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-147, 6.6, -46.7), Vector3(-170, 6.6, -46.7), 4))
	_check(not hit.is_empty() and absf(hit.position.x - -154.85) < 0.4, "solid facade stays on surveyed building line")
	await _walk(Vector2(-152.2, -29.1), Vector2(-156.2, -62.3), "player walks alongside the facade on Calle Infantas")
	await _walk(Vector2(-159.0, -26.8), Vector2(-182, -23.8), "south side pavement remains passable")
	await _load(Vector3(-710, 8, -410))
	_check(not wm._loaded_chunks.has(CHUNK), "target unloads")
	await _load(FOCUS)
	ch = wm._loaded_chunks.get(CHUNK)
	_check(ch != null and ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("id", "") == "casa_pombo").size() == 1, "target reloads once")
	print("CASA_POMBO_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)
