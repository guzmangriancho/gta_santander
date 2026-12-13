extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/QuintaPinaresSmokeTest.gd
const HOME := Vector2i(32,13)
const FOCUS := Vector3(1565,16,-971)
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

func villa(x:float,y:float,z:float) -> Vector3:
	return Vector3(1560+.897*x-.442*z,y,-961+.442*x+.897*z)

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(1616.953000,23.7220,-887.130000),
		Vector3(1615.577000,23.6280,-887.827750),
		Vector3(1614.201000,23.5326,-888.525500),
		Vector3(1612.825000,23.4379,-889.223250),
		Vector3(1611.449000,23.3634,-889.921000),
		Vector3(1610.073250,23.2941,-890.618500),
		Vector3(1608.697500,23.2254,-891.316000),
		Vector3(1607.321750,23.1508,-892.013500),
		Vector3(1605.946000,23.0701,-892.711000),
		Vector3(1604.570000,22.9887,-893.408750),
		Vector3(1603.194000,22.8878,-894.106500),
		Vector3(1601.818000,22.8265,-894.804250),
		Vector3(1600.442000,22.7632,-895.502000),
		Vector3(1599.066250,22.6967,-896.199500),
		Vector3(1597.690500,22.6313,-896.897000),
		Vector3(1596.314750,22.5696,-897.594500),
		Vector3(1594.939000,22.5079,-898.292000),
		Vector3(1593.563000,22.4480,-898.989750),
		Vector3(1592.187000,22.3943,-899.687500),
		Vector3(1590.811000,22.3342,-900.385250),
		Vector3(1589.435000,22.2660,-901.083000),
		Vector3(1588.182250,22.1982,-901.765750),
		Vector3(1586.929500,22.1411,-902.448500),
		Vector3(1585.676750,22.0857,-903.131250),
		Vector3(1584.424000,22.0303,-903.814000),
		Vector3(1583.171250,21.9731,-904.497000),
		Vector3(1581.918500,21.9076,-905.180000),
		Vector3(1580.665750,21.8353,-905.863000),
		Vector3(1579.413000,21.7630,-906.546000),
		Vector3(1578.160250,21.6907,-907.228750),
		Vector3(1576.907500,21.6091,-907.911500),
		Vector3(1575.654750,21.5261,-908.594250),
		Vector3(1574.402000,21.4431,-909.277000),
		Vector3(1572.995250,21.3534,-910.014750),
		Vector3(1571.588500,21.2605,-910.752500),
		Vector3(1570.181750,21.1676,-911.490250),
		Vector3(1568.775000,21.0746,-912.228000),
		Vector3(1567.494000,20.9355,-913.365667),
		Vector3(1566.213000,20.8087,-914.503333),
		Vector3(1564.932000,20.6851,-915.641000),
		Vector3(1564.517000,20.4707,-917.362667),
		Vector3(1564.102000,20.2563,-919.084333),
		Vector3(1563.687000,20.0279,-920.806000),
		Vector3(1563.594000,19.7971,-922.391333),
		Vector3(1563.501000,19.5663,-923.976667),
		Vector3(1563.408000,19.3373,-925.562000),
		Vector3(1563.442500,19.1060,-927.080750),
		Vector3(1563.477000,18.8747,-928.599500),
		Vector3(1563.511500,18.6510,-930.118250),
		Vector3(1563.546000,18.4590,-931.637000),
		Vector3(1563.580500,18.2671,-933.155500),
		Vector3(1563.615000,18.0758,-934.674000),
		Vector3(1563.649500,17.9160,-936.192500),
		Vector3(1563.684000,17.7640,-937.711000),
		Vector3(1563.818500,17.6233,-939.120000),
		Vector3(1563.953000,17.4955,-940.529000),
		Vector3(1563.843000,17.4009,-941.779500),
		Vector3(1563.733000,17.3063,-943.030000),
		Vector3(1562.299750,17.2568,-943.677250),
		Vector3(1560.866500,17.2103,-944.324500),
		Vector3(1559.433250,17.1638,-944.971750),
		Vector3(1558.000000,17.1337,-945.619000),
		Vector3(1556.566750,17.1086,-946.266250),
		Vector3(1555.133500,17.0809,-946.913500),
		Vector3(1553.700250,17.0533,-947.560750),
		Vector3(1552.267000,17.0209,-948.208000),
		Vector3(1550.833750,16.9838,-948.855250),
		Vector3(1549.400500,16.9467,-949.502500),
		Vector3(1547.967250,16.9065,-950.149750),
		Vector3(1546.534000,16.8342,-950.797000),
		Vector3(1545.100750,16.7640,-951.444250),
		Vector3(1543.667500,16.6938,-952.091500),
		Vector3(1542.234250,16.5859,-952.738750),
		Vector3(1540.801000,16.4451,-953.386000),
	]),"Native rear drive",true)
	await pair(PackedVector3Array([
		Vector3(1491.230000,10.9407,-942.034000),
		Vector3(1492.388000,10.9118,-943.473500),
		Vector3(1493.546000,10.8877,-944.913000),
		Vector3(1494.704000,10.8625,-946.352500),
		Vector3(1495.862000,10.8321,-947.792000),
		Vector3(1497.020000,10.7872,-949.231500),
		Vector3(1498.178000,10.7449,-950.671000),
		Vector3(1499.336000,10.7050,-952.110500),
		Vector3(1500.494000,10.6650,-953.550000),
		Vector3(1501.652000,10.6250,-954.989750),
		Vector3(1502.810000,10.5937,-956.429500),
		Vector3(1503.968000,10.5661,-957.869250),
		Vector3(1505.126000,10.5327,-959.309000),
		Vector3(1506.284000,10.4923,-960.748500),
		Vector3(1507.442000,10.4584,-962.188000),
		Vector3(1508.600000,10.4302,-963.627500),
		Vector3(1509.758000,10.3923,-965.067000),
		Vector3(1510.916000,10.3482,-966.506500),
		Vector3(1512.074000,10.3164,-967.946000),
		Vector3(1513.232000,10.2886,-969.385500),
		Vector3(1514.390000,10.2531,-970.825000),
		Vector3(1515.548000,10.2193,-972.264500),
		Vector3(1516.706000,10.1850,-973.704000),
		Vector3(1517.864000,10.1507,-975.143500),
		Vector3(1519.022000,10.1183,-976.583000),
		Vector3(1520.179750,10.0860,-978.022500),
		Vector3(1521.337500,10.0545,-979.462000),
		Vector3(1522.495250,10.0227,-980.901500),
		Vector3(1523.653000,9.9918,-982.341000),
		Vector3(1524.811000,9.9609,-983.780750),
		Vector3(1525.969000,9.9296,-985.220500),
		Vector3(1527.127000,9.8985,-986.660250),
		Vector3(1528.285000,9.8681,-988.100000),
		Vector3(1529.443000,9.8370,-989.539500),
		Vector3(1530.601000,9.8042,-990.979000),
		Vector3(1531.759000,9.7721,-992.418500),
		Vector3(1532.917000,9.7396,-993.858000),
		Vector3(1534.075000,9.7135,-995.297500),
		Vector3(1535.233000,9.6876,-996.737000),
		Vector3(1536.391000,9.6508,-998.176500),
		Vector3(1537.549000,9.6069,-999.616000),
		Vector3(1538.707000,9.5747,-1001.055500),
		Vector3(1539.865000,9.5482,-1002.495000),
		Vector3(1541.023000,9.5069,-1003.934500),
		Vector3(1542.181000,9.4639,-1005.374000),
		Vector3(1543.339000,9.4316,-1006.813750),
		Vector3(1544.497000,9.4062,-1008.253500),
		Vector3(1545.655000,9.3771,-1009.693250),
		Vector3(1546.813000,9.3506,-1011.133000),
		Vector3(1547.971000,9.3251,-1012.572500),
		Vector3(1549.129000,9.3016,-1014.012000),
		Vector3(1550.287000,9.2720,-1015.451500),
		Vector3(1551.445000,9.2367,-1016.891000),
		Vector3(1552.603000,9.1973,-1018.330500),
		Vector3(1553.761000,9.1569,-1019.770000),
		Vector3(1554.919000,9.1192,-1021.209500),
		Vector3(1556.077000,9.0808,-1022.649000),
		Vector3(1556.709333,9.0413,-1024.388667),
		Vector3(1557.341667,9.0092,-1026.128333),
		Vector3(1557.974000,8.9791,-1027.868000),
		Vector3(1558.606333,8.9515,-1029.607667),
		Vector3(1559.238667,8.9410,-1031.347333),
		Vector3(1559.871000,8.9331,-1033.087000),
	]),"Joaquin Costa",true)
	await pair(PackedVector3Array([
		Vector3(1585.929000,9.1780,-1030.821000),
		Vector3(1586.007333,9.2815,-1029.128333),
		Vector3(1586.085667,9.4011,-1027.435667),
		Vector3(1586.164000,9.4941,-1025.743000),
		Vector3(1586.373500,9.5873,-1023.933500),
		Vector3(1586.583000,9.6833,-1022.124000),
		Vector3(1586.792500,9.7794,-1020.314500),
		Vector3(1587.002000,9.9269,-1018.505000),
		Vector3(1587.185500,10.0642,-1016.937000),
		Vector3(1587.369000,10.2024,-1015.369000),
		Vector3(1587.914000,10.3534,-1013.686750),
		Vector3(1588.459000,10.5020,-1012.004500),
		Vector3(1589.004000,10.6505,-1010.322250),
		Vector3(1589.549000,10.7560,-1008.640000),
		Vector3(1590.094000,10.8719,-1006.957750),
		Vector3(1590.639000,10.9919,-1005.275500),
		Vector3(1591.184000,11.1575,-1003.593250),
		Vector3(1591.729000,11.3321,-1001.911000),
		Vector3(1592.274000,11.4933,-1000.228750),
		Vector3(1592.819000,11.6044,-998.546500),
		Vector3(1593.364000,11.7106,-996.864250),
		Vector3(1593.909000,11.8170,-995.182000),
		Vector3(1594.453750,11.9262,-993.499750),
		Vector3(1594.998500,12.0356,-991.817500),
		Vector3(1595.543250,12.1451,-990.135250),
		Vector3(1596.088000,12.2965,-988.453000),
		Vector3(1596.633000,12.4515,-986.770750),
		Vector3(1597.178000,12.6271,-985.088500),
		Vector3(1597.723000,12.7864,-983.406250),
		Vector3(1598.268000,12.9545,-981.724000),
		Vector3(1598.813000,13.1334,-980.041750),
		Vector3(1599.358000,13.3470,-978.359500),
		Vector3(1599.903000,13.5231,-976.677250),
		Vector3(1600.448000,13.6993,-974.995000),
		Vector3(1600.993000,13.8977,-973.312750),
		Vector3(1601.538000,14.0961,-971.630500),
		Vector3(1602.083000,14.3331,-969.948250),
		Vector3(1602.628000,14.6111,-968.266000),
	]),"Duque de Santo Mauro",true)
	await pair(PackedVector3Array([
		Vector3(1574.577000,8.9207,-1048.643000),
		Vector3(1575.644500,8.9211,-1047.739000),
		Vector3(1576.712000,8.9215,-1046.835000),
		Vector3(1577.993000,8.9218,-1046.273000),
		Vector3(1579.274000,8.9227,-1045.711000),
	]),"Plaza de Italia",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(item_count(ch,"quinta_pinares_recinto")==1,"one complete villa")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no extra roads or loose facades")
		var a:=villa(0,36,-5); var b:=villa(0,13,-5)
		var hit:=item_at(a,b,4)
		_check(site_id(hit)=="quinta_pinares_recinto" and absf(hit.position.y-29.1)<.04,"roof and item collider")
		_check(site_id(item_at(villa(-5,22,-11.6),villa(-5,13,-11.6),4))=="quinta_pinares_recinto","stair collider ID")
		_check(site_id(item_at(villa(-29,12.5,-9),villa(-24,12.5,-9),4))=="quinta_pinares_recinto","fence collider ID")
		await pair(PackedVector3Array([villa(-6.75,10.0,-46.5),villa(-6.75,10.5,-43.7),villa(-6.0,11,-40),villa(-5.4,12,-31),villa(-5.0,13,-23)]),"gate to lawn without jumps")
		await pair(PackedVector3Array([villa(-11.1,14.25,-11.6),villa(-9.85,14.3,-11.6),villa(-8.47,14.42,-11.6),villa(-7,15.2,-11.6),villa(-5.1,16.3,-11.6),villa(-3,17.54,-11.6),villa(0,17.54,-11.6),villa(3,17.54,-11.6),villa(5.1,16.6,-11.6),villa(7,15.6,-11.6),villa(8.49,15.0,-11.6),villa(9.99,15.0,-11.6),villa(11,15.2,-11.6)]),"double stair without jumps")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores buildings")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"quinta_pinares_recinto")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"quinta_pinares_recinto")==1,"streaming reload without duplicates")
		_check(site_id(item_at(a,b,4))=="quinta_pinares_recinto","roof collider restored")
	print("QUINTA_PINARES_RESULT failures=",fails)
	quit(1 if fails else 0)
