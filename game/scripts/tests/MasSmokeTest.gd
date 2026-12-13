extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MasSmokeTest.gd
const NATIVE_CHUNK := Vector2i(27, 12)
const ASSET_CHUNK := Vector2i(27, 11)
const FOCUS := Vector3(-915, 12, -55)
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 18.0, z), Vector3(x, 4.0, z), mask)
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
	var custom_ch: WorldChunk = wm._loaded_chunks[ASSET_CHUNK]
	var rows := _items()
	_check(rows.size() == 2 and rows.any(func(i): return i.get("id", "") == "mas_edificio"), "one MAS building and one reusable sign")
	var sign: Array[Dictionary] = rows.filter(func(i): return i.get("id", "") == "mas_cartel")
	if sign.size() == 1:
		var p: Vector3 = sign[0]["pos"]
		_check(p.distance_to(Vector3(-900.38, 10.55, -30.88)) < .10 and sign[0]["is_building"], "sign is fixed to the Rubio facade and follows the building layer")
	else:
		_check(false, "sign missing or duplicated")
	var faces: Dictionary = ch.ensure_facades_loaded()
	var face_parts: Dictionary = {}
	for face: Dictionary in faces["faces_list"]:
		if face["building_key"] == FacadeBuilder.clean_key("4427024VP3142E"):
			face_parts[int(face["part_index"])] = true
	_check(face_parts.has(0) and face_parts.has(2) and face_parts.has(4), "municipal library, Menendez Pelayo library and retained link still provide facade faces")
	_check(not face_parts.has(5) and not face_parts.has(6) and not face_parts.has(7), "native MAS auto and manual facades are suppressed by exact part ID")
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	_check(ch.has_auto_facades(), "auto facades enabled on the surrounding buildings")
	var state := root.world_3d.direct_space_state
	var rubio := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-904.55, 10.3, -29), Vector3(-904.55, 10.3, -33), 4))
	_check(not rubio.is_empty() and absf(rubio.position.z + 31.07) < .06, "Rubio portal is solid at the building line")
	var garden := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-916, 15.6, -38), Vector3(-910, 15.6, -38), 4))
	_check(not garden.is_empty() and garden.position.x > -914.2 and garden.position.x < -912.8, "garden portal glazing collision follows the portico setback")
	for sample: Array in [[Vector2(-907.15,-51),24.21],[Vector2(-926.4,-64.4),19.965],[Vector2(-914.5,-75.8),30.925],[Vector2(-935.9,-98.55),25.795],[Vector2(-918.6,-97.9),29.554]]:
		var v: Vector2 = sample[0]
		var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(v.x,34,v.y),Vector3(v.x,16,v.y),4))
		_check(not hit.is_empty() and absf(hit.position.y - float(sample[1])) < .07, "roof/retained native volume at %s: %s" % [v, hit.get("position")])
	var overlay: ZoneOverlayRenderer = custom_ch.get_node("ZoneOverlay")
	var native_overlay: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	_check(overlay._building_root.get_children().filter(func(node): return str(node.name).begins_with("MM_mas_")).size() == 2, "both MAS meshes are under the same building toggle")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible and not native_overlay._auto_mm_root.visible and not native_overlay._auto_surf_root.visible and not ch._buildings_mi.visible, "F1 hides MAS, sign and surrounding facades")
	wm.toggle_layer("buildings")
	_check(overlay._building_root.visible and ch._buildings_mi.visible, "F1 restores both native and custom buildings")
	for route: Array in [[Vector2(-912,-25),Vector2(-900,-25),"Rubio frontage"],[Vector2(-920.36,-28),Vector2(-920.51,-34.7),"garden side approach"]]:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")
	# F5 uses this same reload path. The new overlays must not duplicate either item.
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size() == 2, "F5 hot reload keeps one MAS building and one sign")
	var front_wall := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-900.8,10.4,-28),Vector3(-900.8,10.4,-33),4))
	if not front_wall.is_empty():
		var hit_data := wm.identify_world_hit(front_wall.position, front_wall.normal, str(front_wall.collider.name))
		_check(hit_data.get("placed_item", {}).get("id", "") == "mas_cartel", "inspector identifies sign at its wall location")
	else:
		_check(false, "inspection ray did not hit the Rubio wall")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(NATIVE_CHUNK) and not wm._loaded_chunks.has(ASSET_CHUNK), "MAS chunk unloads")
	await _load(FOCUS)
	var reopened: WorldChunk = wm._loaded_chunks[ASSET_CHUNK]
	_check(_items().size() == 2, "MAS reloads without duplication")
	wm.toggle_layer("buildings")
	_check(not reopened.get_node("ZoneOverlay")._building_root.visible, "F1 still works after streaming reload")
	wm.toggle_layer("buildings")
	print("MAS_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(ASSET_CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/mas")
