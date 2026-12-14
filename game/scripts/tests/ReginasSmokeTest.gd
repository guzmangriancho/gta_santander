extends SceneTree
## godot --headless --path game --disable-render-loop --fixed-fps 120 --script res://scripts/tests/ReginasSmokeTest.gd
const HOME := Vector2i(29,11)
const FOCUS := Vector3(-46,4,88)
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

const ANGLE := 0.3237930661
const ANCHOR := Vector3(-47,0,91.71)
const LANDING := "los_reginas_escala"
const GANGWAY := "los_reginas_pasarela"

func at(x:float, y:float, z:float) -> Vector3:
	return ANCHOR+Vector3(x,y,z).rotated(Vector3.UP,ANGLE)

func deck(x:float, z:float, height:float, id_prefix:String, label:String) -> void:
	var h := item_at(at(x,height+.44,z),at(x,height-.25,z),7)
	_check(not h.is_empty() and site_id(h).begins_with(id_prefix) and absf(h.position.y-height)<.15,label)

func fixture_checks() -> void:
	var chunk:WorldChunk = wm._loaded_chunks[HOME]
	_check(item_count(chunk,"los_reginas_")==2 and item_count(chunk,LANDING)==1 and item_count(chunk,GANGWAY)==1,"dos piezas, sin vehículos")
	deck(-3.2,1.12,3.54,LANDING,"peldaños superiores")
	deck(-.7,1.12,2.54,LANDING,"mitad de la escala")
	deck(2.0,1.12,1.49,LANDING,"peldaños inferiores")
	deck(5.9,1.16,1.03,LANDING,"rellano junto a la escala")
	deck(12.97,.46,1.03,LANDING,"paso libre bajo el cantil")
	deck(16.2,.90,1.03,LANDING,"extremo del rellano")
	_check(site_id(item_at(at(13.1,3,1.05),at(13.1,1.05,1.05),7))==GANGWAY,"pasarela recogida sobre el rellano")
	_check(site_id(item_at(at(13.1,1.63,.76),at(13.1,1.63,1.31),7))==GANGWAY,"cierres de la pasarela")
	_check(item_at(at(14.0,4.4,3.15),at(14.0,.04,3.15),7).is_empty(),"sin pasarela sobre el agua")
	_check(site_id(item_at(at(11.0,4.63,-1.21),at(11.0,4.63,.24),7))==LANDING,"barandilla del cantil alto")
	deck(-1.5,-1.46,4.05,"muelle_calderon","rasante alta existente conservada")

func _run() -> void:
	wm=WorldManager.new(); root.add_child(wm)
	wm.initialize(WorldDataLoader.resolve_repo_path("data/processed/world"))
	wm._near_radius=230; wm._mid_radius=265; wm._unload_radius=385; wm._auto_facade_radius=0
	await _load(FOCUS)
	fixture_checks()
	await pair(PackedVector3Array([at(-6.04,4.05,-1.75),at(-6.04,4.05,1.16),at(-4.60,4.05,1.14),at(2.8,1.25,1.13),at(5.7,1.03,1.10),at(10.7,1.03,.51)]),"paseo–escala–rellano")
	await pair(PackedVector3Array([at(-6.04,4.05,-1.35),at(-2.7,4.05,-1.35),at(4.0,4.05,-1.35),at(12.0,4.05,-1.35),at(18.0,4.05,-1.35)]),"paseo alto junto a la barandilla")
	wm.toggle_layer("buildings"); await physics_frame
	deck(5.9,1.16,1.03,LANDING,"F1 conserva colisión del rellano")
	wm.toggle_layer("buildings"); wm.reload_asset_zones(); await _load(FOCUS)
	_check(item_count(wm._loaded_chunks[HOME],"los_reginas_")==2,"F5 sin duplicados")
	await _load(Vector3(-1600,20,500));_check(not wm._loaded_chunks.has(HOME),"descarga del chunk")
	await _load(FOCUS);_check(item_count(wm._loaded_chunks[HOME],"los_reginas_")==2,"recarga de las dos piezas")
	print("LOS_REGINAS_RESULT failures=",fails)
	quit(1 if fails else 0)
