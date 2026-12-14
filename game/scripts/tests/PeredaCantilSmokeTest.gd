extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PeredaCantilSmokeTest.gd
const HOME := Vector2i(29,11)
const EAST := Vector2i(30,11)
const FOCUS := Vector3(182,4,25)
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

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=650; wm._mid_radius=650; wm._unload_radius=780; wm._auto_facade_radius=0
	await _load(FOCUS)
	var present:=not OS.get_cmdline_user_args().has("baseline")
	_check(item_count(wm._loaded_chunks[HOME],"pereda_cantil")==int(present),"una mitad oeste")
	_check(item_count(wm._loaded_chunks[EAST],"pereda_cantil")==int(present),"una mitad este")
	var points:=PackedVector3Array([Vector3(23,4,45.5),Vector3(28,4,44.3),Vector3(52,4,41.7),Vector3(86,4,37.8),Vector3(111,4,34.1),Vector3(142,4,30.9),Vector3(181,4,26.2),Vector3(221,4,21.5),Vector3(234,4,19.6),Vector3(239,4,17.9),Vector3(246,4,15.4),Vector3(255,4,16.9),Vector3(263,4,16.8),Vector3(269,4,16),Vector3(285,4,18.2),Vector3(298,4,20.0),Vector3(309,4,20.0),Vector3(321,4,21.6)])
	for q in points:
		var h:=item_at(q+Vector3.UP*5,q-Vector3.UP*4,7)
		print("GROUND ", q, " ", h.get("position", Vector3.ZERO)," ",site_id(h)," ",h.get("collider"))
	if present:
		var fixtures := 0
		var good := 0
		for item in wm._loaded_chunks[HOME].get_placed_zone_items():
			var id := str(item.get("id", ""))
			if not id.contains("_cantil_") or id.begins_with("pereda_cantil"):
				continue
			fixtures += 1
			var q:Vector3 = item.pos
			var h := item_at(q+Vector3.UP*1,q-Vector3.UP*1,2)
			if site_id(h).begins_with("pereda_cantil") and absf(h.position.y-q.y) < .065:
				good += 1
			else:
				print("FIXTURE mismatch ",id," ",q," ",h.get("position",Vector3.ZERO))
		_check(fixtures > 25 and good == fixtures,"mobiliario apoyado: %d/%d" % [good,fixtures])
		await pair(PackedVector3Array([Vector3(106,4,21),Vector3(106,4,25),Vector3(104,4,32),Vector3(104,4,35)]),"enlace de calle a cantil")
		for x in [40.,120.,195.,235.,299.,312.]:
			var z:float=21.78+(242.76-x)*.12081 if x<240 else 17.44+(x-242.44)*.087096
			var wall:=item_at(Vector3(x,2,z+8),Vector3(x,2,z-5),2)
			_check(site_id(wall).begins_with("pereda_cantil"),"colisión de cantil desde el agua x="+str(x))
			_check(item_at(Vector3(x,6,z+1.5),Vector3(x,.12,z+1.5),1).is_empty(),"sin terreno sobre el agua x="+str(x))
		var a:=Vector3(307.92,4,20); var b:=Vector3(308.08,4,20)
		var ah:=item_at(a+Vector3.UP*3,a-Vector3.UP*3,2);var bh:=item_at(b+Vector3.UP*3,b-Vector3.UP*3,2)
		_check(not ah.is_empty() and not bh.is_empty() and absf(ah.position.y-bh.position.y)<.012,"costura de X=308 continua en ambos colliders")
		wm.toggle_layer("buildings"); await physics_frame
		_check(site_id(item_at(a+Vector3.UP*3,a-Vector3.UP*3,2)).begins_with("pereda_cantil"),"F1 conserva la infraestructura")
		wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
		_check(item_count(wm._loaded_chunks[HOME],"pereda_cantil")==1 and item_count(wm._loaded_chunks[EAST],"pereda_cantil")==1,"F5 sin duplicar")
		await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME) and not wm._loaded_chunks.has(EAST),"descarga de ambos chunks")
		await _load(FOCUS);_check(site_id(item_at(b+Vector3.UP*3,b-Vector3.UP*3,2)).begins_with("pereda_cantil"),"recarga física del tramo este")
	await pair(points,"paseo portuario completo")
	print("PEREDA_CANTIL_RESULT failures=",fails)
	quit(1 if fails else 0)
