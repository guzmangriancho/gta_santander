extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MercadoMexicoSmokeTest.gd
const HOME := Vector2i(25,10)
const NORTH := Vector2i(25,11)
const FOCUS := Vector3(-1960,36,455)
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
			if delta.length() < (.60 if label.begins_with("original route") else .26):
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

func uv(u:float, v:float, y:float) -> Vector3:
	return Vector3(-1955.8+u*.96654-v*.25652,y,428.3+u*.25652+v*.96654)

func test_pair(points:PackedVector3Array, label:String, can_jump := false) -> void:
	var r:=await _route(points,label,can_jump)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse",can_jump)
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func count_id(ch:WorldChunk, id:String) -> int:
	return ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return a.get("id")==id).size()

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=450
	wm._mid_radius=450
	wm._unload_radius=550
	wm._auto_facade_radius=0
	await _load(FOCUS)
	var id:="mercado_mexico_edificio"
	var monument:="mercado_mexico_plaza"
	var control:=OS.get_cmdline_user_args().has("control")
	if not control:
		for cell in [HOME,NORTH]:
			var ch: WorldChunk=wm._loaded_chunks[cell]
			var ov: ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
			_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"native street at "+str(cell))
			_check(count_id(ch,id)==int(cell==NORTH) and count_id(ch,monument)==int(cell==NORTH),"unique anchor at "+str(cell))
		_check(site_id(item_at(uv(15,25,53),uv(15,25,28),4))==id,"hall roof collision id")
		_check(site_id(item_at(uv(16,25,43),uv(16,25,36),4))==id,"hall floor collision id")
		_check(site_id(item_at(Vector3(-2001.2,48,434),Vector3(-2001.2,33,434),4))==monument,"monument collision id")
		_check(item_at(uv(14,-7,37.6),uv(14,-4.5,37.6),4).is_empty(),"Alta doorway clear")
		_check(item_at(uv(-4.5,28.9,39.3),uv(-1,28.9,39.3),4).is_empty(),"plaza doorway clear")
		var a:=PackedVector3Array([uv(15.7,-7.8,36.2),uv(16.1,-6,36.25),uv(17.08,-5.13,36.29),uv(17.2,-3.4,37.1),uv(17.2,-1.4,38.2),uv(17.2,1,38.2),uv(17.2,6,38.2)])
		await test_pair(a,"Alta to hall",true)
		await test_pair(PackedVector3Array([uv(-13,21.2,37.2),uv(-11.45,22.1,37.3),uv(-8.25,25.4,37.8),uv(-5.35,28.9,38.2),uv(-3.4,28.9,38.2),uv(0,28.9,38.2),uv(4,28.9,38.2)]),"plaza ramp to hall",true)
		var from_lower:=uv(12.3,63,31.1)
		await test_pair(route_to(from_lower,uv(12.3,46.2,32.6),12),"south passage under the hall",false)
	for cell in [HOME,NORTH]:
		var ch:WorldChunk=wm._loaded_chunks[cell]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides buildings at "+str(cell))
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores buildings at "+str(cell))
	await test_pair(PackedVector3Array([Vector3(-1941.29,36.32,416.07),Vector3(-1962.86,35.99,411.46),Vector3(-1983.22,35.85,405.81),Vector3(-2003.58,35.63,400.16),Vector3(-2021.01,35.28,394.96),Vector3(-2027.9,35.13,395.44),Vector3(-2037.92,35.07,400.61),Vector3(-2042.64,35.01,409.93),Vector3(-2046.1,34.66,422.6),Vector3(-2050.71,33.35,440),Vector3(-2054.83,32.58,455.85),Vector3(-2057.92,32.01,467.72)]),"original route Calle Alta to bullring frontage",true)
	if not control:
		wm.reload_asset_zones()
		await physics_frame
		var ch:WorldChunk=wm._loaded_chunks[NORTH]
		_check(count_id(ch,id)==1 and count_id(ch,monument)==1,"F5 no duplicates")
		await _load(Vector3(1800,10,1500))
		_check(not wm._loaded_chunks.has(HOME) and not wm._loaded_chunks.has(NORTH),"streaming unload both chunks")
		await _load(FOCUS)
		ch=wm._loaded_chunks[NORTH]
		_check(count_id(ch,id)==1 and count_id(ch,monument)==1,"streaming reload no duplicates")
	print("MEXICO_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
