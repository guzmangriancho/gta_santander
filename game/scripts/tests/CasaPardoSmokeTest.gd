extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CasaPardoSmokeTest.gd
const HOME := Vector2i(32,12)
const FOCUS := Vector3(1606,57,-417)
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
	return Vector3(1606+.946*x+.324*z,y,-417-.324*x+.946*z)

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(1571.823000,51.8898,-516.487000),
		Vector3(1572.587000,51.9875,-514.197000),
		Vector3(1573.351000,52.2402,-511.907000),
		Vector3(1574.115000,52.4983,-509.617000),
		Vector3(1574.878667,52.7096,-507.327000),
		Vector3(1575.642333,52.9363,-505.037000),
		Vector3(1576.406000,53.0591,-502.747000),
		Vector3(1577.170000,53.1844,-500.457333),
		Vector3(1577.934000,53.3252,-498.167667),
		Vector3(1578.698000,53.4867,-495.878000),
		Vector3(1579.461667,53.6285,-493.588000),
		Vector3(1580.225333,53.7721,-491.298000),
		Vector3(1580.989000,53.9014,-489.008000),
		Vector3(1581.753000,54.0112,-486.718000),
		Vector3(1582.517000,54.1391,-484.428000),
		Vector3(1583.281000,54.2908,-482.138000),
		Vector3(1584.044667,54.4527,-479.848333),
		Vector3(1584.808333,54.6143,-477.558667),
		Vector3(1585.572000,54.7876,-475.269000),
		Vector3(1586.336000,54.9169,-472.979000),
		Vector3(1587.100000,55.0435,-470.689000),
		Vector3(1587.864000,55.1923,-468.399000),
		Vector3(1588.628000,55.3533,-466.109000),
		Vector3(1589.392000,55.5075,-463.819000),
		Vector3(1590.156000,55.6615,-461.529000),
		Vector3(1590.919667,55.7902,-459.239000),
		Vector3(1591.683333,55.8658,-456.949000),
		Vector3(1592.447000,55.9456,-454.659000),
		Vector3(1593.211000,56.0217,-452.369000),
		Vector3(1593.975000,56.1114,-450.079000),
		Vector3(1594.739000,56.2798,-447.789000),
		Vector3(1595.502667,56.4462,-445.499333),
		Vector3(1596.266333,56.6095,-443.209667),
		Vector3(1597.030000,56.7721,-440.920000),
		Vector3(1597.794000,56.8813,-438.630000),
		Vector3(1598.558000,56.9459,-436.340000),
		Vector3(1599.322000,57.0006,-434.050000),
	]),"North access",true)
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
	]),"Hotel east access",true)
	await pair(PackedVector3Array([
		Vector3(1646.439000,51.2176,-461.886000),
		Vector3(1647.433333,50.8925,-459.814667),
		Vector3(1648.427667,50.5669,-457.743333),
		Vector3(1649.422000,50.2341,-455.672000),
		Vector3(1649.575667,50.0425,-453.349000),
		Vector3(1649.729333,49.8551,-451.026000),
		Vector3(1649.883000,49.6613,-448.703000),
		Vector3(1649.446667,49.6171,-446.756000),
		Vector3(1649.010333,49.5752,-444.809000),
		Vector3(1648.574000,49.5317,-442.862000),
		Vector3(1648.137667,49.4921,-440.915000),
		Vector3(1647.701333,49.4348,-438.968000),
		Vector3(1647.265000,49.3601,-437.021000),
		Vector3(1646.673667,49.3188,-434.920000),
		Vector3(1646.082333,49.2188,-432.819000),
		Vector3(1645.491000,49.1409,-430.718000),
		Vector3(1644.458667,49.1557,-428.758333),
		Vector3(1643.426333,49.1674,-426.798667),
		Vector3(1642.394000,49.2299,-424.839000),
		Vector3(1640.786000,49.2526,-421.566000),
	]),"East estate road",true)
	await pair(PackedVector3Array([
		Vector3(1727.619000,28.8075,-440.334000),
		Vector3(1726.035000,28.8239,-439.071667),
		Vector3(1724.451000,28.8483,-437.809333),
		Vector3(1722.867000,28.9169,-436.547000),
		Vector3(1721.283333,28.9433,-435.284333),
		Vector3(1719.699667,28.9551,-434.021667),
		Vector3(1718.116000,28.9638,-432.759000),
		Vector3(1716.208000,28.9454,-431.160000),
		Vector3(1714.300000,28.9592,-429.561000),
		Vector3(1712.392000,28.9621,-427.962000),
		Vector3(1710.484000,28.9806,-426.362667),
		Vector3(1708.576000,29.0365,-424.763333),
		Vector3(1706.668000,29.0409,-423.164000),
		Vector3(1704.760000,29.0648,-421.565000),
		Vector3(1702.852000,29.1142,-419.966000),
		Vector3(1700.944000,29.1102,-418.367000),
		Vector3(1699.036000,29.1398,-416.768000),
		Vector3(1697.128000,29.1791,-415.169000),
		Vector3(1695.220000,29.1724,-413.570000),
		Vector3(1693.359333,29.2067,-411.951000),
		Vector3(1691.498667,29.2327,-410.332000),
		Vector3(1689.638000,29.2249,-408.713000),
		Vector3(1687.777667,29.2619,-407.094000),
		Vector3(1685.917333,29.2762,-405.475000),
		Vector3(1684.057000,29.2664,-403.856000),
		Vector3(1682.196333,29.2276,-402.237333),
		Vector3(1680.335667,29.2076,-400.618667),
		Vector3(1678.475000,29.1886,-399.000000),
		Vector3(1676.614333,29.1655,-397.381000),
		Vector3(1674.753667,29.1944,-395.762000),
		Vector3(1672.893000,29.2149,-394.143000),
		Vector3(1671.032667,29.1776,-392.524000),
		Vector3(1669.172333,29.2251,-390.905000),
		Vector3(1667.312000,29.2417,-389.286000),
		Vector3(1665.451333,29.1909,-387.667000),
		Vector3(1663.590667,29.2615,-386.048000),
		Vector3(1661.730000,29.2688,-384.429000),
		Vector3(1659.990667,29.2094,-382.799000),
		Vector3(1658.251333,29.2841,-381.169000),
		Vector3(1656.512000,29.2756,-379.539000),
		Vector3(1654.773000,29.2019,-377.909000),
		Vector3(1653.034000,29.2775,-376.279000),
		Vector3(1651.295000,29.2669,-374.649000),
		Vector3(1649.555667,29.2015,-373.019000),
		Vector3(1647.816333,29.2833,-371.389000),
		Vector3(1646.077000,29.2812,-369.759000),
		Vector3(1644.626000,29.1432,-367.466000),
		Vector3(1643.175000,29.1759,-365.173000),
		Vector3(1641.724500,29.0011,-362.880000),
		Vector3(1640.274000,28.9407,-360.587000),
		Vector3(1638.823000,28.9872,-358.294000),
		Vector3(1637.372000,29.0226,-356.001000),
		Vector3(1636.184667,29.1006,-354.266000),
		Vector3(1634.997333,29.1601,-352.531000),
		Vector3(1633.810000,29.2290,-350.796000),
		Vector3(1632.622333,29.2166,-349.061000),
		Vector3(1631.434667,29.1047,-347.326000),
		Vector3(1630.247000,29.1244,-345.591000),
		Vector3(1629.059667,29.2052,-343.856000),
		Vector3(1627.872333,29.3008,-342.121000),
		Vector3(1626.685000,29.3747,-340.386000),
		Vector3(1625.238000,29.4935,-338.328000),
		Vector3(1623.791000,29.6221,-336.270000),
		Vector3(1622.343500,29.6773,-334.212500),
		Vector3(1620.896000,29.6223,-332.155000),
		Vector3(1619.449000,29.7189,-330.097000),
		Vector3(1618.002000,29.8102,-328.039000),
	]),"Reina Victoria",true)
	if not OS.get_cmdline_user_args().has("control"):
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(item_count(ch,"casa_pardo_recinto")==1,"one complete villa")
		_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no additional streets or loose facades")
		var a:=villa(5.2,74,7); var b:=villa(5.2,56,7)
		var hit:=item_at(a,b,4)
		_check(site_id(hit)=="casa_pardo_recinto" and absf(hit.position.y-71.02)<.04,"tower roof height and collider ID")
		_check(site_id(item_at(villa(-5,61,15),villa(-5,54,15),4))=="casa_pardo_recinto","upper terrace collider")
		_check(site_id(item_at(villa(-9,57.7,-18),villa(-9,57.7,-14),4))=="casa_pardo_recinto","garden fence collider")
		await pair(PackedVector3Array([villa(-19.1,56.9,10.90),villa(-18.04,57.0,10.90),villa(-17.0,57.22,10.90),villa(-15.9,57.4,10.90),villa(-14.63,57.57,10.90),villa(-14.6,57.59,12.3),villa(-13.5,57.59,13.75),villa(-11.6,57.59,14.33),villa(-9.2,57.59,14.6),villa(-7,57.59,14.7),villa(-5,57.59,14.7)]),"garden to upper terrace, no jump")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides building")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores building")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"casa_pardo_recinto")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"casa_pardo_recinto")==1,"streaming reload without duplicates")
		_check(site_id(item_at(a,b,4))=="casa_pardo_recinto","roof collider restored")
	print("CASA_PARDO_RESULT failures=",fails)
	quit(1 if fails else 0)
