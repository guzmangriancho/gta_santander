extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PronilloSmokeTest.gd
const HOME := Vector2i(24,11)
const FOCUS := Vector3(-2418,61.9,157)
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
	return Vector3(-2418.2+u*.972+v*.235,y,151.5-u*.235+v*.972)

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
	wm._near_radius=440; wm._mid_radius=440; wm._unload_radius=550; wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
	var control:=OS.get_cmdline_user_args().has("control")
	if not control:
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"native sidewalks, no separate facade overlay")
		_check(item_count(ch,"pronillo_")==5,"five modular items")
		for q in [[-10.5,17.8,"palacio"],[-10.4,29.7,"torre"],[-12.3,7.5,"capilla"],[2.90,-.06,"cierre"]]:
			var hit:=item_at(uv(q[0],q[1],77),uv(q[0],q[1],59),4) if q[2]!="cierre" else item_at(uv(3.38,-3,64.7),uv(3.38,2,64.7),4)
			_check(site_id(hit)=="pronillo_"+str(q[2]),"collision ID "+str(q[2]))
		_check(item_at(uv(.0,-2.5,63.5),uv(.0,2.3,63.5),4).is_empty(),"portal clear at head height")
		await pair(PackedVector3Array([uv(1.0,-36,60.07),uv(.5,-31.8,60.5),uv(.5,-27,61.15),uv(.7,-20,61.7),uv(.55,-13,62.05),uv(.3,-5,62.15),uv(0.0,.6,62.1),uv(0.0,6.0,62.02),uv(-1.1,15.0,61.77)]),"street portal courtyard",true)
		await pair(route_to(uv(-5.20,18.75,61.8),uv(-13.0,18.75,61.9),10),"north palace arch",true)
		await pair(route_to(uv(-4.85,22.49,61.7),uv(-13.0,22.49,61.9),10),"south palace arch",true)
	wm.toggle_layer("buildings")
	_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides native and custom buildings")
	wm.toggle_layer("buildings")
	_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores native and custom buildings")
	await pair(route_to(uv(-29,-37.5,59),uv(20,-46.95,60),12),"General Davila unchanged",false)
	if not control:
		wm.reload_asset_zones();await physics_frame
		_check(item_count(ch,"pronillo_")==5,"F5 without duplicates")
		await _load(Vector3(1800,10,1500))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS)
		ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"pronillo_")==5,"streaming reload without duplicates")
	print("PRONILLO_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
