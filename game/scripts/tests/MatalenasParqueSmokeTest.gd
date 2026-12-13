extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MatalenasParqueSmokeTest.gd
const HOME := Vector2i(31,16)
const FOCUS := Vector3(1220,20,-2310)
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
	await pair(PackedVector3Array([Vector3(1282.655,14.306,-2439.330),Vector3(1280.504,14.503,-2439.350),Vector3(1277.479,14.777,-2439.378),Vector3(1272.457,15.011,-2437.660),Vector3(1268.647,15.211,-2436.729),Vector3(1264.837,15.380,-2435.799),Vector3(1260.862,15.420,-2434.543),Vector3(1256.888,15.375,-2433.286),Vector3(1252.918,15.246,-2432.119),Vector3(1248.949,15.116,-2430.951),Vector3(1242.452,14.768,-2428.114),Vector3(1237.421,14.655,-2426.384),Vector3(1232.890,14.680,-2425.305),Vector3(1226.587,14.992,-2425.842),Vector3(1222.230,15.225,-2426.850),Vector3(1218.032,15.378,-2427.700),Vector3(1214.969,15.409,-2427.884),Vector3(1209.784,15.262,-2426.967),Vector3(1205.900,15.236,-2426.682),Vector3(1201.609,15.212,-2426.162),Vector3(1197.317,15.232,-2425.641),Vector3(1190.856,15.340,-2425.702),Vector3(1184.561,15.527,-2427.050),Vector3(1181.010,15.596,-2427.883),Vector3(1175.853,15.863,-2429.865),Vector3(1169.401,16.124,-2430.892),Vector3(1165.030,16.265,-2430.456),Vector3(1160.631,16.179,-2427.110),Vector3(1160.108,16.098,-2423.094),Vector3(1160.221,16.696,-2417.928),Vector3(1162.294,16.999,-2414.854),Vector3(1165.825,17.264,-2411.922),Vector3(1172.102,17.323,-2408.642),Vector3(1176.928,17.380,-2406.663),Vector3(1180.321,17.084,-2406.309),Vector3(1185.486,16.919,-2405.127),Vector3(1189.843,16.966,-2404.120),Vector3(1194.201,17.185,-2403.113),Vector3(1197.912,17.401,-2402.511),Vector3(1201.622,17.672,-2401.909),Vector3(1208.090,17.785,-2401.693),Vector3(1212.534,17.700,-2401.651),Vector3(1216.977,17.567,-2401.609),Vector3(1222.966,17.150,-2402.030),Vector3(1227.016,16.732,-2402.719),Vector3(1231.066,16.312,-2403.408),Vector3(1235.109,16.055,-2403.770),Vector3(1239.152,15.839,-2404.132),Vector3(1243.444,15.575,-2404.741),Vector3(1247.736,15.388,-2405.350),Vector3(1253.269,14.574,-2408.841),Vector3(1258.463,14.269,-2411.691),Vector3(1259.413,14.268,-2412.082),Vector3(1262.997,14.174,-2413.537),Vector3(1266.582,14.001,-2414.991),Vector3(1270.550,14.030,-2415.520),Vector3(1274.518,14.027,-2416.049),Vector3(1281.145,14.124,-2416.464),Vector3(1285.840,14.140,-2416.908)]),"paseo del estanque",true)
	await pair(PackedVector3Array([Vector3(1212.977,18.143,-2261.534),Vector3(1209.957,18.882,-2265.428),Vector3(1207.699,19.231,-2268.692),Vector3(1204.617,19.583,-2272.065),Vector3(1201.647,19.941,-2275.314),Vector3(1199.830,20.168,-2277.297),Vector3(1194.219,20.266,-2273.246),Vector3(1188.609,20.224,-2269.195),Vector3(1186.177,20.476,-2271.173),Vector3(1182.260,20.698,-2271.676),Vector3(1178.220,20.890,-2271.248),Vector3(1174.235,20.983,-2268.898),Vector3(1171.052,21.046,-2264.996),Vector3(1169.947,21.037,-2262.740),Vector3(1169.115,20.946,-2258.605),Vector3(1168.859,20.782,-2254.621)]),"rosaleda",true)
	await pair(PackedVector3Array([Vector3(1244.309,13.088,-2273.758),Vector3(1249.810,12.741,-2276.956),Vector3(1255.310,13.039,-2280.154),Vector3(1260.811,12.950,-2283.352),Vector3(1266.281,12.800,-2287.279),Vector3(1271.751,12.785,-2291.207),Vector3(1277.220,13.115,-2295.134),Vector3(1282.690,13.023,-2299.061),Vector3(1287.999,12.795,-2302.869),Vector3(1293.308,12.333,-2306.676),Vector3(1298.617,11.779,-2310.484),Vector3(1303.999,11.831,-2315.171),Vector3(1308.000,11.922,-2318.655),Vector3(1309.381,11.996,-2319.857),Vector3(1311.805,12.148,-2323.077),Vector3(1311.974,12.718,-2325.586),Vector3(1311.775,12.951,-2327.676),Vector3(1310.217,13.568,-2331.367),Vector3(1308.659,14.005,-2335.058),Vector3(1308.517,14.160,-2338.869),Vector3(1310.638,13.663,-2344.225),Vector3(1315.002,12.182,-2348.210),Vector3(1319.366,10.734,-2352.195),Vector3(1322.812,10.176,-2356.527),Vector3(1325.685,10.023,-2361.054),Vector3(1327.999,10.444,-2367.163),Vector3(1328.529,10.867,-2373.567),Vector3(1326.184,11.093,-2380.508),Vector3(1323.705,10.675,-2386.311),Vector3(1321.225,10.310,-2392.113),Vector3(1318.746,9.992,-2397.916),Vector3(1316.169,9.847,-2403.416),Vector3(1313.745,9.411,-2409.998),Vector3(1311.320,8.852,-2416.579),Vector3(1312.131,8.122,-2419.437)]),"senda hacia el acantilado",true)
	await pair(PackedVector3Array([Vector3(1283.026,16.618,-2450.422),Vector3(1286.899,16.286,-2450.785),Vector3(1290.773,15.888,-2451.148),Vector3(1297.333,15.233,-2451.353),Vector3(1299.053,14.670,-2449.338),Vector3(1299.401,13.308,-2443.326),Vector3(1300.034,12.506,-2439.321),Vector3(1302.284,11.754,-2436.901),Vector3(1303.375,11.398,-2435.924),Vector3(1304.929,10.955,-2435.277),Vector3(1307.084,10.414,-2434.779),Vector3(1308.000,10.216,-2434.731)]),"camino de enlace norte",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		var ids := ["matalenas_estanque","matalenas_jardin"]
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"sin capa vial ni fachada suelta")
		for id: String in ids:_check(item_count(ch,id)==1,"una instancia de " + id)
		var rail := item_at(Vector3(1215,15.22,-2428),Vector3(1215,15.22,-2416),4)
		_check(site_id(rail)=="matalenas_estanque","barandilla de borde solida / ID F6")
		var bed := item_at(Vector3(1215,20,-2416),Vector3(1215,8,-2416),1)
		_check(not bed.is_empty() and bed.position.y < 13.1,"vaso hundido en colision de terreno")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 oculta piezas y edificios nativos")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restaura modelos")
		wm.reload_asset_zones(); await physics_frame
		for id: String in ids:_check(item_count(ch,id)==1,"F5 sin duplicado " + id)
		await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		for id: String in ids:_check(item_count(ch,id)==1,"streaming recupera " + id)
	print("MATALENAS_PARQUE_RESULT failures=",fails)
	quit(1 if fails else 0)
