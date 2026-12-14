extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MorteraLaMarChaletsSmokeTest.gd
const HOME := Vector2i(8,8)
const FOCUS := Vector3(-10520,71,1853)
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
	var ov:ZoneOverlayRenderer=wm._loaded_chunks[HOME].get_node("ZoneOverlay")
	var seen := {}
	for row:Dictionary in ov.placed_items:
		var id := str(row.id)
		if not id.begins_with("mortera_la_mar_chalets_"):continue
		var q:Vector3=row.pos
		_check(site_id(item_at(q+Vector3.UP*84,q+Vector3.UP*65,4))==id,"cubierta "+id)
		seen[id]=true
	_check(seen.size()==14,"14 casas y huellas independientes")
	await pair(PackedVector3Array([Vector3(-10525.0,69.8,1838.6), Vector3(-10520.8,69.8,1849.0), Vector3(-10517.3,69.3,1858.9), Vector3(-10513.35,68.3,1869.9), Vector3(-10511.8,68.2,1875.0)]),"calle desde el pin a la curva")
	await pair(PackedVector3Array([Vector3(-10473.3,69,1824.6), Vector3(-10468.6,68.4,1837.2), Vector3(-10463.9,68,1850.7), Vector3(-10459.2,67.3,1863.8)]),"calle opuesta de la urbanización")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible,"F1 oculta las casas")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(Vector3(-10535.35,84,1848.91),Vector3(-10535.35,65,1848.91),4))=="mortera_la_mar_chalets_6","F5 conserva el pin original")
	await _load(Vector3(-9430,25,1900)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(Vector3(-10535.35,84,1848.91),Vector3(-10535.35,65,1848.91),4))=="mortera_la_mar_chalets_6","streaming recupera el pin original")
	print("MORTERA_LA_MAR_CHALETS_RESULT failures=",fails)
	quit(1 if fails else 0)
