extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MendicouagueSmokeTest.gd
const HOME := Vector2i(25,12)
const FOCUS := Vector3(-2057,51,-130)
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
	await pair(PackedVector3Array([
		Vector3(-2048.390,54.897,-79.060),
		Vector3(-2049.510,51.333,-84.150),
		Vector3(-2050.840,48.967,-88.200),
		Vector3(-2051.970,47.551,-91.420),
		Vector3(-2053.120,46.719,-94.390),
		Vector3(-2054.160,46.335,-96.480),
		Vector3(-2055.980,45.954,-101.130),
		Vector3(-2058.590,45.690,-104.330),
		Vector3(-2060.845,45.475,-106.360),
		Vector3(-2063.100,45.329,-108.390),
		Vector3(-2066.975,45.157,-110.955),
		Vector3(-2070.850,45.245,-113.520),
		Vector3(-2074.427,45.407,-115.583),
		Vector3(-2078.003,45.633,-117.647),
		Vector3(-2081.580,45.781,-119.710),
		Vector3(-2084.615,45.809,-121.340),
		Vector3(-2087.650,45.832,-122.970),
		Vector3(-2090.720,45.954,-125.200),
		Vector3(-2093.040,46.255,-127.500),
		Vector3(-2094.960,46.640,-130.070),
		Vector3(-2096.590,47.053,-132.770),
		Vector3(-2098.430,47.407,-135.330),
		Vector3(-2099.670,47.788,-138.300),
		Vector3(-2100.660,48.130,-140.820),
		Vector3(-2102.120,48.723,-145.050),
		Vector3(-2103.580,49.071,-149.280)
	]),"original route Altamira to Unamuno",true)
	await pair(PackedVector3Array([
		Vector3(-2119.010,53.339,-106.450),
		Vector3(-2114.695,53.235,-107.130),
		Vector3(-2110.380,52.662,-107.810),
		Vector3(-2106.245,50.409,-109.300),
		Vector3(-2102.110,47.282,-110.790),
		Vector3(-2097.563,45.506,-113.023),
		Vector3(-2093.017,45.229,-115.257),
		Vector3(-2088.470,45.380,-117.490),
		Vector3(-2085.025,45.558,-118.600),
		Vector3(-2081.580,45.781,-119.710),
		Vector3(-2077.530,46.104,-122.595),
		Vector3(-2073.480,46.273,-125.480),
		Vector3(-2069.310,46.611,-128.640),
		Vector3(-2065.140,47.396,-131.800),
		Vector3(-2062.495,48.268,-134.500),
		Vector3(-2059.850,49.490,-137.200),
		Vector3(-2057.130,50.495,-140.420),
		Vector3(-2053.227,51.684,-143.713),
		Vector3(-2049.323,52.483,-147.007),
		Vector3(-2045.420,52.963,-150.300),
		Vector3(-2041.910,53.176,-153.820),
		Vector3(-2039.070,53.290,-155.450),
		Vector3(-2035.560,53.487,-156.610),
		Vector3(-2031.210,53.768,-157.440),
		Vector3(-2027.160,54.063,-158.720),
		Vector3(-2021.790,54.537,-159.510)
	]),"original route West to northeast",true)
	await pair(PackedVector3Array([
		Vector3(-2100.550,56.025,-73.140),
		Vector3(-2095.215,53.533,-74.940),
		Vector3(-2089.880,50.560,-76.740),
		Vector3(-2086.390,48.973,-77.915),
		Vector3(-2082.900,48.062,-79.090),
		Vector3(-2078.110,47.174,-81.988),
		Vector3(-2073.320,46.589,-84.887),
		Vector3(-2068.530,46.429,-87.785),
		Vector3(-2063.740,46.091,-90.683),
		Vector3(-2058.950,46.035,-93.582),
		Vector3(-2054.160,46.335,-96.480),
		Vector3(-2051.020,47.101,-98.660),
		Vector3(-2049.010,47.945,-100.070),
		Vector3(-2044.873,50.250,-102.407),
		Vector3(-2040.735,52.589,-104.745),
		Vector3(-2036.598,54.487,-107.082),
		Vector3(-2032.460,55.527,-109.420),
		Vector3(-2028.109,55.944,-112.543),
		Vector3(-2023.757,55.977,-115.666),
		Vector3(-2019.406,55.997,-118.789),
		Vector3(-2015.054,56.079,-121.911),
		Vector3(-2010.703,56.232,-125.034),
		Vector3(-2006.351,56.524,-128.157),
		Vector3(-2002.000,56.877,-131.280)
	]),"original route Southwest to playground",true)
	await pair(PackedVector3Array([
		Vector3(-2047.340,52.220,-192.590),
		Vector3(-2046.590,52.370,-189.170),
		Vector3(-2044.035,52.758,-187.090),
		Vector3(-2041.480,53.130,-185.010),
		Vector3(-2038.198,53.456,-180.760),
		Vector3(-2034.917,53.614,-176.510),
		Vector3(-2031.635,53.749,-172.260),
		Vector3(-2028.353,53.934,-168.010),
		Vector3(-2025.072,54.209,-163.760),
		Vector3(-2021.790,54.537,-159.510),
		Vector3(-2018.208,54.924,-155.008),
		Vector3(-2014.627,55.347,-150.507),
		Vector3(-2011.045,55.813,-146.005),
		Vector3(-2007.463,56.285,-141.503),
		Vector3(-2003.882,56.663,-137.002),
		Vector3(-2000.300,56.977,-132.500),
		Vector3(-1996.830,57.282,-128.453),
		Vector3(-1993.360,57.647,-124.407),
		Vector3(-1989.890,58.032,-120.360),
		Vector3(-1986.070,58.444,-116.050),
		Vector3(-1982.250,58.787,-111.740)
	]),"original route Eastern border",true)
	if not control:
		var n := item_count(ch,"mendicouague_")
		_check(n > 1 and ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"park pieces only; no new street or facade surfaces")
		for q in [Vector2(-2081.801,-126.813),Vector2(-2012.292,-102.102)]:
			_check(site_id(item_at(Vector3(q.x,70,q.y),Vector3(q.x,37,q.y),4)).begins_with("mendicouague_arbol_"),"trunk collider "+str(q))
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides park pieces and native buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores the same pieces")
		wm.reload_asset_zones();await physics_frame
		_check(item_count(ch,"mendicouague_")==n,"F5 without duplicates")
		await _load(Vector3(1800,10,1500))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS);ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"mendicouague_")==n,"streaming reload without duplicates")
	print("MENDICOUAGUE_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
