extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CdisSmokeTest.gd
const NATIVE_CHUNK := Vector2i(27, 12)
const ASSET_CHUNK := Vector2i(27, 11)
const FOCUS := Vector3(-1155, 19, -58)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 27.0, z), Vector3(x, 4.0, z), mask)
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
	wm._near_radius = 345.0
	wm._mid_radius = 345.0
	wm._unload_radius = 380.0
	wm._auto_facade_radius = 0.0
	wm._layer_flags["pois"] = false
	wm._occlusion_enabled = false
	await _load(FOCUS)
	var ch: WorldChunk = wm._loaded_chunks[NATIVE_CHUNK]
	var rows := _items()
	_check(rows.size() == 1 and rows[0]["is_building"], "one exterior replaces the pavilion")
	var faces: Dictionary = ch.ensure_facades_loaded()
	var kept := 0
	var hidden := 0
	for face: Dictionary in faces["faces_list"]:
		if face["building_key"] == FacadeBuilder.clean_key("4127024VP3142E"):
			if int(face["part_index"]) == 3:
				hidden += 1
			else:
				kept += 1
	_check(kept > 0 and hidden == 0, "only the CDIS pavilion has native facades suppressed")
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	_check(ch.has_auto_facades(), "surroundings still get native facades")
	var state := root.world_3d.direct_space_state
	var portal := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-1148.0,18.20,-56.20),Vector3(-1154,18.20,-56.20),4))
	_check(not portal.is_empty() and absf(portal.position.x + 1151.49) < .15, "CDIS portal has a solid facade")
	if not portal.is_empty():
		var item: Dictionary = portal.collider.get_meta("placed_item", {})
		_check(item.get("id", "") == "cdis_pabellon", "inspector gets the pavilion ID from its collider")
	for sample: Array in [[Vector2(-1157,-59),24.06],[Vector2(-1129,-81),34.826]]:
		var v: Vector2 = sample[0]
		var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(v.x,42,v.y),Vector3(v.x,17,v.y),4))
		_check(not hit.is_empty() and absf(hit.position.y - float(sample[1])) < .22, "pavilion and retained chalet rooftops at %s: %s" % [v, hit.get("position")])
	var overlay: ZoneOverlayRenderer = wm._loaded_chunks[ASSET_CHUNK].get_node("ZoneOverlay")
	_check(overlay._building_root.get_children().filter(func(node): return str(node.name).begins_with("MM_cdis_")).size() == 1, "entrance decoration belongs to the full pavilion mesh")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible and not overlay._auto_mm_root.visible and not ch._buildings_mi.visible, "F1 hides the whole pavilion, including entry features")
	wm.toggle_layer("buildings")
	_check(overlay._building_root.visible and ch._buildings_mi.visible, "F1 restores native and custom buildings")
	for route: Array in [[Vector2(-1160,-49.3),Vector2(-1144,-51.7),"Magallanes sidewalk"],[Vector2(-1146.5,-54.5),Vector2(-1150.65,-55.84),"garden approach to the door"]]:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size() == 1, "F5 keeps one pavilion")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(NATIVE_CHUNK) and not wm._loaded_chunks.has(ASSET_CHUNK), "CDIS chunk unloads")
	await _load(FOCUS)
	var reopened: WorldChunk = wm._loaded_chunks[ASSET_CHUNK]
	_check(_items().size() == 1, "pavilion reloads without duplication")
	wm.toggle_layer("buildings")
	_check(not reopened.get_node("ZoneOverlay")._building_root.visible, "F1 still works after streaming reload")
	wm.toggle_layer("buildings")
	print("CDIS_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(ASSET_CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/cdis")
