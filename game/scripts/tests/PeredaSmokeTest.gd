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
