extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MolinucosSmokeTest.gd
const HOME := Vector2i(32,16)
const FOCUS := Vector3(1337,8,-2406)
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

func _route(points: PackedVector3Array, label: String) -> Vector4:
	var player := PedestrianController.new()
	root.add_child(player)
	player.set_active(true)
	player._walk_toggled = true
	var first := points[0]
	var state := root.world_3d.direct_space_state
	var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(first + Vector3.UP*1.5,first - Vector3.UP*3,7))
	if hit.is_empty():
		player.queue_free()
		print("MISS starting surface: ", first)
		return Vector4.ZERO
	player.position = (hit.position as Vector3) + Vector3.UP*.043
	for k in range(10): await physics_frame
	var key := InputEventKey.new()
	key.physical_keycode = KEY_W
	key.pressed = true
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	var reached := 0
	var jumps := 0
	var stalled := 0
	var last := player.position
	var frames := 0
	for i in range(1, points.size()):
		var dest := Vector2(points[i].x,points[i].z)
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*190)+180
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .23:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if Vector2(player.position.x-last.x,player.position.z-last.z).length() < .008 and player.is_on_floor():
				stalled += 1
			else:
				stalled = 0
			last = player.position
			if stalled > 40:
				break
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
	for j in range(125): await physics_frame
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames)
	player.queue_free()
	await physics_frame
	return Vector4(reached,1 if on_floor else 0,frames,jumps)

func item_at(p:Vector3,v:Vector3,mask:int) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p,v,mask))

func site_id(hit:Dictionary) -> String:
	if hit.is_empty():return ""
	return str(hit.collider.get_meta("placed_item",{}).get("id",""))

func pair(points:PackedVector3Array, label:String) -> void:
	var r:=await _route(points,label)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse")
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func item_count(ch:WorldChunk, prefix:String) -> int:
	return ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return str(a.get("id","")).begins_with(prefix)).size()

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	# Bajada: senda costera -> escalera -> arena -> orilla, sin saltos.
	await pair(PackedVector3Array([Vector3(1322.715,6.954,-2428.634),Vector3(1324.145,5.711,-2424.155),Vector3(1326.504,5.710,-2424.788),Vector3(1328.795,5.639,-2425.011),Vector3(1330.783,5.523,-2424.870),Vector3(1333.245,5.259,-2424.291),Vector3(1334.6,5.0,-2423.6),Vector3(1336.1,4.3,-2422.2),Vector3(1340.5,2.491,-2413.0),Vector3(1343.0,1.780,-2408.5)]),"bajada a la cala")
	# Control: la senda costera en ambos sentidos.
	await pair(PackedVector3Array([Vector3(1326.039,7.182,-2429.446),Vector3(1318.869,6.809,-2427.281),Vector3(1316.815,6.748,-2425.535),Vector3(1314.475,7.033,-2423.535),Vector3(1312.131,7.922,-2419.437)]),"senda costera control")
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		var ids := ["molinucos_bajada","molinucos_cala"]
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"sin capa vial ni fachada suelta")
		for id: String in ids:_check(item_count(ch,id)==1,"una instancia de " + id)
		var tread := item_at(Vector3(1326.5,7.2,-2424.8),Vector3(1326.5,4.0,-2424.8),4)
		_check(site_id(tread)=="molinucos_bajada","peldaño solido / ID F6")
		var sand_hit := item_at(Vector3(1338,4.0,-2416),Vector3(1338,0.5,-2416),7)
		_check(not sand_hit.is_empty() and sand_hit.position.y > 1.0 and sand_hit.position.y < 3.2,"arena pisoteable sobre el terreno")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and (ch._buildings_mi == null or not ch._buildings_mi.visible),"F1 oculta piezas y edificios nativos")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and (ch._buildings_mi == null or ch._buildings_mi.visible),"F1 restaura modelos")
		wm.reload_asset_zones(); await physics_frame
		for id: String in ids:_check(item_count(ch,id)==1,"F5 sin duplicado " + id)
		await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		for id: String in ids:_check(item_count(ch,id)==1,"streaming recupera " + id)
	print("MOLINUCOS_RESULT failures=",fails)
	quit(1 if fails else 0)
