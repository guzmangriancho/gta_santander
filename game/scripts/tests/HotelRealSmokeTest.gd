extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/HotelRealSmokeTest.gd
const HOME := Vector2i(32,12)
const FOCUS := Vector3(1536,65,-420)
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

func hotel(x:float,y:float,z:float) -> Vector3:
	return Vector3(1536+.946*x+.324*z,y,-420-.324*x+.946*z)

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(1473.394000,55.6384,-497.342000),
		Vector3(1475.677333,55.5880,-497.997000),
		Vector3(1477.960667,55.4582,-498.652000),
		Vector3(1480.244000,55.2662,-499.307000),
		Vector3(1482.527333,55.0970,-499.962000),
		Vector3(1484.810667,55.0091,-500.617000),
		Vector3(1487.094000,54.9326,-501.272000),
		Vector3(1489.377333,54.8621,-501.927000),
		Vector3(1491.660667,54.8117,-502.582000),
		Vector3(1493.944000,54.7504,-503.237000),
		Vector3(1496.227667,54.6937,-503.892000),
		Vector3(1498.511333,54.6367,-504.547000),
		Vector3(1500.795000,54.5281,-505.202000),
		Vector3(1503.078333,54.4308,-505.857000),
		Vector3(1505.361667,54.3776,-506.512000),
		Vector3(1507.645000,54.3019,-507.167000),
		Vector3(1509.928333,54.2330,-507.822000),
		Vector3(1512.211667,54.1679,-508.477000),
		Vector3(1514.495000,54.0681,-509.132000),
		Vector3(1516.778333,53.9823,-509.787000),
		Vector3(1519.061667,53.8918,-510.442000),
		Vector3(1521.345000,53.7982,-511.097000),
		Vector3(1523.628333,53.6959,-511.752000),
		Vector3(1525.911667,53.6250,-512.407000),
		Vector3(1528.195000,53.5513,-513.062000),
		Vector3(1530.478333,53.4648,-513.717000),
		Vector3(1532.761667,53.4020,-514.372000),
		Vector3(1535.045000,53.2835,-515.027000),
		Vector3(1537.328333,53.1518,-515.682000),
		Vector3(1539.611667,53.0579,-516.337000),
		Vector3(1541.895000,52.9552,-516.992000),
		Vector3(1544.178667,52.8581,-517.647000),
		Vector3(1546.462333,52.7909,-518.302000),
		Vector3(1548.746000,52.7123,-518.957000),
		Vector3(1551.029333,52.6548,-519.612000),
		Vector3(1553.312667,52.5863,-520.267000),
		Vector3(1555.596000,52.4373,-520.922000),
		Vector3(1557.879333,52.3058,-521.577000),
		Vector3(1560.162667,52.2182,-522.232000),
		Vector3(1562.446000,52.0977,-522.887000),
		Vector3(1564.729333,52.0079,-523.542000),
		Vector3(1567.012667,51.9308,-524.197000),
		Vector3(1569.296000,51.8377,-524.852000),
	]),"Perez Galdos",true)
	await pair(PackedVector3Array([
		Vector3(1487.447000,62.8859,-416.608000),
		Vector3(1489.661000,62.8935,-417.283667),
		Vector3(1491.875000,62.9081,-417.959333),
		Vector3(1494.089000,62.9258,-418.635000),
		Vector3(1496.303000,62.9347,-419.311000),
		Vector3(1498.517000,62.9438,-419.987000),
		Vector3(1500.731000,62.9472,-420.663000),
		Vector3(1502.945000,62.9648,-421.339000),
		Vector3(1505.159000,62.9696,-422.015000),
		Vector3(1507.373000,62.9742,-422.691000),
		Vector3(1509.587000,62.9765,-423.366667),
		Vector3(1511.801000,62.9779,-424.042333),
		Vector3(1514.015000,62.9774,-424.718000),
		Vector3(1516.229000,62.9688,-425.393667),
		Vector3(1518.443000,62.9695,-426.069333),
		Vector3(1520.657000,62.9604,-426.745000),
		Vector3(1522.871000,62.9424,-427.421000),
		Vector3(1525.085000,62.9284,-428.097000),
		Vector3(1527.299000,62.9084,-428.773000),
		Vector3(1526.697500,62.8823,-431.346000),
		Vector3(1526.096000,62.8582,-433.919000),
		Vector3(1525.494500,62.7798,-436.492500),
		Vector3(1524.893000,62.6818,-439.066000),
		Vector3(1524.291500,62.5674,-441.639000),
		Vector3(1523.690000,62.4316,-444.212000),
	]),"Arrival court",true)
	await pair(PackedVector3Array([
		Vector3(1546.924000,61.7912,-457.233000),
		Vector3(1550.398000,61.9278,-456.656000),
		Vector3(1552.108500,62.0691,-455.357500),
		Vector3(1553.819000,62.1499,-454.059000),
		Vector3(1554.539000,62.2105,-451.965333),
		Vector3(1555.259000,62.2701,-449.871667),
		Vector3(1555.979000,62.3143,-447.778000),
		Vector3(1556.699333,62.3612,-445.684333),
		Vector3(1557.419667,62.3964,-443.590667),
		Vector3(1558.140000,62.4240,-441.497000),
		Vector3(1558.860000,62.4471,-439.403333),
		Vector3(1559.580000,62.4608,-437.309667),
		Vector3(1560.300000,62.4744,-435.216000),
		Vector3(1561.020000,62.4809,-433.122667),
		Vector3(1561.740000,62.4873,-431.029333),
		Vector3(1562.460000,62.4944,-428.936000),
		Vector3(1563.180333,62.4992,-426.842333),
		Vector3(1563.900667,62.4983,-424.748667),
		Vector3(1564.621000,62.4559,-422.655000),
		Vector3(1565.341000,62.4140,-420.561333),
		Vector3(1566.061000,62.3700,-418.467667),
		Vector3(1566.781000,62.3254,-416.374000),
	]),"East side",true)
	await pair(PackedVector3Array([
		Vector3(1487.447000,62.8859,-416.608000),
		Vector3(1488.495333,62.9103,-414.963667),
		Vector3(1489.543667,62.9120,-413.319333),
		Vector3(1490.592000,62.9137,-411.675000),
		Vector3(1491.640667,62.9155,-410.030667),
		Vector3(1492.689333,62.9161,-408.386333),
		Vector3(1493.738000,62.9151,-406.742000),
		Vector3(1495.727000,62.9085,-404.938000),
		Vector3(1497.716000,62.7786,-403.134000),
		Vector3(1499.705500,62.6563,-401.329500),
		Vector3(1501.695000,62.5043,-399.525000),
		Vector3(1502.493667,62.2388,-397.559000),
		Vector3(1503.292333,61.9956,-395.593000),
		Vector3(1504.091000,61.7971,-393.627000),
		Vector3(1504.889333,61.5741,-391.661000),
		Vector3(1505.687667,61.3501,-389.695000),
		Vector3(1506.486000,61.1207,-387.729000),
		Vector3(1507.205667,60.8685,-385.690333),
		Vector3(1507.925333,60.6008,-383.651667),
		Vector3(1508.645000,60.3517,-381.613000),
		Vector3(1509.364667,60.1095,-379.574667),
		Vector3(1510.084333,59.8768,-377.536333),
		Vector3(1510.804000,59.6197,-375.498000),
		Vector3(1511.524000,59.3400,-373.459333),
		Vector3(1512.244000,59.0530,-371.420667),
		Vector3(1512.964000,58.7458,-369.382000),
		Vector3(1513.683667,58.4028,-367.343667),
		Vector3(1514.403333,58.0598,-365.305333),
		Vector3(1515.123000,57.6716,-363.267000),
		Vector3(1515.842667,57.2833,-361.228333),
		Vector3(1516.562333,56.8793,-359.189667),
		Vector3(1517.282000,56.4465,-357.151000),
		Vector3(1518.105500,55.9484,-354.838500),
		Vector3(1518.929000,55.3825,-352.526000),
		Vector3(1520.276333,55.0995,-350.973333),
		Vector3(1521.623667,54.8209,-349.420667),
		Vector3(1522.971000,54.5496,-347.868000),
		Vector3(1525.566500,54.4260,-347.304500),
		Vector3(1528.162000,54.3022,-346.741000),
		Vector3(1530.978500,53.9994,-346.437000),
		Vector3(1533.795000,53.7006,-346.133000),
		Vector3(1536.282000,53.4601,-346.198667),
		Vector3(1538.769000,53.2413,-346.264333),
		Vector3(1541.256000,53.0126,-346.330000),
		Vector3(1543.715000,52.7683,-346.329000),
		Vector3(1546.174000,52.5452,-346.328000),
		Vector3(1548.898000,51.9171,-345.169000),
		Vector3(1550.075000,51.2663,-342.993000),
		Vector3(1550.846000,50.5973,-340.664000),
		Vector3(1551.009000,50.0565,-338.252000),
		Vector3(1549.030000,49.5033,-335.106000),
		Vector3(1547.257333,49.4085,-334.139667),
		Vector3(1545.484667,49.3179,-333.173333),
		Vector3(1543.712000,49.2413,-332.207000),
		Vector3(1541.939333,49.2011,-331.240667),
		Vector3(1540.166667,49.1810,-330.274333),
		Vector3(1538.394000,49.1571,-329.308000),
	]),"Garden lane",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(item_count(ch,"hotel_real_recinto")==1,"one complete hotel")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no additional streets or loose facades")
		var a:=hotel(-15,91,12); var b:=hotel(-15,59,12)
		var hit:=item_at(a,b,4)
		_check(site_id(hit)=="hotel_real_recinto" and absf(hit.position.y-86.36)<.03,"main roof height and collider ID")
		_check(site_id(item_at(hotel(-12,65,23),hotel(-12,65,14),4))=="hotel_real_recinto","garden arcade collider")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides building")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores building")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"hotel_real_recinto")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"hotel_real_recinto")==1,"streaming reload without duplicates")
		_check(site_id(item_at(a,b,4))=="hotel_real_recinto","roof collider restored")
	print("HOTEL_REAL_RESULT failures=",fails)
	quit(1 if fails else 0)
