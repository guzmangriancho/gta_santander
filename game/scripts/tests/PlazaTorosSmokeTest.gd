extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PlazaTorosSmokeTest.gd
const HOME := Vector2i(25,10)
const FOCUS := Vector3(-2025.0675,29.1,541.007)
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
		print("MISS starting native road: ", first)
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


func item_at(p:Vector3,v:Vector3,mask:int) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p,v,mask))

func site_id(hit:Dictionary) -> String:
	if hit.is_empty():return ""
	return str(hit.collider.get_meta("placed_item",{}).get("id",""))

func route_to(a:Vector3,b:Vector3,n:int) -> PackedVector3Array:
	var q:=PackedVector3Array()
	for i in range(n+1):q.append(a.lerp(b,float(i)/n))
	return q

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=480
	wm._mid_radius=480
	wm._unload_radius=600
	wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
	var id:="plaza_toros_edificio"
	_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no street/facade overlays")
	var floor_hit:=item_at(FOCUS+Vector3.UP*13,FOCUS-Vector3.UP*2,4)
	_check(site_id(floor_hit)==id and is_equal_approx(float(floor_hit.get("position",Vector3.ZERO).y),29.1),"roof opening, arena floor and collider ID")
	var wall:=item_at(Vector3(-2085,32,542),Vector3(-2056,32,542),4)
	_check(site_id(wall)==id,"western wall collider ID")
	var annex:=item_at(Vector3(-1960,47,547),Vector3(-1960,25,547),4)
	_check(not annex.is_empty() and str(annex.collider.name)=="ColBuildings","native eastern annex collider retained")
	var passage:=item_at(Vector3(-2044.6,32.32,493.9),Vector3(-2041,32.32,502.6),4)
	_check(passage.is_empty(),"north gate clear at walking height")
	var outside:=Vector3(-2045.17,31.52,492.54)
	var route:=route_to(outside,FOCUS,31)
	var result:=await _route(route,"north gate to arena",true)
	_check(result.x==31 and result.y==1,"enter arena")
	route.reverse()
	result=await _route(route,"arena to north gate",true)
	_check(result.x==31 and result.y==1,"leave arena")
	result=await _route(route_to(FOCUS,Vector3(-2003,29.1,545.7),15),"arena traverse east",false)
	_check(result.x==15 and result.y==1,"cross the arena on foot")
	var stand:=route_to(Vector3(-2003.0,30.34,556.2),Vector3(-1996.0,35.33,561.03),10)
	result=await _route(stand,"stand climb",true)
	_check(result.x==10 and result.y==1,"climb seating")
	wm.toggle_layer("buildings")
	_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides both building layers")
	wm.toggle_layer("buildings")
	_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores both building layers")
	wm.reload_asset_zones()
	await physics_frame
	_check(ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return a.get("id")==id).size()==1,"F5 without duplicates")
	await _load(Vector3(1800,10,1500))
	_check(not wm._loaded_chunks.has(HOME),"streaming unload")
	await _load(FOCUS)
	ch=wm._loaded_chunks[HOME]
	_check(ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return a.get("id")==id).size()==1,"streaming without duplicates")
	print("TOROS_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
