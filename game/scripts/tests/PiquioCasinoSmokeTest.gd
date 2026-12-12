extends SceneTree
## godot --headless --path game --script res://scripts/tests/PiquioCasinoSmokeTest.gd
## Teleports 8/9, Piquio garden terraces, Gran Casino + Plaza de Italia (chunk 32,14).

var failures: int = 0

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", message)

func _ray_down(state: PhysicsDirectSpaceState3D, x: float, z: float, mask: int) -> float:
	var q := PhysicsRayQueryParameters3D.create(Vector3(x, 40.0, z), Vector3(x, 0.0, z), mask)
	q.hit_back_faces = true
	var hit := state.intersect_ray(q)
	return float(hit["position"].y) if not hit.is_empty() else -99.0

func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var evt := InputEventKey.new()
	evt.pressed = true

	# --- Teleport 8: Jardines de Piquio
	evt.keycode = KEY_8
	w._unhandled_input(evt)
	_check(w._last_spot_idx == 7 and w._car.global_position.distance_to(Vector3(1368.6, 15.4, -1265.5)) < 3.0, "8 teleports to the Piquio entrance")
	evt.shift_pressed = true
	w._unhandled_input(evt)
	for i in range(55):
		await physics_frame
	_check(w._mode == WorldRoot.ControlMode.MODE_PEDESTRIAN and w._pedestrian.is_on_floor(), "Shift+8 spawns a grounded pedestrian in the gardens")
	_check(absf(w._pedestrian.global_position.y - 15.8) < 0.3, "pedestrian stands on the upper terrace (%.3f)" % w._pedestrian.global_position.y)

	# --- Teleport 9: Gran Casino / Plaza de Italia (back in the car first)
	w._apply_mode(WorldRoot.ControlMode.MODE_CAR)
	evt.shift_pressed = false
	evt.keycode = KEY_9
	w._unhandled_input(evt)
	_check(w._last_spot_idx == 8 and w._car.global_position.distance_to(Vector3(1514.9, 9.9, -1139.3)) < 3.0, "9 teleports to Plaza de Italia")
	evt.shift_pressed = true
	w._unhandled_input(evt)
	for i in range(55):
		await physics_frame
	_check(w._mode == WorldRoot.ControlMode.MODE_PEDESTRIAN and w._pedestrian.is_on_floor(), "Shift+9 spawns a grounded pedestrian on the plaza")
	_check(absf(w._pedestrian.global_position.y - 9.25) < 0.2, "pedestrian stands at plaza level (%.3f)" % w._pedestrian.global_position.y)

	# --- Zone overlay and colliders in chunk (32,14)
	var wm: WorldManager = w._world_mgr
	# Piquio anchor lands in chunk 32,14; the casino anchor in 32,13 (grid origin (-14692,5940), 500 m chunks).
	var ch: WorldChunk = wm._loaded_chunks[Vector2i(32, 14)]
	var ch_cas: WorldChunk = wm._loaded_chunks[Vector2i(32, 13)]
	_check(ch != null and ch.has_node("ZoneOverlay"), "chunk 32,14 streams with a zone overlay")
	_check(ch_cas != null and ch_cas.has_node("ZoneOverlay"), "chunk 32,13 streams with a zone overlay")
	var z: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	var z_cas: ZoneOverlayRenderer = ch_cas.get_node("ZoneOverlay")
	var colliders := z.get_node("ZoneStaticColliders")
	var colliders_cas := z_cas.get_node("ZoneStaticColliders")
	_check(colliders.get_child_count() >= 1, "Piquio zone collider present (%d)" % colliders.get_child_count())
	_check(colliders_cas.get_child_count() >= 1, "Casino zone collider present (%d)" % colliders_cas.get_child_count())

	var casino_visual := z_cas.get_node("CustomBuildings") as Node3D
	var garden_visual := z.get_node("LandmarkModels") as Node3D
	var f1 := InputEventKey.new()
	f1.keycode = KEY_F1
	f1.pressed = true
	_check(casino_visual.get_child_count() > 0 and casino_visual.is_visible_in_tree(), "Casino is in the visible building layer")
	w._unhandled_input(f1)
	_check(not casino_visual.is_visible_in_tree() and garden_visual.is_visible_in_tree(), "F1 hides Casino but keeps Piquio garden visible")
	_check(colliders_cas.get_child_count() >= 1, "F1 leaves Casino colliders in place")
	w._unhandled_input(f1)
	_check(casino_visual.is_visible_in_tree(), "F1 restores Casino")

	var state := w.get_world_3d().direct_space_state
	# Piquio terraces (garden frame: ORIGIN (1410.545,-1296.704), U (0.3714,-0.9285)); design levels minus .10.
	var gardens := [[1389.65, -1269.88, 15.8, "upper terrace"], [1420.69, -1309.72, 14.2, "mid terrace"], [1438.82, -1332.99, 12.6, "bow terrace"]]
	for g: Array in gardens:
		var y := _ray_down(state, g[0], g[1], 1 | 2 | 4)
		_check(absf(y - float(g[2])) < 0.3, "%s at %.3f (expect %.1f)" % [g[3], y, g[2]])
	# Plaza de Italia pavement.
	var py := _ray_down(state, 1500.0, -1100.0, 2 | 4)
	_check(absf(py - 9.25) < 0.2, "plaza pavement at %.3f (expect 9.25)" % py)
	# The textured apron fills a former gap between restored paths without a step.
	var apron := _ray_down(state, 1506.0, -1087.0, 4)
	var approach := _ray_down(state, 1506.0, -1091.0, 1 | 2 | 4)
	_check(apron > 8.5 and absf(apron - approach) < 0.24, "Casino apron joins pavement (%.3f / %.3f)" % [apron, approach])
	# Casino facade is a solid wall at piano nobile height.
	var q := PhysicsRayQueryParameters3D.create(Vector3(1494.0, 12.0, -1100.0), Vector3(1494.0, 12.0, -1060.0), 4)
	var wall := state.intersect_ray(q)
	_check(not wall.is_empty(), "casino facade blocks a ray at 12 m")

	# --- F5 reload keeps a single set of zone colliders.
	var before := colliders.get_child_count() + colliders_cas.get_child_count()
	wm.reload_asset_zones()
	var after := z.get_node("ZoneStaticColliders").get_child_count() + z_cas.get_node("ZoneStaticColliders").get_child_count()
	_check(after == before, "F5 reload preserves zone colliders")
	# --- Chunk unload/reload restores the zones.
	wm.update_streaming(Vector3(-11582, 100, 1139), true)
	await process_frame
	await process_frame
	_check(not is_instance_valid(ch) and not is_instance_valid(ch_cas), "chunks 32,13/32,14 unload")
	wm.update_streaming(Vector3(1494, 10, -1060), true)
	await process_frame
	ch = wm._loaded_chunks[Vector2i(32, 14)]
	ch_cas = wm._loaded_chunks[Vector2i(32, 13)]
	_check(ch != null and ch.has_node("ZoneOverlay/ZoneStaticColliders") and ch.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count() >= 1, "Piquio zone reloads with chunk 32,14")
	_check(ch_cas != null and ch_cas.has_node("ZoneOverlay/ZoneStaticColliders") and ch_cas.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count() >= 1, "Casino zone reloads with chunk 32,13")
	print("PiquioCasino failures: ", failures)
	quit(1 if failures else 0)
