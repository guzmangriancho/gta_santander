extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LaHuertaSmokeTest.gd
const HOME := Vector2i(12,12)
const FOCUS := Vector3(-8523,24,-241)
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
	var wall:=Vector3(-8535,24.7,-231.0)
	var end:=Vector3(-8535,24.7,-225.6)
	_check(site_id(item_at(wall,end,4))=="soto_la_huerta_pub","muro al patio con ID de la pieza local")
	var patio:=Vector3(-8535.15,23.7,-230.5)
	var floor_hit:=item_at(patio+Vector3.UP*.5,patio-Vector3.UP*.8,2)
	_check(site_id(floor_hit)=="soto_la_huerta_jardin","patio local transitable")
	for q:Vector3 in [Vector3(-8518.75,23.1,-246.0),Vector3(-8516.1,23.1,-237.9),Vector3(-8512.8,23.08,-228.1)]:
		var street:=item_at(q+Vector3.UP,q-Vector3.UP,7)
		_check(not street.is_empty() and site_id(street)=="", "calzada nativa despejada "+str(q))
	await pair(PackedVector3Array([Vector3(-8522.05,23.5,-247.0),Vector3(-8523.25,23.5,-245.2),Vector3(-8524.55,23.34,-241.5),Vector3(-8524.2,23.25,-236.2),Vector3(-8526.3,23.25,-233.0),Vector3(-8529.3,23.45,-233.15),Vector3(-8531.3,23.55,-229.55),Vector3(-8533.8,23.7,-228.9)]),"acera, acceso y terraza cubierta")
	await pair(PackedVector3Array([Vector3(-8528.25,23.4,-235.6),Vector3(-8531.72,23.6,-234.55),Vector3(-8535.38,23.8,-234.25),Vector3(-8539.9,24.2,-235.1),Vector3(-8544.4,24.05,-232.6),Vector3(-8547.55,24.4,-230.1),Vector3(-8551.63,24.3,-227.6)]),"sendero junto al pabellón y el huerto")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible and site_id(item_at(patio+Vector3.UP*.5,patio-Vector3.UP*.8,2))=="soto_la_huerta_jardin","F1 oculta edificio y mantiene firme exterior")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(wall,end,4))=="soto_la_huerta_pub","F5 reconstruye colisión e ID")
	await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga")
	await _load(FOCUS)
	_check(site_id(item_at(wall,end,4))=="soto_la_huerta_pub","streaming recupera colisión")
	print("LA_HUERTA_RESULT failures=",fails)
	quit(1 if fails else 0)
