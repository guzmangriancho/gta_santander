extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MupacSmokeTest.gd
const CHUNK := Vector2i(30, 12)
const FOCUS := Vector3(400, 9, -205)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 45.0, z), Vector3(x, 4.0, z), mask)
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
	wm._near_radius = 280.0
	wm._mid_radius = 280.0
	wm._unload_radius = 350.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	await _load(FOCUS)
	_check(_count() == 1, "MUPAC loads exactly once")
	var access := _ray(378.2, -200.0, 4)
	_check(not access.is_empty() and access.position.y > 8.0 and access.position.y < 9.0, "new paving follows entrance grade")
	var wall := PhysicsRayQueryParameters3D.create(Vector3(377, 9.9, -200), Vector3(386, 9.9, -200), 4)
	var hit := root.world_3d.direct_space_state.intersect_ray(wall)
	_check(not hit.is_empty() and absf(hit.position.x - 381.0) < 0.06, "collision matches closed glazed entrance")
	var major := [Vector2(363, -200), Vector2(364, -186), Vector2(361, -225), Vector2(410, -249), Vector2(415, -163), Vector2(438.5, -225)]
	for p: Vector2 in major:
		_check(_ray(p.x, p.y, 4).is_empty() and not _ray(p.x, p.y, 15).is_empty(), "no MUPAC collision on native carriageway %s" % p)
	await _walk(Vector2(372.15, -200.1), Vector2(379.4, -200.1), "native crossing landing to museum doors")
	await _walk(Vector2(379.4, -200.1), Vector2(372.15, -200.1), "museum doors back to native crossing landing")
	await _walk(Vector2(433.6, -222), Vector2(435, -207), "upper San Vicente side walk downhill")
	await _walk(Vector2(435, -207), Vector2(433.6, -222), "upper San Vicente side walk uphill")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(CHUNK), "chunk unloads")
	await _load(FOCUS)
	_check(_count() == 1, "MUPAC reloads exactly once")
	print("MUPAC_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _count() -> int:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null:
		return 0
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/mupac").size()
