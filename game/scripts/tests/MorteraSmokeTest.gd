extends SceneTree
## godot --headless --path game --script res://scripts/tests/MorteraSmokeTest.gd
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
	w._car.global_position = Vector3(-10420, 70, 1784)
	wm.update_streaming(Vector3(-10420, 70, 1784), true)
	for i in range(10): await physics_frame
	wm.update_streaming(Vector3(-10420, 70, 1784), true)
	for i in range(4): await physics_frame
	var ch88: WorldChunk = wm._loaded_chunks.get(Vector2i(8, 8))
	_check(ch88 != null and ch88.has_node("ZoneOverlay"), "chunk 8,8 streams with a zone overlay")
	if ch88 != null and ch88.has_node("ZoneOverlay"):
		_check(ch88.get_node("ZoneOverlay/ZoneStaticColliders").get_child_count() >= 1, "iglesia zone colliders present")
	# Church nave: a ray down over the nave hits the landmark collider high (not the ground).
	var q := PhysicsRayQueryParameters3D.create(Vector3(-10418, 95, 1784), Vector3(-10418, 60, 1784), 4)
	q.hit_back_faces = true
	var h := state.intersect_ray(q)
	_check(not h.is_empty() and h["position"].y > 74.0, "iglesia roof/body blocks a ray over the nave")
	# Tower top: collider reaches above the nave (tower at world x -10430, z 1786).
	var q2 := PhysicsRayQueryParameters3D.create(Vector3(-10430.4, 95, 1785.9), Vector3(-10430.4, 60, 1785.9), 4)
	q2.hit_back_faces = true
	var h2 := state.intersect_ray(q2)
	_check(not h2.is_empty() and h2["position"].y > 80.0, "tower collider rises above the nave roof")
	print("Mortera failures: ", failures)
	quit(1 if failures else 0)
