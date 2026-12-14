extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LaFronteraSmokeTest.gd
const HOME := Vector2i(27,14)
const FOCUS := Vector3(-824,40,-1353)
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
	var wall:=Vector3(-833.7,41.1,-1352.0)
	var end:=Vector3(-825.0,41.1,-1352.0)
	_check(site_id(item_at(wall,end,4))=="cueto_frontera_pub","muro de la casa: colisión propia sin extrusión original")
	var step:=Vector3(-831.29,39.88,-1348.65)
	var hit:=item_at(step+Vector3.UP*.35,step-Vector3.UP*.38,2)
	_check(site_id(hit)=="cueto_frontera_jardin","peldaño con colisión")
	for line: Array in [[Vector3(-839.8,40.18,-1351.3),Vector3(-836.7,40.18,-1351.3)], [Vector3(-827.8,39.3,-1337.8),Vector3(-828.2,39.3,-1340.1)]]:
		_check(site_id(item_at(line[0],line[1],2))=="cueto_frontera_jardin","seto o murete bloquea fuera del paso "+str(line[0]))
	for q:Vector3 in [Vector3(-813.8,38.9,-1353.0),Vector3(-815.2,38.7,-1349.0),Vector3(-826,39.8,-1368.0)]:
		var street:=item_at(q+Vector3.UP,q-Vector3.UP,7)
		_check(not street.is_empty() and site_id(street)=="", "calzada nativa despejada "+str(q))
	_check(site_id(item_at(Vector3(-837.3,41.2,-1360.1),Vector3(-837.3,41.2,-1356.5),2))=="cueto_frontera_jardin","seto norte intercepta la vista a altura de peatón")
	await pair(PackedVector3Array([Vector3(-835.6,39.8,-1361.1),Vector3(-835.1,39.8,-1357.6),Vector3(-833.5,39.4,-1353.0),Vector3(-832.25,39.4,-1348.28),Vector3(-830.65,39.6,-1348.72)]),"acera norte, patio y escalera exterior")
	await pair(PackedVector3Array([Vector3(-832.25,39.4,-1348.28),Vector3(-832.75,39.3,-1345.65),Vector3(-832.16,39.12,-1343.24),Vector3(-830.71,39.0,-1342.0),Vector3(-827.47,38.9,-1340.50)]),"paso exterior entre las zonas de jardín")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible and site_id(item_at(step+Vector3.UP*.35,step-Vector3.UP*.38,2))=="cueto_frontera_jardin","F1 oculta edificio y conserva pasos")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(wall,end,4))=="cueto_frontera_pub","F5 reconstruye colisión e ID")
	await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(wall,end,4))=="cueto_frontera_pub","streaming recupera colisión")
	print("LA_FRONTERA_RESULT failures=",fails)
	quit(1 if fails else 0)
