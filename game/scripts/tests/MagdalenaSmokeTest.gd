extends SceneTree
## godot --headless --path game --script res://scripts/tests/MagdalenaSmokeTest.gd
## Teleport 0, Palacio de la Magdalena, carabelas terrace, Bikinis + caminos zones.

var failures: int = 0

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", message)

func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var evt := InputEventKey.new()
	evt.pressed = true

	# --- Teleport 0: Palacio de la Magdalena
	evt.keycode = KEY_0
	w._unhandled_input(evt)
	_check(w._last_spot_idx == 9 and w._car.global_position.distance_to(Vector3(2827.0, 38.0, -738.0)) < 3.0, "0 teleports to the palace esplanade")
	evt.shift_pressed = true
	w._unhandled_input(evt)
	for i in range(55):
		await physics_frame
	_check(w._mode == WorldRoot.ControlMode.MODE_PEDESTRIAN and w._pedestrian.is_on_floor(), "Shift+0 spawns a grounded pedestrian on the esplanade")
	var py: float = w._pedestrian.global_position.y
	_check(py > 37.0 and py < 38.4, "pedestrian stands at esplanade level (%.3f)" % py)

	var wm: WorldManager = w._world_mgr
	var state := w.get_world_3d().direct_space_state

	# --- Zone overlays: palace in 35,13; carabelas + bikinis + caminos around 34,13.
	var ch_palace: WorldChunk = wm._loaded_chunks[Vector2i(35, 13)]
	var ch_terr: WorldChunk = wm._loaded_chunks[Vector2i(34, 13)]
	_check(ch_palace != null and ch_palace.has_node("ZoneOverlay"), "chunk 35,13 streams with a zone overlay")
	_check(ch_terr != null and ch_terr.has_node("ZoneOverlay"), "chunk 34,13 streams with a zone overlay")
	var z_palace: ZoneOverlayRenderer = ch_palace.get_node("ZoneOverlay")
	var z_terr: ZoneOverlayRenderer = ch_terr.get_node("ZoneOverlay")
	_check(z_palace.get_node("ZoneStaticColliders").get_child_count() >= 1, "palace zone collider present")
	_check(z_terr.get_node("ZoneStaticColliders").get_child_count() >= 3, "three galleon colliders present (%d)" % z_terr.get_node("ZoneStaticColliders").get_child_count())

	# --- Palace facade blocks a ray at piano nobile height.
	var q := PhysicsRayQueryParameters3D.create(Vector3(2827.0, 41.0, -725.0), Vector3(2827.0, 41.0, -750.0), 4)
	_check(not state.intersect_ray(q).is_empty(), "palace facade blocks a ray at 41 m")
	# --- Esplanade terrain under the pedestrian.
	var q2 := PhysicsRayQueryParameters3D.create(Vector3(2827.0, 45.0, -740.0), Vector3(2827.0, 30.0, -740.0), 1 | 2 | 4)
	q2.hit_back_faces = true
	var h2 := state.intersect_ray(q2)
	var ey: float = h2["position"].y if not h2.is_empty() else -99.0
	_check(absf(ey - 37.4) < 0.5, "esplanade surface at %.3f (expect ~37.4)" % ey)
	# --- A galleon stands on the museum terrace.
	var q3 := PhysicsRayQueryParameters3D.create(Vector3(2463.0, 45.0, -933.0), Vector3(2463.0, 0.0, -933.0), 4)
	q3.hit_back_faces = true
	var h3 := state.intersect_ray(q3)
	var gy: float = h3["position"].y if not h3.is_empty() else -99.0
	_check(gy > 13.0 and gy < 24.0, "galleon deck over the terrace at %.3f" % gy)

	# --- F5 reload keeps zone colliders.
	var before := z_palace.get_node("ZoneStaticColliders").get_child_count() + z_terr.get_node("ZoneStaticColliders").get_child_count()
	wm.reload_asset_zones()
	var after := z_palace.get_node("ZoneStaticColliders").get_child_count() + z_terr.get_node("ZoneStaticColliders").get_child_count()
	_check(after == before, "F5 reload preserves Magdalena zone colliders")
	# --- Chunk unload/reload.
	wm.update_streaming(Vector3(-11582, 100, 1139), true)
	await process_frame
	await process_frame
	_check(not is_instance_valid(ch_palace) and not is_instance_valid(ch_terr), "Magdalena chunks unload")
	wm.update_streaming(Vector3(2827, 38, -763), true)
	await process_frame
	ch_palace = wm._loaded_chunks[Vector2i(35, 13)]
	_check(ch_palace != null and ch_palace.has_node("ZoneOverlay/ZoneStaticColliders") and ch_palace.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count() >= 1, "palace zone reloads with chunk 35,13")
	print("Magdalena failures: ", failures)
	quit(1 if failures else 0)
