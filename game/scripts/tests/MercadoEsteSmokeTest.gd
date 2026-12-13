extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MercadoEsteSmokeTest.gd
const CHUNK := Vector2i(28, 11)
const FOCUS := Vector3(-264.30, 6, -32.63)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 9.0, z), Vector3(x, 2, z), mask)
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
	_check(placed.filter(func(item: Dictionary) -> bool: return item.get("id", "") == "mercado_este").size() == 1, "one authored Mercado del Este")
	await _load(Vector3(-100, 6, -25))
	var pombo_a: WorldChunk = wm._loaded_chunks.get(Vector2i(29, 11))
	var pombo_b: WorldChunk = wm._loaded_chunks.get(Vector2i(29, 12))
	if pombo_a != null and pombo_b != null:
		var pombo := pombo_a.get_placed_zone_items() + pombo_b.get_placed_zone_items()
		_check(pombo.filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/pombo").size() == 77, "Pombo retains all 77 verified items")
		_check(pombo.filter(func(item: Dictionary) -> bool: return item.get("id", "") == "casa_pombo").size() == 1, "Casa Pombo retained")
	else:
		_check(false, "Pombo chunks loaded")
	await _load(FOCUS)
	for x: float in [-23.06, 0.0, 23.29]:
		await _walk(_xz(x, -23.0), _xz(x, 23.2), "passes through both market doors on x=%.2f" % x)
	await _walk(_xz(34.63, 10.51), _xz(29.53, 10.51), "reaches glass doors inside MUPAC vestibule")
	var a := _xz(34.3, 10.51)
	var b := _xz(25.5, 10.51)
	var hit := root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(a.x, 6.4, a.y), Vector3(b.x, 6.4, b.y), 4))
	_check(not hit.is_empty() and Vector2(hit.position.x, hit.position.z).distance_to(_xz(28.62, 10.51)) < .28, "museum glass line stays closed; no fictitious gallery")
	await _load(Vector3(-830, 8, -480))
	_check(not wm._loaded_chunks.has(CHUNK), "target unloads")
	await _load(FOCUS)
	ch = wm._loaded_chunks.get(CHUNK)
	_check(ch != null and ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("id", "") == "mercado_este").size() == 1, "target reloads once")
	print("MERCADO_ESTE_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _xz(x: float, z: float) -> Vector2:
	return Vector2(-264.30, -32.63) + Vector2(0.99194*x+0.12670*z, -0.12670*x+0.99194*z)
