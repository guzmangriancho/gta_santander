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
	var ov:ZoneOverlayRenderer=ch.get_node("ZoneOverlay")
	var present:=not OS.get_cmdline_user_args().has("baseline")
	_check(item_count(ch,"palacete_embarcadero")==int(present),"una sola recreacion o ninguna en control")
	if present:
		var hit:=item_at(pt(0,-.4,13),pt(0,-.4,3),4)
		_check(site_id(hit)=="palacete_embarcadero","ID fisico del palacete")
		var pole:=item_at(pt(10.6,8.31,5.2),pt(9.30,8.31,5.2),4)
		_check(site_id(pole)=="palacete_embarcadero","colision de pilar exterior")
		var opening:=item_at(pt(10.4,5.35,5.42),pt(7.95,8.1,5.42),4)
		_check(opening.is_empty(),"abertura real del porche, a altura del peatón")
		var gx:=item_at(pt(1.0,-12.3,9),pt(1.0,-12.3,3),4)
		_check(site_id(gx)!="palacete_embarcadero","la plataforma de acceso no se duplica")
		await pair(route([[0,-13.35],[0,-10.4],[0,-9.10]]),"entrada norte hasta el vidrio")
		await pair(route([[10.38,5.15],[8.85,6.96],[7.92,8.30],[8.67,9.55],[9.91,11.09]]),"porche del agua entre pilares")
	await pair(route([[-11,-9.4],[-10.4,-4.8],[-9.8,0],[-9.75,4.9],[-8.95,8.6],[-8.35,9.65],[-7.29,10.26],[-5.32,10.72],[-2.2,10.4],[2.3,10.2],[4.5,10.55]]),"paseo lateral y vuelta por el agua")
	await pair(route([[-11,-11.9],[-6,-12.15],[0,-12.25],[5.1,-12.25],[10,-10.0],[10.4,-5],[10.65,1.65]]),"paseo de acceso y lateral este")
	if present:
		wm.toggle_layer("buildings")
		_check(not ov._building_root.visible,"F1 oculta el palacete")
		wm.toggle_layer("buildings")
		_check(ov._building_root.visible,"F1 restaura el palacete")
		wm.reload_asset_zones(); await physics_frame
		_check(item_count(ch,"palacete_embarcadero")==1,"F5 una sola instancia")
		await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
		await _load(FOCUS); ch=wm._loaded_chunks[HOME]
		_check(item_count(ch,"palacete_embarcadero")==1,"streaming recupera sitio")
	print("PALACETE_RESULT failures=",fails)
	quit(1 if fails else 0)
