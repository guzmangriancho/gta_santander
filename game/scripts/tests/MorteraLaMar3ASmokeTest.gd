extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MorteraLaMar3ASmokeTest.gd
const HOME := Vector2i(8,7)
const FOCUS := Vector3(-10505,66,1951)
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

func site_id(hit:Dictionary) -> String:
	if hit.is_empty():return ""
	return str(hit.collider.get_meta("placed_item",{}).get("id",""))

func pair(points:PackedVector3Array, label:String) -> void:
	var r:=await _route(points,label)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse")
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func at(x: float, y: float, z: float) -> Vector3:
	return Vector3(-10505.5 + .998016*x - .062958*z, y, 1951.5 + .062958*x + .998016*z)

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=300; wm._mid_radius=350; wm._unload_radius=450; wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
	var a:=at(-1,67.5,-16)
	var b:=at(-1,67.5,-11)
	_check(site_id(item_at(a,b,4))=="mortera_la_mar_3a","pared de entrada con colisión")
	_check(site_id(item_at(at(-1,74,0),at(-1,71,0),4))=="mortera_la_mar_3a","cumbrera con colisión")
	_check(site_id(item_at(at(11,67,0),at(7,67,0),4))!="mortera_la_mar_3a","sin cierre añadido hacia la parcela vecina")
	await pair(PackedVector3Array([Vector3(-10506.0,66.55,1925.2), Vector3(-10504.15,66.4,1930.8), Vector3(-10504.03,66.33,1934.1), at(1,66.3,-17.35), at(1,66.3,-15.69)]),"del acceso existente a la casa")
	_check(site_id(item_at(at(0,70,-15.25),at(0,67.5,-15.25),4))=="mortera_la_mar_3a","tejado del porche con colisión")
	_check(site_id(item_at(at(0,67,-17),at(0,67,-14.55),4))!="mortera_la_mar_3a","centro del porche despejado")

	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible,"F1 oculta el edificio")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(a,b,4))=="mortera_la_mar_3a","F5 reconstruye la colisión del edificio")
	await _load(Vector3(-9430,25,1900)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(a,b,4))=="mortera_la_mar_3a","streaming recupera el edificio")
	print("MORTERA_LA_MAR_3A_RESULT failures=",fails)
	quit(1 if fails else 0)
