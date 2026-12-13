extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ChiquiSmokeTest.gd
const HOME := Vector2i(31,16)
const FOCUS := Vector3(1132,8,-2120)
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

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([Vector3(1101.5450,4.8772,-2060.0000), Vector3(1103.2970,4.8774,-2061.4930), Vector3(1108.9290,4.8767,-2066.2940), Vector3(1114.5620,4.8847,-2071.0940)]),"Garcia Lago",false)
	await pair(PackedVector3Array([Vector3(1114.5620,4.8847,-2071.0940), Vector3(1120.1450,4.8839,-2075.7440), Vector3(1125.7280,4.8799,-2080.3930), Vector3(1131.3110,4.8784,-2085.0430), Vector3(1136.8940,4.8779,-2089.6920), Vector3(1142.4780,4.8781,-2094.3410), Vector3(1148.0610,4.8782,-2098.9910), Vector3(1153.6440,4.8775,-2103.6400), Vector3(1159.2270,4.8834,-2108.2900)]),"Garcia Lago",false)
	await pair(PackedVector3Array([Vector3(1173.2290,4.9133,-2134.2150), Vector3(1177.1370,4.8893,-2138.7430), Vector3(1176.4490,4.8730,-2145.1020), Vector3(1175.7610,4.8678,-2151.4620), Vector3(1174.6990,4.8689,-2157.4730), Vector3(1173.6370,4.8786,-2163.4850), Vector3(1172.5750,4.9010,-2169.4960), Vector3(1172.0300,4.9272,-2173.8280), Vector3(1171.4850,4.9687,-2178.1590), Vector3(1171.0100,5.0142,-2182.2890), Vector3(1170.5360,5.0483,-2186.4200), Vector3(1165.0910,5.0965,-2187.1160), Vector3(1160.8940,5.1296,-2183.6790), Vector3(1157.3590,5.1842,-2180.2030), Vector3(1153.8240,5.1807,-2176.7260), Vector3(1149.7220,5.1620,-2171.4780), Vector3(1150.3860,5.1328,-2167.2850), Vector3(1153.6370,5.0992,-2163.0110), Vector3(1156.8890,5.0581,-2158.7370), Vector3(1158.8880,5.0243,-2155.4420), Vector3(1160.8870,4.9959,-2152.1470), Vector3(1162.2870,4.9698,-2148.4520), Vector3(1163.6880,4.9492,-2144.7560), Vector3(1163.3930,4.9518,-2137.4950)]),"vuelta de aparcamiento",false)
	await pair(PackedVector3Array([Vector3(1121.7100,4.5670,-2064.4370), Vector3(1127.1630,4.5807,-2069.1900), Vector3(1132.6160,4.5896,-2073.9420), Vector3(1138.0680,4.6353,-2078.6940), Vector3(1143.5210,4.6201,-2083.4470), Vector3(1148.9740,4.5927,-2088.1990), Vector3(1154.4260,4.5404,-2092.9520), Vector3(1159.8790,4.5082,-2097.7040), Vector3(1165.3320,4.5302,-2102.4560), Vector3(1170.7840,4.6381,-2107.2090), Vector3(1176.2370,4.6780,-2111.9610), Vector3(1179.3470,4.7720,-2115.8310), Vector3(1182.4570,4.8269,-2119.7000), Vector3(1183.2460,4.9292,-2126.6010)]),"paseo original",true)
	if not OS.get_cmdline_user_args().has("control"):
		await pair(PackedVector3Array([Vector3(1178.66667,5.0,-2114.16667), Vector3(1181.50000,5.0,-2114.16667), Vector3(1184.83333,5.0,-2115.83333), Vector3(1187.83333,5.0,-2118.16667), Vector3(1190.16667,5.0,-2120.33333), Vector3(1190.83333,5.0,-2122.66667)]),"acceso publico desde Segunda Playa",false)
		await pair(PackedVector3Array([Vector3(1182.33333,5.0,-2140.00000), Vector3(1183.66667,5.0,-2139.66667), Vector3(1186.50000,5.0,-2138.83333), Vector3(1189.33333,5.0,-2137.50000), Vector3(1191.50000,5.0,-2136.33333)]),"acceso norte a la plataforma",false)
		await pair(PackedVector3Array([Vector3(1186.3333,4.9567,-2125.3333), Vector3(1189.8333,5.0284,-2125.1667), Vector3(1192.3333,5.1029,-2126.0000), Vector3(1194.0000,5.1668,-2127.5000), Vector3(1195.6667,5.2195,-2129.0000)]),"gradas del mirador",true)
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"sin capa de calle ni fachada suelta")
		var ids := ["hotel_chiqui","chiqui_mirador"]
		var probes := [Vector3(1111.147,31,-2142.844),Vector3(1198,11,-2128)]
		for i in range(ids.size()):
			_check(item_count(ch,ids[i])==1,"una instancia de " + ids[i])
			_check(site_id(item_at(probes[i],probes[i]-Vector3.UP*30,4))==ids[i],"ID de colision " + ids[i])
		var foot := item_at(Vector3(1200,5.74,-2131),Vector3(1213,5.74,-2131),4)
		_check(site_id(foot)=="chiqui_mirador","barandilla de borde solida")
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
	print("CHIQUI_RESULT failures=",fails)
	quit(1 if fails else 0)
