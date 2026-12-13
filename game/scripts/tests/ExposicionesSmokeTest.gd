extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ExposicionesSmokeTest.gd
const HOME := Vector2i(30,14)
const FOCUS := Vector3(779,8,-1450)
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
	await pair(PackedVector3Array([
		Vector3(709.1430,8.715,-1495.6200),
		Vector3(710.4882,8.668,-1496.1648),
		Vector3(711.8334,8.628,-1496.7096),
		Vector3(713.1786,8.605,-1497.2544),
		Vector3(714.5238,8.578,-1497.7992),
		Vector3(715.8690,8.549,-1498.3440),
		Vector3(717.2142,8.518,-1498.8888),
		Vector3(718.5594,8.483,-1499.4336),
		Vector3(719.9046,8.458,-1499.9784),
		Vector3(721.2498,8.424,-1500.5232),
		Vector3(722.5950,8.391,-1501.0680),
		Vector3(723.9402,8.351,-1501.6128),
		Vector3(725.2854,8.305,-1502.1576),
		Vector3(726.6306,8.277,-1502.7024),
		Vector3(727.9758,8.256,-1503.2472),
		Vector3(729.3210,8.217,-1503.7920),
		Vector3(730.6664,8.180,-1504.3366),
		Vector3(732.0118,8.143,-1504.8812),
		Vector3(733.3572,8.105,-1505.4258),
		Vector3(734.7026,8.065,-1505.9704),
		Vector3(736.0480,8.026,-1506.5150),
		Vector3(737.3932,7.988,-1507.0598),
		Vector3(738.7384,7.956,-1507.6046),
		Vector3(740.0836,7.928,-1508.1494),
		Vector3(741.4288,7.890,-1508.6942),
		Vector3(742.7740,7.852,-1509.2390),
		Vector3(744.1192,7.820,-1509.7838),
		Vector3(745.4644,7.791,-1510.3286),
		Vector3(746.8096,7.759,-1510.8734),
		Vector3(748.1548,7.688,-1511.4182),
		Vector3(749.5000,7.626,-1511.9630),
	]),"acera Real Racing Club",true)
	await pair(PackedVector3Array([
		Vector3(751.5350,7.703,-1506.5570),
		Vector3(751.0263,7.703,-1507.9085),
		Vector3(750.5175,7.704,-1509.2600),
		Vector3(750.0087,7.680,-1510.6115),
		Vector3(749.5000,7.626,-1511.9630),
		Vector3(749.1410,7.588,-1512.9160),
		Vector3(748.7820,7.549,-1513.8690),
		Vector3(748.1735,7.478,-1515.3798),
		Vector3(747.5650,7.386,-1516.8905),
		Vector3(746.9565,7.295,-1518.4012),
		Vector3(746.3480,7.203,-1519.9120),
		Vector3(745.6660,7.112,-1521.5775),
		Vector3(744.9840,7.029,-1523.2430),
		Vector3(744.3020,6.971,-1524.9085),
		Vector3(743.6200,6.959,-1526.5740),
	]),"acceso desde paso del estadio",true)
	await pair(PackedVector3Array([
		Vector3(726.9680,8.171,-1512.3710),
		Vector3(728.5830,8.136,-1512.9995),
		Vector3(730.1980,8.105,-1513.6280),
		Vector3(731.8130,8.053,-1514.2565),
		Vector3(733.4280,8.002,-1514.8850),
		Vector3(735.0430,7.962,-1515.5132),
		Vector3(736.6580,7.926,-1516.1415),
		Vector3(738.2730,7.792,-1516.7697),
		Vector3(739.8880,7.719,-1517.3980),
		Vector3(741.5030,7.588,-1518.0265),
		Vector3(743.1180,7.432,-1518.6550),
		Vector3(744.7330,7.317,-1519.2835),
		Vector3(746.3480,7.203,-1519.9120),
		Vector3(747.8712,7.111,-1520.5042),
		Vector3(749.3945,7.048,-1521.0965),
		Vector3(750.9178,6.983,-1521.6888),
		Vector3(752.4410,6.966,-1522.2810),
		Vector3(753.9642,6.961,-1522.8733),
		Vector3(755.4875,6.957,-1523.4655),
		Vector3(757.0108,6.955,-1524.0577),
		Vector3(758.5340,6.955,-1524.6500),
		Vector3(760.1382,6.954,-1525.2653),
		Vector3(761.7425,6.956,-1525.8805),
		Vector3(763.3468,6.953,-1526.4958),
		Vector3(764.9510,6.952,-1527.1110),
	]),"paso lado estadio",true)
	await pair(PackedVector3Array([
		Vector3(720.2350,9.344,-1475.2731),
		Vector3(721.8672,9.283,-1475.6769),
		Vector3(723.4994,9.211,-1476.0807),
		Vector3(725.1316,9.085,-1476.4845),
		Vector3(726.7638,8.972,-1476.8882),
		Vector3(728.3961,8.865,-1477.2920),
		Vector3(730.0283,8.689,-1477.6958),
		Vector3(731.6605,8.558,-1478.0996),
		Vector3(733.2927,8.431,-1478.5034),
		Vector3(734.9249,8.308,-1478.9072),
		Vector3(736.6448,8.213,-1479.3157),
		Vector3(738.3647,8.130,-1479.7242),
		Vector3(740.0847,8.103,-1480.1326),
		Vector3(741.8046,8.079,-1480.5411),
		Vector3(743.5245,8.072,-1480.9496),
		Vector3(745.2445,8.106,-1481.3581),
		Vector3(746.9644,8.128,-1481.7665),
		Vector3(748.6843,8.154,-1482.1750),
		Vector3(750.2512,8.216,-1482.4848),
		Vector3(751.8180,8.230,-1482.7947),
		Vector3(753.3849,8.247,-1483.1045),
		Vector3(754.9517,8.291,-1483.4143),
		Vector3(756.5186,8.298,-1483.7241),
		Vector3(758.0854,8.305,-1484.0340),
		Vector3(759.6523,8.311,-1484.3438),
	]),"plaza libre",false)
	await pair(PackedVector3Array([
		Vector3(750.3767,8.074,-1486.0655),
		Vector3(751.4953,8.075,-1486.8641),
		Vector3(752.6138,8.049,-1487.6627),
		Vector3(753.7323,8.040,-1488.4613),
		Vector3(754.8508,8.028,-1489.2599),
		Vector3(755.9694,8.007,-1490.0586),
		Vector3(757.0879,7.998,-1490.8572),
		Vector3(757.1868,7.955,-1491.9708),
		Vector3(757.2857,7.912,-1493.0845),
	]),"bajo marquesina",false)
	if not OS.get_cmdline_user_args().has("control"):
		for key in [Vector2i(30,14),Vector2i(31,14)]:
			var tile:WorldChunk=wm._loaded_chunks[key]
			var layer:ZoneOverlayRenderer=tile.get_node("ZoneOverlay")
			_check(layer._surf_root.get_child_count()==0 and layer._manual_facade_root.get_child_count()==0,"no new road layers or separate facades %s" % key)
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		var id := "palacio_exposiciones_recinto"
		_check(item_count(ch,id)==1,"single complete exterior")
		var h:=item_at(Vector3(774.196,31,-1461.053),Vector3(774.196,16,-1461.053),4)
		_check(site_id(h)==id and absf(h.position.y-20.29)<.07,"north stepped roof height and body ID")
		h=item_at(Vector3(792.630,31,-1436.069),Vector3(792.630,21,-1436.069),4)
		_check(site_id(h)==id and absf(h.position.y-27.00)<.07,"crest collider height and body ID")
		h=item_at(Vector3(755.425,10.1,-1492.352),Vector3(755.425,7.25,-1492.352),4)
		_check(h.is_empty(),"no invisible foyer collider under open canopy")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides grouped exterior and native buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores exterior")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,id)==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,id)==1,"streaming reload without duplicates")
		_check(site_id(item_at(Vector3(792.630,31,-1436.069),Vector3(792.630,21,-1436.069),4))==id,"crest collider restored")
	print("EXPOSICIONES_RESULT failures=",fails)
	quit(1 if fails else 0)
