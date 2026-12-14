extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/TenisMagdalenaSmokeTest.gd
const HOME := Vector2i(33,13)
const FOCUS := Vector3(2233,8,-665)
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

func pair(points:PackedVector3Array, label:String) -> void:
	var r:=await _route(points,label)
	_check(r.x==points.size()-1 and r.y==1,label)
	points.reverse()
	r=await _route(points,label+" reverse")
	_check(r.x==points.size()-1 and r.y==1,label+" reverse")

func local_model_at(xz: Vector2, y: float) -> String:
	var q := PhysicsRayQueryParameters3D.create(Vector3(xz.x,y+4,xz.y),Vector3(xz.x,y-2,xz.y),4)
	q.hit_back_faces = true
	var r := root.world_3d.direct_space_state.intersect_ray(q)
	if r.is_empty() or not r.collider.has_meta("placed_item"): return ""
	return str(r.collider.get_meta("placed_item").get("id", ""))

func _run() -> void:
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=270; wm._mid_radius=380; wm._unload_radius=440; wm._auto_facade_radius=0
	await _load(FOCUS)
	var chunk: WorldChunk = wm._loaded_chunks[HOME]
	var ov: ZoneOverlayRenderer = chunk.get_node("ZoneOverlay")
	var colcheck := [
		[Vector2(2217,-692),9.49,"exterior"], [Vector2(2220,-638),9.32,"exterior"],
		[Vector2(2233,-764),8.43,"juvenil"], [Vector2(2267,-778),12.18,"juvenil"],
		[Vector2(2171,-686),20.90,"sede"], [Vector2(2225,-737),8.34,"exterior"]]
	for c: Array in colcheck:
		var actual := local_model_at(c[0],c[1])
		_check(actual == "tenis_magdalena_"+str(c[2]), "collider " + str(c[0]) + " " + actual)
	var fence := item_at(Vector3(2240,10.3,-704.6),Vector3(2240,10.3,-712.0),4)
	_check(not fence.is_empty() and fence.collider.has_meta("placed_item"),"la valla norte frena un rayo lateral")
	for rays: Array in [[Vector3(2220,10.7,-663),Vector3(2220,10.7,-669)], [Vector3(2217,8.15,-796),Vector3(2217,8.15,-801)]]:
		var hit := item_at(rays[0],rays[1],4)
		_check(not hit.is_empty() and hit.collider.get_meta("placed_item",{}).get("id","")=="tenis_magdalena_exterior","cierre nuevo bloquea: "+str(rays[0]))
	await pair(PackedVector3Array([Vector3(2198.0,9.49,-690.7),Vector3(2201.4,9.49,-690.7),Vector3(2206.8,9.49,-690.7),Vector3(2212,9.49,-690.7)]),"acceso al exterior de las pistas de tierra")
	await pair(PackedVector3Array([Vector3(2226.4,8.30,-731.9),Vector3(2225.1,8.31,-733.7),Vector3(2224.5,8.39,-744.8),Vector3(2230.2,8.43,-748.2),Vector3(2231.0,8.43,-750.4)]),"acceso desde el borde de la acera a la primera cubierta juvenil")
	wm.toggle_layer("buildings")
	_check(not ov.get_node("CustomBuildings").visible, "F1 apaga el edificio social y el bloque del Juvenil")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(local_model_at(Vector2(2217,-692),9.49)=="tenis_magdalena_exterior","F5 conserva colisión e ID")
	await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming descarga la zona")
	await _load(FOCUS)
	_check(local_model_at(Vector2(2267,-778),12.18)=="tenis_magdalena_juvenil","streaming recupera la pista elevada y su ID")
	print("TENIS_MAGDALENA_RESULT failures=",fails)
	quit(1 if fails else 0)
