extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/PalaceteEmbarcaderoSmokeTest.gd
const HOME := Vector2i(29,11)
const FOCUS := Vector3(-64,4,78)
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

func pt(x:float,z:float,y:float=4.0) -> Vector3:
	return Vector3(-64+.868243*x+.496139*z,y,78-.496139*x+.868243*z)

func route(coords:Array) -> PackedVector3Array:
	var out:=PackedVector3Array()
	for q in coords:out.push_back(pt(q[0],q[1]))
	return out

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	var ch:WorldChunk=wm._loaded_chunks[HOME]
	var present:=not OS.get_cmdline_user_args().has("baseline")
	_check(item_count(ch,"muelle_calderon")==int(present),"un solo muelle de Calderón o ninguno en control")
	for q in [Vector2(-106,89),Vector2(-100,87),Vector2(-93,80),Vector2(-87,76),Vector2(-86,78),Vector2(-81,74),Vector2(-80,78),Vector2(-78,80),Vector2(-74,87),Vector2(-70,91),Vector2(-65,91),Vector2(-62,92),Vector2(-58,90),Vector2(-54,87),Vector2(-50,86),Vector2(-48,52),Vector2(-30,55),Vector2(-16,52),Vector2(0,47),Vector2(12,47)]:
		var r:=item_at(Vector3(q.x,10,q.y),Vector3(q.x,-1,q.y),3)
		print("GROUND ",q," ",r.get("position",Vector3.ZERO)," ",site_id(r)," ",r.get("collider"))
	if present:
		var wall:=item_at(Vector3(-62,2.2,109),Vector3(-62,2.2,91),3)
		_check(site_id(wall)=="muelle_calderon","ID físico de la cara de sillería desde la bahía")
		var sea:=item_at(Vector3(-62,6,102),Vector3(-62,.05,102),1)
		_check(sea.is_empty(),"sin terreno natural emergido delante del cantil")
		var location:=item_at(Vector3(-62,6.5,92),Vector3(-62,.1,92),1)
		_check(location.is_empty(),"sin colisión de terreno detrás del cantil")
		var hit:=item_at(Vector3(-62,6.5,92),Vector3(-62,.1,92),2)
		_check(site_id(hit)=="muelle_calderon","pavimento encima del recorte físico")
		wm.toggle_layer("buildings")
		await physics_frame
		_check(site_id(item_at(Vector3(-62,6.5,92),Vector3(-62,.1,92),2))=="muelle_calderon","F1 conserva el muelle como infraestructura")
		wm.toggle_layer("buildings")
		wm.reload_asset_zones()
		await _load(FOCUS)
		_check(item_count(wm._loaded_chunks[HOME],"muelle_calderon")==1,"F5 recarga una sola instancia")
		await _load(Vector3(-1700,4,650))
		_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
		await _load(FOCUS)
		_check(site_id(item_at(Vector3(-62,6.5,92),Vector3(-62,.1,92),2))=="muelle_calderon","colisión tras volver al chunk")
	await pair(PackedVector3Array([Vector3(-79,4,78),Vector3(-77,4,82),Vector3(-73,4,87),Vector3(-68,4,91),Vector3(-63,4,91),Vector3(-58,4,89),Vector3(-53,4,87)]),"lado de agua del Palacete")
	await pair(PackedVector3Array([Vector3(-27,4,51),Vector3(-22,4,51),Vector3(-14,4,50),Vector3(-7.5,4,49),Vector3(0,4,47.6),Vector3(9,4,46.6),Vector3(16,4,45.6),Vector3(22,4,44.8)]),"frente de Calderón hacia Pereda")
	print("TOTAL fallos ",fails)
	quit(fails)
