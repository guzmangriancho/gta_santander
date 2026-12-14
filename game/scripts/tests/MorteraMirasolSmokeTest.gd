extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MorteraMirasolSmokeTest.gd
const HOME := Vector2i(7,8)
const FOCUS := Vector3(-10673,85,1738)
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
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
	var target:=Vector3(-10668,88.9,1738)
	var a:=Vector3(-10668,88.9,1731.5)
	_check(site_id(item_at(a,target,4))=="mortera_mirasol_08","colisión de fachada del pin")
	var repeats:=[Vector3(-10725,86,1706),Vector3(-10669,86,1738),Vector3(-10583,82,1746),Vector3(-10660,79,1789)]
	for p: Vector3 in repeats:
		_check(site_id(item_at(p+Vector3.UP*18,p,4)).begins_with("mortera_mirasol_"),"tejado en la fila: "+str(p))
	await pair(PackedVector3Array([Vector3(-10688,86.9,1725.9), Vector3(-10677,86.8,1726.8), Vector3(-10667,86.8,1727.5), Vector3(-10656,86.8,1728.25)]),"calle interior al lado del pin")
	await pair(PackedVector3Array([Vector3(-10688,80.2,1764.3), Vector3(-10677,80.2,1764.9), Vector3(-10665,80.2,1765.6), Vector3(-10654,80.2,1766.25)]),"calle interior sur")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible,"F1 oculta el conjunto")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(a,target,4))=="mortera_mirasol_08","F5 reconstruye la colisión")
	await _load(Vector3(-9430,25,1900)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(a,target,4))=="mortera_mirasol_08","streaming recupera el conjunto")
	print("MORTERA_MIRASOL_RESULT failures=",fails)
	quit(1 if fails else 0)
