extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasycSmokeTest.gd
const CHUNK := Vector2i(27, 11)
const FOCUS := Vector3(-1015,31,246)
var outcomes: Array[Vector2] = []
var failures := 0
var wm: WorldManager

func _initialize() -> void:
	call_deferred("_test")

func _check(ok: bool, what: String) -> void:
	if not ok:
		failures += 1
	print("PASS " if ok else "FAIL ", what)

func _ray(x: float, z: float, mask: int) -> Dictionary:
	var query := PhysicsRayQueryParameters3D.create(Vector3(x, 58.0, z), Vector3(x, 4.0, z), mask)
	return root.world_3d.direct_space_state.intersect_ray(query)

func _load(at: Vector3) -> void:
	wm.update_streaming(at, true)
	for i in range(10):
		await physics_frame

func _walk(start: Vector2, finish: Vector2, description: String) -> void:
	var g := _ray(start.x, start.y, 15)
	if g.is_empty():
		outcomes.append(Vector2(-1,0))
		printerr(description + ": starting floor not found")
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
	outcomes.append(Vector2(travelled, 1 if landed else 0))
	print("ROUTE ", description, " ", travelled, " / ", start.distance_to(finish), " m, floor=", landed)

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
	var ch: WorldChunk = wm._loaded_chunks[CHUNK]
	var overlay: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	var rows := _items()
	_check(rows.size() == 1 and rows[0]["is_building"], "exactly one Parlamento exterior")
	_check(overlay._building_root.get_children().filter(func(n): return str(n.name).begins_with("MM_parlamento_")).size() == 1, "arcades, roof and inscription in one building mesh")
	_check(overlay._surf_root.get_children().is_empty() and overlay._manual_facade_root.get_children().is_empty(), "no new roads, sidewalks or separate facade")
	var target_faces := 0
	for face: Dictionary in ch.ensure_facades_loaded()["faces_list"]:
		if face["building_key"] == FacadeBuilder.clean_key("4324017VP3142C"): target_faces += 1
	_check(target_faces == 0, "all Parlamento source facades suppressed")
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	_check(ch.has_auto_facades(), "surrounding original facades render")
	var state := root.world_3d.direct_space_state
	var origin := Vector2(-1021.3585, 219.154)
	var along := Vector2(41.351,-8.39).normalized()
	var inside := Vector2(-along.y, along.x)
	var gap := (21.10 + 19.18) / 9.0
	var entry: Array[Vector2] = []
	for bay in range(9):
		var u := -19.18 + (bay + 0.5) * gap
		var a: Vector2 = origin + u * along - 0.78 * inside
		var b: Vector2 = origin + u * along + 2.65 * inside
		entry.append(a)
		var test := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(b.x,33.0,b.y),Vector3(b.x,30.0,b.y),4))
		_check(not test.is_empty() and test.collider.get_meta("placed_item", {}).get("id", "") == "parlamento_edificio", "gallery floor inspector ID bay %d" % bay)
		await _walk(a,b,"Calle Alta into bay %d" % bay)
		await _walk(b,a,"bay %d out to Calle Alta" % bay)
	var g0 := origin - 16.8 * along + 2.54 * inside
	var g1 := origin + 18.6 * along + 2.54 * inside
	await _walk(g0,g1,"inside arcade west to east")
	await _walk(g1,g0,"inside arcade east to west")
	for i in range(outcomes.size()):
		_check(outcomes[i].y == 1 and outcomes[i].x > (3.24 if i<18 else 35.20), "gallery route %d completed" % i)
	outcomes.clear()
	var a := origin + 2.54 * inside
	var b := origin + 5.25 * inside
	var door := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(a.x,32.4,a.y),Vector3(b.x,32.4,b.y),4))
	_check(not door.is_empty() and door.collider.get_meta("placed_item", {}).get("id", "") == "parlamento_edificio", "inner door has solid wall and inspector ID")
	var pillar := origin + (-19.18+4.0*gap) * along
	var pa := pillar - .78 * inside
	var pb := pillar + 1.1 * inside
	var block := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(pa.x,32.4,pa.y),Vector3(pb.x,32.4,pb.y),4))
	_check(not block.is_empty() and block.collider.get_meta("placed_item", {}).get("id", "") == "parlamento_edificio", "arcade pier has solid inspector ID")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible and not overlay._auto_mm_root.visible and not ch._buildings_mi.visible, "F1 hides complete Parlamento incl. arcades, roof and flags")
	wm.toggle_layer("buildings")
	_check(ch._buildings_mi.visible and overlay._building_root.visible, "F1 restores both original and custom buildings")
	# Baseline differs only by disabling the Parlamento collider. Native buffers stay unchanged.
	await _routes()
	var placed := outcomes.duplicate()
	outcomes.clear()
	var target_body: StaticBody3D
	for body: Node in overlay._collision_root.get_children():
		if body.get_meta("placed_item", {}).get("id", "") == "parlamento_edificio": target_body = body
	_check(target_body != null, "Parlamento-only collider isolated for baseline")
	if target_body != null: target_body.collision_layer = 0
	await physics_frame
	await _routes()
	_check(outcomes.size() == 12 and placed.size() == 12, "six routes tested in both directions")
	for i in range(4):
		_check(placed[i].y == 1 and placed[i].x > 13.5, "native sidewalk segment %d completed" % i)
	for i in range(outcomes.size()):
		_check(absf(outcomes[i].x - placed[i].x) < .06 and outcomes[i].y == placed[i].y, "native route %d unchanged with Parlamento" % i)
	if target_body != null: target_body.collision_layer = 4
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size() == 1, "F5 keeps one Parlamento without duplication")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(CHUNK), "Parlamento chunk unloads")
	await _load(FOCUS)
	_check(_items().size() == 1, "streaming restores one Parlamento")
	wm.toggle_layer("buildings")
	var reopened: WorldChunk = wm._loaded_chunks[CHUNK]
	_check(not reopened._buildings_mi.visible and not reopened.get_node("ZoneOverlay")._building_root.visible, "F1 removes Parlamento after streaming reload")
	wm.toggle_layer("buildings")
	print("Parlamento_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _routes() -> void:
	var origin := Vector2(-1021.3585, 219.154)
	var d := Vector2(41.351,-8.39).normalized()
	var e := Vector2(-d.y,d.x)
	var w := func(u: float,v: float) -> Vector2: return origin + u*d + v*e
	for route: Array in [
		[w.call(-17.1,-1.40),w.call(18.6,-1.40),"south pavement of Calle Alta"],
		[w.call(-17.1,-11.75),w.call(-1.4,-11.75),"north pavement of Calle Alta"],
		[w.call(-22.4,8.6),w.call(-20.8,50.0),"native west alley"],
		[w.call(26,25),w.call(26,53),"east parking lane"],
		[w.call(-17,-11.9),w.call(-17,-.85),"Calle Alta crossing at west"],
		[w.call(18,-1.15),w.call(18,-12.04),"Calle Alta crossing at east"],
	]:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/parlamento")
