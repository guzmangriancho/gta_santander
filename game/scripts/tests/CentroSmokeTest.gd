extends SceneTree
## godot --headless --path game --script res://scripts/tests/CentroSmokeTest.gd
## Zones centro/banco, centro/catedral, centro/plaza_porticada (chunk 28,11),
## centro/ayuntamiento (27,11), centro/mercado (27,12), centro/palacio (31,12).

var failures: int = 0
var _sections: Array = []

func _initialize() -> void:
	_sections = OS.get_cmdline_user_args()
	call_deferred("_test")

func _want(name: String) -> bool:
	return _sections.is_empty() or _sections.has(name)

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
	# Drain async chunk IO by wall clock so terrain colliders are ready even
	# under --disable-render-loop (fast frames finish before disk IO).
	var t0 := Time.get_ticks_msec()
	while (not wm._chunk_io_tasks.is_empty()) and Time.get_ticks_msec() - t0 < 30000:
		await physics_frame
	for i in range(40):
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
	var y: float = -99.0

	if _want("banco"):
		# --- Banco de Santander (chunk 28,11): arch block on the south face.
		await _stream_to(w, wm, Vector3(-187, 15, 40))
		_check(_zone_colliders(wm, Vector2i(28, 11)) >= 1, "chunk 28,11 zone colliders present (banco)")
		y = _ray_down(state, -187.0, 35.0, 5.0, 0.0)
		_check(y > 10.0 and y < 30.0, "banco mass blocks a ray at %.3f" % y)

		# OSM way 361346222 runs underneath the full block. A pedestrian-height
		# ray should pass both portals, but a ray above the arch must hit masonry.
		var hall := PhysicsRayQueryParameters3D.create(Vector3(-187.60, 6.00, 8.20), Vector3(-190.50, 6.00, -15.60), 4)
		hall.hit_back_faces = true
		_check(state.intersect_ray(hall).is_empty(), "banco vault is open through both portals")
		hall.from.y = 15.2
		hall.to.y = 15.2
		_check(not state.intersect_ray(hall).is_empty(), "banco vault retains solid masonry above the arch")

	if _want("catedral"):
		# --- Catedral + casco viejo (same chunk 28,11): linterna/dome and church body.
		await _stream_to(w, wm, Vector3(-450, 20, 160))
		_check(_zone_colliders(wm, Vector2i(28, 11)) >= 1, "chunk 28,11 colliders present at catedral")
		y = _ray_down(state, -490.0, 45.0, 164.0, 0.0)
		_check(y > 15.0, "catedral mass blocks a ray at %.3f" % y)

	if _want("porticada"):
		await _stream_to(w, wm, Vector3(-419, 12, -23))
		var floor_query := PhysicsRayQueryParameters3D.create(Vector3(-419,12,-23),Vector3(-419,0,-23),3)
		floor_query.hit_back_faces = true
		var floor_hit := state.intersect_ray(floor_query)
		_check(not floor_hit.is_empty() and absf(floor_hit.position.y-5.1)<0.6, "Porticada uses the native floor, not a collisionless raised strip")
		for side in [[Vector3(-432,7.1,-24.5),Vector3(-453,7.1,-22.05),"Juan de Herrera"], [Vector3(-397,6.5,-28.6),Vector3(-371,6.5,-30.6),"Plaza del Príncipe"]]:
			var arch := PhysicsRayQueryParameters3D.create(side[0],side[1],4)
			arch.hit_back_faces = true
			var hit := state.intersect_ray(arch)
			if not hit.is_empty(): print("portal obstruction ",side[2],": ",hit.position," ",hit.collider)
			_check(hit.is_empty(), "head-height route through " + side[2])
			arch.from.y = 12.5
			arch.to.y = 12.5
			_check(not state.intersect_ray(arch).is_empty(), "masonry above " + side[2])

	if _want("muralla"):
		# --- Muralla Medieval access (chunk 28,11): glazed lift, closed stair balustrade, totem.
		await _stream_to(w, wm, Vector3(-393, 12, 9))
		y = _ray_down(state, -393.18, 9.8, 9.19, 0.0)
		_check(y > 8.5 and y < 10.5, "muralla lift top blocks a ray at %.3f (expect ~9.3)" % y)
		y = _ray_down(state, -388.96, 20.0, 8.64, 0.0)
		_check(y > 5.5 and y < 7.0, "muralla stair balustrade blocks a ray at %.3f (expect ~6.2)" % y)
		y = _ray_down(state, -391.98, 9.0, 8.26, 0.0)
		_check(y > 6.5 and y < 8.0, "muralla totem blocks a ray at %.3f (expect ~7.3)" % y)
		# Open square stays clear: no access geometry floats over the plaza.
		var qs := PhysicsRayQueryParameters3D.create(Vector3(-400.0, 9.0, 4.0), Vector3(-400.0, 7.0, 4.0), 4)
		qs.hit_back_faces = true
		_check(state.intersect_ray(qs).is_empty(), "no muralla geometry over the open square")

	if _want("ayuntamiento"):
		# --- Ayuntamiento (chunk 27,11).
		await _stream_to(w, wm, Vector3(-716, 12, -40))
		_check(_zone_colliders(wm, Vector2i(27, 11)) >= 1, "chunk 27,11 zone colliders present (ayuntamiento)")
		var qa := PhysicsRayQueryParameters3D.create(Vector3(-716.0, 12.0, -75.0), Vector3(-716.0, 12.0, -55.0), 4)
		qa.hit_back_faces = true
		_check(not state.intersect_ray(qa).is_empty(), "ayuntamiento north facade blocks a ray from the plaza")

	if _want("mercado"):
		# --- Mercado de la Esperanza (chunk 27,12).
		await _stream_to(w, wm, Vector3(-700, 10, -50))
		_check(_zone_colliders(wm, Vector2i(27, 12)) >= 1, "chunk 27,12 zone colliders present (mercado)")
		var qm := PhysicsRayQueryParameters3D.create(Vector3(-720.0, 10.0, -60.0), Vector3(-720.0, 10.0, -80.0), 4)
		qm.hit_back_faces = true
		_check(not state.intersect_ray(qm).is_empty(), "mercado curtain wall blocks a ray from the street")

	if _want("palacio"):
		# --- Palacio de Festivales (chunk 31,12).
		await _stream_to(w, wm, Vector3(940, 12, 0))
		_check(_zone_colliders(wm, Vector2i(31, 12)) >= 1, "chunk 31,12 zone colliders present (palacio)")
		y = _ray_down(state, 940.0, 45.0, -80.0, 0.0)
		_check(y > 15.0, "palacio mass blocks a ray at %.3f" % y)

	if _want("palacio"):
		# --- F5 reload keeps the palacio collider.
		var before := _zone_colliders(wm, Vector2i(31, 12))
		wm.reload_asset_zones()
		var after := _zone_colliders(wm, Vector2i(31, 12))
		_check(after == before and before >= 1, "F5 reload preserves palacio zone colliders")

	print("Centro failures: ", failures)
	quit(1 if failures else 0)
