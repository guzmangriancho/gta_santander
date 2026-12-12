extends SceneTree
## godot --headless --path game --script res://scripts/tests/CanadioSmokeTest.gd

const CHUNK := Vector2i(29, 12)
const FOCUS := Vector3(-53, 8, -147)
const PLAZA := "plaza_45744817_4f4182"
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int = 7) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 16, z), Vector3(x, 2, z), mask)
	return root.world_3d.direct_space_state.intersect_ray(query)

func _load(at: Vector3) -> void:
	wm.update_streaming(at, true)
	for i in range(4):
		await physics_frame

func _verify_placements(ch: WorldChunk) -> void:
	var placed := ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/canadio")
	var ids := {}
	var furniture_y_ok := true
	for item: Dictionary in placed:
		ids[item.id] = true
		if item.id == "canadio_escalinata":
			continue
		var p: Vector3 = item.pos
		var base := _ray(p.x, p.z, 3)
		if base.is_empty() or p.y > base.position.y + 0.10 or p.y < base.position.y - 0.45:
			print("Furniture base discrepancy: ", item.id, " ", p, " ", base.get("position"))
			furniture_y_ok = false
	_check(placed.size() == 69 and ids.size() == 69, "69 unique authored instances")
	_check(furniture_y_ok, "props meet the physical ground")
	var ov := ch.get_node("ZoneOverlay") as ZoneOverlayRenderer
	_check(ov.get_node("ZoneStaticColliders").get_child_count() >= 25, "visual props and stairs have enabled colliders")

func _walk(start: Vector2, finish: Vector2, description: String, curb_jump_m: float = -1.0) -> void:
	var g := _ray(start.x, start.y)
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
	var jumped := false
	for i in range(ticks):
		await physics_frame
		var p := Vector2(player.position.x, player.position.z)
		travelled = (p - start).dot(heading)
		if curb_jump_m >= 0.0 and not jumped and travelled >= curb_jump_m:
			jumped = true
			var jump := InputEventKey.new()
			jump.physical_keycode = KEY_SPACE
			jump.pressed = true
			Input.parse_input_event(jump)
			Input.flush_buffered_events()
			for frame in range(4):
				await physics_frame
			var release := InputEventKey.new()
			release.physical_keycode = KEY_SPACE
			Input.parse_input_event(release)
			Input.flush_buffered_events()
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
	wm._near_radius = 245.0
	wm._mid_radius = 245.0
	wm._unload_radius = 300.0
	wm._auto_facade_radius = 0.0
	wm._occlusion_enabled = false
	wm._layer_flags["pois"] = false
	await _load(FOCUS)
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null:
		printerr("Expected chunk not loaded")
		quit(2)
		return
	_verify_placements(ch)
	var p := ch.get_node("Pedestrian") as MeshInstance3D
	var original := ch._pedestrian_base_mesh
	_check(p.mesh.get_surface_count() == 2, "plaza finish is assigned to real pedestrian surface")
	if p.mesh.get_surface_count() == 2:
		var before := original.surface_get_arrays(0)
		var other := p.mesh.surface_get_arrays(0)
		var plaza := p.mesh.surface_get_arrays(1)
		_check(before[Mesh.ARRAY_VERTEX] == other[Mesh.ARRAY_VERTEX] and before[Mesh.ARRAY_VERTEX] == plaza[Mesh.ARRAY_VERTEX], "original pedestrian vertices unchanged, no second deck")
		_check((before[Mesh.ARRAY_INDEX] as PackedInt32Array).size() == (other[Mesh.ARRAY_INDEX] as PackedInt32Array).size() + (plaza[Mesh.ARRAY_INDEX] as PackedInt32Array).size(), "all triangles preserved")
		_check((plaza[Mesh.ARRAY_INDEX] as PackedInt32Array).size() == 414, "138 plaza triangles and no adjoining street deck")
	var hit := _ray(-54, -144, 3)
	var info := wm.identify_world_hit(hit.position, hit.normal, str(hit.collider.name))
	_check(info.get("surface_id", "") == PLAZA and AssetInspector.build_clipboard_snippet(info).contains(PLAZA), "F6/K inspector keeps original plaza ID")
	var stair_hits := 0
	var highest_rise := 0.0
	var last_y := 0.0
	for i in range(55):
		var z := -165.2 + float(i) * 0.109
		var x := -69.0
		var step := _ray(x, z)
		if step.is_empty():
			continue
		if str(step.collider.get_parent().name) == "ZoneStaticColliders":
			stair_hits += 1
		var y: float = step.position.y
		if i > 0:
			highest_rise = maxf(highest_rise, absf(y-last_y))
		last_y = y
	_check(stair_hits >= 27 and highest_rise < PedestrianController.MAX_STEP_HEIGHT, "stair coverage %d/55, highest collision sample change %.3fm" % [stair_hits, highest_rise])
	# The largest former T-junction was along x=-62; a pair of deck-only rays
	# must agree across it at the fine vertex without borrowing terrain height.
	var west_of_seam := _ray(-62.025, -155.0, 2)
	var east_of_seam := _ray(-61.975, -155.0, 2)
	_check(not west_of_seam.is_empty() and not east_of_seam.is_empty()
		and str(west_of_seam.collider.name) == "ColPedestrian" and str(east_of_seam.collider.name) == "ColPedestrian"
		and absf(west_of_seam.position.y - east_of_seam.position.y) < 0.015,
		"repaired central deck seam is continuous on the original collider")
	var clear_route := true
	# Calle Hernán Cortés toward the plaza via Calle de Emilia Pardo Bazán, then the plaza arm.
	for i in range(46):
		var z := -108.0 - float(i)
		var x := -61.7 - (absf(z + 116.0) * .083)
		var route_hit := _ray(x, z)
		if route_hit.is_empty() or str(route_hit.collider.get_parent().name) == "ZoneStaticColliders":
			print("Route blocked: ", x, ", ", z, " ", route_hit.get("collider"))
			clear_route = false
	_check(clear_route, "south approach centerline clear from Hernán Cortés side")
	await _walk(Vector2(-62.0, -111), Vector2(-64.0, -129), "pedestrian crosses existing southern curb from Hernán Cortés side", 2.6)
	await _walk(Vector2(-62.8, -114.75), Vector2(-64.4, -128), "pedestrian follows mapped approach north of Daoiz y Velarde without jumping")
	await _walk(Vector2(-64.4, -128), Vector2(-64.7, -151), "pedestrian walks from southern access into plaza without jumping")
	await _walk(Vector2(-69, -159.1), Vector2(-69, -165.7), "pedestrian climbs west stair lane without jumping")
	await _walk(Vector2(-66, -166.1), Vector2(-66, -159.6), "pedestrian descends stair toward the square")
	wm.reload_asset_zones()
	await physics_frame
	_verify_placements(ch)
	_check(p.mesh.get_surface_count() == 2, "F5 preserves plaza pavement")
	await _load(Vector3(2000, 9, -825))
	_check(not wm._loaded_chunks.has(CHUNK), "plaza streams out")
	await _load(FOCUS)
	var remount: WorldChunk = wm._loaded_chunks.get(CHUNK)
	_check(remount != null and remount != ch, "fresh plaza chunk after return")
	if remount != null:
		_verify_placements(remount)
	print("Cañadío failures: ", failures)
	quit(1 if failures else 0)
