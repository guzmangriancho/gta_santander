extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/GolfMatalenasSmokeTest.gd
const HOME := Vector2i(31,16)
const FOCUS := Vector3(1240,28,-2535)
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
			if stalled > 40:
				break
		if reached != i:
			print("BLOCK ", label, " target ", i, " ", points[i], " actor ", player.position, " v ", player.velocity)
			for j in range(player.get_slide_collision_count()):
				var col := player.get_slide_collision(j)
				print("  obstacle ",col.get_collider(), " ",col.get_position(), " ",col.get_normal())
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

func item_at(p:Vector3,v:Vector3,mask:int) -> Dictionary:
	return root.world_3d.direct_space_state.intersect_ray(PhysicsRayQueryParameters3D.create(p,v,mask))

func pair(points:PackedVector3Array, label:String) -> void:
	var r:=await _route(points,label)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse")
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func ground_hit(p: Vector3) -> Dictionary:
	return item_at(p+Vector3.UP*4.,p-Vector3.UP*4.,1)

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	var world := OS.get_environment("SMOKE_WORLD")
	var control := not world.is_empty()
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world") if not control else world)
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	var turf := wm._terrain_mat
	var far_mat := wm._overview._overview_mi.mesh.surface_get_material(0) as ShaderMaterial
	_check(turf.get_shader_parameter("golf_matalenas_enabled") and far_mat.get_shader_parameter("golf_matalenas_enabled"),"atlas activo cerca y en el horizonte")
	var samples := [Vector3(1273,24.9892,-2480),Vector3(1538,29.4866,-2585),Vector3(1308,26.993,-2525)]
	var cuts := [.1614,.2590,0.]
	for i in range(samples.size()):
		var p: Vector3 = samples[i]
		var hit := ground_hit(p)
		_check(not hit.is_empty() and str(hit.collider.name).begins_with("ColTerrain") and absf(hit.position.y-p.y+(0. if control else cuts[i])) < .04,"colision de terreno nativa, cota " + str(i))
	await pair(PackedVector3Array([Vector3(1268,26.855,-2490),Vector3(1268,25.252,-2480),Vector3(1268,23.201,-2468)]),"bunker central, dos bordes")
	await pair(PackedVector3Array([Vector3(1538,29.35,-2596),Vector3(1538,29.228,-2585),Vector3(1538,29.126,-2573)]),"bunker este, dos bordes")
	await pair(PackedVector3Array([Vector3(1302,27.,-2525),Vector3(1308,26.993,-2525),Vector3(1314,26.98,-2525)]),"limite de chunks dentro del golf")
	await pair(PackedVector3Array([Vector3(1577.231,30,-2622.34),Vector3(1585.959,30,-2624.257),Vector3(1589.9,30.5,-2624),Vector3(1593.2,30.5,-2623.6),Vector3(1592.4,30.5,-2621.8),Vector3(1591.79,30.8,-2620.027),Vector3(1597.337,30.6,-2619.919),Vector3(1600.07,30.6,-2619.027)]),"sendero publico y giro del Cabo Menor")
	wm.toggle_layer("buildings")
	_check(turf.get_shader_parameter("golf_matalenas_enabled"),"F1 conserva material del terreno")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(turf.get_shader_parameter("golf_matalenas_enabled") and not ground_hit(samples[0]).is_empty(),"F5 conserva superficie y colision")
	await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	var reloaded: WorldChunk = wm._loaded_chunks[HOME]
	_check(reloaded._terrain_mesh_near.surface_get_material(0)==turf and reloaded._terrain_mesh_mid.surface_get_material(0)==turf and not ground_hit(samples[0]).is_empty(),"streaming recupera material en ambos LOD y colision")
	print("GOLF_MATALENAS_RESULT failures=",fails)
	quit(1 if fails else 0)
