extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ConsolacionSmokeTest.gd
const CHUNK := Vector2i(27, 11)
const FOCUS := Vector3(-867,28,200)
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

func _walk(start: Vector2, finish: Vector2, description: String, top: float = 58.0) -> void:
	var g := _ray(start.x, start.y, 15) if top > 50.0 else root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(start.x, top, start.y), Vector3(start.x, 4.0, start.y), 15))
	if g.is_empty():
		outcomes.append(Vector2(-1,0))
		printerr(description + ": starting floor not found")
		return
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	var heading := (finish - start).normalized()
	player.teleport_to(g.position, atan2(-heading.x, -heading.y))
	# Normal teleport settles to terrain/road only, below the raised custom floor.
	# Start the descent on the measured layer-4 floor with normal player physics.
	if top < 50.0:
		player._settle_frames = 0
		player.global_position = g.position + Vector3.UP * 0.06
	for i in range(14):
		await physics_frame
	if top < 50.0:
		_check(player.is_on_floor() and absf(player.global_position.y - g.position.y) < 0.12, "descent starts on measured raised floor")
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
	_check(rows.size() == 1 and rows[0]["is_building"], "exactly one Consolacion exterior")
	_check(overlay._building_root.get_children().filter(func(n): return str(n.name).begins_with("MM_consolacion_")).size() == 1, "portada, roofs and fence in one building mesh")
	_check(overlay._surf_root.get_children().is_empty() and overlay._manual_facade_root.get_children().is_empty(), "no new roads, sidewalks or separate facade")
	var target_faces := 0
	for face: Dictionary in ch.ensure_facades_loaded()["faces_list"]:
		if face["building_key"] == FacadeBuilder.clean_key("4324023VP3142C"): target_faces += 1
	_check(target_faces == 0, "all Consolacion source facades suppressed")
	ch.rebuild_auto_facades(wm.auto_facade_system, wm.asset_catalog, {}, wm.get_layer_flags())
	_check(ch.has_auto_facades(), "surrounding original facades render")
	var state := root.world_3d.direct_space_state
	var origin := Vector2(-861.01, 189.44)
	var along := Vector2(1.0, 0.0)
	var inside := Vector2(0.0, -1.0)
	var w := func(u: float,v: float) -> Vector2: return origin + u*along + v*inside
	var stoop := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(w.call(5.0,-0.3).x,31.0,w.call(5.0,-0.3).y),Vector3(w.call(5.0,-0.3).x,26.5,w.call(5.0,-0.3).y),4))
	_check(not stoop.is_empty() and stoop.collider.get_meta("placed_item", {}).get("id", "") == "consolacion_edificio", "door stoop floor inspector ID")
	var atrium_floor := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(w.call(-6.0,-2.0).x,31.0,w.call(-6.0,-2.0).y),Vector3(w.call(-6.0,-2.0).x,26.5,w.call(-6.0,-2.0).y),4))
	_check(not atrium_floor.is_empty() and atrium_floor.collider.get_meta("placed_item", {}).get("id", "") == "consolacion_edificio", "atrium floor inspector ID")
	await _walk(w.call(5.0,3.2),w.call(5.0,-0.4),"sidewalk up the steps to the door")
	await _walk(w.call(5.0,-0.4),w.call(5.0,3.2),"door back down to the sidewalk",31.0)
	await _walk(w.call(-1.6,2.8),w.call(-1.6,-1.4),"sidewalk through the gate into the atrium")
	await _walk(w.call(-1.6,-1.4),w.call(-1.6,2.8),"atrium back out the gate")
	for i in range(outcomes.size()):
		_check(outcomes[i].y == 1 and outcomes[i].x >= (3.43 if i < 2 else 4.03), "access route %d completed" % i)
	outcomes.clear()
	var da: Vector2 = w.call(5.0,-0.6)
	var db: Vector2 = w.call(5.0,-1.4)
	var door := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(da.x,29.8,da.y),Vector3(db.x,29.8,db.y),4))
	_check(not door.is_empty() and door.collider.get_meta("placed_item", {}).get("id", "") == "consolacion_edificio", "door has solid wall and inspector ID")
	wm.toggle_layer("buildings")
	_check(not overlay._building_root.visible and not overlay._auto_mm_root.visible and not ch._buildings_mi.visible, "F1 hides complete Consolacion incl. portico, roofs and fence")
	wm.toggle_layer("buildings")
	_check(ch._buildings_mi.visible and overlay._building_root.visible, "F1 restores both original and custom buildings")
	# Baseline differs only by disabling the Consolacion collider. Native buffers stay unchanged.
	await _routes()
	var placed := outcomes.duplicate()
	outcomes.clear()
	var target_body: StaticBody3D
	for body: Node in overlay._collision_root.get_children():
		if body.get_meta("placed_item", {}).get("id", "") == "consolacion_edificio": target_body = body
	_check(target_body != null, "Consolacion-only collider isolated for baseline")
	if target_body != null: target_body.collision_layer = 0
	await physics_frame
	await _routes()
	_check(outcomes.size() == 8 and placed.size() == 8, "four routes tested in both directions")
	for i in range(4):
		_check(placed[i].y == 1 and placed[i].x > 29.3, "native sidewalk segment %d completed" % i)
	for i in range(outcomes.size()):
		_check(absf(outcomes[i].x - placed[i].x) < .06 and outcomes[i].y == placed[i].y, "native route %d unchanged with Consolacion" % i)
	if target_body != null: target_body.collision_layer = 4
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size() == 1, "F5 keeps one Consolacion without duplication")
	await _load(Vector3(2500, 8, 2400))
	_check(not wm._loaded_chunks.has(CHUNK), "Consolacion chunk unloads")
	await _load(FOCUS)
	_check(_items().size() == 1, "streaming restores one Consolacion")
	wm.toggle_layer("buildings")
	var reopened: WorldChunk = wm._loaded_chunks[CHUNK]
	_check(not reopened._buildings_mi.visible and not reopened.get_node("ZoneOverlay")._building_root.visible, "F1 removes Consolacion after streaming reload")
	wm.toggle_layer("buildings")
	print("Consolacion_RESULT failures=", failures)
	quit(0 if failures == 0 else 1)

func _routes() -> void:
	var origin := Vector2(-861.01, 189.44)
	var d := Vector2(1.0, 0.0)
	var e := Vector2(0.0, -1.0)
	var w := func(u: float,v: float) -> Vector2: return origin + u*d + v*e
	for route: Array in [
		[w.call(-14.0,2.6),w.call(16.0,2.6),"church pavement of Calle Alta"],
		[w.call(-14.0,11.0),w.call(16.0,11.0),"opposite pavement of Calle Alta"],
		[w.call(-14.0,2.0),w.call(-14.0,11.5),"Calle Alta crossing west"],
		[w.call(14.0,2.0),w.call(14.0,11.5),"Calle Alta crossing east"],
	]:
		await _walk(route[0], route[1], route[2] + " forward")
		await _walk(route[1], route[0], route[2] + " back")

func _items() -> Array[Dictionary]:
	var ch: WorldChunk = wm._loaded_chunks.get(CHUNK)
	if ch == null: return []
	return ch.get_placed_zone_items().filter(func(item: Dictionary) -> bool: return item.get("zone", "") == "centro/consolacion")
