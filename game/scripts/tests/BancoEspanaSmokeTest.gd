extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/Banco de EspañaSmokeTest.gd
const CHUNK := Vector2i(28, 11)
const FOCUS := Vector3(-437, 5.5, 134)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 5.8, z), Vector3(x, 3.4, z), mask)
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
	wm._near_radius = 340.0
	wm._mid_radius = 340.0
	wm._unload_radius = 380.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	var items := _items()
	if items.size() != 1:
		print("mounted items: ", items)
	_check(items.size() == 1 and items.any(func(i): return i.get("id", "") == "banco_espana_edificio"), "bank mounts once")
	var routes := [
		[Vector2(-413.0,124.0), Vector2(-410.0,141.0), "walk toward Pereda along the east side"],
		[Vector2(-455.0,118.0), Vector2(-452.5,145.0), "west sidewalk beside the bank"],
	]
	for route in routes:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")
	var state := root.world_3d.direct_space_state
	var q := PhysicsRayQueryParameters3D.create(Vector3(-422,7.2,132.07),Vector3(-427,7.2,132.07),4)
	_check(not state.intersect_ray(q).is_empty(), "main portal is solid")
	q = PhysicsRayQueryParameters3D.create(Vector3(-442,9,113),Vector3(-442,9,120),4)
	_check(not state.intersect_ray(q).is_empty(), "north facade is solid")
	var overlay: Node = wm._loaded_chunks[CHUNK].get_node("ZoneOverlay")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible, "F1 hides the Banco de España building")
	wm.toggle_layer("buildings")
	_check(overlay._building_root.visible, "F1 restores the building layer")
	await _load(Vector3(2500,8,2400))
	_check(not wm._loaded_chunks.has(CHUNK), "Banco de España chunk unloads")
	await _load(FOCUS)
	_check(_items().size() == 1, "all pieces reload without duplication")
	print("BANCO_ESPANA_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/banco_espana")
