extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/LosRaquerosSmokeTest.gd
const HOME := Vector2i(29,11)
const FOCUS := Vector3(234,4,20)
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
	var group_id := "los_raqueros_bronces"
	var before := OS.get_cmdline_user_args().has("baseline")
	_check(item_count(wm._loaded_chunks[HOME], group_id)==int(not before),"un conjunto colocado")
	var positions := PackedVector3Array([Vector3(230.52,4,22.20), Vector3(235.55,4,22.55), Vector3(238.15,4,21.62)])
	if not before:
		for i in range(positions.size()):
			var p := positions[i]
			var solid := item_at(p+Vector3.UP*2,p-Vector3.UP,4)
			_check(site_id(solid)==group_id,"colisión estación "+str(i+1))
			var footing := item_at(p+Vector3.UP,p-Vector3.UP,2)
			_check(site_id(footing).begins_with("pereda_cantil"),"cantil bajo estación "+str(i+1))
		_check(item_at(Vector3(233.3,6,23.65),Vector3(233.3,.2,23.65),4).is_empty(),"saltador sin plataforma sobre el agua")
		var ch: WorldChunk = wm._loaded_chunks[HOME]
		var benches := ["banco_12", "banco_13", "banco_14", "banco_raqueros_04"]
		var n_benches := 0
		var n_trees := 0
		for obj in ch.get_placed_zone_items():
			var item_id := str(obj.get("id", ""))
			var p: Vector3 = obj["pos"]
			if benches.has(item_id) or item_id.begins_with("arbol_raqueros_"):
				var footing_hit := item_at(p + Vector3.UP, p - Vector3.UP, 3)
				_check(not footing_hit.is_empty() and absf(footing_hit.position.y-p.y)<.06, "apoyo físico " + item_id)
				if benches.has(item_id):
					n_benches += 1
				else:
					n_trees += 1
					_check(site_id(item_at(p+Vector3.UP*1.3,p+Vector3.UP*.05,4)) == item_id, "tronco físico " + item_id)
		_check(n_benches==4 and n_trees==3, "cuatro bancos y tres árboles junto al tramo")
		var bronze := ch.find_child("Story_los_raqueros_bronces", true, false) as MeshInstance3D
		_check(bronze != null and bronze.is_visible_in_tree(), "bronces visibles por defecto")
		var old_floor := item_at(Vector3(232.5,6,19.3), Vector3(232.5,3,19.3), 2)
		wm.set_story_group_visible("raqueros_bronces", false)
		for i in range(3): await physics_frame
		_check(bronze != null and not bronze.is_visible_in_tree(), "bronces ocultos en plano histórico")
		for p in positions:
			_check(site_id(item_at(p+Vector3.UP*2,p-Vector3.UP,4)) != group_id, "sin colisión invisible")
		var hidden_floor := item_at(Vector3(232.5,6,19.3), Vector3(232.5,3,19.3), 2)
		_check(not old_floor.is_empty() and not hidden_floor.is_empty() and old_floor.collider == hidden_floor.collider and old_floor.position.is_equal_approx(hidden_floor.position), "mismo pavimento y mismo collider al apagar")
		wm.reload_asset_zones(); await _load(FOCUS)
		bronze = ch.find_child("Story_los_raqueros_bronces", true, false) as MeshInstance3D
		_check(bronze != null and not bronze.is_visible_in_tree(), "F5 conserva el estado histórico")
		await _load(Vector3(-1600,20,500)); await _load(FOCUS)
		ch = wm._loaded_chunks[HOME]
		bronze = ch.find_child("Story_los_raqueros_bronces", true, false) as MeshInstance3D
		_check(bronze != null and not bronze.is_visible_in_tree(), "recarga de chunk conserva el estado histórico")
		_check(site_id(item_at(positions[0]+Vector3.UP*2,positions[0]-Vector3.UP,4)) != group_id,"recarga de chunk sin colisión histórica")
		wm.set_story_group_visible("raqueros_bronces", true)
		for i in range(3): await physics_frame
		_check(bronze != null and bronze.is_visible_in_tree(), "bronces visibles en la revelación")
		_check(site_id(item_at(positions[0]+Vector3.UP*2,positions[0]-Vector3.UP,4)) == group_id,"colisión restaurada en la revelación")
		wm.toggle_layer("buildings"); await physics_frame
		_check(site_id(item_at(positions[0]+Vector3.UP*2,positions[0]-Vector3.UP,4))==group_id,"F1 conserva colisión del monumento")
		wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
		_check(item_count(wm._loaded_chunks[HOME],group_id)==1,"F5 sin duplicados")
		await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
		await _load(FOCUS);_check(item_count(wm._loaded_chunks[HOME],group_id)==1,"recarga del monumento")
	await pair(PackedVector3Array([Vector3(224,4,20.7),Vector3(229,4,19.5),Vector3(234,4,19),Vector3(239,4,18.65),Vector3(244,4,15.4),Vector3(250,4,15.8)]),"paseo junto al monumento")
	if not before:
		wm.set_story_group_visible("raqueros_bronces",false)
		for i in range(3): await physics_frame
		await pair(PackedVector3Array([Vector3(194,4,20), Vector3(197,4,20), Vector3(201,4,19), Vector3(205,4,18)]), "empalme oeste con bronces ocultos")
		await pair(PackedVector3Array([Vector3(264,4,14), Vector3(272,4,14), Vector3(277,4,14)]), "empalme este con bronces ocultos")
		wm.set_story_group_visible("raqueros_bronces",true)
	print("LOS_RAQUEROS_RESULT failures=",fails)
	quit(1 if fails else 0)
