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
	# Move the view to the palace independently of the car's physics state.
	w._apply_mode(WorldRoot.ControlMode.MODE_FREEFLY)
	w.camera.focus_on(Vector3(-10428,63,2168),Vector3(-10403,69,2198))
	wm.update_streaming(Vector3(-10428,63,2168),true)
	for i in range(6): await physics_frame
	var ch87: WorldChunk = wm._loaded_chunks.get(Vector2i(8,7))
	var palace: Node = ch87.get_node_or_null("ZoneOverlay/ZoneStaticColliders") if ch87 != null else null
	_check(palace != null and palace.get_child_count() > 0,"palacio custom collision streams in chunk 8,7")
	var p := PhysicsRayQueryParameters3D.create(Vector3(-10428,86,2167),Vector3(-10428,57,2167),4)
	p.hit_back_faces = true
	var ph := state.intersect_ray(p)
	_check(not ph.is_empty() and ph.position.y > 65 and palace != null and ph.collider.get_parent() == palace,"main house roof has installed landmark collision")
	var wall := PhysicsRayQueryParameters3D.create(Vector3(-10412,59.8,2178),Vector3(-10407,59.8,2178),4)
	wall.hit_back_faces = true
	var wh := state.intersect_ray(wall)
	_check(not wh.is_empty() and palace != null and wh.collider.get_parent() == palace,"estate wall blocks street-side ray")
	print("Mortera failures: ", failures)
	quit(1 if failures else 0)
