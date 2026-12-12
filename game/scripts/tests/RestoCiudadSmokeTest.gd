extends SceneTree
## godot --headless --path game --script res://scripts/tests/RestoCiudadSmokeTest.gd
var failures: int = 0
func _initialize() -> void: call_deferred("_test")
func _check(ok: bool, message: String) -> void:
	if not ok: failures += 1
	print("PASS " if ok else "FAIL ", message)
func _stream(w: WorldRoot, pos: Vector3) -> void:
	var wm: WorldManager = w._world_mgr
	w._car.global_position = pos
	wm.update_streaming(pos, true)
	for i in range(10): await physics_frame
	wm.update_streaming(pos, true)
	for i in range(4): await physics_frame
func _zone_colliders(w: WorldRoot, key: Vector2i) -> int:
	var ch: WorldChunk = w._world_mgr._loaded_chunks.get(key)
	if ch == null or not ch.has_node("ZoneOverlay/ZoneStaticColliders"): return -1
	return ch.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count()
func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var st := w.get_world_3d().direct_space_state
	# Museo Maritimo (chunk 32,12)
	await _stream(w, Vector3(1427, 8, -130))
	_check(_zone_colliders(w, Vector2i(32, 12)) >= 1, "museo zone colliders present")
	# Barrio Pesquero (chunk 26,9)
	await _stream(w, Vector3(-1530, 6, 1140))
	_check(_zone_colliders(w, Vector2i(26, 9)) >= 5, "pesquero zone colliders present (frente + 4 barcos)")
	var q := PhysicsRayQueryParameters3D.create(Vector3(-1530, 8, 1079.5), Vector3(-1530, -3, 1079.5), 4)
	q.hit_back_faces = true
	var h := st.intersect_ray(q)
	_check(not h.is_empty() and h["position"].y > -1.5, "bonitero hull blocks a ray in the darsena")
	# Parque de Las Llamas (chunk 28,14)
	await _stream(w, Vector3(-200, 8, -1250))
	_check(_zone_colliders(w, Vector2i(28, 14)) >= 1, "llamas zone colliders present (pasarelas)")
	var q2 := PhysicsRayQueryParameters3D.create(Vector3(-282.4, 12, -1224.5), Vector3(-282.4, 2, -1224.5), 4)
	q2.hit_back_faces = true
	var h2 := st.intersect_ray(q2)
	_check(not h2.is_empty() and h2["position"].y > 5.5 and h2["position"].y < 7.5, "laguna boardwalk deck blocks a ray over the water")
	print("RestoCiudad failures: ", failures)
	quit(1 if failures else 0)
