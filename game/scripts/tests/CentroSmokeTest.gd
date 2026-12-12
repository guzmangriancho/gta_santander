extends SceneTree
## godot --headless --path game --script res://scripts/tests/CentroSmokeTest.gd
## Zones centro/banco, centro/catedral, centro/plaza_porticada (chunk 28,11),
## centro/ayuntamiento (27,11), centro/mercado (27,12), centro/palacio (31,12).

var failures: int = 0

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, message: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", message)

func _stream_to(w: WorldRoot, wm: WorldManager, pos: Vector3) -> void:
	w._car.global_position = pos
	wm.update_streaming(pos, true)
	for i in range(10):
		await physics_frame
	wm.update_streaming(pos, true)
	for i in range(4):
		await physics_frame

func _zone_colliders(wm: WorldManager, chunk: Vector2i) -> int:
	var ch: WorldChunk = wm._loaded_chunks.get(chunk)
	if ch == null or not ch.has_node("ZoneOverlay/ZoneStaticColliders"):
		return 0
	return ch.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count()

func _ray_down(state: PhysicsDirectSpaceState3D, x: float, y0: float, z: float, y1: float) -> float:
	var q := PhysicsRayQueryParameters3D.create(Vector3(x, y0, z), Vector3(x, y1, z), 4)
	q.hit_back_faces = true
	var h := state.intersect_ray(q)
	return h["position"].y if not h.is_empty() else -99.0

func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var wm: WorldManager = w._world_mgr
	var state := w.get_world_3d().direct_space_state

	# --- Banco de Santander (chunk 28,11): arch block on the south face.
	await _stream_to(w, wm, Vector3(-187, 15, 40))
	_check(_zone_colliders(wm, Vector2i(28, 11)) >= 1, "chunk 28,11 zone colliders present (banco)")
	var y := _ray_down(state, -187.0, 35.0, 5.0, 0.0)
	_check(y > 10.0 and y < 30.0, "banco mass blocks a ray at %.3f" % y)

	# OSM way 361346222 runs underneath the full block. A pedestrian-height
	# ray should pass both portals, but a ray above the arch must hit masonry.
	var hall := PhysicsRayQueryParameters3D.create(Vector3(-187.60, 6.00, 8.20), Vector3(-190.50, 6.00, -15.60), 4)
	hall.hit_back_faces = true
	_check(state.intersect_ray(hall).is_empty(), "banco vault is open through both portals")
	hall.from.y = 15.2
	hall.to.y = 15.2
	_check(not state.intersect_ray(hall).is_empty(), "banco vault retains solid masonry above the arch")

	# --- Catedral + casco viejo (same chunk 28,11): linterna/dome and church body.
	await _stream_to(w, wm, Vector3(-450, 20, 160))
	_check(_zone_colliders(wm, Vector2i(28, 11)) >= 1, "chunk 28,11 colliders present at catedral")
	y = _ray_down(state, -490.0, 45.0, 164.0, 0.0)
	_check(y > 15.0, "catedral mass blocks a ray at %.3f" % y)

	# --- Plaza Porticada: terrace at 5.10 m inside the void.
	await _stream_to(w, wm, Vector3(-419, 12, -23))
	y = _ray_down(state, -419.0, 12.0, -23.0, 0.0)
	_check(y > 4.0 and y < 6.5, "plaza porticada terrace at %.3f (expect ~5.1)" % y)

	# --- Ayuntamiento (chunk 27,11).
	await _stream_to(w, wm, Vector3(-716, 12, -40))
	_check(_zone_colliders(wm, Vector2i(27, 11)) >= 1, "chunk 27,11 zone colliders present (ayuntamiento)")
	var qa := PhysicsRayQueryParameters3D.create(Vector3(-716.0, 12.0, -75.0), Vector3(-716.0, 12.0, -55.0), 4)
	qa.hit_back_faces = true
	_check(not state.intersect_ray(qa).is_empty(), "ayuntamiento north facade blocks a ray from the plaza")

	# --- Mercado de la Esperanza (chunk 27,12).
	await _stream_to(w, wm, Vector3(-700, 10, -50))
	_check(_zone_colliders(wm, Vector2i(27, 12)) >= 1, "chunk 27,12 zone colliders present (mercado)")
	var qm := PhysicsRayQueryParameters3D.create(Vector3(-720.0, 10.0, -60.0), Vector3(-720.0, 10.0, -80.0), 4)
	qm.hit_back_faces = true
	_check(not state.intersect_ray(qm).is_empty(), "mercado curtain wall blocks a ray from the street")

	# --- Palacio de Festivales (chunk 31,12).
	await _stream_to(w, wm, Vector3(940, 12, 0))
	_check(_zone_colliders(wm, Vector2i(31, 12)) >= 1, "chunk 31,12 zone colliders present (palacio)")
	y = _ray_down(state, 940.0, 45.0, -80.0, 0.0)
	_check(y > 15.0, "palacio mass blocks a ray at %.3f" % y)

	# --- F5 reload keeps the palacio collider.
	var before := _zone_colliders(wm, Vector2i(31, 12))
	wm.reload_asset_zones()
	var after := _zone_colliders(wm, Vector2i(31, 12))
	_check(after == before and before >= 1, "F5 reload preserves palacio zone colliders")

	print("Centro failures: ", failures)
	quit(1 if failures else 0)
