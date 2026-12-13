extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasycSmokeTest.gd
const CHUNK := Vector2i(28, 12)
const FOCUS := Vector3(-379, 27, -280)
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
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 58.0, z), Vector3(x, 4.0, z), mask)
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
	_check(rows.size() == 1 and rows[0]["is_building"], "exactly one CASYC exterior")
	_check(overlay._building_root.get_children().filter(func(n): return str(n.name).begins_with("MM_casyc_")).size() == 1, "portal, roof, signs and annex in one building mesh")
	_check(overlay._surf_root.get_children().is_empty() and overlay._manual_facade_root.get_children().is_empty(), "no new roads, sidewalks or separate facade")
	var target_faces := 0
	var next_faces := 0
	for face: Dictionary in ch.ensure_facades_loaded()["faces_list"]:
		if face["building_key"] == FacadeBuilder.clean_key("4929201VP3142H"): target_faces += 1
		if face["building_key"] == FacadeBuilder.clean_key("4929401VP3142H"): next_faces += 1
	_check(target_faces == 0 and next_faces > 0, "only CASYC has native facades suppressed; Paraninfo retained (%d / %d)" % [target_faces, next_faces])
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	_check(ch.has_auto_facades(), "surrounding original facades render")
	var state := root.world_3d.direct_space_state
	var door := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-402.0,26.0,-262.0),Vector3(-393.4,26.0,-271.0),4))
	_check(not door.is_empty() and door.collider.get_meta("placed_item", {}).get("id", "") == "casyc_edificio", "portal has solid wall and F6/K inspector ID")
	var steps := _ray(-398.531,-265.784,4)
	_check(not steps.is_empty() and steps.position.y >= 24.14 and steps.position.y <= 24.49, "steps have a solid top: %s" % [steps.get("position")])
	var p := _ray(-369.8,-223.9,4)
	_check(not p.is_empty() and p.collider.get_meta("placed_item", {}).is_empty(), "Paraninfo rooftop still has native collision: %s" % [p.get("position")])
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible and not overlay._auto_mm_root.visible and not ch._buildings_mi.visible, "F1 hides complete CASYC incl. door, banners, annex and steps")
	wm.toggle_layer("buildings")
	_check(ch._buildings_mi.visible and overlay._building_root.visible, "F1 restores both original and custom buildings")
	# Baseline differs only by disabling the two new colliders. Native buffers stay unchanged.
	await _routes()
	var placed := outcomes.duplicate()
	outcomes.clear()
	overlay.set_collisions_enabled(false)
	await physics_frame
	await _routes()
	_check(outcomes.size() == 18 and placed.size() == 18, "nine routes tested in both directions")
	for i in range(10):
		_check(placed[i].y == 1 and placed[i].x > 8.6, "native sidewalk segment %d completed" % i)
	for i in range(outcomes.size()):
		_check(absf(outcomes[i].x - placed[i].x) < .06 and outcomes[i].y == placed[i].y, "native route %d unchanged with CASYC" % i)
	overlay.set_collisions_enabled(true)
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size() == 1, "F5 keeps one CASYC without duplication")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(CHUNK), "CASYC chunk unloads")
	await _load(FOCUS)
	_check(_items().size() == 1, "streaming restores one CASYC")
	wm.toggle_layer("buildings")
	var reopened: WorldChunk = wm._loaded_chunks[CHUNK]
	_check(not reopened._buildings_mi.visible and not reopened.get_node("ZoneOverlay")._building_root.visible, "F1 removes CASYC after streaming reload")
	wm.toggle_layer("buildings")
	print("CASYC_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _routes() -> void:
	for route: Array in [
		[Vector2(-394.2,-262.1),Vector2(-357.4,-263.04),"Tantín south sidewalk"],
		[Vector2(-401.0,-271.0),Vector2(-399.6,-298.7),"Sevilla west sidewalk"],
		[Vector2(-395.4,-305.22),Vector2(-356.8,-307.78),"San Celedonio north sidewalk"],
		[Vector2(-350.7,-269.4),Vector2(-349.95,-301.0),"Alonso Ercilla east sidewalk"],
		[Vector2(-401.9,-262.4),Vector2(-392.8,-262.65),"southwest corner past portal"],
		[Vector2(-408.67,-264.20),Vector2(-401.46,-263.80),"Sevilla crosswalk at Tantín"],
		[Vector2(-399.4,-253.8),Vector2(-399.2,-262.7),"Tantín crosswalk by portal"],
		[Vector2(-350.8,-266.4),Vector2(-343.9,-266.5),"Alonso Ercilla crosswalk at Tantín"],
		[Vector2(-349.9,-306.9),Vector2(-343.0,-307.6),"Alonso Ercilla crosswalk at San Celedonio"],
	]:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/casyc")
