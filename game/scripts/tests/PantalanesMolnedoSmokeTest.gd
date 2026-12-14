extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PantalanesMolnedoSmokeTest.gd
const HOME := Vector2i(30,11)
const NORTH := Vector2i(30,12)
const EAST := Vector2i(31,11)
const FOCUS := Vector3(580,4,0)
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

func item_count(ch:WorldChunk, prefix:String) -> int:
	return ch.get_placed_zone_items().filter(func(a:Dictionary)->bool:return str(a.get("id","")).begins_with(prefix)).size()

func deck_ray(p:Vector3, mask:=7) -> Dictionary:
	return item_at(p + Vector3.UP*4, p - Vector3.UP*4, mask)

func site(p:Vector3) -> String:
	return site_id(deck_ray(p,2))

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=700; wm._mid_radius=700; wm._unload_radius=880; wm._auto_facade_radius=0
	await _load(FOCUS)
	for q in [Vector3(388,2,14.84),Vector3(385,1,14.14),Vector3(377,1,13.06),Vector3(442,1,21.09),Vector3(441,1,-57),Vector3(622.8,1,-38)]:
		var h:=deck_ray(q,2)
		_check(site_id(h).begins_with("pantalanes_molnedo"),"cubierta pontón o rampa "+str(q)+" "+str(h.get("position","")))
	for q in [Vector3(421,0,-32),Vector3(500,0,-16),Vector3(575,0,-8),Vector3(722,0,10),Vector3(760,0,44),Vector3(773,0,-7),Vector3(684,0,5)]:
		_check(item_at(q+Vector3.UP*10,q+Vector3.UP*.05,7).is_empty(),"canal, sin colisión invisible "+str(q))
	var south:=PackedVector3Array([Vector3(395.0,3.8,21.0),Vector3(395.0,3.9,18.1),Vector3(395.0,3.9,16.53),Vector3(390,2.5,15.30),Vector3(384,1,13.90),Vector3(379,1,13.3),Vector3(369.3,1,12.12),Vector3(370.5,1,2),Vector3(371.65,1,-7)])
	for q in south:
		var h:=deck_ray(q);print("GROUND ",q," ",h.get("position","")," ",site_id(h))
	await pair(south,"embarque por rampa, espina sur y pantalán")
	_check(item_count(wm._loaded_chunks[HOME],"pantalanes_molnedo")==2 and item_count(wm._loaded_chunks[NORTH],"pantalanes_molnedo")==1,"propietarios de streaming")
	wm.toggle_layer("buildings");await physics_frame
	_check(site(Vector3(377,1,13.06)).begins_with("pantalanes_molnedo"),"F1 conserva cubierta")
	wm.toggle_layer("buildings");wm.reload_asset_zones();await _load(FOCUS)
	_check(item_count(wm._loaded_chunks[HOME],"pantalanes_molnedo")==2 and item_count(wm._loaded_chunks[NORTH],"pantalanes_molnedo")==1,"F5 sin duplicados")
	await _load(Vector3(-1400,20,500));_check(not wm._loaded_chunks.has(HOME) and not wm._loaded_chunks.has(NORTH),"descarga de pontones")
	await _load(FOCUS);_check(site(Vector3(377,1,13.06)).begins_with("pantalanes_molnedo"),"recarga física")
	print("PANTALANES_MOLNEDO_RESULT failures=",fails)
	quit(1 if fails else 0)
