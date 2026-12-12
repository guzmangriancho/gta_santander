extends SceneTree
## godot --headless --path game --script res://scripts/tests/PalacioDeDeportesSmokeTest.gd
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
	var wm: WorldManager = w._world_mgr
	wm._near_radius = 600.0
	wm._mid_radius = 650.0
	w._apply_mode(WorldRoot.ControlMode.MODE_FREEFLY)
	w.camera.focus_on(Vector3(445,15,-1495),Vector3(515,18,-1510))
	wm.update_streaming(Vector3(445,15,-1495), true)
	for i in range(8):
		await physics_frame
	var ch: WorldChunk = wm._loaded_chunks.get(Vector2i(30,14))
	var overlay: Node = ch.get_node_or_null("ZoneOverlay/ZoneStaticColliders") if ch != null else null
	_check(overlay != null and overlay.get_child_count() > 0, "landmark collision overlay streams in chunk 30,14")
	var state := w.get_world_3d().direct_space_state
	var crown := PhysicsRayQueryParameters3D.create(Vector3(449,45,-1495.8),Vector3(449,8,-1495.8),4)
	crown.hit_back_faces = true
	var hit := state.intersect_ray(crown)
	_check(not hit.is_empty() and hit.position.y > 28 and overlay != null and hit.collider.get_parent() == overlay, "crown ray hits custom roof, not fallback extrusion")
	var facade := PhysicsRayQueryParameters3D.create(Vector3(495,12,-1496),Vector3(475,12,-1496),4)
	facade.hit_back_faces = true
	hit = state.intersect_ray(facade)
	_check(not hit.is_empty() and overlay != null and hit.collider.get_parent() == overlay, "glazed perimeter has its own collider")
	var plaza := PhysicsRayQueryParameters3D.create(Vector3(502,25,-1498),Vector3(502,5,-1498),4)
	plaza.hit_back_faces = true
	_check(state.intersect_ray(plaza).is_empty(), "no stale box over open plaza")
	# The mouth is centered on the southwestern tip, not the former northwest flank.
	var outside := Vector3(351.5,12.0,-1475.5)
	var inside := Vector3(378.0,12.0,-1480.4)
	var mouth := PhysicsRayQueryParameters3D.create(outside,inside,4)
	mouth.hit_back_faces = true
	hit = state.intersect_ray(mouth)
	_check(not hit.is_empty() and hit.position.x > 371.0 and hit.position.x < 375.0 and abs(hit.position.z + 1479.4) < 1.5, "tail approach stays clear until the recessed glass")
	var apron := PhysicsRayQueryParameters3D.create(Vector3(369,13,-1478.7),Vector3(369,9,-1478.7),4)
	apron.hit_back_faces = true
	hit = state.intersect_ray(apron)
	_check(not hit.is_empty() and hit.position.y > 10.0 and hit.position.y < 11.1, "restored apron provides a collision surface below the arch")
	print("Palacio de Deportes failures: ",failures)
	quit(1 if failures else 0)
