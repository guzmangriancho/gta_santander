extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CamelloMiradorSmokeTest.gd
const HOME := Vector2i(33,13)
const FOCUS := Vector3(1982,8,-900)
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
		var limit := ceili(Vector2(points[i-1].x,points[i-1].z).distance_to(dest)*350)+180
		for k in range(limit):
			var delta := dest-Vector2(player.position.x,player.position.z)
			if delta.length() < .23:
				reached = i
				break
			player._cam_yaw = atan2(-delta.x,-delta.y)
			frames += 1
			await physics_frame
			if Vector2(player.position.x-last.x,player.position.z-last.z).length() < .0015 and player.is_on_floor():
				stalled += 1
			else:
				stalled = 0
			last = player.position
			if stalled > 80:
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

const MIRADOR := "camello_mirador_neptuno"
const WALL := "camello_muro_paseo_norte"
const MOUTH := Vector2(1990.6751,-886.4430)
const AXIS := Vector2(.443861,.896095)
const LEFT := Vector2(-.896095,.443861)

func stair(t:float, offset:float = 0.) -> Vector3:
	var q := MOUTH + AXIS*t + LEFT*offset
	return Vector3(q.x,lerpf(7.035,3.21,clampf(t/11.85,0.,1.)),q.y)

func down(q:Vector2,mask:int = 7) -> Dictionary:
	return item_at(Vector3(q.x,11.,q.y),Vector3(q.x,1.,q.y),mask)

func paved_route(points: PackedVector2Array, label: String) -> void:
	var visited := {}
	var prev := -999.
	var worst := 0.0
	var good := true
	for i in range(points.size()-1):
		var n := ceili(points[i].distance_to(points[i+1])/.1)
		for j in range(n+1):
			var q := points[i].lerp(points[i+1],float(j)/n)
			var hit := down(q)
			if hit.is_empty():
				good = false
				print("MISS ",q)
				continue
			var label_id := site_id(hit) if not site_id(hit).is_empty() else str(hit.collider.name)
			visited[label_id] = true
			var y:float = hit.position.y
			if prev > 0.: worst = maxf(worst,absf(y-prev))
			if y < 6.70 or y > 7.35:
				good = false
				print("HEIGHT ",q," ",y," surface ",label_id)
			prev = y
	_check(good and worst < .095 and visited.has(MIRADOR) and (visited.has(WALL) or visited.has("ColPedestrian")),label+"; salto máximo %.3f m; %s" % [worst,visited.keys()])

func _run() -> void:
	wm=WorldManager.new();root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=310;wm._mid_radius=420;wm._unload_radius=476
	await _load(FOCUS)
	if not wm._loaded_chunks.has(HOME):
		quit(2)
		return
	var ch: WorldChunk = wm._loaded_chunks[HOME]
	_check(item_count(ch,MIRADOR)==1 and item_count(ch,WALL)==1,"un mirador y un muro de paseo norte")
	paved_route(PackedVector2Array([Vector2(1974.22,-903.48),Vector2(1975.37,-901.60),Vector2(1979.45,-899.26),Vector2(1982.8,-897.47),Vector2(1989.,-896.2)]),"empalme norte, acera nativa y terraza")
	paved_route(PackedVector2Array([Vector2(1989.,-896.2),Vector2(1989.,-890.),Vector2(1989.0,-886.7),Vector2(1986.8,-884.85),Vector2(1988.41,-881.30),Vector2(1991.02,-875.6)]),"terraza y acera sur")
	var failed := 0
	var max_jump := 0.0
	for lateral in [-.82,0.,.82]:
		var prev := 7.035
		for i in range(1,118):
			var v := stair(i*.1,lateral)
			var h := down(Vector2(v.x,v.z))
			if site_id(h) != MIRADOR:
				print("STAIR MASK ",v," ",h.get("position",Vector3.ZERO));failed+=1;continue
			var y: float = h.position.y
			max_jump = maxf(max_jump,absf(y-prev))
			if y > prev+.006:failed+=1
			prev = y
	_check(failed==0 and max_jump<.065,"351 rayos en la escalera sin huecos, salto máximo %.3f m" % max_jump)
	await pair(PackedVector3Array([Vector3(1974.22,7.05,-903.48),Vector3(1975.37,7.05,-901.60),Vector3(1979.45,7.05,-899.26),Vector3(1982.8,7.05,-897.47),Vector3(1989.,7.03,-896.2)]),"paseo norte y mirador con el peatón")
	await pair(PackedVector3Array([Vector3(1989.,7.03,-896.2),Vector3(1989.,7.03,-890.),Vector3(1989.,7.03,-886.7),Vector3(1986.8,7.03,-884.85),Vector3(1988.41,7.03,-881.30),Vector3(1991.02,7.03,-875.6)]),"mirador y paseo sur con el peatón")
	await pair(PackedVector3Array([stair(-2.0),stair(-.1),stair(3.4),stair(5.8),stair(9.2),stair(11.8),stair(13.15)]),"mirador, desembarco y arena con el peatón")
	wm.reload_asset_zones();wm.reload_asset_zones();await _load(FOCUS)
	_check(item_count(ch,MIRADOR)==1 and item_count(ch,WALL)==1,"dos F5 sin duplicados")
	await _load(Vector3(-1650,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);var restored:WorldChunk = wm._loaded_chunks[HOME]
	_check(restored != ch and item_count(restored,MIRADOR)==1 and item_count(restored,WALL)==1,"recarga de la ubicación sin duplicados")
	print("CAMELLO_MIRADOR_FAILURES=",fails)
	quit(1 if fails else 0)
