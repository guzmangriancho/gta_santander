extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/SardineroPlayaSmokeTest.gd
## Recorre la arena seca de Primera y Segunda del Sardinero, ida y vuelta.
## Puntos sobre poligono OSM 27226149 (Primera) y arena PNOA con cota nativa 0.4-6 m (Segunda).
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

func _route(points: PackedVector3Array, label: String) -> Vector4:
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
			if stalled > 30: break
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position)
			break
	key = InputEventKey.new()
	key.physical_keycode = KEY_W
	Input.parse_input_event(key)
	Input.flush_buffered_events()
	for j in range(125): await physics_frame
	var on_floor := player.is_on_floor()
	print("ROUTE ",label, " ",reached,"/",points.size()-1," floor=",on_floor," frames=",frames)
	player.queue_free()
	await physics_frame
	return Vector4(reached,1 if on_floor else 0,frames,0)

func pair(points:PackedVector3Array, label:String) -> void:
	var r:=await _route(points,label)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse")
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	var primera := PackedVector3Array([
		Vector3(1480.9,2.2,-1314.8),Vector3(1505.0,3.2,-1281.2),Vector3(1533.8,3.3,-1252.3),
		Vector3(1572.3,2.1,-1223.4),Vector3(1606.0,2.6,-1189.7),Vector3(1620.5,4.0,-1141.6),
		Vector3(1649.3,4.3,-1112.7),Vector3(1673.4,5.3,-1088.7)])
	var segunda := PackedVector3Array([
		Vector3(1047.9,3.8,-1921.1),Vector3(1124.9,3.1,-1839.3),Vector3(1105.6,4.0,-1738.3),
		Vector3(1197.0,3.0,-1704.6),Vector3(1173.0,4.6,-1603.5),Vector3(1254.8,3.2,-1565.0),
		Vector3(1317.3,3.0,-1497.7),Vector3(1399.1,3.2,-1396.6)])
	await _load(Vector3(1565,5,-1200))
	await pair(primera,"arena Primera")
	await _load(Vector3(1185,5,-1630))
	await pair(segunda,"arena Segunda")
	var concha := PackedVector3Array([
		Vector3(1721.4,3.7,-1095.2),Vector3(1758.4,4.9,-1052.5),Vector3(1784.3,3.6,-1062.2),
		Vector3(1802.4,5.1,-1029.2),Vector3(1830.0,4.2,-1031.6),Vector3(1876.3,5.7,-1055.7)])
	await _load(Vector3(1806,5,-1064))
	await pair(concha,"arena La Concha")
	var camello := PackedVector3Array([
		Vector3(2022.2,3.8,-917.3),Vector3(2018.5,4.1,-871.7),Vector3(2038.1,4.8,-830.5),
		Vector3(2065.7,4.9,-804.8),Vector3(2075.2,5.9,-771.7),Vector3(2121.6,5.0,-774.6),
		Vector3(2140.5,6.0,-748.1)])
	await _load(Vector3(2083,6,-826))
	await pair(camello,"arena El Camello")
	var peligros := PackedVector3Array([
		Vector3(2077.0,4.2,-535.5),Vector3(1927.2,4.8,-486.6),Vector3(1852.3,5.1,-449.3),
		Vector3(1835.0,4.9,-400.0),Vector3(1815.0,4.5,-375.0),Vector3(1779.2,5.0,-354.0),
		Vector3(1751.1,4.0,-298.6),Vector3(1721.2,3.7,-262.6),
		Vector3(1700.0,5.1,-310.0),Vector3(1660.0,5.3,-310.0)])
	await _load(Vector3(1916,6,-370))
	await pair(peligros,"arena Los Peligros")
	var magdalena := PackedVector3Array([
		Vector3(2480.7,4.5,-643.1),Vector3(2391.9,5.0,-636.4),Vector3(2319.6,2.6,-604.5),
		Vector3(2272.9,3.3,-579.7),Vector3(2220.3,4.0,-561.0),Vector3(2190.1,4.8,-550.8)])
	var bikini := PackedVector3Array([
		Vector3(2543.8,3.5,-626.5),Vector3(2609.3,3.7,-595.8),Vector3(2655.0,5.4,-591.5),
		Vector3(2673.3,4.1,-565.1),Vector3(2697.7,2.1,-547.2),Vector3(2752.5,3.3,-534.5)])
	var fenomeno := PackedVector3Array([
		Vector3(1331.0,1.6,-82.2),Vector3(1305.2,2.5,-103.5),Vector3(1287.7,4.1,-111.4),
		Vector3(1277.2,1.6,-85.6),Vector3(1257.3,1.9,-88.9),Vector3(1234.5,2.0,-74.3)])
	await _load(Vector3(2348,5,-580))
	await pair(magdalena,"arena La Magdalena")
	await _load(Vector3(2650,5,-585))
	await pair(bikini,"arena Bikinis")
	await _load(Vector3(1288,4,-66))
	await pair(fenomeno,"arena La Fenomeno")
	print("SARDINERO_PLAYA_RESULT failures=",fails)
	quit(1 if fails else 0)
