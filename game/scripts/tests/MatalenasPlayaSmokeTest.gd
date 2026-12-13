extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MatalenasPlayaSmokeTest.gd
const HOME := Vector2i(31,17)
const FOCUS := Vector3(1058,10,-2570)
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

func _jump(pressed: bool) -> void:
	var ev:=InputEventKey.new()
	ev.physical_keycode=KEY_SPACE
	ev.pressed=pressed
	Input.parse_input_event(ev)
	Input.flush_buffered_events()

func _route(points: PackedVector3Array, label: String, can_jump := false) -> Vector4:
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
			if stalled == 24 and can_jump:
				_jump(true)
				jumps += 1
			elif stalled == 25:
				_jump(false)
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position, " v ", player.velocity)
			for j in range(player.get_slide_collision_count()):
				var col := player.get_slide_collision(j)
				print("  obstacle ",col.get_collider(), " ",col.get_position(), " ",col.get_normal())
			break
	_jump(false)
	key = InputEventKey.new()
	key.physical_keycode = KEY_W
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	for j in range(125): await physics_frame
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames," jumps=",jumps)
	player.queue_free()
	await physics_frame
	return Vector4(reached,1 if on_floor else 0,frames,jumps)


func item_at(p:Vector3,v:Vector3,mask:int) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p,v,mask))

func site_id(hit:Dictionary) -> String:
	if hit.is_empty():return ""
	return str(hit.collider.get_meta("placed_item",{}).get("id",""))

func route_to(a:Vector3,b:Vector3,n:int) -> PackedVector3Array:
	var q:=PackedVector3Array()
	for i in range(n+1):q.append(a.lerp(b,float(i)/n))
	return q

func pair(points:PackedVector3Array, label:String, can_jump := false) -> void:
	var r:=await _route(points,label,can_jump)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse",can_jump)
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func item_count(ch:WorldChunk, prefix:String) -> int:
	return ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return str(a.get("id","")).begins_with(prefix)).size()

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	var main_route := PackedVector3Array([Vector3(1065.143,32.305,-2547.411),Vector3(1067.316,31.671,-2548.890),Vector3(1072.489,30.278,-2552.428),Vector3(1077.662,29.214,-2555.967),Vector3(1079.230,29.012,-2556.730),Vector3(1079.465,28.524,-2557.638),Vector3(1079.002,28.046,-2558.343),Vector3(1076.997,27.748,-2558.339),Vector3(1071.298,27.003,-2558.548),Vector3(1065.598,27.053,-2558.758),Vector3(1065.052,26.859,-2559.197),Vector3(1065.030,26.377,-2560.000),Vector3(1067.155,24.770,-2561.831),Vector3(1070.363,22.621,-2564.539),Vector3(1073.571,20.128,-2567.246),Vector3(1069.369,16.381,-2571.392),Vector3(1065.166,13.755,-2575.539),Vector3(1060.963,12.822,-2579.686),Vector3(1056.761,13.028,-2583.832),Vector3(1054.844,12.304,-2587.160),Vector3(1054.050,10.905,-2590.478),Vector3(1057.449,10.362,-2587.269),Vector3(1060.312,10.110,-2584.659),Vector3(1063.174,10.001,-2582.050),Vector3(1065.926,7.977,-2583.979),Vector3(1061.293,7.900,-2588.305),Vector3(1056.659,8.303,-2592.630),Vector3(1056.304,7.290,-2596.165)])
	var branch_route := PackedVector3Array([Vector3(1065.926,7.977,-2583.979),Vector3(1068.959,8.284,-2581.495),Vector3(1073.044,8.141,-2579.913),Vector3(1075.361,7.608,-2580.324)])
	await pair(PackedVector3Array([Vector3(1070.000,3.747,-2603.000),Vector3(1073.000,3.511,-2606.000),Vector3(1078.000,3.411,-2609.000)]),"arena nativa")
	if not OS.get_cmdline_user_args().has("control"):
		await pair(main_route,"escalinata completa")
		await pair(PackedVector3Array([Vector3(1056.659,8.29,-2592.630),Vector3(1056.304,7.29,-2596.165),Vector3(1056.1,6.65,-2598),Vector3(1058,5.5,-2600),Vector3(1061,4.7,-2601)]),"enlace con la arena")
		await pair(branch_route,"ramal inferior")
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"sin capa vial ni fachada suelta")
		var ids := ["escalinata_matalenas","concha_matalenas"]
		var probes := [Vector3(1071.298,33,-2558.548),Vector3(1063.15,10,-2592.95)]
		for i in range(ids.size()):
			_check(item_count(ch,ids[i])==1,"una instancia de " + ids[i])
			_check(site_id(item_at(probes[i],probes[i]-Vector3.UP*30,4))==ids[i],"ID de colision " + ids[i])
		var foot := item_at(Vector3(1071.298,28.03,-2558.548),Vector3(1071.298,28.03,-2555.548),4)
		_check(site_id(foot)=="escalinata_matalenas","barandilla de borde solida")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 oculta los modelos y los edificios nativos")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restaura los modelos")
		wm.reload_asset_zones(); await physics_frame
		for id: String in ids:_check(item_count(ch,id)==1,"F5 sin duplicado " + id)
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		for i in range(ids.size()):
			_check(item_count(ch,ids[i])==1 and site_id(item_at(probes[i],probes[i]-Vector3.UP*30,4))==ids[i],"streaming recupera " + ids[i])
	print("MATALENAS_RESULT failures=",fails)
	quit(1 if fails else 0)
