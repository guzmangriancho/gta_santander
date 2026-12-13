extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MesonesSmokeTest.gd
const HOME := Vector2i(31,15)
const FOCUS := Vector3(956,6,-1685)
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
	await pair(PackedVector3Array([Vector3(892.9980,5.501,-1663.8410),Vector3(894.6597,5.593,-1664.1860),Vector3(896.3213,5.648,-1664.5310),Vector3(897.9830,5.703,-1664.8760),Vector3(899.6443,5.626,-1665.2213),Vector3(901.3057,5.545,-1665.5667),Vector3(902.9670,5.463,-1665.9120),Vector3(904.5740,5.394,-1665.9487),Vector3(906.1810,5.326,-1665.9853),Vector3(907.7880,5.272,-1666.0220),Vector3(909.3953,5.241,-1666.0583),Vector3(911.0027,5.212,-1666.0947),Vector3(912.6100,5.191,-1666.1310),Vector3(914.4735,5.183,-1666.0358),Vector3(916.3370,5.176,-1665.9405),Vector3(918.2005,5.172,-1665.8453),Vector3(920.0640,5.171,-1665.7500),Vector3(921.8855,5.171,-1665.1135),Vector3(923.7070,5.170,-1664.4770),Vector3(925.5290,5.170,-1663.8405),Vector3(927.3510,5.170,-1663.2040),Vector3(929.4193,5.170,-1662.6660),Vector3(931.4877,5.170,-1662.1280),Vector3(933.5560,5.170,-1661.5900),Vector3(935.5470,5.170,-1661.3350),Vector3(937.5380,5.170,-1661.0800),Vector3(939.5295,5.169,-1660.8250),Vector3(941.5210,5.168,-1660.5700),Vector3(942.5640,5.168,-1662.0857),Vector3(943.6070,5.164,-1663.6013),Vector3(944.6500,5.158,-1665.1170),Vector3(945.6930,5.152,-1666.6323),Vector3(946.7360,5.146,-1668.1477),Vector3(947.7790,5.140,-1669.6630),Vector3(948.3103,5.130,-1671.1053),Vector3(948.8417,5.114,-1672.5477),Vector3(949.3730,5.099,-1673.9900),Vector3(949.9043,5.085,-1675.4327),Vector3(950.4357,5.071,-1676.8753),Vector3(950.9670,5.061,-1678.3180),Vector3(951.7870,5.049,-1680.0650),Vector3(952.6070,5.043,-1681.8120),Vector3(953.4270,5.030,-1683.5590),Vector3(954.2470,5.020,-1685.3063),Vector3(955.0670,5.005,-1687.0537),Vector3(955.8870,5.022,-1688.8010),Vector3(956.9495,5.034,-1690.1848),Vector3(958.0120,5.038,-1691.5685),Vector3(959.0745,5.017,-1692.9522),Vector3(960.1370,5.017,-1694.3360),Vector3(961.6973,4.991,-1695.6967),Vector3(963.2577,4.962,-1697.0573),Vector3(964.8180,4.894,-1698.4180),Vector3(966.3787,4.866,-1699.7787),Vector3(967.9393,4.828,-1701.1393),Vector3(969.5000,4.765,-1702.5000),Vector3(970.6313,4.725,-1703.5407),Vector3(971.7627,4.690,-1704.5813),Vector3(972.8940,4.650,-1705.6220),Vector3(974.0253,4.611,-1706.6627),Vector3(975.1567,4.571,-1707.7033),Vector3(976.2880,4.548,-1708.7440),Vector3(977.5133,4.516,-1709.5857),Vector3(978.7387,4.473,-1710.4273),Vector3(979.9640,4.418,-1711.2690),Vector3(981.1893,4.369,-1712.1107),Vector3(982.4147,4.355,-1712.9523),Vector3(983.6400,4.337,-1713.7940),Vector3(985.6385,4.300,-1713.8780),Vector3(987.6370,4.265,-1713.9620),Vector3(989.6355,4.258,-1714.0460),Vector3(991.6340,4.238,-1714.1300),Vector3(993.7807,4.234,-1714.2207),Vector3(995.9273,4.248,-1714.3113),Vector3(998.0740,4.262,-1714.4020),Vector3(1000.2210,4.269,-1714.4927),Vector3(1002.3680,4.277,-1714.5833),Vector3(1004.5150,4.307,-1714.6740)]),"68335644 campa through central forks",true)
	await pair(PackedVector3Array([Vector3(968.3650,4.181,-1594.8080),Vector3(968.1760,4.193,-1596.7460),Vector3(967.9870,4.206,-1598.6840),Vector3(967.7980,4.231,-1600.6220),Vector3(967.6087,4.265,-1602.5600),Vector3(967.4193,4.298,-1604.4980),Vector3(967.2300,4.353,-1606.4360),Vector3(966.8553,4.403,-1607.8853),Vector3(966.4807,4.453,-1609.3347),Vector3(966.1060,4.512,-1610.7840),Vector3(965.7317,4.578,-1612.2333),Vector3(965.3573,4.638,-1613.6827),Vector3(964.9830,4.697,-1615.1320),Vector3(964.3537,4.775,-1616.9967),Vector3(963.7243,4.853,-1618.8613),Vector3(963.0950,4.916,-1620.7260),Vector3(962.4657,4.942,-1622.5903),Vector3(961.8363,4.966,-1624.4547),Vector3(961.2070,4.978,-1626.3190),Vector3(960.3703,4.984,-1628.3410),Vector3(959.5337,4.989,-1630.3630),Vector3(958.6970,5.009,-1632.3850),Vector3(957.8600,5.025,-1634.4070),Vector3(957.0230,5.037,-1636.4290),Vector3(956.1860,5.049,-1638.4510),Vector3(955.3200,5.065,-1640.0080),Vector3(954.4540,5.084,-1641.5650),Vector3(953.5880,5.103,-1643.1220),Vector3(952.7220,5.116,-1644.6790),Vector3(951.8560,5.120,-1646.2360),Vector3(950.9900,5.121,-1647.7930),Vector3(950.1240,5.122,-1649.3500),Vector3(949.2580,5.129,-1650.9070),Vector3(948.3920,5.141,-1652.4640),Vector3(947.4335,5.148,-1653.9447),Vector3(946.4750,5.151,-1655.4255),Vector3(945.5165,5.156,-1656.9062),Vector3(944.5580,5.160,-1658.3870),Vector3(943.0395,5.168,-1659.4785),Vector3(941.5210,5.168,-1660.5700),Vector3(940.2703,5.169,-1661.4667),Vector3(939.0197,5.169,-1662.3633),Vector3(937.7690,5.170,-1663.2600),Vector3(936.5073,5.170,-1664.1237),Vector3(935.2457,5.170,-1664.9873),Vector3(933.9840,5.170,-1665.8510),Vector3(932.7223,5.170,-1666.7143),Vector3(931.4607,5.170,-1667.5777),Vector3(930.1990,5.170,-1668.4410),Vector3(928.8117,5.170,-1669.6925),Vector3(927.4245,5.170,-1670.9440),Vector3(926.0372,5.170,-1672.1955),Vector3(924.6500,5.170,-1673.4470),Vector3(923.4960,5.170,-1674.7240),Vector3(922.3420,5.170,-1676.0010),Vector3(921.1880,5.170,-1677.2780),Vector3(920.0340,5.170,-1678.5553),Vector3(918.8800,5.170,-1679.8327),Vector3(917.7260,5.170,-1681.1100),Vector3(916.6763,5.170,-1682.4360),Vector3(915.6267,5.170,-1683.7620),Vector3(914.5770,5.170,-1685.0880),Vector3(913.5273,5.170,-1686.4143),Vector3(912.4777,5.170,-1687.7407),Vector3(911.4280,5.170,-1689.0670),Vector3(909.9367,5.167,-1690.4250),Vector3(908.4453,5.157,-1691.7830),Vector3(906.9540,5.147,-1693.1410),Vector3(905.2575,5.140,-1694.2345),Vector3(903.5610,5.133,-1695.3280)]),"68335647 campa diagonal",true)
	await pair(PackedVector3Array([Vector3(876.5260,5.058,-1699.1170),Vector3(877.7413,4.942,-1700.7823),Vector3(878.9567,4.772,-1702.4477),Vector3(880.1720,4.611,-1704.1130),Vector3(881.2467,4.473,-1705.7023),Vector3(882.3213,4.384,-1707.2917),Vector3(883.3960,4.323,-1708.8810),Vector3(884.3935,4.305,-1709.5880),Vector3(885.3910,4.289,-1710.2950),Vector3(887.1418,4.313,-1710.4945),Vector3(888.8925,4.338,-1710.6940),Vector3(890.6432,4.378,-1710.8935),Vector3(892.3940,4.406,-1711.0930),Vector3(894.1447,4.419,-1711.2923),Vector3(895.8955,4.444,-1711.4915),Vector3(897.6463,4.442,-1711.6907),Vector3(899.3970,4.445,-1711.8900),Vector3(901.1475,4.447,-1712.0895),Vector3(902.8980,4.423,-1712.2890),Vector3(904.6485,4.401,-1712.4885),Vector3(906.3990,4.376,-1712.6880),Vector3(908.1498,4.349,-1712.8875),Vector3(909.9005,4.328,-1713.0870),Vector3(911.6513,4.312,-1713.2865),Vector3(913.4020,4.300,-1713.4860),Vector3(915.1527,4.295,-1713.6852),Vector3(916.9035,4.287,-1713.8845),Vector3(918.6543,4.283,-1714.0838),Vector3(920.4050,4.275,-1714.2830),Vector3(922.1558,4.267,-1714.4825),Vector3(923.9065,4.260,-1714.6820),Vector3(925.6572,4.252,-1714.8815),Vector3(927.4080,4.249,-1715.0810),Vector3(929.1588,4.258,-1715.2805),Vector3(930.9095,4.270,-1715.4800),Vector3(932.6602,4.278,-1715.6795),Vector3(934.4110,4.282,-1715.8790),Vector3(936.1615,4.289,-1716.0783),Vector3(937.9120,4.287,-1716.2775),Vector3(939.6625,4.289,-1716.4768),Vector3(941.4130,4.291,-1716.6760),Vector3(943.1638,4.283,-1716.8755),Vector3(944.9145,4.292,-1717.0750),Vector3(946.6653,4.291,-1717.2745),Vector3(948.4160,4.281,-1717.4740),Vector3(950.1667,4.280,-1717.6735),Vector3(951.9175,4.270,-1717.8730),Vector3(953.6683,4.261,-1718.0725),Vector3(955.4190,4.253,-1718.2720),Vector3(957.1698,4.242,-1718.4713),Vector3(958.9205,4.239,-1718.6705),Vector3(960.6712,4.232,-1718.8698),Vector3(962.4220,4.222,-1719.0690),Vector3(964.1727,4.218,-1719.2685),Vector3(965.9235,4.212,-1719.4680),Vector3(967.6742,4.206,-1719.6675),Vector3(969.4250,4.196,-1719.8670),Vector3(971.1755,4.193,-1720.0665),Vector3(972.9260,4.195,-1720.2660),Vector3(974.6765,4.190,-1720.4655),Vector3(976.4270,4.185,-1720.6650),Vector3(978.1777,4.182,-1720.8643),Vector3(979.9285,4.186,-1721.0635),Vector3(981.6793,4.190,-1721.2628),Vector3(983.4300,4.186,-1721.4620),Vector3(985.1807,4.185,-1721.6615),Vector3(986.9315,4.189,-1721.8610),Vector3(988.6822,4.192,-1722.0605),Vector3(990.4330,4.182,-1722.2600),Vector3(991.3953,4.179,-1723.9353),Vector3(992.3577,4.179,-1725.6107),Vector3(993.3200,4.166,-1727.2860),Vector3(994.5140,4.163,-1727.4360),Vector3(995.7080,4.161,-1727.5860)]),"294992630 north terrace from entrance steps",true)
	await pair(PackedVector3Array([Vector3(870.1380,5.125,-1695.1010),Vector3(870.7417,5.125,-1693.6513),Vector3(871.3453,5.125,-1692.2017),Vector3(871.9490,5.125,-1690.7520),Vector3(872.6090,5.125,-1689.1310),Vector3(873.2690,5.126,-1687.5100),Vector3(873.9290,5.127,-1685.8890),Vector3(874.5890,5.127,-1684.2680),Vector3(875.2490,5.126,-1682.6472),Vector3(875.9090,5.126,-1681.0265),Vector3(876.5690,5.126,-1679.4058),Vector3(877.2290,5.126,-1677.7850),Vector3(877.8890,5.126,-1676.1640),Vector3(878.5490,5.127,-1674.5430),Vector3(879.2090,5.127,-1672.9220),Vector3(879.8690,5.128,-1671.3010),Vector3(880.5290,5.128,-1669.6800),Vector3(881.1890,5.127,-1668.0590),Vector3(881.8490,5.126,-1666.4380),Vector3(882.5090,5.125,-1664.8170),Vector3(883.1690,5.126,-1663.1962),Vector3(883.8290,5.128,-1661.5755),Vector3(884.4890,5.129,-1659.9548),Vector3(885.1490,5.126,-1658.3340),Vector3(885.8090,5.124,-1656.7130),Vector3(886.4690,5.124,-1655.0920),Vector3(887.1290,5.123,-1653.4710),Vector3(887.7890,5.123,-1651.8500),Vector3(888.4490,5.126,-1650.2290),Vector3(889.1090,5.123,-1648.6080),Vector3(889.7690,5.123,-1646.9870),Vector3(890.4290,5.123,-1645.3660),Vector3(891.0890,5.121,-1643.7452),Vector3(891.7490,5.119,-1642.1245),Vector3(892.4090,5.117,-1640.5038),Vector3(893.0690,5.116,-1638.8830),Vector3(893.7290,5.118,-1637.2620),Vector3(894.3890,5.119,-1635.6410),Vector3(895.0490,5.117,-1634.0200),Vector3(895.7090,5.113,-1632.3990),Vector3(896.3690,5.112,-1630.7780),Vector3(897.0290,5.112,-1629.1570),Vector3(897.6890,5.111,-1627.5360),Vector3(898.3490,5.113,-1625.9150),Vector3(899.0090,5.113,-1624.2942),Vector3(899.6690,5.111,-1622.6735),Vector3(900.3290,5.110,-1621.0528),Vector3(900.9890,5.109,-1619.4320),Vector3(901.6490,5.108,-1617.8110),Vector3(902.3090,5.107,-1616.1900),Vector3(902.9690,5.106,-1614.5690),Vector3(903.6290,5.113,-1612.9480),Vector3(904.3037,5.121,-1611.6087),Vector3(904.9783,5.128,-1610.2693),Vector3(905.6530,5.125,-1608.9300),Vector3(906.3277,5.120,-1607.5910),Vector3(907.0023,5.114,-1606.2520),Vector3(907.6770,5.112,-1604.9130),Vector3(908.9260,5.112,-1603.1185),Vector3(910.1750,5.113,-1601.3240),Vector3(911.4240,5.112,-1599.5295),Vector3(912.6730,5.108,-1597.7350),Vector3(914.1030,5.104,-1596.4750),Vector3(915.5330,5.099,-1595.2150),Vector3(916.9625,5.095,-1593.9545),Vector3(918.3920,5.090,-1592.6940),Vector3(920.3320,5.086,-1592.2940),Vector3(922.2720,5.091,-1591.8940),Vector3(924.2120,5.082,-1591.4940),Vector3(925.7607,5.059,-1590.3150),Vector3(927.3093,5.038,-1589.1360),Vector3(928.8580,5.007,-1587.9570),Vector3(930.4063,4.966,-1586.7780),Vector3(931.9547,4.925,-1585.5990),Vector3(933.5030,4.891,-1584.4200),Vector3(934.6300,4.837,-1586.0030),Vector3(935.7570,4.807,-1587.5860),Vector3(936.8845,4.810,-1589.1695),Vector3(938.0120,4.830,-1590.7530),Vector3(940.0357,4.800,-1591.0233),Vector3(942.0593,4.774,-1591.2937),Vector3(944.0830,4.762,-1591.5640),Vector3(946.1063,4.741,-1591.8343),Vector3(948.1297,4.712,-1592.1047),Vector3(950.1530,4.659,-1592.3750),Vector3(952.1767,4.584,-1592.6453),Vector3(954.2003,4.517,-1592.9157),Vector3(956.2240,4.436,-1593.1860),Vector3(958.2473,4.346,-1593.4563),Vector3(960.2707,4.305,-1593.7267),Vector3(962.2940,4.246,-1593.9970),Vector3(964.3177,4.218,-1594.2673),Vector3(966.3413,4.198,-1594.5377),Vector3(968.3650,4.181,-1594.8080),Vector3(970.4917,4.177,-1594.9533),Vector3(972.6183,4.173,-1595.0987),Vector3(974.7450,4.171,-1595.2440),Vector3(976.8720,4.171,-1595.3890),Vector3(978.9990,4.170,-1595.5340),Vector3(981.1260,4.170,-1595.6790),Vector3(983.2527,4.170,-1595.8243),Vector3(985.3793,4.170,-1595.9697),Vector3(987.5060,4.170,-1596.1150),Vector3(989.6330,4.171,-1596.2600),Vector3(991.7600,4.172,-1596.4050),Vector3(993.8870,4.177,-1596.5500),Vector3(996.0140,4.189,-1596.6953),Vector3(998.1410,4.202,-1596.8407),Vector3(1000.2680,4.293,-1596.9860),Vector3(1002.3947,4.385,-1597.1310),Vector3(1004.5213,4.534,-1597.2760),Vector3(1006.6480,4.707,-1597.4210),Vector3(1008.1427,4.824,-1597.5253),Vector3(1009.6373,4.890,-1597.6297),Vector3(1011.1320,4.954,-1597.7340),Vector3(1012.9932,5.032,-1597.8415),Vector3(1014.8545,5.034,-1597.9490),Vector3(1016.7157,5.034,-1598.0565),Vector3(1018.5770,5.037,-1598.1640)]),"68335645 west path and upper basin bank",true)
	await pair(PackedVector3Array([Vector3(1009.8200,5.121,-1565.1480),Vector3(1009.6087,5.111,-1567.2997),Vector3(1009.3973,5.105,-1569.4513),Vector3(1009.1860,5.086,-1571.6030),Vector3(1008.9743,5.059,-1573.7543),Vector3(1008.7627,5.037,-1575.9057),Vector3(1008.5510,5.001,-1578.0570),Vector3(1008.3397,4.968,-1580.2087),Vector3(1008.1283,4.928,-1582.3603),Vector3(1007.9170,4.885,-1584.5120),Vector3(1007.7053,4.842,-1586.6633),Vector3(1007.4937,4.802,-1588.8147),Vector3(1007.2820,4.768,-1590.9660),Vector3(1007.0707,4.747,-1593.1177),Vector3(1006.8593,4.725,-1595.2693),Vector3(1006.6480,4.707,-1597.4210),Vector3(1006.5040,4.695,-1599.0877),Vector3(1006.3600,4.684,-1600.7545),Vector3(1006.2160,4.673,-1602.4213),Vector3(1006.0720,4.662,-1604.0880),Vector3(1005.9280,4.659,-1605.7548),Vector3(1005.7840,4.662,-1607.4215),Vector3(1005.6400,4.664,-1609.0883),Vector3(1005.4960,4.670,-1610.7550),Vector3(1005.3522,4.680,-1612.4217),Vector3(1005.2085,4.685,-1614.0885),Vector3(1005.0648,4.688,-1615.7552),Vector3(1004.9210,4.689,-1617.4220),Vector3(1004.7770,4.687,-1619.0887),Vector3(1004.6330,4.689,-1620.7555),Vector3(1004.4890,4.698,-1622.4223),Vector3(1004.3450,4.704,-1624.0890),Vector3(1004.2010,4.711,-1625.7560),Vector3(1004.0570,4.730,-1627.4230),Vector3(1003.9130,4.748,-1629.0900),Vector3(1003.7690,4.750,-1630.7570),Vector3(1003.6250,4.756,-1632.4238),Vector3(1003.4810,4.761,-1634.0905),Vector3(1003.3370,4.760,-1635.7573),Vector3(1003.1930,4.757,-1637.4240),Vector3(1003.0492,4.755,-1639.0907),Vector3(1002.9055,4.749,-1640.7575),Vector3(1002.7618,4.743,-1642.4242),Vector3(1002.6180,4.736,-1644.0910),Vector3(1002.4740,4.729,-1645.7577),Vector3(1002.3300,4.720,-1647.4245),Vector3(1002.1860,4.712,-1649.0912),Vector3(1002.0420,4.708,-1650.7580),Vector3(1001.8980,4.706,-1652.4248),Vector3(1001.7540,4.704,-1654.0915),Vector3(1001.6100,4.708,-1655.7582),Vector3(1001.4660,4.713,-1657.4250),Vector3(1001.1303,4.700,-1659.1882),Vector3(1000.7945,4.689,-1660.9515),Vector3(1000.4588,4.676,-1662.7148),Vector3(1000.1230,4.653,-1664.4780),Vector3(999.7870,4.637,-1666.2410),Vector3(999.4510,4.626,-1668.0040),Vector3(999.1150,4.609,-1669.7670),Vector3(998.7790,4.597,-1671.5300),Vector3(998.4433,4.587,-1673.2933),Vector3(998.1075,4.575,-1675.0565),Vector3(997.7717,4.552,-1676.8197),Vector3(997.4360,4.528,-1678.5830),Vector3(997.1002,4.506,-1680.3463),Vector3(996.7645,4.487,-1682.1095),Vector3(996.4288,4.465,-1683.8727),Vector3(996.0930,4.446,-1685.6360),Vector3(995.7570,4.431,-1687.3990),Vector3(995.4210,4.410,-1689.1620),Vector3(995.0850,4.390,-1690.9250),Vector3(994.7490,4.371,-1692.6880),Vector3(994.4133,4.343,-1694.4513),Vector3(994.0775,4.321,-1696.2145),Vector3(993.7417,4.305,-1697.9778),Vector3(993.4060,4.289,-1699.7410),Vector3(993.1845,4.279,-1701.5397),Vector3(992.9630,4.270,-1703.3385),Vector3(992.7415,4.266,-1705.1372),Vector3(992.5200,4.259,-1706.9360),Vector3(992.2985,4.250,-1708.7345),Vector3(992.0770,4.249,-1710.5330),Vector3(991.8555,4.247,-1712.3315),Vector3(991.6340,4.238,-1714.1300),Vector3(991.3340,4.226,-1716.1625),Vector3(991.0340,4.219,-1718.1950),Vector3(990.7335,4.211,-1720.2275),Vector3(990.4330,4.182,-1722.2600)]),"1029702147 east path to south basin bank",true)
	await pair(PackedVector3Array([Vector3(881.3860,4.502,-1566.9220),Vector3(883.0640,4.463,-1568.1830),Vector3(884.7420,4.450,-1569.4440),Vector3(885.9935,4.487,-1570.9455),Vector3(887.2450,4.490,-1572.4470),Vector3(888.4970,4.473,-1573.9485),Vector3(889.7490,4.483,-1575.4500),Vector3(890.1913,4.631,-1577.4413),Vector3(890.6337,4.725,-1579.4327),Vector3(891.0760,4.827,-1581.4240),Vector3(891.1970,4.927,-1583.0973),Vector3(891.3180,5.027,-1584.7705),Vector3(891.4390,5.045,-1586.4437),Vector3(891.5600,5.063,-1588.1170),Vector3(891.4390,5.095,-1590.1617),Vector3(891.3180,5.102,-1592.2063),Vector3(891.1970,5.121,-1594.2510),Vector3(890.6487,5.135,-1596.1333),Vector3(890.1003,5.138,-1598.0157),Vector3(889.5520,5.157,-1599.8980),Vector3(888.8203,5.158,-1601.7673),Vector3(888.0887,5.156,-1603.6367),Vector3(887.3570,5.157,-1605.5060)]),"1477820795 southwest landscaped path",true)
	await pair(PackedVector3Array([Vector3(850.1000,5.388,-1687.4000),Vector3(851.9865,5.259,-1686.9383),Vector3(853.8730,5.184,-1686.4765),Vector3(855.7595,5.154,-1686.0147),Vector3(857.6460,5.127,-1685.5530),Vector3(859.5282,5.125,-1686.2997),Vector3(861.4105,5.125,-1687.0465),Vector3(863.2927,5.125,-1687.7932),Vector3(865.1750,5.125,-1688.5400),Vector3(867.0572,5.125,-1689.2867),Vector3(868.9395,5.125,-1690.0335),Vector3(870.8217,5.125,-1690.7803),Vector3(872.7040,5.125,-1691.5270),Vector3(874.7360,5.132,-1691.7513),Vector3(876.7680,5.141,-1691.9757),Vector3(878.8000,5.174,-1692.2000)]),"2794317588 native Pontejos crossing",true)
	await pair(PackedVector3Array([Vector3(887.2000,5.161,-1605.6000),Vector3(888.2290,5.137,-1606.0415),Vector3(889.2580,5.126,-1606.4830),Vector3(891.1358,5.107,-1607.2410),Vector3(893.0135,5.104,-1607.9990),Vector3(894.8913,5.106,-1608.7570),Vector3(896.7690,5.107,-1609.5150),Vector3(898.6467,5.107,-1610.2730),Vector3(900.5245,5.107,-1611.0310),Vector3(902.4022,5.107,-1611.7890),Vector3(904.2800,5.120,-1612.5470),Vector3(906.0100,5.140,-1612.0602),Vector3(907.7400,5.196,-1611.5735),Vector3(909.4700,5.262,-1611.0867),Vector3(911.2000,5.330,-1610.6000)]),"290358051 native Pontejos crossing",true)
	await pair(PackedVector3Array([Vector3(989.5000,4.212,-1720.5000),Vector3(990.4500,4.183,-1722.2000),Vector3(991.4000,4.179,-1723.9000),Vector3(992.3500,4.179,-1725.6000),Vector3(993.3000,4.166,-1727.3000),Vector3(994.5000,4.163,-1727.4500),Vector3(995.7000,4.161,-1727.6000),Vector3(997.2937,4.158,-1727.8380),Vector3(998.8873,4.156,-1728.0760),Vector3(1000.4810,4.155,-1728.3140),Vector3(1002.3743,4.153,-1728.4767),Vector3(1004.2677,4.169,-1728.6393),Vector3(1006.1610,4.193,-1728.8020),Vector3(1007.9660,4.215,-1729.1190),Vector3(1009.7710,4.236,-1729.4360),Vector3(1011.6577,4.260,-1729.6580),Vector3(1013.5443,4.276,-1729.8800),Vector3(1015.4310,4.276,-1730.1020),Vector3(1015.7000,4.275,-1730.2000),Vector3(1017.4333,4.274,-1730.4667),Vector3(1019.1667,4.325,-1730.7333),Vector3(1020.9000,4.399,-1731.0000),Vector3(1022.5250,4.470,-1731.4250),Vector3(1024.1500,4.588,-1731.8500),Vector3(1025.7750,4.723,-1732.2750),Vector3(1027.4000,4.862,-1732.7000),Vector3(1029.3167,4.972,-1733.1167),Vector3(1031.2333,5.059,-1733.5333),Vector3(1033.1500,5.141,-1733.9500),Vector3(1035.0667,5.149,-1734.3667),Vector3(1036.9833,5.157,-1734.7833),Vector3(1038.9000,5.154,-1735.2000)]),"north park to Segunda Playa, native crossings",true)
	await pair(PackedVector3Array([Vector3(1053.0569,5.276,-1574.4166),Vector3(1051.0049,5.254,-1574.2164),Vector3(1048.9530,5.233,-1574.0162),Vector3(1046.9010,5.202,-1573.8160),Vector3(1044.8277,5.163,-1573.6133),Vector3(1042.7543,5.136,-1573.4107),Vector3(1040.6810,5.114,-1573.2080),Vector3(1038.5110,5.096,-1572.9985),Vector3(1036.3410,5.091,-1572.7890),Vector3(1034.1715,5.090,-1572.5790),Vector3(1032.0020,5.089,-1572.3690),Vector3(1030.3260,5.088,-1572.1663),Vector3(1028.6500,5.088,-1571.9637),Vector3(1026.9740,5.087,-1571.7610),Vector3(1025.2977,5.087,-1571.5583),Vector3(1023.6213,5.087,-1571.3557),Vector3(1021.9450,5.087,-1571.1530),Vector3(1020.2068,5.088,-1571.0335),Vector3(1018.4685,5.088,-1570.9140),Vector3(1016.7302,5.091,-1570.7945),Vector3(1014.9920,5.096,-1570.6750)]),"south park to Segunda Playa, native crossings",true)
	await pair(PackedVector3Array([Vector3(1040.4550,5.119,-1575.0100),Vector3(1040.6810,5.114,-1573.2080),Vector3(1040.9390,5.111,-1571.4395),Vector3(1041.1970,5.112,-1569.6710),Vector3(1041.4537,5.113,-1567.8970),Vector3(1041.7105,5.115,-1566.1230),Vector3(1041.9672,5.118,-1564.3490),Vector3(1042.2240,5.124,-1562.5750),Vector3(1042.4105,5.128,-1561.2875),Vector3(1042.5970,5.131,-1560.0000),Vector3(1042.7980,5.141,-1558.3333),Vector3(1042.9990,5.151,-1556.6667),Vector3(1043.2000,5.170,-1555.0000),Vector3(1043.5250,5.201,-1553.0000),Vector3(1043.8500,5.228,-1551.0000),Vector3(1044.1750,5.262,-1549.0000),Vector3(1044.5000,5.292,-1547.0000)]),"coastal walk across chunk boundary",true)
	if not OS.get_cmdline_user_args().has("control"):
		for id in [Vector2i(30,14),Vector2i(30,15),Vector2i(31,14),Vector2i(31,15)]:
			var ch:WorldChunk=wm._loaded_chunks[id]
			var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
			_check(ov._surf_root.get_child_count()==0 and ov._manual_facade_root.get_child_count()==0,"no new road layers or separate facades %s" % id)
		var ch:WorldChunk=wm._loaded_chunks[HOME]
		var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
		_check(item_count(ch,"mesones_estanque")==1,"one pond")
		var h:=item_at(Vector3(974,9,-1580),Vector3(974,3,-1580),4)
		_check(site_id(h)=="mesones_estanque" and absf(h.position.y-4.60)<.03,"pond bottom collider height and ID")
		h=item_at(Vector3(972,5.02,-1566.5),Vector3(972,4.67,-1571),4)
		_check(site_id(h)=="mesones_estanque","south rim collider")
		h=item_at(Vector3(992,10,-1649),Vector3(992,3,-1649),4)
		_check(site_id(h).begins_with("mesones_platano_"),"tree trunk ID")
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible and not ch._buildings_mi.visible,"F1 hides lateral models and buildings")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible and ch._buildings_mi.visible,"F1 restores views")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"mesones_estanque")==1,"F5 without duplicates")
		await _load(Vector3(-1700,25,-300))
		_check(not wm._loaded_chunks.has(HOME),"streaming unload")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"mesones_estanque")==1,"streaming reload without duplicates")
		_check(site_id(item_at(Vector3(974,9,-1580),Vector3(974,3,-1580),4))=="mesones_estanque","pond collider restored")
	print("MESONES_RESULT failures=",fails)
	quit(1 if fails else 0)
