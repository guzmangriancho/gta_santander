extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/SanLorenzoSmokeTest.gd
const HOME := Vector2i(19,8)
const FOCUS := Vector3(-5027,66,1466)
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

func san_tree_count() -> int:
	var n := 0
	for chunk: WorldChunk in wm._loaded_chunks.values():
		n += item_count(chunk,"san_lorenzo_arbol_")
	return n

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(-5018.369000,65.265,1446.428000),
		Vector3(-5020.624333,64.929,1446.712000),
		Vector3(-5022.879667,64.649,1446.996000),
		Vector3(-5025.135000,64.328,1447.280000),
		Vector3(-5027.386667,64.099,1448.266333),
		Vector3(-5029.638333,63.840,1449.252667),
		Vector3(-5031.890000,63.632,1450.239000),
		Vector3(-5034.142000,63.318,1451.225000),
		Vector3(-5036.394000,63.079,1452.211000),
		Vector3(-5038.646000,62.719,1453.197000),
		Vector3(-5040.897667,62.464,1454.183333),
		Vector3(-5043.149333,62.098,1455.169667),
		Vector3(-5045.401000,61.572,1456.156000),
		Vector3(-5046.766000,61.447,1457.508000),
		Vector3(-5048.131000,61.084,1458.860000),
		Vector3(-5049.496500,60.875,1460.212000),
		Vector3(-5050.862000,60.543,1461.564000),
		Vector3(-5051.308500,60.926,1464.041500),
		Vector3(-5051.755000,61.134,1466.519000),
		Vector3(-5051.141500,61.443,1468.397000),
		Vector3(-5050.528000,61.715,1470.275000),
		Vector3(-5049.914000,61.778,1472.153000),
		Vector3(-5049.300000,61.880,1474.031000),
		Vector3(-5048.157500,61.971,1475.831000),
		Vector3(-5047.015000,61.943,1477.631000),
		Vector3(-5045.872500,61.914,1479.431000),
		Vector3(-5044.730000,61.825,1481.231000),
		Vector3(-5042.765000,61.998,1482.169667),
		Vector3(-5040.800000,62.147,1483.108333),
		Vector3(-5038.835000,62.281,1484.047000),
		Vector3(-5036.492500,62.557,1484.026500),
		Vector3(-5034.150000,62.622,1484.006000),
		Vector3(-5031.968000,62.834,1483.506667),
		Vector3(-5029.786000,62.839,1483.007333),
		Vector3(-5027.604000,62.988,1482.508000),
		Vector3(-5025.106000,63.098,1481.775500),
		Vector3(-5022.608000,63.347,1481.043000),
		Vector3(-5020.110000,63.577,1480.311000),
		Vector3(-5017.612000,63.722,1479.579000),
		Vector3(-5015.339000,63.858,1478.906667),
		Vector3(-5013.066000,64.001,1478.234333),
		Vector3(-5010.793000,64.228,1477.562000),
		Vector3(-5008.520333,64.478,1476.889333),
		Vector3(-5006.247667,64.774,1476.216667),
		Vector3(-5003.975000,65.126,1475.544000),
		Vector3(-5005.013600,65.279,1472.769900),
		Vector3(-5006.052200,65.418,1469.995800),
		Vector3(-5007.090800,65.458,1467.221700),
		Vector3(-5008.129400,65.520,1464.447600),
		Vector3(-5009.168000,65.566,1461.673500),
		Vector3(-5010.206600,65.607,1458.899400),
		Vector3(-5011.245200,65.620,1456.125300),
		Vector3(-5012.283800,65.657,1453.351200),
		Vector3(-5013.322400,65.703,1450.577100),
		Vector3(-5014.361000,65.718,1447.803000),
		Vector3(-5012.977000,65.813,1449.272000),
		Vector3(-5012.226667,65.779,1451.461333),
		Vector3(-5011.476333,65.740,1453.650667),
		Vector3(-5010.726000,65.698,1455.840000),
		Vector3(-5009.976000,65.671,1458.029333),
		Vector3(-5009.226000,65.649,1460.218667),
		Vector3(-5008.476000,65.595,1462.408000),
		Vector3(-5007.726000,65.548,1464.597333),
		Vector3(-5006.976000,65.493,1466.786667),
		Vector3(-5006.226000,65.456,1468.976000),
		Vector3(-5005.475667,65.373,1471.165333),
		Vector3(-5004.725333,65.259,1473.354667),
		Vector3(-5003.975000,65.126,1475.544000),
		Vector3(-5003.375000,64.927,1477.629333),
		Vector3(-5002.775000,64.711,1479.714667),
		Vector3(-5002.175000,64.444,1481.800000),
		Vector3(-5001.574667,64.186,1483.885000),
		Vector3(-5000.974333,63.971,1485.970000),
		Vector3(-5000.374000,63.734,1488.055000)
	]),"church loop",true)
	await pair(PackedVector3Array([
		Vector3(-5018.368900,65.265,1446.428300),
		Vector3(-5016.835133,65.601,1444.185767),
		Vector3(-5015.301367,65.943,1441.943233),
		Vector3(-5013.767600,66.331,1439.700700),
		Vector3(-5012.399767,66.534,1438.115467),
		Vector3(-5011.031933,66.764,1436.530233),
		Vector3(-5009.664100,66.972,1434.945000),
		Vector3(-5008.549850,66.837,1433.229400),
		Vector3(-5007.435600,66.743,1431.513800),
		Vector3(-5006.366200,66.723,1430.225400),
		Vector3(-5005.296800,66.520,1428.937000),
		Vector3(-5003.379650,66.424,1427.440750),
		Vector3(-5001.462500,66.399,1425.944500),
		Vector3(-4999.634075,66.392,1424.616700),
		Vector3(-4997.805650,66.295,1423.288900),
		Vector3(-4995.977225,66.273,1421.961100),
		Vector3(-4994.148800,66.287,1420.633300),
		Vector3(-4991.807429,66.377,1419.251729),
		Vector3(-4989.466057,66.411,1417.870157),
		Vector3(-4987.124686,66.486,1416.488586),
		Vector3(-4984.783314,66.483,1415.107014),
		Vector3(-4982.441943,66.396,1413.725443),
		Vector3(-4980.100571,66.295,1412.343871),
		Vector3(-4977.759200,66.128,1410.962300),
		Vector3(-4975.296000,66.022,1409.614233),
		Vector3(-4972.832800,65.901,1408.266167),
		Vector3(-4970.369600,65.794,1406.918100),
		Vector3(-4967.547267,65.999,1406.051333),
		Vector3(-4964.724933,66.249,1405.184567),
		Vector3(-4961.902600,66.544,1404.317800),
		Vector3(-4959.304367,66.837,1403.474667),
		Vector3(-4956.706133,67.186,1402.631533),
		Vector3(-4954.107900,67.567,1401.788400),
		Vector3(-4952.029025,67.683,1400.693650),
		Vector3(-4949.950150,67.835,1399.598900),
		Vector3(-4947.871275,68.002,1398.504150),
		Vector3(-4945.792400,68.097,1397.409400)
	]),"trailhead",true)
	await pair(PackedVector3Array([
		Vector3(-5041.727000,55.876,1507.752000),
		Vector3(-5042.615667,55.922,1505.948333),
		Vector3(-5043.504333,55.922,1504.144667),
		Vector3(-5044.393000,55.875,1502.341000),
		Vector3(-5045.281333,55.840,1500.537667),
		Vector3(-5046.169667,56.062,1498.734333),
		Vector3(-5047.058000,56.395,1496.931000),
		Vector3(-5047.946667,56.755,1495.127333),
		Vector3(-5048.835333,57.201,1493.323667),
		Vector3(-5049.724000,57.719,1491.520000),
		Vector3(-5051.024000,58.401,1488.885500),
		Vector3(-5052.324000,58.986,1486.251000),
		Vector3(-5053.623500,59.572,1483.616000),
		Vector3(-5054.923000,60.090,1480.981000),
		Vector3(-5055.993000,60.299,1478.804000),
		Vector3(-5057.063000,60.325,1476.627000),
		Vector3(-5058.307000,60.059,1474.093000),
		Vector3(-5060.596000,59.650,1473.980000),
		Vector3(-5062.140000,59.182,1473.054000),
		Vector3(-5062.953000,58.693,1471.857000)
	]),"western stairs",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk = wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
		_check(item_count(ch,"san_lorenzo_exterior")==1 and san_tree_count()==8,"one church exterior and eight nearby trees")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no street surfaces or loose facade overlays")
		var nave_from:=Vector3(-5027.0,97,1467.0)
		var nave_to:=Vector3(-5027.0,64,1467.0)
		var nave:=item_at(nave_from,nave_to,4)
		_check(site_id(nave)=="san_lorenzo_exterior" and absf(nave.position.y-74.58)<.05,"nave collider and elevation")
		var tower:=item_at(Vector3(-5043.07,97,1472.78),Vector3(-5043.07,64,1472.78),4)
		_check(site_id(tower)=="san_lorenzo_exterior" and absf(tower.position.y-85.64)<.05,"bell tower collider and elevation")
		var parish:=item_at(Vector3(-5015.52,97,1464.09),Vector3(-5015.52,64,1464.09),4)
		_check(site_id(parish)=="san_lorenzo_exterior" and absf(parish.position.y-71.52)<.05,"attached annex collider and elevation")
		var street:=item_at(Vector3(-5049.3,82,1474.03),Vector3(-5049.3,54,1474.03),7)
		_check(not street.is_empty() and site_id(street)=="","native street unaffected under west facade")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides church and native buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores church and native buildings")
		wm.reload_asset_zones();await physics_frame
		_check(item_count(ch,"san_lorenzo_exterior")==1 and san_tree_count()==8,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS);ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"san_lorenzo_exterior")==1 and san_tree_count()==8,"streaming reload without duplicates")
		_check(site_id(item_at(nave_from,nave_to,4))=="san_lorenzo_exterior","church collider restored after streaming")
	print("SAN_LORENZO_RESULT failures=",fails)
	quit(1 if fails else 0)
