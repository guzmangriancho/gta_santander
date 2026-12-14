extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ReinaVictoria127SmokeTest.gd
const HOME := Vector2i(33,13)
const FOCUS := Vector3(1842.5,18.6,-949.73)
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

func at(x: float, y: float, z: float) -> Vector3:
	return Vector3(1842.5 + .9528*x - .3036*z, y, -949.73 + .3036*x + .9528*z)

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=300; wm._mid_radius=350; wm._unload_radius=450; wm._auto_facade_radius=0
	await _load(Vector3(1822,20,-971))
	var case127:=Vector3(1845,21.6,-958.3)
	var case129:=Vector3(1805,22.6,-960.3)
	for i in range(2):
		var p:=case127 if i==0 else case129
		var id:="reina_victoria_127" if i==0 else "reina_victoria_129"
		_check(site_id(item_at(p+Vector3.FORWARD*6,p+Vector3.BACK*3,4))==id,"fachada "+id)
		_check(site_id(item_at(Vector3(p.x,41,p.z+4),Vector3(p.x,22,p.z+4),4))==id,"cubierta "+id)
	await pair(PackedVector3Array([Vector3(1832.8,17.8,-965.4),Vector3(1838.4,18.0,-963.3),Vector3(1843.8,18.3,-961.5),Vector3(1849.1,18.8,-959.8)]),"acera del 127")
	wm.toggle_layer("buildings")
	var ov:ZoneOverlayRenderer=wm._loaded_chunks[Vector2i(33,13)].get_node("ZoneOverlay")
	_check(not ov.get_node("CustomBuildings").visible,"F1")
	wm.toggle_layer("buildings")
	wm.reload_asset_zones(); await physics_frame
	_check(site_id(item_at(case127+Vector3.FORWARD*6,case127+Vector3.BACK*3,4))=="reina_victoria_127","F5")
	await _load(Vector3(900,20,-350)); _check(not wm._loaded_chunks.has(Vector2i(33,13)),"streaming descarga")
	await _load(Vector3(1822,20,-971))
	_check(site_id(item_at(case129+Vector3.FORWARD*6,case129+Vector3.BACK*3,4))=="reina_victoria_129","streaming recupera el vecino")
	print("REINA_VICTORIA_REAL_RESULT failures=",fails)
	quit(1 if fails else 0)
