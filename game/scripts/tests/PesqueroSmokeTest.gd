extends SceneTree
## godot --headless --path game --script res://scripts/tests/PesqueroSmokeTest.gd
var failures: int = 0
func _initialize() -> void: call_deferred("_test")
func _check(ok: bool, message: String) -> void:
	if not ok: failures += 1
	print("PASS " if ok else "FAIL ", message)
func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	var wm: WorldManager = w._world_mgr
	var state := w.get_world_3d().direct_space_state
	w._car.global_position = Vector3(-1530, 6, 1140)
	wm.update_streaming(Vector3(-1530, 6, 1140), true)
	for i in range(10): await physics_frame
	wm.update_streaming(Vector3(-1530, 6, 1140), true)
	for i in range(4): await physics_frame
	for k in wm._loaded_chunks.keys():
		var ch: WorldChunk = wm._loaded_chunks[k]
		var n := 0
		if ch.has_node("ZoneOverlay/ZoneStaticColliders"):
			n = ch.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count()
		print("chunk ", k, " zoneOverlay=", ch.has_node("ZoneOverlay"), " colliders=", n, " items=", ch.get_node("ZoneOverlay").get_child_count() if ch.has_node("ZoneOverlay") else -1)
	var ch26: WorldChunk = wm._loaded_chunks.get(Vector2i(26, 9))
	_check(ch26 != null and ch26.has_node("ZoneOverlay"), "chunk 26,9 streams with a zone overlay")
	if ch26 != null and ch26.has_node("ZoneOverlay"):
		_check(ch26.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count() >= 1, "pesquero zone colliders present")
	# a boat hull near (-1530, 1, 1072)
	var q := PhysicsRayQueryParameters3D.create(Vector3(-1530, 8, 1079.5), Vector3(-1530, -3, 1079.5), 4)
	q.hit_back_faces = true
	var h := state.intersect_ray(q)
	_check(not h.is_empty() and h["position"].y > -1.5, "boat hull blocks a ray in the darsena")
	print("Pesquero failures: ", failures)
	quit(1 if failures else 0)
