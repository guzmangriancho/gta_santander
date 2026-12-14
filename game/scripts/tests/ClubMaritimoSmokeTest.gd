extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ClubMaritimoSmokeTest.gd
const HOME := Vector2i(30,11)
const NORTH := Vector2i(30,12)
const EAST := Vector2i(31,11)
const FOCUS := Vector3(332,4,47)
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

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=300; wm._mid_radius=350; wm._unload_radius=450; wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch: WorldChunk = wm._loaded_chunks[HOME]
	var ov: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	for p:Vector3 in [Vector3(334,0,49),Vector3(347,0,38),Vector3(361,0,62),Vector3(311,0,63),Vector3(338,0,33),Vector3(330.55,0,37.4)]:
		_check(item_at(p+Vector3.UP*3.,p+Vector3.UP*.06,1|2).is_empty(), "agua sin relleno ni malla peatonal " + str(p))
	for p:Vector3 in [Vector3(326.75,3.83,30.27),Vector3(329.15,3.83,37.29)]:
		var q := item_at(p+Vector3.UP*.3,p-Vector3.UP*.3,2)
		_check(site_id(q)=="rcms_pasarela" and absf(q.position.y-3.83)<.03, "pasarela a cota " + str(p))
	var deck := item_at(Vector3(330.72,4.15,41.85),Vector3(330.72,3.60,41.85),4)
	_check(site_id(deck)=="rcms_sede", "firme del rellano sobre agua")
	var facade := item_at(Vector3(334.3,8.1,38.0),Vector3(334.3,8.1,48.0),4)
	_check(site_id(facade)=="rcms_sede", "fachada visible con colisión e ID")
	var guard := item_at(Vector3(327.35,4.48,32.0),Vector3(330.,4.48,31.0),2)
	_check(site_id(guard)=="rcms_pasarela", "barandilla de la pasarela bloquea transversalmente")
	await pair(PackedVector3Array([Vector3(324.9,3.80,20.95),Vector3(325.01,3.80,25.0),Vector3(326.75,3.83,30.27),Vector3(328.37,3.83,35.0),Vector3(330.0,3.83,39.75),Vector3(330.68,3.83,41.72)]), "paseo, junta, pasarela y rellano exterior")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible and site_id(item_at(Vector3(328.37,4.2,35),Vector3(328.37,3.2,35),2))=="rcms_pasarela","F1 apaga el club y mantiene la pasarela")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(Vector3(334.3,8.1,38),Vector3(334.3,8.1,48),4))=="rcms_sede","F5 reconstruye edificio, colisión e ID")
	await _load(Vector3(-1700,25,-300));_check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(Vector3(328.37,4.2,35),Vector3(328.37,3.2,35),2))=="rcms_pasarela","streaming recupera pasarela")
	print("CLUB_MARITIMO_RESULT failures=",fails)
	quit(1 if fails else 0)
