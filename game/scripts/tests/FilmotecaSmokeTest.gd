extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/FilmotecaSmokeTest.gd
const CHUNK := Vector2i(29, 12)
const FOCUS := Vector3(166, 16, -190)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 19.0, z), Vector3(x, 12, z), mask)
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
	if travelled < start.distance_to(finish) - 0.17 or not landed:
		print("walk end ", player.position, " floor ", landed, " velocity ", player.velocity)
		for i in range(player.get_slide_collision_count()):
			var collision := player.get_slide_collision(i)
			print(" obstacle ", collision.get_collider(), " at ", collision.get_position(), " normal ", collision.get_normal())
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
	wm._near_radius = 300.0
	wm._mid_radius = 300.0
	wm._unload_radius = 380.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	var items := _items()
	_check(items.size() == 2 and items.all(func(item): return item.get("is_building", false)), "complete building and poster panels mount under the building layer")
	var overlay: Node = wm._loaded_chunks[CHUNK].get_node("ZoneOverlay")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible, "F1 hides the building and programme together")
	wm.toggle_layer("buildings")
	_check(overlay._building_root.visible, "F1 restores the whole building")
	var posters := items.filter(func(i: Dictionary) -> bool: return i.get("id", "") == "filmoteca_carteles")
	var variants := ["filmoteca_carteles_programacion", "filmoteca_carteles_archivo"]
	var configured := OS.get_environment("FILMOTECA_CARTEL")
	if configured.is_empty(): configured = variants[0]
	_check(posters.size() == 1 and posters[0].get("asset_id", "") == configured, "selected programme is the only poster variant mounted")
	var all_variants := true
	for id: String in variants:
		var path := WorldDataLoader.resolve_repo_path("assets/biblioteca/local/centro/filmoteca/modelos/" + id + ".glb")
		var doc := GLTFDocument.new()
		var state := GLTFState.new()
		all_variants = all_variants and doc.append_from_file(path, state) == OK and state.get_meshes().size() == 1
	_check(all_variants, "both independent poster GLBs are loadable")
	await _walk(Vector2(150.8,-189.68), Vector2(180.67,-193.28), "Bonifaz cinema-side pavement stays clear")
	await _walk(Vector2(145.8,-192.73), Vector2(186.72,-197.70), "Bonifaz carriageway stays playable")
	var hit := root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(165.1,16.25,-191.8),Vector3(165.1,16.25,-187.8),4))
	_check(not hit.is_empty(), "closed doors have the replacement building collision")
	await _load(Vector3(2500,8,2400))
	_check(not wm._loaded_chunks.has(CHUNK), "filmoteca chunk unloads")
	await _load(FOCUS)
	_check(_items().size() == 2, "building and programme reload once")
	print("FILMOTECA_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/filmoteca")
