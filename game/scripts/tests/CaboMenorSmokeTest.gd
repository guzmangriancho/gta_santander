extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CaboMenorSmokeTest.gd
const HOME := Vector2i(32,17)
const FOCUS := Vector3(1600,30,-2610)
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
	wm=WorldManager.new()
	root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=610; wm._mid_radius=610; wm._unload_radius=750; wm._auto_facade_radius=0
	await _load(FOCUS)
	await pair(PackedVector3Array([
		Vector3(1577.231,30,-2622.34), Vector3(1585.959,30,-2624.257),
		Vector3(1589.9,30.5,-2624), Vector3(1593.2,30.5,-2623.6),
		Vector3(1592.4,30.5,-2621.8), Vector3(1591.79,30.8,-2620.027),
		Vector3(1597.337,30.6,-2619.919), Vector3(1600.07,30.6,-2619.027),
	]),"mirador entre los dos ramales")
	await pair(PackedVector3Array([
		Vector3(1643.617,27,-2593.85), Vector3(1644.898,26,-2590.728),
		Vector3(1647.362,26,-2587.851), Vector3(1649.886,26,-2584.473),
		Vector3(1652.113,25,-2583.097), Vector3(1655.109,25,-2583.502),
		Vector3(1657.484,25,-2584.035), Vector3(1661.919,24,-2585.293),
		Vector3(1663.597,24,-2584.844), Vector3(1666.852,23,-2580.093),
	]),"senda natural")
	var ch: WorldChunk = wm._loaded_chunks[HOME]
	var ov: ZoneOverlayRenderer = ch.get_node("ZoneOverlay")
	var ids := ["cabo_menor_mirador", "cabo_menor_estratos"]
	for id: String in ids:_check(item_count(ch,id)==1,"una instancia de " + id)
	var rail := item_at(Vector3(1592,31,-2624),Vector3(1592,31,-2630),4)
	_check(site_id(rail)=="cabo_menor_mirador","barandilla sólida / ID")
	var deck := item_at(Vector3(1592,33,-2625),Vector3(1592,27,-2625),4)
	_check(site_id(deck)=="cabo_menor_mirador","tablado sólido / ID")
	wm.toggle_layer("buildings")
	_check(not ov._building_root.visible,"F1 oculta piezas")
	wm.toggle_layer("buildings")
	_check(ov._building_root.visible,"F1 restaura piezas")
	wm.reload_asset_zones(); await physics_frame
	for id: String in ids:_check(item_count(ch,id)==1,"F5 sin duplicado " + id)
	await _load(Vector3(-1700,25,-300)); _check(not wm._loaded_chunks.has(HOME),"streaming unload")
	await _load(FOCUS); ch=wm._loaded_chunks[HOME]
	for id: String in ids:_check(item_count(ch,id)==1,"streaming recupera " + id)
	print("CABO_MENOR_RESULT failures=",fails)
	quit(1 if fails else 0)
