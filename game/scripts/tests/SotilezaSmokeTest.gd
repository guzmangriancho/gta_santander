extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/SotilezaSmokeTest.gd
const HOME := Vector2i(27,11)
const FOCUS := Vector3(-759,13,227)
var wm: WorldManager
var fails := 0

func _initialize() -> void:
	call_deferred("_run")

func _check(ok: bool, label: String) -> void:
	if not ok: fails += 1
	print("PASS " if ok else "FAIL ", label)

func _load(where: Vector3) -> void:
	wm.update_streaming(where,true)
	for i in range(10): await physics_frame

func _route(points: PackedVector3Array, label: String) -> Vector3:
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player._walk_toggled = true
	var first := points[0]
	var state := root.world_3d.direct_space_state
	var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(first + Vector3.UP*4,first - Vector3.UP*8,1))
	if hit.is_empty():
		player.queue_free()
		print("MISS starting native road: ", first)
		return Vector3.ZERO
	player.teleport_to(hit.position, 0)
	for k in range(10): await physics_frame
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var reached := 0
	var frames := 0
	for i in range(1, points.size()):
		var dest := Vector2(points[i].x,points[i].z)
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*160)+100
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .26:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position, " v ", player.velocity)
			for j in range(player.get_slide_collision_count()):
				var col := player.get_slide_collision(j)
				print("  obstacle ",col.get_collider(), " ",col.get_position(), " ",col.get_normal())
			break
	key = InputEventKey.new()
	key.physical_keycode = KEY_W
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames)
	player.queue_free()
	await physics_frame
	return Vector3(reached,1 if on_floor else 0,frames)

func _run() -> void:
	wm = WorldManager.new()
	root.add_child(wm)
	var path := WorldDataLoader.resolve_repo_path("data/processed/world")
	wm.initialize(path)
	wm._near_radius = 230
	wm._mid_radius = 230
	wm._unload_radius = 300
	wm._auto_facade_radius = 0
	await _load(FOCUS)
	var points := PackedVector3Array()
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path.path_join("chunks/c_27_11/road_graph.json")))
	var offset := Vector3(data.chunk_center_world_xz[0],0,data.chunk_center_world_xz[1])
	for edge: Dictionary in data.edges:
		if edge.osm_id == "4336984":
			for p: Array in edge.spline_points_local: points.append(Vector3(p[0],p[1],p[2])+offset)
	_check(points.size() == 50,"native road graph loaded")
	var uphill := points.duplicate()
	uphill.reverse()
	var d := await _route(points,"Calle Alta to Cádiz")
	var u := await _route(uphill,"Cádiz to Calle Alta")
	_check(d.x == 49 and d.y == 1 and u.x == 49 and u.y == 1, "both native connections playable")
	if OS.get_cmdline_user_args().has("baseline"):
		print("SOTILEZA_BASELINE failures=",fails)
		quit(0 if fails == 0 else 1)
		return
	var ch: WorldChunk = wm._loaded_chunks[HOME]
	var ov: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	var models := ov._building_root.get_children().filter(func(n):return str(n.name).begins_with("MM_sotileza_"))
	_check(models.size()==2 and _items().size()==2,"one wall and one sculpture")
	_check(ov._surf_root.get_children().is_empty() and ov._manual_facade_root.get_children().is_empty(),"no separate facade or street surfacing")
	var state := root.world_3d.direct_space_state
	var mast := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-793.5,10,243.9),Vector3(-793.5,10,242.0),4))
	_check(not mast.is_empty() and mast.collider.get_meta("placed_item",{}).get("id","")=="sotileza_mastil","mast collider and inspector ID")
	var wall := state.intersect_ray(PhysicsRayQueryParameters3D.create(Vector3(-753.36,10.3,239.2),Vector3(-753.36,10.3,237.2),4))
	_check(not wall.is_empty() and wall.collider.get_meta("placed_item",{}).get("id","")=="sotileza_paredon","retaining wall collider and inspector ID")
	for body:Node in ov._collision_root.get_children():
		if str(body.get_meta("placed_item",{}).get("id","")).begins_with("sotileza_"):
			body.collision_layer=0
	await physics_frame
	var nd := await _route(points,"Calle Alta to Cádiz (control)")
	var nu := await _route(uphill,"Cádiz to Calle Alta (control)")
	_check(d==nd and u==nu,"native ramp traversal matches control in both directions")
	wm.toggle_layer("buildings")
	_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides wall and mast with native buildings")
	wm.toggle_layer("buildings")
	_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores both")
	wm.reload_asset_zones()
	await physics_frame
	_check(_items().size()==2,"F5 keeps exactly two objects")
	await _load(Vector3(1800,10,1500))
	_check(not wm._loaded_chunks.has(HOME),"Sotileza unloads")
	await _load(FOCUS)
	_check(_items().size()==2,"streaming restores exactly two objects")
	print("SOTILEZA_RESULT failures=",fails)
	quit(0 if fails == 0 else 1)

func _items() -> Array[Dictionary]:
	var ch:WorldChunk=wm._loaded_chunks.get(HOME)
	if ch==null:return []
	return ch.get_placed_zone_items().filter(func(item:Dictionary)->bool:return item.get("zone","")=="centro/sotileza")
