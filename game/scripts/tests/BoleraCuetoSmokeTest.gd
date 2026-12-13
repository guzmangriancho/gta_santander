extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/BoleraCuetoSmokeTest.gd
const HOME := Vector2i(30,16)
const FOCUS := Vector3(357.14,67.18,-2397.58)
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
			if delta.length() < .50:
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

func stadium(x:float,y:float,z:float) -> Vector3:
	return Vector3(357.14-.2438007*x+.9698526*z,y,-2397.58-.9698526*x-.2438007*z)

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(394.416000,65.1873,-2356.549000),
		Vector3(393.898333,65.3132,-2358.642000),
		Vector3(393.380667,65.4583,-2360.735000),
		Vector3(392.863000,65.5901,-2362.828000),
		Vector3(392.345000,65.7183,-2364.921000),
		Vector3(391.827000,65.7865,-2367.014000),
		Vector3(391.309000,65.8518,-2369.107000),
		Vector3(390.737333,65.8822,-2371.418000),
		Vector3(390.165667,65.8863,-2373.729000),
		Vector3(389.594000,65.8845,-2376.040000),
		Vector3(389.022667,65.8756,-2378.351333),
		Vector3(388.451333,65.8608,-2380.662667),
		Vector3(387.880000,65.8295,-2382.974000),
		Vector3(387.308333,65.7956,-2385.285000),
		Vector3(386.736667,65.7617,-2387.596000),
		Vector3(386.165000,65.7336,-2389.907000),
		Vector3(385.593333,65.6623,-2392.218000),
		Vector3(385.021667,65.5892,-2394.529000),
		Vector3(384.450000,65.4620,-2396.840000),
		Vector3(383.963000,65.3419,-2398.809333),
		Vector3(383.476000,65.2057,-2400.778667),
		Vector3(382.989000,65.0688,-2402.748000),
		Vector3(382.501667,64.9318,-2404.717333),
		Vector3(382.014333,64.8353,-2406.686667),
		Vector3(381.527000,64.7537,-2408.656000),
		Vector3(381.040000,64.6663,-2410.625333),
		Vector3(380.553000,64.5682,-2412.594667),
		Vector3(380.066000,64.4855,-2414.564000),
		Vector3(379.167000,64.3027,-2418.216000),
		Vector3(378.268000,64.1080,-2421.867000),
		Vector3(377.361000,63.9189,-2425.530000),
		Vector3(376.454000,63.7054,-2429.193000),
	]),"Gonzalez Trevilla native",true)
	await pair(PackedVector3Array([
		Vector3(366.180000,64.1869,-2427.270000),
		Vector3(363.904333,64.3324,-2426.279333),
		Vector3(361.628667,64.4147,-2425.288667),
		Vector3(359.353000,64.5054,-2424.298000),
		Vector3(357.077333,64.6408,-2423.307333),
		Vector3(354.801667,64.7606,-2422.316667),
		Vector3(352.526000,64.8752,-2421.326000),
		Vector3(350.250333,64.9891,-2420.335667),
		Vector3(347.974667,65.0793,-2419.345333),
		Vector3(345.699000,65.1947,-2418.355000),
		Vector3(343.423333,65.2936,-2417.364333),
		Vector3(341.147667,65.4251,-2416.373667),
		Vector3(338.872000,65.5697,-2415.383000),
		Vector3(336.596333,65.7194,-2414.392333),
		Vector3(334.320667,65.8745,-2413.401667),
		Vector3(332.045000,66.0207,-2412.411000),
		Vector3(329.769333,66.1508,-2411.420333),
		Vector3(327.493667,66.2871,-2410.429667),
		Vector3(325.218000,66.4114,-2409.439000),
		Vector3(322.942333,66.5468,-2408.448333),
		Vector3(320.666667,66.6415,-2407.457667),
		Vector3(318.391000,66.7528,-2406.467000),
		Vector3(316.115333,66.8561,-2405.476333),
		Vector3(313.839667,66.9616,-2404.485667),
		Vector3(311.564000,67.0877,-2403.495000),
		Vector3(309.782000,67.1920,-2402.719500),
		Vector3(308.000000,67.3119,-2401.944000),
	]),"North access native",true)
	await pair(PackedVector3Array([
		Vector3(334.612000,68.0078,-2366.918000),
		Vector3(335.857500,68.0019,-2364.571000),
		Vector3(337.103000,67.9776,-2362.224000),
		Vector3(338.348000,67.9428,-2359.876500),
		Vector3(339.593000,67.9035,-2357.529000),
		Vector3(341.792000,67.7880,-2357.508000),
		Vector3(343.988500,67.6806,-2357.581500),
		Vector3(346.185000,67.5695,-2357.655000),
		Vector3(348.333667,67.4551,-2358.200333),
		Vector3(350.482333,67.3595,-2358.745667),
		Vector3(352.631000,67.2741,-2359.291000),
		Vector3(354.780000,67.1792,-2359.836333),
		Vector3(356.929000,67.1082,-2360.381667),
		Vector3(359.078000,67.0284,-2360.927000),
		Vector3(361.226667,66.9374,-2361.472333),
		Vector3(363.375333,66.8018,-2362.017667),
		Vector3(365.524000,66.6412,-2362.563000),
		Vector3(367.672667,66.4465,-2363.108333),
		Vector3(369.821333,66.2754,-2363.653667),
		Vector3(371.970000,66.1122,-2364.199000),
		Vector3(374.118667,65.9847,-2364.744333),
		Vector3(376.267333,65.8923,-2365.289667),
		Vector3(378.416000,65.8207,-2365.835000),
		Vector3(380.565000,65.8024,-2366.380333),
		Vector3(382.714000,65.7895,-2366.925667),
		Vector3(384.863000,65.8064,-2367.471000),
		Vector3(387.011667,65.8212,-2368.016333),
		Vector3(389.160333,65.8364,-2368.561667),
		Vector3(391.309000,65.8518,-2369.107000),
	]),"South access native",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(item_count(ch,"bolera_cueto_recinto")==1,"one assembled hall")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no new street layer or loose facades")
		var a:=stadium(-7,73,5); var b:=stadium(-7,63,5)
		var hit:=item_at(a,b,7)
		_check(site_id(hit)=="bolera_cueto_recinto" and absf(hit.position.y-67.18)<.03,"floor elevation and ID")
		_check(item_at(stadium(2.7,66.35,16),stadium(2.7,66.35,14),4).is_empty(),"open exterior entry")
		_check(site_id(item_at(stadium(-4,68.9,16),stadium(-4,68.9,14),4))=="bolera_cueto_recinto","blue street wall collider")
		var neighbor:=item_at(Vector3(322,90,-2390),Vector3(322,70,-2390),4)
		_check(not neighbor.is_empty() and site_id(neighbor)=="","neighboring Uco Lastra roof is native")
		await pair(PackedVector3Array([stadium(2.7,64.9,20.1),stadium(2.7,65.0,17.1),stadium(2.7,65.0,15.18),stadium(2.7,65.0,14.0),stadium(2.7,65.32,13.1),stadium(2.7,65.8,12.12),stadium(2.7,66.3,11.09),stadium(2.7,66.9,9.95),stadium(2.7,67.18,9.25),stadium(2.7,67.18,8.3),stadium(2.7,67.18,6.5)]),"street to court via ramp, no jump")
		await pair(PackedVector3Array([stadium(-10.22,67.18,2.6),stadium(-10.22,67.18,1.1),stadium(-10.22,67.18,.15),stadium(-10.22,67.4,-.5),stadium(-10.22,67.72,-1.20),stadium(-10.22,68.04,-2),stadium(-10.22,68.34,-2.76),stadium(-10.22,68.64,-3.51),stadium(-10.22,68.64,-4.33)]),"court to west balcony, no jump")
		await pair(PackedVector3Array([stadium(13.9,67.18,2.25),stadium(14.64,67.18,2.25),stadium(15.45,67.48,2.25),stadium(16.31,67.87,2.25),stadium(17.31,68.24,2.25),stadium(18.36,68.68,2.25),stadium(19.31,69.13,2.25),stadium(20.28,69.52,2.25),stadium(20.62,69.52,2.25)]),"north terrace, no jump")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides building")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores building")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"bolera_cueto_recinto")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"bolera_cueto_recinto")==1,"streaming reload without duplicates")
		_check(site_id(item_at(a,b,7))=="bolera_cueto_recinto","court collider restored")
	print("CUETO_RESULT failures=",fails)
	quit(1 if fails else 0)
