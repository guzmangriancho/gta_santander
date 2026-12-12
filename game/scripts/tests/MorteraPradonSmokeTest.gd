extends SceneTree

var failures := 0

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, label: String) -> void:
	print("PASS " if ok else "FAIL ", label)
	if not ok:
		failures += 1

func _test() -> void:
	var w: WorldRoot = load("res://scenes/world/WorldRoot.tscn").instantiate()
	root.add_child(w)
	w._apply_mode(WorldRoot.ControlMode.MODE_FREEFLY)
	var center := Vector3(-10061, 53, 2027)
	w.camera.focus_on(center, center + Vector3(1, 3, 12))
	w.set_process(false)
	w._world_mgr.update_streaming(center, true)
	for _i in range(8):
		await physics_frame
	var ch: WorldChunk = w._world_mgr._loaded_chunks.get(Vector2i(9, 7))
	var overlay: Node = ch.get_node_or_null("ZoneOverlay/ZoneStaticColliders") if ch != null else null
	_check(overlay != null, "Pradon park loads its overlay")
	var state := w.get_world_3d().direct_space_state
	var pad := PhysicsRayQueryParameters3D.create(Vector3(-10063.3, 58, 2009.1), Vector3(-10063.3, 48, 2009.1), 2)
	pad.hit_back_faces = true
	var hit := state.intersect_ray(pad)
	_check(not hit.is_empty() and overlay != null and hit.collider.get_parent() == overlay, "2023 playground rubber pad collides")
	var roof := PhysicsRayQueryParameters3D.create(Vector3(-10005, 62, 2007), Vector3(-10005, 48, 2007), 2)
	roof.hit_back_faces = true
	hit = state.intersect_ray(roof)
	_check(not hit.is_empty() and hit.position.y > 55.0, "cubierta roof blocks a ray over the gravel pad")
	print("Mortera Pradon failures: ", failures)
	quit(1 if failures else 0)
