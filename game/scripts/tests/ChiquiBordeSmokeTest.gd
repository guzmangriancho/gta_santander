extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ChiquiBordeSmokeTest.gd
const HOME := Vector2i(31,16)
const FOCUS := Vector3(1214,6,-2214)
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

const MODEL := "chiqui_estratos_y_rompeolas"
func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=510; wm._mid_radius=510; wm._unload_radius=650; wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var samples := [Vector3(1225.826,3.839,-2243),Vector3(1224.205,.37,-2232.25),
		Vector3(1219.625,-1.127,-2191),Vector3(1198.269,1.313,-2195.625),Vector3(1197.75,1.185,-2190)]
	for p: Vector3 in samples:
		var h := item_at(p+Vector3.UP*9,p-Vector3.UP*9,7)
		_check(site_id(h)==MODEL,"colision de estrato o resto %s / %s" % [p,h.get("position")])
	for p: Vector3 in [Vector3(1213,2,-2170),Vector3(1214,4,-2222),Vector3(1198.54,2,-2191.72)]:
		_check(site_id(item_at(p+Vector3.UP*7,p-Vector3.UP*7,7))!=MODEL,"sin recubrir arena ni cerrar el hueco %s" % p)
	await pair(PackedVector3Array([Vector3(1194.636,14.737,-2231.231),Vector3(1201.750,14.300,-2238.223),
		Vector3(1208.899,14.203,-2245.215),Vector3(1216.048,14.034,-2252.207),Vector3(1223.231,14.315,-2259.164),
		Vector3(1230.862,14.036,-2265.609),Vector3(1239.352,13.353,-2270.876)]),"senda superior de Mataleñas")
	await pair(PackedVector3Array([Vector3(1182.33333,5.0,-2140.00000),Vector3(1183.66667,5.0,-2139.66667),
		Vector3(1186.50000,5.0,-2138.83333),Vector3(1189.33333,5.0,-2137.50000),Vector3(1191.50000,5.0,-2136.33333)]),"entrada norte del mirador")
	await pair(PackedVector3Array([Vector3(1178.66667,5.0,-2114.16667),Vector3(1181.50000,5.0,-2114.16667),
		Vector3(1184.83333,5.0,-2115.83333),Vector3(1187.83333,5.0,-2118.16667),Vector3(1190.16667,5.0,-2120.33333),
		Vector3(1190.83333,5.0,-2122.66667)]),"acceso del paseo de la Segunda")
	_check(item_count(ch,MODEL)==1,"una instancia del borde")
	_check(item_count(ch,"chiqui_mirador")==1 and item_count(ch,"hotel_chiqui")==1,"mirador y hotel intactos")
	wm.reload_asset_zones(); await physics_frame
	_check(item_count(ch,MODEL)==1,"recarga sin duplicados")
	await _load(Vector3(-1700,25,-300))
	_check(not wm._loaded_chunks.has(HOME),"descarga fuera de la zona")
	await _load(FOCUS); ch=wm._loaded_chunks[HOME]
	_check(item_count(ch,MODEL)==1 and site_id(item_at(samples[0]+Vector3.UP*9,samples[0]-Vector3.UP*9,7))==MODEL,"vuelve modelo con colision")
	print("BORDE_CHIQUI_RESULT failures=",fails)
	quit(1 if fails else 0)
