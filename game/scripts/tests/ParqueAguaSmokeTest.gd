extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ParqueAguaSmokeTest.gd
const HOME := Vector2i(27,11)
const FOCUS := Vector3(-875,21,248)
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
	wm._near_radius=440; wm._mid_radius=440; wm._unload_radius=550; wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
	var control:=OS.get_cmdline_user_args().has("control")
	var path := PackedVector3Array([
		Vector3(-929.695,29.618,199.305),
		Vector3(-928.681,29.824,205.438),
		Vector3(-927.667,29.883,211.570),
		Vector3(-926.652,29.851,217.703),
		Vector3(-925.638,29.766,223.835),
		Vector3(-921.650,29.686,230.183),
		Vector3(-917.663,29.390,236.530),
		Vector3(-918.499,29.097,240.121),
		Vector3(-924.174,29.075,245.019),
		Vector3(-929.849,28.809,249.917),
		Vector3(-929.681,28.030,251.829),
		Vector3(-926.721,26.497,254.391),
		Vector3(-921.464,25.261,253.739),
		Vector3(-916.206,24.300,253.086),
		Vector3(-910.949,23.632,252.434),
		Vector3(-905.020,23.159,251.112),
		Vector3(-899.092,22.775,249.791),
		Vector3(-893.163,22.428,248.469),
		Vector3(-887.235,22.082,247.148),
		Vector3(-881.306,21.690,245.826),
		Vector3(-875.018,21.446,244.077),
		Vector3(-874.509,20.548,245.814),
		Vector3(-879.544,19.807,250.197),
		Vector3(-886.075,19.274,253.380),
		Vector3(-892.605,18.822,256.564),
		Vector3(-899.136,18.432,259.747),
		Vector3(-901.111,17.958,261.538),
		Vector3(-901.785,17.606,263.397),
		Vector3(-906.399,17.425,265.340),
		Vector3(-911.013,17.398,267.283),
		Vector3(-915.172,17.108,269.781),
		Vector3(-919.331,16.820,272.278),
		Vector3(-921.197,16.261,274.448),
		Vector3(-922.227,15.638,276.415),
		Vector3(-919.673,14.838,278.306),
		Vector3(-914.684,13.931,278.632),
		Vector3(-907.609,12.974,279.006),
		Vector3(-900.533,12.039,279.381),
		Vector3(-894.278,11.385,276.913),
		Vector3(-888.022,11.490,274.446),
		Vector3(-881.767,11.724,271.978),
		Vector3(-875.512,12.144,269.510),
		Vector3(-869.256,12.775,267.043),
		Vector3(-863.001,13.482,264.575),
		Vector3(-857.283,12.884,265.608),
		Vector3(-850.251,12.601,263.197),
		Vector3(-843.219,12.162,260.786),
		Vector3(-836.187,11.884,258.375),
		Vector3(-829.155,11.669,255.964),
		Vector3(-823.638,11.617,253.785),
		Vector3(-818.120,11.290,251.606),
		Vector3(-812.603,10.131,249.427),
		Vector3(-807.649,8.703,247.254),
		Vector3(-802.696,7.784,245.081),
		Vector3(-797.742,7.847,242.908),
		Vector3(-793.414,9.037,240.906),
		Vector3(-789.086,10.627,238.905),
		Vector3(-785.376,10.795,237.597),
		Vector3(-781.666,10.917,236.289)
	])
	await pair(path,"original route Calle Alta to east lookout",true)
	if not control:
		var n := item_count(ch,"parque_agua_")
		_check(n > 1 and ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"park pieces only; no new street or facade surfaces")
		for q in [Vector2(-862.34,244.3), Vector2(-878.8,266.1)]:
			_check(site_id(item_at(Vector3(q.x,40,q.y),Vector3(q.x,2,q.y),4))=="parque_agua_conjunto","local collider "+str(q))
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides park pieces and native buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores the same pieces")
		wm.reload_asset_zones();await physics_frame
		_check(item_count(ch,"parque_agua_")==n,"F5 without duplicates")
		await _load(Vector3(1800,10,1500))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS);ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"parque_agua_")==n,"streaming reload without duplicates")
	print("PARQUE_AGUA_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
