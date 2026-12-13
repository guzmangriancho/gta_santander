extends SceneTree

## Run from repo root: godot --headless --path game --script res://scripts/tests/PeredaSmokeTest.gd

func _initialize() -> void:
	call_deferred("_test")

func _test() -> void:
	var wm := WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._mid_radius = 550.0
	wm.update_streaming(Vector3(-246, 8, 155), true)
	await physics_frame
	await physics_frame
	var c: WorldChunk = wm._loaded_chunks[Vector2i(28,11)]
	var z: ZoneOverlayRenderer = c.get_node("ZoneOverlay")
	var ss := wm.get_world_3d().direct_space_state
	var before := z.placed_items.size()
	var cases := [[Vector3(-237,40,208), 4, [15.08,15.12], "mirador"], [Vector3(-238.5,32,161),4,[5.5,6.8],"escalera"], [Vector3(-268,30,242),2,[4.13,4.15],"muelle"], [Vector3(-321.4,25,80.8),2,[5.3,5.5],"puente"]]
	var errors := 0
	for row: Array in cases:
		var q := PhysicsRayQueryParameters3D.create(row[0], row[0] - Vector3(0,50,0), row[1])
		q.hit_back_faces = true
		var hit := ss.intersect_ray(q)
		var y: float = hit["position"].y if not hit.is_empty() else -99.0
		var pass_test: bool = row[2][0] <= y and y <= row[2][1]
		print(row[3], ": ", y, " ", pass_test)
		if not pass_test: errors += 1
	# Sample across the actual north garden seam, including between road cells.
	# Only layer 2 counts, so a hit on ground hidden under the strip will fail.
	var tests := [[-335.,50.6,53.],[-305.,46.15,49.5],[-275.,42.5,46.],[-245.,39.5,42.],[-215.,36.6,39.],[-185.,34.,36.]]
	for row: Array in tests:
		var missing := 0
		var max_step := 0.
		var previous := 0.
		for k in range(21):
			var x: float = row[0]
			var z_pos := lerpf(row[1],row[2],float(k)/20.)
			var q := PhysicsRayQueryParameters3D.create(Vector3(x,5.2,z_pos), Vector3(x,3.7,z_pos), 2)
			var hit := ss.intersect_ray(q)
			if hit.is_empty():
				missing += 1
				continue
			var y: float = hit.position.y
			if previous > .0: max_step = maxf(max_step,absf(previous-y))
			previous = y
		var connected := missing == 0 and max_step < .075
		print("Pereda North ", row[0], ": missing=", missing, " largest step=", max_step, " ", connected)
		if not connected: errors += 1
	var ped := PedestrianController.new()
	root.add_child(ped)
	ped.set_active(true)
	ped._walk_toggled = true
	for direction: float in [1.,-1.]:
		var initial_z := 46.1 if direction > 0. else 50.1
		ped.teleport_to(Vector3(-305.,4.16,initial_z), PI if direction > 0. else 0.)
		for frame in range(5): await physics_frame
		var key := InputEventKey.new()
		key.physical_keycode = KEY_W
		key.pressed = true
		Input.parse_input_event(key)
		Input.flush_buffered_events()
		for frame in range(380):
			await physics_frame
			if (ped.position.z-48.1)*direction >= 1.9: break
		var crossed := (ped.position.z-48.1)*direction >= 1.9 and ped.is_on_floor()
		print("Pereda player ", direction, ": ", ped.position, " ", crossed)
		if not crossed: errors += 1
		key = InputEventKey.new()
		key.physical_keycode = KEY_W
		key.pressed = false
		Input.parse_input_event(key)
		Input.flush_buffered_events()
	ped.queue_free()
	# Chunk 28,11 also hosts centro/banco, centro/catedral and centro/plaza_porticada:
	# the overlay aggregates every zone's colliders, so check toggle/reload integrity
	# against the live count instead of the pereda-only 3.
	var colliders_on := z.get_node("ZoneStaticColliders").get_child_count()
	assert(colliders_on >= 3)
	c.set_collisions_enabled(false)
	assert(z.get_node("ZoneStaticColliders").get_child_count() == 0)
	c.set_collisions_enabled(true)
	assert(z.get_node("ZoneStaticColliders").get_child_count() == colliders_on)
	var rr := wm.reload_asset_zones()
	assert(z.get_node("ZoneStaticColliders").get_child_count() == colliders_on and z.placed_items.size() == before)
	print("F5 reload: ",rr," | errors: ",errors)
	quit(errors)
