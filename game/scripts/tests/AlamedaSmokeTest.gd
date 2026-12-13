extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/AlamedaSmokeTest.gd
const HOME := Vector2i(26,11)
const FOCUS := Vector3(-1690,25,245)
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
	var hit := state.intersect_ray(PhysicsRayQueryParameters3D.create(first + Vector3.UP*4,first - Vector3.UP*8,3))
	if hit.is_empty():
		player.queue_free()
		print("MISS starting native road: ", first)
		return Vector4.ZERO
	player.teleport_to(hit.position, 0)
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
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*160)+100
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .26:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if player.position.distance_to(last) < .002 and player.is_on_floor():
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

func _points(a: float, b: float, n: int, offset := 0.0) -> PackedVector3Array:
	var result := PackedVector3Array()
	for i in range(n):
		var x: float=lerpf(a,b,float(i)/(n-1))
		var z: float=150.4-.356*(x+1390)+offset
		var y: float=lerpf(34.6,16.6,(x+1998)/643)
		result.append(Vector3(x,y,z))
	return result

func _reverse(pts: PackedVector3Array) -> PackedVector3Array:
	var result := pts.duplicate()
	result.reverse()
	return result

func _eastern_walkway() -> PackedVector3Array:
	var path:=WorldDataLoader.resolve_repo_path("data/processed/world/chunks/c_26_11/pedestrian_zones.json")
	var data:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(path))
	var result:=PackedVector3Array()
	for w:Dictionary in data.walkways:
		if w.osm_id!="276005162":continue
		for pt:Array in w.points_local:
			var x:float=pt[0]+data.chunk_center_world_xz[0]
			if -1625<x and x<-1355:
				result.append(Vector3(x,pt[1],pt[2]+data.chunk_center_world_xz[1]))
	return result

func _connector(id: String, key: String) -> PackedVector3Array:
	var path:=WorldDataLoader.resolve_repo_path("data/processed/world/chunks/"+key+"/pedestrian_zones.json")
	var data:Dictionary=JSON.parse_string(FileAccess.get_file_as_string(path))
	var route:=PackedVector3Array()
	for w:Dictionary in data.walkways:
		if w.osm_id!=id:continue
		for pt:Array in w.points_local:
			route.append(Vector3(pt[0]+data.chunk_center_world_xz[0],pt[1],pt[2]+data.chunk_center_world_xz[1]))
	return route

func _paths() -> Array[Vector4]:
	var ww := _points(-1998,-1721,24)
	var ee := _eastern_walkway()
	var all := _points(-1998,-1355,48)
	var lateral:=_connector("261253589","c_26_11")
	var west_link:=_connector("1370280117","c_25_11")
	return [await _route(ww,"western walkway eastbound"),await _route(_reverse(ww),"western walkway westbound"),
		await _route(ee,"eastern walkway eastbound"),await _route(_reverse(ee),"eastern walkway westbound"),
		await _route(all,"Cuatro Caminos to Numancia, native crossing with jump",true),await _route(_reverse(all),"Numancia to Cuatro Caminos, native crossing with jump",true),
		await _route(lateral,"east lateral access toward San Fernando"),await _route(_reverse(lateral),"east lateral access toward Alameda",true),
		await _route(west_link,"west lateral access toward Mies del Valle"),await _route(_reverse(west_link),"west lateral access toward Alameda",true)]

func _items(key: Vector2i) -> Array[Dictionary]:
	var ch: WorldChunk=wm._loaded_chunks.get(key)
	if ch==null:return []
	return ch.get_placed_zone_items().filter(func(item:Dictionary)->bool:return item.get("zone","")=="centro/alameda")

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=510
	wm._mid_radius=510
	wm._unload_radius=620
	wm._auto_facade_radius=0
	await _load(FOCUS)
	var results := await _paths()
	for i in range(results.size()):
		var expected_steps:=23 if i<2 else (_eastern_walkway().size()-1 if i<4 else 47)
		if i>=6: expected_steps=(_connector("261253589","c_26_11") if i<8 else _connector("1370280117","c_25_11")).size()-1
		var allowance:=1 if i in [4,5,7,9] else 0
		_check(results[i].x==expected_steps and results[i].y==1 and results[i].w==allowance, "route %d at baseline expectation, grounded, %d jumps"%[i,allowance])
	if OS.get_cmdline_user_args().has("baseline"):
		print("ALAMEDA_BASELINE failures=",fails)
		quit(0 if fails==0 else 1)
		return
	var west:=Vector2i(25,11)
	var keys: Array[Vector2i]=[west,HOME]
	var bodies: Array[StaticBody3D]=[]
	for key in keys:
		var ch:WorldChunk=wm._loaded_chunks[key]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		var items:=_items(key)
		_check(items.size()==(51 if key==west else 52),"planting and furniture count for %s"%key)
		var item_ids:Dictionary={}
		for item:Dictionary in items:item_ids[item.id]=true
		var checked:=0
		var state:=root.world_3d.direct_space_state
		for body:StaticBody3D in ov._collision_root.get_children():
			var id:=str(body.get_meta("placed_item",{}).get("id",""))
			if not item_ids.has(id):continue
			bodies.append(body)
			var p:=body.global_position
			var y:=1.2 if id.contains("platano") else .45
			var hit:=state.intersect_ray(PhysicsRayQueryParameters3D.create(p+Vector3(-1.5,y,0),p+Vector3(0,y,0),4))
			if not hit.is_empty() and hit.collider.get_meta("placed_item",{}).get("id","")==id:checked+=1
			else:print("MISS collider ID ",id," at ",p)
		_check(checked==items.size(),"all trunk and bench collider IDs for %s"%key)
		_check(ov._surf_root.get_children().is_empty() and ov._manual_facade_root.get_children().is_empty(),"no street or facade overlays for %s"%key)
	wm.toggle_layer("buildings")
	for key in keys:
		var ch:WorldChunk=wm._loaded_chunks[key]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides Alameda and native buildings for %s"%key)
	wm.toggle_layer("buildings")
	for key in keys:
		var ch:WorldChunk=wm._loaded_chunks[key]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores Alameda and native buildings for %s"%key)
	for b:StaticBody3D in bodies:b.collision_layer=0
	await physics_frame
	var control:=await _paths()
	_check(results==control,"all native routes identical with and without the new colliders")
	wm.reload_asset_zones()
	await physics_frame
	_check(_items(west).size()==51 and _items(HOME).size()==52,"F5 restores both chunks without duplicates")
	await _load(Vector3(1800,10,1500))
	_check(not wm._loaded_chunks.has(west) and not wm._loaded_chunks.has(HOME),"both Alameda chunks unload")
	await _load(FOCUS)
	_check(_items(west).size()==51 and _items(HOME).size()==52,"streaming restores both chunks without duplicates")
	print("ALAMEDA_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
