extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/DarsenaMolnedoSmokeTest.gd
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
	var basin := PackedVector3Array([Vector3(355,0,-17),Vector3(430,0,-8),Vector3(505,0,-12),Vector3(608,0,-3),Vector3(695,0,-5),Vector3(734,0,50),Vector3(767,0,41),Vector3(798,0,17),Vector3(752,0,-34),Vector3(456,0,13),Vector3(570,0,63),Vector3(645,0,70),Vector3(349,0,31)])
	for q in basin:
		var h:=item_at(q+Vector3.UP*8,q+Vector3.UP*.10,7)
		_check(h.is_empty(),"vaso o bahía sin tierra, acera ni adoquín "+str(q)+" "+str(h.get("position","")))
	var walls := [[Vector3(400,2,2),Vector3(400,2,22)],[Vector3(580,2,71),Vector3(580,2,51)],[Vector3(500,2,-49),Vector3(500,2,-69)],[Vector3(800,1.05,-1),Vector3(814,1.05,-1)],[Vector3(390,2,-55),Vector3(379,2,-62)]]
	for w in walls:
		var id:=site_id(item_at(w[0],w[1],2))
		_check(id.begins_with("darsena_molnedo"),"cantil físico desde el agua "+str(w[0])+" "+id)
	var south:=PackedVector3Array([Vector3(319,3.8,22),Vector3(328,3.8,22),Vector3(343,3.8,21),Vector3(376,3.8,23.5),Vector3(447,3.8,34.2),Vector3(510,3.8,41.3),Vector3(585,3.5,50.5),Vector3(635,3.4,56.4),Vector3(671,2.3,58.1),Vector3(693,1.2,64)])
	var north:=PackedVector3Array([Vector3(331,3.9,19),Vector3(338,3.9,8),Vector3(340,3.9,-18),Vector3(343,3.9,-33),Vector3(368,4,-51),Vector3(394,4,-71),Vector3(407,4,-79),Vector3(475,4,-72.4),Vector3(530,4,-66.5),Vector3(580,4,-61.2),Vector3(615,4,-56.9),Vector3(685,4,-49.5),Vector3(735,4,-43.4),Vector3(780,4,-38.4),Vector3(809,4,-40.2),Vector3(814,4,-42),Vector3(820,4,-42.8)])
	for route in [south,north]:
		for q in route:
			var y:=deck_ray(q).get("position",Vector3.ZERO) as Vector3
			print("GROUND ",q," ",y," ",site(q))
	for q in [Vector3(588,4,-60),Vector3(808,4,-29),Vector3(323.71,4,22)]:
		var dir:=Vector3(.095,0,0) if q.x<330 or q.x>800 else Vector3(0,0,.095)
		var l:=deck_ray(q-dir);var r:=deck_ray(q+dir)
		_check(not l.is_empty() and not r.is_empty() and absf((l.get("position",Vector3.ZERO) as Vector3).y-(r.get("position",Vector3.ZERO) as Vector3).y)<.12,"costura "+str(q)+" "+str(l.get("position",""))+"/"+str(r.get("position","")))
	await pair(south,"espigón, empalme Pereda y rampa baja")
	await pair(north,"oeste, Castelar y borde este")
	for k in [HOME,NORTH,EAST]: _check(item_count(wm._loaded_chunks[k],"darsena_molnedo")==1,"propietario streaming "+str(k))
	wm.toggle_layer("buildings");await physics_frame
	_check(site(Vector3(525,4,43)).begins_with("darsena_molnedo"),"F1 conserva los muelles")
	wm.toggle_layer("buildings");wm.reload_asset_zones();await _load(FOCUS)
	for k in [HOME,NORTH,EAST]: _check(item_count(wm._loaded_chunks[k],"darsena_molnedo")==1,"F5 sin duplicar "+str(k))
	await _load(Vector3(-1400,20,500));_check(not wm._loaded_chunks.has(HOME) and not wm._loaded_chunks.has(NORTH) and not wm._loaded_chunks.has(EAST),"descarga de los tres trozos")
	await _load(FOCUS);_check(site(Vector3(525,4,43)).begins_with("darsena_molnedo"),"recarga física")
	print("DARSENA_MOLNEDO_RESULT failures=",fails)
	quit(1 if fails else 0)
