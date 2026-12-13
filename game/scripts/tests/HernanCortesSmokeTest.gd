extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/HernanCortesSmokeTest.gd
const FOCUS := Vector3(25, 6, -92.5)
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
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 12.0, z), Vector3(x, 2, z), mask)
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
	wm._near_radius = 770.0
	wm._mid_radius = 770.0
	wm._unload_radius = 850.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	_check(_present(), "only the three furniture groups are placed across the five examined chunks")
	var modules := wm.asset_catalog.get_model_ids_by_prefix("bajo_comercial_")
	var complete := modules.size() == 24
	for id in modules:
		complete = complete and wm.asset_catalog.get_model_mesh(id, false) != null
	_check(complete, "all 24 independent shopfront modules load from the catalog")
	wm.toggle_layer("buildings")
	_check(_present(), "F1 cannot leave behind a Hernán facade or ground overlay")
	wm.toggle_layer("buildings")
	await _walk(Vector2(-331,-48.8), Vector2(-271,-55.4), "San José approach on the original road")
	await _walk(Vector2(-250,-58.3), Vector2(-205,-64.4), "west chunk seam and Bailén crossing")
	await _walk(Vector2(-219,-63.4), Vector2(-160,-70.1), "Marcelino Sanz de Sautuola and west X chunk seam")
	await _walk(Vector2(-147,-71.85), Vector2(-77,-81.63), "Pombo north pedestrian spine")
	await _walk(Vector2(-71,-82.45), Vector2(-17,-88.25), "Cañadío passage connection")
	await _walk(Vector2(-17,-88.16), Vector2(48,-94.72), "Pancho Cossío and Eduardo Benot crossings")
	await _walk(Vector2(92,-100.0), Vector2(156,-107.64), "Lope de Vega crossing")
	await _walk(Vector2(202,-113.19), Vector2(248,-118.85), "La Gándara crossing")
	await _walk(Vector2(286,-123.7), Vector2(360,-132.9), "east chunk seam and original Puertochico roadway")
	await _walk(Vector2(334,-126.4), Vector2(350,-128.45), "Puertochico café sidewalk behind bollards")
	_check(_placed(Vector2i(28,11),"centro/mercado_este") == 1 and _placed(Vector2i(29,11),"centro/casa_pombo") == 1, "Mercado del Este and Casa Pombo stay mounted independently")
	await _load(Vector3(2500,8,2400))
	var unloaded := true
	for cid: Vector2i in CHUNKS:
		unloaded = unloaded and not wm._loaded_chunks.has(cid)
	_check(unloaded, "all touched chunks unload")
	await _load(FOCUS)
	_check(_present(), "reload restores only the furniture, without old overlay meshes")
	print("HERNAN_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _placed(cid: Vector2i, zone_id: String) -> int:
	var ch: WorldChunk = wm._loaded_chunks.get(cid)
	if ch == null: return 0
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == zone_id).size()

func _present() -> bool:
	var found := {}
	for cid: Vector2i in CHUNKS:
		var ch: WorldChunk = wm._loaded_chunks.get(cid)
		if ch == null: return false
		for item in ch.get_placed_zone_items():
			if item.get("zone", "") != "centro/hernan_cortes": continue
			var id := str(item.get("id", ""))
			if not id.ends_with("_mobiliario") or not str(item.get("collision_asset_id", "")).is_empty() or found.has(id):
				return false
			found[id] = true
	return found.size() == 3
