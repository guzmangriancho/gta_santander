extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PorticadaTraversalTest.gd
const FOCUS := Vector3(-419, 7, -23)
const CHUNKS := [Vector2i(28,11), Vector2i(28,12), Vector2i(29,12), Vector2i(30,12), Vector2i(29,11)]
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 7.3, z), Vector3(x, 2, z), mask)
	return root.world_3d.direct_space_state.intersect_ray(query)

func _load(at: Vector3) -> void:
	wm.update_streaming(at, true)
	for i in range(10):
		await physics_frame

func _walk(start: Vector2, finish: Vector2, description: String) -> void:
	var g := _ray(start.x, start.y, 15)
	if g.is_empty():
		_check(false, description + ": starting floor not found")
		return
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	var heading := (finish - start).normalized()
	player.teleport_to(g.position, atan2(-heading.x, -heading.y))
	for i in range(10):
		await physics_frame
	player._walk_toggled = true
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var ticks := int(ceilf(start.distance_to(finish) / PedestrianController.WALK_SPEED_MS * 124.0)) + 300
	var travelled := 0.0
	for i in range(ticks):
		await physics_frame
		var p := Vector2(player.position.x, player.position.z)
		travelled = (p - start).dot(heading)
		if travelled >= start.distance_to(finish) - 0.17:
			break
	var landed := player.is_on_floor()
	if travelled < start.distance_to(finish) - 0.17:
		print("floor normal: ", player.get_floor_normal(), " motion: ", player.get_last_motion(), " ground: ", _ray(player.position.x,player.position.z,15))
	if travelled < start.distance_to(finish) - 0.17 or not landed:
		print("walk end ", player.position, " floor ", landed, " velocity ", player.velocity)
		for i in range(player.get_slide_collision_count()):
			var collision := player.get_slide_collision(i)
			var col := collision.get_collider()
			print(" obstacle ", col, " at ", collision.get_position(), " normal ", collision.get_normal(), " path ", col.get_path() if col else "?", " layer ", col.collision_layer if col else -1)
	var key_up := InputEventKey.new()
	key_up.physical_keycode = KEY_W
	key_up.pressed = false
	Input.parse_input_event(key_up)
	Input.flush_buffered_events()
	player.queue_free()
	await physics_frame
	_check(travelled >= start.distance_to(finish) - 0.30 and landed, "%s (%.1f / %.1f m)" % [description, travelled, start.distance_to(finish)])

func _test() -> void:
	wm = WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius = 290.0
	wm._mid_radius = 290.0
	wm._unload_radius = 360.0
	wm._auto_facade_radius = 0.0
	wm._occlusion_enabled = false
	await _load(FOCUS)
	var streets := [
		[Vector2(-431, -24.56), Vector2(-453, -22.07), "Juan de Herrera"],
		[Vector2(-397, -28.68), Vector2(-371, -30.64), "Plaza del Príncipe"],
	]
	for route in streets:
		await _walk(route[0], route[1], route[2] + " outward")
		await _walk(route[1], route[0], route[2] + " inward")
	var bays := [
		[Vector2(-434.1, -10.94), Vector2(-440.5, -10.4), "west small arch at z=-10.6"],
		[Vector2(-435.5035, -24.4674), Vector2(-440.4803, -23.9857), "west small arch beside main passage"],
	]
	for bay in bays:
		await _walk(bay[0], bay[1], bay[2] + " from plaza")
		await _walk(bay[1], bay[0], bay[2] + " back to plaza")
	var gallery_south := Vector2(-438.5, 2.0)
	var gallery_north := Vector2(-440.1, -18.0)
	await _walk(gallery_south, gallery_north, "west gallery northbound")
	await _walk(gallery_north, gallery_south, "west gallery southbound")
	# Each right-flank opening admits a head-height ray to a recessed rear wall,
	# but the wall stops that ray before it can cross the building.
	for mouth: Vector2 in [Vector2(-438.328, -28.732), Vector2(-438.763, -33.228), Vector2(-439.198, -37.724)]:
		var direction := Vector3(-0.995, 0, 0.096)
		var start := Vector3(mouth.x, 6.8, mouth.y) - direction * 0.4
		var query := PhysicsRayQueryParameters3D.create(start, start + direction * 7.0, 4)
		query.hit_back_faces = true
		var hit := root.world_3d.direct_space_state.intersect_ray(query)
		var depth := start.distance_to(hit.position) - 0.4 if not hit.is_empty() else 0.0
		_check(depth >= 4.4 and depth <= 4.8, "right-flank bay at z=%.1f ends at %.2f m" % [mouth.y, depth])
	for mouth: Vector2 in [Vector2(-438.328, -28.732), Vector2(-438.763, -33.228), Vector2(-439.147, -37.2)]:
		var direction := Vector2(-0.995, 0.096)
		var outside := mouth - direction * 1.6
		var inside := mouth + direction * 3.4
		await _walk(outside, inside, "right bay %.1f from plaza" % mouth.y)
		await _walk(inside, outside, "right bay %.1f back to plaza" % mouth.y)
	var overlay: Node = wm._loaded_chunks[Vector2i(28,11)].get_node("ZoneOverlay")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible,"F1 hides the architectural meshes")
	wm.toggle_layer("buildings")
	_check(overlay._building_root.visible,"F1 restores the architectural meshes")
	print("PORTICADA_RESULT failures=", failures)
	quit(0 if failures==0 else 1)
