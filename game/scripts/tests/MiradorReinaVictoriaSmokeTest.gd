extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/MiradorReinaVictoriaSmokeTest.gd
const HOME := Vector2i(33,13)
const FOCUS := Vector3(1863,16,-987)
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
	var bus:=Vector3(1836.585,17.1,-986.781)
	var post:=Vector3(1837.91,16.65,-993.32)
	for p in [bus,post]:
		_check(site_id(item_at(p+Vector3.BACK*.7,p+Vector3.FORWARD*.7,2))==("marquesina_luis_martinez" if p==bus else "mirador_reina_victoria"),"colisión localizada "+str(p))
	for q:Vector3 in [Vector3(1835.64,16,-982.05),Vector3(1847,15.4,-995.37),Vector3(1857,6.35,-1024.5)]:
		var clear:=item_at(q+Vector3.UP,q-Vector3.UP*1.5,7)
		_check(not clear.is_empty() and site_id(clear)=="", "superficie nativa despejada "+str(q))
	await pair(PackedVector3Array([Vector3(1831.2,15.9,-986.74),Vector3(1833.84,16,-986.01),Vector3(1836.4,16.05,-985.98),Vector3(1838.85,16,-985.12),Vector3(1841.3,16.23,-983.72)]),"acceso frente a la marquesina")
	await pair(PackedVector3Array([Vector3(1838.43,15.6,-992.53),Vector3(1842,15.25,-993.71),Vector3(1846,15.05,-995.04),Vector3(1850.05,14.7,-996.38)]),"paso longitudinal por la pérgola")
	await pair(PackedVector3Array([Vector3(1866.8,13.5,-996.6),Vector3(1864.9,13.1,-998.2),Vector3(1863.3,12.47,-1001.5),Vector3(1861,8.43,-1011),Vector3(1857,6.4,-1024.5)]),"bajada nativa del jardín al paseo")
	var here := Vector3(1827.49,17.15,-974.31)
	var front := Vector3(.327,0,-.945)
	var along := Vector3(-.945,0,-.327)
	_check(site_id(item_at(here+front*.4+along*.05,here-front*.9+along*.05,2))=="marquesina_reina_victoria_129","colisión postes parada 32")
	await pair(PackedVector3Array([here-along*3.8+front*.65,here-along*2.0+front*.65,here+front*.35,here+along*2.0+front*.65,here+along*3.8+front*.65]),"acera parada 32 y paso por la marquesina")

	var path := WorldDataLoader.resolve_repo_path("assets/mapa/zonas/sardinero/marquesinas_tus/objetos.json")
	var data: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(path))
	for d: Dictionary in data.items:
		if int(d.stop_num) not in [66,130]: continue
		var rad := deg_to_rad(float(d.rot_deg))
		var q := Vector3(d.pos_xz[0],d.y_offset,d.pos_xz[1])
		var forward := Vector3(sin(rad),0,cos(rad))
		var tangent := Vector3(cos(rad),0,-sin(rad))
		var hit_point := q+Vector3.UP*.85+tangent*.05
		await _load(q)
		_check(site_id(item_at(hit_point+forward*.25,hit_point-forward*.70,2))==str(d.id),str(d.id)+" colisión del poste")
		await pair(PackedVector3Array([q-tangent*3.7+forward*.67,q-tangent*2.+forward*.67,q+forward*.67,q+tangent*2.+forward*.67,q+tangent*3.7+forward*.67]),str(d.id)+" paso longitudinal")
	await _load(FOCUS)
	ch=wm._loaded_chunks[HOME]
	ov=ch.get_node("ZoneOverlay")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible and site_id(item_at(bus+Vector3.BACK*.7,bus+Vector3.FORWARD*.7,2))=="marquesina_luis_martinez","F1 conserva el mobiliario público")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(bus+Vector3.BACK*.7,bus+Vector3.FORWARD*.7,2))=="marquesina_luis_martinez","F5 reconstruye colisión e ID")
	await _load(Vector3(1100,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(bus+Vector3.BACK*.7,bus+Vector3.FORWARD*.7,2))=="marquesina_luis_martinez","streaming recupera el mobiliario")
	print("MIRADOR_REINA_VICTORIA_RESULT failures=",fails)
	quit(1 if fails else 0)
