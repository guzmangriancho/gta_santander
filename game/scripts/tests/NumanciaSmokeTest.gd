extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/NumanciaSmokeTest.gd
const CHUNK := Vector2i(26, 11)
const FOCUS := Vector3(-1320, 15, 106)
var outcomes: Array[Vector2] = []
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 27.0, z), Vector3(x, 4.0, z), mask)
	return root.world_3d.direct_space_state.intersect_ray(query)

func _load(at: Vector3) -> void:
	wm.update_streaming(at, true)
	for i in range(10):
		await physics_frame

func _walk(start: Vector2, finish: Vector2, description: String) -> void:
	var g := _ray(start.x, start.y, 15)
	if g.is_empty():
		outcomes.append(Vector2(-1,0))
		printerr(description + ": starting floor not found")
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
	outcomes.append(Vector2(travelled, 1 if landed else 0))
	print("ROUTE ", description, " ", travelled, " / ", start.distance_to(finish), " m, floor=", landed)

func _test() -> void:
	wm = WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 345.0
	wm._mid_radius = 345.0
	wm._unload_radius = 380.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	var ch: WorldChunk = wm._loaded_chunks[CHUNK]
	var overlay: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	var rows := _items()
	_check(rows.size() == 2, "exactly two lamps on the Numancia islands")
	for item: Dictionary in rows:
		var pos: Vector3 = item["pos"]
		var floor_hit := _ray(pos.x, pos.z, 11)
		var lamp_hit := _ray(pos.x, pos.z, 4)
		_check(not floor_hit.is_empty() and absf(pos.y - floor_hit.position.y) < .04, "base meets native ground: %s" % item["id"])
		_check(not lamp_hit.is_empty() and lamp_hit.collider.get_meta("placed_item", {}).get("id", "") == item["id"], "solid pedestal has the correct inspector ID: %s" % item["id"])
	var groups := overlay._landmark_mm_root.get_children().filter(func(node): return str(node.name).begins_with("MM_numancia_"))
	_check(not groups.is_empty(), "lamp model in furniture layer")
	_check(overlay._building_root.get_children().is_empty() and overlay._surf_root.get_children().is_empty() and overlay._manual_facade_root.get_children().is_empty(), "no overlay for buildings, ground or storefronts")
	wm.toggle_layer("buildings")
	_check(not ch._buildings_mi.visible and not overlay._manual_facade_root.visible and overlay._landmark_mm_root.visible, "F1 hides original buildings but not either street lamp")
	wm.toggle_layer("buildings")
	_check(ch._buildings_mi.visible and overlay._landmark_mm_root.visible, "F1 restores native buildings")
	# Baseline differs only by disabling the two new colliders. Native buffers stay unchanged.
	await _routes()
	var placed := outcomes.duplicate()
	outcomes.clear()
	overlay.set_collisions_enabled(false)
	await physics_frame
	await _routes()
	_check(outcomes.size() == 8 and placed.size() == 8, "all four routes tested both ways")
	for i in range(outcomes.size()):
		_check(absf(outcomes[i].x - placed[i].x) < .06 and outcomes[i].y == placed[i].y, "native route %d unchanged with street furniture" % i)
	_check(placed[4].x > 31.7 and placed[5].x > 31.7 and placed[4].y == 1 and placed[5].y == 1, "Calle Burgos native walkway crosses in both directions")
	overlay.set_collisions_enabled(true)
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size() == 2, "F5 keeps both lamps without duplication")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(CHUNK), "Numancia chunk unloads")
	await _load(FOCUS)
	_check(_items().size() == 2, "streaming restores each lamp once")
	wm.toggle_layer("buildings")
	var reopened: WorldChunk = wm._loaded_chunks[CHUNK]
	_check(not reopened._buildings_mi.visible and reopened.get_node("ZoneOverlay")._landmark_mm_root.visible, "F1 after stream reload leaves the lamps independent")
	wm.toggle_layer("buildings")
	print("NUMANCIA_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _routes() -> void:
	for route: Array in [
		[Vector2(-1338.0, 101.1), Vector2(-1317.8, 93.1), "north pedestrian crossing"],
		[Vector2(-1338.0, 132.4), Vector2(-1305.5, 122.8), "south pedestrian crossing"],
		[Vector2(-1294.0, 103.5), Vector2(-1264.0, 92.5), "Calle Burgos on the native walkway"],
		[Vector2(-1362.0, 139.2), Vector2(-1335.0, 129.4), "Alameda de Oviedo approach"],
	]:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/numancia")
