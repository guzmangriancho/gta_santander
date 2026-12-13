extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/SanRoqueSmokeTest.gd
const HOME := Vector2i(31,14)
const FOCUS := Vector3(1263,25,-1078)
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
	if not OS.get_cmdline_user_args().has("site-only"):
		await pair(PackedVector3Array([Vector3(1104.0980,34.839,-1060.0000),Vector3(1104.1907,35.010,-1058.4960),Vector3(1104.2833,35.175,-1056.9920),Vector3(1104.3760,35.341,-1055.4880),Vector3(1104.4660,35.515,-1054.0220),Vector3(1104.5560,35.692,-1052.5560),Vector3(1104.6460,35.866,-1051.0900),Vector3(1104.7360,36.046,-1049.6240),Vector3(1104.8260,36.238,-1048.1580),Vector3(1104.9162,36.429,-1046.6920),Vector3(1105.0064,36.620,-1045.2260),Vector3(1105.0966,36.801,-1043.7600),Vector3(1105.1868,36.983,-1042.2940),Vector3(1105.2770,37.171,-1040.8280),Vector3(1105.3672,37.351,-1039.3622),Vector3(1105.4574,37.520,-1037.8964),Vector3(1105.5476,37.704,-1036.4306),Vector3(1105.6378,37.892,-1034.9648),Vector3(1105.7280,38.071,-1033.4990),Vector3(1105.8182,38.255,-1032.0330),Vector3(1105.9084,38.475,-1030.5670),Vector3(1105.9986,38.692,-1029.1010),Vector3(1106.0888,38.907,-1027.6350),Vector3(1106.1790,39.141,-1026.1690),Vector3(1106.2690,39.397,-1024.7030),Vector3(1106.3590,39.655,-1023.2370),Vector3(1106.4490,39.913,-1021.7710),Vector3(1106.5390,40.129,-1020.3050),Vector3(1106.6290,40.343,-1018.8390),Vector3(1106.7192,40.558,-1017.3730),Vector3(1106.8094,40.755,-1015.9070),Vector3(1106.8996,40.864,-1014.4410),Vector3(1106.9898,40.949,-1012.9750),Vector3(1107.0800,41.033,-1011.5090)]),"c_31_13 822499710",true)
		await pair(PackedVector3Array([Vector3(1308.0000,17.910,-1113.2380),Vector3(1307.6600,17.927,-1113.2680),Vector3(1305.8678,18.017,-1113.4245),Vector3(1304.0755,18.112,-1113.5810),Vector3(1302.2832,18.204,-1113.7375),Vector3(1300.4910,18.269,-1113.8940),Vector3(1298.6988,18.337,-1114.0505),Vector3(1296.9065,18.396,-1114.2070),Vector3(1295.1142,18.434,-1114.3635),Vector3(1293.3220,18.473,-1114.5200),Vector3(1291.6135,18.492,-1114.6570),Vector3(1289.9050,18.504,-1114.7940),Vector3(1288.1965,18.517,-1114.9310),Vector3(1286.4880,18.535,-1115.0680),Vector3(1284.7795,18.559,-1115.2047),Vector3(1283.0710,18.583,-1115.3415),Vector3(1281.3625,18.645,-1115.4783),Vector3(1279.6540,18.705,-1115.6150),Vector3(1277.9455,18.765,-1115.7520),Vector3(1276.2370,18.847,-1115.8890),Vector3(1274.5285,18.932,-1116.0260),Vector3(1272.8200,19.014,-1116.1630),Vector3(1271.1115,19.073,-1116.3000),Vector3(1269.4030,19.145,-1116.4370),Vector3(1267.6945,19.214,-1116.5740),Vector3(1265.9860,19.275,-1116.7110)]),"c_31_14 1024956406",true)
		await pair(PackedVector3Array([Vector3(1248.2010,21.250,-1130.6400),Vector3(1248.0323,21.156,-1129.1997),Vector3(1247.8637,21.022,-1127.7593),Vector3(1247.6950,20.890,-1126.3190),Vector3(1247.5263,20.793,-1124.8783),Vector3(1247.3577,20.748,-1123.4377),Vector3(1247.1890,20.702,-1121.9970)]),"c_31_14 1024956408",true)
		await pair(PackedVector3Array([Vector3(1234.8370,22.096,-1110.8740),Vector3(1236.4247,22.093,-1110.6720),Vector3(1238.0123,22.090,-1110.4700),Vector3(1239.6000,21.926,-1110.2680),Vector3(1241.1877,21.763,-1110.0660),Vector3(1242.7753,21.596,-1109.8640),Vector3(1244.3630,21.198,-1109.6620),Vector3(1245.6150,20.854,-1109.4950)]),"c_31_14 1024956410",true)
		await pair(PackedVector3Array([Vector3(1415.8410,11.833,-1101.2820),Vector3(1414.2387,11.952,-1101.4783),Vector3(1412.6363,12.076,-1101.6747),Vector3(1411.0340,12.217,-1101.8710)]),"c_32_14 1024956405",true)
		await pair(PackedVector3Array([Vector3(1402.2110,13.106,-1102.9430),Vector3(1400.7434,13.251,-1103.1228),Vector3(1399.2758,13.391,-1103.3026),Vector3(1397.8082,13.515,-1103.4824),Vector3(1396.3406,13.599,-1103.6622),Vector3(1394.8730,13.683,-1103.8420),Vector3(1393.4052,13.770,-1104.0220),Vector3(1391.9374,13.829,-1104.2020),Vector3(1390.4696,13.877,-1104.3820),Vector3(1389.0018,13.924,-1104.5620),Vector3(1387.5340,13.970,-1104.7420),Vector3(1386.0664,14.003,-1104.9218),Vector3(1384.5988,14.031,-1105.1016),Vector3(1383.1312,14.055,-1105.2814),Vector3(1381.6636,14.093,-1105.4612),Vector3(1380.1960,14.124,-1105.6410),Vector3(1378.7284,14.156,-1105.8208),Vector3(1377.2608,14.211,-1106.0006),Vector3(1375.7932,14.260,-1106.1804),Vector3(1374.3256,14.302,-1106.3602),Vector3(1372.8580,14.345,-1106.5400),Vector3(1371.3904,14.404,-1106.7198),Vector3(1369.9228,14.452,-1106.8996),Vector3(1368.4552,14.498,-1107.0794),Vector3(1366.9876,14.550,-1107.2592),Vector3(1365.5200,14.604,-1107.4390),Vector3(1364.0524,14.662,-1107.6188),Vector3(1362.5848,14.724,-1107.7986),Vector3(1361.1172,14.794,-1107.9784),Vector3(1359.6496,14.867,-1108.1582),Vector3(1358.1820,14.955,-1108.3380),Vector3(1356.7142,15.061,-1108.5180),Vector3(1355.2464,15.170,-1108.6980),Vector3(1353.7786,15.287,-1108.8780),Vector3(1352.3108,15.429,-1109.0580),Vector3(1350.8430,15.575,-1109.2380),Vector3(1349.3754,15.721,-1109.4178),Vector3(1347.9078,15.878,-1109.5976),Vector3(1346.4402,16.036,-1109.7774),Vector3(1344.9726,16.194,-1109.9572),Vector3(1343.5050,16.354,-1110.1370),Vector3(1341.7128,16.520,-1110.2935),Vector3(1339.9205,16.682,-1110.4500),Vector3(1338.1282,16.844,-1110.6065),Vector3(1336.3360,16.952,-1110.7630),Vector3(1334.5437,17.058,-1110.9195),Vector3(1332.7515,17.164,-1111.0760),Vector3(1330.9592,17.244,-1111.2325),Vector3(1329.1670,17.305,-1111.3890),Vector3(1327.3747,17.368,-1111.5455),Vector3(1325.5825,17.421,-1111.7020),Vector3(1323.7903,17.457,-1111.8585),Vector3(1321.9980,17.493,-1112.0150),Vector3(1320.2058,17.524,-1112.1717),Vector3(1318.4135,17.550,-1112.3285),Vector3(1316.6213,17.592,-1112.4853),Vector3(1314.8290,17.636,-1112.6420),Vector3(1313.1218,17.673,-1112.7910),Vector3(1311.4145,17.751,-1112.9400),Vector3(1309.7072,17.833,-1113.0890),Vector3(1308.0000,17.910,-1113.2380)]),"c_32_14 1024956406",true)
		await pair(PackedVector3Array([Vector3(1405.6930,12.754,-1102.5210),Vector3(1403.9520,12.933,-1102.7320),Vector3(1402.2110,13.106,-1102.9430)]),"c_32_14 1024956407",true)
		await pair(PackedVector3Array([Vector3(1348.0800,15.259,-1097.7880),Vector3(1346.5127,15.462,-1097.9990),Vector3(1344.9453,15.667,-1098.2100),Vector3(1343.3780,15.852,-1098.4210)]),"c_32_14 1298336799",true)
	if not OS.get_cmdline_user_args().has("control"):
		for k in [Vector2i(31,13),Vector2i(31,14),Vector2i(32,13),Vector2i(32,14)]:
			var checked:WorldChunk=wm._loaded_chunks[k]
			var overlay:ZoneOverlayRenderer=checked.get_node("ZoneOverlay")
			_check(overlay._surf_root.get_child_count()==0 and overlay._manual_facade_root.get_child_count()==0,"no new road layers or separate facades "+str(k))
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var w:WorldChunk=wm._loaded_chunks[Vector2i(31,13)]
		_check(item_count(ch,"san_roque_auditorio")==1 and item_count(w,"los_pinares_bolera")==1,"one auditorium and one court")
		var top := item_at(Vector3(1165.6,40,-1046.25),Vector3(1165.6,29,-1046.25),4)
		_check(site_id(top)=="los_pinares_bolera" and absf(top.position.y-32.07)<.025,"court collider and level")
		_check(site_id(item_at(Vector3(1250,31,-1081),Vector3(1250,17,-1081),4))=="san_roque_auditorio","auditorium shell collider")
		var deck:=item_at(Vector3(1247,22.0,-1080),Vector3(1247,17.0,-1080),7)
		_check(site_id(deck)=="san_roque_auditorio" and absf(deck.position.y-20.92)<.025,"auditorium deck above terrain")
		await pair(PackedVector3Array([Vector3(1165.6000,32.070,-1062.0000),Vector3(1165.6000,32.070,-1060.2778),Vector3(1165.6000,32.070,-1058.5556),Vector3(1165.6000,32.070,-1056.8333),Vector3(1165.6000,32.070,-1055.1111),Vector3(1165.6000,32.070,-1053.3889),Vector3(1165.6000,32.070,-1051.6667),Vector3(1165.6000,32.070,-1049.9444),Vector3(1165.6000,32.070,-1048.2222),Vector3(1165.6000,32.070,-1046.5000),Vector3(1165.6000,32.070,-1044.7778),Vector3(1165.6000,32.070,-1043.0556),Vector3(1165.6000,32.070,-1041.3333),Vector3(1165.6000,32.070,-1039.6111),Vector3(1165.6000,32.070,-1037.8889),Vector3(1165.6000,32.070,-1036.1667),Vector3(1165.6000,32.070,-1034.4444),Vector3(1165.6000,32.070,-1032.7222),Vector3(1165.6000,32.070,-1031.0000)]),"court crosses chunk seam without jumps")
		await pair(PackedVector3Array([Vector3(1251.3029,18.7200,-1092.9804),Vector3(1251.1713,18.7200,-1091.9891),Vector3(1251.0726,18.8029,-1091.2456),Vector3(1250.9739,19.1140,-1090.5022),Vector3(1250.8554,19.4872,-1089.6100),Vector3(1250.7370,19.8604,-1088.7178),Vector3(1250.6185,20.2337,-1087.8256),Vector3(1250.5001,20.6069,-1086.9335),Vector3(1250.4014,20.9179,-1086.1900),Vector3(1250.2763,20.9200,-1085.2483),Vector3(1250.0921,20.9200,-1083.8604),Vector3(1249.8420,20.9200,-1081.9770)]),"auditorium stair and deck without jumps")
		await pair(PackedVector3Array([Vector3(1151,32,-1060.30),Vector3(1154,32,-1060.30),Vector3(1157,32,-1060.30),Vector3(1159,32,-1060.30),Vector3(1160.8,32.06,-1060.30),Vector3(1162.5,32.07,-1060.30),Vector3(1165.6,32.07,-1060.30)]),"court west entrance without jumps")
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores buildings")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"san_roque_auditorio")==1 and item_count(w,"los_pinares_bolera")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME];w=wm._loaded_chunks[Vector2i(31,13)]
		_check(item_count(ch,"san_roque_auditorio")==1 and item_count(w,"los_pinares_bolera")==1,"streaming reload without duplicates")
		_check(site_id(item_at(Vector3(1165.6,40,-1046.25),Vector3(1165.6,29,-1046.25),4))=="los_pinares_bolera","court collider restored")
	print("SAN_ROQUE_RESULT failures=",fails)
	quit(1 if fails else 0)
