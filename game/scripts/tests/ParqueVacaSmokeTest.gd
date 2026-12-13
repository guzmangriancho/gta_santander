extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ParqueVacaSmokeTest.gd
const HOME := Vector2i(23,10)
const FOCUS := Vector3(-2870,16,773)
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
	var expected:= item_count(ch,"vaca_")
	if not control:
		_check(expected>=3 and ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"park props without replacement paths or facades")
		for q in [[-2864.4,772.96,"monumento"],[-2975.0,781.0,"skate"],[-2751.67,762.5,"fuente"]]:
			var hit:=item_at(Vector3(q[0],31,q[1]),Vector3(q[0],6,q[1]),4)
			_check(site_id(hit)=="vaca_"+str(q[2]),"collision ID "+str(q[2])+" ("+site_id(hit)+")")
		await pair(PackedVector3Array([Vector3(-2951.8,14.6,794.4),Vector3(-2955.75,14.6,793.5),Vector3(-2960,14.5,792.7),Vector3(-2964,14.9,790),Vector3(-2970,14.8,785),Vector3(-2977,14.5,780)]),"access to skate bowl",false)
	await pair(PackedVector3Array([Vector3(-2846.484,15,775.351),Vector3(-2836.8,15,774.36),Vector3(-2827.6,15,773.386),Vector3(-2816.1,15,773.468),Vector3(-2805.326,15,771.543),Vector3(-2799.007,14,769.941),Vector3(-2786.27,14,766.625),Vector3(-2776.804,13,763.521),Vector3(-2764.156,13,759.35),Vector3(-2757.933,13,756.836),Vector3(-2748.728,13,751.485)]),"original route monument to pond",false)
	await pair(route_to(Vector3(-2754.1,10.6,801.0),Vector3(-2788.3,9.8,814.9),12),"original route Avenida de Cajo",false)
	wm.toggle_layer("buildings")
	_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides native and custom buildings")
	wm.toggle_layer("buildings")
	_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores native and custom buildings")
	if not control:
		wm.reload_asset_zones();await physics_frame
		_check(item_count(ch,"vaca_")==expected,"F5 without duplicates")
		await _load(Vector3(1800,10,1500))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS);ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"vaca_")==expected,"streaming reload without duplicates")
	print("PARQUE_VACA_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
