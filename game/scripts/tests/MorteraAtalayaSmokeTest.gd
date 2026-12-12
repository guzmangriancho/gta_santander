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
	var center := Vector3(-10284.9, 69.5, 1661.8)
	w.camera.focus_on(center, center + Vector3(1, 3, 12))
	w.set_process(false)
	w._world_mgr.update_streaming(center, true)
	for _i in range(8):
		await physics_frame
	var ch: WorldChunk = w._world_mgr._loaded_chunks.get(Vector2i(8, 8))
	var overlay: Node = ch.get_node_or_null("ZoneOverlay/ZoneStaticColliders") if ch != null else null
	_check(overlay != null, "Atalaya neighborhood loads its mapped park overlay")
	var state := w.get_world_3d().direct_space_state
	var floor_ray := PhysicsRayQueryParameters3D.create(Vector3(-10281.5, 73, 1663.0), Vector3(-10281.5, 64, 1663.0), 2)
	floor_ray.hit_back_faces = true
	var hit := state.intersect_ray(floor_ray)
	_check(not hit.is_empty() and overlay != null and hit.collider.get_parent() == overlay, "rubber pad sits over the original park mesh")
	var deck_ray := PhysicsRayQueryParameters3D.create(Vector3(-10287.1, 75, 1661.8), Vector3(-10287.1, 66, 1661.8), 2)
	deck_ray.hit_back_faces = true
	hit = state.intersect_ray(deck_ray)
	_check(not hit.is_empty() and hit.position.y > 69.4, "play tower deck has collision")
	print("Mortera Atalaya failures: ", failures)
	quit(1 if failures else 0)
