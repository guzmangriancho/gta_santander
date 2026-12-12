extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PomboSmokeTest.gd
const CHUNK := Vector2i(29, 11)
const FOCUS := Vector3(-79, 6, -10)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int = 7) -> Dictionary:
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
	wm._near_radius = 380.0
	wm._mid_radius = 380.0
	wm._unload_radius = 430.0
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
	var adjacent: WorldChunk = wm._loaded_chunks.get(Vector2i(29,12))
	var both := placed + adjacent.get_placed_zone_items() if adjacent != null else placed
	var ours := both.filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/pombo")
	var kiosk := placed.filter(func(item: Dictionary) -> bool: return item.get("id", "") == "pombo_quiosco")
	_check(kiosk.size() == 1, "one authored kiosk in actual streamed chunk")
	var trees := ours.filter(func(item: Dictionary) -> bool: return str(item.get("id", "")).begins_with("pombo_arbol_"))
	_check(trees.size() == 29 and ours.size() - trees.size() == 48, "29 aligned trees and 48 other plaza assets (%d total)" % ours.size())
	var floor_hit := _ray(-79.46, -55.09, 4)
	_check(not floor_hit.is_empty() and absf(floor_hit.position.y - 6.34) < .05, "kiosk floor at plinth height")
	var step_hit := _ray(-76.124, -59.437, 4)
	_check(not step_hit.is_empty() and step_hit.position.y > 5.3 and step_hit.position.y < 6.34, "kiosk access steps present")
	await _walk(Vector2(-74.355, -61.734), Vector2(-78.625, -56.188), "player climbs the kiosk steps")
	await _walk(Vector2(-80, -38.7), Vector2(-79.4, -50), "player crosses the upper promenade to the kiosk")
	await _walk(Vector2(-135, -50.5), Vector2(-92, -54), "player traverses the west arm towards Mercado del Este")
	await _walk(Vector2(-57.2, -110), Vector2(-55.0, -68), "player walks the north connection towards Cañadío")
	await _load(Vector3(-650.0, 8.0, -340.0))
	_check(not wm._loaded_chunks.has(CHUNK), "target unloads")
	await _load(FOCUS)
	ch = wm._loaded_chunks.get(CHUNK)
	_check(ch != null and ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("id", "") == "pombo_quiosco").size() == 1, "target reloads once")
	print("POMBO_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)
