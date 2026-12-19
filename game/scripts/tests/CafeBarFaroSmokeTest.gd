extends SceneTree
## Godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/CafeBarFaroSmokeTest.gd
const HOME := Vector2i(30,18)
const FARO := Vector2i(31,18)
const FOCUS := Vector3(813,62,-3100)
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
	wm._near_radius=495; wm._mid_radius=525; wm._unload_radius=680; wm._auto_facade_radius=410
	await _load(FOCUS)
	var ch := wm._loaded_chunks.get(HOME) as WorldChunk
	var fch := wm._loaded_chunks.get(FARO) as WorldChunk
	_check(ch!=null and fch!=null,"native c_30_18 and c_31_18 loaded")
	if ch==null or fch==null: quit(1);return
	var ov := ch.get_node_or_null("ZoneOverlay") as ZoneOverlayRenderer
	_check(ov!=null and item_count(ch,"cafe_bar_el_faro")==1 and item_count(ch,"terraza_cafe_faro")==1,"one bar and one terrace, correct chunk")
	_check(item_count(fch,"faro_cabo_mayor")==1,"existing lighthouse unchanged and streamed")
	_check(site_id(item_at(Vector3(797,71,-3098),Vector3(797,61,-3098),4))=="cafe_bar_el_faro","bar roof collider has correct ID")
	var wall_xz := Vector3(806.35,0.,-3113.35)
	var down := item_at(wall_xz+Vector3.UP*74.,wall_xz+Vector3.UP*48.,3)
	var wall_y := float(down.get("position",Vector3(0,62.,0.)).y)+.46
	var wall_center := Vector3(wall_xz.x,wall_y,wall_xz.z)
	_check(site_id(item_at(wall_center+Vector3(.9,0,-.63),wall_center-Vector3(.9,0,-.63),4))=="terraza_cafe_faro","parking edge wall has correct solid collider")
	var mat := wm._terrain_mat as ShaderMaterial
	_check(mat!=null and mat.get_shader_parameter("cafe_faro_paving_enabled")==true and mat.get_shader_parameter("cafe_faro_paving")!=null,"terrain-only parking/terrace atlas bound")
	await pair(PackedVector3Array([Vector3(805.2,62.9,-3112.25),Vector3(807.0,62.8,-3109.88),Vector3(809.14,62.5,-3107.10),Vector3(811.2,62.3,-3104.50)]),"north pedestrian approach along existing path")
	await pair(PackedVector3Array([Vector3(821.15,62.2,-3099.9),Vector3(817.9,62.5,-3097.6),Vector3(815.55,62.7,-3095.95)]),"south terrace gate")
	await pair(PackedVector3Array([Vector3(825.5,61.9,-3111.0),Vector3(833.5,61.5,-3116.5),Vector3(843.5,60.9,-3123.4)]),"parking central aisle")
	wm.toggle_layer("buildings")
	_check(ov!=null and not ov._building_root.visible,"F1 removes bar facade")
	wm.toggle_layer("buildings")
	_check(ov!=null and ov._building_root.visible,"F1 restores bar facade")
	wm.reload_asset_zones(); await physics_frame
	_check(item_count(ch,"cafe_bar_el_faro")==1 and item_count(ch,"terraza_cafe_faro")==1,"F5 rebuild with no duplicates")
	wm._mid_radius=1.
	await _load(Vector3(3400,30,-3450));_check(not wm._loaded_chunks.has(HOME),"bar chunk streams out")
	wm._mid_radius=525.
	await _load(FOCUS);ch=wm._loaded_chunks.get(HOME) as WorldChunk
	_check(ch!=null and item_count(ch,"cafe_bar_el_faro")==1 and item_count(ch,"terraza_cafe_faro")==1,"bar chunk streams in with one each")
	print("CAFE_FARO_RESULT failures=",fails)
	quit(0 if fails==0 else 1)
