extends SceneTree
## godot --headless --path game --script res://scripts/tests/PlayasFaroSmokeTest.gd
## Zones sardinero/playas (Primera, Segunda, Magdalena + paseo) and sardinero/cabo_mayor (Faro).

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
	var wm: WorldManager = w._world_mgr
	var state := w.get_world_3d().direct_space_state

	# --- Faro de Cabo Mayor: chunk 31,18 with zone overlay + collider.
	w._car.global_position = Vector3(874.5, 63.0, -3141.0)
	wm.update_streaming(Vector3(874, 62, -3141), true)
	for i in range(10):
		await physics_frame
	wm.update_streaming(Vector3(874, 62, -3141), true)
	for i in range(4):
		await physics_frame
	var ch_faro: WorldChunk = wm._loaded_chunks[Vector2i(31, 18)]
	_check(ch_faro != null and ch_faro.has_node("ZoneOverlay"), "chunk 31,18 streams with a zone overlay")
	var z_faro: ZoneOverlayRenderer = ch_faro.get_node("ZoneOverlay")
	_check(z_faro.get_node("ZoneStaticColliders").get_child_count() >= 1, "faro zone collider present")

	# --- The lantern/dome caps the tower near the real 91 m focal height.
	var q := PhysicsRayQueryParameters3D.create(Vector3(874.5, 105.0, -3141.0), Vector3(874.5, 60.0, -3141.0), 4)
	q.hit_back_faces = true
	var h := state.intersect_ray(q)
	var ty: float = h["position"].y if not h.is_empty() else -99.0
	_check(ty > 86.0 and ty < 92.5, "faro lantern/dome at %.3f (expect ~87-91)" % ty)
	# --- The tower shaft blocks a ray at 75 m.
	var q2 := PhysicsRayQueryParameters3D.create(Vector3(858.0, 75.0, -3141.0), Vector3(874.5, 75.0, -3141.0), 4)
	_check(not state.intersect_ray(q2).is_empty(), "faro tower blocks a ray at 75 m")

	# --- Playas zone overlays spawn items on both Sardinero beaches + the Magdalena beach.
	w._car.global_position = Vector3(1460.0, 3.0, -1355.0)
	wm.update_streaming(Vector3(1500, 2, -1290), true)
	await process_frame
	await process_frame
	await physics_frame
	await physics_frame
	var ch_prim: WorldChunk = wm._loaded_chunks[Vector2i(32, 14)]
	_check(ch_prim != null and ch_prim.has_node("ZoneOverlay"), "chunk 32,14 streams with a zone overlay (Primera)")
	var prim_items := ch_prim.get_node("ZoneOverlay").get_child_count() if ch_prim != null and ch_prim.has_node("ZoneOverlay") else 0
	_check(prim_items >= 1, "playas zone items spawned in chunk 32,14 (%d)" % prim_items)
	# --- A sombrilla stands on the Primera sand (asset origin near sand level, snapped).
	var q3 := PhysicsRayQueryParameters3D.create(Vector3(1460.0, 8.0, -1355.0), Vector3(1460.0, -3.0, -1355.0), 1 | 2)
	q3.hit_back_faces = true
	var h3 := state.intersect_ray(q3)
	var sy: float = h3["position"].y if not h3.is_empty() else -99.0
	_check(sy > 0.2 and sy < 2.6, "Primera sand surface at %.3f under the umbrellas" % sy)

	# --- F5 reload keeps the faro collider.
	var before := z_faro.get_node("ZoneStaticColliders").get_child_count()
	wm.reload_asset_zones()
	var after := z_faro.get_node("ZoneStaticColliders").get_child_count()
	_check(after == before, "F5 reload preserves faro zone colliders")
	# --- Chunk unload/reload keeps the faro.
	wm.update_streaming(Vector3(-11582, 100, 1139), true)
	await process_frame
	await process_frame
	_check(not is_instance_valid(ch_faro), "faro chunk unloads")
	w._car.global_position = Vector3(874.5, 63.0, -3141.0)
	wm.update_streaming(Vector3(874, 62, -3141), true)
	await process_frame
	await physics_frame
	ch_faro = wm._loaded_chunks[Vector2i(31, 18)]
	_check(ch_faro != null and ch_faro.has_node("ZoneOverlay/ZoneStaticColliders") and ch_faro.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count() >= 1, "faro zone reloads with chunk 31,18")
	print("PlayasFaro failures: ", failures)
	quit(1 if failures else 0)
